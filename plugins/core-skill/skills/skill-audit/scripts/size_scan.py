#!/usr/bin/env python3
"""skill-audit A10 SizeLaw scanner — 上帝檔案／超限檔偵測（skills-contract Law 21）.

分類 → 依類別套門檻（warn／block 兩級）→ baseline 棘輪（既有超限只准縮不准長）。
Python 腳本另以 AST 量函式長度、圈複雜度、子命令數（職責代理），不只看行數。

FOS 範圍（I45）＝`.claude/skills`＋同層 `hooks/`、`scripts/`（後兩者 key＝`../hooks/x.py`，只在預設 root 時併掃）。

用法：
  size_scan.py                      # 掃 FOS 全域（skills＋hooks＋scripts），列 warn+block
  size_scan.py --skill NAME         # 單一 skill（skill-audit 單檔審查用）
  size_scan.py --changed            # 只掃 git 未提交／暫存異動（skill-update 收尾用）
  size_scan.py --staged             # 只掃已暫存（h36 SizeGate／git-commit 提交前用；毫秒級）
  size_scan.py --json               # 機器可讀
  size_scan.py --write-baseline     # 以現況重寫 baseline（僅縮小或使用者核可新增時）
退出碼：0＝無新增 block；1＝有未入 baseline 的 block 或 baseline 檔變大（ratchet）。

函式棘輪（I46 261111）：baseline `functions` 子表逐函式記 CC（> warn 20 者），同一函式只准降；
已入 baseline 的檔裡新增／改名後未記錄的函式 CC > block 50 即擋（補「檔內次高函式偷偷變大」的洞）。
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = SKILL_DIR.parent
BASELINE = SKILL_DIR / "references" / "size-baseline.json"

SCRIPT_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".sh", ".ps1"}
DATA_EXT = {".yaml", ".yml", ".json", ".csv", ".toml"}
SKIP_PARTS = {"archived", "node_modules", "__pycache__", "dist", "vendor", ".venv"}
EXEMPT_RE = re.compile(r"size-exempt:\s*(\S.*)")

# 門檻 SSOT：skills-contract/references/size-law.formula.md（改值須兩處同步）
LIMITS = {
    "script": {"lines": (500, 1000), "func_lines": (100, 200), "complexity": (20, 50), "subcommands": (15, 30)},
    "test": {"lines": (1500, None)},
    "def": {"lines": (300, 500)},
    "rule-ref": {"lines": (400, 800)},
    "doc-ref": {"lines": (600, None)},
    "data": {"lines": (2000, None)},
}
METRIC_ZH = {"lines": "行數", "func_lines": "最長函式行數", "complexity": "最高圈複雜度", "subcommands": "子命令數"}


def classify(rel: Path) -> str | None:
    name, suf, parts = rel.name, rel.suffix.lower(), set(rel.parts)
    # resources/＝靜態素材（Law 3）、根層＝生成索引：皆不套行數律
    if parts & SKIP_PARTS or "resources" in parts or (len(rel.parts) == 1 and suf in DATA_EXT) or name.endswith(".min.js"):
        return None
    if name == "SKILL.md":
        return "def"
    if "tests" in parts or re.match(r"test[_-]", name) or re.search(r"_test\.\w+$", name):
        return "test" if suf in SCRIPT_EXT else None
    if suf in SCRIPT_EXT:
        return "script"
    if suf in DATA_EXT:
        return "data"
    if suf == ".md" and "references" in parts:
        return "rule-ref" if name.endswith(".formula.md") else "doc-ref"
    return None


def _complexity(fn: ast.AST) -> int:
    """McCabe 近似：1＋分支節點數（不下鑽巢狀函式）。"""
    score, stack = 1, list(ast.iter_child_nodes(fn))
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            continue
        if isinstance(n, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp, ast.Assert)):
            score += 1
        elif isinstance(n, ast.BoolOp):
            score += len(n.values) - 1
        elif isinstance(n, ast.comprehension):
            score += 1 + len(n.ifs)
        elif hasattr(ast, "match_case") and isinstance(n, ast.match_case):
            score += 1
        stack.extend(ast.iter_child_nodes(n))
    return score


def func_table(tree: ast.AST) -> list[tuple[str, ast.AST]]:
    """(限定名, 節點)：類別方法 `C.m`、巢狀 `outer.inner`；同名重定義加 `#2`… 以保唯一。"""
    out, seen = [], {}

    def walk(node, prefix):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                q = prefix + ch.name
                if not isinstance(ch, ast.ClassDef):
                    seen[q] = seen.get(q, 0) + 1
                    out.append((q if seen[q] == 1 else f"{q}#{seen[q]}", ch))
                walk(ch, q + ".")
            else:
                walk(ch, prefix)

    walk(tree, "")
    return out


def py_metrics(text: str) -> dict:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return {}
    table = func_table(tree)
    funcs = [n for _, n in table]
    warn_cc = LIMITS["script"]["complexity"][0]
    longest = max(funcs, key=lambda f: f.end_lineno - f.lineno, default=None)
    hardest = max(funcs, key=_complexity, default=None)
    subcmds = sum(
        1 for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "add_parser"
    )
    return {
        "functions": len(funcs),
        "func_lines": (longest.end_lineno - longest.lineno + 1) if longest else 0,
        "func_lines_at": longest.name if longest else "",
        "complexity": _complexity(hardest) if hardest else 0,
        "complexity_at": hardest.name if hardest else "",
        "subcommands": subcmds,
        "func_cc": {q: c for q, c in ((q, _complexity(n)) for q, n in table) if c > warn_cc},
    }


def has_toc(text: str) -> bool:
    head = "\n".join(text.splitlines()[:40])
    return bool(re.search(r"目錄|Table of Contents|^\s*[-*] \[.+\]\(#", head, re.M | re.I)) or text.count("\n## ") >= 4


_REACH: dict[Path, set[str]] = {}


def reachable_rule_refs(skill_dir: Path) -> set[str]:
    """RuleRefLaw（261123）：自 SKILL.md 起、經 .formula.md 互引可達的 references 規則檔名集合。
    不可達的 .formula.md＝沒有任何規則會載入它 → 多半是調研／歷史，應改 .md（doc-ref，不受 400 行律）。"""
    if skill_dir not in _REACH:
        refs = {p.name: p for p in (skill_dir / "references").rglob("*.formula.md")} if (skill_dir / "references").is_dir() else {}
        texts = [p.read_text(encoding="utf-8", errors="replace") for p in (skill_dir / "SKILL.md",) if p.is_file()]
        seen: set[str] = set()
        while texts:
            t = texts.pop()
            for name, p in refs.items():
                code = re.match(r"[A-Z]+\d+", name)   # 短碼引用（如 `references/{E00v2, E02}`）
                if name not in seen and (name in t or (code and re.search(rf"\b{code.group()}", t))):
                    seen.add(name)
                    texts.append(p.read_text(encoding="utf-8", errors="replace"))
        _REACH[skill_dir] = seen
    return _REACH[skill_dir]


_CORPUS: list[str] = []


def loader_corpus(skills_root: Path) -> str:
    """跨 skill 載入者：所有 SKILL.md＋skill scripts＋同層 hooks（h26 注入、contract 被他 skill 引用者）。"""
    if not _CORPUS:
        files = list(skills_root.glob("*/SKILL.md")) + list(skills_root.glob("*/scripts/*.py"))
        files += list((skills_root.parent / "hooks").glob("*.py")) if (skills_root.parent / "hooks").is_dir() else []
        _CORPUS.append("\n".join(f.read_text(encoding="utf-8", errors="replace") for f in files))
    return _CORPUS[0]


def rule_ref_shape(path: Path, text: str) -> list[str]:
    """.formula.md 身分檢查：frontmatter 自稱 research-report，或 SKILL.md 起不可達 → 警告改 .md。"""
    out = []
    head = "\n".join(text.splitlines()[:20])
    if re.search(r"^type:\s*research-report\b", head, re.M):
        out.append("內文自標 type: research-report（調研報告），應改副檔名 .md")
    skill_dir = path.parent
    while skill_dir.name != "references" and skill_dir != skill_dir.parent:
        skill_dir = skill_dir.parent
    skill = skill_dir.parent
    if ((skill / "SKILL.md").is_file() and path.name not in reachable_rule_refs(skill)
            and path.name not in loader_corpus(skill.parent)):
        out.append("未被 SKILL.md（或其載入的規則檔）引用：是調研就改 .md，是規則就在 SKILL.md 補引用")
    return out


def measure(path: Path, kind: str) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    m = {"lines": text.count("\n") + (0 if text.endswith("\n") or not text else 1)}
    if kind == "rule-ref":
        m["shape"] = rule_ref_shape(path, text)
    exempt = EXEMPT_RE.search("\n".join(text.splitlines()[:15]))
    if exempt:
        m["exempt"] = exempt.group(1).strip()
    if kind == "script" and path.suffix == ".py":
        m.update(py_metrics(text))
    if kind == "doc-ref" and m["lines"] > 100:
        m["toc"] = has_toc(text)
    return m


def judge(kind: str, m: dict) -> tuple[str, list[str]]:
    level, why = "ok", []
    for metric, (warn, block) in LIMITS[kind].items():
        v = m.get(metric)
        if v is None:
            continue
        at = m.get(f"{metric}_at")
        tag = f"{METRIC_ZH[metric]} {v}" + (f"（{at}）" if at else "")
        if block is not None and v > block:
            level = "block"
            why.append(f"{tag} > 阻擋 {block}")
        elif v > warn:
            level = "warn" if level == "ok" else level
            why.append(f"{tag} > 警告 {warn}")
    if m.get("shape"):
        level = "warn" if level == "ok" else level
        why.extend(m["shape"])
    if kind == "doc-ref" and m.get("toc") is False and m["lines"] > 300:
        level = "warn" if level == "ok" else level
        why.append("超過 300 行卻無目錄／分節")
    # 上帝檔案：行數已達警告且同時有另一項職責／複雜度指標超標
    if kind == "script" and m["lines"] > LIMITS["script"]["lines"][0] and len(why) >= 2:
        m["god_file"] = True
    if m.get("exempt") and level != "ok":
        level, why = "exempt", why + [f"豁免：{m['exempt']}"]
    return level, why


EXTRA_ROOTS = ("hooks", "scripts")   # I45 FOS 範圍：.claude/{hooks,scripts}（與 skills 同層）


def scan_roots(root: Path, skill: str | None) -> list[Path]:
    """預設 root（.claude/skills）且未指定 skill → 併掃同層 hooks／scripts；自訂 root 只掃本身（測試夾具相容）。"""
    if skill or root != DEFAULT_ROOT.resolve():
        return [root]
    return [root] + [root.parent / d for d in EXTRA_ROOTS if (root.parent / d).is_dir()]


def _git_paths(roots: list[Path], staged: bool):
    repo = roots[0]
    while repo != repo.parent and not (repo / ".git").exists():
        repo = repo.parent
    if staged:
        cmd = ["git", "-C", str(repo), "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z", "--"]
        names = subprocess.run(cmd + [str(r) for r in roots], capture_output=True, text=True, check=False).stdout.split("\0")
    else:
        cmd = ["git", "-C", str(repo), "status", "--porcelain", "--untracked-files=all", "--"]
        out = subprocess.run(cmd + [str(r) for r in roots], capture_output=True, text=True, check=False).stdout
        names = [line[3:].split(" -> ")[-1].strip('"') for line in out.splitlines()]
    for n in names:
        p = repo / n
        if n and p.is_file():
            yield p


def iter_files(root: Path, skill: str | None, changed: bool, staged: bool = False):
    roots = scan_roots(root, skill)
    if changed or staged:
        yield from _git_paths(roots, staged)
        return
    base = [root / skill] if skill else roots
    for b in base:
        for p in sorted(b.rglob("*")):
            if p.is_file():
                yield p


def rel_key(root: Path, p: Path) -> Path:
    """skills 內＝相對 skills；hooks／scripts＝`../hooks/x.py`（baseline key 不與 skill 名撞）。"""
    try:
        return p.relative_to(root)
    except ValueError:
        return Path("..") / p.relative_to(root.parent)


def load_baseline_doc() -> dict:
    try:
        return json.loads(BASELINE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def load_baseline() -> dict:
    return load_baseline_doc().get("files", {})


def load_func_baseline() -> dict:
    """{檔 rel: {函式限定名: CC}}（I46 逐函式棘輪）。"""
    return load_baseline_doc().get("functions", {})


RATCHET_METRICS = ("lines", "func_lines", "complexity")


def ratchet_grew(entry, m: dict) -> list[str]:
    """baseline 條目＝行數（int）或 {lines, func_lines, complexity}（I44 函式棘輪）→ 變大的指標說明；空＝未超。"""
    entry = entry if isinstance(entry, dict) else {"lines": entry}
    out = []
    for k in RATCHET_METRICS:
        if k in entry and m.get(k, 0) > entry[k]:
            out.append(f"棘輪：baseline {METRIC_ZH[k]} {entry[k]}，現 {m.get(k)}（只准縮不准長）")
    return out


def func_ratchet_grew(entry: dict | None, funcs: dict | None, file_baselined: bool) -> list[str]:
    """逐函式棘輪：已記錄者 CC 只准降；檔已入 baseline 時，未記錄函式 CC > block 即擋
    （未入 baseline 的檔由 judge 的「最高圈複雜度」抓，不重複報）。"""
    entry, funcs, out = entry or {}, funcs or {}, []
    block = LIMITS["script"]["complexity"][1]
    for q, cc in funcs.items():
        if q in entry and cc > entry[q]:
            out.append(f"函式棘輪：{q} 圈複雜度 baseline {entry[q]}，現 {cc}（只准降）")
        elif q not in entry and file_baselined and cc > block:
            out.append(f"函式棘輪：{q} 圈複雜度 {cc} > 阻擋 {block} 且未入 baseline（新函式／改名須先拆）")
    return out


def baseline_entry(prev, m: dict):
    """--write-baseline：舊條目為 dict（函式棘輪）→ 照寫三指標；否則只寫行數。"""
    return {k: m.get(k, 0) for k in RATCHET_METRICS} if isinstance(prev, dict) else m["lines"]


def scan(root: Path, skill: str | None, changed: bool, staged: bool = False) -> list[dict]:
    rows, base, fbase = [], load_baseline(), load_func_baseline()
    for p in iter_files(root, skill, changed, staged):
        rel = rel_key(root, p)
        kind = classify(rel.relative_to("..") if rel.parts[0] == ".." else rel)
        if not kind or (kind == "data" and '"generated_at"' in p.read_text(errors="replace")[:500]):
            continue
        m = measure(p, kind)
        level, why = judge(kind, m)
        key = str(rel)
        fgrew = func_ratchet_grew(fbase.get(key), m.get("func_cc"), key in base)
        if level == "block" and key in base:
            grew = ratchet_grew(base[key], m) + fgrew
            if grew:
                why += grew
            else:
                level = "baseline"
        elif fgrew:
            level, why = "block", why + fgrew
        rows.append({"path": str(p), "rel": key, "skill": rel.parts[1] if rel.parts[0] == ".." else rel.parts[0], "kind": kind,
                     "level": level, "why": why, **m})
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--skill")
    ap.add_argument("--changed", action="store_true")
    ap.add_argument("--staged", action="store_true", help="只掃已暫存（提交前 SizeGate）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--all-levels", action="store_true", help="連 ok 也列出")
    ap.add_argument("--write-baseline", action="store_true")
    a = ap.parse_args()
    root = a.root.resolve()
    if a.write_baseline and (a.skill or a.changed or a.staged or root != DEFAULT_ROOT.resolve()):
        print("--write-baseline 只准全域掃描（部分掃描會洗掉其他條目）", file=sys.stderr)
        return 2
    rows = scan(root, a.skill, a.changed, a.staged)

    if a.write_baseline:
        prev = load_baseline()
        files = {r["rel"]: baseline_entry(prev.get(r["rel"]), r) for r in rows if r["level"] in ("block", "baseline")}
        funcs = {r["rel"]: dict(sorted(r["func_cc"].items())) for r in rows if r.get("func_cc")}
        BASELINE.write_text(json.dumps({"law": "skills-contract Law 21 SizeLaw", "root": ".claude/skills",
                                        "files": dict(sorted(files.items())),
                                        "functions": dict(sorted(funcs.items()))}, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")
        print(f"baseline ← {len(files)} 檔、{sum(map(len, funcs.values()))} 函式：{BASELINE}")
        return 0

    shown = rows if a.all_levels else [r for r in rows if r["level"] != "ok"]
    order = {"block": 0, "baseline": 1, "warn": 2, "exempt": 3, "ok": 4}
    shown.sort(key=lambda r: (order[r["level"]], -r["lines"]))
    fail = [r for r in rows if r["level"] == "block"]
    if a.json:
        print(json.dumps({"fail": len(fail), "rows": shown}, ensure_ascii=False, indent=1))
    else:
        mark = {"block": "❌", "baseline": "⏸", "warn": "⚠️", "exempt": "🔓", "ok": "✅"}
        for r in shown:
            god = " 〔上帝檔案〕" if r.get("god_file") else ""
            print(f"{mark[r['level']]} {r['level']:<8} {r['kind']:<8} {r['lines']:>5}  {r['path']}{god}")
            for w in r["why"]:
                print(f"      · {w}")
        cnt = {k: sum(r["level"] == k for r in rows) for k in order}
        print(f"\n合計 {len(rows)} 檔｜block {cnt['block']}｜baseline {cnt['baseline']}｜warn {cnt['warn']}"
              f"｜exempt {cnt['exempt']}｜ok {cnt['ok']}")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
