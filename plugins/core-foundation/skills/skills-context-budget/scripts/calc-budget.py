#!/usr/bin/env python3
"""skills-context-budget 離線計算器。

實測式：n = ceil( (Σlen(desc) + Σlen(name) + 4·n_skill) × 1.2 )

  - 直接掃描真實 desc/name 字元（空 desc 自然計為 0，無需特判）
  - disable-model-invocation: true 的 skill 不進清單，不計
  - 4·n_skill = 每筆 "- name: desc\\n" 渲染框架開銷
  - ×1.2 = 20% 成長緩衝

用法：
  calc-budget.py                  # 只印報告（dry-run）
  calc-budget.py --apply          # 寫入 project .claude/settings.json
  calc-budget.py --apply --global # 寫入 ~/.claude/settings.json
  calc-budget.py --json           # 機器可讀輸出
"""
import sys, os, glob, json, math, re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
SKILLS_GLOB = os.path.join(ROOT, ".claude/skills/*/SKILL.md")
SAFETY = 1.2
FRAME = 4  # "- " + ": " + "\n" 渲染開銷/筆

def parse_field(path, field):
    pat = re.compile(r"^%s:\s*(.*)$" % field)
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            m = pat.match(line)
            if m:
                return m.group(1).strip().strip('"\'')
    return ""

def calc():
    files = [f for f in glob.glob(SKILLS_GLOB) if "/archived/" not in f
             and parse_field(f, "disable-model-invocation").lower() != "true"]
    desc_chars = name_chars = nonempty = 0
    for f in files:
        d = parse_field(f, "description")
        nm = parse_field(f, "name")
        desc_chars += len(d)
        name_chars += len(nm)
        if d:
            nonempty += 1
    n_skill = len(files)
    rendered = desc_chars + name_chars + FRAME * n_skill
    budget = math.ceil(rendered * SAFETY)
    return {
        "skill_count": n_skill,
        "nonempty_desc": nonempty,
        "empty_desc": n_skill - nonempty,
        "desc_chars": desc_chars,
        "name_chars": name_chars,
        "rendered_chars": rendered,
        "safety": SAFETY,
        "budget": budget,
    }

def settings_path(use_global):
    return os.path.expanduser("~/.claude/settings.json") if use_global \
        else os.path.join(ROOT, ".claude/settings.json")

def apply(budget, use_global):
    p = settings_path(use_global)
    data = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    old = data.get("env", {}).get("SLASH_COMMAND_TOOL_CHAR_BUDGET")
    data.setdefault("env", {})["SLASH_COMMAND_TOOL_CHAR_BUDGET"] = str(budget)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return p, old

def main():
    use_global = "--global" in sys.argv
    do_apply = "--apply" in sys.argv
    as_json = "--json" in sys.argv
    r = calc()
    if as_json:
        print(json.dumps(r, ensure_ascii=False))
        return
    print(f"Skills:   {r['skill_count']} (desc {r['nonempty_desc']} / empty {r['empty_desc']})")
    print(f"Chars:    desc {r['desc_chars']} + name {r['name_chars']} + frame {FRAME*r['skill_count']} = {r['rendered_chars']}")
    print(f"Budget:   ceil({r['rendered_chars']} × {SAFETY}) = {r['budget']}")
    if do_apply:
        p, old = apply(r["budget"], use_global)
        print(f"\n✅ SLASH_COMMAND_TOOL_CHAR_BUDGET: {old} → {r['budget']}")
        print(f"   Target: {p}")
        print(f"   Restart claude to reload.")
    else:
        print("\n(dry-run；加 --apply 寫入設定)")

if __name__ == "__main__":
    main()
