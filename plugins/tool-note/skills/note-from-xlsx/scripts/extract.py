#!/usr/bin/env python3
"""
note-from-xlsx: extract structured content from .xlsx / .xlsm / .csv files.
Outputs JSON consumed by convert.py.

Usage:
    python3 extract.py <xlsx-path>                  # ALL rows, ALL sheets (hidden included, marked)
    python3 extract.py <xlsx-path> --max-rows N     # opt-in cap (digest layer only); convert.py prints a truncation marker
    add: -o/--out PATH (atomic file instead of stdout), --json (one-line JSON result on stdout, needs --out)
    exit: 0 ok | 2 usage/unsupported ext | 5 input not found | 1 unexpected
"""
import os
import sys
import json
import csv
from datetime import datetime, date, time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cli_common as cli  # noqa: E402  Law 22 shared shell (same dir)



def cell_str(v):
    """Normalize a cell value to a display string (verbatim, no interpretation)."""
    if v is None:
        return ""
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else str(v)
    if isinstance(v, datetime):
        if v.hour == 0 and v.minute == 0 and v.second == 0:
            return v.strftime("%Y-%m-%d")
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, (date, time)):
        return v.isoformat()
    return str(v)


def trim_grid(rows):
    """Drop trailing empty rows and trailing empty columns (leading/inner kept)."""
    while rows and all(c == "" for c in rows[-1]):
        rows.pop()
    max_col = 0
    for r in rows:
        for i, c in enumerate(r):
            if c != "":
                max_col = max(max_col, i + 1)
    return [r[:max_col] for r in rows]


def extract_xlsx(path, max_rows):
    from openpyxl import load_workbook

    wb = load_workbook(path, data_only=True)
    wbf = load_workbook(path)  # 公式文字：無快取值（未經 Excel 存檔）時以 =公式 呈現，不丟資料
    props = wb.properties
    meta = {
        "source": path.name,
        "format": path.suffix.lower(),
        "title": props.title or "",
        "author": props.creator or "",
        "created": props.created.isoformat() if props.created else "",
        "modified": props.modified.isoformat() if props.modified else "",
    }

    sheets = []
    hidden = []
    for ws in wb.worksheets:
        is_hidden = ws.sheet_state != "visible"
        if is_hidden:
            hidden.append(ws.title)

        wsf = wbf[ws.title]
        rows = []
        for row, frow in zip(ws.iter_rows(values_only=True), wsf.iter_rows(values_only=True)):
            rows.append([cell_str(c if c is not None else (f if isinstance(f, str) and f.startswith("=") else None))
                         for c, f in zip(row, frow)])
        rows = trim_grid(rows)

        total_rows = len(rows)
        truncated = max_rows is not None and total_rows > max_rows
        if truncated:
            rows = rows[:max_rows]

        merged = [str(rng) for rng in ws.merged_cells.ranges]

        sheets.append({
            "name": ws.title,
            "hidden": is_hidden,
            "sheet_state": ws.sheet_state,
            "total_rows": total_rows,
            "cols": max((len(r) for r in rows), default=0),
            "truncated": truncated,
            "merged": merged,
            "rows": rows,
        })

    meta["sheets"] = len(sheets)
    meta["hidden_sheets"] = hidden
    return {"metadata": meta, "sheets": sheets}


def extract_csv(path, max_rows):
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp950", "big5", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue

    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel

    rows = [list(row) for row in csv.reader(text.splitlines(), dialect)]
    rows = trim_grid(rows)

    total_rows = len(rows)
    truncated = max_rows is not None and total_rows > max_rows
    if truncated:
        rows = rows[:max_rows]

    meta = {
        "source": path.name,
        "format": ".csv",
        "title": "",
        "author": "",
        "created": "",
        "modified": "",
        "sheets": 1,
        "hidden_sheets": [],
        "encoding": enc,
    }
    sheet = {
        "name": path.stem,
        "hidden": False,
        "sheet_state": "visible",
        "total_rows": total_rows,
        "cols": max((len(r) for r in rows), default=0),
        "truncated": truncated,
        "merged": [],
        "rows": rows,
    }
    return {"metadata": meta, "sheets": [sheet]}


def _legacy_to_new(path, old, new, filt):
    """舊格式（.xls）→ soffice 轉 .xlsx（暫存目錄）；soffice 不在 PATH 則回 (None, 錯誤訊息)。"""
    import shutil
    import subprocess
    import tempfile
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if not exe:
        return None, "需 LibreOffice：.xls 舊格式須先以 soffice 轉 .xlsx（PATH 找不到 soffice）"
    tmp = tempfile.mkdtemp(prefix="nf-legacy-")
    try:
        subprocess.run([exe, "--headless", "--convert-to", filt, "--outdir", tmp, str(path)],
                       capture_output=True, timeout=180, check=True,
                       env={**os.environ, "HOME": os.environ.get("HOME", tmp)})
    except (subprocess.SubprocessError, OSError) as e:
        shutil.rmtree(tmp, ignore_errors=True)
        return None, f"soffice 轉檔失敗：{e}"
    out = Path(tmp) / (Path(path).stem + ".xlsx")
    if not out.exists():
        shutil.rmtree(tmp, ignore_errors=True)
        return None, "soffice 未產出 .xlsx"
    return out, None


def main(argv):
    ap = cli.Parser(prog="extract.py", description="note-from-xlsx: .xlsx/.xlsm/.csv -> structured JSON (consumed by convert.py)")
    ap.add_argument("path")
    ap.add_argument("--max-rows", type=int, default=None,
                    help="opt-in row cap per sheet (default: none = all rows)")
    cli.add_out_args(ap)
    a = ap.parse_args(argv)
    rc = cli.need_out(a)
    if rc is not None:
        return rc

    path = Path(a.path)
    if not path.exists():
        return cli.fail(cli.NOT_FOUND, f"ERROR: file not found: {path}")

    ext = path.suffix.lower()
    if ext == ".csv":
        data = extract_csv(path, a.max_rows)
    elif ext in (".xlsx", ".xlsm"):
        data = extract_xlsx(path, a.max_rows)
    elif ext == ".xls":
        conv, err = _legacy_to_new(path, ".xls", ".xlsx", "xlsx")
        if conv is None:
            return cli.fail(cli.USAGE, f"ERROR: {err}")
        try:
            data = extract_xlsx(conv, a.max_rows)
        finally:
            import shutil
            shutil.rmtree(conv.parent, ignore_errors=True)
        data["metadata"]["source"] = path.name
        data["metadata"]["format"] = ".xls"
        sys.stderr.write("NOTE: .xls 舊格式經 soffice 轉 xlsx 後擷取\n")
    else:
        return cli.fail(cli.USAGE, f"ERROR: unsupported extension: {ext} (expected .xlsx/.xlsm/.xls/.csv)")

    cli.write_stream(a, json.dumps(data, ensure_ascii=False))
    return cli.emit(cli.OK, path=a.out, sheets=len(data["sheets"]))


if __name__ == "__main__":
    sys.exit(cli.run(main))
