"""Per-frame dynamic LED layers (drawn onto half-res glow `dg` and full-res core `dc`)."""

from __future__ import annotations

import math

from shorts_common import (
    AMBER, AMBER_CORE, CX, CYAN, CYAN_CORE, H, MAGENTA, MAGENTA_CORE, TEXT_X0, TEXT_X1, W,
)
from shorts_draw import draw_line_comet, draw_poly_comet


def draw_frame_strips(dg, dc, A, t: float, beat: float, energy: float) -> None:
    L = A.L
    # --- 1. Perimeter travelling LED light strips around Top & Bottom HUD frames ---
    top_head_1 = (t * 280.0 + 45.0 * math.sin(t * 0.9)) % A.top_perim
    top_head_2 = (top_head_1 + A.top_perim * 0.5) % A.top_perim
    perim_int = 0.78 + 0.42 * beat

    draw_poly_comet(dg, dc, A.top_poly, A.top_cum, A.top_perim, top_head_1, 460.0, +1, CYAN, CYAN_CORE, perim_int)
    draw_poly_comet(dg, dc, A.top_poly, A.top_cum, A.top_perim, top_head_2, 420.0, +1, MAGENTA, MAGENTA_CORE, perim_int)

    bot_head_1 = (-t * 260.0 + 30.0 * math.cos(t * 0.85)) % A.bot_perim
    bot_head_2 = (bot_head_1 + A.bot_perim * 0.5) % A.bot_perim
    draw_poly_comet(dg, dc, A.bot_poly, A.bot_cum, A.bot_perim, bot_head_1, 440.0, -1, MAGENTA, MAGENTA_CORE, perim_int)
    draw_poly_comet(dg, dc, A.bot_poly, A.bot_cum, A.bot_perim, bot_head_2, 400.0, -1, CYAN, CYAN_CORE, perim_int)

    # --- 2. Top kicker flanking LED bars ---
    ky = L.kicker_y
    k_prog = (t * 0.45) % 1.0
    draw_line_comet(dg, dc, A.kicker_l_x0, ky, A.kicker_l_x1, ky, k_prog, 0.55, +1, CYAN, CYAN_CORE, 0.78 + 0.40 * energy, core_w=3.2, glow_w=11.0)
    if A.kicker_r_x0 - A.kicker_r_x1 >= 24:
        draw_line_comet(dg, dc, A.kicker_r_x0, ky, A.kicker_r_x1, ky, k_prog, 0.55, +1, MAGENTA, MAGENTA_CORE, 0.78 + 0.40 * energy, core_w=3.2, glow_w=11.0)


def draw_cinema_rails(dg, dc, L, t: float, beat: float, energy: float, breath_a: float) -> None:
    # --- 3. Upper & Lower Full-Width Travelling Cinema LED Light Bars ---
    rail_p1 = (t * 0.34) % 1.0
    rail_p2 = (rail_p1 + 0.5) % 1.0
    rail_int = 0.85 + 0.45 * beat

    draw_line_comet(dg, dc, 0, L.rail_top_cy, W, L.rail_top_cy, rail_p1, 0.34, +1, CYAN, CYAN_CORE, rail_int, core_w=5.0, glow_w=14.0)
    draw_line_comet(dg, dc, 0, L.rail_top_cy, W, L.rail_top_cy, rail_p2, 0.28, +1, MAGENTA, MAGENTA_CORE, rail_int * 0.9, core_w=4.5, glow_w=13.0)

    rail_q1 = (1.0 - (t * 0.34) % 1.0) % 1.0
    rail_q2 = (rail_q1 + 0.5) % 1.0
    draw_line_comet(dg, dc, 0, L.rail_bot_cy, W, L.rail_bot_cy, rail_q1, 0.34, -1, MAGENTA, MAGENTA_CORE, rail_int, core_w=5.0, glow_w=14.0)
    draw_line_comet(dg, dc, 0, L.rail_bot_cy, W, L.rail_bot_cy, rail_q2, 0.28, -1, CYAN, CYAN_CORE, rail_int * 0.9, core_w=4.5, glow_w=13.0)

    # Symmetric beat-reactive Nightclub LED Segment Bars along both cinema rails
    n_segs = 18
    seg_w = 22
    seg_gap = 7
    lit_reach = 4.0 + 13.5 * (0.28 * breath_a + 0.72 * beat)
    for side in (-1, +1):
        for s in range(n_segs):
            wave = 0.5 + 0.5 * math.sin(s * 0.48 - t * 4.2)
            active = max(0.0, min(1.0, (lit_reach - s) * 0.45))
            lv = (0.20 + 0.80 * active) * (0.65 + 0.35 * wave)
            if lv < 0.14:
                continue
            x_in = CX + side * (10 + s * (seg_w + seg_gap))
            x_out = x_in + side * seg_w
            xa, xb = (x_in, x_out) if x_in < x_out else (x_out, x_in)

            if s < 7:
                c_up, c_dn = CYAN, MAGENTA
            elif s < 13:
                c_up, c_dn = MAGENTA, CYAN
            else:
                c_up, c_dn = AMBER, AMBER

            a_seg = int(min(240, 215 * lv * (0.7 + 0.45 * energy)))
            dc.rectangle((xa, L.rail_top_cy - 3, xb, L.rail_top_cy + 3), fill=(*c_up, a_seg))
            dg.rectangle((xa * 0.5, (L.rail_top_cy - 5) * 0.5, xb * 0.5, (L.rail_top_cy + 5) * 0.5), fill=(*c_up, int(a_seg * 0.75)))
            dc.rectangle((xa, L.rail_bot_cy - 3, xb, L.rail_bot_cy + 3), fill=(*c_dn, a_seg))
            dg.rectangle((xa * 0.5, (L.rail_bot_cy - 5) * 0.5, xb * 0.5, (L.rail_bot_cy + 5) * 0.5), fill=(*c_dn, int(a_seg * 0.75)))


