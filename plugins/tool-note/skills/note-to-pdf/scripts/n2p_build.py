#!/usr/bin/env python3
"""note-to-pdf Step 4：work/{manifest,text,placement,meta}.json → out.html → PDF。
用法：n2p_build.py <work> [--template pocket|handout|brief] [--out PDF]
樣式唯一來源＝同目錄 style-pocket.css（手機筆記版，預設）／style-handout.css（講義版）；LLM 只供資料檔，不碰版面（StyleLock）。"""
import argparse, base64, datetime, html, io, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n2p_common import (load_md, segments, walk_units, locale_converter, frontmatter, RULE, EMPTY_BULLET, REFLINE, QUOTE,
                         ARROW, link_label, refs_of, fence_kind, view, split_display, IMGLINK, IMGEMBED, norm_table, SRC_HEAD, MDLINK, code_body)
from n2p_table import md_tables
import n2p_layout, n2p_color
from n2p_common import merge_terms, merge_b_tags, rev_shield, rev_unshield, DMATH, math_shield, math_unshield, GCITE, NUMLINK, load_typo, strip_emoji, EDITIONS, edition_label, EDITION_LABEL, resolve_edition, resolve_edition_auto, edition_content_px
typo = load_typo()  # notes-contract L7 CJKTypographyLaw（顯示層）
if typo is None:
    print('⚠️ 找不到 notes-contract/scripts/cjk_typo.py（需安裝 core-note 包）：本次 PDF 未套全形標點／中英數間距', file=sys.stderr)
    typo = lambda s, protect_code=True: s

HERE = os.path.dirname(os.path.abspath(__file__)); ap = argparse.ArgumentParser()
ap.add_argument('work'); ap.add_argument('--pc', action='store_true', help='電腦版（A4）＝A4 族預設版型，目前即 handout'); ap.add_argument('--out')
ap.add_argument('--html-only', action='store_true')
ap.add_argument('--template', choices=EDITIONS, help='版型：pocket＝手機筆記版（預設，108×192 mm 彩色）；handout＝講義版（A4、標楷體、深藍灰）；brief＝簡報手冊版（A4、封面＋重點數字＋目錄）')
ap.add_argument('--rev', action='store_true', help='261008 RevLaw：版本迭代輸出——無版本的 {stem}.pdf 於成功後改名 _v1，本次輸出 _v{max+1}')
A = ap.parse_args()
W = A.work; MAN = json.load(open(os.path.join(W, 'manifest.json'), encoding='utf-8'))


def jload(name, default):
    p = os.path.join(W, name)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else default


TEXT = jload('text.json', {})          # key → 加工後文字（只准插標點／換行）
PLACE = jload('placement.json', {})    # image → {seg, after_line?, caption?}
META = jload('meta.json', {})          # title/subtitle/ai_label/user_label/rounds/keywords/preset
LOCALE, CONV = locale_converter()
L = [CONV(x) for x in load_md(MAN['md'])]
TEXT = {k: CONV(v) for k, v in TEXT.items() if v is not None}  # null＝HardWrap 併段刪行，僅 writeback 消費
PROFILE, PICK_WHY = resolve_edition_auto(A.template, A.pc, MAN['md'])  # 261010 EditionLaw：pocket｜handout；261110 EditionPickLaw 未指定時依情境
print(f'版型：{PROFILE}（{PICK_WHY}）', file=sys.stderr)
if PROFILE == 'brief':  # 261111 BriefLaw：簡報手冊版直接由定稿 md 產，不走 text／placement／meta 資料檔
    import n2p_brief; sys.exit(n2p_brief.from_build(MAN['md'], W, A))
HANDOUT = PROFILE == 'handout'
if HANDOUT:  # 講義版：emoji 移除（顯示層白名單；verify 同步）
    L = [strip_emoji(x) for x in L]
    TEXT = {k: strip_emoji(v) for k, v in TEXT.items()}
    META = {k: (strip_emoji(v) if isinstance(v, str) else v) for k, v in META.items()}

# ---------- 關鍵字（資料來自 meta.keywords ∪ preset；顏色槽固定 k1..k4） ----------
cats = []
FULL = '\n'.join(L)
ASCII_LN = n2p_layout.ascii_lines(L)  # 261104 AsciiFitLaw：二維 ASCII 圖行號（整塊等寬不折行、自動縮放）
PRESET_LOG = {}
for pp in sorted(__import__('glob').glob(os.path.join(HERE, 'presets', '*.json'))):
    pr = json.load(open(pp, encoding='utf-8'))
    distinct = sum(1 for c in pr['categories'] for t in c['terms'] if CONV(t) in FULL)
    forced = META.get('preset')  # 只作覆寫：'none' 全關；指名則強制套用；未給 → 機械判定
    on = (forced == pr['name']) or (forced != 'none' and forced is None and distinct >= pr.get('auto_min_distinct', 20))
    PRESET_LOG[pr['name']] = {'distinct_terms': distinct, 'threshold': pr.get('auto_min_distinct', 20), 'applied': on}
    if on:
        cats += [dict(c) for c in pr['categories']]
for label, terms in (META.get('keywords') or {}).items():
    hit = next((c for c in cats if c['label'] == label), None)
    if hit: hit['terms'] = list(dict.fromkeys(hit['terms'] + terms))
    else: cats.append({'label': label, 'terms': terms})
cats = cats[:4]
term2cls = n2p_color.build_terms(cats, CONV, FULL)  # ContractLaw／ModelFamilyLaw（n2p_color）
TERMS = sorted(term2cls, key=len, reverse=True)
tcls = n2p_color.make_tcls(term2cls, TERMS)  # ModelNameLaw：帶品牌前綴／版本號／器尾也查得到色槽
GZ = '[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]'
pat = [r'(?P<br><br\s*/?>)', '(?P<imglink>' + IMGLINK.pattern + ')', r'(?P<numlink>' + NUMLINK.pattern + ')', r'(?P<mdlink>\[[^\]\n]+\]\(https?://[^)\s]+\))', r'(?P<gcite>' + GCITE.pattern + ')', r'(?P<cite> ?\[\d{1,3}(?:\s*,\s*\d{1,3})*\](?!\s*[\[(]))',
       r'(?P<url>https?://[^\s)）\]]+)', r'(?P<img>\[image_[^\]]+\])', r'(?P<q>「[^「」]{1,40}」)',
       r'(?P<time>(?:西元\s?)?(?<![\d.,])(?:19|20)\d{2}(?![\dA-Za-z])\s?(?:' + GZ + r')?年?(?:底|前後)?(?:\s?[-–]\s?(?:19|20)\d{2}(?!\d)\s?年?)?'
       r'|(?:虛歲\s?)?(?:\d{1,3}\s?[、～~至到\-–]\s?)*\d{1,3}\s?歲|' + GZ + r'(?:年|大運|流年))',  # 261001：歲數列舉／區間整組
       r'(?P<money>(?:\d+(?:[.,]\d+)*\s?[、～〜~至到\-–]\s?)*(?:\d+(?:[.,]\d+)*\s?(?:萬|億|k(?![A-Za-z])|K(?![A-Za-z])|元)|(?<![\d.,])(?<!點)(?<!點 )(?<!時)(?<!時 )\d+\s?分鐘?)|(?>(?:[上數幾]?百萬|[上數幾]千萬)(?:[上數幾]?[百千]萬)*)(?:年薪|薪水|元)?(?![個次筆張幀行字顆人份條篇件則部隻台位種組]))']  # 261001：「5-10 分鐘」含「鐘」整組；261208 TimeMinuteLaw：「5 點 20 分」「17 時 32 分」的分是時刻不是分數，不上色
