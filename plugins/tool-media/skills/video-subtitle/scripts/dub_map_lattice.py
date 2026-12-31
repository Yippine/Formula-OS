#!/usr/bin/env python3
"""dub_map SilenceLattice／詞對齊／chunk 細分／轉錄（SizeLaw 拆檔 I45，自 dub_map.py 逐字搬出）。"""
import re
import subprocess
import sys

from rapidfuzz import fuzz

from dub_map_consts import (
    CLUSTER_TH,
    DISTILL_VAD_MS,
    DRIFT_WIN,
    DUR_EXCESS,
    GAP_SPLIT,
    MARGIN_CAP,
    MIN_CLIP_S,
    SIL_MIN_D,
    SIL_NOISE_DB,
)
from dub_map_cluster import expected_dur, num_norm


def ffprobe_duration(path):
    """音檔總長（秒），供 distill 拼接邊界計算。"""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                         "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def resplit_by_word_gaps(segments, gap=GAP_SPLIT):
    """#1b：distill 段落單元=詞級重切，不信解碼器段界（min_silence_duration_ms 只控 VAD 切塊，
    輸出段界來自解碼器 timestamp token，還原時間軸後可跨 VAD 塊 -> 巨段照舊）。

    吃 faster_whisper 原生 segment 物件清單：攤平所有 segment 的 .words（跨 segment 連續），
    按「下一詞 start - 前一詞 end >= gap」切成短語單元（start=首詞 start、end=末詞 end、
    text=詞串接 strip）。某 segment 無 words 屬性或為 None -> 整段當單一單元退化處理不 crash。
    回傳 [(a, b, text)]。distill 專用，不進 load_asr（其回傳格式已丟失 words，且 build/pickup 禁變）。
    """
    units, cur = [], []

    def flush():
        if cur:
            units.append((cur[0].start, cur[-1].end, "".join(w.word for w in cur).strip()))
            cur.clear()

    for seg in segments:
        words = getattr(seg, "words", None)
        if not words:
            flush()
            units.append((seg.start, seg.end, seg.text.strip()))
            continue
        for w in words:
            if cur and w.start - cur[-1].end >= gap:
                flush()
            cur.append(w)
    flush()
    return units


def distill_transcribe(argv):
    """distill 專用現場轉錄（v4 文字權威）：全檔單次 VAD 轉錄，有上下文=品質實證 0.75-1.0。

    vad_filter=True + --vad-silence 覆寫（預設 DISTILL_VAD_MS）+ word_timestamps=True + beam 5。
    v3.1 clip_timestamps 限域路徑已廢：372 個 1-3s 無上下文 clip 令 whisper 大面積幻覺
    "Thank you."（junk=389/uncovered=43 實證）——文字權威回歸全檔，時間權威交給 SilenceLattice，
    兩者由 align_tokens_mono 順序單調對齊結婚。

    防禦保險（v3.1 補丁 #2 保留）：word-ts 失敗（find_alignment IndexError 型緣案）->
    stderr warn 後 word_timestamps=False 降級重跑一次。
    回傳 (segments, label)；label="word"|"segment"（降級時）。
    lazy import faster_whisper，--from-segs 測試路徑不經此函式。
    """
    audio = argv[0]
    model_name = argv[argv.index("--model") + 1] if "--model" in argv else "large-v3-turbo"
    vad_ms = int(argv[argv.index("--vad-silence") + 1]) if "--vad-silence" in argv else DISTILL_VAD_MS
    from faster_whisper import WhisperModel
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    try:
        segments, _ = model.transcribe(audio, language="en", vad_filter=True, beam_size=5,
                                        word_timestamps=True,
                                        vad_parameters=dict(min_silence_duration_ms=vad_ms))
        return list(segments), "word"
    except Exception as e:
        print(f"[warn] 詞對齊失敗（{e}），降級 segment 級標註", file=sys.stderr)
        segments, _ = model.transcribe(audio, language="en", vad_filter=True, beam_size=5,
                                        word_timestamps=False,
                                        vad_parameters=dict(min_silence_duration_ms=vad_ms))
        return list(segments), "segment"


def flatten_words(segments):
    """攤平 faster_whisper segments 的 .words -> [(a, b, text)] token 清單（v3 裁決 #2 前置）。
    某 segment 無 words 屬性或為 None -> 整段作為單一 token 退化處理不 crash。"""
    toks = []
    for seg in segments:
        words = getattr(seg, "words", None)
        if not words:
            toks.append((seg.start, seg.end, seg.text.strip()))
            continue
        for w in words:
            toks.append((w.start, w.end, w.word.strip()))
    return toks


