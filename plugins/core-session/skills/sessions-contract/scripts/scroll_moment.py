#!/usr/bin/env python3
"""scroll_moment.py — 中心卷軸寫盤時機（WriteMoment，261111 個人中心）。
擁有者：卡 260101-demo-0e386e。

中心卷軸 SCROLL.md 只在「時機」內寫，每個時機恰一次原子寫（重排＋存帳在 OneWrite 批次內疊好，事件結束一次換檔）：
  reply  ＝你 /session-reply 送出（consume：剪已送單位＋重排同一次落地，不再先 FastClear 落地一次、重排再落地一次）；
  report ＝子卡／他窗回報到達（子卡收工 sync＋hub-refresh 收到新單位、中心討論端新回覆）：先記一筆請求，
           連發合併——最後一筆請求後安靜 QUIET_S 秒（預設 20）、或第一筆起算滿 MAX_S 秒（預設 90）才觸發一次全量重排；
  user   ＝你明說的動作（expand 點名展開、hub --resort／--add／--drop、focus --apply、rebuild、answer／ask-clear、snapshots --restore）。
其他背景（h3 收工 hub-refresh、sync、彙整、佇列補寫）只更新 SCROLL.json。
可驗：每個時機結束記一行 {"event":"moment","op":kind,"id":…,"lands":N}（SCROLL-writes.ndjson）；每次落地的 write 行帶 moment 欄；
report_counts() 依日誌統計每種時機的次數與落地次數。"""
import contextlib
import json
import os
import time
from pathlib import Path

import scroll_state as _st
import scroll_store as _store

KINDS = {"reply": "/session-reply 送出", "report": "回報到達", "user": "你明說的動作"}
QUIET_S = 2    # 097：20→5；107 MinWait 5→2：同一次收工 develop-close／plain-write／hub-refresh 連發約 1–2 秒內到齊，併成一次重排
MAX_S = 10     # 90→30→10：一直有回報也最晚 10 秒寫一次
PUSH_WHY = ("arrive", "report", "reply", "yield")   # 帶新單位／新動作的請求才延長安靜窗；refresh／ask_link 等不推遲（NoPushBack）


def _env(name, default):
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return float(default)


def quiet_s():
    return _env("AICORE_SCROLL_MOMENT_QUIET_S", QUIET_S)


def max_s():
    return _env("AICORE_SCROLL_MOMENT_MAX_S", MAX_S)


def active(acs_dir):
    """本程序此卷軸正在哪個時機內 → kind｜None。"""
    return _store.moment_of(acs_dir)


@contextlib.contextmanager
def moment(acs_dir, kind, why=None):
    """時機範圍：其內所有卷軸寫入疊進同一個 OneWrite 批次，結束一次落地；巢狀（同卷軸）併入外層。"""
    if kind not in KINDS:
        raise RuntimeError("未知寫盤時機：%s" % kind)
    key = _store._bkey(acs_dir)
    outer = next((m for m in _store.MOMENTS if m["key"] == key), None)
    if outer is not None:
        yield outer
        return
    rec = {"key": key, "kind": kind, "id": "%s-%d-%d" % (kind, int(time.time() * 1000), os.getpid()), "lands": 0}
    _store.MOMENTS.append(rec)
    try:
        with _store.write_batch(acs_dir):
            yield rec
    finally:
        _store.MOMENTS.remove(rec)
        _store.write_log(acs_dir, "moment", kind, id=rec["id"], lands=rec["lands"], why=why)


_FG = set()   # 前景（非背景、非時機內）呼叫記下的回報請求：sync／append 解鎖後就地觸發一次


def request(acs_dir, why="report", ids=None):
    """回報到達 → 請求一次 report 時機。時機內＝本次就會畫到，不另排；背景＝排進佇列（連發合併、安靜窗後觸發）；
    前景（測試／--force 明說）＝記下，呼叫端解鎖後 settle_fg() 就地觸發。→ "in_moment"｜"queued"｜"fg"。
    順手補拉送出後背景轉送（ReplyRelay：上次轉送中斷的待送紀錄，任一回報到達即補送）。"""
    __import__("scroll_relay").kick(acs_dir)
    if active(acs_dir):
        return "in_moment"
    if not _store._BG[0] or os.environ.get("AICORE_SCROLL_NO_SPAWN"):   # 前景、或沒有背景補寫程序可等（測試）→ 解鎖後就地觸發
        _FG.add(_store._bkey(acs_dir))
        return "fg"
    import scroll_queue as sq
    sq.enqueue_moment(Path(acs_dir), why, ids)
    return "queued"


