#!/usr/bin/env python
"""voice-extract pipeline: 從影音混音中抽出指定講者的純淨人聲並合併成一支 mp3。

Extract(media, ranges | transcript+speaker)
  = Audio → Separate(demucs, auto) → Align(faster-whisper words) → Refine(energy 10ms)
  → Cut(fade+RMS) → Concat(gap) → Denoise(DeepFilterNet3) → Loudnorm(EBU R128) → mp3 + cutpoints.json → Verify(ASR)

環境由 resolve_env.sh 解析（VOICE_EXTRACT_PYTHON / VOICE_EXTRACT_DFN_DIR），本檔須以該 python 執行。
"""
from __future__ import annotations
import argparse, json, os, re, shutil, subprocess, sys, tempfile, types
from pathlib import Path
import numpy as np

# ---------- helpers ----------
def tsec(s: str) -> float:
    p = s.strip().split(":")
    p = [float(x) for x in p]
    return p[0] if len(p) == 1 else p[0] * 60 + p[1] if len(p) == 2 else p[0] * 3600 + p[1] * 60 + p[2]

def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.exit(f"CMD FAIL: {' '.join(map(str, cmd))}\n{r.stderr[-800:]}")
    return r

def log(*a): print(*a, file=sys.stderr, flush=True)

def read_text(p: Path) -> str:
    b = p.read_bytes()
    utf16 = b[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\0" in b   # 無此特徵不試 utf-16：偶數長度的 cp950 會被誤解成亂碼
    for enc in (("utf-16",) if utf16 else ()) + ("utf-8-sig", "cp950"):
        try: return b.decode(enc)
        except Exception: pass
    return b.decode("utf-8", "ignore")

# ---------- range sources ----------
def parse_ranges(spec: str):
    out = []
    for item in re.split(r"[,\n;]+", spec.strip()):
        if not item.strip(): continue
        a, b = re.split(r"\s*-\s*", item.strip(), 1)
        out.append((tsec(a), tsec(b), ""))
    return out

def parse_transcript(path: Path, speaker: str, audio_len: float):
    """lines like `語者 5  (14:26)` followed by text; turn = [t_i, t_{i+1})"""
    pat = re.compile(r"^\s*(.+?)\s*[\(（](\d{1,2}:\d{2}(?::\d{2})?)[\)）]\s*$")
    turns = []
    lines = read_text(path).splitlines()
    for i, ln in enumerate(lines):
        m = pat.match(ln)
        if not m: continue
        txt = ""
        for nx in lines[i + 1:i + 4]:
            if nx.strip() and not pat.match(nx): txt = nx.strip(); break
        turns.append((m.group(1).strip(), tsec(m.group(2)), txt))
    sel = []
    for k, (who, t0, txt) in enumerate(turns):
        if who != speaker: continue
        t1 = turns[k + 1][1] if k + 1 < len(turns) else audio_len
        if sel and t0 - sel[-1][1] < 0.3 and turns[k - 1][0] == speaker:
            sel[-1] = (sel[-1][0], t1, sel[-1][2] + " " + txt)
        else:
            sel.append((t0, t1, txt))
    return sel, sorted({w for w, _, _ in turns})

# ---------- core ----------
def _build_parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--ranges", help="秒或 mm:ss 區間，逗號分隔，如 11-38,0:57-1:02")
    ap.add_argument("--transcript"); ap.add_argument("--speaker")
    ap.add_argument("--out"); ap.add_argument("--label", default="")
    ap.add_argument("--gap", type=float, default=0.7)
    ap.add_argument("--separate", choices=["auto", "on", "off"], default="auto")
    ap.add_argument("--denoise", choices=["on", "off"], default="on")
    ap.add_argument("--lufs", type=float, default=-16.0)
    ap.add_argument("--lang", default="zh"); ap.add_argument("--model", default="large-v3")
    ap.add_argument("--pad", type=float, default=1.2, help="Whisper 對齊視窗外擴秒數")
    ap.add_argument("--tol", type=float, default=0.25, help="詞中心可落在區間外的容差秒數")
    ap.add_argument("--strict", action="store_true", help="不用 Whisper 修剪，僅能量貼齊")
    ap.add_argument("--edge-conf", type=float, default=0.35, help="區間頭尾連續低信心詞（多人重疊/他人殘句）門檻，低於即剔除；0 關閉")
    ap.add_argument("--merge", type=float, default=1.5, help="段內停頓超過此秒數即壓縮為 gap")
    ap.add_argument("--no-verify", action="store_true")
    ap.add_argument("--dfn-dir", default=os.environ.get("VOICE_EXTRACT_DFN_DIR", ""))
    ap.add_argument("--workdir")
    return ap


def _stage_input(a, S):
    import soundfile as sf, scipy.signal as ss
    src = Path(a.input).resolve()
    if not src.is_file(): sys.exit(f"找不到輸入檔：{src}")
    ffmpeg = shutil.which("ffmpeg") or sys.exit("需要 ffmpeg")
    work = Path(a.workdir) if a.workdir else Path(tempfile.mkdtemp(prefix="voice-extract-"))
    work.mkdir(parents=True, exist_ok=True)
    label = a.label or (a.speaker or ("清理版" if not a.ranges else "voice")).replace(" ", "")
    out = Path(a.out) if a.out else src.with_name(f"{src.stem}_{label}_純人聲.mp3")
    if out.resolve() == src or (out.exists() and out.samefile(src)): sys.exit(f"--out 不可指向輸入檔（會覆寫原始影音）：{src}")
    S.ffmpeg = ffmpeg
    S.label = label
    S.out = out
    S.sf = sf
    S.src = src
    S.ss = ss
    S.work = work


def _stage_audio(a, S):
    ffmpeg, sf, src, work = S.ffmpeg, S.sf, S.src, S.work
    # 1. Audio
    full = work / "full.wav"
    st = src.stat(); mark = work / "full.src"; key = f"{src}|{st.st_size}|{st.st_mtime_ns}"
    if not (full.exists() and mark.exists() and mark.read_text(encoding="utf-8") == key):
        mark.unlink(missing_ok=True)
        run([ffmpeg, "-y", "-loglevel", "error", "-i", str(src), "-vn", "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(full)])
        mark.write_text(key, encoding="utf-8")
    info = sf.info(full); sr = info.samplerate; audio_len = info.duration
    log(f"[audio] {audio_len:.1f}s @{sr}")
    S.audio_len = audio_len
    S.full = full
    S.sr = sr


def _stage_ranges(a, S):
    audio_len = S.audio_len
    # 2. Ranges
    if a.transcript:
        if not a.speaker: sys.exit("--transcript 需搭配 --speaker")
        cand, speakers = parse_transcript(Path(a.transcript), a.speaker, audio_len)
        if not cand: sys.exit(f"逐字稿中沒有講者「{a.speaker}」，可用：{speakers}")
        log(f"[ranges] transcript mode: {len(cand)} turns of {a.speaker}")
    elif a.ranges:
        cand = parse_ranges(a.ranges); log(f"[ranges] manual: {len(cand)}")
    else:
        cand = [(0.0, audio_len, "")]; a.strict = True
        log("[ranges] 未指定區間 → 整檔單段清理模式（去頭尾靜音 + 停頓壓縮 + 去噪 + 響度）")
    S.cand = cand


def _stage_separation(a, S):
    cand, full, sf, sr = S.cand, S.full, S.sf, S.sr
    # 3. Separation backend (demucs Python API, per-window; never whole-file → memory ∝ longest window)
    sep_model = None
    def separate(x):  # x: (T,2) float32 @44.1k → mono vocals float32
        import torch
        from demucs.apply import apply_model
        wav = torch.from_numpy(x.T.copy())
        ref = wav.mean(0); mean, std = ref.mean(), ref.std() + 1e-8
        wav = (wav - mean) / std
        with torch.no_grad():
            out = apply_model(sep_model, wav[None].to("cuda"), device="cuda", shifts=0, split=True, overlap=0.25, progress=False)[0]
        v = out[sep_model.sources.index("vocals")] * std + mean
        return v.mean(0).cpu().numpy().astype(np.float32)
    def load_sep():
        nonlocal sep_model
        if sep_model is None:
            from demucs.pretrained import get_model
            sep_model = get_model("htdemucs_ft"); sep_model.cuda().eval()
    use_sep = a.separate == "on"
    if a.separate == "auto":
        try:
            load_sep()
            s0 = cand[0][0]; lo = max(0, s0 - 5); x, _ = sf.read(full, start=int(lo * sr), stop=int((lo + 60) * sr), dtype="float32")
            v = separate(x); nv = x.mean(axis=1) - v
            ratio = 10 * np.log10((np.mean(nv ** 2) + 1e-12) / (np.mean(v ** 2) + 1e-12))
            use_sep = ratio > -25
            log(f"[separate] auto (60s sample @{lo:.0f}s): non-vocal/vocal = {ratio:.1f} dB → {'vocals stem' if use_sep else 'keep mixture'}")
        except Exception as ex:
            log("[separate] demucs 不可用，改用原始混音：", str(ex)[-200:]); use_sep = False
    if use_sep: load_sep()
    S.separate = separate
    S.use_sep = use_sep


def _stage_window_loader(a, S):
    full, separate, sf, sr, ss, use_sep, work = S.full, S.separate, S.sf, S.sr, S.ss, S.use_sep, S.work
    # 4. Window loader: mono (vocals or mixture) + 10ms energy for [lo,hi]
    THR = -38.0 if use_sep else None   # mixture: computed per window after window-level denoise
    dfn = Path(a.dfn_dir) if a.dfn_dir else None
    dfn_ok = a.denoise == "on" and dfn is not None and (dfn / "bin" / "deep-filter").is_file()
    dfn_model = next((dfn / "models").glob("*.tar.gz"), None) if dfn_ok else None
    def dfn_mono(m):  # window-level DeepFilterNet (used when no separation: mixture noise floor must be cleaned before energy gating)
        wd = work / "wdfn"; wd.mkdir(exist_ok=True); src_w = wd / "in.wav"; od = wd / "out"; od.mkdir(exist_ok=True)
        sf.write(src_w, ss.resample_poly(m, 48000, sr).astype(np.float32), 48000, subtype="PCM_16")
        r = subprocess.run([str(dfn / "bin" / "deep-filter"), "-m", str(dfn_model), "-D", "-a", "35", "-o", str(od), str(src_w)], capture_output=True, text=True)
        if r.returncode != 0: return m
        y, _ = sf.read(od / "in.wav", dtype="float32")
        return ss.resample_poly(y, sr, 48000).astype(np.float32)[:len(m)]
    def window(lo, hi):
        x, _ = sf.read(full, start=int(lo * sr), stop=int(hi * sr), dtype="float32")
        if x.ndim == 1: x = np.stack([x, x], 1)
        m = separate(x) if use_sep else x.mean(axis=1).astype(np.float32)
        if not use_sep and dfn_ok: m = dfn_mono(m)
        hop = int(sr * 0.01); n = len(m) // hop
        db = 20 * np.log10(np.sqrt(np.mean(m[:n * hop].reshape(n, hop) ** 2, axis=1)) + 1e-9)
        thr = THR if THR is not None else float(np.clip(max(np.percentile(db, 10) + 15, np.percentile(db, 90) - 25), -55, -30))
        return m, db, n, thr

    def refine(db, n, THR, s, e):  # s,e relative seconds within window
        si, ei = int(s / 0.01), min(int(e / 0.01), n - 2); hs = he = False
        if db[si] <= THR:
            si = next((i for i in range(si, min(si + 40, n)) if db[i] > THR), si)
        else:
            k = si
            while k > max(si - 25, 0) and db[k] > THR: k -= 1
            if db[k] > THR: hs = True
            else: si = k + 1
        if db[ei] <= THR:
            ei = next((j for j in range(ei, max(ei - 40, 0), -1) if db[j] > THR), ei)
        else:
            k = ei
            while k < min(ei + 25, n - 1) and db[k] > THR: k += 1
            if db[k] > THR: he = True
            else: ei = k - 1
        return si * 0.01, (ei + 1) * 0.01, hs, he

    def regions(db, n, THR, s, e, merge=1.5, mind=0.15):
        """speech blocks inside [s,e] (window-relative sec): merge pauses < merge, drop blocks < mind"""
        i0, i1 = int(s / 0.01), min(int(e / 0.01), n); out = []; on = None
        for i in range(i0, i1):
            if db[i] > THR and on is None: on = i
            if db[i] <= THR and on is not None: out.append([on * 0.01, i * 0.01]); on = None
        if on is not None: out.append([on * 0.01, i1 * 0.01])
        mg = []
        for r in out:
            if mg and r[0] - mg[-1][1] < merge: mg[-1][1] = r[1]
            else: mg.append(r)
        return [r for r in mg if r[1] - r[0] >= mind]
    S.THR = THR
    S.dfn = dfn
    S.dfn_model = dfn_model
    S.dfn_ok = dfn_ok
    S.refine = refine
    S.regions = regions
    S.window = window


def _stage_align(a, S):
    audio_len, cand, refine, regions, sr, ss, window = S.audio_len, S.cand, S.refine, S.regions, S.sr, S.ss, S.window
    # 5. Align (faster-whisper words)
    segs = []; clips = []; model = None
    if not a.strict:
        from faster_whisper import WhisperModel
        model = WhisperModel(a.model, device="cuda", compute_type="float16")
    WPAD = a.pad + 0.5
    for (s, e, hint) in cand:
        lo, hi = max(0, s - WPAD), min(audio_len, e + WPAD)
        m, db, n, thr = window(lo, hi)
        ws = we = None; txt = hint
        if not a.strict:
            clip = ss.resample_poly(m, 16000, sr).astype(np.float32)
            it, _ = model.transcribe(clip, language=a.lang, word_timestamps=True, beam_size=5, vad_filter=False)
            words = [(lo + w.start, lo + w.end, w.word, w.probability) for sg in it for w in sg.words]
            words = [w for w in words if (w[1] - w[0]) > 0.02 or w[3] > 0.5]
            inside = [w for w in words if s - a.tol <= (w[0] + w[1]) / 2 <= e + a.tol]
            while inside and a.edge_conf > 0 and inside[0][3] < a.edge_conf: inside.pop(0)     # 頭尾低信心詞 = 重疊/他人殘句
            while inside and a.edge_conf > 0 and inside[-1][3] < a.edge_conf: inside.pop()
            if inside:
                ws, we = inside[0][0], inside[-1][1]; txt = "".join(w[2] for w in inside).strip()
        if ws is None: ws, we = s, e
        rs, re_, hs, he = refine(db, n, thr, ws - lo, min(we, hi) - lo)
        blocks = regions(db, n, thr, rs, re_, merge=a.merge)
        if not blocks:
            log(f"[skip] {s:.2f}-{e:.2f} 無語音"); continue
        rs, re_ = max(rs, blocks[0][0]), min(re_, blocks[-1][1])
        segs.append(dict(src_start=round(lo + rs, 3), src_end=round(lo + re_, 3), hard=[bool(hs), bool(he)], blocks=[[round(lo + b0, 3), round(lo + b1, 3)] for b0, b1 in blocks], text=txt))
        clips.append((m, lo, blocks))
        log(f"  {lo + rs:9.3f} -> {lo + re_:9.3f} ({re_ - rs:5.2f}s) {'H' if hs else '.'}{'H' if he else '.'}  {txt[:40]}")
    if not segs: sys.exit("沒有任何可用片段")
    S.clips = clips
    S.model = model
    S.segs = segs


def _stage_cut(a, S):
    clips, segs, sf, sr, work = S.clips, S.segs, S.sf, S.sr, S.work
    # 6. Cut + concat
    PAD, FADE = 0.06, 0.03; gap = np.zeros(int(a.gap * sr), np.float32); parts = []; t = 0.0
    for sg, (m, lo, blocks) in zip(segs, clips):
        hs, he = sg["hard"]; sg["out_start"] = round(t, 3); dur = 0.0
        for bi, (b0, b1) in enumerate(blocks):
            first, last = bi == 0, bi == len(blocks) - 1
            rs = max(0, b0 - (0 if (hs and first) else PAD)); re_ = min(len(m) / sr, b1 + (0 if (he and last) else PAD))
            x = m[int(rs * sr):int(re_ * sr)].copy()
            fi = int((0.05 if (hs and first) else FADE) * sr); fo = int((0.05 if (he and last) else FADE) * sr)
            x[:fi] *= np.linspace(0, 1, fi); x[-fo:] *= np.linspace(1, 0, fo)
            x *= 10 ** (-20 / 20) / max(np.sqrt(np.mean(x ** 2)), 1e-6)
            parts += [x, gap]; dur += (re_ - rs) + a.gap; t += (re_ - rs) + a.gap
        sg["dur"] = round(dur - a.gap, 3)
    y = np.concatenate(parts); y = y / max(1e-6, np.abs(y).max()) * 0.9
    concat = work / "concat.wav"; sf.write(concat, y, sr, subtype="PCM_16")
    S.concat = concat
    S.t = t


def _stage_denoise(a, S):
    concat, dfn, dfn_model, dfn_ok, ffmpeg, work = S.concat, S.dfn, S.dfn_model, S.dfn_ok, S.ffmpeg, S.work
    # 7. Denoise (DeepFilterNet3)
    stage = concat
    if dfn_ok:
        up = work / "up48.wav"; od = work / "dfn"; od.mkdir(exist_ok=True)
        run([ffmpeg, "-y", "-loglevel", "error", "-i", str(concat), "-ac", "1", "-ar", "48000", "-sample_fmt", "s16", str(up)])
        r = subprocess.run([str(dfn / "bin" / "deep-filter"), "-m", str(dfn_model), "-D", "-a", "30", "-o", str(od), str(up)], capture_output=True, text=True)
        if r.returncode == 0 and (od / up.name).exists(): stage = od / up.name; log("[denoise] DeepFilterNet3 applied")
        else: log("[denoise] deep-filter 失敗，略過：", r.stderr[-200:])
    elif a.denoise == "on": log("[denoise] 未設 VOICE_EXTRACT_DFN_DIR 或找不到 deep-filter，略過")
    S.stage = stage


def _stage_loudnorm(a, S):
    ffmpeg, out, segs, src, stage, use_sep = S.ffmpeg, S.out, S.segs, S.src, S.stage, S.use_sep
    # 8. Loudnorm two-pass + mp3
    ln = f"loudnorm=I={a.lufs}:TP=-1.5:LRA=9"
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", str(stage), "-af", f"highpass=f=70,{ln}:print_format=json", "-f", "null", "-"], capture_output=True, text=True)
    j = json.loads(r.stderr[r.stderr.rfind("{"):r.stderr.rfind("}") + 1])
    meas = f":measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true"
    run([ffmpeg, "-y", "-loglevel", "error", "-i", str(stage), "-af", f"highpass=f=70,{ln}{meas},aresample=44100", "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "320k", str(out)])
    cp = out.with_name(out.stem + "_切點.json")
    json.dump(dict(source=str(src), separated=bool(use_sep), gap=a.gap, segments=segs), open(cp, "w"), ensure_ascii=False, indent=1)
    S.cp = cp


def _stage_verify(a, S):
    cp, ffmpeg, model, out, segs, t, use_sep = S.cp, S.ffmpeg, S.model, S.out, S.segs, S.t, S.use_sep
    # 9. Verify
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", str(out), "-af", "loudnorm=print_format=summary", "-f", "null", "-"], capture_output=True, text=True)
    lufs = re.search(r"Input Integrated:\s+(\S+)", r.stderr); tp = re.search(r"Input True Peak:\s+(\S+)", r.stderr)
    verify = []
    if not a.no_verify and not a.strict:
        it, _ = model.transcribe(str(out), language=a.lang, beam_size=5)
        verify = [f"{sg.start:7.2f}-{sg.end:7.2f} {sg.text}" for sg in it]
    print(json.dumps(dict(out=str(out), cutpoints=str(cp), segments=len(segs), duration=round(t, 2), lufs=lufs and lufs.group(1), true_peak=tp and tp.group(1), separated=bool(use_sep), verify=verify), ensure_ascii=False, indent=1))


def main():
    ap = _build_parser()
    a = ap.parse_args()
    S = types.SimpleNamespace()
    _stage_input(a, S)
    _stage_audio(a, S)
    _stage_ranges(a, S)
    _stage_separation(a, S)
    _stage_window_loader(a, S)
    _stage_align(a, S)
    _stage_cut(a, S)
    _stage_denoise(a, S)
    _stage_loudnorm(a, S)
    _stage_verify(a, S)


def _resgate_main(fn, *a):
    """ResourceAdmissionLaw：重運算入口取全機資源租約（紅燈排隊、黃燈降併發；已在租約內則直通）。"""
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from resgate_client import lease
    with lease("audio", mem="4G", cpu=2):
        return fn(*a)


if __name__ == "__main__":
    _resgate_main(main)