"""Fixed canvas, safe-zone, and palette constants."""

from __future__ import annotations

from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_FONTS_DIR = SCRIPT_DIR.parent / "assets" / "fonts"
DEFAULT_CJK_BOLD_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
DEFAULT_CJK_TC_INDEX = 3  # Verified: index=3 -> Noto Sans CJK TC

W, H = 1080, 1920
CX = W // 2  # 540
FPS = 30

# Horizontal geometry (centered on CX=540; all text strictly within x=192..888)
PANEL_X0, PANEL_X1 = 148, 932  # outer chamfered HUD chassis (784 px wide)
TEXT_X0, TEXT_X1 = 192, 888    # strict right-rail-safe symmetrical zone (696 px)

# Corner badge: the one element allowed past the panel / text zone (to the right,
# above the right rail); its top still respects SAFE_TEXT_Y0.
BADGE_W, BADGE_H = 246, 83
BADGE_CX, BADGE_CY = 914, 310
BADGE_ANGLE_CW = 12.0

# Safe vertical text budget
SAFE_TEXT_Y0 = 240
SAFE_TEXT_Y1 = 1480
CALM_PAD = 36  # Minimum calm space between nearest board bracket and cinema rail

# Palette (harmonized with v3 cyberpunk night-city aesthetic)
CYAN = (20, 244, 255)
CYAN_DEEP = (0, 150, 255)
CYAN_CORE = (232, 255, 255)

MAGENTA = (255, 36, 176)
MAGENTA_DEEP = (175, 20, 255)
MAGENTA_CORE = (255, 234, 248)

AMBER = (255, 200, 61)
AMBER_DEEP = (255, 120, 20)
AMBER_CORE = (255, 248, 220)

ICE_WHITE = (238, 247, 255)

# v3 5-row color cycle (repeats cleanly for any number of rows)
ROW_COLOR_CYCLE = [
    (AMBER, AMBER_DEEP, AMBER_CORE),
    (CYAN, CYAN_DEEP, CYAN_CORE),
    (MAGENTA, MAGENTA_DEEP, MAGENTA_CORE),
    (CYAN, CYAN_DEEP, CYAN_CORE),
    (MAGENTA, MAGENTA_DEEP, MAGENTA_CORE),
]
