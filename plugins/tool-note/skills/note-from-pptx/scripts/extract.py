#!/usr/bin/env python3
"""
note-from-pptx: extract structured content from .pptx files.
Outputs JSON consumed by convert.py.

Usage:
    python3 extract.py <pptx-path>                        # no image export
    python3 extract.py <pptx-path> --image-dir <dir>      # export images (slide_N_fig_M.ext), placed at original position
    python3 extract.py <pptx-path> <dir>                  # legacy positional form, same as --image-dir
    add: -o/--out PATH (atomic file instead of stdout), --json (one-line JSON result on stdout, needs --out)
    exit: 0 ok | 2 usage/extractor error | 5 input not found | 1 unexpected
Pair with:  ... | python3 convert.py - <image-prefix>     # e.g. ../resources/{stem}
"""
import os
import sys
import json
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cli_common as cli  # noqa: E402  Law 22 shared shell (same dir)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _text_of_shape(shape) -> str:
    """Return all text in a shape's text frame, stripped."""
    try:
        if shape.has_text_frame:
            lines = []
            for para in shape.text_frame.paragraphs:
                t = "".join(run.text for run in para.runs).strip()
                if t:
                    lines.append(t)
            return "\n".join(lines)
    except Exception:
        pass
    return ""


def _is_title_shape(shape) -> bool:
    """Heuristic: placeholder type 1 (TITLE) or 13 (CENTER_TITLE)."""
    try:
        from pptx.enum.shapes import PP_PLACEHOLDER
        ph = shape.placeholder_format
        if ph is not None:
            return ph.type in (
                PP_PLACEHOLDER.TITLE,
                PP_PLACEHOLDER.CENTER_TITLE,
            )
    except Exception:
        pass
    # fallback: shape named "Title …"
    name = (shape.name or "").lower()
    return name.startswith("title")


def _shape_to_blocks(shape, image_dir: str | None, slide_idx: int, fig_counter: list) -> list:
    """Convert a single shape to a list of block dicts."""
    blocks = []

    # ── Group: recurse in shape order ────────────────────────────────────────
    try:
        from pptx.enum.shapes import MSO_SHAPE_TYPE
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            for sub in shape.shapes:
                blocks.extend(_shape_to_blocks(sub, image_dir, slide_idx, fig_counter))
            return blocks
    except Exception:
        pass

    # ── Picture / image（含 picture placeholder） ─────────────────────────────
    img = None
    try:
        img = shape.image  # raises for non-picture shapes
    except Exception:
        img = None
    if img is not None:
        fig_counter[0] += 1
        fig_index = fig_counter[0]
        ext = (img.ext or "png").lower()
        fig_name = f"slide_{slide_idx + 1}_fig_{fig_index}.{ext}"
        if image_dir:
            img_path = Path(image_dir) / fig_name
            cli.atomic_write(img_path, img.blob)
        blocks.append({
            "type":      "image",
            "fig_index": fig_index,
            "ext":       ext,
            "name":      fig_name,
            "caption":   shape.name or f"Figure {fig_index}",
        })
        return blocks

    # ── Table ─────────────────────────────────────────────────────────────────
    try:
        if shape.has_table:
            rows = []
            for row in shape.table.rows:
                cells = []
                for cell in row.cells:
                    cells.append(cell.text.strip().replace("\n", " "))
                rows.append(cells)
            blocks.append({"type": "table", "data": rows})
            return blocks
    except Exception:
        pass

    # ── Text frame ────────────────────────────────────────────────────────────
    try:
        if not shape.has_text_frame:
            return blocks
    except Exception:
        return blocks

    is_title = _is_title_shape(shape)

    for para in shape.text_frame.paragraphs:
        text = "".join(run.text for run in para.runs).strip()
        if not text:
            continue

        if is_title:
            blocks.append({"type": "title", "text": text})
            continue

        # indent level (0-based)
        level = 0
        try:
            level = para.level or 0
        except Exception:
            pass

        # collect runs for bold/italic
        runs = []
        for run in para.runs:
            if run.text:
                runs.append({
                    "text":   run.text,
                    "bold":   bool(run.font.bold) if run.font else False,
                    "italic": bool(run.font.italic) if run.font else False,
                })

        blocks.append({
            "type":   "list_item",
            "text":   text,
            "indent": level,
            "runs":   runs,
        })

    return blocks


def _notes_text(slide) -> str:
    """Extract speaker notes text from a slide."""
    try:
        notes_slide = slide.notes_slide
        tf = notes_slide.notes_text_frame
        lines = []
        for para in tf.paragraphs:
            t = "".join(run.text for run in para.runs).strip()
            if t:
                lines.append(t)
        return "\n".join(lines)
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Main extraction logic
# ---------------------------------------------------------------------------

