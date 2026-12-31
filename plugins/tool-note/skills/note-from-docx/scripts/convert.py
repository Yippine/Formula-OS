#!/usr/bin/env python3
"""
note-from-docx: verbatim JSON → Markdown converter.

Takes the JSON produced by extract.py (via stdin or file) and outputs a
faithful, lossless Markdown representation.  No AI summarisation — zero
omission policy.

Rules:
  - Heading levels come directly from Word Heading styles (authoritative).
  - Bold / italic / inline-code runs are preserved.
  - Tables are rendered as Markdown tables.
  - List items respect indent level.
  - Images are rendered as ![caption](image_prefix/fig_N.ext).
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
    """Convert a list of run dicts to inline Markdown."""
    if not runs:
        return ""
    parts = []
    for run in runs:
        text   = run.get("text", "")
        bold   = run.get("bold", False)
        italic = run.get("italic", False)
        code   = run.get("code", False)

        if code:
            text = f"`{text}`"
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
    """Convert a 2-D list to a Markdown table string."""
    if not data or not data[0]:
        return ""

    # Normalise column count
    col_count = max(len(row) for row in data)
    rows = [row + [""] * (col_count - len(row)) for row in data]

    header = [str(c) for c in rows[0]]
    lines  = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(["---"] * col_count) + " |",
    ]
    for row in rows[1:]:
        lines.append("| " + " | ".join(str(c) for c in row) + " |")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main conversion
# ---------------------------------------------------------------------------

def convert(data: dict, image_prefix: str = "") -> str:
    blocks   = data.get("blocks", [])
    fallback = data.get("fallback", False)

    parts: list[str] = []

    if fallback:
        parts.append(
            "> ⚠️ 此檔案為舊格式（.doc），"
            "僅支援純文字提取，不含圖片與樣式。"
        )
        parts.append("")

    prev_type = None

    for block in blocks:
        btype = block.get("type", "")

        # ── blank ──────────────────────────────────────────────────────────
        if btype == "blank":
            if prev_type not in (None, "blank"):
                parts.append("")

        # ── heading ────────────────────────────────────────────────────────
        elif btype == "heading":
            level = max(1, min(block.get("level", 2), 6))
            text  = block.get("text", "")
            if prev_type not in (None, "blank"):
                parts.append("")
            parts.append(f"{'#' * level} {text}")
            parts.append("")

        # ── paragraph ──────────────────────────────────────────────────────
        elif btype == "paragraph":
            runs = block.get("runs", [])
            text = block.get("text", "")
            line = runs_to_markdown(runs) if runs else text
            parts.append(line)

        # ── list_item ──────────────────────────────────────────────────────
        elif btype == "list_item":
            indent    = block.get("indent", 0)
            list_type = block.get("list_type", "unordered")
            text      = block.get("text", "")
            bullet    = "-" if list_type == "unordered" else "1."
            parts.append(f"{'  ' * indent}{bullet} {text}")

        # ── table ──────────────────────────────────────────────────────────
        elif btype == "table":
            if prev_type not in (None, "blank"):
                parts.append("")
            parts.append(table_to_markdown(block.get("data", [])).replace("{IMG}", image_prefix.rstrip("/") if image_prefix else "."))
            parts.append("")

        # ── code_block ─────────────────────────────────────────────────────
        elif btype == "code_block":
            if prev_type not in (None, "blank"):
                parts.append("")
            parts.append(f"```{block.get('lang', '')}")
            parts.append(block.get("text", ""))
            parts.append("```")
            parts.append("")

        # ── image ──────────────────────────────────────────────────────────
        elif btype == "image":
            fig_index = block.get("fig_index", 1)
            ext       = block.get("ext", "png")
            caption   = block.get("caption", "") or f"Figure {fig_index}"
            fig_name  = f"fig_{fig_index}.{ext}"
            img_path  = f"{image_prefix}/{fig_name}" if image_prefix else fig_name

            if prev_type not in (None, "blank"):
                parts.append("")
            parts.append(f"![{caption}]({img_path})")
            parts.append("")

        # ── hr ─────────────────────────────────────────────────────────────
        elif btype == "hr":
            if prev_type not in (None, "blank"):
                parts.append("")
            parts.append("---")
            parts.append("")

        prev_type = btype

    # Collapse consecutive blank lines to one
    result_lines: list[str] = []
    blank_run = 0
    for line in parts:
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
    ap = cli.Parser(prog="convert.py", description="note-from-docx: extract.py JSON -> verbatim Markdown")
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
    return cli.emit(cli.OK, path=a.out, blocks=len(data.get("blocks", [])))


if __name__ == "__main__":
    sys.exit(cli.run(main))