# 261016 SenseLaw：同字異義長詞保護——曆法／天文時間詞（真太陽時、太陽曆…）自成一色，不讓內含的紫微星名「太陽」「太陰」被拆標
ASTRO = ['真太陽時', '平太陽時', '太陽時', '太陽曆', '太陰曆', '陰陽合曆', '太陽黃經', '太陽年', '均時差']
pat.append(r'(?P<astro>' + '|'.join(map(re.escape, ASTRO)) + ')')
TERM_RX = n2p_color.term_rx(TERMS)  # 261208 ModelNameLaw（n2p_color）
if TERMS:
    pat.append(r'(?P<term>' + TERM_RX + ')')
TOKEN = re.compile('|'.join(pat), re.I)
BOLD = re.compile(r'\*\*(.+?)\*\*')
HL_LEFT = [2]  # 講義版：每個 mark() 呼叫（＝一段／一格）至多 2 處淡黃關鍵字；超過者退回素字
WARN_WORD = re.compile(r'不得|嚴禁|禁止|切勿|務必|不是正式報價|注意|警告|警示')


def mark(s):
    """文字 → HTML（標註不改字）。**粗體** 去標記轉 <strong>。260929：先過 CJKTypographyLaw（全形標點＋中英數間距）。
    261016 InlineMathLaw：行內 `$…$` 先換私用區佔位字（cjk_typo／術語上色／粗體切分皆不碰 TeX），最後還原為 span.math-i 交 MathJax 渲染。"""
    s, keep = math_shield(s)
    if keep:
        global HAS_MATH
        HAS_MATH = True
    s = typo(rev_shield(s), protect_code=True)  # 261105 RevMarkLaw：note-revise 標記版 rev／attn 標籤先換佔位字，最後 rev_unshield 還原（顏色交 CSS）
    HL_LEFT[0] = 2
    parts = re.split(r'(`[^`\n]+`)', s)  # 261008：行內碼 → <code>（反引號不外露、內文不標註；G1 _STRIP 本即剝反引號）
    if len(parts) > 1:
        h = ''.join(f'<code class="ic">{html.escape(p[1:-1])}</code>' if i % 2 else mark_bold(p) for i, p in enumerate(parts))
    else:
        h = mark_bold(s)
    return rev_unshield(math_unshield(h, keep, lambda t: '<span class="math-i">' + html.escape('\\(' + t[1:-1] + '\\)') + '</span>'))


def hmark(s):
    """標題用 mark：講義版標題不上淡黃（關鍵字底色只給正文）；手機筆記版與 mark 完全相同。"""
    h = mark(s)
    return re.sub(r'<span class="hl">(.*?)</span>', r'\1', h.replace('bd kw', 'bd')) if HANDOUT else h


def mark_bold(s):
    out, pos = [], 0
    for m in BOLD.finditer(s):
        out.append(mark_plain(s[pos:m.start()]))
        if HANDOUT:
            cls = 'bd warn' if WARN_WORD.search(m.group(1)) else ('bd kw' if HL_LEFT[0] > 0 else 'bd')
            HL_LEFT[0] -= cls == 'bd kw'
            out.append(f'<strong class="{cls}">{mark_plain(m.group(1))}</strong>')
        else:
            out.append(f'<strong class="bd">{mark_plain(m.group(1))}</strong>')
        pos = m.end()
    out.append(mark_plain(s[pos:]))
    return ''.join(out)


def mark_plain(s):
    out, pos = [], 0
    for st, en, k, t, first in merge_terms(s, TOKEN.finditer(s)):  # 261208 TermMergeLaw
        out.append(html.escape(s[pos:st])); pos = en
        if HANDOUT and k in ('q', 'term'):
            if HL_LEFT[0] <= 0:
                out.append(html.escape(t)); continue
            HL_LEFT[0] -= 1
            out.append(f'<span class="hl">{html.escape(t)}</span>'); continue
        if k == 'q':
            inner = html.escape(t)
            if TERMS:
                inner = merge_b_tags(re.sub('|'.join(map(re.escape, ASTRO)) + '|' + TERM_RX, lambda x: f'<b class="{"astro" if x.group(0) in ASTRO else tcls(x.group(0))}">{x.group(0)}</b>', inner))
            out.append(f'<span class="hl">{inner}</span>')
        elif k == 'term':
            out.append(f'<span class="{tcls(first)}">{html.escape(t)}</span>')
        elif k == 'imglink':  # 261004：圖片連結 → 跳到該圖的可點小籤（找不到對應圖則只顯示圖名）
            lab, path = IMGLINK.match(t).groups()
            fid = FIGID.get(os.path.basename(path))
            out.append(f'<a class="imgref" href="#{fid}">{html.escape(lab)}</a>' if fid else f'<span class="imgref">{html.escape(lab)}</span>')
        elif k == 'mdlink':
            lab, url = re.match(r'\[([^\]]+)\]\((\S+)\)', t).groups()
            out.append(f'<a class="lnk" href="{html.escape(url)}">{html.escape(link_label(lab))}</a>')
        elif k == 'numlink':  # 261015：`[n] (url)` ⇒ `[n]` 可點，網址隱藏（view 同源）
            n, url = NUMLINK.match(t).groups()
            out.append(f'<a class="lnk" href="{html.escape(url)}">[{n}]</a>')
        elif k == 'gcite':  # 261012 GroundCiteLaw：Google 附件定位碼恆隱藏（view 同源剝除）
            pass
        elif k == 'cite':  # 同段有對應參考連結 → 可點上標；無 → 不顯示
            ns = [n for n in re.findall(r'\d+', t) if n in CUR_REFS]
            if ns:
                out.append('<sup class="cite">' + ','.join(f'<a href="{html.escape(CUR_REFS[n])}">{n}</a>' for n in ns) + '</sup>')
        elif k == 'br':
            out.append('<br>')
        elif k == 'url':
            out.append(f'<a class="url" href="{html.escape(t)}">{html.escape(t)}</a>')
        else:
            out.append(f'<span class="{k}">{html.escape(t)}</span>')
    out.append(html.escape(s[pos:]))
    return ''.join(out)


def label_split(s):
    # 260929：`**標籤：** 內文` 整組當標籤；其他 ** 開頭不切（否則拆散粗體成對標記，露出 **）
    m = re.match(r'^\*\*([^*：。，「」]{1,16}：)\*\*(.*)$', s)
    if m:
        return f'<strong class="lbl">{mark(m.group(1))}</strong>{mark(m.group(2))}'
    if s.startswith('**'):
        return mark(s)
    m = re.match(r'^([^：。，「」]{1,16}：)(.*)$', s)
    return f'<strong class="lbl">{mark(m.group(1))}</strong>{mark(m.group(2))}' if m else mark(s)


# ---------- 圖片 ----------
def img_src(path, maxw):
    from PIL import Image
    im = Image.open(path)
    im = im.convert('RGB')
    if im.width > maxw:
        im = im.resize((maxw, round(im.height * maxw / im.width)), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, 'JPEG', quality=84)
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()


def figure(rel, caption=None, wide=False, path=None, solo=False):
    path = path or (rel if os.path.isabs(rel) else os.path.join(MAN['images_dir'] or os.path.dirname(MAN['md']), rel))
    cap = caption or re.sub(r'\.\w+$', '', os.path.basename(rel))
    fid = FIGID.get(os.path.basename(rel), '')
    if path.lower().endswith('.svg'):  # 261004：向量示意圖（如掌紋模型）原樣內嵌，不轉點陣
        src, cls = 'data:image/svg+xml;base64,' + base64.b64encode(open(path, 'rb').read()).decode(), 'wide'
    else:
        from PIL import Image
        w, h = Image.open(path).size
        # 261016 SoloFigLaw：md 內嵌單圖（近方形圖表／截圖，w ≥ 0.9h）恆整寬；半欄會讓圖內字 < 8pt（③ 三維干支圖 631×548 實案）
        cls = 'wide' if (wide or w > h * 1.15 or (solo and w >= h * 0.9)) else 'tall'
        src = img_src(path, 1600 if cls == 'wide' else 900)
    return (f'<figure class="{cls}" id="{fid}" data-img="{html.escape(rel)}"><img src="{src}">'
            f'<figcaption>{html.escape(CONV(cap))}</figcaption></figure>')


