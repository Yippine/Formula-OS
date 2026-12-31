#!/usr/bin/env python3
"""
note-from-html: extract semantic structure from a local HTML file.
Outputs JSON consumed by convert.py.

DEFAULT (lossless, mirror / note-io-laws L2): every visible text/element under <body>
in document order. Only script/style/noscript/template are dropped (not content).
nav/header/footer/aside/form/button/svg... and the <article>/<main> restriction are kept.

--main-only (opt-in, LOSSY, digest layer only): restrict to <article>|<main>|<body> and
strip chrome (nav/header/footer/aside) plus form/button/iframe/svg/canvas/input/select/textarea.

Usage:
    python3 extract.py <html-path> [--main-only]
    python3 extract.py --selftest
    add: -o/--out PATH (atomic file instead of stdout), --json (one-line JSON result on stdout, needs --out)
    exit: 0 ok | 2 usage | 5 input not found | 1 unexpected
"""
import os
import sys
import json
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cli_common as cli  # noqa: E402  Law 22 shared shell (same dir)

NONCONTENT_TAGS = {"script", "style", "noscript", "template"}
MAIN_ONLY_STRIP = {"iframe", "svg", "canvas", "button", "input", "select", "textarea", "form"}
CHROME_TAGS_MAIN_ONLY = {"nav", "header", "footer", "aside"}
STRIP_TAGS = set(NONCONTENT_TAGS)      # widened by --main-only
CHROME_TAGS = set()                    # filled by --main-only
INLINE_TAGS = {"a", "span", "strong", "b", "em", "i", "u", "s", "small", "sub", "sup", "mark",
               "code", "kbd", "samp", "var", "abbr", "cite", "q", "time", "label", "br", "img",
               "del", "ins", "font", "bdi", "bdo", "wbr", "data", "dfn"}
BLOCK_HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}


def inline_md(node):
    """Serialize a node's children to markdown inline text (links/bold/em/code kept)."""
    from bs4 import NavigableString, Tag, Comment, Doctype

    parts = []
    for child in node.children:
        if isinstance(child, (Comment, Doctype)):
            continue
        if isinstance(child, NavigableString):
            parts.append(str(child))
        elif isinstance(child, Tag):
            name = child.name
            if name in STRIP_TAGS:
                continue
            inner = inline_md(child).strip()
            if name == "a":
                href = child.get("href", "")
                parts.append(f"[{inner}]({href})" if href and inner else inner)
            elif name in ("strong", "b"):
                parts.append(f"**{inner}**" if inner else "")
            elif name in ("em", "i"):
                parts.append(f"*{inner}*" if inner else "")
            elif name == "code":
                parts.append(f"`{inner}`" if inner else "")
            elif name == "br":
                parts.append("\n")
            elif name == "img":
                alt = child.get("alt", "") or "image"
                src = child.get("src", "")
                parts.append(f"![{alt}]({src})" if src else "")
            else:
                parts.append(inline_md(child))
    return " ".join(" ".join(parts).split()).replace(" \n ", "\n")


class _Run:
    """Pseudo-node holding a run of inline siblings so inline_md can serialize them."""
    def __init__(self, nodes):
        self.children = nodes


def walk(node, blocks, list_depth=0):
    """Walk block-level elements in document order, emitting structured blocks.
    Bare text / inline siblings between blocks are emitted as paragraphs (nothing dropped)."""
    from bs4 import Tag, NavigableString, Comment, Doctype

    run = []

    def flush():
        if run:
            text = inline_md(_Run(list(run))).strip()
            if text:
                blocks.append({"type": "para", "text": text})
            run.clear()

    for child in node.children:
        if isinstance(child, (Comment, Doctype)):
            continue
        if isinstance(child, NavigableString):
            run.append(child)
            continue
        if not isinstance(child, Tag):
            continue
        name = child.name
        if name in STRIP_TAGS or name in CHROME_TAGS:
            continue
        if name in INLINE_TAGS and name != "img":
            run.append(child)
            continue
        flush()

        if name in BLOCK_HEADINGS:
            text = inline_md(child).strip()
            if text:
                blocks.append({"type": "heading", "level": BLOCK_HEADINGS[name], "text": text})
        elif name == "p":
            text = inline_md(child).strip()
            if text:
                blocks.append({"type": "para", "text": text})
        elif name in ("ul", "ol"):
            ordered = name == "ol"
            for li in child.find_all("li", recursive=False):
                nested = [c.extract() for c in li.find_all(["ul", "ol"], recursive=False)]
                text = inline_md(li).strip()
                if text:
                    blocks.append({"type": "li", "depth": list_depth,
                                   "ordered": ordered, "text": text})
                for sub in nested:
                    wrapper = type("W", (), {"children": [sub]})()
                    walk(wrapper, blocks, list_depth + 1)
        elif name == "table":
            rows = []
            for tr in child.find_all("tr"):
                rows.append([inline_md(td).strip() for td in tr.find_all(["th", "td"])])
            if rows:
                blocks.append({"type": "table", "rows": rows})
        elif name == "pre":
            code = child.find("code")
            text = (code or child).get_text()
            blocks.append({"type": "pre", "text": text.rstrip("\n")})
        elif name == "blockquote":
            text = inline_md(child).strip()
            if text:
                blocks.append({"type": "blockquote", "text": text})
        elif name == "hr":
            blocks.append({"type": "hr"})
        elif name == "img":
            alt = child.get("alt", "") or "image"
            src = child.get("src", "")
            if src:
                blocks.append({"type": "para", "text": f"![{alt}]({src})"})
        else:
            walk(child, blocks, list_depth)
    flush()


