"""Animated neon corner badge: plate pre-build and per-frame compositing."""

from __future__ import annotations

import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from shorts_common import AMBER, AMBER_CORE, CYAN, CYAN_CORE
from shorts_draw import chamfer_poly, draw_poly_comet, poly_perimeter, rotated_poly_pts, scale_alpha


class BadgePlatesMixin:
    """Badge plate builder mixed into OverlayAssets."""

    def _build_badge_plates(self, en: str, zh: str) -> None:
        """Build angled, chamfered neon corner badge ('ONE SHOT' / '一次生成') plates."""
        L = self.L
        bw, bh = L.badge_w, L.badge_h
        k = bh / 52.0  # artwork offsets are authored on a 52 px tall badge
        pad = 36
        cw, ch = bw + pad * 2, bh + pad * 2
        ox, oy = pad, pad

        local_poly = chamfer_poly(ox, oy, ox + bw, oy + bh, 11, 5, 11, 5)

        # 1. Outer ambient glow plate (pulsed dynamically with audio beat)
        glow_local = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow_local)
        gd.polygon(local_poly, outline=(*AMBER, 235), width=4)
        gd.line((ox + 12, oy, ox + bw - 8, oy), fill=(*CYAN, 180), width=3)
        gd.text((ox + bw / 2 + 3, oy + 17 * k), en, font=self.f_badge_en, fill=(*AMBER, 230), anchor="mm", stroke_width=2, stroke_fill=(*AMBER, 230))
        gd.text((ox + bw / 2 + 3, oy + 38 * k), zh, font=self.f_badge_zh, fill=(*AMBER, 150), anchor="mm")
        glow_outer = glow_local.filter(ImageFilter.GaussianBlur(12))
        glow_inner = glow_local.filter(ImageFilter.GaussianBlur(4))
        glow_comb = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        glow_comb.alpha_composite(glow_outer)
        glow_comb.alpha_composite(glow_inner)

        # 2. Crisp obsidian glass body + bevel border + LED diode + bilingual text
        core_local = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        cd = ImageDraw.Draw(core_local)
        cd.polygon(local_poly, fill=(8, 12, 28, 240))

        # Subtle warm amber-gold wash from left LED bar (alpha-composited, never overwrites alpha)
        wash = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        wd = ImageDraw.Draw(wash)
        for wx in range(0, bw - 10, 2):
            wt = (1.0 - wx / float(bw - 10)) ** 1.7
            wa = int(58 * wt)
            if wa > 1:
                wd.line((ox + 6 + wx, oy + 3, ox + 6 + wx, oy + bh - 3), fill=(*AMBER, wa), width=2)
        mask_local = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask_local).polygon(local_poly, fill=255)
        wash.putalpha(ImageChops.multiply(wash.getchannel("A"), mask_local))
        core_local.alpha_composite(wash)

        cd = ImageDraw.Draw(core_local)
        # Double architectural border: amber outer + subtle cyan top-right accent tick
        cd.polygon(local_poly, outline=(*AMBER, 245), width=2)
        inner_p = chamfer_poly(ox + 4, oy + 4, ox + bw - 4, oy + bh - 4, 8, 3, 8, 3)
        cd.polygon(inner_p, outline=(*AMBER_CORE, 90), width=1)
        cd.line((ox + bw - 26, oy, ox + bw - 5, oy), fill=(*CYAN_CORE, 240), width=2)
        cd.line((ox + bw, oy + 5, ox + bw, oy + 16 * k), fill=(*CYAN_CORE, 240), width=2)

        # Left glowing LED diode pill
        cd.rectangle((ox + 7 * k, oy + 10 * k, ox + 12 * k, oy + bh - 10 * k), fill=(*AMBER, 250))
        cd.rectangle((ox + 8.5 * k, oy + 12 * k, ox + 10.5 * k, oy + bh - 12 * k), fill=(*AMBER_CORE, 255))

        # Subtle micro divider between EN (top) and ZH (bottom)
        cd.line((ox + 22 * k, oy + 27 * k, ox + bw - 14, oy + 27 * k), fill=(*AMBER, 95), width=1)

        # Bilingual text (EN primary on top, ZH secondary below)
        tx = ox + bw / 2.0 + 4
        cd.text((tx, oy + 16 * k), en, font=self.f_badge_en, fill=(6, 8, 18, 225), anchor="mm", stroke_width=3, stroke_fill=(6, 8, 18, 225))
        cd.text((tx, oy + 16 * k), en, font=self.f_badge_en, fill=(*AMBER, 255), anchor="mm", stroke_width=1, stroke_fill=(*AMBER, 255))
        cd.text((tx, oy + 16 * k), en, font=self.f_badge_en, fill=(*AMBER_CORE, 255), anchor="mm")

        cd.text((tx, oy + 39 * k), zh, font=self.f_badge_zh, fill=(6, 8, 18, 210), anchor="mm", stroke_width=2, stroke_fill=(6, 8, 18, 210))
        cd.text((tx, oy + 39 * k), zh, font=self.f_badge_zh, fill=(255, 236, 188, 250), anchor="mm")

        # Rotate clockwise by L.badge_angle_cw (PIL positive angle = CCW -> pass negative!)
        rot_angle = -L.badge_angle_cw
        glow_rot = glow_comb.rotate(rot_angle, resample=Image.Resampling.BICUBIC, expand=True)
        core_rot = core_local.rotate(rot_angle, resample=Image.Resampling.BICUBIC, expand=True)
        mask_rot = mask_local.rotate(rot_angle, resample=Image.Resampling.BICUBIC, expand=True)

        # Store compact ROI-sized plates so per-frame sweep & comet blur stay ultra-fast
        rx0 = max(0, int(round(L.badge_cx - glow_rot.width / 2.0)))
        ry0 = max(0, int(round(L.badge_cy - glow_rot.height / 2.0)))
        rw, rh = glow_rot.size
        self.badge_roi = (rx0, ry0, rx0 + rw, ry0 + rh)
        self.badge_glow_roi = glow_rot
        self.badge_core_roi = core_rot
        self.badge_mask_roi = mask_rot

        # Exact canvas-space rotated polygon & bounding box for safezone + ROI-space comet
        canvas_unrot = chamfer_poly(
            L.badge_cx - bw / 2.0,
            L.badge_cy - bh / 2.0,
            L.badge_cx + bw / 2.0,
            L.badge_cy + bh / 2.0,
            11,
            5,
            11,
            5,
        )
        poly_canvas = rotated_poly_pts(canvas_unrot, L.badge_cx, L.badge_cy, L.badge_angle_cw)
        self.badge_poly_roi = [(x - rx0, y - ry0) for x, y in poly_canvas]
        self.badge_cum, self.badge_perim = poly_perimeter(self.badge_poly_roi)
        xs = [p[0] for p in poly_canvas]
        ys = [p[1] for p in poly_canvas]
        self.badge_bbox = (
            int(math.floor(min(xs))),
            int(math.floor(min(ys))),
            int(math.ceil(max(xs))),
            int(math.ceil(max(ys))),
        )


