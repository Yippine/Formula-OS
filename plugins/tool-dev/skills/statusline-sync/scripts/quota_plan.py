#!/usr/bin/env python3
"""quota_plan — 用完模式：給截止時間，算最多能用多少、還要幾輪 5 小時、券何時按、先開先停哪些卡（唯讀）
定義：每週額度由 5 小時額度一輪一輪餵出來，所以上限＝min(每週剩餘＋重置補的, 剩餘輪數 × 每輪折算)。
規則：
  R1 唯讀，只給建議；開窗、停卡、按重置券都由人或中心做
  R2 每輪折算（5 小時滿一輪＝每週幾 %）從歷史算：同一輪內兩者增幅各自加總後相除；每週只有整數，故附誤差範圍；5 小時合計增幅不到 MIN_FIVE → 用 FALLBACK 並標明
  R3 模擬以分鐘推進：每週滿或本輪滿就停住；本輪過期後，下一輪從恢復使用那刻起算 5 小時
  R4 重置券：例行每週重置照原時間（官方說明 support.claude.com/en/articles/17007452）；「完整重設」會不會一併補滿 5 小時額度官方沒寫 → 兩種都算
  R5 先開＝--first 點名 → 目標帳 running 且近 1 小時沒動的卡；先停＝近 1 小時用最兇、且不在 --first／--last 的卡
架構：CLI quota_plan.py --until "MM/DD HH:MM" [--coupon "MM/DD HH:MM"]… [--rate N] [--first 卡,卡] [--last 卡,卡] [--hub 名] [--json]；
      匯入 quota_status／quota_guard／quota_usage；test=tests/test_quota_plan.py
流程：δ = 讀快照＋歷史 → 每輪折算(R2) → 模擬各情境(R3,R4) → 排卡(R5) → 印
"""
import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quota_guard as G  # noqa: E402
import quota_status as Q  # noqa: E402
import quota_usage as U  # noqa: E402

LEN5, WEEK, MIN_FIVE, FALLBACK = 5 * 3600, 7 * 86400, 40, 12.8
clock = lambda t: time.strftime("%m/%d %H:%M", time.localtime(t))


def per_round(rows: list) -> dict:
    """→ {value, low, high, five, week, measured}：5 小時用滿一輪＝每週幾 %。"""
    five, week, seen = 0.0, 0.0, 0
    by = defaultdict(list)
    for r in rows:
        if r["window"] == "five_hour":
            by[r["resets_at"]].append(r)
    weekly = sorted((r for r in rows if r["window"] == "seven_day"), key=lambda r: r["ts"])
    for rs in by.values():
        rs.sort(key=lambda r: r["ts"])
        a, b = rs[0]["ts"], rs[-1]["ts"]
        w = [r for r in weekly if a <= r["ts"] <= b]
        if len(w) < 2 or w[0]["resets_at"] != w[-1]["resets_at"]:
            continue
        five += rs[-1]["used"] - rs[0]["used"]
        week += w[-1]["used"] - w[0]["used"]
        seen += 1
    if five < MIN_FIVE or week <= 0:
        return {"value": FALLBACK, "low": None, "high": None, "five": five, "week": week, "measured": False}
    err = seen ** .5                                # 每段頭尾各差不到 1 個整數點，誤差彼此獨立
    return {"value": 100 * week / five, "low": 100 * max(week - err, 0) / five, "high": 100 * (week + err) / five,
            "five": five, "week": week, "measured": True}


def simulate(now, until, five, five_reset, week, week_reset, k, rate, coupon=None, coupon_five=False) -> dict:
    """rate＝每小時用掉 5 小時額度的幾 %。→ {spent（每週 %）, full_at（每週第一次滿）, idle（因每週滿而停住的秒）, rounds, wasted（按券時作廢的 %）}"""
    spent, idle, rounds, full_at, wasted, step = 0.0, 0, 0.0, None, 0.0, 60
    t, fired = now, coupon is None
    while t < until:
        if t >= week_reset:
            week, week_reset = 0.0, week_reset + WEEK
        if not fired and t >= coupon:
            fired, wasted, week = True, 100 - week, 0.0
            if coupon_five:
                five, five_reset = 0.0, t + LEN5
        if t >= five_reset:
            five = 0.0
        if week >= 100 - 1e-9:
            full_at = full_at or t
            idle += step
        else:
            if t >= five_reset:
                five_reset = t + LEN5
            d5 = min(rate * step / 3600, 100 - five, (100 - week) * 100 / k)
            five, week = five + d5, week + d5 * k / 100
            spent, rounds = spent + d5 * k / 100, rounds + d5 / 100
        t += step
    if week >= 100 - 1e-9:
        full_at = full_at or until
    return {"spent": spent, "full_at": full_at, "idle": idle, "rounds": rounds, "wasted": wasted, "week_end": week}


def rate_now(rows: list, cur: dict) -> float:
    """最近 1 小時（同一輪）的速度，%／小時；資料不足 → 0。"""
    pts = [r for r in rows if r["window"] == "five_hour" and r["resets_at"] == cur["resets_at"] and cur["ts"] - 3600 <= r["ts"] <= cur["ts"]]
    if not pts or cur["ts"] - pts[0]["ts"] < 600:
        return 0.0
    return max(0.0, cur["used_percentage"] - pts[0]["used"]) / (cur["ts"] - pts[0]["ts"]) * 3600


