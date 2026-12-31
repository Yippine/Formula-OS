#!/usr/bin/env python3
"""reframe_analyze.py -- analysis layer of the "track the subject, crop to 9:16" pipeline (NO video rendering).

Re-segments shots by subject-box continuity, recomputes the crop plan per new segment, stabilizes shaky crop
paths, corrects cam_flow, classifies every segment (content > composition > camera > image > resolution >
editing) and writes a manifest + plan + check images.

Inputs already produced by the older pipeline (never recomputed here):
  <work>/detect.npz  <work>/identify.npz  <work>/identify.json  <work>/plan.npz (old keep/sid)
  <work>/shots.json (ffmpeg scene cuts)  <work>/shots_qc.json (old per-shot QC, for prev_shots / reuse)
  <work>/plan.json (identify thr)

usage:
  reframe_analyze.py --src VIDEO --work WORKDIR --features features.json [--ok-zoom 1.40] [--sr-zoom 2.75]
                     [--set "57=ok,22=ng"] --out shots_v3.json [--plan-out P.npz] [--check-dir DIR] [--no-checks]
--set keys are NEW shot ids (the `shot` field of the output manifest); values ok|sr|ng.
--set also accepts "START-END=ng:<reason>" (source seconds, acts on GAPS only): the interval is cut out of the gap(s)
it overlaps as its own gap with tag ng:<reason> (reason = kebab-case), override "manual". Example: --set "336.4-340.3=ng:crowded".
All overrides are echoed into the manifest field `overrides` so a rerun is reproducible.
Deterministic: same inputs + args -> byte-identical outputs (fixed zip timestamps, no wall-clock in files).
"""
import argparse, json, os
import numpy as np
from reframe_analyze_seg import CutOracle, baseline_plan, load_inputs, segment, target_boxes
from reframe_analyze_base import D_ASPECT_LIM, D_LOWRES_SCORE, D_NEAR_SCORE, D_STAB_MAX_X, D_STAB_STD_X, D_THETA_ANISO, D_THETA_BOTTOM, D_THETA_EXIT, D_THETA_LOST, D_THETA_S, D_WHIP_CTEN, GATE_ORDER, GLITCH_MAX, HARD_CUT_RATIO, JUMP_D, JUMP_H, MIN_H, MIN_SEG_S, PERSON_FRAC, SCHEMA, r, save_npz_det
from reframe_analyze_motion import containment, edge_metrics, measure_native, out_central_tenengrad, path_stats, stabilize
from reframe_analyze_checks import make_checks


def classify(C, s, T):
    """s: segment dict with measurements. returns reasons (all failed gates), status, primary, tag"""
    R = []
    if s["bottom_cut_ratio"] >= T["theta_bottom"]:
        R.append("no-" + C.attr[0])
    if s["side_ratio"] >= T["theta_exit"] or s["lost_ratio"] >= T["theta_lost"] or s["transitioned"]:
        R.append("out-of-frame")
    if s.get("_whip"):
        R.append("whip-pan")
    sp5, an = s["sharp_p5"], s["aniso"]
    if sp5 is not None and sp5 < T["theta_s"]:
        R.append("motion-blur" if (an is not None and an >= T["theta_aniso"]) else "out-of-focus")
    z = s["zoom_med"]
    sr = False
    if z is not None:
        if z >= T["sr_zoom"]:
            R.append("low-res")
        elif z >= T["ok_zoom"]:
            sr = True
    if s["dur"] < T["min_seg_s"] - 1e-9:
        R.append("too-short")
    order = {"no-" + a_: 0.5 for a_ in C.attr}
    order.update({g: i for i, g in enumerate(GATE_ORDER)})
    order["no-" + C.attr[0]] = 1
    R = sorted(R, key=lambda g: order.get(g, 99))
    if R:
        return R, "ng", R[0], "ng:" + R[0]
    if sr:
        return R, "sr", None, "sr:zoom"
    return R, "ok", None, "ok"


