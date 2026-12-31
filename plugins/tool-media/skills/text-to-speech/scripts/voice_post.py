#!/usr/bin/env python3
"""voice_post.py — VoicePresetLaw 後期鏈執行器（通用；配方參數一律由呼叫端傳入，本檔不含任何個人參數）。

直譯器＝VOICE_ENH_PYTHON（需 numpy／scipy／librosa／soundfile；wpe 另需 nara_wpe（MIT），deepfilter 另需 deepfilternet（MIT／Apache-2.0））；
外部工具＝ffmpeg（atempo、rubberband、loudnorm、ebur128）。

用法：
  voice_post.py --plan plan.json in.wav out.wav      # 單次
  voice_post.py --serve                              # 常駐：一行 JSON {in, out, ops, sample_rate} → 一行 {ok, info|err}
plan.json＝{"sample_rate": 48000, "ops": [{"op": "wpe", ...}, ...]}；op 依序執行，見 OPS。
"""
import json
import os
import re
import subprocess
import sys
import tempfile

import numpy as np

SR = 48000


class PostError(RuntimeError):
    pass


def _need(mod, hint):
    try:
        return __import__(mod)
    except ImportError as e:
        raise PostError(f"缺套件 {mod}（{hint}）；請把 VOICE_ENH_PYTHON 指向已安裝的 venv") from e


def ff(args):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", os.environ.get("VOICE_POST_THREADS", "8")] + args,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise PostError(f"ffmpeg 失敗：{r.stderr.strip()[-300:]}")


def rd(path, sr):
    librosa = _need("librosa", "pip install librosa")
    x, _ = librosa.load(path, sr=sr, mono=True)
    return x.astype(np.float32)


def wr(path, x, sr):
    sf = _need("soundfile", "pip install soundfile")
    sf.write(path, np.asarray(x, np.float32), sr, subtype="FLOAT")


# ---- 各 op（x: float32 單聲道，sr 固定為 plan.sample_rate） ----

def op_wpe(x, sr, taps=20, delay=3, iterations=3, **_):
    """去混響：WPE（加權預測誤差，nara_wpe）。"""
    _need("nara_wpe", "pip install nara_wpe")
    from nara_wpe.utils import istft, stft
    from nara_wpe.wpe import wpe
    Y = stft(x[None], size=1024, shift=256).transpose(2, 0, 1)
    Z = wpe(Y, taps=int(taps), delay=int(delay), iterations=int(iterations), statistics_mode="full")
    y = istft(Z.transpose(1, 2, 0), size=1024, shift=256)[0][: len(x)]
    return np.pad(y, (0, len(x) - len(y))).astype(np.float32)


_DF = None


def op_deepfilter(x, sr, atten_lim_db=None, **_):
    """去噪／去殘響：DeepFilterNet3；atten_lim_db＝最大衰減（越小越保守，None＝全力）。模型取樣率 48 kHz。"""
    global _DF
    _need("df", "pip install deepfilternet")
    import torch
    from df.enhance import enhance, init_df
    if _DF is None:
        _DF = init_df(log_level="ERROR")[:2]
    m, st = _DF
    xin = x if sr == 48000 else _resample(x, sr, 48000)
    y = enhance(m, st, torch.from_numpy(xin)[None], atten_lim_db=atten_lim_db)[0].numpy().astype(np.float32)
    return y if sr == 48000 else _resample(y, 48000, sr)


def _resample(x, a, b):
    librosa = _need("librosa", "pip install librosa")
    return librosa.resample(x, orig_sr=a, target_sr=b).astype(np.float32)


def op_compact_pauses(x, sr, max_gap_sec=0.40, keep_sec=0.38, floor_db=-35.0, **_):
    """句內停頓壓縮：短時能量低於峰值 floor_db 的連續靜音若長於 max_gap_sec，縮成 keep_sec（只動靜音不動語音）。"""
    h = int(sr * 0.02); n = len(x) // h
    if n < 2:
        return x
    e = np.sqrt(np.mean(x[: n * h].reshape(n, h) ** 2, 1) + 1e-12)
    v = 20 * np.log10(e / e.max()) > floor_db
    idx = np.flatnonzero(v)
    if not len(idx):
        return x
    a, b = idx[0], idx[-1]; segs, i = [], max(0, a - 3)
    while i <= b:
        if not v[i]:
            j = i
            while j <= b and not v[j]:
                j += 1
            g = j - i; k = g if g * 0.02 <= max_gap_sec else int(keep_sec / 0.02)
            segs.append(x[i * h: (i + k) * h]); i = j
        else:
            segs.append(x[i * h: (i + 1) * h]); i += 1
    segs.append(x[(b + 1) * h: (b + 6) * h])
    return np.concatenate(segs).astype(np.float32)


