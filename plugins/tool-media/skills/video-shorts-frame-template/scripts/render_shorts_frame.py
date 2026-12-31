#!/usr/bin/env python3
"""Parameterized, layout-adaptive Cyberpunk Night-City HUD Shorts renderer.

Reads a JSON config (--config X.json), computes an adaptive 1080x1920 vertical
layout based on the active middle film height (exact pixel-identical v3 layout
for 453 px letterboxed 001; full-frame uncropped 608 px adaptive layout for
16:9 films 002-022), optionally renders an animated neon corner badge (e.g.
ONE SHOT / 一次生成), syncs all LED light bars and neon glows to the film's
audio envelope, and exports into --out-dir:
  - <out_name>.mp4
  - frame.png
  - frame-safezone.png
  - contact.png  (6 frames across time side-by-side)
"""

from __future__ import annotations

import argparse
from pathlib import Path

from shorts_config import load_spec
from shorts_export import render_full_video, render_preview


def main() -> None:
    ap = argparse.ArgumentParser(description="Render parameterized animated cyberpunk Shorts frame.")
    ap.add_argument("--config", required=True, help="Path to JSON film configuration file.")
    ap.add_argument("--out-dir", default=".", help="Output directory for mp4 and inspection stills.")
    ap.add_argument("--preview", action="store_true", help="Render 1 preview frame + safezone check only.")
    ap.add_argument("--ts", type=float, default=None, help="Timestamp (s) override for --preview.")
    args = ap.parse_args()

    spec, n_frames, duration, has_audio = load_spec(Path(args.config))
    out_dir = Path(args.out_dir).expanduser().resolve()

    if args.preview:
        render_preview(spec, n_frames, duration, has_audio, out_dir, args.ts)
    else:
        render_full_video(spec, n_frames, duration, has_audio, out_dir)


if __name__ == "__main__":
    main()
