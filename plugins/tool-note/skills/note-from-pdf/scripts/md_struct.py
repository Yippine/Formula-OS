#!/usr/bin/env python3
"""md_struct.py — note-from-pdf 結構化渲染層（純 stdlib、零 LLM；i04 路線 A）。

把「依閱讀順序的行」轉成可渲染的 Markdown 區塊：標題層級、段落（換行續接）、清單、粗體標籤、GFM 表格。
只加 Markdown 標記、不改字：每個區塊的 text 皆為來源行原文（續接段落以原行相接），故文字層逐字閘不受影響。
唯一的字面變動＝行首「項目符號字形」（•●▪■◆➢⮚ 及私用區符號）改由 `- ` 清單標記承載，字形另記於 provenance。

API
  flow_blocks(lines, body)    文字層／OCR 行（含幾何）→ blocks（text／hybrid 頁）
  vlm_blocks(vlines, geo, body_h)  VLM 行＋（xcheck 對到的 OCR 行高）→ blocks（image 頁）
  html_table_to_gfm(html)     無合併格的 HTML <table> → GFM；有 rowspan／colspan 回 None
  esc(text)                   Markdown 行內跳脫（* ` _ 行首 # > - + 數字. |、< 字母）
  render(blocks)              blocks → md 行
  normalize_headings(lines)   頁內標題層級正規化（頁內出現的層級依序映到 ### 起；## 保留給「第 N 頁」，i06 HeadingLaw）
  img_tag(src, alt)           i07 ImageLinkLaw：圖一律 <img src="原樣相對路徑">（MPE 對 ![](…) 雙重百分號編碼破圖）
  fix_spacing(lines)          i07 BlockSpacingLaw：標籤段前後、清單與非清單之間補空行（防 lazy continuation）
  spacing_violations(lines)   verify_twin BlockSpacingGate 用
  relabel_figs(lines, allowed) i07 FigureLabelLaw：B 頁片段「圖片N：」清單內者上插裁圖、清單外者去標籤轉正文
block：{"k": "h", "level", "text"} | {"k": "p", "text"} | {"k": "li", "text"} | {"k": "md", "text"}（原樣）
       | {"k": "table", "md"} | {"k": "img", "md"}
       | {"k": "figtext", "label", "items", "path"}（i07：可標圖片上的 OCR 文字 ⇒ 裁圖＋「圖片一：」）
       | {"k": "pagenum", "text"}（i06：頁面印出的頁碼 ⇒「頁碼：N」）| {"k": "skip"}（只留 provenance，不進正文）
       note 段落（i06：小字附註 ⇒「備註：」）；每塊可帶 "prov"（provenance 清單，不進正文）
CLI：md_struct.py --selftest [--json]
"""
import html
import re
import sys

CJK = re.compile("[　-〿㐀-鿿豈-﫿＀-￯]")
HAN = re.compile("[\u3400-\u9fff\uf900-\ufaff]")
BULLET = set("•●○◦▪▫■□◆◇►▶▸▹➢➣➤⮚⮞✓✔❖➔→・‧")
ENUM = re.compile(r"^(?:\(?\d{1,2}[.)、．]|[（(]\d{1,2}[）)]|[A-Za-z][.)．]\s?(?=\S)|[（(][一二三四五六七八九十]+[）)]"
                  r"|[一二三四五六七八九十]+、|[壹貳參肆伍陸柒捌玖拾]+、|[①-⑳])")
H_PAT = [(re.compile(r"^[壹貳參肆伍陸柒捌玖拾]+、"), 2), (re.compile(r"^[一二三四五六七八九十]+、"), 3),
         (re.compile(r"^[（(][一二三四五六七八九十]+[）)]"), 4)]
SENT_END = tuple("。！？；!?;")
LABEL = re.compile(r"^([㐀-鿿A-Za-z][㐀-鿿A-Za-z/&＆]{1,6}) (\S.*)$")  # 卡片標籤 2–7 字
# i06 頁面區塊短標籤（不贅字）：只用這三種＋頁標題「第 N 頁」
LBL_PAGE, LBL_NOTE = "頁碼：", "備註："
FIG_LBL = re.compile(r"^((?:[-*+]|\d{1,9}[.)])\s+)?圖片([一二三四五六七八九十]+)[:：]\s*(.*)$")  # i07：只配其正上方裁圖
LIST_ITEM = re.compile(r"^\s{0,3}(?:[-*+]|\d{1,9}[.)])(?:\s|$)")
LABEL_LINE = re.compile(r"^(?:頁碼|備註|圖片[一二三四五六七八九十]+)[:：]")
NOTE_SELF = re.compile(r"^(?:(?:備註|附註|註)\s*[\d一二三四五六七八九十]*\s*[:：]|※)")  # 原文已自帶「註：」「※」⇒ 不再加「備註：」
NOTE_MARK = re.compile(r"^[※＊*]")
ZH_DIGITS = "零一二三四五六七八九"


