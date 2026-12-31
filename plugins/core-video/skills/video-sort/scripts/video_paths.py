#!/usr/bin/env python3
"""相容 shim（261026 i32）：video_paths 已移至 videos-contract/scripts/video_paths.py（SSOT）。

本檔只轉載新位置的全部名稱與 CLI，供尚未改 import 的呼叫端（他窗進行中的腳本、舊文件指令）沿用。
新程式請直接 sys.path 指向 videos-contract/scripts。移除條件：repo 內 grep 不到 `video-sort/scripts/video_paths`
且已發佈一輪 formula-os-release。
"""
import importlib.util
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[2] / "videos-contract" / "scripts" / "video_paths.py"
_spec = importlib.util.spec_from_file_location("_videos_contract_video_paths", _SRC)
_mod = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _mod
_spec.loader.exec_module(_mod)
globals().update({k: v for k, v in vars(_mod).items() if not k.startswith("__")})

if __name__ == "__main__":
    sys.exit(_mod.main(sys.argv[1:]))
