#!/usr/bin/env python3
r"""thumb_render — video-thumbnail v2 合成層（版型、背景讓位、角色、道具、文字）；CLI 與閘在 thumb.py。

$$\text{compose}=\text{Bg}_{scene}\to\text{scrim}\to\text{vignette}\to\text{text\_pad}\to\text{backlight}\to\text{prop}\to\text{host}\to\text{UU}\to\text{text}$$
"""
from __future__ import annotations

import glob
import hashlib
import json
import math
import random
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageStat

W, H = 1280, 720
ROOT = Path.home() / ".ai-core"
CAST_CFG = ROOT / "config/creator-assets/cast/room-v5.json"
SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
SERIF = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Black.ttc"
TS_ZONE = (W - 300, H - 110, W, H)          # 右下時間戳＋手機進度條安全區
MIN_GLYPH = 100
TEXT_SAFE = 20         # 文字框距畫布四邊的安全邊距（px）：未裁切字框超出＝被切字／貼邊（261130 英文封面右緣被切）
MAX_CHARS = 8
BUSY_MAX = 30.0        # 字底（放字前）亮度標準差上限：背景太花字就讀不出
SAL_MAX = 0.80         # 背景邊緣能量／主角＋字邊緣能量上限：超過＝背景搶戲
COLOR_MAX = 75.0      # 色彩度上限（RichNotGaudyLaw）：超過只 warn（003 v3≈90 過度繽紛、v2≈60）
COLOR_MIN = 28.0       # 背景（放人放字前）Hasler–Süsstrunk 色彩度下限：低於＝單調
BG_LUMA_MIN = 40.0     # 背景平均亮度下限：低於＝一片深色
DETAIL_SOFT, DETAIL_SHARP = 6.0, 16.0   # 場景圖細節度（1280×720 平均邊緣能量）：≤SOFT＝原圖已自帶淺景深，不再加糊；≥SHARP＝全量糊
GATE_V = 3             # 閘世代（meta.gate_v）：≥2（261127 起）BgSharpLaw／BgPropsLaw 判 FAIL；≥3（261224 起）加 BgMonoLaw；更舊只提醒
SCRIM_PEAK, SCRIM_PEAK_CLEAN = 0.72, 0.18   # 字側遮罩峰值：場景圖 0.72；專用背景圖（bg_image，已為字留白）0.18、暗角 0.22，免把主題元件壓暗
BG_DETAIL_MIN = 2.5    # 成品背景區（扣字／人／UU／道具框）在 320×180 的平均邊緣能量下限：低於＝背景糊成一片（261125 002 封面 1.69）

# 頻道風格（SSOT 說明＝references/thumbnail-spec.formula.md §2）：只管配色字體，不決定誰上封面（CastOnCoverLaw）
STYLES = {
    "ai-brain/lesson": dict(wash=((40, 200, 255), (255, 60, 170)), font=SANS, tint=(8, 18, 48), fill=(255, 255, 255), hl=(255, 199, 44), ink=(14, 16, 32),
                            stroke=(10, 12, 30), rim=(120, 220, 255), glow=(60, 170, 255), back=(70, 190, 255)),
    "mind-science/lesson": dict(wash=((150, 80, 255), (255, 180, 80)), font=SERIF, tint=(30, 12, 54), fill=(255, 244, 222), hl=(245, 199, 107), ink=(30, 12, 40),
                                stroke=(24, 8, 40), rim=(255, 214, 150), glow=(245, 180, 90), back=(255, 170, 90)),
    "ai-brain/story": dict(wash=((255, 120, 60), (60, 110, 255)), font=SERIF, tint=(6, 10, 24), fill=(255, 255, 255), hl=(255, 199, 44), ink=(10, 10, 16),
                           stroke=(0, 0, 0), rim=(255, 220, 180), glow=(255, 160, 80), back=(255, 150, 70)),
    "mind-science/story": dict(wash=((170, 90, 255), (255, 150, 70)), font=SERIF, tint=(22, 10, 36), fill=(255, 244, 222), hl=(245, 199, 107), ink=(22, 10, 30),
                               stroke=(0, 0, 0), rim=(255, 214, 150), glow=(245, 180, 90), back=(255, 170, 90)),
}
DEFAULT_FACE = {"lesson": "host-face-point", "story": "host-face-serious"}
LAYOUTS = ("classic", "mirror", "costar", "banner")
PET_LAYOUTS = {"costar"}                       # 必須有 UU 的版型


def vd_of(arg: str) -> Path:
    p = Path(arg).expanduser()
    if p.is_dir():
        return p
    hits = glob.glob(str(ROOT / "videos/*/resources" / arg))
    if not hits:
        sys.exit(f"找不到影片目錄：{arg}")
    return Path(hits[0])


def latest_comp(vd: Path) -> Path | None:
    vs = sorted((int(m.group(1)), d) for d in vd.glob("v*") if (m := re.fullmatch(r"v(\d+)", d.name)) and (d / "comp/img").is_dir())
    return vs[-1][1] / "comp" if vs else None


