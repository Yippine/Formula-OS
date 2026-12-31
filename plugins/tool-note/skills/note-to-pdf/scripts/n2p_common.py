"""note-to-pdf 共用：讀檔／分段／圍欄切單元／缺標點與長行判定／locale 字形轉換／驗收正規化。"""
import json, os, re
from n2p_verbatim import is_marker as is_verbatim_marker, mask_lines  # noqa: F401（scan 經此取用） 261125 VerbatimBlockLaw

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


CJK = r'㐀-鿿豈-﫿'
PUNCT_CHARS = '，。、；：「」『』！？…—（）《》〈〉“”‘’,.!?;:()'
IMG_EXT = ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp')
WALL = 600


# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def load_typo():
    """260929：cjk_typo 在 notes-contract（core-note 包），note-to-pdf 在 tool-note 包 → XpkgLocateLaw 三佈局（i68 R1；
    原「同層 → 全域快取字典序」會在外部 repo 讀到舊快取）。回傳 typo 函式或 None（呼叫端決定 WARN 或中止，禁止靜默略過）。"""
    import sys
    from pathlib import Path
    cands = [str(d / 'scripts') for d in _xpkg_dirs('notes-contract', Path(__file__).resolve().parents[3])]
    for d in cands:
        if os.path.exists(os.path.join(d, 'cjk_typo.py')):
            sys.path.insert(0, d)
            from cjk_typo import typo
            return typo
    return None


def default_work(stem):
    return os.path.join(os.environ.get('CLAUDE_JOB_DIR', '/tmp'), 'tmp', 'note-to-pdf', stem)


def load_md(path):
    """讀檔統一換行；開頭 YAML frontmatter 整塊清成空行（保留行號，避免 --- 被當分段）。"""
    L = open(path, encoding='utf-8').read().replace('\r\n', '\n').replace('\r', '\n').split('\n')
    if L and L[0].strip() == '---':
        end = next((i for i in range(1, len(L)) if L[i].strip() == '---'), None)
        if end is not None and all(re.match(r'^(\s*([\w-]+\s*:|-\s|#|$)|\s+\S[^:]*:(\s|$))', x) for x in L[1:end]):  # 261105：縮排巢狀鍵可含 . /（note-revise 的 revise.images 對照表）
            L[:end + 1] = [''] * (end + 1)
    return L


def frontmatter(path):
    """回傳 frontmatter 的 title（無則 ''）。"""
    L = open(path, encoding='utf-8').read().split('\n')
    if L and L[0].strip() == '---':
        for x in L[1:]:
            if x.strip() == '---': break
            m = re.match(r'^title\s*:\s*["\']?(.*?)["\']?\s*$', x)
            if m: return m.group(1)
    return ''


# ---------- 顯示視圖：build 渲染與 G1 驗收共用，確保「只隱藏這些符號」 ----------
RULE = re.compile(r'^\s*(?:-{4,}|_{3,}|\*{3,}|={3,}|—{3,})\s*$')          # 分隔線（--- 已是分段符）
EMPTY_BULLET = re.compile(r'^\s*[*\-•]\s*$')                              # 空項目符號
DASH_BULLET = re.compile(r'^(\s*)-\s+(?=\S)')                             # `- ` 條列符號
QUOTE = re.compile(r'^(\s*)(?:>\s?)+')                                    # `> ` 引用標記（可疊用 `> > `）
REFLINE = re.compile(r'^\s*\[(\d+)\]\s*\[([^\]]+)\]\((\S+?)\)\s*$')       # [n] [標題](url) 參考清單
TBL_SEP = re.compile(r'^(?=[^|]*\|)(?=[^-]*-)[\s|:\-]+$')                # md 表格分隔列 |---|:--:|（與 build 表格解析同判準）
MDLINK = re.compile(r'\[([^\]\n]+)\]\((https?://[^)\s]+)\)')
CITE = re.compile(r' ?\[(\d{1,3}(?:\s*,\s*\d{1,3})*)\](?!\s*[\[(])')       # 行內引用編號 [1, 2]
GCITE = re.compile(r' ?\[(?:\d+(?:\.\d+)+\s*,\s*)*cite:\s*\d+(?:\s*,\s*\d+)*\]|' + r' ?\[(?:[A-Z][a-z]+ (?:Chart|Input|Query|Time|File|Image|Document|Data|Context|Photo))(?:\s*,\s*(?:[A-Z][a-z]+ (?:Chart|Input|Query|Time|File|Image|Document|Data|Context|Photo)))*\](?!\s*\()')  # 261104 InputCiteLaw：Google 引用使用者輸入的標記 [Bazi Chart]／[Image Input]／[User Query]／[Current Time]（無可連對象，單批 393 處）⇒ 同 GroundCite 顯示層隱藏、md 保留  # 261012 GroundCiteLaw：Google AI 附件定位碼 [cite: 1]／[0.1.32, 0.1.33, cite: 1]，無可連對象 ⇒ 恆隱藏
NUMLINK = re.compile(r'\[(\d{1,3})\][ \t]*\((https?://[^)\s]+)\)')   # 261015：Google AI 複製格式 `[1] (url)` ⇒ `[1]` 本身即連結，網址不外露
REFSEQ = re.compile(r'\[(\d+)\]\s*\[([^\]]+)\]\((https?://[^)\s]+)\)')  # 行中參考項
BR = re.compile(r'<br\s*/?>', re.I)                                       # <br> 換行
CB_ITEM = re.compile(r'^(\s*(?:[*•]\s+|\d+\.\s+)?)\[([ xX])\]\s*')         # 261009 CheckboxLaw：條列首 `[x]`／`[ ]`（`- ` 已先剝）
CB_CELL = re.compile(r'(\|\s*)\[([ xX])\]\s*')                             # 261009 CheckboxLaw：表格儲存格首 `[ ]`
SRC_HEAD = re.compile(r'^\s*(?:>\s?)+\[!source\][^\n]*$')                  # 261008 SourceBlockLaw：callout 標頭（build 以 .src-t 渲染）
BARE_URL = re.compile(r'(?<![(<\[/\w=])https?://[^\s)）\]」』>`"＂]+')  # 261014：`=` 後＝網址參數值（translate?u=https://…），非裸網址
_ANCHOR_SEP = re.compile(r'[\s》>：:→➜\-–—]*$')
_BRACKET_T = re.compile(r'([《「『【〈])([^《》「」『』【】〈〉\n]{1,60})([》」』】〉])\s*$')


