#!/usr/bin/env python3
"""video_slate.py（video-slate-ledger 轉呼叫 shim）— 正本在 videos-contract/scripts/video_slate.py。

守則／舊筆記曾把路徑寫成 video-slate-ledger/scripts/video_slate.py；實際唯一寫手在 ../../videos-contract/scripts/。
本 shim 只把 argv 原樣轉給正本（exit code 一併回傳），不含任何帳本邏輯；新文件請直接寫
`${CLAUDE_SKILL_DIR}/../videos-contract/scripts/video_slate.py`。
"""
import runpy
import sys
from pathlib import Path

REAL = Path(__file__).resolve().parents[2] / "videos-contract" / "scripts" / "video_slate.py"


def main():
    if not REAL.is_file():
        print(f"找不到正本 {REAL}（需安裝 videos-contract）", file=sys.stderr)
        return 2
    sys.path.insert(0, str(REAL.parent))
    sys.argv[0] = str(REAL)
    runpy.run_path(str(REAL), run_name="__main__")
    return 0


if __name__ == "__main__":
    sys.exit(main())