# ============================================================ main analysis
def _segment_or_exit(C, box, oracle):
    segs, box, slog = segment(C, box, oracle)
    if not segs:
        raise SystemExit(f"no visible {C.subject} in the whole film: nothing to reframe (check --features / --thr)")
    return segs, box, slog


def analyze(a):
    C = load_inputs(a)
    T = {"ok_zoom": a.ok_zoom, "sr_zoom": a.sr_zoom, "min_seg_s": MIN_SEG_S, "theta_exit": D_THETA_EXIT,
         "theta_lost": D_THETA_LOST, "theta_bottom": D_THETA_BOTTOM, "aspect_lim": a.aspect_lim,
         "theta_s": D_THETA_S, "theta_aniso": D_THETA_ANISO, "whip_out_cten": a.whip_cten,
         "near_score": a.near_score, "lowres_score": a.lowres_score, "hard_cut_ratio": HARD_CUT_RATIO, "jump_h": JUMP_H, "jump_d": JUMP_D,
         "glitch_max_frames": GLITCH_MAX, "identify_thr": C.thr}
    N, fps = C.N, C.fps
    print(f"source {C.SW}x{C.SH} fps={fps:.4f} frames={N}", flush=True)
    box = target_boxes(C)
    oracle = CutOracle(C)
    segs, box, slog = _segment_or_exit(C, box, oracle)
    print(f"segments: {len(segs)}  glitch frames removed={slog['glitch_frames']}  box-jump splits={len(slog['splits_box_jump_and_image_cut'])}"
          f"  hard-cut splits={len(slog['splits_image_cut_box_continuous'])}  merges={len(slog['merges'])}  bridges={slog['bridges']}", flush=True)

    # ---- baseline plans
    S = []
    for k, (f0, f1) in enumerate(segs):
        b, (cx, top, ch) = baseline_plan(C, box, f0, f1)
        S.append({"shot": k, "f": [f0, f1], "b": b, "base": (cx, top, ch)})
    # reference stats: the segment containing --ref-frame; without it (or outside all segments) the auto pick is
    # the segment at the 85th percentile of path-step std among segments >= 2 s (a moving-but-acceptable segment;
    # the 85th percentile is an inspection-based default from one video -- pass --ref-frame to choose explicitly).
    ref = next((s for s in S if a.ref_frame is not None and s["f"][0] <= a.ref_frame < s["f"][1]), None)
    if ref is None:
        cand = [s for s in S if (s["f"][1] - s["f"][0]) / fps >= 2.0] or sorted(S, key=lambda s: s["f"][0] - s["f"][1])[:1]
        cand = sorted(cand, key=lambda s: path_stats(C, *s["base"])[0])
        ref = cand[int(0.85 * (len(cand) - 1))]
        print(f"reference segment auto-picked: #{ref['shot']}", flush=True)
    ref_std, ref_max = path_stats(C, *ref["base"])
    thr_std, thr_max = D_STAB_STD_X * ref_std, D_STAB_MAX_X * ref_max
    print(f"reference segment #{ref['shot']} f{ref['f']}: step std={ref_std:.2f} max={ref_max:.2f} out-px -> "
          f"stabilize if std>{thr_std:.2f} or max>{thr_max:.2f}", flush=True)
    T.update({"stab_ref_shot": ref["shot"], "stab_ref_std": r(ref_std, 3), "stab_ref_max": r(ref_max, 3),
              "stab_std_thr": r(thr_std, 3), "stab_max_thr": r(thr_max, 3), "stab_speed_cap_out_px": r(ref_max, 3)})

    # ---- stabilization. "before" = the path the older pipeline would have delivered for these frames (legacy plan.npz)
    #      when it covers the segment, else the re-planned baseline. Trigger: either path over the normal-segment threshold.
    OP = np.load(os.path.join(C.LG, "plan.npz")) if os.path.exists(os.path.join(C.LG, "plan.npz")) else None
    for s in S:
        f0, f1 = s["f"]
        cx, top, ch = s["base"]
        sb, mb = path_stats(C, cx, top, ch)
        s["jit_base"] = (sb, mb)
        s["jit_legacy"] = None
        if OP is not None and OP["keep"][f0:f1].all():
            s["jit_legacy"] = path_stats(C, OP["cx"][f0:f1], OP["top"][f0:f1], OP["ch"][f0:f1])
        s["jit_before"] = s["jit_legacy"] or s["jit_base"]
        s["fix"], s["plan"], s["jit_after"], s["stab"] = [], s["base"], s["jit_base"], None
        over = lambda t_: t_ is not None and (t_[0] > thr_std or t_[1] > thr_max)
        if f1 - f0 >= 9 and (over(s["jit_base"]) or over(s["jit_legacy"])):
            res = stabilize(C, box, f0, f1, ref_max)
            if res is None:
                continue
            b, pl, wl = res
            st = path_stats(C, *pl)
            ref_ = s["jit_before"]
            ok_ = st[0] <= ref_[0] and st[1] <= a.stab_accept_max * ref_[1]
            s["stab"] = {"win_frames": wl, "candidate_after": [r(st[0], 2), r(st[1], 2)], "accepted": bool(ok_),
                         "containment_base": containment(C, b, s["base"]), "containment_stab": containment(C, b, pl)}
            if ok_:
                s["plan"], s["jit_after"], s["fix"] = pl, st, ["stabilized"]
            else:
                s["fix"] = []
                s["stab"]["note"] = "not applied: candidate path not smoother (std) or max step > %.2fx before" % a.stab_accept_max

    # ---- old-shot mapping
    old = C.old
    for s in S:
        f0, f1 = s["f"]
        s["prev"] = [o["shot"] for o in old if o["f"][0] < f1 and o["f"][1] > f0]
    exact = {tuple(o["f"]): o for o in old}
    cut_set = set(C.cuts)

    # ---- per-segment measurements
    n_native = 0
    for s in S:
        f0, f1 = s["f"]
        dur = (f1 - f0) / fps
        s["dur"] = dur
        em = edge_metrics(C, box, f0, f1)
        s.update(em)
        cx, top, ch = s["plan"]
        z = C.OH / (ch * C.sc)
        s["zoom_med"], s["zoom_p10"], s["zoom_p90"] = float(np.median(z)), float(np.percentile(z, 10)), float(np.percentile(z, 90))
        o = exact.get((f0, f1))
        need_flow = (o is None) or (o["cam_flow_p95"] is not None and o["cam_flow_p95"] >= a.flow_recheck)
        need_sharp = o is None
        if need_flow or need_sharp:
            n_native += 1
            m = measure_native(C, box, f0, f1, cut_set, need_flow, need_sharp)
        else:
            m = {"flow_p95": None, "sharp_p5": None, "aniso": None}
        if need_flow:
            s["cam_flow_p95"], s["cam_flow_src"] = m["flow_p95"], "recomputed(cut-adjacent frames excluded)"
        else:
            s["cam_flow_p95"], s["cam_flow_src"] = o["cam_flow_p95"], "legacy(old p95 < %.0f: not affected)" % a.flow_recheck
        if need_sharp:
            s["sharp_p5"], s["aniso"], s["sharp_src"] = m["sharp_p5"], m["aniso"], "recomputed"
        else:
            s["sharp_p5"], s["aniso"], s["sharp_src"] = o["sharp_p5"], o["aniso"], "legacy(unchanged segment)"
    print(f"native measurement passes: {n_native}/{len(S)} segments", flush=True)

    # ---- whip-pan: delivered path STILL over BOTH thresholds (std and max step) AND output-domain frame visibly blurry
    n_whip_cand = 0
    for s in S:
        s["_whip"] = False
        s["out_cten"] = None
        sa, ma = s["jit_after"]
        if s["f"][1] - s["f"][0] >= 3 and (sa > thr_std and ma > thr_max):
            n_whip_cand += 1
            f0, f1 = s["f"]
            vals = []
            for p in (0.2, 0.5, 0.8):
                f = min(f0 + int(p * (f1 - f0)), f1 - 1)
                pl = tuple(x[f - f0] for x in s["plan"])
                vals.append(out_central_tenengrad(C, pl, f))
            s["out_cten"] = float(np.median(vals))
            s["_whip"] = s["out_cten"] < T["whip_out_cten"]
    print(f"whip-pan candidates (path over threshold after fix): {n_whip_cand}", flush=True)

    # ---- classify + overrides
    for s in S:
        s["reasons"], s["status"], s["primary"], s["tag"] = classify(C, s, T)
        s["override"] = None
        v = C.overrides.get(s["shot"])
        if v:
            s["override"] = v
            s["status"] = v
            s["reasons"] = list(s["reasons"]) if v == "ng" else s["reasons"]
            s["primary"] = "manual" if v == "ng" else None
            s["tag"] = {"ok": "ok", "sr": "sr:manual", "ng": "ng:manual"}[v]

    # ---- plan_v3 arrays
    keep = np.zeros(N, bool)
    sid = np.full(N, -1, np.int32)
    cx0, top0, ch0 = (np.full(N, np.nan) for _ in range(3))
    cx1, top1, ch1 = (np.full(N, np.nan) for _ in range(3))
    for s in S:
        f0, f1 = s["f"]
        keep[f0:f1] = True
        sid[f0:f1] = s["shot"]
        cx0[f0:f1], top0[f0:f1], ch0[f0:f1] = s["base"]
        cx1[f0:f1], top1[f0:f1], ch1[f0:f1] = s["plan"]
    vis = ~np.isnan(box[:, 0])
    plan_path = a.plan_out or os.path.join(C.W, "plan_v3.npz")
    save_npz_det(plan_path, keep=keep, vis=vis, cx=cx1, top=top1, ch=ch1, sid=sid,
                 cx_base=cx0, top_base=top0, ch_base=ch0, box=box)
    C.keep, C.sid, C.S, C.T, C.box, C.slog, C.plan_path = keep, sid, S, T, box, slog, plan_path
    C.thr_std, C.thr_max = thr_std, thr_max

    # ---- gaps
    gaps = gap_analysis(C, T)
    gaps = apply_time_overrides(C, gaps)
    C.gaps = gaps
    return C


