#!/usr/bin/env python3
"""Normalize <a:rPr> child element order to the OOXML CT_TextCharacterProperties
schema sequence (fill group before latin/ea/cs). Decks written by older
versions of fix_ea_font.py (fixed 261223; it now inserts in schema order), or by
other tools that blindly append to rPr, can have <a:ea> before <a:solidFill>:
invalid element order that made PowerPoint drop/ignore the run's formatting
(observed: Title Slide ctrTitle text rendering fully invisible while
sibling placeholders on the same slide rendered fine). This walks every run
in every slide and reorders solidFill/latin/ea/cs into schema-valid order.
"""
import sys
from pptx import Presentation
from pptx.oxml.ns import qn

ORDER = ['a:ln', 'a:noFill', 'a:solidFill', 'a:gradFill', 'a:blipFill',
         'a:pattFill', 'a:grpFill', 'a:effectLst', 'a:effectDag',
         'a:highlight', 'a:uLnTx', 'a:uLn', 'a:uFillTx', 'a:uFill',
         'a:latin', 'a:ea', 'a:cs', 'a:sym']

def reorder_rpr(rPr):
    children = list(rPr)
    def key(el):
        tag = el.tag.split('}')[-1]
        full = 'a:' + tag
        try:
            return ORDER.index(full)
        except ValueError:
            return len(ORDER)
    children_sorted = sorted(children, key=key)
    if [c.tag for c in children] != [c.tag for c in children_sorted]:
        for c in children:
            rPr.remove(c)
        for c in children_sorted:
            rPr.append(c)
        return True
    return False

def main(path):
    prs = Presentation(path)
    fixed = 0
    for slide in prs.slides:
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            for para in shape.text_frame.paragraphs:
                for run in para.runs:
                    rPr = run._r.find(qn('a:rPr'))
                    if rPr is not None and reorder_rpr(rPr):
                        fixed += 1
    prs.save(path)
    print(f'{path}: reordered {fixed} rPr elements')

if __name__ == '__main__':
    main(sys.argv[1])
