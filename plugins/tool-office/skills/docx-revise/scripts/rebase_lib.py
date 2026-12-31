#!/usr/bin/env python3
"""docx-revise --rebase-md 核心：基底版 v_n（舊）× 新 md 重新渲染的文件（新）→ 在新文件上插入／標記「文字內容」差異。

流程：linearize（body → 區塊序列：段落／表格列／圖片段落）→ difflib 區塊級比對（正規化文字：去 emoji、合併空白）
→ equal 不標｜新增→藍（DocxRevNew）｜刪除→在對應位置插回舊內容（DocxRevDeleted 黃＋刪除線）
｜replace 且相似（ratio≥0.5、一對一）→ 字元／詞級 diff：刪片段插回、新增片段切出標藍｜不相似→刪舊＋增新。
格式差異（字型、字級、欄寬、版面）不標記。圖片：新圖段落藍外框、舊圖插回黃外框（段落樣式 DocxBox*，見 revise_lib）。
verify_rebase：Reject(新版)＝基底；Accept(新版)＝重新渲染文件；本輪 New 非空。
"""
import copy
import difflib
import hashlib
import io
import re
from collections import Counter

from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from revise_lib import (ds, OpError, box_paragraph, p_box_kind, clean_template, eligible_runs, has_drawing, is_attention_para, local, locate,
                        mark_run, new_run, norm_text, p_runs, parse_box_id, run_has_content, run_kind, run_text,
                        split_run, toc_paragraphs, unbox_paragraph, unmark_run)

A_BLIP = "{http://schemas.openxmlformats.org/drawingml/2006/main}blip"
R_EMBED = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
SEPCH = "｜"
SIM_MIN = 0.5
TOK = re.compile(r"[A-Za-z0-9_]+|\s+|.", re.S)


# ---------- 基本工具 ----------
def wsn(s):
    """比對用正規化：norm_text ＋ 移除與非 ASCII 字元相鄰的空白（CJK 間的空白／儲存格換行屬排版，不是文字差異；ASCII 詞間空白保留）。"""
    return re.sub(r"\s+(?=[^\x00-\x7F])|(?<=[^\x00-\x7F])\s+", "", norm_text(s))


# 清單標記字面洩漏（舊版 v1 轉換器把「粗體行＋緊接 - 清單」併成一段，內文留有 " - "、" 1. "）：僅用於「整段序列相等」判定
_MARK = re.compile(r"(?:(?<=\s)|^)(?:[-*•]|\d+[.)]|[\u2460-\u2473])\s+")


def squash(raw):
    return re.sub(r"\s+", "", _MARK.sub("", norm_text(raw)))


def sep_norm(s):
    return re.sub(r"\s*" + SEPCH + r"\s*", SEPCH, wsn(s))


def run_images(doc, r):
    out = []
    for b in r.iter(A_BLIP):
        rid = b.get(R_EMBED)
        if rid in doc.part.related_parts:
            out.append(doc.part.related_parts[rid].blob)
    return out


def thumb(blob):
    from PIL import Image
    im = Image.open(io.BytesIO(blob)).convert("L")
    w, h = im.size
    return w, h, list(im.resize((24, 24)).getdata())


def img_similar(a, b):
    (w1, h1, t1), (w2, h2, t2) = a, b
    if abs(w1 / h1 - w2 / h2) > 0.03 * (w1 / h1):
        return False
    return sum(abs(x - y) for x, y in zip(t1, t2)) / len(t1) <= 8


class Blk:
    def __init__(self, kind, el, text="", tbl=None, cells=None, sha=None, th=None):
        self.kind, self.el, self.text, self.tbl, self.cells, self.sha, self.th = kind, el, text, tbl, cells, sha, th
        self.key = None
        self.raw = text

    @property
    def sq(self):
        return squash(self.raw) if self.kind == "p" else ""

    @property
    def ncols(self):
        return len(self.cells or [])


def _runs_incl(p, drop):
    return [r for r in p_runs(p) if run_kind(r) not in drop]


def para_raw(p, drop):
    return "".join(run_text(r) for r in _runs_incl(p, drop))


def cell_raw(tc, drop):
    return "\n".join(para_raw(p, drop) for p in tc.findall(qn("w:p")))


IMG_LOOSE = False  # --layout-only：圖片內容不比對（重繪的同一張圖視為相同；只靠 --mark-image 明確標記）


