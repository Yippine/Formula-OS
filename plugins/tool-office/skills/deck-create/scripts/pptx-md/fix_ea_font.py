#!/usr/bin/env python3
"""
繁中字型後處理（deck-create §pptx-md 規定）：
pandoc --reference-doc 產出的 pptx，每個 run 的 <a:latin> 承襲 reference-doc 字型，
但 <a:ea>（East Asian，中日韓字元渲染用字型）常缺漏或指向系統預設，
在無 CJK 字型的環境開啟會退回細明體/標楷體不一致。
本腳本強制把每個 run 的 a:ea typeface 統一設為「微軟正黑體」（Microsoft JhengHei），
確保繁中字元的顯示字型一致。
"""
import sys
from pptx import Presentation
from pptx.oxml.ns import qn

EA_FONT = "微軟正黑體"  # Microsoft JhengHei

def set_ea_font(pptx_path, font_name=EA_FONT):
    prs = Presentation(pptx_path)
    run_count = 0
    for slide in prs.slides:
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            tf = shape.text_frame
            for para in tf.paragraphs:
                for run in para.runs:
                    rPr = run._r.get_or_add_rPr()
                    # 同步 latin，避免拉丁/數字字碼與中文字型不一致；OOXML 規定 latin 在 ea 之前、兩者都在 hlinkClick 之前
                    latin = rPr.get_or_add_latin()
                    ea = rPr.find(qn('a:ea'))
                    if ea is None:
                        ea = rPr.makeelement(qn('a:ea'), {})
                        latin.addnext(ea)
                    ea.set('typeface', font_name)
                    if not latin.get('typeface'):
                        latin.set('typeface', font_name)
                    run_count += 1
    prs.save(pptx_path)
    return run_count


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "API平台案_教材_P4.pptx"
    n = set_ea_font(path)
    print(f"[fix_ea_font] {path}: 已處理 {n} 個 run 的 a:ea/a:latin typeface -> {EA_FONT}")