def request_attr(center_dir, why="ledger"):
    """AttrMoment：
    卷軸總帳（hub-scroll）五屬性／置頂／不顯示案例被 CLI 改動 → 也算一次寫盤時機：排一筆 report 時機（背景 drainer，連發合併 20 秒／上限 90 秒），
    編輯中保護照舊（QuietGuard／UserFreeze／EditFreeze 由 scroll_hub.hub 判，延後到你停手）。
    只在中心已知且 scroll.query 開啟時排程。所有中心重排時都走 scroll_visible。
    時機內（重排本身記帳）→ in_moment 不另排；測試（AICORE_SCROLL_NO_SPAWN）→ fg。→ in_moment｜queued｜fg｜skip。"""
    import session_views as sv
    name = __import__("hub_ledgers").hub_name(center_dir)
    if not name or not sv.scroll_pref(name, "query"):
        return "skip"
    if active(center_dir):
        return "in_moment"
    if os.environ.get("AICORE_SCROLL_NO_SPAWN"):
        _FG.add(_store._bkey(center_dir))
        return "fg"
    import scroll_queue as sq
    sq.enqueue_moment(Path(center_dir), why)
    return "queued"


def settle_fg(acs_dir):
    """前景請求就地觸發（呼叫端須已釋放 .scroll.lock）。→ fire 結果｜None。"""
    k = _store._bkey(acs_dir)
    if k not in _FG:
        return None
    _FG.discard(k)
    return fire(acs_dir, "report", "foreground")


def defer_ask(tdir, src_dir, added):
    """AskLink 延到時機內：回報帶來的答案（接回原提問塊）與重排同一次落地。→ 是否有排。"""
    with _store.scroll_lock(tdir, True):
        data = _store.load(tdir)
        if not _st.asked_map(data):   # P4 等答在單位上
            return False
        data.setdefault("ask_pending", []).append([str(src_dir), list(added)])
        _store.save(tdir, data)
    return True


def _ask_now(acs_dir):
    with _store.scroll_lock(acs_dir, True):
        data = _store.load(acs_dir)
        todo = data.pop("ask_pending", None) or []
        if todo:
            _store.save(acs_dir, data)
    out = []
    if todo:
        import scroll_ingest
        for src, added in todo:
            try:
                out += scroll_ingest.auto_answer(Path(src), added)
            except Exception as e:  # noqa: BLE001 — 接回失敗不擋重排；提問塊照舊等答
                out.append({"result": "error", "note": str(e)[:200]})
    return out


def quiet_until(acs_dir):
    """回報時機被你存檔擋下（quiet／editing）→ 下次重試時刻：你最後存檔＋回報安靜窗（DiskSync 在線 0 秒，否則 3 秒）＋0.5 秒；編輯標記中 1／5 秒後再看。"""
    if _store.editing(acs_dir):   # 擴充 0.5.0 起標記只留「未存或 3 秒內有按鍵」→ 1 秒後再看（舊版 25 秒窗照舊 5 秒）
        return time.time() + (1 if _store.buffer_sync(acs_dir) else 5)
    try:
        t = _store.md_path(acs_dir).stat().st_mtime
    except OSError:
        t = 0
    return max(time.time() + 1, t + _store.report_wait_s(acs_dir) + 0.5)


def fire(acs_dir, kind="report", why=None):
    """觸發一次時機：先把延後的答案接回原提問塊，再中心全量重排（resort，Preserve 你改過未送的字）＝一次原子寫。
    HoldFirst：回報時機開工前先看你是否剛存檔，是就直接延後，不先花 10–30 秒重排完才被擋。"""
    import scroll_hub
    try:
        with moment(acs_dir, kind, why):
            if kind == "report":
                held = _store.hold(acs_dir, _store.load(acs_dir))
                if held:
                    return {"mode": "deferred", "why": held}
            linked = _ask_now(acs_dir)
            r = scroll_hub.hub(Path(acs_dir).name, apply=True, resort=True)
    except _store.Preempted:   # ReplyYield：送出在等鎖 → 這次讓位（版面未組、正本未存），重新請求一次 report 時機
        with _store.background():
            return {"mode": "yielded", "why": "reply_waiting", "requeued": request(acs_dir, "yield")}
    if linked:
        r["ask_linked"] = linked
    return r


def report_counts(acs_dir, since=None):
    """WriteLog 統計：每種時機的次數、落地次數分布、時機外的落地（應為 0）。"""
    p = _store.ledger_path(acs_dir, _store.WRITES_NAME)
    out = {k: {"moments": 0, "lands": {}} for k in KINDS}
    stray = []
    try:
        rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    except (OSError, ValueError):
        rows = []
    for r in rows:
        if since and (r.get("ts") or "") < since:
            continue
        if r.get("event") == "moment" and r.get("op") in out:
            o = out[r["op"]]
            o["moments"] += 1
            n = str(r.get("lands", 0))
            o["lands"][n] = o["lands"].get(n, 0) + 1
        elif r.get("event") == "write" and not r.get("moment"):
            stray.append({"ts": r.get("ts"), "op": r.get("op")})
    return {"moments": out, "stray_writes": stray}
