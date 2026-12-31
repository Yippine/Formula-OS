#!/usr/bin/env python3
"""TASKLIST.json 安全寫入（TasklistWriteLaw）。

兩窗同時改同一份 TASKLIST，後寫的把前一窗新增的 item 蓋掉（甲廠卡 turn 019：兩窗各用 Bash 跑 python
json.load→json.dump，相隔 94 秒）。本檔是所有 TASKLIST 寫入的唯一入口：
  - 檔鎖（fcntl.flock，鎖檔放系統暫存目錄，不進 repo）＋同目錄唯一暫存檔 os.replace 原子替換
  - update(path, fn)：持鎖「重讀最新 → 套變更 → 寫回」，變更永遠套在最新內容上（新 id 也在鎖內取號）
  - save(path, ours, base)：快照式寫入；寫前比對內容雜湊，被別窗改過 → 以 base 為共同祖先三方合併 items，
    不蓋掉別窗新增項；同一欄位兩邊改成不同值 → 以本窗為準並列 conflicts 回報

CLI（AI 改 items 一律走這裡，禁自寫 python json.dump）：
  python3 tasklist_io.py <task|TASKLIST.json> add --title T [--json '{...}'] [--id X] [--at N]
  python3 tasklist_io.py <task|TASKLIST.json> set <id> key=value [key=value ...]   # value 可為 JSON
  python3 tasklist_io.py <task|TASKLIST.json> plain <id> 背景=… 現況=… 建議=…      # 白話，整份覆寫；做完的項目用 背景=… 問題=… 結果=…
  python3 tasklist_io.py <task|TASKLIST.json> rm <id> [--hard]                     # 預設 status=archived
  python3 tasklist_io.py <task|TASKLIST.json> show <id>                            # 唯讀：印該項全文
  python3 tasklist_io.py <task|TASKLIST.json> exec [--code '...']                   # stdin 程式碼改 d（鎖內最新內容）
  共用：--no-reorder（預設寫後依 ReorderLaw 重排）、--json-out
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import datetime as dt
import hashlib
import json
import os
import re
import sys
import tempfile

from review_artifact import has_artifact

TZ = dt.timezone(dt.timedelta(hours=8))
LOCK_TIMEOUT = 30


def locate(arg: str) -> str:
    if arg.endswith(".json") and os.path.isfile(arg):
        return arg
    for base in (".ai-core/tasks", os.path.expanduser("~/.ai-core/tasks")):
        p = os.path.join(base, arg, "TASKLIST.json")
        if os.path.isfile(p):
            return p
    sys.exit(f"找不到 TASKLIST.json：{arg}")


def _lock_path(path: str) -> str:
    d = os.path.join(tempfile.gettempdir(), "tasklist-locks")
    os.makedirs(d, exist_ok=True)
    key = hashlib.sha1(os.path.realpath(path).encode("utf-8")).hexdigest()[:16]
    return os.path.join(d, key + ".lock")


@contextlib.contextmanager
def locked(path: str, timeout: float = LOCK_TIMEOUT):
    """同機跨程序互斥；無 fcntl（非 POSIX）→ 退化為只靠雜湊比對＋原子替換。"""
    try:
        import fcntl
    except ImportError:  # pragma: no cover
        yield
        return
    import time
    # 保留原鎖與舊版相容。既有任務再鎖其目錄，跨 TMPDIR、原子換檔仍共用同一 inode。
    fds = [os.open(_lock_path(path), os.O_RDWR | os.O_CREAT, 0o666)]
    try:
        t0 = time.monotonic()
        parent = os.path.dirname(os.path.realpath(path))
        if os.path.basename(path) == "TASKLIST.json" and os.path.isdir(parent):
            fds.append(os.open(parent, os.O_RDONLY | os.O_DIRECTORY))
        for fd in fds:
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() - t0 > timeout:
                        raise TimeoutError("TASKLIST 鎖逾時（%ss）：%s" % (timeout, path))
                    time.sleep(0.05)
        yield
    finally:
        for fd in reversed(fds):
            os.close(fd)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def load(path: str):
    """→ (data, digest)；digest 給 save() 比對用。"""
    with open(path, "rb") as f:
        raw = f.read()
    return json.loads(raw.decode("utf-8")), digest(raw)


def _dump(data) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def write_atomic(path: str, data) -> str:
    """同目錄唯一暫存檔 → fsync → os.replace；回傳新內容 digest。呼叫端須持 locked()。"""
    raw = _dump(data)
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".TASKLIST.", suffix=".tmp", dir=d)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)
        raise
    return digest(raw)


def now_iso() -> str:
    return dt.datetime.now(TZ).replace(microsecond=0).isoformat()


# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _sessions_hook(module):
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
    for candidate in _xpkg_dirs("sessions-contract", root):
        d = str(candidate / "scripts")
        if os.path.isfile(os.path.join(d, module + ".py")):
            if d not in sys.path:
                sys.path.append(d)
            return __import__(module)
    return None


def _feed_kick(path):
    """寫完通知中心首頁更新（i71）。"""
    with contextlib.suppress(Exception):
        hook = _sessions_hook("hub_feed_auto")
        if hook:
            hook.kick(path)


def _item_statuses(data):
    items = data.get("items") if isinstance(data, dict) else None
    return {str(item["id"]): item.get("status") for item in items or [] if isinstance(item, dict) and "id" in item}


_WRITER_FIELDS = ("writer_host", "writer_session", "writer_at")


def _writer():
    """沿用 ACS 的宿主判定。無宿主的排程仍可寫，但不冒用上一位作者。"""
    try:
        seat = _sessions_hook("host_seat")
        if seat:
            host, sid = seat.resolve()
            if host in ("claude", "codex", "agy") and sid:
                return host, sid
    except Exception:
        # 偵測失敗只讓無主項記為 unknown。已認領項仍由 _check_claims 拒寫。
        pass
    return "unknown", None


class ItemClaimGate(ValueError):
    """此項有認領衝突。批次作業可在鎖內逐項捕捉。"""


def check_claim_owner(item):
    _check_claims([item], [])


def _check_claims(before, items, recovery=None):
    """以鎖內讀回的認領為準，涵蓋硬刪、改編號、插入同編號副本及快照合併。"""
    writer = None
    current = {}
    for i, item in enumerate(items):
        current.setdefault(_key(item, i), []).append(item)
    for i, prior in enumerate(before or []):
        claim = prior.get("claim") if isinstance(prior, dict) else None
        history = prior.get("claim_history") if isinstance(prior, dict) else None
        if not claim and not history:
            continue
        key = _key(prior, i)
        if current.get(key) == [prior]:
            continue
        writer = writer or _writer()
        if not claim:
            # 被接管的過期視窗在新持有人釋放後也要重新認領才可寫。
            if recovery is not True and any(x.get("recovered_by") and writer == (x.get("host"), x.get("session"))
                                            for x in history if isinstance(x, dict)):
                raise ItemClaimGate("ItemClaimGate：原窗已被接管，請先重新認領")
            continue
        if isinstance(recovery, tuple) and recovery == (key, claim, current.get(key)):
            continue  # 只承認在本次鎖內核過離線證據的精確轉移
        if not writer[1] or not isinstance(claim, dict) or writer != (claim.get("host"), claim.get("session")):
            raise ItemClaimGate("ItemClaimGate：項目 %s 已認領，僅原持有人可變更或釋放" % key[1])
    return writer


def _claim_state(items):
    state = {}
    for i, item in enumerate(items or []):
        if isinstance(item, dict) and ("claim" in item or "claim_history" in item):
            key = _key(item, i)
            state.setdefault(key, []).append((item.get("claim"), item.get("claim_history")))
    return state


def _stamp_items(before, data, claim_op=False):
    """鎖內比對實際落盤差異。署名欄由此處管理，單純重排或改署名均保留原值。"""
    old = _index(before)
    items = (data.get("items") or []) if isinstance(data, dict) else []
    writer = _check_claims(before, items, claim_op)
    if not claim_op and _claim_state(before) != _claim_state(items):
        raise ItemClaimGate("ItemClaimGate：認領與釋放須經 item_claim.py，禁止直接修改認領紀錄")
    stamp = None
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        prior = old.get(_key(item, i))
        if prior == item:
            continue
        for key in _WRITER_FIELDS:
            item.pop(key, None)
            if isinstance(prior, dict) and key in prior:
                item[key] = prior[key]
        if prior != item:
            if stamp is None:
                host, sid = writer or _writer()
                stamp = dict(writer_host=host, writer_session=sid, writer_at=now_iso())
            item.update(stamp)


def _closeout_observe(path, before, data):
    """收尾試記失敗時，保留已成功寫入的 TASKLIST。"""
    try:
        hook = _sessions_hook("closeout_trial")
        if hook and isinstance(data, dict):
            hook.item_closeouts(path, before, data.get("items") or [])
    except Exception:
        print("closeout-trial：項目收尾記錄失敗", file=sys.stderr)


def update(path: str, fn, touch: bool = True, reorder: bool = False, today=None, *, _claim_op=False):
    """持鎖 RMW：讀最新 → fn(data)（就地改或回傳新物件）→ modified → 可選 ReorderLaw → 原子寫回。回傳寫入後 data。"""
    with locked(path):
        data, _ = load(path)
        before = _item_statuses(data)
        original = copy.deepcopy(data.get("items")) if isinstance(data, dict) else None
        before_replaces = _replacement_state(data)
        tracks = isinstance(data, dict) and data.get("total_count") == len(data.get("items") or [])
        out = fn(data)
        data = data if out is None else out
        _check_replacement_changes(data, before_replaces)
        if tracks and isinstance(data.get("total_count"), int):
            data["total_count"] = len(data.get("items") or [])   # total_count 原本＝項數 → 跟著項數走
        if reorder:
            _reorder(data, today)
        _stamp_items(original, data, _claim_op() if callable(_claim_op) else _claim_op)
        if touch and isinstance(data, dict):
            data["modified"] = now_iso()
        write_atomic(path, data)
    _closeout_observe(path, before, data)
    _feed_kick(path)
    return data


# ---------------------------------------------------------------- 三方合併（save 用）

def _key(it, i):
    if isinstance(it, dict) and it.get("id") is not None:
        return ("id", str(it["id"]))
    if isinstance(it, dict) and it.get("title"):
        return ("title", str(it["title"]))
    return ("pos", i)


def _index(items):
    return {_key(it, i): it for i, it in enumerate(items or [])}


def _merge_obj(base, ours, theirs, where, conflicts, skip=()):
    """dict 欄位級三方合併：本窗有改的欄位套到 theirs；兩邊改成不同值 → 本窗為準、記 conflict。"""
    out = copy.deepcopy(theirs)
    for k in set(base) | set(ours):
        if k in skip:
            continue
        b, o = base.get(k, _MISSING), ours.get(k, _MISSING)
        if o == b:
            continue                      # 本窗沒動 → 保留別窗結果
        t = theirs.get(k, _MISSING)
        if t != b and t != o:
            conflicts.append({"where": where, "field": k, "ours": _show(o), "theirs": _show(t)})
        if o is _MISSING:
            out.pop(k, None)
        else:
            out[k] = copy.deepcopy(o)
    return out


class _Missing:
    def __repr__(self):
        return "<missing>"


_MISSING = _Missing()


def _show(v):
    return None if v is _MISSING else v


def merge3(base, ours, theirs):
    """→ (merged, conflicts)。items 依 id（無 id 用 title）對齊；順序＝theirs 原序＋本窗新增項依本窗相對位置插入。"""
    conflicts = []
    merged = _merge_obj(base, ours, theirs, "top", conflicts, skip=("items", "modified"))
    bi, oi, ti = _index(base.get("items")), _index(ours.get("items")), _index(theirs.get("items"))
    out = []
    for i, it in enumerate(theirs.get("items") or []):
        k = _key(it, i)
        if k in bi and k not in oi:       # 本窗刪了
            if it != bi[k]:
                conflicts.append({"where": "item %s" % k[1], "field": "*", "ours": "deleted", "theirs": "modified"})
                out.append(it)            # 別窗同時改過 → 保留，不默默丟
            continue
        if k in bi and k in oi and isinstance(it, dict):
            out.append(_merge_obj(bi[k], oi[k], it, "item %s" % k[1], conflicts, skip=_WRITER_FIELDS))
        else:
            out.append(it)                # 別窗新增或本窗沒碰
    seen = {_key(it, i) for i, it in enumerate(out)}
    for i, it in enumerate(ours.get("items") or []):
        k = _key(it, i)
        if k in bi or k in seen:
            if k not in bi and k in seen and k in ti and ti[k] != it:
                conflicts.append({"where": "item %s" % k[1], "field": "*", "ours": "added", "theirs": "added（同 id）"})
            continue
        # 本窗新增：插在本窗前一項之後（找不到就接尾）
        prev = next((_key(x, j) for j, x in reversed(list(enumerate((ours.get("items") or [])[:i])))), None)
        pos = next((j + 1 for j, x in enumerate(out) if _key(x, j) == prev), len(out)) if prev else 0
        while pos < len(out) and _key(out[pos], pos) not in bi and _key(out[pos], pos) not in oi:
            pos += 1                      # 別窗在同位置新增的項排前（先寫先排）
        out.insert(pos, copy.deepcopy(it))
        seen.add(k)
    merged["items"] = out
    if "total_count" in merged and isinstance(theirs.get("total_count"), int) and \
            theirs.get("total_count") == len(theirs.get("items") or []):
        merged["total_count"] = len(out)
    return merged, conflicts


def save(path: str, ours, base, base_digest: str | None = None, touch: bool = True):
    """快照式寫入：base＝當初 load() 的內容。檔案未變 → 直接寫；被別窗改過 → merge3 後寫。
    回傳 {result: written|merged, conflicts: [...], data}。"""
    with locked(path):
        cur, cur_d = load(path)
        bd = base_digest or digest(_dump(base))
        if cur_d == bd or cur == base:
            data, conflicts, result = copy.deepcopy(ours), [], "written"
        else:
            data, conflicts = merge3(base, ours, cur)
            result = "merged"
        _check_replacement_changes(data, _replacement_state(cur))
        _stamp_items(cur.get("items"), data)
        if touch and isinstance(data, dict):
            data["modified"] = now_iso()
        write_atomic(path, data)
    _closeout_observe(path, _item_statuses(cur), data)
    _feed_kick(path)
    return {"result": result, "conflicts": conflicts, "data": data}


# ---------------------------------------------------------------- item 操作

ID_RE = re.compile(r"^([A-Za-z]*)(\d+)$")


def next_id(items):
    """沿用檔內主流 id 樣式：純 int → max+1；'i05'／'I12'／'B3' → 同前綴、同寬度、max+1。"""
    ints = [it.get("id") for it in items if isinstance(it.get("id"), int) and not isinstance(it.get("id"), bool)]
    strs = [ID_RE.match(it["id"]) for it in items if isinstance(it.get("id"), str)]
    strs = [m for m in strs if m]
    if ints and len(ints) >= len(strs):
        return max(ints) + 1
    if not strs:
        return len(items) + 1
    from collections import Counter
    pre = Counter(m.group(1) for m in strs).most_common(1)[0][0]
    same = [m for m in strs if m.group(1) == pre]
    width = max(len(m.group(2)) for m in same)
    n = max(int(m.group(2)) for m in same) + 1
    return "%s%0*d" % (pre, width, n)


def find(items, ref):
    ref = str(ref)
    for it in items:
        if it.get("id") is not None and str(it.get("id")) == ref:
            return it
    raise KeyError("找不到 item id=%s" % ref)


def _parse_val(v: str):
    try:
        return json.loads(v)
    except ValueError:
        return v


# ItemStatusLaw（261122 hub-system-unify item 12）：item 狀態白名單＋awaiting_acceptance（待你動作）／awaiting_review（待你審閱）兩個「AI 做完、等人過」中間態。
# 白名單＝現存全部歷史值＋新增兩態（既有值不替換、不回溯）；轉移只管新兩態的進出，其餘舊值互轉不設限（維持相容）。
#   TypeFlowLaw（261123，SSOT＝sessions-contract/scripts/hub_kinds.FLOW）：
#   優化 iterate（v2 261123）：in_progress（你沒回＝直接做）→ completed（做完發 📣 通知）｜awaiting_acceptance（做完需你動作，發 📌 待辦）→ completed；不再轉待裁審閱（awaiting_review 只為舊資料保留）；
#   待裁 review：pending（等你回覆，禁自行啟動）→ in_progress（你通過）→ completed（執行完發 📣 通知）｜awaiting_acceptance（執行完需你動作，發 📌 待辦）→ completed；
#   退回 → in_progress。awaiting_* 由你在卷軸回「過」才 completed（item_acceptance.resolve_on_reply）。
AWAIT_ACCEPT, AWAIT_REVIEW = "awaiting_acceptance", "awaiting_review"
AWAITING = (AWAIT_ACCEPT, AWAIT_REVIEW)
STATUS_LABEL = {"pending": "待辦", "in_progress": "進行中", AWAIT_ACCEPT: "待你動作", AWAIT_REVIEW: "待你審閱", "completed": "已完成", "archived": "已封存"}
KNOWN_STATUS = {"pending", "in_progress", "completed", "archived", "deferred", "skipped", "created", "superseded", "blocked", "cancelled",
                "ui_pause", "patched", "failed", "moved", "done", "paused", "on_hold", AWAIT_ACCEPT, AWAIT_REVIEW}
_AWAIT_FROM = {"pending", "in_progress", "created", "patched", "ui_pause", None, ""}
_AWAIT_OUT = {"completed", "in_progress", "archived", "deferred", "skipped", "cancelled", "superseded", "failed"}
WORKING = ("in_progress", "patched", "ui_pause", "pending", "created")   # 還沒做完的狀態：退回這裡＝舊的驗收證據作廢
_AWAIT_KIND = {AWAIT_ACCEPT: ("review", "iterate"), AWAIT_REVIEW: ("iterate",)}   # v2（261123）：優化做完也可進 awaiting_acceptance（📌 待辦）；awaiting_review 只為舊資料保留


def check_status(item, new):
    """狀態白名單＋新兩態轉移檢查；不合 → ValueError（寫入口 op_set／op_add 共用）。"""
    new = str(new)
    if new not in KNOWN_STATUS:
        raise ValueError("未知 status「%s」（白名單：%s）" % (new, "｜".join(sorted(KNOWN_STATUS))))
    old = item.get("status") if item else None
    acc = (item or {}).get("accept")
    if acc and new in ("completed", "done", AWAIT_ACCEPT) and old not in (new, "completed", "done", *AWAITING):   # ItemAcceptGate（human-review.formula.md）
        if not (acc.get("last") or {}).get("met"):
            raise ValueError("ItemAcceptGate：此項有驗收指令但還沒通過（%s）→ 先跑 sessions-contract/scripts/item_check.py run {acs} %s --apply"
                             % (acc.get("cmd"), item.get("id")))
        if acc.get("look") and new != AWAIT_ACCEPT:
            raise ValueError("ItemAcceptGate：此項通過後還要使用者看「%s」→ 狀態用 %s，回「過」才算完成" % (acc["look"], AWAIT_ACCEPT))
    if new in AWAITING:
        kind = (item or {}).get("kind") or (item or {}).get("work_mode")
        if kind in ("review", "iterate") and kind not in _AWAIT_KIND[new]:
            raise ValueError("%s 只用於%s類 item（此項 kind=%s）：待裁類／優化類做完需你動作→%s（v2：優化做完不再轉待裁審閱）" % (new, "／".join(_AWAIT_KIND[new]), kind, AWAIT_ACCEPT))
        if old not in _AWAIT_FROM and old != new:
            raise ValueError("不可由 %s 進入 %s（須先 in_progress）" % (old, new))
        if new == AWAIT_ACCEPT and kind == "review" and old in ("pending", "created", None, ""):
            raise ValueError("待裁 item 未獲你回覆（%s）不可當已執行進 %s（TypeFlowLaw：先通過→in_progress）" % (old or "新建", new))
    elif old in AWAITING and new not in _AWAIT_OUT and new != old:
        raise ValueError("%s 只能轉 completed／in_progress／封存類（要求：%s）" % (old, new))


PLAIN_KEYS = {"open": ("背景", "現況", "建議"), "done": ("背景", "問題", "結果")}   # 與 sessions-contract/scripts/hub_feed_rules.py 同值（test_hub_feed 比對）


_ASK_LINK = re.compile(r"\[([^\]\n]+)\]\((<[^>\n]+>|(?:[^()\s]|\([^()\n]*\))+)\)")
_ASK_IGNORE = re.compile(r"`+(?P<code>[^`\n]*)`+|\{[^{}\n]*\}")
_ASK_ACTION = re.compile(r"查看|看看|查閱|檢視|瀏覽|觀看|閱讀|審閱|審查|審核(?!式)|驗收|過目|確認(?=\s*(?:(?:一下|新版|這|那|[一二兩三四五六七八九十\d]|支|部|張|份|的|[「〈《])*(?:樣片|正片|成片|封面|縮圖|影片|講稿|審片稿|審稿|文稿)|https?:|/|`|\[|\.ai-core))|聽(?=一下|看)|挑(?=[一選])|回覆|回應"
                         r"|看(?!守|板|起來|法|到|出|重|過|好)|(?<!待)審(?!批式|片稿|稿)"
                         r"|(?:請|麻煩)(?:你|您)?\s*審(?=稿)"
                         r"|回(?=一句|一聲|個|我|答|[「『“]|\s|$)")
_ASK_NEG = re.compile(r"不用|無須|無需|毋須|不必|不需|別再?|不要|免(?:再|先)?|無法|尚未|還沒")
_ASK_MEDIA = re.compile(r"(?:樣片|正片|成片|封面|縮圖|影片)(?!卡|視窗)")
_ASK_DOC = re.compile(r"講稿|審片稿|審稿(?!費)|文稿")
_ASK_WINDOW = r"(?P<place>[^，,。；;！？!?\n]{0,45}?)(?:視窗|窗口|對話|聊天)"
_ASK_REMOTE = re.compile(r"(?:去|到|在|打開|開啟|切換?[到回至]|回[到去]|換到|進入|進到)" + _ASK_WINDOW)
_ASK_REMOTE_AFTER = re.compile(r"^\s*(?:到|至|在|去)" + _ASK_WINDOW)
_ASK_LOCAL = re.compile(r"\s*(?:本|這(?:個|一個)?|目前的?|當前的?)\s*")
_ASK_BARE = re.compile(r"(?:(?:[a-z][a-z0-9+.-]*://|www\.|drive\.google\.com/)\S+"
                       r"|(?<![\w./:-])/[\w.-]+(?:/[\w.+-]+)+"
                       r"|(?<![A-Za-z0-9_./:-])(?:\.ai-core/[\w.-]+(?:/[\w.+-]+)*"
                       r"|/(?:[\w.+-]+/)*[\w.+-]+\.[a-z0-9]{1,10}(?![\w.-])))", re.I)
_ASK_FILENAME = re.compile(r"[\w-][\w.-]*\.[a-z0-9]{1,10}(?=$|[^\w.-])", re.I)
_ASK_DRIVE = re.compile(r"(?:https?://)?drive\.google\.com/drive/folders/[^/?#\s]+(?:[/?#].*)?$", re.I)
_ASK_ITEM_LABEL = re.compile(r"[\w.-]+\s*\|\s*[A-Za-z]*\d+(?:\s*\|\s*[A-Z][\d.]*)?\s*")
_ASK_COMMAND = re.compile(r"^\s*(?:[-*+]\s+)?(?:\*{0,2}(?:背景|現況|內容|建議|備選|結果)\*{0,2}\s*[：:]\s*)?!")


def _ask_code(match):
    code = (match["code"] or "").strip()
    return code if _ASK_FILENAME.fullmatch(code) or _ASK_BARE.fullmatch(code) else " "


def _ask_elsewhere(match):
    return match is not None and not _ASK_LOCAL.fullmatch(match["place"])


def ask_gaps(text: str) -> list[str]:
    """使用者要看的東西缺什麼。連結可放在同一項的其他欄。"""
    rows = [line for line in text.splitlines() if not _ASK_COMMAND.match(line)]
    clean = _ASK_IGNORE.sub(_ask_code, "\n".join(rows))
    links = [m[2].strip("<>") for m in _ASK_LINK.finditer(clean) if not _ASK_ITEM_LABEL.fullmatch(m[1])]
    words = _ASK_LINK.sub(r"\1", clean)
    # 保留動詞所在子句，避免把「不用看」或視窗狀態當成指示。
    asks, remote = [], False
    previous = ""
    for clause in re.split(r"[。；;！？!?，,\n]", words):
        for action in _ASK_ACTION.finditer(clause):
            before, after = clause[:action.start()], clause[action.end():]
            if (_ASK_NEG.search(re.split(r"請|麻煩", before)[-1])
                    or re.search(r"(?:已|曾|剛)\s*$", before)
                    or re.match(r"\s*(?:完了|好了|就緒|已完成|可不看)", after)):
                continue
            asks.append(clause)
            if not action[0].startswith("回") and re.fullmatch(r"\s*(?:一下|一眼|一遍)?(?:就好|即可|吧)?\s*", after):
                asks.append(previous)
            remote |= (_ask_elsewhere(_ASK_REMOTE.search(before)) or _ask_elsewhere(_ASK_REMOTE_AFTER.match(after)) or (
                re.fullmatch(r"\s*(?:(?:再|後|然後|逐項|直接|請|就)\s*)*", before) is not None
                and not _ASK_NEG.search(previous) and _ask_elsewhere(_ASK_REMOTE.search(previous))))
        previous = clause
    if not asks:
        return []
    request = "\n".join(asks)
    gaps = []
    # dev 的要求與放行條件保留，結構附件只用來免除附件缺件。
    attached = has_artifact("\n".join(rows))
    if not attached and _ASK_MEDIA.search(request):
        if not any(_ASK_DRIVE.fullmatch(url) for url in links):
            gaps.append("缺 Drive 資料夾連結，請加 [待審資料夾](https://drive.google.com/drive/folders/資料夾ID)")
        if not _ASK_FILENAME.search(_ASK_BARE.sub(" ", words)):
            gaps.append("缺含副檔名的檔名，請加「檔名：樣片.mp4」並填實際檔名")
    if not attached and _ASK_DOC.search(request) and not any(
        url.startswith(("/", ".ai-core/")) and not url.startswith("//")
        and url.rsplit("/", 1)[-1] not in ("", ".", "..") for url in links
    ):
        gaps.append("缺待審檔案的完整路徑連結，請加 [講稿](.ai-core/任務/講稿.md) 並填實際路徑")
    if _ASK_BARE.search(_ASK_LINK.sub(" ", clean)):
        gaps.append("有裸網址或裸路徑，請改為 [名稱](網址或完整路徑)")
    if remote:
        gaps.append("請把待審內容或連結放在本項，改寫成「請在這一項回覆」")
    return gaps


def check_plain(plain, status, item=None):
    """item.plain＝一項一份白話，鍵固定；status 決定用哪一組（封存、延後兩組都收）。不合 → ValueError。
    系統建的待辦（kind=todo、origin_by=system）等你動作＝還沒做完，用未完成那組（同 hub_feed_src.load）。"""
    s = str(status or "pending")
    if s == AWAIT_ACCEPT and (item or {}).get("kind") == "todo" and item.get("origin_by") == "system":
        s = "pending"
    segs = ("done",) if s in ("completed", "done", *AWAITING) else ("open",) if s in (*WORKING, "blocked", "failed") else ("open", "done")
    if not isinstance(plain, dict) or not any(set(plain) == set(PLAIN_KEYS[g]) for g in segs):
        raise ValueError("plain 的鍵要剛好是 %s（此項 status=%s）" % (" 或 ".join("、".join(PLAIN_KEYS[g]) for g in segs), s))
    if not all(isinstance(v, str) and v.strip() for v in plain.values()):
        raise ValueError("plain 每一欄都要有文字")
    if status == AWAIT_ACCEPT or (status == "pending" and (item or {}).get("kind") == "review"):
        gaps = ask_gaps("\n".join(plain.values()))
        if gaps:
            raise ValueError("；".join(gaps))


ACCEPT_ONLY = "驗收指令走 sessions-contract/scripts/item_check.py set（要鎖評分檔、重設要附理由），不可用 add／set 直接寫"


TITLE_URL = re.compile(r"(?:[a-z][a-z0-9+.-]*://|www\.)[^\s，。；！？、]+", re.I)


def short_title(text, limit=60):
    """只在子句邊界收尾。跳過網址、反引號、連結與括號內的文字。"""
    if len(text) <= limit:
        return text, False
    pairs = {"(": ")", "（": "）", "[": "]", "【": "】", "{": "}", "「": "」", "『": "』"}
    stack, cut, i = [], 0, 0
    while i <= limit:
        ch = text[i]
        if ch == "`":
            end = i + 1
            while end < len(text) and text[end] == ch:
                end += 1
            close = text.find(text[i:end], end)
            if close < 0:
                break
            i = close + end - i
            continue
        if not stack and (url := TITLE_URL.match(text, i)):
            i = url.end()
            continue
        if not stack and ch in "。；，：！？、;,:（(" and not (ch == "(" and i and text[i - 1] == "]"):
            cut = i
        if ch in pairs:
            stack.append(pairs[ch])
        elif stack and ch == stack[-1]:
            stack.pop()
        i += 1
    title = text[:cut].rstrip()
    return (title, True) if len(title) >= 8 else (text, False)


def op_add(data, title=None, extra=None, iid=None, at=None):
    items = data.setdefault("items", [])
    if "accept" in (extra or {}):
        raise ValueError(ACCEPT_ONLY)
    it = {"id": iid if iid is not None else next_id(items)}
    if title:
        it["title"] = title
    it.update(extra or {})
    if isinstance(it.get("title"), str):
        full = it["title"]
        it["title"], shortened = short_title(full)
        if shortened:
            it["note"] = full + ("\n" + str(it["note"]) if it.get("note") else "")
    it.setdefault("status", "pending")
    check_status(None, it["status"])
    _check_answer(it)
    if "replaces" in it:
        check_replaces(items, it["id"], it["replaces"])
    if it.get("plain") is not None:
        check_plain(it["plain"], it["status"], it)
    if any(x.get("id") is not None and str(x.get("id")) == str(it["id"]) for x in items):
        raise ValueError("id 已存在：%s" % it["id"])
    items.insert(len(items) if at is None else at, it)
    return it


def _check_answer(fields):
    if "answer" in fields and not isinstance(fields["answer"], str):
        raise ValueError("answer 必須是字串")


def check_replaces(items, iid, refs):
    if not isinstance(refs, list) or any(type(ref) not in (str, int) or ref == "" for ref in refs):
        raise ValueError("replaces 必須是項目編號清單")
    for ref in refs:
        if str(ref) == str(iid):
            raise ValueError("replaces 不得指向自己：%s" % iid)
        find(items, ref)


def _replacement_state(data):
    return {str(it["id"]): _replacement_key(it) for it in data.get("items") or []
            if isinstance(it, dict) and it.get("id") is not None and "replaces" in it}


def _replacement_key(it):
    return json.dumps(it["replaces"]), it.get("status") == "completed"


def _check_replacement_changes(data, before):
    """批次寫入也驗證新增或啟用的取代關係，舊資料只讀到時不阻擋寫入。"""
    items = data.get("items") or []
    for it in items:
        if isinstance(it, dict) and "replaces" in it:
            old_refs, was_completed = before.get(str(it.get("id")), (None, False))
            refs, completed = _replacement_key(it)
            if refs != old_refs or (completed and not was_completed):
                if it.get("id") is None:
                    raise ValueError("replaces 所在項目缺少 id")
                check_replaces(items, it["id"], it["replaces"])


def op_set(data, ref, pairs):
    _check_answer(pairs)
    items = data.get("items", [])
    it = find(items, ref)
    if "accept" in pairs:
        raise ValueError(ACCEPT_ONLY)
    if "replaces" in pairs or (pairs.get("status") == "completed" and it.get("status") != "completed" and "replaces" in it):
        check_replaces(items, it["id"], pairs.get("replaces", it.get("replaces")))
    if "status" in pairs:
        check_status(it, pairs["status"])
        if it.get("accept") and pairs["status"] in WORKING and it.get("status") != pairs["status"]:
            [it["accept"].pop(k, None) for k in ("last", "told")]      # 退回重做／重新開工 → 要重跑才算過
    if pairs.get("plain") is not None:
        check_plain(pairs["plain"], pairs.get("status", it.get("status")), dict(it, **pairs))
    for k, v in pairs.items():
        it[k] = v
    if it.get("answer") == "":
        del it["answer"]
    return it


def op_plain(data, ref, plain):
    """寫白話：整份覆寫，照固定順序存。"""
    it = find(data.get("items", []), ref)
    check_plain(plain, it.get("status"), it)
    it["plain"] = {k: plain[k].strip() for g in PLAIN_KEYS.values() for k in g if k in plain}
    return it


def _pairs(kvs, parse):
    out = {}
    for kv in kvs:
        k, sep, v = kv.partition("=")
        if not sep:
            raise SystemExit("參數須為 key=value：%s" % kv)
        out[k] = parse(v)
    return out


def op_rm(data, ref, hard=False):
    items = data.get("items", [])
    it = find(items, ref)
    if hard:
        items.remove(it)
    else:
        it["status"] = "archived"
    return it


def _reorder(data, today=None):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import tasklist_reorder as tr
    today = today or dt.datetime.now(TZ).date()
    data["items"] = tr.reorder_items(data.get("items", []), today)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target")
    ap.add_argument("--no-reorder", action="store_true")
    ap.add_argument("--json-out", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("--title")
    p.add_argument("--json", dest="extra")
    p.add_argument("--id")
    p.add_argument("--at", type=int)
    p = sub.add_parser("set")
    p.add_argument("id")
    p.add_argument("pairs", nargs="+")
    p = sub.add_parser("plain")
    p.add_argument("id")
    p.add_argument("pairs", nargs="+")
    p = sub.add_parser("rm")
    p.add_argument("id")
    p.add_argument("--hard", action="store_true")
    p = sub.add_parser("show")
    p.add_argument("id")
    p = sub.add_parser("exec")
    p.add_argument("--code")
    a = ap.parse_args(argv)
    path = locate(a.target)
    if a.cmd == "show":
        print(json.dumps(find(load(path)[0].get("items") or [], a.id), ensure_ascii=False, indent=2))
        return 0
    res = {}

    def fn(d):
        if a.cmd == "add":
            extra = json.loads(a.extra) if a.extra else {}
            iid = _parse_val(a.id) if a.id is not None else None
            res["item"] = op_add(d, a.title, extra, iid, a.at)
        elif a.cmd == "set":
            res["item"] = op_set(d, a.id, _pairs(a.pairs, _parse_val))
        elif a.cmd == "plain":
            res["item"] = op_plain(d, a.id, _pairs(a.pairs, str))
        elif a.cmd == "rm":
            res["item"] = op_rm(d, a.id, a.hard)
        else:
            code = a.code if a.code is not None else sys.stdin.read()
            ns = {"d": d, "json": json, "next_id": next_id, "find": find, "now_iso": now_iso}
            exec(compile(code, "<tasklist_io exec>", "exec"), ns)
            return ns["d"]

    data = update(path, fn, reorder=not a.no_reorder)
    out = {"path": path, "cmd": a.cmd, "item": res.get("item"), "items": len(data.get("items", []))}
    if a.json_out:
        print(json.dumps(out, ensure_ascii=False))
    else:
        it = res.get("item") or {}
        print("%s  %s%s  （共 %d 項，已寫回）" % (path, a.cmd, (" id=%s" % it.get("id")) if it else "", out["items"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
