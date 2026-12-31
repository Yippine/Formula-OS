#!/usr/bin/env python3
"""hub_feed_rank.py — 首頁排序（i68 A 段；純函式，同輸入必同輸出，now 由參數傳入）。

定義：score＝卡分＋need＋fresh＋focus＋pin−fatigue；逐個挑時同卡每多一塊再扣 same_card。
規則：權重與上限只放 DEFAULTS，由中心設定 `scroll.home` 覆寫；疲勞用天計，今天自己出現不算進今天的疲勞（同一天重產順序不變）。
架構：hub_feed 呼叫 ranked 取順序、shown 取要記的出現天數。test=tests/test_hub_feed.py
"""
import datetime as dt

import hub_feed_rules as ru

DEFAULTS = {"max_chars": 6000, "min_blocks": 3, "need_ask": 40, "need_done": 15, "need_running": 0,
            "fresh": 20, "fresh_half_days": 3, "focus": 20, "focus_hours": 48, "pin": 60,
            "fatigue_day": 8, "fatigue_max_days": 5, "same_card": 15, "find_blocks": 30}


def conf(over):
    over = over if isinstance(over, dict) else {}
    return dict(DEFAULTS, **{k: v for k, v in over.items() if k in DEFAULTS and isinstance(v, (int, float)) and not isinstance(v, bool)})


def _gap(row, now):
    try:
        return (now.date() - dt.date.fromisoformat(str(row.get("last_shown")))).days
    except ValueError:
        return None


def fatigue(row, now, cap=DEFAULTS["fatigue_max_days"]):
    """今天要扣幾天份：連續出現逐天加、停止出現後逐天退。shown_days 含最後出現那天。"""
    gap, n = _gap(row, now), int(row.get("shown_days") or 0)
    if gap is None or n <= 0:
        return 0
    if gap <= 0:
        return min(cap, n - 1)
    return max(0, min(cap, n) - (gap - 1))


def shown(row, now, cap=DEFAULTS["fatigue_max_days"]):
    """今天出現在首頁 → 要記的欄；今天已記過 → {}。"""
    if _gap(row, now) == 0 and int(row.get("shown_days") or 0) > 0:
        return {}
    return {"shown_days": fatigue(row, now, cap) + 1, "last_shown": now.date().isoformat()}


def need(it, c):
    if ru.segment(it.get("status")) == "done":
        return c["need_done"]
    return c["need_ask"] if ru.is_ask(it) else c["need_running"]


def score(rec, row, card, now, c):
    since, wrote = ru.ts(row.get("status_ts")), rec.get("wrote")
    s = float(card.get("total") or 0) + need(rec["item"], c)
    if since:
        s += c["fresh"] * 2 ** (-max(0.0, (now - since).total_seconds() / 86400) / c["fresh_half_days"])
    if wrote and (now - wrote).total_seconds() <= c["focus_hours"] * 3600:
        s += c["focus"]
    if card.get("pin"):
        s += c["pin"]
    return s - c["fatigue_day"] * fatigue(row, now, int(c["fatigue_max_days"]))


def ranked(recs, view, cards, now, c, *, exempt=()):
    """→ 全部依序（產生器）：預算內每挑一個，同卡其餘的各扣 same_card。同分先出最近少出現的，再比 uid。"""
    left = []
    for r in recs:
        row = view.get(r["uid"]) or {}
        left.append((score(r, row, cards.get(r["acs"]) or {}, now, c), fatigue(row, now, int(c["fatigue_max_days"])), r))
    n = {}
    while left:
        i = min(range(len(left)), key=lambda k: (-(left[k][0] - c["same_card"] * n.get(left[k][2]["acs"], 0)), left[k][1], left[k][2]["uid"]))
        rec = left.pop(i)[2]
        if rec["uid"] not in exempt:
            n[rec["acs"]] = n.get(rec["acs"], 0) + 1
        yield rec