def composite_badge(im: Image.Image, A, t: float, beat: float, breath_b: float) -> None:
    """Optional animated neon corner badge (compact ROI compositing)."""
    if (
        A.badge_roi is not None
        and A.badge_glow_roi is not None
        and A.badge_core_roi is not None
        and A.badge_mask_roi is not None
        and A.badge_poly_roi is not None
        and A.badge_bbox is not None
    ):
        rx0, ry0, rx1, ry1 = A.badge_roi
        rw, rh = rx1 - rx0, ry1 - ry0

        badge_pulse = min(1.32, 0.78 + 0.22 * breath_b + 0.42 * beat)
        im.alpha_composite(scale_alpha(A.badge_glow_roi, badge_pulse), (rx0, ry0))
        im.alpha_composite(A.badge_core_roi, (rx0, ry0))

        # Diagonal light-sweep sheen gliding across the badge face every ~2.8s (<= 0.4 Hz)
        sweep_p = (t * 0.36) % 1.0
        if sweep_p < 0.55:
            sf = sweep_p / 0.55
            sx = -20.0 + (rw + 40.0) * sf
            sheen = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sheen)
            band_a = int(min(130, (68 + 55 * beat) * math.sin(math.pi * sf)))
            if band_a > 4:
                sd.polygon(
                    [
                        (sx - 10, 0),
                        (sx + 12, 0),
                        (sx - 10, rh),
                        (sx - 32, rh),
                    ],
                    fill=(*AMBER_CORE, band_a),
                )
                sheen = sheen.filter(ImageFilter.GaussianBlur(3))
                sheen.putalpha(ImageChops.multiply(sheen.getchannel("A"), A.badge_mask_roi))
                im.alpha_composite(sheen, (rx0, ry0))

        # Travelling neon perimeter spark orbiting the badge bevel
        bg_dyn = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
        bc_dyn = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
        b_head = (t * 135.0) % A.badge_perim
        draw_poly_comet(
            ImageDraw.Draw(bg_dyn),
            ImageDraw.Draw(bc_dyn),
            A.badge_poly_roi,
            A.badge_cum,
            A.badge_perim,
            b_head,
            115.0,
            +1,
            AMBER,
            AMBER_CORE,
            0.85 + 0.40 * beat,
            scale_glow=1.0,
            steps=16,
        )
        im.alpha_composite(bg_dyn.filter(ImageFilter.GaussianBlur(5)), (rx0, ry0))
        im.alpha_composite(bc_dyn, (rx0, ry0))
