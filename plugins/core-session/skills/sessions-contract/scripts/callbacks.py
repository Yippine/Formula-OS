#!/usr/bin/env python3
"""callbacks.py — session-send 結案回報（CallbackLaw，sessions-contract §二十二附；261024 D273.1）

送件方（來源 ACS）把交辦 session-send 進目標 ACS 時，在目標 ACS 登記一筆待回報；
目標 ACS 把該交辦做完（綁定的 task item completed，或呼叫端宣告結案）後，
把「結案回報」以 writer turn 寫回來源 ACS，並一律喚醒來源討論端（開著響鈴、關了 resume／spawn）。
目的：送件方不必常駐輪詢（降低高階模型消耗），回報走檔不走對話（防上下文汙染）。

登記簿：{目標 ACS}/CALLBACKS.json  {"callbacks": [{id, from_acs, writer_turn, item, status, created, ...}]}
  status：pending → done（fire 後記 report_turn／fired）

子命令（皆輸出單一 JSON；寫入類預設 dry-run，--apply 才寫；寫檔 tmp+rename 原子化）：
  register {目標acs} --from {來源acs} --writer-turn {目標側 writer 檔 repo 相對路徑} [--item N] [--auto] [--handoff [--owner ACS]] --apply
      --auto：來源為中心 ACS（hub_kind 非空）才登記，否則 skip（session-send 未下 --callback 時用）
      --handoff（HandoffMark，r15 P7）：登記帶 handoff＋owner（擁有中心 ACS）→ 回報只回 owner；owner＝本 ACS 或空 → 不回報
  link     {acs} --id X --item N --apply           接收方開 task item 後綁定
  due      {acs} [--tasklist auto|PATH] [--all]    該觸發的 pending（綁定 item 已 completed；--all＝呼叫端宣告結案）
  fire     {acs} --id X --from-file F [--live-ccs a,b] [--no-notify] --apply
      回報 → turn-write kind=writer writer=callback-{acs} 寫進來源 ACS → status=done；
      一律喚醒來源 ACS（261024 使用者裁決）：一般 ACS 叫討論端；中心 ACS 叫開發端（261112 HubIntakeRoute）：直呼 notify-run --to …，
      notify 欄＝develop-close 同格式（send→待送鈴，模型 SendMessage；resume／spawn 腳本內做完）
      HubDigestLaw：可入摘要帳的中心回報不寫 turn、不響鈴；須通知的例行子卡回報依已響未讀狀態合併；
      待裁、阻塞、失敗走即時通知；
      --no-digest 強制照舊逐筆寫回＋喚醒
      CallbackWakeLaw：回報含 ⊢ 待裁 行，或引用任一尚未裁決的 D{n}.{k}（含 ⊢ 你 對照行
      「D389.1 → 看 turn 389」；裁決＝來源／回報 ACS turn 檔 verdict 行或 writer「> D… y」原話，同 ReaskGuard）→ 不併帳、照常寫回＋喚醒
      OwnerReport（261106，取代 TakeoverRoute 的 taken_at 條件）：來源為中心 → 回報本 ACS 擁有中心（hub_route：卡檔 ≻ taken_by ≻ repo）；
      本 ACS 是中心、來源是另一中心 → 移交，標 done（handoff）不寫回報
      （接管即接回報；輸出 redirected_from＝原來源）；digest_threshold 已失效（HubDigestLaw 入帳不看筆數 261106）
  pending  {acs}                                    列 pending（交接包／收尾用）
  auto     {acs} --from-file T1 --index N [--rel R] [--no-notify] --apply
      AutoReportLaw（261028）：develop-close 內建呼叫——已回應的交辦（writer 檔編號 < T1）與綁定 item 已完成者自動 fire；
      本 ACS 被中心接管而未回報到該中心 → 補登並回報（任何路徑來的交辦都回報接管中心）
本檔不改 session_views.py，只 import 其函式。
"""
import argparse
import contextlib
import fcntl
import io
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scroll_home  # noqa: E402
import session_views as sv  # noqa: E402
import callback_batch  # noqa: E402

