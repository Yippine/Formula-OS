#!/usr/bin/env python3
"""upscale.py -- sr segments of a feature-set folder -> SeedVR2 -> sr.enhanced.mp4

  upscale.py crops <fs-dir> [--limit N]              raw (NOT resized) crop clip per sr segment -> <fs>/_data/upscale/in/seg_NNN.mp4
  upscale.py run   <fs-dir> [--limit N] [--load-cap F] [--repo DIR] [--python PY]
                                            SeedVR2 CLI per segment (PoC group-E parameters), niced, VRAM watchdog
  upscale.py join  <fs-dir>                 concat enhanced segments -> sr.enhanced.mp4 (+ audio of sr.mp4) + sr.enhanced.index.json

Why raw crops: SeedVR2 must see the crop at SOURCE resolution and do the single enlargement to the output size itself.
Feeding it an already Lanczos-enlarged 1080x1920 clip enlarges twice (3.2x the pixels, VRAM spikes; PoC r1 failure).

Verified by the PoC (agents/C3-seedvr2-poc.md): three 60-frame segments with these exact parameters, ~3.0-3.5 s/frame,
VRAM 9.0-9.4 GB peak. NOT verified: a full-length sr.mp4 run, temporal flicker across 5-frame chunk borders.
SeedVR2 output height may be a few px off 1920 (PoC: 1080x1924); join rescales to the manifest output size.
"""
import argparse, glob, json, os, shutil, subprocess, sys, threading, time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "video-reframe", "scripts"))
import reframe_render as R  # noqa: E402

VRAM_KILL_FRAC = 0.75         # resource law: watchdog kills when total VRAM used > 75% of the detected card (16 GB card → ~12 GB, the old fixed value)
VRAM_KILL_FALLBACK_MB = 12288  # no GPU facts at all (resgate missing and nvidia-smi silent)


def vram_kill_mb(facts=None):
    """Watchdog threshold derived from the device (261107 i14): env FOS_UPSCALE_VRAM_KILL_MB ≻ resgate probe (largest card total)
    ≻ nvidia-smi memory.total ≻ 12288. Unified-memory GPUs (Apple) report no total → fallback."""
    env = os.environ.get("FOS_UPSCALE_VRAM_KILL_MB")
    if env and env.isdigit():
        return int(env)
    tot = None
    if facts is None:
        try:
            from resgate_client import _load
            m = _load()
            facts = m.probe_cached() if m else None
        except Exception:
            facts = None
    if facts:
        tots = [g.get("total") for g in facts.get("gpus") or [] if g.get("total")]
        tot = max(tots) / 1048576 if tots else None
    if tot is None:
        try:
            o = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=10).stdout.split()
            tot = max(int(float(x)) for x in o) if o else None
        except Exception:
            tot = None
    return int(tot * VRAM_KILL_FRAC) if tot else VRAM_KILL_FALLBACK_MB


VRAM_KILL_MB = None           # resolved lazily by guarded() (needs resgate on sys.path)
MIN_AVAIL_GB = 4.0
SEEDVR2_FLAGS = ["--resolution", "1080", "--batch_size", "5", "--chunk_size", "5", "--temporal_overlap", "0",
                 "--color_correction", "lab", "--blocks_to_swap", "0", "--dit_offload_device", "none",
                 "--vae_offload_device", "cpu", "--vae_encode_tiled", "--vae_encode_tile_size", "512",
                 "--vae_decode_tiled", "--vae_decode_tile_size", "512", "--attention_mode", "sdpa"]


def load(d):
    d = os.path.abspath(d)
    mp = os.path.join(d, "manifest.json")
    if not os.path.exists(mp):
        raise SystemExit(f"upscale: {mp} not found")
    man = json.load(open(mp))
    rd = man["render"]
    src = rd["source_abs"]
    if not os.path.exists(src):
        alt = os.path.abspath(os.path.join(d, "..", "..", rd["source_file"]))
        if not os.path.exists(alt):
            raise SystemExit(f"upscale: source video not found: {src}")
        src = alt
    plan = R.find_plan(d, rd.get("plan"))
    if not plan:
        raise SystemExit(f"upscale: plan.npz not found in {d}/_data")
    return d, man, src, plan


def sr_items(man, g):
    return [it for it in R.build_items(man, g) if it["status"] == "sr"]


def run_ff(cmd):
    subprocess.run(["nice", "-n", "10"] + cmd, check=True)


