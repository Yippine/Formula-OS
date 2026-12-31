#!/usr/bin/env python3
"""scroll_purge.py — SeenPurge（261113 i14 帳本六原子）。擁有者：任務 260101-demo-3d955a i14。

查證（261113）：送出（/session-reply、scroll unit seen）早已把單位移出 SCROLL.json 正本，只留去重鍵；缺口是「看過但沒送出」的單位——
hub-scroll 總帳 seen=true（已取代／已回答／backfill）卻仍以 hidden_rule（查詢外）、hidden_user 躺在正本，永遠不刪（個人中心實測 154 筆）。

規則（PurgeLaw）：
  刪＝移出 SCROLL.json 正本（本體不留）；只留兩個**最小去重鍵**，否則同一來源會在彙整回溯窗（60 輪）內被重新收進來：
    ① sent_book 墓碑 {state, sent_at, h(雜湊), how=purged}（保留期照 scroll_tomb：出回溯窗＋7 天／固定 30 天後自動刪）；
    ② SCROLL-sent.ndjson 身分＋行雜湊（同送出，只存雜湊不存內容）。
  不碰卷軸畫面：只刪「現在不在卷軸上」的單位——
    選擇器點名：hidden_rule／hidden_user／snoozed；
    --ledger-seen（hub-scroll 總帳 seen=true，uid 或來源 alias 命中）：hidden_rule／hidden_user。
  一律不刪：可見（尚未浮出／已呈現／已改未送／等答）、已刪未送（deleted：留給 /session-reply 當已閱轉回子卡）、待批、你點名展開的。
  與送出的差別：不寫 writer、不轉回子卡（看過＝你已處理，不需要再通知）。事件帳記 sent（how=purged）。

CLI：session_views.py scroll unit {中心} purge [sel…] [--ledger-seen] [--apply]（預設乾跑）。
"""
import scroll_state as _st

HOW = "purged"
SEL_OK = {"hidden_rule", "hidden_user", "snoozed"}
SEEN_OK = {"hidden_rule", "hidden_user"}


def seen_uids(center_dir):
    """hub-scroll 總帳 seen=true 的 item uid（讀端效期內）；讀不到 → 空集合（--ledger-seen 什麼都不刪）。"""
    try:
        import hub_ledgers as hl
        view = hl.items_view(hl.ctx_center(center_dir))
    except Exception:  # noqa: BLE001
        return set()
    return {u for u, r in view.items() if r.get("seen")}


def _why_not(e, ok):
    s = _st.state_of(e)
    if e.get("group") == "待批":
        return "待批不刪（等你 y）"
    if _st.reopened(e):
        return "你點名展開中"
    if s not in ok:
        return "狀態 %s（%s）不刪：%s" % (s, _st.STATES.get(s, s), "已刪未送留給 /session-reply 當已閱" if s == "deleted" else "在卷軸上或等你處理")
    return None


def plan(data, picked=(), seen=None):
    """→ (要刪的單位, 略過 [{uid, why}])。picked＝選擇器點到的單位；seen＝已看 uid 集合（None＝不用 --ledger-seen）。"""
    gone, skip, have = [], [], set()
    for e in picked:
        why = _why_not(e, SEL_OK)
        if why:
            skip.append({"uid": e["uid"], "why": why})
        elif e["uid"] not in have:
            have.add(e["uid"])
            gone.append(e)
    if seen:
        for e in data.get("entries") or []:
            if e["uid"] in have or not ({e["uid"], e.get("alias")} & seen):
                continue
            if _why_not(e, SEEN_OK) is None:
                have.add(e["uid"])
                gone.append(e)
    return gone, skip


def apply(center_dir, uids):
    """持鎖重讀後再判一次（他窗可能剛改狀態）→ 記去重鍵 → 移出正本。→ 實際刪掉的 uid 清單。"""
    import scroll_store as _store
    import scroll_hub
    want = set(uids)

    def fn(data):
        gone = [e for e in data.get("entries") or [] if e["uid"] in want and _why_not(e, SEL_OK) is None]
        if not gone:
            return []
        scroll_hub.record_sent(center_dir, gone)   # ② SentLedger：身分＋行雜湊（不存內容）
        __import__("scroll_exit").leave(data, gone, HOW, "ai", drop=True)   # ① 墓碑＋事件 sent(how=purged)
        ids = {e["uid"] for e in gone}
        return sorted(ids)

    return _store.mutate(center_dir, fn)


def run(center_dir, picked, use_seen, apply_):
    data = __import__("scroll").load(center_dir)
    seen = seen_uids(center_dir) if use_seen else None
    gone, skip = plan(data, picked, seen)
    rows = [{"uid": e["uid"], "before": _st.state_of(e), "why": e.get("state_why")} for e in gone]
    if not apply_:
        return {"result": "dry-run", "center": center_dir.name, "op": "purge", "n": len(rows), "units": rows, "skipped": skip,
                "seen_ledger": None if seen is None else len(seen)}
    done = apply(center_dir, [r["uid"] for r in rows])
    after = __import__("scroll").load(center_dir)
    left = {e["uid"] for e in after.get("entries") or []}
    book = after.get("sent_book") or {}
    bad = [u for u in done if u in left or u not in book]
    if not rows:
        result = "rejected" if skip else "ok"   # 點名的全被略過＝拒絕（附 skipped 原因）；--ledger-seen 沒有可刪＝ok n=0
    else:
        result = "ok" if not bad and len(done) == len(rows) else ("partial" if done else "rejected")
    return {"result": result, "center": center_dir.name, "op": "purge", "n": len(done), "purged": done, "skipped": skip,
            "changed_since_plan": sorted({r["uid"] for r in rows} - set(done)), "mismatch": bad}
