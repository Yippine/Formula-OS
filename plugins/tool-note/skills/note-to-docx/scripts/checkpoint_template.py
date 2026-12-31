#!/usr/bin/env python3
"""note-to-docx `--template checkpoint`：查核文件版型（吸收舊 checkpoint-doc-create/md2docx.py 版面）。
檔名無版型標籤（`{stem}_v{n}.docx`／`{stem}_final.docx`）；變體記在 custom property `template=checkpoint`。
版面常數（R1 實戰稽核定案）集中在 CP；改外觀只改這一處。
封面（Cover）＋版本修訂紀錄＋目錄／圖目錄／表目錄＝前置節（無頁碼）；正文節頁碼自 1 起。
"""
import copy
import hashlib
import json
import re
import sys
from pathlib import Path

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Emu, Pt

import docx_style as ds

# ---------------- 版面常數（R1 實戰稽核定案；可由 R1 後續更新） ----------------
CP = dict(
    font_ea="標楷體", font_latin="Times New Roman",
    body_pt=12, line_mult=1.25, space_before_pt=0, space_after_pt=8,
    table_line_mult=1.0, table_cell_space_pt=5,          # 表格儲存格單行距、上下各 5pt
    heading_pt={1: 16, 2: 14, 3: 13, 4: 12, 5: 12, 6: 12}, cover_pt=20, title_pt=20, caption_pt=11,
    margin_lr_cm=2.54, margin_tb_cm=2.54,                # A4 直向
    page_field="PAGE \\* MERGEFORMAT",                   # 頁尾置中純數字；封面＋前置節無頁碼，正文節自 1 起
    toc_instr='TOC \\o "1-3" \\h \\z \\u',
    img_max_w_cm=15.5,                                   # 圖寬上限（≈ 內文寬），僅直向
    fig_text_pt=12, mermaid_font_px=16,                  # 圖內文字落版目標 12pt；16px×0.75＝12pt（自然尺寸）
    table_border="000000", table_head_fill="D9D9D9",
    header_fmt="{code} {name}報告",
)
SIZES = {"Normal": CP["body_pt"], "Body Text": CP["body_pt"], "First Paragraph": CP["body_pt"], "Compact": CP["body_pt"],
         "Block Text": CP["body_pt"], "Title": CP["title_pt"], "Subtitle": 14,
         "Table Caption": CP["caption_pt"], "Image Caption": CP["caption_pt"], "Caption": CP["caption_pt"],
         **{f"Heading {k}": v for k, v in CP["heading_pt"].items()}}
FRONT_H1 = ("版本修訂紀錄", "修訂紀錄", "目錄", "圖目錄", "表目錄")
SEQ_LABELS = {"圖": "ImageCaption", "表": "TableCaption"}


def front_matter(fm):
    return str(fm.get("checkpoint_code", "") or "").strip(), str(fm.get("checkpoint_name", "") or "").strip()


# ---------------- md 前處理 ----------------
_RAW_BLOCK = re.compile(r"^```\{=openxml\}[ \t]*\n(.*?)\n```[ \t]*$", re.S | re.M)
_W_P = re.compile(r"<w:p>.*?</w:p>|<w:p [^>]*>.*?</w:p>", re.S)


def strip_legacy_raw(body):
    """移除舊 md 內手寫的 TOC 欄位與換頁 raw openxml（本版型自動產生目錄；H1 樣式已 page_break_before，手動換頁會多一空白頁）。"""
    def sub(m):
        keep = [p for p in _W_P.findall(m.group(1)) if " TOC " not in p and 'w:br w:type="page"' not in p]
        if keep:
            return "```{=openxml}\n" + "\n".join(keep) + "\n```"
        return ""
    return _RAW_BLOCK.sub(sub, body)