def cmd_crops(a):
    d, man, src, plan = load(a.dir)
    g = R.Geom(src, man)
    items = sr_items(man, g)
    if a.limit:
        items = items[: a.limit]
    if not items:
        raise SystemExit("upscale: this feature set has no sr segments")
    cx, top, ch = R.build_crop_arrays(man, np.load(plan))
    ind = os.path.join(d, "_data", "upscale", "in")
    os.makedirs(ind, exist_ok=True)
    index = []
    for k, it in enumerate(items):
        f0, f1 = it["f"]
        name = f"seg_{k:03d}.mp4"
        size = None
        enc = None
        for f, fr in R.read_frames(src, f0, f1 - f0, g):
            hgt = ch[f] * g.sc
            wid = hgt * g.OW / g.OH
            x0 = int(round(min(max(cx[f] * g.sc - wid / 2, 0), g.SW - wid)))
            y0 = int(round(min(max(top[f] * g.sc, 0), g.SH - hgt)))
            crop = fr[y0:y0 + int(round(hgt)), x0:x0 + int(round(wid))]
            if size is None:
                size = (crop.shape[1] // 2 * 2, crop.shape[0] // 2 * 2)       # first-frame box, even for yuv420p
                enc = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                                        "-s", f"{size[0]}x{size[1]}", "-r", g.fps_str, "-i", "-", "-c:v", "libx264",
                                        "-crf", "0", "-pix_fmt", "yuv444p", os.path.join(ind, name)], stdin=subprocess.PIPE)
            if (crop.shape[1], crop.shape[0]) != size:
                import cv2
                crop = cv2.resize(crop, size, interpolation=cv2.INTER_LANCZOS4)
            enc.stdin.write(np.ascontiguousarray(crop).tobytes())
        enc.stdin.close()
        enc.wait()
        index.append({"seg": k, "kind": it["kind"], "id": it["id"], "f": [f0, f1], "frames": f1 - f0,
                      "in": name, "in_size": list(size)})
        print(f"crops: {name} f{f0}-{f1} {size[0]}x{size[1]}")
    json.dump({"fps": g.fps_str, "segments": index}, open(os.path.join(d, "_data", "upscale", "index.json"), "w"), indent=1)
    print(f"crops: {len(index)} segments -> {ind}")


def mem_avail_gb():
    for ln in open("/proc/meminfo"):
        if ln.startswith("MemAvailable:"):
            return int(ln.split()[1]) / 1048576
    return 99.0


def vram_used_mb():
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10).stdout.split()
        return int(o[0])
    except Exception:
        return 0


def guarded(cmd, log):
    """run cmd niced; kill it when total VRAM > VRAM_KILL_MB or MemAvailable < MIN_AVAIL_GB."""
    global VRAM_KILL_MB
    if VRAM_KILL_MB is None:
        VRAM_KILL_MB = vram_kill_mb()
    p = subprocess.Popen(["nice", "-n", "10"] + cmd, stdout=log, stderr=subprocess.STDOUT)
    why = None
    peak = 0
    while p.poll() is None:
        time.sleep(3)
        v = vram_used_mb()
        peak = max(peak, v)
        if v > VRAM_KILL_MB:
            why = f"VRAM {v} MB > {VRAM_KILL_MB}"
        elif mem_avail_gb() < MIN_AVAIL_GB:
            why = f"MemAvailable {mem_avail_gb():.1f} GB < {MIN_AVAIL_GB}"
        if why:
            p.terminate()
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
            break
    return p.returncode, why, peak


def cmd_run(a):
    d = os.path.abspath(a.dir)
    idx_p = os.path.join(d, "_data", "upscale", "index.json")
    if not os.path.exists(idx_p):
        raise SystemExit("upscale: run `upscale.py crops` first")
    repo = a.repo or os.environ.get("SEEDVR2_REPO")
    if not repo or not os.path.exists(os.path.join(repo, "inference_cli.py")):
        raise SystemExit("upscale: SeedVR2 repo not found. Pass --repo DIR or set SEEDVR2_REPO "
                         "(clone https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler; see SKILL.md).")
    py = a.python or os.path.expanduser("~/.venvs/seedvr2/bin/python")
    if not os.path.exists(py):
        raise SystemExit(f"upscale: python {py} missing (create ~/.venvs/seedvr2, see scripts/requirements.txt)")
    # weights live OUTSIDE the skill: the CLI default ./models/SEEDVR2 is relative to cwd, so always pass it explicitly
    model_dir = os.path.abspath(a.model_dir or os.environ.get("SEEDVR2_MODEL_DIR") or os.path.join(repo, "models", "SEEDVR2"))
    idx = json.load(open(idx_p))
    outd = os.path.join(d, "_data", "upscale", "out")
    os.makedirs(outd, exist_ok=True)
    segs = idx["segments"][: a.limit] if a.limit else idx["segments"]
    for s in segs:
        out = os.path.join(outd, s["in"])
        if os.path.exists(out) and not a.load_cap:
            print(f"run: {s['in']} exists, skip")
            continue
        if a.load_cap:
            out = os.path.join(outd, f"smoke_{s['in']}")
        cmd = [py, os.path.join(repo, "inference_cli.py"), os.path.join(d, "_data", "upscale", "in", s["in"]),
               "--output", out, "--model_dir", model_dir] + SEEDVR2_FLAGS
        if a.load_cap:
            cmd += ["--load_cap", str(a.load_cap)]
        t0 = time.time()
        with open(out + ".log", "w") as log:
            rc, why, peak = guarded(cmd, log)
        print(f"run: {s['in']} rc={rc} {time.time() - t0:.0f}s peakVRAM(total used)={peak} MB" + (f" KILLED: {why}" if why else ""))
        if rc != 0:
            raise SystemExit(f"upscale: SeedVR2 failed on {s['in']} (see {out}.log)")


