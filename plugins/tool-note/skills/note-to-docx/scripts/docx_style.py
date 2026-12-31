#!/usr/bin/env python3
"""docx 樣式 SSOT（字型／字級／表格自適應／儲存格分段／表格 QA）。
供 note-to-docx、docx-revise、docx-finalize 共用：
    sys.path.insert(0, "<note-to-docx>/scripts"); import docx_style as ds
或整檔複製。本模組不依賴 pandoc，只依賴 python-docx。
"""
import re
import sys

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

# ---------------- 字型／字級（使用者 261008 裁定；除非使用者另行指定，一律套用） ----------------
DEFAULT_FONT = __import__("os").environ.get("DOCX_DEFAULT_FONT", "標楷體")  # 地區預設（可用 env DOCX_DEFAULT_FONT 覆寫）;          # ascii／hAnsi／eastAsia／cs 全部同名（英數也用標楷體）
MIN_PT = 11                      # 全文件最小字級，不得更小
SIZES_PT = {                     # 樣式名 -> pt
    "Normal": 12, "Body Text": 12, "First Paragraph": 12, "Compact": 11,
    "Title": 22, "Subtitle": 14,
    "Heading 1": 20, "Heading 2": 16, "Heading 3": 14, "Heading 4": 13, "Heading 5": 12, "Heading 6": 12,
    "Block Text": 12, "Table Caption": 11, "Image Caption": 11,
}
TABLE_PT = 11
CODE_PT = 11
FOOTER_PT = 11
CAPTION_PT = 11

# ---------------- 版型（template）：default | handout ----------------
from docx_style_names import *  # noqa: F401,F403 -- 版型常數＋檔名 regex／函式（I45 拆檔）
from docx_style_names import (_CJK_RE, _LABEL_PAT)  # noqa: F401

HANDOUT = {                       # handout 外觀常數（對應 note-to-pdf handout 樣板）
    "heading_color": "1F3A5F",    # Title／H1-H6 文字色（深藍灰）
    "table_border_color": "8EA3BF",  # 表格細框線（灰藍）
    "table_border_sz": "4",       # 1/8 pt → 0.5pt
    "table_header_fill": "DCE4EE",   # 表頭底色（淡灰藍）
    "table_header_color": "1F3A5F",  # 表頭字色（粗體）
    "warn_color": "9B1C1C",       # 「注意／警告／重要」類段落文字色（暗紅）
    "quote_bar_color": "8EA3BF",  # 引言左側線
}
DEFAULT_LOOK = {"table_border_color": "808080", "table_header_fill": "D9D9D9"}
WARN_SENTINEL = "§§WARN§§"        # md 前處理佔位：行首 ⚠ 類符號 → 暖色段落標記
WARN_START = re.compile(r"^[\s(（【\[〔*「]*(?:注意|警告|重要)")


# ---------------- emoji 判定（handout 版移除；①②③ → ✓ ★ ☐ 等一般符號保留） ----------------
# 判定為 emoji 的範圍（_EMOJI_RANGES）：
#   U+1F000–1FAFF（麻將／撲克／封閉字母補充／各類 pictograph／表情／交通／地理／補充符號／棋／Symbols Extended-A；含區域旗標）
#   U+E0020–E007F（旗標 tag）；U+FE0F（emoji 變體選擇符）；U+20E3（keycap 組合符，連同前導數字／#／*）；ZWJ U+200D（僅在 emoji 序列內）
#   U+2600–26FF 雜項符號（★U+2605 ☆U+2606 ☐☑☒U+2610–2612 例外保留）
#   U+2700–27BF 中的 emoji 子集：2702 2705 2708–270D 270F 2712 2716 2728 2733–2734 2744 2747 274C 274E 2753–2755 2757 2763–2764 2795–2797 27A1 27B0 27BF
#   其他：203C 2049 2139 231A–231B 23E9–23F3 23F8–23FA 2B1B–2B1C 2B50 2B55 3030 303D 3297 3299
# 保留（不是 emoji）：①–⑳ → ← ↔ ✓ ✔ ✗ ✘ ★ ☆ ☐ ☑ ☒ ▶ ◀ ● ○ ■ □ ◆ © ® ™
def _build_emoji_class():
    r = [(0x1F000, 0x1FAFF), (0xE0020, 0xE007F),
         (0x2600, 0x2604), (0x2607, 0x260F), (0x2613, 0x26FF),
         (0x2702, 0x2702), (0x2705, 0x2705), (0x2708, 0x270D), (0x270F, 0x270F), (0x2712, 0x2712), (0x2716, 0x2716),
         (0x2728, 0x2728), (0x2733, 0x2734), (0x2744, 0x2744), (0x2747, 0x2747), (0x274C, 0x274C), (0x274E, 0x274E),
         (0x2753, 0x2755), (0x2757, 0x2757), (0x2763, 0x2764), (0x2795, 0x2797), (0x27A1, 0x27A1), (0x27B0, 0x27B0),
         (0x27BF, 0x27BF),
         (0x203C, 0x203C), (0x2049, 0x2049), (0x2139, 0x2139), (0x231A, 0x231B), (0x23E9, 0x23F3), (0x23F8, 0x23FA),
         (0x2B1B, 0x2B1C), (0x2B50, 0x2B50), (0x2B55, 0x2B55), (0x3030, 0x3030), (0x303D, 0x303D),
         (0x3297, 0x3297), (0x3299, 0x3299)]
    return "".join(f"\\U{a:08X}-\\U{b:08X}" if a != b else f"\\U{a:08X}" for a, b in r)


EMOJI_CLASS = _build_emoji_class()
_EMOJI_SEQ = re.compile(
    r"(?:[0-9#*]️?⃣)"                                   # keycap
    r"|(?:[" + EMOJI_CLASS + r"]️?(?:‍[" + EMOJI_CLASS + r"]️?)*)"  # emoji (+ZWJ 序列)
    r"|[️⃣]")                                           # 殘留變體選擇符
_EMOJI_ANY = re.compile(r"[" + EMOJI_CLASS + r"️⃣]")


def has_emoji(s):
    return bool(_EMOJI_ANY.search(s))