def linearize(doc, drop):
    """body → [Blk]。drop＝要忽略的標記種類集合（如 {'Deleted'}＝接受視圖；{'New'}＝拒絕視圖）。"""
    out = []
    toc = toc_paragraphs(doc)  # 目錄欄位結果隨標題／頁碼變動，不屬內容 → 不比對
    for el in doc.element.body:
        if el.tag == qn("w:p"):
            if el in toc:
                continue
            raw = para_raw(el, drop)
            t = wsn(raw)
            if t:
                b = Blk("p", el, t)
                b.raw = raw
                out.append(b)
                continue
            for r in _runs_incl(el, drop):
                imgs = run_images(doc, r)
                if imgs:
                    out.append(Blk("img", el, "", sha=hashlib.sha1(imgs[0]).hexdigest(), th=thumb(imgs[0])))
                    break
        elif el.tag == qn("w:tbl"):
            for tr in el.findall(qn("w:tr")):
                tcs = tr.findall(qn("w:tc"))
                cells = [wsn(cell_raw(tc, drop)) for tc in tcs]
                if any(cells):
                    out.append(Blk("row", tr, SEPCH.join(cells), tbl=el, cells=tcs))
    for b in out:
        b.key = (b.kind, ("*" if IMG_LOOSE else b.sha) if b.kind == "img" else b.text)
    return out


def flat(doc, drop):
    """驗證用扁平序列：段落／列（以｜接格）正規化文字；圖片＝[IMG]。"""
    items = []
    for b in linearize(doc, drop):
        items.append("[IMG]" if b.kind == "img" else sep_norm(b.text))
    return items


# ---------- 區塊比對 ----------
def _sim(a, b):
    if a.kind != b.kind or a.kind == "img":
        return 0.0
    if a.kind == "row" and a.ncols != b.ncols:
        return 0.0
    sm = difflib.SequenceMatcher(None, a.text, b.text, autojunk=False)
    if sm.real_quick_ratio() < SIM_MIN or sm.quick_ratio() < SIM_MIN:
        return 0.0
    r = sm.ratio()
    return r if r >= SIM_MIN else 0.0


def _align(A, B):
    """替換區間內單調一對一配對（相似度和最大）；回傳有序 ops。"""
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
    ops = []
    pend_a, pend_b = [], []

    def flush():
        ops.extend(("del", a, None) for a in pend_a)
        ops.extend(("new", None, b) for b in pend_b)
        pend_a.clear(); pend_b.clear()
    while i < n and j < m:
        if S[i][j] > 0 and abs(dp[i][j] - (dp[i + 1][j + 1] + S[i][j])) < 1e-9:
            flush(); ops.append(("pair", A[i], B[j])); i += 1; j += 1
        elif abs(dp[i][j] - dp[i + 1][j]) < 1e-9:
            pend_a.append(A[i]); i += 1
        else:
            pend_b.append(B[j]); j += 1
    pend_a.extend(A[i:]); pend_b.extend(B[j:])
    flush()
    return ops


def _spans(A, B):
    """替換區間內找「整段序列相等」的多對一／一對多（忽略空白與清單標記字面）：回傳 [(i1,i2,j1,j2)]，單調不交疊。"""
    res, jmin = [], 0
    i = 0
    while i < len(A):
        a = A[i]
        sa = a.sq
        hit = None
        if a.kind == "p" and len(sa) >= 6:
            for j in range(jmin, len(B)):
                if B[j].kind != "p":
                    continue
                acc = ""  # 一對多：A[i] = B[j..k]
                for k in range(j, len(B)):
                    if B[k].kind != "p":
                        break
                    acc += B[k].sq
                    if acc == sa and k > j:
                        hit = (i, i + 1, j, k + 1)
                        break
                    if len(acc) >= len(sa):
                        break
                if hit:
                    break
                acc = ""  # 多對一：A[i..m] = B[j]
                for m in range(i, len(A)):
                    if A[m].kind != "p":
                        break
                    acc += A[m].sq
                    if acc == B[j].sq and m > i and len(acc) >= 6:
                        hit = (i, m + 1, j, j + 1)
                        break
                    if len(acc) >= len(B[j].sq):
                        break
                if hit:
                    break
        if hit:
            res.append(hit)
            jmin = hit[3]
            i = hit[1]
        else:
            i += 1
    return res


def _align_groups(A, B):
    ops, i0, j0 = [], 0, 0
    for i1, i2, j1, j2 in _spans(A, B):
        ops += _align(A[i0:i1], B[j0:j1])
        ops.append(("eqg", A[i1:i2], B[j1:j2]))
        i0, j0 = i2, j2
    ops += _align(A[i0:], B[j0:])
    return ops


