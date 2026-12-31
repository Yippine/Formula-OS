#!/usr/bin/env python3
"""
note-from-pdf extraction script

Usage: extract.py <pdf> [--image-dir D] [--vlm M|none] [--vlm-cache D] [--sidecar F] [--no-hybrid]
       add: -o/--out PATH (atomic file instead of stdout), --json (one-line JSON result on stdout, needs --out)
       exit: 0 ok | 2 usage/extractor error | 5 input not found | 1 unexpected

Hybrid (L0 PyMuPDF text layer + L1 RapidOCR PP-OCRv5 + L2 VLM on image pages + xcheck):
when the OCR venv exists (${AI_CORE_CACHE_DIR:-~/.cache/ai-core}/ocr/venv, built by
ocr_setup.sh) and NFP_HYBRID != "0", delegates to hybrid_extract.py under that venv and
prints its JSON (pages[].blocks + hybrid{...}). Otherwise (or on failure) falls back to
pdfplumber (primary) + pypdf (fallback) exactly as before, adding only a per-page `type`
(text|hybrid|image) and top-level `hybrid: {"status": ...}`; convert.py verbatim output is
unchanged in that case except the i06 page block: with --image-dir each page is rendered to
p{N}.jpg (pypdfium2 via pdfplumber, 144 dpi; failure = no image, stderr WARN) and the printed
page number (digits-only word in the bottom-right corner) is taken out of the page text into
`page_number` (overprint de-duplicated) so convert.py can emit `頁碼：N`.
"""
import io
import re
import os
import subprocess
import sys
import json
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cli_common as cli  # noqa: E402  Law 22 shared shell (same dir)
import sensitivity  # noqa: E402  NoAiPaths 複本（SSOT＝notes-contract/scripts/sensitivity.py；位元組相同，tests 斷言）

OCR_ROOT = Path(os.environ.get("AI_CORE_CACHE_DIR") or Path.home() / ".cache" / "ai-core") / "ocr"
HYBRID_OPTS = ("--image-dir", "--vlm", "--vlm-cache", "--sidecar", "--vlm-url", "--pages")  # passed through to hybrid_extract.py
HYBRID = Path(os.path.dirname(os.path.abspath(__file__))) / "hybrid_extract.py"


def ocr_python():
    py = OCR_ROOT / "venv" / "bin" / "python"
    return py if py.exists() and HYBRID.exists() else None


def run_hybrid(pdf_path: str, opts: list):
    """-> (dict | None, reason)。stderr 直通（進度／降級訊息）。"""
    py = ocr_python()
    if os.environ.get("NFP_HYBRID") == "0":
        return None, "NFP_HYBRID=0"
    if py is None:
        return None, f"OCR venv 不存在（{OCR_ROOT / 'venv'}；執行 ocr_setup.sh）"
    r = subprocess.run([str(py), str(HYBRID), pdf_path, *opts], stdout=subprocess.PIPE, text=True)
    if r.returncode != 0:
        return None, f"hybrid_extract 失敗（exit {r.returncode}）"
    try:
        return json.loads(r.stdout), "ok"
    except json.JSONDecodeError as e:
        return None, f"hybrid_extract 輸出非 JSON：{e}"


def classify_pages_plumber(pdf_path: str, pages: list) -> None:
    """無 OCR venv 時的輕量逐頁判型（pdfplumber 圖片 bbox 面積和；不偵測遮蔽）。"""
    try:
        import pdfplumber
        with pdfplumber.open(pdf_path) as pdf:
            for pd, page in zip(pages, pdf.pages):
                area = float(page.width * page.height) or 1.0
                cov = min(1.0, sum(max(0.0, (min(i["x1"], page.width) - max(i["x0"], 0)))
                                   * max(0.0, (min(i["bottom"], page.height) - max(i["top"], 0)))
                                   for i in page.images) / area)
                n = len((pd.get("text") or "").strip())
                pd["type"] = "image" if n < 30 and cov >= 0.5 else ("hybrid" if cov >= 0.05 else "text")
                pd["img_cov"] = round(cov, 3)
    except Exception:  # noqa: BLE001
        pass


def detect_image_heavy(pages_data: list) -> bool:
    """Detect if PDF is primarily image-based"""
    total_chars = sum(len(p.get("text", "")) for p in pages_data)
    avg_chars = total_chars / len(pages_data) if pages_data else 0
    return avg_chars < 100


