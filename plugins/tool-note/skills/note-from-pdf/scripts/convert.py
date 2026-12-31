#!/usr/bin/env python3
"""
note-from-pdf: PDF extract.py JSON -> Markdown.

DEFAULT (verbatim, mirror / note-io-laws L2): per-page `<!-- Page N -->` anchor, then the
visible page block (i06 PageBlockLaw): `## 第 N 頁` + full-page image `<img src="pN.jpg" alt="第 N 頁">`
(i07 ImageLinkLaw: HTML <img>, raw relative path -- Markdown Preview Enhanced double-encodes ![](…) paths)
(when extract.py rendered one) + the page text exactly as extract.py produced it -- every line,
in order, no strip, no dedup, no heading guess, no code fence, tables not re-appended -- +
`頁碼：N` (printed page number, taken out of the page text by extract.py, overprint de-duplicated).

--digest (opt-in, LOSSY, for the .digest.md layer only): repeated header/footer
removal, font-size/pattern heading guess, indented-line code fences, tables appended.

Usage:
    python3 convert.py <extracted.json> [out.md] [--digest] [--link-prefix P]
    extract.py ... | python3 convert.py - [--digest] [--link-prefix P]

hybrid JSON (hybrid_extract.py: pages[].blocks, struct=2) renders STRUCTURED markdown via
md_struct.py: one short anchor per page (`<!-- Page N type=T -->`), headings, paragraphs
(wrapped lines re-joined), lists, GFM tables (HTML only as last resort), embedded page/figure
images (links = --link-prefix + file name). Provenance (OCR/VLM engine, conf, s2t, xcheck
inserts, ocr-review ids, occluded/garbled text layer) is NOT written into the body; pass
--ocr-json F to write it as a sidecar ({stem}.ocr.json). Without blocks the output is unchanged.
    python3 convert.py <json> [out.md] [--link-prefix P] [--ocr-json F]
    python3 convert.py --selftest
    add: -o/--out PATH (= out.md, atomic write), --json (one-line JSON result on stdout, needs out)
    exit: 0 ok | 2 bad JSON/extractor error | 5 input not found | 1 unexpected
"""

import sys
import json
import re
import os
from pathlib import Path
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import md_struct  # noqa: E402
import cli_common as cli  # noqa: E402  Law 22 shared shell (same dir)


# ---------------------------------------------------------------------------
# Repeated-content detection (headers / footers)
# ---------------------------------------------------------------------------

def find_repeated_lines(pages: list, threshold: int = 3) -> set:
    """Return lines that appear on >= threshold pages (likely headers/footers)."""
    if len(pages) < threshold:
        return set()

    line_page_count: Counter = Counter()
    for page in pages:
        seen_this_page: set = set()
        for raw in page.get("text", "").splitlines():
            line = raw.strip()
            if line and line not in seen_this_page:
                line_page_count[line] += 1
                seen_this_page.add(line)

    repeated = {
        line for line, count in line_page_count.items()
        if count >= threshold and len(line) < 120
    }
    return repeated


# ---------------------------------------------------------------------------
# Heading detection
# ---------------------------------------------------------------------------

def build_heading_map(hints: list) -> dict:
    """Map stripped text → heading level from font-size hints."""
    result: dict = {}
    for h in hints:
        text = h.get("text", "").strip()
        level = h.get("level", 3)
        if text:
            result[text] = level
    return result


_NUMBERED_HEADING_RE = re.compile(
    r"^(\d{1,2}(?:\.\d{1,2})*)\s+\S"   # e.g. "1.2 Title" or "03 Foo"
)
_ALPHA_HEADING_RE = re.compile(
    r"^[A-Z\u4e00-\u9fff][^\n]{0,60}$"  # short CJK/uppercase-start lines
)


