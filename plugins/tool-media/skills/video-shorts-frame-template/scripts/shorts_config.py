"""Config loader & ffmpeg background filter builder."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional, Tuple

from shorts_common import DEFAULT_CJK_BOLD_PATH, DEFAULT_CJK_TC_INDEX, DEFAULT_FONTS_DIR, W
from shorts_layout import RenderSpec, compute_layout, parse_crop
from shorts_media import probe_media_info


def resolve_src_path(raw_src: str, config_path: Path) -> Path:
    p = Path(raw_src).expanduser()
    if p.is_absolute():
        return p
    if p.exists():
        return p.resolve()
    rel_cfg = (config_path.resolve().parent / p)
    if rel_cfg.exists():
        return rel_cfg.resolve()
    return p.resolve()


def load_spec(config_path: Path) -> Tuple[RenderSpec, int, float, bool]:
    """Load JSON config, probe source film, and compute the adaptive RenderSpec."""
    cfg = json.loads(config_path.read_text(encoding="utf-8"))

    src_path = resolve_src_path(cfg["src"], config_path)
    src_w, src_h, n_frames, duration, has_audio = probe_media_info(src_path)

    crop_str: Optional[str] = cfg.get("crop") or None
    parsed_crop = parse_crop(crop_str)
    if parsed_crop is not None:
        cw, ch, _, _ = parsed_crop
    else:
        cw, ch = src_w, src_h
    vh = int(round(W * ch / float(cw)))

    hero_raw = cfg["hero"]
    if not isinstance(hero_raw, list) or len(hero_raw) != 2:
        raise ValueError("Config 'hero' must be a 2-element list of strings.")
    top_spec_raw = cfg["top_spec"]
    if not isinstance(top_spec_raw, list) or len(top_spec_raw) != 2:
        raise ValueError("Config 'top_spec' must be a 2-element list of strings.")

    rows_raw = cfg.get("bottom_rows", [])
    bottom_rows = tuple((str(r[0]), str(r[1])) for r in rows_raw)

    badge_raw = cfg.get("badge")
    badge: Optional[Tuple[str, str]] = None
    if badge_raw:
        badge = (str(badge_raw["en"]), str(badge_raw["zh"]))

    layout = compute_layout(vh=vh, n_rows=len(bottom_rows), has_badge=(badge is not None))

    still_ts = float(cfg["still_ts"]) if cfg.get("still_ts") is not None else None
    contact_raw = cfg.get("contact_ts")
    contact_ts = tuple(float(x) for x in contact_raw) if contact_raw else None

    fonts_dir = Path(cfg["fonts_dir"]).expanduser().resolve() if cfg.get("fonts_dir") else DEFAULT_FONTS_DIR
    cjk_font = str(cfg.get("cjk_font") or DEFAULT_CJK_BOLD_PATH)
    cjk_index = int(cfg.get("cjk_index", DEFAULT_CJK_TC_INDEX))

    spec = RenderSpec(
        src=str(src_path),
        out_name=str(cfg["out_name"]),
        crop=crop_str,
        kicker=str(cfg.get("kicker", "A I   B R A I N")),
        hero=(str(hero_raw[0]), str(hero_raw[1])),
        hero_zh=str(cfg["hero_zh"]),
        top_spec=(str(top_spec_raw[0]), str(top_spec_raw[1])),
        bottom_rows=bottom_rows,
        badge=badge,
        still_ts=still_ts,
        contact_ts=contact_ts,
        fonts_dir=str(fonts_dir),
        cjk_font=cjk_font,
        cjk_index=cjk_index,
        layout=layout,
    )
    return spec, n_frames, duration, has_audio


def build_bg_filter(spec: RenderSpec) -> str:
    """Build ffmpeg filter chain that prepares blurred bg + untouched active middle film."""
    L = spec.layout
    src_chain = f"[0:v]crop={spec.crop},split[a][b]" if spec.crop else "[0:v]split[a][b]"
    return (
        f"{src_chain};"
        f"[a]scale=-2:1920,crop=1080:1920,boxblur=28:2,eq=brightness=-0.22:saturation=1.18[bg];"
        f"[b]scale=1080:{L.vh}[fg];"
        f"[bg][fg]overlay=0:{L.vy}"
    )


def default_contact_timestamps(duration: float, count: int = 6) -> List[float]:
    hi = max(0.1, duration - 0.1)
    return [round(min(hi, max(0.1, duration * (i + 0.5) / count)), 2) for i in range(count)]