def gallery_one(fig):
    return f'<div class="att"><div class="gallery">{fig}</div></div>'


def gallery(items, title=None):
    figs = ''.join(figure(r, c) for r, c in items)
    t = f'<div class="att-t">{"" if HANDOUT else "📎 "}{html.escape(CONV(title))}</div>' if title else ''
    return f'<div class="att">{t}<div class="gallery">{figs}</div></div>'


CUR_REFS = {}
# 261004：圖片錨點（basename → fig-n）：placement 的圖＋md 內嵌圖；[圖名](<路徑>) 連結據此跳轉
FIGID = {}
for _rel in list(PLACE) + [m.group(2) for x in L for m in [IMGEMBED.match(x)] if m]:
    FIGID.setdefault(os.path.basename(_rel), f'fig-{len(FIGID) + 1}')
by_seg, by_line = {}, {}
for rel, p in PLACE.items():
    (by_line.setdefault(p['after_line'], []) if p.get('after_line') else by_seg.setdefault(int(p['seg']), [])).append((rel, p.get('caption')))

# ---------- 區塊渲染 ----------
H2 = re.compile(r'^([一二三四五六七八九十]+、|第[一二三四五六七八九十]+部分：)')
NUM = re.compile(r'^(\d+)\.\s*(.*)$')
CB = re.compile(r'^\[([ xX])\]\s*')


def cbox(t):
    """261009 CheckboxLaw：開頭 `[x]`／`[ ]` → (勾選框 HTML, 餘文)；無則 ('', 原文)。符號由 view() 同步剝除。"""
    m = CB.match(t)
    return (f'<span class="cb{" on" if m.group(1) in "xX" else ""}"></span>', t[m.end():]) if m else ('', t)
MDH = re.compile(r'^(#{1,6})\s+(.*)$')  # 260929：##### 五六級亦為標題（渲染上限 h4）

SUB_LI = re.compile(r'^ +([\-*]|\d+\.)\s')  # md 縮排子條列（空白縮排＋md 記號；Google AI 貼上的 tab＋• 子項不算，維持其「1. 小標」h3）


def num_run(lines, i):
    """261012 OrderedListLaw：`N. ` 行與同層 `N. ` 行緊鄰（中間無空行，只可隔著縮排子條列）＝md 緊湊有序條列 ⇒ 條列項，不判 h3。
    「1. **標題**」下接縮排說明段（Google AI 常見）或空行＝小標，保留 h3 啟發式。"""
    for step in (-1, 1):
        j = i + step
        while 0 <= j < len(lines) and SUB_LI.match(lines[j][0]):
            j += step  # 跳過縮排子條列
        if 0 <= j < len(lines) and NUM.match(lines[j][0]):
            return True
    return False


ART = re.compile(r'\S {2,}\S|[│┃├└┌┐┘┬┴┼─━═║╔╗╚╝]')  # 行內對齊空白／框線字元


def ascii_art(lines, i):
    """260929：縮排區塊須真像示意圖才走 pre.ascii；縮排續行（如「1. **標題**」下的說明）照一般段落渲染。"""
    while i < len(lines) and lines[i][0].startswith(' ') and not re.match(r'^\s*([•\-*]|\d+\.)\s', lines[i][0]):
        if ART.search(lines[i][0].strip()):
            return True
        i += 1
    return False


SRC_ITEM = re.compile(r'^-\s+([^。，！？：；*\s][^。，！？：；]{0,23})$')  # 舊格式來源卡首行「- 站名」
from n2p_attachmiss import MISS, miss_len                                              # Google 分享頁附件移除說明（舊單行＋261207 新兩行格式）


def source_group(lines, i):
    """261008 SourceBlockLaw（舊格式）：AI 段連續「- 站名」＋縮排續行，且至少一卡站名重現於續行或摘要以省略號結尾 ⇒ 來源卡組；回傳結束索引或 None。"""
    j, items = i, []
    while j < len(lines):
        m = SRC_ITEM.match(lines[j][0])
        if not m or not (j + 1 < len(lines) and lines[j + 1][0].startswith('  ') and lines[j + 1][0].strip()):
            break
        k = j + 1
        while k < len(lines) and lines[k][0].startswith('  ') and lines[k][0].strip():
            k += 1
        items.append((m.group(1), ' '.join(x.strip() for x, _ in lines[j + 1:k]))); j = k
        while j < len(lines) and not lines[j][0].strip() and j + 1 < len(lines) and SRC_ITEM.match(lines[j + 1][0]):
            j += 1
    ok = any(site.lower() in body.lower() or body.rstrip().endswith(('……', '...', '…')) for site, body in items)
    return j if items and ok else None


def render_source(lines):
    """來源卡組 → .src 區塊（callout 新格式與舊格式共用；lines 為「- 首行」＋縮排續行）。卡片連結：標題連結 ≻ 摘要內網址（改掛標題／站名，摘要內不重複連結）。"""
    items = []
    for x, _ in lines:
        if re.match(r'^\s*-\s', x) and not x.startswith('  '):
            items.append([re.sub(r'^\s*-\s+', '', x).strip(), []])
        elif x.strip() and items:
            items[-1][1].append(re.sub(r'^-\s+', '• ', re.sub(r'^\*\s+', '', x.strip())))  # 261014：摘要行首 `- `＝條列符號（view 同剝），顯示為 •
    cards = []
    for head, conts in items:
        if '｜' in head:
            site, title = head.split('｜', 1); bar = '<span class="src-bar">｜</span>'
            snip = conts
        else:
            site, bar = head, ''
            title = conts[0] if conts and (site.lower() in conts[0].lower() or (len(conts) >= 2 and len(conts[0]) <= 60)) else None
            snip = conts[1:] if title else conts
        url = next((m.group(2) for t in [title or ''] + snip for m in [MDLINK.search(t)] if m), None)
        sh = ''.join(f'<div class="src-s">{mark(t)}</div>' for t in snip)
        if url:
            sh = re.sub(r'<a class="lnk" href="[^"]*">(.*?)</a>', r'\1', sh)
        if title is None:
            hd = f'<a class="src-site" href="{html.escape(url)}">{mark(site)}</a>' if url else f'<span class="src-site">{mark(site)}</span>'
        else:
            th = mark(title)
            if url and '<a ' not in th:
                th = f'<a class="lnk" href="{html.escape(url)}">{th}</a>'
            hd = f'<span class="src-site">{mark(site)}</span>{bar}<span class="src-title">{th}</span>'
        cards.append(f'<div class="src-c"><div class="src-h">{hd}</div>{sh}</div>')
    return f'<div class="src"><div class="src-t">參考來源（網頁摘錄，非 AI 正文）</div>{"".join(cards)}</div>'