def apply_time_overrides(C, gl):
    """--set START-END=ng:<reason>: carve the interval out of the gap pieces it overlaps (shots are never touched)."""
    fps = C.fps
    for ov in C.time_overrides:
        o0, o1 = int(round(ov["src"][0] * fps)), int(round(ov["src"][1] * fps))
        ov["f"] = [o0, o1]
        out, hit = [], 0
        for g in gl:
            g0, g1 = g["f"]
            a0, a1 = max(g0, o0), min(g1, o1)
            if a0 >= a1:
                out.append(g)
                continue
            hit += a1 - a0
            for (p0, p1, manual) in ((g0, a0, False), (a0, a1, True), (a1, g1, False)):
                if p0 >= p1:
                    continue
                p = {k: v for k, v in g.items() if k not in ("evidence", "near_threshold_candidates_not_judged")}
                p["f"] = [p0, p1]
                p["src"] = [r(p0 / fps, 3), r(p1 / fps, 3)]
                p["dur"] = r((p1 - p0) / fps, 3)
                ev = [x for x in g.get("evidence", []) if x["f"][0] < p1 and x["f"][1] > p0]
                nr = [x for x in g.get("near_threshold_candidates_not_judged", []) if x["f"][0] < p1 and x["f"][1] > p0]
                if manual:
                    p.update({"status": "ng", "reasons": [ov["reason"]], "primary": ov["reason"], "tag": "ng:" + ov["reason"],
                              "override": "manual", "evidence": ev})
                else:
                    p["evidence"] = ev
                if nr:
                    p["near_threshold_candidates_not_judged"] = nr
                out.append(p)
        assert hit > 0, f"--set interval {ov['spec']} overlaps no gap frames"
        ov["gap_frames_affected"] = hit
        gl = out
    for k, p in enumerate(gl):
        p["gap"] = k
    return gl