def guess_heading_level_from_text(line: str) -> int | None:
    """Heuristic heading detection when no font-size hint is available.

    Returns 1/2/3 or None (= not a heading).
    """
    stripped = line.strip()
    if not stripped or len(stripped) > 80:
        return None

    # Numbered: "1 Intro", "2.3 Foo", "03 Bar"
    m = _NUMBERED_HEADING_RE.match(stripped)
    if m:
        depth = m.group(1).count(".") + 1
        return min(depth, 3)

    # Short ALL-CAPS latin line (≤ 60 chars, no sentence-ending punctuation)
    if (stripped == stripped.upper()
            and re.search(r"[A-Z]", stripped)
            and not stripped.endswith((".", ",", ";", ":", "?", "!"))):
        return 2

    return None


# ---------------------------------------------------------------------------
# Table substitution
# ---------------------------------------------------------------------------

def build_table_map(tables_markdown: list) -> dict:
    """Map page_number → list of markdown table strings."""
    tm: dict = defaultdict(list)
    for entry in tables_markdown:
        tm[entry["page"]].append(entry["markdown"])
    return tm


def lines_contain_table_text(lines: list, table_md: str) -> bool:
    """Quick check: does the raw text block look like it contains table data?"""
    # If the table markdown has "|", assume the raw text is table-ish
    return "|" in table_md


# ---------------------------------------------------------------------------
# Per-page conversion
# ---------------------------------------------------------------------------

def convert_page(page_data: dict,
                 heading_map: dict,
                 repeated: set,
                 table_list: list) -> list:
    """Return a list of markdown lines for one page."""
    text: str = page_data.get("text", "")
    out: list = []

    # We track which tables have been emitted so we don't duplicate
    tables_emitted = [False] * len(table_list)

    raw_lines = text.splitlines()
    i = 0
    while i < len(raw_lines):
        line = raw_lines[i]
        stripped = line.strip()
        i += 1

        # Skip repeated header/footer lines
        if stripped in repeated:
            continue

        # Empty line → preserve paragraph break
        if not stripped:
            out.append("")
            continue

        # --- Heading resolution ---
        # 1. Font-size hints (authoritative)
        if stripped in heading_map:
            level = heading_map[stripped]
            out.append(f"{'#' * level} {stripped}")
            continue

        # 2. Text-pattern heuristic
        guessed = guess_heading_level_from_text(stripped)
        if guessed is not None:
            out.append(f"{'#' * guessed} {stripped}")
            continue

        # --- Code block detection (lines starting with spaces + code-ish chars) ---
        if line.startswith("    ") or line.startswith("\t"):
            # Collect consecutive indented lines
            block = [stripped]
            while i < len(raw_lines) and (raw_lines[i].startswith("    ")
                                          or raw_lines[i].startswith("\t")):
                block.append(raw_lines[i].strip())
                i += 1
            out.append("```")
            out.extend(block)
            out.append("```")
            continue

        # Plain text — verbatim
        out.append(stripped)

    # Append markdown tables at end of page (after body text)
    for idx, table_md in enumerate(table_list):
        if not tables_emitted[idx]:
            out.append("")
            out.append(table_md)
            tables_emitted[idx] = True

    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def _link(prefix: str, path: str) -> str:
    return f"{prefix.rstrip('/')}/{path}" if prefix else path


def page_head(p: dict, prefix: str, anchor: str) -> list:
    """i06 PageBlockLaw：錨點（給 verify／splice）→ 可見頁標題「## 第 N 頁」→ 整頁頁圖。"""
    n = p["page"]
    out = [anchor, "", f"## 第 {n} 頁", ""]
    if p.get("page_image"):
        out += [md_struct.img_tag(_link(prefix, p["page_image"]), f"第 {n} 頁"), ""]
    return out


def render_blocks(p: dict, prefix: str = "") -> list:
    """hybrid_extract.py 的結構化 blocks（struct=2）→ md 行：錨點＋「## 第 N 頁」＋整頁圖＋md_struct 渲染
    （標題 ###起／段落／清單／GFM 表格／圖片一：／備註：／頁碼：）；provenance 不進正文（見 ocr_sidecar）。"""
    n = p["page"]
    out = page_head(p, prefix, f"<!-- Page {n} type={p.get('type')} src={p.get('route', 'A')} -->")
    out += md_struct.fix_spacing(md_struct.normalize_headings(md_struct.render(p["blocks"], lambda path: _link(prefix, path))))
    out.append("")
    return out