def zh_num(k):
    """1→一、10→十、12→十二、20→二十（圖片編號）。"""
    if k < 10:
        return ZH_DIGITS[k]
    t, o = divmod(k, 10)
    return ("" if t == 1 else ZH_DIGITS[t]) + "十" + (ZH_DIGITS[o] if o else "")


def fig_label(k):
    return f"圖片{zh_num(k)}："


def zh_val(z):
    """「十二」→12（fig_label 反解）。"""
    if "十" in z:
        t, _, o = z.partition("十")
        return (ZH_DIGITS.index(t) if t else 1) * 10 + (ZH_DIGITS.index(o) if o else 0)
    return ZH_DIGITS.index(z)


def img_tag(src, alt):
    """i07 ImageLinkLaw：圖一律寫 HTML <img>，src＝原樣相對路徑（不做百分號編碼）。
    Markdown 圖片語法 ![](…) 經 markdown-it 正規化成 %XX 後，Markdown Preview Enhanced（crossnote）再把它當檔名
    pathToFileURL 一次 ⇒ %25XX 雙重編碼，含空格／中文／全形括號的路徑全部破圖；<img> 原樣傳遞則不受影響。"""
    return f'<img src="{html.escape(src, quote=True)}" alt="{html.escape(alt, quote=True)}">'


def note_md(t):
    """備註段落 md：原文已以「註／備註／附註：」起頭 ⇒ 原樣；否則加「備註：」。"""
    return esc(t) if NOTE_SELF.match(t.strip()) else LBL_NOTE + esc(t)


NUMTOK = re.compile(r"^([≥≦≤<>~約＋+]?\s?[\d][\d,.]*\s?(?:%|×|倍|萬元|千元|億元|元|家|人次|人|天|分鐘|秒|小時|項|件|場|年|個月|月|筆)?)(?=\s|$)")


def is_pua(c):
    return 0xE000 <= ord(c) <= 0xF8FF


def bullet_of(t):
    """行首項目符號字形 ⇒ (glyph, 其後文字)；否則 (None, t)。"""
    s = t.lstrip()
    if s and (s[0] in BULLET or is_pua(s[0])) and len(s) > 1:
        return s[0], s[1:].lstrip()
    return None, t


def _with_glyph(provs, g):
    """項目符號字形改由清單標記承載：字形記入該行 provenance（bullet_glyph），可還原。"""
    pv = [dict(x) if isinstance(x, dict) else x for x in provs]
    if g and pv and isinstance(pv[0], dict):
        pv[0]["bullet_glyph"] = g
    return pv


def esc(t):
    """Markdown 行內跳脫：只加反斜線，不改字。"""
    t = t.replace("\\", "\\\\").replace("*", "\\*").replace("`", "\\`")
    t = re.sub(r"(?<![\w㐀-鿿])_|_(?![\w㐀-鿿])", r"\\_", t)
    t = re.sub(r"<(?=[A-Za-z/!?])", "&lt;", t)
    t = re.sub(r"~~", r"\\~\\~", t)
    t = re.sub(r"^(\s*)([#>|])", r"\1\\\2", t)
    t = re.sub(r"^(\s*)([-+])(\s)", r"\1\\\2\3", t)
    t = re.sub(r"^(\s*\d{1,9})([.)])(\s)", r"\1\\\2\3", t)
    t = re.sub(r"^(\s*)(={3,}|-{3,})\s*$", r"\1\\\2", t)
    return t


def cell_esc(t):
    """表格格內：只做行內跳脫（格內不會觸發行首區塊語法）。"""
    t = t.replace("\\", "\\\\").replace("*", "\\*").replace("`", "\\`")
    t = re.sub(r"(?<![\w\u3400-\u9fff])_|_(?![\w\u3400-\u9fff])", r"\\_", t)
    t = re.sub(r"<(?=[A-Za-z/!?])", "&lt;", t)
    return t.replace("|", "\\|")


def join_wrap(a, b):
    """續接換行：CJK 相接不加空白，否則一個空白（英文斷行）。"""
    if not a:
        return b
    if not b:
        return a
    if (HAN.match(a[-1]) and b[0].isascii() and b[0].isalnum()) or \
            (HAN.match(b[0]) and a[-1].isascii() and a[-1].isalnum()):
        return a + " " + b  # 中英數間空格（CJK 排版律）
    if CJK.match(a[-1]) or CJK.match(b[0]):
        return a + b
    if a.endswith("-") and a[-2:-1].isalpha():
        return a + b
    return a + " " + b


