#!/usr/bin/env python3
"""stagger_check.py — schedule 錯峰機械檢查（SlotLaw／JitterLaw／LedgerLaw）。

SlotLaw：一天切成 15 分鐘一格，每格只放一支排程的啟動。輕佔 1 格、中佔 2 格、
重佔 max(4, ⌈(p95＋15分)/15分⌉) 格，從啟動所在格起算；佔用範圍內不准別的排程啟動。
next.follows_from＝prev（同家族備援）或 prev ∈ next.blocked_by（前者做完才跑）豁免。
只檢查 status=active 且有 cron（牆鐘）的條目；every（相對間隔）、事件與 wake_source（叫醒來源）
無固定時刻，列為 relative，靠 ExclusionLaw（全機鎖）防疊跑。
"""
import math
import re

import cron_expr

WEIGHTS = ("L", "M", "H")
SLOT_MIN = 15
SLOTS_PER_WEEK = 7 * 1440 // SLOT_MIN
WEEK = 7 * 1440
SLOT_COUNT = {"L": 1, "M": 2}   # H＝max(4, ⌈(p95＋15)/15⌉)
HEAVY_MIN_SLOTS = 4
DEFAULT_WINDOW = {"L": "4h", "M": "6h", "H": "12h"}   # 補試時間範圍預設（依體量）
SUGGEST_MINUTES = (7, 22, 37, 52)   # 每格內偏離 :00／:30 的建議分鐘


def minutes(text):
    """'5min'／'2h'／'90s'／'1d' → 分鐘（float）；無法解析回 None。"""
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(s|min|h|d)", str(text or "").strip())
    if not m:
        return None
    v, u = float(m.group(1)), m.group(2)
    return v / 60 if u == "s" else v * {"min": 1, "h": 60, "d": 1440}[u]


def slots(e):
    """佔用格數：L 1／M 2／H max(4, ⌈(p95＋15)/15⌉)；未標體量以 1 格計（LedgerLaw 另警告）。"""
    if e.get("weight") == "H":
        return max(HEAVY_MIN_SLOTS, math.ceil(((minutes(e.get("p95")) or 0) + SLOT_MIN) / SLOT_MIN))
    return SLOT_COUNT.get(e.get("weight"), 1)


def exempt(prev, nxt):
    """先後關係豁免：nxt 是 prev 的備援／後續（follows_from），或 nxt 要等 prev 做完（blocked_by）。"""
    return nxt.get("follows_from") == prev.get("slug") or prev.get("slug") in (nxt.get("blocked_by") or [])


def ledger_missing(e):
    miss = [k for k in ("weight", "p95", "idempotent") if e.get(k) in (None, "")]
    if e.get("weight") not in (None, "") and e.get("weight") not in WEIGHTS:
        miss.append(f"weight={e.get('weight')}∉L/M/H")
    if (e.get("cron") or e.get("every")) and (e.get("trigger") or {}).get("catch_up") and e.get("catch_up_window") in (None, ""):
        miss.append(f"catch_up_window（預設 {DEFAULT_WINDOW.get(e.get('weight'), '4h')}）")
    return miss


def week_starts(e):
    """一週內各次啟動的分鐘序（0＝週日 00:00）。"""
    c = cron_expr.parse(e["cron"])
    f, r = c["fields"], c["restricted"]
    days = sorted({d % 7 for d in f["dow"]}) if r["dow"] else range(7)
    return [d * 1440 + h * 60 + m for d in days for h in f["hour"] for m in f["minute"]]


def _hm(m):
    return f"{m // 60 % 24:02d}:{m % 60:02d}"


def _days(ds):
    ds = sorted(set(ds))
    return "每日" if len(ds) == 7 else "週" + "".join("日一二三四五六"[d] for d in ds)


def _entry_warns(e, known):
    out = []
    miss = ledger_missing(e)
    if miss:
        out.append(f"LedgerLaw {e['slug']} 缺：{', '.join(miss)}（schedule-update 補）")
    refs = list(e.get("blocked_by") or []) + ([e["follows_from"]] if e.get("follows_from") else [])
    out += [f"先後關係 {e['slug']} 指向不存在的 slug：{r}" for r in refs if r not in known]
    return out


def _collect(entries):
    warns, relative, starts, fails = [], [], [], []
    known = {e.get("slug") for e in entries if "_error" not in e}
    for e in entries:
        if e.get("status") != "active" or "_error" in e:
            continue
        warns += _entry_warns(e, known)
        if not e.get("cron") or e.get("wake_source"):
            relative.append(f"{e['slug']}（{e.get('every') or (e.get('trigger') or {}).get('event') or e.get('cron') or '—'}，weight={e.get('weight')}）")
            continue
        try:
            ts = week_starts(e)
        except cron_expr.CronError as err:
            fails.append({"tod": None, "msg": f"{e['slug']} cron 無法展開：{err}", "slugs": (e["slug"],)})
            continue
        if {t % 60 for t in ts} & {0, 30} and not e.get("jitter_waiver"):
            warns.append(f"JitterLaw {e['slug']} 分鐘落在 :00／:30（{e['cron']}）")
        starts += [(t, e) for t in ts]
    starts.sort(key=lambda x: x[0])
    return warns, relative, starts, fails


