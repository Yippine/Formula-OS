#!/usr/bin/env python3
"""片內 build_comp／build_shots／build_script 的起手式樣板（複製到片內改名使用）。版本目錄由 --v／環境變數 V／VER 決定，不寫死。
用法：V=<…/resources/{work}/v2> python3 build_comp.py　或　python3 build_comp.py --v v2"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))          # 複製到片內時改成 kit 路徑（${CLAUDE_SKILL_DIR}/assets/v6-kit）
from vver import resolve_v  # noqa: E402

R, V, VER = resolve_v(__file__)
SLUG = R.name
OLD, NEW = R / "comp", V / "comp"
print(f"{SLUG} {VER}: {OLD} → {NEW}")