def cover_md(fm):
    """md 沒有 Cover 區塊時依 front matter 產生（順序依封面律）。"""
    code, name = front_matter(fm)
    if not code:
        return ""
    parts = [x.strip() for x in str(fm.get("title_org", "")).split("／") if x.strip()]
    parts += ["查核文件", str(fm.get("project", "")), f"查核點編號：{code}　版本：{fm.get('version', 'V1')}",
              f"計畫分項：{fm.get('sub_item', '')}", f"{name}報告", str(fm.get("org", "")),
              f"計畫管理單位：{fm.get('managing_org', '')}", str(fm.get("doc_date", ""))]
    parts = [x for x in parts if x and not x.endswith("：")]
    return '::: {custom-style="Cover"}\n' + "\n\n".join(parts) + "\n:::\n\n"


_COVER_BLOCK = re.compile(r'(^::: \{custom-style="Cover"\}[ \t]*\n)(.*?)(^:::[ \t]*$)', re.S | re.M)
_COVER_NUM = re.compile(r"^(\d+)\. ", re.M)


def escape_cover_numbering(body):
    """Cover 區塊內行首「數字. 」會被 pandoc 當編號清單（失去 Cover 樣式與置中）→ 跳脫成「數字\\. 」；已跳脫者不重複處理，只動 Cover 區塊。"""
    return _COVER_BLOCK.sub(lambda m: m.group(1) + _COVER_NUM.sub(r"\1\\. ", m.group(2)) + m.group(3), body)


def prepare_md(body, fm):
    body = strip_legacy_raw(body)
    if 'custom-style="Cover"' not in body:
        body = cover_md(fm) + body
    return escape_cover_numbering(body)


# ---------------- mermaid（固定字級、依真實文字比例落版） ----------------
_MM_FENCE = re.compile(r"^```mermaid[ \t]*(?:caption=([^\n]*))?\n(.*?)\n```[ \t]*$", re.S | re.M)
_H1 = re.compile(r"^#[ \t]+(.+?)[ \t]*#*[ \t]*$", re.M)
_FENCE = re.compile(r"^(`{3,}|~{3,})[^\n]*\n.*?^\1[ \t]*$", re.S | re.M)
_CAP_NUM = re.compile(r"^\s*圖\s*([^\s\-－–]{1,4})[-－–](\d+)")


def img_dir_for(src: Path) -> Path:
    """md 在 `{task}/references/.../x.md` → `{task}/resources/.../img/`（鏡像子目錄）；其他 → md 同目錄 `img/`。"""
    src = src.resolve()
    parts = src.parent.parts
    if "references" in parts:
        i = len(parts) - 1 - parts[::-1].index("references")
        base = Path(*parts[:i]) / "resources" / Path(*parts[i + 1:]) if parts[i + 1:] else Path(*parts[:i]) / "resources"
        return base / "img"
    return src.parent / "img"


def mirror_out_dir(src: Path) -> Path:
    return img_dir_for(src).parent


def placed_size_cm(px_w, px_h, scale, usable_h_cm):
    """圖落版尺寸：寬＝min(內文寬上限, 自然寬×(目標字級/圖內字級))；高超過可用高 → 縮至高度上限並標 alone。
    px＝PNG 像素，scale＝截圖倍率（CSS px = px/scale）；圖內字級 = mermaid_font_px×0.75 pt。"""
    css_w = px_w / scale
    font_pt = CP["mermaid_font_px"] * 0.75
    nat_w = css_w / 96 * 2.54 * (CP["fig_text_pt"] / font_pt)
    w = min(CP["img_max_w_cm"], nat_w)
    h = w * px_h / px_w
    alone = False
    if h > usable_h_cm:
        w, h, alone = usable_h_cm * px_w / px_h, usable_h_cm, True
    return w, h, alone, CP["fig_text_pt"] * w / nat_w