def heading_level(text, size, body, bold=False, title=False):
    """字級比（≥1.6×→2、≥1.25×→3）＋中文公文序號（壹、→2／一、→3／(一)→4，限短行）。0＝非標題。
    title＝頁標題帶（hybrid_extract.order_items 判定：大字且位於所有內容之上）⇒ 2（該頁最高層）。"""
    t = text.strip()
    if not t or len(t) > 40 or t.endswith(SENT_END) or "，" in t or "。" in t:
        return 0
    if title:
        return 2
    lv = 2 if size >= 1.6 * body else (3 if size >= 1.25 * body else 0)
    for rx, pl in H_PAT:
        if rx.match(t) and len(t) <= 30:
            if lv:  # 大字＋公文序號：序號階層優先保持單調（壹 ＞ 一、 ＞ (一)），字級只把層級往上提
                return max(lv, pl - 1)
            return pl if (bold or len(t) <= 16) else 0
    if lv and (sum(ch.isdigit() for ch in t) > 0.4 * len(t.replace(" ", "")) or NUMTOK.match(t)):
        return 0  # 大數字（KPI 卡）不是標題
    return lv


def _label_counts(texts):
    cnt = {}
    for t in texts:
        m = LABEL.match(t.strip())
        if m and HAN.search(m.group(1)):  # 只認含漢字的標籤（「Agent A／B」這類英文字頭不算）
            cnt[m.group(1)] = cnt.get(m.group(1), 0) + 1
    return cnt


def _is_card_line(t, labels):
    m = LABEL.match(t)
    return bool(m and HAN.search(m.group(1)) and (labels.get(m.group(1), 0) >= 2 or NUMTOK.match(m.group(2))))


def emphasize(t, labels):
    """清單行的「標籤 值」：同頁重複出現的行首標籤、或標籤後緊接數字（KPI 卡：大數字＋標籤）⇒ 粗體。"""
    m = LABEL.match(t)
    if not m:
        return esc(t)
    lab, rest = m.group(1), m.group(2)
    if not HAN.search(lab):
        return esc(t)
    nm = NUMTOK.match(rest)
    if labels.get(lab, 0) >= 2 or nm:
        if nm:
            num = nm.group(1).strip()
            tail = rest[len(nm.group(1)):]
            return f"**{esc(lab)}** **{esc(num)}**{esc(tail)}"
        return f"**{esc(lab)}** {esc(rest)}"
    return esc(t)


