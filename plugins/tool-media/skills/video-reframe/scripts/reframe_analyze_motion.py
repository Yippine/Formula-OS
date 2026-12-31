#!/usr/bin/env python3
"""reframe_analyze: path smoothing, stabilization, edge/native measurements (SizeLaw split I45, moved verbatim from reframe_analyze.py)."""
import numpy as np
import cv2
from scipy.signal import savgol_filter, medfilt
from scipy.optimize import lsq_linear
from reframe_analyze_base import FLOW_RES, SAMPLE_EVERY, grab, iter_frames, odd_le, r
from reframe_analyze_seg import finalize, seg_targets


def path_stats(C, cx, top, ch):
    """per-frame step of the crop centre in OUTPUT pixels: (std of step vector, max |step|)."""
    if len(cx) < 3:
        return 0.0, 0.0
    k = C.OH / ch
    cy = top + ch / 2
    dx = np.diff(cx) * k[1:]
    dy = np.diff(cy) * k[1:]
    return float(np.sqrt(np.var(dx) + np.var(dy))), float(np.max(np.hypot(dx, dy)))


def rate_limit(x, v):
    y = x.copy()
    n = len(y)
    for _ in range(4):
        for t in range(1, n):
            y[t] = min(max(y[t], y[t - 1] - v[t]), y[t - 1] + v[t])
        for t in range(n - 2, -1, -1):
            y[t] = min(max(y[t], y[t + 1] - v[t + 1]), y[t + 1] + v[t + 1])
    return y


def tube_smooth(x_t, lo, hi, lam):
    """smoothest path (min ||x-x_t||^2 + lam*||D2 x||^2) that stays inside the per-frame tube [lo,hi]."""
    n = len(x_t)
    D2 = np.zeros((n - 2, n))
    for i in range(n - 2):
        D2[i, i], D2[i, i + 1], D2[i, i + 2] = 1, -2, 1
    A = np.vstack([np.eye(n), np.sqrt(lam) * D2])
    b = np.concatenate([x_t, np.zeros(n - 2)])
    return lsq_linear(A, b, bounds=(lo, np.maximum(hi, lo + 1e-6)), method="bvls").x


def med_box(b, k):
    if k <= 1:
        return b.copy()
    out = b.copy()
    h = k // 2
    for c in range(4):
        out[:, c] = medfilt(np.pad(b[:, c], (h, h), mode="edge"), k)[h:-h]
    return out


def env_box(b, k):
    """union of the person boxes over +-k frames (covers every raw box in the window)."""
    if k <= 0:
        return b.copy()
    n = len(b)
    out = b.copy()
    for t in range(n):
        lo, hi = max(0, t - k), min(n, t + k + 1)
        out[t, 0], out[t, 1] = b[lo:hi, 0].min(), b[lo:hi, 1].min()
        out[t, 2], out[t, 3] = b[lo:hi, 2].max(), b[lo:hi, 3].max()
    return out


def stabilize(C, box, f0, f1, v_out):
    """~2 s Savitzky-Golay target, then the smoothest path inside a 'keep the person in the crop' tube, then a
    per-frame speed cap (out px). Containment always wins over the cap ("relax just enough").
    The tube is built from a 15-frame median box (rejects 2-4 frame detector flip-flops) and requires the central
    70% of the crop width / 90% of the crop height to contain the person, so a person wider than the crop (arms
    out, zoom already at full height) does not force the crop to chase the raw box."""
    b, c_x, c_top, c_h = seg_targets(C, box, f0, f1)
    n = f1 - f0
    if n < 9:
        return None
    wl = odd_le(int(round(2.0 * C.fps)) | 1, n)
    if wl < 5:
        return None
    bm = env_box(med_box(b, C.a.stab_med), C.a.stab_env)
    c_x = savgol_filter(c_x, wl, 2)
    c_top = savgol_filter(c_top, wl, 2)
    c_h = savgol_filter(c_h, wl, 2)
    hh = bm[:, 3] - bm[:, 1]
    ww = bm[:, 2] - bm[:, 0]
    c_h = np.clip(np.minimum(np.maximum(c_h, np.maximum(hh, ww * 16 / 9) * 1.04), C.DH), 64, C.DH)
    c_w = c_h * 9 / 16
    cb = (bm[:, 0] + bm[:, 2]) / 2
    hw = np.where(ww <= c_w, ww / 2, C.a.stab_fx * c_w / 2)   # fits -> full containment; wider than crop -> central part only
    lo_x = np.maximum(cb + hw - c_w / 2, c_w / 2)
    hi_x = np.minimum(cb - hw + c_w / 2, C.DW - c_w / 2)
    cyb = (bm[:, 1] + bm[:, 3]) / 2
    hv = np.where(hh <= c_h, hh / 2, C.a.stab_fy * c_h / 2)
    lo_t = np.maximum(cyb + hv - c_h, 0)
    hi_t = np.minimum(cyb - hv, C.DH - c_h)
    for lo, hi in ((lo_x, hi_x), (lo_t, hi_t)):
        bad = lo > hi
        mid = (lo + hi) / 2
        lo[bad] = mid[bad]
        hi[bad] = mid[bad]
    x = tube_smooth(np.clip(c_x, lo_x, hi_x), lo_x, hi_x, C.a.stab_lam)
    t = tube_smooth(np.clip(c_top, lo_t, hi_t), lo_t, hi_t, C.a.stab_lam)
    v = v_out * c_h / C.OH
    x = np.clip(rate_limit(x, v), lo_x, hi_x)
    t = np.clip(rate_limit(t, v), lo_t, hi_t)
    return b, finalize(C, x, t, c_h), wl