def _ff_filter(x, sr, af):
    with tempfile.TemporaryDirectory() as d:
        a, b = f"{d}/a.wav", f"{d}/b.wav"
        wr(a, x, sr); ff(["-i", a, "-af", af, "-ar", str(sr), "-ac", "1", "-c:a", "pcm_f32le", b])
        return rd(b, sr)


def op_tempo(x, sr, factor=1.0, method="atempo", **_):
    """變速不變調：atempo（WSOLA，字頭字尾較清楚）｜rubberband（transients=smooth）。"""
    f = float(factor)
    if abs(f - 1.0) < 1e-4:
        return x
    if method == "atempo":
        return _ff_filter(x, sr, f"atempo={f:.4f}")
    if method == "rubberband":
        return _ff_filter(x, sr, f"rubberband=tempo={f:.4f}:transients=smooth")
    raise PostError(f"tempo.method 只支援 atempo｜rubberband（收到 {method}）")


def op_pitch(x, sr, semitones=0.0, **_):
    """變調（半音），保留共振峰（rubberband formant=preserved）。"""
    s = float(semitones)
    if abs(s) < 1e-6:
        return x
    return _ff_filter(x, sr, f"rubberband=pitch={2 ** (s / 12):.5f}:formant=preserved:transients=smooth")


def op_ffmpeg(x, sr, filter="anull", **_):  # noqa: A002
    """任意 ffmpeg -af 濾鏡鏈（壓縮、EQ、de-ess、低通、降噪閘等）。"""
    return _ff_filter(x, sr, filter)


def op_echo(x, sr, delays_ms=(), decays=(), in_gain=1.0, out_gain=1.0, **_):
    """混響量：多次早期回音（ffmpeg aecho）；decays 越小混響越輕。"""
    if not delays_ms:
        return x
    if len(delays_ms) != len(decays):
        raise PostError("echo.delays_ms 與 echo.decays 長度須相同")
    d = "|".join(f"{float(v):g}" for v in delays_ms); g = "|".join(f"{float(v):g}" for v in decays)
    return _ff_filter(x, sr, f"aecho={in_gain}:{out_gain}:{d}:{g}")


def _ltas(x, sr):
    librosa = _need("librosa", "pip install librosa")
    S = np.abs(librosa.stft(x, n_fft=4096, hop_length=1024)) ** 2
    e = 10 * np.log10(S.sum(0) + 1e-12); v = e > np.percentile(e, 90) - 25
    return S[:, v].mean(1)


def _smooth_oct(fr, L, frac=1.0):
    out = np.empty_like(L)
    for i, f in enumerate(fr):
        f = max(f, 20); m = (fr >= f / 2 ** (0.5 / frac)) & (fr <= f * 2 ** (0.5 / frac)); out[i] = L[m].mean()
    return out


def op_match_eq(x, sr, target=None, strength=1.0, limit_db=6.0, lo_hz=60, hi_hz=11000, smoothing_oct=1.0, **_):
    """Match EQ：以 target 檔的長期平均頻譜為目標曲線，smoothing_oct 倍頻平滑、±limit_db 夾限、乘 strength，線性相位 FIR；
    只改形狀不改總量（150 Hz–4 kHz 平均差歸零）。"""
    if not target or not os.path.exists(target):
        raise PostError(f"match_eq.target 不存在：{target}")
    librosa = _need("librosa", "pip install librosa"); _need("scipy", "pip install scipy")
    import scipy.signal as ss
    tgt = rd(target, sr); fr = librosa.fft_frequencies(sr=sr, n_fft=4096)
    d = 10 * np.log10(_smooth_oct(fr, _ltas(tgt, sr), smoothing_oct) + 1e-20) - \
        10 * np.log10(_smooth_oct(fr, _ltas(x, sr), smoothing_oct) + 1e-20)
    band = (fr >= 150) & (fr <= 4000); d -= d[band].mean()
    d = np.clip(d, -limit_db, limit_db) * float(strength)
    d[fr < lo_hz] = d[np.argmax(fr >= lo_hz)]; d[fr > hi_hz] = d[np.argmax(fr >= hi_hz)]
    h = ss.firwin2(2047, fr / (sr / 2), 10 ** (d / 20))
    return ss.fftconvolve(x, h, "same").astype(np.float32)


