#!/usr/bin/env python3
"""agent_role_lint — agent-role-* 六律的機械檢查（agent-audit A1–A6；唯讀）。

定義：逐一檢查 {skills}/agent-role-*/SKILL.md；紅＝違反會讓流程卡死或載入錯的律，黃＝該整理但不影響執行。
規則：
  A1 紅  frontmatter 有 name／description，且 layer=5、type=role、user-invocable=true
  A2 紅  寫明完成與失敗都要 agent-update（漏寫＝等待方永遠等不到狀態）
  A3 紅  寫明 def.md 與 .log（三檔律）；只在對話回覆、不建檔的角色不適用（文內寫「不落檔」或「不建立任何檔案」）
  A4 紅  流程式的箭頭後面不得呼叫 task-run／workflow-create／agent-create／workflow-update（禁令句不算）
  A5 紅  有 δ 摘要式
  A6 黃  超過 120 行且沒有 references/（有 references＝已抽出，行數只供人判）
架構：純函式 check(text, has_refs)；test=tests/test_agent_role_lint.py
流程：δ = 列角色 → 逐律判 → 印清單｜--json；有紅 exit 1
用法：agent_role_lint.py [name …] [--skills DIR] [--json]
"""
import argparse
import json
import re
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
MAX_LINES = 120
NO_FILE = re.compile(r"不落檔|不建立任何檔案|不寫任何檔")
CALLER = re.compile(r"(?:\\to|→)\s*(?:\\texttt\{|\\text\{|`)?/?(?:task-run|workflow-create|agent-create|workflow-update)\b")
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
    if not ("agent-update" in text and "completed" in text and "failed" in text):
        out.append(("A2", "red", "沒寫完成與失敗都要 agent-update"))
    if not NO_FILE.search(text) and not ("def.md" in text and re.search(r"\.log\b|\{def\.md, ?log\}|def\.md[^\n]*\blog\b", text)):
        out.append(("A3", "red", "沒寫三檔（def.md／md／log）由誰建立"))
    for i, ln in enumerate(text.splitlines(), 1):
        if CALLER.search(ln) and not BAN.search(ln):
            out.append(("A4", "red", "第 %d 行反向呼叫上層流程" % i))
    if not re.search(r"\\delta|δ", text):
        out.append(("A5", "red", "缺 δ 摘要式"))
    n = len(text.splitlines())
    if n > MAX_LINES and not has_refs:
        out.append(("A6", "yellow", "%d 行，且沒有抽 references/" % n))
    return out


def scan(skills, names=(), prefix="agent-role-", fn=check):
    rows, seen = [], 0
    for p in sorted(Path(skills).glob(prefix + "*/SKILL.md")):
        role = p.parent.name
        if names and role not in names and role[len(prefix):] not in names:
            continue
        seen += 1
        for law, light, msg in fn(p.read_text(encoding="utf-8"), (p.parent / "references").is_dir()):
            rows.append({"check": law, "light": light, "target": role, "msg": msg})
    return seen, rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="agent-role 六律檢查（唯讀）")
    ap.add_argument("names", nargs="*")
    ap.add_argument("--skills", default=str(SKILLS))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    seen, rows = scan(a.skills, a.names)
    if not seen:
        print("找不到 agent-role-*：%s" % a.skills, file=sys.stderr)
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
