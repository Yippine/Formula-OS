"""note-revise 標記層：色碼常數、標記產生／解析、Accept／Reject、標籤檢查、詞元化與詞元 diff。

標記格式（固定，Accept／Reject／下游 note-to-pdf、note-to-docx 皆以此為準；屬性順序 class → data-* → style）：
  <span class="rev-new" style="color:#1E88E5">X</span>｜rev-prev 同理｜<del class="rev-del" style="color:#D32F2F">X</del>
  attn：<span class="attn" …>、<span class="attn rev-new" …>、<del class="rev-del attn" …>（紫優先）
  整塊增刪加 data-rev="block"；標籤行加 data-rev="label"（刪除區塊標籤另加 data-rev-block="fence|html"）。
diff_segments 移植自 docx-revise rebase_lib.diff_segments（D1 deferred：兩包共用庫待包界確定後抽出）。
"""
import difflib
import re
from dataclasses import dataclass

MD_COLORS = {"Deleted": "#D32F2F", "New": "#1E88E5", "Prev": "#388E3C", "Attention": "#A855F7"}
# 待審模式（pending，單檔原地標記；使用者 261130 原話：新異動藍底、刪改原文黃底刪除線）＝底色主題；字色固定深色，深色預覽主題下仍可讀
MD_BG = {"Deleted": "#FFFF00", "New": "#66CCFF", "Prev": "#B6F2B6"}
MD_BG_FG = "#1F1F1F"
THEME = {"name": "color"}   # color（版本鏈字色）｜bg（待審底色）；set_theme 切換


def set_theme(name):
    assert name in ("color", "bg")
    THEME["name"] = name


def style_of(kind, attn, theme=None):
    """標記的 style 值（不含引號）。color 主題＝字色；bg 主題＝底色＋固定字色（attn 時字色紫）。"""
    th = theme or THEME["name"]
    if th == "bg" and kind is not None:
        return f"background-color:{MD_BG[kind]};color:{MD_COLORS['Attention'] if attn else MD_BG_FG}"
    return f"color:{MD_COLORS['Attention'] if attn else MD_COLORS[kind]}"
CLS = {"Deleted": "rev-del", "New": "rev-new", "Prev": "rev-prev"}
_KIND_OF = {"rev-del": "Deleted", "rev-new": "New", "rev-prev": "Prev"}

# 標記內文允許夾「空的非標記 span」（pandoc 書籤錨點 <span id=… class="anchor"></span>），不致把外層提早收尾
_INNER = r'((?:<span(?![^>]*class="(?:attn|rev-))[^>]*></span>|.)*?)'
TAG = re.compile(r'<(span|del) class="([^"]*)"((?: data-[a-z-]+="[^"]*")*) style="((?:background-color:#[0-9A-Fa-f]{6};)?color:#[0-9A-Fa-f]{6})">' + _INNER + r'</\1>')
ATTN_SPAN = re.compile(r'<span class="attn" style="color:#A855F7">' + _INNER + r'</span>')
OLD_ATTN = re.compile(r'\[([^\[\]\n]+)\]\{\.attn\}')
LABEL_LINE = re.compile(r'^\s*<(span|del) class="[^"]*" data-rev="label"[^>]*>(.*)</\1>\s*$')
BLOCK_LABEL_TEXT = re.compile(r'^〔[新刪前]〕以下')
IMG_LINE = re.compile(r'^\s*!\[([^\]\n]*)\]\(<?([^<>\n]+?)>?\)\s*$')  # 路徑可含空格、中文、括號（角括號寫法）
FENCE_OPEN = re.compile(r'^(\s*)(`{3,}|~{3,})')
HTML_BLOCK = re.compile(r'^\s{0,3}<(?:/?(?:div|table|thead|tbody|tr|td|th|details|summary|pre|p|ul|ol|li|section|center|figure|'
                        r'figcaption|iframe|video|audio|script|style|h[1-6]|blockquote)\b|!--)', re.I)
