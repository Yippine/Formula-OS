#!/usr/bin/env python3
"""
note-from-docx: extract structured content from .docx / .doc files.
Outputs JSON consumed by convert.py.

Usage:
    python3 extract.py <docx-path>                        # no image export
    python3 extract.py <docx-path> --image-dir <dir>      # export images (fig_N in document order)
    python3 extract.py <docx-path> <dir>                  # legacy positional form, same as --image-dir
    add: -o/--out PATH (atomic file instead of stdout), --json (one-line JSON result on stdout, needs --out)
    exit: 0 ok | 2 usage/extractor error | 5 input not found | 1 unexpected
Pair with:  ... | python3 convert.py - <image-prefix>     # e.g. ../resources/{stem}
"""
import os
import sys
import json
import re
import subprocess
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cli_common as cli  # noqa: E402  Law 22 shared shell (same dir)

NS  = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
DML = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


# ---------------------------------------------------------------------------
# Image collection
# ---------------------------------------------------------------------------

def collect_images(doc, image_dir):
    """
    Pre-scan all image relationships in document order.
    Exports image bytes to image_dir if provided (dir created on first write).
    Returns {rel_id: {fig_index, ext, name}}.
    """
    images = {}
    fig_index = 0

    order = []
    for blip in doc.element.body.iter(f"{{{DML}}}blip"):
        rid = blip.get(f"{{{REL}}}embed")
        if rid and rid not in order:
            order.append(rid)
    # images never referenced from body text (headers etc.) are not exported
    for rel_id in order:
        rel = doc.part.rels.get(rel_id)
        if rel is None or "image" not in rel.reltype.lower():
            continue

        fig_index += 1
        blob = rel.target_part.blob
        ext  = rel.target_part.content_type.split("/")[-1].lower()
        ext  = {"jpeg": "jpg", "x-wmf": "wmf", "x-emf": "emf"}.get(ext, ext)

        fig_name = f"fig_{fig_index}.{ext}"

        if image_dir:
            img_path = Path(image_dir) / fig_name
            cli.atomic_write(img_path, blob)

        images[rel_id] = {"fig_index": fig_index, "ext": ext, "name": fig_name}

    return images


def get_para_image_rids(para_elem):
    """Return all r:embed rIds for images embedded in a paragraph element."""
    rids = []
    for blip in para_elem.iter(f"{{{DML}}}blip"):
        rid = blip.get(f"{{{REL}}}embed")
        if rid:
            rids.append(rid)
    # deduplicate, preserving order
    seen = set()
    result = []
    for r in rids:
        if r not in seen:
            seen.add(r)
            result.append(r)
    return result


# ---------------------------------------------------------------------------
# Block builders
# ---------------------------------------------------------------------------

def para_to_blocks(para, images_map):
    """Convert a python-docx Paragraph to a list of block dicts."""
    # Text (if any) first, then the paragraph's images at that position
    rids = get_para_image_rids(para._element)
    image_blocks = []
    for rid in rids:
        if rid in images_map:
            img = images_map[rid]
            image_blocks.append({
                "type":      "image",
                "fig_index": img["fig_index"],
                "ext":       img["ext"],
                "name":      img["name"],
                "caption":   "",
            })
    if image_blocks:
        text_blocks = para_to_blocks_text(para)
        if text_blocks and text_blocks[0].get("type") != "blank":
            return text_blocks + image_blocks
        return image_blocks
    return para_to_blocks_text(para)


def _style_list_info(style):
    """樣式名 → (list_type, indent)；非清單樣式回 None。List Bullet 2 → indent 1；List Number 3 → indent 2。"""
    m = re.match(r"^List (Bullet|Number)(?: (\d+))?$", (style or "").strip(), re.I)
    if not m:
        return None
    lt = "unordered" if m.group(1).lower() == "bullet" else "ordered"
    return lt, max(int(m.group(2)) - 1, 0) if m.group(2) else 0


def _numpr_list_type(para, numPr, ilvl):
    """由 numbering.xml 的 numFmt 判斷 numPr 清單是否有序；查不到回 unordered。"""
    try:
        nid = numPr.find(f"{{{NS}}}numId").get(f"{{{NS}}}val")
        root = para.part.numbering_part.element
        num = next(n for n in root.findall(f"{{{NS}}}num") if n.get(f"{{{NS}}}numId") == nid)
        aid = num.find(f"{{{NS}}}abstractNumId").get(f"{{{NS}}}val")
        absn = next(a for a in root.findall(f"{{{NS}}}abstractNum") if a.get(f"{{{NS}}}abstractNumId") == aid)
        for lvl in absn.findall(f"{{{NS}}}lvl"):
            if lvl.get(f"{{{NS}}}ilvl") == str(ilvl):
                fmt = lvl.find(f"{{{NS}}}numFmt").get(f"{{{NS}}}val")
                return "unordered" if fmt in ("bullet", "none") else "ordered"
    except Exception:  # noqa: BLE001 — best effort
        pass
    return "unordered"