def anchor_urls(s):
    """261008 LinkAnchorLaw：裸網址不外露，連結掛在其前的標題／子句上（url 與引導符 》：→ 隱藏；build／view 同源）。
    ① 緊鄰《》「」【】等括號標題 ⇒ 括號內文字＝連結；② 否則前一子句（上一個 。！？；，起）＝連結；③ 網址前無文字（獨立成行）⇒ 原樣。
    `行內碼` 內不動；既有 [標題](url) 不動（lookbehind）。"""
    if 'http' not in s or REFLINE.match(s):
        return s
    parts = re.split(r'(`[^`\n]+`)', s)
    for i in range(0, len(parts), 2):
        t, pos = parts[i], 0
        while True:
            m = BARE_URL.search(t, pos)
            if not m:
                break
            url = m.group(0).rstrip('.,;。，；')
            end = m.start() + len(url)
            pre = t[:m.start()]
            if pre[-1:] in '"＂「『（':  # 261027 QuotedUrlLaw：網址被引號包住＝提問主體（「請問 "url" 適合嗎」），原樣顯示，不掛到前文
                pos = end; continue
            mb = _BRACKET_T.search(pre)
            if mb:
                new = pre[:mb.start(2)] + f'[{mb.group(2)}]({url})' + pre[mb.end(2):].rstrip()
            else:
                head = pre[:_ANCHOR_SEP.search(pre).start()]
                cut = max(head.rfind(c) for c in '。！？；，,!?;\n') + 1
                anchor = head[cut:].strip()
                if len(anchor) < 2:
                    pos = end; continue
                new = head[:cut] + head[cut:len(head) - len(head[cut:].lstrip())] + f'[{anchor}]({url})'
            t = new + t[end:]; pos = len(new)
        parts[i] = t
    return ''.join(parts)
IMGLINK = re.compile(r'(?<!!)\[([^\]\n]+)\]\(<?([^)<>\n]+?\.(?:jpe?g|png|webp|gif|svg))>?\)', re.I)  # 261004：[圖名](<相對路徑>) 內部圖片連結
IMGEMBED = re.compile(r'^\s*!\[([^\]\n]*)\]\(<?([^)<>\n]+?)>?\)\s*$')                                  # 261004：獨立一行 md 內嵌圖
ARROW = re.compile(r'^\s*[↓⬇⇩▼↑→➜⇒⟶]+\s*$')
# 261016 InlineMathLaw（spec §13 MathLaw 擴充）：
# 行內 `$…$`＝pandoc 規則（開 $ 後非空白、收 $ 前非空白且後不接英數）∧ 內容須含 TeX 記號（\指令｜^｜_｜{}），
# 故「$100 和 $200」「US$5」等金額不會被當公式；單行展示式＝獨立一行 `$$…$$`（多行展示式仍用 ```math 圍欄）。
IMATH = re.compile(r'(?<![\\$\w])\$(?=[^\s${(])((?:\\.|[^$\n\\"]){1,200}?)(?<=[^\s\\])\$(?![\w${("\x27])')  # shell 的 ${VAR}／$(cmd)／"$x" 不算
DMATH = re.compile(r'^\s*\$\$(.+?)\$\$\s*$')
TEXISH = re.compile(r'\\[A-Za-z]+|[\^_{}]')


def math_spans(s):
    """行內 TeX 片段（InlineMathLaw）：IMATH 命中且內容含 TeX 記號者；行內碼內不算。build／view／verify／writeback 同源。"""
    code = [m.span() for m in re.finditer(r'`[^`\n]+`', s)]
    return [m for m in IMATH.finditer(s) if TEXISH.search(m.group(1)) and not any(a <= m.start() < b for a, b in code)]


def math_shield(s):
    """行內 TeX → 私用區佔位字（U+E000 起），回傳 (遮蔽後字串, 原片段串列)；供 cjk_typo 等顯示層／回寫層轉換時不碰 TeX。"""
    spans = math_spans(s)
    out, pos, keep = [], 0, []
    for m in spans:
        out.append(s[pos:m.start()]); out.append(chr(0xE000 + len(keep))); keep.append(m.group(0)); pos = m.end()
    out.append(s[pos:])
    return ''.join(out), keep


def math_unshield(s, keep, fmt=lambda t: t):
    return re.sub('[\ue000-\ue0ff]', lambda m: fmt(keep[ord(m.group(0)) - 0xE000]) if ord(m.group(0)) - 0xE000 < len(keep) else m.group(0), s)


# ---------- 261105 note-revise 標記版（RevMarkLaw）：rev-new／rev-prev／rev-del／attn 字色標記 ----------
# 固定格式見 note-revise/scripts/md_marks.py；行內標籤→私用區 U+F0100–F010F（補充私用區）佔位——cjk_typo 的 CJK 類別誤含 BMP 私用區，用 U+E1xx 會被插空白，
# 顏色交 CSS（.rev-new 等），不帶 style。舊式 `[x]{.attn}` 同樣視為紫字。
REV_PAIR = re.compile(r'<(span|del) class="([^"]*)"((?: data-[a-z-]+="[^"]*")*) style="(?:background-color:#[0-9A-Fa-f]{6};)?color:#[0-9A-Fa-f]{6}">(.*?)</\1>')
REV_OLD_ATTN = re.compile(r'\[([^\[\]\n]+)\]\{\.attn\}')
REV_OPEN_CH = {'new': '\U000f0100', 'prev': '\U000f0101', 'del': '\U000f0102', 'attn': '\U000f0103', 'attn-new': '\U000f0104', 'attn-prev': '\U000f0105', 'attn-del': '\U000f0106'}
REV_CLOSE_SPAN, REV_CLOSE_DEL = '\U000f010e', '\U000f010f'
REV_HTML = {'\U000f0100': '<span class="rev-new">', '\U000f0101': '<span class="rev-prev">', '\U000f0102': '<del class="rev-del">',
            '\U000f0103': '<span class="attn">', '\U000f0104': '<span class="attn rev-new">', '\U000f0105': '<span class="attn rev-prev">',
            '\U000f0106': '<del class="rev-del attn">', REV_CLOSE_SPAN: '</span>', REV_CLOSE_DEL: '</del>'}


def _rev_kind(cls):
    cl = cls.split()
    k = 'del' if 'rev-del' in cl else 'new' if 'rev-new' in cl else 'prev' if 'rev-prev' in cl else None
    return k, 'attn' in cl


def rev_shield(s):
    """rev／attn 標記 → 私用區佔位字（開標籤一字、收尾一字）。非本格式的 span 不動。"""
    def sub(m):
        tag, cls, _d, inner = m.group(1), m.group(2), m.group(3), m.group(4)
        k, attn = _rev_kind(cls)
        if k is None and not attn:
            return m.group(0)
        name = ('attn-' + k) if (attn and k) else (k or 'attn')
        return REV_OPEN_CH[name] + inner + (REV_CLOSE_DEL if tag == 'del' else REV_CLOSE_SPAN)
    s = REV_OLD_ATTN.sub(lambda m: REV_OPEN_CH['attn'] + m.group(1) + REV_CLOSE_SPAN, s)
    return REV_PAIR.sub(sub, s)


def rev_unshield(h):
    return re.sub('[\U000f0100-\U000f0106\U000f010e\U000f010f]', lambda m: REV_HTML[m.group(0)], h)


