#!/usr/bin/env python3
"""scroll_masstouch.py — MassTouchGuard。

事故：id 回溯改名 apply（14:13:12）＋ --force 回滾（14:13:24）把中心 1196 個舊 turn 檔 mtime 刷成 14:13:23；
LatePlain／TakeoverLate 只看 mtime → 444 個從沒上過卷軸的舊輪（第 37–2474 輪）在 14:14:54 一次當「晚到」收進正本，
14:15:39 重排浮出 217 塊、卷軸 32 KB→182 KB。
規則：同一次 sync 新增的晚到檔 > LATE_BURST ＝整批被改寫／還原（遷移、回滾、checkout），不是補寫 → 這批（含其附帶報告、待批）全不收、
不記進 late（mtime 下次 sync 起就早於上次 sync 時間，不會再被當晚到），留 SCROLL-writes 帳。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

LATE_BURST = 20
TRIPPED, DEFERRED, PREV = [False], [None], [None]   # 本次 sync 整批略過 → sync_plan 不推進 ts（暫緩：下次 sync 以各檔 created 逐檔重判，真補寫照收）


def next_ts(st):
    """sync 狀態新的 ts：本次整批略過（TRIPPED）→ 沿用上次 ts，下次 sync 以各檔 created 重判（真補寫照收、改寫不收）；否則＝現在。"""
    import time
    return (st.get("ts") or time.time()) if TRIPPED[0] else time.time()


def guard(acs_dir, items, pend, late, late0):
    """sync_plan 收尾：→ (items, pend, late)；items 一律剝掉內部欄 _idx。"""
    new = late - late0
    TRIPPED[0] = len(new) > LATE_BURST and sorted(new) != sorted(PREV[0] or [])   # 上次已暫緩過同一批 → 這次照收（真補寫，不永久略過）
    DEFERRED[0] = sorted(new) if TRIPPED[0] else None
    if TRIPPED[0]:
        idxs = {it.get("_idx") for it in items if it["path"] in new}
        items = [it for it in items if it.get("_idx") not in idxs]
        pend = [x for x in pend if x.get("path") not in new]
        late = late - new
        try:
            import scroll_store as _store
            _store.write_log(acs_dir, "held", "sync", why="mass_touch", n=len(new), sample=sorted(new)[:5])
        except Exception:  # noqa: BLE001
            pass
    for it in items:
        it.pop("_idx", None)
    return items, pend, late
