"""video_slate_autosync — 帳本↔Drive 自動同步保險（261124 DriveAutoSyncLaw）＋活鏈／渲染失敗偵測（WipLaw／RenderFailLaw）。
自 video_slate_lifecycle_cmds 拆出（SizeLaw）；命令函式第二參數 V＝video_slate 模組。

- chain_states：每片取最新（mtime）chain.log，看最後一個 CHAIN_START／DONE／FAIL 標記 → live｜done｜fail（hwguard 等雜行不影響）。
- lifecycle --sync-wip：處理中＝正在渲（只給活鏈片）；待修改＝等著重做。活鏈片 → 處理中；
  非活鏈且（最新鏈 3 小時內 CHAIN_FAIL 或在補做佇列 queue*.txt）→ 待修改（含已不是活鏈的處理中片降回）；
  最新鏈 DONE 不搶（交件流程 on_delivery 轉待審核）。最新鏈 CHAIN_FAIL → 記 render_fail（階段＋時間＋版＋是否已排補做），
  同一失敗冪等不重記；鏈重跑或完成即清。
- AirStateLaw：sync-wip 每輪先跑 publish_freeze.publish_due——publishAt 未到＝可發布（scheduled／approved），到點＝已發布。
- auto_reconcile：帳本檔 mtime 新於上次 reconcile 戳記（手動改 JSON／YAML、--no-drive 批次、外部編輯器）或距上次 ≥ min_gap 秒
  → drive_reconcile 背景歸位。h41 PostToolUse（Edit／Write／Bash）與 h40（UserPromptSubmit／Stop）呼叫；不用 cron。"""
import json
import os
import re
import time
from pathlib import Path

import cover_submit as CS
import publish_freeze as PF
import review_notes as RN
import video_slate_status as LS

MOVE = ("queued", "in_review", "changes_requested", "approved")   # 活鏈可拉成處理中的來源狀態
REQUEUE = ("queued", "in_review", "approved", "in_progress")      # 非活鏈失敗／排隊中可降為待修改的來源狀態
MARK = re.compile(r"^CHAIN_(START|DONE|FAIL)\b[ \t]*(\S*)[ \t]*(\S*)")
STAMP = Path.home() / ".cache" / "fos-media" / "drive-reconcile.last"   # 上次 reconcile 排入／sync-wip 收尾時間（mtime）


def aicore():
    return Path(os.environ.get("AICORE_HOME") or Path.home() / ".ai-core")


def ledger_path():
    """發片帳本實例檔（video_slate_core.PERSONA＝ray；naming＝{persona}/ledgers/{id}.yaml）。"""
    return aicore() / "personas" / "ray" / "ledgers" / "video-slate.yaml"


def _fail_at(hms, mt):
    """CHAIN_FAIL 只記 HH:MM:SS → 以 log mtime 補日期（失敗時刻晚於 mtime 時刻＝跨午夜，取前一天）。"""
    lt = time.localtime(mt)
    if not re.match(r"^\d{2}:\d{2}:\d{2}$", hms or ""):
        return time.strftime("%y%m%d %H:%M:%S", lt)
    day = time.localtime(mt - 86400) if hms > time.strftime("%H:%M:%S", lt) else lt
    return "%s %s" % (time.strftime("%y%m%d", day), hms)


FAILLN = re.compile(r"^(?:FAIL\s+\S+.*|.*(?:Error|錯誤|failed)\b.*)$")
RULE = re.compile(r'"rule":\s*"([A-Z]+\d*)",\s*"status":\s*"fail"')


def _fail_reason(work):
    """RenderFailLaw 原因欄：work/{audit_all,run_v6}.log 最後一行 FAIL／Error ＋ qa 失敗規則碼（≤60 字）；查無 → 空字串。"""
    for name in ("audit_all.log", "run_v6.log"):
        try:
            txt = (work / name).read_text(errors="replace")
        except OSError:
            continue
        lines = [ln.strip() for ln in txt.splitlines() if FAILLN.match(ln.strip())]
        if lines:
            rules = sorted(set(m.group(1) for m in RULE.finditer(re.sub(r"\s+", " ", txt))))
            return (lines[-1] + (" " + "/".join(rules) if rules else ""))[:60]
    return ""


def chain_states(roots=None):
    """→ {slug: {ver, state: live|done|fail, mtime, stage?, at?}}；每片只看最新 mtime 的 chain.log。"""
    roots = roots or sorted(aicore().glob("videos/*/resources"))
    out = {}
    for r in roots:
        for log in Path(r).glob("*/v*/work/chain.log"):
            slug = log.parents[2].name
            try:
                mt = log.stat().st_mtime
                if slug in out and out[slug]["mtime"] >= mt:
                    continue
                marks = [m for m in map(MARK.match, log.read_text(errors="replace").splitlines()) if m]
            except OSError:
                continue
            if not marks:
                continue
            m = marks[-1]
            info = {"ver": log.parents[1].name, "state": {"START": "live", "DONE": "done", "FAIL": "fail"}[m.group(1)], "mtime": mt}
            if info["state"] == "fail":
                info.update(stage=m.group(2) or "?", at=_fail_at(m.group(3), mt), why=_fail_reason(log.parent))
            out[slug] = info
    return out


