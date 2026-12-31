#!/usr/bin/env python3
"""pace_fit.py — PaceFitLaw（261119 i100）：量語速（講稿音節數 ÷ 扣長停頓後的有聲秒數，單位音節／秒）→ 超出範圍就後製調速（保音高）。

只用 stdlib＋ffmpeg。兩種輸入：
  python3 pace_fit.py --dir audio/voice [--apply] [--method atempo|rubberband] [--range host=3.7-4.2,ai=3.4-4.2]
      讀 tts_segments 的 segments-timeline.json，逐角色量語速；--apply 時把超出範圍角色的 seg 檔原地調速
      （原檔備份到 pace-raw/，重跑一律從原檔算，不會疊加）→ 再跑一次同參數 tts_segments.py --resume 重建時間軸與合併檔。
  python3 pace_fit.py --audio x.wav --text "講稿…"|--text-file s.txt [--lang zh|en] [--role host|ai] [--out y.wav]
      單檔量測；給 --out 且超出範圍就輸出調速後音檔。
量法：有聲秒數＝檔長 − 所有 ≥0.25 s 的靜音（silencedetect −40 dB，含頭尾）；音節數＝video-audit syllable_pace（與閘同一份：
中文一字一音節、英文逐詞計音節、數字／縮寫／單位先展開）。--range 單位＝音節／秒（舊 WPM／字／分的值會直接報錯）。
短句救不回（因子被 1.35 截住，如 chatterbox 的 5 字疑問句 84–107 WPM（詞數口徑舊紀錄））：--short-atempo 1.6 → 短句個別判、上限放寬（原檔仍備份 pace-raw/、manifest 留痕）；
仍截住者印 WARN PACE_CLAMPED 並提示加字；C4 有聲下限與含停頓上限互牽時加長【靜】。
輸出 pace-report.json（--dir）或 stdout JSON；超出範圍且未 --apply → exit 3（PACE_OUT_OF_RANGE）。

PerSegPaceLaw：--dir 預設 --mode seg——
  每段（≥ SEG_MIN_UNITS）各自量、各自判、各自調速；範圍＝角色範圍 ± SEG_TOL；短段（一兩個詞的反應句）不單獨判，跟角色總量走（但不越過目標中心：念得夠快的短句不因角色偏慢再被拉快）。
  任何段調完都不得超過閘的逐句上限（syllable_pace.LIMITS）。
  故意慢句（SlowIntent）：段落 slow 欄（講稿行首【慢】）或【重】【落】【情 哽咽|堅定】→ 下限放寬到 lo×SLOW_FLOOR、不往上拉；
  故意慢句有聲時間 > SLOW_MAX_SHARE（角色）→ WARN SLOW_OVERUSE（標太多＝整片又變慢）。--mode role＝舊行為（整角色一個倍率）。
"""
import argparse, hashlib, json, re, shutil, subprocess, sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2] / "video-audit" / "scripts"))
import syllable_pace as SP  # noqa: E402  音節計數唯一實作（同包 tool-media）

# 有聲語速（音節／秒，扣 ≥0.25 s 停頓）範圍與目標中心。PaceSingleSourceLaw（261125）：預設範圍＝video-audit complete_gate.PACE
#   （pace_gate 同一把尺）× CALIBER（本檔量法扣 ≥0.25 s 靜音，比 speech-stats 段長合計高）；下表只在找不到 complete_gate 時退回。
CALIBER = {"zh": 1.14, "en": 1.0}   # zh：261125 實測 19 筆（pace_fit after ÷ speech-stats）1.04–1.22，中位 1.14；en 兩量法同表
_RANGES_FALLBACK = {
    ("zh", "host"): (5.0, 5.5, 5.25),
    ("zh", "ai"):   (4.83, 5.67, 5.2),
    ("en", "host"): (3.66, 4.21, 3.93),
    ("en", "ai"):   (3.33, 4.21, 3.66),
}
OLD_UNIT_MIN = 12    # --range 任一值超過它＝舊「詞／分｜字／分」寫法


