#!/usr/bin/env python3
"""note-to-pdf 第三版型 brief＝簡報手冊版（A4：封面＋重點數字＋目錄含頁碼＋步驟卡片＋核對表）。
261111 BriefLaw（work 移交 D120.1＝accept）：併入系統操作驗證手冊
與對接現況報告兩支一次性產生器，不另開 skill。
md 是唯一來源：pandoc gfm → HTML 片段 → 套版 → Playwright 列印兩遍（第二遍填目錄頁碼）→ 內建閘門。

用法：n2p_brief.py <md> [--out PDF] [--rev] [--html-only]
frontmatter（皆選填）：title subtitle version audience brand system nature
  kpi1..kpi3＝「值|說明」（封面重點數字，最多 3 格）
  system_label／nature_label（封面資訊列欄名，預設「網址」「備註」）
  page_break＝逗號分隔的 h2 開頭字（如「二、,四、」；該章另起新頁）
  toc＝auto（預設，h2 > 5 才出目錄）｜always｜never
md 慣例：首個 H1 由封面呈現；h3「步驟 N｜標題」→ 步驟卡片；段落「**應看到：**…」→ 綠色預期框；
  引用 → 琥珀注意框；- [ ] → 核對表；≥5 欄表格自動縮字。
--illustrate：build 轉交時帶 --work，{work}/placement.json 的圖於渲染時疊入（overlay_figures），md 不動。"""
import argparse, glob, html, json, os, re, subprocess, sys, tempfile
from urllib.parse import unquote
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n2p_common import edition_label  # noqa: E402

PROFILE = 'brief'


def parse_md(text):
    fm, body = {}, text
    if text.startswith('---'):
        head, body = text[3:].split('\n---', 1)
        for ln in head.splitlines():
            m = re.match(r'^(\w+):\s*"?(.*?)"?\s*$', ln)
            if m and m.group(2):
                fm[m.group(1)] = m.group(2)
    h1 = re.search(r'^# (.*)$', body, re.M)
    body = re.sub(r'^# .*\n', '', body.lstrip(), count=1)  # H1 由封面呈現
    return fm, body, (h1.group(1).strip() if h1 else None)


def table_cols(seg):
    """首列欄數；只認 <th>/<td> 儲存格，<thead> 不算（261114 四欄＋行內程式碼被誤判 5 欄縮字 → G4 7.6pt）。"""
    return len(re.findall(r'<t[hd][\s>]', seg.split('</tr>', 1)[0]))


def to_fragment(body, base, page_break):
    frag = subprocess.run(['pandoc', '-f', 'gfm', '-t', 'html', '--wrap=none'], input=body,
                          capture_output=True, text=True, check=True).stdout

    def fig(m):  # 圖片：相對路徑 → file://；alt 當圖說
        src, alt = unquote(html.unescape(m.group(1))), html.unescape(m.group(2))
        p = src if re.match(r'^(https?|file|data):', src) else (base / src).resolve().as_uri()
        return f'<figure><img src="{p}"><figcaption>{html.escape(alt)}</figcaption></figure>'
    frag = re.sub(r'<p><img src="([^"]+)" alt="([^"]*)"\s*/?></p>', fig, frag)

    toc = []

    def h2(m):  # h2 加錨點與章節序；page_break 指定開頭者另起新頁
        i = len(toc); title = html.unescape(re.sub('<[^>]+>', '', m.group(2))); toc.append(title)
        pb = ' pb' if page_break and title.startswith(page_break) else ''
        return f'<h2 id="sec{i}" class="sec{pb}">{m.group(2)}</h2>'
    frag = re.sub(r'<h2( id="[^"]*")?>(.*?)</h2>', h2, frag)

    outp = []  # 步驟卡片：h3「步驟 N｜標題」到下一個 h2/h3 之前
    for seg in re.split(r'(?=<h[23][ >])', frag):
        m = re.match(r'<h3[^>]*>步驟 (\d+)｜(.*?)</h3>(.*)', seg, re.S)
        if m:
            n, t, rest = m.groups()
            rest = re.sub(r'<p><strong>應看到：</strong>(.*?)</p>', r'<div class="expect"><span class="tag">應看到</span>\1</div>', rest, flags=re.S)
            cls = 'step multi' if rest.count('<figure>') > 1 else 'step'
            outp.append(f'<section class="{cls}"><div class="step-head"><span class="num">{n}</span><span class="st">{t}</span></div><div class="step-body">{rest}</div></section>')
        elif seg.startswith('<h3') and '<figure>' in seg:  # 261125 ShotKeepLaw：非步驟 h3＋截圖整段不拆頁（防步驟條列孤落下一頁）
            outp.append(f'<section class="shot">{seg}</section>')
        else:
            outp.append(seg)
    frag = ''.join(outp)
    frag = frag.replace('<blockquote>', '<blockquote class="note">')
    frag = re.sub(r'<li><label><input type="checkbox"[^>]*/>(.*?)</label></li>', r'<li class="chk"><span class="box"></span><span>\1</span></li>', frag, flags=re.S)
    frag = frag.replace('<ul class="task-list">', '<ul class="checklist">')
    frag = frag.replace('✔', '<span class="ok">✔</span>')

    def tbl(m):
        seg = m.group(0)
        return seg.replace('<table>', '<table class="tbl wide">' if table_cols(seg) >= 5 else '<table class="tbl">', 1)
    frag = re.sub(r'<table>.*?</table>', tbl, frag, flags=re.S)
    return frag, toc