# ------------------------------------------------------------------ text／hybrid 頁
def flow_blocks(lines, body):
    """lines：閱讀順序；每項 {kind: line|table|img|fig, text, size, bbox(x0,y0,x1,y1), bold, src, prov}。
    段落續接（wrap）：前行右緣抵欄寬右界（同欄近鄰最大 x1 − 2 字寬）、下一行同欄左緣、垂直間距 ≤ 0.9 行高、字級相近，
    且下一行不是標題／清單／序號起頭 ⇒ 併成同一段。2 行以上連續短行（未換行、非句末）⇒ 清單。"""
    labels = _label_counts([L["text"] for L in lines if L.get("kind") == "line"])
    out = []
    i, n = 0, len(lines)
    txt = [L for L in lines if L.get("kind") == "line"]

    def right_edge(L):
        """欄寬右界＝同欄近鄰行的最大 x1。i08：頁首尾（跨頁重複 furn 行）不屬任何欄，不納入——p13 頁尾
        「示範管理署 Administration…」x1 比卡片欄寬 25pt，把「承諾對於…或專案／獎勵金…」誤判為手動斷行。"""
        x0, y0, x1, y1 = L["bbox"]
        s = L["size"]
        cand = [M["bbox"][2] for M in txt if not M.get("furn") and abs(M["bbox"][1] - y0) <= 12 * s and M["bbox"][0] < x1 and
                M["bbox"][2] > x0 and abs(M["size"] - s) <= 0.2 * s and M is not L and
                abs(M["bbox"][0] - x0) <= 3 * s]
        return max(cand + [x1])

    def starts_item(L):
        t = L["text"].strip()
        return bullet_of(t)[0] is not None or bool(ENUM.match(t))

    def head(L):
        if L.get("nohead"):
            return 0  # i07：圖示／徽章／卡片圖上的 OCR 字（非可標圖片）流入正文，不升標題
        return heading_level(L["text"], L["size"], body, L.get("bold"), L.get("title", False))

    while i < n:
        L = lines[i]
        k = L.get("kind")
        if k != "line":
            b = {kk: vv for kk, vv in L.items() if kk not in ("kind", "bbox", "size", "src", "text")}
            b["prov"] = [it.get("prov") for it in L["items"]] if k == "figtext" else [L.get("prov")]
            out.append(b)
            i += 1
            continue
        lv = 0 if L.get("note") else head(L)

        def joinable(cur, N, first):
            cx0, cy0, cx1, cy1 = cur["bbox"]
            nx0, ny0, nx1, ny1 = N["bbox"]
            s = cur["size"]
            same_col = abs(nx0 - cx0) <= 1.5 * s or (first and abs(cx0 - nx0) <= 4.5 * s) or \
                abs((nx0 + nx1) - (cx0 + cx1)) / 2 <= 1.5 * s  # 置中對齊（表格標籤欄）
            close = 0 <= ny0 - cy1 <= 0.9 * (cy1 - cy0) + 2 or (ny0 - cy0 > 0.3 * (cy1 - cy0) and ny0 < cy1)
            # 排版斷行判準：下一行首字（CJK 一字／英文一詞）放得進本行剩餘空間 ⇒ 作者手動斷行，不續接
            nt = N["text"].strip()
            # 首「斷行單位」：英文一詞或 CJK 一字，連同其後避頭標點（）」、，。等不得置於行首，排版會一起帶走）
            m0 = re.match(r"[（(「『【]?(?:[A-Za-z0-9][\w.,/&+\-]*|.)[）)」』】、，。；：！？,.;:!?%]*", nt)
            fw = (nx1 - nx0) * len(m0.group(0)) / max(len(nt), 1) if m0 else s
            wrapped = right_edge(cur) - cx1 < fw + 1.0 * s and (cx1 - cx0) >= 8 * s
            cont = cur["text"].rstrip().endswith(("、", "，", ",", "（", "(", "「", "—", "-", "／", "/", "＋", "+", "與", "及"))
            return (same_col and close and abs(N["size"] - s) <= 0.15 * s and (wrapped or cont)
                    and not head(N) and not starts_item(N) and N.get("bold") == cur.get("bold")
                    and N.get("src") == cur.get("src") and bool(N.get("note")) == bool(cur.get("note")))
        para, provs = L["text"].strip(), [L.get("prov")]
        cur = L
        j = i + 1
        while j < n and lines[j].get("kind") == "line" and joinable(cur, lines[j], j == i + 1) and \
                (not lv or len(lines[j]["text"].strip()) <= 24):
            para = join_wrap(para, lines[j]["text"].strip())
            provs.append(lines[j].get("prov"))
            cur = lines[j]
            j += 1
        if L.get("note"):  # 小字附註（i06）：「備註：」＋原文；不進標題／清單判定
            out.append({"k": "p", "text": para, "md": note_md(para), "note": True, "prov": provs})
            i = j
            continue
        if lv:  # 標題（含換行續接的第二行）
            out.append({"k": "h", "level": lv, "text": para, "prov": provs})
            i = j
            continue
        out.append({"k": "p", "text": para, "bold": L.get("bold") and len(para) <= 40, "item": starts_item(L),
                    "short": not para.endswith(SENT_END) and len(para) <= 60,
                    "geo": (L["bbox"][0], L["size"]), "prov": provs})
        i = j
    # 段落 → 清單：項目符號／序號起頭者，或 ≥2 連續短段（同 x0 同字級）
    res, k = [], 0
    while k < len(out):
        b = out[k]
        if b.get("k") != "p" or b.get("note"):
            res.append(b)
            k += 1
            continue
        if not b["item"] and b["text"].rstrip().endswith(("：", ":")) and k + 1 < len(out) and \
                out[k + 1].get("k") == "p" and out[k + 1]["item"]:
            res.append({"k": "p", "text": b["text"], "md": esc(b["text"]), "prov": b["prov"]})  # 清單引言
            k += 1
            continue
        run = [b]
        m = k + 1
        if b["item"] or b["short"]:
            while m < len(out) and out[m].get("k") == "p" and not out[m].get("note") and \
                    abs(out[m]["geo"][0] - b["geo"][0]) <= 1.5 * b["geo"][1] and \
                    abs(out[m]["geo"][1] - b["geo"][1]) <= 0.15 * b["geo"][1] and \
                    (out[m]["item"] or out[m]["short"]):
                run.append(out[m])
                m += 1
        as_list = b["item"] or len(run) >= 2
        for r in (run if as_list else [b]):
            if as_list:
                g, rest = bullet_of(r["text"])
                pv = _with_glyph(r["prov"], g)
                res.append({"k": "li", "text": rest, "md": emphasize(rest, labels), "prov": pv})
            else:
                res.append({"k": "p", "text": r["text"],
                            "md": f"**{esc(r['text'])}**" if r.get("bold") else esc(r["text"]), "prov": r["prov"]})
        k = k + len(run) if as_list else k + 1
    return res


