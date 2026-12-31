#!/usr/bin/env python3
"""dub_map 錨定聚簇／幻覺棄置／合併救回／修邊／拼接計畫（SizeLaw 拆檔 I45，自 dub_map.py 逐字搬出）。"""
import re

from rapidfuzz import fuzz

from dub_map_consts import (
    CLUSTER_TH,
    COVER_TH,
    DUR_EXCESS,
    MERGE_GAP,
    PARTIAL_TH,
    PAUSE_BLOCK,
    PAUSE_PHRASE,
    PHRASE_ANCHOR_TH,
    RESCUE_TH,
    SPLICE_FADE,
    TRIM_MIN,
)
from dub_map_consts import _tc


def norm(s):
    """轉呼叫入口 dub_map.norm（保留 reshoot 對 dub_map.norm 的暫時補丁語意）。"""
    import dub_map
    return dub_map.norm(s)


def dp_align(*args, **kwargs):
    """轉呼叫入口 dub_map.dp_align（同上，補丁相容）。"""
    import dub_map
    return dub_map.dp_align(*args, **kwargs)


def _int_words(n):
    """0-9999 整數 -> 英文詞（num_norm 專用，無外部依賴）。如 300 -> "three hundred"、
    3520 -> "three thousand five hundred twenty"。"""
    ones = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
            "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
            "seventeen", "eighteen", "nineteen"]
    tens = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
    if n < 20:
        return ones[n]
    if n < 100:
        return tens[n // 10] + (" " + ones[n % 10] if n % 10 else "")
    if n < 1000:
        return ones[n // 100] + " hundred" + (" " + _int_words(n % 100) if n % 100 else "")
    return _int_words(n // 1000) + " thousand" + (" " + _int_words(n % 1000) if n % 1000 else "")


def num_norm(text):
    """v3.1c 裁決 #3 distill 專用 anchor 正規化：先跑現有 norm，再把每個獨立整數 token
    （0-9999）展開為英文詞（ASR "300" vs 稿 "three hundred" 詞形統一，錨定不再失敗）。
    僅用於錨定與 choose_take 的 sim 計算（best_phrase_match/best_phrase_sim/聚簇 join），
    不碰全域 norm（build/pickup Gate 行為零變，禁改區）。稿與 ASR 兩側都過本函式。"""
    words = []
    for w in norm(text).split():
        if w.isdigit() and len(w) <= 4:
            words.append(_int_words(int(w)))
        else:
            words.append(w)
    return " ".join(words)


def best_phrase_match(text, phrases):
    """v3 裁決 #3：text 對 script 短語最佳匹配 -> (phrase_index or None, sim)。
    sim >= PHRASE_ANCHOR_TH 才算錨定（index 非 None），否則 index=None。
    v3.1c：sim 以 num_norm 計（數字詞形統一）。"""
    if not phrases:
        return None, 0.0
    nt = num_norm(text)
    best_i, best_s = 0, -1.0
    for i, (p, _) in enumerate(phrases):
        s = fuzz.ratio(nt, num_norm(p)) / 100.0
        if s > best_s:
            best_i, best_s = i, s
    return (best_i if best_s >= PHRASE_ANCHOR_TH else None), best_s


def cluster_by_anchor(units, anchors, phrases=None):
    """v3 裁決 #3 聚簇（script-anchored 主鍵）+ v3.1c 雙鎖：相鄰 unit 錨定同一 phrase index
    **且**（fuzz.ratio >= CLUSTER_TH*100 或 fuzz.partial_ratio >= PARTIAL_TH）才同簇——
    partial_ratio 保部分 take（"Here's my cursor." ⊂ "Here's my cursor sidebar."）；
    純錨定相同但文字不覆蓋者不再誤聚（防多短語塊誤殺）。文字比較用 num_norm。
    任一未錨定 -> fallback 現行 pairwise CLUSTER_TH 簇尾相似邏輯（不變）。

    v5 第三鎖（重唸抑制訊號，需傳 phrases）：同錨、文字雙鎖失敗、但新單元藏語音嫌疑
    （DUR_EXCESS）且 concat 對錨短語 sim 優於簇尾單獨 sim -> 仍同簇並標 dur_join
    （"Here's my cursor"[take1] + "sidebar."[實為 take2 全句、whisper 重唸抑制只吐尾詞]）。
    此類簇 choose 取最大 span take（時間軸完整度優先於文字）。
    回傳 [{"units": [...], "anchor": phrase_index or None, "dur_join": bool}]。"""
    clusters = []
    for u, anc in zip(units, anchors):
        if clusters:
            c = clusters[-1]
            tail_t = c["units"][-1][2]
            dur_join = False
            if anc is not None and c["anchor"] is not None:
                a, b = num_norm(tail_t), num_norm(u[2])
                join = anc == c["anchor"] and (
                    fuzz.ratio(a, b) >= CLUSTER_TH * 100
                    or fuzz.partial_ratio(a, b) >= PARTIAL_TH)
                if not join and anc == c["anchor"] and phrases and duration_excess(u) >= DUR_EXCESS:
                    ph = num_norm(phrases[anc][0])
                    cat_sim = fuzz.ratio(num_norm(f"{tail_t} {u[2]}"), ph)
                    join = dur_join = cat_sim > fuzz.ratio(num_norm(tail_t), ph)
            else:
                join = fuzz.ratio(norm(tail_t), norm(u[2])) >= CLUSTER_TH * 100
            if join:
                c["units"].append(u)
                c["dur_join"] = c.get("dur_join", False) or dur_join
                if c["anchor"] is None:
                    c["anchor"] = anc
                continue
        clusters.append({"units": [u], "anchor": anc, "dur_join": False})
    return clusters


def drop_hallucinations(units, anchors, phrases):
    """v3.1c 裁決 #4b 幻覺棄置（v3.1d main 熱修）：unanchored 且 num_norm 後 best_phrase_sim
    < HALLUC_TH 且對全稿 partial_ratio < PARTIAL_TH -> 棄置（whisper 呼吸幻覺如 "Thank you."）。
    260712 熱修：移除鄰居 pairwise 背書條件——連續幻覺 run 會互相擔保而全數存活（第五輪
    smoke 實證洪水）；照稿錄音場景對稿無錨即 junk，partial_ratio 保護合法短句（"Copy." ⊂
    "Select all copy"）。回傳 (存活 units, 存活 anchors, junk_records reason="no-anchor")。"""
    keep_u, keep_a, junk = [], [], []
    for u, anc in zip(units, anchors):
        if anc is None:
            # v3.1d 二次熱修：真稿含 "Let me show you" 之類短語，ratio("thank you", ...)=50
            # 遠高於 HALLUC_TH——低閾值救不了。照稿錄音場景：未錨定（<PHRASE_ANCHOR_TH）
            # 且 partial<PARTIAL_TH 即 junk（安全網=未覆蓋短語報告，人審裁決）。
            nt = num_norm(u[2])
            partial_ok = bool(phrases) and max(
                fuzz.partial_ratio(nt, num_norm(p)) for p, _ in phrases) >= PARTIAL_TH
            if not partial_ok:
                junk.append({"span": [round(u[0], 2), round(u[1], 2)],
                             "context": u[2], "reason": "no-anchor"})
                continue
        keep_u.append(u)
        keep_a.append(anc)
    return keep_u, keep_a, junk


def plan_splice_pauses(chosen, speech_map, phrases):
    """v3 裁決 #4 分級停頓拼接計畫：chosen=[(unit, anchor)]。單元間總靜音
    =前 chunk 尾 margin+補墊+後 chunk 頭 margin，至少 PAUSE_PHRASE（相鄰單元錨定同一 block）
    / PAUSE_BLOCK（錨定 block 變換或任一未錨定）；margins 不足才補墊。
    回傳 (plan=[(lo, hi, pad_after, text)], pauses_padded)。"""
    plan, padded = [], 0
    for i, (u, anc) in enumerate(chosen):
        lo, hi, text = u
        pad = 0.0
        if i + 1 < len(chosen):
            nu, nanc = chosen[i + 1]
            s_e = speech_map.get((lo, hi), (lo, hi))
            n_s = speech_map.get((nu[0], nu[1]), (nu[0], nu[1]))
            tail_m = max(0.0, hi - s_e[1])
            head_m = max(0.0, n_s[0] - nu[0])
            same_block = (anc is not None and nanc is not None
                          and phrases[anc][1] == phrases[nanc][1])
            required = PAUSE_PHRASE if same_block else PAUSE_BLOCK
            pad = max(0.0, round(required - (tail_m + head_m), 3))
            if pad > 0:
                padded += 1
        plan.append((lo, hi, pad, text))
    return plan, padded


def build_splice_cmd_v3(audio, plan, out):
    """v3 拼接：每段 atrim + afade(in/out SPLICE_FADE)，停頓不足段尾以 apad 補墊 digital
    silence -> concat -> aac 輸出。plan=[(a, b, pad_after, text)]。"""
    fc, labels = [], []
    for i, (a, b, pad, _) in enumerate(plan):
        dur = b - a
        fade_out_st = max(dur - SPLICE_FADE, 0.0)
        chain = (f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,"
                 f"afade=t=in:st=0:d={SPLICE_FADE},afade=t=out:st={fade_out_st}:d={SPLICE_FADE}")
        if pad > 0:
            chain += f",apad=pad_dur={pad}"
        fc.append(chain + f"[a{i}]")
        labels.append(f"[a{i}]")
    fc.append("".join(labels) + f"concat=n={len(plan)}:v=0:a=1[aout]")
    return ["ffmpeg", "-y", "-i", audio, "-filter_complex", ";".join(fc),
            "-map", "[aout]", "-c:a", "aac", out]


def ghost_filter(segs):
    """幻覺鬼段過濾（共用核心 takecore.ghost_filter；norm 取本模組全域，zh 補丁仍生效）。"""
    return _tc.ghost_filter(segs, norm)


def cluster_segs(segs):
    """重唸簇聚類（共用核心 takecore.cluster_segs，閾值 CLUSTER_TH）。"""
    return _tc.cluster_segs(segs, norm, CLUSTER_TH)


def extract_phrases(blocks):
    """script 短語=各 block en 文字按標點切（v3.1c 裁決 #4a：逗號不切數字內——
    "3,520" 不再被炸成 "3 / 520"；只有兩側都是數字才不切，2020, then 照切），
    少於 2 詞的短語併入鄰居。回傳 [(phrase, block_id)] 映射。"""
    phrases = []
    for b in blocks:
        parts = [p.strip() for p in re.split(r"(?<!\d),|,(?!\d)|[.?!;:—…]", b["en"]) if p.strip()]
        merged = []
        for p in parts:
            if len(p.split()) < 2 and merged:
                merged[-1] = merged[-1] + " " + p
            else:
                merged.append(p)
        final, i = [], 0
        while i < len(merged):
            cur = merged[i]
            if len(cur.split()) < 2 and i + 1 < len(merged):
                final.append((cur + " " + merged[i + 1]).strip())
                i += 2
            else:
                final.append(cur)
                i += 1
        for p in final:
            if p:
                phrases.append((p, b["id"]))
    return phrases


def best_phrase_sim(text, phrases):
    """text 對所有 script 短語的最高相似度（0-1）。v3.1c：以 num_norm 計（數字詞形統一；
    僅錨定/choose_take 域，不碰全域 norm）。"""
    if not phrases:
        return 0.0
    nt = num_norm(text)
    return max(fuzz.ratio(nt, num_norm(p)) for p, _ in phrases) / 100.0


def coverage_uncovered(clean_list, phrases):
    """v5 #5 覆蓋誠實線：dp_align run 缺席，或 run 存在但相似度 < COVER_TH，皆列未覆蓋
    （DP floor 0.25 曾把消失的 "And it often misses" 用一個 "And" 殘字判為已覆蓋，安全網失效）。
    回傳 [(phrase, block_id)]。"""
    runs = dp_align(clean_list, [p for p, _ in phrases])
    uncovered = []
    for pi, run in enumerate(runs):
        if run is None:
            uncovered.append(phrases[pi])
            continue
        i, j = run
        text = " ".join(t for _, _, t in clean_list[i:j])
        if fuzz.ratio(num_norm(text), num_norm(phrases[pi][0])) / 100.0 < COVER_TH:
            uncovered.append(phrases[pi])
    return uncovered


def expected_dur(text):
    """v5 期望時長模型（共用核心 takecore.expected_dur，en 詞數）。"""
    return _tc.expected_dur(text, norm, "en")


def duration_excess(unit):
    """unit=(lo, hi, text) -> span / 期望時長 倍數。>= DUR_EXCESS 即藏語音嫌疑（takecore 時間軸訊號）。"""
    return _tc.duration_excess(unit, norm, "en")


def order_window(anchors, i, j, nphr):
    """v5 順序窗：unit i..j（含）的候選短語窗 = (前一個錨定單元的錨, 後一個錨定單元的錨)。
    照稿錄音短語序與時間序同構，unanchored 單元的真身只可能落在此窗內——
    全稿最佳匹配會被遠處相似短語劫持（"the alpha misses" 全稿最佳=There it is）。"""
    pa = next((anchors[k] for k in range(i - 1, -1, -1) if anchors[k] is not None), None)
    na = next((anchors[k] for k in range(j + 1, len(anchors)) if anchors[k] is not None), None)
    lo = 0 if pa is None else pa
    hi = nphr - 1 if na is None else na
    return (min(lo, hi), max(lo, hi))


def windowed_best(text, phrases, lo, hi):
    """順序窗內最佳短語 -> (phrase_index, sim)。sim 以 num_norm 計。"""
    nt = num_norm(text)
    best_i, best_s = None, 0.0
    for pi in range(lo, hi + 1):
        s = fuzz.ratio(nt, num_norm(phrases[pi][0])) / 100.0
        if s > best_s:
            best_i, best_s = pi, s
    return best_i, best_s


def merge_adjacent_fragments(units, anchors, phrases, ext_map=None, speech_map=None):
    """v5 相鄰破碎單元合併："Send"+"query." 各自錨不上、concat 後在順序窗內錨得上 -> 合併。
    條件：時間 gap <= MERGE_GAP、至少一側 unanchored、雙方皆無藏語音嫌疑（DUR_EXCESS 判準，
    藏語音單元合併會把重唸音頻黏回輸出，交給 dur-excess 聚簇處理）、concat 窗內 sim >= RESCUE_TH
    且嚴格優於兩側各自最佳。ext_map/speech_map（若給）就地 rekey 合併鍵。
    回傳 (units, anchors, merges_report)。"""
    if not phrases:
        return units, anchors, []
    units, anchors, merges = list(units), list(anchors), []
    i = 0
    while i < len(units) - 1:
        u, v = units[i], units[i + 1]
        if ((anchors[i] is None or anchors[i + 1] is None)
                and v[0] - u[1] <= MERGE_GAP
                and duration_excess(u) < DUR_EXCESS and duration_excess(v) < DUR_EXCESS):
            wlo, whi = order_window(anchors, i, i + 1, len(phrases))
            cat = f"{u[2]} {v[2]}".strip()
            pi, cs = windowed_best(cat, phrases, wlo, whi)
            own = max(windowed_best(u[2], phrases, wlo, whi)[1],
                      windowed_best(v[2], phrases, wlo, whi)[1],
                      best_phrase_sim(u[2], phrases) if anchors[i] is not None else 0.0,
                      best_phrase_sim(v[2], phrases) if anchors[i + 1] is not None else 0.0)
            if pi is not None and cs >= RESCUE_TH and cs > own:
                merged = (u[0], v[1], cat)
                merges.append({"span": [round(u[0], 2), round(v[1], 2)], "text": cat,
                               "phrase": phrases[pi][0], "sim": round(cs, 3)})
                for m in (ext_map, speech_map):
                    if m is None:
                        continue
                    ku, kv = m.pop((u[0], u[1]), None), m.pop((v[0], v[1]), None)
                    pair = [x for x in (ku, kv) if x]
                    if pair:
                        m[(u[0], v[1])] = (min(a for a, _ in pair), max(b for _, b in pair))
                units[i:i + 2] = [merged]
                anchors[i:i + 2] = [pi]
                continue  # 合併後同位再試（鏈式碎片）
        i += 1
    return units, anchors, merges


def rescue_unanchored(units, anchors, phrases):
    """v5 順序窗救回：unanchored 單元（誤聽句如 "the alpha misses"）在順序窗內
    sim >= RESCUE_TH -> 賦錨救回（不再被幻覺棄置誤殺整句）。回傳 (anchors, rescued_report)。"""
    if not phrases:
        return anchors, []
    anchors, rescued = list(anchors), []
    for i, u in enumerate(units):
        if anchors[i] is not None:
            continue
        wlo, whi = order_window(anchors, i, i, len(phrases))
        pi, s = windowed_best(u[2], phrases, wlo, whi)
        if pi is not None and s >= RESCUE_TH:
            anchors[i] = pi
            rescued.append({"span": [round(u[0], 2), round(u[1], 2)], "text": u[2],
                            "phrase": phrases[pi][0], "sim": round(s, 3)})
    return anchors, rescued


def supersede_dedup(units, anchors, phrases):
    """v5 取代裁決：仍 unanchored 且藏語音嫌疑（DUR_EXCESS）的存活單元（"And" 佔 2.8s=
    第二遍 Seconds per query 的殘文），其順序窗最佳短語已被他處錨定單元以更高 sim 認領、
    且兩者時間上不相鄰（> MERGE_GAP，相鄰=互補碎片不殺）-> junk reason="superseded"。
    無藏語音嫌疑的短單元（"Copy."）不受影響。回傳 (units, anchors, junk_records)。"""
    if not phrases:
        return units, anchors, []
    sims = [best_phrase_sim(u[2], phrases) for u in units]
    keep_u, keep_a, junk = [], [], []
    for i, (u, anc) in enumerate(zip(units, anchors)):
        if anc is None and duration_excess(u) >= DUR_EXCESS:
            wlo, whi = order_window(anchors, i, i, len(phrases))
            pi, s = windowed_best(u[2], phrases, wlo, whi)
            claimed = any(anchors[j] == pi and sims[j] > s
                          and (units[j][0] - u[1] > MERGE_GAP or u[0] - units[j][1] > MERGE_GAP)
                          for j in range(len(units)) if j != i and pi is not None)
            if claimed:
                junk.append({"span": [round(u[0], 2), round(u[1], 2)],
                             "context": u[2], "reason": "superseded"})
                continue
        keep_u.append(u)
        keep_a.append(anc)
    return keep_u, keep_a, junk


def trim_to_extent(chosen, ext_map, speech_map, soft_sils):
    """v5 靜音錨定修邊：選定單元的 head/tail 無詞區（chunk 界到詞界）>= TRIM_MIN 且區內
    存在軟閾值靜音 -> 切在靜音重疊區中點（能量域驗證，不裸信 word-ts——DTW 拉伸詞不受害，
    因拉伸只會縮小無詞區=少修）。修掉黏在 chunk 頭尾的死寂/咳嗽/未轉錄殘語音。
    回傳 (new_chosen, trims_report)；speech_map 就地 rekey。"""
    if not soft_sils:
        return chosen, []
    out, trims = [], []
    for u, anc in chosen:
        lo, hi, text = u
        ext = ext_map.get((lo, hi))
        if not ext:
            out.append((u, anc))
            continue
        ws, we = ext
        new_lo, new_hi = lo, hi
        if ws - lo >= TRIM_MIN:
            cands = [(max(a, lo), min(b, ws)) for a, b in soft_sils if b > lo and a < ws]
            cands = [(a, b) for a, b in cands if b - a >= 0.1]
            if cands:
                a, b = cands[-1]  # 最貼近詞界的靜音
                new_lo = min(max(lo, (a + b) / 2), ws - 0.05)
        if hi - we >= TRIM_MIN:
            cands = [(max(a, we), min(b, hi)) for a, b in soft_sils if b > we and a < hi]
            cands = [(a, b) for a, b in cands if b - a >= 0.1]
            if cands:
                a, b = cands[0]
                new_hi = max(min(hi, (a + b) / 2), we + 0.05)
        if new_lo - lo > 1e-6 or hi - new_hi > 1e-6:
            s, e = speech_map.pop((lo, hi), (lo, hi))
            s, e = max(s, new_lo), min(e, new_hi)
            speech_map[(new_lo, new_hi)] = (s, e)
            trims.append({"span": [round(lo, 2), round(hi, 2)],
                          "trimmed": [round(new_lo, 2), round(new_hi, 2)], "text": text})
            u = (new_lo, new_hi, text)
        out.append((u, anc))
    return out, trims