def _gate_pace():
    """complete_gate.PACE（找不到 video-audit → None）。"""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "video-audit" / "scripts"))
    try:
        import complete_gate as CG
        return CG.PACE
    except Exception:  # noqa: BLE001 — 別包未安裝／匯入失敗 → 退回舊表
        return None


def gate_ranges(pace=None):
    """gate 有聲範圍（speech-stats 口徑）→ pace_fit 口徑 {(lang, host|ai): (lo, hi, mid)}；無 → 舊表。"""
    pace = pace if pace is not None else _gate_pace()
    if not pace:
        return dict(_RANGES_FALLBACK)
    out = {}
    for lang, rr in pace.items():
        k = CALIBER.get(lang, 1.0)
        for cls in ("host", "ai"):
            if cls in rr:
                lo, hi = rr[cls]
                out[(lang, cls)] = (round(lo * k, 2), round(hi * k, 2), round((lo + hi) / 2 * k, 2))
    return {**_RANGES_FALLBACK, **out}


RANGES = gate_ranges()
FACTOR_LIM = (0.80, 1.35)
SEG_MIN_UNITS = {"zh": 10, "en": 8}     # 音節數；短於此不單獨判（量測雜訊大；交 ASR／情緒檢查）
SHORT_MIN_UNITS = {"zh": 2, "en": 3}    # --short-atempo 個別判的音節下限
SEG_TOL = 0.06                          # 逐句判定容差（逐句天然起伏＋量測誤差）
SLOW_FLOOR = 0.85                       # 故意慢句下限＝lo × 0.85（≈ MarkRateFloor −8 再留量測餘裕）
SLOW_MAX_SHARE = 0.15                   # 故意慢句占角色有聲時間上限
SLOW_EMOTIONS = {"哽咽", "堅定"}
SIL_DB, SIL_MIN = -40, 0.25
SQUEEZE = None                          # --squeeze-pauses KEEP：句內停頓（≥ SQ_MIN）壓成 KEEP 秒，量速改用壓後段長（＝speech-stats 口徑）
SQ_MIN = 0.12
_CJK = re.compile(r"[㐀-鿿豈-﫿]")
_WORD = re.compile(r"[A-Za-z0-9]+(?:[.'\-][A-Za-z0-9]+)*")


def count_units(text, lang=None):
    """音節數（syllable_pace 唯一實作）。"""
    return SP.syllables(text, lang or lang_of(text))


def lang_of(text):
    return "en" if len(_WORD.findall(text)) > len(_CJK.findall(text)) else "zh"


def role_class(role):
    return "host" if role in ("host", "narrator", "main") else "ai"


def probe_dur(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def voiced_sec(f):
    dur = probe_dur(f)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-af",
                        f"silencedetect=n={SIL_DB}dB:d={SIL_MIN}", "-f", "null", "-"], capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    pairs = list(zip(starts, ends + [dur] * (len(starts) - len(ends))))
    if SQUEEZE is not None:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-af",
                            f"silencedetect=n={SIL_DB}dB:d={SQ_MIN}", "-f", "null", "-"], capture_output=True, text=True)
        st = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]
        en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
        tot, keep = 0.0, 0.0
        for s_, e_ in zip(st, en + [dur] * (len(st) - len(en))):
            s_, e_ = max(s_, 0), min(e_, dur)
            tot += e_ - s_
            if s_ > 0.01 and e_ < dur - 0.01:       # 句內停頓留 SQUEEZE 秒；頭尾靜音 tts_segments 本來就修掉
                keep += min(SQUEEZE, e_ - s_)
        return max(dur - tot + keep, 0.01), dur
    sil = sum(min(e, dur) - max(s, 0) for s, e in pairs)
    return max(dur - sil, 0.01), dur