def para_to_blocks_text(para):
    text = para.text.strip()

    if not text:
        return [{"type": "blank"}]

    # Horizontal rule paragraph (all same separator chars)
    stripped_chars = set(text.replace(" ", ""))
    if len(stripped_chars) == 1 and stripped_chars.pop() in ("-", "_", "─", "—", "*"):
        return [{"type": "hr"}]

    # Heading via Word style
    style = para.style.name if para.style else ""
    if style.startswith("Heading "):
        try:
            level = min(int(style.split(" ")[1]), 6)
        except (ValueError, IndexError):
            level = 2
        return [{"type": "heading", "level": level, "text": text}]

    # List item：numPr（真實清單）優先，否則依樣式名（List Bullet / List Number / 尾數＝層級）
    numPr = para._element.find(f".//{{{NS}}}numPr")
    style_list = _style_list_info(style)
    if numPr is not None:
        ilvl = numPr.find(f"{{{NS}}}ilvl")
        indent = int(ilvl.get(f"{{{NS}}}val", 0)) if ilvl is not None else 0
        list_type = style_list[0] if style_list else _numpr_list_type(para, numPr, indent)
        if style_list and ilvl is None:
            indent = style_list[1]
        return [{"type": "list_item", "text": text,
                 "list_type": list_type, "indent": indent}]
    if style_list:
        return [{"type": "list_item", "text": text,
                 "list_type": style_list[0], "indent": style_list[1]}]

    # Regular paragraph — capture inline runs for bold/italic/code
    runs = []
    for run in _iter_runs(para):
        if run.text:
            is_code = (run.font.name or "").lower() in (
                "courier new", "consolas", "courier", "lucida console",
                "monaco", "menlo", "source code pro",
            )
            runs.append({
                "text":   run.text,
                "bold":   bool(run.bold),
                "italic": bool(run.italic),
                "code":   is_code,
            })

    return [{"type": "paragraph", "text": text, "runs": runs}]


def _iter_runs(para):
    """para.runs skips runs nested in <w:hyperlink>; include them in order."""
    if not hasattr(para, "iter_inner_content"):
        return list(para.runs)
    out = []
    for item in para.iter_inner_content():
        out.extend(item.runs if hasattr(item, "runs") else [item])
    return out


CODE_LANGS = {"bash", "sh", "shell", "zsh", "powershell", "ps1", "cmd", "python", "py",
              "javascript", "js", "typescript", "ts", "json", "yaml", "yml", "toml",
              "ini", "sql", "html", "xml", "css", "dockerfile", "caddyfile", "nginx", "text"}
MONO_FONTS = ("consolas", "courier", "menlo", "monaco", "lucida console", "source code")


def table_to_code_block(table):
    """1x1 multi-line cell rendered as a code box (lang label line or mono font) -> code block."""
    if len(table.rows) != 1 or len(table.columns) != 1:
        return None
    cell = table.rows[0].cells[0]
    text = cell.text.strip("\n")
    if "\n" not in text:
        return None
    lines = text.split("\n")
    lang = ""
    if lines[0].strip().lower() in CODE_LANGS:
        lang, lines = lines[0].strip().lower(), lines[1:]
    else:
        xml = cell._tc.xml.lower()
        if not any(f in xml for f in MONO_FONTS):
            return None
    return {"type": "code_block", "lang": lang, "text": "\n".join(lines).rstrip()}


def table_to_block(table, images_map=None):
    code = table_to_code_block(table)
    if code:
        return code
    rows = []
    for row in table.rows:
        cells = []
        for cell in row.cells:
            t = cell.text.strip().replace("\n", " ")
            for rid in get_para_image_rids(cell._tc):
                img = (images_map or {}).get(rid)
                if img:
                    t += ("" if not t else " ") + f"![Figure {img['fig_index']}]({{IMG}}/{img['name']})"
            cells.append(t)
        rows.append(cells)
    return {"type": "table", "data": rows}