TSEP = re.compile(r'^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$')
PREFIX_ONLY = re.compile(r'^\s*(?:#{1,6}\s*|(?:>\s*)+|(?:[-*+]|\d+[.)])\s*(?:\[[ xX]\]\s*)?|\|[\s|]*)?$')
FMT_RE = re.compile(r'\*\*|__|~~')
ATOM = (r"`[^`\n]*`|!?\[[^\]\n]*\]\([^)\n]*\)|<https?://[^>\s]+>|\$\$[^\n]+?\$\$|\$[^$\n]+\$|</?[A-Za-z][^>\n]*>|<br\s*/?>")
_TOKRE = re.compile(r"(?P<atom>" + ATOM + r")|(?P<fmt>\*\*|__|~~)|(?P<w>[A-Za-z0-9_]+|\s+|.)", re.S)
SIM_MIN = 0.5


# ---------- 標記產生 ----------
def open_tag(kind, attn, block=False, label=False, label_block=None):
    """kind∈{None,'New','Prev','Deleted'}；attn＝紫優先（顏色取紫，class 保留狀態）。"""
    if kind is None and not attn:
        return ""
    tag = "del" if kind == "Deleted" else "span"
    if kind == "Deleted":
        cls = "rev-del attn" if attn else "rev-del"
    elif kind is None:
        cls = "attn"
    else:
        cls = f"attn {CLS[kind]}" if attn else CLS[kind]
    data = ' data-rev="label"' if label else (' data-rev="block"' if block else "")
    if label and label_block:
        data += f' data-rev-block="{label_block}"'
    return f'<{tag} class="{cls}"{data} style="{style_of(kind, attn)}">'


def close_tag(kind):
    return "</del>" if kind == "Deleted" else "</span>"


def render_runs(runs, block=False):
    """runs＝[(text, kind, attn)]；相鄰同 (kind, attn) 合併；kind=None 且非 attn → 原文。"""
    merged = []
    for t, k, a in runs:
        if not t:
            continue
        if merged and merged[-1][1] == k and merged[-1][2] == a:
            merged[-1][0] += t
        else:
            merged.append([t, k, a])
    out = []
    for t, k, a in merged:
        if k is None and not a:
            out.append(t)
        else:
            out.append(open_tag(k, a, block=block and k is not None) + t + close_tag(k))
    return "".join(out)


def needs_wrap(path):
    """圖片／連結路徑含空白或括號時須用 <…> 包住。"""
    return any(c in path for c in " ()")


def normalize_attn(line):
    return OLD_ATTN.sub(lambda m: f'<span class="attn" style="color:{MD_COLORS["Attention"]}">{m.group(1)}</span>', line)


def strip_attn(s):
    """剝除 attn 標記（舊式與 span），留內文。"""
    return ATTN_SPAN.sub(lambda m: m.group(1), OLD_ATTN.sub(lambda m: m.group(1), s))


# ---------- Accept / Reject ----------
def _kind_of(cls):
    cl = cls.split()
    for c, k in _KIND_OF.items():
        if c in cl:
            return k, "attn" in cl
    return None, "attn" in cl


def _inline(line, mode):
    def sub(m):
        _tag, cls, _data, _color, inner = m.groups()
        k, attn = _kind_of(cls)
        if k is None:
            return m.group(0)
        keep = (k == "Deleted") == (mode == "reject")
        if not keep:
            return ""
        return f'<span class="attn" style="color:{MD_COLORS["Attention"]}">{inner}</span>' if attn else inner
    return TAG.sub(sub, line)


def _skip_block(lines, i):
    """標籤行之後的圍欄／HTML 區塊整塊略過，回傳新索引。"""
    if i >= len(lines):
        return i
    m = FENCE_OPEN.match(lines[i])
    if m:
        ch, ln = m.group(2)[0], len(m.group(2))
        j = i + 1
        while j < len(lines) and not re.match(r'^\s*' + re.escape(ch) + '{' + str(ln) + r',}\s*$', lines[j]):
            j += 1
        return min(j + 1, len(lines))
    if HTML_BLOCK.match(lines[i]):
        j = i
        while j < len(lines) and lines[j].strip():
            j += 1
        return j
    return i


def _img_line(ln, mode, images):
    """圖片行：依 alt 前綴〔新〕〔前〕〔刪〕處理；回傳 None＝刪行，否則新行；非圖片行回傳 False。"""
    m = IMG_LINE.match(ln)
    if not m:
        return False
    alt, path = m.group(1), m.group(2)
    kind = alt[:3] if alt[:1] == "〔" and alt[2:3] == "〕" else ""
    if kind not in ("〔新〕", "〔前〕", "〔刪〕"):
        return False
    drop = (kind == "〔刪〕") == (mode == "accept")
    if drop:
        return None
    alt = alt[3:]
    path = (images or {}).get(path, path)
    return f"![{alt}](<{path}>)" if needs_wrap(path) else f"![{alt}]({path})"