def detect_silences(audio, noise_db=None, min_d=None, total_dur=None):
    """v3 裁決 #1：全檔跑一次 ffmpeg silencedetect，parse stderr -> [(start, end)] 靜音區間。
    檔尾停在靜音中（有 start 無 end）時以 total_dur 補尾；失敗拋例外由呼叫端 fallback。"""
    nd = SIL_NOISE_DB if noise_db is None else noise_db
    md = SIL_MIN_D if min_d is None else min_d
    r = subprocess.run(["ffmpeg", "-i", audio, "-af", f"silencedetect=noise={nd}dB:d={md}",
                        "-f", "null", "-"], capture_output=True, text=True, check=True)
    starts = [float(x) for x in re.findall(r"silence_start:\s*(-?[\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*(-?[\d.]+)", r.stderr)]
    if len(starts) == len(ends) + 1 and total_dur is not None:
        ends.append(total_dur)
    return list(zip(starts, ends))


def build_lattice(silences, total_dur):
    """v3 裁決 #1 SilenceLattice：靜音區間 -> speech chunks。chunk 邊=相鄰靜音中點，
    每側留白上限 MARGIN_CAP（靜音 >2*MARGIN_CAP 時 chunk 邊=speech 邊 ±MARGIN_CAP）；首尾檔界 clamp。
    回傳 [{"lo","hi","s","e"}]（lo/hi=含留白 chunk 界，s/e=speech 界）。"""
    regions, prev = [], 0.0
    for sa, sb in silences:
        sa, sb = max(0.0, sa), min(total_dur, sb)
        if sa - prev > 1e-6:
            regions.append((prev, sa))
        prev = max(prev, sb)
    if total_dur - prev > 1e-6:
        regions.append((prev, total_dur))
    chunks = []
    for i, (s, e) in enumerate(regions):
        left_gap = s - (regions[i - 1][1] if i > 0 else 0.0)
        right_gap = (regions[i + 1][0] if i + 1 < len(regions) else total_dur) - e
        lo = max(0.0, s - min(left_gap / 2, MARGIN_CAP))
        hi = min(total_dur, e + min(right_gap / 2, MARGIN_CAP))
        chunks.append({"lo": lo, "hi": hi, "s": s, "e": e})
    return chunks


def split_short_clips(chunks, min_s=MIN_CLIP_S):
    """v3.1 防禦 #1（v4 改對 lattice chunk 端做）：speech span < min_s 的 chunk
    短於此無法承載一個詞，直接判 junk（reason="too-short"，格式照舊），不進結婚層。
    回傳 (valid_chunks, junk_records)。"""
    valid, junk = [], []
    for c in chunks:
        if c["e"] - c["s"] < min_s:
            junk.append({"span": [round(c["lo"], 2), round(c["hi"], 2)],
                         "context": "", "reason": "too-short"})
        else:
            valid.append(c)
    return valid, junk


def bucket_tokens(tokens, chunks, use_speech=False):
    """token（segment/詞）依中點時間歸屬 chunk。use_speech=True 用 speech 界 s/e 判定
    （v3.1 裁決 #1：clip 限域轉錄後按 [s,e] 歸屬），False 用含留白 lo/hi（v3 from-segs 路徑）；
    中點落界外者歸最近 chunk。回傳每 chunk 的 token 清單（buckets）。"""
    klo, khi = ("s", "e") if use_speech else ("lo", "hi")
    buckets = [[] for _ in chunks]
    for tok in tokens:
        mid = (tok[0] + tok[1]) / 2
        idx = None
        for ci, c in enumerate(chunks):
            if c[klo] <= mid <= c[khi]:
                idx = ci
                break
        if idx is None and chunks:
            idx = min(range(len(chunks)),
                      key=lambda ci: max(chunks[ci][klo] - mid, mid - chunks[ci][khi], 0.0))
        if idx is not None:
            buckets[idx].append(tok)
    return buckets


