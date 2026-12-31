#!/usr/bin/env python3
"""check-lock.py — attention-lock 預檢（ai-core-loop Step 1）

複用 h7_attention_inject 的 TTL_BY_MODE 判定律：過期與否依「持有者的 mode」取 TTL。
只讀不寫——搶鎖/續期仍由 h7 在 loop 啟動後負責，本腳本純粹回報狀態供 Gate 裁決。

輸出（stdout，單行 JSON）：
  {status, holder, mode, age_sec, ttl_sec}
  status ∈ {free, expired, self, held}
    free   無鎖檔            → 可啟動
    expired 鎖存在但逾 TTL   → 可搶鎖啟動
    self   持有者 = 本 session → 續期啟動（無雙寫）
    held   他 session 仍存活  → Gate 阻擋（顯示持有者）

退出碼：0 = 可啟動(free/expired/self)；3 = held(需 Gate 裁決)；1 = 錯誤。
"""
from __future__ import annotations
import json
import os
import sys
from datetime import datetime
from pathlib import Path

LOCK_PATH = Path(__file__).resolve().parents[4] / ".claude" / "state" / "attention-lock.json"
TTL_BY_MODE = {"interactive": 2 * 60 * 60, "transient": 10 * 60}


def main() -> int:
    # 當前 session id：優先 --session-id，其次環境變數，皆無則 ""（無法自證 → 不會誤判 self）
    sid = ""
    if "--session-id" in sys.argv:
        sid = next(iter(sys.argv[sys.argv.index("--session-id") + 1:]), "")
    sid = sid or os.environ.get("CLAUDE_CODE_SESSION_ID", "") or os.environ.get("CLAUDE_SESSION_ID", "")  # 261019：CC 實際注入 CLAUDE_CODE_SESSION_ID，舊名永不命中致背景夢境自鎖

    now = datetime.now().astimezone()
    if not LOCK_PATH.exists():
        print(json.dumps({"status": "free", "holder": None, "mode": None,
                          "age_sec": None, "ttl_sec": None}))
        return 0
    try:
        lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        if not isinstance(lock, dict):
            raise ValueError("鎖檔內容不是物件")
    except (OSError, ValueError) as e:
        print(json.dumps({"status": "error", "detail": str(e)}), file=sys.stderr)
        return 1

    owner = lock.get("session_id", "")
    mode = lock.get("mode", "interactive")
    ttl = TTL_BY_MODE.get(mode, TTL_BY_MODE["interactive"])
    try:
        age = (now - datetime.fromisoformat(lock.get("last_seen", "")).astimezone()).total_seconds()  # 沒帶時區＝本機時間
    except (TypeError, ValueError):
        age = None
    expired = age is None or age > ttl

    if expired:
        status = "expired"
    elif sid and owner == sid:
        status = "self"
    else:
        status = "held"

    print(json.dumps({"status": status, "holder": owner, "mode": mode,
                      "age_sec": round(age) if age is not None else None, "ttl_sec": ttl}))
    return 3 if status == "held" else 0


if __name__ == "__main__":
    sys.exit(main())