# ---------------------------------------------------------------------------
# Main extraction logic
# ---------------------------------------------------------------------------

def extract_docx(docx_path, image_dir=None):
    try:
        from docx import Document
        from docx.table import Table as DocxTable
        from docx.text.paragraph import Paragraph as DocxPara
    except ImportError:
        return {"error": "python-docx not installed. Run: pip install python-docx"}

    try:
        doc = Document(docx_path)
    except Exception as e:
        return {"error": f"Failed to open document: {e}"}

    cp = doc.core_properties
    result = {
        "format":    "docx",
        "metadata":  {
            "title":    cp.title    or "",
            "author":   cp.author   or "",
            "created":  str(cp.created)  if cp.created  else "",
            "modified": str(cp.modified) if cp.modified else "",
        },
        "blocks":     [],
        "has_images": False,
        "image_count": 0,
        "fallback":   False,
        "image_dir":  image_dir,
    }

    images_map = collect_images(doc, image_dir)
    result["has_images"]  = bool(images_map)
    result["image_count"] = len(images_map)

    for child in doc.element.body:
        local = child.tag.split("}")[-1] if "}" in child.tag else child.tag

        if local == "p":
            para   = DocxPara(child, doc)
            blocks = para_to_blocks(para, images_map)
            result["blocks"].extend(blocks)

        elif local == "tbl":
            table = DocxTable(child, doc)
            result["blocks"].append(table_to_block(table, images_map))

        # sectPr and other elements are intentionally skipped

    # Trim trailing blanks
    while result["blocks"] and result["blocks"][-1].get("type") == "blank":
        result["blocks"].pop()

    return result


def extract_doc_fallback(doc_path):
    """Fallback for legacy .doc: python-doc2txt → antiword → error."""
    # Try doc2txt (pip install doc2txt)
    try:
        from doc2txt import extract_text
        text = extract_text(doc_path)
        blocks = [
            {"type": "paragraph", "text": line.strip(), "runs": []}
            for line in text.splitlines() if line.strip()
        ]
        return _fallback_result(blocks)
    except (ImportError, Exception):
        pass

    # Try antiword (external binary)
    try:
        proc = subprocess.run(
            ["antiword", doc_path],
            capture_output=True, text=True, timeout=30
        )
        if proc.returncode == 0:
            blocks = [
                {"type": "paragraph", "text": line.strip(), "runs": []}
                for line in proc.stdout.splitlines() if line.strip()
            ]
            return _fallback_result(blocks)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    return {
        "error": (
            "Cannot process .doc file. "
            "Install python-docx (handles most .doc), "
            "or antiword for legacy binary .doc files."
        )
    }


def _fallback_result(blocks):
    return {
        "format":     "doc",
        "metadata":   {"title": "", "author": "", "created": "", "modified": ""},
        "blocks":     blocks,
        "has_images": False,
        "image_count": 0,
        "fallback":   True,
        "image_dir":  None,
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main(argv):
    ap = cli.Parser(prog="extract.py", description="note-from-docx: .docx/.doc -> structured JSON (consumed by convert.py)")
    ap.add_argument("docx", metavar="docx-path")
    ap.add_argument("image_dir_pos", nargs="?", metavar="image-dir", help="legacy positional form of --image-dir")
    ap.add_argument("--image-dir", help="export images (fig_N in document order) into this dir")
    cli.add_out_args(ap)
    a = ap.parse_args(argv)
    rc = cli.need_out(a)
    if rc is not None:
        return rc
    doc_path, image_dir = a.docx, a.image_dir or a.image_dir_pos

    if not Path(doc_path).exists():
        msg = f"File not found: {doc_path}"
        return cli.fail(cli.NOT_FOUND, msg, legacy=json.dumps({"error": msg}))

    ext = Path(doc_path).suffix.lower()

    if ext in (".docx", ".docm"):
        result = extract_docx(doc_path, image_dir)
    elif ext == ".doc":
        # python-docx handles many .doc files; fall back if it fails
        result = extract_docx(doc_path, image_dir)
        if "error" in result:
            result = extract_doc_fallback(doc_path)
    else:
        # Unknown extension — try docx anyway
        result = extract_docx(doc_path, image_dir)

    if "error" in result:
        return cli.fail(cli.USAGE, str(result["error"]), legacy=json.dumps(result))

    cli.write_stream(a, json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return cli.emit(cli.OK, path=a.out, blocks=len(result.get("blocks", [])), images=result.get("image_count"))


if __name__ == "__main__":
    sys.exit(cli.run(main))
