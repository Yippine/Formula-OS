#!/usr/bin/env python3
"""Merge en.srt (master timeline) + zh -> bilingual.srt (EN line / ZH line per cue).

Usage:
  bilingual_merge.py <en.srt> <zh.srt> <out.srt>            # 同時間軸（成片重定時後的 zh srt）
  bilingual_merge.py <en.srt> --paired <zh.txt> <out.srt>   # 異時間軸：zh.txt 每行對應一個 en cue（LLM 產出）

zh/en 為獨立錄音時（時間軸不同）必須用 --paired；時間重疊模式僅適用同一成片時間軸。
"""
import re
import sys


def parse(path):
    cues = []
    blocks = re.split(r"\n\s*\n", open(path, encoding="utf-8").read().strip())
    for b in blocks:
        ls = b.strip().splitlines()
        if len(ls) < 3:
            continue
        m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+) --> (\d+):(\d+):(\d+)[,.](\d+)", ls[1])
        g = [int(x) for x in m.groups()]
        start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        cues.append([start, end, " ".join(ls[2:])])
    return cues


def fmt(t):
    s, ms = divmod(round(t * 1000), 1000)     # 先四捨五入成毫秒再拆，免得 2.3 變成 2,299
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d},{ms:03d}"


def main():
    en = sys.argv[1]
    en_cues = parse(en)
    if sys.argv[2] == "--paired":
        zh_lines = [l.rstrip("\n") for l in open(sys.argv[3], encoding="utf-8")]
        out = sys.argv[4]
        if len(zh_lines) != len(en_cues):
            sys.exit(f"[error] paired lines={len(zh_lines)} != en cues={len(en_cues)}")
        pairs = zh_lines
    else:
        zh_cues, out = parse(sys.argv[2]), sys.argv[3]
        pairs = ["".join(z[2] for z in zh_cues
                         if min(b, z[1]) - max(a, z[0]) > (z[1] - z[0]) * 0.5) or "—"
                 for a, b, _ in en_cues]
    lines = [f"{n}\n{fmt(a)} --> {fmt(b)}\n{t}\n{zh}\n"
             for n, ((a, b, t), zh) in enumerate(zip(en_cues, pairs), 1)]
    open(out, "w", encoding="utf-8").write("\n".join(lines))
    print(f"[bilingual] en={len(en_cues)} -> {out}")


if __name__ == "__main__":
    main()