def render_lines(lines, role):
    """lines = [(text, ln)]；純文字啟發式＋md 子集（# 標題／** 粗體／- * • 條列／| 表格／tab 表格／空白示意圖）。"""
    lines = [(p, ln) for x, ln in lines for p in split_display(x)]  # 260929：行中分隔線／參考項拆行（與 view 同源）
    out, i = [], 0
    while i < len(lines):
        raw, ln = lines[i]; s = raw.strip()
        if not s or EMPTY_BULLET.match(s):
            i += 1; continue
        if RULE.match(s):
            out.append('<hr class="rule">'); i += 1; continue
        m = DMATH.match(s)
        if m:  # 261016 InlineMathLaw：獨立一行 `$$…$$`＝單行展示式（同 ```math 圍欄渲染）
            global HAS_MATH
            HAS_MATH = True
            out.append('<div class="math-d">' + html.escape('\\[' + m.group(1).strip() + '\\]') + '</div>'); i += 1; continue
        m = IMGEMBED.match(s)
        if m:  # 261004：獨立一行 ![圖說](<相對 md 的路徑>) → 原地內嵌圖（data-img 以配圖目錄相對路徑記，供 G3 計入）
            cap, rp = m.groups()
            ap_ = os.path.normpath(os.path.join(os.path.dirname(MAN['md']), rp))
            rel = os.path.relpath(ap_, MAN['images_dir']) if MAN['images_dir'] and ap_.startswith(MAN['images_dir']) else rp
            out.append(gallery_one(figure(rel, cap or None, path=ap_, solo=True))); i += 1; continue
        if REFLINE.match(s):
            items = []
            while i < len(lines) and (REFLINE.match(lines[i][0]) or not lines[i][0].strip()):
                m = REFLINE.match(lines[i][0]); i += 1
                if m:
                    n, lab, url = m.groups()
                    items.append(f'<li><a href="{html.escape(url)}"><span class="rn">{n}</span><span class="rd">{html.escape(link_label(lab))}</span>'
                                 f'<span class="rp">{html.escape(url_path(url))}</span></a></li>')
            out.append(f'<div class="refs"><div class="refs-t">參考資料</div><ol>{"".join(items)}</ol></div>'); continue
        blk, j = n2p_layout.block_at(lines, i, ASCII_LN, view, mark)  # 261104 AsciiFitLaw／TokenArrayLaw：ASCII 圖整塊、字陣對齊格
        if blk: out.append(blk); i = j; continue
        nxt = next((x for x, _ in lines[i + 1:] if x.strip()), '')
        if not ARROW.match(s) and ARROW.match(nxt):  # 文字／箭頭交替 → 流程圖
            steps = []
            while i < len(lines):
                x = lines[i][0]
                if not x.strip(): i += 1; continue
                if ARROW.match(x): steps.append(f'<div class="fa">{html.escape(x.strip())}</div>')
                elif steps and not ARROW.match(next((y for y, _ in reversed(lines[:i]) if y.strip()), '')): break
                else: steps.append(f'<div class="fs">{mark(x.strip())}</div>')
                i += 1
            out.append(f'<div class="flow">{"".join(steps)}</div>'); continue
        if SRC_HEAD.match(s):  # 261008 SourceBlockLaw：`> [!source]` callout（note-from-google-ai 新格式）
            blk = []; i += 1
            while i < len(lines) and QUOTE.match(lines[i][0]) and not SRC_HEAD.match(lines[i][0]):
                blk.append((QUOTE.sub('', lines[i][0]), lines[i][1])); i += 1
            out.append(render_source(blk)); continue
        if role == 'ai' and source_group(lines, i):
            j = source_group(lines, i); out.append(render_source(lines[i:j])); i = j; continue
        if role == 'user' and miss_len([x[0] for x in lines], i):  # 261008 AttachMissLaw：附件移除說明 → 灰框（標籤由 CSS 加，原文不動）；261207 含新格式「檔名＋無法使用檔案」兩行
            blk, texts = [], [x[0] for x in lines]
            while i < len(lines) and miss_len(texts, i):
                for _ in range(miss_len(texts, i)):
                    blk.append(f'<div>{mark(lines[i][0].strip())}</div>'); i += 1
            out.append(f'<div class="att-miss">{"".join(blk)}</div>'); continue
        if QUOTE.match(s):  # 260929：`> ` 引用框（連續行併一框；內層照一般規則渲染，如 `> - 條列`）
            blk = []
            while i < len(lines) and QUOTE.match(lines[i][0].strip()):
                blk.append((QUOTE.sub('', lines[i][0].strip()), lines[i][1])); i += 1
            wcls = ' warn' if HANDOUT and re.search(r'^\s*(\*\*)?(注意|警告|警示|重要)|\[!(warning|caution)\]', '\n'.join(x for x, _ in blk), re.M) else ''
            out.append(f'<blockquote class="bq{wcls}">{render_lines(blk, role)}</blockquote>'); continue
        if s.startswith('|') and s.endswith('|'):
            tables, i = md_tables(lines, i); out.extend(render_table(r) for r in tables); continue  # TableSplitLaw（n2p_table）
        if '\t' in raw and not raw.startswith('\t'):
            rows = []
            while i < len(lines) and '\t' in lines[i][0] and not lines[i][0].startswith('\t'):
                rows.append(lines[i][0].split('\t')); i += 1
            out.append(render_table(rows)); continue
        if raw.startswith('  ') and not re.match(r'^\s*([•\-*]|\d+\.)\s', raw) and ascii_art(lines, i):
            blk = []
            while i < len(lines) and lines[i][0].startswith(' ') and not re.match(r'^\s*([•\-*]|\d+\.)\s', lines[i][0]):
                blk.append(html.escape(view(lines[i][0]))); i += 1
            out.append('<pre class="ascii">' + '\n'.join(blk) + '</pre>'); continue
        depth = min(len(raw) - len(raw.lstrip('\t')) + (len(raw) - len(raw.lstrip(' '))) // 2, 3)
        m = MDH.match(s)
        if m:
            lvl = len(m.group(1)); out.append(f'<h{min(lvl + 1, 4)}>{hmark(m.group(2))}</h{min(lvl + 1, 4)}>')
        elif re.match(r'^[•\-*]\s', s):
            cb, body = cbox(s[1:].strip())
            out.append(f'<div class="li d{depth} task">{cb}<div>{label_split(body)}</div></div>' if cb else
                       f'<div class="li d{depth}"><span class="dot">•</span><div>{label_split(body)}</div></div>')
        elif H2.match(s):
            out.append(f'<h2>{hmark(s)}</h2>')
        elif (NUM.match(s) and depth == 0 and len(s) <= 48 and not re.search('[。！？，；]' if HANDOUT else '[。！]', s)
              and not CB.match(NUM.match(s).group(2)) and not num_run(lines, i)):  # 講義版：帶標點的短編號句是條列項，非標題；勾選項恆為條列；261012：縮排或緊湊有序條列恆為條列
            out.append(f'<h3>{hmark(s)}</h3>')
        elif NUM.match(s):
            n, body = NUM.match(s).groups()
            cb, body = cbox(body)
            out.append(f'<div class="li num d{depth}{" task" if cb else ""}"><span class="no">{n}.</span>{cb}<div>{label_split(body)}</div></div>')
        elif re.match(r'^(醫療)?免責聲明', s):
            out.append(f'<div class="note warn">{label_split(s)}</div>')
        elif role != 'user' and ((len(s) <= 36 and s.endswith('：') and '。' not in s) or
                                 (len(s) <= 32 and not re.search(r'[。！？!?，]', s) and not s.startswith('（'))):
            out.append(f'<h4>{hmark(s)}</h4>')
        elif role == 'user':
            out.append(upara(s))
        else:
            out.append(f'<p>{mark(s)}</p>')
        for rel_cap in by_line.get(ln, []) if (i + 1 >= len(lines) or lines[i + 1][1] != ln) else []:
            out.append(gallery([rel_cap]))
        i += 1
    return '\n'.join(out)


def url_path(url):
    p = re.sub(r'^https?://[^/]+', '', url).rstrip('/')
    return (p[:34] + '…') if len(p) > 35 else p


def upara(s):
    h = ''
    for p in re.split(r'(`[^`]+`)', s):
        if len(p) > 2 and p.startswith('`') and p.endswith('`'):
            h += f'</p><div class="quote-q">{mark(p[1:-1])}</div><p>'
        else:
            h += mark(re.sub(r'^\s*[，、；：,;:]\s*', '', p) if h.endswith('<p>') else p)  # 260929：引用框後段首不留孤立標點
    return re.sub(r'<p>\s*</p>', '', f'<p>{h}</p>')


def disp_w(c):
    """儲存格顯示寬（全形字＝1、半形＝0.5；md 粗體／行內碼記號與連結網址不計）。"""
    c = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', re.sub(r'\*\*|`', '', c)).strip()
    return sum(1 if ord(ch) > 0x2E7F else 0.5 for ch in c)


STACK_MIN, STACK_MAX = 8, 20  # 261016 WideTableStackLaw 門檻（全形字；校準：notes 837 張兩欄表命中 57 張）


def stack_wide(head, body):
    """261016 WideTableStackLaw（pocket）：
    兩欄表兩欄都長 ⇒ 改逐列堆疊卡片（一次只顯示一欄）。判準：兩欄各自平均顯示寬，較小者 ≥ STACK_MIN ∧ 較大者 ≥ STACK_MAX。
    理由：pocket 內容寬約 23 全形字，兩欄各分約 11 字；窄欄平均已 ≥8 字＝兩欄都在折行、列高暴增。短鍵欄（項目／年份）不受影響。"""
    if len(head) != 2 or not body:
        return False
    means = sorted(sum(disp_w(r[j]) for r in body) / len(body) for j in range(2))
    return means[0] >= STACK_MIN and means[1] >= STACK_MAX


def _dw(s):
    s = re.sub(r'[*`]|<br\s*/?>', ' ', s or '')
    return sum(1 if ord(c) > 0x2e7f else 0.55 for c in s)


