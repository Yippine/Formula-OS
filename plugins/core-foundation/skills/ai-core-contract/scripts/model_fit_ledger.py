#!/usr/bin/env python3
"""model_fit_ledger.py — ModelFitLedger 歸納（SSOT＝../references/model-fit.formula.md）。

h31 每次放行子代理記一筆 pre（模型、ModelFit 理由、描述、prompt 雜湊），SubagentStop 記一筆 stop（實際模型、token、工具呼叫數）；
本檔把兩者以（ccs, prompt 雜湊）對上，按「模型 × 理由」彙總，供迭代委派判準。

用法：
  model_fit_ledger.py summarize [--days N] [--json]   → 各模型：次數、token 中位數／合計、工具呼叫中位數、理由前幾名
  model_fit_ledger.py rows [--days N]                 → 逐筆（pre⋈stop）NDJSON
  model_fit_ledger.py alert [--days 7] [--json]       → 用量突增（O6）：近 N 天單一模型 token 佔比 >40% 且比前 N 天多 ≥15 點
                                                        （只抓「變貴」不抓常態；不看單次呼叫數＝D1.2 不設上限）
"""
import argparse
import datetime as dt
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))   # PersonaPorts：core-foundation 同包 hooks/persona_paths.py
import persona_paths as PP  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))   # KC .claude/hooks；外掛 {pkg}/hooks（同層）


def ledger_dir():
    try:
        import h31_agent_model_gate as g
        return g.ledger_dir()
    except Exception:
        return PP.self_path(Path("~/.ai-core").expanduser(), "model-fit-ledger")


SHARE_MIN, RISE_MIN = 0.40, 0.15


def load(days, until_days=0):
    now = dt.datetime.now().astimezone()
    since, until = now - dt.timedelta(days=days), now - dt.timedelta(days=until_days)
    evs = []
    for p in sorted(ledger_dir().glob("*.ndjson")):
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                t = dt.datetime.fromisoformat(r["ts"])
            except (ValueError, KeyError, TypeError):
                continue
            evs.append((t, r))
    pres, opened = [], {}   # 先照時間把全部事件配對，再依派工時間篩區間：stop 只配它之前的派工，每筆只用一次
    for t, r in sorted(evs, key=lambda x: x[0]):
        if r.get("ev") == "pre":
            ext = str(r.get("fam") or "").startswith("ext:") and not str(r.get("type") or "").startswith("orca:")   # Orca 的 worker 沒有 stop
            pair = [t, r, {}]
            pres.append(pair)
            opened.setdefault((r.get("ccs"), "ext" if ext else r.get("ph")), []).append(pair)
        elif r.get("ev") == "stop":
            q = opened.get((r.get("ccs"), "ext" if r.get("ext") else r.get("ph")))
            if q:
                q.pop(0 if r.get("ext") else -1)[2] = r   # 同一段提示重派＝前一次多半已中斷 → 配最近一次；外家只有共用鍵，照先後
    rows = []
    for t, r, s in pres:
        if t < since or t >= until:
            continue
        rows.append({**r, "ran": s.get("fam"), "tokens": s.get("tokens"), "tools": s.get("tools"), "agent": s.get("agent") or s.get("job")})
    return rows


def summarize(rows):
    by = defaultdict(list)
    for r in rows:
        by[r.get("fam") or "?"].append(r)
    out = {}
    for fam, rs in sorted(by.items()):
        tok = [r["tokens"] for r in rs if r.get("tokens") is not None]
        tools = [r["tools"] for r in rs if r.get("tools") is not None]
        out[fam] = {"n": len(rs), "finished": len(tok), "tokens_sum": sum(tok),
                    "tokens_median": int(statistics.median(tok)) if tok else None,
                    "tools_median": statistics.median(tools) if tools else None,
                    "top_reasons": Counter((r.get("reason") or "")[:30] for r in rs).most_common(5)}
    return out


def shares(rows):
    tok = defaultdict(int)
    for r in rows:
        tok[r.get("fam") or "?"] += r.get("tokens") or 0
    total = sum(tok.values())
    return {f: v / total for f, v in tok.items()} if total else {}


def alert(days=7):
    """近 days 天 vs 前 days 天：佔比 >SHARE_MIN 且上升 ≥RISE_MIN 的模型 → [{fam, share, prev}]。"""
    cur, prev = shares(load(days)), shares(load(days * 2, until_days=days))
    return [{"fam": f, "share": round(v, 2), "prev": round(prev.get(f, 0), 2)} for f, v in sorted(cur.items(), key=lambda x: -x[1])
            if v > SHARE_MIN and v - prev.get(f, 0) >= RISE_MIN]


def alert_line(days=7):
    hits = alert(days)
    if not hits:
        return None
    parts = "、".join("%s %d%%（前 %d 天 %d%%）" % (h["fam"], h["share"] * 100, days, h["prev"] * 100) for h in hits)
    return "⟪model-usage⟫ 近 %d 天子代理用量突增：%s → `model_fit_ledger.py summarize --days %d` 看是哪些工作" % (days, parts, days)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="model_fit_ledger.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("summarize", "rows", "alert"):
        p = sub.add_parser(c)
        p.add_argument("--days", type=int, default=7 if c == "alert" else 30)
        p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "alert":
        print(json.dumps(alert(a.days), ensure_ascii=False) if a.json else (alert_line(a.days) or "無突增"))
        return 0
    rows = load(a.days)
    if a.cmd == "rows":
        for r in rows:
            print(json.dumps(r, ensure_ascii=False))
        return 0
    s = summarize(rows)
    if a.json:
        print(json.dumps(s, ensure_ascii=False, indent=1))
        return 0
    print("近 %d 天子代理 %d 筆（%s）" % (a.days, len(rows), ledger_dir()))
    for fam, v in s.items():
        print("- %s：%d 次（完成 %d）｜token 中位 %s、合計 %s｜工具呼叫中位 %s" % (
            fam, v["n"], v["finished"], v["tokens_median"], v["tokens_sum"], v["tools_median"]))
        for why, n in v["top_reasons"]:
            print("    %3d  %s" % (n, why or "（無理由）"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