def latest_chain_log(slug, roots=None):
    """該片最新（mtime）chain.log 路徑；查無 → None。"""
    roots = roots or sorted(aicore().glob("videos/*/resources"))
    logs = [lg for r in roots for lg in Path(r).glob("%s/v*/work/chain.log" % slug)]
    return max(logs, key=lambda lg: lg.stat().st_mtime) if logs else None


def last_chain_mark(log):
    """chain.log 末個 CHAIN_START／DONE／FAIL 標記名（START|DONE|FAIL）；無標記 → None。"""
    try:
        marks = [m for m in map(MARK.match, Path(log).read_text(errors="replace").splitlines()) if m]
    except OSError:
        return None
    return marks[-1].group(1) if marks else None


def active_chains(roots=None, max_idle=3 * 3600, now=None, states=None):
    """WipLaw：最新鏈末標記為 CHAIN_START、且 max_idle 秒內有寫 → {slug: vN}。"""
    now = now or time.time()
    states = chain_states(roots) if states is None else states
    return {s: i["ver"] for s, i in states.items() if i["state"] == "live" and now - i["mtime"] <= max_idle}


def fix_queue(paths=None):
    """補做佇列（tasks/*/work/*/fix/queue*.txt 含 queue2.txt，每行首欄＝slug、略過 # 行；env VIDEO_SLATE_FIX_QUEUE 可覆寫，os.pathsep 分隔）→ slug 集合。"""
    env = os.environ.get("VIDEO_SLATE_FIX_QUEUE")
    if paths is None:
        paths = [Path(p) for p in env.split(os.pathsep)] if env else sorted(aicore().glob("tasks/*/work/*/fix/queue*.txt"))
    out = set()
    for p in paths:
        try:
            out.update(ln.split()[0] for ln in Path(p).read_text(errors="replace").splitlines()
                       if ln.strip() and not ln.lstrip().startswith("#"))
        except OSError:
            pass
    return out


def _sync_recovered(x, s):
    """SyncRecoverLaw（授權過期期間 Drive 狀態沒跟上）：CHAIN_FAIL 在 sync 階段（Drive 授權失效）、
    之後 drive-upload 重試成功（帳本 drive.verified 晚於該鏈 log）→ 成片已交件，失敗作廢；261130 起不限 sync 階段（手修後 --upload-only 同理）。"""
    if s.get("state") != "fail":   # 261130：擴及任何階段（audit_all 擋後手修片尾＋--upload-only 重交件，chain.log 尾仍是舊 FAIL 致好片被搬回待修改）
        return False
    ver = str((x.get("drive") or {}).get("verified") or "")
    try:
        from datetime import datetime
        return datetime.fromisoformat(ver).timestamp() >= s["mtime"]
    except (ValueError, TypeError, KeyError):
        return False


def _pending_feedback(x, slug):
    """有意見帳時依逐條狀態判定。未登帳時，發片帳最近一次驗收後的審片意見仍待處理。"""
    root = CS.video_dir(slug) or RN.root_of(slug, aicore())
    try:
        items = RN.load(root)["items"] if root else []
    except (OSError, ValueError):
        return True
    if items:
        return any(n.get("status") in RN.PENDING and RN.stage_of(n) != "publish" for n in items)
    for feedback in reversed(x.get("feedback") or []):
        if feedback.get("verdict") == "accept":
            break
        if not feedback.get("verdict") and RN.stage_of(feedback) != "publish":
            return True
    return False


