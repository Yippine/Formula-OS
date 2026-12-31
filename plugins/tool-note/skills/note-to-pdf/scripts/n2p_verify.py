#!/usr/bin/env python3
"""note-to-pdf Step 5：五閘機械驗收（exit 0＝全過；1＝有閘失敗）。
G1 原文一致｜G2 標點覆蓋｜G3 圖片覆蓋｜G4 無縮版｜G5 字形一致。用法：n2p_verify.py <work> [--template pocket|handout] [--mark]"""
import argparse, json, os, re, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n2p_common import ascii_blocks
from n2p_common import load_md, segments, walk_units, needs_punct, locale_converter, norm, CJK, PUNCT_CHARS, view, fence_kind, default_work, IMGEMBED, mermaid_labels, FENCE_LANG, EDITIONS, resolve_edition, resolve_edition_auto, visual_candidates, DMATH, math_spans

# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


SAMPLES_LIST = str(_aic_cfg('note-to-pdf-samples.yaml'))   # 帳本實例（values.paths）；舊 .txt 一行一路徑僅作回退
SAMPLES_LIST_TXT = str(_aic_cfg('note-to-pdf-samples.txt'))


def _load_samples():
    if os.path.exists(SAMPLES_LIST):
        import yaml
        d = yaml.safe_load(open(SAMPLES_LIST, encoding='utf-8')) or {}
        return [p for p in ((d.get('values') or {}).get('paths') or []) if p]
    if os.path.exists(SAMPLES_LIST_TXT):
        return [l.strip() for l in open(SAMPLES_LIST_TXT, encoding='utf-8') if l.strip() and not l.startswith('#')]
    return None


def regress():
    """DisplayViewIterationLaw：對 SAMPLES_LIST 逐檔重跑 scan→build→verify（零 LLM 段），回歸 view() 改動不破壞既有樣本。
    需 text.json/placement.json/meta.json 既存於各檔對應 work（沿用上次 DataFill 產物），僅重測 build+verify 本身。"""
    paths = _load_samples()
    if paths is None:
        print(f'❌ 找不到樣本清單 {SAMPLES_LIST}（見 note-to-pdf-spec §8 DisplayViewIterationLaw）'); return 1
    here = os.path.dirname(os.path.abspath(__file__))
    allok = True
    for md in paths:
        stem = os.path.splitext(os.path.basename(md))[0]
        w = default_work(stem)
        if not os.path.exists(md):
            print(f'⚠️ 跳過（檔案不存在）: {md}'); continue
        if not os.path.exists(os.path.join(w, 'manifest.json')):  # 261001：work 隨 job 清除 ⇒ 自動重掃（md 已潤稿即可零 LLM 重建；未潤稿者 G2 會報未加工）
            subprocess.run([sys.executable, os.path.join(here, 'n2p_scan.py'), md, '--work', w], capture_output=True, text=True)
        r1 = subprocess.run([sys.executable, os.path.join(here, 'n2p_build.py'), w, '--out', os.path.join(w, 'regress.pdf')],
                            capture_output=True, text=True)  # 261001：回歸輸出恆落 work，MUST NOT 覆蓋容器內正式 PDF
        r2 = subprocess.run([sys.executable, os.path.join(here, 'n2p_verify.py'), w], capture_output=True, text=True)
        ok = r2.returncode == 0
        allok &= ok
        print(f'{"✅" if ok else "❌"} {stem}' + ('' if ok else '\n' + r2.stdout))
    return 0 if allok else 1


ap = argparse.ArgumentParser()
ap.add_argument('work', nargs='?')
ap.add_argument('--pc', action='store_true', help='電腦版（A4）＝A4 族預設版型，目前即 handout')
ap.add_argument('--template', choices=EDITIONS, help='版型：pocket＝手機筆記版（預設）；handout＝講義版（A4、標楷體、emoji 移除）；brief＝簡報手冊版（閘門由 build 內建）')
ap.add_argument('--regress', action='store_true', help='DisplayViewIterationLaw：對樣本清單逐檔回歸驗收')
ap.add_argument('--mark', action='store_true', help='261008 RevLaw：五閘全過 ⇒ 於 md frontmatter 寫 n2p 標記（產生器／版次／版型／meta／placement，供日後 --rev 重生）')
ap.add_argument('--data', action='store_true', help='資料閘：只驗 text.json（G1 單元級＋G2），免 build；TypoGate／WriteBack 前必過')
A = ap.parse_args()
if A.regress:
    sys.exit(regress())