def extract_heading_hints(page) -> list:
    """Detect heading lines by comparing font size to body text (median size).
    Returns list of {text, level, size} where level 1/2/3 = H1/H2/H3."""
    try:
        words = page.extract_words(extra_attrs=["size"])
        if not words:
            return []

        from collections import Counter
        # Collect font sizes (ignore tiny fonts < 6pt, likely footnotes)
        sizes = [round(w.get("size", 0)) for w in words if w.get("size", 0) > 6]
        if not sizes:
            return []

        body_size = Counter(sizes).most_common(1)[0][0]
        if body_size == 0:
            return []

        # Group words into lines by top coordinate (2px buckets for tolerance)
        line_map: dict = {}
        for w in words:
            top_key = round(w.get("top", 0) / 2) * 2
            if top_key not in line_map:
                line_map[top_key] = {"texts": [], "max_size": 0.0}
            line_map[top_key]["texts"].append(w["text"])
            sz = w.get("size", 0.0)
            if sz > line_map[top_key]["max_size"]:
                line_map[top_key]["max_size"] = sz

        hints = []
        for top_key in sorted(line_map):
            entry = line_map[top_key]
            text = " ".join(entry["texts"]).strip()
            size = entry["max_size"]
            ratio = size / body_size if body_size else 1.0
            # Only mark as heading if noticeably larger than body
            if ratio >= 1.2 and text:
                level = 1 if ratio >= 1.5 else (2 if ratio >= 1.3 else 3)
                hints.append({
                    "text": text,
                    "level": level,
                    "size": round(size, 1),
                    "body_size": body_size
                })

        return hints
    except Exception:
        return []


PN_X, PN_Y = 0.85, 0.94  # 與 hybrid_extract.is_pagenum 同口徑


def page_number_words(page) -> list:
    """右下角頁碼區的純數字詞（中心 x ≥ 0.85 頁寬、中心 y ≥ 0.94 頁高）。"""
    try:
        words = page.extract_words()
    except Exception:  # noqa: BLE001
        return []
    W, H = float(page.width), float(page.height)
    return [w for w in words if re.fullmatch(r"\d{1,4}", w["text"].strip())
            and (w["x0"] + w["x1"]) / 2 >= PN_X * W and (w["top"] + w["bottom"]) / 2 >= PN_Y * H]


def strip_page_number(page, page_data: dict) -> None:
    """頁碼詞移出頁文字 → page_data["page_number"]（去重：疊印的兩個「12」只留一個）；只動這幾個字元。"""
    pn = page_number_words(page)
    if not pn:
        return
    vals = []
    for w in pn:
        if w["text"].strip() not in vals:
            vals.append(w["text"].strip())

    def keep(obj):
        if obj.get("object_type") != "char":
            return True
        cx, cy = (obj["x0"] + obj["x1"]) / 2, (obj["top"] + obj["bottom"]) / 2
        return not any(w["x0"] - 0.5 <= cx <= w["x1"] + 0.5 and w["top"] - 0.5 <= cy <= w["bottom"] + 0.5 for w in pn)
    try:
        page_data["text"] = page.filter(keep).extract_text() or ""
        page_data["page_number"] = "　".join(vals)
    except Exception:  # noqa: BLE001
        pass


def render_page_image(page, n: int, image_dir) -> None:
    """整頁圖 p{N}.jpg（144 dpi）；失敗只警告。"""
    if not image_dir:
        return None
    try:
        Path(image_dir).mkdir(parents=True, exist_ok=True)
        fn = f"p{n}.jpg"
        buf = io.BytesIO()
        page.to_image(resolution=144).original.convert("RGB").save(buf, format="JPEG", quality=88)
        cli.atomic_write(Path(image_dir) / fn, buf.getvalue())
        return fn
    except Exception as e:  # noqa: BLE001
        sys.stderr.write(f"WARN: p{n} 整頁圖渲染失敗：{e}\n")
        return None


def extract_with_pdfplumber(pdf_path: str, image_dir=None) -> dict:
    try:
        import pdfplumber
    except ImportError:
        return {"error": "pdfplumber not installed. Run: pip install pdfplumber"}

    result = {"pages": [], "metadata": {}, "tables": []}

    with pdfplumber.open(pdf_path) as pdf:
        # Extract metadata
        result["metadata"] = {
            "pages": len(pdf.pages),
            "title": pdf.metadata.get("Title", ""),
            "author": pdf.metadata.get("Author", ""),
            "created": pdf.metadata.get("CreationDate", ""),
        }

        for i, page in enumerate(pdf.pages):
            page_data = {"page": i + 1, "text": "", "tables": [], "heading_hints": []}

            # Extract text
            text = page.extract_text()
            page_data["text"] = text or ""

            # Extract tables
            tables = page.extract_tables()
            if tables:
                for table in tables:
                    if table:
                        page_data["tables"].append(table)
                        result["tables"].append({"page": i + 1, "data": table})

            # Extract heading hints via font size
            page_data["heading_hints"] = extract_heading_hints(page)

            # i06 page block: printed page number out of the text; full-page image
            strip_page_number(page, page_data)
            fn = render_page_image(page, i + 1, image_dir)
            if fn:
                page_data["page_image"] = fn

            result["pages"].append(page_data)

    return result


