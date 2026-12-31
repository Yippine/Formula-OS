#!/usr/bin/env python3
"""hub_score.py — 中心卷軸三種評分（迭代式：公式版號＋常數即可調）。

① card（ACS 層緊急／重要／總分）：事實取 card_rank.card_facts（P 級、🔴／期限、擋住張數、回覆熱度），主線主題取
   scroll_query.topic_map（人格 mainline／HUB scroll.query.topics 序）→ 寫卷軸總帳 hub-scroll（scope=card；分數沒變不寫＝只存最新一次）。
     U＝min(100, 85｜60｜25 ＋ 5·min(擋住,3) ＋ 2·min(熱度桶,4))；I＝min(100, 95｜80｜55｜30（P0..P3）＋ 10｜7｜4（主題序 1..3））
     Total_v1＝round(0.55·I＋0.45·U＋0.10·min(U,I)) ∧ 100；已結束＝0
② repeat（item 層重複，三層篩選、禁全量海比）：ACS 層（只看同 ACS 的帳）→ turn 層（turn 早於本則、近 REPEAT_TURNS 輪）
   → item 層（item_dup 同一套判準：標題 slug 相同、3-gram ≥ 0.45、行覆蓋 ≥ 0.9）→ (0–100, repeat_of)。
③ effort（item 層難度）：{人力, 時間, 心力, 精力} 各 0–100（種類底分＋文字特徵）→ 加權總分。

CLI：python3 hub_score.py {中心} card [--apply] ｜ effort --kind K --text-file F ｜ repeat UID --text-file F
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

FORMULA = "v1"
W_I, W_U, W_Q1 = 0.55, 0.45, 0.10
U_BASE = {"urgent": 85, "near": 60, "none": 25}
I_BASE = {0: 95, 1: 80, 2: 55, 3: 30}
TOPIC_BONUS = (10, 7, 4)
REPEAT_TURNS = 20


# ------------------------------------------------------------------ ① 緊急／重要
def urgency(f, blocks=0, heat_bucket=0):
    if f.get("dead"):
        return 0
    base = U_BASE["urgent" if f.get("urgent") else "near" if f.get("near") else "none"]
    return min(100, base + 5 * min(blocks, 3) + 2 * min(heat_bucket, 4))


def importance(f, topic_rank=None):
    if f.get("dead"):
        return 0
    bonus = TOPIC_BONUS[topic_rank] if topic_rank is not None and topic_rank < len(TOPIC_BONUS) else 0
    return min(100, I_BASE.get(f.get("p", 2), 55) + bonus)


def total(u, i):
    return min(100, int(round(W_I * i + W_U * u + W_Q1 * min(u, i))))


def card_rows(hub, today=None, world=None):
    """→ [{acs, card, repo, urgency, importance, total, dead, topic}]（依 total 由高到低）。"""
    import argparse as _ap
    import datetime as _dt
    import card_rank as cr
    import session_views as sv
    path = sv.cards_path(_ap.Namespace(cards=None, config=None), hub)
    data = sv.yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    world = world or cr.World()
    today = today or _dt.date.today()
    try:
        import scroll_query as sq
        tmap = sq.topic_map(hub)
        topics = (sq.conf(hub) or {}).get("topics") or sq.DEFAULT_TOPICS
    except Exception:  # noqa: BLE001
        tmap, topics = {}, []
    rows, seen = [], set()
    for repo, cards in data.items():
        if str(repo).startswith("_") or not isinstance(cards, dict):
            continue
        names = [str(c) for c in cards if not str(c).startswith("_")]
        facts = {c: cr.card_facts(cards[c], world, today) for c in names}
        for c, f in facts.items():
            f["heat"] = sum(world.reply_heat(a, today) for a in cr.card_acs(cards[c]))
        blocks = cr.blocking_counts(names, facts)
        for c, f in facts.items():
            for a in cr.card_acs(cards[c]):
                if a in seen:
                    continue
                seen.add(a)
                t = tmap.get(a)
                rank = topics.index(t) if t in topics else None
                u = urgency(f, blocks.get(c, 0), cr.reply_bucket(f.get("heat", 0)))
                i = importance(f, rank)
                rows.append({"acs": a, "card": c, "repo": str(repo), "urgency": u, "importance": i,
                             "total": 0 if f.get("dead") else total(u, i), "dead": bool(f.get("dead")), "topic": t or "其他"})
    return sorted(rows, key=lambda r: -r["total"])


def card_refresh(hub, center_dir, apply=False):
    rows = card_rows(hub)
    out = {"result": "ok", "formula": FORMULA, "rows": rows[:15], "count": len(rows)}
    if apply:
        import hub_ledgers as hl
        c = hl.ctx_center(center_dir)
        if c is not None:
            out["written"] = hl.cards_write(c, rows, FORMULA)
            if out["written"]:   # AttrMoment（i13）：緊急／重要／總分變了 → 排一次重排（只在 scroll.query 開的中心）
                out["relayout"] = __import__("scroll_moment").request_attr(center_dir, "score:card")
    return out


# ------------------------------------------------------------------ ② 重複（三層）
def _item_sim(a_text, b_text):
    """item 層：沿用 item_dup 判準 → 0–100。"""
    import hub_kinds as hk
    import item_dup as idp
    ta, tb = (idp.title_slug(hk.bare_title(hk.title_of_block(x) or x.split("\n", 1)[0])) for x in (a_text, b_text))
    if ta and ta == tb and ta not in idp.GENERIC_TITLES:
        return 100
    try:
        ga, gb = idp._grams(a_text), idp._grams(b_text)
        tri = len(ga & gb) / max(1, min(len(ga), len(gb))) if ga and gb else 0.0
    except Exception:  # noqa: BLE001
        tri = 0.0
    try:
        la = {l for l in idp._sub_lines(a_text)}
        lb = {l for l in idp._sub_lines(b_text)}
        cover = len(la & lb) / len(la) if la else 0.0
    except Exception:  # noqa: BLE001
        cover = 0.0
    if cover >= idp.ITEM_DUP_COVER:
        return 95
    return int(round(100 * tri)) if tri >= idp.ITEM_DUP_PARA else int(round(60 * tri))


def repeat(uid, text, view, texts, acs_alias=None):
    """三層篩選：ACS（同 ACS 或同卡別名）→ turn（早於本則、近 REPEAT_TURNS 輪）→ item（相似度）。
    view＝hub_ledgers.items_view；texts＝{uid: 本文}（呼叫端已讀的；缺本文的帳列只比標題）。→ (分數, repeat_of｜None)。"""
    acs, turn, _item = uid.split("/")
    turn = int(turn)
    group = {acs} | set((acs_alias or {}).get(acs, ()))
    best, of = 0, None
    for u, x in view.items():                                   # 層 1：ACS
        a, t, _i = u.split("/")
        if a not in group or u == uid:
            continue
        t = int(t)
        if not (turn - REPEAT_TURNS <= t < turn):               # 層 2：turn
            continue
        other = texts.get(u) or ("## " + (x.get("title") or ""))
        s = _item_sim(text, other)                              # 層 3：item
        if s > best:
            best, of = s, u
    return best, of


# ------------------------------------------------------------------ ③ 難度
KIND_BASE = {"notice": 10, "remind": 30, "todo": 45, "iterate": 25, "review": 55, "observe": 15}
HOURS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:h|小時|hr)", re.I)
DAYS_RE = re.compile(r"(\d+)\s*(?:天|日|d)\b")
ACT_RE = re.compile(r"你(?:要|需|來|得)|請你|要你|驗收|手動|填|重載|登入|實機|親自")
ALT_RE = re.compile(r"\*\*備選\*\*|alt\b|方案\s*[A-Z一二三]|選項")


def effort(kind, text):
    """→ {score, people, time, mind, energy}（各 0–100）。"""
    t = text or ""
    base = KIND_BASE.get(kind, 20)
    acts = len(ACT_RE.findall(t))
    people = min(100, base + 15 * min(acts, 3))
    hrs = sum(float(x) for x in HOURS_RE.findall(t)) + 8 * sum(int(x) for x in DAYS_RE.findall(t))
    tm = min(100, base + (int(min(hrs, 16) * 5) if hrs else len(t) // 120))
    mind = min(100, base + 12 * min(len(ALT_RE.findall(t)), 4) + (20 if kind == "review" else 0))
    energy = min(100, 10 + len(t) // 60)
    score = int(round(0.3 * people + 0.3 * tm + 0.25 * mind + 0.15 * energy))
    return {"score": min(100, score), "people": people, "time": tm, "mind": mind, "energy": energy}


# ------------------------------------------------------------------ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description="中心卷軸評分（card 緊急重要／repeat 三層重複／effort 難度）")
    ap.add_argument("hub")
    ap.add_argument("op", choices=["card", "repeat", "effort"])
    ap.add_argument("uid", nargs="?")
    ap.add_argument("--kind", default="notice"); ap.add_argument("--text-file"); ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    import scroll_hub
    cdir = scroll_hub.resolve_center(a.hub)[0]
    if a.op == "card":
        out = card_refresh(a.hub, cdir, a.apply)
    else:
        text = Path(a.text_file).read_text(encoding="utf-8") if a.text_file else sys.stdin.read()
        if a.op == "effort":
            out = dict(effort(a.kind, text), result="ok")
        else:
            import hub_ledgers as hl
            if not a.uid:
                ap.error("repeat UID --text-file F")
            s, of = repeat(a.uid, text, hl.items_view(hl.ctx_center(cdir)), {})
            out = {"result": "ok", "repeat": s, "repeat_of": of}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
