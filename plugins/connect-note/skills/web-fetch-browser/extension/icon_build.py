#!/usr/bin/env python3
"""生成擴充功能圖示 icons/icon{16,32,48,128}.png（Formula OS 靛紫漸層圓角方塊＋白色四芒星＝Google AI，下箭頭＝擷取）；改圖改這支後重跑，再跑 ext_build.py。"""
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
S = 512   # 超取樣後縮圖，小尺寸邊緣才乾淨

def base():
    grad = Image.new("RGBA", (S, S))
    px = grad.load()
    a, b = (79, 70, 229), (147, 51, 234)   # indigo-600 → purple-600，左上到右下
    for y in range(S):
        for x in range(S):
            t = (x + y) / (2 * S - 2)
            px[x, y] = tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, S - 1, S - 1), radius=S * 0.22, fill=255)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    img.paste(grad, mask=mask)
    return img

def sparkle(d, cx, cy, r, w):
    d.polygon([(cx, cy - r), (cx + w, cy - w), (cx + r, cy), (cx + w, cy + w),
               (cx, cy + r), (cx - w, cy + w), (cx - r, cy), (cx - w, cy - w)], fill="white")

img = base()
d = ImageDraw.Draw(img)
sparkle(d, S * 0.40, S * 0.40, S * 0.27, S * 0.06)   # 主星
sparkle(d, S * 0.74, S * 0.24, S * 0.10, S * 0.025)  # 小星
# 右下擷取箭頭
cx, top, bot, hw, sw = S * 0.72, S * 0.52, S * 0.84, S * 0.13, S * 0.045
d.rectangle((cx - sw, top, cx + sw, bot - hw * 0.7), fill="white")
d.polygon([(cx - hw, bot - hw), (cx + hw, bot - hw), (cx, bot)], fill="white")

out = HERE / "icons"
out.mkdir(exist_ok=True)
for n in (16, 32, 48, 128):
    img.resize((n, n), Image.LANCZOS).save(out / f"icon{n}.png")
print(f"✅ icons → {out}")
