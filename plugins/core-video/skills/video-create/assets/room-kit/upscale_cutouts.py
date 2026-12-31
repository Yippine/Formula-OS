#!/usr/bin/env python3
"""room-kit 切件超解析（CutoutSR）：RGBA 去背切件 → Real-ESRGAN（spandrel）4× → Lanczos 收到目標倍率。
用法：~/.venvs/fbcrop/bin/python upscale_cutouts.py <in_dir> <out_dir> [--model anime|x4plus|general] [--scale 2] [--max-h 1900] [--contact out.jpg]
- 卡通／插畫（UU、卡通主持人）→ anime（RealESRGAN_x4plus_anime_6B）；寫實 → general（realesr-general-x4v3，較不過銳）。
- RGB 先把透明區以邊緣色外擴（避免黑邊暈進髮絲），alpha 另過同一模型（灰階複製三通道）→ 邊緣銳利不鋸齒。
- 權重放 $FOS_MEDIA_DIR/sr（預設 ~/.cache/fos-media/sr；本機、不進發布包）。GPU 走 resgate：resgate run --class upscale -- <本指令>。
- 每張出 before|after 對照到 --contact，逐張目視再用（v6 經驗：Real-ESRGAN 對寫實人臉可能扭曲；不合格就退回原圖）。"""
import argparse, os, pathlib
import numpy as np, torch
from PIL import Image, ImageFilter

MODELS = {'anime': 'RealESRGAN_x4plus_anime_6B.pth', 'x4plus': 'RealESRGAN_x4plus.pth', 'general': 'realesr-general-x4v3.pth'}
SRDIR = pathlib.Path(os.environ.get('FOS_MEDIA_DIR', pathlib.Path.home() / '.cache/fos-media')) / 'sr'


def bleed(rgba, n=24):
    """透明像素以鄰近不透明色外擴（迭代 max-filter 近似），避免 SR 把背景黑邊放大進輪廓。"""
    a = rgba[..., 3:4].astype(np.float32) / 255; rgb = rgba[..., :3].astype(np.float32) * a; w = a.copy()
    for _ in range(n):
        im = Image.fromarray(np.uint8(np.clip(rgb, 0, 255))); wm = Image.fromarray(np.uint8(w[..., 0] * 255))
        rgb2 = np.asarray(im.filter(ImageFilter.BoxBlur(2)), np.float32); w2 = np.asarray(wm.filter(ImageFilter.BoxBlur(2)), np.float32)[..., None] / 255
        rgb = np.where(w > 0.99, rgb, rgb2); w = np.where(w > 0.99, w, w2)
    out = np.where(w > 1e-3, rgb / np.maximum(w, 1e-3), 0)
    return np.uint8(np.clip(np.where(a > 0.99, rgba[..., :3], out), 0, 255))


@torch.inference_mode()
def sr(model, rgb, tile=384, pad=16):
    t = torch.from_numpy(rgb).permute(2, 0, 1)[None].float().div(255).cuda().half()
    _, _, H, W = t.shape; o = torch.zeros(1, 3, H * 4, W * 4, device='cuda', dtype=torch.half)
    for y in range(0, H, tile):
        for x in range(0, W, tile):
            ya, yb, xa, xb = max(0, y - pad), min(H, y + tile + pad), max(0, x - pad), min(W, x + tile + pad)
            r = model(t[:, :, ya:yb, xa:xb])
            o[:, :, y * 4:min(H, y + tile) * 4, x * 4:min(W, x + tile) * 4] = r[:, :, (y - ya) * 4:(y - ya + min(tile, H - y)) * 4, (x - xa) * 4:(x - xa + min(tile, W - x)) * 4]
    return np.uint8(o.clamp(0, 1).float().mul(255).round()[0].permute(1, 2, 0).cpu().numpy())


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--model', default='anime', choices=MODELS)
    ap.add_argument('--scale', type=float, default=2.0); ap.add_argument('--max-h', type=int, default=1900); ap.add_argument('--contact')
    a = ap.parse_args()
    from spandrel import ModelLoader
    m = ModelLoader().load_from_file(str(SRDIR / MODELS[a.model])).model.cuda().eval().half()
    src, dst = pathlib.Path(a.src), pathlib.Path(a.dst); dst.mkdir(parents=True, exist_ok=True); pairs = []
    for p in sorted(src.glob('*.png')):
        im = np.asarray(Image.open(p).convert('RGBA'))
        rgb = sr(m, bleed(im)); al = sr(m, np.repeat(im[..., 3:4], 3, 2))[..., 0]
        big = Image.fromarray(np.dstack([rgb, al]), 'RGBA')
        s = min(a.scale, a.max_h / im.shape[0]); size = (round(im.shape[1] * s), round(im.shape[0] * s))
        big.resize(size, Image.LANCZOS).save(dst / p.name); pairs.append((p, dst / p.name)); print(p.name, im.shape[1::-1], '->', size, flush=True)
    if a.contact:                                    # before（原圖 Lanczos 同尺寸）| after，各取頭部 1/3 方便看臉
        rows = []
        for p, q in pairs:
            B = Image.open(q); A = Image.open(p).resize(B.size, Image.LANCZOS); h = max(1, B.size[1] // 3)
            tile = Image.new('RGB', (B.size[0] * 2 + 10, h), (128, 128, 128))
            for k, im in enumerate((A, B)): bg = Image.new('RGB', im.size, (128, 128, 128)); bg.paste(im, mask=im.split()[3]); tile.paste(bg.crop((0, 0, im.size[0], h)), (k * (B.size[0] + 10), 0))
            tile.thumbnail((1000, 600)); rows.append(tile)
        W = max(r.size[0] for r in rows); sheet = Image.new('RGB', (W, sum(r.size[1] + 8 for r in rows)), (30, 30, 30)); y = 0
        for r in rows: sheet.paste(r, (0, y)); y += r.size[1] + 8
        sheet.save(a.contact, quality=90)


if __name__ == '__main__':
    main()