def overlay_figures(text, work):
    """261111 BriefIllustrateLaw：--illustrate 的 placement.json 於渲染時疊入（sidecar overlay，同 Pandoc filter／Quarto 圖層作法），
    md 原文一字不動。after_line＝全檔 1 起行號，落在表格／條列／引用／程式框中途 ⇒ 順延到該區塊結束；無 after_line（seg）⇒ 文末附圖。"""
    pl_p, man_p = os.path.join(work, 'placement.json'), os.path.join(work, 'manifest.json')
    if not os.path.exists(pl_p):
        return text, 0
    place = json.load(open(pl_p, encoding='utf-8'))
    man = json.load(open(man_p, encoding='utf-8')) if os.path.exists(man_p) else {}
    img_dir = man.get('images_dir') or ''
    L = text.split('\n'); after, tail = {}, []
    fence = [False] * len(L); inside = False
    for i, x in enumerate(L):
        if x.lstrip().startswith(('```', '~~~')):
            inside = not inside; fence[i] = True
        fence[i] = fence[i] or inside
    block = lambda i: i < len(L) and (fence[i] or bool(L[i].strip()) and bool(re.match(r'\s*(\||[-*+] |\d+[.)] |>)', L[i])))
    for rel, p in place.items():
        path = rel if os.path.isabs(rel) else os.path.join(img_dir, rel)
        fig = f'![{p.get("caption") or os.path.splitext(os.path.basename(rel))[0]}](<{os.path.abspath(path)}>)'
        if p.get('after_line'):
            i = int(p['after_line']) - 1
            while block(i + 1) or (fence[i] and i + 1 < len(L) and fence[i + 1]):
                i += 1
            after.setdefault(min(i, len(L) - 1), []).append(fig)
        else:
            tail.append(fig)
    out = []
    for i, x in enumerate(L):
        out.append(x)
        for f in after.get(i, []):
            out += ['', f, '']
    for f in tail:
        out += ['', f]
    return '\n'.join(out), len(place)


