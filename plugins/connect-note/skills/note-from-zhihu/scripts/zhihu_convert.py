"""zhihu_convert.py — note-from-zhihu 內容抽取＋HTML→Markdown 轉換（Converter／extract_item／zh；I45 自 run.py 拆出以守 SizeLaw）。
由 run.py 重新匯出，外部一律 import run。依賴 bs4、opencc、cjk_typo（run.py 已先設好 sys.path）。"""
import re
import urllib.parse
from datetime import datetime, timedelta, timezone

from bs4 import BeautifulSoup, NavigableString
import opencc
from cjk_typo import typo

TZ8 = timezone(timedelta(hours=8))
ZH_CONV = "s2tw"  # D2.1（261023 依 rec 定案）：只轉字形，保留作者用詞（維持原文律）
CC = opencc.OpenCC(ZH_CONV)

# ---------------------------------------------------------------------------

def ts(x) -> str | None:
    try:
        return datetime.fromtimestamp(int(x), TZ8).isoformat()
    except Exception:
        return None


def extract_item(p: dict, kind: str, tid: str, canon: str) -> dict | None:
    ents = p["entities"]
    users = ents.get("users") or {}
    if kind == "answer":
        a = ents["answers"].get(tid)
        if not a:
            return None
        q = a.get("question") or {}
        qid = str(q.get("id") or "")
        title = (ents["questions"].get(qid) or {}).get("title") or q.get("title") or ""
        au = a.get("author") or {}
        return dict(type="answer", id=tid, title=title, html=a.get("content") or "", author=au.get("name"),
                    token=au.get("urlToken"), voteup=a.get("voteupCount"), created=ts(a.get("createdTime")),
                    updated=ts(a.get("updatedTime")), column=None, source_url=canon)
    if kind == "article":
        a = ents["articles"].get(tid)
        if not a:
            return None
        au = a.get("author") or {}
        col = (a.get("column") or {}).get("title")
        return dict(type="article", id=tid, title=a.get("title") or "", html=a.get("content") or "", author=au.get("name"),
                    token=au.get("urlToken"), voteup=a.get("voteupCount"), created=ts(a.get("created")),
                    updated=ts(a.get("updated")), column=col, source_url=canon)
    a = ents["pins"].get(tid)
    if not a:
        return None
    tok = a.get("author") if isinstance(a.get("author"), str) else (a.get("author") or {}).get("urlToken")
    return dict(type="pin", id=tid, title=pin_title(a.get("content") or []), html=pin_html(a.get("content") or []),
                author=(users.get(tok) or {}).get("name"), token=tok,
                voteup=a.get("reactionCount", a.get("likeCount")), created=ts(a.get("created")),
                updated=ts(a.get("updated")), column=None, source_url=canon)


def pin_html(blocks: list) -> str:
    """想法區塊（text／image／link）→ 單一 HTML，交同一轉換器（每個 <br><br> 段即一段）。"""
    out = []
    for b in blocks:
        t = b.get("type")
        if t == "text":
            for seg in re.split(r"(?:<br\s*/?>\s*){2,}", b.get("content") or ""):
                if seg.strip():
                    out.append(f"<p>{seg}</p>")
        elif t == "image":
            u = b.get("originalUrl") or b.get("original_url") or b.get("url")
            if u:
                out.append(f'<figure><img data-original="{u}"/></figure>')
        elif t == "link":
            u, tt = b.get("url") or "", b.get("title") or b.get("url") or ""
            out.append(f'<p><a href="{u}">{tt}</a></p>')
    return "".join(out)


def pin_title(blocks: list) -> str:
    txt = next((b.get("content") or "" for b in blocks if b.get("type") == "text"), "")
    txt = re.sub(r"<[^>]+>", " ", txt)
    head = txt.split(" | ", 1)[0] if " | " in txt else re.split(r"[。！？!?\n]", txt.strip(), 1)[0]
    return re.sub(r"\s+", " ", head).strip()[:40] or "想法"


def plain_chars(html: str) -> int:
    """正文字數＝去 HTML 後非空白字元數（min-chars 與報告統一依此）。"""
    return len(re.sub(r"\s", "", BeautifulSoup(html, "html.parser").get_text()))


def plain_text(html: str) -> str:
    return re.sub(r"\s", "", BeautifulSoup(html, "html.parser").get_text())


# ---------------------------------------------------------------------------
# Render：知乎 HTML → md（維持原文律）
# ---------------------------------------------------------------------------

def unwrap_link(u: str) -> str:
    if "link.zhihu.com" in u:
        t = urllib.parse.parse_qs(urllib.parse.urlsplit(u).query).get("target")
        if t:
            return urllib.parse.unquote(t[0])
    return u


def img_src(node) -> list[str]:
    """候選網址（高解析優先）：data-original ≻ data-actualsrc ≻ src；下載時依序退。"""
    out = []
    for attr in ("data-original", "data-actualsrc", "src"):
        for im in ([node] if node.name == "img" else []) + node.find_all("img"):
            v = im.get(attr)
            if v and not v.startswith("data:") and v not in out:
                out.append(v)
    return out


