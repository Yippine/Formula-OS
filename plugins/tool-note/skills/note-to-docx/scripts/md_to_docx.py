#!/usr/bin/env python3
"""md -> docx v1（pandoc + reference.docx + python-docx 後處理）。
用法：md_to_docx.py <src.md> [--out PATH] [--force] [--font NAME] [--template default|handout|checkpoint]
輸出：default → {stem}_v1.docx；handout → {stem}（講義版）_v1.docx；checkpoint → {stem}_v1.docx（無標籤；
      md 在 {task}/references/**/ 時輸出 {task}/resources/**/，圖落 resources/**/img/）
md 語法（所有版型）：[文字]{.attn} → 紫底字元樣式 DocxAttention；::: attn … ::: → 紫底段落樣式 DocxAttentionPara
exit：0 成功｜2 拒絕（同 stem 已有 _v{n}／（講義版）_v{n}，改用 docx-revise；或同 n 變體衝突）｜1 其他錯誤
convert() 亦供 docx-revise --rebase-md 匯入（轉到暫存檔）。
"""
import argparse, datetime, hashlib, os, re, subprocess, sys, tempfile
from pathlib import Path

import yaml
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls
from docx.shared import Cm, Emu

sys.path.insert(0, str(Path(__file__).resolve().parent))
import docx_style as ds  # noqa: E402

SKILL = Path(__file__).resolve().parent.parent
REFS = {"default": SKILL / "assets" / "reference.docx", "handout": SKILL / "assets" / "reference-handout.docx",
        "checkpoint": SKILL / "assets" / "reference.docx"}   # checkpoint 版面在 checkpoint_template.style_tweaks 以程式套用
REF = REFS["default"]
# pandoc markdown 讀取器（CommonMark/gfm 對「**…？**中文」這類 CJK 相鄰強調會失敗，故不用 gfm）
READER = ("markdown-smart-tex_math_dollars-raw_tex-raw_html-yaml_metadata_block-implicit_figures"
          "-markdown_in_html_blocks-fancy_lists-example_lists-citations-inline_notes"
          "+east_asian_line_breaks+pipe_tables+task_lists+autolink_bare_uris+backtick_code_blocks+strikeout+lists_without_preceding_blankline")
FM_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", re.S)


# ---------- 輸出路徑 ----------
def default_out(src: Path, template="default") -> Path:
    src = src.resolve()
    name = ds.version_name(src.stem, template, 1)
    if template == "checkpoint":
        import checkpoint_template as cpt
        return cpt.mirror_out_dir(src) / name
    if src.parent.name == "references":
        return src.parent.parent / "resources" / name
    return src.parent / name


def existing_versions(out: Path, stem: str):
    """同 stem、跨變體（_v{n}／（講義版）_v{n}）的所有版本檔。"""
    return [p for _, _, p in ds.list_versions(out.parent, stem)]


# ---------- frontmatter ----------
def split_frontmatter(text: str):
    m = FM_RE.match(text)
    if not m:
        return {}, text
    try:
        fm = yaml.safe_load(m.group(1)) or {}
        if not isinstance(fm, dict):
            fm = {}
    except yaml.YAMLError:
        fm = {}
    return fm, text[m.end():]


def drop_dup_h1(body: str, title: str) -> str:
    """title 已作文件標題；正文第一個非空行若為同名 H1 則移除，避免重複。"""
    lines = body.split("\n")
    for i, ln in enumerate(lines):
        if not ln.strip():
            continue
        m = re.match(r"^#\s+(.*?)\s*#*\s*$", ln)
        if m and norm(m.group(1)) == norm(title):
            del lines[i]
        break
    return "\n".join(lines)


def norm(s):
    return re.sub(r"\s+", "", s.strip().strip('"\''))


# ---------- mermaid ----------
MERMAID_JS = Path.home() / ".local/share/note-to-pdf/mermaid.min.js"
FENCE_RE = re.compile(r"^```mermaid[ \t]*\n(.*?)\n```[ \t]*$", re.S | re.M)


DIAGRAM_FONT = "DFKai-SB, 標楷體, Noto Sans CJK TC, sans-serif"
SCALE = 4  # device_scale_factor（>= 3x）


# 明確色彩：actor 深藍底白字、訊息線深藍、alt/opt 標籤深青底白字、note 淡黃、其餘節點藍系
MM_THEME = dict(
    primaryColor="#2F6DB5", primaryTextColor="#FFFFFF", primaryBorderColor="#1B4A80",
    lineColor="#1B4A80", secondaryColor="#F2A541", tertiaryColor="#E8F1FB",
    actorBkg="#2F6DB5", actorBorder="#1B4A80", actorTextColor="#FFFFFF", actorLineColor="#7FA6D6",
    signalColor="#1B4A80", signalTextColor="#111111",
    labelBoxBkgColor="#1F8A70", labelBoxBorderColor="#14624F", labelTextColor="#FFFFFF",
    loopTextColor="#14624F", noteBkgColor="#FFE9A8", noteBorderColor="#C99A1B", noteTextColor="#222222",
    activationBkgColor="#CFE2F7", activationBorderColor="#1B4A80",
    sequenceNumberColor="#FFFFFF", background="#FFFFFF")


