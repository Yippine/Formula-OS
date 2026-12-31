#!/usr/bin/env python3
"""歌詞文字＋人聲分軌 → 字級 lyrics.json（CTC 強制對齊 → 起點吸附人聲 onset → faster-whisper 交叉校驗）。
環境：torch＋torchaudio＋faster-whisper＋librosa 的 venv（重用 voice-extract：$VOICE_EXTRACT_PYTHON）；WSL 無 mlx。
權重（皆 MIT，torchaudio 自動下載快取，合計約 2.9 GB）：wav2vec2 large-lv60k-960h＋HuBERT large＋wav2vec2 base 三模型機率融合；faster-whisper large-v3-turbo（MIT，HF 快取）只做交叉校驗與句內大字距仲裁。
      MMS_FA（CC-BY-NC）預設不用。
用法：$VOICE_EXTRACT_PYTHON lyrics_align.py <vocals.wav> <lyrics.txt> --out lyrics.json [--fps 30] [--pron "FOOM=foom,AGI=ay gee eye"]
                                         [--no-whisper] [--truth ref_lyrics.json]  # truth 只做誤差報告，不參與對齊
lyrics.txt：一行一句（空行略過）。輸出 schema 對齊 pdoom-video data/lyrics.json：
  {lines:[{i,text,start,end,words:[{w,start,end,conf}]}], method, notes, qa:{whisper_agree, ...}}
時間＝輸入音檔時間（stems.py 與原曲逐樣本對齊）。
"""
import argparse, difflib, json, re, sys
from pathlib import Path

LETTER = dict(A="ay", B="bee", C="see", D="dee", E="ee", F="eff", G="gee", H="aitch", I="eye", J="jay", K="kay", L="el", M="em",
              N="en", O="oh", P="pee", Q="cue", R="are", S="ess", T="tee", U="you", V="vee", W="double you", X="ex", Y="why", Z="zee")
FRAME = 0.02  # wav2vec2 emission hop (320 samples @16k)


def spell(tok, pron):
    """顯示字 → 發音字串（大寫縮寫逐字母念；--pron 覆寫）。"""
    core = re.sub(r"[^\w']", "", tok)
    if core in pron:
        return pron[core]
    out = []
    for part in re.findall(r"[A-Z]{2,}(?![a-z])|[A-Z]?[a-z']+|[A-Z]|\d+", core):
        caps = part.isupper() and part.isalpha()
        vowels = sum(c in "AEIOUY" for c in part) / max(len(part), 1)
        if caps and (len(part) <= 3 or vowels < 0.34):
            out += [LETTER[c] for c in part]
        else:
            out.append(part)
    return " ".join(out)


def tokens_for(text, pron):
    words = []
    for raw in text.split():
        disp = raw.strip()
        if not re.search(r"[A-Za-z0-9]", disp):
            continue
        say = spell(disp, pron).upper()
        say = re.sub(r"[^A-Z' ]", "", say).strip()
        if say:
            words.append((disp, say))
    return words


def load_mono16(path):
    import librosa, numpy as np
    y, sr = librosa.load(path, sr=16000, mono=False)
    y = np.atleast_2d(y)
    chans = [y.mean(0)] + ([y[0], y[1]] if y.shape[0] == 2 else [])
    return chans


MODELS = {"lv60k": "WAV2VEC2_ASR_LARGE_LV60K_960H", "hubert-large": "HUBERT_ASR_LARGE", "base": "WAV2VEC2_ASR_BASE_960H"}  # 皆 fairseq MIT、同字表


def emissions(chans, dev, models=("lv60k",)):
    """多模型 × 多聲道（mono＋L＋R，副歌常 L/R 雙軌）機率混合，切 20s 帶 2s 上下文。"""
    import torch, torchaudio, numpy as np
    probs = None; k = 0
    for mname in models:
        b = getattr(torchaudio.pipelines, MODELS[mname])
        model = b.get_model().to(dev).eval(); labels = b.get_labels()
        for ch in chans:
            p = _emit(model, ch, dev)
            probs = p if probs is None else probs[:len(p)] + p[:len(probs)]; k += 1
        del model
    probs /= k
    return np.log(probs + 1e-12), labels