if not A.work:
    ap.error('work 為必填（除非使用 --regress）')
W = A.work
MAN = json.load(open(os.path.join(W, 'manifest.json'), encoding='utf-8'))
PROFILE, _ = resolve_edition_auto(A.template, A.pc, MAN['md']); HANDOUT = PROFILE == 'handout'  # 261110 EditionPickLaw：與 build 同判
if PROFILE == 'brief':  # 261111 BriefLaw：簡報手冊版閘門（GT 目錄頁碼／G1 段首在 PDF／G3 插圖上版／G4 字級）由 n2p_brief 於 build 內建，此處只讀結果
    _bb = json.load(open(os.path.join(W, 'last_build.brief.json'), encoding='utf-8')) if os.path.exists(os.path.join(W, 'last_build.brief.json')) else None
    if not _bb:
        sys.exit('❌ 找不到 last_build.brief.json：先跑 n2p_build.py --template brief')
    _bad = {k: v for k, v in _bb['gates'].items() if v}
    print('✅ brief 閘門全過（GT／G1／G3／G4）' if not _bad else f'❌ brief 閘門未過：{_bad}'); print(_bb['pdf'])
    sys.exit(1 if _bad else 0)
jl = lambda n, d: json.load(open(os.path.join(W, n), encoding='utf-8')) if os.path.exists(os.path.join(W, n)) else d
TEXT, PLACE, TARGETS = {k: v for k, v in jl('text.json', {}).items() if v is not None}, jl('placement.json', {}), jl('targets.json', {})
BUILD, LAYOUT = jl(f'last_build.{PROFILE}.json', {}), jl(f'layout.{PROFILE}.json', {})
code, CONV = locale_converter()
L = [CONV(x) for x in load_md(MAN['md'])]
L_CONV = L  # 字形轉換計數用（講義版剝 emoji 前；剝後長度改變，逐字比對會錯位）
if HANDOUT:  # 講義版：emoji 移除屬顯示層白名單，預期值同步剝除
    from n2p_common import strip_emoji
    L = [strip_emoji(x) for x in L]
    TEXT = {k: strip_emoji(v) for k, v in TEXT.items()}
    TARGETS = {k: dict(v, text=strip_emoji(v['text'])) for k, v in TARGETS.items()}
res = {}

# G1 原文一致：單元級 + 段級（HTML 去版面標籤後）
bad_units = [k for k, v in TEXT.items() if k in TARGETS and norm(CONV(TARGETS[k]['text'])) != norm(CONV(v))]


def g2():
    """G2 標點覆蓋：需標點單元皆已加工，且無「中文 空格 中文」殘留（260929：反引號引用以佔位符取代，免把「其中 `…` 不是」誤併成殘留）；
    提問分段只能切在句末（。？！…」）之後，段尾是逗號類 ⇒ 切點錯（同句被拆）或該處應改句號。"""
    miss = [k for k, v in TARGETS.items() if k not in TEXT]
    spaced = [t for t in jl('typos.json', []) + jl('typos.pending.json', []) if ' ' in t['wrong']]  # 261001：漢字間多餘空格已列錯字候選 ⇒ 不算殘留

    def body(s):
        for t in spaced:
            s = s.replace(t['wrong'], t['right'])
        return re.sub(r'`[^`]*`', '`', s)
    residue = [k for k, v in TARGETS.items() if 'punct' in v['need'] and k in TEXT and
               (re.search(f'[{CJK}] +[{CJK}]', body(TEXT[k])) or not re.search(f'[{re.escape(PUNCT_CHARS)}]', TEXT[k]))]
    badcut = [k for k, v in TARGETS.items() if 'paras' in v['need'] and k in TEXT and
              any(x.rstrip()[-1:] in '，、；：,;:' for x in TEXT[k].split('\n')[:-1] if x.strip())]
    # 261001：模板 ⑦⑧ 機械化——「嗎。」＝疑問句誤用句號；引導語（其中／有關…）後緊接句號再接引用＝語氣未完卻斷句
    badq = [k for k in TARGETS if k in TEXT and '嗎。' in TEXT[k]]
    badlead = [k for k in TARGETS if k in TEXT and re.search(r'(?:其中|有關|關於|例如|像是|比如)[。．.]\s*`', TEXT[k])]
    return (not miss and not residue and not badcut and not badq and not badlead,
            [f'未加工 {miss}'] * bool(miss) + [f'仍缺標點 {residue}'] * bool(residue) + [f'分段切在逗號後 {badcut}'] * bool(badcut)
            + [f'疑問句誤用句號 {badq}'] * bool(badq) + [f'引導語後誤加句號 {badlead}'] * bool(badlead))


