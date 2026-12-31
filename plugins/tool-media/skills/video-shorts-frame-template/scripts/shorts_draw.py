"""Geometry & drawing helpers."""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple

from PIL import Image, ImageChops, ImageDraw


def chamfer_poly(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    c_tl: float = 24,
    c_tr: float = 24,
    c_br: float = 24,
    c_bl: float = 24,
) -> List[Tuple[float, float]]:
    """Return clockwise polygon points for a 45-degree chamfered rectangle."""
    return [
        (x0 + c_tl, y0),
        (x1 - c_tr, y0),
        (x1, y0 + c_tr),
        (x1, y1 - c_br),
        (x1 - c_br, y1),
        (x0 + c_bl, y1),
        (x0, y1 - c_bl),
        (x0, y0 + c_tl),
    ]


def poly_perimeter(pts: Sequence[Tuple[float, float]]) -> Tuple[List[float], float]:
    """Return cumulative edge lengths and total perimeter of a closed polygon."""
    cum = [0.0]
    total = 0.0
    n = len(pts)
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % n]
        total += math.hypot(bx - ax, by - ay)
        cum.append(total)
    return cum, total


def sample_poly_point(
    pts: Sequence[Tuple[float, float]],
    cum: Sequence[float],
    total: float,
    dist: float,
) -> Tuple[float, float]:
    """Sample a point at arc-length `dist` along a closed polygon."""
    d = dist % total
    n = len(pts)
    for i in range(n):
        if d <= cum[i + 1] or i == n - 1:
            seg = cum[i + 1] - cum[i]
            t = 0.0 if seg <= 1e-6 else (d - cum[i]) / seg
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            return (ax + (bx - ax) * t, ay + (by - ay) * t)
    return pts[0]


def draw_poly_comet(
    draw_glow: ImageDraw.ImageDraw,
    draw_core: ImageDraw.ImageDraw,
    pts: Sequence[Tuple[float, float]],
    cum: Sequence[float],
    total: float,
    head_dist: float,
    tail_len: float,
    direction: int,
    color: Tuple[int, int, int],
    core_color: Tuple[int, int, int],
    intensity: float,
    scale_glow: float = 0.5,
    steps: int = 26,
) -> None:
    """Draw a glowing travelling LED comet along a chamfered polygon perimeter."""
    step_d = tail_len / steps
    for i in range(steps):
        frac = 1.0 - (i / steps)  # 1 at head -> 0 at tail
        ease = frac * frac
        d0 = head_dist - direction * (i * step_d)
        d1 = head_dist - direction * ((i + 1) * step_d)
        p0 = sample_poly_point(pts, cum, total, d0)
        p1 = sample_poly_point(pts, cum, total, d1)

        a_glow = int(min(255, 220 * ease * intensity))
        if a_glow > 4:
            draw_glow.line(
                (
                    p0[0] * scale_glow,
                    p0[1] * scale_glow,
                    p1[0] * scale_glow,
                    p1[1] * scale_glow,
                ),
                fill=(color[0], color[1], color[2], a_glow),
                width=max(2, int(round((2 + 4 * ease) * scale_glow * 1.4))),
            )

        a_core = int(min(255, 255 * (frac ** 1.6) * intensity))
        if a_core > 8:
            mix = frac ** 2.4
            cr = int(color[0] + (core_color[0] - color[0]) * mix)
            cg = int(color[1] + (core_color[1] - color[1]) * mix)
            cb = int(color[2] + (core_color[2] - color[2]) * mix)
            draw_core.line(
                (p0[0], p0[1], p1[0], p1[1]),
                fill=(cr, cg, cb, a_core),
                width=max(2, int(round(2 + 3.2 * frac))),
            )


def draw_line_comet(
    draw_glow: ImageDraw.ImageDraw,
    draw_core: ImageDraw.ImageDraw,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    pos_frac: float,
    tail_frac: float,
    direction: int,
    color: Tuple[int, int, int],
    core_color: Tuple[int, int, int],
    intensity: float,
    core_w: float = 4.0,
    glow_w: float = 10.0,
    scale_glow: float = 0.5,
    steps: int = 18,
    wrap: bool = True,
) -> None:
    """Draw a travelling LED pulse along a straight rail segment."""
    dx, dy = x1 - x0, y1 - y0
    for i in range(steps):
        frac = 1.0 - (i / steps)
        ease = frac * frac
        t0 = pos_frac - direction * (i / steps) * tail_frac
        t1 = pos_frac - direction * ((i + 1) / steps) * tail_frac
        if wrap:
            t0 %= 1.0
            t1 %= 1.0
            if abs(t1 - t0) > 0.5:
                continue
        else:
            if (t0 < 0 and t1 < 0) or (t0 > 1 and t1 > 1):
                continue
            t0 = max(0.0, min(1.0, t0))
            t1 = max(0.0, min(1.0, t1))

        px0, py0 = x0 + dx * t0, y0 + dy * t0
        px1, py1 = x0 + dx * t1, y0 + dy * t1

        ag = int(min(255, 220 * ease * intensity))
        if ag > 4:
            draw_glow.line(
                (px0 * scale_glow, py0 * scale_glow, px1 * scale_glow, py1 * scale_glow),
                fill=(color[0], color[1], color[2], ag),
                width=max(2, int(round(glow_w * scale_glow * (0.45 + 0.65 * ease)))),
            )
        ac = int(min(255, 255 * (frac ** 1.5) * intensity))
        if ac > 8:
            mix = frac ** 2.2
            cr = int(color[0] + (core_color[0] - color[0]) * mix)
            cg = int(color[1] + (core_color[1] - color[1]) * mix)
            cb = int(color[2] + (core_color[2] - color[2]) * mix)
            draw_core.line(
                (px0, py0, px1, py1),
                fill=(cr, cg, cb, ac),
                width=max(1, int(round(core_w * (0.35 + 0.65 * frac)))),
            )


def scale_alpha(img: Image.Image, factor: float) -> Image.Image:
    """Return a copy of an RGBA image with alpha channel multiplied by `factor`."""
    if factor <= 0.001:
        return Image.new("RGBA", img.size, (0, 0, 0, 0))
    if abs(factor - 1.0) < 0.002:
        return img
    r, g, b, a = img.split()
    lut = [min(255, max(0, int(round(v * factor)))) for v in range(256)]
    return Image.merge("RGBA", (r, g, b, a.point(lut)))


def composite_offset(dst: Image.Image, src: Image.Image, dx: int, dy: int) -> None:
    """Alpha-composite `src` onto `dst` shifted by (dx, dy)."""
    if dx == 0 and dy == 0:
        dst.alpha_composite(src)
    else:
        shifted = ImageChops.offset(src, dx, dy)
        dst.alpha_composite(shifted)


def rotated_poly_pts(
    pts: Sequence[Tuple[float, float]],
    cx: float,
    cy: float,
    angle_cw_deg: float,
) -> List[Tuple[float, float]]:
    """Rotate 2D polygon points clockwise by `angle_cw_deg` around (cx, cy)."""
    rad = math.radians(angle_cw_deg)
    c, s = math.cos(rad), math.sin(rad)
    out: List[Tuple[float, float]] = []
    for px, py in pts:
        dx, dy = px - cx, py - cy
        out.append((cx + dx * c - dy * s, cy + dx * s + dy * c))
    return out
