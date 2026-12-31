#!/usr/bin/env python3
"""docx-revise / docx-finalize 共用函式庫。

標記辨識＝字元樣式（rStyle）：DocxRevDeleted / DocxRevPrev / DocxRevNew；色碼只是外觀。
run 原本已有字元樣式 S（如 VerbatimChar、Hyperlink）時，用衍生樣式 `DocxRevX__S`（basedOn S）保留原樣式，
解除標記時還原 S。標記 run 另寫入直接 w:shd（＋刪除線），以確保各種檢視器皆可見。
"""
import copy
import datetime
import re
import sys
from pathlib import Path

from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from lxml import etree

# 版本檔命名、emoji、rpr_put 等共用 SSOT 在 note-to-docx/scripts/docx_style.py
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ntd_locate  # noqa: E402  跨 plugin 解析 note-to-docx（tool-note）
ntd_locate.ensure_on_path()
import docx_style as ds  # noqa: E402
from docx_style import (TEMPLATES, DEFAULT_TEMPLATE, parse_version_name, parse_final_name,  # noqa: E402,F401
                        version_name, final_name, list_versions, version_conflicts, norm_text, strip_emoji,
                        rpr_put, RPR_ORDER, file_variant, name_variant, is_attention_style)

# ---------- 主題與樣式 ----------
THEMES = ds.REV_THEMES  # 色表 SSOT 在 note-to-docx docx_style.REV_THEMES（261105 轉出）
DEFAULT_THEME = "soft"
BASE = {"Deleted": "DocxRevDeleted", "Prev": "DocxRevPrev", "New": "DocxRevNew"}
# 樣式名稱＝樣式 ID（Word 存檔時會由名稱重新推導 styleId：「Doc Rev New」→「DocRevNew」會讓辨識失效；名稱與 ID 相同則原樣保留，
# 這樣 checkpoint 版型以 Word 更新欄位後仍可辨識標記）
NAME = dict(BASE)
KIND_OF_BASE = {v: k for k, v in BASE.items()}
SEP = "__"

class OpError(Exception):
    """操作／錨點錯誤（不猜，直接回報）。"""


def local(el):
    return etree.QName(el).localname


def mk_shd(fill):
    s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), fill)
    return s


def mk_strike():
    return OxmlElement("w:strike")


# ---------- 標記辨識 ----------
def parse_style_id(sid):
    """回傳 (kind, orig_style_id) 或 (None, sid)。"""
    if not sid:
        return None, None
    base, _, orig = sid.partition(SEP)
    if base in KIND_OF_BASE:
        return KIND_OF_BASE[base], (orig or None)
    for b, k in KIND_OF_BASE.items():  # Word 存檔會把已使用樣式 ID 的「__」拿掉（DocxRevNew__X → DocxRevNewX）→ 以前綴還原
        if sid.startswith(b) and len(sid) > len(b):
            return k, sid[len(b):]
    return None, sid


def run_style_id(r):
    rpr = r.find(qn("w:rPr"))
    if rpr is None:
        return None
    rs = rpr.find(qn("w:rStyle"))
    return rs.get(qn("w:val")) if rs is not None else None


def run_kind(r):
    return parse_style_id(run_style_id(r))[0]


# ---------- 注意標記（DocxAttention／DocxAttentionPara；紫底，非修訂標記） ----------
# 帶注意樣式的 run 被標 New/Prev/Deleted 時：rStyle 衍生為 DocxRevX__DocxAttention（修訂狀態仍由樣式 ID 辨識），
# 底色以紫色優先（直接 w:shd 與樣式定義皆紫）；注意段落（DocxAttentionPara）內的標記 run 同樣紫色優先，
# 修訂狀態另由段落外框（DocxBox*__DocxAttentionPara）呈現。
def attn_fill(theme):
    return ds.ATTN_FILL[theme]


def _is_attn_run_id(orig):
    return bool(orig) and orig.endswith(ds.ATTN_RUN_ID)


def in_attention_para(r):
    for a in r.iterancestors():
        if a.tag == qn("w:p"):
            sid = p_style_id(a)
            return bool(sid) and sid.endswith(ds.ATTN_PARA_ID)
    return False


def run_is_attention(r, orig=None):
    if orig is None:
        orig = parse_style_id(run_style_id(r))[1]
    return _is_attn_run_id(orig) or in_attention_para(r)