REG_NAME = "CALLBACKS.json"
LOCK_NAME = ".callbacks.lock"
ITEM_DONE = {"completed"}


# ---------------------------------------------------------------- 登記簿 I/O

def _resolve(arg):
    if isinstance(arg, Path):   # 呼叫端已定位 ACS 目錄（卷軸轉送 route 跨 repo 子卡）
        acs_dir, repo, acs = arg, None, arg.name
        if not (acs_dir / "SESSION.md").is_file():
            raise RuntimeError("查無 ACS：%s" % acs_dir)
        return acs_dir, repo, acs
    acs_dir, repo, acs, root = sv.acs_dir_of(arg)
    if not (acs_dir / "SESSION.md").is_file():
        raise RuntimeError("查無 ACS：%s" % acs_dir)
    return acs_dir, repo, acs


def _reg_path(acs_dir):
    return Path(acs_dir) / REG_NAME


def load_reg(acs_dir):
    p = _reg_path(acs_dir)
    if not p.is_file():
        return {"callbacks": []}
    d = json.loads(p.read_text(encoding="utf-8"))
    d.setdefault("callbacks", [])
    return d


def save_reg(acs_dir, data):
    sv.require_acs_dir(acs_dir)
    sv._atomic_write(_reg_path(acs_dir), json.dumps(data, ensure_ascii=False, indent=2) + "\n")