def handle_mermaid(body, img_dir: Path, render_fn, scale, port_box, verbose=True):
    """```mermaid caption=圖 2-1 說明``` → PNG（img_dir/fig-{章}-{序}.png，穩定檔名）＋ 圖片 ＋ Image Caption 段落。
    render_fn(code, png, info, **kw)＝md_to_docx.render_mermaid。回傳 (body, stats)。"""
    img_dir.mkdir(parents=True, exist_ok=True)
    cache_p = img_dir / ".fig-cache.json"
    try:
        cache = json.loads(cache_p.read_text(encoding="utf-8"))
    except Exception:
        cache = {}
    stats = {"rendered": 0, "cached": 0, "kept_as_code": 0, "small": [], "alone": []}
    seq = {}
    taken = {f"fig-{c.group(1)}-{c.group(2)}.png" for m in _MM_FENCE.finditer(body)
             if (c := _CAP_NUM.match((m.group(1) or "").strip())) and c.group(1).isdigit()}   # 圖說已指定的檔名，無圖說的圖要避開
    usable_h = ds.PIC_MAXH_PORT_CM

    def sub(m):
        caption, code = (m.group(1) or "").strip(), m.group(2)
        cm = _CAP_NUM.match(caption)
        if cm and cm.group(1).isdigit():
            name = f"fig-{cm.group(1)}-{cm.group(2)}.png"
        else:
            chap = len([h for h in _H1.findall(_FENCE.sub("", body[:m.start()])) if h.strip() not in FRONT_H1])
            seq[chap] = seq.get(chap, 0) + 1
            while f"fig-{chap}-{seq[chap]}.png" in taken:
                seq[chap] += 1
            name = f"fig-{chap}-{seq[chap]}.png"
        png = img_dir / name
        sha = hashlib.sha1((code + f"|{CP['mermaid_font_px']}|{CP['img_max_w_cm']}").encode()).hexdigest()
        ent = cache.get(name)
        if png.exists() and ent and ent.get("sha") == sha:
            stats["cached"] += 1
        else:
            inf = {}
            ok = render_fn(code, png, inf, box_port=port_box, allow_land=False, cap=1.0, font_px=CP["mermaid_font_px"])
            if not ok:
                stats["kept_as_code"] += 1
                return "```text\n" + code + "\n```"
            ent = cache[name] = {"sha": sha, "eff_pt": inf.get("eff_pt")}
            stats["rendered"] += 1
        from PIL import Image
        pw, ph = Image.open(png).size
        w, h, alone, eff = placed_size_cm(pw, ph, 4, usable_h)
        if eff < 11:
            stats["small"].append(name)
            if verbose:
                print(f"[warn] {name} 落版後圖內文字約 {eff:.1f}pt < 11pt，建議拆圖或改直向 (flowchart TB)", file=sys.stderr)
        img = f"![流程圖]({png}){{width={w:.2f}cm}}"
        if alone:
            stats["alone"].append(name)
            if verbose:
                print(f"[warn] {name} 圖過複雜，建議改直向 (flowchart TB) 或拆圖（已單獨成頁並縮至頁高）", file=sys.stderr)
            img = f'::: {{custom-style="Figure Alone"}}\n{img}\n:::'
        out = img
        if caption:
            out += f'\n\n::: {{custom-style="Image Caption"}}\n{caption}\n:::'
        return out

    body = _MM_FENCE.sub(sub, body)
    try:
        cache_p.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass
    return body, stats


# ---------------- 欄位工具 ----------------
def _fld(par_el, instr, placeholder, rpr=None):
    def run(child):
        r = OxmlElement("w:r")
        if rpr is not None:
            r.append(copy.deepcopy(rpr))
        r.append(child); par_el.append(r)
    fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), "begin"); run(fc)
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = f" {instr} "; run(it)
    fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), "separate"); run(fc)
    t = OxmlElement("w:t"); t.set(qn("xml:space"), "preserve"); t.text = placeholder; run(t)
    fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), "end"); run(fc)


def _text_run(text, rpr=None):
    r = OxmlElement("w:r")
    if rpr is not None:
        r.append(copy.deepcopy(rpr))
    t = OxmlElement("w:t"); t.set(qn("xml:space"), "preserve"); t.text = text
    r.append(t)
    return r


def _pstyle(p):
    ppr = p.find(qn("w:pPr"))
    st = ppr.find(qn("w:pStyle")) if ppr is not None else None
    return st.get(qn("w:val")) if st is not None else None