def rev_strip(s):
    """剝標籤留文字（刪除字保留——PDF 也會印出刪除線字；標籤行 data-rev=label 文字照留）。"""
    return re.sub('[\U000f0100-\U000f0106\U000f010e\U000f010f]', '', rev_shield(s))


def link_label(text):
    """連結顯示字：標題照用；標題本身是網址 → 精簡網域。"""
    t = text.strip()
    if re.match(r'^https?://', t):
        t = re.sub(r'^https?://(www\d?\.)?', '', t).rstrip('/')
    return t


def refs_of(lines):
    return {m.group(1): m.group(3) for x in lines for m in REFSEQ.finditer(x)}  # 260929：行中／黏 ``` 之參考項亦收


def split_display(x):
    """260929：一行 → 顯示行（build／view／refs_of 共用）。行中 `----` 移除（不渲染）；行中 `[n] [標題](url)` 逐筆拆成參考清單行。
    261022 TableSepLaw：md 表格分隔列（`|----------|------|`）原樣放行，不當行中減號串切開（原被拆成 5 個 `|` 列，表頭下多出空白列）。"""
    if RULE.match(x) or REFLINE.match(x) or TBL_SEP.match(x):
        return [x]
    if is_verbatim_marker(x):
        return ['']  # 261125 VerbatimBlockLaw：標記行不顯示（build／view 同源）
    out = []
    for p in re.split(r'[ \t]*(-{4,})[ \t]*', x):
        if not p.strip() and out:
            continue
        if re.fullmatch(r'-{4,}', p):
            continue  # 260929：行中減號串＝Google AI 複製殘留，其後已有標題／分隔，直接不渲染（使用者裁定「去掉就好」）
        cut = [m.start() for m in REFSEQ.finditer(p)]
        if cut and (cut[0] > 0 or len(cut) > 1):
            pieces = [p[:cut[0]].rstrip()] + [p[a:b].strip() for a, b in zip(cut, cut[1:] + [len(p)])]
            out += [y for y in pieces if y.strip()]
        else:
            out.append(p)
    return [anchor_urls(p) for p in out] or [x]


def view(s):
    """原文行 → 應顯示的文字（不含上標引用；上標由 build 另加、verify 移除）。"""
    return '\n'.join(view_one(p) for p in split_display(s))


def view_one(s):
    if RULE.match(s) or EMPTY_BULLET.match(s) or IMGEMBED.match(s) or SRC_HEAD.match(s) or DMATH.match(s):
        return ''
    s = math_unshield(*math_shield(s), fmt=lambda t: '')  # 261016 InlineMathLaw：行內 TeX 渲染為 SVG，不進逐字序列（verify 另驗每式已渲染）
    s = rev_strip(s)               # 261105 RevMarkLaw：note-revise 標記版的 rev／attn 標籤不進逐字序列（刪除字保留）
    m = REFLINE.match(s)
    if m:
        return f'{m.group(1)} {link_label(m.group(2))}'
    s = QUOTE.sub(r'\1', s)         # 260929：`> ` 引用渲染為引用框，符號不屬原文字
    dash = DASH_BULLET.match(s)
    s = DASH_BULLET.sub(r'\1', s)  # 260929：`- ` 條列渲染為 •，符號不屬原文字（* 已由 norm 剝除）
    if s.lstrip().startswith('|'):  # 261009 CheckboxLaw：勾選符號渲染為 CSS 勾選框（僅表格儲存格與條列項；一般段落原樣）
        s = CB_CELL.sub(r'\1', s)
    elif dash or re.match(r'^\s*(?:[*•]\s|\d+\.\s)', s):
        s = CB_ITEM.sub(r'\1', s)
    s = BR.sub('\n', s)             # 260929：<br> 渲染為換行
    # 260929：CITE 須先於 MDLINK（與 build 單趟 regex 一致）；反序會把行中 `[n] [標題](url)` 的 [n] 誤當上標刪除
    s = IMGLINK.sub(lambda x: x.group(1), s)  # 261004：圖片連結只顯示圖名（build 渲染為可點小籤，跳到該圖）
    s = NUMLINK.sub(lambda x: f'\x00{x.group(1)}\x01', s)  # 261015：先佔位，免被 CITE 當上標剝除
    s = MDLINK.sub(lambda x: link_label(x.group(1)), CITE.sub('', GCITE.sub('', s)))
    return s.replace('\x00', '[').replace('\x01', ']')


def norm_table(rows):
    """261004 RaggedTableLaw：tab／pipe 表格欄數以資料列眾數為準（同票取大）；短列補空格、超出者併入末欄；
    表頭同理（實案：貼上時表頭漏 tab，四欄名擠成一格，資料列卻是 4 欄 → 表頭不可再當欄數基準）。"""
    if not rows:
        return rows
    from collections import Counter
    body = rows[1:] or rows
    cnt = Counter(len(r) for r in body)
    cols = max(cnt, key=lambda n: (cnt[n], n))
    fix = lambda r: (r + [''] * (cols - len(r))) if len(r) <= cols else r[:cols - 1] + [' '.join(r[cols - 1:])]
    return [fix(list(r)) for r in rows]


FENCE_LANG = re.compile(r'\s*[A-Za-z][\w+#.-]{0,15}\s*')  # 圍欄語言標記行（```bash → 'bash'）


def code_body(xs):
    """261009：code 圍欄顯示時剝除首行語言標記（build 與 G1 同源），免得被當指令照抄。"""
    return xs[1:] if xs and FENCE_LANG.fullmatch(xs[0]) else xs


def fence_kind(first, xs):
    """圍欄分型：code＝有語言標記或英數為主（保留純文本）；chart＝命盤／tab 樹；prose＝中文散文（照樣式渲染）。"""
    if (first or '').strip().lower() == 'mermaid':  # 261005 DiagramLaw：流程圖以 Mermaid 渲染（向量、隨版寬）
        return 'mermaid'
    if (first or '').strip().lower() == 'math':  # 261015 MathLaw：```math（GitHub 同語法）＝LaTeX 展示公式，MathJax 渲染 SVG
        return 'math'
    if (first or '').strip().lower() == 'event-card':  # 261016 EventCardLaw（fate-analysis i31 增量）：```event-card＝事件卡片（逐字進 G1，只換版面）
        return 'card'
    if FENCE_LANG.fullmatch(first or ''):
        return 'code'
    body = '\n'.join(xs)
    if any(x.startswith('\t') for x in xs):
        return 'chart'
    # 261004：貼上的前次 AI 回覆（內含 ---／條列／【標題】）≠ 命盤；長文行≥3 且佔非空行 30% 以上 ⇒ prose，否則 【 才判 chart
    nb = [x for x in xs if x.strip()]
    longs = sum(len(x.strip()) >= 40 for x in nb)
    if longs >= 3 and longs >= 0.3 * len(nb):
        return 'prose'
    if '【' in body:
        return 'chart'
    cjk = len(re.findall(f'[{CJK}]', body))
    if cjk < max(20, 0.2 * len(re.sub(r'\s', '', body))):
        return 'code'
    prose = any(len(x.strip()) >= 40 or re.match(r'^\s*(#{1,4}\s|[*\-•]\s|\d+\.\s)', x) for x in xs)
    return 'prose' if prose else 'chart'