if A.data:  # 資料閘（免 build）：Polish 的 text.json 在 TypoGate／WriteBack 前先過
    res = {'G1 原文一致（單元級）': (not bad_units, bad_units), 'G2 標點覆蓋': g2()}
    for k, (ok, why) in res.items():
        print(f'{"✅" if ok else "❌"} {k}' + ('' if ok else '：' + '；'.join(map(str, why))[:600]))
    sys.exit(0 if all(v[0] for v in res.values()) else 1)

from bs4 import BeautifulSoup
from n2p_verbatim import untranspose
soup = BeautifulSoup(open(os.path.join(W, f'out.{PROFILE}.html'), encoding='utf-8').read(), 'html.parser')
for sel in ['.badge', '.att', '.guide-t', '.tk', 'figure', '.refs-t', '.rp', 'sup.cite', '.src-t']:
    for e in soup.select(sel): e.decompose()
untranspose(soup)  # 261125 TransposeG1Law：MatrixFitLaw 轉置表（table.tr）轉回原列序再逐字比對，逐格內容仍須一字不差
bad_segs = []
for idx, (s, e) in enumerate(segments(L)):
    sec = soup.select_one(f'#s{idx}')
    fences = {}
    for key, kind, t, ln, fid in walk_units(L, s, e):
        if kind == 'fence': fences.setdefault(fid, []).append(t)
    fk = {f: fence_kind(ts[0], [y for t in ts for y in t.split('\n')]) for f, ts in fences.items()}
    code_fids = {f for f, k in fk.items() if k == 'code'}
    card_fids = {f for f, k in fk.items() if k == 'card'}  # 261016 EventCardLaw：首行語言標記 event-card 不顯示，其餘逐字
    # 261005 DiagramLaw：Mermaid 圍欄不進逐字序列，改驗「每個標籤都出現在渲染圖」（圖內順序由版面決定）
    mm_fids = sorted(f for f, k in fk.items() if k == 'mermaid')
    figs = sec.select('pre.mermaid') if sec else []
    for n, f in enumerate(mm_fids):
        got_fig = norm(figs[n].get_text()) if n < len(figs) else ''
        if n < len(figs) and not figs[n].select('svg'):
            bad_segs.append(f'段{idx}: Mermaid 圖 {n + 1} 未渲染（仍是原始碼）')
        for lab in mermaid_labels('\n'.join(fences[f])):
            if norm(lab) not in got_fig:
                bad_segs.append(f'段{idx}: Mermaid 標籤「{lab}」未出現在圖中')
    for fig in figs: fig.decompose()
    # 261015 MathLaw／261016 InlineMathLaw：公式不進逐字序列，改驗「應有式數＝成品式數 ∧ 每式皆已渲染成 SVG」（TeX 原始碼不出現在 PDF）
    mt_fids = sorted(f for f, k in fk.items() if k == 'math')
    n_math = len(mt_fids) + sum(len(math_spans(y)) + bool(DMATH.match(y)) for key, kind, t, ln, fid in walk_units(L, s, e)
                                if not (kind == 'fence' and fk.get(fid) in ('code', 'mermaid', 'math')) for y in t.split('\n'))
    maths = sec.select('div.math-d, span.math-i') if sec else []
    if len(maths) != n_math:
        bad_segs.append(f'段{idx}: 公式數 {len(maths)} ≠ 原文 {n_math}')
    for n, m in enumerate(maths):
        if not m.select('svg'):
            bad_segs.append(f'段{idx}: 公式 {n + 1} 未渲染（仍是 TeX 原始碼）「{m.get_text()[:20]}」')
    for m in maths: m.decompose()
    mm_fids = mm_fids + mt_fids
    buf, seen = [], set()  # 顯示視圖：與 build 共用 view()（分隔線／空項目／引用編號／md 連結）；code 圍欄原樣（首行語言標記剝除＝code_body）
    for key, kind, t, ln, fid in walk_units(L, s, e):
        if kind == 'fence' and fid in mm_fids: continue
        if kind == 'fence' and fid in card_fids and fid not in seen and t.strip().lower() == 'event-card':
            seen.add(fid); continue
        if kind == 'fence' and fid in code_fids and fid not in seen:
            seen.add(fid)
            if FENCE_LANG.fullmatch(t): continue
        buf.append(t if kind == 'fence' and fid in code_fids else
                   '\n'.join('' if kind == 'fence' and y.strip() == '---' else view(y) for y in t.split('\n')))  # 261004：圍欄內 --- 渲染為分隔線
    seg_txt = '\n'.join(x for x in '\n'.join(buf).split('\n') if not re.fullmatch(r'\s*\|[\s:\-|]+\|\s*', x))  # md 表格分隔列
    src = norm(re.sub(r'!\[[^\]]*\]\([^)]*\)', '', seg_txt))
    got = norm(sec.get_text()) if sec else ''
    if src != got:
        i = next((i for i in range(min(len(src), len(got))) if src[i] != got[i]), min(len(src), len(got)))
        bad_segs.append(f'段{idx}@{i}: 原「{src[max(0,i-8):i+12]}」≠ 成品「{got[max(0,i-8):i+12]}」')