def _set_pstyle(p, sid):
    ppr = p.find(qn("w:pPr"))
    if ppr is None:
        ppr = OxmlElement("w:pPr"); p.insert(0, ppr)
    for x in ppr.findall(qn("w:pStyle")):
        ppr.remove(x)
    e = OxmlElement("w:pStyle"); e.set(qn("w:val"), sid)
    ppr.insert(0, e)


def _ptext(p):
    return "".join(t.text or "" for t in p.iter(qn("w:t")))


# ---------------- 樣式 ----------------
def _find_style(doc, name):
    """依名稱（不分大小寫）找樣式；python-docx 的 styles[name] 對「Heading 1」會去找 "heading 1"，pandoc 樣板是 "Heading 1" → KeyError。"""
    for s in doc.styles:
        if s.name and s.name.lower() == name.lower():
            return s
    return None


def _get_style(doc, name, typ=1, based="Normal"):
    from docx.enum.style import WD_STYLE_TYPE
    s = _find_style(doc, name)
    if s is not None:
        return s
    st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH if typ == 1 else WD_STYLE_TYPE.CHARACTER)
    if based and typ == 1:
        try:
            st.base_style = _find_style(doc, based)
        except (KeyError, ValueError):
            pass
    return st


def _pf(st, line=None, before=None, after=None, keep_next=None, page_break=None, align=None):
    pf = st.paragraph_format
    if line is not None:
        pf.line_spacing = line
    if before is not None:
        pf.space_before = Pt(before)
    if after is not None:
        pf.space_after = Pt(after)
    if keep_next is not None:
        pf.keep_with_next = keep_next
    if page_break is not None:
        pf.page_break_before = page_break
    if align is not None:
        pf.alignment = align


def style_tweaks(doc):
    """內文 1.25 倍行距、段後 8pt；H1 16pt 粗體且 page_break_before；標題帶大綱層級；題註／封面／前置標題／單獨成頁圖樣式。"""
    from docx.shared import RGBColor
    for n in ("Normal", "Body Text", "First Paragraph", "Block Text"):
        st = _find_style(doc, n)
        if st is not None:
            _pf(st, CP["line_mult"], CP["space_before_pt"], CP["space_after_pt"])
    _pf(_get_style(doc, "Compact"), CP["line_mult"], 0, 2)
    for k in range(1, 7):
        st = _find_style(doc, f"Heading {k}")
        if st is None:
            continue
        st.font.bold = True
        st.font.color.rgb = RGBColor(0, 0, 0)
        _pf(st, CP["line_mult"], 0 if k == 1 else 10, 8, keep_next=True, page_break=(k == 1))
        ppr = st.element.get_or_add_pPr()
        ol = OxmlElement("w:outlineLvl"); ol.set(qn("w:val"), str(k - 1))
        ds.ppr_put(ppr, ol)
    for n in ("Table Caption", "Image Caption"):
        st = _get_style(doc, n)
        st.font.bold = True
        _pf(st, CP["line_mult"], 0, 8 if n == "Image Caption" else 4, keep_next=(n == "Table Caption"), align=1)
    cov = _get_style(doc, "Cover")
    cov.font.size = Pt(CP["cover_pt"]); cov.font.bold = True
    _pf(cov, CP["line_mult"], 0, 24, align=1)
    th = _get_style(doc, "TOC Heading")      # 前置標題（版本修訂紀錄／目錄）：同 H1 外觀、不進目錄、另起頁
    th.font.size = Pt(CP["heading_pt"][1]); th.font.bold = True; th.font.color.rgb = RGBColor(0, 0, 0)
    _pf(th, CP["line_mult"], 0, 12, keep_next=True, page_break=True)
    lh = _get_style(doc, "List Heading")     # 圖目錄／表目錄標題
    lh.font.size = Pt(CP["heading_pt"][2]); lh.font.bold = True; lh.font.color.rgb = RGBColor(0, 0, 0)
    _pf(lh, CP["line_mult"], 14, 6, keep_next=True)
    fa = _get_style(doc, "Figure Alone")     # 過大的圖：單獨成頁
    _pf(fa, 1.0, 0, 6, keep_next=True, page_break=True, align=1)
    for st in (cov, th, lh, fa):             # 與其他樣式一致的字型
        ds.set_rfonts(st.element.get_or_add_rPr(), CP["font_ea"], CP["font_latin"])


