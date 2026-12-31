#!/usr/bin/env python3
"""Post-process: on Title Slide / Section Header slides (full-bleed navy bg),
force all placeholder run text to light color -- layout-level defRPr
inheritance for placeholder color did not propagate through to slide runs
(pandoc always emits explicit dark defRPr per paragraph), so patch directly.
"""
import sys
from pptx import Presentation
from pptx.dml.color import RGBColor

LIGHT = RGBColor(0xFF, 0xFF, 0xFF)
DARK_LAYOUTS = {'Title Slide', 'Section Header'}

def main(path):
    prs = Presentation(path)
    n = 0
    for slide in prs.slides:
        if slide.slide_layout.name not in DARK_LAYOUTS:
            continue
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            for para in shape.text_frame.paragraphs:
                for run in para.runs:
                    run.font.color.rgb = LIGHT
                    n += 1
    prs.save(path)
    print(f'{path}: recolored {n} runs on Title Slide/Section Header')

if __name__ == '__main__':
    main(sys.argv[1])
