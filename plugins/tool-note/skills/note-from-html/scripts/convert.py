#!/usr/bin/env python3
"""
note-from-html: convert extract.py JSON into verbatim Markdown.
Deterministic conversion — no AI rewriting, no summarization.

Usage:
    python3 extract.py page.html | python3 convert.py -
    unified: convert.py <json> -o OUT [--image-prefix P]  (prefix accepted, ignored)
    add: -o/--out PATH (atomic file instead of stdout), --json (one-line JSON result on stdout, needs --out)
    exit: 0 ok | 2 bad JSON/extractor error | 5 input not found | 1 unexpected
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cli_common as cli  # noqa: E402  Law 22 shared shell (same dir)


def esc(cell):
    return cell.replace("|", "\\|").replace("\n", "<br>")


def render_table(rows):
    width = max((len(r) for r in rows), default=1)
    lines = []
    header = rows[0] + [""] * (width - len(rows[0]))
    lines.append("| " + " | ".join(esc(c) for c in header) + " |")
    lines.append("|" + " --- |" * width)
    for r in rows[1:]:
        r = r + [""] * (width - len(r))
        lines.append("| " + " | ".join(esc(c) for c in r) + " |")
    return "\n".join(lines)


def render_blocks(blocks):
    out = []
    for b in blocks:
        t = b["type"]
        if t == "heading":
            out.append("#" * b["level"] + " " + b["text"])
        elif t == "para":
            out.append(b["text"])
        elif t == "li":
            marker = "1." if b.get("ordered") else "-"
            out.append("  " * b.get("depth", 0) + f"{marker} {b['text']}")
        elif t == "table":
            out.append(render_table(b["rows"]))
        elif t == "pre":
            out.append("```\n" + b["text"] + "\n```")
        elif t == "blockquote":
            out.append("> " + b["text"].replace("\n", "\n> "))
        elif t == "hr":
            out.append("---")
        out.append("")

    # collapse blank lines between consecutive list items (tight lists)
    def is_li(s):
        return s.lstrip().startswith(("- ", "1. "))

    lines = []
    for i, chunk in enumerate(out):
        if chunk == "" and i > 0 and i + 1 < len(out) and is_li(out[i - 1]) and is_li(out[i + 1]):
            continue
        lines.append(chunk)
    return lines


def main(argv):
    ap = cli.Parser(prog="convert.py", description="note-from-html: extract.py JSON -> verbatim Markdown")
    ap.add_argument("input", nargs="?", default="-", metavar="extracted.json", help="JSON file, or - for stdin")
    ap.add_argument("--image-prefix", default="", help="統一介面相容旗標（html 孿生不落圖，忽略）")
    cli.add_out_args(ap)
    a = ap.parse_args(argv)
    rc = cli.need_out(a)
    if rc is not None:
        return rc
    if a.input != "-" and not os.path.exists(a.input):
        return cli.fail(cli.NOT_FOUND, f"Error: file not found: {a.input}")
    try:
        data = json.load(sys.stdin if a.input == "-" else open(a.input))
    except json.JSONDecodeError as e:
        return cli.fail(cli.USAGE, f"Error: invalid JSON — {e}")
    if "error" in data:
        return cli.fail(cli.USAGE, f"Error from extractor: {data['error']}")

    lines = render_blocks(data["blocks"])

    cli.write_stream(a, "\n".join(lines).rstrip() + "\n")
    if a.out and not os.path.isfile(a.out):
        return cli.fail(cli.INTERNAL, f"Error: output not written: {a.out}")
    return cli.emit(cli.OK, path=a.out, blocks=len(data["blocks"]))


if __name__ == "__main__":
    sys.exit(cli.run(main))