# ---------------- 題註 → SEQ 欄位 ----------------
_CAP_RE = re.compile(r"^(?P<lab>圖|表)(?P<sp>\s*)(?P<pre>(?:[^\s\d]{1,4}|\d+)[-－–])?(?P<n>\d+)(?!\d)(?P<rest>.*)$", re.S)


def captions_to_seq(doc):
    """Image Caption／Table Caption 段落「圖 2-1 說明」→「圖 2-」＋SEQ 圖 \\r 1 欄位（結果恆等於 md 編號）＋說明。
    TOC `\\c "圖"`／`\\c "表"` 依 SEQ 識別字收錄。回傳 (圖數, 表數)。"""
    cnt = {"圖": 0, "表": 0}
    for p in doc.element.body.iter(qn("w:p")):
        sid = _pstyle(p)
        if sid not in ("ImageCaption", "TableCaption", "Caption"):
            continue
        if any(x.tag == qn("w:instrText") for x in p.iter()):
            cnt[SEQ_LABEL_OF(sid, p)] += 1
            continue
        text = _ptext(p)
        m = _CAP_RE.match(text.strip())
        if not m:
            continue
        r0 = p.find(qn("w:r"))
        rpr = r0.find(qn("w:rPr")) if r0 is not None else None
        for r in p.findall(qn("w:r")):
            p.remove(r)
        lab = m.group("lab")
        p.append(_text_run(lab + (m.group("sp") or " ") + (m.group("pre") or ""), rpr))
        _fld(p, f"SEQ {lab} \\r {int(m.group('n'))} \\* ARABIC \\* MERGEFORMAT", m.group("n"), rpr)
        p.append(_text_run(m.group("rest"), rpr))
        cnt[lab] += 1
    return cnt["圖"], cnt["表"]


def SEQ_LABEL_OF(sid, p):
    return "表" if sid == "TableCaption" else "圖"


# ---------------- 前置標題、目錄 ----------------
def _para(style, text=None):
    p = OxmlElement("w:p")
    ppr = OxmlElement("w:pPr"); st = OxmlElement("w:pStyle"); st.set(qn("w:val"), style); ppr.append(st); p.append(ppr)
    if text:
        p.append(_text_run(text))
    return p


def _style_id(doc, name):
    for s in doc.styles.element.findall(qn("w:style")):
        n = s.find(qn("w:name"))
        if n is not None and n.get(qn("w:val")) == name:
            return s.get(qn("w:styleId"))
    return name.replace(" ", "")


def _tiny_tail(p):
    """Word 更新目錄後，欄位結尾留在原段落成一個空段；設為 1pt、無段距，免目錄頁滿時溢到下一頁頂成空行／空白頁。"""
    ppr = p.find(qn("w:pPr"))
    sp = OxmlElement("w:spacing")
    for k, v in (("before", "0"), ("after", "0"), ("line", "20"), ("lineRule", "exact")):
        sp.set(qn("w:" + k), v)
    ppr.append(sp)
    rpr = OxmlElement("w:rPr")
    for tg in ("w:sz", "w:szCs"):
        e = OxmlElement(tg); e.set(qn("w:val"), "2"); rpr.append(e)
    ppr.append(rpr)