def strip_emoji(s):
    """移除 emoji；若 emoji 位於『行首／空白後』則連同後一個空白一併移除，避免殘留縮排。"""
    s = re.sub(r"(?:(?<=\s)|^)(?:" + _EMOJI_SEQ.pattern + r")+[ \t]?", "", s, flags=re.M)
    return _EMOJI_SEQ.sub("", s)


def norm_text(s):
    """比對用正規化：去 emoji、合併連續空白、去頭尾空白。"""
    return re.sub(r"\s+", " ", strip_emoji(s or "")).strip()


_FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})")


def prepare_handout_md(md):
    """handout 前處理（只動正文，不動 code fence 內）：行首 ⚠／❗／‼／🚨 → 插入 WARN_SENTINEL（後處理上暗紅）；再移除 emoji。"""
    out, fence = [], None
    for ln in md.split("\n"):
        m = _FENCE.match(ln)
        if m:
            tok = m.group(2)
            if fence is None:
                fence = tok[0]
            elif tok[0] == fence:
                fence = None
            out.append(ln)
            continue
        if fence is not None:
            out.append(ln)
            continue
        ln = re.sub(r"^((?:\s*>\s?)*\s*(?:[-*+]\s+|\d+[.)]\s+)?(?:\*\*|__)?)(?=[⚠❗‼\U0001F6A8])",
                    lambda mm: mm.group(1) + WARN_SENTINEL, ln)
        out.append(strip_emoji(ln))
    return "\n".join(out)


# rPr 子元素 schema 順序（revise_lib 共用）
RPR_ORDER = ["rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps", "strike", "dstrike", "outline",
             "shadow", "emboss", "imprint", "noProof", "snapToGrid", "vanish", "webHidden", "color", "spacing",
             "w", "kern", "position", "sz", "szCs", "highlight", "u", "effect", "bdr", "shd", "fitText",
             "vertAlign", "rtl", "cs", "em", "lang", "eastAsianLayout", "specVanish", "oMath"]


def rpr_put(rpr, el):
    """依 schema 順序把 el 放進 rPr（先移除同名）。"""
    name = el.tag.split("}")[1]
    for old in rpr.findall(qn("w:" + name)):
        rpr.remove(old)
    idx = RPR_ORDER.index(name) if name in RPR_ORDER else 999
    for i, ch in enumerate(rpr):
        n = ch.tag.split("}")[1]
        if n in RPR_ORDER and RPR_ORDER.index(n) > idx:
            rpr.insert(i, el)
            return
    rpr.append(el)


def set_run_color(r, hex6):
    rpr = r.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr"); r.insert(0, rpr)
    c = OxmlElement("w:color"); c.set(qn("w:val"), hex6)
    rpr_put(rpr, c)


# ---------------- 注意標記（紫底＝需使用者或他人注意／需替換填寫；三份文件類型共用語意） ----------------
# 字元樣式 DocxAttention（run 級）／段落樣式 DocxAttentionPara（整塊，如生圖 prompt）。一律 w:shd（val=clear），不用 w:highlight。
# 不是修訂標記：docx-revise 以衍生樣式 DocxRevNew__DocxAttention 保留，紫底優先；docx-finalize 對殘留者警示。
ATTN_RUN_ID, ATTN_RUN_NAME = "DocxAttention", "Docx Attention"
ATTN_PARA_ID, ATTN_PARA_NAME = "DocxAttentionPara", "Docx Attention Para"
ATTN_FILL = {"soft": "E1C4FF", "vivid": "CC99FF"}     # 與 docx-revise --theme 對應
DEFAULT_ATTN_THEME = "soft"
_ATTN_SPAN_RE = re.compile(r"\[((?:[^\[\]\\\n]|\\.)+)\]\{\.attn\}")
_ATTN_DIV_RE = re.compile(r"^(\s*:{3,})\s*(?:\{\s*\.attn\s*\}|attn)\s*$")


def prepare_attention_md(md):
    """md 前處理（不動 code fence 內）：`[文字]{.attn}` → run 樣式 DocxAttention；`::: attn` → 段落樣式 DocxAttentionPara。
    文字不含 `[`／`]`（巢狀請改用全形【】）。回傳 (md, 字元標記數, 區塊數)。"""
    out, fence, ns, nd = [], None, 0, 0
    for ln in md.split("\n"):
        m = _FENCE.match(ln)
        if m:
            tok = m.group(2)
            if fence is None:
                fence = tok[0]
            elif tok[0] == fence:
                fence = None
            out.append(ln)
            continue
        if fence is not None:
            out.append(ln)
            continue
        dm = _ATTN_DIV_RE.match(ln)
        if dm:
            out.append(f'{dm.group(1)} {{custom-style="{ATTN_PARA_NAME}"}}'); nd += 1
            continue
        ln, k = _ATTN_SPAN_RE.subn(lambda mm: f'[{mm.group(1)}]{{custom-style="{ATTN_RUN_NAME}"}}', ln)
        ns += k
        out.append(ln)
    return "\n".join(out), ns, nd


# ---------------- 修訂標記（note-revise 標記版 → docx 展示用；底色樣式同 docx-revise） ----------------
# 色表 SSOT（docx-revise revise_lib.THEMES 由此轉出）。辨識依據是字元樣式 ID，色碼只是外觀。
REV_THEMES = {
    "soft":  {"Deleted": "FFFF00", "Prev": "B6F2B6", "New": "66CCFF"},
    "vivid": {"Deleted": "FFFF00", "Prev": "00FF00", "New": "00FFFF"},
}
REV_STYLE_BASE = {"Deleted": "DocxRevDeleted", "Prev": "DocxRevPrev", "New": "DocxRevNew"}
_REV_TAG = re.compile(r'<(span|del) class="([^"]*)"((?: data-[a-z-]+="[^"]*")*) style="(?:background-color:#[0-9A-Fa-f]{6};)?color:#[0-9A-Fa-f]{6}">(.*?)</\1>')
_REV_STYLE_ID = re.compile(r"^(DocxRev(Deleted|New|Prev))(?:_*(DocxAttention))?$")


