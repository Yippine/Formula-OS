#!/usr/bin/env python3
"""scroll_exit.py — 單位離開卷軸帳本的唯一出口（ExitOne，全貌圖 A10）。

離開＝寫墓碑（sent_book）、不再收回。改規則前先分清三件事，只有第一件走本檔：
  離開   你送出／明說已閱／刪看過的、過期保留期滿、同內容已送出 → leave()
  不畫   去留判定只有 scroll_visible（可復原，單位還在帳本）
  移出   重排時來源已不在 → scroll_state.drop_entries（不寫墓碑，來源回來會再收）

leave(data, gone, reason, actor, quote)：reason 要在 REASONS、actor 要合該理由；AI 代你按已閱（reason=seen）必附你的原話，
沒有原話就拒絕——「授權照做」不是已閱（A09 誤清 15 塊的病根）。你自己點名未改仍算已閱（session-reply R3），理由記 ack。原話與執行者記進 SCROLL-events。
scroll_state.mark_sent 只准由本檔呼叫（tests/test_scroll_exit.py 靜態檢查）。"""
import scroll_state as _st

USER, AI, RULE = "user", "ai", "rule"
# 理由 → (准許的執行者, 說明)；expired 可帶細節（expired:superseded:12）
REASONS = {
    "reply": ({USER}, "你寫了回覆送出"),
    "ack": ({USER}, "你標閱／可、清空本文，或點名未改"),
    "deleted": ({USER}, "你整塊刪掉"),
    "superseded": ({USER}, "同卡你已回到更新的輪"),
    "ack_upto": ({USER}, "你下「N 以下閱」口令"),
    "pending_y": ({USER}, "待批你已回"),
    "ask_answered": ({USER}, "提問塊答完，你已表示看過"),
    "seen": ({USER, AI}, "你明說這幾塊已閱（必附原話）"),
    "purged": ({USER, AI}, "刪看過的：只刪已不在卷軸上的"),
    "hash": ({RULE}, "同一段內容你已送出過"),
    "expired": ({RULE}, "過期保留期滿"),
}


class ExitRefused(ValueError):
    """離開理由、執行者或原話不合規。"""


def check(reason, actor, quote=None):
    kind = str(reason or "").split(":", 1)[0]
    if kind not in REASONS:
        raise ExitRefused("未登記的離開理由：%r（先加進 scroll_exit.REASONS）" % reason)
    if actor not in REASONS[kind][0]:
        raise ExitRefused("%s 不可用理由「%s」讓單位離開卷軸" % (actor, kind))
    if kind == "seen" and not str(quote or "").strip():
        raise ExitRefused("已閱要附使用者原話")


def basis(plan, how, quote=None):
    """送出計畫 → {uid: [理由, 執行者]}。quote＝AI 代按已閱時你的原話：你沒動過的塊記 seen／ai；你自己改過、標閱、刪掉的仍是你的動作。"""
    named = set(plan.get("untouched") or []) if str(quote or "").strip() else set()
    return {u: ["seen", AI] if u in named and r != "reply" else [r, USER] for u, r in how.items()}


def leave_as(data, gone, rows, quote=None):
    """依 basis() 逐塊的理由與執行者離開（一次送出可同時有你的回覆與 AI 代按的已閱）；先全部驗過才動。"""
    rows = {e["uid"]: rows.get(e["uid"]) or ["reply", USER] for e in gone}
    for why, who in rows.values():
        check(why, who, quote)
    for who in (USER, AI):
        part = [e for e in gone if rows[e["uid"]][1] == who]
        if part:
            leave(data, part, {e["uid"]: rows[e["uid"]][0] for e in part}, who, quote if who == AI else None)
    return data.get("sent_book") or {}


def leave(data, gone, reason, actor, quote=None, drop=False):
    """gone 全部離開：驗證 → 墓碑＋事件 → （drop）移出正本。reason＝一個理由或 {uid: 理由}。→ sent_book"""
    how = dict(reason) if isinstance(reason, dict) else {e.get("uid"): reason for e in gone}
    for e in gone:
        check(how.get(e.get("uid")), actor, quote)
    book = _st.mark_sent(data, gone, how, actor=actor, quote=quote)
    if drop:
        ids = {e["uid"] for e in gone}
        data["entries"] = [e for e in data.get("entries") or [] if e["uid"] not in ids]
    return book