def diff_blocks(A, B):
    # 圖片：新圖若與舊圖相似（縮圖差異小）→ 視同相同（避免 mermaid 重繪的位元差造成假差異）
    for b in B:
        if b.kind == "img":
            for a in A:
                if a.kind == "img" and (IMG_LOOSE or a.sha == b.sha or img_similar(a.th, b.th)):
                    b.key = a.key
                    break
    sm = difflib.SequenceMatcher(None, [a.key for a in A], [b.key for b in B], autojunk=False)
    ops = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            ops += [("eq", A[i1 + k], B[j1 + k]) for k in range(i2 - i1)]
        elif tag == "delete":
            ops += [("del", a, None) for a in A[i1:i2]]
        elif tag == "insert":
            ops += [("new", None, b) for b in B[j1:j2]]
        else:
            ops += _align_groups(A[i1:i2], B[j1:j2])
    return ops


# ---------- 新文件預處理 ----------
def explode_runs(doc):
    """含多個內容子元素（t／br／tab）的 run 拆成單一內容 run，方便切割標記。"""
    for r in list(doc.element.body.iter(qn("w:r"))):
        kids = [c for c in r if local(c) != "rPr"]
        if len(kids) > 1 and all(local(c) in ("t", "br", "tab", "noBreakHyphen") for c in kids):
            rpr = r.find(qn("w:rPr"))
            prev = r
            for c in kids[1:]:
                nr = OxmlElement("w:r")
                if rpr is not None:
                    nr.append(copy.deepcopy(rpr))
                r.remove(c)
                nr.append(c)
                prev.addnext(nr)
                prev = nr


# ---------- 字元級 diff ----------
def diff_segments(a, b):
    """詞級 diff（CJK 逐字、ASCII 逐詞）；夾在兩段變更之間的 ≤2 字相同片段併入變更（避免碎標）。
    回傳 (merged, ratio)：merged＝[[tag∈{eq,chg}, a_text, b_text]]（依序串接即為 a／b 全文），ratio＝詞元相似度。
    rebase 的 chg_segments 與 --ops replace 逐字比對（C1）共用。"""
    ta, tb = TOK.findall(a), TOK.findall(b)
    sm = difflib.SequenceMatcher(None, ta, tb, autojunk=False)
    segs = [["eq" if tag == "equal" else "chg", "".join(ta[i1:i2]), "".join(tb[j1:j2])]
            for tag, i1, i2, j1, j2 in sm.get_opcodes()]
    merged = []
    for i, sg in enumerate(segs):
        if sg[0] == "eq" and 0 < i < len(segs) - 1 and len(sg[2]) <= 2 and segs[i - 1][0] == "chg" and segs[i + 1][0] == "chg":
            sg = ["chg", sg[1], sg[2]]
        if merged and merged[-1][0] == "chg" and sg[0] == "chg":
            merged[-1][1] += sg[1]; merged[-1][2] += sg[2]
        else:
            merged.append(list(sg))
    return merged, sm.ratio()


def chg_segments(a, b):
    """詞級 diff；回傳 [(b_start, b_end, a_text)]（純空白差異忽略）。"""
    merged, _ = diff_segments(a, b)
    out, pos = [], 0
    for tag, A_, B_ in merged:
        if tag == "chg" and not (A_.strip() == "" and B_.strip() == ""):
            out.append((pos, pos + len(B_), A_))
        pos += len(B_)
    return out


def _cut(p, cut):
    off = 0
    for r, t in eligible_runs(p, ()):
        if off < cut < off + len(t):
            split_run(r, cut - off)
            return
        off += len(t)


def apply_chgs(doc, p, chgs, theme):
    """對新段落 p 套字元級差異：新增片段標藍；被刪／被改的舊片段以 Deleted run 插回該位置。由後往前處理。"""
    n_new = n_del = 0
    for bs, be, a_text in reversed(chgs):
        _cut(p, be); _cut(p, bs)
        pieces, anchor, prev, off = [], None, None, 0
        for r, t in eligible_runs(p, ()):
            a0, b0 = off, off + len(t)
            if be > bs and a0 >= bs and b0 <= be:
                pieces.append(r)
            if anchor is None and a0 >= bs:
                anchor = r
            if b0 <= bs:
                prev = r
            off = b0
        if a_text:
            src = pieces[0] if pieces else (prev if prev is not None else anchor)
            dr = new_run(clean_template(src) if src is not None else None, a_text)
            mark_run(doc, dr, "Deleted", theme)
            if anchor is not None:
                anchor.addprevious(dr)
            elif prev is not None:
                prev.addnext(dr)
            else:
                p.append(dr)
            n_del += len(a_text)
        for r in pieces:
            mark_run(doc, r, "New", theme)
            n_new += len(run_text(r))
    return n_new, n_del


