#!/usr/bin/env python3
"""套用操作清單（ops JSON）到已載入的 docx。確定性：錨點 0 或多重命中即報錯，不猜。

ops 格式（JSON 陣列，或 {"ops": [...]}）：
  {"op":"replace","anchor":"舊片段","text":"新片段","occurrence":1}
      逐字比對（GranularLaw）：相同字保留原樣不標，只把有差的舊字標刪除（黃＋刪除線）、緊接新字標新；
      相似度 <0.5／無共同片段／紫底待填（FillAttentionLaw）／"granular":false → 舊片段整段標刪除＋新片段整段標新。
      scope:"paragraph" 時整段標刪除，新段（text，可含 \\n 多段）插在其後，可加 "style":"Heading 3" 指定新段樣式。
  {"op":"replace_image","image":N 或 "anchor":"圖說文字","path":"新圖.png","keep_size":false}
      舊圖段落標刪除（黃框，final 移除），其後插入新圖段落（藍框 DocxBoxNew）；預設沿用原圖寬、依新圖比例算高。
  {"op":"insert_after"|"insert_before","anchor":"段落內任一片段","text":"新段（\\n 分多段）","style":可選,"scope":"table"可選}
      新段落標新，沿用錨點段落樣式；scope:"table" 時插在錨點所在表格之後／之前（表格外）。
  {"op":"delete","anchor":"片段","scope":"paragraph"可選}      片段（或整段）標刪除
  {"op":"delete_row","anchor":"該列任一儲存格內文字"}          整列每格標刪除
  {"op":"insert_row_after"|"insert_row_before","anchor":"該列任一儲存格內文字","cells":["…","…"]}
      複製錨點列的格式插入新列，每格文字標新（cells 數須等於欄數）
共用：occurrence（1 起算，錨點多處命中時指定第幾個）、"note"（寫入異動清單的回饋對照備註）。
"""
import copy
import json

from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from revise_lib import (ds, OpError, box_paragraph, has_drawing, clean_template, is_attention_run, find_matches, isolate, locate, mark_run, new_run, p_runs,
                        para_text, pick_match, run_has_content, run_kind, run_simple, run_text, rpr_put, split_run, unmark_run)

OPS = {"replace", "insert_after", "insert_before", "delete", "delete_row", "insert_row_after", "insert_row_before", "cell_slash",
       "replace_image"}


def _style_id(doc, s):
    for st in doc.styles.element.findall(qn("w:style")):
        if st.get(qn("w:styleId")) == s:
            return s
        nm = st.find(qn("w:name"))
        if nm is not None and nm.get(qn("w:val")).lower() == s.lower() and st.get(qn("w:type")) == "paragraph":
            return st.get(qn("w:styleId"))
    raise OpError(f"找不到段落樣式：{s}")


def _best_rpr(p):
    """段落中文字最多的未刪除 run 的乾淨 rPr（作新文字模板，沿用字型字級）。"""
    best, bl = None, -1
    for r in p_runs(p):
        if run_kind(r) == "Deleted":
            continue
        L = len(run_text(r))
        if L > bl:
            best, bl = r, L
    return clean_template(best) if best is not None else None


def _new_paragraph(doc, src_p, text, style, theme, fresh):
    p = OxmlElement("w:p")
    ppr = src_p.find(qn("w:pPr"))
    if ppr is not None:
        ppr = copy.deepcopy(ppr)
        for x in ppr.findall(qn("w:rPr")):  # 段落標記格式不帶標記
            ppr.remove(x)
        p.append(ppr)
    tmpl = _best_rpr(src_p)
    if style:
        sid = _style_id(doc, style)
        if ppr is None:
            ppr = OxmlElement("w:pPr"); p.insert(0, ppr)
        for x in ppr.findall(qn("w:pStyle")):
            ppr.remove(x)
        ps = OxmlElement("w:pStyle"); ps.set(qn("w:val"), sid); ppr.insert(0, ps)
        for x in ppr.findall(qn("w:numPr")):
            ppr.remove(x)
        tmpl = None
    r = new_run(tmpl, text)
    p.append(r)
    mark_run(doc, r, "New", theme)
    fresh.add(r)
    return p