MERMAID_LABEL = re.compile(r'\[\s*"?([^\]"]+?)"?\s*\]|\(\s*"?([^)"]+?)"?\s*\)|\{\s*"?([^}"]+?)"?\s*\}|\|\s*"?([^|"]+?)"?\s*\|')


def mermaid_labels(src):
    """Mermaid 原始碼 → 節點／連線標籤（G1 以「標籤皆出現在渲染圖中」驗收，圖內順序不比）。"""
    return [re.sub(r'<br\s*/?>', ' ', next(g for g in m.groups() if g)) for m in MERMAID_LABEL.finditer(src)]  # <br/>＝圖內換行，非內文


def segments(L):
    """獨立一行 --- 為分隔；空段略過。回傳 [(start, end)] 0-based，end 不含。
    261001：``` 圍欄內的 --- 屬貼上內容（如提問內貼前次 AI 回覆），不分段；全文 ``` 為奇數（圍欄未關）⇒ 不套此規則。"""
    fenced = sum(x.count('```') for x in L) % 2 == 0
    segs, prev, in_f, seen = [], 0, False, False
    for i, x in enumerate(L + ['---']):
        if fenced and in_f and x.strip() == '---':
            continue
        if i < len(L) and x.count('```') % 2:
            in_f = not in_f
        if x.strip() == '---':
            # 261207 EmptySegLaw：兩個 --- 之間的空段＝一輪（使用者只傳圖沒打字的空提問），不可略過否則奇偶錯位；
            # 僅略過「首個 --- 之前」與「末個 --- 之後」的空白。
            if any(L[k].strip() for k in range(prev, min(i, len(L)))) or (seen and i < len(L)):
                segs.append((prev, min(i, len(L))))
            seen = True
            prev = i + 1
    return segs


def walk_units(L, lo=0, hi=None):
    """逐行依 ``` 切單元 → (key, kind∈{text,fence}, text, ln, fence_id)。
    key：行內無 ``` ＝ '{ln}'；有 ``` ＝ '{ln}_{i}'（i＝split 序）。圍欄狀態跨行延續。"""
    hi = len(L) if hi is None else hi
    in_f, fid = False, 0
    for k in range(0, hi):
        x, ln = L[k], k + 1
        parts = x.split('```')
        for i, p in enumerate(parts):
            kind = 'fence' if in_f else 'text'
            key = str(ln) if len(parts) == 1 else f'{ln}_{i}'
            if k >= lo:
                yield key, kind, p, ln, fid
            if i < len(parts) - 1:
                in_f = not in_f
                if in_f:
                    fid += 1


def needs_punct(s, role='ai'):
    """空格斷句 ⇒ 缺；無任何標點且漢字 ≥ 門檻（user 6／其他 25，避免把 AI 短標題誤判）⇒ 缺。"""
    body = re.sub(r'`[^`]*`', '`', s)  # 260929：引用以佔位符取代（同 G2），免「他說 `…` `…` 所以」被併成漢字空格漢字
    if re.match(r'\s*\$\$.+\$\$\s*$', body):  # 261020：獨立行 $$…$$ 展示式＝TeX，不補句讀（\text{漢字} 會被誤判成缺標點）
        return False
    if re.match(r'\s*(#{1,6}\s|\|.*\|\s*$)', body):  # 261001：md 標題／表格列＝結構行，不補句讀（首問首答黏連時 AI 標題會落進 user 段）
        return False
    if not re.search(f'[{CJK}]', body):
        return False
    if token_array(body):  # 261104 TokenArrayLaw：「時 日 月 年」字陣＝空格對齊的資料列，不是缺標點（補成頓號會毀掉對齊）
        return False
    if re.search(f'[{CJK}] +[{CJK}]', body):
        return True
    cjk = len(re.findall(f'[{CJK}]', body))
    return cjk >= (6 if role == 'user' else 25) and not re.search(f'[{re.escape(PUNCT_CHARS)}]', body)


TOKEN_ARRAY = re.compile(f'^[{CJK}]{{1,2}}(?: +[{CJK}]{{1,2}}){{2,}}$')


def token_array(s):
    """261104 TokenArrayLaw：整行＝≥3 個 1–2 字漢字詞以空格隔開（四柱字陣「時 日 月 年」「甲 甲 甲 甲」）⇒ 資料列。
    不補標點（needs_punct／G2 豁免）、不當成漢字間多餘空格（typoscan 不列）；build 連續 ≥2 行同欄數 ⇒ 字陣格。"""
    return bool(TOKEN_ARRAY.match(re.sub(r'\*\*', '', s).strip()))


def quote_mask(L):
    """261104 MultiLineQuoteLaw：使用者以反引號圈起、跨行的引用（`今天是 2026/11/4 丙午年戊戌月⏎ChatGPT 誕生於…` 我想知道…）
    ⇒ 回傳 {行號(1-based): 遮罩後文字}，引用內文換成 ` 佔位（同 needs_punct 單行引用處理），G2／Scan 不要求在引用內補標點。
    只認「下一行起、空行前確實有收尾反引號」者；圍欄（```）內不看。未列出的行＝不需遮罩。"""
    out, k, n, in_f = {}, 0, len(L), False
    while k < n:
        x = L[k]
        if x.count('```') % 2:
            in_f = not in_f; k += 1; continue
        if in_f or '```' in x:
            k += 1; continue
        y = re.sub(r'`[^`]*`', '`', x)
        if y.count('`') % 2 == 0:
            k += 1; continue
        j = k + 1  # 找收尾：後續行（空行前）第一個奇數反引號行
        while j < n and L[j].strip() and '```' not in L[j] and re.sub(r'`[^`]*`', '`', L[j]).count('`') % 2 == 0:
            j += 1
        if j >= n or not L[j].strip() or '```' in L[j]:
            k += 1; continue
        i = y.rindex('`')
        out[k + 1] = y[:i] + '`'
        for m in range(k + 1, j):
            out[m + 1] = '`'
        z = L[j]
        c = z.index('`')
        out[j + 1] = '`' + re.sub(r'`[^`]*`', '`', z[c + 1:])
        k = j + 1
    return out


