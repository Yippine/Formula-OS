#!/usr/bin/env python3
"""h41 SlateDriveSync（PostToolUse：Edit|Write|MultiEdit|Bash；DriveAutoSyncLaw；邏輯 SSOT＝video_slate_autosync.py）

定義：比對 video slate 帳本與 reconcile 戳記 → 帳本變了就背景排入 drive_reconcile（補手動編輯、--no-drive 批次漏同步）。
規則：
  R1 觸發（任一）：寫入檔＝帳本（manual-edit）∨ 帳本 mtime ＞ reconcile 戳記（ledger-dirty）∨ 距上次 ≥ 10 分鐘（periodic）→ video_slate_lifecycle_cmds.drive_reconcile 背景排入
  R2 去抖 20 秒、全機 sync 鎖排隊；不阻塞
  R3 只做兩次 stat；帳本不存在 → no-op
  R4 VIDEO_SLATE_NO_DRIVE=1 關閉；出錯放行
架構：PostToolUse；讀帳本與戳記 mtime；import video_slate_autosync（auto_reconcile）、fos_gate；呼叫 video_slate_lifecycle_cmds.drive_reconcile；test=無（測於 video_slate_autosync 側）
流程：δ = NO_DRIVE ∨ 無帳本 → exit 0｜manual-edit ∨ ledger-dirty ∨ periodic → auto_reconcile 背景排入 → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import os
import sys
from pathlib import Path

# KC：.claude/hooks → .claude/skills；外掛：{plugin}/hooks → {plugin}/skills（同包 core-video）
SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "videos-contract" / "scripts"
WRITERS = ("Edit", "Write", "MultiEdit", "NotebookEdit")


def handle(payload, AS=None):
    """→ reason｜None（manual-edit／ledger-dirty／periodic）。"""
    if AS is None:
        sys.path.insert(0, str(SCRIPTS))
        import video_slate_autosync as AS
    ti = payload.get("tool_input") or {}
    hint = ti.get("file_path") if payload.get("tool_name") in WRITERS else None
    return AS.auto_reconcile(min_gap=600, path_hint=hint)


def main():
    if os.environ.get("VIDEO_SLATE_NO_DRIVE") == "1" or not (SCRIPTS / "video_slate_autosync.py").is_file():
        return
    try:
        payload = json.load(sys.stdin)
    except Exception:  # noqa: BLE001
        payload = {}
    handle(payload)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
