#!/usr/bin/env python3
"""build_design_pptx.py — item20 G4 (A)
Starts from base.pptx (the same stock reference doc used in v1 PoC — has the
7 pandoc-recognized English layout names already) and injects a real design
system at theme/master/layout level:
  - theme1.xml a:clrScheme -> custom deep-blue/orange/teal palette (no stock 1F497D)
  - slideMaster txStyles (titleStyle/bodyStyle/otherStyle, each lvl) -> latin+ea+color/size
  - slideMaster background -> light off-white
  - per-layout decoration shapes (title band / accent line / footer / brand mark)
  - Title Slide + Section Header -> full-bleed dark navy bg, light text
Output: design_v2.pptx (master+layouts only, content slides in base are left
as-is since pandoc replaces slide content anyway — but we strip them so the
reference doc is layout-only per house style).
"""
import copy
from lxml import etree
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN

NSMAP = {
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
}

NAVY = '173B5C'      # primary deep blue
NAVY_DARK = '0E2740'
ORANGE = 'F2994A'    # accent orange
TEAL = '2FA6A0'      # accent teal
INK = '1B2733'
OFFWHITE = 'F7F8FA'
LIGHT = 'FFFFFF'
FONT_EA = '微軟正黑體'
EMU_W = 12192000  # 13.333in widescreen
EMU_H = 6858000   # 7.5in

def q(tag):
    pre, local = tag.split(':')
    return '{%s}%s' % (NSMAP[pre], local)

def set_clr_scheme(theme_part):
    root = etree.fromstring(theme_part.blob)
    scheme = root.find('.//' + q('a:clrScheme'))
    mapping = {
        'dk1': ('sysClr', {'val': 'windowText', 'lastClr': '000000'}),
        'lt1': ('sysClr', {'val': 'window', 'lastClr': 'FFFFFF'}),
        'dk2': ('srgbClr', {'val': NAVY_DARK}),
        'lt2': ('srgbClr', {'val': OFFWHITE}),
        'accent1': ('srgbClr', {'val': NAVY}),
        'accent2': ('srgbClr', {'val': ORANGE}),
        'accent3': ('srgbClr', {'val': TEAL}),
        'accent4': ('srgbClr', {'val': '5B8CBE'}),
        'accent5': ('srgbClr', {'val': 'C0724A'}),
        'accent6': ('srgbClr', {'val': '6FBFB8'}),
        'hlink': ('srgbClr', {'val': ORANGE}),
        'folHlink': ('srgbClr', {'val': TEAL}),
    }
    for child_name, (kind, attrs) in mapping.items():
        node = scheme.find(q('a:' + child_name))
        for c in list(node):
            node.remove(c)
        el = etree.SubElement(node, q('a:' + kind))
        for k, v in attrs.items():
            el.set(k, v)
    # sanity: no stock colors left
    xml = etree.tostring(scheme).decode()
    for stock in ('1F497D', 'EEECE1', '4F81BD', 'C0504D', '9BBB59', '8064A2', '4BACC6', 'F79646'):
        assert stock not in xml, f'stock color {stock} still present'
    theme_part.blob = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)

BULLET_CHARS = ['●', '○', '■', '–', '»']