@contextlib.contextmanager
def _locked(acs_dir, apply):
    if not apply:
        yield
        return
    sv.require_acs_dir(acs_dir)   # NoReviveLaw：O_CREAT 前先確認 ACS 在，不重建封存後的作用中目錄
    fd = os.open(str(Path(acs_dir) / LOCK_NAME), os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def _find(data, cid):
    cb = next((c for c in data["callbacks"] if c.get("id") == cid), None)
    if cb is None:
        raise RuntimeError("查無 callback id：%s" % cid)
    return cb


def _next_id(data):
    n = 0
    for c in data["callbacks"]:
        m = re.fullmatch(r"cb(\d+)", str(c.get("id", "")))
        if m:
            n = max(n, int(m.group(1)))
    return "cb%03d" % (n + 1)


def _repo_rel(acs, path):
    """writer 檔路徑 → repo 根相對（.ai-core/sessions/{acs}/...）；已是相對者原樣。"""
    s = str(path)
    key = "/sessions/%s/" % acs
    if os.path.isabs(s) and key in s:
        return ".ai-core" + s[s.index(key):]
    return s


# ---------------------------------------------------------------- TASKLIST（同 session_views.task_progress 找法）

def tasklist_path(acs_dir):
    acs_dir = Path(acs_dir)
    md = (acs_dir / "SESSION.md").read_text(encoding="utf-8")
    m = re.search(r'(?m)^task:\s*"?([^"\n]*)"?\s*$', md)
    task = m.group(1).strip() if m else ""
    if not task:
        return None
    troot = acs_dir.parents[1] / "tasks"
    cands = [troot / task / "TASKLIST.json"] + sorted(troot.glob("archived/*/%s/TASKLIST.json" % task))
    return next((c for c in cands if c.is_file()), None)


def item_status(items, ref):
    """item 參照 → status｜None。比對序：id ≻ index ≻ 1 起算位置（純數字時）。"""
    ref = str(ref)
    for key in ("id", "index"):
        for it in items:
            if it.get(key) is not None and str(it.get(key)) == ref:
                return str(it.get("status", "pending"))
    if ref.isdigit() and 1 <= int(ref) <= len(items):
        return str(items[int(ref) - 1].get("status", "pending"))
    return None


# ---------------------------------------------------------------- 子命令

def register(target, src, writer_turn, item=None, auto=False, apply=False, now=None, handoff=False, owner=None):
    t_dir, _, t_acs = _resolve(target)
    s_dir, _, s_acs = _resolve(src)
    hub = sv.hub_kind(sv.read_session_fm(s_dir))
    out = {"acs": t_acs, "from_acs": src, "source_hub": hub, "apply": bool(apply)}
    if auto and not hub:
        out["result"] = "skip：來源非中心 ACS 且未下 --callback"
        return out
    wt = _repo_rel(t_acs, writer_turn)
    with _locked(t_dir, apply):
        data = load_reg(t_dir)
        dup = next((c for c in data["callbacks"] if c.get("writer_turn") == wt and c.get("from_acs") == src), None)
        if dup:
            out.update(result="exists", callback=dup)
            return out
        cb = {"id": _next_id(data), "from_acs": src, "writer_turn": wt,
              "item": None if item is None else str(item), "status": "pending", "created": sv._tw_now(now)}
        if handoff:   # HandoffMark（r15 P7）：送件當下定擁有中心，回報端不再回原來源
            cb.update(handoff=True, owner=owner)
        out["callback"] = cb
        if not apply:
            out["result"] = "dry-run（加 --apply 寫入 %s）" % REG_NAME
            return out
        data["callbacks"].append(cb)
        save_reg(t_dir, data)
    out["result"] = "registered"
    return out


def link(acs, cid, item, apply=False):
    a_dir, _, a = _resolve(acs)
    with _locked(a_dir, apply):
        data = load_reg(a_dir)
        cb = _find(data, cid)
        if cb.get("status") != "pending":
            return {"acs": a, "result": "skip：%s 已 %s" % (cid, cb.get("status")), "callback": cb}
        old = cb.get("item")
        cb["item"] = str(item)
        out = {"acs": a, "apply": bool(apply), "previous_item": old, "callback": cb}
        if not apply:
            out["result"] = "dry-run（加 --apply 寫入）"
            return out
        save_reg(a_dir, data)
    out["result"] = "linked"
    return out


def due(acs, tasklist="auto", all_=False):
    a_dir, _, a = _resolve(acs)
    pend = [c for c in load_reg(a_dir)["callbacks"] if c.get("status") == "pending"]
    out = {"acs": a, "due": [], "waiting": []}
    if all_:
        out["due"] = [dict(c, reason="結案宣告（--all）") for c in pend]
        return out
    tl = Path(tasklist) if tasklist and tasklist != "auto" else tasklist_path(a_dir)
    items = []
    if tl and Path(tl).is_file():
        items = json.loads(Path(tl).read_text(encoding="utf-8")).get("items") or []
        out["tasklist"] = str(tl)
    else:
        out["tasklist"] = None
    for c in pend:
        if c.get("item") is None:
            out["waiting"].append(dict(c, reason="未綁 item"))
            continue
        st = item_status(items, c["item"])
        if st in ITEM_DONE:
            out["due"].append(dict(c, reason="item %s completed" % c["item"]))
        else:
            out["waiting"].append(dict(c, reason="item %s %s" % (c["item"], st or "查無")))
    return out


def pending(acs):
    a_dir, _, a = _resolve(acs)
    return {"acs": a, "pending": [c for c in load_reg(a_dir)["callbacks"] if c.get("status") == "pending"]}


def taken_by(acs_dir):
    """子 ACS 的接管中心 ACS 與接管時點 → (中心 ACS｜None, taken_at｜None)。
    TakeoverTruthLaw（261115）：中心＝sv.taken_center（hub cards 唯一真相）；taken_at 取 SCROLL.json 快取，快取中心與真相不一致 → None。"""
    try:
        center = sv.taken_center(Path(acs_dir).name)
    except Exception:  # noqa: BLE001
        center = None
    if not center:
        return None, None
    try:
        d = json.loads((scroll_home.home(acs_dir) / "SCROLL.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return center, (d.get("taken_at") or None) if (d.get("taken_by") or d.get("scroll_target")) == center else None


def owner_hub_acs(acs):
    """HubOwnershipLaw（references/hub-ownership.formula.md）：本 ACS 擁有中心的中心 ACS（卡檔 ≻ taken_by ≻ repo，只認 high）；判不出 → None。"""
    import hub_route   # 延遲載入：hub_route 亦 import session_views
    r = hub_route.judge_acs(sv.split_target(acs)[1])
    if r.get("confidence") != "high" or r.get("hub") in (None, hub_route.ASK):
        return None
    hubs = sv.formal_hubs().get(r["hub"]) or []
    return hubs[0] if hubs else None


def handoff_owner(src, target, force=False):
    """HandoffMark（r15 P7）：送件當下判移交 → (handoff, 擁有中心 ACS｜None)。
    目標是中心 → 擁有者＝目標本身；目標是卡 → owner_hub_acs（卡檔 ≻ taken_by ≻ repo）。
    來源是正式中心且擁有中心≠來源中心 → 預設移交；force（--handoff）→ 一律移交。"""
    s_dir, _, _ = _resolve(src)
    s_fm = sv.read_session_fm(s_dir)
    s_hub = sv.hub_name(s_fm) if sv.hub_kind(s_fm) else None
    t_dir, _, t = _resolve(target)
    t_fm = sv.read_session_fm(t_dir)
    if sv.hub_kind(t_fm):
        own, own_hub = t, sv.hub_name(t_fm)
    else:
        own = owner_hub_acs(t)
        own_hub = None
        if own:
            try:
                own_hub = sv.hub_name(sv.read_session_fm(_resolve(own)[0]))
            except RuntimeError:
                own = None
    if force:
        return True, own
    if s_hub and own_hub and own_hub != s_hub:
        return True, own
    return False, None


def report_target(a_dir, cb):
    """回報對象（OwnerReport，261106 dual-hub-feed-flow 225／r15 P3＋P8；取代 TakeoverRoute 的 taken_at 條件）：
      來源非中心 → 照回來源；
      本 ACS 自己是中心、來源是另一中心 → 移交（HandoffNoReport）：回 (None, 來源)，呼叫端標 done 不寫回報；
      其餘（來源是中心）→ 回報本 ACS 的擁有中心（卡檔 ≻ taken_by ≻ repo）；擁有中心≠來源 → (擁有中心, 原來源)。
    → (回報對象 acs｜None, 原來源｜None)"""
    src = cb["from_acs"]
    if cb.get("handoff"):   # HandoffMark（r15 P7）：送件已定擁有中心 → 只回 owner；owner＝本 ACS／空／非中心 → 不回報
        own = cb.get("owner")
        if not own or sv.split_target(own)[1] == Path(a_dir).name:
            return None, src
        try:
            o_dir, _, _ = _resolve(own)
        except RuntimeError:
            return None, src
        return (own, src) if sv.hub_kind(sv.read_session_fm(o_dir)) else (None, src)
    s_dir, _, _ = _resolve(src)
    s_fm = sv.read_session_fm(s_dir)
    if not sv.hub_kind(s_fm):
        return src, None
    s_hub = sv.hub_name(s_fm)   # 臨時中心＝None：不觸發移交，只走擁有中心改道
    a_fm = sv.read_session_fm(a_dir)
    if sv.hub_kind(a_fm):
        mine = sv.hub_name(a_fm)
        return (None, src) if mine and s_hub and mine != s_hub else (src, None)
    try:
        own = owner_hub_acs(Path(a_dir).name)
    except Exception:  # noqa: BLE001 — 判不出歸屬不擋回報
        own = None
    if not own or sv.split_target(own)[1] == sv.split_target(src)[1]:
        return src, None
    try:
        t_dir, _, _ = _resolve(own)
    except RuntimeError:
        return src, None
    if not sv.hub_kind(sv.read_session_fm(t_dir)):
        return src, None
    return own, src


def _notify(src, live=None, to="discuss"):
    """CallbackLaw r02（261024 使用者裁決：回報一律喚醒來源 ACS，不留特例）＝照 develop-close 走 notify-run --to discuss：
    在線未滿→send（待送鈴，模型 SendMessage 後 record）；在線已滿→spawn_retire_old；離線可接續→resume；
    離線不可接續／查無 job→spawn＋退役舊端；10 分鐘去重→skip；跨機→cross_host。resume／spawn 由 session_views 腳本內做完。
    live＝None → session_views 自讀 ~/.claude/sessions pid 檔（同 develop-close 之 live_ccs=""）。→ notify-run 之單一 JSON"""
    ns = argparse.Namespace(config=None, cards=None, acs=src, to=to, from_role="develop",
                            live_ccs=",".join(live) if live else "", card=None, force=False, reason="結案回報")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sv.cmd_notify_run(ns)
    try:
        return json.loads(buf.getvalue().strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"result": "notify-run 輸出無法解析", "raw": buf.getvalue()[-300:]}


def _report_pointer(s_dir, tw):
    """回報檔的 T4 指標＝本卡原始 turn（ReplySrcLaw 補）；乾跑（檔未寫）／推不出 → 中心輪號或 None。"""
    try:
        import sv_pointer as _sp
        return _sp.path_pointer(str(Path(s_dir) / tw["rel"]), s_dir) if tw.get("rel") else None
    except Exception:  # noqa: BLE001 — 顯示層
        return None


def fire(acs, cid, content, apply=False, notify=True, live=None, now=None, digest=True, *,
         batch=None, source_path=None, report_status=None):
    a_dir, _, a = _resolve(acs)
    with _locked(a_dir, apply):
        data = load_reg(a_dir)
        cb = _find(data, cid)
        if cb.get("status") == "done":   # 冪等：已回報不重寫、不重響
            return {"acs": a, "result": "already-done", "callback": cb, "report_turn": cb.get("report_turn")}
        if not (content or "").strip():
            raise RuntimeError("回報內容為空，拒絕 fire")
        src, orig = report_target(a_dir, cb)
        if src is None:   # HandoffNoReport：中心收另一中心移交 → 結果只留本中心，不回報轉出中心
            if not apply:
                return {"acs": a, "from_acs": orig, "result": "dry-run（移交：不回報 %s）" % orig}
            cb.update(status="done", report_turn=None, fired=sv._tw_now(now), handoff=True)
            callback_batch.clear_retry(cb)
            save_reg(a_dir, data)
            return {"acs": a, "from_acs": orig, "apply": True, "result": "handoff", "callback": cb, "notify": None}
        s_dir, _, s_acs = _resolve(src)
        body = callback_batch.report_body(a, cid, cb, content)
        writer = "callback-%s" % sv.split_target(a)[1]
        batch = digest if batch is None else batch
        body, child_report, work_id, wake_refs, to_digest = callback_batch.prepare_report(
            a_dir, s_dir, cb, body, digest, batch, notify, source_path, report_status)
        if to_digest:
            return callback_batch.digest_report(s_dir, s_acs, a, src, orig, cb, body, cid, apply, now,
                                                lambda: save_reg(a_dir, data))
        retry = callback_batch.report_payload(content, source_path, report_status, digest, batch)
        tw = callback_batch.write_report(s_dir, writer, body, apply, now, child_report, cb, retry,
                                         lambda: save_reg(a_dir, data))
        report = ".ai-core/sessions/%s/%s" % (s_acs, tw["rel"])
        out = {"acs": a, "from_acs": src, "apply": bool(apply), "report_turn": report, "index": tw["index"],
               "pointer": _report_pointer(s_dir, tw)}
        if orig:
            out["redirected_from"] = orig
        if not apply:
            out["result"] = "dry-run（預定 %s；加 --apply 寫入並標 done）" % report
            return out
        cb.update(status="done", report_turn=report, fired=sv._tw_now(now))
        callback_batch.clear_retry(cb)
        save_reg(a_dir, data)
    out["callback"] = cb
    if wake_refs:
        out["wake_refs"] = wake_refs   # 388 ④：因引用未裁決編號而不併帳
    if notify:
        callback_batch.notify_report(out, s_dir, src, tw["rel"], work_id, live, now, _notify)
    out["result"] = "fired"
    return out


def _update_pending(a_dir, cid, edit):
    with _locked(a_dir, True):
        data = load_reg(a_dir)
        cb = _find(data, cid)
        if cb.get("status") == "pending":
            result = edit(cb)
            save_reg(a_dir, data)
            return result


def _mark_done(a_dir, cid, report_turn, now=None, stale=False):
    _update_pending(a_dir, cid, lambda cb: cb.update(
        status="done", report_turn=report_turn, fired=sv._tw_now(now), **{"stale" if stale else "merged": True}))


def _report_guard(a_dir, c, payload, apply, out):
    def remember(error):
        if apply:
            return _update_pending(a_dir, c["id"], lambda cb: callback_batch.record_failure(
                cb, payload, error, bool(c.get("report_retry"))))

    return callback_batch.report_errors(out, c, remember)


WRITER_IDX_RE = re.compile(r"(?:^|/)(\d{3,})-writer")


def _writer_index(wt):
    m = WRITER_IDX_RE.search(str(wt or ""))
    return int(m.group(1)) if m else None


def auto_report(acs, t1_text, t1_index, t1_rel=None, apply=False, live=None, now=None, notify=True, *,
                report_status=None, source_path=None):
    """AutoReportLaw：依登記回報本輪交辦／已完成 item，並補報接管中心。前輪重試獨立送達。"""
    a_dir, _, a = _resolve(acs)
    is_hub = bool(sv.hub_kind(sv.read_session_fm(a_dir)))   # 中心收他中心交辦：①照報，②不適用
    head = "（自動結案回報：%s 開發端 T1 第 %03d 輪%s）\n" % (a, t1_index, "，%s" % t1_rel if t1_rel else "")
    body = head + (t1_text or "")
    out, reached = [], set()
    pend = [c for c in load_reg(a_dir)["callbacks"] if c.get("status") == "pending"]
    items, first = None, {}
    if t1_rel:
        source_path = callback_batch.source_path_in(a_dir, t1_rel)
    prev = callback_batch.prev_t1(a_dir, t1_index)
    for c in pend:
        if sv.split_target(c.get("from_acs") or "")[1] == a_dir.name:
            continue   # 自己交辦給自己不回報
        retry = c.get("report_retry")
        if retry:
            with _report_guard(a_dir, c, retry, apply, out):
                out.append(fire(acs, c["id"], apply=apply, notify=notify, live=live, now=now, **retry))
            continue
        if c.get("item") is None:
            wi = _writer_index(c.get("writer_turn"))
            if wi is not None and wi <= prev:
                if apply:
                    _mark_done(a_dir, c["id"], None, now, stale=True)
                continue
            ok = wi is not None and wi < t1_index
        else:
            if items is None:
                items = callback_batch.load_task_items(a_dir, tasklist_path, out)
            ok = item_status(items, c["item"]) in ITEM_DONE
        if not ok:
            continue
        payload = callback_batch.report_payload(body, source_path, report_status, _writer_index(c.get("writer_turn")) is None)
        with _report_guard(a_dir, c, payload, apply, out):
            tgt = report_target(a_dir, c)[0]
            key = sv.split_target(tgt)[1] if tgt else None
            if key in first:
                if apply:
                    _mark_done(a_dir, c["id"], first[key], now)
                continue
            if not key:   # 移交不列入本輪回報中心。
                out.append(fire(acs, c["id"], apply=apply, notify=notify, live=live, now=now, **payload))
                continue
            reached.add(key)   # 本輪投遞已嘗試，失敗則留原稿重試，接管補報不重複登記。
            r = fire(acs, c["id"], apply=apply, notify=notify, live=live, now=now, **payload)
            out.append(r)
            first[key] = r.get("report_turn")
            reached.add(sv.split_target(r.get("from_acs") or c["from_acs"])[1])
    _report_takeover(acs, a_dir, a, is_hub, reached, body, t1_index, t1_rel, source_path,
                     out, apply, notify, live, now, report_status)
    return out


def _report_takeover(acs, a_dir, a, is_hub, reached, body, t1_index, t1_rel, source_path,
                     out, apply, notify, live, now, report_status):
    tb, _ = (None, None) if is_hub else taken_by(a_dir)
    if tb and sv.split_target(tb)[1] not in reached:
        try:
            h_dir, _, h = _resolve(tb)
            tb_hub = bool(sv.hub_kind(sv.read_session_fm(h_dir)))
        except RuntimeError:
            tb_hub = False
        if tb_hub:
            wt = t1_rel or "turns/develop/%03d-ai.md" % t1_index
            reg = register(acs, tb, wt, apply=apply, now=now)
            cb = reg.get("callback") or {}
            if reg.get("result") in ("registered", "exists"):
                if cb.get("status") != "pending" or cb.get("report_retry"):
                    return
                payload = callback_batch.report_payload(body, source_path, report_status, True)
                with _report_guard(a_dir, cb, payload, apply, out):
                    out.append(fire(acs, cb["id"], apply=apply, notify=notify, live=live, now=now, **payload))
            elif not apply:
                out.append({"acs": a, "from_acs": tb, "result": "dry-run（將補登並回報接管中心）"})


# ---------------------------------------------------------------- CLI

def build_parser():
    ap = argparse.ArgumentParser(description="session-send 結案回報（CallbackLaw）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("register"); p.add_argument("acs"); p.add_argument("--from", dest="src", required=True)
    p.add_argument("--writer-turn", required=True); p.add_argument("--item")
    p.add_argument("--auto", action="store_true", help="來源為中心 ACS 才登記（未下 --callback 時）")
    p.add_argument("--handoff", action="store_true", help="移交：回報只回 --owner（擁有中心）")
    p.add_argument("--owner")
    p.add_argument("--apply", action="store_true")
    p = sub.add_parser("link"); p.add_argument("acs"); p.add_argument("--id", required=True)
    p.add_argument("--item", required=True); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("due"); p.add_argument("acs"); p.add_argument("--tasklist", default="auto")
    p.add_argument("--all", action="store_true", help="呼叫端宣告結案（task／ACS 封存、使用者驗收通過）")
    p = sub.add_parser("fire"); p.add_argument("acs"); p.add_argument("--id", required=True)
    p.add_argument("--from-file", required=True); p.add_argument("--live-ccs")
    p.add_argument("--no-notify", action="store_true"); p.add_argument("--apply", action="store_true")
    p.add_argument("--no-digest", action="store_true", help="HubDigestLaw 例外：中心來源也逐筆寫回＋喚醒")
    p = sub.add_parser("pending"); p.add_argument("acs")
    p = sub.add_parser("auto"); p.add_argument("acs"); p.add_argument("--from-file", required=True)
    p.add_argument("--index", type=int, required=True); p.add_argument("--rel")
    p.add_argument("--no-notify", action="store_true"); p.add_argument("--apply", action="store_true")
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    try:
        return _main(a)
    finally:
        sv.prod_trail_flush()   # CommitTimingLaw：只清登記簿，不 commit


def _main(a):
    if getattr(a, "apply", False) and getattr(a, "acs", None):
        try:
            sv.prod_touch(sv.acs_dir_of(a.acs)[0])
        except Exception:  # noqa: BLE001
            pass
    try:
        if a.cmd == "register":
            out = register(a.acs, a.src, a.writer_turn, a.item, a.auto, a.apply, handoff=a.handoff, owner=a.owner)
        elif a.cmd == "link":
            out = link(a.acs, a.id, a.item, a.apply)
        elif a.cmd == "due":
            out = due(a.acs, a.tasklist, a.all)
        elif a.cmd == "fire":
            src = sys.stdin.read() if a.from_file == "-" else Path(a.from_file).read_text(encoding="utf-8")
            live = [x for x in a.live_ccs.split(",") if x] if a.live_ccs else None
            out = fire(a.acs, a.id, src, a.apply, not a.no_notify, live, digest=not a.no_digest,
                       source_path=Path(a.from_file).resolve() if a.from_file != "-" else None)
        elif a.cmd == "auto":
            src = sys.stdin.read() if a.from_file == "-" else Path(a.from_file).read_text(encoding="utf-8")
            out = {"acs": a.acs, "reports": auto_report(a.acs, src, a.index, a.rel, a.apply, notify=not a.no_notify,
                                                        source_path=Path(a.from_file).resolve() if a.from_file != "-" else None)}
        else:
            out = pending(a.acs)
    except (RuntimeError, ValueError, OSError) as e:
        print(json.dumps({"result": "錯誤：%s" % e}, ensure_ascii=False))
        return 1
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    import host_seat
    host_seat.adopt()
    sys.exit(main())
