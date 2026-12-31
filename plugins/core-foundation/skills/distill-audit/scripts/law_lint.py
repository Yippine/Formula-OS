#!/usr/bin/env python3
"""law-lint（壓縮引擎最小版）：律文層量測＋只降不升棘輪，只警告不擋。

量測（每個 skill 的 .md，排除 archived／.plain.md／cases 帳）：
  laws     具名律數（XxxLaw／Rule／Gate／Guard，不重複）
  law_ln   律行數（含至少一個律名之行）
  patch_ln 補丁行數（律行且含 yyMMdd 日期標記＝事故補丁，應搬 references/cases.ndjson）
棘輪：baseline＝references/law-baseline.json；laws 或 patch_ln 比 baseline 大 → ⚠️（新增律請同輪指名合併／封存一條）。
用法：
  law_lint.py [--skill NAME ...] [--changed] [--json] [--top 15]
  law_lint.py --write-baseline        以現況重寫 baseline（只在精煉後縮小時用）
  law_lint.py --add-missing           只補 baseline 沒有的 skill，既有數字不動（棘輪不放鬆）
恆 exit 0（D3.3：先警告兩週，看誤擋再決定升 hook）。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
SKILLS = HERE.parents[2]
REPO = HERE.parents[4]
BASELINE = HERE.parents[1] / "references" / "law-baseline.json"
LAW = re.compile(r"(?<![A-Za-z])([A-Z][a-z0-9]+(?:[A-Z][a-z0-9]+)*(?:Law|Rule|Gate|Guard))(?![a-z])")
DATE = re.compile(r"(?<!\d)(2[56](?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01]))(?!\d)")


def _md_files(skill_dir: Path):
    for p in skill_dir.rglob("*.md"):
        s = str(p)
        if "/archived/" in s or s.endswith(".plain.md") or p.name.startswith("cases"):
            continue
        yield p


def measure(skill_dir: Path) -> dict:
    laws, law_ln, patch_ln = set(), 0, 0
    for p in _md_files(skill_dir):
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for line in text.splitlines():
            names = LAW.findall(line)
            if not names:
                continue
            laws.update(names)
            law_ln += 1
            if DATE.search(line):
                patch_ln += 1
    return {"laws": len(laws), "law_ln": law_ln, "patch_ln": patch_ln}


def _changed_skills() -> list[str]:
    try:
        out = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", ".claude/skills"],
                             capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    names = set()
    for ln in out.splitlines():
        parts = ln[3:].strip().strip('"').split("/")
        if len(parts) > 2 and parts[0] == ".claude" and parts[1] == "skills":
            names.add(parts[2])
    return sorted(names)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill", nargs="*")
    ap.add_argument("--changed", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--add-missing", action="store_true")
    a = ap.parse_args()

    if a.skill:
        names = a.skill
    elif a.changed:
        names = _changed_skills()
    else:
        names = sorted(d.name for d in SKILLS.iterdir() if (d / "SKILL.md").is_file())
    rows = {n: measure(SKILLS / n) for n in names if (SKILLS / n).is_dir()}

    if a.write_baseline:
        base = {"law": "formula-contract DistillLaw · law-lint ratchet", "skills": rows}
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE.write_text(json.dumps(base, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"baseline 已寫入 {len(rows)} 個 skill → {BASELINE.relative_to(REPO)}")
        return 0

    base = {}
    if BASELINE.is_file():
        base = json.loads(BASELINE.read_text(encoding="utf-8")).get("skills", {})
    if a.add_missing:
        new = {n: r for n, r in rows.items() if n not in base}
        doc = {"law": "formula-contract DistillLaw · law-lint ratchet", "skills": {**base, **new}}
        BASELINE.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"baseline 補進 {len(new)} 個 skill，既有 {len(base)} 個不動")
        return 0
    warns = []
    for n, r in rows.items():
        b = base.get(n)
        if b is None:
            if r["laws"]:
                warns.append((n, "新 skill 未入 baseline", r, None))
            continue
        if r["laws"] > b["laws"] or r["patch_ln"] > b["patch_ln"]:
            warns.append((n, "律數或補丁行變多（一進一出：同輪指名合併／封存一條）", r, b))
    tot = {k: sum(r[k] for r in rows.values()) for k in ("laws", "law_ln", "patch_ln")}
    ratio = round(tot["patch_ln"] / tot["law_ln"] * 100, 1) if tot["law_ln"] else 0.0
    top = sorted(rows.items(), key=lambda kv: kv[1]["patch_ln"], reverse=True)[: a.top]

    if a.json:
        print(json.dumps({"total": tot, "patch_ratio": ratio, "warns": [
            {"skill": n, "why": w, "now": r, "baseline": b} for n, w, r, b in warns],
            "top_patch": [{"skill": n, **r} for n, r in top]}, ensure_ascii=False, indent=1))
        return 0
    print(f"律文量測：{len(rows)} skill｜律 {tot['laws']}｜律行 {tot['law_ln']}｜補丁行 {tot['patch_ln']}（{ratio}%）")
    for n, w, r, b in warns:
        bs = f"｜baseline 律 {b['laws']} 補丁 {b['patch_ln']}" if b else ""
        print(f"⚠️ {n}：{w}｜現 律 {r['laws']} 補丁 {r['patch_ln']}{bs}")
    if len(rows) > 1:
        print("補丁行最多：" + "、".join(f"{n} {r['patch_ln']}" for n, r in top if r["patch_ln"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