def parse_range(spec):
    out = {}
    for part in (spec or "").split(","):
        if "=" in part:
            k, v = part.split("="); lo, hi = (float(x) for x in v.split("-"))
            if max(lo, hi) > OLD_UNIT_MIN:
                raise ValueError(f"--range {part} 是舊單位（詞／分、字／分）；現在單位＝音節／秒："
                                 f"英文舊值 × {SP.SYL_PER_WORD} ÷ 60、中文舊值 ÷ 60")
            out[k.strip()] = (lo, hi, (lo + hi) / 2)
    return out


def slow_intent(seg):
    """SlowIntent：講稿明示要慢（【慢】→slow）或表演標記本來就減速（【重】【落】【情 哽咽|堅定】）。"""
    m = seg.get("marks") or {}
    return bool(seg.get("slow") or m.get("slow") or seg.get("emph") or m.get("emph")
                or (seg.get("tone") or m.get("tone")) == "fall" or (seg.get("emotion") or m.get("emotion")) in SLOW_EMOTIONS)


def seg_factor(rate, rng, slow, hi_lim=None):
    """逐句：帶容差的範圍內＝1；過慢（非故意）或過快 → 調到中心；故意慢句只擋太慢（lo×SLOW_FLOOR）、不往上拉。"""
    lo, hi, mid = rng
    lo_ok = lo * (SLOW_FLOOR if slow else 1 - SEG_TOL)
    if lo_ok <= rate <= hi * (1 + SEG_TOL):
        return 1.0
    tgt = lo_ok if (slow and rate < lo_ok) else mid
    return round(min(max(tgt / rate, FACTOR_LIM[0]), hi_lim or FACTOR_LIM[1]), 4)


def is_clamped(rate, rng, slow, factor):
    """因子被 FACTOR_LIM 上限截住、調完仍低於範圍下限（需 --short-atempo／加字，C4 會 FAIL）。"""
    lo = rng[0] * (SLOW_FLOOR if slow else 1 - SEG_TOL)
    return rate * factor < lo - 0.01


def factor_for(rate, rng):
    lo, hi, mid = rng
    if lo <= rate <= hi:
        return 1.0
    return round(min(max(mid / rate, FACTOR_LIM[0]), FACTOR_LIM[1]), 4)


def stretch(src, dst, f, method):
    if method == "rubberband":
        af = f"rubberband=tempo={f}:pitchq=quality"
    else:
        af = f"atempo={f}"
    if SQUEEZE is not None:
        af = f"silenceremove=start_periods=1:start_threshold={SIL_DB}dB:start_silence=0.05:stop_periods=-1:stop_duration={SQ_MIN}:stop_threshold={SIL_DB}dB:stop_silence={SQUEEZE},areverse,silenceremove=start_periods=1:start_threshold={SIL_DB}dB:start_silence=0.05,areverse," + af
    codec = ["-c:a", "libmp3lame", "-q:a", "2"] if dst.suffix == ".mp3" else []
    tmp = dst.with_name(dst.stem + ".pacefit" + dst.suffix)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-af", af, *codec, str(tmp)], check=True)
    tmp.replace(dst)


def scale_words(wf, f):
    if not wf.exists():
        return
    try:
        data = json.loads(wf.read_text(encoding="utf-8"))
    except Exception:
        return
    keys = {"start", "end", "offset", "duration", "t0", "t1", "offset_sec", "duration_sec", "start_abs_sec"}   # tts_segments words.json 欄名是 *_sec

    def walk(x):
        if isinstance(x, dict):
            return {k: (round(v / f, 4) if k in keys and isinstance(v, (int, float)) else walk(v)) for k, v in x.items()}
        if isinstance(x, list):
            return [walk(v) for v in x]
        return x
    wf.write_text(json.dumps(walk(data), ensure_ascii=False), encoding="utf-8")


MANIFEST = "pace-applied.json"   # {seg 檔名: {key, factor, method, text_sha, raw_sha, applied_sha}}；key＝apply 當下 seg_NNN.key（tts_segments 內容快取鍵）


def _key_of(d, fn):
    kf = (d / fn).with_suffix(".key")
    return kf.read_text(encoding="utf-8").strip() if kf.exists() else None


