"""sv_modes.py — session_views 拆分模組：HubMode／ProdMode／SpawnCmd／RenameAdapter／基本指令（逐字搬自 session_views.py 原第 1039–1513 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import json
import os
import re
import subprocess
import sys
import time

from sv_config import PP, state_paths  # noqa: E402  PersonaPorts（r4 §十三 P0）
from pathlib import Path


# ---------------------------------------------------------------- HubMode（261019 D139.2：hub 版 skill＋每輪提示＋重開帶對 skill）

def hub_kind(fm):
    """hub: true／hub: {中心名}（I19 多中心）→ formal；hub_temp: true → temp；否則 None（D139.2）。"""
    if hub_name(fm):
        return "formal"
    if fm.get("hub_temp") is True:
        return "temp"
    return None


def role_entry(role, acs_ref, acs_dir=None):
    """進場指令：中心（正式／臨時）→ /session-hub-{role}，否則 /session-{role}（自動重開不掉職責）。"""
    kind = mode = None
    try:
        fm = read_session_fm(acs_dir or acs_dir_of(acs_ref)[0])
        kind, mode = hub_kind(fm), str(fm.get("mode") or "")
    except Exception:  # noqa: BLE001 — 讀不到 SESSION.md 就退回一般版
        pass
    return "/session-%s%s %s" % ("hub-" if kind else ("prod-" if mode == "prod" else ""), role, acs_ref)


def hub_temp_set(acs_dir, on, apply=False, now=None):
    """臨時中心開關：on → hub_temp: true＋hub_temp_since；off → hub_temp: false＋hub_temp_until（留痕，不刪鍵）。
    正式中心（hub: true）不經此開關；mode: prod 的 ACS 拒絕（hub ⊥ prod，D139 護欄）。"""
    from session_locks import session_lock
    with session_lock(acs_dir, apply):
        fm = read_session_fm(acs_dir)
        kind = hub_kind(fm)
        out = {"acs": Path(acs_dir).name, "before": kind, "apply": bool(apply)}
        if kind == "formal":
            out.update(result="noop", note="正式中心（hub: true），不需也不可設臨時中心；換中心只能使用者親改 hub 欄位")
            return out
        if on and str(fm.get("mode") or "") == "prod":
            out.update(result="refused", note="此 ACS 為 prod 模式，hub 與 prod 不混用；請另開 ACS 當臨時中心")
            return out
        if on == (kind == "temp"):
            out.update(result="noop", after=kind)
            return out
        mp, md, m = _fm_split(acs_dir)
        fm2 = _fm_set_scalar(m.group(0), "hub_temp", "@")   # 先占位再換成 YAML 布林（_fm_set_scalar 恆加引號）
        fm2 = fm2.replace('hub_temp: "@"', "hub_temp: %s" % ("true" if on else "false"), 1)
        fm2 = _fm_set_scalar(fm2, "hub_temp_since" if on else "hub_temp_until", _tw_now(now))
        if apply:
            _atomic_write(mp, fm2 + md[m.end():])
            with open(Path(acs_dir) / HUB_TEMP_LOG, "a", encoding="utf-8") as f:   # 261019 007：多次進出逐筆留存（frontmatter 只留最近一組）
                f.write(json.dumps({"ts": _tw_now(now), "op": "on" if on else "off"}, ensure_ascii=False) + "\n")
        out.update(result="ok", after="temp" if on else None)
        return out


HUB_TEMP_LOG = ".hub-temp.jsonl"
_FORMAL_HUBS = {}


def formal_hubs(ai_core=None):
    """同一行程內以 PersonaPorts 的資料指紋驗證正式中心快取。"""
    base = Path(ai_core or ai_core_dir()).resolve()
    fingerprint = PP.formal_hubs_fingerprint(base)
    hit = _FORMAL_HUBS.get(base)
    if hit is None or hit[0] != fingerprint:
        hit = _FORMAL_HUBS[base] = (fingerprint, PP.formal_hubs_scan(base))
    return {hub: list(acss) for hub, acss in hit[1].items()}


def _enter_hub(acs_dir, hub, apply, now=None):
    """進場共用：--hub（session-hub-*）→ 非正式中心自動設臨時中心；回傳 {kind, temp_set?}。一般版進場也回報 kind 供提示。"""
    res = {}
    if hub:
        r = hub_temp_set(acs_dir, True, apply=apply, now=now)
        res["temp_set"] = r["result"]
        if r.get("note"):
            res["note"] = r["note"]
        if not apply and r["result"] == "ok":
            res["kind"] = "temp"
            return res
    res["kind"] = hub_kind(read_session_fm(acs_dir))
    if res["kind"] == "formal":
        mine = hub_name(read_session_fm(acs_dir))
        dup = {h: a for h, a in formal_hubs(Path(acs_dir).parent.parent).items() if len(a) > 1 and h == mine}   # 只警告本 ACS 所屬中心名
        if dup:
            res["multi_formal"] = dup
            res["note"] = "同一中心名只能有一個 ACS（每位使用者跨所有 repo），重複：%s；請親改多餘者的 hub 欄位" % "；".join(
                "%s＝%s" % (h, "、".join(a)) for h, a in dup.items())
    if res["kind"] and _git_branch(acs_dir) == "prod":   # 261019 prod 卡對齊：中心廣播＋prod 推例外檔恐把無關 tasks/sessions 帶上客戶可見遠端
        res["prod_conflict"] = True
        res["note"] = "中心 ACS 所在 repo 正在 prod 分支：中心職責暫停（不派送／不廣播），請切回非 prod 分支或改用他 repo 的中心"
    return res


def _git_branch(path):
    try:
        r = subprocess.run(["git", "-C", str(path), "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


# ---------------------------------------------------------------- ProdMode（261021 prod 卡 I8；SSOT＝prod-mode/references/prod-mode.formula.md）
PROD_SHARE = Path(__file__).resolve().parents[2] / "prod-mode" / "scripts" / "prod_share.py"
HOST_LABEL = {"dev": "開發機", "prod": "正式機", None: "未登記主機"}
_PS = []


def _ps():
    if not _PS:
        import importlib.util
        spec = importlib.util.spec_from_file_location("prod_share", PROD_SHARE)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _PS.append(m)
    return _PS[0]


def prod_ctx(acs_dir):
    """ACS 所在 repo 在 prod 分支 → {repo, auto, host_role, host, label, acs_mode}；否則 None（判定只看分支，r03）。"""
    if not PROD_SHARE.is_file() or _git_branch(acs_dir) != "prod":
        return None
    import socket
    ps = _ps()
    repo = ps.repo_root(acs_dir)
    role, _ = ps.host_role(repo)
    return {"repo": str(repo), "auto": ps.prod_auto(repo), "host_role": role, "host": socket.gethostname(),
            "label": HOST_LABEL.get(role, HOST_LABEL[None]), "acs_mode": str(read_session_fm(acs_dir).get("mode") or "") or None}


def prod_mark(acs_dir, value, role=None, apply=False):
    """SESSION.md mode: prod｜normal（一般版首次問一次後記住，D5.1）；role → {role}_host←本機（SeatHost）。"""
    from session_locks import session_lock
    with session_lock(acs_dir, apply):
        import socket
        mp, md, m = _fm_split(acs_dir)
        fm2 = _fm_set_scalar(m.group(0), "mode", value)
        if role and value == "prod":
            fm2 = _fm_set_scalar(fm2, "%s_host" % role, socket.gethostname())
        if apply and fm2 != m.group(0):
            _atomic_write(mp, fm2 + md[m.end():])
        return fm2 != m.group(0)


# ProdTrailLaw（261110 prod 卡 turn 018）：turn_write 的 post 同步只收「落檔當下」的 ACS；
# 同程序之後才寫的中繼檔（CALLBACKS.json／.notify-*／SCROLL*）原本留在開發機未推 → 正式機拿不到回報登記。
# → 程序結束前對本程序碰過的 prod ACS 再跑一次 post（只 commit＋push 該 ACS；無異動＝noop 不推）。
# 登記簿掛 sys.modules：session_views 以 __main__ 執行時 callbacks／scroll 另 import 一份模組，需共用同一份。
import types as _types  # noqa: E402
_PROD_TRAIL = sys.modules.setdefault("_aicore_prod_trail", _types.SimpleNamespace(acs={}))


def prod_touch(acs_dir, pc=None):
    """登記 prod 模式 ACS 待程序結束補同步；pc 缺省自行偵測（非 prod／偵測失敗 → 不登記）。→ bool"""
    key = str(Path(acs_dir).resolve())
    if key in _PROD_TRAIL.acs or (pc is None and key in _PROD_TRAIL.__dict__.setdefault("no", set())):
        return key in _PROD_TRAIL.acs   # 同程序重複呼叫（卷軸每次存檔）不重跑 git 偵測
    try:
        if pc is None:
            pc = prod_ctx(Path(acs_dir))
            if not pc or pc.get("acs_mode") != "prod":
                _PROD_TRAIL.no.add(key)
        if not pc or pc.get("acs_mode") != "prod":
            return False
        _PROD_TRAIL.acs[str(Path(acs_dir).resolve())] = pc["repo"]
        return True
    except Exception:  # noqa: BLE001 — 偵測失敗不擋主流程
        return False


_PF = []


def _pf():
    """prod_final.py（FinalSyncLaw 261113）模組。"""
    if not _PF:
        import importlib.util
        spec = importlib.util.spec_from_file_location("prod_final", PROD_SHARE.with_name("prod_final.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _PF.append(m)
    return _PF[0]


def _bound_mode(ccs):
    """本窗的 ACS 與提供綁定的 session-mode 路徑。"""
    if not ccs:
        return None
    try:
        paths = state_paths().project_mode_candidates(ccs)
        candidate = next((path for path in paths if path.is_file()), None)
        if candidate:
            acs = json.loads(candidate.read_text(encoding="utf-8")).get("acs_session_id")
            if acs:
                return acs, candidate
    except (OSError, ValueError):
        pass
    return None


def _bound_acs_of(ccs):
    mode = _bound_mode(ccs)
    return mode[0] if mode else None


def prod_final_sync(ccs, acs_dir=None, apply=True):
    """CommitTimingLaw（261116，取代 FinalSyncLaw 每輪收工提交）：prod 卡唯一 commit＋push 出口＝`prod-sync`，
    只在 /session-next、/task-next、開發機交接、使用者指定時呼叫 → 本卡＋同 repo 其他 prod 卡一次 commit（未推則 amend）＋push；
    無異動無待推＝noop（不 fetch）。非 prod／未綁定 → None。失敗只記內部帳 handoff-issues.ndjson。"""
    if not apply:
        return None
    try:
        if acs_dir is None:
            mode = _bound_mode(ccs)
            if mode:
                name, mode_path = mode
                workspace = mode_path.parent.parent.parent
                if mode_path.parent == state_paths().worktree_state(workspace):
                    root = workspace
                else:
                    root = state_paths().project_root() or Path.cwd()
                acs_dir = root / ".ai-core" / "sessions" / name
        pc = prod_ctx(acs_dir) if acs_dir and Path(acs_dir).is_dir() else None
        if not pc or pc["acs_mode"] != "prod":
            return None
        r = _pf().final_sync(_ps(), Path(pc["repo"]), acs_dir)
    except Exception as e:  # noqa: BLE001 — 收尾不擋
        r = {"result": "錯誤", "note": str(e)[:300]}
    if r.get("result") not in ("ok", "noop", "skip"):
        _handoff_issue_log(acs_dir, None, r)
    elif r.get("pushed"):
        _pf().mark_pushed(_ps(), Path(pc["repo"]), acs_dir)   # PushLastLaw：同輪 develop-close 收尾再 settle
    _PROD_TRAIL.acs.pop(str(Path(acs_dir).resolve()), None) if acs_dir else None
    return r


def prod_settle(acs_dir):
    """PushLastLaw（261125）：develop-close 最後一步；本輪推過 → 把推送後才寫的 T1／回報狀態檔再收一次並推 → 結果｜None。"""
    try:
        pc = prod_ctx(acs_dir) if acs_dir and Path(acs_dir).is_dir() else None
        if not pc or pc["acs_mode"] != "prod":
            return None
        r = _pf().settle(_ps(), Path(pc["repo"]), acs_dir)
    except Exception as e:  # noqa: BLE001 — 收尾不擋
        r = {"result": "錯誤", "note": str(e)[:300]}
    if r and r.get("result") not in ("ok", "noop", "skip"):
        _handoff_issue_log(acs_dir, None, r)
    return r


def prod_trail_flush(stream=None):
    """CommitTimingLaw：程序結束不再補 commit＋push（原 ProdTrailLaw 每次送件／回報／卷軸寫完即推，
    兩卡輪流致 80 秒 3 筆）。只清空登記簿；中繼檔留在工作樹，等該 repo 任一 prod 卡 `prod-sync` 時一併收（final_sync 含同 repo 他 prod 卡）。
    → 恆 []（保留介面給既有呼叫端）。"""
    _PROD_TRAIL.acs = {}
    return []


SYNC_REASONS = ("next", "task-next", "handoff", "user")
SYNC_COOLDOWN_MIN = 30


def _recent_pushed_sync(repo):
    """CommitTimingLaw v2（261116 晚間實測：開發端把每次跨機送件都當交接，13 分鐘 9 筆）：
    最近一筆同步 commit 已推且距今 < SYNC_COOLDOWN_MIN 分 → 分鐘數｜None。"""
    ps = _ps()
    line = ps.git(repo, "log", "-1", "--grep=^update: sync session ", "--format=%H %ct", check=False) or ""
    if not line:
        return None
    sha, ct = line.split()
    age = (time.time() - int(ct)) / 60
    pushed = ps._run(["git", "-C", str(repo), "merge-base", "--is-ancestor", sha, "origin/%s" % ps.PROD],
                     env=ps.GIT_ENV).returncode == 0
    return round(age, 1) if pushed and age < SYNC_COOLDOWN_MIN else None


def cmd_prod_sync(args):
    """prod-sync {acs} --reason next|task-next|handoff|user：CommitTimingLaw 唯一提交入口。
    next＝/session-next 收尾；task-next＝/task-next 結項；handoff＝使用者要換到另一台機器；user＝使用者本輪原話要求推。
    跨機送件／回報／寫 turn 都不是交接，不得呼叫。task-next／handoff 在上一筆同步 commit 推出後 30 分鐘內 → deferred（留到下次）。"""
    acs = args.acs or _bound_acs_of(os.environ.get("CLAUDE_CODE_SESSION_ID", ""))
    if not acs:
        print(json.dumps({"result": "skip", "note": "未指定 ACS 且本窗未綁定"}, ensure_ascii=False))
        return 0
    if not getattr(args, "reason", None):
        print(json.dumps({"result": "refused", "note": "須帶 --reason next|task-next|handoff|user；跨機送件、回報、寫 turn 都不是交接，不要 prod-sync"}, ensure_ascii=False))
        return 2
    acs_dir = acs_dir_of(acs)[0]
    pc = prod_ctx(acs_dir) if Path(acs_dir).is_dir() else None
    if not args.apply:
        print(json.dumps({"result": "dry-run", "prod": bool(pc and pc["acs_mode"] == "prod")}, ensure_ascii=False))
        return 0
    if pc and pc["acs_mode"] == "prod" and args.reason in ("task-next", "handoff"):
        age = _recent_pushed_sync(Path(pc["repo"]))
        if age is not None:
            print(json.dumps({"result": "deferred", "note": "上一筆同步 commit %s 分鐘前已推；本次留到下次 /session-next 或你要求時一起推" % age},
                             ensure_ascii=False))
            return 0
    r = prod_final_sync(None, Path(acs_dir), apply=True)
    print(json.dumps(r if r is not None else {"result": "skip", "note": "非 prod 模式 ACS"}, ensure_ascii=False))
    return 0


def _enter_prod(acs_dir, acs, role, prod, apply):
    """進場共用：--prod（session-prod-*）→ BranchGuard→pull→mode: prod＋{role}_host→本 ACS 進例外清單；
    一般版在 prod 分支 → mode 已記 prod 照套／normal 不套／未記且 auto → ask（問一次，prod-mark 記住）。"""
    ctx = prod_ctx(acs_dir)
    if prod and not ctx:
        return {"result": "ProdBranchGuard", "note": "所在 repo 不在 prod 分支：在 dev 先 /prod-mode on，已有 prod 則 git switch prod"}
    if not ctx:
        return None
    res = dict(ctx)
    res["ask_host"] = ctx["host_role"] is None
    if prod or ctx["acs_mode"] == "prod":
        res["applies"] = True
        if apply:
            ps = _ps()
            sync = ps.cmd_turn_sync(Path(ctx["repo"]), acs_dir, "pre", True)
            res["pull"] = sync.get("result")
            # EnterCommitLaw：本卡異動 commit＋push；別卡未提交檔不收、列給 T1 回報
            res["enter_sync"] = {k: sync[k] for k in ("committed", "pushed", "how", "reason", "note", "foreign",
                                                      "foreign_count", "foreign_note", "scope_note", "related", "related_filled") if sync.get(k)}
            res["marked"] = prod_mark(acs_dir, "prod", role, apply=True)
            res["share_add"] = ps.cmd_add(Path(ctx["repo"]), "session", acs, "prod 模式 ACS（session-prod 進場自動加入）", None, True)["result"]
        if not prod:
            res["note"] = "此 ACS 已記為 prod 模式：已自動套 prod 規則；下次請用 /session-prod-%s" % role
    elif ctx["acs_mode"] == "normal" or not ctx["auto"]:
        res["applies"] = False
    else:
        res["applies"] = None
        res["ask"] = ("目前在 prod 分支（prod 模式）。這個 ACS 要以 prod 模式進場嗎？（推薦：是）→ 答後執行 "
                      "session_views.py prod-mark %s prod|normal --role %s --apply" % (acs, role))
    return res


def prod_tag(content, label):
    """T1 首行標頭補 |prod·{開發機|正式機}（D5.1：每輪都標）；已有 prod· 則不動。"""
    head, sep, rest = content.partition("\n")
    if "prod·" in head:
        return content
    head = re.sub(r"^(⟨develop\|[^|⟩\s]+\|[0-9a-f]{8})((?:\|[^⟩]*)?)⟩", lambda m: "%s%s|prod·%s⟩" % (m.group(1), m.group(2), label), head, count=1)
    return head + sep + rest


def prod_cross(acs_dir, to, ref, *, step=None):
    """CrossNotify（P1/P3）：prod 模式 ACS 且對端登記主機≠本機 → 回 T1 末行（不響鈴、不 spawn、不 resume）；否則 None。"""
    import socket
    try:
        fm = read_session_fm(acs_dir)
    except Exception:  # noqa: BLE001
        if step is not None:
            step.update(status="error", reason="讀取 ACS 資料失敗")
        return None
    th = fm.get("%s_host" % to)
    if str(fm.get("mode") or "") != "prod" or not th or str(th) == socket.gethostname():
        return None
    role = None
    try:
        ps = _ps()
        role = ((ps.config(ps.repo_root(acs_dir)) or {}).get("hosts") or {}).get(str(th))
    except Exception:  # noqa: BLE001
        if step is not None:
            step.update(status="error", reason="讀取主機設定失敗，沿用預設跨機提示")
    return {"host": str(th), "label": HOST_LABEL.get(role, "另一台"),
            "line": "⊢ 你: 到%s（%s）執行 /session-prod-%s %s（已推上 prod；會自動 pull 後讀最新 turn）" % (
                HOST_LABEL.get(role, "另一台"), th, to, ref)}


def _takeover_said(acs_dir, label):
    """未消費的開發端交辦（INBOX.marker idx＞offset）原文含「{本機標籤}…接手」或「本機接手」→ 該行；否則 None。"""
    d = Path(acs_dir)
    try:
        off = int((d / ".session-check-offset").read_text().strip() or 0)
    except (OSError, ValueError):
        off = 0
    pat = re.compile(r"(?:%s|本機|這台).{0,6}接手|接手.{0,4}(?:%s|本機|這台)" % (re.escape(label), re.escape(label)))
    try:
        rows = (d / "INBOX.marker").read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    pending = __import__("inbox_claims").pending(d)
    for ln in reversed(rows):
        rel = (ln.split("\t") or [""])[-1]
        m = re.match(r"(\d+)-", os.path.basename(rel))
        if not m or (int(m.group(1)) <= off if pending is None else rel not in pending):
            continue
        for p in (d / rel, d / "turns" / "discuss" / os.path.basename(rel)):
            try:
                hit = pat.search(p.read_text(encoding="utf-8"))
            except OSError:
                continue
            if hit:
                return hit.group(0)
            break
    return None


def prod_takeover(acs_dir, to, takeover=False):
    """TakeoverLaw：prod ACS 對端登記在另一台，但使用者明示「本機接手」
    （--takeover，或未消費交辦原文含「{本機標籤}接手」，僅 to=develop 自動偵測）→ 不走 cross_host，改本機響鈴／開窗；
    回 {from, to, by}，notify_run 執行時寫回 {to}_host←本機。非 prod／同機／無明示 → None。"""
    import socket
    try:
        fm = read_session_fm(acs_dir)
    except Exception:  # noqa: BLE001
        return None
    th, me = fm.get("%s_host" % to), socket.gethostname()
    if str(fm.get("mode") or "") != "prod" or not th or str(th) == me:
        return None
    by = "flag" if takeover else None
    if not by and to == "develop":
        role = None
        try:
            ps = _ps()
            role, _ = ps.host_role(ps.repo_root(acs_dir))
        except Exception:  # noqa: BLE001
            pass
        said = _takeover_said(acs_dir, HOST_LABEL.get(role) if role else "本機")
        by = ("said:%s" % said) if said else None
    return {"from": str(th), "to": me, "by": by} if by else None


def seat_host(acs_dir, role, host=None):
    """{role}_host←host（預設本機）；有變更回 True。"""
    from session_locks import session_lock
    with session_lock(acs_dir, True):
        import socket
        mp, md, m = _fm_split(acs_dir)
        fm2 = _fm_set_scalar(m.group(0), "%s_host" % role, host or socket.gethostname())
        if fm2 != m.group(0):
            _atomic_write(mp, fm2 + md[m.end():])
            return True
        return False


def prod_handoff_line(acs_dir, out=None):
    """HandoffCleanLaw＋GateSelfLaw（使用者回饋）：
    prod 模式 ACS 交棒前 → prod_share.cmd_handoff（本卡＋其他 prod 卡狀態檔 commit → pull → push；git 鎖已在 prod_share 退避重試）；
    結果寫 out["prod_handoff"]。機械閘（未提交檔／同步失敗）屬開發端自己的事：恆回 None（T1 不加「⊢ 你」），
    未乾淨者 out["prod_handoff"]["self_fix"]＝給開發端的處理指示，並記內部帳 .claude/state/handoff-issues.ndjson。"""
    pc = None
    try:
        pc = prod_ctx(acs_dir)
        if not pc or pc["acs_mode"] != "prod":
            return None
        r = _ps().cmd_handoff(Path(pc["repo"]), acs_dir, True)
        _PROD_TRAIL.acs.pop(str(Path(acs_dir).resolve()), None)   # 已收，程序結束不再重跑
    except Exception as e:  # noqa: BLE001 — 失敗不擋收尾，改記內部帳由開發端處理
        r = {"result": "錯誤", "note": str(e)[:300]}
    if r.get("result") not in ("clean", "skip"):
        if r.get("result") == "dirty":
            r["self_fix"] = ("交棒前仍有 %d 個未提交檔（例：%s）：本窗改的 /git-commit 後 git push origin prod；"
                             "runtime／快取檔改補 .gitignore（gitignore-sync）；他卡檔不動" % (r["left_count"], "、".join(r["left"][:3])))
        else:
            r["self_fix"] = "交棒前同步未完成（%s：%s）：開發端排查後重跑 prod_share.py handoff" % (
                r.get("result"), (r.get("note") or r.get("reason") or "")[:120])
        _handoff_issue_log(acs_dir, (pc or {}).get("repo"), r)
    if out is not None:
        out["prod_handoff"] = r
    return None


def _handoff_issue_log(acs_dir, repo, r):
    """GateSelfLaw 內部帳：只追加，不進任何使用者可見處；寫失敗靜默。"""
    try:
        import datetime
        base = Path(repo) if repo else Path(acs_dir).resolve().parents[2]
        p = state_paths().worktree_state(base) / "handoff-issues.ndjson"
        p.parent.mkdir(parents=True, exist_ok=True)
        rec = {"ts": datetime.datetime.now().isoformat(timespec="seconds"), "acs": Path(acs_dir).name,
               "result": r.get("result"), "self_fix": r.get("self_fix"), "left": (r.get("left") or [])[:5]}
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


def cmd_prod_mark(args):
    try:
        acs_dir, _, _, _ = acs_dir_of(args.acs)
        return _emit({"acs": args.acs, "mode": args.value, "changed": prod_mark(acs_dir, args.value, args.role, args.apply),
                      "apply": bool(args.apply), "result": "ok"})
    except (RuntimeError, OSError) as e:
        print("錯誤：%s" % e)
        return 2


def cmd_prod_ctx(args):
    acs_dir, repo, acs, _ = acs_dir_of(args.acs)
    ref = ("%s:%s" % (repo, acs)) if repo else acs
    return _emit({"acs": acs, "prod": prod_ctx(acs_dir), "cross": prod_cross(acs_dir, args.to, ref) if args.to else None})


def cmd_hub_temp(args):
    try:
        acs_dir, _, _, _ = acs_dir_of(args.acs)
        if args.op == "status":
            return _emit({"acs": args.acs, "hub": hub_kind(read_session_fm(acs_dir)), "result": "ok"})
        return _emit(hub_temp_set(acs_dir, args.op == "on", apply=args.apply))
    except (RuntimeError, OSError) as e:
        print("錯誤：%s" % e)
        return 2


# ---------------------------------------------------------------- SpawnCmd

def build_spawn_cmd(cfg, card, role, no, model=None, status=None, prompt=None, acs=None, effort=None, switch_binding=None):
    if switch_binding and switch_binding.get("bound"):
        model = model or switch_binding.get("shell_model") or "sonnet"
        effort = effort or switch_binding.get("shell_effort") or "low"
    model = model or role_models(cfg, role, acs, shell=switch_binding is None)[0]
    letter = model_letter_of(cfg, model)
    effort = role_effort(cfg, role, acs, shell=switch_binding is None, override=effort)
    if not letter:
        raise ValueError("model_letter 查無 %s" % model)
    if status:
        parse_status(status)
    if prompt is None:
        if not acs:
            raise ValueError("缺 --prompt 時需 --acs（預設 /session-%s {acs}）" % role)
        prompt = role_entry(role, acs)
    name ="%s | %s | %s" % (no, letter, card) + (" | %s" % status if status else "")
    return ["claude", "--bg", *permission_args(cfg), *role_tool_args(role), "-n", name, "--model", model,
            *(["--effort", effort] if effort else []), prompt], name


# ---------------------------------------------------------------- RenameAdapter

def job_state_path(job_id):
    return claude_dir() / "jobs" / job_id / "state.json"


def rename_job(job_id, name, apply, exact=False):
    """回傳 exit code：0 成功/dry-run；3 降級。本人標的 User 會保留；exact＝指定全名（sv rename），照給的寫"""
    p = job_state_path(job_id)
    if not p.exists():
        print("查無 job：%s" % job_id)
        return 2
    d = json.loads(p.read_text(encoding="utf-8"))
    if not exact:
        from sv_watch import keep_user  # noqa: WPS433
        name = keep_user(d.get("name"), name)
    print("rename %s: %r -> %r" % (job_id, d.get("name"), name))
    if not apply:
        print("（dry-run；加 --apply 執行）")
        return 0
    d["name"] = name
    if "nameSource" in d:
        d["nameSource"] = "user"
    _atomic_write(str(p), json.dumps(d, ensure_ascii=False, indent=2) + "\n", os.stat(p).st_mode)
    try:
        got = next((a.get("name") for a in agents_json() if a.get("id") == job_id), None)
    except Exception as e:  # noqa
        got = None
        print("讀回失敗：%s" % e)
    if got != name:
        print("降級：請在 agent view Ctrl+R 改為 %s" % name)
        return 3
    print("已讀回驗證一致")
    return 0


def rebuild_name(no, m, card, status):
    return (("%s | " % no) if no else "") + "%s | %s" % (m, card) + (" | %s" % status if status else "")


# ---------------------------------------------------------------- 指令實作

def color_adapter(job_id, color, session_id=None, state=None):
    """ColorAdapter（r14 spike）：寫 jobs/{id}/state.json 的 color；並在對方非 working 時追加 jsonl agent-color。
    agents --json 無 color 欄、無法讀回 → 只回報寫入結果，須 UI 目視驗收。失敗降級一行。→ 回傳訊息字串"""
    try:
        p = job_state_path(job_id)
        d = json.loads(p.read_text(encoding="utf-8"))
        d["color"] = color
        _atomic_write(str(p), json.dumps(d, ensure_ascii=False, indent=2) + "\n", os.stat(p).st_mode)
    except Exception as e:  # noqa
        return "降級：color 未寫入（%s），請在該 session 手動 /color %s" % (e, color)
    msg = "已寫 color=%s（需 UI 目視驗收）" % color
    if session_id and state != "working":
        try:
            hits = list((claude_dir() / "projects").glob("*/%s.jsonl" % session_id))
            if hits:
                with open(hits[0], "a", encoding="utf-8") as f:
                    f.write(json.dumps({"type": "agent-color", "agentColor": color, "sessionId": session_id}) + "\n")
                msg += "；已追加 jsonl agent-color"
        except Exception as e:  # noqa
            msg += "；jsonl 追加失敗（%s）" % e
    elif session_id:
        msg += "；對方 working，略過 jsonl 追加"
    return msg


AGENT_COLORS = ("red", "orange", "yellow", "green", "blue", "purple", "pink", "cyan")  # CC /color 可用色集


def role_color(cfg, role):
    """→ (color|None, 錯誤訊息|None)：config spawn.color.{role}（~/.ai-core/config/session.json 可改）；非法值擋下回報。"""
    c = (cfg.get("spawn", {}).get("color") or {}).get(role)
    if not c:
        return None, None
    if c not in AGENT_COLORS:
        return None, "config spawn.color.%s=%r 非 CC 可用色（%s），略過上色" % (role, c, "/".join(AGENT_COLORS))
    return c, None


STATUS_COLOR_CODES = "AOCN"  # 261024 StatusColorLaw：狀態含 A／O／C／N 任一碼 → 黃色蓋過角色色
STATUS_COLOR = "yellow"


def want_color(cfg, role, status):
    """StatusColorLaw → (color|None, 錯誤訊息|None)：status 含 A／O／C／N → yellow（優先）；否則角色色 spawn.color.{role}。
    狀態回到其他值 → 回角色色（恢復）。"""
    if status and any(status_has(status, c) for c in STATUS_COLOR_CODES):
        return STATUS_COLOR, None
    return role_color(cfg, role)


def sync_color(cfg, j, role, status, apply=True):
    """依 want_color 把 job 的 state.json color 對齊（已一致則不寫）→ 訊息｜None"""
    c, err = want_color(cfg, role, status)
    if err or not c:
        return err
    try:
        cur = json.loads(job_state_path(j["id"]).read_text(encoding="utf-8")).get("color")
    except (OSError, ValueError):
        return None
    if cur == c:
        return None
    if not apply:
        return "計畫 %s 上色 %s -> %s" % (j["id"], cur, c)
    return "%s 上色 %s -> %s：%s" % (j["id"], cur, c, color_adapter(j["id"], c, j.get("sessionId"), j.get("state")))


def cmd_recolor(args):
    """對已登記的 develop/discuss job 補色：state.json color 與 config 不一致者改寫（換色後一鍵同步）。"""
    cfg, data, ranks, rows = _registry(args)
    n = 0
    for r in rows:
        a = r["a"]
        if not r["role"]:
            continue
        c, err = want_color(cfg, r["role"], r["status"])
        if err:
            print(err)
            return 2
        try:
            cur = json.loads(job_state_path(a["id"]).read_text(encoding="utf-8")).get("color")
        except (OSError, ValueError):
            continue
        if not c or cur == c or (cur is None and not args.all):  # 預設只改「已上色但色不對」者；--all 連未上色一併補
            continue
        n += 1
        if args.apply:
            print("%s %s：%s" % (a["id"], a.get("name"), color_adapter(a["id"], c, a.get("sessionId"), a.get("state"))))
        else:
            print("計畫 %s %s：%s -> %s" % (a["id"], a.get("name"), cur, c))
    if not n:
        print("recolor：無需調整")
    elif not args.apply:
        print("（dry-run；加 --apply 執行）")
    return 0


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_config import (  # noqa: E402
    agents_json, ai_core_dir, claude_dir, model_letter_of, parse_status, permission_args, role_effort, role_models, role_tool_args, status_has,
)
from sv_cards_write import (  # noqa: E402
    _atomic_write,
)
from sv_identity import (  # noqa: E402
    _registry, hub_name,
)
from sv_notify_state import (  # noqa: E402
    acs_dir_of, read_session_fm,
)
from sv_busy import (  # noqa: E402
    _emit,
)
from sv_relay import (  # noqa: E402
    _tw_now,
)
from sv_discuss import (  # noqa: E402
    _fm_set_scalar, _fm_split,
)