def draw_conduits_and_top_spec(dg, dc, A, t: float, rms: float, bass: float, beat: float, energy: float) -> None:
    L = A.L
    # --- 4. Side Vertical Energy Conduits flanking Top & Bottom boards ---
    vp = (t * 0.42) % 1.0
    for sx, col_t, col_b in ((58, CYAN, MAGENTA), (W - 58, MAGENTA, CYAN)):
        draw_line_comet(dg, dc, sx, L.top_y0 + 12, sx, L.top_y1 - 12, vp, 0.45, +1, col_t, CYAN_CORE, 0.75 + 0.4 * energy, core_w=3.5, glow_w=10.0)
        draw_line_comet(dg, dc, sx, L.bot_y0 + 12, sx, L.bot_y1 - 12, vp, 0.45, +1, col_b, MAGENTA_CORE, 0.75 + 0.4 * energy, core_w=3.5, glow_w=10.0)

    # --- 5. Top Spec Bar LED accents + Center Micro Audio Equalizer ---
    ts_y0, ts_y1 = L.top_spec_y0, L.top_spec_y1
    ts_ym = (ts_y0 + ts_y1) // 2
    ts_pad = 9 if (ts_y1 - ts_y0) >= 48 else 6
    ts_core_pad = ts_pad + 3
    diode_a = int(min(255, 195 + 60 * beat))

    dc.rectangle((TEXT_X0 + 5, ts_y0 + ts_pad, TEXT_X0 + 11, ts_y1 - ts_pad), fill=(*AMBER, diode_a))
    dc.rectangle((TEXT_X0 + 7, ts_y0 + ts_core_pad, TEXT_X0 + 9, ts_y1 - ts_core_pad), fill=(*AMBER_CORE, 240))
    dg.rectangle(((TEXT_X0 + 3) * 0.5, (ts_y0 + ts_pad - 3) * 0.5, (TEXT_X0 + 13) * 0.5, (ts_y1 - ts_pad + 3) * 0.5), fill=(*AMBER, 190))

    dc.rectangle((TEXT_X1 - 11, ts_y0 + ts_pad, TEXT_X1 - 5, ts_y1 - ts_pad), fill=(*CYAN, diode_a))
    dc.rectangle((TEXT_X1 - 9, ts_y0 + ts_core_pad, TEXT_X1 - 7, ts_y1 - ts_core_pad), fill=(*CYAN_CORE, 240))
    dg.rectangle(((TEXT_X1 - 13) * 0.5, (ts_y0 + ts_pad - 3) * 0.5, (TEXT_X1 - 3) * 0.5, (ts_y1 - ts_pad + 3) * 0.5), fill=(*CYAN, 190))

    ts_p = (t * 0.38) % 1.0
    draw_line_comet(dg, dc, TEXT_X0 + 14, ts_y0, TEXT_X1 - 14, ts_y0, ts_p, 0.35, +1, AMBER, AMBER_CORE, 0.75 + 0.4 * energy, core_w=2.5, glow_w=8.0)
    draw_line_comet(dg, dc, TEXT_X0 + 14, ts_y1, TEXT_X1 - 14, ts_y1, (1.0 - ts_p) % 1.0, 0.35, -1, CYAN, CYAN_CORE, 0.75 + 0.4 * energy, core_w=2.5, glow_w=8.0)

    eq_specs = [
        (-18, 0.55, AMBER, 0.0),
        (-9, 0.85, CYAN, 1.1),
        (0, 1.00, MAGENTA, 2.2),
        (9, 0.85, CYAN, 1.1),
        (18, 0.55, AMBER, 0.0),
    ]
    for dx_eq, weight, col_eq, ph in eq_specs:
        amp = (0.28 + 0.72 * (0.45 * rms + 0.55 * bass)) * weight
        mod = 0.72 + 0.28 * math.sin(t * 5.0 + ph)
        hh = max(4, int(L.eq_max_hh * amp * mod))
        ex = A.eq_cx + dx_eq
        dc.rectangle((ex - 2, ts_ym - hh, ex + 2, ts_ym + hh), fill=(*col_eq, 235))
        dg.rectangle(((ex - 3) * 0.5, (ts_ym - hh - 2) * 0.5, (ex + 3) * 0.5, (ts_ym + hh + 2) * 0.5), fill=(*col_eq, 175))