def _sha(p):
    return hashlib.sha1(Path(p).read_bytes()).hexdigest() if Path(p).exists() else None


def _text_sha(text):
    return hashlib.sha1((text or "").encode("utf-8")).hexdigest()


def load_manifest(d):
    try:
        return json.loads((d / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def resolve_files(d, sp):
    """SegMapLaw：timeline 的段號→檔名要與 .key（內容）一致。timeline 帶 key 時以 key 對；該段檔的 .key 不符 → 改找同 key 的其他 seg 檔；
    找不到（時間軸過期／段被重生）→ 回報 missing。回傳 (file_map {index: 檔名}, missing [說明])。"""
    by_key = {}
    for kf in sorted(d.glob("seg_*.key")):
        by_key.setdefault(kf.read_text(encoding="utf-8").strip(), []).append(kf.stem)
    fmap, missing = {}, []
    for s in sp:
        fn, want = s["file"], s.get("key")
        if want and (d / fn).exists() and _key_of(d, fn) not in (None, want):
            alt = [st for st in by_key.get(want, []) if any((d / (st + e)).exists() for e in (".wav", ".mp3"))]
            if alt:
                fn = next(st + e for st in alt for e in (Path(fn).suffix, ".wav", ".mp3") if (d / (st + e)).exists())
            else:
                missing.append(f"{fn}（時間軸過期：內容 key 不符）"); continue
        if not (d / fn).exists():
            missing.append(f"{fn}（缺檔）"); continue
        fmap[s.get("index")] = fn
    return fmap, missing


def _drop_raw(raw, fn, man):
    (raw / fn).unlink(missing_ok=True)
    (raw / Path(fn).with_suffix(".words.json").name).unlink(missing_ok=True)
    man.pop(fn, None)


def raw_source(d, raw, fn, man, text=None):
    """回傳「該段原始（未調速）檔」路徑。pace-raw 備份必須同時通過：段文字 hash、.key、備份 wav 內容 hash、現檔 wav 內容 hash
    （現檔須＝備份〔已還原〕或＝apply 當時產出的調速檔）；任一不符＝現檔是別版／重生／複製來的 → 備份作廢，現檔即新原始。
    根因（i153／261122 缺陷 3）：只比 .key 時，使用者刪 key／wav／words、或整包複製舊版 audio/voice 都會漏網，舊音被蓋回。
    舊版 manifest（無 sha 欄）：key 相符才就地補算 sha 沿用，否則作廢。"""
    rf, m = raw / fn, man.get(fn)
    if not rf.exists():
        if m and m.get("applied_sha") != _sha(d / fn):   # 備份不在、現檔又不是當時的調速檔（換過音檔）→ 紀錄作廢，否則同倍率會被當成已調過而略過
            man.pop(fn, None)
        return d / fn
    if not m or m.get("key") != _key_of(d, fn) or _key_of(d, fn) is None:
        _drop_raw(raw, fn, man); return d / fn
    if "raw_sha" not in m:
        m.update(raw_sha=_sha(rf), applied_sha=_sha(d / fn), text_sha=_text_sha(text) if text is not None else None)
        return rf
    ok = (text is None or m.get("text_sha") in (None, _text_sha(text))) and m["raw_sha"] == _sha(rf) \
        and _sha(d / fn) in (m.get("applied_sha"), m["raw_sha"])
    if not ok:
        _drop_raw(raw, fn, man); return d / fn
    return rf


def _backup_and_stretch(d, raw, fn, f, method, man, text=None):
    raw.mkdir(exist_ok=True)
    if not (raw / fn).exists():
        shutil.copy2(d / fn, raw / fn)
        wf = (d / fn).with_suffix(".words.json")
        if wf.exists():
            shutil.copy2(wf, raw / wf.name)
    dw, rw = (d / fn).with_suffix(".words.json"), raw / Path(fn).with_suffix(".words.json").name
    if f == 1.0:                                   # 本輪判定回範圍內：還原原始檔（之前調過速的段不能留著）
        shutil.copy2(raw / fn, d / fn)
        man.pop(fn, None)
    else:
        stretch(raw / fn, d / fn, f, method)
        man[fn] = {"key": _key_of(d, fn), "factor": f, "method": method, "text_sha": _text_sha(text),
                   "raw_sha": _sha(raw / fn), "applied_sha": _sha(d / fn)}
    if rw.exists():
        shutil.copy2(rw, dw)
        if f != 1.0:
            scale_words(dw, f)
        if f != 1.0 and not json.loads(rw.read_text(encoding="utf-8") or "[]"):
            dw.write_text("[]", encoding="utf-8")   # 原始無詞級時間（preset:）→ 清空，交 tts_segments 結尾的 align_en 對新音檔重對


def cap_factor(g, f, lang):
    """事後閘同一把尺：調完不得超過 syllable_pace 逐句上限（段長 ≥ 閘下限秒數才判；有聲秒 ≤ 段長故此處偏嚴）。"""
    lim = SP.LIMITS[lang]
    if g.get("dur", lim["min_sec"]) < lim["min_sec"] or g["rate"] * f <= lim["max"]:
        return f
    return round(max(lim["max"] / g["rate"], FACTOR_LIM[0]), 4)


def _judge_seg(g, rng, f_role, lang, short_max, role, clamped):
    """逐句定倍率；短句（<SEG_MIN）預設跟角色但不越過目標中心，--short-atempo 時個別判並放寬上限；被上限截住者記入 clamped。"""
    short = g["units"] < SEG_MIN_UNITS[lang]
    if short_max and g["units"] >= SHORT_MIN_UNITS[lang] and (
            short or is_clamped(g["rate"], rng, g["slow"], seg_factor(g["rate"], rng, g["slow"]))):
        g["factor"], g["judged"] = seg_factor(g["rate"], rng, g["slow"], short_max), "short"
    elif short:
        to_mid = rng[2] / g["rate"]
        f = max(1.0, min(f_role, to_mid)) if f_role > 1 else min(1.0, max(f_role, to_mid))
        g["factor"], g["judged"] = round(f, 4), "role"
    else:
        g["factor"], g["judged"] = seg_factor(g["rate"], rng, g["slow"]), "seg"
    g["factor"] = cap_factor(g, g["factor"], lang)
    if g["judged"] != "role" and is_clamped(g["rate"], rng, g["slow"], g["factor"]):
        g["clamped"] = True
        clamped.append((role, g["index"], g["rate"]))


def clamp_hint(short_atempo):
    """PACE_CLAMPED 修法提示：已帶 --short-atempo 仍截住 → 不可再叫人加同一旗標（261125 誤導警告）。"""
    if short_atempo:
        return (f"已帶 --short-atempo {short_atempo:g} 仍救不回 → 加字／改寫該句"
                + ("" if short_atempo >= 2.0 else "，或提高 --short-atempo（上限 2.0；中文 > 1.3 易被 ASR 誤聽）"))
    return f"因子上限 {FACTOR_LIM[1]} 救不回 → 加 --short-atempo 1.6（短句放寬上限）或加字／改寫"


def gate_recheck(d):
    """GateSameCaliber：用 video-audit pace_gate.run（complete_gate.pace，speech-stats 有聲＋字幕含停頓）複驗；找不到影片目錄回 None。"""
    d = Path(d).resolve()
    for vd in [d] + list(d.parents)[:3]:
        if (vd / "audio" / "voice" / "speech-stats.json").is_file():
            sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "video-audit" / "scripts"))
            import pace_gate
            try:
                return pace_gate.run(vd, voiced_only_if_stale=True)   # 調速在重建字幕之前跑，舊字幕不算錯
            except Exception as e:  # noqa: BLE001 — 複驗出錯＝不過
                return {"ok": False, "issues": ["複驗出錯 %s: %s" % (type(e).__name__, e)]}
    return None