def _emit(model, ch, dev):
    import torch, numpy as np
    n = len(ch); hop = 20 * 16000; ctx = 2 * 16000; parts = []
    for s in range(0, n, hop):
        a0, a1 = max(0, s - ctx), min(n, s + hop + ctx)
        x = torch.from_numpy(np.ascontiguousarray(ch[a0:a1])).float()[None].to(dev)
        with torch.inference_mode():
            e, _ = model(x)
        lp = torch.log_softmax(e[0], -1).cpu().numpy()
        f0 = int(round((s - a0) / 320)); nf = int(round((min(n, s + hop) - s) / 320))
        parts.append(lp[f0:f0 + nf])
    return np.exp(np.concatenate(parts, 0))


def align(lp, labels, lines, star_logp):
    import numpy as np, torch, torchaudio.functional as F
    idx = {c: i for i, c in enumerate(labels)}
    star = lp.shape[1]
    em = np.concatenate([lp, np.full((lp.shape[0], 1), star_logp, dtype=lp.dtype)], 1)
    tgt, owner = [star], [None]  # owner: (line, word) per target token
    for li, words in enumerate(lines):
        for wi, (_, say) in enumerate(words):
            if wi:
                tgt.append(idx["|"]); owner.append(None)
            for c in say.replace(" ", ""):
                if c in idx:
                    tgt.append(idx[c]); owner.append((li, wi))
        tgt.append(star); owner.append(None)
    ali, _ = F.forced_align(torch.from_numpy(em)[None].float(), torch.tensor([tgt], dtype=torch.int32), blank=0)
    ali = ali[0].numpy()
    # walk the frame path: token k starts when label changes into tgt[k]
    spans = {}
    k = -1; prev = 0
    for f, lab in enumerate(ali):
        if lab != 0 and lab != prev:
            k += 1
            while k < len(tgt) and tgt[k] != lab:
                k += 1
        if lab != 0 and k < len(tgt) and owner[k] is not None:
            s = spans.setdefault(owner[k], [f, f]); s[1] = f
        prev = lab
    return spans


def repair_gaps(lp, labels, lines, spans, star_logp, max_gap=1.0, wref=None):
    """句內字距 > max_gap 秒＝可疑（多半被尾音／和聲 ad-lib 拉走）→ 把後段字在「前字結束後 max_gap＋所需長度」窗內局部重對齊；
    只有 Whisper 對該字的起點更支持新位置才採用（長音本來就會造成大字距，無 Whisper 佐證不改）。"""
    import numpy as np, torch, torchaudio.functional as F
    idx = {c: i for i, c in enumerate(labels)}; star = lp.shape[1]; fixed = []
    for li, words in enumerate(lines):
        for wi in range(1, len(words)):
            a, b = spans.get((li, wi - 1)), spans.get((li, wi))
            if not a or not b or (b[0] - a[1]) * FRAME <= max_gap:
                continue
            seq = list(range(wi, len(words)))
            tgt, own = [star], [None]
            for j in seq:
                if j != wi:
                    tgt.append(idx["|"]); own.append(None)
                for c in words[j][1].replace(" ", ""):
                    if c in idx:
                        tgt.append(idx[c]); own.append(j)
            tgt.append(star); own.append(None)
            f0 = a[1] + 1; f1 = min(lp.shape[0], f0 + int((max_gap + 0.5) / FRAME) + 4 * len(tgt))
            if f1 - f0 < len(tgt) * 2:
                continue
            em = np.concatenate([lp[f0:f1], np.full((f1 - f0, 1), star_logp, dtype=lp.dtype)], 1)
            ali, _ = F.forced_align(torch.from_numpy(em)[None].float(), torch.tensor([tgt], dtype=torch.int32), blank=0)
            k, prev, new = -1, 0, {}
            for f, lab in enumerate(ali[0].numpy()):
                if lab != 0 and lab != prev:
                    k += 1
                    while k < len(tgt) and tgt[k] != lab:
                        k += 1
                if lab != 0 and k < len(tgt) and own[k] is not None:
                    s_ = new.setdefault(own[k], [f + f0, f + f0]); s_[1] = f + f0
                prev = lab
            w = (wref or {}).get((li, wi))
            if len(new) == len(seq) and w is not None and abs(new[wi][0] * FRAME - w) < abs(b[0] * FRAME - w):
                for j in seq:
                    spans[(li, j)] = new[j]
                fixed.append((li, wi))
    return fixed