# ------------------------------------------------------------------ image 頁（VLM）
MD_LINE = re.compile(r"^\s*(#{1,6}\s|[-*+]\s|\d+[.)]\s|\||<table|</?t[rdh]|\\\[|\$\$|>\s|```)")


def vlm_blocks(vlines, geo, body_h):
    """vlines：VLM 原始行（含 xcheck 插回之 OCR 行，項目 {text, src, prov}）；geo[i]＝該行對到的 OCR 行高（pt，None＝無）。
    VLM 自帶的 Markdown（標題／清單／表格／公式）原樣保留（HTML 表格無合併格 ⇒ 轉 GFM）；純文字行依 OCR 行高定標題、
    空行切卡片，卡片內 ≥2 行 ⇒ 清單（標籤／大數字粗體）。"""
    out, i = [], 0
    labels = _label_counts([v["text"] for v in vlines])
    big = sorted({g for g in geo if g}, reverse=True)
    top = big[0] if big else 0
    # 卡片切分
    cards, cur = [], []
    while i < len(vlines):
        v = vlines[i]
        t = v["text"]
        if t.strip().lower().startswith("<table"):
            j = i
            buf = []
            while j < len(vlines):
                buf.append(vlines[j])
                if "</table>" in vlines[j]["text"].lower():
                    break
                j += 1
            if cur:
                cards.append(cur)
                cur = []
            cards.append([{"text": "\n".join(b["text"] for b in buf), "src": "vlm", "table": True,
                           "prov": [b.get("prov") for b in buf], "g": None}])
            i = j + 1
            continue
        if not t.strip():
            if cur:
                cards.append(cur)
                cur = []
        else:
            cur.append(dict(v, g=geo[i]))
        i += 1
    if cur:
        cards.append(cur)
    for card in cards:
        if card[0].get("table"):
            g = html_table_to_gfm(card[0]["text"])
            out.append({"k": "table", "md": g or card[0]["text"], "prov": card[0]["prov"], "html": g is None})
            continue
        items = []
        for v in card:
            t = v["text"].rstrip()
            if MD_LINE.match(t):
                items.append({"k": "md", "text": t, "prov": [v.get("prov")]})
                continue
            h = v.get("g")
            lv = 0
            if h and body_h and len(t.strip()) <= 60 and not t.strip().endswith(SENT_END):
                if h >= 1.6 * body_h:
                    lv = 2
                elif h >= 1.25 * body_h:
                    lv = 3
                if lv and h < top * 0.8 and lv == 2:
                    lv = 3
                if lv and sum(ch.isdigit() for ch in t) > 0.5 * len(t.strip()):
                    lv = 0
                if lv and _is_card_line(t.strip(), labels):
                    lv = 0  # KPI 卡（標籤＋大數字）／同頁重複標籤行 ⇒ 清單，不當標題
            if lv:
                items.append({"k": "h", "level": lv, "text": t.strip(), "prov": [v.get("prov")]})
            else:
                items.append({"k": "x", "text": t.strip(), "prov": [v.get("prov")]})
        plain = [x for x in items if x["k"] == "x"]
        # 卡片首行（後接 ≥2 行內文）且較短 ⇒ 卡片小標（粗體段落）
        for x in items:
            if x["k"] == "x":
                break
        for idx, x in enumerate(items):
            if x["k"] != "x":
                out.append(x if x["k"] != "md" else {"k": "md", "text": x["text"], "prov": x["prov"]})
                continue
            if len(plain) >= 2:
                g, rest = bullet_of(x["text"])
                pv = _with_glyph(x["prov"], g)
                out.append({"k": "li", "text": rest, "md": emphasize(rest, labels), "prov": pv})
            else:
                out.append({"k": "p", "text": x["text"], "md": esc(x["text"]), "prov": x["prov"]})
        out.append({"k": "sep"})
    return out


# ------------------------------------------------------------------ HTML table → GFM
def html_table_to_gfm(html):
    if re.search(r"(rowspan|colspan)\s*=\s*\"?([2-9]|\d{2,})", html, re.I):
        return None
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, flags=re.S | re.I)
    grid = []
    for r in rows:
        cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, flags=re.S | re.I)
        grid.append([re.sub(r"\s*<br\s*/?>\s*", "<br>", re.sub(r"<(?!br)[^>]+>", "", c)).strip() for c in cells])
    if not grid or not grid[0]:
        return None
    C = max(len(r) for r in grid)
    out = []
    for i, r in enumerate(grid):
        r = r + [""] * (C - len(r))
        out.append("| " + " | ".join(c.replace("|", "\\|") for c in r) + " |")
        if i == 0:
            out.append("|" + "---|" * C)
    return "\n".join(out)


