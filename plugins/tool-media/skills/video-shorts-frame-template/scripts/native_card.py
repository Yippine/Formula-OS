#!/usr/bin/env python3
"""native_card — 原生直版（1080x1920 滿版）Shorts：原片播完接一張滿版資訊卡（R5）。

  [原片 0..D（逐格不動、原音）] + [資訊卡 card_dur 秒：黑場淡入 → 停留 → 淡出黑場，靜音]

資訊卡沿用橫版轉直版樣板的字型、層級、霓虹配色、上招牌板＋LED 燈軌＋下資訊列、徽章、逐格燈效與模糊片子背景；
原生直版沒有 16:9 舞台，中間收成一條「雙燈軌帶」（有徽章時徽章放帶中央）。

用法：
  python3 native_card.py --config cfg.json --still OUT.png [--safezone OUT-safe.png] [--at 2.0]
  python3 native_card.py --config cfg.json --out OUT.mp4          # 整片（原片＋資訊卡）
  python3 native_card.py --config cfg.json --check                # 只跑安全區檢查（exit 1＝FAIL）

cfg 欄位同 render_shorts_frame（src、out_name、kicker、hero、hero_zh、top_spec、bottom_rows、badge），
另加：bg_ts（背景取片秒數，預設片長 70%）、card_still_at（樣張取卡內秒數，預設 2.0）、card_dur（4.0）、
fade_in（0.45）、fade_out（0.5）、grain（0）；crop／contact_ts 不用（原生直版不裁）。封面另見 native_cover.py。
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

from shorts_assets import OverlayAssets  # noqa: E402
from shorts_badge import composite_badge  # noqa: E402
from shorts_common import (  # noqa: E402
    CX, DEFAULT_CJK_BOLD_PATH, DEFAULT_CJK_TC_INDEX, DEFAULT_FONTS_DIR, FPS, H, TEXT_X0, TEXT_X1, W,
)
from shorts_frame import composite_text_plates  # noqa: E402
from shorts_layout import Layout, RenderSpec  # noqa: E402
from shorts_lights import (  # noqa: E402
    draw_bottom_rows, draw_cinema_rails, draw_conduits_and_top_spec, draw_floor_spill, draw_frame_strips,
)
from shorts_media import probe_media_info  # noqa: E402

# YouTube Shorts 文字安全框（比橫轉直樣板的 240..1480 更嚴）
SAFE_X0, SAFE_X1 = 48, 888
SAFE_Y0, SAFE_Y1 = 288, 1248

# 背景：與 shorts_config.build_bg_filter 的 [bg] 支同參數（原生直版不需 scale/crop）
BG_FILTER = "scale=1080:1920,boxblur=28:2,eq=brightness=-0.22:saturation=1.18"

CALM = 36          # 招牌板外框角 ↔ 燈軌 的留白（同舊版 CALM_PAD）
BAND_EMPTY = 26    # 無徽章時兩條燈軌之間的帶高（填深色玻璃，兩軌合成一條 LED 匯流排）
BAND_BADGE = 128   # 有徽章時的帶高（徽章 246x83 斜 6° ≈ 110 高）
BADGE_ANGLE = 6.0

# 上招牌板兩套度量（相對 top_y0）：roomy＝舊 v3 黑邊片版、compact＝舊 16:9 滿版版
TOP_ROOMY = dict(h=372, kicker=50, kicker_size=22, hero1=118, hero2=204, hero_size=84,
                 sub=267, sub_size=38, spec0=302, spec1=356, spec_size=28, eq=19)
TOP_COMPACT = dict(h=278, kicker=24, kicker_size=20, hero1=89, hero2=153, hero_size=70,
                   sub=204, sub_size=32, spec0=229, spec1=269, spec_size=26, eq=14)
ROW_H, ROW_GAP, ROW_EN, ROW_ZH, ROW_PAD = 56, 14, 32, 26, 8


# ---------------------------------------------------------------------------
# 版面
# ---------------------------------------------------------------------------
def stack_height(top: Dict, band: int, n_rows: int) -> int:
    rows = n_rows * ROW_H + max(0, n_rows - 1) * ROW_GAP
    # 8（上框角）+ 板 + 8+CALM+16（燈軌）+ 帶 + 16+CALM+8 + 下板（pad+rows+pad）+ 8（下框角）
    return 8 + top["h"] + (8 + CALM + 16) + band + (16 + CALM + 8) + (ROW_PAD * 2 + rows) + 8


TARGET_CY = H // 2  # 整組（上招牌框角 → 下資訊板框角）視覺中心目標 y=960
FIT_PAD = 4


def block_center(L: Layout) -> float:
    return ((L.top_y0 - 8) + (L.bot_y1 + 8)) / 2.0


def compute_card_layout(n_rows: int, has_badge: bool, top_y0: Optional[int] = None, band: Optional[int] = None,
                        safe_y: Tuple[int, int] = (SAFE_Y0, SAFE_Y1)) -> Layout:
    """band＝中間帶高（None＝資訊卡：有徽章 BAND_BADGE、否則 BAND_EMPTY；封面傳片窗高）；safe_y＝整組可用的 y 範圍。"""
    if band is None:
        band = BAND_BADGE if has_badge else BAND_EMPTY
    avail = safe_y[1] - safe_y[0]
    top = TOP_ROOMY if stack_height(TOP_ROOMY, band, n_rows) <= avail else TOP_COMPACT
    total = stack_height(top, band, n_rows)
    if total > avail:
        raise ValueError(f"資訊卡高 {total}px 超過安全框 {avail}px（列數 {n_rows} 太多）")
    if top_y0 is None:  # 先以整組中心＝960 排，再由 fit_layout 依文字實際下緣往上收
        top_y0 = TARGET_CY - total // 2 + 8
    top_y1 = top_y0 + top["h"]
    vy = top_y1 + 8 + CALM + 16
    vy_end = vy + band
    bot_y0 = vy_end + 16 + CALM + 8
    row_start = bot_y0 + ROW_PAD
    bot_y1 = row_start + n_rows * ROW_H + max(0, n_rows - 1) * ROW_GAP + ROW_PAD
    return Layout(
        is_v3_exact=False, vy=vy, vh=band, vy_end=vy_end,
        rail_top_y0=vy - 16, rail_top_y1=vy - 2, rail_top_cy=vy - 9,
        rail_bot_y0=vy_end + 2, rail_bot_y1=vy_end + 16, rail_bot_cy=vy_end + 9,
        top_y0=top_y0, top_y1=top_y1,
        kicker_y=top_y0 + top["kicker"], kicker_size=top["kicker_size"],
        hero1_y=top_y0 + top["hero1"], hero2_y=top_y0 + top["hero2"], hero_size=top["hero_size"],
        sub_zh_y=top_y0 + top["sub"], sub_zh_size=top["sub_size"],
        top_spec_y0=top_y0 + top["spec0"], top_spec_y1=top_y0 + top["spec1"], top_spec_size=top["spec_size"],
        eq_max_hh=top["eq"],
        bot_y0=bot_y0, bot_y1=bot_y1, bot_grad_y0=bot_y1 + 6,
        row_start=row_start, row_h=ROW_H, row_gap=ROW_GAP, row_en_size=ROW_EN, row_zh_size=ROW_ZH,
        badge_cx=CX, badge_cy=(vy + vy_end) // 2, badge_w=246, badge_h=83, badge_angle_cw=BADGE_ANGLE,
    )


def fit_layout(rows, has_badge: bool, fonts_dir: Path, cjk: str, cjk_idx: int, band: Optional[int] = None,
               safe_y: Tuple[int, int] = (SAFE_Y0, SAFE_Y1)) -> Layout:
    """整組中心盡量接近 y=960；最後一列文字下緣超過 safe_y[1] 就整組上移到剛好不超出。"""
    L = compute_card_layout(len(rows), has_badge, band=band, safe_y=safe_y)
    if not rows:
        return L
    f_en = ImageFont.truetype(str(fonts_dir / "ChakraPetch-Bold.ttf"), ROW_EN)
    f_zh = ImageFont.truetype(cjk, ROW_ZH, index=cjk_idx)
    en, zh = rows[-1]
    rel = max(f_en.getbbox(en, anchor="lm")[3], f_zh.getbbox(zh, anchor="rm")[3])
    last_ym = L.row_start + (len(rows) - 1) * (ROW_H + ROW_GAP) + ROW_H // 2
    over = int(math.ceil(last_ym + rel + FIT_PAD - safe_y[1]))  # FIT_PAD：描邊 3px＋反鋸齒
    if over > 0:
        L = compute_card_layout(len(rows), has_badge, L.top_y0 - over, band=band, safe_y=safe_y)
    return L


# ---------------------------------------------------------------------------
# cfg
# ---------------------------------------------------------------------------
def load_cfg(path: Path, band: Optional[int] = None, safe_y: Tuple[int, int] = (SAFE_Y0, SAFE_Y1)) -> Tuple[RenderSpec, Dict]:
    """讀 cfg＋探片長；band／safe_y 給封面改版面用（見 native_cover）。"""
    cfg = json.loads(path.read_text(encoding="utf-8"))
    src = Path(cfg["src"]).expanduser()
    if not src.is_absolute():
        src = (path.resolve().parent / src).resolve()
    rows = tuple((str(a), str(b)) for a, b in cfg.get("bottom_rows", []))
    badge = (str(cfg["badge"]["en"]), str(cfg["badge"]["zh"])) if cfg.get("badge") else None
    fonts_dir = Path(cfg["fonts_dir"]).expanduser() if cfg.get("fonts_dir") else Path(DEFAULT_FONTS_DIR)
    layout = fit_layout(rows, badge is not None, fonts_dir,
                        str(cfg.get("cjk_font") or DEFAULT_CJK_BOLD_PATH), int(cfg.get("cjk_index", DEFAULT_CJK_TC_INDEX)),
                        band=band, safe_y=safe_y)
    spec = RenderSpec(
        src=str(src),
        out_name=str(cfg.get("out_name", src.stem + ".native")),
        crop=None,
        kicker=str(cfg.get("kicker", "A I   B R A I N")),
        hero=(str(cfg["hero"][0]), str(cfg["hero"][1])),
        hero_zh=str(cfg["hero_zh"]),
        top_spec=(str(cfg["top_spec"][0]), str(cfg["top_spec"][1])),
        bottom_rows=rows,
        badge=badge,
        still_ts=None,
        contact_ts=None,
        fonts_dir=str(Path(cfg["fonts_dir"]).expanduser()) if cfg.get("fonts_dir") else str(DEFAULT_FONTS_DIR),
        cjk_font=str(cfg.get("cjk_font") or DEFAULT_CJK_BOLD_PATH),
        cjk_index=int(cfg.get("cjk_index", DEFAULT_CJK_TC_INDEX)),
        layout=layout,
    )
    _, _, _, dur, has_audio = probe_media_info(src)
    card_dur = float(cfg.get("card_dur", 4.0))
    extra = dict(
        duration=dur,
        has_audio=has_audio,
        bg_ts=float(cfg.get("bg_ts", max(0.0, dur * 0.7))),
        card_dur=card_dur,
        fade_in=float(cfg.get("fade_in", 0.45)),
        fade_out=float(cfg.get("fade_out", 0.5)),
        grain=float(cfg.get("grain", 0.0)),
        # 樣張取卡內第幾秒：card_still_at 優先；cfg-v2 的 still_ts 是原片秒數，只有 < card_dur 才當卡內秒數
        still_at=float(cfg["card_still_at"]) if cfg.get("card_still_at") is not None else (
            float(cfg["still_ts"]) if cfg.get("still_ts") is not None and float(cfg["still_ts"]) < card_dur else 2.0),
        title=cfg.get("title"),
        cover=cfg.get("cover"),
    )
    return spec, extra


# ---------------------------------------------------------------------------
# 素材與逐格
# ---------------------------------------------------------------------------
class CardAssets(OverlayAssets):
    """沿用 OverlayAssets，只修正：徽章置中時不要截斷招牌板右側 kicker 燈條。"""

    def __init__(self, spec: RenderSpec) -> None:
        super().__init__(spec)
        tmp = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        kw = tmp.textlength(spec.kicker, font=self.f_kicker)
        self.kicker_l_x0 = 198
        self.kicker_l_x1 = max(230, int(CX - kw / 2.0 - 20))
        self.kicker_r_x0 = 882
        self.kicker_r_x1 = min(882 - 24, int(CX + kw / 2.0 + 20))
        # 舊版兩條燈軌夾的是影片；這裡夾一條深色玻璃帶（同招牌板玻璃色），掃描線同板內
        L = self.L
        d = ImageDraw.Draw(self.base_bg)
        d.rectangle((0, L.rail_top_y1 + 1, W, L.rail_bot_y0 - 1), fill=(6, 9, 22, 178))
        for y in range(L.rail_top_y1 + 4, L.rail_bot_y0 - 2, 4):
            d.line((0, y, W, y), fill=(120, 220, 255, 12), width=1)


def synth_env(t: float) -> Tuple[float, float, float]:
    """資訊卡段無音樂（靜音），燈效改用平穩合成包絡（< 1 Hz，不閃）。"""
    rms = 0.48 + 0.10 * math.sin(2 * math.pi * 0.45 * t)
    bass = 0.34 + 0.16 * (0.5 + 0.5 * math.sin(2 * math.pi * 0.9 * t - 1.2))
    hi = 0.42 + 0.08 * math.sin(2 * math.pi * 0.6 * t + 0.7)
    return rms, bass, hi


def render_card_overlay(A: CardAssets, t: float) -> Image.Image:
    """同 shorts_frame.render_overlay_frame，但不清空中間帶（帶裡沒有片，可能有徽章）。"""
    rms, bass, hi = synth_env(t)
    breath_a = 0.5 + 0.5 * math.sin(2.0 * math.pi * 0.55 * t)
    breath_b = 0.5 + 0.5 * math.sin(2.0 * math.pi * 0.72 * t + 1.4)
    energy = 0.35 + 0.65 * rms
    beat = bass

    im = A.base_bg.copy()
    dyn_glow = Image.new("RGBA", (W // 2, H // 2), (0, 0, 0, 0))
    dg = ImageDraw.Draw(dyn_glow)
    dyn_core = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dc = ImageDraw.Draw(dyn_core)
    draw_frame_strips(dg, dc, A, t, beat, energy)
    draw_cinema_rails(dg, dc, A.L, t, beat, energy, breath_a)
    draw_conduits_and_top_spec(dg, dc, A, t, rms, bass, beat, energy)
    draw_bottom_rows(dg, dc, A, t, beat, hi)
    draw_floor_spill(dg, dc, A.L, t, beat)
    im.alpha_composite(dyn_glow.filter(ImageFilter.GaussianBlur(11)).resize((W, H), Image.Resampling.BILINEAR))
    im.alpha_composite(dyn_glow.filter(ImageFilter.GaussianBlur(3)).resize((W, H), Image.Resampling.BILINEAR))
    im.alpha_composite(dyn_core)
    composite_text_plates(im, A, t, beat, energy, breath_a, breath_b)
    composite_badge(im, A, t, beat, breath_b)
    return im


def grab_bg(src: str, ts: float) -> Image.Image:
    raw = subprocess.check_output([
        "nice", "-n", "10", "ffmpeg", "-v", "error", "-ss", f"{ts:.3f}", "-i", src,
        "-vf", BG_FILTER, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ])
    return Image.frombytes("RGB", (W, H), raw).convert("RGBA")


def add_grain(im: Image.Image, amount: float, seed: int = 7) -> Image.Image:
    if amount <= 0:
        return im
    noise = Image.effect_noise((W, H), 64).point(lambda v: int(128 + (v - 128) * amount / 32.0))
    gray = Image.merge("RGBA", (noise, noise, noise, Image.new("L", (W, H), int(min(60, 10 * amount)))))
    out = im.copy()
    out.alpha_composite(gray)
    return out


# ---------------------------------------------------------------------------
# 安全區：數值框＋像素實測
# ---------------------------------------------------------------------------
def text_boxes(A: CardAssets) -> List[Tuple[str, Tuple[int, int, int, int]]]:
    L, s = A.L, A.spec
    out: List[Tuple[str, Tuple[int, int, int, int]]] = []

    def bb(name: str, font, xy, text: str, anchor: str) -> None:
        b = font.getbbox(text, anchor=anchor)
        if b:
            out.append((name, (int(xy[0] + b[0]), int(xy[1] + b[1]), int(xy[0] + b[2]), int(xy[1] + b[3]))))

    bb("kicker", A.f_kicker, (CX, L.kicker_y), s.kicker, "mm")
    bb("hero1", A.f_hero, (CX, L.hero1_y), s.hero[0], "mm")
    bb("hero2", A.f_hero, (CX, L.hero2_y), s.hero[1], "mm")
    bb("hero_zh", A.f_sub_zh, (CX, L.sub_zh_y), s.hero_zh, "mm")
    ym = (L.top_spec_y0 + L.top_spec_y1) // 2
    bb("top_spec.L", A.f_top_spec, (216, ym), s.top_spec[0], "lm")
    bb("top_spec.R", A.f_top_spec, (864, ym), s.top_spec[1], "rm")
    for i, r in enumerate(A.rows):
        ry = (r["y0"] + r["y1"]) // 2
        bb(f"row{i + 1}.en", A.f_row_en, (218, ry), r["en"], "lm")
        bb(f"row{i + 1}.zh", A.f_row_zh, (864, ry), r["zh"], "rm")
    if A.badge_bbox is not None:
        out.append(("badge", A.badge_bbox))
    return out


def core_text_layer(A: CardAssets) -> Image.Image:
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for p in (A.kicker_layer, A.hero1_core, A.hero2_core, A.sub_core, A.top_spec_core, *[c for _, c in A.row_plates]):
        lay.alpha_composite(p)
    if A.badge_core_roi is not None and A.badge_roi is not None:
        lay.alpha_composite(A.badge_core_roi, A.badge_roi[:2])
    return lay


def check_safe(A: CardAssets) -> Tuple[bool, List[str]]:
    lines, ok = [], True
    for name, (x0, y0, x1, y1) in text_boxes(A):
        good = x0 >= SAFE_X0 and x1 <= SAFE_X1 and y0 >= SAFE_Y0 and y1 <= SAFE_Y1
        ok &= good
        lines.append(f"{'OK ' if good else 'BAD'} {name:<11} x={x0}..{x1} y={y0}..{y1}")
    a = core_text_layer(A).getchannel("A").point(lambda v: 255 if v > 24 else 0)
    px = a.getbbox()
    if px:
        good = px[0] >= SAFE_X0 and px[2] <= SAFE_X1 and px[1] >= SAFE_Y0 and px[3] <= SAFE_Y1
        ok &= good
        lines.append(f"{'OK ' if good else 'BAD'} 像素實測（文字核心層 alpha>24）x={px[0]}..{px[2]} y={px[1]}..{px[3]}")
    lines.append(f"整組中心 y={block_center(A.L):.1f}（目標 {TARGET_CY}）；上板 y={A.L.top_y0}..{A.L.top_y1}、下板 y={A.L.bot_y0}..{A.L.bot_y1}")
    lines.append(f"安全框 x={SAFE_X0}..{SAFE_X1} y={SAFE_Y0}..{SAFE_Y1} → {'PASS' if ok else 'FAIL'}")
    return ok, lines


def draw_safezone(frame: Image.Image, A: CardAssets, report: List[str], out: Path) -> None:
    L = A.L
    base = frame.convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    red = (255, 36, 68, 84)
    d.rectangle((0, 0, W, SAFE_Y0), fill=red)
    d.rectangle((0, SAFE_Y1, W, H), fill=red)
    d.rectangle((0, SAFE_Y0, SAFE_X0, SAFE_Y1), fill=red)
    d.rectangle((SAFE_X1, SAFE_Y0, W, SAFE_Y1), fill=red)
    d.rectangle((SAFE_X0, SAFE_Y0, SAFE_X1, SAFE_Y1), outline=(55, 255, 150, 235), width=3)
    for name, (x0, y0, x1, y1) in text_boxes(A):
        d.rectangle((x0, y0, x1, y1), outline=(255, 230, 90, 210), width=1)
    for y, lab in ((L.rail_top_cy, "燈軌"), (L.rail_bot_cy, "燈軌")):
        d.line((0, y, 40, y), fill=(120, 220, 255, 230), width=3)
    f = ImageFont.truetype(A.spec.cjk_font, 24, index=A.spec.cjk_index)
    fs = ImageFont.truetype(A.spec.cjk_font, 19, index=A.spec.cjk_index)
    d.text((CX, 110), "YouTube 頂部介面（y<288 不放字）", font=f, fill=(255, 215, 220, 250), anchor="mm")
    d.text((CX, 160), f"上板 y={L.top_y0}..{L.top_y1}　燈帶 y={L.rail_top_y0}..{L.rail_bot_y1}　下板 y={L.bot_y0}..{L.bot_y1}",
           font=fs, fill=(170, 245, 255, 250), anchor="mm")
    d.text((CX, 196), f"綠框＝文字安全區 x={SAFE_X0}..{SAFE_X1}、y={SAFE_Y0}..{SAFE_Y1}；黃框＝各文字實際邊界",
           font=fs, fill=(130, 255, 190, 250), anchor="mm")
    y = SAFE_Y1 + 40
    d.text((CX, y), "YouTube 底部介面（標題／頻道／音樂，y>1248 不放字）", font=f, fill=(255, 215, 220, 250), anchor="mm")
    y += 44
    for line in report[-3:]:
        d.text((70, y), line, font=fs, fill=(235, 245, 255, 250), anchor="lm")
        y += 30
    lbl = Image.new("RGBA", (440, 44), (0, 0, 0, 0))
    ImageDraw.Draw(lbl).text((220, 22), "右側互動按鈕列（x>888）", font=fs, fill=(255, 225, 195, 245), anchor="mm")
    ov.alpha_composite(lbl.rotate(90, expand=True), (995, 560))
    base.alpha_composite(ov)
    base.convert("RGB").save(out)


# ---------------------------------------------------------------------------
# 輸出
# ---------------------------------------------------------------------------
def render_still(spec: RenderSpec, ex: Dict, out: Path, safe_out: Optional[Path], at: Optional[float]) -> bool:
    A = CardAssets(spec)
    ok, report = check_safe(A)
    t = ex["still_at"] if at is None else at
    bg = grab_bg(spec.src, min(ex["bg_ts"] + t, max(0.0, ex["duration"] - 0.05)))
    bg.alpha_composite(render_card_overlay(A, t))
    frame = add_grain(bg, ex["grain"])
    out.parent.mkdir(parents=True, exist_ok=True)
    frame.convert("RGB").save(out)
    if safe_out:
        draw_safezone(frame, A, report, safe_out)
    print("\n".join(report))
    print(f"still → {out}（卡內 t={t:.2f}s，背景取片 {ex['bg_ts']:.2f}s）")
    return ok


def render_full(spec: RenderSpec, ex: Dict, out: Path) -> None:
    """原片（逐格、原音）＋資訊卡，一次 ffmpeg 串接。

    - 原片段：解碼後原樣送入 concat（以 CRF 18 重編碼，不改畫面內容、時長、音軌內容）
    - 卡段：背景＝原片 bg_ts 起 card_dur 秒的模糊動態片段；疊 Pillow 逐格霓虹層；黑場淡入／淡出；靜音
    """
    A = CardAssets(spec)
    ok, report = check_safe(A)
    print("\n".join(report))
    if not ok:
        raise SystemExit("安全區檢查失敗，不輸出")
    dur, cd = ex["duration"], ex["card_dur"]
    bg_ts = min(ex["bg_ts"], max(0.0, dur - cd - 0.05))
    n = int(round(cd * FPS))
    fi, fo = ex["fade_in"], ex["fade_out"]
    fc = (
        f"[1:v]{BG_FILTER},trim=duration={cd:.3f},setpts=PTS-STARTPTS,fps={FPS}[bg];"
        f"[bg][2:v]overlay=0:0:shortest=1,fade=t=in:st=0:d={fi},fade=t=out:st={cd - fo:.3f}:d={fo},"
        f"format=yuv420p,setsar=1[card];"
        f"[0:v]fps={FPS},format=yuv420p,setsar=1[film];"
        f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo[fa];"
        f"[3:a]atrim=duration={cd:.3f},aformat=sample_rates=48000:channel_layouts=stereo[ca];"
        f"[film][fa][card][ca]concat=n=2:v=1:a=1[v][a]"
    )
    cmd = [
        "nice", "-n", "10", "ffmpeg", "-v", "error", "-y",
        "-i", spec.src,
        "-ss", f"{bg_ts:.3f}", "-t", f"{cd + 0.5:.3f}", "-i", spec.src,
        "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
        "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-profile:v", "main", "-threads", "6",
        "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(out),
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for i in range(n):
        frame = render_card_overlay(A, i / FPS)
        if ex["grain"] > 0:
            frame = add_grain(frame, ex["grain"], seed=i)
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg 失敗")
    total = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)], text=True))
    print(f"成片 → {out}（{total:.2f}s ＝ 原片 {dur:.2f}s ＋ 卡 {cd:.2f}s；上限 180s）")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--still", help="輸出資訊卡樣張 PNG")
    ap.add_argument("--safezone", help="輸出安全區疊線 PNG（需搭配 --still）")
    ap.add_argument("--at", type=float, default=None, help="卡內秒數（燈效相位），預設 cfg.still_ts 或 2.0")
    ap.add_argument("--out", help="輸出整片 mp4（原片＋資訊卡）")
    ap.add_argument("--check", action="store_true", help="只跑安全區檢查")
    a = ap.parse_args()
    spec, ex = load_cfg(Path(a.config).expanduser())
    total = ex["duration"] + ex["card_dur"]
    if total > 180.0:
        raise SystemExit(f"總長 {total:.1f}s 超過 Shorts 180s 上限")
    if a.check:
        ok, rep = check_safe(CardAssets(spec))
        print("\n".join(rep))
        raise SystemExit(0 if ok else 1)
    if a.still:
        ok = render_still(spec, ex, Path(a.still), Path(a.safezone) if a.safezone else None, a.at)
        if not ok:
            raise SystemExit(1)
    if a.out:
        render_full(spec, ex, Path(a.out))
    if not (a.still or a.out):
        ap.error("需 --still、--out 或 --check 其一")


if __name__ == "__main__":
    main()
