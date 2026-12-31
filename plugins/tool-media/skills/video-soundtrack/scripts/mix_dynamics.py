"""mix_dynamics.py — 混音動態層（自 mix.py 拆出，size-law）：能量包絡、配樂床位、消音段、人聲穩定（VoiceRide）、LRA 診斷。
v7（261114 i33）：配樂乘完整能量包絡、人聲只乘 1/5 且夾 −1.5～+0.5 dB；VoiceRide 帶外拉回；mute 段配樂消音；口白主導片 A10 下限調降。"""
import math
import numpy as np
from fos_audio_common import SR


def lin(d): return 10 ** (d / 20)


BED_BELOW_VOICE_LU = 6.0       # 口白間隙 BGM 低於口白 6 LU；ducking 6 dB → 口白時段約 12 dB（A3 10–16）
SHOW_BELOW_VOICE_LU, SHOW_MIN_S, SHOW_FADE_IN_S, SHOW_FADE_OUT_S = 2.0, 2.0, 0.8, 0.4
LOW_BELOW_VOICE_LU = 12.0      # 低點段配樂（或單音）
ENERGY_DB = {"E0": -5.0, "E1": -3.0, "E2": 0.0, "E3": 1.5, "E4": 2.0}
LOW_DYN_DB, DYN_RAMP_S = -6.5, 1.0
# 故事片（--lra-min ≥ 8）深包絡：r3 故事片 LRA 下緣落在 E0、low 只比 E0 低 1.5 dB 拉不開（R3S-5）
ENERGY_DB_DEEP = {"E0": -6.0, "E1": -3.5, "E2": 0.0, "E3": 1.5, "E4": 2.5}
LOW_DYN_DB_DEEP = -9.5
VOICE_ENV_SCALE, VOICE_ENV_MIN_DB, VOICE_ENV_MAX_DB = 0.2, -1.5, 0.5   # v7：人聲只跟一點點能量包絡
VOICE_RIDE_BAND_DB = (-6.0, 1.5)   # v7：人聲逐句短期響度允許帶（相對中位數；容得下【輕】−5 dB）
VOICE_RIDE_MAX_DB, VOICE_RIDE_WIN_S, VOICE_RIDE_SMOOTH_S = 8.0, 1.0, 0.3
MUTE_BED_DB, MUTE_FADE_S = -60.0, 0.6   # energy 段 mute：配樂淡出到無聲
# v7：口白主導片人聲不再跟包絡大起伏，LRA 主要由配樂撐 → A10 下限改為故事 6、其他 5（261114 i33 實測〈示範片 B〉
# 舊包絡 LRA 11.9 但人聲 1 s 窗起伏 11.3 dB（使用者：忽大忽小像喇叭壞）；新版人聲起伏 4.0 dB、LRA 6.4）
VOICE_LED_LRA_MIN = {"story": 6.0, "other": 2.0}   # 261122：講稿口白主導片實測 LRA 約 2.3，原 5 恆誤報；故事片仍 6


def envelope_for(lra_min):
    """回 (能量 dB 表, low dB)；LRA 下限 ≥ 8 用深包絡。"""
    return (ENERGY_DB_DEEP, LOW_DYN_DB_DEEP) if (lra_min or 0) >= 8 else (ENERGY_DB, LOW_DYN_DB)


def smooth_db(curve_db, hop_s, ramp_s):
    k = max(1, int(ramp_s / hop_s))
    pad = np.pad(curve_db, (k, k), mode="edge")
    return np.convolve(pad, np.ones(2 * k + 1) / (2 * k + 1), "same")[k:-k]


def dyn_curve(sections, n, hop_s=0.01, energy_db=None, low_db=None):
    """人聲與配樂共乘的能量包絡（dB，hop 級，1 s 平滑）。"""
    energy_db = ENERGY_DB if energy_db is None else energy_db
    low_db = LOW_DYN_DB if low_db is None else low_db
    k = int(math.ceil(n / SR / hop_s)) + 1
    c = np.zeros(k, np.float32)
    for r in sections:
        v = low_db if r["low"] else energy_db.get(r["energy"] or "", None)
        if v is None: continue
        c[int(r["t0"] / hop_s): int(r["t1"] / hop_s)] = v
    return smooth_db(c, hop_s, DYN_RAMP_S)


