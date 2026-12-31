#!/usr/bin/env python3
"""h9 AccessLog（PostToolUse：Read；M01' 深度訊號源）

定義：.ai-core 實體檔被 Read → append 一行 access log；消化端＝h7 批次餵 depth_engine.reinforce。
規則：
  R1 每 Read 一行 append
  R2 entity id 同 omega_index（{type}:{stem}）；非實體記 raw path
  R3 fail-silent：異常 exit 0
架構：PostToolUse（Read）；寫 aicore_paths.resolve_state_dir()/access-log.jsonl；import aicore_paths、fos_gate；test=test_h9_access_log.py
流程：δ = file_path → entity id｜raw path → append access-log.jsonl → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import aicore_paths

HOOKS_DIR = Path(__file__).resolve().parent
AI_CORE = aicore_paths.resolve_aicore_root().resolve()  # symlink-safe: entity_id() compares against path.resolve()
LOG_P = aicore_paths.resolve_state_dir() / "access-log.jsonl"

ENTITY_FILES = {"TASK.md": "task", "PROJECT.md": "project", "SESSION.md": "session", "REPO.md": "repo"}
DATE_DIR_TYPES = {"memory": "memory", "events": "event"}
SUBDIR_TYPES = {"tasks": "task", "projects": "project", "schedule": "schedule",
                "sessions": "session", "notes": "note", "repos": "repo"}


def entity_id(path: Path):
    """推導實體 id；archived 路徑照常推導（不忽略），回傳 (eid, is_archived)。"""
    try:
        rel = path.resolve().relative_to(AI_CORE)
    except ValueError:
        return None, False
    parts = rel.parts
    if not parts or path.suffix != ".md":
        return None, False
    is_archived = "archived" in parts
    top = parts[0]
    # archived 目錄下：跳過 archived/ 段，取下一層 slug
    active_parts = [p for i, p in enumerate(parts) if p != "archived"
                    and not (i and parts[i - 1] == "archived" and re.fullmatch(r"\d{6}", p))]   # archived/{yyMMdd}/{slug}：日期段也跳過
    if not active_parts:
        return None, is_archived
    active_top = active_parts[0]
    if path.name in ENTITY_FILES and len(active_parts) >= 2:
        return f"{ENTITY_FILES[path.name]}:{active_parts[1]}", is_archived
    if active_top in DATE_DIR_TYPES:
        return f"{DATE_DIR_TYPES[active_top]}:{path.stem}", is_archived
    if active_top in SUBDIR_TYPES:
        # 目錄型實體（task/project/session）：references/ 等子檔歸屬其實體目錄；
        # 檔案型實體（note/repo）：以檔名為 stem
        if active_top in ("tasks", "projects", "sessions") and len(active_parts) >= 2:
            return f"{SUBDIR_TYPES[active_top]}:{active_parts[1]}", is_archived
        return f"{SUBDIR_TYPES[active_top]}:{path.stem}", is_archived
    return None, is_archived


def main():
    try:
        data = json.loads(sys.stdin.read())
        fp = (data.get("tool_input") or {}).get("file_path", "")
        if not fp:
            sys.exit(0)
        eid, is_archived = entity_id(Path(fp))
        if not eid:
            sys.exit(0)
        LOG_P.parent.mkdir(exist_ok=True)
        entry = {
            "id": eid,
            "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
            "session_id": data.get("session_id", ""),
        }
        if is_archived:
            entry["archived"] = True
        # 單次 os.write＋O_APPEND（<4 KB 原子）：防並行寫入撕裂成殘片行（261111 G0-D3）
        line = (json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8")
        fd = os.open(LOG_P, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