def gap_analysis(C, T):
    """gaps = frames outside every segment. Small-subject rule: a near-threshold identity track lasting >= 0.5 s
    whose close-up would need zoom >= sr_zoom marks that time span ng:low-res ("subject present but too small")."""
    N, fps = C.N, C.fps
    keep = C.keep
    D, sc = C.D, C.dscore
    subj = C.subject
    # runs of gap frames
    gruns = []
    f = 0
    while f < N:
        if not keep[f]:
            g = f
            while g < N and not keep[g]:
                g += 1
            gruns.append((f, g))
            f = g
        else:
            f += 1
    # candidate tracks (near threshold, in gaps, big enough to be 'present')
    ingap = ~keep[D[:, 0].astype(int)]
    h = D[:, 6] - D[:, 4]
    w_ = D[:, 5] - D[:, 3]
    valid = (C.track % 100000 >= 0) & (D[:, 2] >= 0)
    cand = np.where(ingap & valid & (sc >= T["near_score"]) & (h >= MIN_H * C.DH))[0]
    tracks = {}
    for i in cand:
        tracks.setdefault(int(C.track[i]), []).append(i)
    minrun = int(np.ceil(MIN_SEG_S * fps))
    evid = []
    for t, ii in sorted(tracks.items()):
        ii = np.array(ii)
        fr = D[ii, 0].astype(int)
        o = np.argsort(fr, kind="stable")
        ii, fr = ii[o], fr[o]
        cuts_ = np.where(np.diff(fr) > 5)[0] + 1
        for run in np.split(np.arange(len(fr)), cuts_):
            if len(run) < minrun:
                continue
            rr = ii[run]
            hh_, ww_ = np.median(h[rr]), np.median(w_[rr])
            c_h = max(hh_ / PERSON_FRAC, ww_ / 0.9 * 16 / 9)
            z_need = C.OH / (min(c_h, C.DH) * C.sc)
            evid.append({"track": t, "shot_id_old": t // 100000, "f": [int(fr[run[0]]), int(fr[run[-1]]) + 1],
                         "src": [r(fr[run[0]] / fps, 3), r((fr[run[-1]] + 1) / fps, 3)], "n": int(len(run)),
                         "score_med": r(np.median(sc[rr]), 2), "h_med_px": r(hh_, 1), "h_frac": r(hh_ / C.DH, 3),
                         "z_need": r(z_need, 2),
                         "low_res": bool(z_need >= T["sr_zoom"] and float(np.median(sc[rr])) >= T["lowres_score"]),
                         "why_not_low_res": (None if (z_need >= T["sr_zoom"] and float(np.median(sc[rr])) >= T["lowres_score"]) else
                                             ("close-up feasible: z_need < sr_zoom" if z_need < T["sr_zoom"] else
                                              "identity score below lowres_score (could be a robot/bystander)"))})
    lowres_frames = np.zeros(N, bool)
    for e in evid:
        if e["low_res"]:
            lowres_frames[e["f"][0]:e["f"][1]] = True
            # recording only (no classification effect): per-frame candidate box + the same smoothed 9:16 crop
            # path a shot would get, so a renderer can draw the box / cut a close-up without the work dir.
            fa, fb = e["f"]
            bx = np.full((N, 4), np.nan)
            for i in np.where(C.track == e["track"])[0]:
                f_ = int(D[i, 0])
                if fa <= f_ < fb and np.isnan(bx[f_, 0]):
                    bx[f_] = D[i, 3:7]
            _, (qx, qt, qh) = baseline_plan(C, bx, fa, fb)
            e["boxes"] = [None if np.isnan(row[0]) else [r(v, 1) for v in row] for row in bx[fa:fb]]
            e["crop"] = {"cx": [r(v, 2) for v in qx], "top": [r(v, 2) for v in qt], "ch": [r(v, 2) for v in qh]}
            e["box_frames_detected"] = int((~np.isnan(bx[fa:fb, 0])).sum())
    gl = []
    for g0, g1 in gruns:
        f = g0
        while f < g1:
            cur = bool(lowres_frames[f])
            e = f
            while e < g1 and bool(lowres_frames[e]) == cur:
                e += 1
            piece = {"f": [f, e], "src": [r(f / fps, 3), r(e / fps, 3)], "dur": r((e - f) / fps, 3)}
            if cur:
                piece.update({"status": "ng", "reasons": ["low-res"], "primary": "low-res", "tag": "ng:low-res",
                              "evidence": [x for x in evid if x["low_res"] and x["f"][0] < e and x["f"][1] > f]})
            else:
                piece.update({"status": "ng", "reasons": ["no-" + subj], "primary": "no-" + subj, "tag": "ng:no-" + subj,
                              "evidence": []})
                near = [x for x in evid if (not x["low_res"]) and x["f"][0] < e and x["f"][1] > f]
                if near:
                    piece["near_threshold_candidates_not_judged"] = near
            gl.append(piece)
            f = e
    for k, p in enumerate(gl):
        p["gap"] = k
    C.gap_evidence = evid
    return gl