res['G1 原文一致'] = (not bad_units and not bad_segs, bad_units + bad_segs)

res['G2 標點覆蓋'] = g2()

# G3 圖片覆蓋：資料夾每張都有落點，且 PDF 內嵌數 ≥ 圖片數
embedded = {os.path.basename(m.group(2)) for x in L for m in [IMGEMBED.match(x)] if m}  # 261004：md 內嵌圖＝已落位
unplaced = [i for i in MAN['images'] if i not in PLACE and os.path.basename(i) not in embedded]
emb = soup.select('[data-img]')  # figure 已被移除 → 改讀原 HTML
raw = open(os.path.join(W, f'out.{PROFILE}.html'), encoding='utf-8').read()
missing_html = [i for i in MAN['images'] if f'data-img="{i}"' not in raw.replace('&amp;', '&')]
_dimg = re.findall(r'<figure[^>]*data-img="([^"]+)"', raw.replace('&amp;', '&'))
_emb_n = {}
for _x in L:
    _m = IMGEMBED.match(_x.strip())
    if _m: _emb_n[os.path.basename(_m.group(2))] = _emb_n.get(os.path.basename(_m.group(2)), 0) + 1
# 261020 InlineDedupLaw：同圖放兩次（內嵌＋附圖區）＝敗；261104：md 本身多處內嵌同一圖（同一張命盤在第 3、6 輪各附一次）＝原文如此，不算重複
dup_html = sorted({x for x in _dimg if _dimg.count(x) > max(1, _emb_n.get(os.path.basename(x), 0))})
n_pdf = -1
if BUILD.get('pdf') and os.path.exists(BUILD['pdf']):
    import fitz
    d = fitz.open(BUILD['pdf']); n_pdf = sum(len(p.get_images()) for p in d)
res['G3 圖片覆蓋'] = (not unplaced and not missing_html and not dup_html and n_pdf >= len(MAN['images']),
                     [f'未指定落點 {unplaced}'] * bool(unplaced) + [f'HTML 缺 {missing_html}'] * bool(missing_html)
                     + [f'同圖重複放置 {dup_html}（placement 與 md 內嵌重疊）'] * bool(dup_html)
                     + [f'PDF 內嵌 {n_pdf} < {len(MAN["images"])}'] * (n_pdf < len(MAN['images'])))

# G4 無縮版：無元素溢出內容寬，且封面 h1 維持設定字級（Chromium 溢出時整份等比縮小，h1 會同步變小）
h1 = {'pocket': 25.0, 'handout': 22.0}[PROFILE]
cover = None
if n_pdf >= 0:
    cover = max(round(sp['size'], 1) for b in d[0].get_text('dict')['blocks'] for l in b.get('lines', []) for sp in l['spans'])
