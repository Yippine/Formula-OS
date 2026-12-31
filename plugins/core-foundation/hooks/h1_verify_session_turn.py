#!/usr/bin/env python3
"""h1 VerifySessionTurn（PostToolUse：Write；O2／O3／O4）

定義：Write 寫入 .ai-core/sessions/*/turns/[develop/｜discuss[-topic]/]*-ai.md → 驗 turn 檔、SESSION.md turn_count、SESSIONLIST.json entry 齊備，缺則 additionalContext 補救指引。
規則：
  R1 只在 file_path 符合上述 {n}-ai.md 時動作，其餘 exit 0；保留零填充（051）
  R2 O2＝{n}-ai.md 存在；O3＝SESSION.md turn_count；O4＝SESSIONLIST.json 有 entry；任一缺 → 補救指引；不查 {n}-user.md（現行佈局的 user 半步可為 writer 檔或另一編號）
  R3 fail-silent：永遠 exit 0，不阻擋
架構：PostToolUse（Write）；讀 turns、SESSION.md、SESSIONLIST.json；import aicore_paths、fos_gate；test=test_turns_dir_and_roles.py；間接
流程：δ = 比對 file_path → 讀相關檔 → failures → additionalContext → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import re
import sys
from pathlib import Path

import aicore_paths


def main():
    try:
        raw = sys.stdin.read()
        data = json.loads(raw)
    except Exception:
        sys.exit(0)

    try:
        tool_name = data.get("tool_name", "")
        tool_input = data.get("tool_input", {})
        file_path = tool_input.get("file_path", "")
        cwd = data.get("cwd", "")

        if not cwd:
            sys.exit(0)

        cwd_path = Path(cwd)

        # 識別條件：.ai-core/sessions/*/turns/*-ai.md
        pattern = re.compile(r"\.ai-core/sessions/([^/]+)/(turns(?:/(?:develop|discuss(?:-[\w-]+)?))?)/(\d+)-ai\.md$")
        match = pattern.search(file_path.replace("\\", "/"))
        if not match:
            sys.exit(0)

        session_name = match.group(1)
        turns_rel = match.group(2)          # turns | turns/develop | turns/discuss[-topic]
        turn_str = match.group(3)           # 保留零填充（051）以對得上實檔名
        turn_n = int(turn_str)

        ai_core = aicore_paths.resolve_aicore_root()
        session_dir = ai_core / "sessions" / session_name
        ai_md = session_dir / turns_rel / f"{turn_str}-ai.md"
        session_md = session_dir / "SESSION.md"

        failures = []

        # O2: turns/{n}-ai.md 存在
        if not ai_md.exists():
            failures.append(f"O2: {turns_rel}/{turn_str}-ai.md 不存在（寫入失敗或路徑錯誤）")

        # O3: SESSION.md turn_count 是否遞增
        if session_md.exists():
            content = session_md.read_text(encoding="utf-8")
            fm_match = re.search(r"^turn_count:\s*(\d+)", content, re.MULTILINE)
            if fm_match:
                turn_count = int(fm_match.group(1))
                if turn_count < turn_n:
                    failures.append(
                        f"O3: SESSION.md turn_count={turn_count} 未達 {turn_n}，"
                        f"請執行 session-update 更新 turn_count 與 modified"
                    )
            else:
                failures.append("O3: SESSION.md 缺少 turn_count 欄位，請補全 frontmatter")
        else:
            failures.append(f"O3: SESSION.md 不存在於 {session_dir}，session 結構異常")

        # O4: 本卡 SESSIONLIST.json（在卡目錄內）已登記此輪
        try:
            turns = json.loads((session_dir / "SESSIONLIST.json").read_text(encoding="utf-8")).get("turns", [])
            if turn_n not in {t.get("index") for t in turns}:
                failures.append(f"O4: {session_name}/SESSIONLIST.json 沒有第 {turn_n} 輪的登記")
        except (OSError, ValueError, AttributeError):
            failures.append(f"O4: {session_name}/SESSIONLIST.json 不存在或讀不懂")

        if failures:
            output = {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext":
                      f"⟪h1⟫ {session_name} 第 {turn_n} 輪有 {len(failures)} 條登記還沒看到，若尚未更新，接著用 session-update 補：" + "｜".join(failures)}}
            print(json.dumps(output, ensure_ascii=False))

    except Exception:
        pass  # fail-silent

    sys.exit(0)


if __name__ == "__main__":
    main()