def _mark_pieces(doc, pieces, kind, theme, fresh):
    for r in pieces:
        mark_run(doc, r, kind, theme)
        fresh.add(r)


def _row_of(p, op):
    tr = next(p.iterancestors(qn("w:tr")), None)
    if tr is None:
        raise OpError(f"錨點不在表格內，無法做 {op['op']}：「{op['anchor']}」")
    return tr


def apply_ops(doc, ops, theme):
    """依序套用 ops；回傳異動清單 [dict]。任何錯誤丟 OpError（呼叫端不得儲存）。"""
    fresh = set()
    changes = []
    for i, op in enumerate(ops, 1):
        try:
            kind = op.get("op")
            if kind not in OPS:
                raise OpError(f"未知 op：{kind}（可用：{', '.join(sorted(OPS))}）")
            if kind == "replace_image":
                if not op.get("path"):
                    raise OpError("缺 path（新圖檔）")
                if not op.get("anchor") and not op.get("image"):
                    raise OpError("缺 anchor（圖說／圖片段落文字）或 image（第 N 張圖）")
            elif not op.get("anchor"):
                raise OpError("缺 anchor")
            if kind in ("replace", "insert_after", "insert_before") and "text" not in op:
                raise OpError("缺 text")
            ch = _apply_one(doc, op, theme, fresh)
        except OpError as e:
            raise OpError(f"第 {i} 條操作（{op.get('op')}）失敗：{e}") from None
        ch["n"] = i
        ch["note"] = op.get("note", "")
        changes.append(ch)
    return changes


