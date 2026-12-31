"""tts_marks.py — 講稿行首標記解析與表演近似（ScriptMarkupLaw＋PerformanceMarkLaw；製作聖經 v5 §6.1、v6 §6）。

v7（261114 i33，取代 v6 WhisperLaw）：
  - 氣音全面拿掉；whisperize 保留函式但預設不用（WHISPER_MIX＝0）。
  - VoiceSteadyLaw：合併前每一句（段）有聲響度對齊同一基準（host 中位數），句間差 ≤ ±1 dB；表演只准小幅偏移
    LEVEL_DB：【輕】−5 dB（i28 示範第一組正常與第二組 −10 dB 的中間，「稍微小聲、不是變小聲」）、【重】+1、情緒 ±1.5 封頂。
    情緒的大起伏交給配樂／音效（video-soundtrack 把配樂消音或轉小），人聲不跟著大起大落。
  - MarkRateFloor：標記造成的減速合計不超過相對 −8 個百分點（【重】【落】疊用曾到 −26%，整片變慢；1107 批只有 −8）。

行首標記可疊用：【AI】role ai｜【重】emph｜【升】【落】tone｜【輕】soft｜【情 X】emotion｜【慢】slow（故意講慢，pace_fit 放寬）。
edge／kokoro 以 rate、volume（edge 另含 pitch）近似；`emotion` 原值保留給情緒引擎（Chatterbox exaggeration）。
"""
import re

TONE = {"rise": (3, 8), "fall": (-6, -6)}   # 【升】【落】：(rate 百分點, edge pitch Hz)；kokoro 不支援 pitch，只套 rate
SOFT_VOLUME_DELTA = 0                       # v7：音量改由 VoiceSteadyLaw 的 level_db 決定（引擎 volume 不再動）
WHISPER_MIX = 0.0                           # v7：氣音停用（使用者嫌恐怖）；>0 才會氣音化
LEVEL_DB = {"soft": -5.0, "emph": 1.0}      # VoiceSteadyLaw：逐句響度對齊後的表演偏移（dB）
EMOTION_LEVEL_DB = {"興奮": 1.0, "哽咽": -1.5, "堅定": 0.5, "玩笑": 0.0}
LEVEL_RANGE_DB = (-5.0, 1.5)                # 偏移合計上下限（人聲起伏小、配樂起伏大）
MARK_RATE_FLOOR = -8                        # 標記減速合計下限（相對角色 rate，百分點；含【重】的 −8）
EMOTION = {"興奮": (6, 8), "哽咽": (-10, -15), "堅定": (-4, 6), "玩笑": (4, 0)}   # 【情 X】：(rate, volume) 百分點近似
_FLAGS = {"【AI】": ("role", "ai"), "【重】": ("emph", True), "【升】": ("tone", "rise"),
          "【落】": ("tone", "fall"), "【輕】": ("soft", True),
          "【慢】": ("slow", True)}   # 261122 i152 R3 SlowIntent：故意講慢的句子（不改合成，只放寬 pace_fit 逐句下限）
_EMO_HEAD = re.compile(r"^【情\s*([^】]+)】")


def parse_heads(line: str) -> tuple[dict, str]:
    """剝行首標記 → (段落欄位, 剩餘文字)。"""
    base: dict = {}
    while True:
        hit = next((k for k in _FLAGS if line.startswith(k)), None)
        if hit:
            key, val = _FLAGS[hit]
            base[key] = val
            line = line[len(hit):].strip()
            continue
        m = _EMO_HEAD.match(line)
        if not m:
            return base, line
        base["emotion"] = m.group(1).strip()
        line = line[m.end():].strip()


def shift(spec: str, delta: int, unit: str) -> str:
    """'+18%' 加 delta → '+10%'（unit='%'）；'+3Hz'（unit='Hz'）同理；無法解析原樣回傳。"""
    m = re.match(r"^([+-]?\d+)%s$" % re.escape(unit), str(spec).strip())
    return f"{int(m.group(1)) + delta:+d}{unit}" if m else spec


