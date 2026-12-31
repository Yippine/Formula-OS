#!/usr/bin/env python3
"""workflow_role_lint — workflow-role-* 七律的機械檢查（workflow-audit A1–A7；唯讀）。

定義：逐一檢查 {skills}/workflow-role-*/SKILL.md；紅＝載入或執行會出錯的律，黃＝該整理但不影響執行。
規則：
  A1 紅  frontmatter 有 name／description，且 layer=5、type=role、user-invocable=true
  A2 紅  同時寫明有 task（-t）與沒 task 兩條分支；只適用 task 者要寫「僅限 task-based」
  A3 紅  有 [sub] 節點就要有 > 輸出宣告
  A4 紅  流程式的箭頭後面不得呼叫 workflow-create／agent-create／workflow-update／agent-update／task-run（禁令句不算）
  A5 紅  有 δ 摘要式
  A6 黃  超過 120 行且沒有 references/
  A7 紅  有 Output Spec 段
架構：純函式 check(text, has_refs)；test=tests/test_workflow_role_lint.py
流程：δ = 列角色 → 逐律判 → 印清單｜--json；有紅 exit 1
用法：workflow_role_lint.py [name …] [--skills DIR] [--json]
"""
import argparse
import json
import re
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
PREFIX = "workflow-role-"
MAX_LINES = 120
CALLER = re.compile(r"(?:\\to|→)\s*(?:\\texttt\{|\\text\{|`)?/?(?:task-run|workflow-create|agent-create|workflow-update|agent-update)\b")
BAN = re.compile(r"FORBIDDEN|MUST NOT|禁止|不得|❌|\\neg|\\not|¬")


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    out = {}
    for ln in (m.group(1).splitlines() if m else []):
        k = re.match(r"([\w-]+):\s*(.*)$", ln)
        if k:
            out[k.group(1)] = k.group(2).split(" #")[0].strip().strip("\"'")
    return out


def check(text, has_refs=False):
    """→ [(律, 燈, 說明)]"""
    fm, out = frontmatter(text), []
    bad = [k for k, v in (("layer", "5"), ("type", "role"), ("user-invocable", "true")) if fm.get(k, "").lower() != v]
    bad += [k for k in ("name", "description") if not fm.get(k)]
    if bad:
        out.append(("A1", "red", "frontmatter 不合：" + "、".join(bad)))
    if "僅限 task-based" not in text and not re.search(r"(?<![\w-])-t(?:\\?[ ;,)`]|\\;)", text):
        out.append(("A2", "red", "沒寫有 task／沒 task 兩條分支，也沒寫「僅限 task-based」"))
    if "[sub]" in text and ">" not in text.split("[sub]", 1)[1] and "\\gt" not in text:
        out.append(("A3", "red", "[sub] 節點沒有 > 輸出宣告"))
    for i, ln in enumerate(text.splitlines(), 1):
        if CALLER.search(ln) and not BAN.search(ln):
            out.append(("A4", "red", "第 %d 行反向呼叫上層流程" % i))
    if not re.search(r"\\delta|δ", text):
        out.append(("A5", "red", "缺 δ 摘要式"))
    n = len(text.splitlines())
    if n > MAX_LINES and not has_refs:
        out.append(("A6", "yellow", "%d 行，且沒有抽 references/" % n))
    if not re.search(r"^#+ .*Output Spec", text, re.M):
        out.append(("A7", "red", "沒有 Output Spec 段"))
    return out


def scan(skills, names=()):
    rows, seen = [], 0
    for p in sorted(Path(skills).glob(PREFIX + "*/SKILL.md")):
        role = p.parent.name
        if names and role not in names and role[len(PREFIX):] not in names:
            continue
        seen += 1
        for law, light, msg in check(p.read_text(encoding="utf-8"), (p.parent / "references").is_dir()):
            rows.append({"check": law, "light": light, "target": role, "msg": msg})
    return seen, rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="workflow-role 七律檢查（唯讀）")
    ap.add_argument("names", nargs="*")
    ap.add_argument("--skills", default=str(SKILLS))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    seen, rows = scan(a.skills, a.names)
    if not seen:
        print("找不到 workflow-role-*：%s" % a.skills, file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps({"scanned": seen, "findings": rows}, ensure_ascii=False))
    else:
        for r in sorted(rows, key=lambda r: (r["light"] != "red", r["target"])):
            print("%s %s %s：%s" % ("紅" if r["light"] == "red" else "黃", r["check"], r["target"], r["msg"]))
        print("掃 %d 個角色；紅 %d、黃 %d" % (seen, sum(r["light"] == "red" for r in rows), sum(r["light"] == "yellow" for r in rows)))
    return 1 if any(r["light"] == "red" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