def set_tx_styles(master_part):
    root = master_part._element
    txStyles = root.find(q('p:txStyles'))
    def build_lvl(sz, bold, color, indent_lvl):
        bu_char = BULLET_CHARS[min(indent_lvl - 1, len(BULLET_CHARS) - 1)]
        marL = 285750 + (indent_lvl - 1) * 228600
        indent = -285750
        pPr = (f'<a:lvl{indent_lvl}pPr xmlns:a="{NSMAP["a"]}" marL="{marL}" indent="{indent}">'
               f'<a:lnSpc><a:spcPct val="120000"/></a:lnSpc>'
               f'<a:spcBef><a:spcPts val="600"/></a:spcBef>'
               f'<a:buFont typeface="Arial"/><a:buChar char="{bu_char}"/>'
               f'<a:defRPr sz="{sz}" b="{1 if bold else 0}"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
               f'<a:latin typeface="Calibri"/><a:ea typeface="{FONT_EA}"/><a:cs typeface="Calibri"/></a:defRPr>'
               f'</a:lvl{indent_lvl}pPr>')
        return etree.fromstring(pPr.encode())
    def build_lvl1_title():
        pPr = (f'<a:lvl1pPr xmlns:a="{NSMAP["a"]}" algn="l">'
               f'<a:lnSpc><a:spcPct val="110000"/></a:lnSpc>'
               f'<a:defRPr sz="3200" b="1"><a:solidFill><a:srgbClr val="{NAVY}"/></a:solidFill>'
               f'<a:latin typeface="Calibri"/><a:ea typeface="{FONT_EA}"/><a:cs typeface="Calibri"/></a:defRPr>'
               f'</a:lvl1pPr>')
        return etree.fromstring(pPr.encode())
    for style_name, is_title in (('p:titleStyle', True), ('p:bodyStyle', False), ('p:otherStyle', False)):
        node = txStyles.find(q(style_name))
        for c in list(node):
            node.remove(c)
        if is_title:
            node.append(build_lvl1_title())
        else:
            sizes = [2000, 1800, 1600, 1400, 1200, 1200, 1200, 1200, 1200]
            for i, sz in enumerate(sizes, start=1):
                node.append(build_lvl(sz, i == 1, INK, i))
    # verify a:ea present
    assert txStyles.find('.//' + q('a:ea')) is not None
    # verify bullet char present on body style (QA round 2 requirement)
    body = txStyles.find(q('p:bodyStyle'))
    assert body.find('.//' + q('a:buChar')) is not None

def widen_master_geometry(master_part):
    """The stock master's title/body placeholders were sized for a 4:3 canvas
    (cx=8229600) even though sldSz is widescreen (cx=12191695) -- this is the
    deeper reason images/text on plain 'Title and Content' pages rendered
    narrow with a large dead margin on the right. Stretch both placeholders
    to the full widescreen content width."""
    root = master_part._element
    spTree = root.find(q('p:cSld')).find(q('p:spTree'))
    margin = 457200
    full_w = EMU_W - 2 * margin
    for sp in spTree.findall(q('p:sp')):
        ph = sp.find(q('p:nvSpPr') + '/' + q('p:nvPr') + '/' + q('p:ph'))
        if ph is None:
            continue
        ph_type = ph.get('type')
        if ph_type not in ('title', 'body'):
            continue
        spPr = sp.find(q('p:spPr'))
        xfrm = spPr.find(q('a:xfrm'))
        if xfrm is None:
            continue
        ext = xfrm.find(q('a:ext'))
        ext.set('cx', str(full_w))