def _fill_for(kind, orig, theme):
    return attn_fill(theme) if _is_attn_run_id(orig) else THEMES[theme][kind]


def ensure_styles(doc, theme):
    """確保三個基底字元樣式存在，並依主題更新底色；衍生樣式一併更新（注意衍生樣式維持紫底）。"""
    styles = doc.styles.element
    colors = THEMES[theme]
    ds.ensure_attention_styles(doc, theme)
    existing = {s.get(qn("w:styleId")): s for s in styles.findall(qn("w:style"))}
    for kind, sid in BASE.items():
        if sid not in existing:
            existing[sid] = _make_style(styles, sid, sid, None, kind, colors[kind])
    for sid, st in list(existing.items()):
        kind, orig_ = parse_style_id(sid)
        if kind:
            _set_style_color(st, kind, _fill_for(kind, orig_, theme))
        bk, _ = parse_box_id(sid)
        if bk:
            _set_box_border(st, colors[bk])
    return existing


def _make_style(styles, sid, name, based_on, kind, fill):
    st = OxmlElement("w:style")
    st.set(qn("w:type"), "character"); st.set(qn("w:customStyle"), "1"); st.set(qn("w:styleId"), sid)
    n = OxmlElement("w:name"); n.set(qn("w:val"), name); st.append(n)
    if based_on:  # 基底樣式不設 basedOn：避免繼承 DefaultParagraphFont 被改寫的字型而蓋掉段落樣式字型
        b = OxmlElement("w:basedOn"); b.set(qn("w:val"), based_on); st.append(b)
    ui = OxmlElement("w:uiPriority"); ui.set(qn("w:val"), "99"); st.append(ui)
    st.append(OxmlElement("w:rPr"))
    styles.append(st)
    _set_style_color(st, kind, fill)
    return st


def _set_style_color(st, kind, fill):
    rpr = st.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr"); st.append(rpr)
    rpr_put(rpr, mk_shd(fill))
    if kind == "Deleted":
        rpr_put(rpr, mk_strike())


def style_for(doc, kind, orig, theme):
    sid = BASE[kind] if not orig else f"{BASE[kind]}{SEP}{orig}"
    styles = doc.styles.element
    for s in styles.findall(qn("w:style")):
        if s.get(qn("w:styleId")) in (sid, sid.replace(SEP, "")):  # 含 Word 去掉「__」後的 ID
            return s.get(qn("w:styleId"))
    _make_style(styles, sid, sid, orig, kind, _fill_for(kind, orig, theme))
    return sid


# ---------- run 基本操作 ----------
def run_text(r):
    out = []
    for ch in r:
        n = local(ch)
        if n == "t":
            out.append(ch.text or "")
        elif n == "tab":
            out.append("\t")
        elif n in ("br", "cr"):
            out.append("\n")
        elif n == "noBreakHyphen":
            out.append("-")
    return "".join(out)


def run_simple(r):
    return all(local(c) in ("rPr", "t", "lastRenderedPageBreak") for c in r)  # Word 存檔會插入 lastRenderedPageBreak（純排版快取）


def run_has_content(r):
    """run 是否承載內容（文字或圖等）。fldChar/instrText 不算。"""
    for ch in r:
        n = local(ch)
        if n in ("rPr", "fldChar", "instrText", "lastRenderedPageBreak"):
            continue
        if n == "t" and not (ch.text or ""):
            continue
        return True
    return False


def set_run_text(r, text):
    for t in r.findall(qn("w:t")):
        r.remove(t)
    t = OxmlElement("w:t"); t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve"); t.text = text
    r.append(t)


def new_run(template_rpr, text):
    r = OxmlElement("w:r")
    if template_rpr is not None:
        r.append(copy.deepcopy(template_rpr))
    parts = text.split("\n")
    for i, seg in enumerate(parts):
        if i:
            r.append(OxmlElement("w:br"))
        t = OxmlElement("w:t"); t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve"); t.text = seg
        r.append(t)
    return r


def mark_run(doc, r, kind, theme):
    rpr = r.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr"); r.insert(0, rpr)
    k0, orig = parse_style_id(run_style_id(r))
    sid = style_for(doc, kind, orig, theme)
    rs = OxmlElement("w:rStyle"); rs.set(qn("w:val"), sid)
    rpr_put(rpr, rs)
    rpr_put(rpr, mk_shd(attn_fill(theme) if run_is_attention(r, orig) else THEMES[theme][kind]))
    if kind == "Deleted":
        rpr_put(rpr, mk_strike())
    elif k0 == "Deleted":
        for s in rpr.findall(qn("w:strike")):
            rpr.remove(s)