def apply_marks(r: dict, seg: dict, engine: str) -> dict:
    """tone／emotion／soft 疊加到已解析的 r（段落欄位覆寫 ≻ 標記近似）；engine≠edge 不動 pitch。"""
    dr = TONE.get(seg.get("tone"), (0, 0))[0] + EMOTION.get(seg.get("emotion"), (0, 0))[0]
    used = -8 if seg.get("emph") and not seg.get("rate") else 0          # 【重】已減的量
    dr = max(dr, MARK_RATE_FLOOR - used) if dr < 0 else dr
    dv = EMOTION.get(seg.get("emotion"), (0, 0))[1] + (SOFT_VOLUME_DELTA if seg.get("soft") else 0)
    dp = TONE.get(seg.get("tone"), (0, 0))[1]
    if dr and not seg.get("rate"):
        r["rate"] = shift(r["rate"], dr, "%")
    if dv and not seg.get("volume"):
        r["volume"] = shift(r["volume"], dv, "%")
    if dp and not seg.get("pitch") and engine == "edge":
        r["pitch"] = shift(r["pitch"], dp, "Hz")
    if seg.get("emotion"):
        r["emotion"] = seg["emotion"]
    if seg.get("soft") and WHISPER_MIX > 0:
        r["whisper"] = WHISPER_MIX
    lv = level_offset(seg)
    if lv:
        r["level_db"] = lv
    return r


def level_offset(seg: dict) -> float:
    """VoiceSteadyLaw：段落 level_db 欄 ≻ 標記近似；合計夾在 LEVEL_RANGE_DB。"""
    if seg.get("level_db") not in (None, ""):
        v = float(seg["level_db"])
    else:
        v = (LEVEL_DB["soft"] if seg.get("soft") else 0.0) + (LEVEL_DB["emph"] if seg.get("emph") else 0.0) \
            + EMOTION_LEVEL_DB.get(seg.get("emotion"), 0.0)
    return float(max(LEVEL_RANGE_DB[0], min(LEVEL_RANGE_DB[1], v)))


def whisperize(pcm, mix: float = WHISPER_MIX, seed: int = 7, n_fft: int = 512, hop: int = 128):
    """氣音化（WhisperLaw）：STFT 保留幅度、相位隨機 → 去掉聲帶週期感（噓聲），再與原聲按 mix 混合並對齊原 RMS。
    pcm：int16 序列（array('h') 或 list）；回同型 array('h')。純 numpy，無外部工具。"""
    import numpy as np
    from array import array
    x = np.asarray(pcm, dtype=np.float64)
    n = len(x)
    if n < n_fft or mix <= 0:
        return array("h", (int(v) for v in x))
    rng = np.random.default_rng(seed)
    win = np.hanning(n_fft)
    pad = np.concatenate([np.zeros(n_fft), x, np.zeros(n_fft)])
    out = np.zeros_like(pad); norm = np.zeros_like(pad)
    for i in range(0, len(pad) - n_fft, hop):
        fr = pad[i:i + n_fft] * win
        mag = np.abs(np.fft.rfft(fr))
        ph = rng.uniform(-np.pi, np.pi, mag.shape)
        out[i:i + n_fft] += np.fft.irfft(mag * np.exp(1j * ph), n_fft) * win
        norm[i:i + n_fft] += win ** 2
    w = out / np.maximum(norm, 1e-8)
    w = w[n_fft:n_fft + n]
    rms = lambda v: float(np.sqrt(np.mean(v ** 2))) or 1.0
    w *= rms(x) / rms(w)
    y = (1 - mix) * x + mix * w
    y *= rms(x) / rms(y)
    return array("h", np.clip(np.round(y), -32768, 32767).astype(np.int16).tolist())


def active_db(pcm, frame: int = 480, gate_db: float = -40.0) -> float | None:
    """有聲框（> gate_db dBFS）的 RMS dBFS；全靜音回 None。"""
    import numpy as np
    x = np.asarray(pcm, dtype=np.float64) / 32768.0
    if len(x) < frame:
        return None
    k = len(x) // frame
    fr = x[:k * frame].reshape(k, frame)
    e = np.sqrt(np.mean(fr ** 2, axis=1))
    on = e[e > 10 ** (gate_db / 20)]
    return float(20 * np.log10(np.sqrt(np.mean(on ** 2)))) if len(on) else None