# ---------- 標記 ----------
def mark_block_new(doc, el, theme):
    n = 0
    for r in el.iter(qn("w:r")):
        if run_has_content(r) and run_kind(r) != "Deleted":
            mark_run(doc, r, "New", theme); n += 1
    return n


def _best_rpr(p):
    best, bl = None, -1
    for r in p_runs(p):
        if run_kind(r) == "Deleted":
            continue
        L = len(run_text(r))
        if L > bl:
            best, bl = r, L
    return clean_template(best) if best is not None else None


def _style_ids(doc):
    return {s.get(qn("w:styleId")) for s in doc.styles.element.findall(qn("w:style"))}


_DOCPR_ID = [9000]


def _clone_deleted_paragraph(new_doc, old_doc, a_el, theme, sids):
    p = copy.deepcopy(a_el)
    for tag in ("w:bookmarkStart", "w:bookmarkEnd", "w:proofErr"):
        for e in list(p.iter(qn(tag))):
            e.getparent().remove(e)
    unbox_paragraph(p)
    ppr = p.find(qn("w:pPr"))
    if ppr is not None:
        for tag in ("w:sectPr", "w:numPr", "w:rPr"):
            for e in ppr.findall(qn(tag)):
                ppr.remove(e)
        st = ppr.find(qn("w:pStyle"))
        if st is not None and st.get(qn("w:val")) not in sids:
            ppr.remove(st)
    for h in list(p.iter(qn("w:hyperlink"))):
        par = h.getparent(); idx = list(par).index(h)
        for c in list(h):
            par.insert(idx, c); idx += 1
        par.remove(h)
    for r in list(p.iter(qn("w:r"))):
        if run_kind(r) == "Deleted":
            r.getparent().remove(r)
        else:
            unmark_run(r)
    for blip in p.iter(A_BLIP):
        rid = blip.get(R_EMBED)
        if rid in old_doc.part.related_parts:
            nrid, _ = new_doc.part.get_or_add_image(io.BytesIO(old_doc.part.related_parts[rid].blob))
            blip.set(R_EMBED, nrid)
    MAXH = int(ds.PIC_MAXH_PORT_CM * 360000)
    MAXW = int(15.92 * 360000)  # 舊圖可能在橫向 section（26.1cm）；插回處多為直向 → 縮到直向可用寬，保持比例
    for ext in list(p.iter("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent")) + \
            list(p.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}ext")):
        cx, cy = int(ext.get("cx")), int(ext.get("cy"))
        k = min(1.0, MAXW / cx, MAXH / cy)  # 寬度與高度（直向可用高×0.9）皆不超過
        if k < 1.0:
            ext.set("cx", str(int(cx * k))); ext.set("cy", str(int(cy * k)))
    for dp in p.iter("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}docPr"):
        _DOCPR_ID[0] += 1
        dp.set("id", str(_DOCPR_ID[0]))
    for r in p.iter(qn("w:r")):
        if run_has_content(r):
            mark_run(new_doc, r, "Deleted", theme)
    if has_drawing(p) or is_attention_para(p):  # 注意段落：外框＝修訂色（黃），底色仍為紫
        box_paragraph(new_doc, p, "Deleted", theme)
    return p


def _deleted_row_as_paragraph(new_doc, a, theme, sids):
    texts = [cell_raw(tc, {"Deleted"}).replace("\n", " ") for tc in a.cells]
    tmpl = None
    for tc in a.cells:
        for p in tc.findall(qn("w:p")):
            tmpl = _best_rpr(p)
            if tmpl is not None:
                break
        if tmpl is not None:
            break
    p = OxmlElement("w:p")
    ppr = OxmlElement("w:pPr")
    if "Compact" in sids:
        st = OxmlElement("w:pStyle"); st.set(qn("w:val"), "Compact"); ppr.append(st)
    p.append(ppr)
    r = new_run(tmpl, (" " + SEPCH + " ").join(texts))
    p.append(r)
    mark_run(new_doc, r, "Deleted", theme)
    return p