def unmark_run(r):
    """移除標記（還原原字元樣式、清直接 shd；Deleted 另清刪除線）。"""
    rpr = r.find(qn("w:rPr"))
    if rpr is None:
        return
    kind, orig = parse_style_id(run_style_id(r))
    if kind is None:
        return
    for rs in rpr.findall(qn("w:rStyle")):
        rpr.remove(rs)
    if orig:
        e = OxmlElement("w:rStyle"); e.set(qn("w:val"), orig); rpr_put(rpr, e)
    for s in rpr.findall(qn("w:shd")):
        rpr.remove(s)
    if kind == "Deleted":
        for s in rpr.findall(qn("w:strike")):
            rpr.remove(s)
    if len(rpr) == 0:
        r.remove(rpr)


def clean_template(r, drop_attention=False):
    """取 run 的 rPr 作為新文字模板（去除標記）；drop_attention＝一併去掉紫底注意樣式（填寫待填處：填好即非待確認）。"""
    tmp = copy.deepcopy(r)
    unmark_run(tmp)
    rpr = tmp.find(qn("w:rPr"))
    if drop_attention and rpr is not None and _is_attn_run_id(run_style_id(tmp)):
        for e in rpr.findall(qn("w:rStyle")) + rpr.findall(qn("w:shd")):
            rpr.remove(e)
    return rpr


def is_attention_run(r):
    """run 是否為紫底注意標記（含已被標 New／Prev／Deleted 的衍生樣式）。"""
    _k, orig = parse_style_id(run_style_id(r))
    return _is_attn_run_id(orig or run_style_id(r))


# ---------- 圖片段落外框（段落樣式 DocxBox{Kind}__{orig}；辨識＝樣式 ID，與色碼無關） ----------
BOXBASE = {"Deleted": "DocxBoxDeleted", "Prev": "DocxBoxPrev", "New": "DocxBoxNew"}
KIND_OF_BOX = {v: k for k, v in BOXBASE.items()}
BOXNAME = dict(BOXBASE)  # 名稱＝ID（理由同 NAME）


def parse_box_id(sid):
    """回傳 (kind, orig_style_id) 或 (None, sid)。"""
    if not sid:
        return None, None
    base, _, orig = sid.partition(SEP)
    if base in KIND_OF_BOX:
        return KIND_OF_BOX[base], (orig or None)
    for b, k in KIND_OF_BOX.items():  # Word 存檔去掉「__」的容錯（同 parse_style_id）
        if sid.startswith(b) and len(sid) > len(b):
            return k, sid[len(b):]
    return None, sid


def p_style_id(p):
    ppr = p.find(qn("w:pPr"))
    st = ppr.find(qn("w:pStyle")) if ppr is not None else None
    return st.get(qn("w:val")) if st is not None else None


def p_box_kind(p):
    return parse_box_id(p_style_id(p))[0]


def _set_box_border(st, fill):
    ppr = st.find(qn("w:pPr"))
    if ppr is None:
        ppr = OxmlElement("w:pPr"); st.append(ppr)
    for old in ppr.findall(qn("w:pBdr")):
        ppr.remove(old)
    bd = OxmlElement("w:pBdr")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement("w:" + side)
        for k, v in (("w:val", "single"), ("w:sz", "24"), ("w:space", "4"), ("w:color", fill)):
            e.set(qn(k), v)
        bd.append(e)
    # schema：pBdr 在 pStyle/keepNext/…/numPr 之後、shd/tabs/spacing/ind/jc 之前
    after = {"pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl", "numPr", "suppressLineNumbers"}
    idx = 0
    for i, ch in enumerate(ppr):
        if local(ch) in after:
            idx = i + 1
    ppr.insert(idx, bd)


def _default_pstyle(doc):
    for s_ in doc.styles.element.findall(qn("w:style")):
        if s_.get(qn("w:type")) == "paragraph" and s_.get(qn("w:default")) == "1":
            return s_.get(qn("w:styleId"))
    return "Normal"