def op_expander(x, sr, max_att_db=12.0, threshold_db=-28.0, ratio=3.0, attack=0.003, release=0.08, hold=0.04, **_):
    """向下擴展器：短時能量低於峰值 threshold_db 時按 ratio 往下壓、最多 max_att_db（只壓字間殘響尾巴；往前看 hold 防切字頭）。"""
    h = 240 * sr // 48000 or 1; n = len(x) // h + 1; xp = np.pad(x, (0, n * h - len(x)))
    e = 10 * np.log10(np.mean(xp.reshape(n, h) ** 2, 1) + 1e-12)
    e = np.maximum.accumulate(np.r_[e[None], [np.roll(e, -k) for k in range(1, int(hold * sr / h) + 1)]][::-1], 0)[-1]
    lv = e - e.max(); g = -np.minimum(max_att_db, np.maximum(0, (threshold_db - lv) * (ratio - 1)))
    sm = np.empty_like(g); c = 0.0; aa = np.exp(-h / sr / attack); rr = np.exp(-h / sr / release)
    for i, v in enumerate(g):
        k = aa if v < c else rr; c = k * c + (1 - k) * v; sm[i] = c
    gs = np.interp(np.arange(len(x)), np.arange(n) * h + h / 2, sm)
    return (x * 10 ** (gs / 20)).astype(np.float32)


OPS = {"wpe": op_wpe, "deepfilter": op_deepfilter, "compact_pauses": op_compact_pauses, "tempo": op_tempo,
       "pitch": op_pitch, "ffmpeg": op_ffmpeg, "echo": op_echo, "match_eq": op_match_eq, "expander": op_expander}


def lufs(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    if not m:
        raise PostError(f"無法量測響度：{path}")
    return float(m[-1])


def loudness(src, out, sr, lufs_target=-16.0, true_peak=-1.5, lra=7.0, trim=False, limit=0.84):
    """loudnorm（EBU R128 單趟）；trim＝再量一次補靜態增益＋限幅（loudnorm 對短檔不準時用）。"""
    ff(["-i", src, "-af", f"loudnorm=I={lufs_target}:TP={true_peak}:LRA={lra},aresample={sr}", "-ac", "1", out])
    if trim:
        g = float(lufs_target) - lufs(out)
        ff(["-i", out, "-af", f"volume={g:.2f}dB,alimiter=limit={limit}:level=false", "-ar", str(sr), out + ".g.wav"])
        os.replace(out + ".g.wav", out)


def run_plan(src, out, ops, sample_rate=SR, loud=None):
    """依序執行 ops，最後做響度（loud＝{lufs, true_peak, lra, trim} 或 None）。回傳 info。"""
    sr = int(sample_rate); x = rd(src, sr); done = []
    for o in ops:
        name = o.get("op")
        if name not in OPS:
            raise PostError(f"未知後期 op：{name}（支援 {sorted(OPS)}）")
        x = OPS[name](x, sr, **{k: v for k, v in o.items() if k != "op"}); done.append(name)
    if loud:
        with tempfile.TemporaryDirectory() as d:
            mid = f"{d}/mid.wav"; wr(mid, x, sr)
            loudness(mid, out, sr, loud.get("lufs", -16.0), loud.get("true_peak", -1.5), loud.get("lra", 7.0),
                     bool(loud.get("trim", False)), loud.get("limit", 0.84))
        done.append("loudness")
    else:
        sf = _need("soundfile", "pip install soundfile"); sf.write(out, x, sr, subtype="PCM_16")
    return {"ops": done, "sec": round(len(x) / sr, 3)}


def serve():
    outp = os.fdopen(os.dup(1), "w"); os.dup2(2, 1)
    for line in sys.stdin:
        req = json.loads(line)
        try:
            info = run_plan(req["in"], req["out"], req.get("ops", []), req.get("sample_rate", SR), req.get("loudness"))
            outp.write(json.dumps({"ok": True, "info": info}, ensure_ascii=False) + "\n")
        except Exception as e:  # noqa: BLE001
            outp.write(json.dumps({"ok": False, "err": f"{type(e).__name__}: {e}"[-400:]}, ensure_ascii=False) + "\n")
        outp.flush()


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--serve"]:
        serve()
    elif len(a) == 4 and a[0] == "--plan":
        p = json.load(open(a[1], encoding="utf-8"))
        print(json.dumps(run_plan(a[2], a[3], p.get("ops", []), p.get("sample_rate", SR), p.get("loudness")), ensure_ascii=False))
    else:
        print(__doc__, file=sys.stderr); sys.exit(1)