def align_tokens_mono(tokens, chunks, drift=DRIFT_WIN):
    """v4 結婚層：全檔 VAD 轉錄詞流（文字權威，時序）× SilenceLattice chunk 流（時間權威，
    時序）順序保持單調對齊（取代 v3.1 絕對中點歸屬）。

    兩指標貪心+漂移窗：cursor 從 chunk 0 起，對每個詞——
    · mid 超過 chunk.e + drift -> cursor 前進到下一 chunk 再判；**只前進不回退**
      （順序律：兩流皆單調，漂移不可能造成亂序）。
    · 詞落當前/下一 chunk 邊界帶 -> 歸屬與兩 chunk speech 界時間重疊比例大者，平手歸後者。
    · 其餘歸當前 chunk。chunk 無詞=junk（全檔 VAD 已濾靜音，無詞=真非語音或 VAD 已砍）。
    回傳 buckets（每 chunk 的 token 清單，順序保持）。"""
    buckets = [[] for _ in chunks]
    if not chunks:
        return buckets
    ci = 0
    for tok in tokens:
        a, b = tok[0], tok[1]
        mid = (a + b) / 2
        while ci < len(chunks) - 1 and mid > chunks[ci]["e"] + drift:
            ci += 1
        # 邊界帶：mid 已越過當前 speech 尾、且落入下一 chunk 漂移窗 -> 重疊比例裁決
        if ci < len(chunks) - 1:
            cur, nxt = chunks[ci], chunks[ci + 1]
            if mid > cur["e"] - 1e-9 and mid >= nxt["s"] - drift:
                ov_cur = max(0.0, min(b, cur["e"]) - max(a, cur["s"]))
                ov_nxt = max(0.0, min(b, nxt["e"]) - max(a, nxt["s"]))
                if ov_nxt >= ov_cur:  # 平手歸後者
                    ci += 1
        buckets[ci].append(tok)
    return buckets


def chunks_to_units(chunks, buckets):
    """chunk × token 桶 -> (units, speech_map, junk_chunks)。轉錄後無文字的 chunk=junk
    （v3.1 裁決 #3：clip 限域下無文字=真非語音，呼吸/清喉嚨/雜音），
    記 span+前後 chunk 文字脈絡一行。units=[(lo,hi,text)]；speech_map[(lo,hi)]=(s,e)。"""
    texts = [" ".join(t[2].strip() for t in toks).strip() for toks in buckets]
    units, speech_map, junk = [], {}, []
    for ci, (c, toks) in enumerate(zip(chunks, buckets)):
        if not toks or not texts[ci]:
            prev_t = texts[ci - 1] if ci > 0 else ""
            next_t = texts[ci + 1] if ci + 1 < len(texts) else ""
            junk.append({"span": [round(c["lo"], 2), round(c["hi"], 2)],
                         "context": f"{prev_t} ⟂ {next_t}"})
            continue
        units.append((c["lo"], c["hi"], texts[ci]))
        speech_map[(c["lo"], c["hi"])] = (c["s"], c["e"])
    return units, speech_map, junk


def assign_tokens_to_chunks(tokens, chunks):
    """v3 詞→chunk 標註（from-segs 測試路徑沿用，照舊按含留白 lo/hi 歸屬）。
    回傳 (units, speech_map, junk_chunks)。v3.1 主路徑改走 bucket_tokens(use_speech=True)。"""
    return chunks_to_units(chunks, bucket_tokens(tokens, chunks, use_speech=False))


def subdivide_chunk(chunk, silences):
    """v3.1 裁決 #2a：oversized chunk 以（軟閾值）靜音區間細分為子 chunk（同 midpoint/margin
    規則）。silences=絕對時間軸靜音清單（可為全檔軟閾值結果，自動裁到本 chunk speech 界內）。

    v5 修訂（dub-r01 耳裁根因 #1）：首尾子 chunk 外緣只在「軟靜音未覆蓋 chunk 頭/尾」時
    沿用父 chunk lo/hi；若 chunk 頭（尾）本身是軟靜音（-35dB 噪音地板下、-30dB 之上的死寂，
    如 "Then skills." 前 6.3s），該死寂照 margin 規則裁掉，否則整段死寂黏在首子 chunk 上
    造成拼接後超長停頓。無區間內切點但頭尾有死寂 -> 回傳單一修邊 chunk。"""
    s, e = chunk["s"], chunk["e"]
    sils = [(max(a, s), min(b, e)) for a, b in silences if b > s + 1e-6 and a < e - 1e-6]
    regions, prev = [], s
    for sa, sb in sils:
        if sa - prev > 1e-6:
            regions.append((prev, sa))
        prev = max(prev, sb)
    if e - prev > 1e-6:
        regions.append((prev, e))
    if not regions:
        return [chunk]
    if len(regions) == 1 and regions[0][0] - s < 1e-6 and e - regions[0][1] < 1e-6:
        return [chunk]
    subs = []
    for i, (rs, re_) in enumerate(regions):
        if i == 0:
            lo = chunk["lo"] if rs - s < 1e-6 else rs - min((rs - s) / 2, MARGIN_CAP)
        else:
            lo = rs - min((rs - regions[i - 1][1]) / 2, MARGIN_CAP)
        if i == len(regions) - 1:
            hi = chunk["hi"] if e - re_ < 1e-6 else re_ + min((e - re_) / 2, MARGIN_CAP)
        else:
            hi = re_ + min((regions[i + 1][0] - re_) / 2, MARGIN_CAP)
        subs.append({"lo": lo, "hi": hi, "s": rs, "e": re_})
    return subs