# ------------------------------------------------------------------ render
def render(blocks, link=lambda p: p):
    """blocks → md 行。link(path)：圖檔相對連結（convert --link-prefix）。"""
    out, prev, mark, last_list_end = [], None, "-", -9
    for b in blocks:
        k = b.get("k")
        if k == "sep":
            prev = None
            continue
        if k == "li":
            if prev not in ("li",):
                out.append("")
                if last_list_end == len(out) - 1:
                    mark = "*" if mark == "-" else "-"  # 緊鄰的兩張卡片：換清單符號 ⇒ 兩個緊湊清單，不併成鬆散清單
                else:
                    mark = "-"
            out.append(f"{mark} " + b.get("md", esc(b["text"])))
            last_list_end = len(out)
        elif k == "h":
            out += ["", "#" * b["level"] + " " + esc(b["text"])]
        elif k == "p":
            out += ["", b.get("md", esc(b["text"]))]
        elif k == "md":
            if prev not in ("md",):
                out.append("")
            out.append(b["text"])
        elif k == "table":
            out += ["", b["md"]]
        elif k in ("img", "fig"):
            if not b.get("path"):
                continue  # 未存圖（無 --image-dir）：只記 provenance
            out += ["", img_tag(link(b["path"]), b.get("alt", "fig"))]
        elif k == "figtext":  # i07：可裁嵌入圖 ⇒ 正上方嵌裁圖，下接「圖片N：」＋該圖文字（單行同列、多行成清單）
            its = [x["text"].strip() for x in b["items"] if x["text"].strip()]
            if not its:
                continue
            if b.get("path"):
                out += ["", img_tag(link(b["path"]), b["label"].rstrip("：:"))]
            if len(its) == 1:
                out += ["", b["label"] + esc(its[0])]
            else:
                out += ["", b["label"], ""] + [f"- {esc(x)}" for x in its]
        elif k == "pagenum":
            out += ["", LBL_PAGE + esc(b["text"])]
        elif k == "skip":
            continue
        prev = k
    out.append("")
    # 壓掉多餘空行
    res = []
    for ln in out:
        if ln == "" and res and res[-1] == "":
            continue
        res.append(ln)
    while res and res[0] == "":
        res.pop(0)
    return res


def _kind(ln):
    s = ln.strip()
    if not s:
        return "blank"
    if LIST_ITEM.match(ln):
        return "li"
    if ln.startswith(("  ", "\t")):
        return "cont"  # 縮排續行（清單子項／續段）
    if LABEL_LINE.match(s):
        return "label"
    if s.startswith("|"):
        return "table"
    return "text"


def fix_spacing(lines):
    """i07 BlockSpacingLaw（純加空行、不改字）：標籤段（頁碼／圖片N／備註）前後必空行；清單與非清單段之間必空行
    ——否則 CommonMark 會把清單後緊接的非清單行當成最後一個清單項的 lazy continuation（p18「圖片五：」縮進清單）。
    標籤後接清單時，標籤與清單之間亦空行（標籤＝段落，清單另起）。code fence 內不動。"""
    out, fence, prev = [], False, "blank"
    for ln in lines:
        if ln.lstrip().startswith("```"):
            fence = not fence
        k = "text" if fence else _kind(ln)
        need = (k == "label" and prev != "blank") or (prev == "label" and k != "blank") or \
               (k in ("text", "table") and prev in ("li", "cont")) or (k == "li" and prev in ("text", "table"))
        if need and out:
            out.append("")
        out.append(ln)
        prev = k
    return out


def spacing_violations(lines):
    """verify_twin BlockSpacing 用：回傳 [(行號, 類型, 行)]（行號 1 起）。"""
    bad, fence, prev, pl = [], False, "blank", ""
    for i, ln in enumerate(lines, 1):
        if ln.lstrip().startswith("```"):
            fence = not fence
        k = "text" if fence else _kind(ln)
        if k in ("text", "table", "label") and prev in ("li", "cont"):
            bad.append((i, "lazy_continuation", ln))
        elif k == "label" and prev != "blank":
            bad.append((i, "label_no_blank_before", ln))
        elif prev == "label" and k != "blank":
            bad.append((i, "label_no_blank_after", ln))
        prev, pl = k, ln
    return bad