GATE_TIGHTEN = 0.3   # 複驗不過自動收緊：往 gate 範圍內側推 30% 範圍寬（en ai 150–190 → 162–190，＝人工 --range ai=162-190）


def tighten_from_gate(gate, user_over):
    """AutoTighten：pace_gate 複驗某角色有聲語速超出 gate 範圍 → 回 {role: (lo, hi, mid)}，把 pace_fit 目標往內推。
    使用者以 --range 明指的角色不動；無可調（只剩含停頓問題等）→ {}。"""
    try:
        import complete_gate as CG
    except ImportError:
        return {}
    rng_all = CG.PACE.get(gate.get("lang"))
    if not rng_all:
        return {}
    out = {}
    for role, v in (gate.get("rates") or {}).items():
        if role == "overall" or v is None or role in user_over:
            continue
        k = CALIBER.get(gate.get("lang"), 1.0)   # gate 口徑 → pace_fit 口徑（rates 也換算再比）
        lo, hi = (round(x * k, 2) for x in rng_all["ai" if role in ("ai", "uu") else "host"])
        v = v * k
        w = round((hi - lo) * GATE_TIGHTEN, 2)
        if v < lo:
            out[role] = (round(lo + w, 2), hi, (lo + w + hi) / 2)
        elif v > hi:
            out[role] = (lo, round(hi - w, 2), (lo + hi - w) / 2)
    return out


