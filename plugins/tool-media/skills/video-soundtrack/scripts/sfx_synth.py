"""sfx_synth.py — KeyShotSfxLaw 保底音效（261114 i33）：曲庫沒有對應 sfx_kind 時，程式合成自製音效（CC0、零授權風險）。

使用者回饋。停電、開燈、燈閃這類「畫面狀態變化」
是觀眾預期會聽到的聲音，缺了就像畫面壞掉；曲庫找不到時不再記 unmatched 了事，改用合成音保底（曲庫有就優先用曲庫）。

kind：powerdown（斷電：繼電器喀一聲＋電器嗡聲下滑熄滅）｜powerup（來電：喀＋嗡聲上揚）｜flicker（燈管閃爍滋滋聲）｜switch（開關喀）
純 numpy，48 kHz mono float32，峰值正規化到 1（mix.py 依 SPEC 設計峰值擺放）。
"""
import numpy as np

SR = 48000
SYNTH_KINDS = ("powerdown", "powerup", "flicker", "switch")


def _click(n_ms=18, seed=1):
    rng = np.random.default_rng(seed)
    n = int(SR * n_ms / 1000)
    env = np.exp(-np.linspace(0, 9, n))
    body = np.sin(2 * np.pi * 1800 * np.arange(n) / SR) * 0.6 + rng.normal(0, 0.5, n)
    return (body * env).astype(np.float32)


def _hum(f0_curve, amp_curve, seed=2):
    """市電嗡聲：基頻＋奇次諧波（變壓器／燈管質感），f0／amp 為逐樣本曲線。"""
    rng = np.random.default_rng(seed)
    ph = 2 * np.pi * np.cumsum(f0_curve) / SR
    y = sum(np.sin(k * ph) / k ** 0.8 for k in (1, 2, 3, 5, 7))
    y = y + rng.normal(0, 0.08, len(y))           # 一點電流雜訊
    return (y * amp_curve).astype(np.float32)


def synth(kind, dur=None):
    if kind == "switch":
        return _norm(np.concatenate([_click(14), np.zeros(int(0.15 * SR), np.float32)]))
    if kind == "powerdown":
        d = dur or 1.6
        n = int(d * SR); t = np.linspace(0, 1, n)
        f0 = 120 * (1 - 0.75 * t ** 0.6)              # 嗡聲下滑（電器轉速掉下來）
        amp = (1 - t) ** 2.2 * 0.8
        y = _hum(f0, amp)
        c = _click(22)
        y[:len(c)] += c * 1.2
        return _norm(y)
    if kind == "powerup":
        d = dur or 1.2
        n = int(d * SR); t = np.linspace(0, 1, n)
        f0 = 40 + 80 * t ** 0.5
        amp = np.minimum(1, t * 4) * (1 - 0.3 * t) * 0.7
        y = _hum(f0, amp)
        c = _click(18, seed=3)
        y[:len(c)] += c
        return _norm(y)
    if kind == "flicker":
        d = dur or 1.0
        n = int(d * SR); rng = np.random.default_rng(5)
        gate = np.zeros(n, np.float32)
        i = 0
        while i < n:                                  # 不規則開關（燈管接觸不良）
            on = int(rng.uniform(0.02, 0.12) * SR); off = int(rng.uniform(0.03, 0.2) * SR)
            gate[i:i + on] = 1; i += on + off
        gate = np.convolve(gate, np.ones(96) / 96, "same")
        return _norm(_hum(np.full(n, 120.0), gate * 0.8, seed=6))
    raise ValueError(f"不支援的合成音效 {kind}")


def _norm(y):
    pk = float(np.abs(y).max()) or 1.0
    return (y / pk).astype(np.float32)
