"""開發端收尾 → 本卡討論端。規劃、送前重查、h3 與 h7 都從落檔的 T1 判斷。"""
import json
import re
from pathlib import Path

import hub_feed_live
import plain_skip

# 進度行由 turn-write 自動插入，光是看見它不能排除同輪有結果。
PROGRESS = re.compile(
    r"(?:(?:Q\d+|N)\s+)?(?:純|例行|本輪)?進度(?:更新|回報|正常)?"
    r"(?:\s*(?:→|[：:])\s*(?:進度正常|正常|進行中|測試中|處理中|無新結果|沒有新結果|"
    r"(?:已完成\s*)?\d+\s*(?:%|/\s*\d+)(?:\s*項)?))?[。.]?$")
AUTO_PROGRESS = re.compile(r"進度[：:]\s*\d+%\s+[▓░]+\s+項目執行：\d+/\d+(?:｜已(?:延後|封存)：\d+)*")
CONTINUE = re.compile(r"⊢\s*(?:接續|交棒|續開)|/session-next\b|(?:要|請|需)續開")
CENTER = re.compile(r"回(?:報|覆|傳|送|到)?(?:\S{0,8})中心|中心(?:待回|交辦)")
REQUEST = re.compile(r"討論端|要你(?:做|決定)|請你|請使用者|待裁|待批|⊢\s*(?:問題|推翻)|[？?]")


def _progress_only(lines):
    seen = False
    for line in lines:
        if plain_skip.NOOP_LINE_RE.match(line) or PROGRESS.fullmatch(line) or re.fullmatch(r"⊢\s*你\s*[:：]\s*(?:無需動作|無動作|沒有)", line):
            seen = True
        elif not AUTO_PROGRESS.fullmatch(line):
            return False
    return seen


def _pending_report(d):
    import callbacks
    items = None
    for cb in callbacks.load_reg(d)["callbacks"]:
        if cb["status"] != "pending":
            continue
        if cb.get("report_retry") or cb.get("item") is None:
            return True
        if items is None:
            path = callbacks.tasklist_path(d)
            if not path:
                return True
            items = json.loads(path.read_text(encoding="utf-8"))["items"]
        status = callbacks.item_status(items, cb["item"])
        if not status or status in callbacks.ITEM_DONE:
            return True
    return False


def _turn_reason(d, tdir, idx, hub):
    import session_views as sv
    import sv_discuss

    text = (tdir / ("%03d-ai.md" % idx)).read_text(encoding="utf-8")
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    if len(lines) < 2 or not re.match(r"^⟨develop(?:\|[^⟩]+)?⟩", lines[0]):
        return "unknown"
    body = "\n".join(lines[1:])
    if CONTINUE.search(body):
        return "continue"
    if sv.reply_actionable(body) or REQUEST.search(body) or sv.undecided_refs([d], body):
        return "action"
    if CENTER.search(body):
        return "center"
    if not any(sv.T1_LINE_RE.match(s) or plain_skip.ITEM_HEAD_RE.match(s) or PROGRESS.fullmatch(s) for s in lines[1:]):
        return "unknown"
    if not hub and not _progress_only(lines[1:]) and not sv_discuss._routine(d, idx):
        return "scroll"
    return None


def _reason(d, idx):
    import session_views as sv
    tdir = sv._tw_dir(d, "develop", "ai")
    if not sv.read_session_fm(d):
        return "unknown"
    if sv.unread_callbacks(d):
        return "center"
    hub = hub_feed_live.card_live(d)
    if hub and not hub_feed_live.quiet(d, hub=hub):
        return "scroll"
    end = sv.plain_end(tdir)
    if end >= idx:
        return "already_handled"
    reason = _turn_reason(d, tdir, idx, hub)
    if reason:
        return reason
    if _pending_report(d):
        return "center"
    # 同窗可能先寫待處理的 T1，隨後又寫進度。不能讓最後一輪蓋掉前一輪漏鈴。
    previous = sv.read_notify_state(d.name, "discuss") or {}
    end = max(end, int(previous.get("inbox_max", 0)))
    if end + 1 < idx:
        for f in tdir.glob("*-ai.md"):
            n = int(f.name.split("-")[0])
            if end < n < idx:
                prior = _turn_reason(d, tdir, n, hub)
                if prior:
                    return prior
    # 舊輪未結的決策不一定重列在新 T1。只在即將省鈴時查裁決正本。
    import phase_ledger
    if any(p["phase"] in ("proposed", "returned", "partial") for p in phase_ledger.with_items(d, phase_ledger.phases(d))):
        return "action"
    return "home_no_gap" if hub else "progress"


SKIP = {"home_no_gap": "首頁沒有缺白話的項目", "progress": "本輪只有進度或免寫白話", "already_handled": "對端已處理"}


def decide(acs_dir, index):
    """只在有正面證據時省鈴。讀不到、無法判別或漏裝相依模組一律保留通知。"""
    try:
        reason = _reason(Path(acs_dir), index) if index and index > 0 else "unknown"
    except Exception:  # noqa: BLE001
        reason = "unknown"
    if reason in SKIP:
        return {"skip_reason": reason, "message": "略過：%s，不響鈴" % SKIP[reason]}
    return {"ring_reason": reason}