def containment(C, b, plan):
    """fraction of frames whose person box is fully inside the crop (x, y) among frames where it can fit at all,
    plus the fraction whose box centre is inside."""
    cx, top, ch = plan
    cw = ch * 9 / 16
    inx = (b[:, 0] >= cx - cw / 2 - 0.5) & (b[:, 2] <= cx + cw / 2 + 0.5)
    iny = (b[:, 1] >= top - 0.5) & (b[:, 3] <= top + ch + 0.5)
    fit = (b[:, 2] - b[:, 0] <= cw)
    ctr = (((b[:, 0] + b[:, 2]) / 2) > cx - cw / 2) & (((b[:, 0] + b[:, 2]) / 2) < cx + cw / 2)
    return {"x_fit_frames": r(fit.mean(), 3), "x_inside_of_fit": r(inx[fit].mean() if fit.any() else None, 3),
            "y_inside": r(iny.mean(), 3), "centre_inside": r(ctr.mean(), 3)}


# ============================================================ per-segment measurements
def edge_metrics(C, box, f0, f1):
    """side_ratio / lost_ratio / transitioned (as shotqc.edge_metrics) + bottom_cut_ratio (new rule)."""
    n = f1 - f0
    side = np.zeros(n, bool)
    lost = 0
    last_side = False
    bottom_touch = 0          # legacy bottom_only_ratio numerator
    bottom_cut = 0            # waist-up crop: bottom touch AND box aspect h/w < aspect_lim
    ars = []
    for k, f in enumerate(range(f0, f1)):
        b = box[f]
        if np.isnan(b[0]):
            lost += 1
            side[k] = last_side
            continue
        x1, y1, x2, y2 = b
        l, rr, bo = x1 <= C.edge_px, x2 >= C.DW - C.edge_px, y2 >= C.DH - C.edge_px
        s = bool(l or rr)
        side[k] = s
        last_side = s
        ar = (y2 - y1) / max(x2 - x1, 1e-6)
        ars.append(ar)
        if bo and not s:
            bottom_touch += 1
            if ar < C.a.aspect_lim:
                bottom_cut += 1
    third = max(n // 3, 1)
    trans = bool(side[:third].mean() < 0.1 and side[-third:].mean() > 0.4)
    return {"side_ratio": side.mean(), "lost_ratio": lost / n, "transitioned": trans,
            "bottom_touch_ratio": bottom_touch / n, "bottom_cut_ratio": bottom_cut / n,
            "aspect_med": float(np.median(ars)) if ars else None}


def tenengrad(g):
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    return float((gx * gx + gy * gy).mean())


def aniso(g):
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    sxx, syy, sxy = float((gx * gx).mean()), float((gy * gy).mean()), float((gx * gy).mean())
    return float(np.hypot(sxx - syy, 2 * sxy) / (sxx + syy + 1e-6))


def measure_native(C, box, f0, f1, cut_set, want_flow, want_sharp):
    """one native-4K decode pass over a segment: cam_flow (cut-adjacent frames excluded) + native sharpness."""
    fl, ten, an = [], [], []
    last = None
    for k, fr in enumerate(iter_frames(C.src, f0, f1 - f0, C.fps, C.SW, C.SH, scale=False)):
        f = f0 + k
        if want_flow:
            small = cv2.cvtColor(cv2.resize(fr, (FLOW_RES, FLOW_RES * C.SH // C.SW)), cv2.COLOR_BGR2GRAY).astype(np.float32)
            if last is not None and f not in cut_set:
                (dx, dy), _ = cv2.phaseCorrelate(last, small)
                fl.append(float(np.hypot(dx, dy) * (C.SW / FLOW_RES)))
            last = small
        if want_sharp and k % SAMPLE_EVERY == 0 and not np.isnan(box[f, 0]):
            x1, y1, x2, y2 = (box[f] * C.sc).astype(int)
            x1, y1, x2, y2 = max(x1, 0), max(y1, 0), min(x2, C.SW), min(y2, C.SH)
            if x2 - x1 >= 8 and y2 - y1 >= 8:
                g = cv2.cvtColor(fr[y1:y2, x1:x2], cv2.COLOR_BGR2GRAY)
                ten.append(tenengrad(g))
                an.append(aniso(g))
    return {"flow_p95": float(np.percentile(fl, 95)) if fl else None, "n_flow": len(fl),
            "sharp_p5": float(np.percentile(ten, 5)) if ten else None,
            "aniso": float(np.median(an)) if an else None}


def out_central_tenengrad(C, plan, f):
    """Tenengrad of the central 60%x60% of the OUTPUT-domain crop (blur_evidence c_ten geometry), from the source frame."""
    fr = grab(C.src, f, C.fps, C.SW, C.SH, scale=False)
    cx, top, ch = plan
    hgt = ch * C.sc
    wid = hgt * 9 / 16
    x0 = min(max(cx * C.sc - wid / 2, 0), C.SW - wid)
    y0 = min(max(top * C.sc, 0), C.SH - hgt)
    s = C.OW / wid
    M = np.float32([[s, 0, -x0 * s], [0, s, -y0 * s]])
    out = cv2.warpAffine(fr, M, (C.OW, C.OH), flags=cv2.INTER_LANCZOS4 if s > 1 else cv2.INTER_AREA,
                         borderMode=cv2.BORDER_REPLICATE)
    g = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
    return tenengrad(g[int(0.2 * C.OH):int(0.8 * C.OH), int(0.2 * C.OW):int(0.8 * C.OW)])


# ============================================================ classification