def _mm_configs(font_px=16):
    """候選版面（由緊湊到寬鬆）；之後依「縮進頁面後的有效字級」挑最佳者。"""
    import itertools
    for lim, am, mm, w in itertools.product((0, 16, 20, 26, 32, 44), (10, 30, 70, 120), (22, 32, 48), (60, 200)):
        wrap = False  # w＝actor 最小寬；加大可避開 mermaid 對 alt／else 標籤的 CJK 強斷「-」
        yield lim, dict(startOnLoad=False, theme="base", themeVariables=MM_THEME, fontFamily=DIAGRAM_FONT, fontSize=font_px,
                   sequence=dict(useMaxWidth=False, wrap=wrap, width=w, height=34, actorMargin=am, boxMargin=10,
                                 messageMargin=mm, noteMargin=6, diagramMarginX=6, diagramMarginY=6,
                                 messageFontSize=font_px, noteFontSize=font_px, actorFontSize=font_px, wrapPadding=6,
                                 messageFontFamily=DIAGRAM_FONT, noteFontFamily=DIAGRAM_FONT, actorFontFamily=DIAGRAM_FONT),
                   flowchart=dict(useMaxWidth=False, wrappingWidth=max(w, 120), nodeSpacing=24, rankSpacing=30,
                                  padding=6, htmlLabels=True, curve="basis"),
                   gantt=dict(useMaxWidth=False), er=dict(useMaxWidth=False), state=dict(useMaxWidth=False))


# 版面可用 CSS px（96dpi）：直向 15.92x22.16cm；橫向 26.1x14.33cm（高度＝可用高×0.9，與 fix_images 一致）
PORT = (int(ds.PIC_MAXW_PORT_CM / 2.54 * 96), int(ds.PIC_MAXH_PORT_CM / 2.54 * 96))
LAND = (int(ds.PIC_MAXW_LAND_CM / 2.54 * 96), int(ds.PIC_MAXH_LAND_CM / 2.54 * 96))


def _eff(w, h, box, font_px=16, cap=99):
    return font_px * 0.75 * min(box[0] / (w + 16), box[1] / (h + 16), cap)


def _wrap_text(t: str, limit: int) -> str:
    """依顯示寬（CJK=2、ASCII=1）超過 limit 就插 <br/>；優先在全形標點／空白後斷。"""
    out, cur, last_ok = [], 0, -1
    buf = []
    for i, ch in enumerate(t):
        w = 2 if ord(ch) > 0x2E80 else 1
        buf.append(ch); cur += w
        if ch in "，、；：／）」 ）→":
            last_ok = len(buf)
        if cur >= limit and ch != " ":
            if re.match(r"[A-Za-z0-9_.]", ch) and i + 1 < len(t) and re.match(r"[A-Za-z0-9_.]", t[i + 1]):
                continue  # 不在 ASCII 詞（transmission_log 等）中間斷行：延到詞尾
            cut = last_ok if last_ok > len(buf) // 2 else len(buf)
            out.append("".join(buf[:cut]).strip()); buf = buf[cut:]
            cur = sum(2 if ord(c) > 0x2E80 else 1 for c in buf); last_ok = -1
    if buf:
        out.append("".join(buf).strip())
    return "<br/>".join(x for x in out if x)


_SEQ_TXT = re.compile(r"^(\s*(?:[^\n:]*?(?:-->>|->>|--x|-x|--\)|-\)|-->|->)[^\n:]*:|\s*[Nn]ote\s+[^\n:]*:)\s*)(.+)$")
_SEQ_PART = re.compile(r"^(\s*(?:participant|actor)\s+\S+\s+as\s+)(.+)$")


def seq_wrap(code: str, limit: int) -> str:
    """sequenceDiagram：自行以 <br/> 折行（mermaid 內建 wrap 對 CJK 會強斷並加連字號「-」，且折行後與編號圖示相撞）。"""
    if not code.lstrip().startswith("sequenceDiagram"):
        return code
    code = re.sub(r"^\s*autonumber\s*$\n?", "", code, flags=re.M)  # 序號圓圈會壓字，訊息已有①②編號
    if not limit:
        return code
    res = []
    for ln in code.split("\n"):
        m = _SEQ_PART.match(ln) or _SEQ_TXT.match(ln)
        if m and "<br" not in ln and not ln.lstrip().startswith("%%"):
            ln = m.group(1) + _wrap_text(m.group(2).strip(), limit)
        res.append(ln)
    return "\n".join(res)


