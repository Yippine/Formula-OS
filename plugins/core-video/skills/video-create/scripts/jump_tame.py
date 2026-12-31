#!/usr/bin/env python3
"""安靜後突跳壓制（JumpTameLaw）：耳機聽時，靜止／安靜段後突然爆大聲會嚇到人——只把「比前 2.5 秒最大聲還高出 J dB」的那一下壓回來，
其餘音訊（配樂、音效、人聲的平時音量）逐樣本不動。

  jump_tame.py report <mix.wav>...                 # 只量：列出每次突跳的時間、跳幅、會壓幾 dB
  jump_tame.py apply  <in.wav> <out.wav> [--jump 8] [--max-cut 10] [--floor -26]

演算法：快包絡 e（RMS 30 ms／hop 10 ms）對上脈絡 c＝前 2.5 秒內慢包絡（RMS 400 ms）最大值；
e > floor 且 e > c+jump → 目標增益 g＝max(c+jump−e, −max_cut)；g 先取 20 ms 前瞻最小值（攻擊不漏），再以 0.8 秒釋放回 0 dB。
脈絡隨大聲段延續而追上，所以只削「剛跳上來那一下」，持續的大段落 1–2 秒內自然回到原音量。"""
import argparse, sys
import numpy as np
import soundfile as sf

HOP, FAST, SLOW, CTX, LOOK, REL = 0.010, 0.030, 0.400, 2.5, 0.020, 0.8


def env_db(x, sr, win):
    m = x.mean(axis=1) if x.ndim > 1 else x
    w, h = int(sr * win), int(sr * HOP)
    cs = np.concatenate([[0.0], np.cumsum(m.astype(np.float64) ** 2)])
    idx = np.arange(0, len(m), h)
    lo, hi = np.clip(idx - w // 2, 0, len(m)), np.clip(idx + w // 2, 0, len(m))
    p = (cs[hi] - cs[lo]) / np.maximum(hi - lo, 1)
    return 10 * np.log10(p + 1e-12)


def plan(x, sr, jump=8.0, max_cut=10.0, floor=-26.0):
    e, s = env_db(x, sr, FAST), env_db(x, sr, SLOW)
    n, k = len(e), int(CTX / HOP)
    c = np.full(n, -60.0)
    for i in range(1, n):
        c[i] = s[max(0, i - k):max(1, i - int(SLOW / HOP / 2))].max() if i > int(SLOW / HOP / 2) else -60.0
    c = np.maximum(c, -45.0)
    g = np.where((e > floor) & (e > c + jump), np.maximum(c + jump - e, -max_cut), 0.0)
    la = int(LOOK / HOP)
    g = np.array([g[i:i + la + 1].min() for i in range(n)])
    a = np.exp(-HOP / REL); out = np.zeros(n); cur = 0.0
    for i in range(n):
        cur = g[i] if g[i] < cur else a * cur + (1 - a) * g[i]
        out[i] = cur
    return e, c, out


def events(e, c, g, thr=-1.0):
    ev, i, n = [], 0, len(g)
    while i < n:
        if g[i] < thr:
            j = i
            while j < n and g[j] < thr: j += 1
            k = i + int(np.argmax(e[i:j] - c[i:j]))
            ev.append((round(i * HOP, 2), round(float(e[k] - c[k]), 1), round(float(e[k]), 1), round(float(g[i:j].min()), 1), round((j - i) * HOP, 2)))
            i = j
        else:
            i += 1
    return ev


def apply_gain(x, sr, g):
    t = np.arange(len(g)) * HOP
    gs = 10 ** (np.interp(np.arange(x.shape[0]) / sr, t, g) / 20)
    return x * (gs[:, None] if x.ndim > 1 else gs)


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("report"); r.add_argument("wav", nargs="+")
    a = sp.add_parser("apply"); a.add_argument("inp"); a.add_argument("out")
    for p in (r, a):
        p.add_argument("--jump", type=float, default=8.0); p.add_argument("--max-cut", type=float, default=10.0); p.add_argument("--floor", type=float, default=-26.0)
    o = ap.parse_args()
    files = o.wav if o.cmd == "report" else [o.inp]
    for f in files:
        x, sr = sf.read(f, always_2d=True)
        e, c, g = plan(x, sr, o.jump, o.max_cut, o.floor)
        ev = events(e, c, g)
        print("%s  突跳 %d 次%s" % (f, len(ev), "".join("\n  t=%.2fs 跳 %+.1f dB（峰 %.1f dBFS）→ 壓 %.1f dB（%.2fs）" % v for v in ev)))
        if o.cmd == "apply":
            y = apply_gain(x, sr, g)
            sf.write(o.out, y, sr, subtype="PCM_24" if sf.info(f).subtype == "PCM_24" else "PCM_16")
            print("寫出", o.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
