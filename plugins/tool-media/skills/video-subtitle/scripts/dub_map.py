#!/usr/bin/env python3
"""dub block map（V9a）：en 配音音軌的真身=「段 -> 音檔+起迄」對照表，補錄=改指標，恆不拼接連續音軌。

I10 r04 裁決 #4/#6 實作（260707 Fable 交棒 Sonnet 維護）。

四個子命令：

  build   首錄：整檔 en 音（或 --from-srt/--from-segs 的 ASR 產物）× blocks.json
          -> DP 順序對齊切段 + IntelligibilityGate 打分 -> {out}.blockmap.json
  pickup  補錄（V9 批次一檔制）：使用者把待補段「按清單順序」連續錄成一檔傳回
          -> marker 清理 -> 順序+內容雙鎖切分歸位 -> 更新 block 指標（對不上標 mismatch 不猜）
  orphans （#6 收官清理）掃 block map，未被引用的音檔搬 dub/archived/（Archive != Delete）
  distill raw 多 take 錄音（唸到標點停頓+同語句重唸多次）-> 乾淨單軌前處理（v5）：
          v5 新增（dub-r01 耳裁八問修訂）：相鄰破碎單元合併 + 順序窗救回（誤聽句不誤殺）
          + 取代裁決（藏語音殘文去重）+ dur-excess 聚簇（whisper 重唸抑制對策）
          + 靜音錨定修邊（死寂/咳嗽/未轉錄殘語音）+ 覆蓋誠實線 COVER_TH。v4 基座：
          全檔 VAD 轉錄（文字權威，有上下文）× SilenceLattice 主切分（時間權威，
          silencedetect ~10ms 級+軟閾值細分）× align_tokens_mono 順序單調對齊（結婚層，
          cursor 只前進不回退；無詞 chunk=junk 棄置）-> 全域詞 gap 細分 -> marker 清理
          -> 鬼段過濾 -> 幻覺棄置 -> script-anchored 雙鎖聚簇（每簇取最後一次，護欄=末take
          過短則改選對 script 最佳匹配）-> 分級停頓拼接（PAUSE_PHRASE/PAUSE_BLOCK）輸出
          clean.m4a + segs.json（供 --from-segs 相容）+ takes.json 報告。silencedetect
          失敗/零靜音 -> fallback 詞級間隙重切（#1b）。dedup->concat，不做 2D 對齊；
          下游 build/pickup 零改動吃 clean 軌。

blocks.json 輸入格式（每片一份，放實體目錄；欄位皆必填除 video_span）:
  [{"id":1, "label":"Intro", "zh":"中文確認稿", "en":"EN 稿", "target_dur":2.3,
    "video_span":[0.0,2.3]}, ...]

blockmap.json 輸出格式（本檔為唯一寫入者；dub_review.py 唯讀消費）:
  {"version":1, "slug":..., "gate_th":0.8, "audio_dir":"dub",
   "blocks":[{...blocks.json 欄位, "audio":"dub/dub-r01.m4a", "src":[12.3,19.1],
              "round":1, "asr":"聽寫文", "score":0.93, "delta_pct":-3.1,
              "band":"green|yellow|red", "status":"pass|retake|mismatch|pending"}]}

status 語意: pass=過 Gate；retake=score<gate_th 待補錄；mismatch=補錄切分對不上（標紅人裁，指標未動）；
            pending=尚無任何錄音覆蓋此段。

V9b 門檻（常數，pickup 時檢查，超標僅警告不阻擋——使用者已錄完即已裁決）:
  PICKUP_MAX_SEGS=3, PICKUP_MAX_RATIO=0.30；同場次同設備屬人為判斷不入程式。
PickupLaw（V10）: round>=3 的段在 pickup/review 時提示「稿診斷+改稿草案前置，禁純重試」。

DP 對齊演算法: ASR 段序列按順序切成 K 個（可空）連續 run，最大化 sum(run 與 block EN 稿相似度)；
junk 抑制=貢獻取 max(0, score-0.25)，避免雜訊 run 被硬塞給缺席 block。O(K*N^2)，N~百段無壓力。
"""
import json
import os
import re
import statistics
import subprocess
import sys