def level_match(pieces: list, max_gain_db: float = 9.0) -> dict:
    """VoiceLevelLaw（v6）：各角色有聲段平均響度對齊 host（無 host 取最大聲的角色），只動角色整體增益、保留段內起伏。
    pieces＝[(start, array('h'), role)]，就地改寫；回 {role: gain_db}。"""
    import numpy as np
    from array import array
    lv: dict = {}
    for _, pcm, role in pieces:
        d = active_db(pcm)
        if d is not None:
            lv.setdefault(role, []).append((d, len(pcm)))
    if len(lv) < 2:
        return {}
    mean = {r: 10 * np.log10(sum(10 ** (d / 10) * n for d, n in v) / sum(n for _, n in v)) for r, v in lv.items()}
    ref = mean.get("host", max(mean.values()))
    gains = {r: float(round(max(-max_gain_db, min(max_gain_db, ref - m)), 2)) for r, m in mean.items()}
    for i, (st, pcm, role) in enumerate(pieces):
        g = gains.get(role, 0.0)
        if abs(g) < 0.05:
            continue
        y = np.asarray(pcm, dtype=np.float64) * 10 ** (g / 20)
        pieces[i] = (st, array("h", np.clip(np.round(y), -32768, 32767).astype(np.int16).tolist()), role)
    return gains


def steady_levels(pieces: list, offsets: list, max_gain_db: float = 12.0) -> dict:
    """VoiceSteadyLaw（v7）：每段有聲響度 → 基準（host 段中位數；無 host 取全部中位數）＋該段表演偏移。
    消除引擎逐句忽大忽小（GPT-SoVITS 每句響度可差 3–6 dB）；角色間差一併歸零。就地改寫 pieces，回統計。"""
    import numpy as np
    from array import array
    lv = [active_db(p[1]) for p in pieces]
    host = [d for d, p in zip(lv, pieces) if d is not None and p[2] == "host"]
    alld = [d for d in lv if d is not None]
    if not alld:
        return {}
    ref = float(np.median(host or alld))
    gains = []
    for i, (st, pcm, role) in enumerate(pieces):
        if lv[i] is None:
            gains.append(0.0); continue
        g = float(max(-max_gain_db, min(max_gain_db, ref + offsets[i] - lv[i])))
        gains.append(round(g, 2))
        if abs(g) >= 0.05:
            y = np.asarray(pcm, dtype=np.float64) * 10 ** (g / 20)
            pieces[i] = (st, array("h", np.clip(np.round(y), -32768, 32767).astype(np.int16).tolist()), role)
    after = [active_db(p[1]) for p in pieces]
    plain = [a - ref for a, o in zip(after, offsets) if a is not None and abs(o) < 0.01]
    return {"ref_db": round(ref, 2), "seg_gain_db": gains,
            "spread_db": round(float(max(plain) - min(plain)), 2) if plain else 0.0,
            "raw_spread_db": round(float(max(alld) - min(alld)), 2)}


def finish_pieces(pieces: list, speech_tl: list, args) -> dict:
    """合併前收尾（v6）：timeline 標 whisper 的段做氣音化；未 --no-level-match／--no-merge 時角色響度對齊。
    pieces 與 speech_tl 依序一一對應（皆只含說話段）；回要併進 speech-stats 的欄位。"""
    for i, t in enumerate(speech_tl[:len(pieces)]):
        if t.get("whisper"):
            st, pcm, role = pieces[i]
            pieces[i] = (st, whisperize(pcm, t["whisper"]), role)
    if getattr(args, "no_level_match", False) or getattr(args, "no_merge", False):
        return {}
    offs = [float(t.get("level_db") or 0.0) for t in speech_tl[:len(pieces)]]
    st = steady_levels(pieces, offs)
    if st:
        print(f"逐句響度對齊（VoiceSteadyLaw）：基準 {st['ref_db']} dBFS，原始句間差 {st['raw_spread_db']} dB → {st['spread_db']} dB")
    return {"voice_steady": st} if st else {}
