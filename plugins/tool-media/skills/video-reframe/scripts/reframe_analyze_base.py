#!/usr/bin/env python3
"""reframe_analyze: constants, video IO helpers, Ctx (SizeLaw split I45, moved verbatim from reframe_analyze.py)."""
import io, json, subprocess, zipfile
import numpy as np


SCHEMA = "reframe-manifest/3"

# ---- constants inherited from fbcrop.py (D2/D4/D7 user decisions) ----
MIN_H = 0.08          # person height < 8% of frame height -> not present
PERSON_FRAC = 0.75
TOP_MARGIN = 0.075
BRIDGE_S = 1.0        # occlusion up to 1s inside one camera take is bridged
MIN_SEG_S = 0.5       # < 0.5 s segment -> too-short
SIZE_WIN_S = 2.0
FLOW_RES = 160        # cam_flow phase-correlation thumbnail width
SAMPLE_EVERY = 2      # native sharpness sampling stride

# ---- segmentation (blur-verdict V4) ----
JUMP_H = 1.3          # box height ratio above which consecutive boxes are discontinuous
JUMP_D = 0.5          # centre displacement / box height above which they are discontinuous
GLITCH_MAX = 4        # a new state must persist >= 5 frames to count; <=4-frame excursions that return = jitter
NEAR_GAP = 2          # boxes at most this many frames apart are compared directly ("adjacent")
HARD_CUT_RATIO = 3.0  # image evidence: MAD(c-1,c) / MAD inside neighbours >= this -> real camera cut (strobe/flash ~2.0)

# ---- classification defaults (unvalidated ones are flagged in the report) ----
D_THETA_EXIT = 0.15
D_THETA_LOST = 0.30
D_THETA_BOTTOM = 0.50
D_ASPECT_LIM = 1.9    # bottom-touching box with h/w below this is a waist-up crop (torso), not a standing body
D_THETA_S = 60.0
D_THETA_ANISO = 0.35
D_WHIP_CTEN = 600.0   # output-domain central Tenengrad below this = visibly blurry (unvalidated)
D_NEAR_SCORE = -2.0   # identity score considered "near the threshold" (candidates are listed, not judged)
D_LOWRES_SCORE = -1.75  # a gap span is judged ng:low-res only when the track scores >= this (see report: one robot at -1.88)
D_STAB_STD_X = 1.5    # stabilize when std(step) > X * reference-segment std
D_STAB_MAX_X = 1.5    # ... or max(step) > X * reference max

GATE_ORDER = ["no-subject", "no-attribute", "out-of-frame", "whip-pan", "motion-blur", "out-of-focus",
              "low-res", "too-short"]


# ============================================================ small utils
def probe(src):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate,nb_frames", "-of", "json", src],
                         capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    num, den = (int(x) for x in s["r_frame_rate"].split("/"))
    nb = s.get("nb_frames")
    return int(s["width"]), int(s["height"]), num / den, (int(nb) if nb and nb.isdigit() else None)


def iter_frames(src, f0, n, fps, W, H, gray=False, scale=True):
    """frame-exact seek, yields uint8 frames one at a time (bounded memory)."""
    t = max(f0 / fps - 0.5 / fps, 0.0)
    cmd = ["nice", "-n", "10", "ffmpeg", "-v", "error", "-threads", "8", "-ss", f"{t:.6f}", "-i", src,
           "-fps_mode", "passthrough", "-frames:v", str(n)]
    if scale:
        cmd += ["-vf", f"scale={W}:{H}:flags=area"]
    cmd += ["-f", "rawvideo", "-pix_fmt", "gray" if gray else "bgr24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = W * H * (1 if gray else 3)
    try:
        for _ in range(n):
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            a = np.frombuffer(buf, np.uint8)
            yield a.reshape(H, W) if gray else a.reshape(H, W, 3)
    finally:
        p.kill()
        p.wait()


def grab(src, f, fps, W, H, scale=True):
    for fr in iter_frames(src, f, 1, fps, W, H, scale=scale):
        return fr.copy()
    return None


def save_npz_det(path, **arrays):
    """deterministic .npz (fixed zip timestamps) so re-runs are byte-identical."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        for k in sorted(arrays):
            bio = io.BytesIO()
            np.lib.format.write_array(bio, np.ascontiguousarray(arrays[k]), allow_pickle=False)
            zi = zipfile.ZipInfo(k + ".npy", date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_STORED
            z.writestr(zi, bio.getvalue())


def r(x, nd=4):
    if x is None:
        return None
    x = float(x)
    if not np.isfinite(x):
        return None
    return round(x, nd)


def odd_le(k, n):
    k = int(min(k, n))
    if k % 2 == 0:
        k -= 1
    return max(k, 1)


# ============================================================ inputs
class Ctx:
    pass
