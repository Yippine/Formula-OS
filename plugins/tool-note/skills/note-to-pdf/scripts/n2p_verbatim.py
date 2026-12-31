#!/usr/bin/env python3
"""261125 VerbatimBlockLaw＋TransposeG1Law（自 n2p_common 拆出以守 size 棘輪）。

VerbatimBlockLaw：使用者附件逐字併入的區塊以兩行標記圈起——
  <!-- n2p:verbatim {檔名} -->
  …附件原文（逐字，含空格、錯字）…
  <!-- /n2p:verbatim -->
區塊內 ⇒ 不進 Scan targets（不補標點／不分段／不 reflow／不做版面改寫候選）、不進錯字掃描與 TypoAuto、WriteBack 不套 L7 排版與錯字表；
標記行本身不顯示（view／build 皆略過），G1 照常逐字比對區塊內容。未閉合 ⇒ 延伸到檔尾。
TransposeG1Law：pocket MatrixFitLaw 把短格矩陣轉置成 table.tr（欄變列）；G1 比對前把渲染表轉回原列序，逐格內容仍須一字不差（不放寬）。"""
import re

OPEN = re.compile(r'^\s*<!--\s*n2p:verbatim\b(.*?)-->\s*$')
CLOSE = re.compile(r'^\s*<!--\s*/n2p:verbatim\s*-->\s*$')


def is_marker(s):
    return bool(OPEN.match(s or '') or CLOSE.match(s or ''))


def verbatim_lines(L):
    """→ 區塊內（含標記行）的 1-based 行號集合。"""
    out, on = set(), False
    for k, x in enumerate(L):
        if not on and OPEN.match(x):
            on = True
        if on:
            out.add(k + 1)
            if CLOSE.match(x):
                on = False
    return out


def mask_lines(L):
    """把區塊內的行清空（行數不變）：Scan 不列加工單元；錯字掃描／TypoAuto 只看可改區。"""
    vb = verbatim_lines(L)
    return ['' if k + 1 in vb else x for k, x in enumerate(L)]


def mask_body(body):
    return '\n'.join(mask_lines(body.split('\n')))


def wrap(name, lines):
    """n2p_attach --merge 文字附件：附件名一行（與 pdf 只標檔名同格式）＋標記圈住的逐字內容。"""
    return [f'📎 附件：{name}', '', f'<!-- n2p:verbatim {name} -->'] + list(lines) + ['<!-- /n2p:verbatim -->']


def untranspose(soup):
    """TransposeG1Law：table.tr（MatrixFitLaw 轉置表）→ 依原 md 列序輸出的純文字，就地取代。"""
    for t in soup.select('table.tr'):
        rows = [[c.get_text() for c in tr.find_all(['th', 'td'])] for tr in t.find_all('tr')]
        n = max((len(r) for r in rows), default=0)
        rows = [r + [''] * (n - len(r)) for r in rows]
        t.replace_with('\n'.join(''.join(col) for col in zip(*rows)))
