#!/usr/bin/env python3
"""livefx 素材探勘：平台片尾起點（亮度驟降∧之後不回升）＋浮水印版位（四角亮元素 bbox）與換位幀。
用法：livefx_probe.py <video_dir>   （讀 src/source.mp4；寫 work/probe.json＋work/wm_med.npy）
環境：rembg venv（cv2＋numpy）。輸出供 references/live-action-fx.md 的 Trim／WatermarkLaw 使用；數值仍須目視確認。
"""
import sys, json
from pathlib import Path
import cv2, numpy as np

vd = Path(sys.argv[1]).resolve(); src = vd / "src/source.mp4"; (vd / "work").mkdir(exist_ok=True)
cap = cv2.VideoCapture(str(src)); fps = cap.get(cv2.CAP_PROP_FPS) or 30
F = []
while True:
    ok, f = cap.read()
    if not ok: break
    F.append(f)
n = len(F); H, W = F[0].shape[:2]
Y = np.array([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).mean() for f in F])

# 片尾：亮度單幀掉到 <20%，且其後 1s 平均 < 正片中位數一半（小紅書黑底簡介卡會緩慢淡入變亮，不能要求永不回升）
outro = None
for i in range(1, n):
    if Y[i] < .2 * Y[i - 1] and Y[i - 1] > 30 and Y[i:i + int(fps)].mean() < .5 * np.median(Y[:i]):
        outro = i; break

# 浮水印：四角亮像素占比的布林簽章，簽章改變＝換位
band = int(H * .06)
corners = {"tl": (slice(0, band), slice(0, W // 2)), "tr": (slice(0, band), slice(W // 2, W)),
           "bl": (slice(H - band, H), slice(0, W // 2)), "br": (slice(H - band, H), slice(W // 2, W))}
end = outro or n
sig = [tuple(bool((F[i][c].min(2) > 235).mean() > .01) for c in corners.values()) for i in range(end)]
segs, s0 = [], 0
for i in range(1, end + 1):
    if i == end or sig[i] != sig[s0]:
        if i - s0 >= 5: segs.append((s0, i - 1, sig[s0]))
        s0 = i
layouts, meds = [], []
for a, b, sg in segs:
    med = np.median(np.stack(F[a:b + 1:max(1, (b - a) // 30)]), 0).astype(np.uint8); meds.append(med)
    boxes = {}
    for (k, (ys, xs)), on in zip(corners.items(), sg):
        if not on: continue
        m = med[ys, xs].min(2) > 200; yy, xx = np.where(m)
        if len(xx): boxes[k] = [int(xx.min() + xs.start), int(yy.min() + ys.start), int(xx.max() + xs.start), int(yy.max() + ys.start)]
    layouts.append({"frames": [a, b], "boxes": boxes})
if meds: np.save(vd / "work/wm_med.npy", np.stack(meds))
out = {"fps": fps, "frames": n, "w": W, "h": H, "outro_frame": outro, "outro_s": round(outro / fps, 3) if outro else None,
       "keep_frames": end, "watermark_layouts": layouts,
       "note": "outro 須再以音訊確認（片尾常為 ~1s 靜音＋平台音效）；浮水印 bbox 僅亮元素，頭像／字需另做 alpha（範例見 references/livefx-example-v3.py wm_alpha）"}
(vd / "work/probe.json").write_text(json.dumps(out, ensure_ascii=False, indent=1)); print(json.dumps(out, ensure_ascii=False, indent=1))