def ascii_blocks(L):
    """261104 AsciiFitLaw：二維 ASCII 示意圖區塊 → [(start, end)]（0-based，end 不含）。
    判準＝visual_candidates 的 ascii 區塊（≥2 行框線／長箭頭）∧ 版面靠二維位置：含直線字元（│├└┌…）或 ≥2 行以 ≥2 空白縮排。
    單純「A ──► B」逐行箭頭句（橫向可讀、折行無害）不列；圍欄內不列。build 以等寬不折行＋自動縮放渲染，verify 視同圖內字。"""
    out, in_f, k, n = [], False, 0, len(L)
    VERT = re.compile(r'[│┃├┤└┘┌┐┬┴┼║╔╗╚╝]')
    while k < n:
        x = L[k]
        if x.count('```') % 2:
            in_f = not in_f; k += 1; continue
        if in_f or not x.strip() or x.lstrip().startswith(('|', '#')):
            k += 1; continue
        j = k
        while j < n and L[j].strip() and '```' not in L[j] and not L[j].lstrip().startswith(('|', '#')):
            j += 1
        blk = L[k:j]
        bare = [re.sub(r'`[^`]*`', '碼', y) for y in blk]
        if j > k and sum(bool(BOXART.search(y)) for y in bare) >= 2 and (
                any(VERT.search(y) for y in bare) or sum(bool(re.match(r' {2,}\S', y)) for y in blk) >= 2) and not all(
                re.match(r'\s*([*\-•]|\d+\.)\s', y) for y in blk):
            out.append((k, j))
        k = max(j, k + 1)
    return out


def is_wall(s):
    return len(s) >= WALL and len(re.findall(r'[一二三四五六七八九十]+、|•|\d\.\s|[？?]|：', s)) >= 3


# 261015 VisualRewriteLaw（spec §13）：版面依賴等寬／空白對齊、PDF 比例字型必亂的三型 ⇒ Scan 機械列候選，Polish 逐一裁定改寫，免漏到 UI 驗收才被抓
BOXART = re.compile(r'[─━│┃┌┐└┘├┤┬┴┼═║╔╗╚╝►◄▶◀▲▼]{2,}|[│┃├┤└┘┌┐]|<[─\-=]{2,}|[─\-=]{2,}>')
MATHTOK = re.compile(r'(?<![A-Za-z0-9])[A-Za-z\u0370-\u03ff]_[A-Za-z0-9{]|\|[^|\n]{1,40}\|\s*[/／÷]|\^[0-9{]|√|∑|∫')

# 261016 InlineMathLaw：句中純文字公式（X±5≡Y（mod10））候選——保守判定，寧漏不誤（一般中文句、英文詞、箭頭流程不列）
_IF_STRONG, _IF_REL = '≡±∓√∑∏∫∞∂∇', '=≡≤≥≠≈<>∝'
_IF_RUN = re.compile(r"[A-Za-z0-9Ͱ-Ͽ+\-*/^_|.,'′(){}（） −×÷·" + _IF_STRONG + _IF_REL + ']+')
_IF_FN = re.compile(r'(?<![A-Za-z])(?:mod|sin|cos|tan|log|ln|exp|lim|max|min)(?![A-Za-z])')
_IF_SUB = re.compile(r'(?<![A-Za-z0-9])[A-Za-zͰ-Ͽ]_[A-Za-z0-9{]|[A-Za-z0-9)]\^[0-9A-Za-z{(]')


def inline_formulas(line):
    """→ 句中公式片段串列。判定：不含漢字的連續片段 ∧ 去函數名（mod／sin…）後無 ≥2 連續英文字母（排除 recall ≥ 0.99、snake_case、產品名）
    ∧ 有單字母變數 ∧（強數學符號 ≡±√∑∫∞… ∨ 關係符號＋運算子／上下標）；行內碼、網址、md 連結、ASCII 箭頭（-> => -->）與既有 $…$ 不列。"""
    if '$' in line or line.lstrip().startswith(('|', '$$')):
        return []
    s = re.sub(r'`[^`]*`|https?://\S+|\[[^\]]*\]\([^)]*\)|<[^>\n]+>|\*\*|<?[-=]{1,}>|<[-=]{1,}|^\s*>+', lambda m: ' ' * len(m.group(0)), line)
    out = []
    for m in _IF_RUN.finditer(s):
        core = m.group(0).strip(' ,.(（')
        while core[-1:] in ')）' and core.count(')') + core.count('）') > core.count('(') + core.count('（'):
            core = core[:-1].rstrip()  # 片段尾端未配對的右括號屬外層句子
        bare = _IF_FN.sub(' ', core)
        if len(re.sub(r'\s', '', core)) < 3 or re.search(r'[A-Za-z]{2,}', bare) or not re.search('[A-Za-zͰ-Ͽ]', bare):
            continue
        rel = re.search(f'[{_IF_REL}]', core)
        if re.search(f'[{_IF_STRONG}]', core) or (rel and (re.search(r'[+\-*/×÷−]', core) or _IF_SUB.search(core))):
            out.append(core)
    return out


def visual_candidates(L):
    """→ [{line, kind∈{ascii,aligned,formula}, head}]；圍欄（含 mermaid／math）、md 表格列、行內碼不列。
    ascii＝連續非空行中 ≥2 行含框線／長箭頭（單行箭頭鏈可讀，不列）；aligned＝≤6 行短塊中，非條列、含 ≥4 漢字的行有 ≥2 處 ≥3 空白欄距（空格對齊多欄）；
    formula＝≤60 字、含「=」與希臘字母／°−×÷√，且有下標／絕對值分式／次方等 TeX 語意記號的獨立短式行。候選≠必改：Gate 逐筆給「改／不改」建議由使用者裁。"""
    out, in_f, k, n = [], False, 0, len(L)
    while k < n:
        x = L[k]
        if x.count('```') % 2 or (not in_f and x.strip() == '$$'):  # $$ 獨立行＝既有 TeX 展示塊，比照圍欄略過
            in_f = (not in_f) if x.count('```') % 2 else 'tex'; k += 1; continue
        if in_f == 'tex':
            in_f = False if x.strip() == '$$' else in_f; k += 1; continue
        if in_f or not x.strip() or x.lstrip().startswith(('|', '#')) or x.startswith('    '):  # 表格列／標題／md 縮排碼塊不列
            k += 1; continue
        j = k
        while j < n and L[j].strip() and '```' not in L[j] and not L[j].lstrip().startswith(('|', '#')) and (not L[j].startswith('    ') or BOXART.search(L[j])):  # 樹狀圖深層分支縮排 ≥4 格仍屬同圖（261016 C4：├─ 決策樹漏抓）
            j += 1
        if j == k:  # 行內成對 ```（單行碼）：不成區塊
            k += 1; continue
        blk = L[k:j]
        head = (blk[0].strip() if blk[0].lstrip().startswith('【') else next((y.strip() for y in reversed(L[max(0, k - 2):k]) if y.strip()), blk[0].strip()))[:24]
        bare = [re.sub(r'`[^`]*`', '碼', y) for y in blk]  # 行內碼佔位（刪掉會留下雙空白而誤判 aligned）
        if sum(bool(BOXART.search(y)) for y in bare) >= 2:
            out.append({'line': k + 1, 'kind': 'ascii', 'head': head})
        elif len(blk) <= 6 and any(len(y.strip()) <= 100 and len(re.findall(f'[{CJK}]', y)) >= 4 and not re.match(r'\s*([*\-•]|\d+\.)\s', y) and len(re.findall(r'\S {3,}(?=\S)', y.strip())) >= 2 for y in bare):
            out.append({'line': k + 1, 'kind': 'aligned', 'head': head})
        for i, y in enumerate(bare):
            if len(y.strip()) <= 60 and '$' not in y and '\\' not in y and re.search('[\u0370-\u03ff°−×÷√]', y) and re.search(r'[=＝]', y) and MATHTOK.search(y):  # 只列獨立短式；句中行內式（sin(ωt+θ0)）不支援行內 TeX，不列
                out.append({'line': k + i + 1, 'kind': 'formula', 'head': y.strip()[:24]})
            elif not y.lstrip().startswith(('|', '#')):
                out += [{'line': k + i + 1, 'kind': 'formula-inline', 'head': f} for f in inline_formulas(blk[i])]  # 261016 InlineMathLaw：句中式 → `$…$`
        k = j
    return out