def resize_content_with_caption(layout):
    """QA-round-2 fix: reposition the narrow caption-text column to ~40%
    width at readable size, and the wide content/picture placeholder to
    ~55% width, both vertically centered."""
    margin = 411480  # ~5%
    gap = 274320
    text_w = int(EMU_W * 0.40)
    pic_w = int(EMU_W * 0.55)
    pic_x = margin + text_w + gap
    top = 900000
    height = EMU_H - top - 700000
    for ph in layout.placeholders:
        # only touch the three placeholders this layout redesign cares about
        # (title / idx=1 wide content-picture host / idx=2 narrow caption
        # text) -- date/footer/slideNum placeholders must be left untouched:
        # forcing an empty <a:xfrm> onto them produces <a:off/>/<a:ext/> with
        # none of the mandatory x/y/cx/cy attributes, which PowerPoint's
        # strict OOXML parser rejects outright (silently tolerated by
        # python-pptx/zip, only caught by real PowerPoint COM open -- this
        # was the QA-round-2 "file corrupted" regression).
        is_title = ph.placeholder_format.type is not None and 'TITLE' in str(ph.placeholder_format.type)
        if not (is_title or ph.placeholder_format.idx in (1, 2)):
            continue
        el = ph._element
        spPr = el.find(q('p:spPr'))
        if spPr is None:
            spPr = etree.SubElement(el, q('p:spPr'))
        xfrm = spPr.find(q('a:xfrm'))
        if xfrm is None:
            xfrm = etree.SubElement(spPr, q('a:xfrm'))
            etree.SubElement(xfrm, q('a:off'))
            etree.SubElement(xfrm, q('a:ext'))
        off = xfrm.find(q('a:off'))
        ext = xfrm.find(q('a:ext'))
        if is_title:
            off.set('x', str(margin)); off.set('y', '274050')
            ext.set('cx', str(text_w)); ext.set('cy', '900000')
        elif ph.placeholder_format.idx == 2:
            # narrow caption text column -> widen + bump font + vcenter
            off.set('x', str(margin)); off.set('y', str(top))
            ext.set('cx', str(text_w)); ext.set('cy', str(height))
            bodyPr = ph.text_frame._txBody.find(q('a:bodyPr'))
            bodyPr.set('anchor', 'ctr')
            lstStyle = ph.text_frame._txBody.find(q('a:lstStyle'))
            for c in list(lstStyle):
                lstStyle.remove(c)
            for i, sz in enumerate([1800, 1600, 1400, 1200, 1200, 1200, 1200, 1200, 1200], start=1):
                bu_char = BULLET_CHARS[min(i - 1, len(BULLET_CHARS) - 1)]
                marL = 228600 + (i - 1) * 182880
                lvl = etree.SubElement(lstStyle, q(f'a:lvl{i}pPr'))
                lvl.set('marL', str(marL))
                lvl.set('indent', '-228600')
                lnSpc = etree.SubElement(lvl, q('a:lnSpc'))
                spcPct = etree.SubElement(lnSpc, q('a:spcPct')); spcPct.set('val', '120000')
                buFont = etree.SubElement(lvl, q('a:buFont')); buFont.set('typeface', 'Arial')
                buChar = etree.SubElement(lvl, q('a:buChar')); buChar.set('char', bu_char)
                defRPr = etree.SubElement(lvl, q('a:defRPr'))
                defRPr.set('sz', str(sz))
                ea = etree.SubElement(defRPr, q('a:ea'))
                ea.set('typeface', FONT_EA)
        elif ph.placeholder_format.idx == 1:
            # wide content/picture placeholder -> vcenter
            off.set('x', str(pic_x)); off.set('y', str(top))
            ext.set('cx', str(pic_w)); ext.set('cy', str(height))
            bodyPr = ph.text_frame._txBody.find(q('a:bodyPr'))
            bodyPr.set('anchor', 'ctr')

def set_master_bg(master_part):
    root = master_part._element
    cSld = root.find(q('p:cSld'))
    old_bg = cSld.find(q('p:bg'))
    if old_bg is not None:
        cSld.remove(old_bg)
    bg_xml = f'''<p:bg xmlns:p="{NSMAP['p']}" xmlns:a="{NSMAP['a']}">
      <p:bgPr>
        <a:solidFill><a:srgbClr val="{OFFWHITE}"/></a:solidFill>
        <a:effectLst/>
      </p:bgPr>
    </p:bg>'''
    cSld.insert(0, etree.fromstring(bg_xml.encode()))

# --- scratch presentation used purely to synthesize valid p:sp / p:pic XML
# via python-pptx's normal slide-shape API, which LayoutShapes does not expose
# directly. The resulting <p:sp> element is deep-copied into the target
# slideLayout's spTree.
_scratch = Presentation()
_scratch_slide = _scratch.slides.add_slide(_scratch.slide_layouts[6])

def _clone_into_layout(layout, built_shape, name):
    built_shape.name = name
    el = copy.deepcopy(built_shape._element)
    layout.shapes._spTree.append(el)
    # remove from scratch slide to keep it empty for next use
    built_shape._element.getparent().remove(built_shape._element)
    return el

