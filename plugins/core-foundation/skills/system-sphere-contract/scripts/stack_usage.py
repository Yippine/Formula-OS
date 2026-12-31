#!/usr/bin/env python3
"""StackPack 調用遙測（唯讀）：統計某技術棧 skill 前綴在 Claude Code 對話紀錄中的正式調用次數。

正式調用＝assistant 以 Skill 工具調用，或使用者輸入 /{skill} 指令；直讀 SKILL.md 另計（read）。
用法：stack_usage.py --prefix frappe- [--since 2026-10-01] [--json] [--record [--throttle-hours 24]]
--record：結果 append 到 ${XDG_STATE_HOME:-~/.local/state}/formula-os/stack-usage.jsonl（退場律資料源）；
--throttle-hours：同 prefix 上次落帳未滿 N 小時即跳過（h22 命中棧時自動背景呼叫，261116）。
"""
import argparse, collections, glob, json, os, re, time

ap = argparse.ArgumentParser()
ap.add_argument("--prefix", required=True)
ap.add_argument("--since", default="")
ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
ap.add_argument("--json", action="store_true")
ap.add_argument("--record", action="store_true")
ap.add_argument("--throttle-hours", type=float, default=0)
a = ap.parse_args()
LEDGER = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"), "formula-os", "stack-usage.jsonl")


def last_record_age_h(prefix):
    try:
        last = [json.loads(x) for x in open(LEDGER, encoding="utf-8") if prefix in x]
    except (OSError, ValueError):
        return None
    ts = [r.get("epoch", 0) for r in last if r.get("prefix") == prefix]
    return (time.time() - max(ts)) / 3600 if ts else None


if a.record and a.throttle_hours:
    age = last_record_age_h(a.prefix)
    if age is not None and age < a.throttle_hours:
        raise SystemExit(0)

cmd_re = re.compile(r"<command-name>/?(?:[\w-]+:)?(" + re.escape(a.prefix) + r"[\w-]+)</command-name>")
read_re = re.compile(r"skills/(" + re.escape(a.prefix) + r"[\w-]+)/SKILL")
calls, reads, months, total_skill = collections.Counter(), collections.Counter(), collections.Counter(), 0

for f in glob.glob(os.path.join(a.root, "**", "*.jsonl"), recursive=True):
    try:
        fh = open(f, encoding="utf-8", errors="ignore")
    except OSError:
        continue
    for line in fh:
        if a.prefix not in line and '"Skill"' not in line:
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        ts = (e.get("timestamp") or "")[:10]
        if a.since and ts and ts < a.since:
            continue
        msg = e.get("message") or {}
        content = msg.get("content")
        if e.get("type") == "user":
            text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
            for m in cmd_re.findall(text or ""):
                calls[m] += 1; months[ts[:7]] += 1
        elif e.get("type") == "assistant" and isinstance(content, list):
            for c in content:
                if c.get("type") != "tool_use":
                    continue
                inp = c.get("input") or {}
                if c.get("name") == "Skill":
                    total_skill += 1
                    s = str(inp.get("skill", "")).split(":")[-1]  # 去 plugin 命名空間（web:web-x）
                    if s.startswith(a.prefix):
                        calls[s] += 1; months[ts[:7]] += 1
                elif c.get("name") in ("Read", "Bash"):
                    for m in read_re.findall(json.dumps(inp, ensure_ascii=False)):
                        reads[m] += 1

out = {"prefix": a.prefix, "since": a.since or None, "all_skill_calls": total_skill,
       "calls_total": sum(calls.values()), "calls": dict(calls.most_common()),
       "by_month": dict(sorted(months.items())), "reads": dict(reads.most_common())}
if a.record:
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "epoch": int(time.time()), **{k: v for k, v in out.items() if k != "reads"},
                             "reads_total": sum(reads.values())}, ensure_ascii=False) + "\n")
if a.json:
    print(json.dumps(out, ensure_ascii=False, indent=2))
else:
    print(f"{a.prefix}* 正式調用 {out['calls_total']} 次（同期全部 Skill 調用 {total_skill}）；直讀 SKILL.md {sum(reads.values())} 次")
    for k, v in calls.most_common():
        print(f"  call {k}: {v}")
    for k, v in reads.most_common(10):
        print(f"  read {k}: {v}")
