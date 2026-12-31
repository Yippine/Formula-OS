"""逐字混響／機械感量測（相對量測，同檔內 z 分數排行）。用法：char_reverb.py align.json out.json wav...
每字指標：
 cpp   倒頻譜峰值突出度 dB（越低＝諧波被殘響/噪聲抹平）
 hnr   parselmouth 諧噪比 dB（越低＝越糊／越沙）
 flat  300–4k Hz 頻譜平坦度（越高＝越像噪聲）
 corr  相鄰 10 ms 對數頻譜相關（越高＝頻譜「凍住」＝拖尾／機械）
 tail  字尾後 120 ms 平均功率 − 字內平均功率 dB（僅字後有 ≥80 ms 空隙時，越高＝殘響尾巴）
 rt    字尾 −5→−25 dB 斜率換算 RT60 秒（同上條件）
 vfr   有聲比例（低＝嘎裂／F0 斷）；f0 中位數 Hz
score（RSI）＝mean z(corr, −hnr)，只排有聲比例 ≥0.3 的字；其餘欄位僅供診斷。"""
import sys, json, os, subprocess, numpy as np, parselmouth
SR = 48000
def load(f):
    b = subprocess.run(["ffmpeg", "-v", "quiet", "-i", f, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.float32).astype(np.float64)
def stft(x, n=2048, h=480):
    if len(x) < n: x = np.pad(x, (0, n - len(x)))
    fr = np.lib.stride_tricks.sliding_window_view(x, n)[::h] * np.hanning(n)
    return np.abs(np.fft.rfft(fr, axis=1)) ** 2  # (T, F)
FQ = np.fft.rfftfreq(2048, 1 / SR)
def cpp(P):
    vals = []
    for p in P:
        if p.sum() < 1e-9: continue
        c = np.abs(np.fft.irfft(10 * np.log10(p + 1e-12)))
        q = np.arange(len(c)) / SR; m = (q >= 1 / 400) & (q <= 1 / 60)
        k = np.flatnonzero(m); i = k[np.argmax(c[m])]
        a, b = np.polyfit(q[m], c[m], 1); vals.append(c[i] - (a * q[i] + b))
    return float(np.median(vals)) if vals else np.nan
def env_db(x, h=480, w=960):
    e = np.array([np.mean(x[i:i + w] ** 2) for i in range(0, max(1, len(x) - w), h)]) + 1e-12
    return 10 * np.log10(e)
def per_char(x, chars):
    snd = parselmouth.Sound(x, SR)
    hn = snd.to_harmonicity_cc(time_step=0.01, minimum_pitch=60)
    pt = snd.to_pitch_ac(time_step=0.01, pitch_floor=60, pitch_ceiling=500)
    rows = []
    for i, c in enumerate(chars):
        a, b = int(c["t0"] * SR), int(c["t1"] * SR); seg = x[a:b]
        r = dict(ch=c["ch"], t0=c["t0"], t1=c["t1"])
        if len(seg) < 0.04 * SR: rows.append(r); continue
        P = stft(seg); e = P.sum(1)
        tf = c["t0"] + (np.arange(len(P)) * 480 + 1024) / SR
        vf = np.array([np.isfinite(pt.get_value_at_time(t)) for t in tf]) & (e > e.max() * 10 ** (-2.0))
        if vf.sum() < 2: vf = e > e.max() * 10 ** (-1.0)
        Pv = P[vf]
        lo = Pv[:, FQ < 400].sum(); mid = Pv[:, (FQ >= 400) & (FQ < 4000)].sum() + 1e-12
        r["lf"] = float(10 * np.log10(lo / mid + 1e-12))
        r["cent"] = float((Pv.sum(0) * FQ).sum() / (Pv.sum() + 1e-12)); band = (FQ >= 300) & (FQ <= 4000); B = Pv[:, band] + 1e-12
        r["cpp"] = cpp(Pv)
        r["flat"] = float(np.mean(np.exp(np.mean(np.log(B), 1)) / np.mean(B, 1)))
        L = np.log(B); L = L - L.mean(1, keepdims=True)
        r["corr"] = float(np.mean([np.corrcoef(L[j], L[j + 1])[0, 1] for j in range(len(L) - 1)])) if len(L) > 2 else np.nan
        ts = np.arange(c["t0"], c["t1"], 0.01)
        hv = np.array([hn.get_value(t) for t in ts], float); hv = hv[np.isfinite(hv) & (hv > -100)]
        r["hnr"] = float(np.mean(hv)) if len(hv) else np.nan
        f0 = np.array([pt.get_value_at_time(t) for t in ts], float)
        r["vfr"] = float(np.mean(np.isfinite(f0))); r["f0"] = float(np.nanmedian(f0)) if np.isfinite(f0).any() else np.nan
        nxt = chars[i + 1]["t0"] if i + 1 < len(chars) else len(x) / SR
        ed = env_db(x[a:int(min(nxt + 0.02, c["t0"] + 1.0) * SR)]); pk = int(np.argmax(ed)); d = ed[pk:]
        k10 = np.argmax(d < ed[pk] - 10) if (d < ed[pk] - 10).any() else len(d)
        k30 = np.argmax(d < ed[pk] - 30) if (d < ed[pk] - 30).any() else len(d)
        r["hang"] = float((k30 - k10) * 0.01)  # −10→−30 dB 所需秒數（拖尾長）
        r["end_gap"] = float(nxt - c["t1"])
        if False:
            tail = x[b:b + int(min(0.12, nxt - c["t1"]) * SR)]
            r["tail"] = float(10 * np.log10(np.mean(tail ** 2) + 1e-12) - 10 * np.log10(np.mean(seg ** 2) + 1e-12))
            ed = env_db(x[a:int(min(nxt, c["t1"] + 0.35) * SR)]); pk = int(np.argmax(ed[len(ed) // 3:]) + len(ed) // 3)
            d = ed[pk:]; k5 = np.argmax(d < ed[pk] - 5); k25 = np.argmax(d < ed[pk] - 25)
            if k25 > k5 > 0: r["rt"] = float(60 / ((ed[pk + k5] - ed[pk + k25]) / ((k25 - k5) * 0.01)))
        rows.append(r)
    sign = {"cpp": -1, "hnr": -1, "corr": 1, "hang": 1, "lf": 1}
    rows_all = rows; rows = [r for r in rows if r.get("vfr", 0) >= 0.3]
    for k, s in sign.items():
        vals = np.array([r.get(k, np.nan) for r in rows], float); mu, sd = np.nanmean(vals), np.nanstd(vals) + 1e-9
        for r in rows:
            if np.isfinite(r.get(k, np.nan)): r["z_" + k] = s * (r[k] - mu) / sd
    for r in rows:  # RSI＝殘響抹平指數：頻譜幀相關↑＋諧噪比↓（i128 以「寶寶」校準：4/4 檔排第 1）
        zs = [r[k] for k in ("z_corr", "z_hnr") if k in r]; r["score"] = float(np.mean(zs)) if len(zs) == 2 else np.nan
    return rows_all
if __name__ == "__main__":
    al = json.load(open(sys.argv[1])); out = {}
    alias = json.loads(os.environ.get("ALIAS", "{}"))
    for f in sys.argv[3:]:
        k = os.path.basename(f); rows = per_char(load(f), al[alias.get(k, k)]); out[k] = rows
        print(f"== {k}")
        for rank, r in enumerate(sorted([r for r in rows if np.isfinite(r.get("score", np.nan))], key=lambda r: -r["score"])[:6], 1):
            print(f"{rank:2d} {r['ch']} {r['t0']:.2f} score={r['score']:+.2f} cpp={r.get('cpp',np.nan)*100:.0f} hnr={r.get('hnr',np.nan):.1f} corr={r.get('corr',np.nan):.2f} hang={r.get('hang',np.nan):.2f} lf={r.get('lf',np.nan):+.1f} f0={r.get('f0',np.nan):.0f} vfr={r.get('vfr',np.nan):.2f} gap={r.get('end_gap',0):.2f}")
    json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=1, default=float)
