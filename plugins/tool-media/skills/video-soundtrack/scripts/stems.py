#!/usr/bin/env python3
"""歌曲分軌 → stems/{vocals,drums,bass,other}.wav（Demucs htdemucs_ft，MIT；GPU 優先、CPU 後備）。
環境：torch＋demucs 的 venv（重用 voice-extract：$VOICE_EXTRACT_PYTHON；或 $FOS_STEMS_PYTHON）；本腳本以該 python 執行。
用法：$VOICE_EXTRACT_PYTHON stems.py <song> --out <dir> [--model htdemucs_ft] [--shifts 1]
時間軸＝ffmpeg 解碼（mp3 依 LAME 標頭無縫去 encoder delay）＝成片時間；分軌與原曲逐樣本對齊，下游 beats.py --stems／lyrics_align.py 共用。
"""
import argparse, json, subprocess, sys, time
from pathlib import Path


def decode(src, sr=44100):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("song"); ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="htdemucs_ft"); ap.add_argument("--shifts", type=int, default=1)
    a = ap.parse_args()
    import numpy as np, torch, soundfile as sf
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    x = decode(a.song)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    m = get_model(a.model); m.to(dev).eval()
    wav = torch.from_numpy(x.T).float()
    ref = wav.mean(0); mu, sd = ref.mean(), ref.std() + 1e-8
    with torch.no_grad():
        y = apply_model(m, ((wav - mu) / sd)[None].to(dev), shifts=a.shifts, split=True, overlap=0.25, progress=False)[0]
    y = (y * sd + mu).cpu().numpy()
    files = {}
    for name, s in zip(m.sources, y):
        p = out / f"{name}.wav"; sf.write(p, s.T, m.samplerate, subtype="FLOAT"); files[name] = p.name
    meta = {"source": str(a.song), "model": a.model, "license": "MIT (facebookresearch/demucs)", "sr": m.samplerate,
            "samples": int(x.shape[0]), "duration_s": round(x.shape[0] / 44100, 3), "device": dev, "wall_s": round(time.time() - t0, 1), "stems": files}
    (out / "stems.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from resgate_client import lease   # ResourceAdmissionLaw：全機租約（被 resgate run／上層租約包住時直通）
    with lease("audio", mem="6G", cpu=4, vram="4G", key="stems"):
        main()
