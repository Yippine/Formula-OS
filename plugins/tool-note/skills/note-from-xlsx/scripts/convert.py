#!/usr/bin/env python3
"""
note-from-xlsx: convert extract.py JSON into verbatim Markdown.
Deterministic conversion — no AI rewriting, no summarization.

Usage:
    python3 extract.py file.xlsx | python3 convert.py -
    unified: convert.py <json> -o OUT [--image-prefix P]  (legacy 2nd positional accepted; *.md = output file, warns)
    add: -o/--out PATH (atomic file instead of stdout), --json (one-line JSON result on stdout, needs --out)
    exit: 0 ok | 2 bad JSON/extractor error | 5 input not found | 1 unexpected
"""
import os
import re
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cli_common as cli  # noqa: E402  Law 22 shared shell (same dir)


def esc(cell):
    """Escape markdown-table-breaking characters inside a cell."""
    return cell.replace("|", "\\|").replace("\n", "<br>")


def fill_merged(rows, merged):
    """合併儲存格：openpyxl 只在左上格留值；此處把該值複製到範圍內其餘空格，使表頭與欄位對齊（原範圍仍列於維度行）。"""
    rows = [list(r) for r in rows]
    for rng in merged:
        m = re.fullmatch(r"([A-Z]+)(\d+):([A-Z]+)(\d+)", rng)
        if not m:
            continue
        c1, r1, c2, r2 = _col(m.group(1)), int(m.group(2)), _col(m.group(3)), int(m.group(4))
        if r1 > len(rows) or c1 > len(rows[r1 - 1]):
            continue
        val = rows[r1 - 1][c1 - 1]
        if val == "":
            continue
        for r in range(r1, min(r2, len(rows)) + 1):
            row = rows[r - 1]
            row.extend([""] * (c2 - len(row)))
            for c in range(c1, c2 + 1):
                if row[c - 1] == "":
                    row[c - 1] = val
    return rows


def _col(letters):
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n


def render_table(rows, cols):
    """Render a grid as a markdown table. First row is treated as header verbatim."""
    if not rows:
        return "（空工作表）"

    width = max(cols, 1)
    lines = []
    header = rows[0] + [""] * (width - len(rows[0]))
    lines.append("| " + " | ".join(esc(c) for c in header) + " |")
    lines.append("|" + " --- |" * width)
    for r in rows[1:]:
        r = r + [""] * (width - len(r))
        lines.append("| " + " | ".join(esc(c) for c in r) + " |")
    return "\n".join(lines)


def main(argv):
    ap = cli.Parser(prog="convert.py", description="note-from-xlsx: extract.py JSON -> verbatim Markdown")
    ap.add_argument("input", nargs="?", default="-", metavar="extracted.json", help="JSON file, or - for stdin")
    ap.add_argument("prefix", nargs="?", default="", metavar="image-prefix", help="legacy positional（xlsx 無圖，僅相容；以 .md 結尾視為輸出檔）")
    ap.add_argument("--image-prefix", default="", help="統一介面相容旗標（xlsx 無圖，忽略）")
    cli.add_out_args(ap)
    a = ap.parse_args(argv)
    if a.prefix.endswith(".md"):
        sys.stderr.write("WARN: 第二位置參數以 .md 結尾，視為輸出檔；請改用 -o/--out\n")
        a.out = a.out or a.prefix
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

    meta = data["metadata"]
    out = []

    for sheet in data["sheets"]:
        out.append(f"<!-- Sheet: {sheet['name']} -->")
        hid = sheet.get("hidden")
        out.append(f"## {sheet['name']}" + ("（隱藏工作表）" if hid else ""))
        dims = f"> {sheet['total_rows']} 列 × {sheet['cols']} 欄"
        if hid:
            dims += f"  |  狀態：{sheet.get('sheet_state', 'hidden')}"
        if sheet["merged"]:
            dims += f"  |  合併儲存格（{len(sheet['merged'])} 處）：{', '.join(sheet['merged'])}"
        out.append(dims)
        out.append("")
        out.append(render_table(fill_merged(sheet["rows"], sheet["merged"]), sheet["cols"]))
        if sheet["truncated"]:
            shown = len(sheet["rows"])
            out.append("")
            out.append(f"<!-- Truncated: {shown} of {sheet['total_rows']} rows -->")
            out.append(f"> ⚠️ 資料已截斷：顯示 {shown} / {sheet['total_rows']} 列（--max-rows 選用截斷；完整資料見 resources 原始檔）")
        out.append("")

    cli.write_stream(a, "\n".join(out).rstrip() + "\n")
    if a.out and not os.path.isfile(a.out):
        return cli.fail(cli.INTERNAL, f"Error: output not written: {a.out}")
    return cli.emit(cli.OK, path=a.out, sheets=len(data["sheets"]))


if __name__ == "__main__":
    sys.exit(cli.run(main))