# SizeLaw 拆檔（I45）：本檔為入口，函式搬至 dub_map_{consts,lattice,cluster,probe}.py 並於此重新匯出，
# CLI 與 `import dub_map` 公開名稱不變。自身註冊為 dub_map，供子模組的 norm/dp_align 轉呼叫墊片取得入口
# （video-rough-cut/reshoot.py 會暫時 monkeypatch dub_map.norm）。
sys.modules.setdefault("dub_map", sys.modules[__name__])
from rapidfuzz import fuzz  # noqa: E402
from dub_map_consts import (  # noqa: E402,F401
    DUBFIT_GREEN, DUBFIT_YELLOW,
    GATE_TH, MISMATCH_TH, JUNK_FLOOR, PICKUP_MAX_SEGS, PICKUP_MAX_RATIO, DISTILL_VAD_MS,
    CLUSTER_TH, GHOST_SPAN, SPLICE_PAD, SPLICE_FADE, LAST_TAKE_LEN_GUARD, GAP_SPLIT, SIL_NOISE_DB,
    SIL_MIN_D, MARGIN_CAP, PHRASE_ANCHOR_TH, PAUSE_PHRASE, PAUSE_BLOCK, OVERSIZE_S, SIL_SOFT_DB,
    SIL_SOFT_D, MIN_CLIP_S, PARTIAL_TH, HALLUC_TH, DRIFT_WIN, MERGE_GAP, RESCUE_TH, DUR_EXCESS,
    WORD_SEC, UNIT_PAD, TRIM_MIN, COVER_TH, PROBE_SIM, JUNK_GAP, PROBE_MARGIN, ORPHAN_SEP,
    ORPHAN_LEAD_MAX, CUT_TOL,
)
from dub_map_lattice import (  # noqa: E402,F401
    ffprobe_duration, resplit_by_word_gaps, distill_transcribe, flatten_words, detect_silences,
    build_lattice, split_short_clips, bucket_tokens, align_tokens_mono, chunks_to_units,
    assign_tokens_to_chunks, subdivide_chunk, subdivide_chunk_by_gaps, subdivide_chunk_by_repeat,
)
from dub_map_cluster import (  # noqa: E402,F401
    _int_words, num_norm, best_phrase_match, cluster_by_anchor, drop_hallucinations,
    plan_splice_pauses, build_splice_cmd_v3, ghost_filter, cluster_segs, extract_phrases,
    best_phrase_sim, coverage_uncovered, expected_dur, duration_excess, order_window,
    windowed_best, merge_adjacent_fragments, rescue_unanchored, supersede_dedup, trim_to_extent,
)
from dub_map_probe import (  # noqa: E402,F401
    sound_regions, make_prober, _probe_sim, shift_probe_pass, boundary_echo_trim, orphan_lead_cut,
    rekey_maps_for, choose_take, compute_splice_plan, build_splice_cmd,
)
from dub_map_consts import _RC, _tc  # noqa: E402,F401
try:  # marker 清理（zhfmt 同一先例）；缺檔時降級跳過不阻斷
    from cutlist import marker_rows
except Exception:
    marker_rows = None



def norm(s):
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def parse_srt(path):
    """SRT -> [(start, end, text)]。cue 多行文字合併為一行。"""
    segs, txt = [], open(path, encoding="utf-8").read()
    for m in re.finditer(
            r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3}) --> (\d{2}):(\d{2}):(\d{2})[,.](\d{3})\n(.*?)(?:\n\n|\Z)",
            txt, re.S):
        g = [int(x) for x in m.groups()[:8]]
        a = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        b = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        segs.append((a, b, " ".join(m.group(9).split())))
    return segs