# ============================================================ manifest
def build_manifest(C):
    a, T, fps = C.a, C.T, C.fps
    shots = []
    for s in C.S:
        f0, f1 = s["f"]
        jb, ja = s["jit_before"], s["jit_after"]
        shots.append({
            "shot": s["shot"], "prev_shots": s["prev"], "f": [f0, f1],
            "src": [r(f0 / fps, 3), r(f1 / fps, 3)], "dur": r(s["dur"], 3),
            "status": s["status"], "reasons": s["reasons"], "primary": s["primary"], "tag": s["tag"],
            "zoom_med": r(s["zoom_med"], 3), "zoom_p10": r(s["zoom_p10"], 3), "zoom_p90": r(s["zoom_p90"], 3),
            "cam_flow_p95": r(s["cam_flow_p95"], 2), "cam_flow_src": s["cam_flow_src"],
            "jitter_before": {"std": r(jb[0], 2), "max": r(jb[1], 2)},
            "jitter_after": {"std": r(ja[0], 2), "max": r(ja[1], 2)},
            "jitter_baseline_replan": {"std": r(s["jit_base"][0], 2), "max": r(s["jit_base"][1], 2)},
            "stab": s["stab"],
            "fix": s["fix"], "override": s["override"],
            "measure": {"side_ratio": r(s["side_ratio"], 3), "lost_ratio": r(s["lost_ratio"], 3),
                        "transitioned": s["transitioned"], "bottom_touch_ratio": r(s["bottom_touch_ratio"], 3),
                        "bottom_cut_ratio": r(s["bottom_cut_ratio"], 3), "aspect_med": r(s["aspect_med"], 2),
                        "sharp_p5": r(s["sharp_p5"], 1), "aniso": r(s["aniso"], 3), "sharp_src": s["sharp_src"],
                        "out_cten": r(s["out_cten"], 1)},
        })
    tot = {}
    for s in shots:
        tot[s["tag"]] = tot.get(s["tag"], 0.0) + s["dur"]
    for g in C.gaps:
        tot[g["tag"] + "(gap)"] = tot.get(g["tag"] + "(gap)", 0.0) + g["dur"]
    man = {"schema": SCHEMA,
           "rules": {"segmentation": "cut where the image shows a hard camera cut (scene-detector cut with MAD ratio >= hard_cut_ratio, or a probed "
                                     "frame when the subject box jumped); merge across detector cuts that are strobe/flash false alarms while the "
                                     "box stays continuous; <=4-frame box excursions that return are detection jitter and dropped",
                     "gates": "content (no-<subject>, no-<attribute>) > composition (out-of-frame) > camera (whip-pan) > image (motion-blur, "
                              "out-of-focus) > resolution (low-res; sr by zoom) > editing (too-short); primary = first failed gate",
                     "zoom": "z = output pixels / source pixels, per-segment median; ok z<ok_zoom <= sr z<sr_zoom <= ng:low-res"},
           "features": {"name": C.feat["name"], "expr": C.feat.get("expr"), "subject": C.subject, "attributes": C.attr},
           "source": {"file": os.path.basename(C.src), "width": C.SW, "height": C.SH, "fps": r(fps, 6), "frames": C.N,
                      "duration_s": r(C.N / fps, 3)},
           "output": {"width": C.OW, "height": C.OH, "det_scale": C.a.det_scale},
           "thresholds": T,
           "overrides": {"shots": {str(k): v for k, v in sorted(C.overrides.items())},
                         "intervals": [{"src": o["src"], "f": o["f"], "tag": "ng:" + o["reason"], "spec": o["spec"],
                                        "gap_frames_affected": o["gap_frames_affected"]} for o in C.time_overrides],
                         "set_arg": C.a.set},
           "segmentation_log": {"n_segments": len(shots), "glitch_frames_removed": C.slog["glitch_frames"],
                                "splits_box_jump_and_image_cut": C.slog["splits_box_jump_and_image_cut"], "splits_hard_cut_n": len(C.slog["splits_image_cut_box_continuous"]),
                                "merges_across_scene_cut": C.slog["merges"], "bridges": C.slog["bridges"]},
           "seconds_by_tag": {k: r(v, 3) for k, v in sorted(tot.items())},
           "shots": shots, "gaps": C.gaps, "small_subject_gap_evidence": C.gap_evidence}
    return man


