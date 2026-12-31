#!/usr/bin/env python3
"""h23 TemplateLint（PostToolUse：Write|Edit；SSOT＝skills/templates-contract SKILL.md；檢查器＝template_lint.py）

定義：寫入檔違反 active 模板 → 注入一行修正提示（不擋）。
規則：
  R1 違反 active 模板（*-template/template.yaml；舊 template-registry，新優先）→ 提示；T1 由 turn-write 拒寫
  R2 Edit 只把 new_string 交 formula 規則
  R3 template.yaml 宣告 h23: false 不提示；未納管零輸出
  R4 fail-silent
架構：PostToolUse（matcher Write|Edit）；import template_lint、fos_gate；test=test_h23_template_lint.py（規則本身測於 template_lint）
流程：δ = 讀 stdin → template_lint 判違規 → 提示｜零輸出 → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op（i68 R2 隨 core-foundation 發布）
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "templates-contract" / "scripts"))


def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return
    fp = (d.get("tool_input") or {}).get("file_path") or ""
    if not fp.endswith(".md") or ".ai-core/" not in fp.replace("\\", "/"):
        return
    import template_lint
    ti = d.get("tool_input") or {}
    changed = ti.get("new_string") if d.get("tool_name") == "Edit" else None
    tid, bad = template_lint.lint_file(fp, changed=changed, hook=True)
    if tid and bad:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext":
            "⟪template-lint⟫ %s 不符模板 %s：%s → 依模板修正；規格見 {x}-template skill；若模板本身過時，同一種偏離滿 3 次改提議更新模板（DriftLaw）"
            % (Path(fp).name, tid, "；".join(bad))}}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
