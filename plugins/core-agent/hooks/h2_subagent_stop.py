#!/usr/bin/env python3
"""h2 SubagentStop（SubagentStop：任何 subagent 結束；seam 完成信號）

定義：subagent 結束 → 寫 seam.json 完成信號，供 h7 attention 與 h8 感知。
規則：
  R1 無條件寫 seam.json（asyncRewake 閉環，D5 PoC I3），不輸出、不阻擋
  R2 不查 agents/*.md 狀態：Claude Code 給的 agent_id 是每次隨機的代碼（如 a4a55aa9297508b3a），對不到角色檔名；
     舊版的補救提醒因此從未送出，且格式也不是官方欄位（261223 實測收不到），已移除。狀態收尾由 h3 Stop 與角色檔的寫入義務負責
架構：SubagentStop；寫 state/seam.json；import aicore_paths、fos_gate；test=test_h2_seam.py
流程：δ = 讀 stdin → 寫 seam.json → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import sys
from datetime import datetime

import aicore_paths


SEAM_PATH = aicore_paths.resolve_state_dir() / "seam.json"


def write_seam_subagent_stop(agent_id: str):
    """SubagentStop → seam 完成信號；h7 attention 據此感知子代理完成事件。"""
    try:
        aicore_paths.merge_state_json(SEAM_PATH, lambda seam: seam.update(
            last_subagent_stop_at=datetime.now().astimezone().isoformat(timespec="seconds"),
            last_subagent_id=agent_id, subagent_stops_total=seam.get("subagent_stops_total", 0) + 1))
    except Exception:
        pass  # fail-silent，無阻斷權


def main():
    try:
        data = json.loads(sys.stdin.read())
        write_seam_subagent_stop(data.get("agent_id", ""))
    except Exception:
        pass  # fail-silent
    sys.exit(0)


if __name__ == "__main__":
    main()