def refine(spans, lines, vocal_path, cfg, wfix=None):
    """CTC 粗起點 →（Whisper 大分歧改採 Whisper）→ 休止後回推人聲再進入點 → 吸附人聲 onset；
    終點＝連音接下一字，否則人聲掉到字峰值 −15 dB。wfix: {(li,wi): whisper_start}"""
    import librosa, numpy as np
    y, sr = librosa.load(vocal_path, sr=22050, mono=True)
    hop = 220  # 10 ms
    on_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    onsets = librosa.onset.onset_detect(onset_envelope=on_env, sr=sr, hop_length=hop, units="time", backtrack=True)
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]; db = 20 * np.log10(rms + 1e-9)
    floor = np.percentile(db, cfg["floor_pct"]); env_med = float(np.median(on_env)) + 1e-9
    fi = lambda t: int(min(max(t / 0.01, 0), len(db) - 1))
    out, fixed = [], []
    for li, words in enumerate(lines):
        row = []
        for wi, _ in enumerate(words):
            s = spans.get((li, wi))
            row.append(None if not s else [s[0] * FRAME + cfg["bias"], (s[1] + 1) * FRAME])
        # 1) whisper fusion on gross disagreement (keeps word order)
        for wi, r in enumerate(row):
            wt = (wfix or {}).get((li, wi))
            if r is None or wt is None or not cfg["fuse"] or abs(r[0] - wt) <= cfg["fuse"]:
                continue
            lo = max([row[j][0] for j in range(wi) if row[j]] + [-1e9]); hi = min([row[j][0] for j in range(wi + 1, len(row)) if row[j]] + [1e9])
            if lo < wt < hi:
                r[0] = wt; fixed.append((li, wi))
        prev_end = out[-1][-1][1] if out and out[-1] and out[-1][-1] else 0.0
        for wi, r in enumerate(row):
            if r is None:
                continue
            t0 = r[0]
            pe = next((row[j][1] for j in range(wi - 1, -1, -1) if row[j]), prev_end)
            # 2) re-entry after a rest: walk back while the voice is still sounding (≤0.6 s, not before previous end)
            k = fi(t0)
            if cfg["reentry"] and (t0 - pe > cfg["rest"] or wi == 0):
                lim = fi(max(pe + 0.02, t0 - cfg["reentry"])); peak = db[k:fi(r[1]) + 1].max() if fi(r[1]) > k else db[k]
                k0 = k
                while k > lim and db[k - 1] > max(peak - cfg["reentry_db"], floor + cfg["floor_add"]):
                    k -= 1
                if cfg["reentry_mode"] == "always" or k > lim:  # rest 模式：真的找到休止（人聲掉下門檻）才採用；連唱不動
                    t0 = k * 0.01
            # 3) snap to the earliest vocal onset just before the CTC spike (consonant attack precedes the vowel peak)
            if cfg["snap_mode"] == "flux":  # strongest spectral-flux frame in the window (works for legato too)
                a0, a1 = fi(t0 - cfg["snap_back"]), fi(t0 + cfg["snap_fwd"]) + 1
                seg_ = on_env[a0:a1]
                if len(seg_) and seg_.max() > cfg["flux_k"] * env_med:
                    t0 = (a0 + int(np.argmax(seg_))) * 0.01
                near = []
            else:
                near = onsets[(onsets >= t0 - cfg["snap_back"]) & (onsets <= t0 + cfg["snap_fwd"])] if len(onsets) else []
            if len(near):
                t0 = float(near.min()) if cfg["snap_mode"] == "earliest" else float(near[np.argmin(np.abs(near - t0))])
            r[0] = max(t0, pe - 0.0 if wi else 0.0)
        for wi, r in enumerate(row):  # ends
            if r is None:
                continue
            nxt = next((row[j][0] for j in range(wi + 1, len(row)) if row[j]), None)
            a, b = fi(r[0]), fi(max(r[1], r[0] + 0.02))
            peak = db[a:b + 1].max()
            e = b; lim = fi(nxt) if nxt else min(len(db) - 1, b + 300)
            while e < lim and db[e] > peak - 15:
                e += 1
            t1 = e * 0.01
            if nxt and nxt - t1 < cfg["legato"]:
                t1 = nxt
            r[1] = max(t1, r[0] + 0.06)
        out.append(row)
    return out, fixed