class Converter:
    def __init__(self):
        self.images: list[list[str]] = []  # 每張圖的候選網址，依出現順序；md 先放佔位 \x00IMG{n}\x00
        self.links = 0

    def _img(self, urls: list[str], alt: str = "") -> str:
        self.images.append(urls)
        return f"![{alt}](\x00IMG{len(self.images)}\x00)"

    def inline(self, n) -> str:
        if isinstance(n, NavigableString):
            return re.sub(r"[ \t\r\n]+", " ", str(n))
        t = n.name
        if t == "img":
            if n.get("eeimg"):  # 知乎公式圖：alt＝LaTeX
                return f"${n.get('alt', '').strip()}$"
            u = img_src(n)
            return self._img(u) if u else ""
        if t == "br":
            return "  \n"
        c = "".join(self.inline(x) for x in n.children)
        if t in ("b", "strong"):
            return f"**{c.strip()}**" if c.strip() else c
        if t in ("i", "em"):
            return f"*{c.strip()}*" if c.strip() else c
        if t == "code":
            return f"`{c}`"
        if t == "a":
            href = unwrap_link(n.get("href", ""))
            if not href:
                return c
            self.links += 1
            text = c.strip() or n.get("data-text") or href
            return f"[{text}]({href})"
        if t == "sup":
            return f"<sup>{c}</sup>"
        if t in ("del", "s"):
            return f"~~{c}~~"
        return c

    def block(self, n, depth: int = 0) -> list[str]:
        if isinstance(n, NavigableString):
            s = str(n).strip()
            return [s] if s else []
        t = n.name
        if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            x = self.inline(n).strip()
            return ["#" * int(t[1]) + " " + x] if x else []
        if t == "p":
            x = self.inline(n).strip()
            if x:
                self.paras += 1
                return [x]
            return []
        if t == "figure":
            u = img_src(n)
            cap = n.find("figcaption")
            return [self._img(u, cap.get_text().strip() if cap else "")] if u else []
        if t == "hr":
            return ["---"]
        if t == "blockquote":
            inner = [b for c in n.children for b in self.block(c, depth)] or [self.inline(n).strip()]
            return ["\n>\n".join("\n".join("> " + ln if ln else ">" for ln in b.split("\n")) for b in inner if b)]
        if t in ("ul", "ol"):
            lines = []
            for k, li in enumerate(n.find_all("li", recursive=False)):
                mark = f"{k + 1}. " if t == "ol" else "- "
                sub = [c for c in li.children if getattr(c, "name", None) in ("ul", "ol")]
                for s in sub:
                    s.extract()
                lines.append("   " * depth + mark + self.inline(li).strip())
                for s in sub:
                    lines += self.block(s, depth + 1)
            return ["\n".join(lines)]
        if t == "pre" or (t == "div" and "highlight" in (n.get("class") or [])):
            code = n.find("code")
            lang = ""
            if code is not None:
                lang = next((c[9:] for c in code.get("class") or [] if c.startswith("language-")), "")
            return [f"```{lang}\n{(code or n).get_text().rstrip()}\n```"]
        if t == "table":
            rows = [[self.inline(td).strip().replace("|", "\\|") for td in tr.find_all(["td", "th"])] for tr in n.find_all("tr")]
            rows = [r for r in rows if r]
            if not rows:
                return []
            w = max(len(r) for r in rows)
            rows = [r + [""] * (w - len(r)) for r in rows]
            return ["\n".join(["| " + " | ".join(rows[0]) + " |", "|" + "---|" * w] + ["| " + " | ".join(r) + " |" for r in rows[1:]])]
        if t == "div":
            return [b for c in n.children for b in self.block(c, depth)]
        x = self.inline(n).strip()
        return [x] if x else []

    def convert(self, html: str) -> str:
        s = BeautifulSoup(html, "html.parser")
        for ns in s.find_all("noscript"):  # noscript 內為重複圖；先記高解析 data-original 再刪
            orig = ns.find("img")
            fig = ns.parent
            if orig is not None and orig.get("data-original") and fig is not None:
                for im in fig.find_all("img"):
                    if im is not orig and not im.get("data-original"):
                        im["data-original"] = orig["data-original"]
            ns.decompose()
        self.paras = 0
        blocks = [b for c in s.children for b in self.block(c)]
        return "\n\n".join(blocks)


def html_stats(html: str) -> dict:
    s = BeautifulSoup(html, "html.parser")
    for ns in s.find_all("noscript"):
        ns.decompose()
    return {"p": sum(1 for p in s.find_all("p") if p.get_text().strip() or p.find("img")),
            "img": sum(1 for f in s.find_all("figure") if f.find("img"))
                   + sum(1 for im in s.find_all("img") if not im.find_parent("figure") and not im.get("eeimg")),
            "a": sum(1 for a in s.find_all("a") if a.get("href"))}


def zh(text: str) -> str:
    """簡→繁（s2tw 字形級）後過 L7 CJKTypo；``` 圍欄內只轉字不排版。"""
    text = CC.convert(text)
    parts = re.split(r"(^```.*?^```[ \t]*$)", text, flags=re.M | re.S)
    return "".join(p if p.startswith("```") else typo(p, protect_code=True) for p in parts)
