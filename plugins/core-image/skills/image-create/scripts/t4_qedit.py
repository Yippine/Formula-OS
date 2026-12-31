"""T4 本人照直接編輯（image-create references/t4-self-portrait.md）。
Qwen-Image-Edit-2511（GGUF Q4_K_M＋Lightning）本機批次編輯。
用法：python3 qedit.py jobs.json outdir
jobs.json：[{name, images:[src 路徑…≤3], prompt, w, h, latent:"encode0"|"empty", seed, steps(8|4)}]
輸入暫存 ComfyUI input/zz_tmp_spr_*，跑完刪；記錄每張耗時與 VRAM 峰值到 outdir/timing.json。"""
import json, sys, time, shutil, pathlib, subprocess, threading, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comfyui_autostart import default_api  # noqa: E402
API = default_api()

def _comfy_app_dir():
    """ComfyUI 應用目錄：$COMFYUI_DIR（安裝根，image-create 環境 Gate 同一變數）下有 ComfyUI/ 子目錄就用它。"""
    import os, pathlib, sys as _s
    root = os.environ.get("COMFYUI_DIR")
    if not root:
        print("缺 COMFYUI_DIR（ComfyUI 安裝根，WSL 路徑；見 image-create 環境 Gate）", file=_s.stderr); _s.exit(2)
    r = pathlib.Path(root)
    return r / "ComfyUI" if (r / "ComfyUI" / "input").is_dir() else r
CUI = _comfy_app_dir()
UNET = "qwen-image-edit-2511-Q4_K_M.gguf"
def call(path, data=None):
    req = urllib.request.Request(API + path, data=json.dumps(data).encode() if data else None, headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())
def wait_idle():
    while True:
        q = call("/queue")
        if not q["queue_running"] and not q["queue_pending"]: return
        print("ComfyUI 忙（他窗工作），等待…", flush=True); time.sleep(30)
peak = [0]; stop = [False]
def vram_poll():
    while not stop[0]:
        try:
            v = int(subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"]).split()[0]); peak[0] = max(peak[0], v)
        except Exception: pass
        time.sleep(1)
def _body_guard(pos, neg):
    """BodyGuardLaw（SSOT＝KC .claude/skills/image-create/scripts/comfyui_generate.py body_guard；261107 r4 S-7）。"""
    import re
    if not re.search(r"tank[\s-]?top|sleeveless|off[\s-]?(the[\s-]?)?shoulder|camisole|singlet|背心|無袖|露肩|細肩帶|削肩", pos or "", re.I):
        return pos, neg
    if "slender arms" not in pos.lower():
        pos = pos.rstrip(", ") + ", slender arms, not muscular"
    if "muscular arms" not in (neg or "").lower():
        neg = ((neg or "").rstrip(", ") + ", " if (neg or "").strip() else "") + "muscular arms, bulky shoulders"
    return pos, neg


def wf(job, imgs):
    lora = f"Qwen-Image-Edit-2511-Lightning-{job.get('steps',8)}steps-V1.0-bf16.safetensors"
    p = {
     "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": UNET}},
     "2": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": lora, "strength_model": 1.0}},
     "3": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["2", 0], "shift": 3.1}},
     "4": {"class_type": "CFGNorm", "inputs": {"model": ["3", 0], "strength": 1.0}},
     "5": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_2.5_vl_7b_fp8_scaled.safetensors", "type": "qwen_image", "device": "default"}},
     "6": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
    }
    enc = {"clip": ["5", 0], "vae": ["6", 0]}
    for i, n in enumerate(imgs):
        p[f"i{i}"] = {"class_type": "LoadImage", "inputs": {"image": n}}
        enc[f"image{i+1}"] = [f"i{i}", 0]
    pos, neg = _body_guard(job["prompt"], job.get("neg", ""))
    p["7"] = {"class_type": "TextEncodeQwenImageEditPlus", "inputs": dict(enc, prompt=pos)}
    p["8"] = {"class_type": "TextEncodeQwenImageEditPlus", "inputs": dict(enc, prompt=neg)}
    p["7r"] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": ["7", 0], "reference_latents_method": "index_timestep_zero"}}
    p["8r"] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": ["8", 0], "reference_latents_method": "index_timestep_zero"}}
    if job.get("latent", "encode0") == "encode0":
        p["9s"] = {"class_type": "ImageScale", "inputs": {"image": ["i0", 0], "upscale_method": "lanczos", "width": job["w"], "height": job["h"], "crop": "center"}}
        p["9"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["9s", 0], "vae": ["6", 0]}}
    else:
        p["9"] = {"class_type": "EmptySD3LatentImage", "inputs": {"width": job["w"], "height": job["h"], "batch_size": 1}}
    p["10"] = {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["7r", 0], "negative": ["8r", 0], "latent_image": ["9", 0],
               "seed": job.get("seed", 42), "steps": job.get("steps", 8), "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}}
    p["11"] = {"class_type": "VAEDecode", "inputs": {"samples": ["10", 0], "vae": ["6", 0]}}
    p["12"] = {"class_type": "SaveImage", "inputs": {"images": ["11", 0], "filename_prefix": f"zz_tmp_spr/{job['name']}"}}
    return p
jobs = json.load(open(sys.argv[1])); out = pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
tfile = out / "timing.json"; timing = json.loads(tfile.read_text()) if tfile.exists() else {}
th = threading.Thread(target=vram_poll, daemon=True); th.start()
tmp_inputs = []
try:
    for job in jobs:
        if (out / f"{job['name']}.png").exists() and not job.get("force"): print("skip", job["name"]); continue
        names = []
        for j, src in enumerate(job["images"]):
            n = f"zz_tmp_spr_{job['name']}_{j}{pathlib.Path(src).suffix}"; shutil.copy(src, CUI / "input" / n); tmp_inputs.append(CUI / "input" / n); names.append(n)
        wait_idle(); peak[0] = 0; t0 = time.time()
        pid = call("/prompt", {"prompt": wf(job, names), "client_id": "self-portrait-retouch-i03"})["prompt_id"]
        while True:
            time.sleep(3); h = call(f"/history/{pid}")
            if pid in h: break
        st = h[pid].get("status", {}); dt = round(time.time() - t0, 1)
        if st.get("status_str") == "error": print("ERROR", job["name"], json.dumps(st)[:2500], flush=True); continue
        for o in h[pid]["outputs"].values():
            for im in o.get("images", []):
                f = CUI / "output" / im["subfolder"] / im["filename"]; shutil.move(str(f), out / f"{job['name']}.png")
        timing[job["name"]] = {"sec": dt, "vram_peak_mib": peak[0]}; tfile.write_text(json.dumps(timing, indent=1))
        print("done", job["name"], dt, "s", "peak", peak[0], "MiB", flush=True)
finally:
    stop[0] = True
    for f in tmp_inputs: f.unlink(missing_ok=True)
    d = CUI / "output" / "zz_tmp_spr"
    if d.exists() and not any(d.iterdir()): d.rmdir()