def compact_ok(head, body, width=25.0, max_lines=5):
    """261102 CompactTableLaw：手機內容寬約 25 全形字（10.5pt）。每欄依內容分寬，模擬折行；任一列超過 max_lines 行或欄太窄放不下最長詞 → 回卡片，避免過度擁擠。"""
    if not (3 <= len(head) <= 5) or not body:
        return False
    n = len(head)
    avail = width - n * 0.6
    mean = [max(1.0, sum(_dw(r[j]) for r in body if j < len(r)) / len(body)) for j in range(n)]
    token = [max([max((_dw(x) for x in re.split(r'[ 、，,；／<>]|br', r[j])), default=0) for r in body if j < len(r)] + [_dw(head[j])]) for j in range(n)]
    w = [max(min(tk, 6.0), avail * m / sum(mean)) for m, tk in zip(mean, token)]
    k = avail / sum(w)
    w = [x * k for x in w]
    if min(w) < 2.5:
        return False
    for r in body:
        lines = max((sum(max(1, int(_dw(seg) / w[j]) + (1 if _dw(seg) % w[j] else 0)) for seg in re.split(r'<br\s*/?>', r[j])) for j in range(min(n, len(r)))), default=1)
        if lines > max_lines:
            return False
    return True


def render_table(rows):
    if not rows: return ''
    rows = norm_table(rows)  # 261004 RaggedTableLaw
    head, body = rows[0], rows[1:]
    cell = lambda c: (lambda cb, t: cb + mark(t))(*cbox(c))  # 261009 CheckboxLaw：儲存格首 `[ ]` → 勾選框
    cmp_ = not HANDOUT and META.get('compact_tables') and compact_ok(head, body)
    mf = None if HANDOUT or cmp_ else n2p_layout.matrix_fit(rows, compact_ok, stack_wide, disp_w)  # 261104 MatrixFitLaw：短格矩陣 緊湊表 ≻ 轉置表 ≻ 卡片
    if isinstance(mf, list): return render_table(mf).replace('<table class="tbl', '<table class="tbl tr', 1)
    cmp_ = cmp_ or mf is True
    if HANDOUT or cmp_ or (len(head) <= 2 and not stack_wide(head, body)):
        # 261016 ShortColLaw：整欄皆短詞（≤ 8 字、無空白，如年份、編號）→ 不折行、欄寬貼內容（p56「20／25」拆兩行事故）
        nw = [j for j in range(len(head)) if body and all(len(re.sub(r'[*`]', '', r[j]).strip()) <= 8 and ' ' not in r[j].strip() for r in body if j < len(r))]
        ncls = lambda j: ' class="nw"' if j in nw else ''
        th = ''.join(f'<th{ncls(j)}>{mark(c)}</th>' for j, c in enumerate(head))
        tb = ''.join('<tr>' + ''.join(f'<td{ncls(j)}>{cell(c)}</td>' for j, c in enumerate(r)) + '</tr>' for r in body)
        thead = f'<thead><tr>{th}</tr></thead>' if any(c.strip() for c in head) else ''  # 261015：空表頭不畫表頭列
        return f'<table class="tbl{" cmp" if cmp_ else ""}">{thead}<tbody>{tb}</tbody></table>'
    # 261009：首欄全是單獨勾選框（待辦表）⇒ 卡片標題＝勾選框＋第二欄，不讓「[ ]」當標題
    k = 2 if body and len(head) >= 3 and all(CB.fullmatch(r[0].strip() + ' ') for r in body) else 1
    cards = []
    for r in body:
        cells = ''.join((f'<div class="tc"><div class="tk">{mark(head[j])}</div>' if j < len(head) and head[j].strip() else '<div class="tc">') + f'<div class="tv">{cell(c)}</div></div>'
                        for j, c in enumerate(r) if j >= k)
        cards.append(f'<div class="tcard"><div class="tt">{"".join(cell(c) for c in r[:k])}</div>{cells}</div>')
    thead = '' if not any(c.strip() for c in head) else '<div class="thead">' + '｜'.join(mark(c) for c in head) + '</div>'  # 261015：空表頭（轉置成一列一卡）不畫標籤列
    return f'<div class="table{" stack" if len(head) == 2 else ""}">' + thead + ''.join(cards) + '</div>'  # 261016 WideTableStackLaw：兩欄長表堆疊


HAS_MERMAID = False
MERMAID_JS = os.path.expanduser('~/.local/share/note-to-pdf/mermaid.min.js')  # spec §7：npm pack mermaid@11 → dist/mermaid.min.js
HAS_MATH = False
MATHJAX_JS = os.path.expanduser('~/.local/share/note-to-pdf/mathjax-tex-svg.js')  # spec §13：npm pack mathjax@3 → es5/tex-svg.js


