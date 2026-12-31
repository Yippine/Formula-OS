#!/usr/bin/env python3
"""h8 SeamState（Stop／SessionEnd；G^v4_3 訊號源＋S2-1' 借過即釋）

定義：記錄 seam 狀態（last_stop_at）並釋放／續期注意力鎖；純記錄、無阻斷權。
規則：
  R1 Stop → 寫 last_stop_at（h7 據此推斷 S_idle／S_task-complete）
  R2 Stop → transient 持有者釋鎖（one-shot 的 Stop 即 session 終點）
  R3 Stop → interactive 持有者心跳續期（S2-3' L1：wakeup 輪無 UserPromptSubmit，改以 Stop 為續期錨）
  R4 SessionEnd → 持有者釋鎖（TTL 僅 crash 保險）
  R5 釋鎖＝單寫權歸還端；owner≠self 絕不動鎖
  R6 fail-silent：異常 exit 0；永不 exit 2
架構：Stop（h3／h5 之後）＋SessionEnd；寫 STATE_DIR/seam.json、讀寫 STATE_DIR/attention-lock.json；import aicore_paths、rank_nudge、fos_gate；test=test_h8_seam_state.py
流程：δ = 讀 stdin → Stop：寫 last_stop_at ⊕（transient → 釋鎖｜interactive → 續期）｜SessionEnd：釋鎖（皆限 owner＝self）→ exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import sys
from datetime import datetime
from pathlib import Path

import state_paths

import aicore_paths

STATE_DIR = state_paths.hook_state(Path(__file__).resolve().parents[1])
SEAM_PATH = STATE_DIR / "seam.json"
LOCK_PATH = STATE_DIR / "attention-lock.json"


def release_lock(session_id: str, transient_only: bool):
    """持有者主動釋鎖；transient_only=True 時僅 mode=transient 釋（Stop 路徑）。"""
    try:
        lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    except Exception:
        return
    if not session_id or lock.get("session_id") != session_id:
        return
    if transient_only and lock.get("mode", "interactive") != "transient":
        return
    try:
        LOCK_PATH.unlink()
    except Exception:
        pass


def renew_lock(session_id: str, now: datetime):
    """互動持有者心跳續期（S2-3' L1）；owner≠self 絕不動鎖；閒置 session 無 turn 自然不續期。"""
    try:
        lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    except Exception:
        return
    if not session_id or lock.get("session_id") != session_id:
        return
    if lock.get("mode", "interactive") != "interactive":
        return
    lock["last_seen"] = now.isoformat(timespec="seconds")
    try:
        LOCK_PATH.write_text(json.dumps(lock, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def main():
    try:
        data = json.loads(sys.stdin.read())
        session_id = data.get("session_id", "")
        event = data.get("hook_event_name", "Stop")
        if event == "SessionEnd":
            # P1-#6（i10 260705）：session 終點 = 機會窗關閉 → 全結算（accept + dismiss）
            try:
                import rank_nudge
                rank_nudge.settle("session_end")
            except Exception:
                pass
            release_lock(session_id, transient_only=False)
            sys.exit(0)
        # Stop：seam 記錄 + transient 借過即釋
        now = datetime.now().astimezone()
        try:
            aicore_paths.merge_state_json(SEAM_PATH, lambda seam: seam.update(
                last_stop_at=now.isoformat(timespec="seconds"), last_session_id=session_id,
                stops_total=seam.get("stops_total", 0) + 1))
        except Exception:
            pass  # seam 寫不進去仍要往下釋鎖
        release_lock(session_id, transient_only=True)
        renew_lock(session_id, now)
        # P1-#6（i10 260705）：Stop 只結 accept 留 pending（使用者可能下一 turn 才動手，dismiss 等窗關）
        try:
            import rank_nudge
            rank_nudge.settle("stop")
        except Exception:
            pass
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