def insert_front_matter(doc, n_fig, n_tbl):
    """前置標題改樣式 TOC Heading；於第一個正文 H1 前插入「目錄」（TOC \\o "1-3" \\h \\z \\u）＋有題註時的圖目錄／表目錄。
    回傳第一個正文 H1 元素（無則 None）。"""
    body = doc.element.body
    th, lh = _style_id(doc, "TOC Heading"), _style_id(doc, "List Heading")
    first_h1 = None
    for p in body.iter(qn("w:p")):
        if _pstyle(p) != "Heading1":
            continue
        if _ptext(p).strip() in FRONT_H1:
            _set_pstyle(p, th)
        elif first_h1 is None:
            first_h1 = p
    if first_h1 is None:
        return None
    blocks = []
    h = _para(th, "目錄"); blocks.append(h)
    p = _para("Normal"); _fld(p, CP["toc_instr"], "（目錄：請更新欄位）"); _tiny_tail(p); blocks.append(p)
    for lab, n in (("圖", n_fig), ("表", n_tbl)):
        if n:
            blocks.append(_para(lh, f"{lab}目錄"))
            p = _para("Normal"); _fld(p, f'TOC \\h \\z \\c "{lab}"', f"（{lab}目錄：請更新欄位）"); _tiny_tail(p); blocks.append(p)
    for b in blocks:
        first_h1.addprevious(b)
    return first_h1


# ---------------- 頁首頁尾與節 ----------------
def _align_center(p):
    ppr = p.find(qn("w:pPr"))
    if ppr is None:
        ppr = OxmlElement("w:pPr"); p.insert(0, ppr)
    jc = OxmlElement("w:jc"); jc.set(qn("w:val"), "center")
    ds.ppr_put(ppr, jc)


def _fmt_runs(par_el):
    for r in par_el.iter(qn("w:r")):
        rpr = r.find(qn("w:rPr"))
        if rpr is None:
            rpr = OxmlElement("w:rPr"); r.insert(0, rpr)
        ds.set_rfonts(rpr, CP["font_ea"], CP["font_latin"])
        for tg in ("w:sz", "w:szCs"):
            for old in rpr.findall(qn(tg)):
                rpr.remove(old)
            e = OxmlElement(tg); e.set(qn("w:val"), str(ds.FOOTER_PT * 2)); rpr.append(e)


def setup_section(doc, fm, title):
    """A4、邊界、頁首（{code} {name}報告）、頁尾置中純頁碼 PAGE。分節（前置節／正文節）在版面定案後由 split_sections 處理。"""
    code, name = front_matter(fm)
    htxt = CP["header_fmt"].format(code=code, name=name).strip() if code else title
    for sec in doc.sections:
        sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
        sec.left_margin = sec.right_margin = Cm(CP["margin_lr_cm"])
        sec.top_margin = sec.bottom_margin = Cm(CP["margin_tb_cm"])
        sec.footer_distance = Cm(1.25)
        hd = sec.header
        hd.is_linked_to_previous = False
        for p in list(hd.paragraphs)[1:]:
            p._p.getparent().remove(p._p)
        hp = hd.paragraphs[0]
        for ch in list(hp._p):
            if ch.tag != qn("w:pPr"):
                hp._p.remove(ch)
        hp._p.append(_text_run(htxt)); _align_center(hp._p); _fmt_runs(hp._p)
        ft = sec.footer
        ft.is_linked_to_previous = False
        for p in list(ft.paragraphs)[1:]:
            p._p.getparent().remove(p._p)
        fp = ft.paragraphs[0]
        for ch in list(fp._p):
            if ch.tag != qn("w:pPr"):
                fp._p.remove(ch)
        _fld(fp._p, CP["page_field"], "1"); _align_center(fp._p); _fmt_runs(fp._p)


def _put_sect_child(sp, el, after=("pgSz", "pgMar", "paperSrc", "pgBorders", "lnNumType")):
    name = el.tag.split("}")[1]
    for old in sp.findall(qn("w:" + name)):
        sp.remove(old)
    idx = 0
    for i, ch in enumerate(sp):
        if ch.tag.split("}")[1] in after:
            idx = i + 1
    sp.insert(idx, el)