def _deleted_row_in_table(new_doc, a, cur_row, theme):
    tbl = cur_row.getparent()
    rows = tbl.findall(qn("w:tr"))
    proto = rows[1] if len(rows) > 1 else cur_row
    is_head = proto is rows[0]
    ntr = copy.deepcopy(proto)
    trpr = ntr.find(qn("w:trPr"))
    if trpr is not None:
        for e in trpr.findall(qn("w:tblHeader")):
            trpr.remove(e)
    for tc, old_tc in zip(ntr.findall(qn("w:tc")), a.cells):
        if is_head:
            tcpr = tc.find(qn("w:tcPr"))
            if tcpr is not None:
                for e in tcpr.findall(qn("w:shd")):
                    tcpr.remove(e)
        ps = tc.findall(qn("w:p"))
        for extra in ps[1:]:
            tc.remove(extra)
        p = ps[0]
        for ch in list(p):
            if ch.tag != qn("w:pPr"):
                p.remove(ch)
        tmpl = None
        for op in old_tc.findall(qn("w:p")):
            tmpl = _best_rpr(op)
            if tmpl is not None:
                break
        txt = cell_raw(old_tc, {"Deleted"})
        if txt:
            r = new_run(tmpl, txt)
            p.append(r)
            mark_run(new_doc, r, "Deleted", theme)
    return ntr


def _diff_cell(doc, old_tc, new_tc, theme, strip_old):
    old_raw = cell_raw(old_tc, {"Deleted"})
    ps = new_tc.findall(qn("w:p"))
    new_raw = cell_raw(new_tc, {"Deleted"})
    if norm_text(old_raw) == norm_text(new_raw):
        return 0, 0
    if len(ps) == 1 and len(old_tc.findall(qn("w:p"))) >= 1:
        if strip_old:
            old_raw = ds_strip(old_raw)
        new_text = "".join(t for _, t in eligible_runs(ps[0], ()))
        return apply_chgs(doc, ps[0], chg_segments(old_raw, new_text), theme)
    n_new = mark_block_new(doc, new_tc, theme)  # 退路：整格標新＋舊文字以刪除段落附在格尾
    if old_raw:
        dp = OxmlElement("w:p")
        r = new_run(_best_rpr(old_tc.findall(qn("w:p"))[0]), old_raw)
        dp.append(r); mark_run(doc, r, "Deleted", theme)
        new_tc.append(dp)
    return n_new, len(old_raw)


def ds_strip(s):
    from revise_lib import strip_emoji
    return strip_emoji(s)


def _loc(el):
    p = el if el.tag == qn("w:p") else next(el.iter(qn("w:p")), None)
    return locate(p) if p is not None else "內文"


def _snip(s, n=60):
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n] + "…"


def _live_ps(el):
    return [p for p in el.iter(qn("w:p")) if any(run_has_content(r) and run_kind(r) != "Deleted" for r in p_runs(p))]


def _new_flags(p):
    out = []
    for r, t in eligible_runs(p, ()):
        out += [run_kind(r) == "New"] * len(t)
    return out


def _demote_paragraph(doc, pa, pb, theme):
    """pa（相對 Accept(v_b) 的標記）裡標 New、但相對 Accept(v_n) 的 pb 不是 New 的字元／圖 → 改標 Prev（過去差異）。"""
    fa, fb = _new_flags(pa), _new_flags(pb)
    if len(fa) == len(fb):
        want = [a and not b for a, b in zip(fa, fb)]
        while any(want):
            off, changed = 0, False
            for r, t in eligible_runs(pa, ()):
                if run_kind(r) == "New":
                    sub = want[off:off + len(t)]
                    if all(sub):
                        mark_run(doc, r, "Prev", theme)
                    elif any(sub):
                        k = next(i for i in range(1, len(sub)) if sub[i] != sub[0])
                        try:
                            split_run(r, k)
                            changed = True
                        except OpError:
                            pass
                        break
                off += len(t)
            if not changed:
                break
    b_has_new = any(run_kind(r) == "New" and run_has_content(r) for r in p_runs(pb))
    if not b_has_new:
        for r in p_runs(pa):
            if run_kind(r) == "New" and not run_text(r) and run_has_content(r):
                mark_run(doc, r, "Prev", theme)  # 圖片等無文字內容
    if p_box_kind(pa) == "New" and p_box_kind(pb) != "New":
        box_paragraph(doc, pa, "Prev", theme)


