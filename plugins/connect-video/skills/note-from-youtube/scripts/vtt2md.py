#!/usr/bin/env python3
"""vtt2md.py — WebVTT/SRT -> verbatim markdown transcript (zero LLM, deterministic).

Rules: strip header/NOTE/cue ids/timestamps/inline tags; entities unescaped;
collapse ONLY consecutive duplicate lines (rolling-caption overlap). Lines that
repeat non-adjacently are legitimate speech and are kept.
Usage: vtt2md.py <in.vtt|in.srt> [out.md] [--stamps] [--source-url U] [--video-id I]
  --stamps  prefix a [mm:ss] marker at the first line of every 60s block.
  -o/--out PATH (= out.md, atomic write), --json (one-line JSON result on stdout, needs out).
  exit: 0 ok | 2 usage | 5 input not found | 1 unexpected
"""
import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cli_common as cli  # noqa: E402  Law 22 shared shell (same dir)

TS = re.compile(r"^\s*(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{3})\s*-->")
TAG = re.compile(r"<[^>]*>")


def parse(text):
    """-> list of (start_seconds, line) in file order, cue text lines only."""
    out, in_cue, start, skip = [], False, 0.0, False
    for raw in text.replace("\r\n", "\n").lstrip("﻿").split("\n"):
        m = TS.match(raw)
        if m:
            h, mi, s, _ = m.groups()
            start = int(h or 0) * 3600 + int(mi) * 60 + int(s)
            in_cue, skip = True, False
            continue
        if not raw.strip():
            in_cue, skip = False, False
            continue
        if not in_cue:
            continue  # WEBVTT header / NOTE / STYLE / cue id / srt index
        line = html.unescape(TAG.sub("", raw)).strip()
        if line:
            out.append((start, line))
    return out


def collapse(items):
    """Drop a line only when identical to the immediately preceding emitted line."""
    res, prev = [], None
    for t, line in items:
        if line == prev:
            continue
        res.append((t, line))
        prev = line
    return res


def render(items, stamps=False, source_url=None, video_id=None):
    lines = []
    if source_url or video_id:
        lines += [f"<!-- source: {source_url or ''} | video_id: {video_id or ''} -->", ""]
    block = -1
    for t, line in items:
        if stamps and int(t // 60) != block:
            block = int(t // 60)
            lines.append(f"[{int(t) // 60:02d}:{int(t) % 60:02d}] {line}")
        else:
            lines.append(line)
    return "\n".join(lines).rstrip() + "\n"


def main(argv):
    ap = cli.Parser(prog="vtt2md.py", description="WebVTT/SRT -> verbatim markdown transcript")
    ap.add_argument("src", metavar="in.vtt|in.srt")
    ap.add_argument("out_pos", nargs="?", metavar="out.md", help="output file (default: stdout)")
    ap.add_argument("--stamps", action="store_true", help="prefix a [mm:ss] marker at the first line of every 60s block")
    ap.add_argument("--source-url")
    ap.add_argument("--video-id")
    cli.add_out_args(ap)
    a = ap.parse_args(argv)
    out = a.out or a.out_pos
    rc = cli.need_out(a, out)
    if rc is not None:
        return rc
    if not os.path.exists(a.src):
        return cli.fail(cli.NOT_FOUND, f"file not found: {a.src}")
    with open(a.src, encoding="utf-8") as f:
        items = collapse(parse(f.read()))
    md = render(items, a.stamps, a.source_url, a.video_id)
    cli.write_stream(a, md, out)
    return cli.emit(cli.OK, path=out, lines=len(items))


if __name__ == "__main__":
    sys.exit(cli.run(main))