# ---- refine v2：移植 mexicat/pdoom-video analysis/align.py refine()（MIT，Giacomo Magnanini）三規則，逐字套用 ----
FRIC_START = re.compile(r"(s|sh|ch|z|f|th|j|c[eiy]|x|h)")
VOICED_TH = {"the", "there", "there's", "that", "that's", "they", "this", "then"}
FRIC_END = re.compile(r"(s|z|f|x|ce|se|ze|sh|ch)$")


def vocal_feats(vocal_path):
    """5 ms hop：rms dB、log-mel spectral flux onset、sib_ratio（4–10.5k 對 90–1.5k 能量比，dB）。"""
    import librosa, numpy as np
    y, sr = librosa.load(vocal_path, sr=22050, mono=True); hop = 110
    rms = librosa.feature.rms(y=y, frame_length=1024, hop_length=hop, center=True)[0]
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=hop, center=True)) ** 2
    fr = librosa.fft_frequencies(sr=sr, n_fft=1024)
    sib = S[(fr > 4000) & (fr < 10500)].sum(0); low = S[(fr > 90) & (fr < 1500)].sum(0)
    logmel = librosa.power_to_db(librosa.feature.melspectrogram(S=S, sr=sr, n_mels=96, fmax=8000), ref=np.max)
    on = librosa.onset.onset_strength(S=logmel, sr=sr, hop_length=hop, lag=2, max_size=3)
    n = min(len(rms), S.shape[1], len(on))
    return {"hop": hop / sr, "rms_db": librosa.amplitude_to_db(rms[:n], ref=1.0), "onset": on[:n],
            "sib_ratio": librosa.power_to_db(sib[:n] + 1e-10) - librosa.power_to_db(low[:n] + 1e-10)}


