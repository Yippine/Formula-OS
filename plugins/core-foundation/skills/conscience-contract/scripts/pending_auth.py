#!/usr/bin/env python3
"""pending_auth：收尾一次列出 h19 的 pending-auth 佇列，並可一次批准（EndGate 一鍵批准介面）。

用法（路徑以 CLAUDE_SKILL_DIR 或 skill 名 conscience-contract 定位）：
  python3 "$CLAUDE_SKILL_DIR/scripts/pending_auth.py" list                 # 列出（同 cwd＋指令去重）
  python3 "$CLAUDE_SKILL_DIR/scripts/pending_auth.py" approve [--all|1,3]  # 批准 → 產 /tmp/cmd-pending-auth-{後綴}.sh

批准＝產出「可複製執行的指令檔」，不寫 AUTH.yaml。理由：AUTH.yaml 是 glob 樣式的持久授權，一鍵寫入會把一次性、
帶具體路徑的指令放寬成可重用規則（單調擴張授權，違反最小授權）；指令檔由使用者在自己的 shell 親手執行，
不經 Claude Code 也就不再觸發內建確認窗，且逐條可刪改。若確要持久放行，另手動把樣式寫進 AUTH.yaml。
批准後該批項目從 pending-auth.jsonl 移到 pending-auth.done.jsonl（只留稽核，不重列）。
指令超過 500 字被 h19 截斷者不產可執行行（註解標示），避免執行殘缺指令。
"""
import argparse, json, os, shlex, sys, tempfile
from datetime import datetime
from pathlib import Path


def state_dir():
    pd = os.environ.get("CLAUDE_PROJECT_DIR")
    root = Path(pd).expanduser() if pd else Path.cwd()
    return root / ".claude" / "state"


def load(path):
    items = []
    try:
        for ln in path.read_text(encoding="utf-8").splitlines():
            try:
                items.append(json.loads(ln))
            except ValueError:
                pass
    except OSError:
        pass
    return items


def dedupe(items):
    seen, out = {}, []
    for it in items:
        k = (it.get("cwd"), it.get("command"))
        if k in seen:
            seen[k]["count"] += 1
            continue
        it = dict(it, count=1)
        seen[k] = it
        out.append(it)
    return out


def render_list(items):
    if not items:
        return "pending-auth：無待批准項。"
    rows = [f"pending-auth：{len(items)} 項待批准（批准：approve --all 或 approve 1,3）"]
    for i, it in enumerate(items, 1):
        why = "、".join(it.get("reason") or [])
        n = f" ×{it['count']}" if it["count"] > 1 else ""
        rows.append(f"{i}. [{it.get('source', 'h19')}] {why}{n}\n   cwd: {it.get('cwd')}\n   cmd: {it.get('command')}")
    return "\n".join(rows)


def build_script(items):
    lines = ["#!/bin/bash", f"# pending-auth 批准清單（{datetime.now().astimezone().isoformat(timespec='seconds')}）；逐條檢視後在自己的 shell 執行"]
    for it in items:
        cmd, cwd = it.get("command") or "", it.get("cwd")
        lines.append(f"# {'、'.join(it.get('reason') or [])}")
        if len(cmd) >= 500:
            lines.append("# 指令被截斷（≥500 字），不產可執行行；請回原 session 取完整指令：\n# " + cmd.replace("\n", "\n# "))
        else:
            lines.append((f"(cd {shlex.quote(cwd)} && " if cwd else "(") + cmd + ")")
    return "\n".join(lines) + "\n"


def approve(st, items, pick):
    chosen = items if pick is None else [items[i - 1] for i in pick if 1 <= i <= len(items)]
    if not chosen:
        return None, 0
    fd, out = tempfile.mkstemp(prefix="cmd-pending-auth-", suffix=".sh", dir="/tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(build_script(chosen))
    os.chmod(out, 0o700)
    keys = {(c.get("cwd"), c.get("command")) for c in chosen}
    allitems = load(st / "pending-auth.jsonl")
    done = [x for x in allitems if (x.get("cwd"), x.get("command")) in keys]
    rest = [x for x in allitems if (x.get("cwd"), x.get("command")) not in keys]
    with open(st / "pending-auth.done.jsonl", "a", encoding="utf-8") as f:
        for x in done:
            f.write(json.dumps(dict(x, approved=datetime.now().astimezone().isoformat(timespec="seconds"), script=out), ensure_ascii=False) + "\n")
    (st / "pending-auth.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rest), encoding="utf-8")
    return out, len(chosen)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    a = sub.add_parser("approve")
    a.add_argument("which", nargs="?", default="--all", help="--all 或 1,3（序號取自 list）")
    args = ap.parse_args(argv)
    st = state_dir()
    items = dedupe(load(st / "pending-auth.jsonl"))
    if args.cmd == "list":
        print(render_list(items))
        return 0
    pick = None if args.which in ("--all", "all") else [int(x) for x in args.which.split(",") if x.strip().isdigit()]
    out, n = approve(st, items, pick)
    if not out:
        print("無可批准項。")
        return 0
    print(f"已批准 {n} 項 → {out}\n檢視後執行：bash {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