def _same_slot_dup(t0, p, t1, q, k):
    """同一格的兩支會互相掃到：只報先啟動者（同刻取 slug 小者），避免重複。"""
    return k == 0 and (t1 < t0 or (t1 == t0 and q["slug"] < p["slug"]))


def _slot_law(starts, agg):
    """SlotLaw：prev 佔用的格內不得有他者啟動；先後關係豁免（同一格任一方向皆可）。"""
    by_slot = {}
    for t, e in starts:
        by_slot.setdefault(t // SLOT_MIN, []).append((t, e))
    for t0, p in starts:
        n, s0 = slots(p), t0 // SLOT_MIN
        for k in range(n):
            for t1, q in by_slot.get((s0 + k) % SLOTS_PER_WEEK, []):
                if q["slug"] == p["slug"] or _same_slot_dup(t0, p, t1, q, k):
                    continue
                if exempt(p, q) or (k == 0 and exempt(q, p)):
                    continue
                end = (s0 + n) * SLOT_MIN
                label = f"{p['slug']}({p.get('weight')}，佔 {n} 格到 {_hm(end)}) → {q['slug']} {_hm(t1 % 1440)}"
                agg.setdefault((t0 % 1440, label, p["slug"], q["slug"]), []).append(t0 // 1440)


def check(entries):
    """回傳 dict：fails[{tod,msg,slugs}]、warns、relative、timeline。同時刻跨週別合併顯示。"""
    warns, relative, starts, fails = _collect(entries)
    agg = {}
    _slot_law(starts, agg)
    for key, ds in sorted(agg.items(), key=lambda x: x[0][0]):
        fails.append({"tod": key[0], "msg": f"SlotLaw {_days(ds)} {_hm(key[0])} {key[1]}：落在佔用格內", "slugs": (key[2], key[3])})
    timeline = sorted({(t % 1440, e["slug"], e.get("weight"), slots(e)) for t, e in starts})
    return {"fails": fails, "warns": warns, "relative": relative, "timeline": timeline}


def conflicts_of(entries, slug):
    """entries 中牽涉 slug 的 fail 訊息。"""
    return [f["msg"] for f in check(entries)["fails"] if slug in f["slugs"]]


def _with_cron(cand, cron):
    return {**cand, "cron": cron}


def suggest(entries, cand, limit=5):
    """給新排程建議可用 cron：先保留原小時只換分鐘；單次排程再掃整天 96 格。回傳通過 SlotLaw 的前 limit 個。"""
    if not cand.get("cron"):
        return []
    parts = cand["cron"].split()
    others = [e for e in entries if e.get("slug") != cand.get("slug")]
    tried, out = [], []
    for m in SUGGEST_MINUTES:
        tried.append(" ".join([str(m), *parts[1:]]))
    if parts[0].isdigit() and parts[1].isdigit():
        tried += [f"{m} {h} {' '.join(parts[2:])}" for h in range(24) for m in SUGGEST_MINUTES]
    for cron in tried:
        if cron not in out and not conflicts_of(others + [_with_cron(cand, cron)], cand.get("slug")):
            out.append(cron)
        if len(out) >= limit:
            break
    return out


def report(res, window=None):
    """window＝(lo, hi) 分鐘：時間軸與 fail 只看該時段（prev 啟動落在窗內）；回傳 (文字, 窗內 fail 數)。"""
    lines = []
    tl, fails = res["timeline"], res["fails"]
    if window:
        lo, hi = window
        tl = [x for x in tl if lo <= x[0] <= hi]
        fails = [f for f in fails if f["tod"] is None or lo <= f["tod"] <= hi]
    lines.append("時刻   weight  佔格  佔用到  slug")
    for m, slug, w, n in tl:
        lines.append(f"{_hm(m)}  {w or '?':6}  {n:>2}格  {_hm((m // SLOT_MIN + n) * SLOT_MIN)}   {slug}")
    if res["relative"]:
        lines.append("relative（無牆鐘，靠 ExclusionLaw 鎖）：" + "；".join(res["relative"]))
    for f in fails:
        lines.append(f"✗ {f['msg']}")
    for x in res["warns"]:
        lines.append(f"⚠ {x}")
    scope = f"{_hm(window[0])}–{_hm(window[1])}" if window else "全日"
    lines.append(f"stagger[{scope}]：" + ("FAIL" if fails else "PASS") + f"（fail {len(fails)}／warn {len(res['warns'])}）")
    return "\n".join(lines), len(fails)