def prepare_revision_md(md):
    """note-revise 標記版 md 前處理（圍欄外）：rev-new／rev-prev／rev-del／attn 的 span／del → pandoc bracketed span 自訂字元樣式。
    attn 疊修訂 → DocxRev{X}__DocxAttention（紫優先）。回傳 (md, {樣式名: 次數})。"""
    out, fence, counts = [], None, {}

    def esc(t):
        return t.replace("[", "\\[").replace("]", "\\]")

    def sub(m):
        cl = m.group(2).split()
        kind = "Deleted" if "rev-del" in cl else "New" if "rev-new" in cl else "Prev" if "rev-prev" in cl else None
        attn = "attn" in cl
        if kind is None and not attn:
            return m.group(0)
        name = (REV_STYLE_BASE[kind] + ("__" + ATTN_RUN_ID if attn else "")) if kind else ATTN_RUN_NAME
        counts[name] = counts.get(name, 0) + 1
        return f'[{esc(m.group(4))}]{{custom-style="{name}"}}'
    for ln in md.split("\n"):
        m = _FENCE.match(ln)
        if m:
            tok = m.group(2)
            if fence is None:
                fence = tok[0]
            elif tok[0] == fence:
                fence = None
            out.append(ln)
        elif fence is not None:
            out.append(ln)
        else:
            out.append(_REV_TAG.sub(sub, ln))
    return "\n".join(out), counts


def ensure_revision_styles(doc, theme="soft"):
    """文件內 DocxRev{Deleted,New,Prev}（含 __DocxAttention 衍生）字元樣式設 w:shd（衍生取紫底）、Deleted 加刪除線，
    樣式名稱＝ID（Word 存檔會由名稱重推 ID）；並對引用這些樣式的 run 寫直接 w:shd（與 revise_lib.mark_run 同外觀）。回傳標記 run 數。"""
    styles = doc.styles.element
    fills = {}
    for st in styles.findall(qn("w:style")):
        m = _REV_STYLE_ID.match(st.get(qn("w:styleId")) or "")
        if not m or st.get(qn("w:type")) != "character":
            continue
        kind, attn = m.group(2), bool(m.group(3))
        fills[st.get(qn("w:styleId"))] = (kind, ATTN_FILL[DEFAULT_ATTN_THEME if theme not in ATTN_FILL else theme] if attn else REV_THEMES[theme][kind])
        st.find(qn("w:name")).set(qn("w:val"), st.get(qn("w:styleId")))
        for b in st.findall(qn("w:basedOn")):
            st.remove(b)
        rpr = st.find(qn("w:rPr"))
        if rpr is None:
            rpr = OxmlElement("w:rPr"); st.append(rpr)
        rpr_put(rpr, _shd(fills[st.get(qn("w:styleId"))][1]))
        if kind == "Deleted":
            rpr_put(rpr, OxmlElement("w:strike"))
    n = 0
    for r in doc.element.body.iter(qn("w:r")):
        rpr = r.find(qn("w:rPr"))
        rs = rpr.find(qn("w:rStyle")) if rpr is not None else None
        sid = rs.get(qn("w:val")) if rs is not None else None
        if sid in fills:
            rpr_put(rpr, _shd(fills[sid][1]))
            if fills[sid][0] == "Deleted":
                rpr_put(rpr, OxmlElement("w:strike"))
            n += 1
    return n


def ppr_put(ppr, el):
    """依 schema 順序把 el 放進 pPr（先移除同名）。"""
    order = ["pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl", "numPr", "suppressLineNumbers",
             "pBdr", "shd", "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap", "overflowPunct", "topLinePunct",
             "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd", "snapToGrid", "spacing", "ind", "contextualSpacing",
             "mirrorIndents", "suppressOverlap", "jc", "textDirection", "textAlignment", "textboxTightWrap",
             "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr", "pPrChange"]
    name = el.tag.split("}")[1]
    for old in ppr.findall(qn("w:" + name)):
        ppr.remove(old)
    idx = order.index(name)
    for i, ch in enumerate(ppr):
        n = ch.tag.split("}")[1]
        if n in order and order.index(n) > idx:
            ppr.insert(i, el)
            return
    ppr.append(el)


def _shd(fill):
    e = OxmlElement("w:shd")
    e.set(qn("w:val"), "clear"); e.set(qn("w:color"), "auto"); e.set(qn("w:fill"), fill)
    return e


def ensure_attention_styles(doc, theme=None):
    """確保 DocxAttention（字元）與 DocxAttentionPara（段落）樣式存在且為紫底（w:shd clear）；已存在者只修正定義。"""
    fill = ATTN_FILL[theme or DEFAULT_ATTN_THEME]
    styles = doc.styles.element
    have = {s.get(qn("w:styleId")): s for s in styles.findall(qn("w:style"))}
    for sid, name, typ in ((ATTN_RUN_ID, ATTN_RUN_NAME, "character"), (ATTN_PARA_ID, ATTN_PARA_NAME, "paragraph")):
        st = have.get(sid)
        if st is None:
            st = OxmlElement("w:style")
            st.set(qn("w:type"), typ); st.set(qn("w:customStyle"), "1"); st.set(qn("w:styleId"), sid)
            n = OxmlElement("w:name"); n.set(qn("w:val"), name); st.append(n)
            if typ == "paragraph":
                b = OxmlElement("w:basedOn"); b.set(qn("w:val"), "Normal" if "Normal" in have else ""); st.append(b)
                if not b.get(qn("w:val")):
                    st.remove(b)
            ui = OxmlElement("w:uiPriority"); ui.set(qn("w:val"), "99"); st.append(ui)
            styles.append(st)
        st.find(qn("w:name")).set(qn("w:val"), name)
        if typ == "character":
            for b in st.findall(qn("w:basedOn")):   # 不繼承 DefaultParagraphFont（其字型會被 apply_style_fonts 改寫而蓋掉段落字型）
                st.remove(b)
            rpr = st.find(qn("w:rPr"))
            if rpr is None:
                rpr = OxmlElement("w:rPr"); st.append(rpr)
            for hl in rpr.findall(qn("w:highlight")):
                rpr.remove(hl)
            rpr_put(rpr, _shd(fill))
        else:
            ppr = st.find(qn("w:pPr"))
            if ppr is None:
                ppr = OxmlElement("w:pPr")
                r_ = st.find(qn("w:rPr"))
                r_.addprevious(ppr) if r_ is not None else st.append(ppr)
            ppr_put(ppr, _shd(fill))
    return fill


