"""節慶旗標：日期規則（國曆／農曆表／第 n 個星期幾／節氣）、連假窗、生成提醒窗、配額。資料＝references/festivals-tw.yaml。"""
import datetime as dt
from pathlib import Path

from castlib import REF, load_yaml, read_fm

SHEETS = ("pose", "actexp")


def _term(year, term):
    y = year % 100
    if term == "qingming":
        return dt.date(year, 4, int(y * 0.2422 + 4.81) - y // 4)
    if term == "dongzhi":
        return dt.date(year, 12, int(y * 0.2422 + 21.94) - y // 4)
    raise ValueError(term)


def _lunar(fest_doc, key, year):
    for row in (fest_doc.get("lunar_table") or {}).values():
        v = row.get(key)
        if v is None:
            continue
        d = v if isinstance(v, dt.date) else dt.date.fromisoformat(str(v))
        if d.year == year:
            return d
    raise SystemExit("✗ lunar_table 無 %d 年的 %s；請補 festivals-tw.yaml" % (year, key))


def _nth_weekday(year, month, weekday, n):
    d = dt.date(year, month, 1)
    d += dt.timedelta(days=(weekday - d.weekday()) % 7)
    return d + dt.timedelta(weeks=n - 1)


def _is_weekend(d):
    return d.weekday() >= 5


def festival_window(f, year, doc):
    """→ dict(main, show=(起, 迄), off=(起, 迄)|None, gen=(起, 迄))。"""
    r = f["rule"]
    T = r["type"]
    holidays = set()
    if T == "solar":
        mm, dd = map(int, r["md"].split("-"))
        main = dt.date(year, mm, dd)
    elif T == "lunar":
        main = _lunar(doc, r["key"], year)
    elif T == "nth_weekday":
        main = _nth_weekday(year, r["month"], r["weekday"], r["n"])
    elif T == "term":
        main = _term(year, r["term"])
    elif T == "children_qingming":
        kids, qm = dt.date(year, 4, 4), _term(year, "qingming")
        if qm == kids:
            kids += dt.timedelta(days=1 if qm.weekday() == 3 else -1)     # 同日：前一日放假；逢週四改後一日
        main = min(kids, qm)
        holidays = {kids, qm}
    else:
        raise ValueError(T)
    span = f.get("span") or [0, 0]
    show = [main + dt.timedelta(days=span[0]), main + dt.timedelta(days=span[1])]
    if f.get("holiday_offsets") is not None and T != "children_qingming":
        holidays = {main + dt.timedelta(days=o) for o in f["holiday_offsets"]}
    off = None
    if holidays:
        h = set(holidays)
        if f["id"] == "lunar-new-year":
            extra, d = sum(1 for x in holidays if _is_weekend(x)), max(holidays)
            while extra:
                d += dt.timedelta(days=1)
                if not _is_weekend(d):
                    h.add(d)
                    extra -= 1
        else:
            for x in sorted(holidays):
                step = -1 if x.weekday() == 5 else 1 if x.weekday() == 6 else 0
                d = x
                while step:
                    d += dt.timedelta(days=step)
                    if not _is_weekend(d) and d not in h:
                        h.add(d)
                        break
        a, b = min(h), max(h)
        while _is_weekend(a - dt.timedelta(days=1)) or (a - dt.timedelta(days=1)) in h:
            a -= dt.timedelta(days=1)
        while _is_weekend(b + dt.timedelta(days=1)) or (b + dt.timedelta(days=1)) in h:
            b += dt.timedelta(days=1)
        off = (a, b)
        show = [min(show[0], a), max(show[1], b)]
    lead = f.get("lead") or doc.get("lead_default") or [14, 7]
    gen = (show[0] - dt.timedelta(days=lead[0]), show[0] - dt.timedelta(days=lead[1]))
    return {"main": main, "show": tuple(show), "off": off, "gen": gen}


def festival_doc():
    return load_yaml(REF / "festivals-tw.yaml")


def festival_quota(pool, fid):
    """→ {(char, sheet): [year...]}（已有 prompt 的年份）。"""
    out = {}
    for p in Path(pool).glob("*.prompt.md"):
        fm, _ = read_fm(p)
        if fm.get("festival") == fid:
            out.setdefault((fm.get("char"), fm.get("sheet")), []).append(fm.get("year"))
    return out


def festivals_due(doc, today, horizon, pool=None, chars=()):
    out = []
    for f in doc["festivals"]:
        if f.get("enabled") is False:
            continue
        for y in (today.year, today.year + 1):
            try:
                w = festival_window(f, y, doc)
            except SystemExit:
                continue
            if w["show"][1] < today or w["gen"][0] > today + dt.timedelta(days=horizon):
                continue
            state = ("生成窗中" if w["gen"][0] <= today <= w["gen"][1] else
                     "已過生成窗（盡快）" if w["gen"][1] < today else "即將進入生成窗")
            q = festival_quota(pool, f["id"]) if pool else {}
            quota = {"%s-%s" % (c, s): ("有 %s" % ",".join(map(str, q[(c, s)])) if (c, s) in q else "缺")
                     for c in chars for s in SHEETS}
            out.append({"id": f["id"], "name": f["name"], "tier": f["tier"], "year": y, "state": state,
                        "main": w["main"].isoformat(), "show": [d.isoformat() for d in w["show"]],
                        "gen": [d.isoformat() for d in w["gen"]], "quota": quota})
    return sorted(out, key=lambda r: r["gen"][0])



def print_table(doc, year):
    print("| 節慶 | 本土／國外 | 級 | 主日 | 造型期 | 連假 | 生成提醒窗 |\n|---|---|---|---|---|---|---|")
    md = lambda d: d.strftime("%m/%d")  # noqa: E731
    for f in doc["festivals"]:
        w = festival_window(f, year, doc)
        off = "%s～%s" % (md(w["off"][0]), md(w["off"][1])) if w["off"] else "—"
        print("| %s%s | %s | %s | %s | %s～%s | %s | %s～%s |" % (f["name"], "（不換造型）" if f.get("enabled") is False else "", f["origin"], f["tier"],
              w["main"].isoformat(), md(w["show"][0]), md(w["show"][1]), off, md(w["gen"][0]), md(w["gen"][1])))


def print_due(rows):
    for r in rows:
        print("%s %s（%s級）｜%s｜造型期 %s～%s｜生成窗 %s～%s｜%s" % (r["year"], r["name"], r["tier"], r["state"], r["show"][0], r["show"][1],
              r["gen"][0], r["gen"][1], "、".join("%s %s" % kv for kv in r["quota"].items())))
