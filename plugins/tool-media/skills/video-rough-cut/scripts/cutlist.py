#!/usr/bin/env python3
"""video-rough-cut Step 1-2: transcribe raw -> segs.json + cut list CSV (marker/silence/filler/retake).

Usage: cutlist.py <raw_media> <out.csv> [--model large-v3-turbo]
       cutlist.py --from-segs <segs.json> <out.csv>   # 迭代免重轉錄
CSV columns: start,end,reason,confidence,preview_text,keep  (keep=1 to veto a cut)
繁體律: 轉錄輸出一律 OpenCC s2twp 轉繁（台灣用語），嚴禁簡體出檔。
MarkerLaw: 疊詞口令{zh「重來重來」, en "cut cut"}孤立成段=顯式廢棄信號（主軸）；
           廢棄範圍=重講錨定（marker 後首句往前找最相似起點）→ fallback >1.5s 停頓邊界+低 confidence。
Outputs alongside CSV: {base}.segs.json（逐段時間軸，review.py 消費、迭代免重轉錄）+ {base}.pace.txt。
"""
import csv
import json
import os
import re
import sys

from rapidfuzz import fuzz

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FILLERS = {"嗯", "啊", "呃", "欸", "那個", "就是說", "然後就是"}
SIL_TH, SIL_EDGE, RETAKE_TH = 1.5, 0.8, 75
# retake 全域比對（無窗口上限）：整段重錄的 take 常隔數十段，窗口制必漏（260705 實測）
# V4: 相似度 retake 已降級為 backstop——顯式 marker 為主軸，marker 覆蓋段不入 retake 比對
PACE_LO, PACE_HI, PACE_MIN_DUR = 150, 220, 3.0  # 中文教學語速參考帶（字/分）；短於 3s 的段不評
MARKER_WORDS = ("重來", "cut")  # 疊詞制：≥2 連呼且孤立成段才算（嵌句中≠marker）
ANCHOR_TH, ANCHOR_NEAR_TIE, ANCHOR_MIN_LEN = 55, 5, 6