def _runs(mask):
    import numpy as np
    m = np.concatenate([[False], mask, [False]]).astype(np.int8); d = np.diff(m)
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def refine_v2(spans, lines, vocal_path, fix=None):
    """rest-onset（≥50 ms 靜音後人聲再進入早於 CTC 40 ms 以上 → 取再進入點；CTC 對長母音起點偏晚）
    → onset-snap（CTC 起點前窗內最強 flux 峰，母音開頭窗 0.25 s、子音 0.12 s；略過後接擦音的峰＝前字尾子音）
    → fricative（s/sh/ch/z/f/th/j/h 開頭：CTC 標在擦音尾，回推到 4–10 kHz 噪聲起點）；
    終點＝人聲比字 P90 低 15 dB 持續 60 ms，否則連音接下一字。fix＝{(li,wi): {start?, end?}} 人工校正（看 zoom 圖後才填）。"""
    import numpy as np
    from scipy.ndimage import maximum_filter1d, median_filter, uniform_filter1d
    from scipy.signal import find_peaks
    f = vocal_feats(vocal_path); hop = f["hop"]; fix = fix or {}
    r = median_filter(f["rms_db"], 5); loc = maximum_filter1d(r, int(1.5 / hop))
    sil = ~((r > -48.0) & (r > loc - 27.0)); n = len(r)
    sib = uniform_filter1d(f["sib_ratio"], 3); on = f["onset"]
    pk_idx, _ = find_peaks(on, height=0.3 * np.percentile(on, 99), distance=int(0.04 / hop))
    units = []
    for li, words in enumerate(lines):
        for wi, (_, say) in enumerate(words):
            sp = spans.get((li, wi))
            if sp:
                units.append(dict(li=li, wi=wi, text=say.lower().replace(" ", ""), cs=sp[0] * FRAME, ce=(sp[1] + 1) * FRAME, s=sp[0] * FRAME, rule="ctc"))
    for ui, u in enumerate(units):
        fx = fix.get((u["li"], u["wi"]))
        if fx and fx.get("start") is not None:
            u["s"], u["rule"] = fx["start"], "manual"; continue
        pu = units[ui - 1] if ui else None
        prev_ce, prev_cs = (pu["ce"], pu["cs"]) if pu else (0.0, 0.0)
        s = u["cs"]; done = False
        i0, i1 = int(prev_ce / hop), int(s / hop)
        if i1 - i0 > int(0.05 / hop):
            rs = [(a, b) for a, b in _runs(sil[i0:i1]) if (b - a) * hop >= 0.05]
            if rs:
                onset = (i0 + rs[-1][1]) * hop
                if s - onset > 0.04:
                    # breath guard（i22 新增）：非擦音開頭字，再進入點後若是寬頻噪聲（擦音比 > -5 dB＝吸氣／殘響），往後推到有聲段
                    j = int(onset / hop)
                    if not FRIC_START.match(u["text"]):
                        while j < i1 and np.median(sib[j:j + int(0.06 / hop)]) > -5:
                            j += 1
                    u["s"], u["rule"] = j * hop, "rest-onset" if j == int(onset / hop) else "rest-onset+breath"
                done = True
        if not done:
            vowel = u["text"][:1] in "aeiou"
            lo = max(prev_ce - 0.06, prev_cs + 0.08, s - (0.25 if vowel else 0.12)); hi = s + 0.04
            best, bsc = None, 0.0
            for p in pk_idx:
                if lo <= p * hop <= hi and np.median(sib[p:p + int(0.06 / hop)]) < -5:
                    dt = s - p * hop; wgt = 1.0 if dt < 0.06 else max(0.4, 1 - (dt - 0.06) / 0.4)
                    if on[p] * wgt > bsc:
                        best, bsc = p, on[p] * wgt
            if best is not None and abs(best * hop - 0.01 - s) > 0.02:
                u["s"], u["rule"] = best * hop - 0.01, "onset-snap"
        if FRIC_START.match(u["text"]) and u["text"] not in VOICED_TH:
            pfe = pu is not None and FRIC_END.search(pu["text"]) is not None
            lo_t = prev_ce + 0.02 if pfe else prev_ce - 0.10
            if pu is not None:
                lo_t = max(lo_t, pu["s"] + 0.10)
            lo_ = int(max(lo_t, s - 0.30, 0) / hop); a, b = max(int((s - 0.15) / hop), lo_), int((s + 0.06) / hop)
            if b > a:
                pk = a + int(np.argmax(sib[a:b]))
                base = np.percentile(sib[max(0, lo_ - int(0.4 / hop)):lo_ + 1], 25) if lo_ > 0 else -40
                if sib[pk] >= base + 8:
                    thr = 0.5 * (base + sib[pk]); j = pk
                    while j - 1 >= lo_ and sib[j - 1] > thr:
                        j -= 1
                    if j * hop < u["s"] - 0.02:
                        u["s"], u["rule"] = j * hop, "fricative"
    for ui in range(1, len(units)):
        units[ui]["s"] = max(units[ui]["s"], units[ui - 1]["s"] + 0.03)
    for ui, u in enumerate(units):
        nxt = units[ui + 1]["s"] if ui + 1 < len(units) else n * hop
        e = max(u["ce"], u["s"] + 0.08); j0, j1 = int(u["s"] / hop), int(e / hop)
        level = np.percentile(r[j0:max(j1, j0 + 1)], 90); jn = int(nxt / hop); low = r < level - 15.0; need = int(0.06 / hop)
        q = None; j = j1
        while j < min(jn, n - need):
            if low[j] and low[j:j + need].all():
                q = j * hop; break
            j += 1
        end = min(q, nxt) if q is not None else nxt
        end = max(end, u["s"] + 0.04)
        if nxt - end < 0.03:
            end = nxt
        fx = fix.get((u["li"], u["wi"]))
        if fx and fx.get("end") is not None:
            end = fx["end"]
        u["e"] = end
    out = [[None] * len(w) for w in lines]; rules = {}
    for u in units:
        out[u["li"]][u["wi"]] = [u["s"], u["e"]]; rules[(u["li"], u["wi"])] = u["rule"]
    return out, rules