def _apply_one(doc, op, theme, fresh):
    if op["op"] == "replace_image":
        return _replace_image(doc, op, theme, fresh)
    kind, anchor, occ = op["op"], op["anchor"], op.get("occurrence")
    m = pick_match(doc, anchor, occ, fresh)
    loc = locate(m.p)
    scope = op.get("scope")

    if kind == "replace" and scope != "paragraph":
        pieces = isolate(m)
        old = "".join(run_text(r) for r in pieces)
        # FillAttentionLaw：錨點整段是紫底待填（如【　】）→ 填入文字視為已處理，新文字用一般藍底；keep_attention 才保留紫
        fill = all(is_attention_run(r) for r in pieces) and not op.get("keep_attention")
        # GranularLaw（C1）：非填寫且未關閉 granular → 逐字比對，只標真正有差的字；相似度低／無共同片段 → 整段刪＋增
        if not fill and op.get("granular", True) and _granular_replace(doc, pieces, old, op["text"], theme, fresh):
            return {"op": kind + "(逐字)", "loc": loc, "old": old, "new": op["text"]}
        tmpl = clean_template(pieces[0], drop_attention=fill)
        _mark_pieces(doc, pieces, "Deleted", theme, fresh)
        nr = new_run(tmpl, op["text"])
        pieces[-1].addnext(nr)
        mark_run(doc, nr, "New", theme); fresh.add(nr)
        return {"op": kind, "loc": loc, "old": old, "new": op["text"]}

    if kind == "replace":  # scope paragraph
        old = para_text(m.p)
        _delete_paragraph(doc, m.p, theme, fresh)
        anchor_p = m.p
        for seg in reversed(op["text"].split("\n")):
            np_ = _new_paragraph(doc, anchor_p, seg, op.get("style"), theme, fresh)
            anchor_p.addnext(np_)
        return {"op": kind + "(段落)", "loc": loc, "old": old, "new": op["text"]}

    if kind == "delete":
        if scope == "paragraph":
            old = para_text(m.p)
            _delete_paragraph(doc, m.p, theme, fresh)
        else:
            pieces = isolate(m)
            old = "".join(run_text(r) for r in pieces)
            _mark_pieces(doc, pieces, "Deleted", theme, fresh)
        return {"op": kind, "loc": loc, "old": old, "new": ""}

    if kind == "delete_row":
        tr = _row_of(m.p, op)
        texts = []
        for p in tr.iter(qn("w:p")):
            texts.append(para_text(p))
            _delete_paragraph(doc, p, theme, fresh)
        return {"op": kind, "loc": loc, "old": " | ".join(texts), "new": ""}

    if kind in ("insert_after", "insert_before"):
        paras = op["text"].split("\n")
        if scope == "table":
            tbl = next(m.p.iterancestors(qn("w:tbl")), None)
            if tbl is None:
                raise OpError("scope=table 但錨點不在表格內")
            while True:  # 取最外層表格
                up = next(tbl.iterancestors(qn("w:tbl")), None)
                if up is None:
                    break
                tbl = up
            ref, src = tbl, m.p
        else:
            ref, src = m.p, m.p
        if kind == "insert_after":
            for seg in reversed(paras):
                ref.addnext(_new_paragraph(doc, src, seg, op.get("style"), theme, fresh))
        else:
            for seg in paras:
                ref.addprevious(_new_paragraph(doc, src, seg, op.get("style"), theme, fresh))
        return {"op": kind, "loc": loc + ("（表格外）" if scope == "table" else ""), "old": "", "new": op["text"]}

    if kind in ("insert_row_after", "insert_row_before"):
        tr = _row_of(m.p, op)
        cells = op.get("cells")
        tcs = tr.findall(qn("w:tc"))
        if not isinstance(cells, list) or len(cells) != len(tcs):
            raise OpError(f"cells 必須是長度 {len(tcs)} 的字串陣列")
        ntr = copy.deepcopy(tr)
        for tc, txt in zip(ntr.findall(qn("w:tc")), cells):
            ps = tc.findall(qn("w:p"))
            for extra in ps[1:]:
                tc.remove(extra)
            p = ps[0]
            tmpl = _best_rpr(p)
            for ch in list(p):
                if ch.tag != qn("w:pPr"):
                    p.remove(ch)
            if txt:
                r = new_run(tmpl, txt); p.append(r)
                mark_run(doc, r, "New", theme); fresh.add(r)
        (tr.addnext if kind.endswith("after") else tr.addprevious)(ntr)
        return {"op": kind, "loc": loc, "old": "", "new": " | ".join(cells)}
    if kind == "cell_slash":
        # 表格「不適用／不填寫」格：儲存格左上→右下斜線框線（tl2br）。框線非文字，不產修訂標記（異動清單仍列出）
        tc = next(m.p.iterancestors(qn("w:tc")), None)
        if tc is None:
            raise OpError(f"錨點不在表格內，無法做 cell_slash：「{anchor}」")
        tcpr = tc.find(qn("w:tcPr"))
        if tcpr is None:
            tcpr = OxmlElement("w:tcPr"); tc.insert(0, tcpr)
        b = tcpr.find(qn("w:tcBorders"))
        if b is None:
            b = OxmlElement("w:tcBorders")
            after = [tcpr.find(qn(t)) for t in ("w:vMerge", "w:hMerge", "w:gridSpan", "w:tcW", "w:cnfStyle")]
            after = next((e for e in after if e is not None), None)
            (after.addnext(b) if after is not None else tcpr.insert(0, b))
        for old_ in b.findall(qn("w:tl2br")):
            b.remove(old_)
        x = OxmlElement("w:tl2br")
        for k, v in (("w:val", "single"), ("w:sz", "4"), ("w:space", "0"), ("w:color", "auto")):
            x.set(qn(k), v)
        b.append(x)
        return {"op": kind, "loc": loc, "old": "", "new": "（斜線：不適用）"}
    raise OpError("未實作的 op")


GRANULAR_MIN = 0.5  # 同 rebase 的 SIM_MIN：詞元相似度低於此值視為整段改寫


