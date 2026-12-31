#!/usr/bin/env python3
"""gap_ledger — 能力缺口帳本 CLI（非 hook）

定義：.ai-core/self/capability-gaps.jsonl（append-only）← 子命令 add／due／settle／unlabeled／ignore／stats。
規則：
  R1 append-only；缺檔視為空帳本
  R2 標準函式庫
  R3 unlabeled 只收有 n_hand 的輪次：舊列以總工具次數標記，多為誤報，不再送歸類
架構：被 h13_startup_check／h17_turn_ledger／pulse／catalog_build 呼叫或 import；讀寫 .ai-core/self/capability-gaps.jsonl（經 aicore_paths）；test=無
流程：δ = argv 子命令 → 讀帳本（缺檔＝空）→ append／查詢 → 輸出
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def _aicore_root() -> Path:
    import aicore_paths
    return aicore_paths.resolve_aicore_root()


def _gap_path() -> Path:
    override = os.environ.get("GAP_LEDGER_PATH")
    if override:
        return Path(override)
    import persona_paths
    return persona_paths.self_path(_aicore_root(), "capability-gaps.jsonl")


def _turn_ledger_paths() -> list:
    override = os.environ.get("TURN_LEDGER_PATH")
    if override:
        p = Path(override)
    else:
        import aicore_paths
        p = aicore_paths.resolve_state_dir() / "turn-ledger.jsonl"
    paths = [p]
    p1 = Path(str(p) + ".1")
    if p1.exists():
        paths.append(p1)
    return paths


def _read_jsonl(path: Path) -> list:
    if not path.exists():
        return []
    rows = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except Exception:
                    continue
    except Exception:
        return []
    return rows


def _now_iso():
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def normalize_key(raw: str) -> str:
    k = raw.strip().lower()
    k = "-".join(k.split())
    k = k.replace("_", "-")
    while "--" in k:
        k = k.replace("--", "-")
    return k.strip("-")


def _norm_ev(ev):
    """證據正規化：去空白與 turn: 前綴（夢境曾寫 turn:{key}，未歸類比對失配）。"""
    ev = (ev or "").strip()
    return ev[5:] if ev.startswith("turn:") else ev


def cmd_add(args):
    """一輪一列（PerTurnLaw，261112）：--turns 逗號串多個 turn_key → 逐列寫入；
    未歸類只認逐輪 turn_key，整段文字摘要當 evidence 不會消化任何未歸類輪次。"""
    gp = _gap_path()
    gp.parent.mkdir(parents=True, exist_ok=True)
    key = normalize_key(args.key)
    evs = []
    if args.evidence:
        evs.append(_norm_ev(args.evidence))
    for t in (args.turns or "").split(","):
        if t.strip():
            evs.append(_norm_ev(t))
    if not evs:
        print("error: 需 --evidence 或 --turns", file=sys.stderr)
        return 2
    rows = _read_jsonl(gp)
    seen = {(r.get("kind"), r.get("key"), _norm_ev(r.get("evidence"))) for r in rows}
    note = (args.note or "")[:80]
    added = dup = 0
    with open(gp, "a", encoding="utf-8") as f:
        for ev in evs:
            if (args.kind, key, ev) in seen:
                dup += 1
                continue
            seen.add((args.kind, key, ev))
            row = {
                "ts": _now_iso(),
                "kind": args.kind,
                "key": key,
                "evidence": ev,
                "note": note,
                "source": args.source or "",
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            added += 1
    if len(evs) == 1:
        print(f"duplicate: {key} / {evs[0]}" if dup else f"added: {key}")
    else:
        print(f"added: {key} x{added}" + (f" (duplicate {dup})" if dup else ""))
    return 0


def _summarize(rows):
    """依 key 彙總：count（add 次數）、evidences、last_settle（列序最後一筆）、since_settle（其後 add 次數）。
    先後一律看列序、不看 ts：帳本只追加，而 WSL 牆鐘會往回跳，ts 可能倒序。"""
    summary = {}
    for r in rows:
        key = r.get("key")
        if not key:
            continue
        s = summary.setdefault(key, {"count": 0, "evidences": [], "last_settle": None, "since_settle": 0})
        kind = r.get("kind")
        if kind == "settle":
            s["last_settle"], s["since_settle"] = r, 0
        elif kind == "ignore":
            continue
        else:
            s["count"] += 1
            s["since_settle"] += 1
            s["evidences"].append(r.get("evidence"))
    return summary


def _due_keys(rows, threshold: int):
    summary = _summarize(rows)
    due = []
    for key, s in summary.items():
        last_settle = s["last_settle"]
        verdict = last_settle.get("verdict") if last_settle else None
        if verdict in ("created", "rejected"):
            continue
        if verdict == "deferred":
            # deferred：需在該次 settle 之後再累積 threshold 次 add 才重現
            if s["since_settle"] < threshold:
                continue
        elif s["count"] < threshold:
            continue
        due.append({
            "key": key,
            "count": s["count"],
            "evidence": s["evidences"][-3:],
        })
    return due


def cmd_due(args):
    rows = _read_jsonl(_gap_path())
    due = _due_keys(rows, args.threshold)
    if args.json:
        print(json.dumps(due, ensure_ascii=False))
    else:
        for d in due:
            print(f"{d['key']}\tcount={d['count']}\tevidence={','.join(str(e) for e in d['evidence'])}")
    return 0


def cmd_settle(args):
    gp = _gap_path()
    gp.parent.mkdir(parents=True, exist_ok=True)
    key = normalize_key(args.key)
    row = {
        "ts": _now_iso(),
        "kind": "settle",
        "key": key,
        "verdict": args.verdict,
        "ref": args.ref or "",
    }
    with open(gp, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"settled: {key} -> {args.verdict}")
    return 0


def cmd_ignore(args):
    gp = _gap_path()
    gp.parent.mkdir(parents=True, exist_ok=True)
    row = {"ts": _now_iso(), "kind": "ignore", "evidence": _norm_ev(args.turn)}
    with open(gp, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"ignored: {args.turn}")
    return 0


def get_unlabeled(limit: int = 20):
    turn_rows = []
    for p in _turn_ledger_paths():
        turn_rows.extend(_read_jsonl(p))
    gap_rows = _read_jsonl(_gap_path())
    known_evidence = set()
    ignored = set()
    for r in gap_rows:
        if r.get("kind") == "ignore":
            ignored.add(_norm_ev(r.get("evidence")))
        else:
            ev = _norm_ev(r.get("evidence"))
            if ev:
                known_evidence.add(ev)
    out = []
    for r in turn_rows:
        if not r.get("skillless_heavy") or "n_hand" not in r:
            continue
        tk = r.get("turn_key")
        if not tk or tk in known_evidence or tk in ignored:
            continue
        tools = r.get("tools") or {}
        top3 = sorted(tools.items(), key=lambda kv: -kv[1])[:3]
        out.append({
            "ts": r.get("ts", ""),
            "session_id": r.get("session_id", ""),
            "turn_key": tk,
            "n_tools": r.get("n_tools", 0),
            "n_hand": r["n_hand"],
            "top_tools": top3,
        })
    return out[-limit:]


def cmd_unlabeled(args):
    out = get_unlabeled(args.limit)
    if args.json:
        print(json.dumps(out, ensure_ascii=False))
    else:
        for o in out:
            tools = ",".join(f"{k}x{v}" for k, v in o["top_tools"])
            print(f"{o['ts']}\t{o['session_id']}\t{o['turn_key']}\tn_tools={o['n_tools']}\tn_hand={o['n_hand']}\t{tools}")
    return 0


def cmd_stats(args):
    turn_rows = []
    for p in _turn_ledger_paths():
        turn_rows.extend(_read_jsonl(p))
    counts = {}
    for r in turn_rows:
        for s in (r.get("skills") or []):
            counts[s] = counts.get(s, 0) + 1
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:20]
    tss = [r.get("ts", "") for r in turn_rows if r.get("ts")]
    print(f"rows={len(turn_rows)} oldest={min(tss) if tss else ''} newest={max(tss) if tss else ''}")
    for k, v in top:
        print(f"{k}\t{v}")
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="gap_ledger")
    sub = p.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("add")
    pa.add_argument("--kind", required=True, choices=["repeat", "gap", "multistep", "update"])
    pa.add_argument("--key", required=True)
    pa.add_argument("--evidence", default="")
    pa.add_argument("--turns", default="", help="逗號分隔 turn_key，逐輪各寫一列（未歸類只認逐輪）")
    pa.add_argument("--note", default="")
    pa.add_argument("--source", default="")
    pa.set_defaults(func=cmd_add)

    pd = sub.add_parser("due")
    pd.add_argument("--threshold", type=int, default=3)
    pd.add_argument("--json", action="store_true")
    pd.set_defaults(func=cmd_due)

    ps = sub.add_parser("settle")
    ps.add_argument("--key", required=True)
    ps.add_argument("--verdict", required=True, choices=["created", "rejected", "deferred"])
    ps.add_argument("--ref", default="")
    ps.set_defaults(func=cmd_settle)

    pu = sub.add_parser("unlabeled")
    pu.add_argument("--limit", type=int, default=20)
    pu.add_argument("--json", action="store_true")
    pu.set_defaults(func=cmd_unlabeled)

    pi = sub.add_parser("ignore")
    pi.add_argument("--turn", required=True)
    pi.set_defaults(func=cmd_ignore)

    pst = sub.add_parser("stats")
    pst.set_defaults(func=cmd_stats)

    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    sys.exit(args.func(args) or 0)


if __name__ == "__main__":
    main()
