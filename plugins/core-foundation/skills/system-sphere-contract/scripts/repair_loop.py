#!/usr/bin/env python3
"""StackPack RepairLoop 驅動（261116）：吃入口 audit 的 JSON（checks[{id,level,status,fix}]），
對照該棧 checks.yaml 的 fix_class，產出待修佇列並記輪次帳本；同項連 3 輪未過 → 轉人工。

用法：
  repair_loop.py next   --stack frappe --checks {checks.yaml} --audit {audit.json|-} [--app NAME] [--include-warn] [--max-rounds 3]
  repair_loop.py status --stack frappe --app NAME
  repair_loop.py reset  --stack frappe --app NAME
帳本：${XDG_STATE_HOME:-~/.local/state}/formula-os/stack-repair/{stack}-{app}.json（--ledger 可覆寫；不寫進被審 repo）
退出碼（next）：0 全過｜3 有待修項｜6 剩餘項全數轉人工
"""
import argparse, json, os, re, sys, time
from pathlib import Path

LEVEL = {"FATAL": 0, "Major": 1, "Minor": 2}


def ledger_path(a):
    if a.ledger:
        return Path(a.ledger)
    base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    return base / "formula-os" / "stack-repair" / f"{a.stack}-{a.app or 'default'}.json"


def fix_classes(path):
    out = {}
    if path and os.path.isfile(path):
        for ln in open(path, encoding="utf-8"):
            m = re.search(r"id:\s*(\w+),.*?fix_class:\s*([\w-]+)", ln)
            if m:
                out[m.group(1)] = m.group(2)
    return out


def load(p):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"round": 0, "streak": {}, "history": [], "handoff": []}


def cmd_next(a):
    rep = json.load(sys.stdin if a.audit == "-" else open(a.audit, encoding="utf-8"))
    a.app = a.app or rep.get("app")
    lp = ledger_path(a)
    led, fc = load(lp), fix_classes(a.checks)
    bad = {"FAIL", "Warn"} if a.include_warn else {"FAIL"}
    failing = [c for c in rep.get("checks", []) if c.get("status") in bad]
    led["round"] += 1
    ids = {c["id"] for c in failing}
    led["streak"] = {i: led["streak"].get(i, 0) + 1 for i in ids}  # 本輪過了的項自動歸零
    handoff = sorted(i for i, n in led["streak"].items() if n >= a.max_rounds)
    led["handoff"] = handoff
    queue = sorted((c for c in failing if c["id"] not in handoff), key=lambda c: (LEVEL.get(c.get("level"), 9), c["id"]))
    items = [{"id": c["id"], "name": c.get("name", ""), "level": c.get("level"), "round_streak": led["streak"][c["id"]],
              "fix": c.get("fix", []), "fix_class": fc.get(c["id"], "needs-review")} for c in queue]
    led["history"].append({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "round": led["round"],
                           "failing": sorted(ids), "handoff": handoff})
    lp.parent.mkdir(parents=True, exist_ok=True)
    lp.write_text(json.dumps(led, ensure_ascii=False, indent=1), encoding="utf-8")
    out = {"stack": a.stack, "app": a.app, "round": led["round"], "queue": items, "handoff": handoff, "ledger": str(lp)}
    if a.json:
        print(json.dumps(out, ensure_ascii=False))
    else:
        print(f"RepairLoop {a.stack}/{a.app} 第 {led['round']} 輪｜待修 {len(items)}｜轉人工 {len(handoff)}｜帳本 {lp}")
        for i in items:
            how = "直接修" if i["fix_class"] == "safe" else "先列修法待人確認"
            print(f"- {i['id']} {i['level']} {i['name']}（連 {i['round_streak']} 輪）→ /{' 或 /'.join(i['fix']) or '缺格'}｜{i['fix_class']}：{how}")
        for h in handoff:
            print(f"- {h} 連 {led['streak'][h]} 輪未過 → 停止自動修，轉人工")
        if items:
            print("修完 → 測試 → 重跑 audit --json | repair_loop.py next（同一帳本）")
    return 0 if not ids else (6 if not items else 3)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["next", "status", "reset"])
    ap.add_argument("--stack", required=True)
    ap.add_argument("--app")
    ap.add_argument("--checks")
    ap.add_argument("--audit", default="-")
    ap.add_argument("--ledger")
    ap.add_argument("--include-warn", action="store_true", help="Warn 也進佇列（無 manifest 的內部 App 開發時用）")
    ap.add_argument("--max-rounds", type=int, default=3)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "next":
        return cmd_next(a)
    lp = ledger_path(a)
    if a.cmd == "reset":
        lp.unlink(missing_ok=True)
        print(f"已重置 {lp}")
        return 0
    print(json.dumps(load(lp), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