def render_mermaid(code: str, out_png: Path, info: dict = None, box_port=None, allow_land=True, cap=99, font_px=16) -> bool:
    """彩色（default 主題）、4x 解析度。對候選版面計算「縮進頁面後有效字級」，選直向或橫向最佳者；
    info 回報 eff_pt／orient（'P'|'L'）。圖寬縮放後仍 < 11pt 時由呼叫端警告。"""
    if not MERMAID_JS.exists():
        return False
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    raw_code = code
    html = ("<html><body style='margin:0;background:#fff'><div id='c' style='display:inline-block;padding:8px'>"
            "</div></body></html>")
    probe = """async ([code, cfg]) => {
          mermaid.initialize(cfg);
          const el = document.getElementById('c');
          try { const r = await mermaid.render('g'+Math.random().toString(36).slice(2), code); el.innerHTML = r.svg;
                const svg = el.querySelector('svg');
                const bb = svg.getBoundingClientRect();
                // 重疊計分（僅時序圖）：文字×文字、文字×框線／箭頭／標籤框、文字×生命線（權重低）
                const R = e => { const b = e.getBoundingClientRect(); return {l:b.left, t:b.top, r:b.right, b:b.bottom}; };
                const shrink = (q, d) => ({l:q.l+d, t:q.t+d, r:q.r-d, b:q.b-d});
                const hit = (p, q) => p.l < q.r && q.l < p.r && p.t < q.b && q.t < p.b;
                const texts = [...svg.querySelectorAll('text.messageText, text.noteText, text.loopText, text.labelText')]
                    .filter(t => (t.textContent||'').trim()).map(t => ({e:t, q:shrink(R(t), 3)}));
                const solids = [...svg.querySelectorAll('line.messageLine0, line.messageLine1, path.messageLine0, path.messageLine1, line.loopLine, polygon.labelBox, rect.note')]
                    .map(e => ({e, q:R(e)}));
                const lives = [...svg.querySelectorAll('line.actor-line, line[class*="actor-line"]')].map(e => R(e));
                let ov = 0;
                // mermaid 內建換行對 CJK 會強斷並補「-」→ 重罰（任何「CJK 字＋連字號」；含分屬不同 text／tspan 者）
                for (const t of svg.querySelectorAll('text')) if (/[\u2E80-\uFFFF]-(\\s|$)/.test(t.textContent || '')) ov += 4;
                for (let i = 0; i < texts.length; i++) {
                  for (let j = i+1; j < texts.length; j++) if (hit(texts[i].q, texts[j].q)) ov += 3;
                  for (const s of solids) {
                    if (s.e.tagName.toLowerCase()==='rect' && s.e.classList.contains('note')) continue;  // note 底框包住自己的字，屬正常
                    if (s.q.r - s.q.l < 2 || s.q.b - s.q.t < 2) { const f = {l:s.q.l-1, t:s.q.t-1, r:s.q.r+1, b:s.q.b+1}; if (hit(texts[i].q, f)) ov += 2; }
                    else if (hit(texts[i].q, s.q)) ov += 2;
                  }
                  for (const lf of lives) if (hit(texts[i].q, {l:lf.l-1, t:lf.t, r:lf.r+1, b:lf.b})) ov += 0.3;
                }
                return {ok:true, w:bb.width, h:bb.height, ov:ov};
          }
          catch(e) { return {ok:false}; }
        }"""
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(device_scale_factor=SCALE, viewport={"width": 2600, "height": 1200})
            pg.set_content(html)
            pg.add_script_tag(path=str(MERMAID_JS))
            best = None
            boxes = (("P", box_port or PORT),) + ((("L", LAND),) if allow_land else ())
            for lim, cfg in _mm_configs(font_px):
                if not raw_code.lstrip().startswith("sequenceDiagram") and lim:
                    continue  # 非時序圖不需折行候選
                res = pg.evaluate(probe, [seq_wrap(raw_code, lim), cfg])
                if not res.get("ok"):
                    b.close(); return False
                for orient, box in boxes:
                    e = _eff(res["w"], res["h"], box, font_px, cap)
                    if orient == "L":
                        e *= 0.9  # 橫向需切 section，同等級時優先直向
                    # 先求文字無重疊（ov 小者優先；容許 0.5 以內視為同級），同級再取有效字級大者
                    key = (-round(res.get("ov", 0) / 0.5), e)
                    if best is None or key > best[0]:
                        best = (key, e, orient, cfg, lim, res.get("ov", 0))
            _, e, orient, cfg, lim, ov = best
            if ov >= 2:
                print(f"[warn] mermaid 圖仍有文字重疊（計分 {ov:.1f}），請目視檢查或在 md 縮短標籤／訊息文字", file=sys.stderr)
            res = pg.evaluate(probe, [seq_wrap(raw_code, lim), cfg])
            pg.locator("#c").screenshot(path=str(out_png))
            b.close()
        from PIL import Image
        im = Image.open(out_png).convert("RGB")
        im.save(out_png, dpi=(96 * SCALE, 96 * SCALE))
        if info is not None:
            info.update(eff_pt=round(e / (0.9 if orient == "L" else 1), 1), orient=orient, px=im.size)
        return out_png.exists()
    except Exception as ex:  # noqa
        print(f"[warn] mermaid 渲染失敗，保留為程式碼區塊：{ex}", file=sys.stderr)
        return False


def handle_mermaid(body: str, workdir: Path):
    stats = {"rendered": 0, "kept_as_code": 0, "small": []}

    def sub(m):
        png = workdir / f"mermaid_{hashlib.sha1(m.group(1).encode()).hexdigest()[:10]}.png"
        inf = {}
        if render_mermaid(m.group(1), png, inf):
            stats["rendered"] += 1
            if inf.get("eff_pt", 99) < 11:
                stats["small"].append(inf["eff_pt"])
                print(f"[warn] mermaid 圖縮進版寬後有效字級約 {inf['eff_pt']}pt < 11pt，建議在 md 內拆成兩張圖（如推送／查詢分開）或減少參與者／訊息數", file=sys.stderr)
            return f"![流程圖{'-橫向' if inf.get('orient') == 'L' else ''}]({png})"
        stats["kept_as_code"] += 1
        return "```text\n" + m.group(1) + "\n```"

    return FENCE_RE.sub(sub, body), stats


# ---------- 後處理 ----------
def shade(tcpr_or_ppr, fill):
    for old in tcpr_or_ppr.findall(qn("w:shd")):
        tcpr_or_ppr.remove(old)
    s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), fill)
    tcpr_or_ppr.append(s)


def add_field(par, instr, placeholder="1"):
    def run(child):
        r = OxmlElement("w:r"); r.append(child); par._p.append(r); return r
    fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), "begin"); run(fc)
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = f" {instr} "; run(it)
    fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), "separate"); run(fc)
    t = OxmlElement("w:t"); t.text = placeholder; run(t)
    fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), "end"); run(fc)


def add_text(par, text):
    r = OxmlElement("w:r"); t = OxmlElement("w:t"); t.set(qn("xml:space"), "preserve"); t.text = text
    r.append(t); par._p.append(r)


def _footer_run_fmt(par):
    for r in par._p.iter(qn("w:r")):
        rpr = r.find(qn("w:rPr"))
        if rpr is None:
            rpr = OxmlElement("w:rPr"); r.insert(0, rpr)
        ds.set_rfonts(rpr, FONT)
        for tg in ("w:sz", "w:szCs"):
            for old in rpr.findall(qn(tg)):
                rpr.remove(old)
            sz = OxmlElement(tg); sz.set(qn("w:val"), str(ds.FOOTER_PT * 2)); rpr.append(sz)


