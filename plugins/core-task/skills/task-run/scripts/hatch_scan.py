#!/usr/bin/env python3
"""HatchSurface 掃描：跨 task 同形 DSL 計數＋upgrade_candidate 列表（task-run references/composition-grammar.formula.md §三）。

用法：hatch_scan.py [--min N] [--task T] [--json]
- 簽名＝def.md DSL 區塊中「現成 role 節點」依出現順序以 -> 相接（IO 節點如 task-read/note-create 不計）
- 同簽名出現於 ≥ N 個不同 task（預設 3）→ 孵化候選；簽名已等於某現成 workflow-role 的組成則略過
- 另列 frontmatter upgrade_candidate: true 者；--task 只列該 task
"""
import argparse, json, re
from pathlib import Path

KC = Path(__file__).resolve().parents[4]
SK = KC / ".claude/skills"
TASKS = KC / ".ai-core/tasks"
ADHOC = TASKS / "_adhoc-dsl.jsonl"
ROLES = {p.name.split("-role-", 1)[1] for p in SK.glob("*-role-*") if p.is_dir()}
NODE = re.compile(r"(?<![\w-])([a-z][a-z0-9]*(?:-[a-z0-9]+)*)\s*(?=\(|\[|\s*(?:->|&|\||$))", re.M)


def signature(dsl: str) -> str:
    seq = [n for n in NODE.findall(dsl) if n in ROLES]
    return " -> ".join(seq)


def dsl_of(text: str) -> str:
    blocks = re.findall(r"```(?:python|dsl)?\n(.*?)```", text, re.S)
    return "\n".join(blocks)


def task_of(p: Path) -> str:
    parts = p.relative_to(TASKS).parts
    return parts[2] if parts[0] == "archived" and len(parts) > 2 else parts[0]


def role_signatures() -> set:
    """現成 workflow-role 的組成（SKILL.md 與 references 的 DSL 區塊）。"""
    docs = [p for d in SK.glob("workflow-role-*") for p in [d / "SKILL.md", *d.glob("references/*.md")] if p.is_file()]
    return {signature(dsl_of(p.read_text(encoding="utf-8", errors="ignore"))) for p in docs}


def shapes_of(groups: dict, least: int) -> list:
    known = role_signatures()
    return sorted(({"signature": s, "tasks": sorted(ts), "count": len(ts)} for s, ts in groups.items() if len(ts) >= least and s not in known),
                  key=lambda x: -x["count"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=3)
    ap.add_argument("--task")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    groups, cands = {}, []
    for p in TASKS.rglob("*.def.md"):
        if p.parent.name not in {"agents", "workflows", "skills"}:
            continue
        t = p.read_text(encoding="utf-8", errors="ignore")
        task = task_of(p)
        if re.search(r"^upgrade_candidate:\s*true", t, re.M) and (not a.task or task == a.task):
            cands.append({"task": task, "def": str(p)})
        sig = signature(dsl_of(t))
        if sig.count("->") >= 1:
            groups.setdefault(sig, set()).add(task)
    if ADHOC.exists():
        for line in ADHOC.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            sig = signature(d.get("dsl", ""))
            if sig.count("->") >= 1:
                groups.setdefault(sig, set()).add("_adhoc:" + d.get("ts", "?"))
    shapes = shapes_of(groups, a.min)
    if a.task:
        shapes = [x for x in shapes if a.task in x["tasks"]]
    out = {"min": a.min, "shapes": shapes, "upgrade_candidates": cands}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return
    for x in shapes:
        print(f"⊢ 孵化候選 {x['count']} 次：{x['signature']}（{', '.join(x['tasks'][:5])}{'…' if x['count'] > 5 else ''}）")
    for c in cands:
        print(f"⊢ upgrade_candidate：{c['def']}")
    if not shapes and not cands:
        print("∅ 無孵化候選")


if __name__ == "__main__":
    main()