def box_paragraph(doc, p, kind, theme):
    """給段落加外框（切成衍生段落樣式 DocxBox{kind}__{orig}，basedOn 原樣式以保留版面）。"""
    ppr = p.find(qn("w:pPr"))
    if ppr is None:
        ppr = OxmlElement("w:pPr"); p.insert(0, ppr)
    cur = p_style_id(p)
    k0, orig = parse_box_id(cur)
    orig = orig if k0 else (cur or _default_pstyle(doc))
    sid = f"{BOXBASE[kind]}{SEP}{orig}"
    styles = doc.styles.element
    ex = [s_.get(qn("w:styleId")) for s_ in styles.findall(qn("w:style")) if s_.get(qn("w:styleId")) in (sid, sid.replace(SEP, ""))]
    if ex:
        sid = ex[0]
    else:
        st = OxmlElement("w:style")
        st.set(qn("w:type"), "paragraph"); st.set(qn("w:customStyle"), "1"); st.set(qn("w:styleId"), sid)
        n = OxmlElement("w:name"); n.set(qn("w:val"), sid); st.append(n)
        b = OxmlElement("w:basedOn"); b.set(qn("w:val"), orig); st.append(b)
        ui = OxmlElement("w:uiPriority"); ui.set(qn("w:val"), "99"); st.append(ui)
        styles.append(st)
        _set_box_border(st, THEMES[theme][kind])
    for x in ppr.findall(qn("w:pStyle")):
        ppr.remove(x)
    e = OxmlElement("w:pStyle"); e.set(qn("w:val"), sid)
    ppr.insert(0, e)
    if has_drawing(p):  # 衍生樣式 basedOn 原樣式會繼承 1.25 倍行距；含圖段落在 Word 會被推出頁面 → 段落層單行距（覆蓋樣式）
        ds.fix_picture_paragraph(p)


def unbox_paragraph(p):
    """移除外框（還原原段落樣式）。"""
    cur = p_style_id(p)
    k, orig = parse_box_id(cur)
    if not k:
        return
    ppr = p.find(qn("w:pPr"))
    for x in ppr.findall(qn("w:pStyle")):
        ppr.remove(x)
    if orig and orig != "Normal":
        e = OxmlElement("w:pStyle"); e.set(qn("w:val"), orig)
        ppr.insert(0, e)


def has_drawing(p):
    return p.find(".//" + qn("w:drawing")) is not None


def toc_paragraphs(doc):
    """目錄欄位（TOC／圖表目錄）涵蓋的段落（Word 更新後結果會隨標題變動，不屬內容；比對／錨點一律排除）。"""
    out, depth, in_toc = set(), 0, False
    stack = []
    for p in doc.element.body.iter(qn("w:p")):
        inside = bool(stack and stack[-1])
        for el in p.iter():
            if el.tag == qn("w:fldChar"):
                t = el.get(qn("w:fldCharType"))
                if t == "begin":
                    stack.append(None)
                elif t == "end" and stack:
                    stack.pop()
            elif el.tag == qn("w:instrText") and stack and stack[-1] is None:
                stack[-1] = (el.text or "").strip().startswith("TOC")
        if inside or (stack and stack[-1]) or any(  # 該段含 TOC 欄位開頭或結尾
                (e.tag == qn("w:instrText") and (e.text or "").strip().startswith("TOC")) for e in p.iter()):
            out.add(p)
    return out


def all_paragraphs(doc):
    return list(doc.element.body.iter(qn("w:p")))


def p_runs(p):
    return [r for r in p.iter(qn("w:r"))]


def apply_theme(doc, theme):
    """依主題重新上色：樣式定義＋所有標記 run 的直接 shd。回傳各 kind 計數。"""
    ensure_styles(doc, theme)
    cnt = {"Deleted": 0, "Prev": 0, "New": 0}
    for r in doc.element.body.iter(qn("w:r")):
        k = run_kind(r)
        if k:
            cnt[k] += 1
            rpr = r.find(qn("w:rPr"))
            rpr_put(rpr, mk_shd(attn_fill(theme) if run_is_attention(r) else THEMES[theme][k]))
        elif run_style_id(r) == ds.ATTN_RUN_ID:
            pass  # 未標記的注意 run：底色由樣式定義（已依主題更新）
    return cnt


def is_attention_para(p):
    sid = p_style_id(p)
    return bool(sid) and sid.endswith(ds.ATTN_PARA_ID)


