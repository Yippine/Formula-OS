#!/usr/bin/env python3
"""reframe_analyze: inputs loading, box continuity, segmentation, baseline plan (SizeLaw split I45, moved verbatim from reframe_analyze.py)."""
import bisect, json, os, re, sys
import numpy as np
from scipy.signal import savgol_filter
from reframe_analyze_base import BRIDGE_S, Ctx, GLITCH_MAX, HARD_CUT_RATIO, JUMP_D, JUMP_H, MIN_H, NEAR_GAP, PERSON_FRAC, SIZE_WIN_S, TOP_MARGIN, iter_frames, probe, r


def load_inputs(a):
    C = Ctx()
    C.a = a
    C.src = a.src
    C.SW, C.SH, C.fps, C.nb = probe(a.src)
    C.W = os.path.abspath(a.work)
    w = lambda *p: os.path.join(C.W, *p)
    Z = np.load(w("detect.npz"))
    I = np.load(w("identify.npz"))
    # identity scores: last stage that ran wins (reframe_detect.py: identify -> refine -> rescue); the plain
    # identify.json is the legacy in-place-overwritten file of the older pipeline.
    C.identify_file = next((n for n in ("identify_final.json", "identify_refined.json", "identify.json")
                            if os.path.exists(w(n))), "identify.json")
    score = {int(k): v for k, v in json.load(open(w(C.identify_file)))["score"].items()}
    meta = json.load(open(w("meta.json"))) if os.path.exists(w("meta.json")) else {}
    C.D = Z["dets"]
    C.N = int(Z["nframes"])
    if C.nb is not None and C.nb != C.N:
        print(f"warn: ffprobe nb_frames {C.nb} != detect nframes {C.N}", file=sys.stderr)
    C.track = I["track"]
    C.score = score
    C.OW, C.OH = a.out_w, a.out_h
    if a.det_scale is None:
        a.det_scale = meta.get("det_scale", 0.5)
    C.DW, C.DH = C.SW * a.det_scale, C.SH * a.det_scale
    C.sc = C.SW / C.DW                                   # detection -> source
    # legacy inputs (older pipeline): plan.json (thr), shots_qc.json, plan.npz. All optional; --legacy-dir points at them.
    C.LG = os.path.abspath(a.legacy_dir) if a.legacy_dir else C.W
    lg = lambda n: os.path.join(C.LG, n)
    if a.thr is not None:
        C.thr = a.thr
    elif os.path.exists(lg("plan.json")):
        C.thr = json.load(open(lg("plan.json")))["thr"]
    else:
        C.thr = 0.0
    C.cuts = sorted(json.load(open(w("shots.json")))["cuts"])
    C.old = json.load(open(lg("shots_qc.json")))["shots"] if os.path.exists(lg("shots_qc.json")) else []
    F = json.load(open(a.features))
    C.feat = F
    subj = [t["slug"] for t in F["terms"] if t["role"] == "subject"]
    attr = [t["slug"] for t in F["terms"] if t["role"] == "attribute"]
    C.subject, C.attr = subj[0], attr
    C.edge_px = 0.02 * C.DW
    C.overrides = {}
    C.time_overrides = []
    if a.set:
        for kv in a.set.split(","):
            if not kv.strip():
                continue
            k, v = kv.split("=", 1)
            k, v = k.strip(), v.strip()
            if v.startswith("ng:"):
                m = re.fullmatch(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", k)
                assert m, f"--set interval key must be START-END in source seconds: {kv}"
                reason = v[3:]
                assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", reason), f"--set reason must be kebab-case: {kv}"
                t0, t1 = float(m.group(1)), float(m.group(2))
                assert t1 > t0, f"--set interval END must exceed START: {kv}"
                C.time_overrides.append({"src": [t0, t1], "reason": reason, "spec": f"{k}={v}"})
            else:
                assert v in ("ok", "sr", "ng"), f"--set value must be ok|sr|ng (shot id) or ng:<reason> (interval): {kv}"
                C.overrides[int(k)] = v
    return C


def target_boxes(C):
    """per-frame best target box in detection coords (same rule as fbcrop.stage_plan)."""
    D, N = C.D, C.N
    sc = np.array([C.score.get(int(t), -9.0) for t in C.track])
    C.dscore = sc
    box = np.full((N, 4), np.nan)
    best = np.full(N, -np.inf)
    for i in np.where(sc > C.thr)[0]:
        f = int(D[i, 0])
        if D[i, 6] - D[i, 4] < MIN_H * C.DH:
            continue
        if sc[i] > best[f]:
            best[f] = sc[i]
            box[f] = D[i, 3:7]
    return box


# ============================================================ segmentation
def box_cont(a, b):
    ha, hb = a[3] - a[1], b[3] - b[1]
    ratio = max(ha, hb) / max(min(ha, hb), 1e-6)
    ca = np.array([(a[0] + a[2]) / 2, (a[1] + a[3]) / 2])
    cb = np.array([(b[0] + b[2]) / 2, (b[1] + b[3]) / 2])
    disp = float(np.hypot(*(ca - cb))) / ((ha + hb) / 2)
    return ratio <= JUMP_H and disp <= JUMP_D


class CutOracle:
    """image evidence per ffmpeg scene cut: real camera cut vs strobe/flash false alarm (lazy, memoized)."""

    def __init__(self, C):
        self.C = C
        self.memo = {}

    def ratio(self, c):
        if c in self.memo:
            return self.memo[c]
        C = self.C
        f0 = max(c - 2, 0)
        A = [f.astype(np.float32) for f in iter_frames(C.src, f0, 4, C.fps, 160, 90, gray=True)]
        if len(A) < 4:
            v = 99.0
        else:
            mad = lambda x, y: float(np.abs(x - y).mean())
            d_cut = mad(A[1], A[2])
            d_in = (mad(A[0], A[1]) + mad(A[2], A[3])) / 2
            v = d_cut / max(d_in, 0.5)
        self.memo[c] = v
        return v

    def hard_between(self, i, j, probe_all=False):
        """any real camera cut c with i < c <= j. probe_all: also test frames the scene detector never flagged
        (used when the subject box jumps but no scene cut was listed)."""
        if probe_all:
            return any(self.ratio(c) >= HARD_CUT_RATIO for c in range(i + 1, j + 1))
        cuts = self.C.cuts
        k = bisect.bisect_right(cuts, i)
        while k < len(cuts) and cuts[k] <= j:
            if self.ratio(cuts[k]) >= HARD_CUT_RATIO:
                return True
            k += 1
        return False


def _drop_glitches(box, idx, oracle, log):
    """step 1: short-lived detection jitter A -> B(<=4 frames) -> A, image continuous throughout; edits box/idx/log in place."""
    p = 1
    while p < len(idx):
        i, j = idx[p - 1], idx[p]
        if j - i - 1 <= NEAR_GAP and not box_cont(box[i], box[j]) and not oracle.hard_between(i, j, probe_all=True):
            hit = None
            for q in range(p + 1, min(p + 1 + GLITCH_MAX, len(idx))):
                if idx[q] - idx[q - 1] - 1 > NEAR_GAP:
                    break
                if box_cont(box[i], box[idx[q]]) and not oracle.hard_between(i, idx[q]):
                    hit = q
                    break
            if hit is not None:
                dead = idx[p:hit]
                log["glitch_frames"] += len(dead)
                log["glitch_events"].append([dead[0], dead[-1]])
                for f in dead:
                    box[f] = np.nan
                del idx[p:hit]
                continue
        p += 1


def segment(C, box, oracle):
    """Cut where the camera cut (image evidence) AND/OR the subject box is discontinuous; merge where the box is
    continuous and the scene-detector cut was a strobe/flash false alarm.
    Rule set (deviation from blur-verdict V4 pure-box rule, found by viewing frames):
      * box jump alone never splits: two boxes flipping inside one continuous take (old #53, bowing dancer) is
        detector flip-flop, so a jump only splits when the image also shows a hard cut in that interval
        (that is how the undetected cut inside old #50 is found);
      * box continuity alone never merges: 3 real camera cuts (old #4|5, #12|13, #44|45) keep the subject at the
        same size/position, so a hard image cut always splits;
      * detection jitter: an excursion of <= 4 frames that returns to the previous box is dropped.
    -> (segments [(f0,f1)], box with jitter removed, log)"""
    box = box.copy()
    log = {"glitch_frames": 0, "glitch_events": [], "splits_box_jump_and_image_cut": [], "splits_image_cut_box_continuous": [],
           "jump_without_image_cut": [], "merges": [], "bridges": 0, "gap_breaks": 0}
    idx = [int(x) for x in np.where(~np.isnan(box[:, 0]))[0]]
    if not idx:
        return [], box, log
    _drop_glitches(box, idx, oracle, log)
    # --- 2. link / break between consecutive visible frames
    segs, start = [], idx[0]
    bridge_max = int(BRIDGE_S * C.fps)
    for p in range(1, len(idx)):
        i, j = idx[p - 1], idx[p]
        m = j - i - 1
        link = False
        if m <= NEAR_GAP:
            cont = box_cont(box[i], box[j])
            if oracle.hard_between(i, j, probe_all=not cont):
                (log["splits_image_cut_box_continuous"] if cont else log["splits_box_jump_and_image_cut"]).append([i, j])
            else:
                link = True
                cutin = [c for c in C.cuts if i < c <= j]
                if not cont:
                    log["jump_without_image_cut"].append([i, j])
                elif cutin:
                    log["merges"].append([i, j, [r(oracle.ratio(c), 2) for c in cutin]])
        elif m < bridge_max:
            if oracle.hard_between(i, j):
                log["splits_image_cut_box_continuous"].append([i, j])
            else:
                link = True
                log["bridges"] += 1
        else:
            log["gap_breaks"] += 1
        if not link:
            segs.append((start, i + 1))
            start = j
    segs.append((start, idx[-1] + 1))
    return segs, box, log


# ============================================================ crop plan
def seg_targets(C, box, f0, f1):
    """raw (unsmoothed) crop targets for one segment, replicating fbcrop.stage_plan."""
    n = f1 - f0
    b = box[f0:f1].copy()
    v = ~np.isnan(b[:, 0])
    fi = np.arange(n)
    for k in range(4):
        b[:, k] = np.interp(fi, fi[v], b[v, k])
    hh = b[:, 3] - b[:, 1]
    ww = b[:, 2] - b[:, 0]
    win = int(SIZE_WIN_S * C.fps)
    hs = np.empty(n)
    for j in range(n):
        lo, hi = max(0, j - win), j + win + 1
        vv = v[lo:hi]
        hs[j] = np.percentile(hh[lo:hi][vv], 80) if vv.any() else hh[j]
    hs = np.maximum(hs, hh)
    c_h = np.minimum(np.maximum(hs / PERSON_FRAC, ww / 0.9 * 16 / 9), C.DH)
    c_x = (b[:, 0] + b[:, 2]) / 2
    c_top = b[:, 1] - TOP_MARGIN * c_h
    c_top = np.minimum(c_top, b[:, 3] - (1 - 0.05) * c_h)
    return b, c_x, c_top, c_h


def finalize(C, c_x, c_top, c_h):
    c_h = np.clip(c_h, 64, C.DH)
    c_w = c_h * 9 / 16
    c_x = np.clip(c_x, c_w / 2, C.DW - c_w / 2)
    c_top = np.clip(c_top, 0, C.DH - c_h)
    return c_x, c_top, c_h


def baseline_plan(C, box, f0, f1):
    b, c_x, c_top, c_h = seg_targets(C, box, f0, f1)
    n = f1 - f0
    if n >= 9:
        wl = min(n // 2 * 2 - 1, 31)
        c_x = savgol_filter(c_x, wl, 2)
        c_top = savgol_filter(c_top, wl, 2)
        c_h = savgol_filter(c_h, wl, 2)
    return b, finalize(C, c_x, c_top, c_h)
