#!/usr/bin/env python3
"""dub_map 行為探針（claim-shift／疊詞修剪／孤兒 lead burst）與拼接命令（SizeLaw 拆檔 I45，自 dub_map.py 逐字搬出）。"""
import os
import subprocess
import sys

from rapidfuzz import fuzz

from dub_map_consts import (
    CUT_TOL,
    JUNK_GAP,
    ORPHAN_LEAD_MAX,
    ORPHAN_SEP,
    PROBE_MARGIN,
    PROBE_SIM,
    RESCUE_TH,
    SPLICE_FADE,
    SPLICE_PAD,
    WORD_SEC,
)
from dub_map_cluster import best_phrase_sim, expected_dur, num_norm
from dub_map_consts import _tc


def norm(s):
    """轉呼叫入口 dub_map.norm（保留 reshoot 對 dub_map.norm 的暫時補丁語意）。"""
    import dub_map
    return dub_map.norm(s)


def sound_regions(lo, hi, silences, min_dur=0.1):
    """[lo,hi] 內的聲音區段=軟靜音補集（v6 共用：孤兒 burst 判定/shift 後 speech 界）。
    短於 min_dur 的碎聲不計。回傳 [(a, b)]。"""
    regs, prev = [], lo
    for a, b in silences:
        if b <= lo or a >= hi:
            continue
        a, b = max(a, lo), min(b, hi)
        if a - prev > 1e-6:
            regs.append((prev, a))
        prev = max(prev, b)
    if hi - prev > 1e-6:
        regs.append((prev, hi))
    return [(a, b) for a, b in regs if b - a >= min_dur]


_PROBE_MODEL = None


def make_prober(audio, model_name="large-v3-turbo"):
    """v6 行為探針：回傳 prober(lo, hi) -> 該窗重轉錄文字。與主轉錄分離（lazy 單例，
    --words-cache 命中時仍可用）。窗口裁出獨立轉錄=對 DTW 拉伸免疫的第二意見——
    只信「這段音頻單獨聽是什麼字」，不信主 pass 的詞時間戳。失敗回空字串不阻斷。"""
    import tempfile

    def prober(lo, hi):
        global _PROBE_MODEL
        tmp = None
        try:
            if _PROBE_MODEL is None:
                from faster_whisper import WhisperModel
                _PROBE_MODEL = WhisperModel(model_name, device="cpu", compute_type="int8")
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                tmp = f.name
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(lo), "-to", str(hi),
                            "-i", audio, "-c:a", "pcm_s16le", "-ar", "16000", "-ac", "1", tmp],
                           check=True, capture_output=True)
            segs, _ = _PROBE_MODEL.transcribe(tmp, language="en", beam_size=5,
                                              word_timestamps=False, vad_filter=False)
            return " ".join(s.text.strip() for s in segs).strip()
        except Exception as e:
            print(f"[warn] 探針轉錄失敗 [{lo:.2f},{hi:.2f}]（{e}）", file=sys.stderr)
            return ""
        finally:
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)
    return prober


def _probe_sim(text, phrase):
    """探針文字對短語的相似度：ratio 與 partial_ratio 取大（探針窗常只含短語一部分）。"""
    if not text.strip():
        return 0.0
    nt, np_ = num_norm(text), num_norm(phrase)
    return max(fuzz.ratio(nt, np_), fuzz.partial_ratio(nt, np_)) / 100.0