def box_attention_new(doc, p, theme):
    """本輪新增的注意段落：外框＝修訂顏色（DocxBoxNew__DocxAttentionPara），底色仍為紫。"""
    box_paragraph(doc, p, "New", theme)


def rotate_marks(doc, theme):
    """上一版本藍（New）→ Prev。回傳轉換數。"""
    n = 0
    for r in list(doc.element.body.iter(qn("w:r"))):
        if run_kind(r) == "New":
            mark_run(doc, r, "Prev", theme)
            n += 1
    for p in list(doc.element.body.iter(qn("w:p"))):  # 圖片段落外框：藍→綠
        if p_box_kind(p) == "New":
            box_paragraph(doc, p, "Prev", theme)
    return n


def _p_state(p):
    deleted = content = 0
    for r in p_runs(p):
        if run_kind(r) == "Deleted":
            deleted += 1
        elif run_has_content(r):
            content += 1
    return deleted, content


def accept_marks(doc):
    """接受全部修訂標記：移除 Deleted（整列／整段／run／圖片外框段落）、清 New／Prev 標記與外框（注意標記保留）。
    docx-finalize.clean 的步驟 1–4 抽成共用（迭代式 --ops 取 Accept(v_n) 為基底；與 finalize 同源）。回傳統計。"""
    body = doc.element.body
    st = {"rows_removed": 0, "tables_removed": 0, "paras_removed": 0, "runs_removed": 0, "marks_cleared": 0}
    # 1. 整列皆刪除
    for tr in list(body.iter(qn("w:tr"))):
        d = c = 0
        for p in tr.iter(qn("w:p")):
            dd, cc = _p_state(p); d += dd; c += cc
        if d and not c:
            tbl = tr.getparent()
            tbl.remove(tr)
            st["rows_removed"] += 1
            if not tbl.findall(qn("w:tr")):
                tbl.getparent().remove(tbl)
                st["tables_removed"] += 1
    # 2. 整段皆刪除
    for p in list(body.iter(qn("w:p"))):
        d, c = _p_state(p)
        if d and not c:
            parent = p.getparent()
            if parent.tag == qn("w:tc") and len(parent.findall(qn("w:p"))) == 1:
                continue  # 儲存格需保留一個段落，交給步驟 3 清 run
            parent.remove(p)
            st["paras_removed"] += 1
    # 3. 其餘 Deleted run
    for r in list(body.iter(qn("w:r"))):
        if run_kind(r) == "Deleted":
            par = r.getparent()
            par.remove(r)
            st["runs_removed"] += 1
            if par.tag == qn("w:hyperlink") and not len(par):
                par.getparent().remove(par)
    # 3b. 圖片段落外框（DocxBox*）→ 還原原段落樣式（Deleted 外框的圖片段落已在步驟 2 整段移除）
    for p in body.iter(qn("w:p")):
        if p_box_kind(p):
            unbox_paragraph(p)
            st["boxes_cleared"] = st.get("boxes_cleared", 0) + 1
    # 4. 清 Prev/New 標記
    for r in body.iter(qn("w:r")):
        if run_kind(r):
            unmark_run(r)
            st["marks_cleared"] += 1
    return st


def parse_baseline(s):
    """'v3'／'3' → 3；格式錯誤 → ValueError。"""
    m = re.match(r"^[vV]?(\d+)$", str(s).strip())
    if not m:
        raise ValueError(f"--baseline 格式錯誤：{s}（接受 v3 或 3）")
    return int(m.group(1))


