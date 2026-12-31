"""等功率交叉淡入拼接：用 donor[d0:d1] 取代 base[b0:b1]。邊界各 xf 秒，邊界先吸附到 ±10 ms 內最低能量點；donor 段 RMS 對齊被換段。
用法：splice.py base.wav b0 b1 donor.wav d0 d1 out.wav [xf=0.015]"""
import sys, numpy as np, soundfile as sf
base, b0, b1, don, d0, d1, out = sys.argv[1], *map(float, sys.argv[2:4]), sys.argv[4], *map(float, sys.argv[5:7]), sys.argv[7]
xf = float(sys.argv[8]) if len(sys.argv) > 8 else 0.015
x, sr = sf.read(base); y, sr2 = sf.read(don); assert sr == sr2
x = x if x.ndim == 1 else x.mean(1); y = y if y.ndim == 1 else y.mean(1)
def snap(sig, t):
    i = int(t * sr); w = int(0.01 * sr); h = int(0.002 * sr)
    cand = range(max(h, i - w), min(len(sig) - h, i + w), h // 2 or 1)
    return min(cand, key=lambda k: np.sum(sig[k - h:k + h] ** 2))
B0, B1, D0, D1 = snap(x, b0), snap(x, b1), snap(y, d0), snap(y, d1)
n = int(xf * sr)
n1, n2 = min(n, B0, D0), min(n, len(x) - B1, len(y) - D1)   # 切點貼近檔首／檔尾：淡入淡出縮到可用長度
seg = y[D0 - n1:D1 + n2].copy(); e = len(seg) - 2 * n2
g = np.sqrt(np.mean(x[B0:B1] ** 2) / (np.mean(y[D0:D1] ** 2) + 1e-12)); seg *= g
t1, t2 = np.linspace(0, np.pi / 2, 2 * n1), np.linspace(0, np.pi / 2, 2 * n2)
pre = x[:B0 - n1].copy(); post = x[B1 + n2:].copy()
head = x[B0 - n1:B0 + n1] * np.cos(t1) + seg[:2 * n1] * np.sin(t1)
tail = seg[e:] * np.cos(t2) + x[B1 - n2:B1 + n2] * np.sin(t2)
o = np.concatenate([pre, head, seg[2 * n1:e], tail, post])
sf.write(out, o, sr); print(f"base {B0/sr:.3f}-{B1/sr:.3f} donor {D0/sr:.3f}-{D1/sr:.3f} gain {20*np.log10(g):+.1f} dB len {len(x)/sr:.3f}->{len(o)/sr:.3f}")