def build_html(fm, title, frag, toc, pages=None):
    css = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'style-brief.css'), encoding='utf-8').read()
    e = html.escape
    toc_items = ''.join(f'<li><span class="t">{e(t)}</span><span class="pg">{pages[i] if pages else "　"}</span></li>' for i, t in enumerate(toc))
    ks = [fm[k].split('|', 1) + [''] for k in ('kpi1', 'kpi2', 'kpi3') if k in fm]
    kpi = ('<div class="kpis">' + ''.join(f'<div class="kpi"><b>{e(a)}</b><span>{e(b)}</span></div>' for a, b, *_ in ks) + '</div>') if ks else ''
    rows = [('版本', fm.get('version', '')), ('對象', fm.get('audience', '')),
            (fm.get('system_label', '網址'), fm.get('system', '')), (fm.get('nature_label', '備註'), fm.get('nature', ''))]
    meta = ''.join(f'<dt>{e(k)}</dt><dd>{e(v)}</dd>' for k, v in rows if v)
    brand = f'<div class="brand">{e(fm["brand"])}</div>' if fm.get('brand') else ''
    cover = (f'<div class="cover"><div class="band"></div>{brand}<h1>{e(title)}</h1>'
             f'<div class="sub">{e(fm.get("subtitle", ""))}</div>{kpi}<dl class="meta">{meta}</dl></div>')
    mode = fm.get('toc', 'auto')
    show = mode == 'always' or (mode == 'auto' and len(toc) > 5)
    tocp = f'<div class="toc"><h2 class="sec" style="break-before:auto">目錄</h2><ol>{toc_items}</ol></div>' if show and toc else ''
    return (f'<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><title>{e(title)}</title>'
            f'<style>{css}</style></head><body class="brief">{cover}{tocp}{frag}</body></html>'), bool(tocp)


def render(doc_html, pdf, foot):
    from playwright.sync_api import sync_playwright
    with tempfile.NamedTemporaryFile('w', suffix='.html', delete=False, encoding='utf-8') as f:
        f.write(doc_html); tmp = f.name
    try:
        with sync_playwright() as p:
            br = p.chromium.launch(); pg = br.new_page()
            pg.goto(Path(tmp).as_uri()); pg.wait_for_load_state('networkidle'); pg.wait_for_timeout(500)
            pg.pdf(path=str(pdf), format='A4', print_background=True, prefer_css_page_size=True,
                   display_header_footer=True, header_template='<span></span>', footer_template=foot)
            br.close()
    finally:
        os.unlink(tmp)


def _flat(s):
    return re.sub(r'\s+', '', s)


def find_pages(pdf, toc, first):
    import fitz
    d = fitz.open(pdf)
    txt = [_flat(d[i].get_text()) for i in range(d.page_count)]
    return [next((i + 1 for i in range(first, d.page_count) if _flat(t)[:12] in txt[i]), '') for t in toc]


def gates(pdf, frag, toc, pages):
    """BriefGates：GT 目錄頁碼齊且不漂移｜G3 placement 圖全數上版（main 補）｜G1 每段／條列／表格格首 10 字在 PDF｜G4 正文字級 ≥ 8pt（頁尾除外）。"""
    import fitz
    d = fitz.open(pdf)
    full = ''.join(_flat(d[i].get_text()) for i in range(d.page_count))
    res = {'GT': [t for t, p in zip(toc, pages) if not p]}
    miss = []
    for m in re.finditer(r'<(p|li|td|th|figcaption)[^>]*>(.*?)</\1>', frag, re.S):
        t = _flat(html.unescape(re.sub(r'<[^>]+>', '', m.group(2))))[:10]
        if len(t) >= 4 and t not in full:
            miss.append(t)
    res['G1'] = miss
    small = set()
    for pg in d:
        limit = pg.rect.height - 40  # 頁尾帶（Chromium footer_template）不計
        for b in pg.get_text('dict')['blocks']:
            for ln in b.get('lines', []):
                for s in ln['spans']:
                    if s['text'].strip() and s['size'] < 7.9 and s['bbox'][1] < limit:
                        small.add(round(s['size'], 1))
    res['G4'] = sorted(small)
    return res, d.page_count


def default_out_dir(md):
    """SameNameLaw：{C}/references/{sub}/x.md → {C}/resources/{sub}/；否則 md 同層。"""
    parts = os.path.abspath(md).split(os.sep)
    if 'references' in parts[:-1]:
        i = len(parts) - 1 - parts[:-1][::-1].index('references') - 1
        return os.sep.join(parts[:i] + ['resources'] + parts[i + 1:-1])
    return os.path.dirname(os.path.abspath(md))