def build(html_bytes, main_only=False, name=""):
    from bs4 import BeautifulSoup
    global STRIP_TAGS, CHROME_TAGS
    STRIP_TAGS = set(NONCONTENT_TAGS) | (MAIN_ONLY_STRIP if main_only else set())
    CHROME_TAGS = set(CHROME_TAGS_MAIN_ONLY) if main_only else set()
    soup = BeautifulSoup(html_bytes, "html.parser")

    title = soup.title.get_text(strip=True) if soup.title else ""
    og = soup.find("meta", attrs={"property": "og:title"})
    canonical = soup.find("link", attrs={"rel": "canonical"})
    lang = soup.html.get("lang", "") if soup.html else ""

    if main_only:
        root = soup.find("article") or soup.find("main") or soup.body or soup
        content_root = "article" if soup.find("article") else ("main" if soup.find("main") else "body")
    else:
        root = soup.body or soup
        content_root = "body"

    blocks = []
    walk(root, blocks)
    return {
        "metadata": {
            "source": name,
            "title": title or (og.get("content", "") if og else ""),
            "canonical": canonical.get("href", "") if canonical else "",
            "lang": lang,
            "content_root": content_root,
            "mode": "main-only" if main_only else "lossless",
            "blocks": len(blocks),
        },
        "blocks": blocks,
    }


def _selftest():
    h = (b"<html><body><nav>NAV</nav><header>HEAD</header>bare<div>divtext<p>P1</p>tail</div>"
         b"<article><p>ART</p></article><aside>SIDE</aside><footer>FOOT</footer>"
         b"<form><p>FORMP</p></form><script>x</script><!--c--></body></html>")
    full = json.dumps(build(h)["blocks"], ensure_ascii=False)
    for w in ("NAV", "HEAD", "bare", "divtext", "P1", "tail", "ART", "SIDE", "FOOT", "FORMP"):
        assert w in full, w
    assert '"x"' not in full and "c--" not in full
    lean = json.dumps(build(h, True)["blocks"], ensure_ascii=False)
    assert "ART" in lean and "NAV" not in lean and "SIDE" not in lean and "FOOT" not in lean
    print("selftest OK")


def main(argv):
    ap = cli.Parser(prog="extract.py", description="note-from-html: local HTML -> structured JSON (consumed by convert.py)")
    ap.add_argument("html", nargs="?", metavar="html-path")
    ap.add_argument("--main-only", action="store_true", help="LOSSY digest layer: article/main/body only, strip chrome")
    ap.add_argument("--selftest", action="store_true")
    cli.add_out_args(ap)
    a = ap.parse_args(argv)
    if a.selftest:
        _selftest()
        return cli.emit(cli.OK, selftest="ok")
    if not a.html:
        ap.error("the following arguments are required: html-path")
    rc = cli.need_out(a)
    if rc is not None:
        return rc

    path = Path(a.html)
    if not path.exists():
        return cli.fail(cli.NOT_FOUND, f"ERROR: file not found: {path}")

    data = build(path.read_bytes(), a.main_only, path.name)
    s = json.dumps(data, ensure_ascii=False)
    cli.write_stream(a, s)
    return cli.emit(cli.OK, path=a.out, blocks=len(data["blocks"]))


if __name__ == "__main__":
    sys.exit(cli.run(main))
