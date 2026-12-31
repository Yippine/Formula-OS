#!/usr/bin/env python3
"""BPM／拍點／強拍／能量曲線 → beats.json。
環境：~/.cache/venvs/fos-audio（librosa numpy scipy soundfile requests）
用法：beats.py <audio> --fps 30 [--offset 0] [--duration N] [--out beats.json] [--stems <dir> [--audio-json audio.json]]
--offset：BGM 在成片中起點對應曲內秒數（曲內 offset 秒處 = 成片 0 秒）；拍點秒數為「成片時間」。
--stems：stems.py 產的分軌目錄（vocals/drums/bass/other.wav，與 <audio> 同時間軸）→ 另加 sections、onsets{kick,snare,hat,vocal}、
         分軌能量包絡 env{fps,rms,low,mid,high,vocal,drums,bass,other}，強拍相位改以鼓軌 kick／snare 判定；
         --audio-json 另寫一份 pdoom-video data/audio.json 同欄位檔（lyric-mv 的 comp/data 用）。不給 --stems＝舊行為逐位元不變。
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fos_audio_common import load_audio, save_json, estimate_bpm


def analyze(path, fps=30, offset=0.0, duration=None, sr=22050, stems=None):
    import librosa, numpy as np
    full = load_audio(path, sr, 1)[:, 0]
    o = int(offset * sr)
    y = full[o:]
    PAD = 10.0  # 追蹤器在片段頭尾會掉拍 → 前後各多帶 10 秒上下文分析，再平移裁回（261106 r2：offset 後第一拍被吃掉）
    pre = min(o, int(PAD * sr))
    ya = full[o - pre: o + int((duration + PAD) * sr)] if duration else full[o - pre:]
    if duration:
        y = y[: int(duration * sr)]
    bpm, bt, env, _ = estimate_bpm(ya, sr, 256)
    bt = bt - pre / sr
    bt = np.maximum(bt[bt >= -1e-3], 0.0)
    if duration:
        bt = bt[bt < duration - 1e-3]
    import librosa as _l
    bf = _l.time_to_frames(bt + pre / sr, sr=sr, hop_length=256)
    # 強拍：四拍一組取 onset 強度總和最大的相位（有分軌：kick 強、snare 弱的相位）
    down = []
    st = stem_features(stems, sr, offset, duration, bt) if stems else None
    if len(bf) >= 8:
        s = [float(env[min(f, len(env) - 1)]) for f in bf]
        ph = max(range(4), key=lambda p: sum(s[p::4])) if not st else st["phase"]
        down = [float(t) for t in bt[ph::4]]
    # 能量曲線：0.5s RMS(dB)，正規化到 0..1
    hop = int(0.5 * sr)
    rms = [float(np.sqrt(np.mean(y[i:i + hop] ** 2) + 1e-12)) for i in range(0, max(len(y) - hop // 2, 1), hop)]
    db = 20 * np.log10(np.array(rms) + 1e-9)
    norm = np.clip((db - db.max() + 30) / 30, 0, 1)
    # 節拍穩定度：拍間隔變異係數
    cv = float(np.std(np.diff(bt)) / np.mean(np.diff(bt))) if len(bt) > 3 else None
    res = {
        "source": str(path), "fps": fps, "offset_s": offset,
        "duration_s": round(len(y) / sr, 3), "bpm": round(bpm, 2), "bpm_alt": [round(bpm / 2, 1), round(bpm * 2, 1)], "beat_interval_cv": None if cv is None else round(cv, 4),
        "beats_s": [round(float(t), 4) for t in bt],
        "beats_frame": [int(round(float(t) * fps)) for t in bt],
        "downbeats_s": [round(t, 4) for t in down],
        "downbeats_frame": [int(round(t * fps)) for t in down],
        "energy": {"hop_s": 0.5, "curve": [round(float(v), 3) for v in norm]},
    }
    if st:
        res["stems"] = str(stems); res["sections"] = sections(y, sr, down, st)
        res["onsets"] = st["onsets"]; res["env"] = st["env"]
    return res


def _band_env(y, sr, lo, hi, hop):
    import librosa, numpy as np
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
    f = librosa.fft_frequencies(sr=sr, n_fft=2048)
    return S[(f >= lo) & (f < hi)].sum(0)


def _onsets(env_, sr, hop, delta):
    import librosa, numpy as np
    o = np.maximum(0, np.diff(np.log1p(env_ * 10), prepend=0)).astype(np.float64)  # half-wave rectified log-flux
    pk = librosa.util.peak_pick(o, pre_max=3, post_max=3, pre_avg=10, post_avg=10, delta=float(delta * o.max()), wait=int(0.06 * sr / hop))
    return o, [round(float(p * hop / sr), 3) for p in pk]


def stem_features(stems, sr, offset, duration, bt):
    """分軌 → onsets（kick＝鼓軌 <150 Hz、snare＝鼓軌 150–4k Hz 寬帶、hat＝鼓軌 >6 kHz、vocal＝人聲軌）＋能量包絡＋強拍相位。"""
    import librosa, numpy as np
    stems = Path(stems); hop = 220  # 10 ms @22.05k
    L = {}
    for n in ("vocals", "drums", "bass", "other"):
        p = stems / f"{n}.wav"
        if p.exists():
            z = load_audio(p, sr, 1)[:, 0][int(offset * sr):]
            L[n] = z[: int(duration * sr)] if duration else z
    if "drums" not in L:
        sys.exit("--stems 需要 drums.wav（stems.py 產出）")
    d = L["drums"]
    kick_e, snare_e, hat_e = _band_env(d, sr, 20, 150, hop), _band_env(d, sr, 150, 4000, hop), _band_env(d, sr, 6000, 11000, hop)
    ko, kick = _onsets(kick_e, sr, hop, 0.12); so, snare = _onsets(snare_e, sr, hop, 0.15); _, hat = _onsets(hat_e, sr, hop, 0.10)
    vocal = []
    if "vocals" in L:
        v = L["vocals"]
        vocal = [round(float(t), 3) for t in librosa.onset.onset_detect(y=v, sr=sr, hop_length=hop, units="time", backtrack=True)]
    # downbeat phase: kick on 1 (and 3), snare on 2 and 4
    fr = np.clip((np.asarray(bt) * sr / hop).astype(int), 0, len(ko) - 1)
    kn = ko / (ko.max() + 1e-9); sn = so / (so.max() + 1e-9)
    win = lambda arr, f: float(arr[max(0, f - 3):f + 4].max())
    score = [sum(win(kn, f) for f in fr[p::4]) - 0.5 * sum(win(sn, f) for f in fr[p::4]) for p in range(4)]
    phase = int(np.argmax(score))
    # envelopes (pdoom audio.json style): mix bands from the stem sum + per-stem RMS, 0..1 normalised
    efps = 50; h2 = int(sr / efps)
    mix = sum(L.values()); n = len(mix) // h2
    def rms(z):
        r = librosa.feature.rms(y=z, frame_length=2 * h2, hop_length=h2)[0][:n]
        return r / (np.percentile(r, 99.5) + 1e-9)
    def band(lo, hi):
        e = _band_env(mix, sr, lo, hi, h2)[:n]
        return e / (np.percentile(e, 99.5) + 1e-9)
    env = {"fps": efps, "rms": rms(mix), "low": band(20, 250), "mid": band(250, 4000), "high": band(4000, 11000)}
    for k_, n_ in (("vocal", "vocals"), ("drums", "drums"), ("bass", "bass"), ("other", "other")):
        if n_ in L:
            env[k_] = rms(L[n_])
    env = {k: (v if k == "fps" else [round(float(min(x, 1.5)), 3) for x in v]) for k, v in env.items()}
    return {"phase": phase, "onsets": {"kick": kick, "snare": snare, "hat": hat, "vocal": vocal}, "env": env}


def sections(y, sr, down, st):
    """段落：以小節為單位的 MFCC＋chroma 自相似 checkerboard novelty 取峰（≥4 小節一段）→ 邊界落在強拍；
    依重複度分群 A/B/C…，依能量排 level（0 低 → 2 高）。名稱交 Treatment 依歌詞命名（verse／chorus…）。"""
    import librosa, numpy as np
    if len(down) < 6:
        return []
    hop = 512
    M = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13, hop_length=hop); C = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop)
    bars = librosa.time_to_frames(down, sr=sr, hop_length=hop)
    F = librosa.util.sync(np.vstack([librosa.util.normalize(M, axis=1), C]), bars, aggregate=np.median)
    F = F[:, 1:len(down)]  # one column per bar (down[i]..down[i+1])
    nb = F.shape[1]
    R = np.corrcoef(F.T); R = np.nan_to_num(R)
    k = 2; nov = np.zeros(nb)
    kern = np.kron(np.array([[1, -1], [-1, 1]]), np.ones((k, k)))
    for i in range(k, nb - k):
        nov[i] = float((R[i - k:i + k, i - k:i + k] * kern).sum())
    bounds = [0]
    for i in np.argsort(-nov):
        if nov[i] <= 0:
            break
        if all(abs(i - b) >= 4 for b in bounds) and i <= nb - 4:
            bounds.append(int(i))
    bounds = sorted(bounds) + [nb]
    bar_e = np.array([np.mean(st["env"]["rms"][int(down[i] * 50):int(down[min(i + 1, len(down) - 1)] * 50) + 1] or [0]) for i in range(nb)])
    segs = [(bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1)]
    feats = [F[:, a:b].mean(1) for a, b in segs]; labels = []
    for i, f in enumerate(feats):
        lab = None
        for j in range(i):
            if np.corrcoef(f, feats[j])[0, 1] > 0.9:
                lab = labels[j]; break
        labels.append(lab or chr(65 + len(set(labels))))
    es = [float(bar_e[a:b].mean()) for a, b in segs]; q = np.quantile(es, [0.34, 0.67]) if len(es) > 2 else [0, 0]
    tend = down[-1] + (down[-1] - down[-2])
    return [{"name": f"{labels[i]}{i + 1}", "label": labels[i], "start": round(float(down[a]), 3),
             "end": round(float(down[b] if b < len(down) else tend), 3), "bars": b - a, "energy": round(es[i], 3),
             "level": int(es[i] > q[0]) + int(es[i] > q[1])} for i, (a, b) in enumerate(segs)]


def to_audio_json(r):
    """pdoom-video data/audio.json 欄位（beats／downbeats／sections／onsets／包絡），供 comp/data/audio.js。"""
    e = r.get("env", {})
    return {"duration": r["duration_s"], "bpm": r["bpm"], "beat_period": round(60 / r["bpm"], 5) if r["bpm"] else None, "time_signature": 4,
            "beats": r["beats_s"], "downbeats": r["downbeats_s"], "sections": r.get("sections", []), "onsets": r.get("onsets", {}),
            "fps": e.get("fps"), **{k: v for k, v in e.items() if k != "fps"},
            "notes": "video-soundtrack beats.py --stems；時間＝成片秒（已扣 offset）"}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio"); ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--offset", type=float, default=0.0); ap.add_argument("--duration", type=float)
    ap.add_argument("--out", default="beats.json")
    ap.add_argument("--stems"); ap.add_argument("--audio-json")
    a = ap.parse_args()
    r = analyze(a.audio, a.fps, a.offset, a.duration, stems=a.stems)
    save_json(a.out, r)
    if a.audio_json and a.stems:
        save_json(a.audio_json, to_audio_json(r))
    print(f"bpm={r['bpm']} beats={len(r['beats_s'])} downbeats={len(r['downbeats_s'])} cv={r['beat_interval_cv']} → {a.out}")