def ocr_sidecar(data: dict) -> dict:
    """{stem}.ocr.json：逐頁判型、逐行 provenance（來源層／引擎／conf／s2t／插回／審閱編號／遮蔽）、表格對照、
    L1 行級 OCR、ocr_review 全表、耗時。verify_twin.py --sidecar 可直接讀。"""
    h = dict(data.get("hybrid") or {})
    l1 = h.pop("l1", {})
    pages = {}
    for p in data.get("pages", []):
        if "blocks" not in p:
            continue
        lines = []
        for b in p["blocks"]:
            for pv in b.get("prov") or []:
                if isinstance(pv, dict):
                    lines.append(dict(pv, block=b.get("k")))
        route = p.get("route", "A")
        pages[str(p["page"])] = {"type": p.get("type"), "img_cov": p.get("img_cov"), "vis_chars": p.get("vis_chars"),
                                 "route": route, "vision": {"status": "pending"} if route == "B" else None,
                                 "page_image": p.get("page_image"), "page_number": p.get("page_number"),
                                 "full_page_image": p.get("full_page_image"), "pictures": p.get("pictures"),
                                 "vlm": p.get("vlm"), "tables": p.get("tables_info"), "lines": lines}
    return {"version": 2, "extractor": data.get("extractor"), "metadata": data.get("metadata"),
            "hybrid": h, "l1": l1, "pages": pages}


def convert_verbatim(data: dict, prefix: str = "") -> str:
    """Lossless: page anchors + raw page text (same as note-import _pdf).
    hybrid（pages[].blocks 存在）⇒ 依 blocks 渲染；否則行為不變。"""
    out: list = []
    for p in data.get("pages", []):
        if "blocks" in p:
            out += render_blocks(p, prefix)
        else:
            out += page_head(p, prefix, f"<!-- Page {p['page']} -->") + [p.get("text", ""), ""]
            if p.get("page_number"):
                out += [md_struct.LBL_PAGE + p["page_number"], ""]
    return "\n".join(out).rstrip() + "\n"


def convert_digest(data: dict) -> str:
    """LOSSY (opt-in): drops repeated header/footer lines, guesses headings, fences code."""
    pages = data.get("pages", [])
    tables_markdown = data.get("tables_markdown", [])
    table_map = build_table_map(tables_markdown)

    repeated = find_repeated_lines(pages, threshold=3)

    parts: list = []

    for page_data in pages:
        page_num = page_data["page"]
        hints = page_data.get("heading_hints", [])
        heading_map = build_heading_map(hints)

        parts.append(f"<!-- Page {page_num} -->")
        parts.append("")

        md_lines = convert_page(
            page_data,
            heading_map,
            repeated,
            table_map.get(page_num, [])
        )
        parts.extend(md_lines)
        parts.append("")

    return "\n".join(parts)


def convert(data: dict, digest: bool = False, prefix: str = "") -> str:
    return convert_digest(data) if digest else convert_verbatim(data, prefix)


