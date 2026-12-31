#!/usr/bin/env python3
"""stills.py - highlight stills from a 9:16 reframe manifest (design: agents/11-sese-pareto-stills.md).

  stills.py --dir <nnn>-<feature-set>        (manifest / _data/plan.npz / source / out-dir resolved from the folder)
  stills.py --manifest manifest.json --plan _data/plan.npz --src ORIGINAL.mp4 --out-dir <nnn>-<feature-set>   (explicit form)
            [ok|sr|ok+sr|ng.<reason>|...]  [--top 5%] [--min-score X] [--burst] [--fps 10]
            [--select weighted|apex-first] [--verdict FRAME=kept|borderline|rejected[@ai|@user][:reason]]... [--by ai|user]

Outputs in --out-dir (category ok = no suffix; other categories -> 'highlights.<cats>', e.g. highlights.ok+sr):
  highlights/            kept + borderline stills        highlights.rejected/   rejected stills
  highlights.json        merged record: params + stats + every still with review{status kept|borderline|rejected, by ai|user, reason}
  highlights.contact.jpg all stills in time order; pixels untouched, status = frame + caption bar colour only
Verdicts: kept/borderline on a frame the selection did not pick forces it in (score = percentile-ranked against the
candidate distribution, or null/_qNA without a person box). Existing highlights.json 'by: user' verdicts are re-applied on
every run and override auto/ai results. --select apex-first: sharpness only as a blur floor, score = action-apex term.

Pipeline: candidate frames of the chosen categories (sampled at --fps, first/last 3 frames of each shot dropped)
 -> per-frame crop from the ORIGINAL (4K) -> hard conditions (person box inside crop, zoom, not blurred)
 -> score = w_sharp*sharpness + w_apex*action-apex*activity + w_pose*aspect-deviation (each percentile-normalised
    over ALL candidate frames) -> ONE global threshold (percentile of all frames that passed the hard conditions)
 -> near-duplicate suppression (0.5 s window per shot, off with --burst) -> native-pixel JPEGs + highlights.json + contact sheet.

Coordinates: plan npz cx/top/ch/box are in detection space = source * --det-scale (0.5 for this project);
crop width = ch*9/16; source px = detection px / det_scale; zoom = out_h / (ch / det_scale).
Memory: frames are decoded one at a time through a pipe; decoding is single-threaded and niced.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import types

import cv2
import numpy as np
from scipy.stats import rankdata

W_SHARP, W_APEX, W_POSE = 0.40, 0.35, 0.25
EDGE_TOL = 0.02          # person box may overhang the crop by 2 % of the crop side
SKIP_EDGE = 3            # frames dropped at each end of a shot
BLUR_PCT = 20.0          # sharpness below this percentile of all candidates -> motion blur
SPEED_HALF = 3           # speed = displacement over +-3 frames
LOCALMIN_HALF = 5        # local-minimum window (+-frames)
LOCALMIN_FLOOR = 0.6     # apex factor of a frame that is not a local minimum
ACT_EXP = 3.0            # exponent on activity percentile (higher = static talking is punished harder)
REL_W = 0.5              # share of relative sharpness inside the sharpness component
REL_WIN_S = 0.5
ACT_WIN_S = 1.0          # activity window (+-seconds)
BURST_S = 0.5


METRICS = ["lap_box", "lap_inner", "ten_inner"]
SHARP_METRIC = "lap_inner"


def sharp_metrics(g, x1, y1, x2, y2):
    """sharpness of the person-box region (lap_box), and of its inner core (inset 20 % sides / 10 % top+bottom) which
    sees less static stage background (lap_inner, ten_inner = Tenengrad mean)."""
    out = [float(cv2.Laplacian(g[y1:y2, x1:x2], cv2.CV_64F).var())]
    w, h = x2 - x1, y2 - y1
    ix1, ix2, iy1, iy2 = x1 + int(0.2 * w), x2 - int(0.2 * w), y1 + int(0.1 * h), y2 - int(0.1 * h)
    reg = g[iy1:iy2, ix1:ix2]
    if reg.shape[0] < 3 or reg.shape[1] < 3:
        reg = g[y1:y2, x1:x2]
    out.append(float(cv2.Laplacian(reg, cv2.CV_64F).var()))
    gx = cv2.Sobel(reg, cv2.CV_64F, 1, 0, ksize=3)
    gy = cv2.Sobel(reg, cv2.CV_64F, 0, 1, ksize=3)
    out.append(float(np.mean(gx * gx + gy * gy)))
    return out


# ---------------------------------------------------------------- io helpers
def load_json_retry(path, tries=15):
    for i in range(tries):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            time.sleep(2)
    raise SystemExit(f"cannot parse {path}")


def probe(src):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate", "-of", "json", src],
                         capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    num, den = (int(x) for x in s["r_frame_rate"].split("/"))
    return int(s["width"]), int(s["height"]), num / den


def wait_mem(min_gb=4.0):
    while True:
        try:
            with open("/proc/meminfo") as f:
                kb = next(int(l.split()[1]) for l in f if l.startswith("MemAvailable"))
        except Exception:
            return
        if kb / 1048576 >= min_gb:
            return
        print("low memory, waiting...", file=sys.stderr)
        time.sleep(10)


def read_frames(src, fps, frames, SW, SH):
    """yield (frame_no, bgr native) for the sorted list `frames` (single ffmpeg, single thread, niced)."""
    f0 = frames[0]
    t = max(f0 / fps - 0.5 / fps, 0.0)
    expr = "+".join(f"eq(n\\,{f - f0})" for f in frames)
    cmd = ["nice", "-n", "10", "ffmpeg", "-v", "error", "-threads", "1", "-ss", f"{t:.6f}", "-i", src,
           "-filter_threads", "1", "-vf", f"select='{expr}'", "-fps_mode", "passthrough",
           "-frames:v", str(len(frames)), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = SW * SH * 3
    try:
        for f in frames:
            buf = p.stdout.read(size)
            if len(buf) < size:
                raise RuntimeError(f"short read at frame {f}")
            yield f, np.frombuffer(buf, np.uint8).reshape(SH, SW, 3)
    finally:
        p.kill()
        p.wait()


# ---------------------------------------------------------------- categories
def split_cats(expr):
    """'ok+sr' (join with '+'; '_' is the backward-compatible alias) -> ['ok', 'sr']."""
    return [c for c in (expr.split("+") if "+" in expr else expr.split("_")) if c]


def parse_cats(expr, shots):
    cats = split_cats(expr)
    statuses = {s["status"] for s in shots}
    reasons = {s.get("primary") for s in shots if s["status"] == "ng" and s.get("primary")}
    for c in cats:
        if c.startswith("ng."):
            if c[3:] not in reasons:
                raise SystemExit(f"category {c!r}: ng reason not in manifest ({sorted(reasons)})")
        elif c not in statuses:
            raise SystemExit(f"category {c!r} not in manifest statuses {sorted(statuses)} (or ng.<reason>)")
    return cats


def shot_in_cats(s, cats):
    for c in cats:
        if c.startswith("ng."):
            if s["status"] == "ng" and s.get("primary") == c[3:]:
                return True
        elif s["status"] == c:
            return True
    return False


STATUSES = ("kept", "borderline", "rejected")


def parse_verdict(txt, default_by):
    """FRAME=STATUS[@by][:reason]  ->  (frame, status, by, reason)"""
    m = re.match(r"^\s*(\d+)\s*=\s*(kept|borderline|rejected)(?:@(ai|user))?\s*(?::\s*(.*))?$", txt, re.S)
    if not m:
        raise SystemExit(f"bad --verdict {txt!r}: expected FRAME=kept|borderline|rejected[@ai|@user][:reason]")
    return int(m.group(1)), m.group(2), m.group(3) or default_by, (m.group(4) or "").strip() or None


def pct_against(ref, x):
    """percentile rank of x (scalar) against the reference sample `ref` (same convention as pct(): 0..1)."""
    ref = np.sort(np.asarray(ref, float))
    if len(ref) < 2:
        return 0.0
    lo, hi = np.searchsorted(ref, x, "left"), np.searchsorted(ref, x, "right")
    return float(np.clip(((lo + hi) / 2.0 - 0.5) / (len(ref) - 1), 0.0, 1.0))


# ---------------------------------------------------------------- geometry
def crop_rect_src(cx, top, ch, ds, SW, SH):
    """native-pixel crop rect (x0, y0, w, h) in source px from detection-space crop params."""
    h = int(round(ch / ds))
    h = max(2, min(h, SH))
    w = int(round(h * 9 / 16))
    w = min(w, SW)
    x0 = int(round(cx / ds - w / 2))
    y0 = int(round(top / ds))
    x0 = max(0, min(x0, SW - w))
    y0 = max(0, min(y0, SH - h))
    return x0, y0, w, h


def pct(x):
    x = np.asarray(x, float)
    if len(x) < 2:
        return np.zeros(len(x))
    return (rankdata(x, method="average") - 1) / (len(x) - 1)

# ---------------------------------------------------------------- main helpers
def _mk_cand(ctx, f, fps):
    j = f - ctx["f0"]
    n, h_, w_, ccx, ccy, sp, v = ctx["n"], ctx["h_"], ctx["w_"], ctx["ccx"], ctx["ccy"], ctx["sp"], ctx["v"]
    aw = int(round(ACT_WIN_S * fps))
    r0, r1 = max(0, j - aw), min(n, j + aw + 1)
    hm = float(np.median(h_[r0:r1]))
    rng = lambda z: float(z[r0:r1].max() - z[r0:r1].min())
    act = max(rng(ccx) / hm, rng(ccy) / hm, rng(w_) / hm, rng(h_) / hm)
    l0, l1 = max(0, j - LOCALMIN_HALF), min(n, j + LOCALMIN_HALF + 1)
    lm = bool(sp[j] <= sp[l0:l1].min() + 1e-12)
    return dict(shot=ctx["shot"], f=f, has_box=bool(v[j]), speed=float(sp[j]), localmin=lm, activity=act,
                aspect=float(w_[j] / h_[j]) if v[j] else np.nan)


def _build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cats", nargs="?", default="ok", help="category expr: ok | ok+sr | ng.<reason> (join with '+'; '_' still accepted)")
    ap.add_argument("--dir", default=None, help="feature-set folder: fills --manifest / --plan / --src / --out-dir from it (each can still be given explicitly)")
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--plan", default=None)
    ap.add_argument("--src", default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--top", default="5%")
    ap.add_argument("--min-score", type=float, default=None)
    ap.add_argument("--burst", action="store_true", help="no near-duplicate suppression")
    ap.add_argument("--fps", type=float, default=10.0, help="candidate sampling rate per second")
    ap.add_argument("--det-scale", type=float, default=0.5, help="plan/detect coords = source * det_scale")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--cache-dir", default=None, help="sharpness cache dir (default <out-dir>/.cache)")
    ap.add_argument("--sharp-metric", default=SHARP_METRIC, choices=METRICS)
    ap.add_argument("--rel-w", type=float, default=REL_W, help="share of the sharpness component taken from sharpness relative to the sharpest frame within +-0.5 s of the same shot")
    ap.add_argument("--weights", default=f"{W_SHARP},{W_APEX},{W_POSE}", help="sharpness,apex,pose weights (weighted mode)")
    ap.add_argument("--act-exp", type=float, default=ACT_EXP, help="exponent on the activity percentile in the apex term")
    ap.add_argument("--select", default="weighted", choices=["weighted", "apex-first"],
                    help="weighted: sharpness+apex+pose score (default). apex-first: sharpness only as a floor (blur gate), "
                         "score = action-apex term")
    ap.add_argument("--verdict", action="append", default=[], metavar="FRAME=STATUS[@by][:reason]",
                    help="repeatable. STATUS kept|borderline|rejected; kept/borderline on a frame the selection did not "
                         "pick forces it in; '@ai' / '@user' overrides --by for that verdict")
    ap.add_argument("--by", default="user", choices=["ai", "user"], help="default author of --verdict (default user)")
    return ap


def _resolve_paths(ap, a):
    if a.dir:
        d = os.path.abspath(a.dir)
        a.manifest = a.manifest or os.path.join(d, "manifest.json")
        a.out_dir = a.out_dir or d
        if not a.plan or not a.src:
            rd = load_json_retry(a.manifest)["render"]
            if not a.plan:     # manifest hint -> _data/plan.npz -> legacy plan.npz
                a.plan = next((p for p in (os.path.join(d, rd.get("plan") or "_data/plan.npz"), os.path.join(d, "_data", "plan.npz"),
                                           os.path.join(d, "plan.npz")) if os.path.exists(p)), None)
            if not a.src:
                a.src = rd["source_abs"] if os.path.exists(rd["source_abs"]) else os.path.abspath(os.path.join(d, "..", "..", rd["source_file"]))
    if not (a.manifest and a.plan and a.src and a.out_dir):
        ap.error("give --dir <feature-set folder>, or all of --manifest --plan --src --out-dir")



def _stage_setup(a, S):
    w_sharp, w_apex, w_pose = (float(x) for x in a.weights.split(","))
    top_n = float(str(a.top).rstrip("%"))
    man = load_json_retry(a.manifest)
    shots_all = man["shots"]
    th = man["thresholds"]
    cats = parse_cats(a.cats, shots_all)
    suf = "" if cats == ["ok"] else "." + "+".join(cats)
    d_keep, d_rej = "highlights" + suf, "highlights" + suf + ".rejected"
    n_json, n_contact = d_keep + ".json", d_keep + ".contact"
    sel = [s for s in shots_all if shot_in_cats(s, cats)]
    P = np.load(a.plan)
    cx, top, ch, box = P["cx"], P["top"], P["ch"], P["box"]
    keep = P["keep"]
    SW, SH, fps = probe(a.src)
    OW, OH = man["output"]["width"], man["output"]["height"]
    ds = a.det_scale
    if np.nanmax(ch) > SH * ds + 1e-6 or np.nanmax(box[:, 2]) > SW * ds + 1:
        raise SystemExit("plan coordinates exceed source*det_scale: wrong --det-scale?")
    zoom_cap = th["ok_zoom"] if all(c == "ok" for c in cats) else th["sr_zoom"]
    N = len(cx)
    os.makedirs(a.out_dir, exist_ok=True)
    S.N = N
    S.OH = OH
    S.OW = OW
    S.P = P
    S.SH = SH
    S.SW = SW
    S.box = box
    S.cats = cats
    S.ch = ch
    S.cx = cx
    S.d_keep = d_keep
    S.d_rej = d_rej
    S.ds = ds
    S.fps = fps
    S.keep = keep
    S.man = man
    S.n_contact = n_contact
    S.n_json = n_json
    S.sel = sel
    S.shots_all = shots_all
    S.suf = suf
    S.th = th
    S.top = top
    S.top_n = top_n
    S.w_apex = w_apex
    S.w_pose = w_pose
    S.w_sharp = w_sharp
    S.zoom_cap = zoom_cap


def _stage_verdicts(a, S):
    n_json = S.n_json
    # ---- verdicts: persisted by:user entries of an existing highlights.json, then the command line
    verdicts = {}      # frame -> (status, by, reason)
    jpath = os.path.join(a.out_dir, n_json)
    if os.path.exists(jpath):
        old = load_json_retry(jpath)
        for d in old.get("stills", []) + old.get("unselected_user_verdicts", []):
            rv = d.get("review") or {}
            if rv.get("by") == "user" and rv.get("status") in STATUSES:
                verdicts[int(d["frame"])] = (rv["status"], "user", rv.get("reason"))
    n_persisted = len(verdicts)
    for v in a.verdict:
        f_, st_, by_, rs_ = parse_verdict(v, a.by)
        if by_ == "ai" and f_ in verdicts and verdicts[f_][1] == "user":
            print(f"verdict f{f_}: ai verdict ignored, a user verdict exists", file=sys.stderr)
            continue
        verdicts[f_] = (st_, by_, rs_)
    S.jpath = jpath
    S.n_persisted = n_persisted
    S.verdicts = verdicts


def _stage_aspect(a, S):
    box, keep = S.box, S.keep
    # ---- dancer aspect median over the whole film (boxes of kept frames)
    bw_all = box[:, 2] - box[:, 0]
    bh_all = box[:, 3] - box[:, 1]
    okb = keep & ~np.isnan(box[:, 0]) & (bh_all > 0)
    asp_med = float(np.median(bw_all[okb] / bh_all[okb]))
    S.asp_med = asp_med


def _stage_motion_ctx(a, S):
    box, sel = S.box, S.sel
    # ---- per-shot motion context
    ctxs = {}
    for s in sel:
        f0, f1 = s["f"]
        if f1 - f0 <= 2 * SKIP_EDGE + 1:
            continue
        b = box[f0:f1].copy()
        v = ~np.isnan(b[:, 0])
        if v.sum() < 2:
            continue
        fi = np.arange(f1 - f0)
        bi = np.stack([np.interp(fi, fi[v], b[v, k]) for k in range(4)], 1)
        w_ = bi[:, 2] - bi[:, 0]
        h_ = np.maximum(bi[:, 3] - bi[:, 1], 1e-6)
        ccx, ccy = (bi[:, 0] + bi[:, 2]) / 2, (bi[:, 1] + bi[:, 3]) / 2
        n = f1 - f0
        sp = np.zeros(n)
        for j in range(n):
            a_, b_ = max(0, j - SPEED_HALF), min(n - 1, j + SPEED_HALF)
            sp[j] = np.hypot(ccx[b_] - ccx[a_], ccy[b_] - ccy[a_]) / max(b_ - a_, 1) / h_[j]
        ctxs[s["shot"]] = dict(shot=s["shot"], f0=f0, f1=f1, n=n, v=v, w_=w_, h_=h_, ccx=ccx, ccy=ccy, sp=sp)
    S.ctxs = ctxs


def _stage_candidates(a, S):
    ctxs, fps = S.ctxs, S.fps
    cand = []   # regular candidates (define the score distribution)
    for ctx in ctxs.values():
        step = fps / a.fps
        lo, hi = ctx["f0"] + SKIP_EDGE, ctx["f1"] - 1 - SKIP_EDGE
        i = 0
        while True:
            f = lo + int(round(i * step))
            if f > hi:
                break
            cand.append(_mk_cand(ctx, f, fps))
            i += 1
    if not cand:
        raise SystemExit("no candidate frames")
    S.cand = cand


def _stage_forced(a, S):
    box, cand, cats, ch, ctxs, cx, fps, top, verdicts = S.box, S.cand, S.cats, S.ch, S.ctxs, S.cx, S.fps, S.top, S.verdicts
    # ---- forced frames (kept / borderline verdicts on arbitrary frames; may be off the sampling grid)
    reg = {c["f"]: c for c in cand}
    fc = []
    for f, (st, by, rs) in sorted(verdicts.items()):
        if st == "rejected":
            continue
        ctx = next((c for c in ctxs.values() if c["f0"] <= f < c["f1"]), None)
        if ctx is None:
            print(f"verdict f{f}: frame is not inside a usable shot of {cats}; ignored", file=sys.stderr)
            continue
        c = reg.get(f) or _mk_cand(ctx, f, fps)     # on-grid frame: share the candidate, decode it once
        c["forced"] = True
        fc.append(c)
    allc = cand + [c for c in fc if c["f"] not in reg]
    for c in allc:
        f = c["f"]
        c["sig"] = [float(x) for x in (cx[f], top[f], ch[f], *box[f])]
    S.allc = allc
    S.fc = fc


def _stage_crop(a, S):
    OH, allc, box, ch, cx, ds, top = S.OH, S.allc, S.box, S.ch, S.cx, S.ds, S.top
    # ---- crop rect, zoom, containment
    for c in allc:
        f = c["f"]
        c["zoom"] = OH * ds / float(ch[f])
        if not c["has_box"] or np.isnan(cx[f]):
            c["box_in"] = False
            continue
        cw = ch[f] * 9 / 16
        x0, y0 = cx[f] - cw / 2, top[f]
        bx = box[f]
        c["box_in"] = bool(bx[0] >= x0 - EDGE_TOL * cw and bx[2] <= x0 + cw * (1 + EDGE_TOL)
                           and bx[1] >= y0 - EDGE_TOL * ch[f] and bx[3] <= y0 + ch[f] * (1 + EDGE_TOL))


def _stage_sharpness(a, S):
    OH, OW, SH, SW, allc, box, ch, cx, ds, fps, top = S.OH, S.OW, S.SH, S.SW, S.allc, S.box, S.ch, S.cx, S.ds, S.fps, S.top
    # ---- sharpness (decode once per shot, cached)
    cache_dir = a.cache_dir or os.path.join(a.out_dir, ".cache")
    cache_path = os.path.join(cache_dir, "sharp2_" + hashlib.md5(
        f"{os.path.basename(a.src)}{os.path.getsize(a.src)}{ds}{OW}x{OH}".encode()).hexdigest()[:10] + ".json")
    cache = {}
    if not a.no_cache and os.path.exists(cache_path):
        try:
            cache = json.load(open(cache_path))
        except Exception:
            cache = {}
    todo_by_shot = {}
    for c in allc:
        if not c["has_box"]:
            c["sharp"] = np.nan
            continue
        key = str(c["f"])
        if key in cache and cache[key][0] == c["sig"]:
            c["sharp_all"] = cache[key][1]
            c["sharp"] = c["sharp_all"][METRICS.index(a.sharp_metric)]
        else:
            todo_by_shot.setdefault(c["shot"], []).append(c)
    for sh, lst in todo_by_shot.items():
        wait_mem()
        lst.sort(key=lambda c: c["f"])
        frames = [c["f"] for c in lst]
        byf = {c["f"]: c for c in lst}
        for f, img in read_frames(a.src, fps, frames, SW, SH):
            c = byf[f]
            x0, y0, w, h = crop_rect_src(cx[f], top[f], ch[f], ds, SW, SH)
            crop = img[y0:y0 + h, x0:x0 + w]
            inter = cv2.INTER_AREA if w >= OW else cv2.INTER_CUBIC
            out = cv2.resize(crop, (OW, OH), interpolation=inter)
            g = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
            bx = box[f] / ds
            bx1 = int(np.clip((bx[0] - x0) * OW / w, 0, OW - 2))
            bx2 = int(np.clip((bx[2] - x0) * OW / w, bx1 + 2, OW))
            by1 = int(np.clip((bx[1] - y0) * OH / h, 0, OH - 2))
            by2 = int(np.clip((bx[3] - y0) * OH / h, by1 + 2, OH))
            c["sharp_all"] = sharp_metrics(g, bx1, by1, bx2, by2)
            c["sharp"] = c["sharp_all"][METRICS.index(a.sharp_metric)]
            cache[str(f)] = [c["sig"], c["sharp_all"]]
        print(f"shot {sh}: {len(frames)} frames measured", file=sys.stderr)
    if not a.no_cache:
        os.makedirs(os.path.dirname(cache_path), exist_ok=True)
        json.dump(cache, open(cache_path, "w"))
    S.cache_dir = cache_dir


def _stage_components(a, S):
    asp_med, cand, fps, w_apex, w_pose, w_sharp = S.asp_med, S.cand, S.fps, S.w_apex, S.w_pose, S.w_sharp
    # ---- normalised components over ALL regular candidate frames that have a measurement
    m = np.array([c["has_box"] and not np.isnan(c["sharp"]) for c in cand])
    sharp = np.array([c["sharp"] for c in cand])
    speed = np.array([c["speed"] for c in cand])
    lmf = np.array([1.0 if c["localmin"] else LOCALMIN_FLOOR for c in cand])
    act = np.array([c["activity"] for c in cand])
    dev = np.array([abs(np.log(max(c["aspect"], 1e-6) / asp_med)) if c["has_box"] else 0.0 for c in cand])
    n_sharp = np.zeros(len(cand)); n_apex = np.zeros(len(cand)); n_pose = np.zeros(len(cand))
    rel = np.zeros(len(cand))
    for i, c in enumerate(cand):
        if m[i]:
            nb = [sharp[j] for j in range(max(0, i - 40), min(len(cand), i + 41))
                  if m[j] and cand[j]["shot"] == c["shot"] and abs(cand[j]["f"] - c["f"]) <= REL_WIN_S * fps]
            rel[i] = sharp[i] / max(nb)
    n_sharp[m] = (1 - a.rel_w) * pct(sharp[m]) + a.rel_w * pct(rel[m])
    apex_raw = (1 - pct(speed[m])) * lmf[m] * pct(act[m]) ** a.act_exp
    n_apex[m] = pct(apex_raw)
    n_pose[m] = pct(dev[m])
    if a.select == "weighted":
        total = w_sharp * n_sharp + w_apex * n_apex + w_pose * n_pose
    else:                       # apex-first: sharpness is only the blur floor in the hard conditions below
        total = n_apex.copy()
    sharp_thr = float(np.percentile(sharp[m], BLUR_PCT))
    S.act = act
    S.apex_raw = apex_raw
    S.dev = dev
    S.lmf = lmf
    S.m = m
    S.n_apex = n_apex
    S.n_pose = n_pose
    S.n_sharp = n_sharp
    S.rel = rel
    S.sharp = sharp
    S.sharp_thr = sharp_thr
    S.speed = speed
    S.total = total


def _make_score_forced(a, S):
    act, apex_raw, asp_med, cand, dev, fps, m, rel, sharp, speed, w_apex, w_pose, w_sharp = S.act, S.apex_raw, S.asp_med, S.cand, S.dev, S.fps, S.m, S.rel, S.sharp, S.speed, S.w_apex, S.w_pose, S.w_sharp
    def score_forced(c):
        """components of an off-distribution frame, percentile-ranked against the regular candidate distribution."""
        if not c["has_box"] or np.isnan(c["sharp"]):
            return None
        nb = [sharp[j] for j in range(len(cand)) if m[j] and cand[j]["shot"] == c["shot"]
              and abs(cand[j]["f"] - c["f"]) <= REL_WIN_S * fps] + [c["sharp"]]
        r_ = c["sharp"] / max(nb)
        ns = (1 - a.rel_w) * pct_against(sharp[m], c["sharp"]) + a.rel_w * pct_against(rel[m], r_)
        ar = (1 - pct_against(speed[m], c["speed"])) * (1.0 if c["localmin"] else LOCALMIN_FLOOR) \
            * pct_against(act[m], c["activity"]) ** a.act_exp
        na = pct_against(apex_raw, ar)
        npz = pct_against(dev[m], abs(np.log(max(c["aspect"], 1e-6) / asp_med)))
        tot = w_sharp * ns + w_apex * na + w_pose * npz if a.select == "weighted" else na
        return dict(total=float(tot), sharp=float(ns), apex=float(na), pose=float(npz), rel=float(r_))

    return score_forced


def _stage_select(a, S):
    cand, fps, m, sharp_thr, top_n, total, zoom_cap = S.cand, S.fps, S.m, S.sharp_thr, S.top_n, S.total, S.zoom_cap
    # ---- hard conditions (sequential first-failure attribution + independent counts)
    rej_seq = {"no_person_box": 0, "box_cut": 0, "zoom": 0, "motion_blur": 0}
    rej_ind = {"no_person_box": 0, "box_cut": 0, "zoom": 0, "motion_blur": 0}
    passed = np.zeros(len(cand), bool)
    for i, c in enumerate(cand):
        fails = []
        if not m[i]:
            fails.append("no_person_box")
        else:
            if not c["box_in"]:
                fails.append("box_cut")
            if not c["zoom"] < zoom_cap:
                fails.append("zoom")
            if c["sharp"] < sharp_thr:
                fails.append("motion_blur")
        for k in fails:
            rej_ind[k] += 1
        if fails:
            rej_seq[fails[0]] += 1
        passed[i] = not fails

    if a.min_score is not None:
        theta = float(a.min_score)
    else:
        theta = float(np.percentile(total[passed], 100 - top_n)) if passed.any() else 1.0
    above = [i for i in range(len(cand)) if passed[i] and total[i] >= theta]
    n_above = len(above)
    if not a.burst:
        order = sorted(above, key=lambda i: (-total[i], cand[i]["f"]))
        kept = []
        win = BURST_S * fps
        for i in order:
            if all(not (cand[j]["shot"] == cand[i]["shot"] and abs(cand[j]["f"] - cand[i]["f"]) <= win) for j in kept):
                kept.append(i)
        above = kept
    chosen = sorted(above, key=lambda i: (-total[i], cand[i]["f"]))
    S.chosen = chosen
    S.n_above = n_above
    S.passed = passed
    S.rej_ind = rej_ind
    S.rej_seq = rej_seq
    S.theta = theta


def _stage_export_list(a, S):
    cand, chosen, fc, n_apex, n_pose, n_sharp, rel, score_forced, sharp_thr, total, verdicts, zoom_cap = S.cand, S.chosen, S.fc, S.n_apex, S.n_pose, S.n_sharp, S.rel, S.score_forced, S.sharp_thr, S.total, S.verdicts, S.zoom_cap
    # ---- export list: auto selection + forced frames, with review status
    exp = []   # dicts: c, score, comps, rel, forced, review
    for i in chosen:
        c = cand[i]
        exp.append(dict(c=c, score=float(total[i]), comps=(float(n_sharp[i]), float(n_apex[i]), float(n_pose[i])),
                        rel=float(rel[i]), forced=False, auto=True))
    auto_frames = {e["c"]["f"] for e in exp}
    for c in fc:
        if c["f"] in auto_frames:
            continue
        sc = score_forced(c)
        fails = [k for k, bad in (("box_cut", not c["box_in"]), ("zoom", not c["zoom"] < zoom_cap),
                                  ("motion_blur", (not np.isnan(c["sharp"])) and c["sharp"] < sharp_thr)) if bad]
        exp.append(dict(c=c, score=None if sc is None else sc["total"],
                        comps=None if sc is None else (sc["sharp"], sc["apex"], sc["pose"]),
                        rel=None if sc is None else sc["rel"], forced=True, auto=False, hard_fail=fails))
    present = {e["c"]["f"] for e in exp}
    for f, (st, by, rs) in verdicts.items():
        if f not in present and st == "rejected":
            print(f"verdict f{f}=rejected: frame is not in the selection; no image exported", file=sys.stderr)
    for e in exp:
        f = e["c"]["f"]
        if f in verdicts:
            st, by, rs = verdicts[f]
            e["review"] = dict(status=st, by=by, reason=rs)
        else:
            e["review"] = dict(status="kept", by="ai", reason=None)
    exp.sort(key=lambda e: e["c"]["f"])
    S.exp = exp


def _stage_write_images(a, S):
    SH, SW, ch, cx, d_keep, d_rej, ds, exp, fps, n_contact, top = S.SH, S.SW, S.ch, S.cx, S.d_keep, S.d_rej, S.ds, S.exp, S.fps, S.n_contact, S.top
    # ---- write outputs (only this category's highlights dirs are cleared)
    p_keep, p_rej = os.path.join(a.out_dir, d_keep), os.path.join(a.out_dir, d_rej)
    for p in (p_keep, p_rej):
        if os.path.isdir(p):
            shutil.rmtree(p)
    os.makedirs(p_keep)
    if any(e["review"]["status"] == "rejected" for e in exp):
        os.makedirs(p_rej)
    for fn in os.listdir(a.out_dir):
        if fn.startswith(n_contact) and fn.endswith(".jpg") and re.fullmatch(re.escape(n_contact) + r"(_\d+)?\.jpg", fn):
            os.remove(os.path.join(a.out_dir, fn))
    items = []
    by_f = {e["c"]["f"]: e for e in exp}
    if by_f:
        wait_mem()
        for f, img in read_frames(a.src, fps, sorted(by_f), SW, SH):
            e = by_f[f]
            c = e["c"]
            x0, y0, w, h = crop_rect_src(cx[f], top[f], ch[f], ds, SW, SH)
            crop = np.ascontiguousarray(img[y0:y0 + h, x0:x0 + w])
            q = "NA" if e["score"] is None else f"{min(99, int(e['score'] * 100)):02d}"
            name = f"s{c['shot']:03d}_f{f:06d}_q{q}.jpg"
            dname = d_rej if e["review"]["status"] == "rejected" else d_keep
            cv2.imwrite(os.path.join(a.out_dir, dname, name), crop, [cv2.IMWRITE_JPEG_QUALITY, 95])
            sharp_ok = not np.isnan(c["sharp"])
            it = dict(file=name, path=dname + "/" + name, shot=c["shot"], frame=f, t_s=round(f / fps, 3),
                      score=None if e["score"] is None else round(e["score"], 4),
                      components=None if e["comps"] is None else dict(sharpness=round(e["comps"][0], 4), apex=round(e["comps"][1], 4),
                                                                      pose=round(e["comps"][2], 4)),
                      raw=dict(sharp=round(c["sharp"], 2) if sharp_ok else None,
                               sharp_rel=None if e["rel"] is None else round(e["rel"], 3),
                               sharp_all=[round(x, 2) for x in c["sharp_all"]] if sharp_ok else None,
                               speed_boxh_per_frame=round(c["speed"], 5), localmin=c["localmin"],
                               activity=round(c["activity"], 4),
                               aspect=None if np.isnan(c["aspect"]) else round(c["aspect"], 4), zoom=round(c["zoom"], 3)),
                      size=[w, h], crop_xywh=[x0, y0, w, h], forced=e["forced"], review=e["review"])
            if e["forced"]:
                it["hard_fail"] = e["hard_fail"]
            items.append(it)
    S.by_f = by_f
    S.items = items
    S.p_keep = p_keep
    S.p_rej = p_rej


def _unselected_user_verdicts(verdicts, items):
    """user rejections whose frame was not exported this run: kept on file so a later run still honours them."""
    shown = {d["frame"] for d in items}
    return [dict(frame=f, review=dict(status=st, by=by, reason=rs))
            for f, (st, by, rs) in sorted(verdicts.items()) if by == "user" and st == "rejected" and f not in shown]


def _stage_write_json(a, S):
    OH, OW, SH, SW, asp_med, cand, cats, chosen, d_keep, ds, fps, items, jpath, n_above, n_contact, n_persisted, passed, rej_ind, rej_seq, sel, sharp_thr, theta, top_n, w_apex, w_pose, w_sharp, zoom_cap = S.OH, S.OW, S.SH, S.SW, S.asp_med, S.cand, S.cats, S.chosen, S.d_keep, S.ds, S.fps, S.items, S.jpath, S.n_above, S.n_contact, S.n_persisted, S.passed, S.rej_ind, S.rej_seq, S.sel, S.sharp_thr, S.theta, S.top_n, S.w_apex, S.w_pose, S.w_sharp, S.zoom_cap
    per_shot = {str(s["shot"]): 0 for s in sel}
    for d in items:
        if d["review"]["status"] != "rejected":
            per_shot[str(d["shot"])] += 1
    n_by = {st: sum(1 for d in items if d["review"]["status"] == st) for st in STATUSES}
    res = dict(
        params=dict(categories="+".join(cats), select=a.select, top_pct=None if a.min_score is not None else top_n,
                    min_score=a.min_score,
                    burst=a.burst, sample_fps=a.fps, det_scale=ds, weights=dict(sharpness=w_sharp, apex=w_apex, pose=w_pose), activity_exponent=a.act_exp, sharp_metric=a.sharp_metric, rel_w=a.rel_w,
                    edge_tol=EDGE_TOL, skip_edge_frames=SKIP_EDGE, blur_percentile=BLUR_PCT, zoom_cap=zoom_cap,
                    burst_window_s=BURST_S, manifest=os.path.basename(a.manifest), plan=os.path.basename(a.plan),
                    src=os.path.basename(a.src), src_size=[SW, SH], src_fps=fps, out_size=[OW, OH]),
        aspect_median=round(asp_med, 4), sharp_blur_threshold=round(sharp_thr, 2),
        global_threshold=round(theta, 4),
        candidates_total=len(cand), hard_rejections_first_failure=rej_seq, hard_rejections_independent=rej_ind,
        passed_hard=int(passed.sum()), above_threshold=n_above, auto_selected=len(chosen),
        selected=n_by["kept"] + n_by["borderline"], by_status=n_by, user_verdicts_persisted=n_persisted,
        per_shot_selected=per_shot, stills=items,
        unselected_user_verdicts=_unselected_user_verdicts(S.verdicts, items))
    with open(jpath, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    write_contact(a.out_dir, items, n_contact)
    print(f"{d_keep}: mode {a.select}, candidates {len(cand)}, passed {int(passed.sum())}, theta {theta:.4f}, "
          f"auto {len(chosen)}, forced {sum(1 for d in items if d['forced'])}, "
          f"kept {n_by['kept']} borderline {n_by['borderline']} rejected {n_by['rejected']}")
    S.n_by = n_by
    S.per_shot = per_shot
    S.res = res


# ---------------------------------------------------------------- main
def main():
    ap = _build_parser()
    a = ap.parse_args()
    _resolve_paths(ap, a)
    S = types.SimpleNamespace()
    _stage_setup(a, S)
    _stage_verdicts(a, S)
    _stage_aspect(a, S)
    _stage_motion_ctx(a, S)
    _stage_candidates(a, S)
    _stage_forced(a, S)
    _stage_crop(a, S)
    _stage_sharpness(a, S)
    _stage_components(a, S)
    S.score_forced = _make_score_forced(a, S)
    _stage_select(a, S)
    _stage_export_list(a, S)
    _stage_write_images(a, S)
    _stage_write_json(a, S)



AMBER = (0, 170, 255)     # BGR
RED = (40, 40, 220)
PAD, FRAME_T, BAR_H = 6, 4, 30


def _ascii(t, n):
    t = "".join(ch if 32 <= ord(ch) < 127 else "?" for ch in (t or ""))
    return t if len(t) <= n else t[:max(0, n - 2)] + ".."


def write_contact(out_dir, items, base, cw=270, ch_=480, cols=5, per_page=40):
    """all stills in time order; image pixels untouched. status shown only by the frame around the tile and the
    caption bar BELOW it: kept = black bar; borderline = amber frame + amber bar; rejected = red frame + red bar."""
    if not items:
        return
    items = sorted(items, key=lambda d: d["frame"])
    pages = [items[i:i + per_page] for i in range(0, len(items), per_page)]
    pw, ph = cw + 2 * PAD, ch_ + BAR_H + 2 * PAD
    for pi, page in enumerate(pages, 1):
        rows = (len(page) + cols - 1) // cols
        sheet = np.full((rows * ph, cols * pw, 3), 24, np.uint8)
        for k, d in enumerate(page):
            im = cv2.imread(os.path.join(out_dir, d["path"]))
            im = cv2.resize(im, (cw, ch_), interpolation=cv2.INTER_AREA)
            r, c = divmod(k, cols)
            cell = sheet[r * ph:(r + 1) * ph, c * pw:(c + 1) * pw]
            st = d["review"]["status"]
            col = {"kept": None, "borderline": AMBER, "rejected": RED}[st]
            if col is not None:
                cv2.rectangle(cell, (1, 1), (pw - 2, ph - 2), col, FRAME_T)
            cell[PAD:PAD + ch_, PAD:PAD + cw] = im
            by0 = PAD + ch_
            bar = (0, 0, 0) if col is None else col
            cell[by0:by0 + BAR_H, PAD:PAD + cw] = bar
            fg1 = (0, 255, 255) if st == "kept" else ((0, 0, 0) if st == "borderline" else (255, 255, 255))
            fg2 = (255, 255, 255) if st != "borderline" else (0, 0, 0)
            cv2.putText(cell, d["file"][:-4], (PAD + 3, by0 + 12), cv2.FONT_HERSHEY_SIMPLEX, 0.38, fg1, 1, cv2.LINE_AA)
            sc = "NA" if d["score"] is None else f"{d['score']:.3f}"
            if st == "kept":
                l2 = f"{sc} t={d['t_s']:.1f}s {d['size'][0]}x{d['size'][1]}"
            elif st == "borderline":
                l2 = f"borderline {sc} t={d['t_s']:.1f}s"
            else:
                l2 = "x rejected: " + _ascii(d["review"].get("reason"), 26)
            cv2.putText(cell, l2, (PAD + 3, by0 + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.38, fg2, 1, cv2.LINE_AA)
        name = base + (".jpg" if len(pages) == 1 else f"_{pi}.jpg")
        cv2.imwrite(os.path.join(out_dir, name), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])


if __name__ == "__main__":
    main()