def load_fix(path, lines):
    """fixes.json：[{line:<行號>, word:<字或 index>, start?, end?, why:<看圖依據>}]；why 必填（人工校正須留證）。"""
    if not path:
        return {}
    out = {}
    for x in json.loads(Path(path).read_text(encoding="utf-8")):
        if not x.get("why"):
            sys.exit("fixes.json: every entry needs 'why' (evidence from the zoom plot)")
        li = int(x["line"]); w = x["word"]
        wi = w if isinstance(w, int) else next(i for i, (d, _) in enumerate(lines[li]) if norm(d) == norm(w))
        out[(li, wi)] = {k: x[k] for k in ("start", "end") if k in x}
    return out


def whisper_words(vocal_path, lang="en"):
    from faster_whisper import WhisperModel
    m = WhisperModel("mobiuslabsgmbh/faster-whisper-large-v3-turbo", device="cuda", compute_type="float16")
    segs, _ = m.transcribe(vocal_path, language=lang, word_timestamps=True, vad_filter=False, condition_on_previous_text=False)
    return [(re.sub(r"[^a-z0-9']", "", w.word.lower()), w.start, w.end) for s in segs for w in (s.words or [])]


def norm(w):
    return re.sub(r"[^a-z0-9']", "", w.lower())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("vocals"); ap.add_argument("lyrics"); ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=int, default=30); ap.add_argument("--pron", default="")
    ap.add_argument("--star", type=float, default=-1.0, help="star(垃圾)token 的 log 機率；越低越不吞歌詞")
    ap.add_argument("--bias", type=float, default=0.0, help="CTC 起點常數校正（秒）")
    ap.add_argument("--fuse", type=float, default=0.0, help="CTC 與 Whisper 起點差超過此秒數改採 Whisper；0＝只校驗不融合")
    ap.add_argument("--reentry", type=float, default=0.6, help="休止後回推人聲再進入點的上限秒數；0＝關")
    ap.add_argument("--snap-back", type=float, default=0.15, help="起點往前找人聲 onset 的窗（CTC 尖峰多落在母音，晚於子音起點）")
    ap.add_argument("--snap-fwd", type=float, default=0.03)
    ap.add_argument("--snap-mode", default="nearest", choices=["nearest", "earliest", "flux"])
    ap.add_argument("--flux-k", type=float, default=2.0)
    ap.add_argument("--models", default="lv60k,hubert-large,base", help="逗號分隔：lv60k,hubert-large,base（皆 MIT）")
    ap.add_argument("--reentry-db", type=float, default=18.0, help="回推時人聲仍算「在唱」的門檻：字峰值以下 N dB")
    ap.add_argument("--reentry-mode", default="always", choices=["always", "rest"])
    ap.add_argument("--floor-pct", type=float, default=20.0, help="人聲底噪估計百分位（回推門檻下限＝底噪＋3 dB）")
    ap.add_argument("--max-gap", type=float, default=1.0, help="句內字距上限（秒），超過即局部重對齊；0＝關")
    ap.add_argument("--refine", default="v2", choices=["v1", "v2"], help="v2＝pdoom 三規則（rest-onset／onset-snap／fricative，預設）；v1＝舊 reentry＋nearest onset")
    ap.add_argument("--fix", help="人工校正 fixes.json（先跑 lyrics_zoom.py 看圖；每筆附 why）")
    ap.add_argument("--no-whisper", action="store_true"); ap.add_argument("--truth")
    a = ap.parse_args()
    import cache_key, numpy as np, torch
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    pron = dict(kv.split("=", 1) for kv in a.pron.split(",") if "=" in kv)
    texts = [l.strip() for l in Path(a.lyrics).read_text(encoding="utf-8").splitlines() if l.strip()]
    lines = [tokens_for(t, pron) for t in texts]
    ec = Path(a.out).with_suffix(".emis.npz")  # 快取：同人聲檔＋同模型組不重算 CTC 機率
    src = cache_key.file_key(a.vocals); key = src + "|" + a.models
    if ec.exists() and str(np.load(ec)["key"]) == key:
        z = np.load(ec); lp, labels = z["lp"], [str(x) for x in z["labels"]]
    else:
        lp, labels = emissions(load_mono16(a.vocals), dev, a.models.split(","))
        np.savez_compressed(ec, lp=lp, labels=np.array(labels), key=np.array(key))
    spans = align(lp, labels, lines, a.star)
    cfg = {"bias": a.bias, "snap_back": a.snap_back, "snap_fwd": a.snap_fwd, "legato": 0.12, "rest": 0.15, "snap_mode": a.snap_mode, "flux_k": a.flux_k, "fuse": a.fuse, "reentry": a.reentry, "reentry_db": a.reentry_db, "reentry_mode": a.reentry_mode, "floor_pct": a.floor_pct, "floor_add": 6.0 if a.floor_pct >= 10 else 3.0}
    wc = Path(a.out).with_suffix(".whisper.json")  # 快取：同一人聲檔重跑對齊不重轉錄
    if a.no_whisper:
        ww = []
    elif wc.exists() and json.loads(wc.read_text()).get("src") == src:
        ww = [tuple(w) for w in json.loads(wc.read_text())["words"]]
    else:
        ww = whisper_words(a.vocals); wc.write_text(json.dumps({"src": src, "words": ww}))
    # whisper cross-check: sequence-match normalized words
    flat = [(li, wi, norm(lines[li][wi][0])) for li in range(len(lines)) for wi in range(len(lines[li]))]
    agree = {}
    if ww:
        sm = difflib.SequenceMatcher(a=[f[2] for f in flat], b=[w[0] for w in ww], autojunk=False)
        for blk in sm.get_matching_blocks():
            for k in range(blk.size):
                li, wi, _ = flat[blk.a + k]; agree[(li, wi)] = ww[blk.b + k][1]
    gap_fixed = repair_gaps(lp, labels, lines, spans, a.star, a.max_gap, agree) if a.max_gap > 0 else []
    rules = {}
    if a.refine == "v2":
        times, rules = refine_v2(spans, lines, a.vocals, load_fix(a.fix, lines)); fixed = []
    else:
        times, fixed = refine(spans, lines, a.vocals, cfg, agree)
    out_lines = []; deltas = []
    for li, words in enumerate(lines):
        row = []
        for wi, (disp, say) in enumerate(words):
            t = times[li][wi]
            if t is None:
                continue
            wt = agree.get((li, wi))
            d = None if wt is None else t[0] - wt
            if d is not None:
                deltas.append(abs(d))
            conf = 0.5 if d is None else round(float(max(0.35, 1.0 - min(abs(d), 0.5) * 1.3)), 2)
            if (li, wi) in fixed:
                conf = 0.45
            w = {"w": disp, "start": round(t[0], 3), "end": round(t[1], 3), "conf": conf}
            if say.lower() != norm(disp):
                w["say"] = say.lower()
            if rules.get((li, wi)):
                w["rule"] = rules[(li, wi)]
                if w["rule"] == "manual":
                    w["conf"] = min(w["conf"], 0.7)
            row.append(w)
        nxt_line = next((times[j][k][0] for j in range(li + 1, len(lines)) for k in range(len(times[j])) if times[j][k]), None)
        if row and nxt_line is not None and row[-1]["end"] > nxt_line:  # 句尾不得蓋到下一句第一字
            row[-1]["end"] = round(max(row[-1]["start"] + 0.06, nxt_line), 3)
        if row:
            out_lines.append({"i": li, "text": texts[li], "start": row[0]["start"], "end": row[-1]["end"], "words": row})
    qa = {"words": sum(len(l["words"]) for l in out_lines), "whisper_matched": len(deltas),
          "whisper_median_abs_s": round(float(np.median(deltas)), 3) if deltas else None,
          "whisper_p95_abs_s": round(float(np.percentile(deltas, 95)), 3) if deltas else None,
          "whisper_fused": len(fixed), "gap_repaired": len(gap_fixed),
          "low_conf_words": [w["w"] + "@" + str(w["start"]) for l in out_lines for w in l["words"] if w["conf"] < 0.6][:40]}
    res = {"lines": out_lines, "fps": a.fps,
           "method": "CTC forced alignment on the Demucs vocal stem: probability mixture of wav2vec2 large-lv60k-960h + HuBERT large + wav2vec2 base (all fairseq MIT) over mono+L+R; one global Viterbi with star tokens between lines; intra-line gaps > max_gap re-aligned locally when Whisper agrees; " + ("starts refined by the pdoom-video rules (MIT): rest-onset after >=50 ms silence, strongest spectral-flux onset before the CTC start (vowel 0.25 s / consonant 0.12 s window, skipping peaks followed by frication), fricative onset back-tracked on 4-10 kHz noise; end = -15 dB for 60 ms else legato; manual fixes only from zoom plots (fixes.json with evidence)" if a.refine == "v2" else "start walked back to voice re-entry (<=0.6 s, peak-18 dB) then snapped to the nearest vocal onset (-150/+30 ms); end = legato next start or -15 dB drop") + "; cross-checked with faster-whisper large-v3-turbo word timestamps (fuse=0: check only).",
           "params": {"star_logp": a.star, "refine": a.refine, "fix": a.fix, **cfg}, "notes": "", "qa": qa}
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1))
    rep = dict(res["qa"])
    if a.truth:  # 答案比對另檔存放，lyrics.json 本身不含任何答案資訊
        rep["truth"] = compare(out_lines, json.loads(Path(a.truth).read_text()), a.fps)
        Path(a.out).with_suffix(".truth.json").write_text(json.dumps(rep["truth"], ensure_ascii=False, indent=1))
    print(json.dumps(rep, ensure_ascii=False))