def locale_converter():
    """依使用者帳本 locale.json 的 language_code 決定字形轉換（opencc）；無設定或非中文 → 不轉。"""
    code = ''
    for p in (os.environ.get('N2P_LOCALE_JSON', ''), str(_aic_cfg('locale.json', user=True))):
        if p and os.path.exists(p):
            code = json.load(open(p, encoding='utf-8')).get('default', {}).get('language_code', '')
            break
    cfg = {'zh-TW': 's2tw', 'zh-HK': 's2hk', 'zh-CN': 't2s', 'zh-SG': 't2s'}.get(code)
    if not cfg:
        return code, (lambda s: s)
    import opencc
    cc = opencc.OpenCC(cfg)
    if not cfg.startswith('s2'):
        return code, cc.convert
    # 261001 TradSafe：s2tw 對已是繁體的原文會誤轉（斗數→鬥數、丑土→醜土、台→臺、了→瞭），G1/G5 同用本函式故看不見；
    # 只轉 cp950（Big5）無法編碼的簡體殘字，繁簡共用字一律保留。
    def big5(c):
        try:
            c.encode('cp950')
            return True
        except UnicodeEncodeError:
            return False

    def convert(s):
        out = cc.convert(s)
        if len(out) == len(s):
            return ''.join(c if big5(c) else o for c, o in zip(s, out))
        return ''.join(c if big5(c) else cc.convert(c) for c in s)
    return code, convert


_STRIP = re.compile(r'[\s' + re.escape(PUNCT_CHARS) + r'`｜︰|*#•]')


def norm(s):
    """驗收正規化：去空白／標點／md 標記後比對。"""
    return _STRIP.sub('', s)


def qa_glue_check(lines):
    """QAGluePreflight（260928）：零 LLM，偵測 Google AI 匯出「首問首答無 --- 分隔」黏死。
    命中回傳一行 WARN 字串（僅供終端提示，MUST NOT 改動來源 md）；未命中回傳 None。"""
    first = next((i for i, l in enumerate(lines) if l.strip() == '---'), None)
    if first is not None:  # 261001：後面各輪有分段符、只有首問首答黏住（實案：提問無問號，與答案同一行）
        # ⇒ 訊號＝首段（應為提問）出現 AI 回覆特徵：md 標題或 [n] [標題](url) 參考清單
        hit = next((i for i, l in enumerate(lines[:first]) if re.match(r'^\s*#{1,6}\s', l) or REFLINE.match(l)), None)
        if hit is None:
            return None
        return (f'⚠️ QAGluePreflight：首段（提問）第 {hit + 1} 行出現 AI 回覆特徵（標題／參考清單），疑似首問首答未以 "---" 分隔'
                f'（Google AI 匯出常見坑）；建議只在 PDF 工作副本補分隔線，references 原文保持逐字')
    for i, l in enumerate(lines[:8]):
        s = l.strip()
        if s and s[-1] in '？?':
            nxt = next((lines[j].strip() for j in range(i + 1, min(i + 3, len(lines))) if lines[j].strip()), '')
            if nxt and nxt[-1] not in '？?':
                return (f'⚠️ QAGluePreflight：第 {i + 1} 行問句後緊接答案、未見 "---" 分隔'
                        f'（Google AI 匯出常見坑）；建議只在 PDF 工作副本補分隔線，references 原文保持逐字')
    return None


def _selftest():
    glued = ['我這樣算失智症前兆嗎？', '以下為你逐一梳理與解答：', '一、……']
    sep = ['我這樣算失智症前兆嗎？', '', '---', '', '以下為你逐一梳理與解答：']
    doc = ['# 標題', '', '一般文件內容，沒有問句。']
    assert qa_glue_check(glued) is not None, 'glued 應命中 WARN'
    assert qa_glue_check(sep) is None, '已有 --- 分隔不應命中'
    assert qa_glue_check(doc) is None, '無問句不應命中'
    print('n2p_common._selftest: QAGluePreflight 3/3 OK')
    # 261015 VisualRewriteLaw：本 ACS 三處漏網實案＋兩類不得誤報
    vc = lambda xs: [c['kind'] for c in visual_candidates(xs)]
    assert vc(['【社會關係與宮位分層模型】', '  時柱【甲申】        日支【午火】        月柱【丁亥】']) == ['aligned']
    assert vc(['【天干距離影響力法則】', ' [年干] <───(隔柱)───> [日干]', ' [月干] <───(並鄰)───> [日干]']) == ['ascii']
    assert vc(['- **精確公式**：', '  起運實足年齡 = |λ_birth−λ_node|/3°']) == ['formula']
    assert vc(['陽男 ─── 大運順推']) == [], '單行箭頭鏈可讀，不列'
    assert vc(['所以才衍生 `甲` 和 `乙` 嗎？這是正弦 Y = sin（ωt+θ_0）的初始相位，句中行內式不列，因為它在長句裡面而且超過六十字的長度限制。']) == ['formula-inline'], '261016 起句中式列 formula-inline'
    assert vc(['```mermaid', 'A ──> B', 'C ──> D', '```']) == [], '圍欄內不列'
    print('n2p_common._selftest: VisualRewriteLaw 6/6 OK')
    # 261104 TokenArrayLaw／MultiLineQuoteLaw／AsciiFitLaw（本批實案）
    assert token_array('時 日 月 年') and token_array('甲子 甲子 甲子 甲子') and not token_array('傲氣 掀翻 穩定的系統') and not token_array('時、日、月、年')
    assert not needs_punct('時 日 月 年', 'ai') and not needs_punct('子 子 子 子', 'user')
    qm = quote_mask(['`今天是 2026/11/4 丙午年戊戌月', 'ChatGPT 誕生於 2022/11/30 壬寅年辛亥月` 我想知道 ChatGPT 對我的影響有多大？', '', '下一段'])
    assert qm[1] == '`' and qm[2].startswith('`') and '我想知道' in qm[2] and 3 not in qm
    assert not needs_punct(qm[1], 'user'), '跨行反引號引用內不要求標點'
    assert quote_mask(['他說 `沒收尾', '', '下段`']) == {}, '空行前無收尾 ⇒ 不當跨行引用'
    fan = ['                   ───► 【生 / 洩】（正常的算力/資源輸出）', '                  │', '【能量灌注/控制】 ───► 【制】（合理的權力約束）', '                  │', '                   ───► 【化】（協議和解）']
    assert ascii_blocks(fan) == [(0, 5)]
    assert ascii_blocks(['乙庚合（空間鎖定）───► 申亥穿（容器破裂）', '───► 寅巳申三刑（多體引力擠壓）']) == [], '逐行箭頭句不算二維圖'
    print('n2p_common._selftest: TokenArray／MultiLineQuote／AsciiFit 9/9 OK')
    # 261016 InlineMathLaw：句中式偵測（實案＋不得誤報）與 $…$ 金額防誤判
    assert inline_formulas('這在數學上叫**模 10 同餘的射影關係（X±5≡Y（mod10））**。') == ['X±5≡Y（mod10）']
    for neg in ['p4 recall ≥ 0.99 才算過', 'workflow-role → workflow.js', '3× sonnet sub-agent', 'ProductA × ProductB', 'A -> B -> C',
                '（19.7 × 19.7 cm）', '1 配 6（甲己）、2 配 7（乙庚）', '五合（甲己合化土）', '22-31 歲庚寅']:
        assert inline_formulas(neg) == [], neg
    assert vc(['已經是 $X \\pm 5$ 的式子']) == [], '已是 TeX 不列'
    ms = lambda x: [m.group(1) for m in math_spans(x)]
    assert ms('射影關係（$X \\pm 5 \\equiv Y \\pmod{10}$）') == ['X \\pm 5 \\equiv Y \\pmod{10}']
    assert ms('票價 $100 和 $200 元') == [] and ms('US$5 到 US$10') == [] and ms('花了 $3$ 塊') == [], '金額／純數字不是公式'
    assert ms('`$a_1$` 行內碼') == [], '行內碼內不算'
    assert ms('--labels="customer=${CUSTOMER},owner=${OWNER}"') == [] and ms('[[ "$p" =~ ^[A-Za-z0-9]{16,}$ ]]') == [] and ms('echo $(date)_$HOME') == [], 'shell 變數不是公式'
    assert view('式子 $a_{n}=b^2$ 完') == '式子  完' and view('$$E = mc^2$$') == ''
    print('n2p_common._selftest: InlineMathLaw 15/15 OK')
    # 261022 TableSepLaw：長分隔列不切；行中減號殘留照舊移除
    for sep in ['|----------|------|------|----------|', '| :---- | ----: |', '|:------:|', '  |-----|-----|  ']:
        assert split_display(sep) == [sep], sep
    assert split_display('結論如下 ---- 下一段') == ['結論如下', '下一段'] and split_display('----') == ['----']
    print('n2p_common._selftest: TableSepLaw 6/6 OK')


