#!/usr/bin/env python3
"""reframe_render.py -- render stage of the "track the subject, crop to 9:16" pipeline (replaces split.py).

Turns an accepted analysis (shots_v3.json = reframe-manifest/3, plan_v3.npz) into a FEATURE-SET folder:

  <out-root or source dir>/<source stem>/<nnn>-<features.name>.v<K>/   (highest K = newest; see resolve_fs_dir)
      review.mp4                every shot (ok + sr + ng) in source order, vertical, labels burned in
      ok.mp4 sr.mp4             one class each (labels burned in)
      ng.<primary>.mp4          one file per ng reason that occurs
                                  - shot-type reasons: vertical, labels burned in
                                  - gap-type reasons (no crop box; e.g. no-<subject>, crowded): WIDE full frame
                                  - low-res gaps (dancer tiny in a wide shot): vertical close-up cut from the
                                    per-frame candidate box recorded in the manifest, merged into ng.low-res.mp4
                                    (fallback when the manifest has no box path: wide ng.low-res.wide.mp4)
      _data/plan.npz            copy of the crop plan (assemble.py re-renders from it; old dirs: plan.npz)
      manifest.json             full input manifest + per-segment file / file_in / bucket_file / bucket_file_in,
                                per-file totals, render_version, input sha1s (idempotence key)

usage: reframe_render.py --manifest shots_v3.json --plan plan_v3.npz --src VIDEO [--out-root DIR] [--force]

The rendering core (render_multi / render_single / item builders) is imported by assemble.py.
Geometry and fps come from ffprobe and the manifest; nothing is specific to one video.
CPU only (libx264), nice 10, at most MAX_ENC concurrent encoders.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys
from fractions import Fraction

import cv2
import numpy as np

RENDER_VERSION = "reframe-render-v2"
AR = 48000            # audio sample rate of the python-built PCM path
FADE_MS = 15          # fade in/out at both edges of every segment
MAX_ENC = 5           # concurrent encoder processes (hard limit 7; 5 keeps MemAvailable > 4 GB: each libx264 ~1.2 GB)
MIN_AVAIL_GB = 4.0    # stop when MemAvailable drops below this

FONT = cv2.FONT_HERSHEY_SIMPLEX
FONT_SCALE = 2.1      # tuned on a 1080-short-side canvas; scaled by short side / 1080
FONT_THICK = 3
MARGIN = 40
LINE_GAP = 16
PAD = 18


# ------------------------------------------------------------------ small utils
def sha1_of(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def fmt_t(s):
    m, sec = divmod(s, 60)
    return f"{int(m):02d}:{sec:05.2f}"


def mem_avail_gb():
    with open("/proc/meminfo") as f:
        for ln in f:
            if ln.startswith("MemAvailable:"):
                return int(ln.split()[1]) / 1048576
    return 99.0


def mem_guard(where):
    g = mem_avail_gb()
    if g < MIN_AVAIL_GB:
        raise SystemExit(f"STOP: MemAvailable {g:.1f} GB < {MIN_AVAIL_GB} GB at {where}; lower concurrency and rerun")
    return g


class Geom:
    """source + output geometry. sc converts plan (detection) coords to source pixels."""
    def __init__(self, src, man):
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=width,height,avg_frame_rate,nb_frames", "-of", "json", src],
                             capture_output=True, text=True, check=True).stdout
        s = json.loads(out)["streams"][0]
        self.SW, self.SH = int(s["width"]), int(s["height"])
        self.fps = Fraction(s["avg_frame_rate"])
        self.fps_str = s["avg_frame_rate"]
        self.nb = int(s["nb_frames"]) if str(s.get("nb_frames", "")).isdigit() else None
        self.OW, self.OH = int(man["output"]["width"]), int(man["output"]["height"])
        ds = man["output"].get("det_scale")
        if ds is None:
            raise SystemExit("manifest.output.det_scale missing: rerun reframe_analyze.py (current version records it)")
        self.sc = 1.0 / float(ds)
        if abs(self.SW - man["source"]["width"]) > 0 or abs(self.SH - man["source"]["height"]) > 0:
            raise SystemExit(f"source geometry {self.SW}x{self.SH} != manifest {man['source']['width']}x{man['source']['height']}")

    def canvas(self, mode):
        return (self.OW, self.OH) if mode == "crop" else (self.OH, self.OW)   # wide = vertical canvas rotated


# ------------------------------------------------------------------ crop arrays
def build_crop_arrays(man, plan):
    """per-frame (cx, top, ch) in plan coords: shots from the plan, low-res gap close-ups from the manifest."""
    cx, top, ch = (np.array(plan[k], dtype=float).copy() for k in ("cx", "top", "ch"))
    for e in man.get("small_subject_gap_evidence", []):
        c = e.get("crop")
        if e.get("low_res") and c:
            f0, f1 = e["f"]
            cx[f0:f1], top[f0:f1], ch[f0:f1] = c["cx"], c["top"], c["ch"]
    return cx, top, ch


def crop_frame(frame, cx, top, ch, f, g):
    hgt = ch[f] * g.sc
    wid = hgt * g.OW / g.OH
    x0 = min(max(cx[f] * g.sc - wid / 2, 0), g.SW - wid)
    y0 = min(max(top[f] * g.sc, 0), g.SH - hgt)
    s = g.OW / wid
    M = np.float32([[s, 0, -x0 * s], [0, s, -y0 * s]])
    return cv2.warpAffine(frame, M, (g.OW, g.OH), flags=cv2.INTER_LANCZOS4 if s > 1 else cv2.INTER_AREA,
                          borderMode=cv2.BORDER_REPLICATE)


def wide_frame(frame, g):
    """whole source frame scaled to fit the wide canvas (OH x OW); black padding only if aspect differs."""
    cw, chh = g.canvas("wide")
    if (g.SW, g.SH) == (cw, chh):
        return frame.copy()
    k = min(cw / g.SW, chh / g.SH)
    w, h = int(round(g.SW * k / 2)) * 2, int(round(g.SH * k / 2)) * 2
    small = cv2.resize(frame, (w, h), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LANCZOS4)
    canvas = np.zeros((chh, cw, 3), np.uint8)
    y, x = (chh - h) // 2, (cw - w) // 2
    canvas[y:y + h, x:x + w] = small
    return canvas


def burn(img, lines):
    """white text on a semi-transparent black box, top-left safe margin, one row per line (never overlapping)."""
    lines = [l for l in lines if l]
    if not lines:
        return
    k = min(img.shape[0], img.shape[1]) / 1080.0
    fs, th, mg, lg, pd = FONT_SCALE * k, max(1, int(round(FONT_THICK * k))), int(MARGIN * k), int(LINE_GAP * k), int(PAD * k)
    sizes = [cv2.getTextSize(l, FONT, fs, th)[0] for l in lines]
    line_h = max(h for _, h in sizes)
    row = line_h + lg
    x0, y0 = mg - pd, mg - pd
    x1 = min(x0 + max(w for w, _ in sizes) + 2 * pd, img.shape[1])
    y1 = min(y0 + len(lines) * row + pd, img.shape[0])
    roi = img[y0:y1, x0:x1]
    roi[:] = (roi * 0.45).astype(np.uint8)            # 55 % black over the box only
    for i, line in enumerate(lines):
        cv2.putText(img, line, (mg, mg + line_h + i * row), FONT, fs, (255, 255, 255), th, cv2.LINE_AA)


def make_image(frame, item, f, g, arrays, with_labels):
    if item["mode"] == "crop":
        img = crop_frame(frame, *arrays, f, g)
    else:
        img = wide_frame(frame, g)
    if with_labels:
        lines = list(item.get("lines") or [])
        if item.get("tc"):
            lines.append(fmt_t(float(f / g.fps)))
        burn(img, lines)
    return img


# ------------------------------------------------------------------ audio
def load_audio(src):
    cmd = ["nice", "-n", "10", "ffmpeg", "-v", "error", "-i", src, "-vn", "-ar", str(AR), "-ac", "2", "-f", "s16le", "-"]
    out = subprocess.run(cmd, stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(out, np.int16).reshape(-1, 2)


def fade_slice(audio, f0, f1, fps):
    s0 = int(round(f0 * AR / fps))
    n = int(round((f1 - f0) * AR / fps))
    seg = audio[s0:min(s0 + n, len(audio))].astype(np.float32).copy()
    if len(seg) < n:                                    # source audio shorter than video: pad with silence
        seg = np.concatenate([seg, np.zeros((n - len(seg), 2), np.float32)])
    fl = min(int(round(AR * FADE_MS / 1000)), n // 2)
    if fl > 0:
        ramp = np.linspace(0.0, 1.0, fl, dtype=np.float32)[:, None]
        seg[:fl] *= ramp
        seg[-fl:] *= ramp[::-1]
    return np.clip(seg, -32768, 32767).astype(np.int16)


def mux_audio(tmp_video, audio_arr, final_path):
    p = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-v", "error", "-y", "-i", tmp_video,
                          "-f", "s16le", "-ar", str(AR), "-ac", "2", "-i", "-",
                          "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                          "-movflags", "+faststart", final_path], stdin=subprocess.PIPE)
    p.stdin.write(audio_arr.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit(f"audio mux failed for {final_path}")
    os.remove(tmp_video)


def finish(path, tmp, items, audio, g):
    parts = [fade_slice(audio, it["f"][0], it["f"][1], g.fps) for it in items]
    arr = np.concatenate(parts, axis=0) if parts else np.zeros((0, 2), np.int16)
    mux_audio(tmp, arr, path)


# ------------------------------------------------------------------ encoding / decoding
class Enc:
    def __init__(self, path, size, g):
        self.path, self.tmp, self.n = path, path + ".video.mp4", 0
        self.p = subprocess.Popen(
            ["nice", "-n", "10", "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
             "-s", f"{size[0]}x{size[1]}", "-r", g.fps_str, "-i", "-",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-threads", "4", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", self.tmp], stdin=subprocess.PIPE)

    def write(self, img):
        self.p.stdin.write(img.tobytes())
        self.n += 1

    def close(self):
        self.p.stdin.close()
        if self.p.wait() != 0:
            raise SystemExit(f"video encode failed for {self.path}")
        return self.tmp


def read_frames(src, f0, n, g):
    """CPU decode, frame-exact seek, yields (frame index, BGR frame)."""
    cmd = ["nice", "-n", "10", "ffmpeg", "-v", "error"]
    if f0 > 0:
        cmd += ["-ss", f"{float((f0 - Fraction(1, 2)) / g.fps):.6f}"]
    cmd += ["-i", src, "-fps_mode", "passthrough", "-an", "-frames:v", str(n), "-pix_fmt", "bgr24", "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=10 ** 8)
    size = g.SW * g.SH * 3
    try:
        for k in range(n):
            buf = p.stdout.read(size)
            if len(buf) < size:
                raise SystemExit(f"decoder ended early at frame {f0 + k} (wanted {f0 + n})")
            yield f0 + k, np.frombuffer(buf, np.uint8).reshape(g.SH, g.SW, 3)
    finally:
        p.kill()
        p.wait()


def render_multi(src, g, arrays, outputs, audio, with_labels=True, log=print):
    """outputs: [{"path", "mode", "items":[item,...]}]; each item {"f":[f0,f1],"mode","lines","tc"}.
    Items inside one output must be in source-time order. One sequential decode pass per group of <= MAX_ENC outputs
    (a frame is cropped/burned once even when several outputs want it). Returns {path: frames written}."""
    done = {}
    for i in range(0, len(outputs), MAX_ENC):
        chunk = outputs[i:i + MAX_ENC]
        by_frame = {}
        for oi, o in enumerate(chunk):
            last = -1
            for it in o["items"]:
                assert it["f"][0] >= last, f"{o['path']}: items not in source order"
                last = it["f"][1]
                assert it["mode"] == o["mode"], f"{o['path']}: mixed orientations"
                for f in range(*it["f"]):
                    by_frame.setdefault(f, []).append((oi, it))
        if not by_frame:
            continue
        fmin, fmax = min(by_frame), max(by_frame)
        encs = [Enc(o["path"], g.canvas(o["mode"]), g) for o in chunk]
        mem = mem_guard("chunk start")
        log(f"render: pass {i // MAX_ENC + 1}: {len(chunk)} encoders, frames {fmin}-{fmax}, avail {mem:.1f} GB")
        cache = (None, None)
        for f, frame in read_frames(src, fmin, fmax - fmin + 1, g):
            todo = by_frame.get(f)
            if not todo:
                continue
            cache_key = {}
            for oi, it in todo:
                k = id(it)
                if k not in cache_key:
                    cache_key[k] = make_image(frame, it, f, g, arrays, with_labels)
                encs[oi].write(cache_key[k])
            if f % 1500 == 0:
                log(f"render: frame {f}/{fmax}  avail {mem_guard('render'):.1f} GB")
        for e, o in zip(encs, chunk):
            tmp = e.close()
            finish(o["path"], tmp, o["items"], audio, g)
            done[o["path"]] = e.n
            log(f"render: {os.path.basename(o['path'])} <- {e.n} frames ({float(e.n / g.fps):.2f}s)")
    return done


def render_single(src, g, arrays, path, items, audio, with_labels=False, log=print):
    """one output, items in ANY order (used by assemble.py): per-item seek decode, one encoder."""
    modes = {it["mode"] for it in items}
    assert len(modes) == 1, "mixed orientations"
    enc = Enc(path, g.canvas(modes.pop()), g)
    mem_guard("assemble start")
    for n, it in enumerate(items):
        for f, frame in read_frames(src, it["f"][0], it["f"][1] - it["f"][0], g):
            enc.write(make_image(frame, it, f, g, arrays, with_labels))
        log(f"render: item {n + 1}/{len(items)} frames {it['f'][0]}-{it['f'][1]}")
    tmp = enc.close()
    finish(path, tmp, items, audio, g)
    return enc.n


# ------------------------------------------------------------------ manifest -> items
def gap_mode(man, gp):
    """low-res gap: vertical close-up when every frame has a recorded crop path, else wide."""
    if gp.get("primary") != "low-res":
        return "wide"
    f0, f1 = gp["f"]
    cov = np.zeros(f1 - f0, bool)
    for e in man.get("small_subject_gap_evidence", []):
        if e.get("low_res") and e.get("crop"):
            a, b = max(f0, e["f"][0]), min(f1, e["f"][1])
            if a < b:
                cov[a - f0:b - f0] = True
    return "crop" if cov.all() else "wide"


def gap_bucket(gp, mode):
    if gp["primary"] == "low-res":
        return "ng.low-res.mp4" if mode == "crop" else "ng.low-res.wide.mp4"
    return f"ng.{gp['primary']}.mp4"


def shot_bucket(s):
    return "ok.mp4" if s["status"] == "ok" else ("sr.mp4" if s["status"] == "sr" else f"ng.{s['primary']}.mp4")


def shot_lines(s):
    lines = [f"#{s['shot']} {s['tag']}"]
    if s["status"] == "sr" or (s["status"] == "ng" and "low-res" in (s.get("reasons") or [])):
        lines.append(f"x{s['zoom_med']:.2f}")
    if "stabilized" in (s.get("fix") or []):
        lines.append("stabilized")
    if s["status"] == "ng" and len(s.get("reasons") or []) > 1:
        lines.append("+".join(s["reasons"]))
    return lines


def gap_lines(man, gp, mode, g):
    lines = [f"#gap{gp['gap']} {gp['tag']}"]
    if mode == "crop":
        ev = [e["z_need"] for e in gp.get("evidence", []) if e.get("z_need")]
        if ev:
            lines.append(f"x{float(np.median(ev)):.2f}")
    return lines


def build_items(man, g):
    """every shot and gap as a render item (source order)."""
    items = []
    for s in man["shots"]:
        items.append({"kind": "shot", "id": s["shot"], "f": s["f"], "mode": "crop", "lines": shot_lines(s),
                      "tc": False, "status": s["status"], "primary": s["primary"], "tag": s["tag"],
                      "bucket": shot_bucket(s)})
    for gp in man["gaps"]:
        mode = gap_mode(man, gp)
        items.append({"kind": "gap", "id": gp["gap"], "f": gp["f"], "mode": mode, "lines": gap_lines(man, gp, mode, g),
                      "tc": True, "status": gp["status"], "primary": gp["primary"], "tag": gp["tag"],
                      "bucket": gap_bucket(gp, mode)})
    items.sort(key=lambda it: it["f"][0])
    return items


# ------------------------------------------------------------------ feature-set dir
def resolve_fs_dir(stem_dir, fs, migrate=False):
    """-> (base, latest). base = '<stem_dir>/<nnn>-<fs>' without suffix: nnn reused from any '<nnn>-<fs>[.vK]' dir, else
    max existing nnn + 1 (start 001). latest = the highest '<base>.vK' or None. Every output dir carries .vK (261004 law:
    highest K = newest). A legacy bare '<nnn>-<fs>' dir (pre-261004) counts as the version after the highest .vK and is
    renamed to it when migrate=True."""
    pat = re.compile(r"^(\d{3})-" + re.escape(fs) + r"(?:\.v(\d+))?$")
    anyn = re.compile(r"^(\d{3})-")
    nums, base, vers, legacy = [], None, [], None
    if os.path.isdir(stem_dir):
        for n in sorted(os.listdir(stem_dir)):
            p = os.path.join(stem_dir, n)
            if not os.path.isdir(p):
                continue
            m = pat.match(n)
            if m:
                base = os.path.join(stem_dir, f"{m.group(1)}-{fs}")
                if m.group(2):
                    vers.append(int(m.group(2)))
                else:
                    legacy = p
            m = anyn.match(n)
            if m:
                nums.append(int(m.group(1)))
    if base is None:
        return os.path.join(stem_dir, f"{max(nums, default=0) + 1:03d}-{fs}"), None
    if legacy:
        if not migrate:
            return base, legacy
        k = max(vers, default=0) + 1
        os.rename(legacy, f"{base}.v{k}")
        print(f"reframe_render: legacy {os.path.basename(legacy)} renamed to {os.path.basename(base)}.v{k}")
        return base, f"{base}.v{k}"
    return base, (f"{base}.v{max(vers)}" if vers else None)


def next_version_dir(base, latest):
    """output dir of a new render: reuse latest if it never finished (no manifest.json and no .mp4), else <base>.v<K+1>.
    Older versions are never renamed or written to."""
    if latest and os.path.isdir(latest) and not (os.path.exists(os.path.join(latest, "manifest.json"))
                                                 or any(f.endswith(".mp4") for f in os.listdir(latest))):
        return latest
    k = int(latest.rsplit(".v", 1)[1]) + 1 if latest else 1
    return f"{base}.v{k}"


def find_plan(d, hint=None):
    """plan.npz of a feature-set dir: manifest hint, then _data/plan.npz, then legacy plan.npz."""
    for rel in ([hint] if hint else []) + [os.path.join("_data", "plan.npz"), "plan.npz"]:
        p = os.path.join(d, rel)
        if os.path.exists(p):
            return p
    return None


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--src", required=True)
    ap.add_argument("--out-root", default=None)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    man = json.load(open(a.manifest))
    assert man.get("schema") == "reframe-manifest/3", f"unsupported schema {man.get('schema')}"
    stem = os.path.splitext(os.path.basename(a.src))[0]
    root = a.out_root or os.path.dirname(os.path.abspath(a.src))
    base, latest = resolve_fs_dir(os.path.join(root, stem), man["features"]["name"], migrate=True)
    src = os.path.abspath(a.src)
    inputs = {"shots_manifest_sha1": sha1_of(a.manifest), "plan_sha1": sha1_of(a.plan), "source_sha1": sha1_of(src)}

    if not a.force and latest and os.path.exists(os.path.join(latest, "manifest.json")):
        old = json.load(open(os.path.join(latest, "manifest.json")))
        files = list(old.get("render", {}).get("outputs", {}))
        if (old.get("render_version") == RENDER_VERSION and old.get("inputs") == inputs and files
                and all(os.path.exists(os.path.join(latest, f)) for f in files) and find_plan(latest, old.get("render", {}).get("plan"))):
            print(f"reframe_render: up to date ({RENDER_VERSION}), skipping -> {latest}")
            return

    g = Geom(src, man)
    out_dir = next_version_dir(base, latest)
    mpath = os.path.join(out_dir, "manifest.json")
    print(f"reframe_render: new version -> {out_dir}" + (f" (previous {os.path.basename(latest)} untouched)" if latest and latest != out_dir else ""))
    os.makedirs(os.path.join(out_dir, "_data"), exist_ok=True)
    shutil.copyfile(a.plan, os.path.join(out_dir, "_data", "plan.npz"))
    plan = np.load(a.plan)
    arrays = build_crop_arrays(man, plan)
    items = build_items(man, g)
    print(f"reframe_render: {len(man['shots'])} shots, {len(man['gaps'])} gaps, {g.SW}x{g.SH} @ {g.fps_str}, "
          f"avail {mem_guard('start'):.1f} GB")

    # ---- output plan: file -> ordered items
    files = {}
    def add(fn, it):
        files.setdefault(fn, []).append(it)
    for it in items:
        if it["kind"] == "shot":
            add("review.mp4", it)
        add(it["bucket"], it)
    for fn in ("ok.mp4", "sr.mp4"):
        files.setdefault(fn, [])
    order = ["review.mp4", "ok.mp4", "sr.mp4"]
    vert = sorted(fn for fn, its in files.items() if fn not in order and its and its[0]["mode"] == "crop")
    wide = sorted(fn for fn, its in files.items() if fn not in order and its and its[0]["mode"] == "wide")
    order += vert + wide
    for fn in order:
        if len({it["mode"] for it in files[fn]}) > 1:
            raise SystemExit(f"{fn} would mix vertical and wide items")
    outputs = [{"path": os.path.join(out_dir, fn), "mode": (files[fn][0]["mode"] if files[fn] else "crop"),
                "items": files[fn]} for fn in order if files[fn]]

    audio = load_audio(src)
    frames = render_multi(src, g, arrays, outputs, audio)

    # ---- manifest
    totals, pos = {}, {}
    for o in outputs:
        fn = os.path.basename(o["path"])
        c = 0
        for it in o["items"]:
            n = it["f"][1] - it["f"][0]
            pos[(fn, it["kind"], it["id"])] = [round(float(c / g.fps), 3), round(float((c + n) / g.fps), 3)]
            c += n
        assert c == frames[o["path"]], (fn, c, frames[o["path"]])
        totals[fn] = {"frames": c, "seconds": round(float(c / g.fps), 3),
                      "width": g.canvas(o["mode"])[0], "height": g.canvas(o["mode"])[1], "orientation": "vertical" if o["mode"] == "crop" else "wide",
                      "segments": len(o["items"])}
    out = json.loads(json.dumps(man))
    for s in out["shots"]:
        b = shot_bucket(s)
        s["file"], s["file_in"] = "review.mp4", pos[("review.mp4", "shot", s["shot"])]
        s["bucket_file"], s["bucket_file_in"] = b, pos[(b, "shot", s["shot"])]
    for gp in out["gaps"]:
        mode = gap_mode(man, gp)
        b = gap_bucket(gp, mode)
        gp["render_mode"] = "vertical-closeup" if mode == "crop" else "wide-full-frame"
        gp["file"] = gp["bucket_file"] = b
        gp["file_in"] = gp["bucket_file_in"] = pos[(b, "gap", gp["gap"])]
    out["render_version"] = RENDER_VERSION
    out["inputs"] = inputs
    out["render"] = {"source_abs": src, "source_file": os.path.basename(src), "plan": "_data/plan.npz",
                     "fps": g.fps_str, "vertical_canvas": [g.OW, g.OH], "wide_canvas": [g.OH, g.OW],
                     "det_to_source_scale": g.sc, "outputs": totals,
                     "codec": "libx264 veryfast crf20 yuv420p + aac 192k 48k stereo, 15 ms edge fades"}
    json.dump(out, open(mpath, "w"), indent=1, ensure_ascii=False)
    print(f"reframe_render: manifest -> {mpath}")
    for fn, t in totals.items():
        print(f"  {fn:28s} {t['segments']:3d} seg {t['seconds']:8.2f}s {t['width']}x{t['height']}")


def _resgate_main(fn, *a):
    """ResourceAdmissionLaw：重運算入口取全機資源租約（紅燈排隊、黃燈降併發；已在租約內則直通）。"""
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from resgate_client import lease
    with lease("ffmpeg", mem="2G", cpu=4):
        return fn(*a)


if __name__ == "__main__":
    _resgate_main(main)