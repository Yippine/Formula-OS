"""video_slate_research.py — ResearchQueueLaw：使用者待研究議題的結構化欄位、查詢與緊急×重要排序。

欄位（topics 條目 `research`）：state pending｜done｜dropped；by user｜ai；at；quote（使用者原話）；why；
  urgency／importance（1–5，手動覆寫；缺＝由帳本訊號推導）；done_at／done_quote（結案）。
排序（`research --rank`）：priority＝緊急度 U × 重要度 I（各 1–5），皆由帳本現成訊號推導，每條附一句理由：
  緊急度 U：基底 1；topic.timely（時事性，手動以 `timely T-x --why …` 或 `research --timely T-x --why …` 標，說明帶進理由；過 until 不算）+2；使用者原話含急迫字眼（急、最近、剛好、馬上、吵、熱、時事、爆）+1；
            有已發布片的前備關聯且該片發布 ≤ 14 天（話題正熱，補研究銜接）+1；depth ≥ 5（前備堆疊深、需先打底）-1。
  重要度 I：基底 1；與已發布片有前備關聯（prereqs 指向或被指向已發布片的主題）每個 +1（上限 +2）；
            被其他主題當前備（下游多）+1；lit gaps ≥ 2（缺口多，確實需要研究）+1。
外部時事（網路社群最近在吵什麼）程式無法自查：只能由使用者／AI 以 `--timely T-x` 或 `--urgency N` 手動標，不憑空推測。
未排序（無 --rank）＝依登記時間新→舊。只列 pending；`--all` 含 done／dropped。
"""
import datetime as _dt
import re

from video_slate_core import C, items, get, now, _put
import video_slate_lit as LIT
import video_slate_timely as TM

STATES = ("pending", "done", "dropped")
ZH = {"pending": "待研究", "done": "已研究", "dropped": "放棄"}
URGENT_RE = re.compile(r"急|最近|剛好|馬上|立刻|盡快|吵|很熱|熱門|時事|爆")
RECENT_DAYS = 14


def _tid(x):
    return x if x.startswith("T-") else "T-" + x


def _resolve(doc, target):
    return LIT.resolve_topic(doc, target)


def set_research(doc, target, state=None, quote=None, why=None, by=None, urgency=None, importance=None):
    """登記（新建預設 pending）或結案／放棄（state done|dropped 須 quote 或 why）。冪等。"""
    tid = _resolve(doc, target)
    t = get(doc, tid)
    old = dict(t.get("research") or {})
    st = state or old.get("state") or "pending"
    if st not in STATES:
        raise C.LedgerError(C.EXIT_ARGS, "research --state 須為 %s" % (STATES,))
    if st in ("done", "dropped") and not (quote or why or old.get("done_quote")):
        raise C.LedgerError(C.EXIT_ARGS, "結案（%s）須 --quote（使用者原話）或 --why" % st)
    for nm, v in (("urgency", urgency), ("importance", importance)):
        if v is not None and not 1 <= int(v) <= 5:
            raise C.LedgerError(C.EXIT_ARGS, "%s 須 1–5" % nm)
    r = dict(old)
    r["state"] = st
    r["by"] = by or old.get("by") or "user"
    r.setdefault("at", now())
    if st == "pending":
        if quote:
            r["quote"] = quote[:300]
        if why:
            r["why"] = why[:200]
        for k in ("done_at", "done_quote"):
            r.pop(k, None)
    else:
        if old.get("state") != st:
            r["done_at"] = now()
        if quote:
            r["done_quote"] = quote[:300]
        if why:
            r["why"] = why[:200]
    if urgency is not None:
        r["urgency"] = int(urgency)
    if importance is not None:
        r["importance"] = int(importance)
    if r == old:
        return {"topic": tid, "research": old, "from": old.get("state")}
    new = {k: v for k, v in t.items() if k not in ("since", "updated")}
    new["research"], new["since"] = r, t.get("since")
    _put(doc, new)
    return {"topic": tid, "research": r, "from": old.get("state")}


def _published_at(doc):
    """topic id → 最近一次發布時間（ISO 字串或 ''）；只算 stage published 的片（主原子∪covers）。"""
    out = {}
    for v in items(doc, "slate"):
        if v.get("stage") != "published":
            continue
        links = ((v.get("published") or {}).get("links")) or []
        at = max([x.get("at") or "" for x in links] or [""])
        for t in LIT.topic_ids(v):
            out[t] = max(out.get(t, ""), at)
    return out


def _days_since(iso, today):
    try:
        return (today - _dt.date.fromisoformat(iso[:10])).days
    except (ValueError, TypeError):
        return None