def load_asr(argv, default_vad=None):
    """三種 ASR 來源擇一：--from-srt <srt> | --from-segs <segs.json> | <audio>（現場轉錄，en）。

    --vad-silence <ms> 覆寫 VAD 最小靜音長度（faster_whisper vad_parameters.min_silence_duration_ms）；
    未給且 default_vad=None 時維持現行行為（build/pickup 呼叫零改動，faster_whisper 內建預設）。
    distill 現場轉錄路徑不走本函式（#1b 需 word_timestamps，見 distill_transcribe）。
    """
    if "--from-srt" in argv:
        return parse_srt(argv[argv.index("--from-srt") + 1])
    if "--from-segs" in argv:
        d = json.load(open(argv[argv.index("--from-segs") + 1], encoding="utf-8"))
        return [(s["start"], s["end"], s["text"]) for s in d["segs"]]
    audio = argv[0]
    model_name = argv[argv.index("--model") + 1] if "--model" in argv else "large-v3-turbo"
    vad_ms = int(argv[argv.index("--vad-silence") + 1]) if "--vad-silence" in argv else default_vad
    from faster_whisper import WhisperModel
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    kwargs = {}
    if vad_ms is not None:
        kwargs["vad_parameters"] = dict(min_silence_duration_ms=vad_ms)
    segments, _ = model.transcribe(audio, language="en", vad_filter=True, beam_size=5, **kwargs)
    return [(s.start, s.end, s.text.strip()) for s in segments]


def clean_markers(segs):
    """en 錄音 marker 清理（"cut cut" 疊詞+重講錨定，V2 MarkerLaw）：回傳存活段。"""
    if marker_rows is None:
        print("[warn] cutlist.marker_rows 不可用，跳過 marker 清理", file=sys.stderr)
        return segs
    rows, covered = marker_rows(segs)
    if rows:
        for r in rows:
            print(f"[marker] 廢棄 {r[0]:.1f}-{r[1]:.1f}s | {r[4]}")
    return [s for i, s in enumerate(segs) if i not in covered]


def dp_align(asr, block_texts):
    """ASR 段順序切分歸位到 blocks（可空 run）。回傳 [(seg_lo, seg_hi) or None] * K。"""
    n, k = len(asr), len(block_texts)
    bn = [norm(t) for t in block_texts]

    def run_score(i, j, b):  # asr[i:j] vs block b
        if i >= j:
            return 0.0
        s = fuzz.ratio(norm(" ".join(t for _, _, t in asr[i:j])), bn[b]) / 100.0
        return max(0.0, s - JUNK_FLOOR)

    NEG = -1.0
    f = [[NEG] * (k + 1) for _ in range(n + 1)]
    back = [[None] * (k + 1) for _ in range(n + 1)]
    f[0][0] = 0.0
    for b in range(1, k + 1):
        for j in range(n + 1):
            for i in range(j + 1):
                if f[i][b - 1] < 0:
                    continue
                v = f[i][b - 1] + run_score(i, j, b - 1)
                if v > f[j][b]:
                    f[j][b], back[j][b] = v, i
    # 收尾：允許尾端 ASR 剩料不歸位（取 f[j][k] 最大的 j）
    j = max(range(n + 1), key=lambda x: f[x][k])
    runs = [None] * k
    for b in range(k, 0, -1):
        i = back[j][b]
        runs[b - 1] = (i, j) if j > i else None
        j = i
    return runs


def band_of(delta_pct):
    a = abs(delta_pct)
    return "green" if a <= DUBFIT_GREEN else ("yellow" if a <= DUBFIT_YELLOW else "red")


def fill_block(blk, asr, run, audio_rel, rnd):
    """以 run（ASR 段區間）更新單一 block 的指標與 Gate 判定。"""
    if run is None:
        blk.update(asr="", score=0.0, status="retake" if rnd else "pending")
        return
    i, j = run
    a, b = asr[i][0], asr[j - 1][1]
    text = " ".join(t for _, _, t in asr[i:j])
    score = round(fuzz.ratio(norm(text), norm(blk["en"])) / 100.0, 3)
    delta = round((b - a - blk["target_dur"]) / blk["target_dur"] * 100, 1) if blk["target_dur"] else 0.0
    blk.update(audio=audio_rel, src=[round(a, 2), round(b, 2)], round=rnd, asr=text,
               score=score, delta_pct=delta, band=band_of(delta),
               status="pass" if score >= GATE_TH else "retake")