def render_fence(units, role):
    """圍欄：單行長文（多為使用者貼上的引用）→ 引用框；多行 → 資料區（樹／宮位卡／tab 列）。"""
    texts = [(TEXT.get(k, t), ln) for k, t, ln in units]
    src_lines = [(x, ln) for t, ln in texts for x in t.split('\n')]
    xs = [x for x, _ in src_lines]
    kind = fence_kind(units[0][1], xs)
    if kind == 'mermaid':  # 261005 DiagramLaw：瀏覽器端 Mermaid 渲染成 SVG（MERMAID_JS），取代會被版寬擠爛的 ASCII 流程圖
        global HAS_MERMAID
        HAS_MERMAID = True
        return '<pre class="mermaid">' + html.escape('\n'.join(xs[1:]).strip('\n')) + '</pre>'
    if kind == 'math':  # 261015 MathLaw：LaTeX → MathJax SVG（無文字層，不受 G4 字級掃描）
        global HAS_MATH
        HAS_MATH = True
        return '<div class="math-d">' + html.escape('\\[' + '\n'.join(xs[1:]).strip('\n') + '\\]') + '</div>'
    if kind == 'card':  # 261016 EventCardLaw（fate-analysis i31 增量）：事件卡片，文字逐字保留、只換版面
        return render_cards(xs[1:])
    if kind == 'code':  # 261009：首行為圍欄語言標記（```bash → 'bash'）時不顯示，免得被當指令照抄
        body = code_body(xs)
        lines = '\n'.join(body).strip('\n').split('\n')  # 261010：逐行包 .ln（區塊元素自帶換行，span 間不可再夾 \n，否則 pre-wrap 多出空行），CSS 做續行縮排
        return '<pre class="code">' + ''.join(f'<span class="ln">{html.escape(x)}</span>' for x in lines) + '</pre>'
    if kind == 'prose' or (len(units) == 1 and len(units[0][1]) >= 200):
        # 261004：圍欄內的 --- 是貼上內容自帶的分隔線（頂層才是問答分段符）⇒ 照分隔線渲染，不顯示字面
        src_lines = [('----' if x.strip() == '---' else x, ln) for x, ln in src_lines]
        return '<div class="guide"><div class="guide-t">（引用內容）</div>' + render_lines(src_lines, 'ai') + '</div>'
    if any(x.startswith('\t') for x in xs) and not any('\t' in x.lstrip('\t') for x in xs):
        rows = ''.join(f'<div class="tn t{min(len(x) - len(x.lstrip(chr(9))), 4)}">{mark(x.strip())}</div>' for x in xs if x.strip())
        return f'<div class="tree">{rows}</div>'
    out, blk = [], []
    def flush():
        if not blk: return
        if '【' in blk[0] and len(blk[0]) <= 20:
            out.append('<div class="palace"><div class="ph">' + mark(blk[0]) + '</div>' + ''.join(f'<div>{mark(x)}</div>' for x in blk[1:]) + '</div>')
        else:
            for x in blk:
                out.append('<div class="crow">' + ''.join(f'<span>{mark(c)}</span>' for c in x.split('\t')) + '</div>' if '\t' in x else f'<div class="cline">{mark(x)}</div>')
        blk.clear()
    for x in xs:
        if not x.strip(): flush(); continue
        if '【' in x and len(x) <= 20 and blk: flush()
        blk.append(x)
    flush()
    return '<div class="chart">' + '\n'.join(out) + '</div>'


CARD_KEY = re.compile(r'^(經過|當時|盤上|感受|狀況|備註)：(.*)$')
CARD_KCLS = {'當時': 'k-feel', '感受': 'k-feel', '狀況': 'k-feel', '盤上': 'k-chart'}
CARD_GAP = ('年份未填', '地點未填')


def card_link(t):
    """「盤上：」行內「第 N 輪」→ 跳到該輪標題（DocRoundLaw：N＝顯示序號，錨點用原輪號）。"""
    m = re.search(r'第\s*(\d+)\s*輪', t)
    if not m:
        return mark(t)
    n, raw = int(m.group(1)), None
    for r_ in range(1, 400):
        if r_ not in DOC_ROUNDS and r_ - sum(1 for d in DOC_ROUNDS if d < r_) == n:
            raw = r_
            break
    return mark(t[:m.start()]) + f'<a class="evc-link" href="#r{raw or n}">{mark(m.group(0))}</a>' + mark(t[m.end():])


def render_cards(xs):
    """261016 EventCardLaw：```event-card 圍欄（fate-analysis 事件卡）→ 卡片。空行分隔多張；每張第一行「時間｜年紀｜地點」
    （時間＋年紀→膠囊、地點→標籤；「年份未填／地點未填」灰底虛線）、第二行標題、其後「經過：／當時：／盤上：」各一行（標籤徽章）。"""
    cards, blk = [], []
    for x in xs + ['']:
        if x.strip():
            blk.append(x.strip()); continue
        if not blk:
            continue
        head = (blk[0].split('｜') + ['', '', ''])[:3]
        t, age, place = (y.strip() for y in head)
        when = (f'<span class="evc-when{" evc-gap" if t in CARD_GAP else ""}">{mark(t)}'
                + (f'<span class="evc-age">{mark(age)}</span>' if age else '') + '</span>')
        pl = f'<span class="evc-place{" evc-gap" if place in CARD_GAP else ""}">{mark(place)}</span>' if place else ''
        rows = [f'<div class="evc-t">{mark(blk[1])}</div>'] if len(blk) > 1 else []
        for y in blk[2:]:
            m = CARD_KEY.match(y)
            if m:
                k, v = m.groups()
                rows.append(f'<div class="evc-r"><span class="evc-k {CARD_KCLS.get(k, "")}">{html.escape(k)}</span>'
                            f'{card_link(v) if k == "盤上" else mark(v)}</div>')
            else:
                rows.append(f'<div class="evc-r">{mark(y)}</div>')
        cards.append(f'<div class="evc"><div class="evc-h">{when}{pl}</div>{"".join(rows)}</div>')
        blk = []
    return '<div class="evcs">' + ''.join(cards) + '</div>'


def render_segment(s, e, role):
    global CUR_REFS
    CUR_REFS = refs_of(L[s:e])
    parts, text_buf, fence_buf, cur_f = [], [], [], None
    def flush_text():
        if text_buf: parts.append(render_lines(text_buf, role)); text_buf.clear()
    def flush_fence():
        if fence_buf: parts.append(render_fence(list(fence_buf), role)); fence_buf.clear()
    for key, kind, t, ln, fid in walk_units(L, s, e):
        if kind == 'fence':
            flush_text()
            if cur_f is not None and fid != cur_f: flush_fence()
            cur_f = fid; fence_buf.append((key, t, ln))
        else:
            flush_fence()
            if t.strip():
                for x in TEXT.get(key, t).split('\n'):  # 句末黏住的 md 標題（…？## 標題）拆成新行
                    for y in re.split(r'(?<=[？。：！?!:])\s*(?=#{2,4}\s)', x):
                        text_buf.append((y, ln))
    flush_text(); flush_fence()
    for rel_cap in [rc for ln in range(s + 1, e + 1) for rc in by_line.get(ln, [])]:
        if not any(f'data-img="{html.escape(rel_cap[0])}"' in p for p in parts):
            parts.append(gallery([rel_cap]))
    return ''.join(parts)


# ---------- 組裝 ----------
segs = segments(L)
mode = MAN['mode']
ai_label, user_label = CONV(META.get('ai_label', 'AI 回覆')), CONV(META.get('user_label', '我的提問'))
rounds = {int(k): CONV(v) for k, v in (META.get('rounds') or {}).items()}
body, toc = [], []
# 261015 DocRoundLaw（fate-analysis i29 增量；只新增、不改既有預設）：meta.doc_rounds＝[輪號]（1 起，同 meta.rounds 鍵）⇒ 該輪是「資料頁」不是提問：
#   提問段不畫橘色提問泡泡與「提問 Qn」徽章、回覆段不畫「AI 回覆 An」徽章，兩段都以 doc 卡片呈現（文字照常進 G1 逐字驗收）；
#   輪標膠囊顯示 meta.doc_round_label（預設「資料」），其後各輪顯示序號扣掉前面的資料頁數；未設 doc_rounds ⇒ 行為與先前完全相同。
def first_line(seg):  # 261016：未給 meta.rounds ⇒ 取提問第一個非空行前 18 字（原取 seg[0]＝分隔線後空行，目錄只剩「第 N 輪」）
    x = next((y for y in seg if y.strip()), '')
    return re.sub(r'\s+', ' ', re.sub(r'[*_`#>]+', '', x)).strip()[:18]