def rebase(old_doc, new_doc, theme, strip_old_emoji=False, prev_doc=None):
    """在 new_doc 上插入／標記相對 old_doc 的文字差異。回傳 (changes, stats)。
    累積式（給 prev_doc＝Accept(v_n)）：old_doc＝Accept(v_b)；另以 new_doc 的存檔副本相對 prev_doc 重跑一次，
    在 new_doc 中標 New 但副本中不是 New（Accept(v_n) 已有）的字元／圖片改標 Prev。"""
    if prev_doc is None:
        return _rebase(old_doc, new_doc, theme, strip_old_emoji)
    buf = io.BytesIO()
    new_doc.save(buf)
    buf.seek(0)
    from docx import Document
    new_b = Document(buf)
    explode_runs(new_doc); explode_runs(new_b)
    ea = [b.el for b in linearize(new_doc, set())]
    eb = [b.el for b in linearize(new_b, set())]
    res = _rebase(old_doc, new_doc, theme, strip_old_emoji)
    _rebase(prev_doc, new_b, theme, strip_old_emoji)
    for xa, xb in zip(ea, eb):
        pas, pbs = _live_ps(xa), _live_ps(xb)
        if len(pas) == len(pbs):
            for pa, pb in zip(pas, pbs):
                _demote_paragraph(new_doc, pa, pb, theme)
    return res


def _rebase(old_doc, new_doc, theme, strip_old_emoji=False):
    explode_runs(new_doc)
    A = linearize(old_doc, {"Deleted"})
    B = linearize(new_doc, set())
    ops = diff_blocks(A, B)
    sids = _style_ids(new_doc)
    body = new_doc.element.body
    cur_top, cur_row = None, None
    changes = []
    st = {"new_blocks": 0, "del_blocks": 0, "mod_blocks": 0, "eq_blocks": 0, "new_imgs": 0, "del_imgs": 0}

    def top_of(el):
        return el.getparent() if el.tag == qn("w:tr") else el

    def add_change(op, loc, old, new):
        changes.append({"n": len(changes) + 1, "op": op, "loc": loc, "old": old, "new": new, "note": ""})

    deferred = {}  # 表格元素 → [以段落形式插回的舊列]（待該表格結束後插在表格後）

    def next_real(idx):
        for j in range(idx + 1, len(ops)):
            if ops[j][0] != "del":
                return ops[j]
        return None

    def flush_after_table(idx, b):
        """b 是剛處理完的新文件列；若下一個非刪除 op 不是同表的列 → 把等待中的舊列段落插在表格後。"""
        tbl = b.el.getparent()
        if tbl not in deferred:
            return
        nx = next_real(idx)
        if nx is not None and nx[0] != "eqg" and nx[2].kind == "row" and nx[2].el.getparent() is tbl:
            return
        nonlocal cur_top, cur_row
        for el in deferred.pop(tbl):
            tbl.addnext(el) if cur_top is tbl else cur_top.addnext(el)
            cur_top = el
        cur_row = None

    for idx, (tag, a, b) in enumerate(ops):
        if tag == "eqg":
            st["group_eq"] = st.get("group_eq", 0) + 1
            st["eq_blocks"] += len(b)
            cur_top = top_of(b[-1].el); cur_row = None
            continue
        if tag == "eq":
            st["eq_blocks"] += 1
            cur_top = top_of(b.el); cur_row = b.el if b.kind == "row" else None
            if b.kind == "row":
                flush_after_table(idx, b)
        elif tag == "new":
            mark_block_new(new_doc, b.el, theme)
            if b.kind == "img":
                box_paragraph(new_doc, b.el, "New", theme); st["new_imgs"] += 1
            elif b.kind == "p" and is_attention_para(b.el):
                box_paragraph(new_doc, b.el, "New", theme)  # 注意段落（紫底）：藍色外框標示本輪新增
            st["new_blocks"] += 1
            add_change("新增" + {"p": "段落", "row": "表格列", "img": "圖片"}[b.kind], _loc(b.el),
                       "", _snip(b.text) if b.kind != "img" else "（圖片）")
            cur_top = top_of(b.el); cur_row = b.el if b.kind == "row" else None
            if b.kind == "row":
                flush_after_table(idx, b)
        elif tag == "pair":
            n_new = n_del = 0
            if b.kind == "p" and any(e.tag == qn("w:instrText") for e in b.el.iter()):
                # 含欄位（SEQ 題註等）的段落：Word 更新欄位會重寫結果 run（丟失 rStyle、吞掉欄位內的刪除 run）
                # → 不做欄位內詞級 diff，改「舊段落整段黃刪插回＋新段落整段藍」
                dp = _clone_deleted_paragraph(new_doc, old_doc, a.el, theme, sids)
                b.el.addprevious(dp)
                mark_block_new(new_doc, b.el, theme)
                add_change("修改段落（含欄位，整段替換）", _loc(b.el), _snip(a.text), _snip(b.text))
                st["mod_blocks"] += 1
                cur_top = b.el; cur_row = None
                continue
            if b.kind == "p":
                old_raw = para_raw(a.el, {"Deleted"})
                if strip_old_emoji:
                    old_raw = ds_strip(old_raw)
                new_text = "".join(t for _, t in eligible_runs(b.el, ()))
                n_new, n_del = apply_chgs(new_doc, b.el, chg_segments(old_raw, new_text), theme)
                add_change("修改段落", _loc(b.el), _snip(a.text), _snip(b.text))
            else:
                for otc, ntc in zip(a.cells, b.cells):
                    x, y = _diff_cell(new_doc, otc, ntc, theme, strip_old_emoji)
                    n_new += x; n_del += y
                add_change("修改表格列", _loc(b.el), _snip(a.text), _snip(b.text))
            st["mod_blocks"] += 1
            cur_top = top_of(b.el); cur_row = b.el if b.kind == "row" else None
            if b.kind == "row":
                flush_after_table(idx, b)
        elif tag == "del":
            if a.kind == "row" and cur_row is not None and len(cur_row.findall(qn("w:tc"))) == a.ncols:
                el = _deleted_row_in_table(new_doc, a, cur_row, theme)
                cur_row.addnext(el)
                cur_row = el
                add_change("刪除表格列", _loc(el), _snip(a.text), "")
            else:
                el = (_deleted_row_as_paragraph(new_doc, a, theme, sids) if a.kind == "row"
                      else _clone_deleted_paragraph(new_doc, old_doc, a.el, theme, sids))
                nx = next_real(idx) if a.kind == "row" else None
                if nx is not None and nx[0] not in ("del", "eqg") and nx[2].kind == "row":
                    deferred.setdefault(nx[2].el.getparent(), []).append(el)  # 結構不同：段落形式插在新表格之後
                    add_change("刪除表格列（以段落插回表格後）", "表格後", _snip(a.text), "")
                    st["del_blocks"] += 1
                    continue
                if cur_top is None:
                    body.insert(0, el)
                else:
                    cur_top.addnext(el)
                cur_top = el; cur_row = None
                if a.kind == "img":
                    st["del_imgs"] += 1
                add_change("刪除" + {"p": "段落", "row": "表格列（以段落插回）", "img": "圖片"}[a.kind], _loc(el),
                           _snip(a.text) if a.kind != "img" else "（圖片）", "")
            st["del_blocks"] += 1
    return changes, st


