#!/usr/bin/env python3
"""
note-from-pptx: verbatim JSON → Markdown converter.

Takes the JSON produced by extract.py (via stdin or file) and outputs a
faithful, lossless Markdown representation.  No AI summarisation — zero
omission policy.

Rules:
  - Each slide is preceded by <!-- Slide N --> anchor.
  - Slide title → ## Title
  - Bullet points respect indent level (nested lists).
  - Bold / italic runs are preserved.
  - Tables are rendered as Markdown tables.
  - Speaker notes → > [講者備忘錄] blockquote.
  - Images → ![caption](image_prefix/slide_N_fig_M.ext).
  - Image-only slides get a placeholder note.
  - Consecutive blank lines are collapsed to one.

Usage:
    python3 convert.py <extracted.json> -o OUT [--image-prefix P]   # unified (preferred)
    python3 convert.py <extracted.json>                  # stdout
    python3 convert.py <extracted.json> <image-prefix>   # legacy positional prefix (a *.md value = output file, warns)
    extract.py ... | python3 convert.py -                # pipe
    extract.py ... | python3 convert.py - <image-prefix> # pipe + prefix
    add: -o/--out PATH (atomic file instead of stdout), --json (one-line JSON result on stdout, needs --out)
    exit: 0 ok | 2 bad JSON/extractor error | 5 input not found | 1 unexpected
"""

import os
import sys
import json
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cli_common as cli  # noqa: E402  Law 22 shared shell (same dir)


# ---------------------------------------------------------------------------
# Inline run rendering
# ---------------------------------------------------------------------------

def runs_to_markdown(runs: list) -> str:
    if not runs:
        return ""
    parts = []
    for run in runs:
        text   = run.get("text", "")
        bold   = run.get("bold", False)
        italic = run.get("italic", False)

        if bold and italic:
            text = f"***{text}***"
        elif bold:
            text = f"**{text}**"
        elif italic:
            text = f"*{text}*"

        parts.append(text)
    return "".join(parts)


# ---------------------------------------------------------------------------
# Table rendering
# ---------------------------------------------------------------------------

def table_to_markdown(data: list) -> str:
    if not data or not data[0]:
        return ""

    col_count = max(len(row) for row in data)
    rows = [row + [""] * (col_count - len(row)) for row in data]

    header = [str(c) for c in rows[0]]
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(["---"] * col_count) + " |",
    ]
    for row in rows[1:]:
        lines.append("| " + " | ".join(str(c) for c in row) + " |")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Slide rendering
# ---------------------------------------------------------------------------

def render_slide(slide: dict, image_prefix: str = "") -> list[str]:
    """Render a single slide to a list of Markdown lines."""
    parts: list[str] = []
    number  = slide.get("number", 1)
    blocks  = slide.get("blocks", [])
    notes   = slide.get("notes", "")
    quality = slide.get("quality", "rich")

    # Slide anchor
    parts.append(f"<!-- Slide {number} -->")
    parts.append("")

    if quality == "image-only" and not blocks:
        parts.append(f"> ⚠️ 此投影片為純圖片，無可提取的文字內容。")
        parts.append("")
    else:
        prev_type = None

        for block in blocks:
            btype = block.get("type", "")

            # ── title ──────────────────────────────────────────────────────
            if btype == "title":
                text = block.get("text", "")
                if prev_type not in (None, "blank"):
                    parts.append("")
                parts.append(f"## {text}")
                parts.append("")

            # ── list_item (bullet) ─────────────────────────────────────────
            elif btype == "list_item":
                indent = block.get("indent", 0)
                runs   = block.get("runs", [])
                text   = block.get("text", "")
                line   = runs_to_markdown(runs) if runs else text
                parts.append(f"{'  ' * indent}- {line}")

            # ── paragraph ──────────────────────────────────────────────────
            elif btype == "paragraph":
                runs = block.get("runs", [])
                text = block.get("text", "")
                line = runs_to_markdown(runs) if runs else text
                parts.append(line)

            # ── table ──────────────────────────────────────────────────────
            elif btype == "table":
                if prev_type not in (None, "blank"):
                    parts.append("")
                parts.append(table_to_markdown(block.get("data", [])))
                parts.append("")

            # ── image ──────────────────────────────────────────────────────
            elif btype == "image":
                fig_name = block.get("name", "")
                caption  = block.get("caption", "") or f"Figure {block.get('fig_index', 1)}"
                img_path = f"{image_prefix}/{fig_name}" if image_prefix else fig_name
                if prev_type not in (None, "blank"):
                    parts.append("")
                parts.append(f"![{caption}]({img_path})")
                parts.append("")

            prev_type = btype

    # Speaker notes
    if notes and notes.strip():
        parts.append("")
        for line in notes.strip().splitlines():
            parts.append(f"> {line}")
        parts.append("")

    return parts


# ---------------------------------------------------------------------------
# Main conversion
# ---------------------------------------------------------------------------

def convert(data: dict, image_prefix: str = "") -> str:
    slides = data.get("slides", [])
    stats  = data.get("stats", {})
    meta   = data.get("metadata", {})

    all_parts: list[str] = []

    for i, slide in enumerate(slides):
        if i > 0:
            all_parts.append("")
            all_parts.append("---")
            all_parts.append("")
        slide_lines = render_slide(slide, image_prefix)
        all_parts.extend(slide_lines)

    # Collapse consecutive blank lines to one
    result_lines: list[str] = []
    blank_run = 0
    for line in all_parts:
        if line == "":
            blank_run += 1
            if blank_run == 1:
                result_lines.append(line)
        else:
            blank_run = 0
            result_lines.append(line)

    return "\n".join(result_lines).strip()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main(argv):
    ap = cli.Parser(prog="convert.py", description="note-from-pptx: extract.py JSON -> verbatim Markdown")
    ap.add_argument("input", nargs="?", default="-", metavar="extracted.json", help="JSON file, or - for stdin (default)")
    ap.add_argument("prefix", nargs="?", default="", metavar="image-prefix", help="legacy positional；以 .md 結尾視為輸出檔")
    ap.add_argument("--image-prefix", default="", help="圖片連結前綴（統一介面）")
    cli.add_out_args(ap)
    a = ap.parse_args(argv)
    if a.prefix.endswith(".md"):
        sys.stderr.write("WARN: 第二位置參數以 .md 結尾，視為輸出檔；請改用 -o/--out\n")
        a.out = a.out or a.prefix
        a.prefix = ""
    a.prefix = a.image_prefix or a.prefix
    rc = cli.need_out(a)
    if rc is not None:
        return rc

    if a.input == "-":
        raw = sys.stdin.read()
    else:
        json_path = Path(a.input)
        if not json_path.exists():
            return cli.fail(cli.NOT_FOUND, f"Error: file not found: {json_path}")
        raw = json_path.read_text(encoding="utf-8")

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        return cli.fail(cli.USAGE, f"Error: invalid JSON — {e}")

    if "error" in data:
        return cli.fail(cli.USAGE, f"Error from extractor: {data['error']}")

    cli.write_stream(a, convert(data, a.prefix) + "\n")
    if a.out and not os.path.isfile(a.out):
        return cli.fail(cli.INTERNAL, f"Error: output not written: {a.out}")
    return cli.emit(cli.OK, path=a.out, slides=len(data.get("slides", [])))


if __name__ == "__main__":
    sys.exit(cli.run(main))
