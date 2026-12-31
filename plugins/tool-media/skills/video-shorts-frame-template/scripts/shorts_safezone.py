"""Safe-zone inspection image, key still & contact sheet generators."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Sequence

from PIL import Image, ImageDraw, ImageFont

from shorts_assets import OverlayAssets
from shorts_common import CX, H, SAFE_TEXT_Y0, SAFE_TEXT_Y1, TEXT_X0, TEXT_X1, W


def build_safezone_overlay(frame_path: Path, out_path: Path, assets: OverlayAssets) -> None:
    """Draw YouTube Shorts unsafe zones & dynamic layout bounds over `frame_path`."""
    L = assets.L
    base = Image.open(frame_path).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    f_lbl = ImageFont.truetype(assets.spec.cjk_font, 25, index=assets.spec.cjk_index)
    f_sm = ImageFont.truetype(assets.spec.cjk_font, 19, index=assets.spec.cjk_index)

    # 1. Organic YouTube Shorts UI unsafe fills (semi-transparent crimson)
    red_org = (255, 36, 68, 78)
    d.rectangle((0, 0, W, 220), fill=red_org)
    d.rectangle((0, SAFE_TEXT_Y1, W, H), fill=red_org)
    d.rectangle((0, 220, 48, SAFE_TEXT_Y1), fill=(255, 36, 68, 60))
    d.rectangle((930, 220, W, SAFE_TEXT_Y1), fill=red_org)

    # 2. Strict Google Vertical Ad extra unsafe band (amber-orange tint)
    amb_strict = (255, 168, 24, 52)
    d.rectangle((48, 220, 930, 288), fill=amb_strict)
    d.rectangle((888, 288, 930, SAFE_TEXT_Y1), fill=amb_strict)

    # Crisp boundary lines
    d.line((0, 220, W, 220), fill=(255, 70, 95, 220), width=3)
    d.line((0, 288, W, 288), fill=(255, 195, 60, 235), width=3)
    d.line((48, 0, 48, H), fill=(255, 70, 95, 200), width=2)
    d.line((930, 0, 930, H), fill=(255, 70, 95, 220), width=3)
    d.line((888, 0, 888, H), fill=(255, 195, 60, 235), width=3)
    d.line((0, SAFE_TEXT_Y1, W, SAFE_TEXT_Y1), fill=(255, 70, 95, 235), width=3)

    # Dashed reference line at strict Ad bottom cutoff y=1248
    for x in range(0, W, 28):
        d.line((x, 1248, min(W, x + 16), 1248), fill=(255, 195, 60, 220), width=3)

    # Clear green safe text box outline (x=192..888, y=240..1480)
    d.rectangle((TEXT_X0, SAFE_TEXT_Y0, TEXT_X1, SAFE_TEXT_Y1), outline=(55, 255, 150, 230), width=3)

    # Highlight the two calm padding bands (bracket-to-rail) in translucent cyan
    top_bracket_y = L.top_y1 + 8
    bot_bracket_y = L.bot_y0 - 8
    top_pad_px = L.rail_top_y0 - top_bracket_y
    bot_pad_px = bot_bracket_y - L.rail_bot_y1
    d.rectangle((48, top_bracket_y, 930, L.rail_top_y0), fill=(40, 220, 255, 42))
    d.rectangle((48, L.rail_bot_y1, 930, bot_bracket_y), fill=(40, 220, 255, 42))

    # Dynamic coordinate annotations computed from actual layout
    d.text((CX, 95), "YouTube 頂部介面不安全區（原生 220 px）", font=f_lbl, fill=(255, 210, 215, 245), anchor="mm")
    d.text(
        (CX, 152),
        f"綠框頂線 y={SAFE_TEXT_Y0}（實測頂部元素起於 y={assets.min_text_y}，上框 y={L.top_y0}..{L.top_y1}）",
        font=f_sm,
        fill=(130, 255, 190, 245),
        anchor="mm",
    )
    if assets.badge_bbox is not None:
        bx0, by0, bx1, by1 = assets.badge_bbox
        d.rectangle((bx0, by0, bx1, by1), outline=(255, 225, 90, 230), width=2)
        d.text(
            (CX, 186),
            f"一次生成徽章邊界：x={bx0}..{bx1}、y={by0}..{by1}（完全位於安全框內且不遮主標）",
            font=f_sm,
            fill=(255, 235, 145, 245),
            anchor="mm",
        )

    d.text(
        (CX, (top_bracket_y + L.rail_top_y0) // 2),
        f"上方留白 {top_pad_px} px（框角 y={top_bracket_y} ↔ 燈軌 y={L.rail_top_y0}）",
        font=f_sm,
        fill=(175, 245, 255, 245),
        anchor="mm",
    )
    d.text(
        (CX, (L.rail_bot_y1 + bot_bracket_y) // 2),
        f"下方留白 {bot_pad_px} px（燈軌 y={L.rail_bot_y1} ↔ 框角 y={bot_bracket_y}）",
        font=f_sm,
        fill=(175, 245, 255, 245),
        anchor="mm",
    )

    legend_y = max(SAFE_TEXT_Y1 + 26, L.bot_y1 + 20)
    d.text(
        (CX, legend_y),
        f"綠框：文字安全區 x={TEXT_X0}..{TEXT_X1}、y={SAFE_TEXT_Y0}..{SAFE_TEXT_Y1}（置中避開右側 192 px）",
        font=f_sm,
        fill=(120, 255, 180, 245),
        anchor="mm",
    )
    n_rows = len(assets.rows)
    d.text(
        (CX, 1720),
        (
            f"YouTube 底部介面區（原生底部 {H - SAFE_TEXT_Y1} px，y > {SAFE_TEXT_Y1}）\n"
            f"{n_rows} 列文字止於 y={assets.max_text_y}（底框 y={L.bot_y0}..{L.bot_y1}；原片 {W}×{L.vh} @ y={L.vy}..{L.vy_end}）"
        ),
        font=f_lbl,
        fill=(255, 220, 225, 245),
        anchor="mm",
        align="center",
    )

    rail_lbl = Image.new("RGBA", (420, 50), (0, 0, 0, 0))
    ImageDraw.Draw(rail_lbl).text((210, 25), "右側互動按鈕列（192 px / x>888）", font=f_sm, fill=(255, 225, 195, 245), anchor="mm")
    rail_rot = rail_lbl.rotate(90, expand=True)
    ov.alpha_composite(rail_rot, (975, 720))

    base.alpha_composite(ov)
    base.convert("RGB").save(out_path)


def extract_still(mp4_path: Path, timestamp: float, out_path: Path) -> None:
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-ss",
        f"{timestamp:.3f}",
        "-i",
        str(mp4_path),
        "-frames:v",
        "1",
        str(out_path),
    ]
    subprocess.check_call(cmd)


def build_contact_sheet(mp4_path: Path, timestamps: Sequence[float], out_path: Path, fonts_dir: Path) -> None:
    """Extract 6 frames across time and stitch side-by-side with timestamp labels."""
    thumb_w, thumb_h = 360, 640
    pad = 14
    header_h = 46
    total_w = len(timestamps) * thumb_w + (len(timestamps) + 1) * pad
    total_h = thumb_h + header_h + pad * 2

    sheet = Image.new("RGB", (total_w, total_h), (8, 10, 20))
    d = ImageDraw.Draw(sheet)
    f_ts = ImageFont.truetype(str(fonts_dir / "ShareTechMono-Regular.ttf"), 24)

    for i, ts in enumerate(timestamps):
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            f"{ts:.3f}",
            "-i",
            str(mp4_path),
            "-frames:v",
            "1",
            "-vf",
            f"scale={thumb_w}:{thumb_h}",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ]
        raw = subprocess.check_output(cmd)
        tile = Image.frombytes("RGB", (thumb_w, thumb_h), raw)
        x = pad + i * (thumb_w + pad)
        y = header_h + pad
        sheet.paste(tile, (x, y))
        d.rectangle((x - 1, y - 1, x + thumb_w, y + thumb_h), outline=(40, 190, 230), width=1)
        d.text((x + thumb_w // 2, header_h // 2 + 4), f"t = {ts:05.2f}s", font=f_ts, fill=(185, 245, 255), anchor="mm")

    sheet.save(out_path)