def shift_probe_pass(chosen, junk_chunks, phrases, prober, speech_map, ext_map, soft_sils):
    """v6 claim-shift（dub-r01 r03 耳裁根因 #1）：低信錨定單元（sim < PROBE_SIM）緊鄰
    無詞 junk chunk 時，兩側各自重轉錄行為驗證——主 pass DTW 曾把「Same query」的詞
    時間戳漂到前一 chunk 的兩聲咳嗽上（咳嗽被錨定為 Same query、真語音 chunk 零詞遭 junk）。
    junk 側探針 sim >= RESCUE_TH 且勝單元側 PROBE_MARGIN -> 單元 span 移到 junk chunk、
    原 span 落 junk（reason="probe-shifted"）。探針證據優先於主 pass 詞歸屬。
    回傳 (chosen, junk_chunks, shifts_report)。"""
    if not (phrases and prober):
        return chosen, junk_chunks, []
    out, shifts = [], []
    junk_left = list(junk_chunks)
    for u, anc in chosen:
        if anc is None:
            out.append((u, anc))
            continue
        phrase = phrases[anc][0]
        sim = fuzz.ratio(num_norm(u[2]), num_norm(phrase)) / 100.0
        if sim >= PROBE_SIM:
            out.append((u, anc))
            continue
        exp = expected_dur(phrase)
        best = None
        for j in junk_left:
            if j.get("reason"):
                continue  # 只考慮純無詞 chunk（too-short/幻覺/取代不回收）
            jlo, jhi = j["span"]
            gap = max(jlo - u[1], u[0] - jhi)
            if gap > JUNK_GAP or jhi - jlo < 0.5 * exp:
                continue
            t_j = prober(jlo, jhi)
            s_j = _probe_sim(t_j, phrase)
            if best is None or s_j > best[1]:
                best = (j, s_j, t_j)
        if best is not None:
            j, s_j, t_j = best
            s_u = _probe_sim(prober(u[0], u[1]), phrase)
            if s_j >= RESCUE_TH and s_j >= s_u + PROBE_MARGIN:
                jlo, jhi = j["span"]
                bs = sound_regions(jlo, jhi, soft_sils)
                sp = (bs[0][0], bs[-1][1]) if bs else (jlo, jhi)
                speech_map.pop((u[0], u[1]), None)
                ext_map.pop((u[0], u[1]), None)
                speech_map[(jlo, jhi)] = sp
                ext_map[(jlo, jhi)] = sp
                junk_left.remove(j)
                junk_left.append({"span": [round(u[0], 2), round(u[1], 2)],
                                  "context": u[2], "reason": "probe-shifted"})
                shifts.append({"from": [round(u[0], 2), round(u[1], 2)],
                               "to": [round(jlo, 2), round(jhi, 2)], "text": t_j,
                               "phrase": phrase, "sim": round(s_j, 3),
                               "unit_probe_sim": round(s_u, 3)})
                u = (jlo, jhi, t_j if t_j.strip() else u[2])
        out.append((u, anc))
    if shifts:
        junk_left.sort(key=lambda x: x["span"][0])
    return out, junk_left, shifts


def boundary_echo_trim(chosen, soft_sils, phrases):
    """v6 跨單元疊詞修剪（dub-r01 r03 耳裁根因 #3b）：前單元尾詞==後單元首詞
    （"...skills folder. We" + "We are near 300."）且後單元的 lead burst 與主語音間
    有 >= ORPHAN_SEP 軟靜音 -> 切掉後單元 lead burst（疊詞已由前單元承載，文字同步去首詞）。
    script 短語本身含連續疊詞則跳過（真疊詞不修）。純文字+能量證據，免探針。
    回傳 (chosen, echo_report)；speech_map 由呼叫端傳 maps rekey。"""
    echoes = []
    if not soft_sils:
        return chosen, echoes
    chosen = list(chosen)
    for i in range(len(chosen) - 1):
        (u, ua), (v, va) = chosen[i], chosen[i + 1]
        uw, vw = norm(u[2]).split(), norm(v[2]).split()
        if not uw or len(vw) < 2 or uw[-1] != vw[0]:
            continue
        if va is not None:
            pw = num_norm(phrases[va][0]).split()
            if any(pw[k] == pw[k + 1] for k in range(len(pw) - 1)):
                continue
        bs = sound_regions(v[0], v[1], soft_sils)
        if len(bs) < 2:
            continue
        lead, nxt = bs[0], bs[1]
        if lead[1] - lead[0] > ORPHAN_LEAD_MAX or nxt[0] - lead[1] < ORPHAN_SEP:
            continue
        cut = (lead[1] + nxt[0]) / 2
        new_txt = v[2].split(None, 1)[1]
        echoes.append({"span": [round(v[0], 2), round(v[1], 2)], "cut": round(cut, 2),
                       "echo": vw[0], "text": new_txt})
        chosen[i + 1] = ((cut, v[1], new_txt), va)
    return chosen, echoes