def split_sections(doc, first_h1):
    """前置節（封面＋修訂紀錄＋目錄；無頁碼，封面另設首頁空白頁首頁尾）＋正文節（頁碼自 1 起）。
    須在 apply_sections／fit_tables_to_sections／paginate_tables 之後呼叫。"""
    from docx.section import Section
    if first_h1 is None:
        return
    body = doc.element.body
    final = body.find(qn("w:sectPr"))
    front = copy.deepcopy(final)
    for tg in ("w:footerReference", "w:headerReference", "w:titlePg", "w:pgNumType", "w:type"):
        for e in front.findall(qn(tg)):
            front.remove(e)
    par = ds._section_break_par(front)
    first_h1.addprevious(par)
    # 後一節（正文）頁碼自 1 起：文件順序中接在 par 之後的第一個 sectPr
    nxt = None
    for el in par.itersiblings():
        sp = el.find(qn("w:pPr") + "/" + qn("w:sectPr")) if el.tag == qn("w:p") else None
        if sp is not None:
            nxt = sp
            break
    nxt = nxt if nxt is not None else final
    pg = OxmlElement("w:pgNumType"); pg.set(qn("w:start"), "1")
    _put_sect_child(nxt, pg)
    # 前置節的頁首／頁尾：頁首沿用、頁尾留空、首頁（封面）頁首頁尾皆空
    fsp = par.find(qn("w:pPr")).find(qn("w:sectPr"))
    # 先帶上與正文節相同的預設頁首（共用 part）
    for ref in final.findall(qn("w:headerReference")):
        if ref.get(qn("w:type")) == "default":
            fsp.insert(0, copy.deepcopy(ref))
    sec = Section(fsp, doc.part)
    sec.footer.is_linked_to_previous = False
    sec.first_page_header.is_linked_to_previous = False
    sec.first_page_footer.is_linked_to_previous = False
    sec.different_first_page_header_footer = True


# ---------------- 表格／圖片 ----------------
def table_cell_paragraphs(doc):
    """表格儲存格：單行距、上下各 5pt。"""
    for p in doc.element.body.iter(qn("w:p")):
        if not any(a.tag == qn("w:tc") for a in p.iterancestors()):
            continue
        ppr = p.find(qn("w:pPr"))
        if ppr is None:
            ppr = OxmlElement("w:pPr"); p.insert(0, ppr)
        sp = OxmlElement("w:spacing")
        v = str(int(CP["table_cell_space_pt"] * 20))
        sp.set(qn("w:before"), v); sp.set(qn("w:after"), v)
        sp.set(qn("w:line"), str(int(240 * CP["table_line_mult"]))); sp.set(qn("w:lineRule"), "auto")
        ds.ppr_put(ppr, sp)


def fix_images(doc):
    """內文層圖片：置中、單行距；寬 ≤ img_max_w_cm、高 ≤ 頁可用高×0.9（等比，只縮不放）；Figure Alone 圖後的下一段另起頁。回傳 {clamped, alone}。"""
    st = {"clamped": 0, "alone": 0}
    maxw, maxh = Cm(CP["img_max_w_cm"]), Cm(ds.PIC_MAXH_PORT_CM)
    for sh in doc.inline_shapes:
        par = sh._inline.getparent().getparent().getparent()
        if par.getparent().tag == qn("w:tc"):
            continue
        k = min(1.0, maxw / sh.width, maxh / sh.height)
        if k < 1.0:
            sh.width, sh.height = Emu(int(sh.width * k)), Emu(int(sh.height * k)); st["clamped"] += 1
        nxt = par.getnext()
        ds.fix_picture_paragraph(par, keep_next=ds.is_caption_el(nxt))
        _align_center(par)
        if _pstyle(par) == "FigureAlone":
            st["alone"] += 1
            tgt = nxt.getnext() if ds.is_caption_el(nxt) else nxt
            if tgt is not None and tgt.tag == qn("w:tbl"):
                tgt = next(tgt.iter(qn("w:p")), None)
            if tgt is not None and tgt.tag == qn("w:p"):
                ppr = tgt.find(qn("w:pPr"))
                if ppr is None:
                    ppr = OxmlElement("w:pPr"); tgt.insert(0, ppr)
                ds.ppr_put(ppr, OxmlElement("w:pageBreakBefore"))
    return st