ok4 = not LAYOUT.get('overflow') and cover is not None and abs(cover - h1) <= 0.6
# 261009 ReadFloorLaw：手機筆記版標籤層 ≥10.5pt、唯一豁免＝引用上標 8.5pt ⇒ <8.4pt 即敗；講義版全文 ≥11pt（spec §1b）
floor, label = (11.0, 11.0) if HANDOUT else (8.4, 10.4)
import unicodedata
nk = lambda x: re.sub('[\u2e80-\u2eff]', '', norm(unicodedata.normalize('NFKC', x)))  # PDF 抽字含康熙部首相容字（⼿ U+2F3F，NFKC 可還原）與部首補充字（⻑ U+2ED1，NFKC 不還原 ⇒ 剔除後比對）
# 圖內文字（md 內嵌 SVG 示意圖、Mermaid 標籤）屬圖的設計，隨圖縮放 ⇒ 不計入下限閘，另列提示（改圖＝改 SVG／Mermaid 本身）
diag = set()
for x in L:
    m = IMGEMBED.match(x)
    if m and m.group(2).lower().endswith('.svg'):
        fp = os.path.join(os.path.dirname(MAN['md']), m.group(2))
        if os.path.exists(fp):
            diag |= {nk(re.sub(r'<[^>]+>', '', t)) for t in re.findall(r'<text\b[^>]*>(.*?)</text>', open(fp, encoding='utf-8').read(), re.S)}
diag |= {nk(lab) for blk in re.findall(r'^\s*```mermaid[^\n]*\n(.*?)^\s*```', '\n'.join(L), re.M | re.S) for lab in mermaid_labels(blk)}
diag |= {nk(view(L[k])) for a, b in ascii_blocks(L) for k in range(a, b)}  # 261104 AsciiFitLaw：二維 ASCII 圖隨框縮字，比照圖內字
diag.discard('')
_RAD = str.maketrans({'⺒': '巳', '⻑': '長', '⻄': '西', '⻝': '食', '⺠': '民', '⻘': '青', '⻤': '鬼', '⻢': '馬', '⻚': '頁', '⻆': '角', '⻌': '辶'})  # PDF 抽字的部首補充字（NFKC 不還原）
dk = lambda x: re.sub(r'[^\u3400-\u9fffA-Za-z0-9]', '', unicodedata.normalize('NFKC', x.translate(_RAD)))  # 261104：只比漢字＋英數（SVG「・」vs PDF「·」等標點字形差不致漏豁免）
diag_k = {dk(g) for g in diag} - {''}
tiny, small, in_diag = [], [], []
if n_pdf >= 0:
    for pno, pg in enumerate(d, 1):
        for b in pg.get_text('dict')['blocks']:
            for l in b.get('lines', []):
                for sp in l['spans']:
                    t = sp['text'].strip()
                    if t and sp['size'] < label - 0.05:
                        rec = f'p{pno} {sp["size"]:.1f}pt「{t[:12]}」'
                        if not re.search(r'[\u2e80-\u2fdf\u3400-\u9fffA-Za-z0-9]', t):  # 261104：無漢字／英數的符號字形（SVG 圓圈數字等抽成 ª¨­ 亂碼）＝圖形，不計字級
                            continue
                        if any(nk(t) and nk(t) in g for g in diag) or any(dk(t) in g for g in diag_k):
                            in_diag.append(rec)
                        else:
                            (tiny if sp['size'] < floor - 0.05 else small).append(rec)
if small:
    print(f'⚠️ 低於標籤層 {label}pt 的字 {len(small)} 處（應只剩引用上標）：{"；".join(small[:6])}')
if in_diag:
    print(f'⚠️ 示意圖內小字 {len(in_diag)} 處（不擋；需放大請改圖本身）：{"；".join(in_diag[:4])}')
ok4 = ok4 and not tiny
# 261102 FigFitLaw：圖高不得超過內容框；不得出現「只有標題、其餘全空」的頁（盤 B p6 事故）
# 261104 ShortPageLaw：≤15 字的頁若恰為一個完整非標題區塊（整句收尾語「祝順利！」、整張短卡）＝內容正常的短頁，不算空白；
# 只有「標題獨佔」或「上一頁殘句／殘卡落頁」（頁面文字只是某 md 行的片段）才擋
_blocks = {nk(view(x)) for x in L if x.strip() and not re.match(r'\s*#{1,6}\s', x) and not x.lstrip().startswith('|')}
_blocks.discard('')
whole_block = lambda tx: nk(tx) in _blocks
fig_over = LAYOUT.get('fig_over') or []
empty_pages = []
if n_pdf >= 0:
    for pno, pg in enumerate(d, 1):
        tx = re.sub(r'\d+\s*/\s*\d+', '', pg.get_text()).strip()
        if pno > 1 and len(re.sub(r'\s', '', tx)) <= 15 and not pg.get_images() and not whole_block(tx):
            empty_pages.append(f'p{pno}「{tx[:12]}」')
