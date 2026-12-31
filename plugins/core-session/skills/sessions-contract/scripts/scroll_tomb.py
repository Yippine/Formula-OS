#!/usr/bin/env python3
"""scroll_tomb.py — 送出帳墓碑保留期（SentTomb）。
擁有者：卡 260101-demo-0e386e。

送出的單位不立即刪：`sent_book[uid]` 只留輕量墓碑 {state, sent_at, h(內容雜湊)}——用途是擋「同一來源被彙整重新收進來」。
保留期依來源的回溯窗：彙整（scroll_ingest.sync_plan）只回補來源 ACS 最新 turn 往回 SYNC_WINDOW（60）號內的輪次，
更舊的編號不會再被收進來 → 墓碑的來源 turn 編號 ≤ 該 ACS 最新編號 − SYNC_WINDOW 時記 `out_at`（出窗），再留 GRACE_S（7 天）餘裕後刪；
uid 讀不出來源 turn、或來源 ACS 讀不到（已封存／搬走）＝沒有回溯邊界 → 送出後固定 FIXED_S（30 天）刪。
清理只在寫盤時機（scroll_state.guard 於 moment 內）順手做；舊帳（uid → 整數送出時間）讀到即轉成墓碑。"""
import re
import time
from pathlib import Path

GRACE_S = 7 * 86400
FIXED_S = 30 * 86400
UID_RE = re.compile(r"^(?P<acs>\d{6}-(?:\d{6}-)?[a-z0-9-]+?)/(?P<turn>\d{1,5})(?:[/-]|$)")
# DerivedTomb（261122 個人中心送出墓碑還原）：0.16.23 前「推導類了結」（同卡新輪＝已取代、TASKLIST 對號＝非 T 已完成）也走過期→送出同流程進墓碑，
# 但那不是你送出過、也不是確定性事實——這類墓碑不得再擋重收／強制已送出／當內容雜湊（scroll_state），由 scroll_restore 放回帳本未看。
DERIVED_HOW = ("expired:closed:已取代", "expired:closed:已完成")


def tomb(e, now=None, how=None):
    """送出單位 → 墓碑（只留狀態、送出時間、內容雜湊；how＝怎樣算已閱，P6 AckHow：reply／ack／ask_answered／deleted／
    ack_upto／superseded／pending_y）。"""
    t = {"state": "sent", "sent_at": int(now or time.time()), "h": e.get("body_sha") or e.get("h")}
    if how:
        t["how"] = how
    return t


def derived(key, v):
    """墓碑是推導過期（非你送出、非事實了結）→ True：how 以 expired:closed:已取代 開頭，或 expired:closed:已完成 且單位不是 T（T 的完成標記＝事實）。"""
    how = str((v or {}).get("how") or "") if isinstance(v, dict) else ""
    if how.startswith(DERIVED_HOW[0]):
        return True
    if not how.startswith(DERIVED_HOW[1]):
        return False
    parts = str(key or "").split("/")
    return not (len(parts) >= 3 and parts[-1][:1].upper() == "T")


def norm(v):
    """舊帳（整數送出時間）→ 墓碑；已是墓碑原樣。"""
    if isinstance(v, dict):
        return v
    try:
        return {"state": "sent", "sent_at": int(v), "h": None}
    except (TypeError, ValueError):
        return {"state": "sent", "sent_at": int(time.time()), "h": None}


def source(uid):
    """墓碑 key → (來源 ACS, turn 編號)｜(None, None)。"""
    m = UID_RE.match(uid or "")
    return (m.group("acs"), int(m.group("turn"))) if m else (None, None)


def _latest(acs, ledger_dir, cache):
    if acs not in cache:
        import scroll_snooze as _sn
        d = Path(ledger_dir)
        d = d if d.name == acs else d.parent / acs
        cache[acs] = _sn.latest_turn(d) if d.is_dir() else None
    return cache[acs]


def expire_at(key, v, ledger_dir, now, cache):
    """墓碑到期時間（epoch）：出窗＋7 天；無回溯邊界＝送出＋30 天。順手在出窗當下記 out_at。"""
    import scroll_model as _m
    acs, turn = source(key)
    top = _latest(acs, ledger_dir, cache) if acs else None
    if top is None:
        return v["sent_at"] + FIXED_S
    if not v.get("out_at") and turn <= top - _m.SYNC_WINDOW:
        v["out_at"] = int(now)
    return v["out_at"] + GRACE_S if v.get("out_at") else None


def prune(data, ledger_dir, now=None):
    """寫盤時機順手清：到期墓碑刪掉、舊帳轉墓碑。→ 刪掉的 key。"""
    now = now or time.time()
    book, cache, gone = data.get("sent_book") or {}, {}, []
    out = {}
    for k, v in book.items():
        v = norm(v)
        exp = expire_at(k, v, ledger_dir, now, cache)
        if exp is not None and derived(k, v):   # DerivedTomb：還原（scroll_restore）前至少留 FIXED_S，免得出窗＋7 天就把放回依據刪掉
            exp = max(exp, v["sent_at"] + FIXED_S)
        if exp is not None and now >= exp:
            gone.append(k)
            continue
        out[k] = v
    if book:
        data["sent_book"] = out
    return gone
