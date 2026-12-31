#!/usr/bin/env python3
"""reframe_detect.py -- detection + identity stages of the "track the subject, crop to 9:16" pipeline.

Video-agnostic replacement for fbcrop.py (shots/detect/identify) + refine.py + rescue.py.
Nothing here is specific to one video: paths are arguments, geometry/fps come from ffprobe, and every text
prompt comes from the features json.

usage:
  reframe_detect.py --src VIDEO --work WORKDIR --features features.json
                    [--stages shots,detect,identify,refine,rescue] [--yolo WEIGHTS] [--scene 0.3]
                    [--emb-every 2] [--duty 0.6] [--force] [--dry-run] [thresholds...]

stages and artifacts (all inside WORKDIR, absolute paths only):
  shots     -> cuts.txt shots.json                       ffmpeg scene cuts
  detect    -> detect.npz                                YOLO person boxes + ByteTrack ids + CLIP crop embeddings
  identify  -> text.npz identify.npz identify.json       zero-shot prompts -> bootstrap gallery -> track score (r1)
  refine    -> identify_refined.json                     kNN re-score of tracks against seed tracks (r2)
  rescue    -> identify_final.json                       scene-prompt rescue of ambiguous tracks (skipped -> copy when
                                                         the features json has no "rescue" block)
  (always)  -> meta.json                                 source geometry, fps, detection scale
Downstream (reframe_analyze.py) reads identify_final.json (falls back to identify_refined.json / identify.json).

features.json (fields used here):
  terms[]    {slug, role: subject|attribute, prompts: [...]}   role=subject prompts form the positive class
  negatives  {group: [prompts...], ...}                          one CLIP class per group; the first group (or
                                                                 "bootstrap_negative") supplies the negative gallery
  rescue     {"positive": "...", "negative": "..."}             optional; omitted -> rescue stage is skipped

Idempotent: each stage records {input sha1s, parameters} in stages.json; it is skipped when outputs exist and the
record is unchanged (--force reruns the listed stages). detect runs on GPU under nice 10, a 35% CUDA memory cap and a
duty cycle; work/gpu.log gets an nvidia-smi + free -g line every 30 s; MemAvailable < 4 GB aborts the run.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, threading, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
STAGES = ["shots", "detect", "identify", "refine", "rescue"]
STAGE_VERSION = "reframe-detect-v1"
MIN_AVAIL_ABORT_GB = 4.0


# ------------------------------------------------------------------ small utils
def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def sha1_file(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 22), b""):
            h.update(blk)
    return h.hexdigest()


def sha1_obj(o):
    return hashlib.sha1(json.dumps(o, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def src_sha1(src, work):
    """full sha1 of the source, cached by (size, mtime_ns) so repeated runs do not re-read the file."""
    st = os.stat(src)
    cache = os.path.join(work, ".src_sha1.json")
    try:
        c = json.load(open(cache))
        if c.get("size") == st.st_size and c.get("mtime_ns") == st.st_mtime_ns and c.get("path") == src:
            return c["sha1"]
    except Exception:
        pass
    h = sha1_file(src)
    if not os.path.isdir(work):
        return h
    json.dump({"path": src, "size": st.st_size, "mtime_ns": st.st_mtime_ns, "sha1": h}, open(cache, "w"))
    return h


def mem_avail_gb():
    for ln in open("/proc/meminfo"):
        if ln.startswith("MemAvailable:"):
            return int(ln.split()[1]) / 1048576
    return 0.0


def probe(src):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate,nb_frames", "-of", "json", src],
                         capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    num, den = (int(x) for x in s["r_frame_rate"].split("/"))
    nb = s.get("nb_frames")
    return {"SW": int(s["width"]), "SH": int(s["height"]), "fps": num / den, "fps_str": f"{num}/{den}",
            "nb_frames": int(nb) if nb and nb.isdigit() else None}


def make_meta(a):
    p = probe(a.src)
    sc = min(1.0, a.det_long / max(p["SW"], p["SH"]))
    DW = int(round(p["SW"] * sc / 2)) * 2
    DH = int(round(p["SH"] * sc / 2)) * 2
    p.update({"DW": DW, "DH": DH, "det_scale": DW / p["SW"], "imgsz": a.imgsz, "src": a.src})
    return p


class Work:
    def __init__(self, path, create=True):
        self.path = os.path.abspath(path)
        if create:
            os.makedirs(self.path, exist_ok=True)

    def __call__(self, *p):
        return os.path.join(self.path, *p)


# ------------------------------------------------------------------ resource monitor
class Monitor(threading.Thread):
    """every 30 s: nvidia-smi + free -g -> work/gpu.log; tracks peaks; raises the abort flag on low memory."""

    def __init__(self, logpath, every=30.0):
        super().__init__(daemon=True)
        self.logpath, self.every = logpath, every
        self.stop_ev, self.abort = threading.Event(), False
        self.peak = {"gpu_used_mib": 0, "gpu_util_pct": 0, "gpu_delta_mib": 0, "torch_reserved_mib": 0,
                     "own_pid_mib": 0, "min_avail_gb": 1e9, "samples": 0}
        self.baseline = None
        self.torch = None

    @staticmethod
    def smi():
        try:
            o = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total",
                                "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout
            u, m, t = (int(float(x)) for x in o.strip().split("\n")[0].split(","))
            return u, m, t
        except Exception:
            return None

    def own_pid_mib(self):
        try:
            o = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=10).stdout
            for ln in o.strip().split("\n"):
                pid, mem = [x.strip() for x in ln.split(",")]
                if pid == str(os.getpid()) and mem.isdigit():
                    return int(mem)
        except Exception:
            pass
        return 0

    def sample(self):
        s = self.smi()
        av = mem_avail_gb()
        line = time.strftime("%Y-%m-%d %H:%M:%S")
        if s:
            u, m, t = s
            if self.baseline is None:
                self.baseline = m
            pk = self.peak
            pk["gpu_used_mib"], pk["gpu_util_pct"] = max(pk["gpu_used_mib"], m), max(pk["gpu_util_pct"], u)
            pk["gpu_delta_mib"] = max(pk["gpu_delta_mib"], m - self.baseline)
            own = self.own_pid_mib()
            pk["own_pid_mib"] = max(pk["own_pid_mib"], own)
            tr = 0
            if self.torch is not None and self.torch.cuda.is_available():
                try:
                    tr = self.torch.cuda.memory_reserved() // (1 << 20)
                except Exception:
                    pass
            pk["torch_reserved_mib"] = max(pk["torch_reserved_mib"], tr)
            line += f" gpu_util={u}% gpu_mem={m}/{t}MiB delta_vs_start={m - self.baseline}MiB own_pid={own}MiB torch_reserved={tr}MiB"
        try:
            fr = subprocess.run(["free", "-g"], capture_output=True, text=True).stdout.split("\n")
            mline = [x for x in fr if x.startswith("Mem:")][0].split()
            line += f" | free -g: total={mline[1]} used={mline[2]} free={mline[3]} avail={mline[-1]}"
        except Exception:
            pass
        line += f" | MemAvailable={av:.1f}GB"
        self.peak["min_avail_gb"] = min(self.peak["min_avail_gb"], av)
        self.peak["samples"] += 1
        with open(self.logpath, "a") as fh:
            fh.write(line + "\n")
        if av < MIN_AVAIL_ABORT_GB:
            self.abort = True

    def run(self):
        while not self.stop_ev.is_set():
            try:
                self.sample()
            except Exception as e:  # never kill the pipeline for a logging failure
                print("monitor error", e, file=sys.stderr)
            self.stop_ev.wait(self.every)

    def check(self):
        if self.abort:
            raise SystemExit(f"ABORT: MemAvailable < {MIN_AVAIL_ABORT_GB} GB (see gpu.log)")


MON = None


def guard():
    if MON is not None:
        MON.check()


def setup_gpu(a):
    import torch
    torch.cuda.set_per_process_memory_fraction(a.gpu_frac)
    if MON is not None:
        MON.torch = torch
    return torch


# ------------------------------------------------------------------ video reader
def ffmpeg_reader(src, width, height, sw, hw=True):
    cmd = ["nice", "-n", "10", "ffmpeg", "-v", "error"]
    if hw:
        cmd += ["-hwaccel", "cuda"]
    cmd += ["-i", src, "-fps_mode", "passthrough", "-an",
            "-vf", f"scale={width}:{height}:flags=bicubic" if width != sw else "null",
            "-pix_fmt", "bgr24", "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=10 ** 8)
    n = width * height * 3
    try:
        while True:
            buf = p.stdout.read(n)
            if len(buf) < n:
                break
            yield np.frombuffer(buf, np.uint8).reshape(height, width, 3)
    finally:
        p.kill()
        p.wait()


def pad_square(img):
    h, wd = img.shape[:2]
    s = max(h, wd)
    out = np.full((s, s, 3), 128, np.uint8)
    out[(s - h) // 2:(s - h) // 2 + h, (s - wd) // 2:(s - wd) // 2 + wd] = img
    return out


# ------------------------------------------------------------------ features
def load_features(path):
    F = json.load(open(path))
    terms = F.get("terms") or []
    subj = [t for t in terms if t.get("role") == "subject"] or terms
    pos = [p for t in subj for p in t.get("prompts", [])]
    neg = F.get("negatives") or {}
    if not pos or not neg:
        raise SystemExit("features.json needs terms[].prompts (role=subject) and a non-empty negatives{}")
    boot = F.get("bootstrap_negative") or next(iter(neg))
    if boot not in neg:
        raise SystemExit(f"bootstrap_negative '{boot}' not in negatives")
    groups = ["target"] + list(neg)
    prompts = {"target": pos, **{k: list(v) for k, v in neg.items()}}
    resc = F.get("rescue")
    if resc is not None and not (resc.get("positive") and resc.get("negative")):
        resc = None
    return {"name": F.get("name"), "groups": groups, "prompts": prompts, "boot_idx": 1 + list(neg).index(boot),
            "rescue": resc}


# ------------------------------------------------------------------ stage: shots
def stage_shots(a, W, M):
    log_path = W("cuts.txt")
    if os.path.exists(log_path):
        os.remove(log_path)
    subprocess.run(["nice", "-n", "10", "ffmpeg", "-v", "error", "-i", a.src, "-an", "-vf",
                    f"scale={a.scene_width}:-2,select='gt(scene,{a.scene})',metadata=print:file={log_path}",
                    "-f", "null", "-"], check=True)
    txt = open(log_path).read() if os.path.exists(log_path) else ""
    ts = [float(m) for m in re.findall(r"pts_time:([\d.]+)", txt)]
    cuts = sorted({int(round(t * M["fps"])) for t in ts})
    json.dump({"cuts": cuts}, open(W("shots.json"), "w"))
    log(f"shots: {len(cuts)} cuts")


# ------------------------------------------------------------------ stage: detect
def stage_detect(a, W, M):
    torch = setup_gpu(a)
    import cv2, open_clip
    from ultralytics import YOLO
    DW, DH, SW = M["DW"], M["DH"], M["SW"]
    cuts = set(json.load(open(W("shots.json")))["cuts"])
    yolo = YOLO(a.yolo)
    clip, _, _ = open_clip.create_model_and_transforms(a.clip_model, pretrained=a.clip_pretrained)
    clip = clip.cuda().eval().half()
    mean = torch.tensor([0.4815, 0.4578, 0.4082], device="cuda").view(1, 3, 1, 1)
    std = torch.tensor([0.2686, 0.2613, 0.2758], device="cuda").view(1, 3, 1, 1)
    dets, embs, pend_img, pend_idx = [], [], [], []
    busy = [0.0]

    def flush():
        if not pend_img:
            return
        t0 = time.perf_counter()
        x = torch.from_numpy(np.stack(pend_img)).cuda().permute(0, 3, 1, 2).float() / 255
        x = ((x[:, [2, 1, 0]] - mean) / std).half()
        with torch.no_grad():
            e = clip.encode_image(x)
            e = e / e.norm(dim=-1, keepdim=True)
        for i, v in zip(pend_idx, e.float().cpu().numpy()):
            embs.append((i, v))
        pend_img.clear(); pend_idx.clear()
        busy[0] += time.perf_counter() - t0

    shot, f = 0, -1
    for f, frame in enumerate(ffmpeg_reader(a.src, DW, DH, SW)):
        guard()
        if f in cuts:
            shot += 1
        t0 = time.perf_counter()
        r = yolo.track(frame, persist=f not in cuts and f > 0, classes=[0], imgsz=a.imgsz,
                       conf=a.conf, tracker=a.tracker, verbose=False, device=0)[0]
        busy[0] += time.perf_counter() - t0
        if r.boxes is not None and len(r.boxes) > 0:
            xyxy = r.boxes.xyxy.cpu().numpy()
            conf = r.boxes.conf.cpu().numpy()
            tid = r.boxes.id.cpu().numpy() if r.boxes.id is not None else -np.ones(len(conf))
            for b, c, t in zip(xyxy, conf, tid):
                x1, y1, x2, y2 = b
                di = len(dets)
                dets.append([f, shot, t, x1, y1, x2, y2, c])
                if (y2 - y1) >= a.min_h * DH * 0.8 and f % a.emb_every == 0:
                    crop = frame[int(max(y1, 0)):int(y2), int(max(x1, 0)):int(x2)]
                    if crop.size:
                        pend_img.append(cv2.resize(pad_square(crop), (224, 224), interpolation=cv2.INTER_AREA))
                        pend_idx.append(di)
                        if len(pend_img) >= 256:
                            flush()
        # duty cycle: after every 16 frames sleep so that busy/(busy+sleep) ~= duty
        if f % 16 == 15 and a.duty < 1.0:
            time.sleep(busy[0] * (1 - a.duty) / a.duty)
            busy[0] = 0.0
        if f % 1000 == 0:
            log(f"detect frame {f}  dets={len(dets)}")
    flush()
    dim = len(embs[0][1]) if embs else int(getattr(clip.visual, "output_dim", 512))
    D = np.array(dets, np.float32).reshape(-1, 8)
    E = np.zeros((len(dets), dim), np.float16)
    has = np.zeros(len(dets), bool)
    for i, v in embs:
        E[i] = v; has[i] = True
    tmp = W("detect.tmp.npz")
    np.savez_compressed(tmp, dets=D, emb=E, has=has, nframes=f + 1)
    os.replace(tmp, W("detect.npz"))
    log(f"detect: {f + 1} frames, {len(dets)} dets, {int(has.sum())} embedded")


# ------------------------------------------------------------------ stage: identify (round 1)
def stage_identify(a, W, M):
    torch = setup_gpu(a)
    import open_clip
    FT = load_features(a.features)
    clip, _, _ = open_clip.create_model_and_transforms(a.clip_model, pretrained=a.clip_pretrained)
    clip = clip.cuda().eval().half()
    tok = open_clip.get_tokenizer(a.clip_model)
    with torch.no_grad():
        T = {k: clip.encode_text(tok(v).cuda()).float() for k, v in FT["prompts"].items()}
    T = {k: (v / v.norm(dim=-1, keepdim=True)).mean(0) for k, v in T.items()}
    T = {k: (v / v.norm()).cpu().numpy() for k, v in T.items()}
    np.savez(W("text.npz"), **T)
    del clip
    torch.cuda.empty_cache()

    Z = np.load(W("detect.npz"))
    D, E, has = Z["dets"], Z["emb"].astype(np.float32), Z["has"]
    DH = M["DH"]
    TM = np.stack([T[k] for k in FT["groups"]])                          # K x dim
    logits = 100 * E @ TM.T
    p = np.exp(logits - logits.max(1, keepdims=True)); p /= p.sum(1, keepdims=True)
    p_t = p[:, 0]
    h = D[:, 6] - D[:, 4]
    pos = has & (p_t > a.boot_pos_p) & (h > a.boot_pos_h * DH)
    neg = has & (p[:, FT["boot_idx"]] > a.boot_neg_p)
    if pos.sum() == 0 or neg.sum() == 0:
        raise SystemExit(f"identify: bootstrap gallery empty (pos={pos.sum()} neg={neg.sum()}); "
                         f"relax --boot-pos-p/--boot-pos-h/--boot-neg-p or fix the features prompts")
    proto_p = E[pos].mean(0); proto_p /= np.linalg.norm(proto_p)
    proto_n = E[neg].mean(0); proto_n /= np.linalg.norm(proto_n)
    s = np.where(has, (E @ proto_p - E @ proto_n) * a.id_scale + (p_t - 0.5), np.nan)
    track = D[:, 1].astype(np.int64) * 100000 + D[:, 2].astype(np.int64)
    score = {}
    for t in np.unique(track):
        m = (track == t) & has
        if D[track == t, 2][0] < 0 or m.sum() == 0:
            continue
        score[int(t)] = float(np.nanmedian(s[m]))
    np.savez(W("identify.npz"), track=track, frame_score=s, p=p)
    json.dump({"score": score, "n_pos": int(pos.sum()), "n_neg": int(neg.sum()), "classes": FT["groups"]},
              open(W("identify.json"), "w"))
    vals = np.array(list(score.values()))
    log(f"identify: gallery pos={pos.sum()} neg={neg.sum()} tracks={len(score)} score>0: {(vals > 0).sum()} "
        f"hist={np.histogram(vals, bins=[-9, -2, -1, -0.5, 0, 0.5, 1, 2, 9])[0].tolist()}")


# ------------------------------------------------------------------ stage: refine (round 2, kNN)
def stage_refine(a, W, M):
    Z = np.load(W("detect.npz")); I = np.load(W("identify.npz"))
    J = json.load(open(W("identify.json")))
    s0 = {int(k): v for k, v in J.get("score0", J["score"]).items()}
    E = Z["emb"].astype(np.float32); has = Z["has"]; track = I["track"]
    T = {}
    for t in s0:
        m = (track == t) & has
        v = E[m].mean(0)
        T[t] = (v / np.linalg.norm(v), int(m.sum()))
    pos = [t for t in s0 if s0[t] >= a.seed_pos and T[t][1] >= a.seed_min_emb]
    neg = [t for t in s0 if a.seed_neg_lo <= s0[t] < a.seed_neg_hi and T[t][1] >= a.seed_min_emb]
    if not pos or not neg:
        raise SystemExit(f"refine: no seed tracks (pos={len(pos)} neg={len(neg)}); adjust --seed-pos/--seed-neg-lo/--seed-neg-hi")
    P = np.stack([T[t][0] for t in pos]); N = np.stack([T[t][0] for t in neg])
    k = a.knn_k

    def knn(sims):
        return np.sort(sims)[-k:].mean()

    s1 = {}
    for t, (v, n) in T.items():
        sp = P @ v; sn = N @ v
        # leave-one-out; a lone seed has nothing else to compare with, so it keeps itself (else mean of [] = NaN)
        if t in pos and len(pos) > 1: sp = sp[np.array(pos) != t]
        if t in neg and len(neg) > 1: sn = sn[np.array(neg) != t]
        s1[t] = float((knn(sp) - knn(sn)) * a.knn_scale)
    J["score0"] = {str(k_): v for k_, v in s0.items()}
    J["score"] = {str(k_): v for k_, v in s1.items()}
    J["seeds"] = {"pos": len(pos), "neg": len(neg)}
    json.dump(J, open(W("identify_refined.json"), "w"))
    v = np.array(list(s1.values()))
    log("refine: seeds", len(pos), len(neg), "score>0:", int((v > 0).sum()),
        np.histogram(v, bins=[-99, -1, -0.5, 0, 0.5, 1, 99])[0].tolist())


# ------------------------------------------------------------------ stage: rescue
def stage_rescue(a, W, M):
    FT = load_features(a.features)
    J = json.load(open(W("identify_refined.json")))
    if FT["rescue"] is None:
        J["rescue"] = {}
        json.dump(J, open(W("identify_final.json"), "w"))
        log("rescue: features has no 'rescue' block -> identify_final.json = identify_refined.json")
        return
    torch = setup_gpu(a)
    import cv2, open_clip
    from PIL import Image
    Z = np.load(W("detect.npz")); I = np.load(W("identify.npz"))
    sc = {int(k): v for k, v in J["score"].items()}
    D, track = Z["dets"], I["track"]
    amb = [t for t, s in sc.items() if a.rescue_lo < s < a.rescue_hi and (track == t).sum() >= a.rescue_min_dets]
    want = {}
    for t in amb:
        m = np.where(track == t)[0]
        for i in m[np.linspace(0, len(m) - 1, min(a.rescue_samples, len(m))).astype(int)]:
            want.setdefault(int(D[i, 0]), []).append((t, i))
    model, _, pre = open_clip.create_model_and_transforms(a.clip_model, pretrained=a.clip_pretrained)
    model = model.cuda().eval(); tok = open_clip.get_tokenizer(a.clip_model)
    texts = [FT["rescue"]["positive"], FT["rescue"]["negative"]]
    with torch.no_grad():
        te = model.encode_text(tok(texts).cuda()); te /= te.norm(dim=-1, keepdim=True)
    votes = {t: [] for t in amb}
    last = max(want) if want else -1
    for f, fr in enumerate(ffmpeg_reader(a.src, M["DW"], M["DH"], M["SW"])):
        guard()
        if f > last:
            break
        for t, i in want.get(f, []):
            x1, y1, x2, y2 = D[i, 3:7].astype(int); y2 = y1 + int((y2 - y1) * a.rescue_head)
            c = fr[max(y1, 0):y2, max(x1, 0):x2]
            if not c.size:
                continue
            x = pre(Image.fromarray(cv2.cvtColor(pad_square(c), cv2.COLOR_BGR2RGB))).unsqueeze(0).cuda()
            with torch.no_grad():
                e = model.encode_image(x); e /= e.norm(dim=-1, keepdim=True)
                p = (100 * e @ te.T).softmax(-1)[0, 0].item()
            votes[t].append(p)
    res = {}
    for t in amb:
        pm = float(np.median(votes[t])) if votes[t] else 0.0
        res[t] = pm
        if pm > a.rescue_p:
            sc[t] = a.rescue_score
    J["score"] = {str(k): v for k, v in sc.items()}; J["rescue"] = {str(k): v for k, v in res.items()}
    json.dump(J, open(W("identify_final.json"), "w"))
    for t in amb:
        fr0 = D[track == t, 0].min() / M["fps"]
        log(f'rescue: track {t} @{fr0:.1f}s target_p={res[t]:.2f} {"RESCUED" if res[t] > a.rescue_p else ""}')


# ------------------------------------------------------------------ idempotence
OUTPUTS = {"shots": ["shots.json"], "detect": ["detect.npz"], "identify": ["identify.npz", "identify.json", "text.npz"],
           "refine": ["identify_refined.json"], "rescue": ["identify_final.json"]}
RUN = {"shots": stage_shots, "detect": stage_detect, "identify": stage_identify, "refine": stage_refine,
       "rescue": stage_rescue}


def yolo_weight_id(path):
    return {"path": os.path.basename(path), "sha1": sha1_file(path) if os.path.isfile(path) else "download"}


def fsha(W, name):
    p = W(name)
    return sha1_file(p) if os.path.exists(p) else None


def stage_key(stage, a, W, M, FT):
    """{inputs, params} identifying a stage run. Inputs are sha1s of the files it reads."""
    sp = src_sha1(a.src, W.path)
    if stage == "shots":
        return {"inputs": {"src": sp}, "params": {"scene": a.scene, "scene_width": a.scene_width}}
    if stage == "detect":
        return {"inputs": {"src": sp, "shots": fsha(W, "shots.json"), "yolo": yolo_weight_id(a.yolo)},
                "params": {"imgsz": a.imgsz, "conf": a.conf, "tracker": a.tracker, "DW": M["DW"], "DH": M["DH"],
                           "min_h": a.min_h, "emb_every": a.emb_every, "clip": [a.clip_model, a.clip_pretrained]}}
    if stage == "identify":
        return {"inputs": {"detect": fsha(W, "detect.npz")},
                "params": {"prompts": FT["prompts"], "groups": FT["groups"], "boot_idx": FT["boot_idx"],
                           "boot_pos_p": a.boot_pos_p, "boot_pos_h": a.boot_pos_h, "boot_neg_p": a.boot_neg_p,
                           "id_scale": a.id_scale, "DH": M["DH"], "clip": [a.clip_model, a.clip_pretrained]}}
    if stage == "refine":
        return {"inputs": {"identify": fsha(W, "identify.json"), "identify_npz": fsha(W, "identify.npz"),
                           "detect": fsha(W, "detect.npz")},
                "params": {"seed_pos": a.seed_pos, "seed_neg_lo": a.seed_neg_lo, "seed_neg_hi": a.seed_neg_hi,
                           "seed_min_emb": a.seed_min_emb, "knn_k": a.knn_k, "knn_scale": a.knn_scale}}
    if stage == "rescue":
        return {"inputs": {"refined": fsha(W, "identify_refined.json"), "detect": fsha(W, "detect.npz"), "src": sp},
                "params": {"rescue": FT["rescue"], "rescue_lo": a.rescue_lo, "rescue_hi": a.rescue_hi,
                           "rescue_min_dets": a.rescue_min_dets, "rescue_head": a.rescue_head,
                           "rescue_samples": a.rescue_samples, "rescue_p": a.rescue_p,
                           "rescue_score": a.rescue_score, "clip": [a.clip_model, a.clip_pretrained]}}
    raise KeyError(stage)


def load_state(W):
    try:
        return json.load(open(W("stages.json")))
    except Exception:
        return {}


def save_state(W, st):
    tmp = W("stages.json.tmp")
    json.dump(st, open(tmp, "w"), indent=1, sort_keys=True)
    os.replace(tmp, W("stages.json"))


def plan_stages(a, W, M, FT, stages, dry_keys=None):
    """-> [(stage, 'run'|'skip', reason)]. A stage whose upstream will rerun is marked 'run (upstream ...)'."""
    st = load_state(W)
    out, upstream_run = [], None
    for s in STAGES:
        if s not in stages:
            continue
        if upstream_run:
            out.append((s, "run", f"upstream stage '{upstream_run}' will rerun (input sha1 changes)"))
            continue
        ok_files = all(os.path.exists(W(f)) for f in OUTPUTS[s])
        try:
            key = stage_key(s, a, W, M, FT)
        except Exception as e:
            key = None
        if a.force:
            out.append((s, "run", "--force")); upstream_run = s
        elif not ok_files:
            out.append((s, "run", "outputs missing")); upstream_run = s
        elif key is None or st.get(s, {}).get("key") != key:
            out.append((s, "run", "inputs or parameters changed" if s in st else "no record"))
            upstream_run = s
        else:
            out.append((s, "skip", "outputs exist, input sha1 + parameters unchanged"))
    return out


# ------------------------------------------------------------------ cli
YOLO_CACHE = os.path.join(os.path.expanduser("~"), ".cache", "ultralytics")


def default_yolo():
    """--yolo arg > <skill dir>/models/yolo11m.pt (if present) > ultralytics auto-download into ~/.cache/ultralytics."""
    p = os.path.join(HERE, "..", "models", "yolo11m.pt")
    if os.path.exists(p):
        return os.path.abspath(p)
    c = os.path.join(YOLO_CACHE, "yolo11m.pt")
    return c if os.path.exists(c) else "yolo11m.pt"


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--features", required=True)
    ap.add_argument("--stages", default=",".join(STAGES))
    ap.add_argument("--yolo", default=None, help="YOLO weights; default <skill dir>/models/yolo11m.pt if present, else auto-download yolo11m.pt into ~/.cache/ultralytics")
    ap.add_argument("--scene", type=float, default=0.3, help="ffmpeg scene-cut threshold")
    ap.add_argument("--scene-width", type=int, default=640, help="width the video is scaled to for scene detection")
    ap.add_argument("--emb-every", type=int, default=2, help="embed CLIP crops on every N-th frame")
    ap.add_argument("--min-h", type=float, default=0.08, help="person height / frame height below which a box is not embedded (x0.8)")
    ap.add_argument("--det-long", type=int, default=1920, help="long side (px) of the detection resolution; never upscales")
    ap.add_argument("--imgsz", type=int, default=1280)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--tracker", default="bytetrack.yaml")
    ap.add_argument("--clip-model", default="ViT-B-32")
    ap.add_argument("--clip-pretrained", default="laion2b_s34b_b79k")
    # identify r1 (H6)
    ap.add_argument("--boot-pos-p", type=float, default=0.85, help="zero-shot target prob to enter the positive gallery")
    ap.add_argument("--boot-pos-h", type=float, default=0.25, help="positive gallery min box height / detection height")
    ap.add_argument("--boot-neg-p", type=float, default=0.85, help="bootstrap-negative prob to enter the negative gallery")
    ap.add_argument("--id-scale", type=float, default=10.0, help="multiplier of (sim_pos - sim_neg) in the frame score")
    # refine r2 (H7)
    ap.add_argument("--seed-pos", type=float, default=2.5, help="r1 track score >= this -> positive kNN seed")
    ap.add_argument("--seed-neg-lo", type=float, default=-0.5)
    ap.add_argument("--seed-neg-hi", type=float, default=1.2, help="negative seeds: seed-neg-lo <= r1 score < seed-neg-hi")
    ap.add_argument("--seed-min-emb", type=int, default=3)
    ap.add_argument("--knn-k", type=int, default=5)
    ap.add_argument("--knn-scale", type=float, default=20.0)
    # rescue (H8)
    ap.add_argument("--rescue-lo", type=float, default=-0.8)
    ap.add_argument("--rescue-hi", type=float, default=0.0)
    ap.add_argument("--rescue-min-dets", type=int, default=10)
    ap.add_argument("--rescue-head", type=float, default=0.4, help="fraction of box height (from the top) scored")
    ap.add_argument("--rescue-samples", type=int, default=12)
    ap.add_argument("--rescue-p", type=float, default=0.7, help="median positive prob above which a track is rescued")
    ap.add_argument("--rescue-score", type=float, default=0.1, help="score assigned to rescued tracks")
    # resources
    ap.add_argument("--duty", type=float, default=0.6, help="GPU duty cycle in detect (1.0 = no sleeping)")
    ap.add_argument("--gpu-frac", type=float, default=0.35, help="torch per-process CUDA memory fraction")
    ap.add_argument("--min-avail-gb", type=float, default=8.0, help="wait for this much MemAvailable before detect")
    ap.add_argument("--wait-max-min", type=float, default=30.0, help="give up waiting for memory after this many minutes")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    return ap


def wait_for_memory(a):
    t0 = time.time()
    while mem_avail_gb() < a.min_avail_gb:
        if time.time() - t0 > a.wait_max_min * 60:
            raise SystemExit(f"TIMEOUT: MemAvailable {mem_avail_gb():.1f} GB < {a.min_avail_gb} GB for {a.wait_max_min} min")
        log(f"waiting for memory: {mem_avail_gb():.1f} GB < {a.min_avail_gb} GB")
        time.sleep(60)


def run(a, quiet=False):
    """programmatic entry (used by reframe.py). returns list of (stage, action, reason)."""
    global MON
    a.src = os.path.abspath(a.src)
    a.features = os.path.abspath(a.features)
    a.yolo = os.path.abspath(a.yolo) if a.yolo and os.path.exists(a.yolo) else (a.yolo or default_yolo())
    W = Work(a.work, create=not a.dry_run)
    stages = [s.strip() for s in a.stages.split(",") if s.strip()]
    for s in stages:
        if s not in STAGES:
            raise SystemExit(f"unknown stage {s}; choose from {STAGES}")
    FT = load_features(a.features)
    M = make_meta(a)
    meta_p = W("meta.json")
    if not (os.path.exists(meta_p) and json.load(open(meta_p)) == M) and not a.dry_run:
        json.dump(M, open(meta_p, "w"), indent=1)
    plan = plan_stages(a, W, M, FT, stages)
    if not a.dry_run:
        os.nice(max(0, 10 - os.nice(0)))                      # nice -n 10 for the whole run
    if a.dry_run:
        for s, act, why in plan:
            print(f"  detect/{s:9s} {act.upper():4s} {why}")
        return plan
    todo = [s for s, act, _ in plan if act == "run"]
    for s, act, why in plan:
        log(f"stage {s}: {act} ({why})")
    if not todo:
        return plan
    if a.yolo and os.path.isabs(a.yolo) is False and "detect" in todo:
        os.makedirs(YOLO_CACHE, exist_ok=True)
        os.chdir(YOLO_CACHE)                                   # ultralytics downloads the bare name into cwd
    if "detect" in todo:
        wait_for_memory(a)
    MON = Monitor(W("gpu.log"))
    MON.start()
    t_all = time.monotonic()
    timings = {}
    try:
        st = load_state(W)
        for s in STAGES:
            if s not in todo:
                continue
            t0 = time.monotonic()
            RUN[s](a, W, M)
            timings[s] = round(time.monotonic() - t0, 1)
            key = stage_key(s, a, W, M, FT)
            st[s] = {"key": key, "seconds": timings[s]}
            save_state(W, st)
            log(f"stage {s}: done in {timings[s]} s")
    finally:
        MON.stop_ev.set()
        try:
            MON.sample()
        except Exception:
            pass
        peak = dict(MON.peak, stages_run=todo, timings_s=timings, total_s=round(time.monotonic() - t_all, 1),
                    gpu_total_mib=(Monitor.smi() or (0, 0, 0))[2])
        json.dump(peak, open(W("resource_peak.json"), "w"), indent=1)
        log("resource peak:", json.dumps(peak))
    return plan


def main():
    a = build_parser().parse_args()
    run(a)


def _resgate_main(fn, *a):
    """ResourceAdmissionLaw：重運算入口取全機資源租約（紅燈排隊、黃燈降併發；已在租約內則直通）。"""
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from resgate_client import lease
    with lease("depth", mem="4G", cpu=4):
        return fn(*a)


if __name__ == "__main__":
    _resgate_main(main)