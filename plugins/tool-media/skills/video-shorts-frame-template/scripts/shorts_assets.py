"""Pre-rendered static & neon glow asset cache (built once per process)."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from shorts_badge import BadgePlatesMixin
from shorts_common import (
    AMBER, CX, CYAN, CYAN_CORE, CYAN_DEEP, H, ICE_WHITE, MAGENTA, MAGENTA_CORE,
    MAGENTA_DEEP, PANEL_X0, PANEL_X1, ROW_COLOR_CYCLE, TEXT_X0, TEXT_X1, W,
)
from shorts_draw import chamfer_poly, poly_perimeter
from shorts_layout import RenderSpec


class OverlayAssets(BadgePlatesMixin):
    """Pre-rendered static chassis + multi-pass neon text glow/core plates."""

    def __init__(self, spec: RenderSpec) -> None:
        self.spec = spec
        L = spec.layout
        self.L = L
        fonts_dir = Path(spec.fonts_dir)

        self.f_hero = ImageFont.truetype(str(fonts_dir / "Orbitron[wght].ttf"), L.hero_size)
        self.f_hero.set_variation_by_axes([900])

        self.f_kicker = ImageFont.truetype(str(fonts_dir / "ShareTechMono-Regular.ttf"), L.kicker_size)
        self.f_top_spec = ImageFont.truetype(str(fonts_dir / "ChakraPetch-Bold.ttf"), L.top_spec_size)
        self.f_row_en = ImageFont.truetype(str(fonts_dir / "ChakraPetch-Bold.ttf"), L.row_en_size)
        self.f_sub_zh = ImageFont.truetype(spec.cjk_font, L.sub_zh_size, index=spec.cjk_index)
        self.f_row_zh = ImageFont.truetype(spec.cjk_font, L.row_zh_size, index=spec.cjk_index)
        self.f_badge_en = ImageFont.truetype(str(fonts_dir / "ChakraPetch-Bold.ttf"), 34)
        self.f_badge_zh = ImageFont.truetype(spec.cjk_font, 27, index=spec.cjk_index)

        # Chassis polygons & perimeters
        self.top_poly = chamfer_poly(PANEL_X0, L.top_y0, PANEL_X1, L.top_y1, 30, 14, 30, 14)
        self.top_cum, self.top_perim = poly_perimeter(self.top_poly)

        self.bot_poly = chamfer_poly(PANEL_X0, L.bot_y0, PANEL_X1, L.bot_y1, 14, 30, 14, 30)
        self.bot_cum, self.bot_perim = poly_perimeter(self.bot_poly)

        # Dynamic bottom spec rows using v3 color cycle
        n_rows = len(spec.bottom_rows)
        self.rows: List[Dict] = []
        for idx, (en, zh) in enumerate(spec.bottom_rows):
            col, deep, core = ROW_COLOR_CYCLE[idx % len(ROW_COLOR_CYCLE)]
            ry0 = L.row_start + idx * (L.row_h + L.row_gap)
            self.rows.append(
                {
                    "y0": ry0,
                    "y1": ry0 + L.row_h,
                    "en": en,
                    "zh": zh,
                    "color": col,
                    "deep": deep,
                    "core": core,
                    "phase": idx / float(max(1, n_rows)),
                }
            )

        # Measure row text bounds so connecting LED light-guide rails never collide
        tmp_draw = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        for row in self.rows:
            en_w = tmp_draw.textlength(row["en"], font=self.f_row_en)
            zh_w = tmp_draw.textlength(row["zh"], font=self.f_row_zh)
            row["guide_x0"] = int(218 + en_w + 22)
            row["guide_x1"] = int(864 - zh_w - 22)

        # Measure top spec text to optically center micro EQ (preserving exact v3 CX+8 for 001)
        ts_left_w = tmp_draw.textlength(spec.top_spec[0], font=self.f_top_spec)
        ts_right_w = tmp_draw.textlength(spec.top_spec[1], font=self.f_top_spec)
        ts_mid = int(round((216 + ts_left_w + 864 - ts_right_w) / 2.0))
        self.eq_cx = CX + 8 if (L.is_v3_exact and abs(ts_mid - (CX + 8)) <= 4) else ts_mid

        # Badge geometry (if enabled)
        self.badge_bbox: Optional[Tuple[int, int, int, int]] = None
        self.badge_roi: Optional[Tuple[int, int, int, int]] = None
        self.badge_poly_roi: Optional[List[Tuple[float, float]]] = None
        self.badge_cum: List[float] = []
        self.badge_perim: float = 0.0
        self.badge_glow_roi: Optional[Image.Image] = None
        self.badge_core_roi: Optional[Image.Image] = None
        self.badge_mask_roi: Optional[Image.Image] = None
        if spec.badge is not None:
            self._build_badge_plates(spec.badge[0], spec.badge[1])

        # Kicker flanking LED bar ranges (trimmed cleanly if badge occupies top-right)
        kicker_w = tmp_draw.textlength(spec.kicker, font=self.f_kicker)
        if L.is_v3_exact and spec.badge is None:
            self.kicker_l_x0, self.kicker_l_x1 = 198, 412
            self.kicker_r_x0, self.kicker_r_x1 = 882, 668
        else:
            self.kicker_l_x0 = 198
            self.kicker_l_x1 = max(230, int(CX - kicker_w / 2.0 - 20))
            r_outer = 882
            if self.badge_bbox is not None:
                r_outer = min(r_outer, self.badge_bbox[0] - 14)
            self.kicker_r_x1 = min(r_outer - 24, int(CX + kicker_w / 2.0 + 20))
            self.kicker_r_x0 = r_outer

        # Measure actual text vertical bounds for accurate dynamic safezone reporting
        self.min_text_y, self.max_text_y = self._measure_text_vertical_bounds()

        # Build static & reusable pre-blurred plates
        self.base_bg = self._build_base_chassis()
        self.hero1_glow, self.hero1_core, self.hero1_ca_l, self.hero1_ca_r = self._build_neon_text_plates(
            spec.hero[0], self.f_hero, (CX, L.hero1_y), CYAN, CYAN_DEEP, CYAN_CORE, outer_r=28, inner_r=8
        )
        self.hero2_glow, self.hero2_core, self.hero2_ca_l, self.hero2_ca_r = self._build_neon_text_plates(
            spec.hero[1], self.f_hero, (CX, L.hero2_y), MAGENTA, MAGENTA_DEEP, MAGENTA_CORE, outer_r=28, inner_r=8
        )
        self.sub_glow, self.sub_core = self._build_simple_glow_text(
            spec.hero_zh, self.f_sub_zh, (CX, L.sub_zh_y), ICE_WHITE, CYAN, blur_r=9, glow_alpha=125
        )
        self.kicker_layer = self._build_kicker_layer()
        self.top_spec_glow, self.top_spec_core = self._build_top_spec_plates()
        self.row_plates = [self._build_row_plates(r) for r in self.rows]

    def _measure_text_vertical_bounds(self) -> Tuple[int, int]:
        """Measure actual top-most and bottom-most pixel y across all rendered text & badge."""
        L = self.L
        top_candidates: List[int] = []
        bot_candidates: List[int] = []

        if self.spec.kicker:
            kb = self.f_kicker.getbbox(self.spec.kicker, anchor="mm")
            if kb:
                top_candidates.append(int(L.kicker_y + kb[1]))
        hb = self.f_hero.getbbox(self.spec.hero[0], anchor="mm")
        if hb:
            top_candidates.append(int(L.hero1_y + hb[1]))
        if self.badge_bbox is not None:
            top_candidates.append(self.badge_bbox[1])

        if self.rows:
            last = self.rows[-1]
            ym = (last["y0"] + last["y1"]) // 2
            be = self.f_row_en.getbbox(last["en"], anchor="lm")
            bz = self.f_row_zh.getbbox(last["zh"], anchor="rm")
            if be:
                bot_candidates.append(int(ym + be[3]))
            if bz:
                bot_candidates.append(int(ym + bz[3]))
        else:
            ym = (L.top_spec_y0 + L.top_spec_y1) // 2
            bt = self.f_top_spec.getbbox(self.spec.top_spec[0], anchor="lm")
            if bt:
                bot_candidates.append(int(ym + bt[3]))

        return min(top_candidates) if top_candidates else L.kicker_y, max(bot_candidates) if bot_candidates else L.bot_y1

    def _build_base_chassis(self) -> Image.Image:
        L = self.L
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)

        # 1. Soft top & bottom dark atmospheric club vignettes (leaves middle film & calm bands clear)
        # Top gradient: y=0..top_y0 (ramps cleanly to 0 at top_y0)
        for y in range(0, L.top_y0, 2):
            t = 1.0 - (y / float(L.top_y0))
            a = int(145 * (t ** 1.35))
            d.rectangle((0, y, W, y + 1), fill=(4, 5, 14, a))

        # Bottom gradient: y=bot_grad_y0..H (ramps smoothly in from 0 so there is no visible seam)
        grad_span = max(1, H - L.bot_grad_y0)
        for y in range(L.bot_grad_y0, H, 2):
            dy = y - L.bot_grad_y0
            t = dy / float(grad_span)
            a = int(70 * min(1.0, dy / 220.0) + 135 * (t ** 1.15))
            d.rectangle((0, y, W, y + 1), fill=(4, 5, 14, a))

        # 2. Architectural dark obsidian glass chassis (Top & Bottom)
        d.polygon(self.top_poly, fill=(6, 9, 22, 212))
        d.polygon(self.bot_poly, fill=(6, 9, 22, 216))

        # Inner subtle horizontal HUD scanlines strictly inside top & bottom chassis
        scan = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(scan)
        for y in range(L.top_y0 + 4, L.top_y1 - 4, 4):
            sd.line((PANEL_X0 + 8, y, PANEL_X1 - 8, y), fill=(120, 220, 255, 10), width=1)
        for y in range(L.bot_y0 + 4, L.bot_y1 - 4, 4):
            sd.line((PANEL_X0 + 8, y, PANEL_X1 - 8, y), fill=(255, 120, 220, 9), width=1)
        mask = Image.new("L", (W, H), 0)
        md = ImageDraw.Draw(mask)
        md.polygon(self.top_poly, fill=255)
        md.polygon(self.bot_poly, fill=255)
        scan.putalpha(ImageChops.multiply(scan.getchannel("A"), mask))
        im.alpha_composite(scan)

        # 3. Structural 1px architectural perimeter hairlines + recessed inner bezel
        d = ImageDraw.Draw(im)
        d.polygon(self.top_poly, outline=(36, 170, 210, 120), width=2)
        inner_top = chamfer_poly(PANEL_X0 + 8, L.top_y0 + 8, PANEL_X1 - 8, L.top_y1 - 8, 26, 12, 26, 12)
        d.polygon(inner_top, outline=(25, 120, 160, 52), width=1)

        d.polygon(self.bot_poly, outline=(195, 55, 160, 120), width=2)
        inner_bot = chamfer_poly(PANEL_X0 + 8, L.bot_y0 + 8, PANEL_X1 - 8, L.bot_y1 - 8, 12, 26, 12, 26)
        d.polygon(inner_bot, outline=(165, 55, 135, 52), width=1)

        # 4. Crisp metallic-neon corner L-brackets & micro-ticks
        def corner_ticks(x0: int, y0: int, x1: int, y1: int, c1: Tuple[int, int, int], c2: Tuple[int, int, int]) -> None:
            d.line((x1 - 46, y0 - 8, x1 + 8, y0 - 8), fill=(*c1, 160), width=2)
            d.line((x1 + 8, y0 - 8, x1 + 8, y0 + 38), fill=(*c1, 160), width=2)
            d.line((x0 - 8, y1 + 8, x0 + 46, y1 + 8), fill=(*c2, 160), width=2)
            d.line((x0 - 8, y1 - 38, x0 - 8, y1 + 8), fill=(*c2, 160), width=2)
            for k in range(4):
                ty = y0 + 55 + k * 16
                if ty < y1 - 12:
                    d.line((x0 - 16, ty, x0 - 8, ty), fill=(*c1, 95), width=2)
                    d.line((x1 + 8, ty, x1 + 16, ty), fill=(*c2, 95), width=2)

        corner_ticks(PANEL_X0, L.top_y0, PANEL_X1, L.top_y1, CYAN, MAGENTA)
        corner_ticks(PANEL_X0, L.bot_y0, PANEL_X1, L.bot_y1, MAGENTA, CYAN)

        # 5. Recessed dark chamfered channel for Top Spec Strip
        ts_cut = 12 if (L.top_spec_y1 - L.top_spec_y0) >= 48 else 9
        top_strip = chamfer_poly(TEXT_X0, L.top_spec_y0, TEXT_X1, L.top_spec_y1, ts_cut, ts_cut, ts_cut, ts_cut)
        d.polygon(top_strip, fill=(9, 14, 34, 225), outline=(65, 150, 190, 95), width=1)

        # 6. Recessed dark chamfered channels for Bottom Spec Rows + alpha-composited LED light wash
        wash_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        wd = ImageDraw.Draw(wash_layer)
        r_cut_l = 10 if L.row_h >= 46 else 8
        r_cut_r = 8 if L.row_h >= 46 else 6
        for row in self.rows:
            y0, y1 = row["y0"], row["y1"]
            col = row["color"]
            rp = chamfer_poly(TEXT_X0, y0, TEXT_X1, y1, r_cut_l, r_cut_r, r_cut_l, r_cut_r)
            d.polygon(rp, fill=(9, 13, 30, 232), outline=(col[0], col[1], col[2], 95), width=1)
            wash_w = 220
            for wx in range(0, wash_w, 3):
                wt = (1.0 - wx / wash_w) ** 1.9
                wa = int(46 * wt)
                if wa > 1:
                    wd.line((TEXT_X0 + 10 + wx, y0 + 3, TEXT_X0 + 10 + wx, y1 - 3), fill=(col[0], col[1], col[2], wa), width=3)
            d.line((TEXT_X0 + 18, y1 - 2, TEXT_X1 - 14, y1 - 2), fill=(col[0], col[1], col[2], 82), width=2)
            ym = (y0 + y1) // 2
            gx0, gx1 = row["guide_x0"], row["guide_x1"]
            if gx1 > gx0 + 16:
                for gx in range(gx0, gx1, 14):
                    d.rectangle((gx, ym - 1, gx + 4, ym + 1), fill=(col[0], col[1], col[2], 95))
        im.alpha_composite(wash_layer)
        d = ImageDraw.Draw(im)

        # 7. Cinema LED Rail housings attached above & below the film (zero overlap with film!)
        d.rectangle((0, L.rail_top_y0, W, L.rail_top_y1), fill=(5, 8, 20, 215))
        d.line((0, L.rail_top_y0, W, L.rail_top_y0), fill=(35, 185, 220, 110), width=1)
        d.line((0, L.rail_top_y1, W, L.rail_top_y1), fill=(25, 235, 255, 165), width=2)

        d.rectangle((0, L.rail_bot_y0, W, L.rail_bot_y1), fill=(5, 8, 20, 215))
        d.line((0, L.rail_bot_y0, W, L.rail_bot_y0), fill=(255, 45, 185, 165), width=2)
        d.line((0, L.rail_bot_y1, W, L.rail_bot_y1), fill=(200, 45, 160, 110), width=1)

        # 8. Side vertical conduit channels aligned strictly to Top & Bottom boards
        for sx in (58, W - 58):
            d.line((sx, L.top_y0 + 12, sx, L.top_y1 - 12), fill=(35, 165, 210, 65), width=3)
            d.line((sx, L.bot_y0 + 12, sx, L.bot_y1 - 12), fill=(205, 50, 165, 65), width=3)
            for ny in (L.top_y0 + 12, L.top_y1 - 12, L.bot_y0 + 12, L.bot_y1 - 12):
                d.rectangle((sx - 4, ny - 4, sx + 4, ny + 4), fill=(180, 245, 255, 130))

        return im

    def _build_neon_text_plates(
        self,
        text: str,
        font: ImageFont.FreeTypeFont,
        pos: Tuple[int, int],
        color: Tuple[int, int, int],
        deep: Tuple[int, int, int],
        core: Tuple[int, int, int],
        outer_r: int = 22,
        inner_r: int = 7,
    ) -> Tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
        """Return (glow_plate, core_plate, chroma_left, chroma_right)."""
        outer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(outer).text(pos, text, font=font, fill=(*deep, 175), anchor="mm", stroke_width=4, stroke_fill=(*deep, 175))
        outer = outer.filter(ImageFilter.GaussianBlur(outer_r))

        inner = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(inner).text(pos, text, font=font, fill=(*color, 235), anchor="mm", stroke_width=2, stroke_fill=(*color, 235))
        inner = inner.filter(ImageFilter.GaussianBlur(inner_r))

        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        glow.alpha_composite(outer)
        glow.alpha_composite(inner)

        core_img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(core_img)
        cd.text(pos, text, font=font, fill=(6, 8, 18, 220), anchor="mm", stroke_width=4, stroke_fill=(6, 8, 18, 220))
        cd.text(pos, text, font=font, fill=(*color, 255), anchor="mm", stroke_width=2, stroke_fill=(*color, 255))
        cd.text(pos, text, font=font, fill=(*core, 245), anchor="mm")

        ca_l = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ca_l).text(pos, text, font=font, fill=(*CYAN, 110), anchor="mm")
        ca_l = ca_l.filter(ImageFilter.GaussianBlur(2))

        ca_r = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ca_r).text(pos, text, font=font, fill=(*MAGENTA, 110), anchor="mm")
        ca_r = ca_r.filter(ImageFilter.GaussianBlur(2))

        return glow, core_img, ca_l, ca_r

    def _build_simple_glow_text(
        self,
        text: str,
        font: ImageFont.FreeTypeFont,
        pos: Tuple[int, int],
        fill: Tuple[int, int, int],
        glow_col: Tuple[int, int, int],
        blur_r: int = 8,
        glow_alpha: int = 120,
        anchor: str = "mm",
    ) -> Tuple[Image.Image, Image.Image]:
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(glow).text(pos, text, font=font, fill=(*glow_col, glow_alpha), anchor=anchor)
        glow = glow.filter(ImageFilter.GaussianBlur(blur_r))

        core = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(core)
        cd.text(pos, text, font=font, fill=(5, 8, 18, 210), anchor=anchor, stroke_width=2, stroke_fill=(5, 8, 18, 210))
        cd.text(pos, text, font=font, fill=(*fill, 255), anchor=anchor)
        return glow, core

    def _build_kicker_layer(self) -> Image.Image:
        """Subtle top HUD micro-brand (strictly within y >= 240)."""
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        label = self.spec.kicker
        if not label:
            return im
        ky = self.L.kicker_y
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(glow).text((CX, ky), label, font=self.f_kicker, fill=(*CYAN, 190), anchor="mm")
        glow = glow.filter(ImageFilter.GaussianBlur(6))
        im.alpha_composite(glow)
        ImageDraw.Draw(im).text((CX, ky), label, font=self.f_kicker, fill=(215, 250, 255, 245), anchor="mm")
        return im

    def _build_top_spec_plates(self) -> Tuple[Image.Image, Image.Image]:
        """Top spec light-bar text (left | right)."""
        L = self.L
        ym = (L.top_spec_y0 + L.top_spec_y1) // 2
        left_txt, right_txt = self.spec.top_spec

        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.text((216, ym), left_txt, font=self.f_top_spec, fill=(*AMBER, 195), anchor="lm")
        gd.text((864, ym), right_txt, font=self.f_top_spec, fill=(*CYAN, 195), anchor="rm")
        glow = glow.filter(ImageFilter.GaussianBlur(8))

        core = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(core)
        cd.text((216, ym), left_txt, font=self.f_top_spec, fill=(255, 232, 150, 255), anchor="lm")
        cd.text((864, ym), right_txt, font=self.f_top_spec, fill=(175, 250, 255, 255), anchor="rm")
        return glow, core

    def _build_row_plates(self, row: dict) -> Tuple[Image.Image, Image.Image]:
        """Pre-render aligned EN-left (primary) / ZH-right (secondary) glow & core plates."""
        ym = (row["y0"] + row["y1"]) // 2
        col = row["color"]
        core_c = row["core"]

        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.text((218, ym), row["en"], font=self.f_row_en, fill=(*col, 235), anchor="lm", stroke_width=2, stroke_fill=(*col, 235))
        gd.text((864, ym), row["zh"], font=self.f_row_zh, fill=(*col, 125), anchor="rm")
        glow = glow.filter(ImageFilter.GaussianBlur(9))

        core = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(core)
        cd.text((218, ym), row["en"], font=self.f_row_en, fill=(6, 8, 18, 210), anchor="lm", stroke_width=3, stroke_fill=(6, 8, 18, 210))
        cd.text((218, ym), row["en"], font=self.f_row_en, fill=(*col, 255), anchor="lm", stroke_width=1, stroke_fill=(*col, 255))
        cd.text((218, ym), row["en"], font=self.f_row_en, fill=(*core_c, 252), anchor="lm")

        zh_fill = (
            int(210 + (col[0] - 210) * 0.18),
            int(224 + (col[1] - 224) * 0.18),
            int(238 + (col[2] - 238) * 0.18),
            242,
        )
        cd.text((864, ym), row["zh"], font=self.f_row_zh, fill=(6, 8, 18, 190), anchor="rm", stroke_width=2, stroke_fill=(6, 8, 18, 190))
        cd.text((864, ym), row["zh"], font=self.f_row_zh, fill=zh_fill, anchor="rm")
        return glow, core