def cast_dirs() -> tuple[Path, Path]:
    c = json.loads(CAST_CFG.read_text(encoding="utf-8"))["cast"]
    return Path(c["host"]["dir"]).expanduser(), Path(c["pet"]["dir"]).expanduser()


def lum(c) -> float:
    def ch(v):
        v = v / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = c[:3]
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b) -> float:
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def colorfulness(im: Image.Image) -> float:
    """Hasler & Süsstrunk (2003) 色彩度 M（純 PIL，youtube venv 無 numpy）。"""
    px = list(im.convert("RGB").resize((96, 54), Image.BOX).getdata())
    rg = [r - g for r, g, _ in px]
    yb = [0.5 * (r + g) - b for r, g, b in px]
    def ms(v):
        m = sum(v) / len(v)
        return m, math.sqrt(sum((x - m) ** 2 for x in v) / len(v))
    (mr, sr), (my, sy) = ms(rg), ms(yb)
    return round(math.hypot(sr, sy) + 0.3 * math.hypot(mr, my), 1)


# ── 背景：主題 AI 圖（far 糊＋mid 景深）→提彩→頻道色調→字側遮罩→暗角 ──────────────

def scene_stems(img: Path) -> list[str]:
    return sorted({p.stem for p in img.glob("*.jpg") if not p.stem.endswith("-far") and p.stem != "sofa"})


def props_of(img: Path) -> list[Path]:
    return [p for p in sorted(img.glob("*.png")) if not re.search(r"-(mid|near)$", p.stem)]


def detail(im: Image.Image) -> float:
    """場景圖細節度＝縮到 1280×720 後的平均邊緣能量；AI 場景圖多自帶淺景深（實測 2.8–8），銳利圖約 17。"""
    return round(ImageStat.Stat(im.convert("L").resize((W, H), Image.LANCZOS).filter(ImageFilter.FIND_EDGES)).mean[0], 1)


def blur_scale(d: float) -> float:
    """背景糊化倍率（0–1）依原圖細節度自適應：原圖已軟就不再疊糊，免得景深＋高斯雙重模糊成一片（261125 002）。"""
    return max(0.0, min(1.0, (d - DETAIL_SOFT) / (DETAIL_SHARP - DETAIL_SOFT)))


def fit(im: Image.Image, zoom: float, cx: float, cy: float) -> Image.Image:
    w, h = im.size
    s = max(W / w, H / h) * zoom
    im = im.resize((max(W, round(w * s)), max(H, round(h * s))), Image.LANCZOS)
    x, y = round((im.width - W) * cx), round((im.height - H) * cy)
    return im.crop((x, y, x + W, y + H))


def open_mask(P: dict | None, size=(W, H)) -> Image.Image:
    """版型留白區（約略）：扣掉主持人欄與字區，剩下觀眾真正看得到背景的地方。"""
    w, h = size
    m = Image.new("L", size, 255)
    if not P:
        return m
    d = ImageDraw.Draw(m)
    hx = P["host"]["cx"] * w
    d.rectangle([hx - 0.2 * w, 0, hx + 0.2 * w, h], fill=0)
    side = P.get("side")
    if side == "top":
        d.rectangle([0, 0, w, 0.32 * h], fill=0)
    elif side == "left":
        d.rectangle([0, 0, 0.45 * w, 0.62 * h], fill=0)
    elif side == "right":
        d.rectangle([0.5 * w, 0, w, 0.65 * h], fill=0)
    return m