def extract_pptx(pptx_path: str, image_dir: str | None = None) -> dict:
    try:
        from pptx import Presentation
    except ImportError:
        return {"error": "python-pptx not installed. Run: pip install python-pptx"}

    try:
        prs = Presentation(pptx_path)
    except Exception as e:
        return {"error": f"Failed to open presentation: {e}"}

    # Metadata
    cp = prs.core_properties
    metadata = {
        "title":    cp.title    or "",
        "author":   cp.author   or "",
        "created":  str(cp.created)  if cp.created  else "",
        "modified": str(cp.modified) if cp.modified else "",
        "slides":   len(prs.slides),
    }

    slides = []
    total_images = 0
    rich_count = 0
    sparse_count = 0
    image_only_count = 0

    fig_counter = [0]  # mutable counter shared across slides

    for slide_idx, slide in enumerate(prs.slides):
        slide_blocks = []

        # Sort shapes: titles first, then others (by top position)
        shapes = list(slide.shapes)
        title_shapes = [s for s in shapes if _is_title_shape(s)]
        other_shapes = [s for s in shapes if not _is_title_shape(s)]

        for shape in title_shapes + other_shapes:
            blocks = _shape_to_blocks(shape, image_dir, slide_idx, fig_counter)
            slide_blocks.extend(blocks)

        # Speaker notes
        notes = _notes_text(slide)

        # Slide text length (for quality detection)
        text_len = sum(
            len(b.get("text", ""))
            for b in slide_blocks
            if b.get("type") in ("title", "list_item", "paragraph")
        )

        # Quality classification
        if text_len > 30:
            quality = "rich"
            rich_count += 1
        elif text_len > 0:
            quality = "sparse"
            sparse_count += 1
        else:
            quality = "image-only"
            image_only_count += 1

        img_count = sum(1 for b in slide_blocks if b.get("type") == "image")
        total_images += img_count

        slides.append({
            "index":   slide_idx,
            "number":  slide_idx + 1,
            "blocks":  slide_blocks,
            "notes":   notes,
            "quality": quality,
            "text_len": text_len,
            "image_count": img_count,
        })

    return {
        "format":           "pptx",
        "metadata":         metadata,
        "slides":           slides,
        "total_images":     total_images,
        "has_images":       total_images > 0,
        "image_dir":        image_dir,
        "stats": {
            "total":        len(slides),
            "rich":         rich_count,
            "sparse":       sparse_count,
            "image_only":   image_only_count,
        },
    }


def _legacy_to_new(path, old, new, filt):
    """舊格式（.ppt）→ soffice 轉 .pptx（暫存目錄）；soffice 不在 PATH 則回 (None, 錯誤訊息)。"""
    import shutil
    import subprocess
    import tempfile
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if not exe:
        return None, "需 LibreOffice：.ppt 舊格式須先以 soffice 轉 .pptx（PATH 找不到 soffice）"
    tmp = tempfile.mkdtemp(prefix="nf-legacy-")
    try:
        subprocess.run([exe, "--headless", "--convert-to", filt, "--outdir", tmp, str(path)],
                       capture_output=True, timeout=180, check=True,
                       env={**os.environ, "HOME": os.environ.get("HOME", tmp)})
    except (subprocess.SubprocessError, OSError) as e:
        shutil.rmtree(tmp, ignore_errors=True)
        return None, f"soffice 轉檔失敗：{e}"
    out = Path(tmp) / (Path(path).stem + ".pptx")
    if not out.exists():
        shutil.rmtree(tmp, ignore_errors=True)
        return None, "soffice 未產出 .pptx"
    return out, None


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main(argv):
    ap = cli.Parser(prog="extract.py", description="note-from-pptx: .pptx -> structured JSON (consumed by convert.py)")
    ap.add_argument("pptx", metavar="pptx-path")
    ap.add_argument("image_dir_pos", nargs="?", metavar="image-dir", help="legacy positional form of --image-dir")
    ap.add_argument("--image-dir", help="export images (fig_N in document order) into this dir")
    cli.add_out_args(ap)
    a = ap.parse_args(argv)
    rc = cli.need_out(a)
    if rc is not None:
        return rc
    pptx_path, image_dir = a.pptx, a.image_dir or a.image_dir_pos

    if not Path(pptx_path).exists():
        msg = f"File not found: {pptx_path}"
        return cli.fail(cli.NOT_FOUND, msg, legacy=json.dumps({"error": msg}))

    if Path(pptx_path).suffix.lower() == ".ppt":
        conv, err = _legacy_to_new(pptx_path, ".ppt", ".pptx", "pptx")
        if conv is None:
            return cli.fail(cli.USAGE, err, legacy=json.dumps({"error": err}))
        try:
            result = extract_pptx(str(conv), image_dir)
        finally:
            import shutil
            shutil.rmtree(conv.parent, ignore_errors=True)
        if "error" not in result:
            result.setdefault("metadata", {})["source"] = Path(pptx_path).name
            result["metadata"]["format"] = ".ppt"
            sys.stderr.write("NOTE: .ppt 舊格式經 soffice 轉 pptx 後擷取\n")
    else:
        result = extract_pptx(pptx_path, image_dir)

    if "error" in result:
        return cli.fail(cli.USAGE, str(result["error"]), legacy=json.dumps(result))

    cli.write_stream(a, json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return cli.emit(cli.OK, path=a.out, slides=len(result.get("slides", [])), images=result.get("total_images"))


if __name__ == "__main__":
    sys.exit(cli.run(main))
