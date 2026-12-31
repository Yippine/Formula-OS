#!/usr/bin/env python3
"""skill-audit A11 ScriptPortabilityLaw scanner — 腳本可移植性靜態檢查（skills-contract Law 22）.

只警告不擋（恆 exit 0）；既有違規入 baseline，只准縮不准長（比照 Law 21 SizeLaw）。
對象＝各 skill scripts/ 下的 Python 入口腳本（含 `if __name__ == "__main__"`）；tests／resources／archived 不掃。

規則碼（靜態啟發式，寧寬勿漏，判讀交人）：
  P1-argparse  讀 sys.argv 卻未用 argparse
  P1-json      無 --json 結果模式
  P2-exit      退出碼字面值不在 {0,2,3,4,5}
  P3-path      寫死機器路徑（WSL 掛載碟、家目錄、Windows 使用者目錄等絕對路徑）
  P4-llm       腳本內直接呼叫模型（anthropic／openai／genai SDK、claude CLI 非互動模式）
  P5-sched     內含排程或常駐迴圈（schedule／apscheduler／crontab、while True＋sleep）
  P6-atomic    有寫檔但未見原子換名（os.replace／rename／tempfile）

用法：
  portability_scan.py                    # 掃全部 skills，列 new＋baseline
  portability_scan.py --skill NAME       # 單一 skill
  portability_scan.py --changed          # 只掃 git 未提交／暫存異動
  portability_scan.py --json             # 機器可讀（stdout 恰一行 JSON）
  portability_scan.py --write-baseline   # 以現況重寫 baseline（僅縮小或使用者核可新增時）
退出碼：恆 0（只警告）；新增違規以 ⚠️ new 標示。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = SKILL_DIR.parent
BASELINE = SKILL_DIR / "references" / "portability-baseline.json"

SKIP_PARTS = {"archived", "node_modules", "__pycache__", "dist", "vendor", ".venv", "resources", "tests"}
EXEMPT_RE = re.compile(r"portability-exempt:\s*(\S.*)")
OK_EXIT = {0, 2, 3, 4, 5}

RULES = {
    "P1-argparse": "讀 sys.argv 卻未用 argparse",
    "P1-json": "無 --json 結果模式",
    "P2-exit": "退出碼字面值不在 {0,2,3,4,5}",
    "P3-path": "寫死機器路徑",
    "P4-llm": "腳本內直接呼叫模型",
    "P5-sched": "內含排程或常駐迴圈",
    "P6-atomic": "有寫檔但未見原子換名",
}

EXIT_RE = re.compile(r"(?:sys\.exit|(?<![\w.])exit|SystemExit)\(\s*(-?\d+)\s*\)")
PATH_RE = re.compile(r"/mnt/[a-z]/|/home/[\w.-]+/|/Users/[\w.-]+/|[A-Za-z]:\\\\?Users\\")
LLM_RE = re.compile(r"^\s*(?:import|from)\s+(?:anthropic|openai|google\.generativeai|google\.genai)\b|[\"']claude[\"']\s*,\s*[\"']-p[\"']|\bclaude\s+-p\b", re.M)
SCHED_RE = re.compile(r"^\s*(?:import|from)\s+(?:schedule|apscheduler|crontab)\b|\bcrontab\s+-", re.M)
LOOP_RE = re.compile(r"^\s*while\s+True\s*:", re.M)
WRITE_RE = re.compile(r"\.write_text\(|\.write_bytes\(|open\([^)]*[\"'][wa]b?\+?[\"']")
ATOMIC_RE = re.compile(r"os\.replace\(|\.replace\(\s*\w|os\.rename\(|\.rename\(|tempfile\.|NamedTemporaryFile|mkstemp")


def is_target(rel: Path) -> bool:
    return rel.suffix == ".py" and "scripts" in rel.parts and not (set(rel.parts) & SKIP_PARTS) \
        and not re.match(r"test[_-]", rel.name) and not rel.name.endswith("_test.py")


def code_lines(text: str) -> str:
    """去掉整行註解（含 docstring 外的 #），降低誤報。"""
    return "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))