def _transform(body, mode, images):
    lines, out, i, fence = body.split("\n"), [], 0, None
    while i < len(lines):
        ln = lines[i]
        if fence:
            out.append(ln)
            if re.match(r'^\s*' + re.escape(fence[0]) + '{' + str(len(fence)) + r',}\s*$', ln):
                fence = None
            i += 1
            continue
        lm = LABEL_LINE.match(ln)
        if lm:
            is_del = lm.group(1) == "del"
            i += 1
            if BLOCK_LABEL_TEXT.match(lm.group(2)) and ((mode == "accept") == is_del):
                i = _skip_block(lines, i)
            continue
        fm = FENCE_OPEN.match(ln)
        if fm:
            fence = fm.group(2)
            out.append(ln)
            i += 1
            continue
        r = _img_line(ln, mode, images)
        i += 1
        if r is None:
            continue
        if r is not False:
            out.append(r)
            continue
        new = _inline(ln, mode)
        if 'data-rev="block"' in ln and PREFIX_ONLY.match(new):
            continue
        out.append(new)
    return "\n".join(_drop_orphan_tsep(out))


def _drop_orphan_tsep(out):
    res = []
    for ln in out:
        if "|" in ln and TSEP.match(ln) and not (res and res[-1].lstrip().startswith("|") and not TSEP.match(res[-1])):
            continue
        res.append(ln)
    return res


def accept(body, images=None):
    return _transform(body, "accept", images)


def reject(body, images=None):
    return _transform(body, "reject", images)


# ---------- 標籤檢查（verify c／d） ----------
def check_marks(body, mode):
    errs, fence = [], None
    for no, ln in enumerate(body.split("\n"), 1):
        if fence:
            if re.match(r'^\s*' + re.escape(fence[0]) + '{' + str(len(fence)) + r',}\s*$', ln):
                fence = None
            continue
        fm = FENCE_OPEN.match(ln)
        if fm:
            fence = fm.group(2)
            continue
        for m in TAG.finditer(ln):
            tag, cls, _d, color, inner = m.groups()
            k, attn = _kind_of(cls)
            if k is None and not attn:
                continue
            th = "bg" if color.startswith("background-color:") else "color"
            want = style_of(k, attn, th)
            if color.upper() != want.upper():
                errs.append(f"L{no}: class「{cls}」樣式 {color} 應為 {want}")
            if (k == "Deleted") != (tag == "del"):
                errs.append(f"L{no}: class「{cls}」標籤名 <{tag}> 不符")
            if re.search(r'<(?:span|del) class="(?:attn|rev-)', inner):
                errs.append(f"L{no}: 標記巢狀")
            if mode == "iterative" and k == "Prev":
                errs.append(f"L{no}: iterative 不應出現 rev-prev")
        rest = TAG.sub("", ln)
        if re.search(r'<(?:span|del) class="(?:attn|rev-)', rest):
            errs.append(f"L{no}: 標籤未成對或跨行（開標籤無對應收尾）")
        if rest.count("</del>") > 0:
            errs.append(f"L{no}: 多餘的 </del>")
        if rest.count("</span>") > rest.count("<span"):
            errs.append(f"L{no}: 多餘的 </span>")
    return errs


# ---------- 詞元化與 diff ----------
@dataclass
class Tok:
    text: str
    kind: str   # txt | atom | fmt
    attn: bool = False


def _tok(s, attn):
    out = []
    for m in _TOKRE.finditer(s):
        k = "atom" if m.lastgroup == "atom" else "fmt" if m.lastgroup == "fmt" else "txt"
        out.append(Tok(m.group(0), k, attn))
    return out


def tokens(s):
    s = normalize_attn(s)
    out, pos = [], 0
    for m in ATTN_SPAN.finditer(s):
        out += _tok(s[pos:m.start()], False)
        out += _tok(m.group(1), True)
        pos = m.end()
    return out + _tok(s[pos:], False)


