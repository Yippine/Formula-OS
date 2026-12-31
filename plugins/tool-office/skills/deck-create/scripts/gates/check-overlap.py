#!/usr/bin/env python3
"""機械重疊檢查：讀 pptx，列出任兩個文字框 bbox 交疊者。交疊數必須為 0。
用法：python3 check-overlap.py <pptx路徑> [輸出txt路徑]
"""
import sys
from pptx import Presentation
from pptx.util import Emu

def get_text_boxes(slide):
    boxes = []
    for shape in slide.shapes:
        if not shape.has_text_frame:
            continue
        text = shape.text_frame.text.strip()
        if not text:
            continue
        try:
            l, t, w, h = shape.left, shape.top, shape.width, shape.height
        except Exception:
            continue
        if l is None or t is None or w is None or h is None:
            continue
        boxes.append({
            'name': shape.shape_id,
            'text': text[:24].replace('\n', '/'),
            'l': l, 't': t, 'r': l + w, 'b': t + h,
        })
    return boxes

def overlap_area(a, b):
    l = max(a['l'], b['l'])
    r = min(a['r'], b['r'])
    t = max(a['t'], b['t'])
    bo = min(a['b'], b['b'])
    if l < r and t < bo:
        return (r - l) * (bo - t)
    return 0

def check(path):
    prs = Presentation(path)
    lines = [f"檔案: {path}"]
    total_overlaps = 0
    for si, slide in enumerate(prs.slides):
        boxes = get_text_boxes(slide)
        lines.append(f"投影片 {si+1}：{len(boxes)} 個文字框")
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                area = overlap_area(a, b)
                if area > 0:
                    total_overlaps += 1
                    a_area = (a['r'] - a['l']) * (a['b'] - a['t'])
                    b_area = (b['r'] - b['l']) * (b['b'] - b['t'])
                    pct = area / min(a_area, b_area) * 100 if min(a_area, b_area) > 0 else 0
                    lines.append(
                        f"  重疊: [{a['name']}]\"{a['text']}\" x [{b['name']}]\"{b['text']}\" "
                        f"交疊面積占較小框 {pct:.1f}%"
                    )
    lines.append(f"總重疊數: {total_overlaps}")
    return '\n'.join(lines), total_overlaps

if __name__ == '__main__':
    path = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else None
    result, total = check(path)
    print(result)
    if out:
        with open(out, 'w', encoding='utf-8') as f:
            f.write(result + '\n')
    sys.exit(0 if total == 0 else 1)