def draw_bottom_rows(dg, dc, A, t: float, beat: float, hi: float) -> None:
    L = A.L
    # --- 6. Bottom Spec Rows: Illuminated LED Diodes, Underline Sparks & Photon Guides ---
    d_pad = 7 if L.row_h >= 46 else 5
    d_core = d_pad + 3
    d_end = 11 if L.row_h >= 46 else 8
    for row in A.rows:
        y0, y1 = row["y0"], row["y1"]
        ym = (y0 + y1) // 2
        col = row["color"]
        core_c = row["core"]
        ph = row["phase"]

        row_pulse = 0.75 + 0.40 * (0.5 * beat + 0.5 * (0.5 + 0.5 * math.sin(2.0 * math.pi * 0.65 * t + ph * 6.28)))

        da = int(min(255, 200 * row_pulse))
        dc.rectangle((TEXT_X0 + 5, y0 + d_pad, TEXT_X0 + 12, y1 - d_pad), fill=(*col, da))
        dc.rectangle((TEXT_X0 + 7, y0 + d_core, TEXT_X0 + 10, y1 - d_core), fill=(*core_c, 245))
        dg.rectangle(((TEXT_X0 + 2) * 0.5, (y0 + d_pad - 2) * 0.5, (TEXT_X0 + 15) * 0.5, (y1 - d_pad + 2) * 0.5), fill=(*col, int(min(230, 195 * row_pulse))))

        dc.rectangle((TEXT_X1 - 8, y0 + d_end, TEXT_X1 - 4, y1 - d_end), fill=(*col, int(da * 0.85)))
        dg.rectangle(((TEXT_X1 - 10) * 0.5, (y0 + d_end - 2) * 0.5, (TEXT_X1 - 2) * 0.5, (y1 - d_end + 2) * 0.5), fill=(*col, int(da * 0.6)))

        rp = (t * 0.36 + ph) % 1.0
        draw_line_comet(
            dg,
            dc,
            TEXT_X0 + 16,
            y1 - 2,
            TEXT_X1 - 12,
            y1 - 2,
            rp,
            0.38,
            +1,
            col,
            core_c,
            0.80 + 0.38 * beat,
            core_w=3.0,
            glow_w=9.0,
        )

        gx0, gx1 = row["guide_x0"], row["guide_x1"]
        if gx1 > gx0 + 24:
            gp = (t * 0.52 + ph) % 1.0
            draw_line_comet(
                dg,
                dc,
                gx0,
                ym,
                gx1,
                ym,
                gp,
                0.42,
                +1,
                col,
                core_c,
                0.78 + 0.35 * hi,
                core_w=2.5,
                glow_w=8.0,
                wrap=False,
            )


def draw_floor_spill(dg, dc, L, t: float, beat: float) -> None:
    # --- 7. Subtle Bottom Nightclub Floor Reflection Spill & Ripples (below bot_y1, ZERO text) ---
    spill_a = int(min(62, 26 + 36 * beat))
    dg.ellipse(((CX - 360) * 0.5, (L.bot_y1 - 6) * 0.5, (CX + 360) * 0.5, (L.bot_y1 + 78) * 0.5), fill=(*MAGENTA, spill_a))
    dg.ellipse(((CX - 230) * 0.5, (L.bot_y1 + 2) * 0.5, (CX + 230) * 0.5, (L.bot_y1 + 62) * 0.5), fill=(*CYAN, int(spill_a * 0.8)))

    for r_idx in range(4):
        ry = L.bot_y1 + 34 + r_idx * 40
        if ry > H - 20:
            break
        rw = 350 - r_idx * 52
        fade = (1.0 - r_idx * 0.21) * (0.32 + 0.48 * beat)
        rc = CYAN if r_idx % 2 == 0 else MAGENTA
        shift = int(28 * math.sin(t * 1.4 + r_idx * 1.3))
        ra = int(min(145, 125 * fade))
        if ra > 6:
            dg.line(((CX - rw + shift) * 0.5, ry * 0.5, (CX + rw + shift) * 0.5, ry * 0.5), fill=(*rc, ra), width=5)
            dc.line((CX - rw + shift, ry, CX + rw + shift, ry), fill=(*rc, int(ra * 0.68)), width=2)