def _handout_footer(ft, title, date_s):
    """handout 頁尾：無框 3 欄表格（左 文件標題｜中 日期｜右 第 X 頁／共 Y 頁），寬度隨 section 可用寬（pct）。"""
    from docx.text.paragraph import Paragraph
    from docx.table import Table
    ftel = ft._element
    for ch in list(ftel):
        ftel.remove(ch)
    # tcW type=pct 單位為 1/50 %（5000＝100%）：55%／15%／30%；gridCol 以直向可用寬 9026 twip 預填（Word 依 pct 重算，
    # 空 gridCol 會讓 Word 右欄塌縮、頁碼逐字換行而把正文區壓扁）
    cols = (("left", 2750, title), ("center", 750, date_s), ("right", 1500, None))
    tbl = OxmlElement("w:tbl")
    pr = OxmlElement("w:tblPr")
    w = OxmlElement("w:tblW"); w.set(qn("w:w"), "5000"); w.set(qn("w:type"), "pct"); pr.append(w)
    bd = OxmlElement("w:tblBorders"); bd.append(border_el("w:top", "4", ds.HANDOUT["table_border_color"])); pr.append(bd)
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); pr.append(lay)
    cm = OxmlElement("w:tblCellMar")
    for side, v in (("top", "40"), ("left", "0"), ("bottom", "0"), ("right", "0")):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), v); e.set(qn("w:type"), "dxa"); cm.append(e)
    pr.append(cm)
    tbl.append(pr)
    grid = OxmlElement("w:tblGrid")
    for _al, pct, _t in cols:
        gc = OxmlElement("w:gridCol"); gc.set(qn("w:w"), str(int(9026 * pct / 5000))); grid.append(gc)
    tbl.append(grid)
    tr = OxmlElement("w:tr"); tbl.append(tr)
    for al, pct, txt in cols:
        tc = OxmlElement("w:tc")
        tcpr = OxmlElement("w:tcPr"); tw = OxmlElement("w:tcW"); tw.set(qn("w:w"), str(pct)); tw.set(qn("w:type"), "pct")
        tcpr.append(tw); tc.append(tcpr)
        p = OxmlElement("w:p"); tc.append(p); tr.append(tc)
        ppr = OxmlElement("w:pPr")
        sp = OxmlElement("w:spacing"); sp.set(qn("w:before"), "0"); sp.set(qn("w:after"), "0"); ppr.append(sp)
        jc = OxmlElement("w:jc"); jc.set(qn("w:val"), al); ppr.append(jc)
        p.append(ppr)
        par = Paragraph(p, ft)
        if txt is not None:
            add_text(par, txt)
        else:
            add_text(par, "第 "); add_field(par, "PAGE"); add_text(par, " 頁／共 "); add_field(par, "NUMPAGES"); add_text(par, " 頁")
        _footer_run_fmt(par)
    ftel.append(tbl)
    tail = OxmlElement("w:p")  # footer 結尾必須是段落；壓成 1pt 高
    tp = OxmlElement("w:pPr")
    sp = OxmlElement("w:spacing"); sp.set(qn("w:before"), "0"); sp.set(qn("w:after"), "0"); sp.set(qn("w:line"), "20"); sp.set(qn("w:lineRule"), "exact")
    tp.append(sp); tail.append(tp); ftel.append(tail)


def setup_section(doc, template="default", title="", date_s=""):
    for sec in doc.sections:
        sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
        for a in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
            setattr(sec, a, Cm(ds.MARGIN_NORMAL_CM))
        sec.footer_distance = Cm(1.25)
        ft = sec.footer
        ft.is_linked_to_previous = False
        if template == "handout":
            _handout_footer(ft, title, date_s)
            continue
        for p in list(ft.paragraphs)[1:]:
            p._p.getparent().remove(p._p)
        p = ft.paragraphs[0]
        for ch in list(p._p):
            if ch.tag != qn("w:pPr"):
                p._p.remove(ch)
        p.alignment = 1
        add_text(p, "第 "); add_field(p, "PAGE"); add_text(p, " 頁／共 "); add_field(p, "NUMPAGES"); add_text(p, " 頁")
        _footer_run_fmt(p)


def border_el(tag, sz="4", color="808080"):
    e = OxmlElement(tag)
    for k, v in (("w:val", "single"), ("w:sz", sz), ("w:space", "0"), ("w:color", color)):
        e.set(qn(k), v)
    return e


def fix_tables(doc, template="default"):
    handout = template == "handout"
    border_color = ds.HANDOUT["table_border_color"] if handout else ds.DEFAULT_LOOK["table_border_color"]
    head_fill = ds.HANDOUT["table_header_fill"] if handout else ds.DEFAULT_LOOK["table_header_fill"]
    if template == "checkpoint":
        import checkpoint_template as cpt
        border_color, head_fill = cpt.CP["table_border"], cpt.CP["table_head_fill"]
    modes, warns = {}, []
    for ti, tbl in enumerate(doc.tables):
        tblPr = tbl._tbl.tblPr
        for tag in ("w:tblBorders", "w:tblCellMar", "w:tblW", "w:tblLayout"):
            for old in tblPr.findall(qn(tag)):
                tblPr.remove(old)
        w = OxmlElement("w:tblW"); w.set(qn("w:w"), "5000"); w.set(qn("w:type"), "pct"); tblPr.append(w)
        b = OxmlElement("w:tblBorders")
        for t in ("w:top", "w:left", "w:bottom", "w:right", "w:insideH", "w:insideV"):
            b.append(border_el(t, "4", border_color))
        tblPr.append(b)
        lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "autofit"); tblPr.append(lay)
        cm = OxmlElement("w:tblCellMar")
        for side, v in (("top", "40"), ("left", "100"), ("bottom", "40"), ("right", "100")):
            e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), v); e.set(qn("w:type"), "dxa"); cm.append(e)
        tblPr.append(cm)
        # tblPr 子元素順序（schema 要求）：重排
        order = ["tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize", "tblStyleColBandSize",
                 "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders", "shd", "tblLayout", "tblCellMar", "tblLook",
                 "tblCaption", "tblDescription"]
        kids = list(tblPr)
        kids.sort(key=lambda e: order.index(e.tag.split("}")[1]) if e.tag.split("}")[1] in order else 99)
        for k in kids:
            tblPr.remove(k)
        for k in kids:
            tblPr.append(k)
        for ri, row in enumerate(tbl.rows):
            trPr = row._tr.get_or_add_trPr()
            cs = OxmlElement("w:cantSplit"); trPr.append(cs)
            if ri == 0:
                h = OxmlElement("w:tblHeader"); trPr.append(h)
            for cell in row.cells:
                tcPr = cell._tc.get_or_add_tcPr()
                if ri == 0:
                    shade(tcPr, head_fill)
                for p in cell.paragraphs:
                    if ri == 0:
                        for r in p.runs:
                            r.bold = True
                        if handout:
                            for r_ in p._p.iter(qn("w:r")):
                                ds.set_run_color(r_, ds.HANDOUT["table_header_color"])
        info = ds.analyze_table(tbl)
        mode = ds.classify_table(info, len(tbl.columns))
        total = ds.usable_twips(mode == "landscape", ds.MARGIN_NORMAL_CM if mode == "normal" else ds.MARGIN_NARROW_CM)
        ws, _ = ds.plan_widths(info, total)
        ds.apply_widths(tbl, ws)
        warns += ds.qa_table(info, ws, ti + 1)
        if mode != "normal":
            modes[ti] = mode
    return modes, warns


