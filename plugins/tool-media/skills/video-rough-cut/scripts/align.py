#!/usr/bin/env python3
"""video-rough-cut Step 2.5: script-anchored 三帶對齊 — segs.json 文字欄就地校正.

Usage: align.py <segs.json> <script_zh.txt>

以稿句子句（clause）為錨，逐段模糊比對（數字/標點歸一後計分）：
  hit（≥88）  → 直接採稿文（text=稿句、asr=原 ASR 保留）
  near（60-87）→ 不改字，附 ref 稿句供人裁（diff 顯示於 review.html）
  off（<60）  → 判定稿外（ad-lib），人自行潤字
  na（<4字）  → 過短不評

segs.json = 本片逐字稿唯一 SSOT（單一寫入路徑：本 align pass + FIX 審核碼回寫）。
"""
import json
import re
import sys

from rapidfuzz import fuzz

HIT, NEAR, MIN_LEN = 88, 60, 4

CN_NUM = [("一千五百", "1500"), ("三千多", "3000多"), ("零點一五", "0.15"),
          ("二十", "20"), ("三十", "30"), ("翻倍", "翻倍")]


def norm(s):
    s = re.sub(r"[^\w]", "", s)
    for a, b in CN_NUM:
        s = s.replace(a, b)
    return s.lower()


def main():
    segs_path, script_path = sys.argv[1], sys.argv[2]
    data = json.load(open(segs_path, encoding="utf-8"))

    text = open(script_path, encoding="utf-8").read()
    clauses = [c.strip() for c in re.split(r"[，。：；！？——、…\n]+", text) if len(c.strip()) >= 2]
    # 子句 + 相鄰子句 bigram（涵蓋一段橫跨兩子句的情形）
    candidates = clauses + [f"{a}，{b}" for a, b in zip(clauses, clauses[1:])]
    cand_norm = [norm(c) for c in candidates]

    stats = {"hit": 0, "near": 0, "off": 0, "na": 0}
    for s in data["segs"]:
        t = s["text"]
        if len(norm(t)) < MIN_LEN:
            s["align"] = {"band": "na"}
            stats["na"] += 1
            continue
        nt = norm(t)
        best_score, best_i = 0, -1
        for i, nc in enumerate(cand_norm):
            sc = fuzz.ratio(nt, nc)
            if sc > best_score:
                best_score, best_i = sc, i
        if best_score >= HIT:
            band = "hit"
            adopted = candidates[best_i]
            if adopted != t:
                s["asr"] = t
                s["text"] = adopted
            s["align"] = {"band": band, "score": round(best_score), "ref": adopted}
        elif best_score >= NEAR:
            band = "near"
            s["align"] = {"band": band, "score": round(best_score), "ref": candidates[best_i]}
        else:
            band = "off"
            s["align"] = {"band": band, "score": round(best_score)}
        stats[band] += 1

    json.dump(data, open(segs_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[align] clauses={len(clauses)} segs={len(data['segs'])} "
          f"hit={stats['hit']} near={stats['near']} off={stats['off']} na={stats['na']} -> {segs_path}")


if __name__ == "__main__":
    main()
