"""note-revise 行區塊層：md → Block 序列、對齊（difflib + 相似度單調配對；配對邏輯移植自 docx-revise rebase_lib._align）。"""
import difflib
import re
from dataclasses import dataclass

import yaml

from md_marks import (FENCE_OPEN, FMT_RE, HTML_BLOCK, IMG_LINE, SIM_MIN, TSEP, strip_attn)

HEADING = re.compile(r'^(\s{0,3}#{1,6}\s+)(.*)$')
ITEM = re.compile(r'^(\s*(?:[-*+]|\d+[.)])\s+)(.*)$')
QUOTE = re.compile(r'^((?:\s*>)+\s?)(.*)$')
HR = re.compile(r'^\s*([-*_])(\s*\1){2,}\s*$')
TEXT_KINDS = ("heading", "para", "item", "quote")
TRIVIAL = ("blank", "tsep")


@dataclass
class Block:
    kind: str       # blank heading para item quote row tsep image fence html hr
    prefix: str
    content: str
    raw: str
    line: int
    cells: list = None
    ikey: str = None
    tsep_after: str = None   # row 專用：緊接其後的分隔列原文（表頭列才有）


def split_frontmatter(text):
    """回傳 (fm dict|None, fm_raw（兩條 --- 之間，不含）, body)。"""
    if not text.startswith("---\n"):
        return None, "", text
    m = re.search(r'\n---[ \t]*(?:\n|$)', text[3:])
    if not m:
        return None, "", text
    fm_raw = text[4:3 + m.start()]
    body = text[3 + m.end():]
    try:
        fm = yaml.safe_load(fm_raw) or {}
    except yaml.YAMLError:
        fm = {}
    return (fm if isinstance(fm, dict) else {}), fm_raw, body


def split_cells(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip() for c in re.split(r'(?<!\\)\|', s)]


def parse(body):
    lines = body.split("\n")
    blocks, i = [], 0
    while i < len(lines):
        ln = lines[i]
        no = i + 1
        fm = FENCE_OPEN.match(ln)
        if not ln.strip():
            blocks.append(Block("blank", "", "", ln, no))
        elif fm:
            ch, n = fm.group(2)[0], len(fm.group(2))
            j = i + 1
            while j < len(lines) and not re.match(r'^\s*' + re.escape(ch) + '{' + str(n) + r',}\s*$', lines[j]):
                j += 1
            j = min(j, len(lines) - 1)
            raw = "\n".join(lines[i:j + 1])
            blocks.append(Block("fence", "", raw, raw, no))
            i = j
        elif HTML_BLOCK.match(ln):
            j = i
            while j + 1 < len(lines) and lines[j + 1].strip():
                j += 1
            raw = "\n".join(lines[i:j + 1])
            blocks.append(Block("html", "", raw, raw, no))
            i = j
        elif IMG_LINE.match(ln):
            blocks.append(Block("image", "", IMG_LINE.match(ln).group(2), ln, no))
        elif HR.match(ln) and not ln.lstrip().startswith("|"):
            blocks.append(Block("hr", "", ln.strip(), ln, no))
        elif "|" in ln and TSEP.match(ln) and blocks and blocks[-1].kind == "row":
            blocks.append(Block("tsep", "", ln, ln, no))
        elif ln.lstrip().startswith("|"):
            blocks.append(Block("row", ln[:len(ln) - len(ln.lstrip())], ln.strip(), ln, no, cells=split_cells(ln)))
        else:
            kind, rx = next(((k, r) for k, r in (("heading", HEADING), ("quote", QUOTE), ("item", ITEM)) if r.match(ln)), ("para", None))
            if rx:
                m = rx.match(ln)
                blocks.append(Block(kind, m.group(1), m.group(2), ln, no))
            else:
                blocks.append(Block("para", "", ln, ln, no))
        i += 1
    for k, b in enumerate(blocks):  # 表頭列記下其分隔列
        if b.kind == "tsep" and k and blocks[k - 1].kind == "row":
            blocks[k - 1].tsep_after = b.raw
    return blocks


def norm(s):
    return re.sub(r'\s+', '', FMT_RE.sub('', strip_attn(s)))