if __name__ == '__main__':
    import sys as _sys
    if '--selftest' in _sys.argv:
        _selftest()


# ---------- 261010 EditionLaw：兩版收斂（SSOT；build／verify／backfill 共用） ----------
# pocket＝手機筆記版（108×192 mm、彩色，預設）；handout＝講義版（A4、標楷體、深藍灰）。
# --template 只收 pocket｜handout；舊名只在讀 md 的 n2p 標記時正規化。
# --pc＝「A4 族的預設版型」：A4 目前只有 handout，故暫指 handout；日後 A4 多版型時 --pc 仍指 A4 預設，
# 細選改用 --pc --template <A4 版型>；--pc 與非 A4 版型（pocket）並用＝參數衝突。
EDITIONS = ('pocket', 'handout', 'brief')  # 261111 BriefLaw：brief＝簡報手冊版（A4，封面＋重點數字＋目錄頁碼＋步驟卡片；n2p_brief.py）
EDITION_ALIAS = {'fancy': 'pocket', 'mobile': 'pocket', 'pro': 'handout', 'pc': 'handout'}  # 只供 read_n2p_mark 正規化舊標記
EDITION_PAGE = {'pocket': (108, 192, 5.5, 7, 13), 'handout': (210, 297, 22, 22, 26), 'brief': (210, 297, 16, 18, 18)}  # 寬、高、左右邊界、上、下（mm），須與 CSS @page 一致
EDITION_A4 = ('handout', 'brief')  # A4 族版型；第一個＝--pc 預設
EDITION_LABEL = {'pocket': ('手機筆記版', 'pocket'), 'handout': ('講義版', 'handout'), 'brief': ('簡報手冊版', 'brief')}  # （中文, 英文）
LEGACY_LABELS = ('電腦版', '專業版')  # 舊成品標籤，只認不產
_CJK_RE = re.compile(r'[\u3400-\u9fff\uf900-\ufaff\u3000-\u303f\uff00-\uffef]')


def edition_label(stem, ed):
    """OutputNameLaw（note-io-laws L1）：stem 含 CJK → （中文標籤），否則 ' (english)'。"""
    zh, en = EDITION_LABEL[ed]
    return f'（{zh}）' if _CJK_RE.search(stem) else f' ({en})'


def strip_edition_label(stem):
    """去掉版型標籤（含舊成品標籤）與 _vN／_final 迭代層 → 孿生 md 的 stem。"""
    zh = '|'.join([z for z, _ in EDITION_LABEL.values()] + list(LEGACY_LABELS))
    en = '|'.join(e for _, e in EDITION_LABEL.values())
    return re.sub(rf'(（(?:{zh})）| \((?:{en})\))?(_v\d+|_final)?$', '', stem)


def resolve_edition(template, pc=False):
    """--template（pocket｜handout）＋ --pc（A4 預設）→ 版型名。"""
    if pc:
        if template and template not in EDITION_A4:
            raise SystemExit(f'--pc（A4）不能和 --template {template} 並用')
        return template or EDITION_A4[0]
    return template or 'pocket'


# ---------- 261110 EditionPickLaw：未指定版型時依情境智能選版（work 移交） ----------
# 使用者回饋→ 公司／對外／主管收件情境自動選 --pc（A4 預設版型）。
# 優先序：顯式旗標（--template／--pc）＞ 請求語意（LLM 於 SKILL.md 判，換成旗標傳入）＞ 本函式（md 自身訊號）＞ pocket。
# 只看 md 自己帶的訊號，不看 task 的 role（273/304 個 task 都是 role: work，無鑑別力）。
EDITION_PICK_KW = ('主管', '主管', '總經理', '董事', '經理', '老闆', '長官', '客戶', '廠商', '對外', '公司', '團隊',
                   '提案', '簡報', '報價', '企劃', '週報', '月報', '簽呈', '會議記錄', '會議紀錄', '結案報告', 'SOP', '手冊')
_FM_FIELD_RE = re.compile(r'^(audience|recipient|recipients|收件人|對象|n2p_edition|kpi1)\s*:\s*(.*)$')