def place(src: Image.Image, zoom: float, P: dict | None) -> tuple[bool, float, float]:
    """軟圖取景：原圖自帶淺景深時，清楚的主體只佔一小塊；試左右翻轉×取景位置，讓清楚處落在留白區而非被人／字蓋掉。"""
    q = (W // 4, H // 4)
    e0 = src.convert("L").resize((q[0] * 2, q[1] * 2), Image.BOX).filter(ImageFilter.FIND_EDGES)
    m = open_mask(P, q)
    best = (-1.0, False, 0.5, 0.5)
    for flip in (False, True):
        e = ImageOps.mirror(e0) if flip else e0
        for cx in (0.0, 0.25, 0.5, 0.75, 1.0):
            for cy in (0.2, 0.5, 0.8):
                sw, sh = e.size
                sc = max(q[0] / sw, q[1] / sh) * zoom
                r = e.resize((max(q[0], round(sw * sc)), max(q[1], round(sh * sc))), Image.BOX)
                x, y = round((r.width - q[0]) * cx), round((r.height - q[1]) * cy)
                v = ImageStat.Stat(r.crop((x, y, x + q[0], y + q[1])), m).mean[0]
                if v > best[0] + 0.05:
                    best = (v, flip, cx, cy)
    return best[1], best[2], best[3]


def bg_image_of(vd: Path, spec: dict) -> Path | None:
    """spec.bg_image＝專用封面背景圖（NamingLaw：thumb.bg.v{N}.png；相對 publish/，頂層找不到再找 publish/archive/；或絕對路徑）；未指定回 None。"""
    b = spec.get("bg_image")
    if not b:
        return None
    p = Path(b).expanduser()
    if p.is_absolute():
        return p
    top = vd / "publish" / p
    arc = vd / "publish" / "archive" / p.name
    return arc if not top.is_file() and arc.is_file() else top


EDGE_DARK, EDGE_COVER = 16, 0.60        # 黑邊線：整條邊線 ≥60% 像素亮度 ≤16（人物會蓋住一段黑邊，不能要求整條全黑）
EDGE_MIN, EDGE_JUMP = 8, 12.0           # FullBleedLaw（261224）：≥8 線寬且與畫面交界亮度跳階 ≥12 才算黑邊；94 張定稿實測：真黑邊跳階 ≥17.7、自然暗角 7.9
EDGE_TRIM_MAX = 0.03                    # 載入背景圖時自動裁暗帶的上限（占邊長）；更寬＝來源壞圖，留給閘擋


def edge_bars(im: Image.Image, min_w: int = EDGE_MIN) -> dict:
    """四邊貼齊畫布的黑邊寬度（px，原圖座標）：{"top": 35, …}；沒有就空 dict。"""
    a = np.asarray(im.convert("L"), dtype=np.float32)
    out = {}
    for name, m in (("top", a), ("bottom", a[::-1]), ("left", a.T), ("right", a.T[::-1])):
        line = (m <= EDGE_DARK).mean(1) >= EDGE_COVER
        w = len(line) if line.all() else int(np.argmin(line))
        if w < min_w:
            continue
        if w <= len(line) - 6:                              # 只比黑邊那幾欄，免得被蓋在上面的人物／字帶偏
            cols = (m[:w] <= EDGE_DARK).mean(0) >= EDGE_COVER
            if not cols.any() or float((m[w + 2:w + 6].mean(0) - m[:w].mean(0))[cols].mean()) < EDGE_JUMP:
                continue
        out[name] = w
    return out


def trim_edges(im: Image.Image) -> Image.Image:
    """生圖模型偶爾在邊緣留一條窄暗帶（261106 背景右緣 15px）：≤3% 就裁掉，由後續 fit 補滿。"""
    b = {k: w for k, w in edge_bars(im, 3).items() if w <= EDGE_TRIM_MAX * (im.height if k in ("top", "bottom") else im.width)}
    if not b:
        return im
    pad = {k: w + 4 for k, w in b.items()}                  # 多裁 4px：暗帶與畫面之間的過渡線
    return im.crop((pad.get("left", 0), pad.get("top", 0), im.width - pad.get("right", 0), im.height - pad.get("bottom", 0)))


def load_bg_image(p: Path) -> Image.Image:
    """專用背景圖：原生解析須 ≥ 1280×720（NativeResLaw：只縮不放；例外＝裁掉 ≤3% 窄黑邊後補滿），置中裁切、不糊化、不翻轉。"""
    if not p.is_file():
        sys.exit(f"缺背景圖 {p}（封面 spec bg_image）")
    im = Image.open(p).convert("RGB")
    if im.width < W or im.height < H:
        sys.exit(f"背景圖 {p.name} 原生解析 {im.size} < {W}×{H}：禁止放大來源，請重生 ≥ {W}×{H} 的圖")
    return ImageOps.fit(trim_edges(im), (W, H), Image.LANCZOS)


def build_bg(comp: Path | None, spec: dict, rnd: random.Random, st: dict, P: dict | None = None, vd: Path | None = None) -> tuple[Image.Image, str | None]:
    bi = bg_image_of(vd, spec) if vd else None
    if bi:                                                 # 專用背景圖：已為人／字留白，原樣使用（不糊、不提彩、不疊色調）
        return load_bg_image(bi).convert("RGBA"), f"image:{bi.name}"
    if not comp or not scene_stems(comp / "img"):
        g = Image.radial_gradient("L").resize((W, H))      # draft 無素材：頻道雙色放射漸層
        return Image.composite(Image.new("RGB", (W, H), st["tint"]), Image.new("RGB", (W, H), st["glow"]),
                               g.point(lambda v: min(255, int(v * 1.15)))).convert("RGBA"), None
    img = comp / "img"
    stems = scene_stems(img)
    want = Path(spec["bg"]).stem if spec.get("bg") else None
    if want not in stems:
        ranked = sorted(stems, key=lambda s: -colorfulness(Image.open(img / f"{s}.jpg")))
        want = rnd.choice(ranked[:2])
    zoom, cx, cy = rnd.uniform(1.0, 1.12), rnd.uniform(0.3, 0.7), rnd.uniform(0.3, 0.6)
    far, mid = img / f"{want}-far.jpg", img / f"{want}-mid.png"
    src = Image.open(img / f"{want}.jpg")
    k = blur_scale(detail(src))                            # 糊化量依原圖細節自適應（已軟→不疊糊）
    flip = False
    if k < 1.0:                                            # 軟圖：清楚主體擺到留白區
        flip, cx, cy = place(src, zoom, P)
    def ld(p, mode):
        im = Image.open(p).convert(mode)
        return ImageOps.mirror(im) if flip else im
    def gb(im, r):
        return im.filter(ImageFilter.GaussianBlur(r * k)) if r * k >= 0.5 else im
    if far.is_file() and mid.is_file():                    # 景深：遠景重糊、中景輕糊（ComfyUI 已分層）
        bg = gb(fit(ld(far, "RGB"), zoom, cx, cy), 10).convert("RGBA")
        bg.alpha_composite(gb(fit(ld(mid, "RGBA"), zoom, cx, cy), 3))
    else:
        bg = gb(fit(ld(img / f"{want}.jpg", "RGB"), zoom, cx, cy), 5).convert("RGBA")
    rgb = ImageEnhance.Contrast(ImageEnhance.Color(bg.convert("RGB")).enhance(1.55)).enhance(1.08)
    bg = rgb.convert("RGBA")
    bg.alpha_composite(Image.new("RGBA", (W, H), st["tint"] + (int(255 * 0.10),)))   # 頻道色調統一（輕）
    return wash(bg, st, rnd), want


def wash(bg: Image.Image, st: dict, rnd: random.Random, cf_to: float = 48.0, l_to: float = 62.0) -> Image.Image:
    """暗／灰場景補彩：頻道雙色對角漸層以 screen 疊上（電影調色的 color wash），漸進到色彩度與亮度達標（最多 4 段）。"""
    c1, c2 = st["wash"]
    g = ImageChops.add(Image.linear_gradient("L").rotate(90).resize((W, H)), Image.linear_gradient("L").resize((W, H)), scale=2)   # 對角漸層
    if rnd.random() < 0.5:
        g = ImageOps.mirror(g)
    if rnd.random() < 0.5:
        g = ImageOps.flip(g)
    layer = Image.composite(Image.new("RGB", (W, H), c1), Image.new("RGB", (W, H), c2), g)
    rgb = bg.convert("RGB")
    for a in (0.0, 0.14, 0.24, 0.34, 0.44):
        out = Image.blend(rgb, ImageChops.screen(rgb, layer), a) if a else rgb
        if colorfulness(out) >= cf_to and ImageStat.Stat(out.convert("L")).mean[0] >= l_to:
            break
    return out.convert("RGBA")


def scrim(canvas: Image.Image, side: str, color, reach: float, peak: float = 0.72) -> None:
    """字側遮罩：從字那側往內漸淡，只壓字區、不壓主角。"""
    n = int((H if side == "top" else W) * reach)
    a = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(a)
    for i in range(n):
        v = int(255 * peak * (1 - i / n) ** 1.6)
        if side == "top":
            d.line([(0, i), (W, i)], fill=v)
        elif side == "left":
            d.line([(i, 0), (i, H)], fill=v)
        else:
            d.line([(W - 1 - i, 0), (W - 1 - i, H)], fill=v)
    s = Image.new("RGBA", (W, H), color + (0,))
    s.putalpha(a)
    canvas.alpha_composite(s)


def vignette(canvas: Image.Image, k: float = 0.38) -> None:
    r = Image.radial_gradient("L").resize((W, H))                     # 中心 0 → 邊緣 255
    a = r.point(lambda v: int(min(255, max(0, (v - 110) * 1.6)) * k))
    s = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    s.putalpha(a)
    canvas.alpha_composite(s)


def backlight(canvas: Image.Image, cx: float, cy: float, rad: float, color, alpha: float = 0.55) -> None:
    """主角背光：頻道強調色放射光，把人從背景推出來（業界 subject pop）。"""
    size = int(rad * 2)
    g = Image.radial_gradient("L").resize((size, size)).point(lambda v: int(255 * alpha * max(0.0, 1 - v / 181) ** 1.6))   # 181＝內切圓邊，外側歸零（否則方框）
    s = Image.new("RGBA", (size, size), color + (0,))
    s.putalpha(g)
    paste_clip(canvas, s, int(cx - rad), int(cy - rad))


def text_pad(canvas: Image.Image, box, color, target: float, blur: bool = True) -> float:
    """字底讓位（自適應）：字區亮度起伏 σ 超標 → 局部再糊＋壓暗，羽化邊界，直到 σ≤target（最多 4 輪）；回傳最終 σ。
    blur=False（專用背景圖）：只壓暗不糊——背景已為字留素面板，糊化會把面板外框與元件糊成一圈光暈（261127 003 v3）。"""
    x0, y0, x1, y1 = clip(box)
    sig = ImageStat.Stat(canvas.crop((x0, y0, x1, y1)).convert("L")).stddev[0]
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle([x0 - 30, y0 - 30, x1 + 30, y1 + 30], 60, fill=255)
    m = m.filter(ImageFilter.GaussianBlur(36))
    for _ in range(4):
        if sig <= target:
            break
        soft = canvas.filter(ImageFilter.GaussianBlur(14)) if blur else canvas.copy()
        soft.alpha_composite(Image.new("RGBA", (W, H), color + (90,)))
        canvas.paste(Image.composite(soft, canvas, m))
        sig = ImageStat.Stat(canvas.crop((x0, y0, x1, y1)).convert("L")).stddev[0]
    return round(sig, 1)


# ── 角色／道具 ──────────────────────────────────────────────────

GLOW_PAD = 96


def glow_of(cut: Image.Image, color, radius: int, mask=None) -> Image.Image:
    """光暈圖＝素材四周外擴 GLOW_PAD 再模糊（不外擴時光暈被素材外框截斷，成方形底框）；貼上時座標減 GLOW_PAD。"""
    P = GLOW_PAD
    a = Image.new("L", (cut.width + 2 * P, cut.height + 2 * P), 0)
    a.paste(cut.getchannel("A"), (P, P))
    a = a.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(radius))
    if mask is not None:                                   # 裁切直邊不發光（直邊外側也不發光）
        m = Image.new("L", a.size, 0)
        m.paste(mask.point(lambda v: 0 if v < 250 else 255), (P, P))
        a = ImageChops.multiply(a, m.filter(ImageFilter.GaussianBlur(radius)))
    g = Image.new("RGBA", a.size, color + (0,))
    g.putalpha(a)
    return g