class ModeError(Exception):
    """模式判定中止；code＝exit 碼（2 互斥／越界，3 累積式未選基底）。"""
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def resolve_mode(flag_mode, flag_baseline, props, n):
    """契約 §2 ModeResolve：旗標 ≻ v_n 屬性（diff_mode／diff_baseline）≻ LegacyInfer ≻ iterative。
    回傳 (mode, baseline_str, note)；baseline_str＝'v{b}'｜''（iterative 或沿用既有標記的累積式）。失敗拋 ModeError。"""
    props = props or {}
    fb = parse_baseline(flag_baseline) if flag_baseline else None
    if fb is not None and flag_mode == "iterative":
        raise ModeError(2, "--mode iterative 與 --baseline 互斥（基底只屬累積式）。")
    if fb is not None and not 1 <= fb <= n:
        raise ModeError(2, f"--baseline v{fb} 不存在（現有版本 v1..v{n}）。")
    rec_mode, rec_b, legacy = props.get("diff_mode") or None, props.get("diff_baseline") or "", None
    if not rec_mode:  # LegacyInfer
        pm = props.get("mode")
        try:
            ver = int(props.get("version") or n)
        except ValueError:
            ver = n
        if pm == "ops" and ver >= 2:
            rec_mode, rec_b, legacy = "cumulative", "", "舊檔無 diff_mode：mode=ops → 推定累積式（沿用既有標記）"
        elif pm == "rebase-md":
            rec_mode, legacy = "iterative", "舊檔無 diff_mode：mode=rebase-md → 推定迭代式"
        elif pm:
            rec_mode, legacy = "iterative", None
    fmode = flag_mode or ("cumulative" if fb is not None else None)
    mode = fmode or rec_mode or "iterative"
    note = legacy
    if rec_mode and rec_mode != mode:
        note = (note + "；" if note else "") + f"模式切換 {rec_mode}→{mode}"
    if mode == "iterative":
        return mode, "", note
    if fb is not None:
        if rec_mode == "cumulative" and rec_b and parse_baseline(rec_b) != fb:
            note = (note + "；" if note else "") + f"重定基底 {rec_b}→v{fb}"
        return mode, f"v{fb}", note
    if rec_mode == "cumulative":
        return mode, rec_b, note
    raise ModeError(3, "累積式需先選定基底版本。\n可選版本：" + "、".join(f"v{i}" for i in range(1, n + 1)) + "\n下一步：加 --baseline vN 重跑。")


# ---------- 錨點搜尋 ----------
class Match:
    def __init__(self, p, segs, start, end, ptext):
        self.p, self.segs, self.start, self.end, self.ptext = p, segs, start, end, ptext

    def context(self, w=12):
        a = self.ptext[max(0, self.start - w):self.start]
        b = self.ptext[self.end:self.end + w]
        return f"…{a}【{self.ptext[self.start:self.end]}】{b}…"


def eligible_runs(p, exclude):
    """可被錨點比對的 run：非 Deleted、非本輪新產生、帶文字。"""
    out = []
    for r in p_runs(p):
        if r in exclude or run_kind(r) == "Deleted":
            continue
        t = run_text(r)
        if t:
            out.append((r, t))
    return out


def find_matches(doc, anchor, exclude=()):
    if not anchor:
        raise OpError("錨點為空字串")
    exclude = set(exclude)
    res = []
    toc = toc_paragraphs(doc)
    for p in all_paragraphs(doc):
        if p in toc:
            continue
        runs = eligible_runs(p, exclude)
        if not runs:
            continue
        ptext = "".join(t for _, t in runs)
        pos = 0
        while True:
            i = ptext.find(anchor, pos)
            if i < 0:
                break
            j = i + len(anchor)
            segs, off = [], 0
            for r, t in runs:
                a, b = off, off + len(t)
                if b > i and a < j:
                    segs.append((r, max(i, a) - a, min(j, b) - a))
                off = b
            res.append(Match(p, segs, i, j, ptext))
            pos = j
    return res


def pick_match(doc, anchor, occurrence, exclude, what=""):
    ms = find_matches(doc, anchor, exclude)
    if not ms:
        raise OpError(f"錨點 0 命中{what}：「{anchor}」。請改用更精確的原文片段（注意：已被標刪除或本輪新增的文字不可作錨點）。")
    if occurrence is None:
        if len(ms) > 1:
            lst = "；".join(f"#{k + 1} {m.context()}" for k, m in enumerate(ms[:8]))
            raise OpError(f"錨點多重命中（{len(ms)} 處）{what}：「{anchor}」。請加長錨點或以 occurrence 指定第幾個。命中：{lst}")
        return ms[0]
    if not (1 <= occurrence <= len(ms)):
        raise OpError(f"occurrence={occurrence} 超出範圍（共 {len(ms)} 處命中）：「{anchor}」")
    return ms[occurrence - 1]


def split_run(r, k):
    """在文字位置 k 切開 run，回傳後半（新 run，緊接 r 之後）。"""
    text = run_text(r)
    if not run_simple(r):
        raise OpError(f"run 含非純文字元素（tab／換行／圖），無法在其中切割：「{text[:20]}」")
    r2 = copy.deepcopy(r)
    for e in r2.findall(qn("w:lastRenderedPageBreak")):
        r2.remove(e)
    set_run_text(r, text[:k]); set_run_text(r2, text[k:])
    r.addnext(r2)
    return r2


