"""Main pipelines: single-frame preview OR full 30fps animated render."""

from __future__ import annotations

import multiprocessing as mp
import os
import subprocess
import time
from pathlib import Path
from typing import Optional

from PIL import Image

import shorts_frame
from shorts_assets import OverlayAssets
from shorts_common import FPS, H, W
from shorts_config import build_bg_filter, default_contact_timestamps
from shorts_layout import RenderSpec
from shorts_media import extract_audio_envelopes
from shorts_safezone import build_contact_sheet, build_safezone_overlay, extract_still


def render_preview(
    spec: RenderSpec,
    n_frames: int,
    duration: float,
    has_audio: bool,
    out_dir: Path,
    ts_override: Optional[float],
) -> None:
    """Fast 1-frame composite preview to check layout & safezone before full render."""
    out_dir.mkdir(parents=True, exist_ok=True)
    out_frame = out_dir / "frame.png"
    out_safe = out_dir / "frame-safezone.png"

    ts = ts_override if ts_override is not None else (spec.still_ts if spec.still_ts is not None else round(duration * 0.7, 2))
    ts = max(0.0, min(max(0.0, duration - 1.0 / FPS), ts))

    env = extract_audio_envelopes(Path(spec.src), n_frames, has_audio)
    f_idx = max(0, min(n_frames - 1, int(round(ts * FPS))))
    shorts_frame._init_worker(spec)
    assets = shorts_frame._ASSETS
    assert assets is not None
    ov = shorts_frame.render_overlay_frame(f_idx, *env[f_idx])

    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-ss",
        f"{ts:.3f}",
        "-i",
        spec.src,
        "-filter_complex",
        build_bg_filter(spec),
        "-frames:v",
        "1",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ]
    raw = subprocess.check_output(cmd)
    bg = Image.frombytes("RGB", (W, H), raw).convert("RGBA")
    bg.alpha_composite(ov)
    bg.convert("RGB").save(out_frame)
    build_safezone_overlay(out_frame, out_safe, assets)
    print(f"Preview saved: {out_frame} & {out_safe} (frame {f_idx}, t={ts:.2f}s, vh={spec.layout.vh})")


def render_full_video(
    spec: RenderSpec,
    n_frames: int,
    duration: float,
    has_audio: bool,
    out_dir: Path,
) -> None:
    t0 = time.time()
    out_dir.mkdir(parents=True, exist_ok=True)
    mp4_name = spec.out_name if spec.out_name.endswith(".mp4") else f"{spec.out_name}.mp4"
    out_mp4 = out_dir / mp4_name
    out_frame = out_dir / "frame.png"
    out_safe = out_dir / "frame-safezone.png"
    out_contact = out_dir / "contact.png"

    L = spec.layout
    print(
        f"Source: {spec.src} ({n_frames} frames, {duration:.3f}s @ {FPS} fps, "
        f"film={W}x{L.vh} @ y={L.vy}..{L.vy_end}, badge={'ON' if spec.badge else 'OFF'})"
    )

    env = extract_audio_envelopes(Path(spec.src), n_frames, has_audio)
    print(f"Extracted {FPS}fps audio envelope ({len(env)} frames).")

    filter_complex = f"{build_bg_filter(spec)}[v1];[v1][1:v]overlay=0:0:shortest=1,format=yuv420p[v]"
    ffmpeg_cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-i",
        spec.src,
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgba",
        "-s",
        f"{W}x{H}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-filter_complex",
        filter_complex,
        "-map",
        "[v]",
    ]
    if has_audio:
        ffmpeg_cmd.extend(["-map", "0:a", "-c:a", "copy"])
    ffmpeg_cmd.extend(
        [
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-preset",
            "medium",
            "-r",
            str(FPS),
            "-movflags",
            "+faststart",
            str(out_mp4),
        ]
    )

    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    tasks = [(i, env[i][0], env[i][1], env[i][2]) for i in range(n_frames)]
    n_workers = min(12, max(2, (os.cpu_count() or 4) - 2))
    print(f"Rendering {n_frames} animated RGBA frames with {n_workers} workers...")

    with mp.Pool(processes=n_workers, initializer=shorts_frame._init_worker, initargs=(spec,)) as pool:
        for idx, frame_bytes in enumerate(pool.imap(shorts_frame._worker_render_bytes, tasks, chunksize=4)):
            proc.stdin.write(frame_bytes)
            if (idx + 1) % 90 == 0 or idx + 1 == n_frames:
                print(f"  piped {idx + 1}/{n_frames} frames ({time.time() - t0:.1f}s)")

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg exited with code {ret}")
    print(f"Rendered video: {out_mp4} in {time.time() - t0:.1f}s")

    # Export key still, dynamic safezone check, and 6-frame contact sheet
    still_ts = spec.still_ts if spec.still_ts is not None else round(duration * 0.7, 2)
    still_ts = max(0.0, min(max(0.0, duration - 1.0 / FPS), still_ts))
    contact_ts = list(spec.contact_ts) if spec.contact_ts else default_contact_timestamps(duration, 6)

    assets = OverlayAssets(spec)
    extract_still(out_mp4, still_ts, out_frame)
    build_safezone_overlay(out_frame, out_safe, assets)
    build_contact_sheet(out_mp4, contact_ts, out_contact, Path(spec.fonts_dir))
    print(f"Saved stills: {out_frame.name}, {out_safe.name}, {out_contact.name}")