def is_attention_style(sid):
    """sid 是否為注意樣式，或其 docx-revise 衍生樣式（DocxRev{Kind}__DocxAttention／DocxBox{Kind}__DocxAttentionPara）。"""
    return bool(sid) and sid.endswith((ATTN_RUN_ID, ATTN_PARA_ID))   # endswith：Word 存檔會去掉衍生 ID 的「__」


def attention_items(doc):
    """殘留的注意標記：[(類型 'run'|'para', 文字摘要)]（本文與表格內）。"""
    out = []
    for p in doc.element.body.iter(qn("w:p")):
        ppr = p.find(qn("w:pPr"))
        st = ppr.find(qn("w:pStyle")) if ppr is not None else None
        sid = st.get(qn("w:val")) if st is not None else None
        txt = "".join(t.text or "" for t in p.iter(qn("w:t")))
        if sid and sid.endswith(ATTN_PARA_ID):
            out.append(("para", txt))
            continue
        for r in p.iter(qn("w:r")):
            rpr = r.find(qn("w:rPr"))
            rs = rpr.find(qn("w:rStyle")) if rpr is not None else None
            if rs is not None and rs.get(qn("w:val")).endswith(ATTN_RUN_ID):
                out.append(("run", "".join(t.text or "" for t in r.iter(qn("w:t")))))
    return out


# ---------------- 版面 ----------------
A4_W_CM, A4_H_CM = 21.0, 29.7
MARGIN_NORMAL_CM = 2.54
MARGIN_NARROW_CM = 1.8
TWIP_PER_CM = 567
PIC_CAP = 0.9  # 圖高上限＝該頁型可用高 × 0.9（留段落外框／間距／圖說空間；Word 實機驗證）
PIC_MAXH_PORT_CM = round((A4_H_CM - 2 * MARGIN_NORMAL_CM) * PIC_CAP, 2)   # 直向 22.16
PIC_MAXH_LAND_CM = round((A4_W_CM - 2 * MARGIN_NORMAL_CM) * PIC_CAP, 2)   # 橫向 14.33
PIC_MAXW_PORT_CM = round(A4_W_CM - 2 * MARGIN_NORMAL_CM, 2)               # 15.92
PIC_MAXW_LAND_CM = 26.1                                                   # 橫向（左右 1.8cm）


def fix_picture_paragraph(p_el, keep_next=False):
    """圖片段落：單行距（Word 把含圖行高 × 倍數，1.25 倍會把圖推出頁面）、小間距、可選 keepNext（圖說在下）。
    直接寫在段落上（不改樣式），故 docx-revise 的 DocxBox* 衍生樣式（basedOn 原樣式）不會把 1.25 倍帶回。"""
    from docx.text.paragraph import Paragraph
    pf = Paragraph(p_el, None).paragraph_format
    pf.line_spacing = 1.0
    pf.space_before = Pt(3)
    pf.space_after = Pt(3)
    if keep_next:
        pf.keep_with_next = True


def usable_twips(landscape: bool, margin_cm: float) -> int:
    w = A4_H_CM if landscape else A4_W_CM
    return int((w - 2 * margin_cm) * TWIP_PER_CM)


def set_rfonts(rpr, font=None, latin=None):
    """font＝東亞字型；latin 省略＝同 font（四個欄位同名）；給定則 ascii／hAnsi／cs 用 latin（checkpoint：TNR＋標楷體）。"""
    font = font or DEFAULT_FONT
    latin = latin or font
    for old in rpr.findall(qn("w:rFonts")):
        rpr.remove(old)
    rf = OxmlElement("w:rFonts")
    for k in ("w:ascii", "w:hAnsi", "w:cs"):
        rf.set(qn(k), latin)
    rf.set(qn("w:eastAsia"), font)
    rpr.insert(0, rf)


def _set_sz(rpr, pt):
    for tag in ("w:sz", "w:szCs"):
        for old in rpr.findall(qn(tag)):
            rpr.remove(old)
        e = OxmlElement(tag)
        e.set(qn("w:val"), str(int(round(pt * 2))))
        rpr.append(e)


def apply_style_fonts(doc, font=None, latin=None, sizes=None):
    """所有段落／字元樣式字型改標楷體；字級依 SIZES_PT（sizes 可覆寫）；程式碼樣式也用標楷體 CODE_PT。
    Hyperlink 與注意標記字元樣式（DocxAttention）不設字型，沿用段落字型。"""
    font = font or DEFAULT_FONT
    sizes = sizes or SIZES_PT
    for st in doc.styles:
        if st.type not in (1, 2):
            continue
        rpr = st.element.get_or_add_rPr()
        if st.name != "Hyperlink" and st.element.get(qn("w:styleId")) != ATTN_RUN_ID:
            set_rfonts(rpr, font, latin)
        if st.name in ("Source Code", "Verbatim Char"):
            _set_sz(rpr, CODE_PT)
        elif st.name in sizes:
            _set_sz(rpr, sizes[st.name])
    # docDefaults
    dd = doc.styles.element.find(qn("w:docDefaults"))
    if dd is not None:
        rpr = dd.find(qn("w:rPrDefault")).find(qn("w:rPr"))
        set_rfonts(rpr, font, latin)
    enforce_min_size(doc)


def enforce_min_size(doc):
    """樣式與 run 中小於 MIN_PT 者一律拉到 MIN_PT。"""
    def fix(rpr):
        for tag in ("w:sz", "w:szCs"):
            for e in rpr.findall(qn(tag)):
                if int(e.get(qn("w:val"))) < MIN_PT * 2:
                    e.set(qn("w:val"), str(MIN_PT * 2))
    for st in doc.styles:
        if st.type in (1, 2):
            r = st.element.find(qn("w:rPr"))
            if r is not None:
                fix(r)
    for r in doc.element.body.iter(qn("w:rPr")):
        fix(r)


