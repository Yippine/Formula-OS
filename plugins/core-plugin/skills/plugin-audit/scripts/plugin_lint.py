#!/usr/bin/env python3
"""plugin_lint — PLUGIN.md 結構檢查（plugin-audit 的機械段；唯讀）。

定義：逐一檢查 {plugins}/*/PLUGIN.md 與它宣稱收錄的檔對不對得上；語意面（地區假設、機敏變體）仍由 plugin-audit 人判。
規則：
  C1 紅  slug 與目錄名相同、version 是 x.y.z、scope ∈ {core, tool, domain, personal}
  C2 紅  includes 的 skill 目錄存在（否則裝了包卻少東西）
  C3 紅  hook_includes 的檔存在於 hooks/
  C4 紅  同一支 skill 被兩個以上「會上架」的包收錄（兩份各自更新會打架）
  C5 黃  沒有任何包收錄的 skill（可能是刻意不發佈，由人判）；合成一筆，不逐支計
架構：純函式 lint(plugins, claude)；test=tests/test_plugin_lint.py
流程：δ = 讀各包 frontmatter → C1–C3 逐包 → C4／C5 跨包 → 印清單｜--json；有紅 exit 1
用法：plugin_lint.py [--plugins DIR] [--claude DIR] [--json]
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

CLAUDE = Path(__file__).resolve().parents[3]
SCOPES = {"core", "tool", "domain", "personal"}


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    import yaml
    try:
        return yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError:
        return {}


def lint(plugins, claude):
    """→ (包數, [{check, light, target, msg}])"""
    claude, rows, owners, listed, n = Path(claude), [], {}, set(), 0

    def red(c, t, m):
        rows.append({"check": c, "light": "red", "target": t, "msg": m})

    for p in sorted(Path(plugins).glob("*/PLUGIN.md")):
        slug = p.parent.name
        if slug == "archived":
            continue
        n += 1
        fm = frontmatter(p.read_text(encoding="utf-8"))
        if fm.get("slug") != slug:
            red("C1", slug, "slug 寫成「%s」，與目錄名不同" % fm.get("slug"))
        if not re.fullmatch(r"\d+\.\d+\.\d+", str(fm.get("version") or "")):
            red("C1", slug, "version「%s」不是 x.y.z" % fm.get("version"))
        if fm.get("scope") not in SCOPES:
            red("C1", slug, "scope「%s」不在允許值內" % fm.get("scope"))
        for s in fm.get("includes") or []:
            listed.add(s)
            if not (claude / "skills" / s / "SKILL.md").is_file():
                red("C2", slug, "收錄的 skill 不存在：%s" % s)
            if fm.get("marketplace_entry") is True:
                owners.setdefault(s, []).append(slug)
        for h in fm.get("hook_includes") or []:
            if not (claude / "hooks" / h).exists():
                red("C3", slug, "收錄的 hook 不存在：%s" % h)
    for s, ps in sorted(owners.items()):
        if len(ps) > 1:
            red("C4", s, "同時被 %s 收錄" % "、".join(ps))
    loose = sorted(p.parent.name for p in (claude / "skills").glob("*/SKILL.md") if p.parent.name not in listed)
    if n and loose:
        rows.append({"check": "C5", "light": "yellow", "target": "未收錄", "msg": "%d 支：%s" % (len(loose), "、".join(loose))})
    return n, rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="PLUGIN.md 結構檢查（唯讀）")
    ap.add_argument("--plugins", default=str(Path(os.environ.get("AI_CORE_ROOT") or "~/.ai-core").expanduser() / "plugins"))
    ap.add_argument("--claude", default=str(CLAUDE))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    seen, rows = lint(a.plugins, a.claude)
    if not seen:
        print("找不到任何 PLUGIN.md：%s" % a.plugins, file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps({"scanned": seen, "findings": rows}, ensure_ascii=False))
    else:
        for r in rows:
            print("%s %s %s：%s" % ("紅" if r["light"] == "red" else "黃", r["check"], r["target"], r["msg"]))
        print("掃 %d 包；紅 %d、黃 %d" % (seen, sum(r["light"] == "red" for r in rows), sum(r["light"] == "yellow" for r in rows)))
    return 1 if any(r["light"] == "red" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