def image_paragraphs(doc):
    """內文層（非表格內）圖片段落，依文件順序；--mark-image 的序號即此序（1 起算）。"""
    return [p for p in doc.element.body.iter(qn("w:p"))
            if has_drawing(p) and not any(x.tag == qn("w:tc") for x in p.iterancestors())]


def mark_images(doc, spec, theme):
    """強制把指定圖片標為本輪新增（藍外框＋藍 run；其後緊接的圖說段落一併標藍）。
    用途：版面修正讓『原本讀者看不到（被 Word 推出頁面／裁掉）』的圖首次可見——文字未變、rebase 判為相同，需明確標記。
    spec＝'all' 或以逗號分隔的序號。回傳 (changes 條目清單, 序號清單)。"""
    ps = image_paragraphs(doc)
    idx = list(range(1, len(ps) + 1)) if spec.strip().lower() == "all" else [int(x) for x in spec.split(",") if x.strip()]
    out = []
    for i in idx:
        if not 1 <= i <= len(ps):
            raise SystemExit(f"--mark-image：序號 {i} 超出範圍（內文層圖片共 {len(ps)} 張）")
        p = ps[i - 1]
        mark_block_new(doc, p, theme)
        box_paragraph(doc, p, "New", theme)
        nx = p.getnext()
        if nx is not None and nx.tag == qn("w:p") and _pstyle(nx) in ("ImageCaption", "Caption"):
            mark_block_new(doc, nx, theme)
        out.append({"n": 0, "op": "標記圖片（強制）", "loc": _loc(p), "old": "", "new": f"（圖片 #{i}）", "note": "版面修正後首次可見"})
    return out, idx


