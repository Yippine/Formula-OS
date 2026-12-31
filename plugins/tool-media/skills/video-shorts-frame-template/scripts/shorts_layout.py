"""Layout & render specification dataclasses and adaptive vertical layout."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

from shorts_common import (
    BADGE_ANGLE_CW, BADGE_CX, BADGE_CY, BADGE_H, BADGE_W, CALM_PAD, SAFE_TEXT_Y1,
)


# ---------------------------------------------------------------------------
# Layout & render specification dataclasses (pickle-safe for multiprocessing)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Layout:
    is_v3_exact: bool
    vy: int
    vh: int
    vy_end: int
    rail_top_y0: int
    rail_top_y1: int
    rail_top_cy: int
    rail_bot_y0: int
    rail_bot_y1: int
    rail_bot_cy: int
    top_y0: int
    top_y1: int
    kicker_y: int
    kicker_size: int
    hero1_y: int
    hero2_y: int
    hero_size: int
    sub_zh_y: int
    sub_zh_size: int
    top_spec_y0: int
    top_spec_y1: int
    top_spec_size: int
    eq_max_hh: int
    bot_y0: int
    bot_y1: int
    bot_grad_y0: int
    row_start: int
    row_h: int
    row_gap: int
    row_en_size: int
    row_zh_size: int
    badge_cx: int
    badge_cy: int
    badge_w: int
    badge_h: int
    badge_angle_cw: float


@dataclass(frozen=True)
class RenderSpec:
    src: str
    out_name: str
    crop: Optional[str]
    kicker: str
    hero: Tuple[str, str]
    hero_zh: str
    top_spec: Tuple[str, str]
    bottom_rows: Tuple[Tuple[str, str], ...]
    badge: Optional[Tuple[str, str]]  # (en, zh) or None
    still_ts: Optional[float]
    contact_ts: Optional[Tuple[float, ...]]
    fonts_dir: str
    cjk_font: str
    cjk_index: int
    layout: Layout


def parse_crop(crop: Optional[str]) -> Optional[Tuple[int, int, int, int]]:
    """Parse ffmpeg crop string 'W:H:X:Y' into 4 ints, or None if omitted."""
    if not crop:
        return None
    parts = [int(p.strip()) for p in crop.split(":")]
    if len(parts) != 4 or parts[0] <= 0 or parts[1] <= 0:
        raise ValueError(f"Invalid crop spec {crop!r}; expected 'W:H:X:Y'")
    return parts[0], parts[1], parts[2], parts[3]


def compute_layout(vh: int, n_rows: int, has_badge: bool) -> Layout:
    """Compute vertical HUD geometry adaptive to middle film height `vh` and row count.

    Guarantees:
      - vh == 453 and n_rows == 5 and not has_badge -> pixel-identical v3 layout.
      - All text stays strictly inside x=192..888 and y=240..1480.
      - Calm padding between nearest board outer bracket and cinema rail is 36 px
        both above and below the middle film.
      - Middle film (1080 x vh) is never cropped or occluded.
    Raises ValueError when the rows cannot fit above SAFE_TEXT_Y1 even at minimum size.
    """
    # --- Exact v3 branch (001 pixel-for-pixel compatibility) ---
    if vh == 453 and n_rows == 5 and not has_badge:
        vy = 632
        vy_end = vy + vh  # 1085
        return Layout(
            is_v3_exact=True,
            vy=vy,
            vh=vh,
            vy_end=vy_end,
            rail_top_y0=vy - 16,      # 616
            rail_top_y1=vy - 2,       # 630
            rail_top_cy=vy - 9,       # 623
            rail_bot_y0=vy_end + 2,   # 1087
            rail_bot_y1=vy_end + 16,  # 1101
            rail_bot_cy=vy_end + 9,   # 1094
            top_y0=200,
            top_y1=572,
            kicker_y=250,
            kicker_size=22,
            hero1_y=318,
            hero2_y=404,
            hero_size=84,
            sub_zh_y=467,
            sub_zh_size=38,
            top_spec_y0=502,
            top_spec_y1=556,
            top_spec_size=28,
            eq_max_hh=19,
            bot_y0=1145,
            bot_y1=1503,
            bot_grad_y0=1509,
            row_start=1156,
            row_h=56,
            row_gap=14,
            row_en_size=32,
            row_zh_size=26,
            badge_cx=806,
            badge_cy=271,
            badge_w=154,
            badge_h=52,
            badge_angle_cw=4.0,
        )

    # --- Adaptive branch (full 16:9 vh=608, or letterboxed with badge / custom rows) ---
    # Compact top board when vh > 500 (e.g. 608 px full 16:9), roomy top board otherwise.
    if vh > 500:
        # Top HUD (y=242..520, height=278 px):
        # - Badge (BADGE_* constants) straddles the top-right corner, outside the title.
        # - Kicker at y=266 (text y=259..273 >= 240, x=459..621).
        # - Hero 70 px Orbitron 900: line1 y=331 (306..356), line2 y=395 (370..420).
        # - Subhead 32 px Noto TC: y=446 (430..462).
        # - Top spec strip 26 px Chakra Petch: y=471..511 (ym=491).
        top_y0 = 242
        top_y1 = 520
        kicker_y = 266
        kicker_size = 20
        hero_size = 70
        hero1_y = 331
        hero2_y = 395
        sub_zh_y = 446
        sub_zh_size = 32
        top_spec_y0 = 471
        top_spec_y1 = 511
        top_spec_size = 26
        eq_max_hh = 14
    else:
        # Letterboxed film (e.g. vh=453) with custom row count or corner badge
        top_y0 = 200 if not has_badge else 224
        top_y1 = 572
        kicker_y = 250 if not has_badge else 264
        kicker_size = 22 if not has_badge else 20
        hero_size = 84 if not has_badge else 76
        hero1_y = 318 if not has_badge else 334
        hero2_y = 404 if not has_badge else 408
        sub_zh_y = 467 if not has_badge else 468
        sub_zh_size = 38 if not has_badge else 36
        top_spec_y0 = 502
        top_spec_y1 = 556
        top_spec_size = 28
        eq_max_hh = 19
        if has_badge:  # lower the hero block so the enlarged badge clears it
            hero1_y, hero2_y, sub_zh_y = 346, 418, 474

    # Enforce exact 36 px calm padding between nearest board bracket and cinema rail:
    # top_y1 + 8 (outer bracket) + 36 (calm) = rail_top_y0
    # rail_top_y0 + 14 (rail) + 2 (micro-gap) = vy  ==>  vy = top_y1 + 60
    vy = top_y1 + 8 + CALM_PAD + 16
    vy_end = vy + vh
    rail_top_y0 = vy - 16
    rail_top_y1 = vy - 2
    rail_top_cy = vy - 9
    rail_bot_y0 = vy_end + 2
    rail_bot_y1 = vy_end + 16
    rail_bot_cy = vy_end + 9

    # Lower calm padding: rail_bot_y1 + 36 (calm) + 8 (outer bracket) = bot_y0
    bot_y0 = rail_bot_y1 + CALM_PAD + 8

    # Compute adaptive bottom row geometry fitting all text strictly <= SAFE_TEXT_Y1 (1480)
    if n_rows <= 0:
        row_start = bot_y0 + 10
        row_h = 40
        row_gap = 6
        row_en_size = 28
        row_zh_size = 24
        bot_y1 = bot_y0 + 40
    else:
        top_pad = 8 if vh > 500 else 11
        row_start = bot_y0 + top_pad
        avail = SAFE_TEXT_Y1 - row_start  # e.g. 1480 - 1256 = 224 px for vh=608

        # Choose row pitch & font sizes without shrinking below EN 28 px / ZH 24 px
        if avail >= n_rows * 56 + (n_rows - 1) * 14:
            row_h, row_gap = 56, 14
            row_en_size, row_zh_size = 32, 26
        elif avail >= n_rows * 48 + (n_rows - 1) * 10:
            row_h, row_gap = 48, 10
            row_en_size, row_zh_size = 30, 25
        elif avail >= n_rows * 42 + (n_rows - 1) * 7:
            row_h, row_gap = 42, 7
            row_en_size, row_zh_size = 29, 24
        elif avail >= n_rows * 40 + (n_rows - 1) * 6:
            row_h, row_gap = 40, 6
            row_en_size, row_zh_size = 28, 24
        else:
            row_gap = 5
            row_h = max(34, (avail - (n_rows - 1) * row_gap) // n_rows)
            if n_rows > 1 and n_rows * row_h + (n_rows - 1) * row_gap > avail:   # 列高已到下限 → 縮列距守住 1480
                row_gap = max(2, (avail - n_rows * row_h) // (n_rows - 1))
            row_en_size, row_zh_size = 28, 24

        last_row_y1 = row_start + n_rows * row_h + (n_rows - 1) * row_gap
        if last_row_y1 > SAFE_TEXT_Y1:
            raise ValueError(f"bottom_rows 共 {n_rows} 列放不下：影片高 {vh} px 時最多 {max(0, (avail + 2) // 36)} 列"
                             f"（末列底 {last_row_y1} 會超過安全區 {SAFE_TEXT_Y1}）；請減少列數或裁矮影片")
        bot_y1 = last_row_y1 + top_pad

    return Layout(
        is_v3_exact=False,
        vy=vy,
        vh=vh,
        vy_end=vy_end,
        rail_top_y0=rail_top_y0,
        rail_top_y1=rail_top_y1,
        rail_top_cy=rail_top_cy,
        rail_bot_y0=rail_bot_y0,
        rail_bot_y1=rail_bot_y1,
        rail_bot_cy=rail_bot_cy,
        top_y0=top_y0,
        top_y1=top_y1,
        kicker_y=kicker_y,
        kicker_size=kicker_size,
        hero1_y=hero1_y,
        hero2_y=hero2_y,
        hero_size=hero_size,
        sub_zh_y=sub_zh_y,
        sub_zh_size=sub_zh_size,
        top_spec_y0=top_spec_y0,
        top_spec_y1=top_spec_y1,
        top_spec_size=top_spec_size,
        eq_max_hh=eq_max_hh,
        bot_y0=bot_y0,
        bot_y1=bot_y1,
        bot_grad_y0=bot_y1 + 6,
        row_start=row_start,
        row_h=row_h,
        row_gap=row_gap,
        row_en_size=row_en_size,
        row_zh_size=row_zh_size,
        badge_cx=BADGE_CX,
        badge_cy=BADGE_CY,
        badge_w=BADGE_W,
        badge_h=BADGE_H,
        badge_angle_cw=BADGE_ANGLE_CW,
    )
