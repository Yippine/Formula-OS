#!/usr/bin/env python3
"""T4 首尾幀影片（image-create references/t4-self-portrait.md 第 6 步）。
WAN 2.2 I2V A14B Q5 GGUF＋lightx2v Seko 4 步，WanFirstLastFrameToVideo 首尾幀（本機 ComfyUI API）。
用法：wan_flf.py <A.png> <B.png> <out_dir> "<motion prompt>" [--w 480 --h 832 --frames 33 --seed 7]
輸出 f_###.png（16 fps）＋workflow.api.json＋timing.json（含 VRAM 峰值）；輸入暫存 zz_tmp_spr_flf_*，跑完刪。"""
import argparse, json, os, shutil, time, urllib.request, uuid, glob, subprocess, threading
ap = argparse.ArgumentParser()
ap.add_argument('a'); ap.add_argument('b'); ap.add_argument('out'); ap.add_argument('prompt')
ap.add_argument('--w', type=int, default=480); ap.add_argument('--h', type=int, default=832)
ap.add_argument('--frames', type=int, default=33); ap.add_argument('--seed', type=int, default=7)
ap.add_argument('--api', default=None)
a = ap.parse_args()
if not a.api:
    import sys as _sys
    _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from comfyui_autostart import default_api
    a.api = default_api()

def _comfy_app_dir():
    """ComfyUI 應用目錄：$COMFYUI_DIR（安裝根，image-create 環境 Gate 同一變數）下有 ComfyUI/ 子目錄就用它。"""
    import os, pathlib, sys as _s
    root = os.environ.get("COMFYUI_DIR")
    if not root:
        print("缺 COMFYUI_DIR（ComfyUI 安裝根，WSL 路徑；見 image-create 環境 Gate）", file=_s.stderr); _s.exit(2)
    r = pathlib.Path(root)
    return r / "ComfyUI" if (r / "ComfyUI" / "input").is_dir() else r
CDIR = str(_comfy_app_dir())
NEG = "色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走，裸体，文字"
tag = 'zz_tmp_spr_flf_' + uuid.uuid4().hex[:8]
for src in (a.a, a.b):
    if not os.path.isfile(src): raise FileNotFoundError(src)
LH = 'Wan2.2-I2V-A14B-4steps-lora-rank64-Seko-V1_high_noise.safetensors'
LL = 'Wan2.2-I2V-A14B-4steps-lora-rank64-Seko-V1_low_noise.safetensors'
P = {
 "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "Wan2.2-I2V-A14B-HighNoise-Q5_K_M.gguf"}},
 "2": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "Wan2.2-I2V-A14B-LowNoise-Q5_K_M.gguf"}},
 "21": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": LH, "strength_model": 1.0}},
 "22": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["2", 0], "lora_name": LL, "strength_model": 1.0}},
 "23": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["21", 0], "shift": 5.0}},
 "24": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["22", 0], "shift": 5.0}},
 "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan", "device": "default"}},
 "4": {"class_type": "VAELoader", "inputs": {"vae_name": "wan_2.1_vae.safetensors"}},
 "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["3", 0], "text": a.prompt}},
 "6": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["3", 0], "text": NEG}},
 "7": {"class_type": "LoadImage", "inputs": {"image": f"{tag}_A.png"}},
 "7b": {"class_type": "LoadImage", "inputs": {"image": f"{tag}_B.png"}},
 "8": {"class_type": "WanFirstLastFrameToVideo", "inputs": {"positive": ["5", 0], "negative": ["6", 0], "vae": ["4", 0], "start_image": ["7", 0], "end_image": ["7b", 0], "width": a.w, "height": a.h, "length": a.frames, "batch_size": 1}},
 "9": {"class_type": "KSamplerAdvanced", "inputs": {"model": ["23", 0], "add_noise": "enable", "noise_seed": a.seed, "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "positive": ["8", 0], "negative": ["8", 1], "latent_image": ["8", 2], "start_at_step": 0, "end_at_step": 2, "return_with_leftover_noise": "enable"}},
 "10": {"class_type": "KSamplerAdvanced", "inputs": {"model": ["24", 0], "add_noise": "disable", "noise_seed": a.seed, "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "positive": ["8", 0], "negative": ["8", 1], "latent_image": ["9", 0], "start_at_step": 2, "end_at_step": 10000, "return_with_leftover_noise": "disable"}},
 "11": {"class_type": "VAEDecode", "inputs": {"samples": ["10", 0], "vae": ["4", 0]}},
 "12": {"class_type": "SaveImage", "inputs": {"images": ["11", 0], "filename_prefix": tag}},
}
os.makedirs(a.out, exist_ok=True)
json.dump({"prompt": P}, open(f'{a.out}/workflow.api.json', 'w'), ensure_ascii=False, indent=1)
def q(): return json.load(urllib.request.urlopen(a.api + '/queue'))
while True:
    s = q()
    if not s['queue_running'] and not s['queue_pending']: break
    print('ComfyUI 忙，等待…', flush=True); time.sleep(30)
peak = [0]; stop = [False]
def poll():
    while not stop[0]:
        try: peak[0] = max(peak[0], int(subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"]).split()[0]))
        except Exception: pass
        time.sleep(1)
threading.Thread(target=poll, daemon=True).start()
t0 = time.time()
try:
    for s, src in (('A', a.a), ('B', a.b)): shutil.copy(src, f'{CDIR}/input/{tag}_{s}.png')
    req = urllib.request.Request(a.api + '/prompt', data=json.dumps({"prompt": P, "client_id": tag}).encode(), headers={'Content-Type': 'application/json'})
    pid = json.load(urllib.request.urlopen(req))['prompt_id']
    while True:
        time.sleep(3)
        h = json.load(urllib.request.urlopen(f'{a.api}/history/{pid}'))
        if pid in h:
            st = h[pid].get('status', {})
            if st.get('status_str') == 'error': print(json.dumps(st)[:2000]); raise SystemExit(1)
            if st.get('completed'): break
        if time.time() - t0 > 3600: raise SystemExit('timeout')
    fr = sorted(glob.glob(f'{CDIR}/output/{tag}_*.png'))
    for i, f in enumerate(fr): shutil.move(f, f'{a.out}/f_{i:03d}.png')
finally:
    stop[0] = True
    for s in 'AB':
        try: os.remove(f'{CDIR}/input/{tag}_{s}.png')
        except FileNotFoundError: pass
json.dump({"wall_s": round(time.time() - t0, 1), "frames": len(fr), "vram_peak_mib": peak[0]}, open(f'{a.out}/timing.json', 'w'))
print(json.dumps({"out": a.out, "frames": len(fr), "wall_s": round(time.time() - t0, 1), "vram_peak_mib": peak[0]}))