def score(doc, t, pub=None, today=None):
    """→ dict(urgency, importance, score, tier, reason)；全為帳本現成訊號，不外查。"""
    pub = _published_at(doc) if pub is None else pub
    today = today or _dt.date.today()
    r = t.get("research") or {}
    tid = t["id"]
    down = [x["id"] for x in items(doc, "topics") if tid in (x.get("prereqs") or []) and x.get("kind") != "gap"]
    related = set(t.get("prereqs") or []) | set(down) | set(t.get("evolves_to") or []) | set(t.get("evolves_from") or [])
    rel_pub = sorted(x for x in related if x in pub)
    why_u, why_i = [], []
    u = 1
    if TM.active(t, today):
        u += 2
        why_u.append(TM.note(t, today))
    if URGENT_RE.search(r.get("quote") or ""):
        u += 1
        why_u.append("原話含急迫字眼")
    fresh = [x for x in rel_pub if (_days_since(pub[x], today) is not None and _days_since(pub[x], today) <= RECENT_DAYS)]
    if fresh:
        u += 1
        why_u.append("關聯片 %d 天內剛發布" % RECENT_DAYS)
    if (t.get("depth") or 0) >= 5:
        u -= 1
        why_u.append("depth %s 需先打底" % t.get("depth"))
    i = 1
    if rel_pub:
        i += min(len(rel_pub), 2)
        why_i.append("關聯 %d 部已發布片" % len(rel_pub))
    if down:
        i += 1
        why_i.append("%d 個下游主題以它為前備" % len(down))
    if len((t.get("lit") or {}).get("gaps") or []) >= 2:
        i += 1
        why_i.append("文獻缺口 %d 項" % len(t["lit"]["gaps"]))
    manual = []
    if r.get("urgency"):
        u = int(r["urgency"])
        manual.append("緊急度手動 %d" % u)
    if r.get("importance"):
        i = int(r["importance"])
        manual.append("重要度手動 %d" % i)
    u, i = max(1, min(5, u)), max(1, min(5, i))
    s = u * i
    tier = "緊急且重要" if u >= 3 and i >= 3 else "緊急" if u >= 3 else "重要" if i >= 3 else "可緩"
    parts = manual + (["緊急：" + "、".join(why_u)] if why_u else []) + (["重要：" + "、".join(why_i)] if why_i else [])
    return {"urgency": u, "importance": i, "score": s, "tier": tier,
            "reason": "；".join(parts) or "無加權訊號（基底 1×1）"}


def rows(doc, channel=None, rank=False, all_states=False, today=None):
    pub = _published_at(doc)
    out = []
    for t in items(doc, "topics"):
        r = t.get("research")
        if not r or (not all_states and r.get("state") != "pending"):
            continue
        if channel and t.get("channel") != channel:
            continue
        row = {"topic": t["id"], "title": t.get("title"), "channel": t.get("channel"), "state": r.get("state"),
               "at": r.get("at"), "quote": r.get("quote"), "timely": TM.active(t, today)}
        row.update(score(doc, t, pub, today))
        out.append(row)
    if rank:
        out.sort(key=lambda x: (-x["score"], -x["urgency"], x["at"] or ""))
        for n, x in enumerate(out, 1):
            x["rank"] = n
    else:
        out.sort(key=lambda x: x["at"] or "", reverse=True)
    return out


def counts(doc):
    c = {s: 0 for s in STATES}
    for t in items(doc, "topics"):
        s = (t.get("research") or {}).get("state")
        if s in c:
            c[s] += 1
    return c


def line(r, rank):
    head = "%s%s〈%s〉" % ("%d. " % r["rank"] if rank and "rank" in r else "", r["topic"], r["title"])
    return head + ("\n   [%s U%d×I%d=%d]%s %s" % (r["tier"], r["urgency"], r["importance"], r["score"],
                                                  "［時事］" if r["timely"] else "", r["reason"]))


def register(sub, common):
    p = common(sub.add_parser("research"))
    p.add_argument("target", nargs="?", help="list（預設）｜T-x（登記／結案）")
    p.add_argument("--rank", action="store_true", help="依緊急×重要排序並附理由")
    p.add_argument("--all", action="store_true", help="含 done／dropped")
    p.add_argument("--channel")
    p.add_argument("--state", choices=STATES)
    p.add_argument("--quote", help="使用者原話")
    p.add_argument("--why")
    p.add_argument("--urgency", type=int, help="手動覆寫緊急度 1–5")
    p.add_argument("--importance", type=int, help="手動覆寫重要度 1–5")
    p.add_argument("--timely", nargs="*", metavar="T-x", help="手動標時事性（無值＝標 target）")
    p.add_argument("--until", help="時效截止 yyMMdd（配 --timely）")
    p.add_argument("--no-timely", action="store_true", help="撤銷 target 的時事性旗標")


def cmd_research(a, VS):
    ctx = VS.ctx_of(a)
    if a.target in (None, "list") and a.timely is None:
        doc = VS.read_doc(ctx)
        rs = rows(doc, a.channel, a.rank, a.all)
        VS.emit(a, {"rows": rs, "counts": counts(doc)},
                "\n".join(line(r, a.rank) for r in rs) or "（無待研究議題）")
        return 0
    if a.timely is not None:
        tids = list(a.timely) or ([a.target] if a.target not in (None, "list") else [])
        if not tids:
            raise C.LedgerError(C.EXIT_ARGS, "--timely 須給 T-x 或以 target 指定")
        info = VS.mutate(ctx, lambda doc: {"timely": [TM.set_timely(doc, x, a.why, a.quote, a.until) for x in tids]},
                         {"op": "research-timely", "topics": tids})
        VS.emit(a, info, "✔ 時事性已標：%s%s" % ("、".join(tids), "" if info["changed"] else "（無變更）"))
        return 0
    if a.no_timely:
        info = VS.mutate(ctx, lambda doc: TM.set_timely(doc, a.target, off=True), {"op": "research-timely", "topic": a.target})
        VS.emit(a, info, "✔ %s 時事性已撤銷" % info["topic"])
        return 0
    info = VS.mutate(ctx, lambda doc: set_research(doc, a.target, a.state, a.quote, a.why, "user", a.urgency, a.importance),
                     {"op": "research", "target": a.target, "state": a.state})
    VS.emit(a, info, "✔ %s 研究態 %s → %s%s" % (info["topic"], ZH.get(info.get("from"), "未登記"),
                                              ZH[info["research"]["state"]], "" if info["changed"] else "（無變更）"))
    return 0