def _auto_tighten(a, gate, over):
    """複驗不過且尚未自動收緊過 → 把收緊範圍併入 a.range，回 True（呼叫端重跑一次）。"""
    if gate is None or gate["ok"] or getattr(a, "_auto_tightened", False):
        return False
    auto = tighten_from_gate(gate, over)
    if not auto:
        return False
    a._auto_tightened = True
    spec = ",".join(f"{r}={lo:g}-{hi:g}" for r, (lo, hi, _m) in auto.items())
    a.range = ",".join(x for x in (a.range, spec) if x)
    print(f"PACE_AUTO_TIGHTEN pace_gate 複驗有聲語速超範圍 → 自動收緊 --range {spec} 重跑一次（明指 --range 的角色不動）")
    return True


def run_dir(a):
    d = Path(a.dir); tl = json.loads((d / "segments-timeline.json").read_text(encoding="utf-8"))
    sp = [s for s in tl if s.get("kind") == "speech"]
    lang = a.lang or lang_of(" ".join(s["text"] for s in sp))
    raw = d / "pace-raw"; over = parse_range(a.range); man = load_manifest(d)
    fmap, missing = resolve_files(d, sp)
    if missing:
        print("PACE_SEG_MISSING " + "；".join(missing) + " → 先跑 tts_segments.py --resume（同參數）補齊／重建時間軸再量速", file=sys.stderr)
        return 2
    for s in sp:
        s["file"] = fmap[s.get("index")]
    texts = {s["file"]: s["text"] for s in sp}
    roles = {}
    for s in sp:
        f = raw_source(d, raw, s["file"], man, s["text"])
        v, dur = voiced_sec(f)
        u = SP.seg_units(s, lang)
        b = roles.setdefault(s.get("role", "host"), {"units": 0, "voiced_sec": 0.0, "segs": []})
        b["units"] += u; b["voiced_sec"] += v
        b["segs"].append({"index": s.get("index"), "file": s["file"], "units": u, "voiced_sec": round(v, 3),
                          "dur": round(dur, 3), "rate": round(u / v, 2), "slow": slow_intent(s), "text": (s.get("spoken") or s["text"])[:40]})
        if s["file"] in man:                       # 已調速段：另量現檔語速（rate＝原始，供重跑不疊加；rate_now＝--resume 後實際）
            b["segs"][-1]["rate_now"] = round(u / voiced_sec(d / s["file"])[0], 2)
            b["segs"][-1]["applied_factor"] = man[s["file"]]["factor"]
    rep = {"lang": lang, "unit": "音節／秒", "mode": a.mode,
           "method": f"有聲＝檔長−≥{SIL_MIN}s 靜音（{SIL_DB} dB）", "roles": {}}
    out_of_range = 0
    clamped = []
    for role, b in roles.items():
        rate = round(b["units"] / b["voiced_sec"], 2)
        rng = over.get(role) or RANGES[(lang, role_class(role))]
        f_role = factor_for(rate, rng)
        rr = {"units": b["units"], "voiced_sec": round(b["voiced_sec"], 2), "rate": rate,
              "range": rng[:2], "target": rng[2], "factor": f_role, "after": round(rate * f_role, 2)}
        if a.mode == "seg":
            seg_out, slow_sec = [], 0.0
            for g in b["segs"]:
                if g["slow"]:
                    slow_sec += g["voiced_sec"]
                _judge_seg(g, rng, f_role, lang, a.short_atempo, role, clamped)
                if g["factor"] != 1.0:
                    seg_out.append(g["index"])
            rr["segs"] = b["segs"]; rr["seg_out"] = seg_out
            rr["slow_share"] = round(slow_sec / b["voiced_sec"], 3)
            if rr["slow_share"] > SLOW_MAX_SHARE:
                rr["slow_warn"] = f"故意慢句占 {rr['slow_share']:.0%} > {SLOW_MAX_SHARE:.0%}"
                print(f"WARN SLOW_OVERUSE {role}: {rr['slow_warn']}")
            rr["after"] = round(sum(g["units"] for g in b["segs"]) /
                                sum(g["voiced_sec"] / g["factor"] for g in b["segs"]), 2)
            todo = [(g["file"], g["factor"]) for g in b["segs"] if g["factor"] != 1.0 or g["file"] in man]
        else:
            todo = [(g["file"], cap_factor(g, f_role, lang)) for g in b["segs"]]
            todo = [(fn, f) for fn, f in todo if f != 1.0 or fn in man]
        rep["roles"][role] = rr
        todo = [(fn, f) for fn, f in todo if man.get(fn, {}).get("factor", 1.0) != f]   # 已調到同倍率者視為完成（重跑不重做、不再報超範圍）
        if todo:
            out_of_range += 1
        if a.apply and todo:
            for fn, f in todo:
                _backup_and_stretch(d, raw, fn, f, a.method, man, texts.get(fn))
            rr["applied"] = a.method
    if a.apply:
        (d / MANIFEST).write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / "pace-report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: ({r: {x: y for x, y in v.items() if x != "segs"} for r, v in rep["roles"].items()} if k == "roles" else v)
                      for k, v in rep.items()}, ensure_ascii=False))
    for role, idx, r in clamped:
        print(f"WARN PACE_CLAMPED {role} seg {idx}：原始 {r} {clamp_hint(a.short_atempo)}；"
              "調快後 C4 含停頓上限若超標 → 加長【靜】（見 video-audit C4 說明）", file=sys.stderr)
    if out_of_range and a.apply:
        print("PACE_APPLIED → 以同參數重跑 tts_segments.py --resume 重建 segments-timeline／combined")
        return 0
    if out_of_range:
        print(f"PACE_OUT_OF_RANGE {out_of_range} → 加 --apply 後製調速")
        return 3
    gate = gate_recheck(d)
    if _auto_tighten(a, gate, over):
        return run_dir(a)
    if gate is not None and not gate["ok"]:
        print("PACE_GATE_FAIL pace_gate 同口徑複驗不過（pace_fit 逐段量速過關≠有聲語速／含停頓達標）：" + "；".join(gate["issues"]) +
              " → 角色整體有聲偏慢/快時加 --mode role 或收緊 --range 再 --apply，並重跑 tts_segments.py --resume 重建 speech-stats；含停頓過快補【靜】", file=sys.stderr)
        print("PACE_NOT_OK")
        return 3
    print("PACE_OK" if gate is not None else "PACE_OK（未能以 pace_gate 複驗：輸出目錄不在影片 audio/voice 下）")
    return 0