def separate_lists(lines):
    """lines 中 None＝「此處原有分界」（被去掉的標籤）。由分界起頭的清單（原標籤內容）與其前後以空行相鄰的清單
    換清單符號（- ↔ *），兩個緊湊清單不併成一個鬆散清單（p21「0／MIT Open Source」與下方「核心產品…」）；其餘原樣。"""
    out, mark, prev, cut, blank, cutlist = [], "-", "blank", False, False, False
    for ln in lines:
        if ln is None:
            cut = True
            continue
        if not ln.strip():
            out.append(ln)
            blank = True
            continue
        if re.match(r"^[-*+]\s", ln):
            if prev == "li" and (cut or (blank and cutlist)):
                mark = "*" if mark == "-" else "-"
                if out and out[-1].strip():
                    out.append("")
                cutlist = cut
            elif prev != "li":
                mark, cutlist = "-", cut
            ln = mark + ln[1:]
            prev = "li"
        elif ln.startswith((" ", "\t")) and prev == "li":
            pass
        else:
            prev, cutlist = "text", False
        cut, blank = False, False
        out.append(ln)
    return out


def relabel_figs(lines, allowed):
    """B 頁片段的「圖片N：」：N 在 allowed（{N: 裁圖連結}）內 ⇒ 正上方插 <img>；否則（整頁圖頁、圖示、徽章、
    頁面上沒有可裁圖）⇒ 去掉標籤字、內容轉為正文（單行值成段落；多行清單保留，並與相鄰清單分開）。
    回傳 (新行, 統計 {kept, demoted})。"""
    out, st = [], {"kept": [], "demoted": []}
    for ln in lines:
        m = FIG_LBL.match(ln.strip())
        if not m:
            out.append(ln)
            continue
        li, z, val = m.groups()
        n = zh_val(z)
        if n in allowed:
            out += ["", img_tag(allowed[n], f"圖片{z}"), "", f"圖片{z}：{val}"]
            st["kept"].append(n)
        elif li:  # 清單項內的標籤（「- 圖片一：…」）⇒ 只去標籤字，留在原清單
            if val:
                out.append(ln[:len(ln) - len(ln.lstrip())] + li + val)
            st["demoted"].append(n)
        else:
            out.append(None)  # 分界：前後清單不可併
            if val:
                out += ["", val]
            st["demoted"].append(n)
    return separate_lists(out), st


HEAD_RE = re.compile(r"^(#{1,6})(\s+\S.*)$")


def normalize_headings(lines, base=3):
    """頁內標題層級正規化（HeadingLaw）：該頁出現的層級由高到低依序映到 ###、####…（上限 ######）；
    `#` 留給文件標題、`##` 留給「第 N 頁」。code fence 內不動。只改 # 數，不改字。"""
    fence, lv = False, set()
    for ln in lines:
        if ln.lstrip().startswith("```"):
            fence = not fence
            continue
        m = None if fence else HEAD_RE.match(ln)
        if m:
            lv.add(len(m.group(1)))
    mp = {L: min(6, base + i) for i, L in enumerate(sorted(lv))}
    out, fence = [], False
    for ln in lines:
        if ln.lstrip().startswith("```"):
            fence = not fence
            out.append(ln)
            continue
        m = None if fence else HEAD_RE.match(ln)
        out.append("#" * mp[len(m.group(1))] + m.group(2) if m else ln)
    return out