def _fm_fields(md):
    try:
        L = open(md, encoding='utf-8').read().replace('\r\n', '\n').split('\n')
    except OSError:
        return {}
    out = {}
    if L and L[0].strip() == '---':
        for x in L[1:]:
            if x.strip() == '---':
                break
            m = _FM_FIELD_RE.match(x)
            if m:
                out[m.group(1)] = m.group(2).strip().strip('"\'')
    return out


def pick_edition(md):
    """EditionPickLaw：未給 --template／--pc 時的自動判定 → (版型, 理由)。"""
    fm = _fm_fields(md)
    ed = fm.get('n2p_edition', '').lower()
    if ed in ('pc', 'a4', 'handout'):
        return EDITION_A4[0], 'frontmatter n2p_edition'
    if ed in ('pocket', 'brief'):
        return ed, 'frontmatter n2p_edition'
    if fm.get('kpi1'):  # 261111 BriefLaw：寫了封面重點數字＝為簡報手冊版而寫
        return 'brief', 'frontmatter kpi1（封面重點數字）'
    for k in ('audience', 'recipient', 'recipients', '收件人', '對象'):
        v = fm.get(k, '')
        if v and v.lower() not in ('user', 'self', 'me', '自己', '本人', '使用者'):
            return EDITION_A4[0], f'frontmatter {k}: {v}'
    ap_ = os.path.abspath(md).replace(os.sep, '/')
    if '/.ai-core/notes/work/' in ap_:
        return EDITION_A4[0], 'notes/work 公司筆記'
    stem = os.path.splitext(os.path.basename(md))[0]
    title = (frontmatter(md) or '') if os.path.exists(md) else ''
    hit = next((k for k in EDITION_PICK_KW if k in stem or k in title), None)
    if hit:
        return EDITION_A4[0], f'標題含「{hit}」'
    return 'pocket', '無公司／對外訊號'


def resolve_edition_auto(template, pc, md):
    """旗標優先；都沒給才走 pick_edition。回傳 (版型, 理由)。"""
    if template or pc:
        return resolve_edition(template, pc), '顯式旗標'
    return pick_edition(md)


def edition_content_px(ed):
    """內容框寬、高（px，96dpi）。"""
    w, h, side, top, bot = EDITION_PAGE[ed]
    return (w - 2 * side) * 96 / 25.4, (h - top - bot) * 96 / 25.4


# ---------- 261008 RevLaw：n2p 標記（frontmatter 單行 JSON；YAML flow 相容） ----------
N2P_KEY = 'n2p'


def read_n2p_mark(md):
    L = open(md, encoding='utf-8').read().split('\n')
    if not L or L[0].strip() != '---':
        return None
    for x in L[1:]:
        if x.strip() == '---':
            break
        if x.startswith(N2P_KEY + ':'):
            mk = json.loads(x[len(N2P_KEY) + 1:].strip())  # 舊 key（mobile／pro）正規化為 pocket／handout；pc 為已廢版型，保留原 key
            mk['profiles'] = {(k if k == 'pc' else EDITION_ALIAS.get(k, k)): v for k, v in mk.get('profiles', {}).items()}
            return mk
    return None


def write_n2p_mark(md, pdf, profile, meta, placement, images_dir, recovered=False, inline=()):
    """frontmatter 新增／覆寫 `n2p: {...}`（同版型一筆；pocket／handout 各自記版次）。回傳摘要字串。"""
    import datetime
    m = re.search(r'_v(\d+)\.pdf$', pdf or '')
    old = read_n2p_mark(md) or {}
    prof = dict(old.get('profiles', {}))
    prof[profile] = {'ver': int(m.group(1)) if m else 1, 'pdf': os.path.basename(pdf or ''), 'built': datetime.date.today().isoformat()}
    # 261016 MetaCarryLaw：逐鍵合併，新值空者沿用舊值（防 work 缺檔時以空 meta 覆蓋 md，天干五合 v4 事故）
    keep = lambda o, n: {**(o or {}), **{k: v for k, v in (n or {}).items() if v not in ({}, [], '', None)}}  # 逐鍵合併：新值空者沿用舊值
    rec = {'by': 'note-to-pdf', 'profiles': prof, 'images_dir': images_dir or old.get('images_dir'),
           'meta': keep(old.get('meta'), meta),
           'placement': {k: v for k, v in keep(old.get('placement'), placement).items() if k not in set(inline)}}  # 261020 InlineDedupLaw
    if recovered:
        rec['meta_recovered'] = True
    line = f'{N2P_KEY}: ' + json.dumps(rec, ensure_ascii=False, separators=(',', ':'))
    L = open(md, encoding='utf-8').read().split('\n')
    if L and L[0].strip() == '---':
        end = next(i for i in range(1, len(L)) if L[i].strip() == '---')
        idx = next((i for i in range(1, end) if L[i].startswith(N2P_KEY + ':')), None)
        if idx is None:
            L.insert(end, line)
        else:
            L[idx] = line
    else:
        L = ['---', line, '---'] + L
    open(md, 'w', encoding='utf-8').write('\n'.join(L))
    return f'n2p 標記：{os.path.basename(md)} ← {profile} v{prof[profile]["ver"]}'


# ---------- 講義版 handout：emoji 一律移除／換純文字符號（pocket 不呼叫） ----------
_EMO_MAP = {'✅': '○', '✔': '○', '✓': '○', '☑': '○', '❌': '×', '✗': '×', '✘': '×', '✖': '×', '⚠': '△'}
_EMO = re.compile('[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u2300-\u23FF\uFE0F\u200D\u20E3]')


def strip_emoji(s):
    t = _EMO.sub('', ''.join(_EMO_MAP.get(c, c) for c in s))
    return re.sub(r'(?<=\S)  +(?=\S)', ' ', t) if t != s else s


# ---------- 261208 TermMergeLaw：相鄰（只隔空白）的兩個標色詞合成一段、採第一個詞的顏色（DeepSeek Harness 不拆兩色） ----------
TERM_GAP = re.compile(r'[ \t\u00a0]+')
B_PAIR = re.compile(r'<b class="(k\d|astro)">([^<]*)</b>([ \t\u00a0]+)<b class="(?:k\d|astro)">([^<]*)</b>')


def merge_terms(s, matches):
    """matches（TOKEN.finditer）→ [(start, end, kind, text, first_term)]；kind=='term' 且與前一個 term 之間只隔空白 ⇒ 併成一段。"""
    out = []
    for m in matches:
        t, k = m.group(0), m.lastgroup
        if k == 'term' and out and out[-1][2] == 'term' and TERM_GAP.fullmatch(s[out[-1][1]:m.start()]):
            p = out[-1]
            out[-1] = (p[0], m.end(), 'term', s[p[0]:m.end()], p[4])
        else:
            out.append((m.start(), m.end(), k, t, t))
    return out


def merge_b_tags(h):
    """「…」引文內逐詞 <b class=kN> 標籤：相鄰（只隔空白）者併為第一個詞的顏色。"""
    while True:
        n = B_PAIR.sub(r'<b class="\1">\2\3\4</b>', h, count=1)
        if n == h:
            return h
        h = n