def lra_diagnose(x, sections, lra_min, hop_s=0.1, win_s=3.0):
    """LRA 未達標時：短期響度（3 s 窗 RMS 近似）的 p10／p95 落在哪些能量段。回 [str]。"""
    mono = x.mean(axis=1) if x.ndim == 2 else x
    h = int(hop_s * SR); w = int(win_s * SR)
    if len(mono) < w: return []
    ts, lv = [], []
    for i in range(0, len(mono) - w, h):
        r = float(np.sqrt(np.mean(mono[i:i + w] ** 2)) + 1e-12)
        ts.append((i + w / 2) / SR); lv.append(20 * math.log10(r))
    lv = np.array(lv); keep = lv > lv.max() - 40       # 去掉純靜音窗（近似 EBU 相對閘）
    ts = np.array(ts)[keep]; lv = lv[keep]
    if not len(lv): return []
    p10, p95 = np.percentile(lv, 10), np.percentile(lv, 95)
    def where(mask):
        tags = {}
        for t in ts[mask]:
            sec = next((r for r in sections if r["t0"] <= t < r["t1"]), None)
            k = ("low" if sec and sec["low"] else (sec["energy"] if sec and sec["energy"] else "未標")) if sec else "未標"
            tags[k] = tags.get(k, 0) + 1
        return "、".join("%s %.0f s" % (k, v * hop_s) for k, v in sorted(tags.items(), key=lambda kv: -kv[1]))
    return ["LRA 未達 %.1f：低緣（≤ p10）多在 %s；高緣（≥ p95）多在 %s" % (lra_min, where(lv <= p10), where(lv >= p95)),
            "→ 把低緣段改標 low／mute（配樂轉小或消音）、把高潮段標 E4；人聲不要拿來拉 LRA（v7：人聲起伏 ≤ 約 6 dB，大起伏交給配樂）"]


def bed_env_db(n, shows, lows, hop_s=0.01):
    """配樂相對增益（dB）：純展示 +(6−2)=+4（0.8 s 淡入、0.4 s 淡出），低點 −(12−6)=−6（1 s 斜坡）。"""
    k = int(math.ceil(n / SR / hop_s)) + 1
    up = np.zeros(k, np.float32); dn = np.zeros(k, np.float32)
    fi, fo = int(SHOW_FADE_IN_S / hop_s), int(SHOW_FADE_OUT_S / hop_s)
    for a, b in shows:
        i0, i1 = int(a / hop_s), min(k, int(b / hop_s))
        if i1 <= i0: continue
        seg = np.ones(i1 - i0, np.float32)
        j = min(fi, len(seg)); seg[:j] = np.minimum(seg[:j], np.linspace(0, 1, j))
        j = min(fo, len(seg)); seg[len(seg) - j:] = np.minimum(seg[len(seg) - j:], np.linspace(1, 0, j))
        up[i0:i1] = np.maximum(up[i0:i1], seg)
    for a, b in lows:
        dn[int(a / hop_s): int(b / hop_s)] = 1
    dn = smooth_db(dn, hop_s, DYN_RAMP_S)
    return up * (BED_BELOW_VOICE_LU - SHOW_BELOW_VOICE_LU) - dn * (LOW_BELOW_VOICE_LU - BED_BELOW_VOICE_LU)


def mute_env_db(n, mutes, hop_s=0.01):
    """配樂消音段（dB，0 或 MUTE_BED_DB，MUTE_FADE_S 斜坡）。"""
    k = int(math.ceil(n / SR / hop_s)) + 1
    m = np.zeros(k, np.float32)
    for a, b in mutes:
        m[int(a / hop_s): int(b / hop_s)] = 1
    m = np.clip(smooth_db(m, hop_s, MUTE_FADE_S / 2), 0, 1)
    return m * MUTE_BED_DB


def voice_ride(v, act, hop_s=0.01, band=VOICE_RIDE_BAND_DB, max_db=VOICE_RIDE_MAX_DB):
    """VoiceRide（v7）：口白短期響度（1 s 窗、只算有聲框）偏離中位數超出 band 才拉回；回 (人聲, 修正量 dB 曲線)。"""
    h = int(hop_s * SR); m = v.mean(axis=1).astype(np.float64); k = len(m) // h
    if k == 0 or act is None or not act[:k].any():
        return v, np.zeros(max(k, 1), np.float32)
    p = (m[: k * h].reshape(k, h) ** 2).mean(axis=1)
    a = act[:k].astype(np.float64)
    w = max(1, int(VOICE_RIDE_WIN_S / hop_s)); ker = np.ones(w)
    st = np.convolve(p * a, ker, "same") / np.maximum(np.convolve(a, ker, "same"), 1e-9)
    st_db = 10 * np.log10(st + 1e-12)
    ref = float(np.median(st_db[a > 0]))
    d = st_db - ref
    corr = np.clip(np.clip(d, band[0], band[1]) - d, -max_db, max_db)
    corr[a == 0] = 0.0
    corr = smooth_db(corr.astype(np.float32), hop_s, VOICE_RIDE_SMOOTH_S)
    return v * hop_to_lin(corr, len(v), hop_s)[:, None], corr


