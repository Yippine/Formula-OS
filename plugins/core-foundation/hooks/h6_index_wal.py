#!/usr/bin/env python3
"""h6 IndexWAL（PostToolUse：Write｜Edit；SSOT＝A03v4 §四）

定義：.ai-core 實體檔被寫入 → 記錄於 WAL（sha256 冪等），供 omega_index.py rebuild 消化。
規則：
  R1 file_path 不在 Ω 實體域 → exit 0
  R2 WAL 已有同 path＋hash → exit 0；否則 flock append
  R3 WAL＝髒標記＋crash 恢復憑證；h7 見 WAL 非空觸發 omega_index.py 全量 rebuild
  R4 fail-silent：異常 exit 0
架構：PostToolUse（Write｜Edit）；寫 WAL；下游 h7、omega_index.py；import fos_gate；test=無（無專屬測試檔）
流程：δ = 讀 stdin → 判實體域 → sha256 → 查 WAL → flock append → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import aicore_paths

HOOKS_DIR = Path(__file__).resolve().parent
AI_CORE = aicore_paths.resolve_aicore_root().resolve()  # symlink-safe: relative_to() compares against path.resolve()
STATE_DIR = aicore_paths.resolve_state_dir()
WAL_PATH = STATE_DIR / "index-wal.jsonl"

# Ω 實體域：.ai-core 下這些子樹的 .md 寫入才觸發（archived 除外）
OMEGA_SUBDIRS = ("tasks", "projects", "events", "schedule", "memory", "sessions", "notes", "repos", "videos")


def in_omega(path: Path) -> bool:
    try:
        rel = path.resolve().relative_to(AI_CORE)
    except ValueError:
        return False
    parts = rel.parts
    if not parts or parts[0] not in OMEGA_SUBDIRS:
        return False
    if "archived" in parts or path.suffix != ".md":
        return False
    return True


def main():
    try:
        data = json.loads(sys.stdin.read())
        file_path = (data.get("tool_input") or {}).get("file_path", "")
        if not file_path:
            sys.exit(0)
        target = Path(file_path)
        if not in_omega(target) or not target.exists():
            sys.exit(0)

        digest = hashlib.sha256(target.read_bytes()).hexdigest()[:16]
        rel = str(target.resolve().relative_to(AI_CORE.parent))

        # 冪等閘：同 path+hash 已在 WAL → skip
        if WAL_PATH.exists():
            for line in WAL_PATH.read_text(encoding="utf-8").splitlines():
                try:
                    rec = json.loads(line)
                    if rec.get("path") == rel and rec.get("sha256") == digest:
                        sys.exit(0)
                except json.JSONDecodeError:
                    continue

        entry = json.dumps({
            "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
            "path": rel,
            "sha256": digest,
            "session_id": data.get("session_id", ""),
        }, ensure_ascii=False)

        # flock append（DrvFS 上 flock 可能不可靠 → fail-silent 降級為裸 append）
        WAL_PATH.parent.mkdir(exist_ok=True)
        with open(WAL_PATH, "a", encoding="utf-8") as f:
            try:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                pass
            f.write(entry + "\n")
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
