#!/usr/bin/env python3
"""watch_due — 零用量觀察登記簿 CLI（WatchLaw，self-management-contract；非 hook）

定義：登記簿 ~/.ai-core/self/watchlist.yaml × 日期 → 到期的觀察對象清單。
規則：
  R1 凡「觀察後仍零用量就封存」的對象（skill／role／workflow／技術棧包／模板）一律登記於此
  R2 子命令：list｜due [--today YYYY-MM-DD]｜add --id --kind --targets a,b --due YYYY-MM-DD --action candidate|auto --source S [--usage CMD]
架構：被 h13_startup_check 呼叫；讀寫 ~/.ai-core/self/watchlist.yaml；test=無（無專屬測試檔）
流程：δ = argv 子命令 → 讀 watchlist.yaml → list｜due(≤ today)｜add
"""
import argparse, datetime, json, os, sys
from pathlib import Path

import persona_paths

PATH = Path(os.environ.get("WATCHLIST_PATH") or str(persona_paths.self_path(Path.home() / ".ai-core", "watchlist.yaml")))


def load():
    try:
        import yaml
        return yaml.safe_load(PATH.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def due(today=None):
    t = today or datetime.date.today().isoformat()
    return [w for w in load().get("watches") or [] if w.get("status", "watching") == "watching" and str(w.get("due", "9999")) <= t]


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("list")
    d = sp.add_parser("due"); d.add_argument("--today")
    a = sp.add_parser("add")
    for k in ("id", "kind", "targets", "due", "source"):
        a.add_argument("--" + k, required=True)
    a.add_argument("--action", choices=["candidate", "auto"], default="candidate")
    a.add_argument("--usage", default="")
    x = ap.parse_args()
    if x.cmd == "list":
        print(json.dumps(load().get("watches") or [], ensure_ascii=False, indent=2))
    elif x.cmd == "due":
        print(json.dumps(due(x.today), ensure_ascii=False, indent=2))
    else:
        import yaml
        doc = load(); ws = doc.setdefault("watches", [])
        if any(w.get("id") == x.id for w in ws):
            print("已存在：%s" % x.id); return 1
        ws.append({"id": x.id, "kind": x.kind, "targets": x.targets.split(","), "since": datetime.date.today().isoformat(),
                   "due": x.due, "action": x.action, "usage": x.usage, "source": x.source, "status": "watching"})
        head = "".join(l for l in PATH.read_text(encoding="utf-8").splitlines(True) if l.startswith("#")) if PATH.exists() else ""
        PATH.write_text(head + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
        print("已登記：%s" % x.id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