def hop_to_lin(c_db, n, hop_s=0.01):
    xs = np.arange(len(c_db)) * hop_s * SR
    return lin(np.interp(np.arange(n), xs, c_db)).astype(np.float32)


def bed_ride(bgm, max_db, hop_s=0.1, win_s=3.0):
    """動態大的曲子（管弦前奏 −43、後段 −11 LUFS）：3 s 短期位準拉向整體位準，修正量 ±max_db、2 s 平滑；靜音不抬。"""
    if max_db <= 0: return bgm
    m = (bgm.astype(np.float64) ** 2).mean(axis=1); h = int(hop_s * SR); k = len(m) // h
    p = m[: k * h].reshape(k, h).mean(axis=1)
    w = max(1, int(win_s / hop_s)); st = np.convolve(p, np.ones(w) / w, "same")
    st_db = 10 * np.log10(st + 1e-12); ref = 10 * np.log10(p[p > 1e-9].mean() + 1e-12) if (p > 1e-9).any() else 0
    corr = np.clip(ref - st_db, -max_db, max_db); corr[st_db < -70] = 0
    corr = smooth_db(corr.astype(np.float32), hop_s, 2.0)
    return bgm * hop_to_lin(corr, len(bgm), hop_s)[:, None]


def envelopes(sections, n, lra_min):
    """回 (配樂包絡 lin, 人聲包絡 lin, mute 區間, 能量表, low dB)；無能量表時皆為 1。"""
    edb, ldb = envelope_for(lra_min)
    if not sections:
        one = np.ones(n, np.float32)
        return one, one, [], edb, ldb
    d = dyn_curve(sections, n, energy_db=edb, low_db=ldb)
    dv = np.clip(d * VOICE_ENV_SCALE, VOICE_ENV_MIN_DB, VOICE_ENV_MAX_DB)
    mutes = sorted([r["t0"], r["t1"]] for r in sections if r.get("mute"))
    return hop_to_lin(d, n), hop_to_lin(dv, n), mutes, edb, ldb


def effective_lra_min(lra_min, voice_led):
    """v7：口白主導片 A10 下限＝min(要求, 故事 6／其他 2)。"""
    return min(lra_min, VOICE_LED_LRA_MIN["story" if lra_min >= 8 else "other"]) if voice_led else lra_min


def v7_report(edb, ldb, ride, mutes):
    """loudness.json 的 v7 欄位：包絡（含人聲比例）、VoiceRide 修正量、mute 區間。"""
    vr = None if ride is None else {"band_db": list(VOICE_RIDE_BAND_DB), "max_corr_db": round(float(np.abs(ride).max()), 2),
                                    "corr_p95_db": round(float(np.percentile(np.abs(ride), 95)), 2)}
    return {"envelope": {"energy_db": edb, "low_db": ldb, "voice_scale": VOICE_ENV_SCALE,
                         "voice_range_db": [VOICE_ENV_MIN_DB, VOICE_ENV_MAX_DB]}, "voice_ride": vr, "mute_s": mutes}


GAP_LIFT_RAMP_S = 0.1


def gap_lift_env_db(n, lifts, hop_s=0.01, ramp_s=GAP_LIFT_RAMP_S):
    """停頓窗配樂補償（dB，hop 級）：lifts＝[(t0, t1, dB)]（t0–t1＝真無人聲的停頓窗）。窗內平台、兩端各 ramp_s 線性斜坡，
    窗外為 0——人聲說話時（含 hold）完全不動，所以 A3（人聲−配樂）不受影響；窗邊緣斜坡也讓配樂在人聲回來前已回到閃避位準。"""
    k = int(math.ceil(n / SR / hop_s)) + 1
    c = np.zeros(k, np.float32)
    r = max(1, int(ramp_s / hop_s))
    for t0, t1, db in lifts:
        i0, i1 = int(max(t0, 0) / hop_s), min(k, int(t1 / hop_s))
        if i1 - i0 < 2 or db <= 0:
            continue
        seg = np.full(i1 - i0, float(db), np.float32)
        j = min(r, (i1 - i0) // 2)
        seg[:j] *= np.linspace(0, 1, j, endpoint=False)[:j]
        seg[len(seg) - j:] *= np.linspace(1, 0, j, endpoint=False)[:j]
        c[i0:i1] = np.maximum(c[i0:i1], seg)
    return c


def apply_gap_lifts(bgm, n, lifts):
    """bgm（n×ch）乘上停頓窗補償包絡；lifts 空 → 原樣回傳。"""
    if not lifts:
        return bgm
    return bgm * hop_to_lin(gap_lift_env_db(n, lifts), n)[:, None]