def _selftest() -> int:
    pages = [{"page": i, "text": f"HEADER\n    indented {i}\n1 Intro\nbody {i}\n",
              "heading_hints": []} for i in (1, 2, 3)]
    data = {"pages": pages, "tables_markdown": [{"page": 1, "markdown": "| a |"}]}
    v = convert(data)
    for p in pages:
        assert p["text"] in v and f"<!-- Page {p['page']} -->\n\n## 第 {p['page']} 頁\n" in v
    assert v.count("HEADER") == 3 and "```" not in v and v.count("#") == 6 and "| a |" not in v
    pg = {"pages": [{"page": 7, "text": "本文", "page_image": "p7.jpg", "page_number": "7"}]}
    assert convert(pg, prefix="../r/x y") == ('<!-- Page 7 -->\n\n## 第 7 頁\n\n<img src="../r/x y/p7.jpg" alt="第 7 頁">'
                                            "\n\n本文\n\n頁碼：7\n"), convert(pg, prefix="../r/x y")
    d = convert(data, digest=True)
    assert d.count("HEADER") == 0 and "```" in d
    hb = {"extractor": "note-from-pdf/hybrid", "hybrid": {"l1": {"4": {"kept": [["聚焦", 0.99]]}}, "ocr_review": []},
          "pages": [{"page": 4, "type": "image", "img_cov": 1.0, "vis_chars": 1, "text": "4", "struct": 2,
                     "route": "A", "page_image": "p4.jpg", "page_number": "4", "blocks": [
              {"k": "h", "level": 2, "text": "目標市場痛點", "prov": [{"src": "vlm", "text": "目標市場痛點"}]},
              {"k": "li", "text": "問題對照 流程無紀錄", "md": "**問題對照** 流程無紀錄",
               "prov": [{"src": "vlm", "review": [1], "text": "問題對照 流程無紀錄"}]},
              {"k": "li", "text": "聚焦中小製造業", "prov": [{"src": "ocr", "conf": 0.99, "s2t": ["刚→剛"],
                                                         "inserted_by": "xcheck", "review": [3]}]},
              {"k": "sep"},
              {"k": "table", "md": "| a | b |\n|---|---|\n| 1 | 2 |", "prov": [{"src": "table"}]},
              {"k": "skip", "prov": [{"src": "text", "text": "示範管理署", "occluded": True},
                                     {"src": "ocr", "text": "di", "skipped": "logo_glyph"}]},
              {"k": "pagenum", "text": "4", "prov": [{"src": "text", "text": "4", "role": "page_number"}]}]}]}
    h = convert(hb, prefix="../resources/x")
    assert h.startswith('<!-- Page 4 type=image src=A -->\n\n## 第 4 頁\n\n<img src="../resources/x/p4.jpg" alt="第 4 頁">'), h
    assert "### 目標市場痛點" in h and "- **問題對照** 流程無紀錄\n- 聚焦中小製造業" in h, h
    assert "| a | b |" in h and "示範管理署" not in h and "di" not in h and h.endswith("\n頁碼：4\n"), h
    assert "ocr:" not in h and "ocr-review" not in h and "occluded" not in h, h
    sc = ocr_sidecar(hb)
    assert sc["l1"]["4"]["kept"] and any(x.get("review") == [3] for x in sc["pages"]["4"]["lines"]), sc
    assert any(x.get("skipped") == "logo_glyph" for x in sc["pages"]["4"]["lines"]) and sc["pages"]["4"]["route"] == "A"
    print("selftest OK")
    return 0


def main(argv):
    ap = cli.Parser(prog="convert.py", description="note-from-pdf: extract.py JSON -> Markdown")
    ap.add_argument("input", nargs="?", default="-", metavar="extracted.json", help="JSON file, or - for stdin (default)")
    ap.add_argument("out_pos", nargs="?", metavar="out.md", help="output file (default: stdout)")
    ap.add_argument("--digest", action="store_true", help="LOSSY digest layer: header/footer removal, heading guess, tables appended")
    ap.add_argument("--ocr-json", help="write hybrid OCR provenance sidecar here")
    ap.add_argument("--link-prefix", "--image-prefix", dest="link_prefix", default="", help="hybrid image link prefix（--image-prefix 為統一介面別名）")
    ap.add_argument("--selftest", action="store_true")
    cli.add_out_args(ap)
    a = ap.parse_args(argv)
    if a.selftest:
        return _selftest()
    out = a.out or a.out_pos
    if (rc := cli.need_out(a, out)) is not None:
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

    result = convert(data, a.digest, a.link_prefix)
    if a.ocr_json and data.get("extractor") == "note-from-pdf/hybrid":
        cli.atomic_write(a.ocr_json, json.dumps(ocr_sidecar(data), ensure_ascii=False, indent=1))

    if out:
        cli.atomic_write(out, result)
        if not os.path.isfile(out):
            return cli.fail(cli.INTERNAL, f"Error: output not written: {out}")
        print(f"Written to {out}", file=sys.stderr)
    else:
        print(result)
    return cli.emit(cli.OK, path=out, pages=len(data.get("pages", [])), ocr_json=a.ocr_json)


if __name__ == "__main__":
    sys.exit(cli.run(main))