def feather(cut: Image.Image, ramp: int = 90):
    """素材被裁切的直邊（alpha 貼齊邊界）淡出，避免硬邊＋描光露餡。"""
    a = cut.getchannel("A")
    w, h = cut.size
    px = a.load()
    def touches(side):
        k = max(3, w // 60)                             # 去背邊常留幾 px 半透明，取內縮欄判斷
        pts = [(k, y) for y in range(h)] if side == "l" else [(w - 1 - k, y) for y in range(h)]
        return sum(1 for p in pts if px[p] > 128) > 0.20 * len(pts)     # 直切邊 ≥20% 高；手掌等小突出不羽化
    m = Image.new("L", cut.size, 255)
    d = ImageDraw.Draw(m)
    tl, tr = touches("l"), touches("r")
    for i in range(min(ramp, w)):
        v = int(255 * i / ramp)
        if tl:
            d.line([(i, 0), (i, h)], fill=v)
        if tr:
            d.line([(w - 1 - i, 0), (w - 1 - i, h)], fill=v)
    cut.putalpha(ImageChops.multiply(a, m))
    return cut, m


def paste_clip(canvas: Image.Image, im: Image.Image, x: int, y: int) -> None:
    """alpha_composite 不收負座標／超界：先裁到畫布範圍。"""
    l, t = max(0, -x), max(0, -y)
    r, b = min(im.width, canvas.width - x), min(im.height, canvas.height - y)
    if r > l and b > t:
        canvas.alpha_composite(im.crop((l, t, r, b)), (x + l, y + t))


def prep(cut: Image.Image, h: int, flip: bool = False, rot: float = 0.0) -> Image.Image:
    cut = cut.crop(cut.getbbox())
    src_h = cut.height
    if flip:
        cut = ImageOps.mirror(cut)
    cut = cut.resize((max(1, int(cut.width * h / cut.height)), h), Image.LANCZOS)
    if h > src_h:                                          # 放大素材補銳利（素材解析度不足時）
        cut = cut.filter(ImageFilter.UnsharpMask(2, 80, 2))
    if rot:
        cut = cut.rotate(rot, Image.BICUBIC, expand=True)
        cut = cut.crop(cut.getbbox())
    return cut


def box_of(cut: Image.Image, cx: float, bottom: int) -> list[int]:
    x, y = int(cx - cut.width / 2), bottom - cut.height
    return [x, y, x + cut.width, y + cut.height]


def clip(b) -> list[int]:
    return [max(b[0], 0), max(b[1], 0), min(b[2], W), min(b[3], H)]


def put(canvas: Image.Image, cut: Image.Image, b, rim, glow, soft: bool = False, shadow: bool = False) -> list[int]:
    mask = None
    src = cut
    if soft:
        src = cut.copy()
        cut, mask = feather(cut)
    x, y = b[0], b[1]
    if shadow:                                             # 道具落地陰影
        sh = Image.new("RGBA", cut.size, (0, 0, 0, 0))
        sh.putalpha(cut.getchannel("A").point(lambda v: int(v * 0.55)))
        paste_clip(canvas, sh.filter(ImageFilter.GaussianBlur(14)), x + 10, y + 16)
    for color, rad in ((glow, 28), (rim, 4)):
        if color:
            paste_clip(canvas, glow_of(src, color, rad, mask), x - GLOW_PAD, y - GLOW_PAD)
    paste_clip(canvas, cut, x, y)
    return clip(b)


def span_of(cut: Image.Image, b, frac: float) -> tuple[int, int]:
    """去背 alpha 上 frac 高度內的水平跨度（畫布座標）。"""
    bb = cut.getchannel("A").crop((0, 0, cut.width, max(1, int(cut.height * frac)))).getbbox() or (0, 0, cut.width, 1)
    return b[0] + bb[0], b[0] + bb[2]


def face_of(cut: Image.Image, b) -> list[int]:
    """主持人臉區：去背 alpha 上 30% 列的實際寬度（頭）× 上 55% 高（含頸）；字／道具不得壓。"""
    a = cut.getchannel("A")
    top = a.crop((0, 0, cut.width, max(1, int(cut.height * 0.30)))).getbbox() or (0, 0, cut.width, 1)
    return clip([b[0] + top[0], b[1], b[0] + top[2], b[1] + int(cut.height * 0.55)])


def inter(a, b) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


# ── 版型：同一套原則下的位置／大小變化（seed 決定、可重現） ───────────────────

def plan(layout: str, rnd: random.Random, has_pet: bool) -> dict:
    """回傳各元素的相對幾何；數值範圍＝範式 §3 版型表。"""
    U = rnd.uniform
    if layout == "mirror":                                 # 人左字右（翻轉讓視線朝字）
        return dict(host=dict(cx=U(0.24, 0.28), h=U(1.00, 1.10), flip=True), side="right",
                    text=dict(x0=None, x1=0.955, y=U(0.05, 0.09), h=0.58 if has_pet else 0.66),
                    pet=dict(cx=U(0.60, 0.66), h=U(0.32, 0.40)), obj=dict(cx=0.66, h=U(0.26, 0.32)))
    if layout == "costar":                                 # UU 升為副主角：左下大隻、與主持人對望
        return dict(host=dict(cx=U(0.75, 0.79), h=U(1.00, 1.08), flip=False), side="left",
                    text=dict(x0=0.045, x1=None, y=U(0.04, 0.06), h=0.56),
                    pet=dict(cx=U(0.19, 0.25), h=U(0.52, 0.60), sink=0.12), obj=None)   # UU 下半出框，讓出字高
    if layout == "banner":                                 # 上橫幅大字＋下方主角
        return dict(host=dict(cx=U(0.60, 0.68), h=U(0.80, 0.88), flip=False), side="top",
                    text=dict(x0=0.04, x1=0.96, y=0.035, h=0.27, row=True),
                    pet=dict(cx=U(0.17, 0.23), h=U(0.40, 0.46)), obj=dict(cx=U(0.20, 0.26), h=U(0.34, 0.40)))
    return dict(host=dict(cx=U(0.73, 0.78), h=U(1.02, 1.12), flip=False), side="left",   # classic：字左人右
                text=dict(x0=0.045, x1=None, y=U(0.05, 0.09), h=0.53 if has_pet else 0.66),
                pet=dict(cx=U(0.12, 0.17), h=U(0.32, 0.40)), obj=dict(cx=U(0.38, 0.44), h=U(0.26, 0.32)))


def fit_font(path: str, lines: list[str], box_w: int, box_h: int, row: bool, pad: int = 0) -> ImageFont.FreeTypeFont:
    size = 220
    while size > MIN_GLYPH:
        f = ImageFont.truetype(path, size)
        ws = [f.getbbox(l)[2] - f.getbbox(l)[0] + pad * size // 100 + 2 * max(8, size // 14) for l in lines]   # 含描邊（與溢出閘 need_w 同口徑）
        ok = (sum(ws) + int(size * 0.25) * (len(lines) - 1) <= box_w and size * 1.34 <= box_h) if row else \
             (max(ws) <= box_w and size * (1.1 * (len(lines) - 1) + 1.34) <= box_h)
        if ok:
            return f
        size -= 4
    return ImageFont.truetype(path, MIN_GLYPH)


def draw_text(canvas: Image.Image, st: dict, lines: list[str], hl: int, hl_style: str, box, row: bool, align: str):
    bx, by, bw, bh = box
    pad = 30 if hl_style == "box" else 0
    font = fit_font(st["font"], lines, bw, bh, row, pad)
    sw = max(8, font.size // 14)
    widths = [font.getbbox(l)[2] - font.getbbox(l)[0] + (pad * font.size // 100 if i == hl and hl_style == "box" else 0)
              for i, l in enumerate(lines)]
    pos = []
    if row:
        gap = int(font.size * 0.25)
        total = sum(widths) + gap * (len(lines) - 1)
        x = bx + (bw - total) // 2 if align == "c" else bx
        for w_ in widths:
            pos.append((x, by)); x += w_ + gap
    else:
        y = by
        for w_ in widths:
            pos.append((bx if align == "l" else bx + bw - w_, y)); y += int(font.size * 1.1)
    base = canvas.copy()
    tboxes, fills, raws = [], [], []
    for i, (l, (x, y)) in enumerate(zip(lines, pos)):
        boxed = i == hl and hl_style == "box"
        inset = pad * font.size // 200 if boxed else 0
        d = ImageDraw.Draw(canvas)
        if boxed:                                          # 強調行：色塊底＋深字（YouTube 常見 label 手法）
            bb = d.textbbox((x + inset, y), l, font=font)
            rect = [bb[0] - inset, bb[1] - int(font.size * 0.12), bb[2] + inset, bb[3] + int(font.size * 0.14)]
            sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(sh).rounded_rectangle([rect[0] + 8, rect[1] + 10, rect[2] + 8, rect[3] + 10], 18, fill=(0, 0, 0, 170))
            canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
            d = ImageDraw.Draw(canvas)
            d.rounded_rectangle(rect, 18, fill=st["hl"])
            d.text((x + inset, y), l, font=font, fill=st["ink"])
            raws.append([int(v) for v in rect]); tboxes.append(clip(rect)); fills.append((st["ink"], st["hl"]))
            continue
        fill = st["hl"] if i == hl else st["fill"]
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((x + 6, y + 8), l, font=font, fill=(0, 0, 0, 200), stroke_width=sw, stroke_fill=(0, 0, 0, 200))
        canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
        d = ImageDraw.Draw(canvas)
        d.text((x, y), l, font=font, fill=fill, stroke_width=sw, stroke_fill=st["stroke"])
        rb = list(d.textbbox((x, y), l, font=font, stroke_width=sw))
        raws.append([int(v) for v in rb]); tboxes.append(clip(rb)); fills.append((fill, None))
    cr, busy = [], []
    for b, (fg, bgc) in zip(tboxes, fills):
        reg = base.crop(b).convert("RGB")
        ref = bgc or reg.resize((1, 1), Image.BOX).getpixel((0, 0))
        cr.append(round(contrast(fg, ref), 2))
        busy.append(0.0 if bgc else round(ImageStat.Stat(reg.convert("L")).stddev[0], 1))
    total_w = (sum(widths) + int(font.size * 0.25) * (len(lines) - 1)) if row else max(widths)
    info = {"raw": raws, "avail_w": int(bw), "need_w": int(total_w + 2 * sw)}   # raw＝未裁切字框；need_w＝實際量測字寬（含描邊）
    return font, tboxes, cr, busy, info


def text_overflow_fails(meta: dict) -> list[str]:
    """文字溢出閘：未裁切字框超出畫布／安全邊距、實測字寬 > 可用寬度＝字被切（261130 英文封面右緣被切仍 pass）。"""
    bx, out = meta["boxes"], []
    raw = bx.get("text_raw") or []
    for b in raw:
        if b[0] < TEXT_SAFE or b[1] < TEXT_SAFE or b[2] > W - TEXT_SAFE or b[3] > H - TEXT_SAFE:
            out.append(f"文字框 {b} 超出畫布／安全邊距 {TEXT_SAFE}px（字被裁切）")
    if not raw:                                             # 舊 meta 只有已裁切字框：貼到右／下緣＝已被切
        out += [f"文字框 {b} 貼到畫布右／下緣（字被裁切）" for b in bx["text"] if b[2] >= W or b[3] >= H]
    nw, aw = meta.get("text_need_w"), meta.get("text_avail_w")
    if nw and aw and nw > aw:
        out.append(f"字寬 {nw}px > 可用寬度 {aw}px（排不下，已縮到下限仍溢出）")
    return out


def rng_of(spec: dict, vd: Path) -> tuple[random.Random, str]:
    seed = str(spec.get("seed") or hashlib.sha1((spec.get("title") or vd.name).encode("utf-8")).hexdigest()[:8])
    return random.Random(seed), seed


def text_frame(P: dict, hcut: Image.Image, hb, pb) -> tuple[int, int, int, int, str]:
    """文字框：夾在主持人頭肩與畫面邊之間；UU 佔同欄時收在 UU 頭頂之上。"""
    T = P["text"]
    if T.get("row"):
        tx0, tx1, align = int(W * T["x0"]), int(W * T["x1"]), "c"
    elif P["side"] == "left":
        tx0, tx1, align = int(W * T["x0"]), span_of(hcut, hb, 0.62)[0] - 20, "l"
    else:
        tx0, tx1, align = span_of(hcut, hb, 0.62)[1] + 20, int(W * T["x1"]), "l"
    ty, th = int(H * T["y"]), int(H * T["h"])
    if pb and not T.get("row") and pb[0] < tx1 and pb[2] > tx0:
        th = min(th, pb[1] - 16 - ty)
    return tx0, tx1, ty, th, align


def place_prop(canvas, boxes: dict, comp, spec: dict, P: dict, rnd: random.Random, st: dict, lay: str, avoid: list, pb, hb) -> None:
    """道具：spec 指定或 seed 洗牌；放不下先縮（1→0.68）再左右挪（±10%W），仍不行換下一個／不放。"""
    if not (comp and P.get("obj")):
        return
    obj = spec.get("obj")
    if obj is None:
        cands = props_of(comp / "img")
        rnd.shuffle(cands)
        order = [c.name for c in cands]
    else:
        order = [obj] if obj else []
    op, rot = P["obj"], rnd.uniform(-10, 10)
    for name in order:
        if not (comp / "img" / name).is_file():
            continue
        for k in (1.0, 0.82, 0.68):
            ocut = prep(Image.open(comp / "img" / name).convert("RGBA"), int(H * op["h"] * k), rot=rot)
            base_cx = W * op["cx"]
            if pb and lay == "banner":                      # banner 左下給 UU 時道具移到主持人右側
                base_cx = min(W - ocut.width / 2 - 20, hb[2] - 30 + ocut.width / 2)
            for dx in (0, 0.05, -0.05, 0.10, -0.10):
                ob = box_of(ocut, base_cx + W * dx, int(H * 0.97))
                if ob[0] >= 0 and ob[2] <= W and not any(inter(ob, a) for a in avoid):
                    boxes["obj"] = put(canvas, ocut, ob, None, st["glow"], shadow=True)
                    boxes["obj_name"] = name
                    return


def compose(vd: Path, spec: dict, stage: str, layout: str | None = None) -> tuple[Image.Image, dict]:
    genre = spec.get("genre") or "lesson"
    key = spec.get("style") or f"{spec.get('channel') or 'ai-brain'}/{'story' if genre == 'story' else 'lesson'}"
    st = STYLES.get(key, STYLES["ai-brain/lesson"])
    rnd, seed = rng_of(spec, vd)
    pet = spec.get("pet") or None                          # CastOnCoverLaw：誰上封面只看本片出場／說話（thumb.py cast_fails），頻道不預設補 UU
    allowed = [l for l in LAYOUTS if pet or l not in PET_LAYOUTS]
    lay = layout or spec.get("layout")
    if lay not in allowed:
        lay = allowed[rnd.randrange(len(allowed))]
    hl_style = spec.get("hl_style") or ("box" if rnd.random() < 0.4 else "color")
    P = plan(lay, rnd, bool(pet))
    comp = latest_comp(vd)
    canvas, bg_name = build_bg(comp, spec, rnd, st, P, vd)
    clean = bool(bg_name and bg_name.startswith("image:"))
    hdir, pdir = cast_dirs()
    host = spec.get("host", DEFAULT_FACE.get(genre, "host-face-point"))
    hp = P["host"]
    hcut = prep(Image.open(hdir / f"{host}.png").convert("RGBA"), int(H * hp["h"]), hp["flip"])
    hb = box_of(hcut, W * hp["cx"], H + int(H * 0.05))
    face = face_of(hcut, hb)
    pcut = pb = None
    if pet:
        pp = P["pet"]
        pcut = prep(Image.open(pdir / f"{pet}.png").convert("RGBA"), int(H * pp["h"]), flip=pp["cx"] > hp["cx"])
        pb = box_of(pcut, W * pp["cx"], H + 12 + int(H * pp.get("sink", 0)))
    tx0, tx1, ty, th, align = text_frame(P, hcut, hb, pb)
    T = P["text"]
    boxes = {}
    # 1) 字側遮罩 → 暗角 → 字底讓位 → 背光 → 道具 → 主持人 → UU
    scrim(canvas, P["side"], st["tint"], 0.62 if P["side"] != "top" else 0.50, SCRIM_PEAK_CLEAN if clean else SCRIM_PEAK)
    vignette(canvas, 0.22 if clean else 0.38)
    lines = [l for l in spec["text"] if l][:2]
    hl = spec.get("hl", len(lines) - 1)
    tbox = (tx0, ty, tx1 - tx0, th)
    _, dry, _, _, _ = draw_text(canvas.copy(), st, lines, hl, hl_style, tbox, bool(T.get("row")), align)   # 試排：取實際字框
    tu = [min(b[0] for b in dry), min(b[1] for b in dry), max(b[2] for b in dry), max(b[3] for b in dry)]
    if clean:                                               # 專用背景圖：逐行量字底 σ（與閘同口徑），超閘才壓暗、不糊
        for b in dry:
            text_pad(canvas, b, st["tint"], BUSY_MAX, blur=False)
    else:
        text_pad(canvas, tu, st["tint"], BUSY_MAX * 0.75)
    if lay == "banner":                                     # 主角頭頂在橫幅下方
        hb_top = tu[3] + 14
        hcut = prep(Image.open(hdir / f"{host}.png").convert("RGBA"), H + int(H * 0.05) - hb_top, hp["flip"])
        hb = box_of(hcut, W * hp["cx"], H + int(H * 0.05))
        face = face_of(hcut, hb)
    mr, _, mb = ImageStat.Stat(canvas.convert("RGB")).mean     # 背光取背景互補：冷底給暖光、暖底給冷光
    back = st["hl"] if mb > mr else st["back"]
    backlight(canvas, (hb[0] + hb[2]) / 2, hb[1] + (hb[3] - hb[1]) * 0.35, (hb[3] - hb[1]) * 0.62, back, 0.5)
    if not (clean and spec.get("obj") is None):             # 專用背景圖已自帶主題元件：未明寫 obj 就不再疊去背道具
        place_prop(canvas, boxes, comp, spec, P, rnd, st, lay, [face, tu] + ([pb] if pb else []) + [list(TS_ZONE)], pb, hb)
    bgm = {"bg_colorful": colorfulness(canvas), "bg_luma": round(ImageStat.Stat(canvas.convert("L")).mean[0], 1)}
    boxes["host"] = put(canvas, hcut, hb, st["rim"], st["glow"], soft=True)
    boxes["face"] = face
    if pcut is not None:
        boxes["pet"] = put(canvas, pcut, pb, (255, 230, 150), None)
    # 2) 文字
    font, tboxes, cr, busy, tinfo = draw_text(canvas, st, lines, hl, hl_style, tbox, bool(T.get("row")), align)
    boxes["text"] = tboxes
    boxes["text_raw"] = tinfo["raw"]
    meta = {"stage": stage, "style": key, "layout": lay, "seed": seed, "hl_style": hl_style, "bg": bg_name,
            "text": lines, "font_px": font.size, "boxes": boxes, **bgm, "contrast": cr, "bg_busy": busy,
            "title": spec.get("title"), "host": host, "pet": pet, "bg_props": spec.get("bg_props"), "gate_v": GATE_V,
            "text_need_w": tinfo["need_w"], "text_avail_w": tinfo["avail_w"]}
    return canvas.convert("RGB"), meta