def cmd_build(argv):
    """build <audio|--from-srt f|--from-segs f> --blocks blocks.json --audio-rel dub/xxx.m4a --out map.json"""
    blocks = json.load(open(argv[argv.index("--blocks") + 1], encoding="utf-8"))
    out = argv[argv.index("--out") + 1]
    audio_rel = argv[argv.index("--audio-rel") + 1] if "--audio-rel" in argv else ""
    asr = clean_markers(load_asr(argv))
    runs = dp_align(asr, [b["en"] for b in blocks])
    for blk, run in zip(blocks, runs):
        fill_block(blk, asr, run, audio_rel, 1)
    m = {"version": 1, "gate_th": GATE_TH, "audio_dir": os.path.dirname(audio_rel) or "dub",
         "blocks": blocks}
    json.dump(m, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    n_pass = sum(1 for b in blocks if b["status"] == "pass")
    print(f"[build] blocks={len(blocks)} pass={n_pass} retake={len(blocks)-n_pass} -> {out}")
    for b in blocks:
        print(f"  #{b['id']} {b['label']}: {b['status']} score={b.get('score', 0)}"
              + (f" {b['src'][0]:.1f}-{b['src'][1]:.1f}s Δ{b.get('delta_pct', 0):+}%({b.get('band')})"
                 if b.get("src") else ""))


def cmd_pickup(argv):
    """pickup <audio|--from-srt|--from-segs> --map map.json --audio-rel dub/dub-r02.m4a [--ids 3,7]

    待補段=map 中 status in {retake, mismatch}（或 --ids 顯式指定，即 RETAKE 審核碼）。
    使用者按清單順序連續錄一檔；雙鎖=順序（DP 保序）×內容（score>=MISMATCH_TH 才收）。
    """
    mp_path = argv[argv.index("--map") + 1]
    audio_rel = argv[argv.index("--audio-rel") + 1]
    m = json.load(open(mp_path, encoding="utf-8"))
    blocks = m["blocks"]
    if "--ids" in argv:
        ids = {int(x) for x in argv[argv.index("--ids") + 1].split(",")}
        targets = [b for b in blocks if b["id"] in ids]
    else:
        targets = [b for b in blocks if b["status"] in ("retake", "mismatch")]
    if not targets:
        print("[pickup] 無待補段"); return
    # V9b 門檻檢查（警告不阻擋）
    ratio = len(targets) / len(blocks)
    if len(targets) > PICKUP_MAX_SEGS or ratio > PICKUP_MAX_RATIO:
        print(f"[V9b] ⚠ 待補 {len(targets)} 段/佔比 {ratio:.0%} 超過批次門檻"
              f"（≤{PICKUP_MAX_SEGS} 段且 ≤{PICKUP_MAX_RATIO:.0%}）→ 建議整支重錄；本次照常處理")
    # PickupLaw 第 3 輪軟閘
    rnd = max((b.get("round", 1) for b in targets), default=1) + 1
    if rnd >= 3:
        print(f"[PickupLaw] ⚠ round={rnd}：請先做稿診斷+改稿草案（常見根因=字數預算超標），禁純重試")
    asr = clean_markers(load_asr(argv))
    runs = dp_align(asr, [b["en"] for b in targets])
    ok = bad = 0
    for blk, run in zip(targets, runs):
        if run is None:
            blk["status"] = "mismatch"; bad += 1
            print(f"  #{blk['id']} {blk['label']}: ✗ 補錄檔中找不到對應內容 → mismatch（指標未動）")
            continue
        i, j = run
        text = " ".join(t for _, _, t in asr[i:j])
        conf = fuzz.ratio(norm(text), norm(blk["en"])) / 100.0
        if conf < MISMATCH_TH:
            blk["status"] = "mismatch"; bad += 1
            print(f"  #{blk['id']} {blk['label']}: ✗ 切分可信度 {conf:.2f}<{MISMATCH_TH} → mismatch（不猜）")
            continue
        fill_block(blk, asr, run, audio_rel, rnd)
        ok += 1
        print(f"  #{blk['id']} {blk['label']}: {blk['status']} score={blk['score']} "
              f"{blk['src'][0]:.1f}-{blk['src'][1]:.1f}s r{rnd}")
    json.dump(m, open(mp_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[pickup] 歸位 {ok}/{len(targets)}（mismatch {bad}）round={rnd} -> {mp_path}")


def _distill_segment(argv, audio_arg, total_dur):
    """distill 前段：silencedetect -> lattice/轉錄/對齊 -> units（含 fallback v2 路徑）。逐字搬出自 cmd_distill。"""
    sil_db = float(argv[argv.index("--sil-db") + 1]) if "--sil-db" in argv else None
    sil_min = float(argv[argv.index("--sil-min") + 1]) if "--sil-min" in argv else None
    try:
        silences = detect_silences(audio_arg, sil_db, sil_min, total_dur)
    except Exception as e:
        print(f"[warn] silencedetect 執行失敗（{e}）", file=sys.stderr)
        silences = []

    from_test = "--from-segs" in argv or "--from-srt" in argv
    junk_chunks, speech_map, ext_map, soft_sils = [], {}, {}, []
    lattice_n, oversplit = 0, 0
    label = "segment" if from_test else "word"
    if silences:
        chunks = build_lattice(silences, total_dur)
        if from_test:
            # 測試路徑照舊：段清單直接當 token，按含留白 lo/hi 歸屬（不經 clip 限域轉錄）
            tokens = load_asr(argv)
            lattice_n = len(chunks)
            units, speech_map, junk_chunks = assign_tokens_to_chunks(tokens, chunks)
        else:
            # v5：軟閾值全檔恆跑（oversized 細分+修邊 trim_to_extent 雙消費，~2s 開銷）
            try:
                soft_sils = detect_silences(audio_arg, SIL_SOFT_DB, SIL_SOFT_D, total_dur)
            except Exception as e:
                print(f"[warn] 軟閾值 silencedetect 失敗（{e}），跳過修邊", file=sys.stderr)
            # v3.1 #2a：oversized chunk 以軟閾值靜音細分（v5：首尾死寂一併修邊）
            if soft_sils and any(c["e"] - c["s"] > OVERSIZE_S for c in chunks):
                refined = []
                for c in chunks:
                    if c["e"] - c["s"] > OVERSIZE_S:
                        subs = subdivide_chunk(c, soft_sils)
                        oversplit += len(subs) - 1
                        refined.extend(subs)
                    else:
                        refined.append(c)
                chunks = refined
            # v3.1 防禦 #1：極短 chunk 前置剔除（直接判 junk reason="too-short"）
            chunks, short_junk = split_short_clips(chunks)
            if not chunks:
                units, junk_chunks = [], short_junk
            else:
                # v4：文字權威=全檔單次 VAD 轉錄（有上下文，clip 限域已廢）；
                # 結婚層=順序保持單調對齊（詞流×chunk 流皆時序，cursor 只前進不回退）
                # --words-cache <path>：token 級快取（存在即免二次轉錄，迭代調參用）
                cache = argv[argv.index("--words-cache") + 1] if "--words-cache" in argv else None
                if cache and os.path.isfile(cache):
                    d = json.load(open(cache, encoding="utf-8"))
                    tokens, label = [tuple(t) for t in d["tokens"]], d["label"]
                else:
                    segments, label = distill_transcribe(argv)
                    tokens = flatten_words(segments)
                    if cache:
                        json.dump({"label": label, "tokens": tokens},
                                  open(cache, "w", encoding="utf-8"), ensure_ascii=False)
                buckets = align_tokens_mono(tokens, chunks)
                # v3.1c #1：全域 chunk 內詞 gap 細分（不只 oversized——防多短語塊與部分重唸
                # 同錨誤聚，dedup 才安全）；segment 級降級（防禦 #3）時無詞可依，跳過本階段
                final_chunks, final_buckets = [], []
                for c, toks in zip(chunks, buckets):
                    if label == "word" and len(toks) > 1:
                        pairs = subdivide_chunk_by_gaps(c, toks)
                        oversplit += len(pairs) - 1
                        # v5：單元內自我重唸切分（詞距太密 gap 細分切不開的連續兩遍）
                        # v6：切點須落軟靜音（能量否決），否則文字去重/原樣
                        pairs = [q for p in pairs
                                 for q in subdivide_chunk_by_repeat(p[0], p[1],
                                                                    silences=soft_sils)]
                        for sc, st in pairs:
                            final_chunks.append(sc)
                            final_buckets.append(st)
                    else:
                        final_chunks.append(c)
                        final_buckets.append(toks)
                lattice_n = len(final_chunks)
                units, speech_map, junk_chunks = chunks_to_units(final_chunks, final_buckets)
                # v5 詞界圖（修邊消費）：每 chunk 首詞 start/末詞 end；segment 級降級同樣可用
                for c, toks in zip(final_chunks, final_buckets):
                    if toks:
                        ext_map[(c["lo"], c["hi"])] = (toks[0][0], toks[-1][1])
                junk_chunks = sorted(short_junk + junk_chunks, key=lambda j: j["span"][0])
    else:
        print("[warn] 全檔零靜音或 silencedetect 失敗 -> fallback v2 詞級重切路徑", file=sys.stderr)
        gap = float(argv[argv.index("--gap-split") + 1]) if "--gap-split" in argv else GAP_SPLIT
        if from_test:
            units = load_asr(argv)
        else:
            segments, label = distill_transcribe(argv)
            units = resplit_by_word_gaps(segments, gap)
        lattice_n = len(units)
    return (silences, from_test, units, speech_map, ext_map, soft_sils, junk_chunks,
            lattice_n, oversplit)


def cmd_distill(argv):
    """distill <audio|--from-segs f> --blocks blocks.json --out clean.m4a
               [--vad-silence N] [--gap-split s] [--sil-db N] [--sil-min s] [--model m]

    v4 = 全檔 VAD 轉錄（文字權威）× SilenceLattice（時間權威）× 順序單調對齊（結婚層）：
    SilenceLattice 主切分 -> oversized 軟閾值細分 -> 極短 chunk 剔除 -> 全檔單次 VAD 轉錄
    （有上下文，clip 限域已廢）-> align_tokens_mono 順序單調對齊（cursor 只前進不回退，
    無詞 chunk=junk）-> 全域詞 gap 細分 -> clean_markers -> ghost_filter -> 幻覺棄置 ->
    script-anchored 雙鎖聚簇（未錨定 fallback pairwise CLUSTER_TH）-> 每簇 choose_take ->
    分級停頓拼接（PAUSE_PHRASE/PAUSE_BLOCK，apad 補墊）。
    silencedetect 失敗或全檔零靜音 -> fallback v2 詞級重切路徑（stderr warn，SPLICE_PAD 拼接）。
    同步寫 {out}.segs.json（load_asr --from-segs 相容格式，margins+補墊全部精算入 clean 軌時間戳）
    與 {out}.takes.json（每簇全部 take + 理由碼 + junk_chunks + lattice 統計 + 未覆蓋短語分組，不猜）。
    """
    blocks = json.load(open(argv[argv.index("--blocks") + 1], encoding="utf-8"))
    out = argv[argv.index("--out") + 1]
    audio_arg = argv[0]
    total_dur = ffprobe_duration(audio_arg)
    (silences, from_test, units, speech_map, ext_map, soft_sils, junk_chunks,
     lattice_n, oversplit) = _distill_segment(argv, audio_arg, total_dur)

    asr = clean_markers(units)
    survivors, _ghosts = ghost_filter(asr)
    phrases = extract_phrases(blocks)
    anchors = [best_phrase_match(t, phrases)[0] for _, _, t in survivors]
    # v5 #1：相鄰破碎單元合併（"Send"+"query." concat 後在順序窗內錨得上 -> 合併賦錨）
    survivors, anchors, merges = merge_adjacent_fragments(survivors, anchors, phrases,
                                                          ext_map, speech_map)
    # v5 #2：順序窗救回（誤聽句 "the alpha misses" 在前後錨夾出的窗內 sim>=RESCUE_TH -> 賦錨）
    anchors, rescued = rescue_unanchored(survivors, anchors, phrases)
    # v3.1c #4b：幻覺棄置（仍 unanchored 低 sim 且 partial 不保 -> junk reason="no-anchor"）
    survivors, anchors, halluc_junk = drop_hallucinations(survivors, anchors, phrases)
    # v5 #3：取代裁決（藏語音殘文 "And" 之短語已被他處更高 sim 認領 -> junk reason="superseded"）
    survivors, anchors, superseded = supersede_dedup(survivors, anchors, phrases)
    if halluc_junk or superseded:
        junk_chunks = sorted(junk_chunks + halluc_junk + superseded, key=lambda j: j["span"][0])
    clusters = cluster_by_anchor(survivors, anchors, phrases)

    chosen, takes_report, dropped = [], [], 0
    for ci, c in enumerate(clusters):
        cl = c["units"]
        if c.get("dur_join") and len(cl) > 1:
            # v5 dur-excess 簇：whisper 重唸抑制令末 take 只吐尾詞——時間軸完整度優先，取最大 span
            pick, reason = max(cl, key=lambda u: u[1] - u[0]), "dur-join-span"
            drop_n = len(cl) - 1
        else:
            pick, reason, drop_n = choose_take(cl, phrases)
        chosen.append((pick, c["anchor"]))
        dropped += drop_n
        takes_report.append({
            "cluster": ci,
            "anchor": c["anchor"],
            "takes": [{"span": [round(a, 2), round(b, 2)], "text": t} for a, b, t in cl],
            "picked_index": cl.index(pick),
            "reason": reason,
        })

    if not chosen:
        print("[distill] 無存活段，中止")
        return

    # v6 行為探針三傳（僅 live 音檔路徑；--from-segs 測試路徑 prober=None 全跳過）
    prober = None
    if not from_test and silences:
        model_name = argv[argv.index("--model") + 1] if "--model" in argv else "large-v3-turbo"
        prober = make_prober(audio_arg, model_name)
    # v6 #1：claim-shift（低信單元 vs 相鄰無詞 junk 兩側重轉錄，詞歸屬錯位翻案）
    chosen, junk_chunks, shifts = shift_probe_pass(chosen, junk_chunks, phrases, prober,
                                                   speech_map, ext_map, soft_sils)
    # v6 #2：跨單元疊詞修剪（前尾詞==後首詞且 lead burst 可分離 -> 切後者留前者）
    chosen, echo_trims = boundary_echo_trim(chosen, soft_sils, phrases)
    # v6 #3：孤兒 lead burst 修剪（咳嗽嫌疑，探針行為驗證後才切）
    chosen, lead_cuts = orphan_lead_cut(chosen, soft_sils, phrases, prober)
    if echo_trims or lead_cuts:
        rekey_maps_for(chosen, speech_map, ext_map)

    # v5 #4：靜音錨定修邊（head/tail 無詞區 >=TRIM_MIN 且區內有軟靜音 -> 切靜音中點；
    # 修掉黏在 chunk 頭尾的死寂/咳嗽/未轉錄殘語音）
    chosen, trims = trim_to_extent(chosen, ext_map, speech_map, soft_sils)

    if silences:
        plan, padded = plan_splice_pauses(chosen, speech_map, phrases)
        cmd = build_splice_cmd_v3(audio_arg, plan, out)
    else:  # fallback 路徑保留 SPLICE_PAD 拼接（v3 裁決 #4/#5）
        plan2 = compute_splice_plan([u for u, _ in chosen], total_dur)
        plan = [(a, b, 0.0, t) for (a, b, t) in plan2]
        padded = 0
        cmd = build_splice_cmd(audio_arg, plan2, out)
    subprocess.run(cmd, check=True)

    clean_segs, cursor = [], 0.0
    for (a, b, pad, t) in plan:
        dur = b - a
        clean_segs.append({"start": round(cursor, 3), "end": round(cursor + dur, 3), "text": t})
        cursor += dur + pad
    stem = out[:-len(os.path.splitext(out)[1])] if os.path.splitext(out)[1] else out
    segs_path = f"{stem}.segs.json"
    json.dump({"segs": clean_segs}, open(segs_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    uncovered = coverage_uncovered([(s["start"], s["end"], s["text"]) for s in clean_segs],
                                   phrases)
    uncovered_by_block = {}
    for phrase, bid in uncovered:
        uncovered_by_block.setdefault(bid, []).append(phrase)

    takes_path = f"{stem}.takes.json"
    json.dump({"clusters": takes_report, "uncovered_by_block": uncovered_by_block,
               "junk_chunks": junk_chunks,
               "merges": merges, "rescued": rescued, "trims": trims,
               "shifts": shifts, "echo_trims": echo_trims, "lead_cuts": lead_cuts,
               "lattice": {"chunks": lattice_n, "junk": len(junk_chunks),
                            "silences": len(silences)}},
              open(takes_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"[distill] chunks={len(survivors)} junk={len(junk_chunks)} oversplit={oversplit} "
          f"clusters={len(clusters)} dropped_takes={dropped} uncovered_phrases={len(uncovered)} "
          f"merges={len(merges)} rescued={len(rescued)} superseded={len(superseded)} "
          f"trims={len(trims)} shifts={len(shifts)} echo_trims={len(echo_trims)} "
          f"lead_cuts={len(lead_cuts)} pauses_padded={padded} align=mono -> {out}")
    if uncovered_by_block:
        print("[distill] 未覆蓋短語（依 block 分組，=補錄卡資料）：")
        for bid, ps in uncovered_by_block.items():
            print(f"  block#{bid}: " + " / ".join(ps))


def cmd_orphans(argv):
    """orphans --map map.json [--apply]（#6 收官清理，video-package status->packaged 時跑）

    掃 map 所在目錄下 audio_dir 內音檔，未被任何 block 引用者搬 {audio_dir}/archived/。
    預設 dry-run 只列清單；--apply 才動檔案。Archive != Delete。
    """
    mp_path = argv[argv.index("--map") + 1]
    m = json.load(open(mp_path, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(mp_path))
    adir = os.path.join(base, m.get("audio_dir", "dub"))
    referenced = {os.path.normpath(os.path.join(base, b["audio"])) for b in m["blocks"] if b.get("audio")}
    if not os.path.isdir(adir):
        print(f"[orphans] 無音檔目錄 {adir}"); return
    orphans = [os.path.join(adir, f) for f in sorted(os.listdir(adir))
               if os.path.isfile(os.path.join(adir, f))
               and os.path.splitext(f)[1].lower() in (".m4a", ".wav", ".mp3", ".flac")
               and os.path.normpath(os.path.join(adir, f)) not in referenced]
    if not orphans:
        print("[orphans] 無孤兒檔"); return
    arch = os.path.join(adir, "archived")
    for p in orphans:
        if "--apply" in argv:
            os.makedirs(arch, exist_ok=True)
            os.replace(p, os.path.join(arch, os.path.basename(p)))
        print(f"  {'[archived]' if '--apply' in argv else '[dry-run]'} {os.path.basename(p)}")
    print(f"[orphans] {len(orphans)} 檔" + ("" if "--apply" in argv else "（--apply 才搬移）"))


def main():
    cmds = {"build": cmd_build, "pickup": cmd_pickup, "orphans": cmd_orphans, "distill": cmd_distill}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        print(__doc__); sys.exit(1)
    cmds[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    main()