def check(text: str) -> list[str]:
    code = code_lines(text)
    hits = []
    if "sys.argv" in code and "argparse" not in code:
        hits.append("P1-argparse")
    if "--json" not in code:
        hits.append("P1-json")
    if any(int(n) not in OK_EXIT for n in EXIT_RE.findall(code)):
        hits.append("P2-exit")
    if PATH_RE.search(code):
        hits.append("P3-path")
    if LLM_RE.search(code):
        hits.append("P4-llm")
    if SCHED_RE.search(code) or (LOOP_RE.search(code) and "sleep(" in code):
        hits.append("P5-sched")
    if WRITE_RE.search(code) and not ATOMIC_RE.search(code):
        hits.append("P6-atomic")
    return hits


def iter_files(root: Path, skill: str | None, changed: bool):
    if changed:
        repo = root
        while repo != repo.parent and not (repo / ".git").exists():
            repo = repo.parent
        out = subprocess.run(
            ["git", "-C", str(repo), "status", "--porcelain", "--untracked-files=all", "--", str(root)],
            capture_output=True, text=True, check=False,
        ).stdout
        for line in out.splitlines():
            p = repo / line[3:].split(" -> ")[-1].strip('"')
            if p.is_file():
                yield p
        return
    base = root / skill if skill else root
    for p in sorted(base.rglob("*.py")):
        if p.is_file():
            yield p


def load_baseline() -> dict:
    try:
        return json.loads(BASELINE.read_text(encoding="utf-8")).get("files", {})
    except (OSError, ValueError):
        return {}


def scan(root: Path, skill: str | None, changed: bool) -> list[dict]:
    rows, base = [], load_baseline()
    for p in iter_files(root, skill, changed):
        rel = p.relative_to(root)
        if not is_target(rel):
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        if "__main__" not in text:
            continue  # 函式庫模組不是入口，不套 P1/P2
        exempt = EXEMPT_RE.search("\n".join(text.splitlines()[:20]))
        hits = check(text)
        if not hits:
            continue
        key, known = str(rel), set(base.get(str(rel), []))
        new = [h for h in hits if h not in known]
        level = "exempt" if exempt else ("new" if new else "baseline")
        rows.append({"rel": key, "skill": rel.parts[0], "level": level, "rules": hits, "new": new,
                     **({"exempt": exempt.group(1).strip()} if exempt else {})})
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--skill")
    ap.add_argument("--changed", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write-baseline", action="store_true")
    a = ap.parse_args()
    rows = scan(a.root.resolve(), a.skill, a.changed)

    if a.write_baseline:
        files = {}
        if a.skill or a.changed:  # 只掃部分檔案：沒掃到的保留原紀錄
            root = a.root.resolve()
            seen = {str(p.relative_to(root)) for p in iter_files(root, a.skill, a.changed)}
            files = {k: v for k, v in load_baseline().items() if k not in seen}
        files.update({r["rel"]: sorted(r["rules"]) for r in rows})
        tmp = BASELINE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"law": "skills-contract Law 22 ScriptPortabilityLaw", "root": ".claude/skills",
                                   "violations": sum(len(v) for v in files.values()),
                                   "files": dict(sorted(files.items()))}, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
        tmp.replace(BASELINE)
        print(f"baseline ← {len(files)} 檔／{sum(len(v) for v in files.values())} 筆違規：{BASELINE}", file=sys.stderr)
        return 0

    order = {"new": 0, "baseline": 1, "exempt": 2}
    rows.sort(key=lambda r: (order[r["level"]], r["rel"]))
    cnt = {k: sum(r["level"] == k for r in rows) for k in order}
    if a.json:
        print(json.dumps({"new": cnt["new"], "baseline": cnt["baseline"], "exempt": cnt["exempt"], "rows": rows},
                         ensure_ascii=False))
        return 0
    mark = {"new": "⚠️", "baseline": "⏸", "exempt": "🔓"}
    for r in rows:
        tags = " ".join(f"{h}*" if h in r["new"] else h for h in r["rules"])
        print(f"{mark[r['level']]} {r['level']:<8} {r['rel']}  [{tags}]")
    print(f"\n合計 {len(rows)} 檔有違規｜new {cnt['new']}｜baseline {cnt['baseline']}｜exempt {cnt['exempt']}"
          f"（* ＝未入 baseline 的新增違規；只警告，exit 0）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