def probe_frames(path):
    o = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                        "stream=nb_read_frames", "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip()
    return int(o) if o.isdigit() else -1


def cmd_join(a):
    d, man, src, plan = load(a.dir)
    idx = json.load(open(os.path.join(d, "_data", "upscale", "index.json")))
    outd = os.path.join(d, "_data", "upscale", "out")
    OW, OH = man["output"]["width"], man["output"]["height"]
    srp = os.path.join(d, "sr.mp4")
    if not os.path.exists(srp):
        raise SystemExit("upscale: sr.mp4 missing (needed for the audio track)")
    lst, rows, t = [], [], 0
    for s in idx["segments"]:
        p = os.path.join(outd, s["in"])
        if not os.path.exists(p):
            raise SystemExit(f"upscale: missing enhanced segment {p} (run stage `run` first)")
        n = probe_frames(p)
        if n != s["frames"]:
            raise SystemExit(f"upscale: {s['in']} has {n} frames, expected {s['frames']}")
        lst.append(f"file '{p}'")
        rows.append({**s, "enhanced": s["in"], "sr_start_frame": t})
        t += s["frames"]
    lp = os.path.join(d, "_data", "upscale", "concat.txt")
    open(lp, "w").write("\n".join(lst) + "\n")
    out = os.path.join(d, "sr.enhanced.mp4")
    fn, fd = (int(x) for x in idx["fps"].split("/"))
    dur = f"{t * fd / fn:.6f}"                                 # audio of sr.mp4 trimmed to the enhanced video length
    run_ff(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lp, "-i", srp, "-map", "0:v", "-map", "1:a",
            "-vf", f"scale={OW}:{OH}:flags=lanczos", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-t", dur, "-movflags", "+faststart", out])
    json.dump({"fps": idx["fps"], "frames": t, "output": [OW, OH], "audio": "sr.mp4", "segments": rows},
              open(os.path.join(d, "sr.enhanced.index.json"), "w"), indent=1)
    print(f"join: {len(rows)} segments, {t} frames -> {out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="stage", required=True)
    for n in ("crops", "run", "join"):
        p = sp.add_parser(n)
        p.add_argument("dir", help="feature-set folder (<stem>/<nnn>-<feature-set>)")
        if n == "crops":
            p.add_argument("--limit", type=int, default=0, help="only the first N sr segments (smoke)")
        if n == "run":
            p.add_argument("--repo", default=None, help="SeedVR2 clone (default env SEEDVR2_REPO)")
            p.add_argument("--python", default=None, help="default ~/.venvs/seedvr2/bin/python")
            p.add_argument("--model-dir", default=None, help="SeedVR2 weights dir (default env SEEDVR2_MODEL_DIR, else <repo>/models/SEEDVR2)")
            p.add_argument("--limit", type=int, default=0, help="only the first N segments (smoke)")
            p.add_argument("--load-cap", type=int, default=0, help="only the first F frames of each segment; writes smoke_*.mp4, never joined")
    a = ap.parse_args()
    from resgate_client import lease   # ResourceAdmissionLaw：run＝SeedVR2 GPU（PoC 峰值 9.4 GB VRAM）；crops／join＝ffmpeg
    spec = dict(cls="upscale", mem="8G", vram="10G", cpu=4, key="upscale-run") if a.stage == "run" else \
        dict(cls="ffmpeg", mem="2G", cpu=4, key="upscale-" + a.stage)
    with lease(spec.pop("cls"), **spec) as L:
        if a.stage == "run" and not L.gpu:
            sys.exit("upscale run 需要 GPU（resgate 偵測不到可用 GPU 或 config gpu: off）")
        {"crops": cmd_crops, "run": cmd_run, "join": cmd_join}[a.stage](a)


if __name__ == "__main__":
    main()