if mode == 'qa' and rounds and max(rounds) > (len(segs) + 1) // 2:  # MetaCarryLaw：帶回的舊小標多於現有輪數（md 曾刪輪）⇒ 提示
    print(f'WARN meta.rounds 有 {max(rounds)} 輪小標，但 md 只有 {(len(segs) + 1) // 2} 輪；請核對小標是否錯位', file=sys.stderr)
if mode == 'qa' and not (META.get('title') and rounds):  # MetaCarryLaw 封面完整度：問答版缺短標題或小標 ⇒ 提示（v4 事故時五閘全過、無人察覺）
    print(f'WARN 封面資料不完整：meta 缺 {[k for k in ("title", "rounds") if not META.get(k)]} ⇒ 封面標題退回 frontmatter 長句、目錄無小標；請補 meta.json（或確認 md n2p 標記）', file=sys.stderr)
DOC_ROUNDS = {int(x) for x in (META.get('doc_rounds') or [])} if mode == 'qa' else set()
DOC_LABEL = CONV(META.get('doc_round_label') or '資料')
for idx, (s, e) in enumerate(segs):
    role = ('user' if idx % 2 == 0 else 'ai') if mode == 'qa' else 'doc'
    inner = render_segment(s, e, role)
    imgs = by_seg.get(idx, [])
    att = gallery(imgs, META.get('attach_titles', {}).get(str(idx)) or f'附圖（{len(imgs)} 張）') if imgs else ''
    n_raw = idx // 2 + 1
    if DOC_ROUNDS and n_raw in DOC_ROUNDS:
        if role == 'user':
            title = rounds.get(n_raw) or first_line(L[s:e])
            toc.append(f'<a href="#r{n_raw}"><b>{html.escape(DOC_LABEL)}</b>{mark_plain(title)}</a>')
            body.append(f'<div class="round-h" id="r{n_raw}"><span>{html.escape(DOC_LABEL)}</span>{mark_plain(title)}</div>')
        body.append(f'<section class="turn doc" id="s{idx}"><div class="card">{inner}{att}</div></section>')
        continue
    dn = n_raw - sum(1 for d in DOC_ROUNDS if d < n_raw)   # DocRoundLaw：顯示序號扣掉前面的資料頁（無 doc_rounds 時 dn＝原輪號）
    if role == 'user':
        n = idx // 2 + 1
        title = rounds.get(n) or first_line(L[s:e])
        toc.append(f'<a href="#r{n}"><b>第 {dn} 輪</b>{mark_plain(title)}</a>')
        body.append(f'<div class="round-h" id="r{n}"><span>第 {dn} 輪</span>{mark_plain(title)}</div>')
        body.append(f'<section class="turn user" id="s{idx}"><div class="who"><span class="badge ub">{html.escape(user_label)} Q{dn}</span></div>'
                    f'<div class="bubble">{inner}{att}</div></section>')
    elif role == 'ai':
        n = idx // 2 + 1
        body.append(f'<section class="turn ai" id="s{idx}"><div class="who"><span class="badge ab">{html.escape(ai_label)} A{dn}</span></div>'
                    f'<div class="card">{inner}{att}</div></section>')
    else:
        body.append(f'<section class="turn doc" id="s{idx}"><div class="card">{inner}{att}</div></section>')

title = CONV(META.get('title') or frontmatter(MAN['md']) or MAN['stem'])
used = {m.group('term') for m in TOKEN.finditer(FULL) if m.lastgroup == 'term'}
legend_terms = ''.join(f'<span class="k{i+1}">{html.escape(CONV(c["label"]))}</span> ' for i, c in enumerate(cats)
                       if any(CONV(t).lower() in u.lower() for t in c['terms'] for u in used))  # 圖例只列文中實際出現的類別