def diff_segments(a, b):
    """詞元 diff（只比 kind!='fmt'；CJK 逐字、ASCII 逐詞；夾在兩段變更間 ≤2 字的相同片段併入；純空白差異視為相同）。
    回傳 (segs, ratio)；segs＝[[tag∈{eq,chg}, a_toks, b_toks]]（a／b 皆不含 fmt）。"""
    fa, fb = [t for t in a if t.kind != "fmt"], [t for t in b if t.kind != "fmt"]
    sm = difflib.SequenceMatcher(None, [t.text for t in fa], [t.text for t in fb], autojunk=False)
    segs = [["eq" if tag == "equal" else "chg", fa[i1:i2], fb[j1:j2]] for tag, i1, i2, j1, j2 in sm.get_opcodes()]
    txt = lambda ts: "".join(t.text for t in ts)  # noqa: E731
    for sg in segs:
        if sg[0] == "chg" and not txt(sg[1]).strip() and not txt(sg[2]).strip():
            sg[0] = "eq"
    merged = []
    for i, sg in enumerate(segs):
        if (sg[0] == "eq" and 0 < i < len(segs) - 1 and len(txt(sg[2])) <= 2
                and segs[i - 1][0] == "chg" and segs[i + 1][0] == "chg"):
            sg = ["chg", sg[1], sg[2]]
        if merged and merged[-1][0] == "chg" and sg[0] == "chg":
            merged[-1][1] = merged[-1][1] + sg[1]
            merged[-1][2] = merged[-1][2] + sg[2]
        else:
            merged.append([sg[0], list(sg[1]), list(sg[2])])
    return merged, sm.ratio()


def changed_idx(a, b):
    """N 側（b）非 fmt 詞元中相對 a 屬變更的索引集合（供累積式判定 New／Prev）。"""
    segs, _ = diff_segments(a, b)
    idx, pos = set(), 0
    for tag, _sa, sb in segs:
        if tag == "chg":
            idx.update(range(pos, pos + len(sb)))
        pos += len(sb)
    return idx


def render_pair(a_text, b_text, status=None, whole_below=SIM_MIN, block=False):
    """a→b 的行內標記字串；回傳 (字串, 是否有變更)。status(idx, tok)->'New'|'Prev'（預設 New）。
    相似度 < whole_below → 整段刪＋整段增（同一行）。"""
    ta, tb = tokens(a_text), tokens(b_text)
    segs, ratio = diff_segments(ta, tb)
    if not any(s[0] == "chg" for s in segs):
        return b_text, False
    if ratio < whole_below:
        fa = [t for t in ta if t.kind != "fmt"]
        fb = [t for t in tb if t.kind != "fmt"]
        segs = [["chg", fa, fb]]
    status = status or (lambda i, t: "New")
    dels, kinds, j = {}, {}, 0
    for tag, sa, sb in segs:
        if tag == "chg":
            if sa:
                dels.setdefault(j, []).extend(sa)
            for k, t in enumerate(sb):
                kinds[j + k] = status(j + k, t)
        j += len(sb)
    entries, j, last_nf = [], 0, None
    for t in tb:
        if t.kind == "fmt":
            entries.append([t.text, None, False, "fmt"])
            continue
        for d in dels.pop(j, []):
            entries.append([d.text, "Deleted", d.attn, "del"])
        entries.append([t.text, kinds.get(j), t.attn, "tok"])
        last_nf = len(entries)
        j += 1
    tail = [[d.text, "Deleted", d.attn, "del"] for d in dels.pop(j, [])]
    if last_nf is None:
        entries.extend(tail)
    else:
        entries[last_nf:last_nf] = tail
    _fix_ws(entries)
    return render_runs([(e[0], e[1], e[2]) for e in entries], block=block), True


def _fix_ws(entries):
    """空白詞元夾在同狀態兩側時併入該狀態；fmt 位於同屬 attn 的兩側時併入 attn run。"""
    for i in range(1, len(entries) - 1):
        e, p, n = entries[i], entries[i - 1], entries[i + 1]
        if e[3] == "tok" and e[1] is None and not e[0].strip() and p[1] == n[1] and p[1] is not None and p[2] == n[2]:
            e[1], e[2] = p[1], p[2]
        elif e[3] == "fmt" and p[1] is None and n[1] is None and p[2] and n[2]:
            e[2] = True