def add_rect(layout, x, y, w, h, color, name):
    sp = _scratch_slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    sp.fill.solid()
    sp.fill.fore_color.rgb = RGBColor.from_string(color)
    sp.line.fill.background()
    sp.shadow.inherit = False
    return _clone_into_layout(layout, sp, name)

def add_footer_text(layout, text, x, y, w, h, color, size=10, align=PP_ALIGN.RIGHT, name='footer-decor'):
    tb = _scratch_slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.color.rgb = RGBColor.from_string(color)
    r.font.name = 'Calibri'
    rPr = r._r.get_or_add_rPr()
    ea = etree.SubElement(rPr, q('a:ea'))
    ea.set('typeface', FONT_EA)
    return _clone_into_layout(layout, tb, name)

def add_brand_mark(layout, color, x=None, y=None):
    x = x if x is not None else Emu(EMU_W - Emu(230000) - Emu(230000))
    y = y if y is not None else Emu(230000)
    sp = _scratch_slide.shapes.add_shape(MSO_SHAPE.OVAL, x, y, Emu(180000), Emu(180000))
    sp.fill.solid()
    sp.fill.fore_color.rgb = RGBColor.from_string(color)
    sp.line.fill.background()
    sp.shadow.inherit = False
    return _clone_into_layout(layout, sp, 'brand-mark')

def decorate_title_content_family(layout, band_color=NAVY, accent_color=ORANGE):
    # thin top color band (5pt strip across full width)
    add_rect(layout, 0, 0, EMU_W, Emu(90000), band_color, 'title-band')
    # accent line under band
    add_rect(layout, 0, Emu(90000), Emu(2200000), Emu(28000), accent_color, 'accent-line')
    # footer accent line
    add_rect(layout, 0, EMU_H - Emu(45000), EMU_W, Emu(45000), band_color, 'footer-band')
    add_footer_text(layout, '產品教育訓練', Emu(300000), EMU_H - Emu(430000),
                     Emu(4000000), Emu(300000), color='6B7785')
    add_brand_mark(layout, accent_color)

def decorate_full_bleed(layout, bg_color=NAVY, accent=ORANGE):
    cSld = layout._element.find(q('p:cSld'))
    old_bg = cSld.find(q('p:bg'))
    if old_bg is not None:
        cSld.remove(old_bg)
    bg_xml = f'''<p:bg xmlns:p="{NSMAP['p']}" xmlns:a="{NSMAP['a']}">
      <p:bgPr><a:solidFill><a:srgbClr val="{bg_color}"/></a:solidFill><a:effectLst/></p:bgPr>
    </p:bg>'''
    cSld.insert(0, etree.fromstring(bg_xml.encode()))
    add_rect(layout, 0, EMU_H - Emu(180000), EMU_W, Emu(70000), accent, 'accent-line-bottom')
    add_brand_mark(layout, accent)
    # recolor placeholders to light text
    for ph in layout.placeholders:
        for para in ph.text_frame.paragraphs:
            for run in para.runs:
                run.font.color.rgb = RGBColor.from_string(LIGHT)
        try:
            ph.text_frame.paragraphs[0].font.color.rgb = RGBColor.from_string(LIGHT)
        except Exception:
            pass

