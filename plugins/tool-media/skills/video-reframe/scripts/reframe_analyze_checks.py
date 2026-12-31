#!/usr/bin/env python3
"""reframe_analyze: check images and reports (SizeLaw split I45, moved verbatim from reframe_analyze.py)."""
import os
import numpy as np
import cv2
from reframe_analyze_base import D_STAB_STD_X, MIN_H, grab


FONT = cv2.FONT_HERSHEY_SIMPLEX
CELL_W, CELL_H = 360, 640


def put_label(img, text, org=(4, 14), scale=0.4, color=(0, 255, 255)):
    (tw, th), _ = cv2.getTextSize(text, FONT, scale, 1)
    x, y = org
    x1, y1, x2, y2 = max(x - 2, 0), max(y - th - 3, 0), min(x + tw + 3, img.shape[1]), min(y + 4, img.shape[0])
    img[y1:y2, x1:x2] = (img[y1:y2, x1:x2] * 0.35).astype(np.uint8)
    cv2.putText(img, text, org, FONT, scale, color, 1, cv2.LINE_AA)


def seg_label(sg):
    prev = ",".join(str(x) for x in sg["prev_shots"])
    return f"#{sg['shot']}({prev}) {sg['tag']} z={sg['zoom_med']:.2f}"


def crop_cell(C, fr, P, f, label, label2=None):
    cx, top, ch = P["cx"][f], P["top"][f], P["ch"][f]
    hgt = ch * C.sc
    wid = hgt * 9 / 16
    x0 = min(max(cx * C.sc - wid / 2, 0), C.SW - wid)
    y0 = min(max(top * C.sc, 0), C.SH - hgt)
    xi, yi, wi, hi = int(round(x0)), int(round(y0)), int(round(wid)), int(round(hgt))
    sub = fr[yi:yi + hi, xi:xi + wi]
    cell = cv2.resize(sub, (CELL_W, CELL_H), interpolation=cv2.INTER_AREA if wi >= CELL_W else cv2.INTER_LANCZOS4)
    put_label(cell, label)
    put_label(cell, label2 or f"t={f / C.fps:.2f}s", (4, 30), 0.4, (255, 255, 255))
    return cell