def extract_with_pypdf(pdf_path: str) -> dict:
    """Fallback extraction"""
    try:
        from pypdf import PdfReader
    except ImportError:
        try:
            from PyPDF2 import PdfReader
        except ImportError:
            return {"error": "Neither pdfplumber nor pypdf is installed."}

    result = {"pages": [], "metadata": {}, "tables": []}
    reader = PdfReader(pdf_path)

    result["metadata"] = {
        "pages": len(reader.pages),
        "title": reader.metadata.get("/Title", "") if reader.metadata else "",
        "author": reader.metadata.get("/Author", "") if reader.metadata else "",
        "created": reader.metadata.get("/CreationDate", "") if reader.metadata else "",
    }

    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        result["pages"].append({"page": i + 1, "text": text, "tables": []})

    return result


def tables_to_markdown(tables: list) -> list:
    """Convert extracted tables to markdown format"""
    md_tables = []
    for table_info in tables:
        table = table_info.get("data", [])
        if not table or not table[0]:
            continue

        lines = []
        # Header row
        header = [str(cell or "").strip() for cell in table[0]]
        lines.append("| " + " | ".join(header) + " |")
        lines.append("| " + " | ".join(["---"] * len(header)) + " |")

        # Data rows
        for row in table[1:]:
            cells = [str(cell or "").strip() for cell in row]
            # Pad if needed
            while len(cells) < len(header):
                cells.append("")
            lines.append("| " + " | ".join(cells) + " |")

        md_tables.append({
            "page": table_info.get("page", 0),
            "markdown": "\n".join(lines)
        })

    return md_tables


def main(argv):
    ap = cli.Parser(prog="extract.py", description="note-from-pdf: PDF -> structured JSON (hybrid L0/L1/L2 or pdfplumber fallback)")
    ap.add_argument("pdf", metavar="pdf-path")
    for flag in HYBRID_OPTS:
        ap.add_argument(flag)
    ap.add_argument("--no-hybrid", action="store_true")
    cli.add_out_args(ap)
    a = ap.parse_args(argv)
    if (rc := cli.precheck(a, a.pdf, legacy=True)) is not None:
        return rc
    pdf_path, no_hybrid = a.pdf, a.no_hybrid
    opts = []
    for f in HYBRID_OPTS:
        v = vars(a)[f[2:].replace("-", "_")]
        if v is not None:
            opts += [f, v]
    sens, why = sensitivity.is_no_ai(pdf_path)
    if sens:  # NoAiPaths：敏感：零 AI ⇒ 強制無 VisionPass（NFP_VISION=0）＋無 VLM（--vlm none）；結果 JSON 標 sensitivity
        os.environ["NFP_VISION"] = "0"
        keep, i = [], 0
        while i < len(opts):
            if opts[i] == "--vlm" and i + 1 < len(opts):
                i += 2
            else:
                keep.append(opts[i]); i += 1
        opts = keep + ["--vlm", "none"]
        sys.stderr.write(f"敏感：零 AI〔{why}〕：VisionPass 關閉、VLM 關閉；輸出標 sensitivity: no-ai\n")
    nfiles = lambda r: len(r.get("pages", []))  # noqa: E731

    reason = "--no-hybrid"
    if not no_hybrid:
        data, reason = run_hybrid(pdf_path, opts)
        if data is not None:
            if sens:
                data["sensitivity"] = "no-ai"
            cli.write_stream(a, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
            return cli.emit(cli.OK, path=a.out, pages=nfiles(data), mode="hybrid")
        if not reason.startswith("OCR venv") and reason != "NFP_HYBRID=0":
            sys.stderr.write(f"WARN: {reason}；降級為 pdfplumber 文字層（無 OCR）\n")

    # Try pdfplumber first, fallback to pypdf
    image_dir = a.image_dir
    result = extract_with_pdfplumber(pdf_path, image_dir)
    if "error" in result:
        result = extract_with_pypdf(pdf_path)

    if "error" in result:
        return cli.fail(cli.USAGE, str(result["error"]), legacy=json.dumps(result))

    # Detect image-heavy
    result["image_heavy"] = detect_image_heavy(result["pages"])
    classify_pages_plumber(pdf_path, result["pages"])
    result["hybrid"] = {"status": "unavailable", "reason": reason}
    if sens:
        result["sensitivity"] = "no-ai"

    # Convert tables to markdown
    result["tables_markdown"] = tables_to_markdown(result.get("tables", []))

    # Build full text
    full_text_parts = []
    for page in result["pages"]:
        if page["text"].strip():
            full_text_parts.append(page["text"])

    result["full_text"] = "\n\n".join(full_text_parts)

    cli.write_stream(a, json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return cli.emit(cli.OK, path=a.out, pages=nfiles(result), mode="plumber")


if __name__ == "__main__":
    sys.exit(cli.run(main))