ok4 = ok4 and not fig_over and not empty_pages
res['G4 無縮版'] = (ok4, [f'圖超過內容框 {fig_over}'] * bool(fig_over) + [f'近乎空白頁 {empty_pages}'] * bool(empty_pages) + [f'溢出 {LAYOUT.get("overflow")}'] * bool(LAYOUT.get('overflow')) + [f'封面 h1 {cover}pt ≠ {h1}pt（整份被縮放）'] * (cover is None or abs(cover - h1) > 0.6)
                   + [f'字級低於下限 {floor}pt {len(tiny)} 處：{"；".join(tiny[:6])}'] * bool(tiny))

# G5 字形一致：成品文字經 locale 轉換後不再變動
txt = soup.get_text()
diff = sum(1 for a, b in zip(txt, CONV(txt)) if a != b)
conv_src = sum(1 for a, b in zip('\n'.join(load_md(MAN['md'])), '\n'.join(L_CONV)) if a != b)
res['G5 字形一致'] = (diff == 0, [f'殘留 {diff} 字未轉 {code}'] * bool(diff))

# 261001 提示（不擋）：數值列舉／區間只標到一半（「8、9 歲」只有「9 歲」上色）——色塊前緊貼「數字＋連接符」
half = re.findall(r'(\d+\s?[、～~\-–至到]\s?)<span class="(?:time|money)">([^<]{1,12})</span>', raw)
if half:
    print(f'⚠️ 半標色數值組 {len(half)} 處（例：{"；".join(a + b for a, b in half[:3])}）→ 補 n2p_build 的 time／money 前綴')
# 261015 SpotViewLaw（不擋）：圖表類頁＝驗收高風險頁 ⇒ 列出頁碼供 SpotView 必看（Mermaid／公式／表格改寫頁＋未改寫的 Visual 候選）
if n_pdf >= 0:
    pages = [nk(pg.get_text()) for pg in d]
    hooks = [(f'{c["kind"]}', c['head']) for c in visual_candidates(L)]
    hooks += [('mermaid', max(mermaid_labels(blk), key=len)) for blk in re.findall(r'^\s*```mermaid[^\n]*\n(.*?)^\s*```', '\n'.join(L), re.M | re.S) if mermaid_labels(blk)]  # 最長標籤＝最不易撞到正文
    for k, x in enumerate(L):
        if math_spans(x) or DMATH.match(x):  # 261016 InlineMathLaw：行內式／單行展示式以該行去式後文字定位
            hooks.append(('math', re.sub(r'\$[^$\n]*\$', ' ', x).strip() or next((y for y in reversed(L[max(0, k - 3):k]) if y.strip()), '')))
        if re.match(r'\s*```math\s*$', x):
            prev = next((y for y in reversed(L[max(0, k - 3):k]) if y.strip()), '')
            hooks.append(('math', prev))
    spot = []
    for kind, h in hooks:
        keys = [nk(c)[:8] for c in sorted(re.split(r'[\s*`#>|【】\[\]（）()]+', h), key=len, reverse=True) if len(nk(c)) >= 2][:2]  # 圖內字逐行斷開 ⇒ 取最長兩片段比對
        pg = next((i + 1 for i, t in enumerate(pages) if keys and all(k in t for k in keys)), None)
        spot.append(f'p{pg if pg else "?"} {kind}「{h[:14]}」')
    if spot:
        print(f'👁 SpotView 必看 {len(spot)} 處：{"；".join(spot)}')
allok = all(v[0] for v in res.values())
for k, (ok, why) in res.items():
    print(f'{"✅" if ok else "❌"} {k}' + ('' if ok else '：' + '；'.join(map(str, why))[:600]))
print(f'locale={code or "none"} 字形轉換 {conv_src} 字｜images={len(MAN["images"])} pdf_imgs={n_pdf}｜profile={PROFILE}｜pdf={BUILD.get("pdf")}')
if allok and A.mark:
    from n2p_common import write_n2p_mark
    print('🏷  ' + write_n2p_mark(MAN['md'], BUILD.get('pdf', ''), PROFILE, jl('meta.json', {}), PLACE, MAN.get('images_dir'), inline=MAN.get('inline', ())))
sys.exit(0 if allok else 1)