def ds_pstyle(p):
    ppr = p.find(qn("w:pPr"))
    st = ppr.find(qn("w:pStyle")) if ppr is not None else None
    return st.get(qn("w:val")) if st is not None else ""


def _is_landscape_img(sh):
    return "橫向" in (sh._inline.docPr.get("descr") or sh._inline.docPr.get("name") or "")


def fix_images(doc):
    """圖寬＝可用寬（直向 15.92cm；mermaid 判為橫向者 26.1cm，另切橫向 section）；圖高上限＝該頁型可用高×0.9
    （直向 22.16／橫向 14.33cm，保持比例，不轉灰階、不降解析度）；圖片段落單行距（Word 把含圖行高×倍數會推出頁面）。
    表格內圖不動。回傳橫向圖所在段落元素清單。"""
    land_pars = []
    for sh in doc.inline_shapes:
        par = sh._inline.getparent().getparent().getparent()  # inline → drawing → run → p
        if par.getparent().tag == qn("w:tc"):
            continue
        land = _is_landscape_img(sh)
        maxw = Cm(ds.PIC_MAXW_LAND_CM if land else ds.PIC_MAXW_PORT_CM)
        maxh = Cm(ds.PIC_MAXH_LAND_CM if land else ds.PIC_MAXH_PORT_CM)
        ratio = maxw / sh.width
        if sh.height * ratio > maxh:
            ratio = maxh / sh.height
        sh.height = Emu(int(sh.height * ratio)); sh.width = Emu(int(sh.width * ratio))
        nxt = par.getnext()
        cap_below = ds.is_caption_el(nxt)  # 圖說在下（含 md 內「圖 N…」本文段落）→ 圖 keepNext 與圖說同頁
        ds.fix_picture_paragraph(par, keep_next=cap_below)  # 單行距＋小間距＋圖說同頁
        if land:
            land_pars.append(par)
    return land_pars


def code_block_spacing(doc):
    """程式碼區塊首尾加間距（Source Code 樣式連續段共用底色）。"""
    paras = doc.paragraphs
    for i, p in enumerate(paras):
        if p.style.name != "Source Code":
            continue
        prev_code = i > 0 and paras[i - 1].style.name == "Source Code"
        next_code = i + 1 < len(paras) and paras[i + 1].style.name == "Source Code"
        if not prev_code:
            p.paragraph_format.space_before = Cm(0.2)
        if not next_code:
            p.paragraph_format.space_after = Cm(0.25)