def _granular_plan(pieces, old, new):
    """逐字比對計畫：回傳 [(a_start, a_end, b_text)]（舊文座標；a_start==a_end＝純插入），不可行回 None（不動文件）。"""
    from rebase_lib import diff_segments
    merged, ratio = diff_segments(old, new)
    if ratio < GRANULAR_MIN or not any(t == "eq" and a for t, a, _ in merged):
        return None
    plan, pos = [], 0
    for tag, a, b in merged:
        if tag == "chg":
            plan.append((pos, pos + len(a), b))
        pos += len(a)
    if not plan:
        return None  # 新舊相同：沿用整段刪＋增（舊行為）
    cuts = {x for s_, e_, _ in plan for x in (s_, e_)}
    off = 0
    for r in pieces:  # 切點落在含 tab／換行等非純文字 run 內 → 無法切割，退回整段
        L = len(run_text(r))
        if not run_simple(r) and any(off < c < off + L for c in cuts):
            return None
        off += L
    return plan


def _granular_replace(doc, pieces, old, new, theme, fresh):
    """replace 逐字比對：相同字保留原 run 樣式（不標），舊文有差處標 Deleted、緊接插入新片段標 New。回傳是否已套用。"""
    plan = _granular_plan(pieces, old, new)
    if plan is None:
        return False
    runs = list(pieces)

    def spans():
        out, off = [], 0
        for r in runs:
            L = len(run_text(r)); out.append((r, off, off + L)); off += L
        return out

    for c in sorted({x for s_, e_, _ in plan for x in (s_, e_)}):
        for k, (r, a, b) in enumerate(spans()):
            if a < c < b:
                runs.insert(k + 1, split_run(r, c - a))
                break
    for s_, e_, b_text in reversed(plan):  # 由後往前：插入新 run 不影響前段座標
        sp = spans()
        dels = [r for r, a, b in sp if a >= s_ and b <= e_ and b > a]
        before = [r for r, a, b in sp if b <= s_ and b > a]
        after = [r for r, a, b in sp if a >= e_ and b > a]
        src = dels[0] if dels else (before[-1] if before else after[0])
        tmpl = clean_template(src)
        _mark_pieces(doc, dels, "Deleted", theme, fresh)
        if b_text:
            nr = new_run(tmpl, b_text)
            if dels:
                dels[-1].addnext(nr)
            elif before:
                before[-1].addnext(nr)
            else:
                after[0].addprevious(nr)
            mark_run(doc, nr, "New", theme); fresh.add(nr)
    return True


# ---------- replace_image（C2）：舊圖段落標刪除（黃框），其後插入新圖段落（藍框 DocxBoxNew） ----------
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R_EMBED = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"


def _live_image_paragraphs(doc, fresh):
    """內文層圖片段落（同 --mark-image 的範圍：非表格內），排除已標刪除與本輪新增者（同錨點搜尋範圍律）。"""
    from rebase_lib import image_paragraphs
    out = []
    for p in image_paragraphs(doc):
        rs = [r for r in p_runs(p) if r.find(".//" + qn("w:drawing")) is not None]
        if rs and not any(r in fresh or run_kind(r) == "Deleted" for r in rs):
            out.append(p)
    return out


def _image_target(doc, op, fresh):
    live = _live_image_paragraphs(doc, fresh)
    if op.get("image"):
        n = op["image"]
        if not isinstance(n, int) or not 1 <= n <= len(live):
            raise OpError(f"image={n!r} 超出範圍（可替換的內文層圖片共 {len(live)} 張，依文件順序 1 起算）")
        return live[n - 1]
    m = pick_match(doc, op["anchor"], op.get("occurrence"), fresh)
    if m.p in live:
        return m.p
    for nb in (m.p.getprevious(), m.p.getnext()):  # 錨點＝圖說：圖在圖說上方（常見）或下方
        if nb is not None and nb in live:
            return nb
    raise OpError(f"錨點所在段落及其前後段都不是可替換的圖片段落：「{op['anchor']}」（改用 image=N 指定第幾張圖）")


