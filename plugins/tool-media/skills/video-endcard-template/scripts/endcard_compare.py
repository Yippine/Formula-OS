"""片尾卡左右對照圖：上排整張縮圖並排、下排照片卡特寫（審稿用）。
用法：python3 endcard_compare.py out.jpg A.png "A 版：金幣" B.png "B 版：紙鈔" [--crop x0,y0,x1,y1] [--json]"""
import argparse
import json
import os
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFont

FONTS = yaml.safe_load((Path(__file__).resolve().parent.parent / "assets" / "defaults.yaml").read_text(encoding="utf-8"))["fonts"]["bold"]


def font(size):
    for p in FONTS:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("pairs", nargs="+")
    ap.add_argument("--crop", default="1040,300,1810,870", help="下排特寫範圍（1920×1080 座標）")
    ap.add_argument("--json", action="store_true", help="結果以 JSON 輸出")
    a = ap.parse_args()
    if len(a.pairs) % 2:
        ap.error("每張圖都要跟一個標籤；落單：%s" % a.pairs[-1])
    items = list(zip(a.pairs[0::2], a.pairs[1::2])); n = len(items); cw = 1920 // n
    crop = tuple(int(v) for v in a.crop.split(","))
    ims = [Image.open(p).convert("RGB") for p, _ in items]
    th = int(cw * 9 / 16); zh = int((cw - 20) * (crop[3] - crop[1]) / (crop[2] - crop[0]))
    c = Image.new("RGB", (1920, 80 + th + 20 + zh + 10), (17, 20, 24)); d = ImageDraw.Draw(c); F = font(40)
    for i, (im, (_, label)) in enumerate(zip(ims, items)):
        c.paste(im.resize((cw, th), Image.LANCZOS), (i * cw, 80)); d.text((i * cw + 24, 18), label, font=F, fill=(255, 214, 120))
        c.paste(im.crop(crop).resize((cw - 20, zh), Image.LANCZOS), (i * cw + 10, 80 + th + 20))
    tmp = Path(a.out).with_name(f".{Path(a.out).name}.{os.getpid()}.tmp.jpg"); c.save(tmp, quality=90); tmp.replace(a.out)
    print(json.dumps({"out": a.out, "items": [p for p, _ in items]}, ensure_ascii=False) if a.json else a.out)


if __name__ == "__main__":
    main()