def rev_target(out):
    """RevLaw：x（簡報手冊版）.pdf → _v1；本次 _v{max+1}。回傳 (新路徑, 待改名舊檔 or None)。"""
    base = out[:-4]
    vers = [int(m.group(1)) for f in glob.glob(glob.escape(base) + '_v*.pdf') for m in [re.search(r'_v(\d+)\.pdf$', f)] if m]
    frm = None
    if os.path.exists(out):
        frm = (out, f'{base}_v{max(vers) + 1 if vers else 1}.pdf')
        vers.append(int(frm[1][len(base) + 2:-4]))
    return f'{base}_v{max(vers) + 1 if vers else 1}.pdf', frm


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('md'); ap.add_argument('--out'); ap.add_argument('--rev', action='store_true')
    ap.add_argument('--html-only', action='store_true'); ap.add_argument('--work')
    A = ap.parse_args(argv)
    md = Path(A.md).resolve()
    raw, n_place = overlay_figures(md.read_text(encoding='utf-8'), A.work) if A.work else (md.read_text(encoding='utf-8'), 0)
    fm, body, h1 = parse_md(raw)
    title = fm.get('title') or h1 or md.stem
    pb = tuple(x.strip() for x in fm.get('page_break', '').split(',') if x.strip())
    frag, toc = to_fragment(body, md.parent, pb)
    stem = md.stem
    out = A.out or os.path.join(default_out_dir(md), stem + edition_label(stem, PROFILE) + '.pdf')
    frm = None
    if A.rev:
        out, frm = rev_target(out)
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    doc, has_toc = build_html(fm, title, frag, toc)
    if A.html_only:
        hp = out[:-4] + '.html'; open(hp, 'w', encoding='utf-8').write(doc); print(hp); return 0
    ver = fm.get('version', '')
    foot = ('<div style="width:100%;font-family:Noto Sans CJK TC,sans-serif;font-size:11px;color:#6b7280;padding:0 16mm;display:flex;justify-content:space-between">'
            f'<span>{html.escape(title)}　{html.escape(ver)}</span><span>第 <span class="pageNumber"></span> 頁／共 <span class="totalPages"></span> 頁</span></div>')
    tmp_pdf = out + '.tmp.pdf'
    render(doc, tmp_pdf, foot)
    first = 2 if has_toc else 1  # 0 起算：封面（＋目錄）之後才找章節
    pages = find_pages(tmp_pdf, toc, first)
    if has_toc:
        render(build_html(fm, title, frag, toc, pages)[0], tmp_pdf, foot)
        again = find_pages(tmp_pdf, toc, first)
        if again != pages:
            print(f'❌ GT 目錄頁碼漂移：{pages} → {again}', file=sys.stderr); return 1
    res, n = gates(tmp_pdf, frag, toc, pages)
    res['G3'] = [f'placement {n_place} 張，版面只有 {frag.count("<figure>")} 張'] if frag.count('<figure>') < n_place else []
    ok = not any(res.values())
    for k, v in res.items():
        print(f'{"✅" if not v else "❌"} {k}' + (f'：{v[:8]}' if v else ''), file=sys.stderr)
    if A.work:
        os.makedirs(A.work, exist_ok=True)  # 261125：直呼 --work 新目錄時不崩
        json.dump({'pdf': out, 'profile': PROFILE, 'gates': res, 'pages': n}, open(os.path.join(A.work, f'last_build.{PROFILE}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    if not ok:
        print(f'❌ 閘門未過，未覆寫成品（暫存：{tmp_pdf}）', file=sys.stderr); return 1
    if frm:
        os.rename(*frm); print(f'↪ 舊版改名：{os.path.basename(frm[0])} → {os.path.basename(frm[1])}')
    os.replace(tmp_pdf, out)
    print(f'版型：brief 簡報手冊版｜頁數 {n}｜目錄 {list(zip(toc, pages)) if has_toc else "無（h2≤5）"}', file=sys.stderr)
    print(out)
    return 0



def from_build(md, work, A):
    """n2p_build --template brief 轉交入口（build 檔受 SizeLaw 棘輪，分流邏輯放這裡）。"""
    return main([md, '--work', work] + (['--out', A.out] if A.out else []) + (['--rev'] if A.rev else []) + (['--html-only'] if A.html_only else []))

if __name__ == '__main__':
    sys.exit(main())
