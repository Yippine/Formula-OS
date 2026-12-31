#!/usr/bin/env python3
"""lyrics.json 人工校驗圖：低信心字 → 人聲分軌放大圖（寬頻＋窄頻頻譜、RMS、擦音比、flux onset、本片字界、Whisper 字界、拍格）。
流程（吸收 mexicat/pdoom-video analysis/zoom.py 的做法，MIT）：lyrics_align.py → 本腳本產圖 → Opus 讀 PNG 判定 → 只在圖上證據明確時寫 fixes.json（每筆附 why）→ lyrics_align.py --fix 重跑。
候選字只取 lyrics.json 自己的 qa.low_conf_words（Whisper 分歧）或 --words 指定；禁用答案檔挑字。
用法：$VOICE_EXTRACT_PYTHON lyrics_zoom.py <vocals.wav> <lyrics.json> --out <dir> [--words "me@21.36,We@38.2"] [--pad 0.8] [--audio audio.json]
輸出：<dir>/zoom-<word>@<t>.png ＋ <dir>/index.json（每圖：字、本片起點、規則、Whisper 起點）。
"""
import argparse, json, re
from pathlib import Path


def norm(w):
    return re.sub(r"[^a-z0-9']", "", w.lower())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("vocals"); ap.add_argument("lyrics"); ap.add_argument("--out", required=True)
    ap.add_argument("--words", help="逗號分隔 字@秒；省略＝qa.low_conf_words"); ap.add_argument("--pad", type=float, default=0.8)
    ap.add_argument("--audio", help="audio.json（畫 beat／downbeat 格）")
    a = ap.parse_args()
    import numpy as np, librosa, matplotlib
    matplotlib.use("Agg"); import matplotlib.pyplot as plt
    ly = json.loads(Path(a.lyrics).read_text(encoding="utf-8"))
    words = [w for l in ly["lines"] for w in l["words"]]
    wc = Path(a.lyrics).with_suffix(".whisper.json")
    ww = json.loads(wc.read_text())["words"] if wc.exists() else []
    au = json.loads(Path(a.audio).read_text()) if a.audio else {}
    picks = (a.words.split(",") if a.words else ly.get("qa", {}).get("low_conf_words", []))
    y, sr = librosa.load(a.vocals, sr=22050, mono=True)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); idx = []
    for p in picks:
        wtxt, ts = p.rsplit("@", 1); t = float(ts)
        w = min(words, key=lambda x: (norm(x["w"]) != norm(wtxt), abs(x["start"] - t)))
        t0, t1 = max(0, w["start"] - a.pad), w["end"] + a.pad * 0.6
        seg = y[int(t0 * sr):int(t1 * sr)]; hop = 44
        S = librosa.amplitude_to_db(np.abs(librosa.stft(seg, n_fft=512, hop_length=hop)), ref=np.max)
        S2 = librosa.amplitude_to_db(np.abs(librosa.stft(seg, n_fft=2048, hop_length=hop)), ref=np.max)
        fr, fr2 = librosa.fft_frequencies(sr=sr, n_fft=512), librosa.fft_frequencies(sr=sr, n_fft=2048)
        rms = librosa.amplitude_to_db(librosa.feature.rms(y=seg, frame_length=1024, hop_length=110)[0])
        on = librosa.onset.onset_strength(y=seg, sr=sr, hop_length=110)
        tt = t0 + np.arange(len(rms)) * 110 / sr
        fig, ax = plt.subplots(3, 1, figsize=(18, 9), sharex=True, gridspec_kw=dict(height_ratios=[2, 1.6, 1]))
        ext = [t0, t0 + S.shape[1] * hop / sr]
        ax[0].imshow(S[fr <= 11000], origin="lower", aspect="auto", cmap="magma", vmin=-75, vmax=0, extent=ext + [0, 11000]); ax[0].set_ylabel("0-11 kHz")
        ax[1].imshow(S2[fr2 <= 3000], origin="lower", aspect="auto", cmap="magma", vmin=-75, vmax=0, extent=ext + [0, 3000]); ax[1].set_ylabel("0-3 kHz")
        ax[2].plot(tt, rms, "k", lw=1); axb = ax[2].twinx(); axb.fill_between(tt[:len(on)], 0, on[:len(tt)], color="tab:green", alpha=0.35)
        ax[2].set_ylim(-70, 0); ax[2].set_ylabel("rms dB / flux")
        for x in words:
            if t0 <= x["start"] < t1:
                for k in range(3):
                    ax[k].axvline(x["start"], color="cyan" if x is w else "white" if k < 2 else "gray", lw=2 if x is w else 1)
                ax[0].text(x["start"] + 0.005, 10200, x["w"] + ("*" if x is w else ""), color="cyan", fontsize=11)
        for (n_, s_, e_) in ww:
            if t0 < s_ < t1:
                ax[1].axvline(s_, color="lime", ls="--", lw=1); ax[1].text(s_ + 0.005, 2800, "W:" + n_, color="lime", fontsize=9)
        for b in au.get("beats", []):
            if t0 < b < t1:
                ax[2].axvline(b, color="orange", lw=0.6, alpha=0.6)
        for b in au.get("downbeats", []):
            if t0 < b < t1:
                ax[2].axvline(b, color="red", lw=1.2, alpha=0.8)
        ax[2].set_xlim(t0, t1); ax[2].set_xticks(np.arange(round(t0, 1), t1, 0.1)); ax[2].tick_params(axis="x", labelsize=7, rotation=90)
        fig.suptitle(f"{w['w']} @ {w['start']:.3f}s  rule={w.get('rule', '?')}  conf={w.get('conf')}  (cyan=本片 white=鄰字 lime=Whisper red=downbeat)")
        name = f"zoom-{norm(w['w'])}@{w['start']:.2f}.png"; fig.tight_layout(); fig.savefig(out / name, dpi=70); plt.close(fig)
        wh = [s_ for (n_, s_, e_) in ww if n_ == norm(w["w"]) and abs(s_ - w["start"]) < 1.5]
        idx.append({"png": name, "w": w["w"], "start": w["start"], "rule": w.get("rule"), "whisper": wh[:1]})
    (out / "index.json").write_text(json.dumps(idx, ensure_ascii=False, indent=1))
    print(json.dumps(idx, ensure_ascii=False))


if __name__ == "__main__":
    main()