def rank(table: dict, goals: dict, first: list, last: list) -> dict:
    """→ {open: 先開, stop: 先停（最兇在前）}"""
    idle = [a for a, st in goals.items() if st == "running" and a not in table and a not in last]
    opened = first + [a for a in idle if a not in first]
    stop = [a for a in table if a not in first and a not in last and a != U.UNBOUND]
    return {"open": opened, "stop": stop}


def goals(hub: str) -> dict:
    for source in G._xpkg_dirs("persona_paths.py", Path(__file__).resolve().parents[3], kind="hooks"):
        if source.is_file():
            sys.path.insert(0, str(source.parent))
            break
    import persona_paths as PP

    es = G.load(PP.hub_monitor_path(G.root(), hub)).get("entries") or {}
    return {e.get("acs") or k.split(":")[-1]: e.get("state") for k, e in es.items()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="用完模式：到截止時間最多能用多少（唯讀）")
    ap.add_argument("--until", required=True, type=G.when, metavar='"MM/DD HH:MM"')
    ap.add_argument("--coupon", action="append", default=[], type=G.when, metavar='"MM/DD HH:MM"', help="假設這時按重置券，可重複給來比較")
    ap.add_argument("--rate", type=float, help="假設的速度（每小時用掉 5 小時額度的幾 %%）；沒給＝最近 1 小時實測")
    ap.add_argument("--first", default="", help="點名先開的卡，逗號分隔")
    ap.add_argument("--last", default="", help="最後才停的卡，逗號分隔")
    ap.add_argument("--hub", default="personal")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    now, snap, rows = time.time(), G.load(Q.snapshot_path()), G.rows()
    ev = {k: Q.evaluate(k, snap, now, G.MAX_AGE) for k in Q.WINDOWS}
    f, w = ev["five_hour"], ev["seven_day"]
    if a.until <= now:
        print("截止時間已過")
        return 2
    if w["state"] != "ok" or f["state"] not in ("ok", "reset"):
        print("額度資料過期或沒有，不推估：" + "｜".join(Q.render(k, e, now) for k, e in ev.items()))
        return 3
    five, reset5 = (f["used_percentage"], f["resets_at"]) if f["state"] == "ok" else (0.0, now)
    seen = {(r["window"], r["ts"]) for r in rows}   # 快照比歷史新的樣本一起算（不寫檔）
    rows += [{"window": k, "ts": s[0], "used": s[1], "resets_at": s[2]} for k in Q.WINDOWS
             for s in (snap.get("samples") or {}).get(k) or [] if (k, s[0]) not in seen]
    rows.sort(key=lambda r: r["ts"])
    k = per_round(rows)
    pace = a.rate if a.rate is not None else (rate_now(rows, f) if f["state"] == "ok" else 0.0)
    sim = lambda rate, **kw: simulate(now, a.until, five, reset5, w["used_percentage"], w["resets_at"], k["value"], rate, **kw)
    cap = sim(1e6)
    res = {"now": now, "until": a.until, "per_round": k, "rate": pace, "week_used": w["used_percentage"], "five_used": five,
           "cap": cap, "at_pace": sim(pace), "coupons": [
               {"at": c, "five": b, "cap": sim(1e6, coupon=c, coupon_five=b), "at_pace": sim(pace, coupon=c, coupon_five=b)}
               for c in a.coupon for b in (False, True)]}
    split = lambda s: [x for x in s.split(",") if x]
    last = split(a.last) or list(G.rules().get("last") or [])
    table = U.table(U.scan(now - 3600), 1)
    res["cards"] = {**rank(table, goals(a.hub), split(a.first), last), "usd_per_hour": {c: v["usd"] for c, v in table.items()}}
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
        return 0
    rng = f"，誤差約 {k['low']:.1f}～{k['high']:.1f}%" if k["measured"] else "，歷史不足，用預設值"
    print(f"5 小時用滿一輪≈每週 {k['value']:.1f}%{rng}")
    print(f"現在：每週 {w['used_percentage']:g}%、5 小時 {five:g}%，速度每小時 {pace:.0f}%（5 小時額度）")
    fin = lambda s: f"每週再用 {s['spent']:.0f}%（{s['rounds']:.1f} 輪）" + (f"，{clock(s['full_at'])} 每週用完" if s["full_at"] else f"，到時每週 {s['week_end']:.0f}%")
    print(f"到 {clock(a.until)}｜上限 {fin(cap)}｜照現在速度 {fin(res['at_pace'])}")
    for c in res["coupons"]:
        tag = "券也重置 5 小時" if c["five"] else "券只重置每週"
        p = c["at_pace"]
        print(f"{clock(c['at'])} 按券（{tag}）｜上限 {c['cap']['spent']:.0f}%｜照現在速度 {p['spent']:.0f}%，作廢舊額度 {p['wasted']:.0f}%，停住 {p['idle'] / 3600:.1f} 小時")
    if a.coupon:
        print("按券不改變原本的每週重置時間（官方說明）；會不會連 5 小時一起補滿，官方沒寫，所以兩種都列")
    if cap["spent"] > res["at_pace"]["spent"] + 2:
        need = next((r for r in range(5, 101, 5) if sim(r)["spent"] >= cap["spent"] * .97), 100)
        print(f"要接近上限：速度約每小時 {need}%" + (f"，是現在的 {need / pace:.1f} 倍" if pace else "") + "；先確認紅綠燈是綠的再加開")
    print("先開：" + ("、".join(res["cards"]["open"]) or "無"))
    print("太快或硬體吃緊時先停：" + ("、".join(f"{c}（近 1 小時 ${table[c]['usd']:.1f}）" for c in res["cards"]["stop"][:5]) or "無"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
