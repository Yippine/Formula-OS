#!/usr/bin/env python3
"""求真螺旋 DepthLaw 判級器（SSOT＝references/truth-spiral.formula.md §十二）。

frame：題目特徵 → 連續深度 d∈[0,1] → 各參數（輪數、預算、掃碼上限、門檻）。
lift ：每輪 HaltCheck 帶入升維觸發 → 加深（回溯前提＋螺旋升維）或觸頂停機呈報。
輸出：--json 完整 JSON（寫入 Ledger.frame.depth／rounds[n].lift），否則一行摘要。
"""
import argparse
import json
import sys

KIND = {"fact": 0.1, "select": 0.4, "mechanism": 0.6, "frontier": 0.85}
TRIGGERS = ("contradiction", "premise", "breakthrough")
BACKTRACK = {
    "contradiction": "升維改題：找使兩方同真的條件／更高層變數，Q' 取代 Q_n",
    "premise": "回溯 Frame：重寫被推翻的 H_i／GoalCard 前提，重算受影響主張",
    "breakthrough": "LiftVerify：專輪取 A／B 證據驗突破解，未驗不改主推薦",
}
LIFT_STEP = 0.2       # 每個觸發加深量
LIFT_STEP_MAX = 0.4   # 單次升維加深上限
LIFTS_MAX = 2         # 全程升維次數上限
ROUNDS_CEIL = 4       # 含升維輪的絕對輪數上限
CALLS_CEIL = 220      # 子代理呼叫總數絕對上限（≈ StageCap 60 × 3.5 段）


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def depth(kind, stakes, uncert, evidence, breadth):
    raw = 0.35 * KIND[kind] + 0.25 * stakes + 0.25 * uncert + 0.15 * breadth
    return round(clamp(raw * (1 - 0.5 * evidence)), 2)


def params(d):
    n_max = 1 + round(2 * d)
    return {
        "d": round(d, 2),
        "band": "lite" if d < 0.25 else ("standard" if d < 0.6 else "deep"),
        "n_max": n_max,
        "n_min": min(n_max, 1 if d < 0.35 else 2),
        "theta": round(0.70 + 0.15 * d, 2),
        "eps": 0.15,
        "calls_budget": round(40 + 140 * d),
        "subs_per_round": 1 if d < 0.5 else 2,
        "queries_per_sub": 4 + round(8 * d),
        "scan_ceiling": "L1" if d < 0.5 else "L2",
        "stage_inline": d < 0.25,     # ③④ 併入 main 一步，不另派 audit／chain
        "full16": d >= 0.85,
    }


def cmd_frame(a):
    if a.depth is not None:
        d, src = clamp(a.depth), "override"
    else:
        d, src = depth(a.kind, a.stakes, a.uncert, a.evidence, a.breadth), "auto"
        d = max(d, clamp(a.floor))
    p = params(d)
    p["source"] = src
    if a.n is not None:
        p["n_max"] = a.n
        p["n_min"] = min(p["n_min"], a.n)
    if a.min is not None:
        p["n_min"] = min(a.min, p["n_max"])
    if a.budget is not None:
        p["calls_budget"] = a.budget
    return p


def cmd_lift(a):
    trig = sorted({t for t in (a.triggers or "").split(",") if t})
    bad = [t for t in trig if t not in TRIGGERS]
    if bad:
        raise SystemExit("unknown trigger: %s" % ",".join(bad))
    if not trig:
        return {"action": "none", "d": a.d}
    cap = []
    if a.no_lift:
        cap.append("--no-lift")
    if a.lifts >= LIFTS_MAX:
        cap.append("lifts>=%d" % LIFTS_MAX)
    if a.round >= ROUNDS_CEIL:
        cap.append("rounds>=%d" % ROUNDS_CEIL)
    if a.used >= CALLS_CEIL:
        cap.append("calls>=%d" % CALLS_CEIL)
    if cap:
        return {"action": "halt_report", "d": a.d, "triggers": trig, "why": cap,
                "ask": [BACKTRACK[t] for t in trig]}
    d2 = round(clamp(a.d + min(LIFT_STEP * len(trig), LIFT_STEP_MAX)), 2)
    p = params(d2)
    p["n_max"] = min(ROUNDS_CEIL, max(p["n_max"], a.round + 1))
    p["calls_budget"] = min(CALLS_CEIL, max(p["calls_budget"], a.used + 40))
    p.update({"action": "lift", "lifts": a.lifts + 1, "triggers": trig,
              "backtrack": [BACKTRACK[t] for t in trig],
              "opus_node": "contradiction" in trig})
    return p


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="輸出完整 JSON（預設一行摘要）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("frame")
    f.add_argument("--kind", choices=sorted(KIND), default="mechanism")
    for k in ("stakes", "uncert", "evidence", "breadth"):
        f.add_argument("--" + k, type=float, default=0.3)
    f.add_argument("--floor", type=float, default=0.0, help="使用者原話強調深度時的下限")
    f.add_argument("--depth", type=float, help="顯式覆寫 d")
    f.add_argument("-n", type=int)
    f.add_argument("--min", type=int)
    f.add_argument("--budget", type=int)
    l = sub.add_parser("lift")
    l.add_argument("--d", type=float, required=True)
    l.add_argument("--round", type=int, required=True, help="剛完成的輪次 n")
    l.add_argument("--lifts", type=int, default=0)
    l.add_argument("--used", type=int, default=0, help="已用子代理呼叫數")
    l.add_argument("--triggers", default="")
    l.add_argument("--no-lift", action="store_true")
    a = ap.parse_args(argv)
    out = cmd_frame(a) if a.cmd == "frame" else cmd_lift(a)
    if a.json:
        json.dump(out, sys.stdout, ensure_ascii=False)
        sys.stdout.write("\n")
    else:
        keys = ("action", "d", "band", "n_max", "n_min", "theta", "calls_budget", "scan_ceiling", "why")
        print(" ".join("%s=%s" % (k, out[k]) for k in keys if k in out))
    return out


if __name__ == "__main__":
    main()
