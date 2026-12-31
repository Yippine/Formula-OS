#!/usr/bin/env python3
"""h2 AuditAgentStatus（PostToolUse：Write｜Edit；H2a Agent Status 被動 audit，觀察層，不強制；O10 可見性）

定義：寫入任務 agent 檔 → 把狀態 append 到 h2-audit.log，純觀察。
規則：
  R1 Trigger：目標為 .ai-core/tasks/*/agents/*.md（排除 *.def.md、*.log）
  R2 只 append 狀態目錄（.claude/state/）h2-audit.log，不寫套件的 hooks/（超限輪替至 .1），不 stdout
  R3 fail-silent，恆 exit 0
架構：PostToolUse matcher Write｜Edit；import aicore_paths；test=test_h2_audit_agent_status.py
流程：δ = 路徑命中 → append h2-audit.log → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import aicore_paths


def main():
    try:
        raw = sys.stdin.read()
        data = json.loads(raw)
    except Exception:
        sys.exit(0)

    try:
        tool_input = data.get("tool_input", {})
        file_path = tool_input.get("file_path", "")
        cwd = data.get("cwd", "")

        if not cwd:
            sys.exit(0)

        cwd_path = Path(cwd)

        # 識別條件：.ai-core/tasks/*/agents/*.md（排除 *.def.md 與 *.log）
        pattern = re.compile(
            r"\.ai-core/tasks/([^/]+)/agents/([^/]+)\.md$"
        )
        norm_path = file_path.replace("\\", "/")
        match = pattern.search(norm_path)
        if not match or norm_path.endswith(".def.md"):
            sys.exit(0)

        task_name = match.group(1)
        agent_name = match.group(2)

        # 讀取 agent md 的 frontmatter status
        agent_md = aicore_paths.resolve_aicore_root() / "tasks" / task_name / "agents" / f"{agent_name}.md"
        status = "unknown"
        role = "unknown"

        if agent_md.exists():
            content = agent_md.read_text(encoding="utf-8")
            status_m = re.search(r"^status:\s*(.+)$", content, re.MULTILINE)
            role_m = re.search(r"^role:\s*(.+)$", content, re.MULTILINE)
            if status_m:
                status = status_m.group(1).strip()
            if role_m:
                role = role_m.group(1).strip()

        # Append to h2-audit.log（超限先輪替至 .1）
        # 不從 cwd 推路徑（260908：cwd 已在 .claude 內時會疊出 .claude/.claude）；
        # 也不寫 hooks/（那是套件程式碼目錄，混入日誌會造成 fos_drift 假落差，同 h5 261130）。
        audit_log = aicore_paths.resolve_state_dir() / "h2-audit.log"
        import log_rotate
        log_rotate.rotate(audit_log)

        ts = datetime.now().astimezone().isoformat(timespec="seconds")
        log_entry = (
            f"[{ts}] H2a | task={task_name} agent={agent_name} "
            f"role={role} status={status}\n"
        )
        with open(audit_log, "a", encoding="utf-8") as f:
            f.write(log_entry)

    except Exception:
        pass  # fail-silent

    sys.exit(0)


if __name__ == "__main__":
    main()
