#!/usr/bin/env python3
"""StackPack 完整度審計（system-sphere-contract §五 StackPackLaw）：一次排查 FOS 所有技術棧型 skill 家族。

用法：stack_pack_audit.py [--json]
- 技術棧＝存在 {x}-contract 且 x 不屬 AI Core 核心契約者；另列「≥4 支同前綴但無 contract」的候選家族
- 六件：stack.yaml／掛格表／checks.yaml／入口 audit（stack.yaml entry 存在）／遙測（telemetry 欄）／退場（retire 欄）
- 掛格表覆蓋：{x}-* skill 未出現在掛格表者列為未掛
"""
import argparse, json, re
from pathlib import Path

SK = Path(__file__).resolve().parents[2]
CORE = {"agents", "ai-core", "attention", "events", "chats", "conscience", "emotion", "formula", "hooks",
        "memory", "notes", "ota", "plugins", "projects", "repos", "schedule", "self-management", "sessions",
        "skills", "system-sphere", "tasks", "thought-sphere", "workflows"}
NON_STACK = CORE | {"agent", "workflow", "skill", "task", "note", "session", "event", "project", "schedule", "repo",
                    "memory", "hook", "plugin", "persona", "chat", "entity", "entities", "ai", "text", "docs", "disk",
                    "graph", "heartbeat", "gitignore", "listing", "statusline", "device", "env", "image", "sheet", "deck",
                    "video"}   # video：D036.2（261020）裁定為影片製作流程家族，非技術棧


def field(yaml_text, key):
    m = re.search(rf"^{key}:[ \t]*([^\s#].*?)[ \t]*(?:#.*)?$", yaml_text, re.M)
    return m.group(1).strip().strip("\"'") if m else ""


def audit(x):
    ref = SK / f"{x}-contract" / "references"
    sy = ref / "stack.yaml"
    st = sy.read_text(encoding="utf-8") if sy.exists() else ""
    mt_rel = field(st, "mount_table") or "references/ss-mount-table.md"
    mt = SK / f"{x}-contract" / mt_rel
    ck_rel = field(st, "checks") or "references/checks.yaml"
    entry = field(st, "entry")
    family = sorted(p.name for p in SK.glob(f"{x}-*") if p.is_dir() and p.name != f"{x}-contract")
    mt_text = mt.read_text(encoding="utf-8") if mt.exists() else ""
    mt_text = mt_text.split("\n## 待落格")[0]  # 骨架列在此節的 skill 還沒落格
    unmounted = [s for s in family if not re.search(rf"(?<![\w-]){re.escape(s)}(?![\w-])", mt_text)]
    parts = {
        "stack.yaml": sy.exists(),
        "掛格表": mt.exists(),
        "checks.yaml": (SK / f"{x}-contract" / ck_rel).exists(),
        "入口 audit": bool(entry) and (SK / entry).is_dir(),
        "遙測": bool(field(st, "telemetry")),
        "退場": bool(field(st, "retire")),
    }
    return {"stack": x, "skills": len(family), "parts": parts, "score": sum(parts.values()),
            "unmounted": unmounted if mt.exists() else ["（無掛格表）"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    stacks = sorted(p.name[:-9] for p in SK.glob("*-contract") if p.is_dir() and p.name[:-9] not in CORE)
    rows = [audit(x) for x in stacks]
    pref = {}
    for p in SK.iterdir():
        if p.is_dir() and "-" in p.name and p.name != "archived":
            pref.setdefault(p.name.split("-")[0], []).append(p.name)
    cands = {k: len(v) for k, v in pref.items() if len(v) >= 4 and k not in NON_STACK and k not in stacks}
    out = {"stacks": rows, "candidates_no_contract": cands}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1)); return
    print("| 技術棧 | skills | " + " | ".join(rows[0]["parts"]) + " | 分 | 未掛格 |" if rows else "∅ 無技術棧 contract")
    if rows:
        print("|" + "---|" * (len(rows[0]["parts"]) + 4))
    for r in rows:
        marks = " | ".join("✅" if v else "❌" for v in r["parts"].values())
        um = "、".join(r["unmounted"][:6]) + ("…" if len(r["unmounted"]) > 6 else "") or "—"
        print(f"| {r['stack']} | {r['skills']} | {marks} | {r['score']}/6 | {um} |")
    if cands:
        print("\n候選家族（≥4 支同前綴、無 contract；是否屬技術棧由人判）：" + "、".join(f"{k}({n})" for k, n in sorted(cands.items())))


if __name__ == "__main__":
    main()