# ============================================================ check images + reports


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--features", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ok-zoom", type=float, default=1.40)
    ap.add_argument("--sr-zoom", type=float, default=2.75)
    ap.add_argument("--set", default=None)
    ap.add_argument("--plan-out", default=None)
    ap.add_argument("--check-dir", default=None)
    ap.add_argument("--no-checks", action="store_true")
    ap.add_argument("--out-w", type=int, default=1080)
    ap.add_argument("--out-h", type=int, default=1920)
    ap.add_argument("--det-scale", type=float, default=None, help="detect.npz box coords = source * det_scale (default: <work>/meta.json, else 0.5)")
    ap.add_argument("--thr", type=float, default=None, help="identity score threshold (default: legacy plan.json thr, else 0.0)")
    ap.add_argument("--legacy-dir", default=None, help="dir holding the older pipeline's plan.json / shots_qc.json / plan.npz (optional; default: --work)")
    ap.add_argument("--aspect-lim", type=float, default=D_ASPECT_LIM)
    ap.add_argument("--whip-cten", type=float, default=D_WHIP_CTEN)
    ap.add_argument("--near-score", type=float, default=D_NEAR_SCORE, help="identity score floor for listing small/ambiguous gap candidates")
    ap.add_argument("--lowres-score", type=float, default=D_LOWRES_SCORE, help="identity score floor for declaring a gap span ng:low-res")
    ap.add_argument("--stab-med", type=int, default=15)
    ap.add_argument("--stab-env", type=int, default=3)
    ap.add_argument("--stab-fx", type=float, default=0.7)
    ap.add_argument("--stab-fy", type=float, default=0.9)
    ap.add_argument("--stab-lam", type=float, default=1e4)
    ap.add_argument("--stab-accept-max", type=float, default=1.1)
    ap.add_argument("--flow-recheck", type=float, default=8.0, help="recompute cam_flow when the legacy p95 >= this")
    ap.add_argument("--ref-frame", type=int, default=None, help="a frame inside the reference 'normal' segment (default: auto-pick)")
    a = ap.parse_args()
    C = analyze(a)
    man = build_manifest(C)
    with open(a.out, "w") as fh:
        json.dump(man, fh, indent=1, ensure_ascii=False, sort_keys=False)
        fh.write("\n")
    print(f"wrote {a.out}  shots={len(man['shots'])} gaps={len(man['gaps'])}", flush=True)
    if not a.no_checks:
        make_checks(C, man, a.check_dir or os.path.join(C.W, "v3_check"))


if __name__ == "__main__":
    main()