def run_file(a):
    text = a.text if a.text is not None else Path(a.text_file).read_text(encoding="utf-8")
    lang = a.lang or lang_of(text)
    if not Path(a.audio).exists():
        print(f"PACE_SEG_MISSING {a.audio}（缺檔）→ 先跑 tts_segments.py --resume 產出音檔", file=sys.stderr)
        return 2
    v, dur = voiced_sec(a.audio)
    units = count_units(text, lang)
    rate = round(units / v, 2)
    rng = parse_range(a.range).get(a.role) or RANGES[(lang, role_class(a.role))]
    f = cap_factor({"rate": rate, "dur": dur}, factor_for(rate, rng), lang)
    rep = {"file": a.audio, "lang": lang, "unit": "音節／秒", "units": units, "voiced_sec": round(v, 2), "dur_sec": round(dur, 2),
           "rate": rate, "range": rng[:2], "factor": f}
    if a.out and f != 1.0:
        stretch(Path(a.audio), Path(a.out), f, a.method); rep["out"] = a.out
    print(json.dumps(rep, ensure_ascii=False))
    return 3 if (f != 1.0 and not a.out) else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir"); ap.add_argument("--audio"); ap.add_argument("--text"); ap.add_argument("--text-file")
    ap.add_argument("--lang", choices=["zh", "en"]); ap.add_argument("--role", default="host")
    ap.add_argument("--range", help="覆寫範圍（音節／秒）：host=3.7-4.2,ai=3.4-4.2")
    ap.add_argument("--apply", action="store_true"); ap.add_argument("--out")
    ap.add_argument("--mode", choices=["seg", "role"], default="seg",
                    help="seg＝逐句判定與調速（PerSegPaceLaw，預設）｜role＝整角色一個倍率（舊）")
    ap.add_argument("--method", choices=["atempo", "rubberband"], default="atempo",
                    help="atempo（WSOLA，主持人中文定案鏈用這個）｜rubberband（大幅調速時保字頭）")
    ap.add_argument("--squeeze-pauses", type=float, metavar="KEEP",
                    help="句內停頓（≥0.12 s）壓成 KEEP 秒（如 0.10）再調速；量速改用壓後段長（＝speech-stats／C4 口徑）。"
                         "AI 中文句內逗號停頓 0.2–0.3 s 是「有聲語速偏慢」主因，先壓停頓比硬拉 atempo 保真")
    ap.add_argument("--short-atempo", type=float, metavar="MAXF",
                    help="短句（音節數 < SEG_MIN）個別判定、因子上限改為 MAXF（1.0–2.0；中文建議 ≤ 1.3、英文可 1.6；chatterbox 忽略 preset rate 的正規後製路）")
    a = ap.parse_args()
    try:
        parse_range(a.range)
    except ValueError as e:
        ap.error(str(e))
    if a.squeeze_pauses is not None:
        global SQUEEZE
        SQUEEZE = a.squeeze_pauses
    if a.short_atempo is not None and not (1.0 <= a.short_atempo <= 2.0):
        ap.error("--short-atempo 須在 [1.0, 2.0]（ffmpeg atempo 單段上限 2.0；中文短句建議 ≤ 1.3 以免壓壞 ASR）")
    if a.apply and (a.dir or a.audio):   # PublishedFreezeLaw：已公開片的配音不原地調速（exit 78）
        tgt = Path(a.dir or a.audio).resolve()
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from resgate_client import _xpkg_dirs   # XpkgLocateLaw：videos-contract 屬別包（core-video）
        pfd = next((d / "scripts" for d in _xpkg_dirs("videos-contract", Path(__file__).resolve().parents[3])
                    if (d / "scripts" / "publish_freeze.py").is_file()), None)
        if "resources" in tgt.parts and pfd is not None:
            sys.path.insert(0, str(pfd))
            import publish_freeze
            if publish_freeze.guard(str(tgt), "重配音（pace_fit --apply）"):
                return publish_freeze.FROZEN_EXIT
    if a.dir:
        return run_dir(a)
    if a.audio and (a.text is not None or a.text_file):
        return run_file(a)
    ap.error("需 --dir，或 --audio＋--text／--text-file")


if __name__ == "__main__":
    sys.exit(main())