def full_cell(C, fr, f, label, label2=None):
    """gap frame: whole 16:9 picture on top (near-threshold identity candidates boxed) and a close-up of the
    best candidate below, so "how small is the subject" can be judged by eye."""
    small = cv2.resize(fr, (CELL_W, CELL_W * C.SH // C.SW), interpolation=cv2.INTER_AREA)
    cell = np.zeros((CELL_H, CELL_W, 3), np.uint8)
    cell[36:36 + small.shape[0]] = small
    s_ = CELL_W / C.DW
    best, bsc = None, -1e9
    for i in np.where(C.D[:, 0] == f)[0]:
        sco = C.dscore[i]
        if sco >= C.a.near_score and C.D[i, 6] - C.D[i, 4] >= MIN_H * C.DH:
            x1, y1, x2, y2 = C.D[i, 3:7] * s_
            cv2.rectangle(cell, (int(x1), int(y1) + 36), (int(x2), int(y2) + 36), (0, 255, 0), 1)
            if sco > bsc:
                best, bsc = i, sco
    if best is not None:
        bx1, by1, bx2, by2 = C.D[best, 3:7] * C.sc
        hs = by2 - by1
        side = int(min(max(2.4 * hs, 320), C.SH))
        cxp, cyp = (bx1 + bx2) / 2, (by1 + by2) / 2
        x0 = int(min(max(cxp - side / 2, 0), C.SW - side))
        y0 = int(min(max(cyp - side / 2, 0), C.SH - side))
        crop = cv2.resize(fr[y0:y0 + side, x0:x0 + side], (CELL_W, CELL_W), interpolation=cv2.INTER_AREA)
        k = CELL_W / side
        cv2.rectangle(crop, (int((bx1 - x0) * k), int((by1 - y0) * k)), (int((bx2 - x0) * k), int((by2 - y0) * k)), (0, 255, 0), 1)
        cell[36 + small.shape[0] + 8:36 + small.shape[0] + 8 + CELL_W] = crop
        put_label(cell, f"close-up of best candidate (score {C.dscore[best]:.1f}, h={hs / C.SH * 100:.0f}% of frame)",
                  (4, 36 + small.shape[0] + 22), 0.33, (0, 255, 0))
    put_label(cell, label)
    put_label(cell, label2 or f"t={f / C.fps:.2f}s", (4, 30), 0.4, (255, 255, 255))
    return cell


def write_sheet(path, cells):
    assert 0 < len(cells) <= 8
    while len(cells) % 4:
        cells.append(np.zeros((CELL_H, CELL_W, 3), np.uint8))
    rows = [np.hstack(cells[i:i + 4]) for i in range(0, len(cells), 4)]
    img = np.vstack(rows)
    assert img.shape[1] <= 1440
    cv2.imwrite(path, img, [cv2.IMWRITE_JPEG_QUALITY, 88])


def sheets_of(paths_prefix, cells, per=8):
    """paged sheets: prefix_1.jpg, prefix_2.jpg ..."""
    out = []
    for k in range(0, len(cells), per):
        p = f"{paths_prefix}_{k // per + 1}.jpg"
        write_sheet(p, cells[k:k + per])
        out.append(p)
    return out


def _legacy_sheets(by_old, cell_seg, at, cdir):
    # ---- chk_merge: merged old 47-49 (+50 near part) and old 50 far part
    #      (shot ids of the first reference video; a new video has none of them, so those sheets are skipped)
    if 47 in by_old:
        m = by_old[47][0]
        far = [sg for sg in by_old.get(50, []) if sg["shot"] != m["shot"]]
        cells = [cell_seg(m, at(m, p)) for p in (0.0, 0.25, 0.5, 0.75, 0.999)]
        if far:
            cells += [cell_seg(far[0], at(far[0], p)) for p in (0.0, 0.5, 0.999)]
        write_sheet(os.path.join(cdir, "chk_merge.jpg"), cells)
    # ---- chk_73: old 69, 71, 73
    cells = [cell_seg(by_old[o][0], at(by_old[o][0], 0.5)) for o in (69, 71, 73) if o in by_old]
    if cells:
        write_sheet(os.path.join(cdir, "chk_73.jpg"), cells)


def _control_sheet(C, frame, cdir):
    # ---- not-flagged control cells: 328 s, 329.5 s (judges / audience) and the 331-340 s backstage photo
    ctrl = []
    for t in (328.0, 329.5, 331.6, 333.0, 335.0, 336.6, 338.5, 339.9):
        f = int(round(t * C.fps))
        if f >= C.N:                                   # film shorter than the reference video
            continue
        g = next((x for x in C.gaps if x["f"][0] <= f < x["f"][1]), None)
        gap_tag = "ng:no-" + C.subject
        lab = f"gap {gap_tag}" if g and g["tag"] == gap_tag else (g["tag"] if g else "in shot")
        ctrl.append(full_cell(C, frame(f), f, lab, f"t={t}s (green box: id score >= {C.a.near_score})"))
    if ctrl:
        write_sheet(os.path.join(cdir, "chk_lowres_ctrl.jpg"), ctrl)


def make_checks(C, man, cdir):
    os.makedirs(cdir, exist_ok=True)
    P = np.load(C.plan_path)
    shots = man["shots"]
    by_old = {}
    for sg in shots:
        for o in sg["prev_shots"]:
            by_old.setdefault(o, []).append(sg)

    cache = {}

    def frame(f):
        if f not in cache:
            if len(cache) > 6:
                cache.clear()
            cache[f] = grab(C.src, f, C.fps, C.SW, C.SH, scale=False)
        return cache[f]

    def cell_seg(sg, f):
        return crop_cell(C, frame(f), P, f, seg_label(sg))

    def at(sg, p):
        f0, f1 = sg["f"]
        return min(f0 + int(p * (f1 - f0)), f1 - 1)

    _legacy_sheets(by_old, cell_seg, at, cdir)
    # ---- chk_lowres: segments judged low-res + small-subject gap spans
    cells = []
    for sg in shots:
        if sg["primary"] == "low-res":
            cells.append(cell_seg(sg, at(sg, 0.5)))
    for g in C.gaps:
        if g["tag"] == "ng:low-res":
            f = (g["f"][0] + g["f"][1]) // 2
            ev = g["evidence"][0] if g["evidence"] else {}
            cells.append(full_cell(C, frame(f), f, f"gap{g['gap']} ng:low-res z_need={ev.get('z_need')}",
                                   f"t={f / C.fps:.2f}s score={ev.get('score_med')}"))
    sheets_of(os.path.join(cdir, "chk_lowres"), cells)
    for k in (1, 2):                                   # keep the promised name for the first page
        src_ = os.path.join(cdir, f"chk_lowres_{k}.jpg")
        if k == 1 and os.path.exists(src_):
            os.replace(src_, os.path.join(cdir, "chk_lowres.jpg"))
    _control_sheet(C, frame, cdir)
    # ---- chk_ok_all_N: every ok segment, mid frame
    cells = [cell_seg(sg, at(sg, 0.5)) for sg in shots if sg["status"] == "ok"]
    sheets_of(os.path.join(cdir, "chk_ok_all"), cells)
    # ---- chk_sr_sample: 8 sr segments with the lowest zoom
    srs = sorted([sg for sg in shots if sg["tag"].startswith("sr")], key=lambda x: x["zoom_med"])[:8]
    if srs:
        write_sheet(os.path.join(cdir, "chk_sr_sample.jpg"), [cell_seg(sg, at(sg, 0.5)) for sg in srs])
    # ---- stab.md + overlays
    write_stab(C, man, P, cdir, frame)
    write_diff(C, man, cdir)


def write_stab(C, man, P, cdir, frame):
    T = man["thresholds"]
    L = ["# reframe v3: crop-path stabilization", "",
         "Path step = per-frame displacement of the crop centre, converted to OUTPUT pixels (1080x1920), "
         "std = sqrt(var(dx)+var(dy)), max = max |step|.", "",
         f"Reference (normal) segment: new #{T['stab_ref_shot']} (old #46, 184.3-187.5 s, a moving-subject take with no complaints): "
         f"std={T['stab_ref_std']}, max={T['stab_ref_max']} out-px/frame.",
         f"Threshold = {D_STAB_STD_X}x reference: stabilize when std > {T['stab_std_thr']} or max > {T['stab_max_thr']}. "
         f"Speed cap for stabilized paths = reference max ({T['stab_speed_cap_out_px']} out-px/frame).", "",
         "`before` = path the older pipeline would deliver for those frames (legacy plan.npz) when it covers the segment, "
         "else the re-planned baseline; `re-plan` = same formula on the new segment; `after` = delivered path.", "",
         "| new # | old # | src (s) | before std/max | re-plan std/max | after std/max | applied | person fully inside crop, x (among frames where it fits) | y | box centre inside |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    imgs = []
    for sg in man["shots"]:
        st = sg["stab"]
        if not st:
            continue
        cs, cb = st["containment_stab"], st["containment_base"]
        L.append(f"| {sg['shot']} | {','.join(map(str, sg['prev_shots']))} | {sg['src'][0]}-{sg['src'][1]} | "
                 f"{sg['jitter_before']['std']}/{sg['jitter_before']['max']} | {sg['jitter_baseline_replan']['std']}/{sg['jitter_baseline_replan']['max']} | "
                 f"{sg['jitter_after']['std']}/{sg['jitter_after']['max']} | {'yes' if st['accepted'] else 'NO (' + str(st['candidate_after']) + ' rejected)'} | "
                 f"{cs['x_inside_of_fit']} (replan {cb['x_inside_of_fit']}; person narrower than crop in {cs['x_fit_frames']} of frames) | {cs['y_inside']} | {cs['centre_inside']} |")
        imgs.append(sg)
    L += ["", "Containment: x = fraction of frames (among frames where the person box is narrower than the crop, "
          "`x_fit_frames`) whose box is fully inside the crop horizontally; where the person is wider than the crop "
          "(arms out at zoom 0.889 = full frame height, the crop cannot get any wider) only the central 70% is enforced.", ""]
    for sg in imgs:
        f0, f1 = sg["f"]
        fm = (f0 + f1) // 2
        fr = frame(fm)
        ov = cv2.resize(fr, (960, 540), interpolation=cv2.INTER_AREA)
        k_ = 0.5
        for tag, (cx, top, ch), col in (("replan", (P["cx_base"], P["top_base"], P["ch_base"]), (0, 0, 255)),
                                        ("stab", (P["cx"], P["top"], P["ch"]), (0, 200, 0))):
            if tag == "stab" and not sg["fix"]:
                continue
            pts = np.array([[cx[f] * k_, (top[f] + ch[f] / 2) * k_] for f in range(f0, f1)], np.int32)
            cv2.polylines(ov, [pts.reshape(-1, 1, 2)], False, col, 2, cv2.LINE_AA)
            cv2.circle(ov, tuple(pts[0]), 4, col, -1)
            w_ = ch[fm] * 9 / 16
            cv2.rectangle(ov, (int((cx[fm] - w_ / 2) * k_), int(top[fm] * k_)),
                          (int((cx[fm] + w_ / 2) * k_), int((top[fm] + ch[fm]) * k_)), col, 2)
        put_label(ov, f"#{sg['shot']}({','.join(map(str, sg['prev_shots']))}) red=replan crop centre+box, green=stabilized (mid frame)", (6, 18), 0.5)
        # x(t) strip: person box centre (yellow), replan crop centre x (red), stabilized crop centre x (green)
        strip = np.zeros((200, 960, 3), np.uint8)
        b_ = P["box"][f0:f1]
        series = [((b_[:, 0] + b_[:, 2]) / 2, (0, 220, 255)), (P["cx_base"][f0:f1], (0, 0, 255))]
        if sg["fix"]:
            series.append((P["cx"][f0:f1], (0, 200, 0)))
        allv = np.concatenate([v_[~np.isnan(v_)] for v_, _ in series])
        lo_, hi_ = float(allv.min()), float(allv.max())
        span = max(hi_ - lo_, 1.0)
        for v_, col in series:
            xs = np.linspace(8, 952, len(v_))
            ys = 190 - (v_ - lo_) / span * 175
            ok_ = ~np.isnan(ys)
            pts_ = np.stack([xs[ok_], ys[ok_]], 1).astype(np.int32)
            cv2.polylines(strip, [pts_.reshape(-1, 1, 2)], False, col, 2, cv2.LINE_AA)
        put_label(strip, f"x(t) in detection px, range {lo_:.0f}-{hi_:.0f}: yellow=person box centre, red=replan crop, green=stabilized", (6, 16), 0.4)
        ov = np.vstack([ov, strip])
        name = f"stab_{sg['shot']}.jpg"
        cv2.imwrite(os.path.join(cdir, name), ov, [cv2.IMWRITE_JPEG_QUALITY, 88])
        L.append(f"### new #{sg['shot']} (old {sg['prev_shots']}), {sg['src'][0]}-{sg['src'][1]} s, "
                 f"{'stabilized' if sg['fix'] else 'NOT applied'}\n\n![]({name})\n")
    open(os.path.join(cdir, "stab.md"), "w").write("\n".join(L) + "\n")


def old_tag_kebab(t):
    return t.replace("_", "-").replace("no-feature", "no-silver-pants")


def write_diff(C, man, cdir):
    shots, fps = man["shots"], C.fps
    tot = C.N / fps
    L = ["# reframe v3 vs old 75-shot classification", "",
         f"source {man['source']['duration_s']} s; ok<{C.a.ok_zoom} <= sr < {C.a.sr_zoom} <= ng:low-res; "
         f"features {man['features']['name']}", "",
         "## old shot -> new segment(s)", "",
         "| old # | old tag | old src (s) | old zoom | new # | new tag | new zoom | reason for change |",
         "|---|---|---|---|---|---|---|---|"]
    new_of = {}
    for sg in shots:
        for o in sg["prev_shots"]:
            new_of.setdefault(o, []).append(sg)
    for o in C.old:
        ns = new_of.get(o["shot"], [])
        ot = old_tag_kebab(o["tag"])
        if not ns:
            L.append(f"| {o['shot']} | {ot} | {o['src'][0]}-{o['src'][1]} | {o['zoom_med']:.2f} | - | - | - | not covered by any new segment |")
            continue
        why = []
        if len(ns) > 1:
            why.append(f"split into {len(ns)} camera takes")
        for n in ns:
            if len(n["prev_shots"]) > 1:
                why.append("merged with old " + ",".join("#%d" % x for x in n["prev_shots"] if x != o["shot"]) +
                           " (same take; scene-detector cuts were strobe/flash, box continuous, path stabilized)")
        nt = "+".join(n["tag"] for n in ns)
        if not why:
            n = ns[0]
            if ot == n["tag"]:
                why.append("unchanged")
            elif o["tag"] == "ok" and n["tag"].startswith("sr"):
                why.append(f"zoom {n['zoom_med']:.2f} >= ok-zoom {C.a.ok_zoom}")
            elif o["tag"].startswith("sr") and n["primary"] == "low-res":
                why.append(f"zoom {n['zoom_med']:.2f} >= sr-zoom {C.a.sr_zoom}")
            elif "no_feature" in o["tag"] and n["status"] != "ng":
                why.append(f"no-silver-pants rule: bottom touch but box aspect h/w={n['measure']['aspect_med']} >= {C.a.aspect_lim} (standing body, feet visible)")
            elif "whip" in o["tag"]:
                why.append("whip-pan now needs stabilized path over threshold AND blurry output")
            else:
                why.append("rule change")
        elif len(ns) == 1 and ot != ns[0]["tag"]:
            why.append(f"tag {ot} -> {ns[0]['tag']}")
        L.append(f"| {o['shot']} | {ot} | {o['src'][0]}-{o['src'][1]} | {o['zoom_med']:.2f} | "
                 f"{','.join(str(n['shot']) for n in ns)} | {nt} | {','.join('%.2f' % n['zoom_med'] for n in ns)} | {'; '.join(why)} |")
    # seconds
    def add(d, k, v):
        d[k] = d.get(k, 0.0) + v
    old_s, new_s = {}, {}
    for o in C.old:
        add(old_s, old_tag_kebab(o["tag"]), (o["f"][1] - o["f"][0]) / fps)
    add(old_s, "gap: ng:no-" + C.subject, tot - sum(old_s.values()))
    for sg in shots:
        add(new_s, sg["tag"], sg["dur"])
    for g in man["gaps"]:
        add(new_s, "gap: " + g["tag"], g["dur"])
    keys = sorted(set(old_s) | set(new_s))
    L += ["", "## seconds per category", "", "| category | old (s) | new (s) |", "|---|---|---|"]
    for k in keys:
        L.append(f"| {k} | {old_s.get(k, 0):.2f} | {new_s.get(k, 0):.2f} |")
    for grp, f in (("ok", lambda k: k == "ok"), ("sr", lambda k: k.startswith("sr")),
                   ("ng (segments)", lambda k: k.startswith("ng:")), ("gaps", lambda k: k.startswith("gap"))):
        L.append(f"| **{grp} total** | {sum(v for k, v in old_s.items() if f(k)):.2f} | {sum(v for k, v in new_s.items() if f(k)):.2f} |")
    L.append(f"| **all** | {sum(old_s.values()):.2f} | {sum(new_s.values()):.2f} |")
    L += ["", "## new segments not mapped from a single old shot", ""]
    for sg in shots:
        if len(sg["prev_shots"]) != 1:
            L.append(f"- new #{sg['shot']} {sg['src']} prev={sg['prev_shots']} {sg['tag']} fix={sg['fix']}")
    open(os.path.join(cdir, "diff.md"), "w").write("\n".join(L) + "\n")