def add_custom_props(doc, props: dict):
    ns = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
    vt = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"
    items = []
    for i, (k, v) in enumerate(props.items(), start=2):
        v = str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        kk = str(k).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
        items.append(f'<property fmtid="{{D5CDD505-2E9C-101B-9397-08002B2CF9AE}}" pid="{i}" name="{kk}"><vt:lpwstr>{v}</vt:lpwstr></property>')
    xml = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Properties xmlns="{ns}" xmlns:vt="{vt}">'
           + "".join(items) + "</Properties>")
    pkg = doc.part.package
    for ex in pkg.iter_parts():
        if str(ex.partname) == "/docProps/custom.xml":
            ex._blob = xml.encode("utf-8")
            return
    part = Part(PackURI("/docProps/custom.xml"),
                "application/vnd.openxmlformats-officedocument.custom-properties+xml", xml.encode("utf-8"), pkg)
    pkg.relate_to(part, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties")


def flat(v):
    if isinstance(v, (list, tuple)):
        return ", ".join(str(x) for x in v)
    if isinstance(v, dict):
        return yaml.safe_dump(v, allow_unicode=True).strip()
    return str(v)


def rel_source(src: Path, out: Path):
    cur = src.parent
    for d in [cur, *cur.parents]:
        if (d / ".ai-core").exists() or (d / ".git").exists():
            return os.path.relpath(src, d), d
    return os.path.relpath(src, out.parent), None


FONT = ds.DEFAULT_FONT


def check_font(name):
    """預覽環境無該字型時警告（避免 LibreOffice fallback 預覽誤導）；Word 開啟才套用真實字型。"""
    try:
        out = subprocess.run(["fc-list"], capture_output=True, text=True).stdout
    except FileNotFoundError:
        return
    alias = {"標楷體": ("標楷體", "DFKai-SB", "BiauKai", "Kaiti")}.get(name, (name,))
    if not any(x.lower() in out.lower() for x in alias):
        print(f"[warn] 本機 fontconfig 找不到「{name}」：LibreOffice/PDF 預覽會 fallback 其他字型，"
              f"預覽外觀不代表 Word 結果（docx 內仍寫入 {name}）", file=sys.stderr)


def color_warnings(doc):
    """handout：『注意／警告／重要』開頭（或行首 ⚠ 類）的段落或 blockquote 文字改暗紅；其他不上色。回傳著色段數。"""
    body = doc.element.body
    flagged = set()
    paras = [p for p in body.iter(qn("w:p")) if not any(a.tag == qn("w:tc") for a in p.iterancestors())]
    for p in paras:  # 1. 取走 sentinel
        for t in p.iter(qn("w:t")):
            if t.text and ds.WARN_SENTINEL in t.text:
                t.text = t.text.replace(ds.WARN_SENTINEL, "").lstrip()
                flagged.add(p)

    def ptext(p):
        return "".join(t.text or "" for t in p.iter(qn("w:t")))

    def style_of(p):
        ppr = p.find(qn("w:pPr"))
        st = ppr.find(qn("w:pStyle")) if ppr is not None else None
        return st.get(qn("w:val")) if st is not None else ""
    n, i = 0, 0
    while i < len(paras):
        p = paras[i]
        if style_of(p) == "BlockText":  # 連續引言段視為一組
            j = i
            while j + 1 < len(paras) and style_of(paras[j + 1]) == "BlockText" and paras[j + 1].getprevious() is paras[j]:
                j += 1
            grp = paras[i:j + 1]
            if any(g in flagged for g in grp) or ds.WARN_START.match(ptext(grp[0])):
                for g in grp:
                    flagged.add(g)
            i = j + 1
            continue
        if ds.WARN_START.match(ptext(p)):
            flagged.add(p)
        i += 1
    for p in flagged:
        for r in p.iter(qn("w:r")):
            ds.set_run_color(r, ds.HANDOUT["warn_color"])
        n += 1
    return n


_CMT = re.compile(r"<!--.*?-->", re.S)
_CMT_LINE = re.compile(r"^[ \t]*<!--(?:(?!-->).)*-->[ \t]*\n", re.S | re.M)  # 獨佔整行（可跨行）的註解連同換行移除，不留空行（避免切斷表格／引用）


def strip_html_comments(body: str):
    """移除 code fence 以外的 `<!-- -->`（可跨行）。回傳 (body, 個數)。"""
    parts, n = re.split(r"(^(?:```|~~~).*?^(?:```|~~~)[^\n]*$)", body, flags=re.S | re.M), 0
    for i in range(0, len(parts), 2):
        parts[i], k1 = _CMT_LINE.subn("", parts[i])
        parts[i], k = _CMT.subn("", parts[i])
        n += k + k1
    return "".join(parts), n


# 受眾版標記（AudienceLaw）：單一 md 產出「對外受眾版」；標記皆為 HTML 註解，未指定受眾時隨註解一併移除＝不影響一般版。
#   行尾 `<!--hide:AUD-->`               → 受眾 AUD 版刪除該行（表格列、條列項）
#   獨立行 `<!--hide:AUD{-->` … `<!--}hide-->` → 受眾 AUD 版刪除整個區塊
#   獨立行 `<!--only:AUD` … 獨立行 `-->`   → 僅受眾 AUD 版顯示其中內容（替代文字／重編號表格）
#   AUD 可逗號分隔多個受眾。
_AUD_LINE = re.compile(r"^(.*?)\s*<!--hide:([\w,-]+)-->\s*$")
_AUD_BLK_S = re.compile(r"^\s*<!--hide:([\w,-]+)\{-->\s*$")
_AUD_BLK_E = re.compile(r"^\s*<!--\}hide-->\s*$")
_AUD_ONLY_S = re.compile(r"^\s*<!--only:([\w,-]+)\s*$")
_AUD_ONLY_E = re.compile(r"^\s*-->\s*$")


def audience_filter(body: str, audience: str):
    """依受眾標記產出受眾版 md（audience 為空 → 原樣返回，交由 strip_html_comments 移除標記）。回傳 (body, 統計)。"""
    st = {"lines": 0, "blocks": 0, "only": 0}
    if not audience:
        return body, st
    out, mode, hit = [], None, False
    for ln in body.split("\n"):
        if mode == "hide":
            if _AUD_BLK_E.match(ln):
                mode = None
            elif not hit:
                out.append(ln)
            continue
        if mode == "only":
            if _AUD_ONLY_E.match(ln):
                mode = None
            elif hit:
                out.append(ln)
            continue
        m = _AUD_BLK_S.match(ln)
        if m:
            mode, hit = "hide", audience in m.group(1).split(",")
            st["blocks"] += hit
            continue
        m = _AUD_ONLY_S.match(ln)
        if m:
            mode, hit = "only", audience in m.group(1).split(",")
            st["only"] += hit
            continue
        m = _AUD_LINE.match(ln)
        if m and audience in m.group(2).split(","):
            st["lines"] += 1
            continue
        out.append(ln)
    if mode:
        raise ValueError(f"受眾標記未閉合（{mode}）：請補 `<!--}}hide-->` 或 `-->`")
    return "\n".join(out), st


def convert(src: Path, out: Path, template="default", font=None, stamp_out: Path = None, version="1", verbose=True,
            audience=None):
    """md → docx（不做 VersionGate）。stamp_out＝寫入 source_md_rel_docx 時採用的『最終輸出路徑』（rebase 轉暫存檔時用）。
    audience＝受眾版（見 audience_filter）。回傳 {mermaid, nbr, tables, warns}。"""
    global FONT
    FONT = font or ds.DEFAULT_FONT
    handout = template == "handout"
    checkpoint = template == "checkpoint"
    cpt = None
    if checkpoint:
        import checkpoint_template as cpt
        FONT = font or cpt.CP["font_ea"]
    latin = cpt.CP["font_latin"] if checkpoint else None
    ref = REFS[template]
    if not ref.exists():
        subprocess.run([sys.executable, str(SKILL / "scripts/build_reference.py"), template], check=True)
    stamp_out = stamp_out or out
    raw = src.read_bytes()
    text = raw.decode("utf-8")
    fm, body = split_frontmatter(text)
    body, ast = audience_filter(body, audience)
    if audience and verbose:
        print(f"[audience] {audience} 版：刪行 {ast['lines']}、刪區塊 {ast['blocks']}、替代區塊 {ast['only']}", file=sys.stderr)
    body, n_cmt = strip_html_comments(body)
    if n_cmt and verbose:
        print(f"[comment] 移除 {n_cmt} 個 HTML 註解（作者備忘不進 docx；reader 關閉 raw_html，否則會以純文字露出）", file=sys.stderr)
    title = fm.get("title")
    title = str(title).strip() if title else None
    if title:
        body = drop_dup_h1(body, title)
    if handout:
        body = ds.prepare_handout_md(body)
        if title:
            title = ds.strip_emoji(title).strip()
    body, n_attn_span, n_attn_div = ds.prepare_attention_md(body)
    body, rev_counts = ds.prepare_revision_md(body)  # 261105 note-revise 標記版：rev／attn span → DocxRev* 樣式
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        body, nbr = ds.split_table_cells(body)
        if checkpoint:
            body = cpt.prepare_md(body, fm)
            body, mstats = cpt.handle_mermaid(body, cpt.img_dir_for(src), render_mermaid, SCALE,
                                              (int(cpt.CP["img_max_w_cm"] / 2.54 * 96), PORT[1]), verbose=verbose)
        else:
            body, mstats = handle_mermaid(body, td)
        mdp = td / "body.md"
        mdp.write_text(body, encoding="utf-8")
        tmp_docx = td / "raw.docx"
        rp = os.pathsep.join([str(src.parent), str(src.parent.parent / "resources"), str(src.parent / "resources"), "."])
        cmd = ["pandoc", str(mdp), "-f", READER, "-t", "docx", "-o", str(tmp_docx),
               "--no-highlight", f"--reference-doc={ref}", f"--resource-path={rp}"]
        if title:
            cmd += ["-M", f"title={title}"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            sys.exit("pandoc 失敗：" + r.stderr)
        if r.stderr.strip() and verbose:
            print("[pandoc warn]", r.stderr.strip(), file=sys.stderr)

        doc = Document(str(tmp_docx))
        ds.apply_style_fonts(doc, FONT, latin, cpt.SIZES if checkpoint else None)
        ds.ensure_attention_styles(doc)
        ds.ensure_revision_styles(doc)
        n_fig = n_tbl = 0
        ctitle = None
        if checkpoint:
            cpt.style_tweaks(doc)
            n_fig, n_tbl = cpt.captions_to_seq(doc)
            first_h1 = cpt.insert_front_matter(doc, n_fig, n_tbl)
            ctitle = title or src.stem
            code_, name_ = cpt.front_matter(fm)
            if code_:
                ctitle = f"{code_} {name_}報告".strip()
            cpt.setup_section(doc, fm, ctitle)
        today = datetime.date.today().isoformat()
        if not checkpoint:
            setup_section(doc, template, title or src.stem, today)
        modes, qa_warns = fix_tables(doc, template)
        nbr_done = ds.materialize_breaks(doc)
        land_pars = [] if checkpoint else fix_images(doc)
        code_block_spacing(doc)
        ds.style_runs_in_tables(doc, FONT)
        for r_ in doc.element.body.iter(qn("w:r")):  # run 級字型（保險：pandoc 偶爾帶 rFonts）
            rp_ = r_.find(qn("w:rPr"))
            if rp_ is not None and rp_.find(qn("w:rFonts")) is not None:
                ds.set_rfonts(rp_, FONT, latin)
        nwarn = color_warnings(doc) if handout else 0
        ds.enforce_min_size(doc)
        sections = ds.apply_sections(doc, modes, land_pars)
        fitted = ds.fit_tables_to_sections(doc)
        pag = ds.paginate_tables(doc)  # 小表整張不跨頁（keepNext 鏈）／長表表頭不孤立；須在欄寬與 section 定案後
        if checkpoint:
            cpt.table_cell_paragraphs(doc)
            ds.enforce_min_size(doc)
            cpt.fix_images(doc)
            cpt.split_sections(doc, first_h1)
        qa_warns = []
        for ti_, tbl_ in enumerate(doc.tables):  # 依最終欄寬重跑 QA
            inf_ = ds.analyze_table(tbl_)
            ws_ = [int(g.get(qn("w:w"))) for g in tbl_._tbl.find(qn("w:tblGrid")).findall(qn("w:gridCol"))]
            qa_warns += ds.qa_table(inf_, ws_, ti_ + 1)
        if verbose:
            for w_ in qa_warns:
                print(w_, file=sys.stderr)
            print(f"[tables] {len(doc.tables)} 表；窄邊界/橫向：{ {k + 1: v for k, v in modes.items()} }；儲存格分段 {nbr_done} 處；"
                  f"QA 警告 {len(qa_warns)}" + (f"；暗紅警示段 {nwarn}" if handout else "")
                  + f"；整表不跨頁 {sum(1 for x in pag if x[3] == 'fit')}／可跨頁 {sum(1 for x in pag if x[3] == 'split')}", file=sys.stderr)

        now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        rel, root = rel_source(src, stamp_out)
        cp = doc.core_properties
        cp.title = (ctitle if checkpoint else None) or title or src.stem
        cp.author = ""
        cp.last_modified_by = ""
        if fm.get("tags"):
            cp.keywords = flat(fm["tags"])
        if fm.get("task"):
            cp.subject = str(fm["task"])
        props = {
            "source_md": rel,
            "source_md_rel_docx": os.path.relpath(src, stamp_out.parent),
            "source_md_sha256": hashlib.sha256(raw).hexdigest(),
            "version": str(version),
            "generated_at": now,
            "generator": "note-to-docx",
            "template": template,
        }
        for k, v in fm.items():
            if v is not None and k != "title":
                props[f"fm_{k}"] = flat(v)
        add_custom_props(doc, props)

        residue = table_residue(doc)
        for s in residue:
            print(f"[table-lint] 表格未轉成 Word 表格（顯示為純文字 md）：{s}", file=sys.stderr)
        if residue:
            print("[table-lint] 根因多為 md 表格缺表頭列或分隔列（例如編輯時表頭被切走）、表格前後缺空行、或位於清單／引用內；請修 md 後重轉", file=sys.stderr)
        out.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out))
    return {"mermaid": mstats, "tables": len(doc.tables), "warns": len(qa_warns) + len(residue), "attn": (n_attn_span, n_attn_div)}