# ---------- 驗證 ----------
def count_new_runs(doc):
    return sum(1 for r in doc.element.body.iter(qn("w:r")) if run_kind(r) == "New" and run_has_content(r))


def stream(doc, drop):
    return "".join("[IMG]" if b.kind == "img" else (squash(b.raw) if b.kind == "p" else "".join(squash(c) for c in b.text.split(SEPCH)))
                   for b in linearize(doc, drop))


def _cmp(a, b, label, streams=None):
    """回傳 (ok, notes, issues)。streams＝(左串流, 右串流)：僅在 rebase 實際用了『整段序列相等（段落分合）』時才啟用第三層判定。"""
    if a == b:
        return True, [], []
    if streams and streams[0] == streams[1]:
        return True, [f"{label} 例外：段落分合／清單標記字面差異（舊版把粗體行與清單併成一段），全文字元序列（忽略空白與清單標記）完全相等"], []
    if Counter(a) == Counter(b):
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        if sm.ratio() >= 0.9:
            notes = []
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag != "equal":
                    notes.append(f"{label} 順序例外（表格結構變動以段落插回）：{[_snip(x, 30) for x in a[i1:i2]]} ↔ {[_snip(x, 30) for x in b[j1:j2]]}")
            return True, notes, []
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    issues = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        issues.append(f"{label} 差異（{tag}）：左={[_snip(x, 40) for x in a[i1:i2]]} 右={[_snip(x, 40) for x in b[j1:j2]]}")
        if len(issues) >= 12:
            issues.append("…（其餘省略）")
            break
    return False, [], issues


def check_boxes(doc):
    """圖片外框段落的內容 run 種類須與外框種類一致（New 框↔New run、Prev 框↔Prev run、Deleted 框↔Deleted run）；注意段落不檢查。"""
    issues = []
    for p in doc.element.body.iter(qn("w:p")):
        bk, orig_ = parse_box_id(_pstyle(p))
        if not bk:
            continue
        if orig_ and orig_.endswith(ds.ATTN_PARA_ID):
            continue  # 注意段落（紫底）：外框＝該段整體的修訂狀態；段內可再有後續輪次的 New／Deleted，不要求一致
        kinds = {run_kind(r) for r in p.iter(qn("w:r")) if run_has_content(r)}
        if kinds != {bk}:
            issues.append(f"圖片段落外框（{bk}）與其內容標記（{sorted(map(str, kinds))}）不一致")
    return issues


def _pstyle(p):
    ppr = p.find(qn("w:pPr"))
    st = ppr.find(qn("w:pStyle")) if ppr is not None else None
    return st.get(qn("w:val")) if st is not None else None


def verify_rebase(base_doc, out_doc, expected_flat, expected_doc=None, groups=0, layout_only=False, forced_imgs=(), drop_new=("New",)):
    """(a) Reject(out)==base（累積式 drop_new＝("New","Prev")，base＝Accept(v_b)）；(b) Accept(out)==expected_flat（新 md 重新渲染文件）；(c) 本輪 New 非空。回傳 (issues, notes, info)。"""
    issues, notes = [], []
    nn = count_new_runs(out_doc)
    box_issues = check_boxes(out_doc)  # 須在還原強制圖之前檢查
    if forced_imgs:  # 強制標記的圖在基底中本就存在：Reject 視圖須還原（僅記憶體內，不存檔）
        ips = image_paragraphs(out_doc)
        for i in forced_imgs:
            for r_ in ips[i - 1].iter(qn("w:r")):
                if run_kind(r_) == "New":
                    unmark_run(r_)
    s1 = (stream(out_doc, set(drop_new)), stream(base_doc, {"Deleted"})) if groups else None
    ok, n1, i1 = _cmp(flat(out_doc, set(drop_new)), flat(base_doc, {"Deleted"}), "Reject(新版) vs 基底", s1)
    notes += n1; issues += i1
    ok, n2, i2 = _cmp(flat(out_doc, {"Deleted"}), expected_flat, "Accept(新版) vs 新 md 渲染")
    notes += n2; issues += i2
    if nn == 0 and not layout_only:
        issues.append("本輪 New 為空：新 md 與基底版沒有任何文字差異（若只想換版型外觀而不標記，無需 rebase）")
    issues += box_issues
    return issues, notes, {"new_runs": nn}