def compare(mine, truth, fps):
    """字級起點誤差（幀）：依行內容序列配對（不靠時間）。"""
    import numpy as np
    tw = [(norm(w["w"]), w["start"]) for l in truth["lines"] for w in l["words"]]
    mw = [(norm(w["w"]), w["start"]) for l in mine for w in l["words"]]
    sm = difflib.SequenceMatcher(a=[x[0] for x in mw], b=[x[0] for x in tw], autojunk=False)
    d = []; worst = []
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            e = mw[blk.a + k][1] - tw[blk.b + k][1]; d.append(e); worst.append((abs(e), mw[blk.a + k][0], mw[blk.a + k][1], round(e, 3)))
    d = np.array(d); af = np.abs(d) * fps
    worst.sort(reverse=True)
    return {"matched": int(len(d)), "of": len(mw), "median_frames": round(float(np.median(af)), 2), "p95_frames": round(float(np.percentile(af, 95)), 2),
            "mean_signed_ms": round(float(d.mean() * 1000), 1), "within_2f": round(float((af <= 2).mean()), 3), "worst": [w[1:] for w in worst[:10]]}


if __name__ == "__main__":
    with __import__("resgate_client").lease("audio", mem="4G", cpu=2): main()  # ResourceAdmissionLaw：全機租約