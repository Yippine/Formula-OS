"""video-endcard-template 噴發音效（只用 numpy＋ffmpeg）。依變體名分派 sfx_{variant}；沒有對應函式 → sfx_generic。
輸入＝頁面匯出的事件 window.__endcard（parts 的解析軌跡參數），輸出 48 kHz 16-bit stereo wav，長度＝一個循環。
- coins：程式合成（噴出輕叮＋落地／彈跳叮噹＋嘩啦底噪；來源 i34 r10u_sfx.py，無外部素材）。
- bills：真實數鈔錄音顆粒重組（sfx_bank＝CC0 錄音資料夾，見 creator-profile）；沒有素材庫 → 改用程式合成的紙張沙沙。
  r12 修正：翻面聲只在噴出後 flip_window 秒內、最後一波起算 tail 秒後 tail_fade 秒淡到靜音（r11 尾巴拖到 4.6 s）。
新增變體：在本檔加 def sfx_{name}(ev, cfg, rng) -> (L, R) 即可。同家族精緻版以連字號命名（coins-lux、bills-lux）→ 自動沿用連字號前的 sfx_{家族}。
用法（單獨測）：python3 endcard_sfx.py events.json out.wav [--bank DIR] [--json]"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000


# ---------- 共用 ----------
def pan(x):
    p = np.clip(x / 1920, 0, 1)
    return np.cos(p * np.pi / 2) * 1.2, np.sin(p * np.pi / 2) * 1.2


def bandnoise(rng, n, lo, hi):
    w = rng.standard_normal(n); F = np.fft.rfft(w); f = np.fft.rfftfreq(n, 1 / SR)
    F[(f < lo) | (f > hi)] = 0
    s = np.fft.irfft(F, n); return s / (np.abs(s).max() + 1e-9)


def biquad_lp(x, fc, q=0.7071):
    """二階低通（RBJ，Q=0.7071＝Butterworth）；只用在短顆粒。"""
    w0 = 2 * np.pi * fc / SR; al = np.sin(w0) / (2 * q); c = np.cos(w0)
    b0, b1, b2, a0, a1, a2 = (1 - c) / 2, 1 - c, (1 - c) / 2, 1 + al, -2 * c, 1 - al
    b0, b1, b2, a1, a2 = b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0
    y = np.zeros_like(x); x1 = x2 = y1 = y2 = 0.0
    for i, v in enumerate(x):
        o = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, v, y1, o; y[i] = o
    return y


def write_wav(path, st, peak=0.89):
    st = st / (np.abs(st).max() + 1e-9) * peak
    tmp = Path(str(path) + ".tmp")
    with wave.open(str(tmp), "wb") as wv:
        wv.setnchannels(2); wv.setsampwidth(2); wv.setframerate(SR)
        wv.writeframes((st * 32767).astype("<i2").tobytes())
    tmp.replace(path)


def waves_of(parts, gap=0.35):
    parts = sorted(parts, key=lambda p: p["t0"]); out, cur = [], [parts[0]]
    for p in parts[1:]:
        if p["t0"] - cur[-1]["t0"] > gap: out.append(cur); cur = [p]
        else: cur.append(p)
    out.append(cur); return out


def tail_env(ev, cfg, N):
    """收尾包絡：最後一波起算 tail 秒開始、tail_fade 秒內平方淡到 0；同時乘畫面淡出（alpha²）。"""
    tt = np.arange(N) / SR
    last = max(min(p["t0"] for p in g) for g in waves_of(ev["parts"]))
    t1 = last + cfg.get("tail", 0.75); t2 = t1 + cfg.get("tail_fade", 0.45)
    env = np.clip((t2 - tt) / (t2 - t1), 0, 1) ** 2
    f0, f1 = ev.get("fade", [ev["loop"] - 0.4, ev["loop"]])
    env *= np.where(tt > f0, np.clip(1 - (tt - f0) / (f1 - f0), 0, 1), 1.0) ** 2
    return env


# ---------- coins：程式合成（r10u 原樣） ----------
def sfx_coins(ev, cfg, _rng=None):
    loop = ev["loop"]; N = int(SR * loop); parts = ev["parts"]
    rng = np.random.default_rng(34091)
    L = np.zeros(N); R = np.zeros(N)

    def add(sig, t, x):                       # 循環：尾巴繞回開頭，loop 無縫
        i = int(t * SR) % N; gl, gr = pan(x); idx = (np.arange(len(sig)) + i) % N
        np.add.at(L, idx, sig * gl); np.add.at(R, idx, sig * gr)

    def ting(dur, base, decay, amp):
        t = np.arange(int(dur * SR)) / SR
        ratios = [1.0, 2.76, 5.40, 8.93]          # 薄金屬片的非諧波模態
        s = sum((0.9 / (k + 1)) * np.sin(2 * np.pi * base * r * (1 + rng.uniform(-0.01, 0.01)) * t + rng.uniform(0, 6.28)) * np.exp(-t / (decay / (1 + 0.5 * k)))
                for k, r in enumerate(ratios))
        s += 0.25 * bandnoise(rng, len(t), 3000, 12000) * np.exp(-t / 0.004)
        return amp * s * np.minimum(1, t / 0.0008)

    ledge_y = (ev.get("ledge") or {}).get("y", -1)
    for p in parts:
        add(ting(0.12, rng.uniform(1800, 2600), 0.035, 0.10), p["t0"] + rng.uniform(0, 0.02), p["x0"])
        segs = p.get("segs", []); a = 0.17; f0 = rng.uniform(2300, 3400)
        for k, q in enumerate(segs[1:]):
            if p["t0"] + q["t"] > loop - 0.05: break
            wood = ledge_y > 0 and q["y"] < ledge_y + 41      # 落在平台（樹樁）上較悶
            add(ting(0.45, f0 * (1 + 0.03 * k) * (0.8 if wood else 1), 0.05 if wood else 0.12, a * (0.7 if wood else 1)), p["t0"] + q["t"], q["x"])
            a *= 0.42
    env = np.zeros(N); tt = np.arange(N) / SR
    for p in parts: env += np.exp(-((tt - p["t0"] - 0.04) / 0.06) ** 2)
    env = env / (env.max() + 1e-9)
    shimmer = bandnoise(rng, N, 2500, 9000) * 0.35 + bandnoise(rng, N, 900, 2500) * 0.15
    grain = np.repeat(rng.uniform(0.3, 1.0, N // 240 + 1), 240)[:N]
    gl, gr = pan(np.mean([p["x0"] for p in parts])); L += shimmer * grain * env * 0.20 * gl; R += shimmer * grain * env * 0.20 * gr
    st = np.stack([L, R], 1)
    st[-int(0.06 * SR):] *= np.linspace(1, 0, int(0.06 * SR))[:, None]
    st[:int(0.005 * SR)] *= np.linspace(0, 1, int(0.005 * SR))[:, None]
    return st, 0.707


# ---------- bills：真實數鈔錄音顆粒（r11）＋r12 收尾 ----------
SWISH_CUTS = [(40952, .25, .52), (40952, .66, 1.16), (40952, 1.27, 1.78), (40952, 3.68, 4.07),
              (407138, .91, 1.16), (407138, 1.96, 2.53), (407138, 3.05, 3.43),
              (565513, .51, .92), (565513, 1.76, 2.27), (565513, 2.29, 2.66), (565513, 2.95, 3.22), (565513, 3.80, 4.11)]
FLICK_SRC = 677525


def _load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR),
                          "-af", "highpass=f=180:p=2,highpass=f=180:p=2", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<f4").astype(np.float64)


def _cut(x, a, b, fi=0.006, fo=0.05):
    s = x[int(a * SR):int(b * SR)].copy(); n = len(s)
    s[:int(fi * SR)] *= np.linspace(0, 1, int(fi * SR)); s[n - int(fo * SR):] *= np.linspace(1, 0, int(fo * SR)) ** 2
    return s


def _peaks(db, height, distance, top):
    i = np.nonzero((db[1:-1] > db[:-2]) & (db[1:-1] >= db[2:]) & (db[1:-1] >= height))[0] + 1
    keep = []
    for k in i[np.argsort(db[i])[::-1]]:
        if all(abs(k - j) >= distance for j in keep): keep.append(k)
    return keep[:top]


def _pos_bill(p, dt):
    e = np.exp(-p["k"] * dt); f = (1 - e) / p["k"]; s = np.sin(p["sw"] * dt + p["sp"])
    return (p["x0"] + p["vtx"] * dt + (p["vx"] - p["vtx"]) * f + p["sa"] * (s - np.sin(p["sp"])) * (1 - e),
            p["y0"] + p["vty"] * dt + (p["vy"] - p["vty"]) * f - p["sa"] * 0.35 * s * s * (1 - e))


def _flip_bill(p, dt):
    e = np.exp(-p["k"] * dt)
    return np.cos(p["ph"] + p["wf"] * (1 - e) / p["k"] + p["ws"] * dt + 0.5 * np.sin(p["sw"] * dt + p["sp"]))


def sfx_bills(ev, cfg, _rng=None):
    bank = cfg.get("sfx_bank")
    if not bank or not all((Path(bank) / f"freesound-{i}.mp3").is_file() for i in (40952, 407138, 565513, FLICK_SRC)):
        print("[endcard_sfx] 找不到紙鈔 CC0 素材庫 → 用程式合成紙張聲", file=sys.stderr)
        return sfx_paper_synth(ev, cfg)
    loop = ev["loop"]; N = int(SR * loop); parts = sorted(ev["parts"], key=lambda p: p["t0"])
    card = ev.get("card", {"y": 192, "h": 675})
    rng = np.random.default_rng(11034)
    src = {i: _load(Path(bank) / f"freesound-{i}.mp3") for i in (40952, 407138, 565513, FLICK_SRC)}
    swish = []
    for i, a, b in SWISH_CUTS:
        s = _cut(src[i], a, b); r = np.sqrt(np.mean(s[s != 0] ** 2)) + 1e-9
        s = np.tanh(s / (3.5 * r)) * 3.5 * r                  # 軟限幅：單一尖峰不超過 RMS 的 ~3.5 倍
        swish.append(s / r * 0.12)
    x = src[FLICK_SRC]; hop = 240
    e = np.sqrt(np.convolve(x ** 2, np.ones(hop) / hop, "same")[::hop]) + 1e-9; db = 20 * np.log10(e)
    flick = []
    for k in _peaks(db, np.percentile(db, 10) + 22, 20, 40):
        t = k * hop / SR
        if t < 0.02 or t > len(x) / SR - 0.2: continue
        s = _cut(x, t - 0.008, t + rng.uniform(0.09, 0.15), fi=0.002, fo=0.04); flick.append(s / (np.abs(s).max() + 1e-9))
    L = np.zeros(N); R = np.zeros(N)

    def add(sig, t, px, g):                                    # 不繞回：超出循環尾端的直接丟掉
        i = int(t * SR)
        if i >= N: return
        if i < 0: sig = sig[-i:]; i = 0
        sig = sig[:N - i] * g; gl, gr = pan(px)
        L[i:i + len(sig)] += sig * gl; R[i:i + len(sig)] += sig * gr

    order = rng.permutation(len(swish))
    for w, grp in enumerate(waves_of(parts)):                  # ① 每波＝兩段撥鈔疊加＝「刷刷刷」主幹
        t = min(p["t0"] for p in grp) - 0.03; px = float(np.mean([p["x0"] for p in grp])) + 120
        g = (1.0, 0.85, 0.75)[min(w, 2)]
        add(swish[order[2 * w % len(swish)]], t, px, g)
        add(swish[order[(2 * w + 1) % len(swish)]], t + 0.07, px + 160, g * 0.6)
    for p in parts:                                            # ② 每張噴出一顆 flick
        add(flick[rng.integers(len(flick))], p["t0"] + rng.uniform(-0.004, 0.006), p["x0"], rng.uniform(0.10, 0.17))
    win = cfg.get("flip_window", 0.9)
    for p in parts:                                            # ③ 空中翻面：只在噴出後 flip_window 秒內（r12）
        n = 0; prev = _flip_bill(p, 0.2)
        for dt in np.arange(0.2, min(p["life"], loop - p["t0"], win), 1 / 120):
            f = _flip_bill(p, dt)
            if prev * f < 0:
                px, py = _pos_bill(p, dt)
                if py < card["y"] + card["h"]:
                    add(biquad_lp(flick[rng.integers(len(flick))], 5000), p["t0"] + dt, px, rng.uniform(0.05, 0.08)); n += 1
            prev = f
            if n >= 3: break
    env = tail_env(ev, cfg, N)                                 # ④ r12 收尾：最後一波後 tail 秒起淡出到靜音
    st = np.stack([L * env, R * env], 1)
    st[:int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))[:, None]
    return st, 0.89


def sfx_paper_synth(ev, cfg, _rng=None):
    """無素材庫的紙張聲：起點一聲「噗」＋每張小噗＋飛行沙沙（r10u 合成），套 r12 收尾。"""
    loop = ev["loop"]; N = int(SR * loop); parts = ev["parts"]; rng = np.random.default_rng(77123)
    L = np.zeros(N); R = np.zeros(N); tt = np.arange(N) / SR

    def add(sig, t, x):
        i = max(0, int(t * SR)); sig = sig[:max(0, N - i)]; gl, gr = pan(x)
        L[i:i + len(sig)] += sig * gl; R[i:i + len(sig)] += sig * gr
    n = int(0.35 * SR); t = np.arange(n) / SR; f = 140 * np.exp(-t / 0.06) + 45
    add(0.55 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09) + 0.35 * bandnoise(rng, n, 80, 1400) * np.exp(-t / 0.05),
        min(p["t0"] for p in parts) - 0.01, parts[0]["x0"])
    for p in parts:
        n = int(0.12 * SR); t = np.arange(n) / SR; add(0.10 * bandnoise(rng, n, 150, 2200) * np.exp(-t / 0.025), p["t0"], p["x0"])
    hi = bandnoise(rng, N, 1800, 7000); lo = bandnoise(rng, N, 500, 1800)
    for k, p in enumerate(parts):
        d = tt - p["t0"]; life = p.get("life", 2.0); on = (d >= 0) & (d <= life)
        if not on.any(): continue
        e = np.zeros(N); e[on] = np.minimum(1, d[on] / 0.15) * np.minimum(1, (life - d[on]) / 0.3) * (0.35 + 0.65 * np.abs(np.sin(p.get("sw", 3) * d[on] + p.get("sp", 0))) ** 3)
        gl, gr = pan(p["x0"] + p.get("vtx", 60) * 1.2); sig = (np.roll(hi, k * 997) * 0.7 + np.roll(lo, k * 1499) * 0.3) * e * 0.06
        L += sig * gl; R += sig * gr
    env = tail_env(ev, cfg, N)
    return np.stack([L * env, R * env], 1), 0.707


def sfx_generic(ev, cfg, _rng=None):
    """未知變體：每波一聲輕「咻」＋每顆一聲小顆粒（中性、不像任何材質），套收尾。"""
    loop = ev["loop"]; N = int(SR * loop); rng = np.random.default_rng(5150)
    L = np.zeros(N); R = np.zeros(N)
    for grp in waves_of(ev["parts"]):
        t0 = min(p["t0"] for p in grp); n = int(0.4 * SR); t = np.arange(n) / SR
        s = bandnoise(rng, n, 600, 5000) * np.sin(np.pi * np.clip(t / 0.4, 0, 1)) ** 2 * 0.4
        i = int(t0 * SR); s = s[:N - i]; gl, gr = pan(np.mean([p["x0"] for p in grp])); L[i:i + len(s)] += s * gl; R[i:i + len(s)] += s * gr
    for p in ev["parts"]:
        n = int(0.06 * SR); t = np.arange(n) / SR; s = bandnoise(rng, n, 1500, 8000) * np.exp(-t / 0.012) * 0.12
        i = int(p["t0"] * SR); s = s[:N - i]; gl, gr = pan(p["x0"]); L[i:i + len(s)] += s * gl; R[i:i + len(s)] += s * gr
    env = tail_env(ev, cfg, N)
    return np.stack([L * env, R * env], 1), 0.707


def synth(ev, cfg, out):
    v = ev["variant"]; fn = globals().get("sfx_" + v) or globals().get("sfx_" + v.split("-")[0], sfx_generic)   # 變體家族：coins-lux → sfx_coins
    st, peak = fn(ev, cfg)
    write_wav(out, st, peak)
    last = np.nonzero(np.abs(st).max(1) > np.abs(st).max() * 10 ** (-60 / 20))[0]
    return fn.__name__, (round(last[-1] / SR, 3) if len(last) else None)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("events"); ap.add_argument("out"); ap.add_argument("--bank"); ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    fn, last = synth(json.load(open(a.events)), {"sfx_bank": a.bank}, a.out)
    print(json.dumps({"out": a.out, "fn": fn, "last_audible": last}) if a.json else f"{a.out} {fn} 最後有聲 {last}s")
