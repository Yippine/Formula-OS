#!/usr/bin/env python3
"""產生 assets/reference.docx（default）與 assets/reference-handout.docx（handout）：pandoc 預設樣板 + 字型/標題/程式碼/表格樣式調整（一次性，結果入版控）。
用法：build_reference.py [default|handout|all]（省略＝all；只想新增 handout 而不動既有 default 請給 handout）"""
import copy, io, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import docx_style as ds
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ASSETS = Path(__file__).resolve().parent.parent / "assets"
OUTS = {"default": ASSETS / "reference.docx", "handout": ASSETS / "reference-handout.docx"}
EA = ds.DEFAULT_FONT


def set_fonts(style, latin=None, ea=EA):
    latin = ds.DEFAULT_FONT
    rpr = style.element.get_or_add_rPr()
    for old in rpr.findall(qn("w:rFonts")):
        rpr.remove(old)
    rf = OxmlElement("w:rFonts")
    for k in ("w:ascii", "w:hAnsi", "w:cs"):
        rf.set(qn(k), latin)
    rf.set(qn("w:eastAsia"), ea)
    rpr.insert(0, rf)


def shade_ppr(style, fill):
    ppr = style.element.get_or_add_pPr()
    for old in ppr.findall(qn("w:shd")):
        ppr.remove(old)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), fill)
    ppr.append(shd)


class StyleMap:
    def __init__(self, styles):
        self.styles = styles
        self.m = {s.name.lower(): s for s in styles}
        self.element = styles.element

    def __getitem__(self, name):
        return self.m[name.lower()]

    def all(self):
        return list(self.styles)


def build(template="default"):
    OUT = OUTS[template]
    handout = template == "handout"
    raw = subprocess.run(["pandoc", "--print-default-data-file=reference.docx"], capture_output=True, check=True)
    d = Document(io.BytesIO(raw.stdout))
    st = StyleMap(d.styles)
    # docDefaults 字型與語言
    dd = st.element.find(qn("w:docDefaults"))
    if dd is not None:
        rpr = dd.find(qn("w:rPrDefault")).find(qn("w:rPr"))
        for old in rpr.findall(qn("w:rFonts")) + rpr.findall(qn("w:lang")):
            rpr.remove(old)
        rf = OxmlElement("w:rFonts")
        for k in ("w:ascii", "w:hAnsi", "w:cs"):
            rf.set(qn(k), ds.DEFAULT_FONT)
        rf.set(qn("w:eastAsia"), EA)
        rpr.insert(0, rf)
        lang = OxmlElement("w:lang")
        lang.set(qn("w:val"), "en-US"); lang.set(qn("w:eastAsia"), "zh-TW")
        rpr.append(lang)
    sizes = ds.SIZES_PT
    for s in st.all():
        if s.type != 1 and s.type != 2:  # paragraph / character
            continue
        n = s.name
        if n in ("Verbatim Char", "Source Code"):
            set_fonts(s)
            s.font.size = Pt(ds.CODE_PT)
            continue
        if n in ("Hyperlink",):
            continue
        set_fonts(s)
        if n in sizes:
            s.font.size = Pt(sizes[n])
        if n.startswith("Heading") or n in ("Title", "Subtitle"):
            s.font.color.rgb = RGBColor.from_string(ds.HANDOUT["heading_color"]) if handout else RGBColor(0, 0, 0)
            s.font.bold = True
            s.font.italic = False
    for n in ("Body Text", "First Paragraph", "Compact"):
        pf = st[n].paragraph_format
        pf.space_before = Pt(0 if n == "Compact" else 4)
        pf.space_after = Pt(2 if n == "Compact" else 6)
        pf.line_spacing = 1.25 if n != "Compact" else 1.1
    st["Title"].paragraph_format.alignment = 1
    st["Title"].paragraph_format.space_after = Pt(14)
    for n in ("Heading 1", "Heading 2", "Heading 3", "Heading 4"):
        pf = st[n].paragraph_format
        pf.space_before = Pt(14 if n == "Heading 1" else 10); pf.space_after = Pt(6); pf.keep_with_next = True
    # 程式碼
    from docx.enum.style import WD_STYLE_TYPE
    sc = d.styles.add_style("Source Code", WD_STYLE_TYPE.PARAGRAPH)
    sc.base_style = d.styles["Normal"]
    set_fonts(sc)
    sc.font.size = Pt(ds.CODE_PT)
    shade_ppr(sc, "F2F2F2")
    pf = sc.paragraph_format
    pf.space_before = Pt(0); pf.space_after = Pt(0); pf.line_spacing = 1.1
    vc = st["Verbatim Char"]
    vc.font.size = Pt(ds.CODE_PT)
    rpr = vc.element.get_or_add_rPr()
    shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), "F2F2F2")
    rpr.append(shd)
    # 引言
    bq = st["Block Text"]
    bq.font.color.rgb = RGBColor(0x40, 0x40, 0x40)
    ppr = bq.element.get_or_add_pPr()
    for old in ppr.findall(qn("w:pBdr")):
        ppr.remove(old)
    bd = OxmlElement("w:pBdr"); l = OxmlElement("w:left")
    for k, v in (("w:val", "single"), ("w:sz", "18"), ("w:space", "8"), ("w:color", ds.HANDOUT["quote_bar_color"] if handout else "A6A6A6")):
        l.set(qn(k), v)
    bd.append(l); ppr.insert(0, bd)
    for old in ppr.findall(qn("w:ind")):
        ppr.remove(old)
    ind = OxmlElement("w:ind"); ind.set(qn("w:left"), "360"); ppr.append(ind)
    # 超連結：保留可點，藍底線為連結慣例
    # A4 + 邊界
    sec = d.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    for a in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, a, Cm(2.54))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    d.save(OUT)
    print("wrote", OUT)


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    for t in (OUTS if which == "all" else (which,)):
        build(t)


if __name__ == "__main__":
    main()