legend = ('<div class="legend"><div class="lg-t">顏色圖例</div>'
          + (f'<span class="badge ub">{html.escape(user_label)}</span> <span class="badge ab">{html.escape(ai_label)}</span><br>' if mode == 'qa' and any(k // 2 + 1 not in DOC_ROUNDS for k in range(0, len(segs), 2)) else '')  # 261104：全為資料頁（命盤 doc_rounds）⇒ 不列提問／回覆膠囊
          + f'<span class="hl">「重點關鍵句」</span> {legend_terms}<span class="time">年份／年齡</span> '
          '<span class="money">金額／分數</span>' + (' <span class="imgref">[原文圖片代號]</span>' if re.search(r'\[image_', FULL) else '') + '</div>')
tocs = f'<div class="toc">{"".join(toc)}</div>' if toc else ''
css = open(os.path.join(HERE, f'style-{PROFILE}.css'), encoding='utf-8').read()
MERMAID_TAG = ''
if HAS_MERMAID:
    if not os.path.exists(MERMAID_JS):
        sys.exit(f'缺 {MERMAID_JS}：依 spec §7 執行 npm pack mermaid@11 並取 package/dist/mermaid.min.js 放到該路徑')
    # 手機版窄欄 ⇒ 由上而下；字型、配色沿用本文件（StyleLock：只在此處定義）
    MERMAID_TAG = (f'<script src="file://{MERMAID_JS}"></script><script>mermaid.initialize({{startOnLoad:false, theme:"base", '
                   'flowchart:{htmlLabels:true, useMaxWidth:true, curve:"basis", rankSpacing:26, nodeSpacing:22, padding:8}, themeVariables:{fontFamily:"Noto Sans CJK TC", fontSize:"13px", '
                   'primaryColor:"#f3eefb", primaryBorderColor:"#8a63c9", primaryTextColor:"#262a33", lineColor:"#5b2a86"}});</script>')
    if HANDOUT:  # 講義版：深藍灰、字級 ≥11pt（15px）
        MERMAID_TAG = (f'<script src="file://{MERMAID_JS}"></script><script>mermaid.initialize({{startOnLoad:false, theme:"base", '
                       'flowchart:{htmlLabels:true, useMaxWidth:true, curve:"linear", rankSpacing:26, nodeSpacing:22, padding:8}, themeVariables:{fontFamily:"DFKai-SB, 標楷體, Noto Serif CJK TC", fontSize:"15px", '
                       'primaryColor:"#EEF2F7", primaryBorderColor:"#2E4A6B", primaryTextColor:"#1b1f27", lineColor:"#2E4A6B"}});</script>')
if HAS_MATH:
    if not os.path.exists(MATHJAX_JS):
        sys.exit(f'缺 {MATHJAX_JS}：依 spec §13 執行 npm pack mathjax@3 並取 package/es5/tex-svg.js 放到該路徑')
    MERMAID_TAG += ('<script>window.MathJax={tex:{inlineMath:[["\\\\(","\\\\)"]]},svg:{fontCache:"local",mtextInheritFont:true},startup:{typeset:false}};</script>'
                    f'<script src="file://{MATHJAX_JS}"></script>')
if HANDOUT:  # 講義版：無封面頁／圖例／目錄卡，首頁直接標題區＋正文
    head_html = (f'<div class="doc-head"><div class="c-sub">{html.escape(CONV(META.get("subtitle", "")))}</div>'
                 f'<h1>{html.escape(title)}</h1><div class="c-tags">{html.escape(CONV(META.get("tags", "")))}</div></div>')
else:
    head_html = (f'<div class="cover"><div class="c-sub">{html.escape(CONV(META.get("subtitle", "")))}</div><h1>{html.escape(title)}</h1>\n'
                 f'<div class="c-tags">{html.escape(CONV(META.get("tags", "")))}</div><div class="c-note">原文逐字保留，僅補標點符號與段落換行；分隔線、引用編號改以版面呈現</div>{legend}{tocs}</div>')
doc = f'''<!doctype html><html lang="{LOCALE or 'zh'}"><head><meta charset="utf-8"><title>{html.escape(title)}</title><style>{css}</style></head>
<body class="{PROFILE}">{head_html}
{"".join(body)}{MERMAID_TAG}</body></html>'''
open(os.path.join(W, f'out.{PROFILE}.html'), 'w', encoding='utf-8').write(doc)
if A.html_only:
    sys.exit(0)

def default_out_dir(md):
    """SameNameLaw: {C}/references/{sub}/x.md -> {C}/resources/{sub}/；否則沿用配圖目錄或 md 同層。"""
    parts = os.path.abspath(md).split(os.sep)
    if 'references' in parts[:-1]:
        i = len(parts) - 1 - parts[:-1][::-1].index('references') - 1
        return os.sep.join(parts[:i] + ['resources'] + parts[i + 1:-1])
    return MAN['images_dir'] or os.path.dirname(MAN['md'])
out_dir = os.path.dirname(A.out) if A.out else default_out_dir(MAN['md'])
os.makedirs(out_dir or '.', exist_ok=True)
out = A.out or os.path.join(out_dir, MAN['stem'] + edition_label(MAN['stem'], PROFILE) + '.pdf')
REV_FROM = None
if A.rev:  # 261008 RevLaw：x.pdf（未版本）→ x_v1.pdf；x_vN.pdf 取最大 N → 本次 x_v{N+1}.pdf（最大號＝最新）
    import glob
    base = out[:-4]
    vers = [int(m.group(1)) for f in glob.glob(glob.escape(base) + '_v*.pdf') for m in [re.search(r'_v(\d+)\.pdf$', f)] if m]
    # 261011 OutputNameLaw：新式帶標籤未版本檔優先；否則舊式（專業版）／（電腦版）未版本檔併入 handout 版次鏈。
    # 舊無標籤 {stem}.pdf 不併：可能是 note-from-pdf 的來源 PDF（同 stem），改名會毀掉來源檔。
    # 261012：同版型「另一語系標籤」未版本檔（如英數 stem 的舊（手機筆記版）.pdf，產於 ' (pocket)' 規則之前）亦併入版次鏈。
    zh_l, en_l = EDITION_LABEL[PROFILE]
    alt = f' ({en_l})' if edition_label(MAN['stem'], PROFILE).startswith('（') else f'（{zh_l}）'
    legacy = [os.path.join(out_dir, MAN['stem'] + s + '.pdf') for s in (alt,) + (('（專業版）', '（電腦版）') if PROFILE == 'handout' else ())]
    src = out if os.path.exists(out) else next((x for x in legacy if os.path.exists(x)), None)
    if src:
        REV_FROM = (src, f'{base}_v{max(vers) + 1 if vers else 1}.pdf')
        vers.append(int(REV_FROM[1][len(base) + 2:-4]))
    out = f'{base}_v{max(vers) + 1 if vers else 1}.pdf'
from playwright.sync_api import sync_playwright
foot = ('<div style="width:100%;font-size:14px;color:#9aa3ad;text-align:center;font-family:sans-serif;position:relative;top:0.6mm">'  # 261009 ReadFloorLaw：14px＝10.5pt 標籤層下限；261012 FooterGapLaw：padding-top 讓頁碼與內容框隔開（跨頁框貼頁碼）
        '<span class="pageNumber"></span> / <span class="totalPages"></span></div>')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    content_w, content_h = edition_content_px(PROFILE)  # 內容框＝頁寬／高－邊界（mm→px）
    pg.set_viewport_size({'width': int(content_w), 'height': 1200}); pg.emulate_media(media='print')
    pg.goto('file://' + os.path.join(W, f'out.{PROFILE}.html')); pg.wait_for_timeout(800)
    if HAS_MERMAID:  # 渲染後 DOM 回寫 out.html，讓 G1 驗到圖內標籤
        pg.evaluate('async () => { await mermaid.run({querySelector: "pre.mermaid"}); }'); pg.wait_for_timeout(300)
    if HAS_MATH:
        pg.evaluate('async () => { await MathJax.startup.promise; await MathJax.typesetPromise([...document.querySelectorAll(".math-d, .math-i")]); }')
    if HAS_MERMAID or HAS_MATH:
        open(os.path.join(W, f'out.{PROFILE}.html'), 'w', encoding='utf-8').write(pg.content())
    n2p_layout.ascii_fit(pg)  # 261104 AsciiFitLaw
    overflow = pg.evaluate('''(w) => [...document.querySelectorAll('body *')]
        .filter(e => e.getBoundingClientRect().right > w + 2 && !e.closest('pre'))
        .slice(0, 8).map(e => e.className + ': ' + (e.textContent || '').slice(0, 40))''', content_w)
    # PageBreakLaw：量高後加 class——一頁放得下者整塊不拆（.fit，移下頁），超過者才可拆（.long）；前導語與之同頁（.keep-next）
    # 表格（table.tbl）兩版皆量：手機版 ≤2 欄仍是真表格（261016 p76 前瞻取相表被頁界切開事故）；卡片表本就逐卡不拆；程式碼框兩版皆量（261010）
    pagination = pg.evaluate('''([h, sel]) => [...document.querySelectorAll(sel)].map(t => {
        t.classList.add(t.getBoundingClientRect().height <= h ? 'fit' : 'long');
        const p = t.previousElementSibling;
        if (p && /^(P|BLOCKQUOTE)$/.test(p.tagName) || (p && p.classList.contains('li'))) p.classList.add('keep-next');
        return t.tagName.toLowerCase() + '.' + (t.classList.contains('fit') ? 'fit' : 'long') + (t.classList.contains('long') ? ':' + Math.round(t.getBoundingClientRect().height) + 'px' : '');
    })''', [content_h - 4, 'table.tbl, pre.code, pre.ascii'])
    fig_over = pg.evaluate('''(h) => [...document.querySelectorAll('figure')].filter(f => f.getBoundingClientRect().height > h).map(f => (f.getAttribute('data-img') || '') + ':' + Math.round(f.getBoundingClientRect().height))''', content_h - 4)  # 261102 FigFitLaw
    json.dump({'fig_over': fig_over, 'content_w_px': content_w, 'overflow': overflow, 'pagination': {k: sum(x.split(':')[0] == k for x in pagination) for k in sorted(set(x.split(':')[0] for x in pagination))}, 'long': [x for x in pagination if ':' in x]}, open(os.path.join(W, f'layout.{PROFILE}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    if HANDOUT:  # 頁尾：文件名（frontmatter title）／日期／第 X 頁／共 Y 頁；11pt（=14.67px）不低於全文下限
        foot = ('<div style="width:100%;padding:0 22mm;font-family:\'DFKai-SB\',\'標楷體\',\'Noto Serif CJK TC\',serif;font-size:14.67px;color:#2E4A6B;line-height:1.35">'
                '<div style="border-top:0.5pt solid #9aa9bd;padding-top:5px;display:flex;justify-content:space-between;align-items:baseline">'
                f'<span>{html.escape(title)}</span></div>'
                '<div style="display:flex;justify-content:space-between;margin-top:1px">'
                f'<span>{datetime.date.today().isoformat()}</span><span>第 <span class="pageNumber"></span> 頁／共 <span class="totalPages"></span> 頁</span></div></div>')
    n2p_layout.print_fixed(pg, out, foot)  # 261104 WidowFixLaw／FigCapLaw：出檔後自查殘句頁／圖說落頁，修後重出 ≤2 次
    b.close()
if REV_FROM:  # 建置成功後才改名舊檔（失敗不動原檔）
    os.rename(*REV_FROM); print(f'↪ 舊版改名：{os.path.basename(REV_FROM[0])} → {os.path.basename(REV_FROM[1])}')
json.dump({'pdf': out, 'profile': PROFILE, 'presets': PRESET_LOG}, open(os.path.join(W, f'last_build.{PROFILE}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
print(out)