def is_marker(text):
    """疊詞 marker：去標點/空白後恰為 marker 詞 ≥2 次重複（單呼不算，嵌句不算）。"""
    t = re.sub(r"[\W_]+", "", text).lower()
    for w in MARKER_WORDS:
        n = len(w)
        if len(t) >= 2 * n and len(t) % n == 0 and t == w * (len(t) // n):
            return True
    return False


def marker_rows(segs):
    """MarkerLaw: marker 事件 -> (rows, covered_idx)。

    廢棄範圍 = [錨定起點, marker 尾]。錨定=marker 後首句（過短併下句湊 ≥ANCHOR_MIN_LEN 字）
    往前逐段比對取最高分；近似平手（差 ≤ANCHOR_NEAR_TIE）取最近者，避免誤錨到更早的合法重複。
    回看不跨越上一個 marker 事件。錨定失敗 -> fallback 停頓邊界（>SIL_TH）低 confidence；
    再失敗 -> 僅刪 marker 本身，留人審裁廢棄範圍。
    """
    idx = [i for i, (_, _, t) in enumerate(segs) if is_marker(t)]
    events, cur = [], []
    for i in idx:  # 連續 marker 段（ASR 把長串疊詞切成多段）合併為單一事件
        if cur and i == cur[-1] + 1:
            cur.append(i)
        else:
            if cur:
                events.append(cur)
            cur = [i]
    if cur:
        events.append(cur)

    rows, covered = [], set()
    prev_end = -1
    for ev in events:
        first, last = ev[0], ev[-1]
        m_end = segs[last][1]
        restart, j = "", last + 1
        while j < len(segs) and len(restart) < ANCHOR_MIN_LEN and not is_marker(segs[j][2]):
            restart += segs[j][2]
            j += 1
        anchor_i, best = None, 0
        if restart:
            cands = [(k, max(fuzz.ratio(restart, segs[k][2]), fuzz.partial_ratio(restart, segs[k][2])))
                     for k in range(prev_end + 1, first) if len(segs[k][2]) >= 4]
            if cands:
                best = max(s for _, s in cands)
                if best >= ANCHOR_TH:
                    anchor_i = max(k for k, s in cands if s >= best - ANCHOR_NEAR_TIE)
        if anchor_i is not None:
            a, conf = segs[anchor_i][0], round(best / 100, 2)
            note = f"「{segs[first][2][:8]}」錨定 seg{anchor_i+1}「{segs[anchor_i][2][:16]}」→ 廢棄至 marker 尾"
        else:
            gap_i = None
            for k in range(first, prev_end + 1, -1):
                if segs[k][0] - segs[k - 1][1] > SIL_TH:
                    gap_i = k
                    break
            if gap_i is not None:
                anchor_i, a, conf = gap_i, segs[gap_i][0], 0.4
                note = f"「{segs[first][2][:8]}」錨定失敗 → fallback 停頓邊界 seg{gap_i+1}（低信心，請人審）"
            else:
                anchor_i, a, conf = first, segs[first][0], 0.3
                note = f"「{segs[first][2][:8]}」錨定+停頓皆失敗 → 僅刪 marker，廢棄範圍請人工標"
        rows.append((a, m_end, "marker", conf, note))
        covered.update(range(anchor_i, last + 1))
        prev_end = last
    return rows, covered


def gen_rows(segs, duration):
    """cut list 候選生成（segs: [(start, end, text)]）——marker 主軸 + silence/filler + retake backstop。"""
    rows, covered = marker_rows(segs)
    # silence: gaps between voiced segments (+ leading/trailing edges)
    if segs and segs[0][0] > SIL_EDGE:
        rows.append((0.0, segs[0][0], "silence", 0.9, "<head>"))
    for (a1, b1, _), (a2, _, _) in zip(segs, segs[1:]):
        if a2 - b1 > SIL_TH:
            rows.append((b1, a2, "silence", 0.9, "<gap>"))
    if segs and duration - segs[-1][1] > SIL_EDGE:
        rows.append((segs[-1][1], duration, "silence", 0.9, "<tail>"))
    # filler: whole segment is a filler token
    for a, b, t in segs:
        if t.strip("，。,. ") in FILLERS:
            rows.append((a, b, "filler", 0.7, t))
    # retake backstop: 全段全域相似度比對, keep LAST occurrence -> cut the earlier one
    for i, (a, b, t) in enumerate(segs):
        if i in covered or len(t) < 6:
            continue
        for j in range(i + 1, len(segs)):
            if j in covered:
                continue
            score = fuzz.ratio(t, segs[j][2])
            if score >= RETAKE_TH:
                rows.append((a, b, "retake", score / 100,
                             f"seg{i+1}「{t[:20]}」≈seg{j+1}「{segs[j][2][:20]}」"))
                break
    rows.sort()
    return rows


def pace_report(segs, out_txt):
    """語速健檢（advisory only：提示不阻擋、不進 cut list）。"""
    lines, flagged = [], 0
    total_chars = total_dur = 0
    for i, (a, b, t) in enumerate(segs, 1):
        cjk = len(re.findall(r"[一-鿿]", t))
        en_words = len(re.findall(r"[A-Za-z0-9]+", t))
        chars = cjk + en_words * 2  # 英文詞以 2 字計，避免逐字母灌水
        dur = b - a
        total_chars += chars
        total_dur += dur
        if dur < PACE_MIN_DUR:
            continue
        pace = chars / dur * 60
        if pace > PACE_HI:
            flagged += 1
            lines.append(f"[偏快] 段{i} {a:.1f}-{b:.1f}s {pace:.0f}字/分（建議≤{PACE_HI}）"
                         f"→ 英文配音時長恐被拖累 | {t[:24]}")
        elif pace < PACE_LO:
            flagged += 1
            lines.append(f"[偏慢] 段{i} {a:.1f}-{b:.1f}s {pace:.0f}字/分（建議≥{PACE_LO}）| {t[:24]}")
    overall = total_chars / total_dur * 60 if total_dur else 0
    header = (f"語速健檢（參考帶 {PACE_LO}-{PACE_HI} 字/分；僅提示不阻擋）\n"
              f"全片平均 {overall:.0f} 字/分｜逐段異常 {flagged} 處\n")
    open(out_txt, "w", encoding="utf-8").write(header + "\n".join(lines) + "\n")
    print(f"[pace] avg={overall:.0f}字/分 flagged={flagged} -> {out_txt}")


def main():
    if "--from-segs" in sys.argv:  # 迭代/自測入口：吃既有 segs.json 免重轉錄
        i = sys.argv.index("--from-segs")
        segs_path, out = sys.argv[i + 1], sys.argv[i + 2]
        base = out[:-len(".cutlist.csv")] if out.endswith(".cutlist.csv") else out.rsplit(".", 1)[0]
        data = json.load(open(segs_path, encoding="utf-8"))
        segs = [(s["start"], s["end"], s["text"]) for s in data["segs"]]
        duration = data["duration"]
    else:
        from faster_whisper import WhisperModel
        from opencc import OpenCC
        from zhfmt import spacing  # SpacingLaw：CJK⟷半形英數補空格

        media, out = sys.argv[1], sys.argv[2]
        model_name = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else "large-v3-turbo"
        base = out[:-len(".cutlist.csv")] if out.endswith(".cutlist.csv") else out.rsplit(".", 1)[0]

        model = WhisperModel(model_name, device="cpu", compute_type="int8")
        segments, info = model.transcribe(media, language="zh", vad_filter=True, word_timestamps=True, beam_size=5)
        cc = OpenCC("s2twp")
        segs = [(s.start, s.end, spacing(cc.convert(s.text.strip()))) for s in segments]
        duration = info.duration

        with open(f"{base}.segs.json", "w", encoding="utf-8") as f:
            json.dump({"duration": duration,
                       "segs": [{"i": i + 1, "start": round(a, 2), "end": round(b, 2), "text": t}
                                for i, (a, b, t) in enumerate(segs)]}, f, ensure_ascii=False, indent=1)

    rows = gen_rows(segs, duration)
    pace_report(segs, f"{base}.pace.txt")

    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["start", "end", "reason", "confidence", "preview_text", "keep"])
        for r in rows:
            w.writerow([f"{r[0]:.2f}", f"{r[1]:.2f}", r[2], r[3], r[4], ""])
    cut_total = sum(r[1] - r[0] for r in rows)
    counts = {k: sum(1 for r in rows if r[2] == k) for k in ("marker", "silence", "filler", "retake")}
    print(f"[cutlist] segs={len(segs)} candidates={len(rows)} "
          f"(marker={counts['marker']} silence={counts['silence']} filler={counts['filler']} "
          f"retake={counts['retake']}) cut≈{cut_total:.1f}s/{duration:.1f}s -> {out}")


if __name__ == "__main__":
    main()