def isolate(match):
    """把比對範圍切成剛好涵蓋的 run 列表。"""
    pieces = []
    for r, s, e in match.segs:
        L = len(run_text(r))
        cur = r
        if s > 0:
            cur = split_run(cur, s)
            e -= s
        if e < len(run_text(cur)):
            split_run(cur, e)
        pieces.append(cur)
    return pieces


# ---------- 位置描述 ----------
def locate(p):
    tc = next(p.iterancestors(qn("w:tc")), None)
    if tc is None:
        return "內文"
    tr = tc.getparent(); tbl = tr.getparent()
    tables = list(tbl.getroottree().getroot().iter(qn("w:tbl")))
    return (f"表格{tables.index(tbl) + 1} 第{tbl.findall(qn('w:tr')).index(tr) + 1}列 "
            f"第{tr.findall(qn('w:tc')).index(tc) + 1}格")


def para_text(p):
    return "".join(run_text(r) for r in p_runs(p) if run_kind(r) != "Deleted")


# ---------- custom properties ----------
CP_PATH = "/docProps/custom.xml"
CP_NS = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
VT_NS = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"


def _cp_part(doc):
    for part in doc.part.package.iter_parts():
        if str(part.partname) == CP_PATH:
            return part
    return None


def read_props(doc):
    part = _cp_part(doc)
    if part is None:
        return {}
    root = etree.fromstring(part.blob)
    out = {}
    for pr in root:
        v = pr.find("{%s}lpwstr" % VT_NS)
        out[pr.get("name")] = v.text if v is not None else ""
    return out


def set_props(doc, updates):
    part = _cp_part(doc)
    if part is None:
        xml = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Properties xmlns="{CP_NS}" xmlns:vt="{VT_NS}"/>')
        pkg = doc.part.package
        part = Part(PackURI(CP_PATH), "application/vnd.openxmlformats-officedocument.custom-properties+xml",
                    xml.encode("utf-8"), pkg)
        pkg.relate_to(part, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties")
    root = etree.fromstring(part.blob)
    byname = {pr.get("name"): pr for pr in root}
    pid = max([int(pr.get("pid", "1")) for pr in root] + [1])
    for k, v in updates.items():
        pr = byname.get(k)
        if pr is None:
            pid += 1
            pr = etree.SubElement(root, "{%s}property" % CP_NS)
            pr.set("fmtid", "{D5CDD505-2E9C-101B-9397-08002B2CF9AE}"); pr.set("pid", str(pid)); pr.set("name", k)
            etree.SubElement(pr, "{%s}lpwstr" % VT_NS)
        pr.find("{%s}lpwstr" % VT_NS).text = str(v)
    part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def now_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


# ---------- 版本檔搜尋（命名 regex 在 docx_style：parse_version_name／version_name） ----------
def version_dirs(md: Path):
    """版本檔搜尋目錄：md 位於 `{task}/references/**` → 先搜 `{task}/resources/**`（鏡像子目錄），再搜 md 同目錄。"""
    md = md.resolve()
    dirs = []
    parts = md.parent.parts
    if "references" in parts:
        i = len(parts) - 1 - parts[::-1].index("references")
        dirs.append(Path(*parts[:i]) / "resources" / Path(*parts[i + 1:]) if parts[i + 1:] else Path(*parts[:i]) / "resources")
    dirs.append(md.parent)
    return dirs


def find_versions(md: Path):
    """回傳 [(n, variant, path)]（依 n 由小到大；default／handout 跨變體合併取同一條版本鏈）；取第一個含版本檔的目錄。"""
    stem = md.stem
    for d in version_dirs(md):
        vs = list_versions(d, stem)
        if vs:
            return vs
    return []


def find_source_md(docx: Path, props, md_arg=None):
    """由 docx 的 custom properties 回找來源 md（--md 優先）。"""
    if md_arg:
        return Path(md_arg).resolve()
    rel = props.get("source_md_rel_docx")
    if rel and (docx.parent / rel).resolve().exists():
        return (docx.parent / rel).resolve()
    sm = props.get("source_md")
    if sm:
        for d in [docx.parent, *docx.parent.parents]:
            if (d / ".ai-core").exists() or (d / ".git").exists():
                if (d / sm).exists():
                    return (d / sm).resolve()
    return None
