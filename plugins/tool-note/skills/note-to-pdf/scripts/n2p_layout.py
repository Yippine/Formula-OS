#!/usr/bin/env python3
"""261104 版面補強（n2p_build 匯入；自 n2p_build 拆出以守 size 棘輪）。
AsciiFitLaw：二維 ASCII 圖整塊 pre.ascii.fitw，量寬後等比縮字（下限 8px＝6pt）。
TokenArrayLaw：連續 ≥2 行字陣（「時 日 月 年」）→ table.tbl.grid。
WidowFixLaw／FigCapLaw：出檔後自查「殘句獨佔頁」與「圖說落到次頁頂」，修該段（break-inside: avoid）／該圖（縮高＝圖說高＋10px）後重出，≤2 次。"""
import html, re
from n2p_common import token_array, ascii_blocks


def ascii_lines(L):
    return {k + 1 for a, b in ascii_blocks(L) for k in range(a, b)}

ASCII_FIT_JS = '''() => document.querySelectorAll('pre.ascii.fitw').forEach(p => {
    const fs = parseFloat(getComputedStyle(p).fontSize);
    if (p.scrollWidth > p.clientWidth + 1) p.style.fontSize = Math.max(8, fs * (p.clientWidth - 2) / p.scrollWidth) + 'px';
})'''
CAPS_JS = "() => [...document.querySelectorAll('figure figcaption')].map(c => c.textContent.trim())"
SHRINK_JS = '''(cs) => { let n = 0; document.querySelectorAll('figure').forEach(f => { const c = f.querySelector('figcaption'), i = f.querySelector('img');
    if (c && i && cs.includes(c.textContent.trim())) { i.style.maxHeight = (i.getBoundingClientRect().height - c.getBoundingClientRect().height - 10) + 'px'; f.style.breakInside = 'avoid'; n++; } }); return n; }'''
NOBREAK_JS = '''(ts) => { let n = 0; for (const t of ts) { const k = t.replace(/\\s/g, '');
    const c = [...document.querySelectorAll('p, .li, .tcard, blockquote, h4')].filter(e => e.textContent.replace(/\\s/g, '').includes(k) && !e.classList.contains('nobreak'));
    const e = c[c.length - 1]; if (e) { e.classList.add('nobreak'); e.style.breakInside = 'avoid'; n++; } } return n; }'''


def block_at(lines, i, ascii_ln, view, mark):
    """lines[i] 起若為 ASCII 圖塊或字陣 ⇒ (html, 下一個 i)；否則 ('', i)。"""
    s = lines[i][0].strip()
    if lines[i][1] in ascii_ln:
        blk = []
        while i < len(lines) and lines[i][1] in ascii_ln and lines[i][0].strip():
            blk.append(html.escape(view(lines[i][0]))); i += 1
        return '<pre class="ascii fitw">' + '\n'.join(blk) + '</pre>', i
    if token_array(s) and i + 1 < len(lines) and token_array(lines[i + 1][0]):
        grid = []
        while i < len(lines) and token_array(lines[i][0]):
            grid.append(re.sub(r'\*\*', '', lines[i][0]).split()); i += 1
        return '<table class="tbl grid"><tbody>' + ''.join('<tr>' + ''.join(f'<td>{mark(c)}</td>' for c in r) + '</tr>' for r in grid) + '</tbody></table>', i
    return '', i


def matrix_fit(rows, compact_ok, stack_wide, disp_w):
    """MatrixFitLaw（pocket）：≥3 欄且全格 ≤8 字 ⇒ True（緊湊表）｜轉置後的 rows（≤2 欄或可緊湊）｜None（回卡片）。"""
    head, body = rows[0], rows[1:]
    if len(head) < 3 or not body or not all(disp_w(c) <= 8 for r in rows for c in r):
        return None
    if compact_ok(head, body):
        return True
    T = [list(c) for c in zip(*rows)]
    return T if (len(T[0]) <= 2 and not stack_wide(T[0], T[1:])) or compact_ok(T[0], T[1:]) else None


def ascii_fit(pg):
    pg.evaluate(ASCII_FIT_JS)


def defects(pdf, caps):
    """→ (殘句頁文字串列, 頁首為圖說的圖說串列)；殘句頁＝第 2 頁起、無圖、去頁碼後 ≤15 字。"""
    import fitz
    d = fitz.open(pdf)
    wid = [t for t in (re.sub(r'\d+\s*/\s*\d+', '', d[k].get_text()).strip() for k in range(1, len(d)) if not d[k].get_images())
           if t and len(re.sub(r'\s', '', t)) <= 15]
    cap = [t for t in (d[k].get_text().strip().split('\n')[0].strip() for k in range(1, len(d))) if t in caps]
    d.close()
    return wid, cap


def print_fixed(pg, out, foot):
    for rnd in range(3):
        pg.pdf(path=out, prefer_css_page_size=True, print_background=True,
               display_header_footer=True, header_template='<span></span>', footer_template=foot)
        wid, cap = defects(out, set(pg.evaluate(CAPS_JS)))
        if (not wid and not cap) or rnd == 2:
            return
        if cap:
            print(f'↻ FigCap：{len(cap)} 處圖說落到次頁頂（{"、".join(cap)}），{pg.evaluate(SHRINK_JS, cap)} 張圖縮高後重出')
        if wid:
            n = pg.evaluate(NOBREAK_JS, wid)
            print(f'↻ WidowFix：{len(wid)} 頁殘句（{"、".join(w[:10] for w in wid)}），{n} 段改不可拆後重出')
            if not n and not cap:
                return