def _selftest():
    assert esc("1. 開頭") == "1\\. 開頭" and esc("# x") == "\\# x" and esc("a*b") == "a\\*b"
    assert esc("- x") == "\\- x" and esc("<br>") == "&lt;br>" and esc("snake_case") == "snake_case"
    assert join_wrap("建", "置") == "建置" and join_wrap("open", "source") == "open source"
    assert heading_level("一、公司簡介", 20, 12) == 2 and heading_level("(一)基本資料", 20, 12) == 3 and heading_level("貳、申請資格", 14, 14) == 2
    assert heading_level("一、每案以一家資訊服務業者為主提案者，該資訊", 14, 14) == 0
    assert heading_level("400 萬元", 30, 12) == 0
    L = lambda t, y, x1=300, s=12, x0=50: {"kind": "line", "text": t, "size": s, "bbox": (x0, y, x1, y + s), "src": "text"}
    bl = flow_blocks([L("標題文字", 0, 200, 24), L("本文件以一般讀者為對象，提供", 40, 500),
                      L("示範說明。", 54, 150), L("⮚第一項", 80, 120), L("⮚第二項", 94, 120),
                      L("創立日期：民國100年", 120, 200), L("負責人：王某", 134, 160)], 12)
    r = render(bl)
    assert "## 標題文字" in r, r
    assert "本文件以一般讀者為對象，提供示範說明。" in r, r
    assert "- 第一項" in r and "- 第二項" in r, r
    assert "- 創立日期：民國100年" in r and "- 負責人：王某" in r, r
    # i08：頁尾（furn）比欄寬長，不得把欄內換行誤判成手動斷行
    ft = [L("說明對於完成示範步驟之讀者，提供延伸閱讀或範例", 400, 450, 11, 200), L("附錄檔，方便大家查閱。", 413, 330, 11, 200),
          dict(L("示範管理署 Demo Agency for Public Samples, demo", 480, 480, 12, 190), furn=True)]
    assert render(flow_blocks(ft, 12))[0] == "說明對於完成示範步驟之讀者，提供延伸閱讀或範例附錄檔，方便大家查閱。", render(flow_blocks(ft, 12))
    vb = vlm_blocks([{"text": "大標題"}, {"text": ""}, {"text": "問題對照 流程無紀錄"}, {"text": "核心技術 Whisper"},
                     {"text": ""}, {"text": "問題對照 紙本"}, {"text": "示範資料 20 筆 一般讀者"},
                     {"text": "<table><tr><th>a</th><th>b</th></tr><tr><td>1</td><td>2</td></tr></table>"}],
                    [30, None, 10, 10, None, 10, 10, None], 10)
    r = render(vb)
    assert "## 大標題" in r and "- **問題對照** 流程無紀錄" in r and "* **示範資料** **20 筆** 一般讀者" in r, r
    assert "| a | b |" in "\n".join(r), r
    assert normalize_headings(["# 大", "x", "## 中", "### 小"]) == ["### 大", "x", "#### 中", "##### 小"]
    assert normalize_headings(["## a", "#### b"]) == ["### a", "#### b"] and zh_num(12) == "十二" and zh_num(20) == "二十"
    r = render([{"k": "figtext", "label": fig_label(1), "items": [{"text": "服務39.8年"}]},
                {"k": "figtext", "label": fig_label(2), "items": [{"text": "a"}, {"text": "b"}]},
                {"k": "skip", "prov": [{"skipped": "logo_glyph"}]}, {"k": "pagenum", "text": "12"}])
    assert r == ["圖片一：服務39.8年", "", "圖片二：", "", "- a", "- b", "", "頁碼：12", ""], r
    nl = [dict(L("資料來源：經濟部統計處", 300, 200, 9), note=True), dict(L("註：資料截至 6 月", 320, 200, 9), note=True)]
    assert render(flow_blocks(nl, 12)) == ["備註：資料來源：經濟部統計處", "", "註：資料截至 6 月", ""], render(flow_blocks(nl, 12))
    # i07：圖片標籤配裁圖、BlockSpacing、B 頁標籤去留
    r = render([{"k": "figtext", "label": fig_label(1), "path": "p3-10-20.jpg", "items": [{"text": "aws"}]}],
               lambda q: "../resources/a b/" + q)
    assert r == ['<img src="../resources/a b/p3-10-20.jpg" alt="圖片一">', "", "圖片一：aws", ""], r
    p18 = ["圖片四：", "- 昂貴 / 鎖定", "- 導入緩慢", "圖片五：", "- 複雜 / 緩慢", "圖片六：", "- 安全", "頁碼：18"]
    assert spacing_violations(p18), "p18 型 lazy continuation 應被偵測"
    fx = fix_spacing(p18)
    assert not spacing_violations(fx) and fx[:5] == ["圖片四：", "", "- 昂貴 / 鎖定", "- 導入緩慢", ""], fx
    dm, st = relabel_figs(p18, {})
    dm = fix_spacing(dm)
    assert "圖片" not in "".join(dm) and st["demoted"] == [4, 5, 6] and not spacing_violations(dm), dm
    assert dm == ["- 昂貴 / 鎖定", "- 導入緩慢", "", "* 複雜 / 緩慢", "", "- 安全", "", "頁碼：18"], dm
    kp, st = relabel_figs(["### 標題", "圖片一：GPU", "圖片二：WINNER"], {1: "../r/p9-1-2.jpg"})
    kp = fix_spacing(kp)
    assert kp == ["### 標題", "", '<img src="../r/p9-1-2.jpg" alt="圖片一">', "", "圖片一：GPU", "", "WINNER"], kp
    dl, st = relabel_figs(["- 甲", "- 圖片一：資安防護", "- 乙"], {})
    assert dl == ["- 甲", "- 資安防護", "- 乙"] and st["demoted"] == [1], dl
    d2, _ = relabel_figs(["圖片一：", "- 0", "- MIT", "", "- 核心產品", "- 授權"], {})
    assert d2 == ["- 0", "- MIT", "", "* 核心產品", "* 授權"], d2
    assert zh_val("十二") == 12 and zh_val("二十") == 20 and zh_val("七") == 7
    print("md_struct selftest OK")
    return 0


if __name__ == "__main__":
    import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # noqa: E702
    import cli_common as cli  # Law 22 shared shell (same dir)
    sys.exit(cli.selftest_cli("md_struct.py", __doc__, _selftest))
