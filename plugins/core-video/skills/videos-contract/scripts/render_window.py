#!/usr/bin/env python3
"""相容別名：render_window.py → video_render.py（改名 261128；佇列 runner 舊呼叫照常可用）。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from video_render import main  # noqa: E402

if __name__ == "__main__":
    main()