def style_runs_in_tables(doc, font=None):
    """表格內容字級 TABLE_PT（表格儲存格段落 run 明確設定，避免沿用 Normal 12）。"""
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p._p.iter(qn("w:r")):
                        rpr = r.find(qn("w:rPr"))
                        if rpr is None:
                            rpr = OxmlElement("w:rPr")
                            r.insert(0, rpr)
                        if rpr.find(qn("w:sz")) is None:
                            _set_sz(rpr, TABLE_PT)


# ---------------- 儲存格分段（md 前處理） ----------------
BR = "§§BR§§"  # 佔位符，pandoc 後再轉為 w:br
_CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
_KNOWN = "用途|背景|建議格式|事實|不確定|我方推薦|講實話|白話|重點|結論|注意|備註|說明|建議|風險|選項|判讀|依據"
_END = "。；！？）)」』"
# 粗體短標籤（**用途**： 或 **用途：**）；前面須為句末符號（含其後空白），即不在儲存格開頭
_LABEL_RE = re.compile(
    r"(?<=[" + _END + r"])\s*(?=\*\*(?:[^*。\n]{1,16}\*\*[：:]|[^*。\n]{1,16}[：:]\*\*|(?:" + _KNOWN + r")[：:]))")
# 未加粗的「背景：」「用途：」等已知標籤
_PLAIN_RE = re.compile(r"(?<=[" + _END + r"])\s*(?=(?:" + _KNOWN + r")[：:])")
_CIRC_RUN = re.compile(r"[" + _CIRC + r"]")


def _split_circled(row: str, min_avg=20):
    """①②③ 若每項平均長度 >= min_avg 才逐項換行（短項如「①姓名、②序號」保持行內）。"""
    pos = [m.start() for m in _CIRC_RUN.finditer(row)]
    if len(pos) < 2:
        return row
    segs = [row[a:b] for a, b in zip(pos, pos[1:] + [len(row)])]
    # 最後一段含後續文字，取到第一個句號為止
    segs[-1] = re.split(r"[。|]", segs[-1])[0]
    if sum(len(s) for s in segs) / len(segs) < min_avg:
        return row
    out, last = [], 0
    for i, p in enumerate(pos):
        out.append(row[last:p])
        before = row[:p].rstrip()
        if not before.endswith("|") and not before.endswith(BR):
            out.append(BR)
        last = p
    out.append(row[last:])
    return "".join(out)


def split_table_cells(md: str):
    """對 pipe table 資料列：<br> -> 換行；粗體／已知標籤前換行；長 ①②③ 逐項換行。回傳 (md, 分段數)。"""
    n = 0
    lines = md.split("\n")
    in_code = False
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith("```"):
            in_code = not in_code
        if in_code or not ln.lstrip().startswith("|"):
            continue
        if re.match(r"^\s*\|[\s:\-|]+\|\s*$", ln):  # 分隔列
            continue
        new = re.sub(r"<br\s*/?>", BR, ln, flags=re.I)
        new = _LABEL_RE.sub(BR, new)
        new = _PLAIN_RE.sub(BR, new)
        new = _split_circled(new)
        new = re.sub(r"(?:\s*" + re.escape(BR) + r"\s*){2,}", BR, new)
        new = re.sub(r"\|\s*" + re.escape(BR) + r"\s*", "| ", new)
        n += new.count(BR) - ln.count(BR)
        lines[i] = new
    return "\n".join(lines), n


def materialize_breaks(doc):
    """把 BR 佔位符轉成真正的 w:br 換行（保留 run 格式）。"""
    cnt = 0
    for t in list(doc.element.body.iter(qn("w:t"))):
        if t.text and BR in t.text:
            parts = t.text.split(BR)
            run = t.getparent()
            idx = list(run).index(t)
            run.remove(t)
            for j, part in enumerate(parts):
                if j:
                    run.insert(idx, OxmlElement("w:br")); idx += 1; cnt += 1
                part = part.lstrip() if j else part
                if part:
                    nt = OxmlElement("w:t"); nt.set(qn("xml:space"), "preserve"); nt.text = part
                    run.insert(idx, nt); idx += 1
    return cnt


# ---------------- 表格欄寬自適應＋QA ----------------
def vis_len(s):
    return sum(2 if ord(c) > 0x2E80 else 1 for c in s)


def _unit_twip(pt=TABLE_PT):
    return pt * 10  # 半形 = 0.5em = pt*10 twip（pt*20/2）


CELL_PAD = 200 + 60  # 左右 cell margin 100+100 + 緩衝


def _cell_lines(cell):
    """儲存格各「顯示行」（段落以及 w:br 分行）文字。"""
    lines = []
    for p in cell.paragraphs:
        buf = []
        for node in p._p.iter():
            if node.tag == qn("w:t"):
                buf.append(node.text or "")
            elif node.tag == qn("w:br"):
                lines.append("".join(buf)); buf = []
        lines.append("".join(buf))
    return lines


_TOKEN = re.compile(r"[A-Za-z0-9_./:\-@#%&=?+~()\[\]{}]+")


def _longest_unbreakable(text, is_header):
    """不可斷詞顯示寬（半形單位）。表頭整段不斷；內文僅 ASCII 詞（URL 等，上限 28）。"""
    if is_header:
        return vis_len(text.strip())
    m = 0
    for t in _TOKEN.findall(text):
        m = max(m, min(vis_len(t), 28))
    return max(m, 4)  # 內文 CJK 至少容納 2 個全形字


SHORT_COL_UNITS = 16  # 欄內最長行 ≤ 此寬（中日韓字 2／ASCII 1）視為短欄


def analyze_table(tbl):
    n = len(tbl.columns)
    info = []
    rowlens = [[0] * n for _ in tbl.rows]
    for ci in range(n):
        mx = 0; tot = 0; cnt = 0; unb = 4; hdr = 0
        for ri, row in enumerate(tbl.rows):
            try:
                cell = row.cells[ci]
            except IndexError:
                continue
            for ln in _cell_lines(cell):
                L = vis_len(ln)
                mx = max(mx, L)
                unb = max(unb, _longest_unbreakable(ln, ri == 0))
            plen = sum(vis_len(l) for l in _cell_lines(cell))
            rowlens[ri][ci] = [vis_len(l) for l in _cell_lines(cell)]
            tot += plen; cnt += 1
            if ri == 0:
                hdr = vis_len(cell.text.strip())
        if mx <= SHORT_COL_UNITS:  # 短欄（如「P2 最好確認」「由 PMO 轉 MIS」）整格不拆行
            unb = max(unb, mx)
        info.append({"max": mx, "avg": tot / max(cnt, 1), "unb": unb, "hdr": hdr})
    info[0]["_rows"] = rowlens if n else None
    return info


