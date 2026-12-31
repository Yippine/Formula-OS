"""Per-frame animated compositor (invoked in parallel worker pool)."""

from __future__ import annotations

import math
from typing import Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFilter

from shorts_assets import OverlayAssets
from shorts_badge import composite_badge
from shorts_common import FPS, H, W
from shorts_draw import composite_offset, scale_alpha
from shorts_layout import RenderSpec
from shorts_lights import (
    draw_bottom_rows, draw_cinema_rails, draw_conduits_and_top_spec, draw_floor_spill, draw_frame_strips,
)


_ASSETS: Optional[OverlayAssets] = None


def _init_worker(spec: RenderSpec) -> None:
    global _ASSETS
    _ASSETS = OverlayAssets(spec)


def local_flicker_dip(t: float, events: Sequence[Tuple[float, float]], period: float = 15.0) -> float:
    """Gentle localized neon voltage dip (never < 0.74, spaced > 3s apart, <= 2 Hz)."""
    tm = t % period
    mult = 1.0
    for tc, half_w in events:
        d = abs(tm - tc)
        if d < half_w:
            w = 0.5 * (1.0 + math.cos(math.pi * d / half_w))
            mult *= 1.0 - 0.26 * w
    return mult


def composite_text_plates(
    im: Image.Image, A: OverlayAssets, t: float, beat: float, energy: float, breath_a: float, breath_b: float
) -> None:
    # --- 8. Composite Hero Neon Text + Subhead + Top Spec + Bottom Rows ---
    im.alpha_composite(A.kicker_layer)

    flick_1 = local_flicker_dip(t, [(2.35, 0.14), (11.75, 0.13)])
    flick_2 = local_flicker_dip(t, [(6.90, 0.15)])

    h1_glow_amt = (0.72 + 0.24 * breath_a + 0.36 * beat) * flick_1
    im.alpha_composite(scale_alpha(A.hero1_glow, min(1.30, h1_glow_amt)))
    if beat > 0.62:
        ca_shift = int(round(2 + 2.5 * (beat - 0.62) / 0.38))
        ca_alpha = min(0.75, (beat - 0.62) * 1.8)
        composite_offset(im, scale_alpha(A.hero1_ca_l, ca_alpha), -ca_shift, 0)
        composite_offset(im, scale_alpha(A.hero1_ca_r, ca_alpha), +ca_shift, 0)
    im.alpha_composite(scale_alpha(A.hero1_core, 0.86 + 0.14 * flick_1))

    h2_glow_amt = (0.74 + 0.22 * breath_b + 0.38 * beat) * flick_2
    im.alpha_composite(scale_alpha(A.hero2_glow, min(1.30, h2_glow_amt)))
    if beat > 0.65:
        ca_shift = int(round(2 + 2.5 * (beat - 0.65) / 0.35))
        ca_alpha = min(0.75, (beat - 0.65) * 1.8)
        composite_offset(im, scale_alpha(A.hero2_ca_l, ca_alpha), +ca_shift, 0)
        composite_offset(im, scale_alpha(A.hero2_ca_r, ca_alpha), -ca_shift, 0)
    im.alpha_composite(scale_alpha(A.hero2_core, 0.86 + 0.14 * flick_2))

    im.alpha_composite(scale_alpha(A.sub_glow, 0.75 + 0.35 * energy))
    im.alpha_composite(A.sub_core)

    im.alpha_composite(scale_alpha(A.top_spec_glow, 0.72 + 0.42 * energy))
    im.alpha_composite(A.top_spec_core)

    for idx, (rglow, rcore) in enumerate(A.row_plates):
        ph = A.rows[idx]["phase"]
        rg_mult = 0.68 + 0.22 * (0.5 + 0.5 * math.sin(2.0 * math.pi * 0.65 * t + ph * 6.28)) + 0.35 * beat
        im.alpha_composite(scale_alpha(rglow, min(1.25, rg_mult)))
        im.alpha_composite(rcore)


def render_overlay_frame(frame_idx: int, rms: float, bass: float, hi: float) -> Image.Image:
    """Render one 1080x1920 RGBA animated cyberpunk HUD overlay frame."""
    assert _ASSETS is not None
    A = _ASSETS
    L = A.L
    t = frame_idx / FPS

    # Smooth low-frequency breathing oscillators (0.55 - 0.72 Hz, strictly << 3 Hz)
    breath_a = 0.5 + 0.5 * math.sin(2.0 * math.pi * 0.55 * t)
    breath_b = 0.5 + 0.5 * math.sin(2.0 * math.pi * 0.72 * t + 1.4)

    energy = 0.35 + 0.65 * rms
    beat = bass

    im = A.base_bg.copy()

    # Dynamic glow canvas at half-resolution (540x960) for fast, creamy multi-pass bloom
    gw, gh = W // 2, H // 2
    dyn_glow = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
    dg = ImageDraw.Draw(dyn_glow)

    dyn_core = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dc = ImageDraw.Draw(dyn_core)

    draw_frame_strips(dg, dc, A, t, beat, energy)
    draw_cinema_rails(dg, dc, L, t, beat, energy, breath_a)
    draw_conduits_and_top_spec(dg, dc, A, t, rms, bass, beat, energy)
    draw_bottom_rows(dg, dc, A, t, beat, hi)
    draw_floor_spill(dg, dc, L, t, beat)

    # Dual-pass dynamic LED bloom under crisp LED cores
    dyn_glow_wide = dyn_glow.filter(ImageFilter.GaussianBlur(11)).resize((W, H), Image.Resampling.BILINEAR)
    dyn_glow_tight = dyn_glow.filter(ImageFilter.GaussianBlur(3)).resize((W, H), Image.Resampling.BILINEAR)
    im.alpha_composite(dyn_glow_wide)
    im.alpha_composite(dyn_glow_tight)
    im.alpha_composite(dyn_core)

    composite_text_plates(im, A, t, beat, energy, breath_a, breath_b)
    composite_badge(im, A, t, beat, breath_b)

    # --- 9. HARD GUARANTEE: Middle film viewport (y=vy..vy_end) gets ZERO overlay pixels ---
    clear_strip = Image.new("RGBA", (W, L.vh), (0, 0, 0, 0))
    im.paste(clear_strip, (0, L.vy))

    return im


def _worker_render_bytes(args: Tuple[int, float, float, float]) -> bytes:
    idx, rms, bass, hi = args
    return render_overlay_frame(idx, rms, bass, hi).tobytes()