def enlarge_cover_title(layout):
    """QA-round-2: bigger title on the cover only (Title Slide layout's own
    lstStyle override, does not touch the shared master titleStyle used by
    every other layout), plus a clearer date/instructor row directly under
    the subtitle instead of a tiny footer-style date placeholder."""
    for ph in layout.placeholders:
        el = ph._element
        ph_type = ph.placeholder_format.type
        txBody = ph.text_frame._txBody
        lstStyle = txBody.find(q('a:lstStyle'))
        if lstStyle is None:
            lstStyle = etree.SubElement(txBody, q('a:lstStyle'))
        if ph_type is not None and 'CENTER_TITLE' in str(ph_type):
            for c in list(lstStyle):
                lstStyle.remove(c)
            lvl1 = etree.SubElement(lstStyle, q('a:lvl1pPr'))
            defRPr = etree.SubElement(lvl1, q('a:defRPr'))
            defRPr.set('sz', '4400')
            defRPr.set('b', '1')
            fill = etree.SubElement(defRPr, q('a:solidFill'))
            clr = etree.SubElement(fill, q('a:srgbClr')); clr.set('val', LIGHT)
        elif ph_type is not None and 'SUBTITLE' in str(ph_type):
            # NOTE: leave xfrm untouched -- pandoc renders the metadata
            # author field with two leading <a:br/> inside this placeholder
            # (pandoc's own cover-slide template behavior), so the visible
            # text sits ~2 lines below the box's top edge. Moving the box
            # down (as QA-round-2 v1 of this fix did) collided with the date
            # placeholder below it; keep the original y and only resize the
            # date placeholder's own vertical position instead (see below).
            for c in list(lstStyle):
                lstStyle.remove(c)
            lvl1 = etree.SubElement(lstStyle, q('a:lvl1pPr'))
            defRPr = etree.SubElement(lvl1, q('a:defRPr'))
            defRPr.set('sz', '2000')
            fill = etree.SubElement(defRPr, q('a:solidFill'))
            clr = etree.SubElement(fill, q('a:srgbClr')); clr.set('val', LIGHT)
        elif ph_type is not None and str(ph_type).startswith('DATE'):
            spPr = el.find(q('p:spPr'))
            if spPr is None:
                spPr = etree.SubElement(el, q('p:spPr'))
            xfrm = spPr.find(q('a:xfrm'))
            if xfrm is None:
                xfrm = etree.SubElement(spPr, q('a:xfrm'))
                etree.SubElement(xfrm, q('a:off'))
                etree.SubElement(xfrm, q('a:ext'))
            off = xfrm.find(q('a:off')); ext = xfrm.find(q('a:ext'))
            off.set('x', '1371600'); off.set('y', '5300000')
            ext.set('cx', '6400800'); ext.set('cy', '500000')
            for c in list(lstStyle):
                lstStyle.remove(c)
            lvl1 = etree.SubElement(lstStyle, q('a:lvl1pPr'))
            lvl1.set('algn', 'ctr')
            defRPr = etree.SubElement(lvl1, q('a:defRPr'))
            defRPr.set('sz', '1600')
            fill = etree.SubElement(defRPr, q('a:solidFill'))
            clr = etree.SubElement(fill, q('a:srgbClr')); clr.set('val', 'C9D3DE')

def main():
    prs = Presentation('base.pptx')
    master = prs.slide_masters[0]
    set_clr_scheme(_get_theme_part(master))
    set_tx_styles(master.part)
    set_master_bg(master.part)
    widen_master_geometry(master.part)

    by_name = {l.name: l for l in master.slide_layouts}
    target_content = ['Title and Content', 'Two Content', 'Comparison', 'Content with Caption', 'Blank']
    for name in target_content:
        if name in by_name:
            decorate_title_content_family(by_name[name])
    for name in ['Title Slide', 'Section Header']:
        if name in by_name:
            decorate_full_bleed(by_name[name])

    if 'Content with Caption' in by_name:
        resize_content_with_caption(by_name['Content with Caption'])
    if 'Title Slide' in by_name:
        enlarge_cover_title(by_name['Title Slide'])

    # strip all slides -> layout-only reference doc
    xml_slides = prs.slides._sldIdLst
    for sldId in list(xml_slides):
        xml_slides.remove(sldId)

    prs.save('design_v2.pptx')
    print('wrote design_v2.pptx')

def _get_theme_part(master):
    for rel in master.part.rels.values():
        if 'theme' in rel.reltype:
            return rel.target_part
    raise RuntimeError('theme part not found')

if __name__ == '__main__':
    main()
