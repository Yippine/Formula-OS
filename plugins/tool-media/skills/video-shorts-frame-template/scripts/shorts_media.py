"""Video probing & audio analysis (pure stdlib + ffmpeg, 30 fps smoothed)."""

from __future__ import annotations

import json
import math
import struct
import subprocess
from pathlib import Path
from typing import List, Tuple

from shorts_common import FPS


def probe_media_info(src: Path) -> Tuple[int, int, int, float, bool]:
    """Return (width, height, nb_frames, duration_seconds, has_audio) for `src`."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=codec_type,width,height,nb_frames,duration",
        "-of",
        "json",
        str(src),
    ]
    data = json.loads(subprocess.check_output(cmd, text=True))
    streams = data.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if v_stream is None:
        raise RuntimeError(f"No video stream found in {src}")
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    width = int(v_stream["width"])
    height = int(v_stream["height"])
    duration = float(v_stream.get("duration") or data.get("format", {}).get("duration") or 0.0)
    nb_frames = int(v_stream.get("nb_frames") or round(duration * FPS))
    return width, height, nb_frames, duration, has_audio


def extract_audio_envelopes(src: Path, n_frames: int, has_audio: bool) -> List[Tuple[float, float, float]]:
    """Extract per-frame smoothed (rms_norm, bass_norm, hi_norm) in [0..1].

    Uses exponential attack/release damping (tau_attack=0.09s, tau_release=0.28s)
    so animation pulses smoothly with nightclub beats without strobing > 3 Hz.
    """
    if not has_audio:
        return [(0.45, 0.35, 0.40) for _ in range(n_frames)]

    sr = 24000
    spf = sr // FPS  # 800 samples per 30fps frame
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(src),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(sr),
        "-f",
        "s16le",
        "-",
    ]
    raw = subprocess.check_output(cmd)
    samples = struct.unpack(f"<{len(raw) // 2}h", raw)

    # 1-pole low-pass @ 175 Hz for bass kick, plus high-pass difference for mid/hi energy
    alpha_lp = 2.0 * math.pi * 175.0 / sr
    lp = 0.0
    raw_rms: List[float] = []
    raw_bass: List[float] = []
    raw_hi: List[float] = []

    for f in range(n_frames):
        s0 = f * spf
        chunk = samples[s0 : s0 + spf]
        if not chunk:
            raw_rms.append(0.0)
            raw_bass.append(0.0)
            raw_hi.append(0.0)
            continue
        s2 = 0.0
        b2 = 0.0
        h2 = 0.0
        for x in chunk:
            xf = x / 32768.0
            lp += alpha_lp * (xf - lp)
            hi = xf - lp
            s2 += xf * xf
            b2 += lp * lp
            h2 += hi * hi
        n = len(chunk)
        raw_rms.append(math.sqrt(s2 / n))
        raw_bass.append(math.sqrt(b2 / n))
        raw_hi.append(math.sqrt(h2 / n))

    def p96(arr: List[float]) -> float:
        s = sorted(arr)
        return max(1e-5, s[min(len(s) - 1, int(len(s) * 0.96))])

    n_rms = [min(1.15, v / p96(raw_rms)) for v in raw_rms]
    n_bass = [min(1.15, v / p96(raw_bass)) for v in raw_bass]
    n_hi = [min(1.15, v / p96(raw_hi)) for v in raw_hi]

    dt = 1.0 / FPS
    k_att = 1.0 - math.exp(-dt / 0.09)
    k_rel = 1.0 - math.exp(-dt / 0.28)

    env: List[Tuple[float, float, float]] = []
    er = eb = eh = 0.0
    for r, b, h in zip(n_rms, n_bass, n_hi):
        er += (k_att if r > er else k_rel) * (r - er)
        eb += (k_att if b > eb else k_rel) * (b - eb)
        eh += (k_att if h > eh else k_rel) * (h - eh)
        env.append(
            (
                min(1.0, er ** 0.72),
                min(1.0, eb ** 0.70),
                min(1.0, eh ** 0.75),
            )
        )
    return env
