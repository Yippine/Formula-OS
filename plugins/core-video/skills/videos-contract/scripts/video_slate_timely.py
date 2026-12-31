"""video_slate_timely.py — TimelyLaw：任何原子主題都能記時效性＋說明，排序有依據。

使用者回饋

topic.timely 形態（舊值 true／false 相容）：
  False／缺＝無；True＝舊式（有時效、無說明）；dict {on, why, quote?, at, until?（yyMMdd，過了自動不算）, by}。
active(t, today)＝on 且未過 until。純函式，無外部依賴（video_slate_core.level／research 排序共用）。
"""
import datetime as _dt


def norm(v):
    """timely 原值 → dict（on／why／quote／at／until／by）；無＝{'on': False}。"""
    if isinstance(v, dict):
        return dict(v, on=bool(v.get("on", True)))
    return {"on": bool(v)}


def _until_date(s):
    try:
        s = str(s)
        return _dt.date(2000 + int(s[:2]), int(s[2:4]), int(s[4:6]))
    except (ValueError, TypeError):
        return None


def expired(v, today=None):
    d = _until_date(norm(v).get("until"))
    return bool(d and d < (today or _dt.date.today()))


def active(t, today=None):
    """t＝topic（或含 timely 欄的 slate 條目）；有時效標記且未過 until。"""
    v = (t or {}).get("timely")
    return bool(v) and norm(v)["on"] and not expired(v, today)


def note(t, today=None):
    """排序理由用一句：時效旗標＋說明（＋期限）；非 active → ''。"""
    if not active(t, today):
        return ""
    n = norm(t.get("timely"))
    s = "時事性旗標"
    if n.get("why"):
        s += "（%s）" % n["why"]
    if n.get("until"):
        s += "［至 %s］" % n["until"]
    return s


def set_timely(doc, target, why=None, quote=None, until=None, off=False, by="user"):
    from video_slate_core import C, get, now, _put
    import video_slate_lit as LIT
    tid = LIT.resolve_topic(doc, target)
    t = get(doc, tid)
    old = t.get("timely")
    if off:
        val = False
    else:
        if not why and not (isinstance(old, dict) and old.get("why")):
            raise C.LedgerError(C.EXIT_ARGS, "標時效性須 --why（說明為何有時效，排序才有依據）")
        if until is not None and _until_date(until) is None:
            raise C.LedgerError(C.EXIT_ARGS, "--until 須為 yyMMdd（如 261205）")
        n = norm(old) if old else {}
        val = {"on": True, "why": (why or n.get("why") or "")[:200], "at": n.get("at") or now(), "by": by or n.get("by") or "user"}
        q = quote or n.get("quote")
        if q:
            val["quote"] = q[:300]
        u = until or n.get("until")
        if u:
            val["until"] = str(u)
    if val == old or (not val and not old):
        return {"topic": tid, "timely": old or False, "changed": False}
    new = {k: v for k, v in t.items() if k not in ("since", "updated")}
    new["timely"], new["since"] = val, t.get("since")
    _put(doc, new)
    return {"topic": tid, "timely": val, "changed": True}


def rows(doc, today=None):
    from video_slate_core import items
    out = []
    for t in items(doc, "topics"):
        v = t.get("timely")
        if not v:
            continue
        n = norm(v)
        out.append({"topic": t["id"], "title": t.get("title"), "channel": t.get("channel"), "active": active(t, today),
                    "expired": expired(v, today), "why": n.get("why"), "quote": n.get("quote"), "at": n.get("at"),
                    "until": n.get("until"), "by": n.get("by")})
    return sorted(out, key=lambda x: (not x["active"], x["at"] or ""))


def register(sub, common):
    p = common(sub.add_parser("timely"))
    p.add_argument("target", nargs="?", help="T-x（標／撤）；無＝列出所有時效標記")
    p.add_argument("--why", help="時效說明（標時須附）")
    p.add_argument("--quote", help="使用者原話")
    p.add_argument("--until", help="時效截止 yyMMdd，過了自動不算")
    p.add_argument("--off", action="store_true", help="撤銷時效標記")


def cmd_timely(a, VS):
    ctx = VS.ctx_of(a)
    if not a.target:
        rs = rows(VS.read_doc(ctx))
        VS.emit(a, {"rows": rs}, "\n".join(
            "%s%s〈%s〉%s｜%s%s" % (r["topic"], "" if r["active"] else "（已過期）" if r["expired"] else "", r["title"],
                               "" if not r["until"] else "［至 %s］" % r["until"], r["why"] or "（無說明）",
                               "｜原話：" + r["quote"] if r["quote"] else "") for r in rs) or "（無時效標記）")
        return 0
    info = VS.mutate(ctx, lambda doc: set_timely(doc, a.target, a.why, a.quote, a.until, a.off),
                     {"op": "timely", "target": a.target, "off": a.off})
    VS.emit(a, info, "✔ %s 時效%s%s" % (info["topic"], "已撤銷" if a.off else "已標", "" if info["changed"] else "（無變更）"))
    return 0
