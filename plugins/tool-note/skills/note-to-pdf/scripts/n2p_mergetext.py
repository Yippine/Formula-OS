#!/usr/bin/env python3
"""261104 併入文字附件（n2p_attach --merge 用；自 n2p_attach 拆出以守 size 棘輪）。
SepGuardLaw：併入 md 內獨立一行 --- 改成 ***（--- 是問答分段符，原樣併入會把命盤切成假輪次）；圍欄內不動。
AssetRebaseLaw：併入 md 內相對圖片路徑依「來源 md 目錄 → 目標 md 目錄」改寫（命盤一頁式圖 SVG 跨容器仍可顯示）。"""
import os, re


def split_fm(raw):
    if raw and raw[0].strip() == '---':
        end = next((i for i in range(1, len(raw)) if raw[i].strip() == '---'), None)
        if end is not None:
            return raw[1:end], raw[end + 1:], end + 1
    return [], raw, 0


def strip_text_fm(lines):
    _, body, _ = split_fm(lines)
    while body and not body[0].strip(): body.pop(0)
    while body and not body[-1].strip(): body.pop()
    return body


IMG_REL = re.compile(r'(!\[[^\]]*\]\()(<?)([^)>\s]+)(>?\))')


def merge_text(src, md):
    """261104 SepGuardLaw＋AssetRebaseLaw：讀來源 md／txt → 可併入的行（剝 frontmatter、--- → ***、相對圖片路徑改寫到目標 md 目錄）。"""
    body = strip_text_fm(open(src, encoding='utf-8').read().replace('\r\n', '\n').split('\n'))
    sd, td = os.path.dirname(os.path.abspath(src)), os.path.dirname(os.path.abspath(md))

    def rebase(m):
        p = m.group(3)
        if re.match(r'^(?:[a-z]+:|/)', p): return m.group(0)
        return m.group(1) + '<' + os.path.relpath(os.path.normpath(os.path.join(sd, p)), td) + '>)'
    out, fence = [], False
    for x in body:
        if x.count('```') % 2: fence = not fence
        out.append('***' if not fence and x.strip() == '---' else IMG_REL.sub(rebase, x))
    return out
