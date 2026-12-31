#!/usr/bin/env python3
"""log_rotate — append-only log 單世代輪替（輔助模組，非 hook，不入 hook-index）

定義：log 路徑 × max_bytes → 超過即 rename 為 {name}.1（覆蓋舊 .1），呼叫端 append 即新開檔。
規則：
  R1 每次 append 前僅一次 stat
  R2 fail-silent：輪替失敗不影響寫入
  R3 消費端自清空的 log（access-log.jsonl／index-wal.jsonl）無需接入
架構：被 attention_digest／rank_nudge／stop_sync／h2_audit_agent_status／h7_attention_inject import；test=test_i68_xpkg_config.py
流程：δ = stat(size) > max_bytes → rename .1 → 呼叫端 append
"""
from pathlib import Path

MAX_BYTES = 256 * 1024  # 單檔上限；含 .1 世代共保留約 512KB 歷史


def rotate(path: Path, max_bytes: int = MAX_BYTES):
    try:
        if not path.exists() or path.stat().st_size <= max_bytes:
            return
        bak = Path(str(path) + ".1")
        if bak.exists():
            bak.unlink()
        path.rename(bak)
    except Exception:
        pass