def _sync_wip(doc, chains, V, states=None, queued=(), now=None, max_idle=3 * 3600):
    """→ {marked, noted, cleared}；只在內容有變時 _put（冪等）。"""
    now, states = now or time.time(), states or {}
    done, noted, cleared = [], [], []
    due = PF.publish_due(doc, put=V._put) if doc else []   # AirStateLaw：排程到點 → 已發布；誤記已發布的排程片 → 可發布
    for x in V.items(doc, "slate"):
        v = x.get("video")
        s = states.get(v) or {}
        recovered = _sync_recovered(x, s)
        fail = s.get("state") == "fail" and not recovered
        new = {k: val for k, val in x.items() if k not in ("since", "updated")}
        new["since"] = x.get("since")
        cur, dirty = LS.current(x)[0], False
        if PF.entry_frozen(x):   # PublishedFreezeLaw：已公開片不因活鏈／佇列改狀態（應由入口閘擋下，這裡再保險）
            continue
        if cur in MOVE and v in chains:
            new["status"], new["round"] = LS.transition(x, "in_progress", force=True)
            done.append({"slate": x["id"], "video": v, "from": cur, "to": "in_progress", "round": new["round"],
                         "why": "活鏈 %s" % chains[v]})
            dirty = True
        elif v not in chains and cur in REQUEUE and (v in queued or (fail and now - s["mtime"] <= max_idle)):
            new["status"], new["round"] = LS.transition(x, "changes_requested", force=True)
            done.append({"slate": x["id"], "video": v, "from": cur, "to": "changes_requested", "round": new["round"],
                         "why": "渲染失敗待補做" if fail else "在補做佇列"})
            dirty = True
        if fail:
            note = {"stage": s["stage"][:40], "at": s["at"], "ver": s["ver"], "requeued": v in queued}
            if s.get("why"):
                note["why"] = s["why"]
            if x.get("render_fail") != note:
                new["render_fail"], dirty = note, True
                noted.append({"slate": x["id"], "video": v, **note})
        elif x.get("render_fail") and (s.get("state") in ("live", "done") or recovered or CS.is_hold(x)):
            held = CS.is_hold(x) and cur == "changes_requested"
            new.pop("render_fail")
            dirty = True
            cleared.append({"slate": x["id"], "video": v, "state": "recovered" if recovered else s.get("state") or "cover"})
            if (recovered or held) and cur == "changes_requested" and v not in chains and v not in queued and not _pending_feedback(x, v):
                cov = CS.guard(x, dict(x, status="in_review"))
                if cov:   # CoverSubmitGate：檔案補傳了但封面沒過 → 留在待修改並寫原因，不中斷整輪
                    src = x["render_fail"] if held else s
                    new["render_fail"] = CS.hold_note(cov, src.get("at"), src.get("ver"))
                    if x.get("render_fail") != new["render_fail"]:
                        noted.append({"slate": x["id"], "video": v, **new["render_fail"]})
                        V._put(doc, new)
                    cleared.pop()
                    continue
                new["status"], new["round"] = LS.transition(x, "in_review", force=True)   # 補傳成功＝交件（同 on_delivery）
                done.append({"slate": x["id"], "video": v, "from": cur, "to": "in_review", "round": new["round"],
                             "why": "封面補好" if held else "Drive 補傳成功"})
        if dirty:
            V._put(doc, new)
    return {"marked": done, "noted": noted, "cleared": cleared, "due": due}


def cmd_sync_wip(a, V):
    """`lifecycle --sync-wip [--apply]`（drive_layout reconcile 每輪先跑；本身不觸發 reconcile，防迴圈；收尾蓋 STAMP）。"""
    states = chain_states()
    chains, queued = active_chains(states=states), fix_queue()
    if not a.apply:
        print(json.dumps({"active_chains": chains, "render_fail": {s: dict(i, requeued=s in queued) for s, i in states.items()
                                                                     if i["state"] == "fail"}}, ensure_ascii=False))
        return 0
    info = V.mutate(V.ctx_of(a), lambda doc: _sync_wip(doc, chains, V, states, queued), {"op": "sync-wip", "why": "活鏈／渲染失敗偵測"})
    touch_stamp()
    V.BD.refresh(V.ctx_of(a).root)   # VideoBoardLaw：帳本沒變也重產（新樣片、交審、排程到點不經帳本）
    lines = ["✔ %s %s：%s → %s（%s）" % (r["slate"], r["video"], LS.ZH[r["from"]], LS.ZH[r["to"]], r["why"]) for r in info["marked"]]
    lines += ["⚠ %s %s：%s" % (r["slate"], r["video"], LS.fail_text(r)) for r in info["noted"]]
    lines += ["✔ %s %s：清除渲染失敗註記（鏈 %s）" % (r["slate"], r["video"], r["state"]) for r in info["cleared"]]
    lines += ["✔ %s %s：%s → %s（AirStateLaw 公開時間對齊）" % (r["id"], r["video"], r["from"], r["to"]) for r in info.get("due") or []]
    V.emit(a, info, "\n".join(lines) or "（無需改處理中／待修改）")
    return 0


def touch_stamp():
    try:
        STAMP.parent.mkdir(parents=True, exist_ok=True)
        STAMP.touch()
    except OSError:
        pass


def auto_reconcile(min_gap=600, now=None, trigger=None, ledger=None, stamp=None, path_hint=None):
    """DriveAutoSyncLaw：帳本 mtime ＞ 戳記（不經指令改帳）或距上次 ≥ min_gap 秒（保底）→ 背景 reconcile。→ reason｜None。
    path_hint＝工具寫入的檔（Edit／Write 直接改帳本 → manual-edit）。帳本不存在（非 KC 機）→ None。"""
    ledger, stamp, now = Path(ledger or ledger_path()), Path(stamp or STAMP), now or time.time()
    try:
        lm = ledger.stat().st_mtime
    except OSError:
        return None
    try:
        sm = stamp.stat().st_mtime
    except OSError:
        sm = 0.0
    hit = bool(path_hint) and Path(path_hint).expanduser().resolve() == ledger.resolve()
    reason = "manual-edit" if hit else "ledger-dirty" if lm > sm else "periodic" if min_gap and now - sm >= min_gap else None
    if reason:
        if trigger is None:
            import video_slate_lifecycle_cmds as LC
            trigger = LC.drive_reconcile
        trigger("auto:" + reason)
    return reason
