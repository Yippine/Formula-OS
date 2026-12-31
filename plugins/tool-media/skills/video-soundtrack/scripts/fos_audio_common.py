#!/usr/bin/env python3
"""video-soundtrack 共用工具。環境：~/.cache/venvs/fos-audio（librosa numpy scipy soundfile requests）。"""
import hashlib, json, os, re, subprocess, tempfile
from pathlib import Path

AUDIO_VENV = Path(os.environ.get("FOS_AUDIO_PYTHON") or Path.home() / ".cache" / "venvs" / "fos-audio" / "bin" / "python")
AUDIO_DEPS = ("numpy", "scipy", "soundfile")


def ensure_audio_env(script, deps=AUDIO_DEPS):
    """缺音訊依賴時（工具回饋 261107 #4）：以腳本身分執行 → 有 fos-audio venv 就自動改用它重新執行，沒有就 exit 2 並印出該用的環境；
    被 import（測試等）→ 不動作，讓原 ImportError 照常拋出（pytest.importorskip 可接）。只用標準庫。"""
    import importlib.util, sys
    missing = [d for d in deps if importlib.util.find_spec(d) is None]
    if not missing:
        return
    if not sys.argv or Path(sys.argv[0]).resolve() != Path(script).resolve():
        return
    if AUDIO_VENV.exists() and Path(sys.prefix) != AUDIO_VENV.parent.parent and not os.environ.get("_FOS_AUDIO_REEXEC"):   # 比 sys.prefix：venv 的 python 常是系統 python 的符號連結，resolve 後相同
        os.environ["_FOS_AUDIO_REEXEC"] = "1"
        os.execv(str(AUDIO_VENV), [str(AUDIO_VENV), str(Path(script).resolve()), *sys.argv[1:]])
    req = Path(script).resolve().parent / "requirements.txt"
    print(f"ERROR: {Path(script).name} 缺 {', '.join(missing)}（目前直譯器 {sys.executable}）。\n"
          f"  請用 fos-audio 環境執行：{AUDIO_VENV} {Path(script).name} ...\n"
          f"  尚未建立：python3 -m venv {AUDIO_VENV.parent.parent} && {AUDIO_VENV.parent / 'pip'} install -r {req}",
          file=sys.stderr)
    raise SystemExit(2)


MEDIA = Path(os.environ.get("FOS_MEDIA_DIR", str(Path.home() / ".cache" / "fos-media")))
LEDGER = MEDIA / "library.ledger.json"
SR = 48000


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_json(p, default):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def load_library():
    d = load_json(LEDGER, [])
    return d["rows"] if isinstance(d, dict) else d


def decode_to_wav(src, dst, sr=SR, channels=2):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", str(channels),
                    "-ar", str(sr), "-c:a", "pcm_f32le", str(dst)], check=True)


def load_audio(src, sr=SR, channels=2):
    """任意格式 → float32 ndarray (n, channels)，經 ffmpeg 解碼。"""
    import soundfile as sf
    with tempfile.TemporaryDirectory() as td:
        w = Path(td) / "x.wav"
        decode_to_wav(src, w, sr, channels)
        data, _ = sf.read(str(w), dtype="float32", always_2d=True)
    return data


def measure_loudness(wav, target_i=-14.0, target_tp=-1.5, lra=11.0):
    """ffmpeg loudnorm 第一段（量測）→ dict(input_i, input_tp, input_lra, input_thresh, target_offset)。"""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(wav), "-af",
                        f"loudnorm=I={target_i}:TP={target_tp}:LRA={lra}:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        raise RuntimeError("loudnorm 量測失敗：" + r.stderr[-400:])
    j = json.loads(m.group(0))
    return {k: float(v) for k, v in j.items() if k != "normalization_type"}


def estimate_bpm(y, sr=22050, hop=256):
    """穩健 BPM：以 log-normal 先驗選八度 → 以拍間隔中位數精修。
    回傳 (bpm, beat_times_s, onset_env, conf)；八度仍可能與人耳不同，故另附 alt（半/倍速）。"""
    import librosa, numpy as np
    env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    t0 = float(np.atleast_1d(librosa.feature.tempo(onset_envelope=env, sr=sr, hop_length=hop,
                                                          start_bpm=105, std_bpm=0.8, max_tempo=190))[0])
    _, bf = librosa.beat.beat_track(onset_envelope=env, sr=sr, hop_length=hop, start_bpm=t0, tightness=200)
    bt = librosa.frames_to_time(bf, sr=sr, hop_length=hop)
    bpm = t0
    if len(bt) > 8:
        b = 60.0 / float(np.median(np.diff(bt)))
        if abs(b - t0) / t0 < 0.06:
            bpm = b
    bpm = refine_bpm(env, bpm, sr, hop)
    return bpm, bt, env, t0


def refine_bpm(env, bpm, sr=22050, hop=256, span=0.03):
    """長延遲自相關校正拍週期（261204）：在 8、16、32、64 拍的延遲附近找自相關峰，週期＝峰位／拍數。
    拍間隔中位數的解析度只有一個分析格（hop／sr），整首累積會偏：《Fusion》估 107.7、實際 106.67，42 拍偏 0.2 秒。
    校正量超過 span（預設 3%）或片段太短 → 原值退回。"""
    import numpy as np
    e = np.asarray(env, dtype=np.float64)
    e = e - e.mean()
    n = len(e)
    if n < 64 or bpm <= 0:
        return bpm
    p0 = 60.0 / bpm * sr / hop          # 週期（分析格）
    p = p0
    f = np.fft.rfft(e, 2 * n)
    ac = np.fft.irfft(f * np.conj(f))[:n]
    for k in (8, 16, 32, 64):
        if k * p * (1 + span) >= n * 0.6:
            break
        w = max(2.0, 1.5 * p0 * 0.01 * k) if k > 8 else k * p * span   # 首輪搜尋 ±span，之後只在已收斂的位置附近找
        lo, hi = int(max(1, np.floor(k * p - w))), int(min(n - 2, np.ceil(k * p + w)))
        if hi - lo < 2:
            break
        i = lo + int(np.argmax(ac[lo:hi + 1]))
        a, b, c = ac[i - 1], ac[i], ac[i + 1]
        d = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) != 0 else 0.0   # 拋物線內插
        p = (i + float(np.clip(d, -1, 1))) / k
    if abs(p - p0) / p0 > span:
        return bpm
    return 60.0 * sr / hop / p
