#!/usr/bin/env python3
"""video-rough-cut Step 4: apply human-reviewed cut list CSV -> render via ffmpeg.

Usage: render.py <raw_media> <cutlist.csv> <out_media>
Rows with keep=1 are vetoed (segment stays). Remaining rows are removed from the timeline.
"""
import csv
import subprocess
import sys


def main():
    media, csv_path, out = sys.argv[1:4]
    cuts = []
    with open(csv_path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row.get("keep", "").strip():
                continue
            cuts.append((float(row["start"]), float(row["end"])))
    cuts.sort()
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration", "-of", "csv=p=0", media]).strip())
    # complement of cuts = keep intervals
    keeps, cursor = [], 0.0
    for a, b in cuts:
        if a > cursor:
            keeps.append((cursor, a))
        cursor = max(cursor, b)
    if cursor < dur:
        keeps.append((cursor, dur))
    sel = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in keeps)
    subprocess.run(["ffmpeg", "-y", "-i", media,
                    "-vf", f"select='{sel}',setpts=N/FRAME_RATE/TB",
                    "-af", f"aselect='{sel}',asetpts=N/SR/TB", out], check=True)
    kept = sum(b - a for a, b in keeps)
    print(f"[render] cuts={len(cuts)} kept={kept:.1f}s/{dur:.1f}s -> {out}")


def _resgate_main(fn, *a):
    """ResourceAdmissionLaw：重運算入口取全機資源租約（紅燈排隊、黃燈降併發；已在租約內則直通）。"""
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from resgate_client import lease
    with lease("ffmpeg", mem="2G", cpu=4):
        return fn(*a)


if __name__ == "__main__":
    _resgate_main(main)