def orphan_lead_cut(chosen, soft_sils, phrases, prober):
    """v6 孤兒 lead burst 修剪（dub-r01 r03 耳裁根因 #2）：單元 span 頭部有一段短促
    （<= ORPHAN_LEAD_MAX）、與主語音隔 >= ORPHAN_SEP 軟靜音的聲音，且其餘 burst 時長
    已足以承載全文（>= WORD_SEC*詞數）-> 咳嗽/清喉嚨嫌疑。word-ts 不可裁決（DTW 常把
    首詞拉伸蓋住咳嗽），行為探針裁決：切除後窗重轉錄 sim 不低於全窗 sim - CUT_TOL 才切
    （"Into skills." 的 lead burst 是真字 Into，切除後 sim 掉 -> 保留）。
    回傳 (chosen, cuts_report)。"""
    cuts = []
    if not (phrases and prober and soft_sils):
        return chosen, cuts
    out = []
    for u, anc in chosen:
        lo, hi, txt = u
        if anc is not None:
            words = len(norm(txt).split())
            bs = sound_regions(lo, hi, soft_sils)
            if len(bs) >= 2:
                lead, nxt = bs[0], bs[1]
                sep = nxt[0] - lead[1]
                rem = sum(b - a for a, b in bs[1:])
                if (lead[1] - lead[0] <= ORPHAN_LEAD_MAX and sep >= ORPHAN_SEP
                        and rem >= WORD_SEC * words):
                    cut = (lead[1] + nxt[0]) / 2
                    phrase = phrases[anc][0]
                    # 全字串 ratio（禁 partial——截斷文字 partial 仍滿分，會誤放行真字切除）
                    s_full = fuzz.ratio(num_norm(prober(lo, hi)), num_norm(phrase)) / 100.0
                    t_cut = prober(cut, hi)
                    s_cut = fuzz.ratio(num_norm(t_cut), num_norm(phrase)) / 100.0
                    if t_cut.strip() and s_cut >= s_full - CUT_TOL:
                        cuts.append({"span": [round(lo, 2), round(hi, 2)],
                                     "cut": round(cut, 2), "text": txt,
                                     "sim_full": round(s_full, 3), "sim_cut": round(s_cut, 3)})
                        u = (cut, hi, txt)
        out.append((u, anc))
    return out, cuts


def rekey_maps_for(chosen, speech_map, ext_map):
    """v6 span 變動後 maps 一致性：echo/lead-cut 只縮 span 頭，speech/ext 界 clamp 進新 span。
    以舊 key 前綴匹配 rekey（同 hi、新 lo >= 舊 lo）。"""
    spans = {(u[0], u[1]) for u, _ in chosen}
    for m in (speech_map, ext_map):
        for old in [k for k in m if k not in spans]:
            hit = next((s for s in spans if abs(s[1] - old[1]) < 1e-6 and s[0] >= old[0] - 1e-6
                        and s not in m), None)
            if hit:
                a, b = m.pop(old)
                m[hit] = (max(a, hit[0]), min(b, hit[1]))


def choose_take(cluster, phrases):
    """簇內選 take（共用核心 takecore.choose_take；護欄改選對 script 短語 sim 最高者）。"""
    return _tc.choose_take(cluster, lambda t: best_phrase_sim(t, phrases), norm)


def compute_splice_plan(segs, total_duration):
    """存活段（依原時序）-> 拼接窗清單 [(pad_start, pad_end, text)]：每段前後 ±SPLICE_PAD，
    夾在與鄰段邊界的中點內（保證不重疊、不越檔界）。"""
    plan = []
    n = len(segs)
    for idx, (s, e, t) in enumerate(segs):
        lo_bound, hi_bound = 0.0, total_duration
        if idx > 0:
            prev_e = segs[idx - 1][1]
            lo_bound = (prev_e + s) / 2
        if idx < n - 1:
            next_s = segs[idx + 1][0]
            hi_bound = (e + next_s) / 2
        pa = max(s - SPLICE_PAD, lo_bound, 0.0)
        pb = min(e + SPLICE_PAD, hi_bound, total_duration)
        plan.append((pa, pb, t))
    return plan


def build_splice_cmd(audio, plan, out):
    """ffmpeg filter_complex：每段 atrim + afade(in/out SPLICE_FADE) -> concat -> aac 輸出。"""
    fc, labels = [], []
    for i, (a, b, _) in enumerate(plan):
        dur = b - a
        fade_out_st = max(dur - SPLICE_FADE, 0.0)
        fc.append(f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,"
                   f"afade=t=in:st=0:d={SPLICE_FADE},afade=t=out:st={fade_out_st}:d={SPLICE_FADE}[a{i}]")
        labels.append(f"[a{i}]")
    fc.append("".join(labels) + f"concat=n={len(plan)}:v=0:a=1[aout]")
    return ["ffmpeg", "-y", "-i", audio, "-filter_complex", ";".join(fc),
            "-map", "[aout]", "-c:a", "aac", out]