def key(b):
    if b.ikey:
        return b.ikey
    if b.kind == "row":
        return "row|" + "|".join(norm(c) for c in b.cells)
    if b.kind in ("fence", "html"):
        return b.kind + "|" + "\n".join(x.rstrip() for x in b.raw.split("\n"))
    if b.kind == "image":
        return "image|" + b.content
    if b.kind == "hr":
        return "hr"
    return b.kind + "|" + norm(b.content)


def _sim(a, b):
    if a.kind != b.kind or a.kind not in TEXT_KINDS + ("row",):
        return 0.0
    if a.kind == "row" and len(a.cells) != len(b.cells):
        return 0.0
    ta = strip_attn("|".join(a.cells) if a.kind == "row" else a.content)  # attn 標記不計入相似度
    tb = strip_attn("|".join(b.cells) if b.kind == "row" else b.content)
    sm = difflib.SequenceMatcher(None, ta, tb, autojunk=False)
    if sm.real_quick_ratio() < SIM_MIN or sm.quick_ratio() < SIM_MIN:
        return 0.0
    r = sm.ratio()
    return r if r >= SIM_MIN else 0.0


def _pair_dp(A, B):
    if not A:
        return [("new", None, b) for b in B]
    if not B:
        return [("del", a, None) for a in A]
    if len(A) * len(B) > 60000:
        return [("del", a, None) for a in A] + [("new", None, b) for b in B]
    n, m = len(A), len(B)
    S = [[_sim(A[i], B[j]) for j in range(m)] for i in range(n)]
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            best = max(dp[i + 1][j], dp[i][j + 1])
            if S[i][j] > 0:
                best = max(best, dp[i + 1][j + 1] + S[i][j])
            dp[i][j] = best
    i = j = 0
    ops, pa, pb = [], [], []

    def flush():
        ops.extend(("del", a, None) for a in pa)
        ops.extend(("new", None, b) for b in pb)
        pa.clear(); pb.clear()
    while i < n and j < m:
        if S[i][j] > 0 and abs(dp[i][j] - (dp[i + 1][j + 1] + S[i][j])) < 1e-9:
            flush(); ops.append(("pair", A[i], B[j])); i += 1; j += 1
        elif abs(dp[i][j] - dp[i + 1][j]) < 1e-9:
            pa.append(A[i]); i += 1
        else:
            pb.append(B[j]); j += 1
    pa.extend(A[i:]); pb.extend(B[j:])
    flush()
    return ops


def _force_pair(ops):
    """替換區間內連續的 del／new 群組：數量相等且逐一同種類（文字類或欄數相同的表格列）→ 同一行整段刪＋增。"""
    out, seg = [], []

    def flush():
        dl = [o[1] for o in seg if o[0] == "del"]
        nw = [o[2] for o in seg if o[0] == "new"]
        ok = len(dl) == len(nw) and dl and all(
            a.kind == b.kind and (a.kind in TEXT_KINDS or (a.kind == "row" and len(a.cells) == len(b.cells))) for a, b in zip(dl, nw))
        if ok:
            out.extend(("pair", a, b) for a, b in zip(dl, nw))
        else:
            out.extend(("del", a, None) for a in dl)
            out.extend(("new", None, b) for b in nw)
        seg.clear()
    for o in ops:
        if o[0] == "pair":
            flush(); out.append(o)
        else:
            seg.append(o)
    flush()
    return out


def align(A, B):
    """A（基底）× B（新）區塊對齊；blank／tsep 不參與。回傳 [(eq|pair|del|new, a, b)]。"""
    A = [x for x in A if x.kind not in TRIVIAL]
    B = [x for x in B if x.kind not in TRIVIAL]
    sm = difflib.SequenceMatcher(None, [key(x) for x in A], [key(x) for x in B], autojunk=False)
    ops = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            ops += [("eq", A[i1 + k], B[j1 + k]) for k in range(i2 - i1)]
        elif tag == "delete":
            ops += [("del", a, None) for a in A[i1:i2]]
        elif tag == "insert":
            ops += [("new", None, b) for b in B[j1:j2]]
        else:
            ops += _force_pair(_pair_dp(A[i1:i2], B[j1:j2]))
    return ops