def _resolve_image_path(op):
    from pathlib import Path
    p = Path(op["path"]).expanduser()
    if not p.is_absolute() and not p.is_file() and op.get("_base"):
        p = Path(op["_base"]) / p
    if not p.is_file():
        raise OpError(f"找不到新圖檔：{op['path']}")
    return p


def _replace_image(doc, op, theme, fresh):
    from PIL import Image
    p = _image_target(doc, op, fresh)
    path = _resolve_image_path(op)
    blips = list(p.iter(A_NS + "blip"))
    if len(blips) != 1:
        raise OpError(f"該圖片段落含 {len(blips)} 張圖，replace_image 只支援單圖段落")
    np_ = copy.deepcopy(p)
    for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
        for e in list(np_.iter(qn(tag))):
            e.getparent().remove(e)
    ppr = np_.find(qn("w:pPr"))
    if ppr is not None:
        for e in ppr.findall(qn("w:sectPr")):  # 分節符只留在舊段
            ppr.remove(e)
    with open(path, "rb") as f:
        rid, _ = doc.part.get_or_add_image(f)
    next(np_.iter(A_NS + "blip")).set(R_EMBED, rid)
    with Image.open(path) as im:
        w, h = im.size
    ext = next(np_.iter(WP + "extent"))
    cx, cy = int(ext.get("cx")), int(ext.get("cy"))
    if not op.get("keep_size"):  # 預設：沿用原圖寬、依新圖比例算高（高度不超過直向可用高×0.9，超過則等比縮）
        cy = int(cx * h / w)
        maxh = int(ds.PIC_MAXH_PORT_CM * 360000)
        if cy > maxh:
            cx, cy = int(cx * maxh / cy), maxh
    for e in list(np_.iter(WP + "extent")) + list(np_.iter(A_NS + "ext")):
        e.set("cx", str(cx)); e.set("cy", str(cy))
    ids = [int(d.get("id")) for d in doc.element.body.iter(WP + "docPr") if (d.get("id") or "").isdigit()]
    for d in np_.iter(WP + "docPr"):
        d.set("id", str(max(ids + [0]) + 1)); d.set("name", path.name)
    for c in np_.iter("{http://schemas.openxmlformats.org/drawingml/2006/picture}cNvPr"):
        c.set("name", path.name)
    for r in p_runs(np_):
        if run_kind(r):
            unmark_run(r)
    _delete_paragraph(doc, p, theme, fresh)  # 舊圖：run 黃刪＋黃框（final 整段移除）
    p.addnext(np_)
    for r in p_runs(np_):
        if run_has_content(r):
            mark_run(doc, r, "New", theme); fresh.add(r)
    box_paragraph(doc, np_, "New", theme)  # 藍框（含段落層單行距）；下一版 New→Prev 轉綠框
    idx = _live_image_paragraphs(doc, set()).index(np_) + 1
    return {"op": "replace_image", "loc": locate(p) + f" 圖{idx}", "old": "（舊圖，保留黃框至 final）",
            "new": f"（新圖 {path.name}，{cx / 360000:.1f}×{cy / 360000:.1f} cm）"}


def _delete_paragraph(doc, p, theme, fresh):
    for r in p_runs(p):
        if run_kind(r) == "Deleted" or not run_has_content(r):
            continue
        mark_run(doc, r, "Deleted", theme)
        fresh.add(r)
    if has_drawing(p):  # 圖片段落：加黃色外框（docx-finalize 會連段落一併移除）
        box_paragraph(doc, p, "Deleted", theme)


def load_ops(path):
    import sys
    raw = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    data = json.loads(raw)
    if isinstance(data, dict):
        data = data.get("ops")
    if not isinstance(data, list) or not data:
        raise OpError("ops 必須是非空陣列（或 {\"ops\": [...]}）")
    if path != "-":  # replace_image 的相對 path：找不到時以 ops 檔所在目錄為基準
        from pathlib import Path
        for op in data:
            if isinstance(op, dict):
                op.setdefault("_base", str(Path(path).resolve().parent))
    return data