def subdivide_chunk_by_gaps(chunk, tokens, gap=GAP_SPLIT):
    """v3.1 裁決 #2b：軟閾值細分後仍 oversized 的 chunk，用其局部詞 gap 再細分
    （clip 限域後局部 word-ts 可信）。tokens=已歸屬本 chunk 的 [(a,b,text)]（依時序）。
    子 chunk 邊界=詞間隙中點（每側上限 MARGIN_CAP），首尾外緣沿用父 chunk lo/hi。
    回傳 [(sub_chunk, sub_tokens)]；無 >= gap 的間隙 -> [(chunk, tokens)]。"""
    if len(tokens) < 2:
        return [(chunk, tokens)]
    groups, cur = [], [tokens[0]]
    for t in tokens[1:]:
        if t[0] - cur[-1][1] >= gap:
            groups.append(cur)
            cur = [t]
        else:
            cur.append(t)
    groups.append(cur)
    if len(groups) <= 1:
        return [(chunk, tokens)]
    out = []
    for i, g in enumerate(groups):
        gs, ge = g[0][0], g[-1][1]
        if i == 0:
            lo = chunk["lo"]
        else:
            lo = gs - min((gs - groups[i - 1][-1][1]) / 2, MARGIN_CAP)
        if i == len(groups) - 1:
            hi = chunk["hi"]
        else:
            hi = ge + min((groups[i + 1][0][0] - ge) / 2, MARGIN_CAP)
        out.append(({"lo": lo, "hi": hi, "s": gs, "e": ge}, g))
    return out


def subdivide_chunk_by_repeat(chunk, tokens, th=CLUSTER_TH, silences=None):
    """v5 單元內自我重唸切分：同 chunk 內連續唸兩遍且 whisper 兩遍都轉出
    （"We are near 300. We are near 300."，詞距 < GAP_SPLIT 故詞 gap 細分切不開）->
    找最佳切點 k 使前後兩半 num_norm ratio >= th，切在 k-1/k 詞間隙中點（MARGIN_CAP 規則），
    兩半各自成 chunk -> 下游同錨聚簇取末 take 自然去重。tokens >= 4 才嘗試；無合格切點回原樣。

    v6 能量否決（dub-r01 r03 耳裁根因 #3）：word-ts 切點必須落在軟靜音內才可信——
    whisper 對「We(口癖) … We are near 300」單遍音頻吐出重複文字、DTW 把第二份文字
    擠到 burst 中段，v5 據此切在字正中間（533.90 落在 532.66-534.43 burst 內），
    末 take 只剩 0.89s 尾音「hundred」。切點不在軟靜音 -> 不切；此時若 chunk 時長
    裝不下兩遍（span < DUR_EXCESS * 單遍期望時長）= 文字重複但音頻單遍 -> 文字去重
    （只留前半 tokens）；裝得下 -> 原樣保留交下游 dur-excess 機制。
    回傳 [(sub_chunk, sub_tokens)]。"""
    if len(tokens) < 4:
        return [(chunk, tokens)]
    best_k, best_s = None, 0.0
    for k in range(2, len(tokens) - 1):
        s = fuzz.ratio(num_norm(" ".join(t[2] for t in tokens[:k])),
                       num_norm(" ".join(t[2] for t in tokens[k:]))) / 100.0
        if s > best_s:
            best_k, best_s = k, s
    if best_k is None or best_s < th:
        return [(chunk, tokens)]
    a, b = tokens[:best_k], tokens[best_k:]
    cut_lo, cut_hi = a[-1][1], b[0][0]
    cut_mid = (cut_lo + cut_hi) / 2
    cut_in_silence = silences is not None and any(
        sa - 0.05 <= cut_mid <= sb + 0.05 for sa, sb in silences)
    if not cut_in_silence:
        half_text = " ".join(t[2] for t in a)
        if (chunk["hi"] - chunk["lo"]) < DUR_EXCESS * expected_dur(half_text):
            return [(chunk, a)]  # 文字去重：音頻單遍、文字兩遍
        return [(chunk, tokens)]
    mid_margin = min(max(cut_hi - cut_lo, 0.0) / 2, MARGIN_CAP)
    c1 = {"lo": chunk["lo"], "hi": cut_lo + mid_margin, "s": chunk["s"], "e": cut_lo}
    c2 = {"lo": cut_hi - mid_margin, "hi": chunk["hi"], "s": cut_hi, "e": chunk["e"]}
    return [(c1, a), (c2, b)]