def est_lines(info, widths, pt=TABLE_PT):
    """估計各列行數（每格：各顯示行依欄寬折行後加總；列高＝各欄最大）取平均。"""
    rows = info[0].get("_rows") or []
    u = _unit_twip(pt)
    tot = 0
    for r in rows[1:] or rows:
        mx = 1
        for ci, ls in enumerate(r):
            cap = max((widths[ci] - CELL_PAD) / u, 2)
            mx = max(mx, sum(max(1, -(-L // int(cap))) for L in (ls or [0])))
        tot += mx
    return tot / max(len(rows[1:] or rows), 1)


def plan_widths(info, total):
    """回傳 (widths_twips, min_widths_twips)。"""
    u = _unit_twip()
    mins = [int(i["unb"] * u + CELL_PAD) for i in info]
    want = [max(i["avg"] * 0.6 + min(i["max"], 200) * 0.4, i["unb"]) for i in info]
    smin = sum(mins)
    if smin >= total:
        k = total / smin
        return [int(m * k) for m in mins], mins
    extra = total - smin
    # 超額需求：以 want 與 min 的差分配；短欄（want 小）自然保持窄
    exc = [int(max(w * u + CELL_PAD - m, 0)) for w, m in zip(want, mins)]
    se = sum(exc)
    if se <= extra:  # 全部需求都能滿足：多餘再按需求比例攤
        ws = [m + e for m, e in zip(mins, exc)]
        left = total - sum(ws)
        ws = [int(w + left * w / sum(ws)) for w in ws]
    else:
        ws = [int(m + extra * e / se) for m, e in zip(mins, exc)]
    return ws, mins


def classify_table(info, cols):
    """'normal'|'narrow'|'landscape'。narrow＝左右邊界 1.8cm；landscape＝橫向頁。
    判準：以該寬度規劃欄寬後，(1) 最小欄寬總和放得下，且 (2) 估計平均列高 <= 18 行；
    依序試 normal→narrow；皆不達標才橫向（橫向估計列高須比 narrow 至少少 25%，否則仍用 narrow）。"""
    u = _unit_twip()
    smin = sum(i["unb"] * u + CELL_PAD for i in info)
    res = {}
    for mode, margin, land in (("normal", MARGIN_NORMAL_CM, False), ("narrow", MARGIN_NARROW_CM, False),
                               ("landscape", MARGIN_NARROW_CM, True)):
        w = usable_twips(land, margin)
        ws, _ = plan_widths(info, w)
        res[mode] = (smin <= w * 0.95, est_lines(info, ws))
    for mode in ("normal", "narrow"):
        if res[mode][0] and res[mode][1] <= 18:
            return mode
    if res["narrow"][0] and res["landscape"][1] > res["narrow"][1] * 0.75:
        return "narrow"
    return "landscape"


def qa_table(info, widths, idx, font_pt=TABLE_PT):
    """欄寬 < 該欄最長不可斷詞所需寬 -> 警告字串清單。"""
    u = _unit_twip(font_pt)
    warns = []
    for ci, (i, w) in enumerate(zip(info, widths)):
        need = int(i["unb"] * u + 200)
        if w < need:
            warns.append(f"[table-qa] 表{idx} 第{ci + 1}欄寬 {w} < 不可斷詞所需 {need} twip")
    return warns


def apply_widths(tbl, widths):
    grid = tbl._tbl.find(qn("w:tblGrid"))
    if grid is not None:
        for gc, w in zip(grid.findall(qn("w:gridCol")), widths):
            gc.set(qn("w:w"), str(w))
    n = len(widths)
    for row in tbl.rows:
        for ci, cell in enumerate(row.cells):
            if ci < n:
                tcPr = cell._tc.get_or_add_tcPr()
                for old in tcPr.findall(qn("w:tcW")):
                    tcPr.remove(old)
                tw = OxmlElement("w:tcW"); tw.set(qn("w:w"), str(widths[ci])); tw.set(qn("w:type"), "dxa")
                tcPr.insert(0, tw)
    tblPr = tbl._tbl.tblPr
    for tag in ("w:tblW", "w:tblLayout"):
        for old in tblPr.findall(qn(tag)):
            tblPr.remove(old)
    tw = OxmlElement("w:tblW"); tw.set(qn("w:w"), str(sum(widths))); tw.set(qn("w:type"), "dxa"); tblPr.append(tw)
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)


# ---------------- 橫向／窄邊界 section ----------------
def _mk_sectpr(template, landscape, margin_cm):
    import copy
    sp = copy.deepcopy(template)
    for o in sp.findall(qn("w:type")):
        sp.remove(o)
    pg = sp.find(qn("w:pgSz"))
    if pg is None:
        pg = OxmlElement("w:pgSz"); sp.append(pg)
    w, h = (A4_H_CM, A4_W_CM) if landscape else (A4_W_CM, A4_H_CM)
    pg.set(qn("w:w"), str(int(w * TWIP_PER_CM))); pg.set(qn("w:h"), str(int(h * TWIP_PER_CM)))
    if landscape:
        pg.set(qn("w:orient"), "landscape")
    elif pg.get(qn("w:orient")):
        del pg.attrib[qn("w:orient")]
    mg = sp.find(qn("w:pgMar"))
    if mg is None:
        mg = OxmlElement("w:pgMar"); sp.append(mg)
    side = int(margin_cm * TWIP_PER_CM)
    mg.set(qn("w:left"), str(side)); mg.set(qn("w:right"), str(side))
    for k, v in (("top", MARGIN_NORMAL_CM), ("bottom", MARGIN_NORMAL_CM)):
        mg.set(qn("w:" + k), str(int(v * TWIP_PER_CM)))
    mg.set(qn("w:header"), "720"); mg.set(qn("w:footer"), str(int(1.25 * TWIP_PER_CM))); mg.set(qn("w:gutter"), "0")
    return sp


def _section_break_par(sectpr):
    p = OxmlElement("w:p")
    ppr = OxmlElement("w:pPr")
    # 不可用 lineRule=exact（Word 實機：緊接在圖片段落後的 exact 1pt 分節段會讓前一段的圖被推出頁面而不可見）；
    # 改單行距＋段落標記 1pt 字，視覺高度≈0
    sp = OxmlElement("w:spacing"); sp.set(qn("w:before"), "0"); sp.set(qn("w:after"), "0"); sp.set(qn("w:line"), "240"); sp.set(qn("w:lineRule"), "auto")
    rpr = OxmlElement("w:rPr")
    for tg in ("w:sz", "w:szCs"):
        z = OxmlElement(tg); z.set(qn("w:val"), "2"); rpr.append(z)
    ppr.append(sp); ppr.append(rpr); ppr.append(sectpr); p.append(ppr)
    return p


def apply_sections(doc, table_modes, landscape_elems=(), gap=10):
    """table_modes: {table_index: 'narrow'|'landscape'}。為這些表（及相鄰標題）建立獨立 section。
    相同模式且間隔 <= gap 個 body 元素的範圍合併，避免頻繁切頁。回傳 [(mode, 起, 迄)]。"""
    body = doc.element.body
    kids = [k for k in body if k.tag != qn("w:sectPr")]
    final = body.find(qn("w:sectPr"))
    tbls = [k for k in kids if k.tag == qn("w:tbl")]
    ranges = []
    items = [(kids.index(tbls[ti]), m) for ti, m in table_modes.items() if m != "normal"]
    items += [(kids.index(e), "landscape") for e in landscape_elems if e in kids]
    for a, mode in sorted(items):
        s = a
        # 往前吃標題（最多回看 3 個元素）與其間說明段
        for back in range(1, 4):
            if a - back < 0:
                break
            k = kids[a - back]
            if k.tag == qn("w:p"):
                ps = k.find(qn("w:pPr"))
                st = ps.find(qn("w:pStyle")) if ps is not None else None
                if st is not None and st.get(qn("w:val")).lower().startswith(("heading", "1", "2", "3")):
                    s = a - back
                    break
        # 往後吃圖說：圖片段落緊接的圖說須同 section，否則分節段把圖說推到下一頁（36 圖 1.1-b 實例）
        if a + 1 < len(kids) and kids[a].find(".//" + qn("w:drawing")) is not None and is_caption_el(kids[a + 1]):
            a += 1
        ranges.append([mode, s, a])
    merged = []
    for r in ranges:
        if merged and r[1] - merged[-1][2] <= gap:
            if r[0] == "landscape":
                merged[-1][0] = "landscape"  # narrow 與 landscape 相鄰：併入橫向
            merged[-1][2] = max(merged[-1][2], r[2])
        else:
            merged.append(r)
    # 防重疊
    for i in range(1, len(merged)):
        if merged[i][1] <= merged[i - 1][2]:
            merged[i][1] = merged[i - 1][2] + 1
    for mode, s, e in reversed(merged):
        land = mode == "landscape"
        end_par = _section_break_par(_mk_sectpr(final, land, MARGIN_NARROW_CM))
        kids[e].addnext(end_par)
        if s > 0:
            prev = _section_break_par(_mk_sectpr(final, False, MARGIN_NORMAL_CM))
            kids[s].addprevious(prev)
    return [(m, s, e) for m, s, e in merged]


def fit_tables_to_sections(doc):
    """依各表『實際所在 section』可用寬（頁寬－左右邊界）重排欄寬，使表總寬＝可用寬。
    必須在 apply_sections 之後呼叫（merge 可能把表併進橫向／窄邊界 section）。
    一併保證 tblW／gridCol／tcW 一致、tblLayout=fixed。回傳 [(表號, 可用寬twip, 模式)]。"""
    body = doc.element.body
    final = body.find(qn("w:sectPr"))
    # 先收集 (元素, 所屬 sectPr)
    pending, sect_of = [], {}
    kids = [k for k in body if k.tag != qn("w:sectPr")]
    for k in kids:
        pending.append(k)
        sp = None
        if k.tag == qn("w:p"):
            ppr = k.find(qn("w:pPr"))
            sp = ppr.find(qn("w:sectPr")) if ppr is not None else None
        if sp is not None:
            for e in pending:
                sect_of[e] = sp
            pending = []
    for e in pending:
        sect_of[e] = final
    from docx.table import Table
    out = []
    for ti, tbl_el in enumerate(t for t in kids if t.tag == qn("w:tbl")):
        sp = sect_of[tbl_el]
        pg, mg = sp.find(qn("w:pgSz")), sp.find(qn("w:pgMar"))
        w = int(pg.get(qn("w:w"))) - int(mg.get(qn("w:left"))) - int(mg.get(qn("w:right")))
        land = int(pg.get(qn("w:w"))) > int(pg.get(qn("w:h")))
        tbl = Table(tbl_el, doc._body)
        info = analyze_table(tbl)
        ws, _ = plan_widths(info, w)
        ws[ws.index(max(ws))] += w - sum(ws)  # 湊整，總寬恰為可用寬
        apply_widths(tbl, ws)
        out.append((ti + 1, w, "landscape" if land else ("narrow" if w > usable_twips(False, MARGIN_NORMAL_CM) else "normal")))
    return out


# ---------------- 表格分頁規則（Word 實機：小表整張搬下頁，不留孤頭表頭） ----------------
TBL_LINE_TW = 330   # 表格每行文字高（11pt 標楷體 Compact 1.1 倍；Word 實測校準，偏保守）
TBL_ROW_PAD_TW = 80 + 40  # 儲存格上下 40+40 ＋ 段後 40
TBL_FIT_RATIO = 0.85  # 估高 ≤ 該節可用高 × 此值 → 視為「一頁放得下」


def _section_pages(doc):
    """{body 元素: (頁寬, 頁高, 上邊界, 下邊界)}（各元素所屬 section）。"""
    body = doc.element.body
    final = body.find(qn("w:sectPr"))
    pending, out = [], {}

    def dims(sp):
        pg, mg = sp.find(qn("w:pgSz")), sp.find(qn("w:pgMar"))
        return (int(pg.get(qn("w:w"))), int(pg.get(qn("w:h"))), int(mg.get(qn("w:top"))), int(mg.get(qn("w:bottom"))))
    for k in body:
        if k.tag == qn("w:sectPr"):
            continue
        pending.append(k)
        ppr = k.find(qn("w:pPr")) if k.tag == qn("w:p") else None
        sp = ppr.find(qn("w:sectPr")) if ppr is not None else None
        if sp is not None:
            for e in pending:
                out[e] = dims(sp)
            pending = []
    for e in pending:
        out[e] = dims(final)
    return out


def estimate_row_heights(tbl):
    """各列估計高度（twip）：每格各顯示行依該欄寬折行 → 行數取各欄最大 × TBL_LINE_TW ＋ 列 padding。"""
    info = analyze_table(tbl)
    rows = info[0].get("_rows") or []
    grid = tbl._tbl.find(qn("w:tblGrid"))
    widths = [int(g.get(qn("w:w")) or 0) for g in grid.findall(qn("w:gridCol"))]
    u = _unit_twip()
    hs = []
    for r in rows:
        mx = 1
        for ci, ls in enumerate(r):
            cap = max((widths[ci] - CELL_PAD) / u, 2) if ci < len(widths) else 2
            mx = max(mx, sum(max(1, -(-L // int(cap))) for L in (ls or [0])))
        hs.append(mx * TBL_LINE_TW + TBL_ROW_PAD_TW)
    return hs


def _keep_next(p_el, on=True):
    from docx.text.paragraph import Paragraph
    Paragraph(p_el, None).paragraph_format.keep_with_next = on


_CAP_RE = re.compile(r"^\s*(?:圖|表|Figure|Fig\.?)\s*[\d０-９]")


def is_caption_el(p):
    """圖說段落：Caption／ImageCaption 樣式、緊接圖片段落之後、或「圖 N…」開頭且前一段為圖片段落。"""
    if p is None or p.tag != qn("w:p"):
        return False
    ppr = p.find(qn("w:pPr"))
    st = ppr.find(qn("w:pStyle")) if ppr is not None else None
    if st is not None and st.get(qn("w:val")) in ("ImageCaption", "Caption"):
        return True
    prev = p.getprevious()
    has_text = any((t.text or "").strip() for t in p.iter(qn("w:t")))
    return bool(has_text and prev is not None and prev.tag == qn("w:p") and prev.find(".//" + qn("w:drawing")) is not None)


def _is_heading_el(p):
    ppr = p.find(qn("w:pPr"))
    st = ppr.find(qn("w:pStyle")) if ppr is not None else None
    return st is not None and st.get(qn("w:val")).lower().startswith("heading")


def paginate_tables(doc):
    """表格分頁規則（在 apply_sections／fit_tables_to_sections 之後呼叫；欄寬與 section 已定）。
    (1) 一頁放得下（估高 ≤ 該節可用高×0.85）：每列 cantSplit，除末列外每格段落 keepNext → Word 整張搬到下頁。
    (2) 放不下：允許跨頁；列 cantSplit、表頭重複（tblHeader）；表頭＋第 1 資料列 keepNext，使表頭與前 2 個資料列同頁，不留孤頭。
    (3) 表格前一段（導言，非圖片段落）keepNext；若其前為標題也 keepNext（標題由樣式已 keepNext，此處再保證）。
    (4) 單列估高 > 可用高×0.9 的列不設 cantSplit（否則 Word 把超出頁面的內容裁掉）。
    回傳 [(表號, 估高twip, 可用高twip, 'fit'|'split')]。"""
    from docx.table import Table
    sec = _section_pages(doc)
    out = []
    body = doc.element.body
    for ti, tbl_el in enumerate(t for t in body if t.tag == qn("w:tbl")):
        tbl = Table(tbl_el, doc._body)
        _pw, ph, mt, mb = sec[tbl_el]
        usable = ph - mt - mb
        hs = estimate_row_heights(tbl)
        total = sum(hs)
        fit = total <= usable * TBL_FIT_RATIO
        rows = tbl_el.findall(qn("w:tr"))
        for ri, tr in enumerate(rows):
            trpr = tr.find(qn("w:trPr"))
            if trpr is None:
                trpr = OxmlElement("w:trPr"); tr.insert(0, trpr)
            hdr = trpr.find(qn("w:tblHeader")) is not None
            for tg in ("w:cantSplit", "w:tblHeader"):  # 去重＋依 schema 順序（cantSplit → tblHeader）
                for e in trpr.findall(qn(tg)):
                    trpr.remove(e)
            oversize = hs[ri] > usable * 0.9 if ri < len(hs) else False  # 單列比一頁還高：cantSplit 會讓 Word 把內容裁掉／推出頁面
            if not oversize:
                trpr.insert(0, OxmlElement("w:cantSplit"))
            if hdr:
                trpr.append(OxmlElement("w:tblHeader"))
            if fit:
                keep = ri < len(rows) - 1
            else:
                keep = ri < min(2, len(rows) - 1)  # 表頭、第 1 資料列
            for p in tr.iter(qn("w:p")):
                _keep_next(p, keep)
        # 導言／標題 keepNext
        prev = tbl_el.getprevious()
        if prev is not None and prev.tag == qn("w:p") and prev.find(".//" + qn("w:drawing")) is None and not is_caption_el(prev):
            # 圖說段落（須與其圖同頁，不可被表格的 keepNext 鏈拖到下頁）與圖片段落都不可串進來：圖（可高達整頁）＋表格的 keepNext 鏈超過一頁時 Word 會整條放棄，表頭反而孤立在頁底（Word 實機驗證）
            ppr = prev.find(qn("w:pPr"))
            if ppr is None or ppr.find(qn("w:sectPr")) is None:  # 分節段不動（保持 section 邊界語意）
                _keep_next(prev, True)
                pp = prev.getprevious()
                if pp is not None and pp.tag == qn("w:p") and _is_heading_el(pp):
                    _keep_next(pp, True)
        out.append((ti + 1, total, usable, "fit" if fit else "split"))
    return out


if __name__ == "__main__":
    print(__doc__)