TABLE_RESIDUE = re.compile(r"\|\s*:?-{3,}:?\s*\||^\s*:?-{3,}:?\s*\||^\s*\|.*\|\s*\|.*\|\s*$|^\s*\|\s*$")


def table_residue(doc):
    """內文段落（不含表格、程式碼）殘留 md 表格語法 → 回傳前 60 字清單。"""
    hits = []
    for p in doc.paragraphs:
        if ds_pstyle(p._p) in ("Source Code", "SourceCode"):
            continue
        if TABLE_RESIDUE.search(p.text):
            hits.append(p.text.strip()[:60])
    return hits


def finish_fields(out: Path, no_word=False):
    """checkpoint：以 Word COM 更新目錄／圖表目錄／SEQ／PAGE 並存回；Word 不可用 → w:updateFields 旗標（開檔提示更新）。"""
    import word_render
    if no_word:
        word_render.set_update_fields_flag(out)
        return "僅設 updateFields 旗標（--no-update-fields）"
    r = word_render.update_fields([out])
    return {"word": "Word 已更新全部欄位並存回", "flag": "Word 不可用 → 已設 updateFields 旗標（開檔需按「是」更新）",
            "word-toc-missing": "Word 已更新但仍有『找不到目錄項目』，請檢查"}[r[out.resolve()]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--out")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--font", default=ds.DEFAULT_FONT, help="全文字型（預設標楷體；ascii/hAnsi/eastAsia/cs 同名）")
    ap.add_argument("--template", choices=ds.TEMPLATES, default=ds.DEFAULT_TEMPLATE,
                    help="default＝現行外觀；handout＝講義版（深藍灰標題、灰藍細框表格、三欄頁尾、去 emoji），輸出 {stem}（講義版）_v1；"
                         "checkpoint＝查核文件（封面／修訂紀錄／目錄／H1 另起頁／正文頁碼自 1），輸出 {stem}_v1（無標籤）")
    ap.add_argument("--no-update-fields", action="store_true", help="checkpoint：不以 Word 更新目錄／頁碼欄位（改設 updateFields 旗標）")
    from mirror_locate import mirror_lib
    mirror_lib.add_arg(ap)
    a = ap.parse_args()
    global FONT
    FONT = a.font
    check_font(FONT)
    src = Path(a.src).resolve()
    if not src.is_file():
        sys.exit(f"找不到來源：{src}")
    out = Path(a.out).resolve() if a.out else default_out(src, a.template)
    gstem = ds.gate_stem(out.name, src.stem)
    exist = ds.list_versions(out.parent, gstem)  # 依輸出檔完整 stem（含衍生標籤；chain_key 全形／半形同鏈）計版號
    finals = ds.list_finals(out.parent, gstem)
    if finals and ds.parse_version_name(out.name):
        print(f"[注意] 同鏈已有定稿 {finals[0].name}；本次輸出 {out.name} 為定稿後新版，final 不會自動更新"
              f"（定稿後再改應接續 v{ds.next_version(exist)}，完成後重跑 docx-finalize）。", file=sys.stderr)
    bad = ds.version_conflicts(exist)
    if bad:
        print(f"拒絕：同一版號同時存在兩種變體（n={bad}）：" + ", ".join(p.name for _, _, p in exist), file=sys.stderr)
        sys.exit(2)
    if exist and not (a.force and [p for _, _, p in exist] == [out]):
        print("拒絕：已存在版本檔 " + ", ".join(p.name for _, _, p in exist) + "\n請改用 docx-revise 迭代新版（版號跨 default／handout 共用）；"
              "若確定要覆寫 v1 請加 --force（僅限『目前唯一版本就是要輸出的同名 v1』）。", file=sys.stderr)
        sys.exit(2)
    if out.exists() and not a.force:
        print(f"拒絕：{out.name} 已存在（--force 才覆寫）", file=sys.stderr)
        sys.exit(2)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f".{out.stem}.{os.getpid()}.tmp")  # 暫存名不命中 VERSION_RE；完成後原子發布（NoClobberLaw）
    try:
        st = convert(src, tmp, a.template, a.font if a.font != ds.DEFAULT_FONT else None, stamp_out=out)
        ds.publish_exclusive(tmp, out, force=a.force)
    except FileExistsError:
        print(f"拒絕：{out.name} 已被其他程序搶先建立（並行取號競態），未覆寫；請重新執行以取得新版號。", file=sys.stderr)
        sys.exit(2)
    finally:
        if tmp.exists():
            tmp.unlink()
    if a.template == "checkpoint":
        fields_note = finish_fields(out, a.no_update_fields)
        print(f"[fields] {fields_note}", file=sys.stderr)
    print(f"OK {out}  (template {a.template}｜mermaid 渲染 {st['mermaid']['rendered']}｜保留程式碼 {st['mermaid']['kept_as_code']})")
    mirror_lib.mirror(out, a.mirror)


if __name__ == "__main__":
    main()
