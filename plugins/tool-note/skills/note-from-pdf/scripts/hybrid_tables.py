"""hybrid_tables.py — hybrid_extract 的表格偵測／渲染層（contains／_tiles…plan_tables；I45 自 hybrid_extract.py 拆出以守 SizeLaw）。
由 hybrid_extract 重新匯出；本模組不 import hybrid_extract（無循環）。"""
import re

import pymupdf
import md_struct
import xcheck as xc


# ------------------------------------------------------------------ visibility / classification
def contains(outer, inner, frac=0.9):
    r = pymupdf.Rect(outer) & pymupdf.Rect(inner)
    ia = pymupdf.Rect(inner).get_area()
    return ia > 0 and r.get_area() / ia >= frac


def _tiles(spans, R, C):
    occ = [[0] * C for _ in range(R)]
    for (r, c), (rs, cs) in spans.items():
        for i in range(r, min(R, r + rs)):
            for j in range(c, min(C, c + cs)):
                occ[i][j] += 1
    return all(v == 1 for row in occ for v in row)


def _spans_from_none(t, keep, C):
    """舊法（i01 原型）：只看保留列的 None 佈局，先橫（colspan）後縱（rowspan）。"""
    grid = [[(c is not None) for c in t.rows[r].cells[:C]] + [False] * (C - len(t.rows[r].cells[:C])) for r in keep]
    R = len(grid)
    spans, covered = {}, set()
    for r in range(R):
        for c in range(C):
            if not grid[r][c] or (r, c) in covered:
                continue
            cs = 1
            while c + cs < C and not grid[r][c + cs] and (r, c + cs) not in covered:
                cs += 1
            rs = 1
            while r + rs < R and all(not grid[r + rs][c + k] for k in range(cs)):
                rs += 1
            for i in range(r, r + rs):
                for j in range(c, c + cs):
                    covered.add((i, j))
            spans[(r, c)] = (rs, cs)
    return spans


def _fix_interleaved(t, data, spans):
    """extract() 以字元座標歸格，兩種失真都改以 span 為單位、依 (y, x) 重組該格（SpanIntegrity：一個 span 的字只歸一格，
    歸 span 中心所在格）：
      ‧ 交錯：其他 span（如被表格底色蓋住的頁尾「示範管理署」）落在格內，字元交錯（「乙示區範管理署」）
      ‧ 溢出（i08）：span 尾字超出格右界（p16「…（委託驗證）」的「）」x1 843 > 格界 832.7）被切進右鄰格
        （「）<br>2,323」）。偵測＝格文字字數 ≠ 中心在格內的 span 字數；舊判準「span 字串不在格文字中」
        會被同格內另一行相同字串（第 3、4 行「…（委託驗」＋「證）」）騙過。"""
    def ctr(sp):
        return pymupdf.Point((sp["bbox"].x0 + sp["bbox"].x1) / 2, (sp["bbox"].y0 + sp["bbox"].y1) / 2)
    for r, row in enumerate(t.rows[:len(data)]):
        for c, bb in enumerate(row.cells[:len(data[r])]):
            if bb is None or not data[r][c]:
                continue
            cell = pymupdf.Rect(bb)
            mine = [sp for sp in spans if cell.contains(ctr(sp))]
            flat = "".join(data[r][c].split())
            own = sum(len("".join(sp["text"].split())) for sp in mine)
            if not mine:
                # 格內字全是鄰格 span 溢出的尾字 ⇒ 歸還鄰格（該格重組時會收回）
                if any(cell.intersects(sp["bbox"]) for sp in spans) and \
                        all(any(pymupdf.Rect(o).contains(ctr(sp)) for o in row.cells if o is not None)
                            for sp in spans if cell.intersects(sp["bbox"])):
                    data[r][c] = ""
                continue
            if any("".join(sp["text"].split()) not in flat for sp in mine) or own != len(flat):
                mine.sort(key=lambda sp: (round(sp["bbox"].y0 / 3), sp["bbox"].x0))
                lines, last, prev = [], None, None
                for sp in mine:
                    key = round(sp["bbox"].y0 / 3)
                    if lines and key == last:
                        gap = sp["bbox"].x0 - prev["bbox"].x1
                        sep = " " if gap > 0.25 * sp["size"] and not lines[-1].endswith(" ") \
                            and not sp["text"].startswith(" ") else ""
                        lines[-1] += sep + sp["text"]
                    else:
                        lines.append(sp["text"])
                    last, prev = key, sp
                data[r][c] = "\n".join(x.strip() for x in lines)
    return data


def _drop_furniture(t, data, spans):
    """頁尾（跨頁同位置重複的 span，位於頁面上／下緣帶）落進表格最末列的格內（p19 第 29 列「甲市乙區示範管理署」）
    ⇒ 從格文字移除，交回文字行輸出（字不丟：in_table 判定不再承載它）。"""
    H = max((sp["bbox"].y1 for sp in spans), default=0) or 1
    furn = [sp for sp in spans if sp.get("furn") and sp["text"].strip()]
    if not furn:
        return data
    try:
        ph = t.page.rect.height
    except Exception:  # noqa: BLE001
        ph = H
    furn = [sp for sp in furn if (sp["bbox"].y0 + sp["bbox"].y1) / 2 >= 0.92 * ph
            or (sp["bbox"].y0 + sp["bbox"].y1) / 2 <= 0.06 * ph]
    for r, row in enumerate(t.rows[:len(data)]):
        for c, bb in enumerate(row.cells[:len(data[r])]):
            if bb is None or not data[r][c]:
                continue
            cell = pymupdf.Rect(bb)
            for sp in furn:
                ctr = pymupdf.Point((sp["bbox"].x0 + sp["bbox"].x1) / 2, (sp["bbox"].y0 + sp["bbox"].y1) / 2)
                txt = sp["text"].strip()
                if cell.contains(ctr) and txt in data[r][c]:
                    v = data[r][c].replace(txt, "", 1)
                    data[r][c] = "\n".join(x.rstrip() for x in v.split("\n") if x.strip())
    return data


CELL_LEAD = re.compile(r"^([A-Za-z\u3400-\u9fff]{1,6}\d{1,3})\s*[：:]")  # 格內條列行首「詞＋編號：」（編號6：）


def _cell_text(v):
    """格內文字：每行 ≤1 字（直書標籤「量／化／效／益」）⇒ 直接相接；CJK 換行續接（前行寬度 ≥ 格內最長行 75%）⇒ 相接；
    其餘換行 ⇒ <br>（GFM 格內換行）。i08：格內 ≥ 2 行以同一行首標記（「詞＋編號：」數字正規化後相同，如
    編號6：／編號11：／編號12：）起頭 ⇒ 格內條列，這些行前一律 <br>（p16 三行原被併成一長串）。只動換行，不動字。"""
    ls = [x.strip() for x in (v or "").split("\n")]
    ls = [x for x in ls if x]
    if not ls:
        return ""
    if len(ls) > 1 and all(len(x) <= 1 for x in ls):
        return "".join(ls)
    leads = [re.sub(r"\d+", "#", m.group(1)) if (m := CELL_LEAD.match(x)) else None for x in ls]
    rep = {k for k in leads if k and leads.count(k) >= 2}

    def w(x):
        return sum(2 if md_struct.CJK.match(c) else 1 for c in x)
    mx = max(w(x) for x in ls)
    out = ls[0]
    for k, (prev, x) in enumerate(zip(ls, ls[1:]), 1):
        if leads[k] in rep:
            out += "<br>" + x
        elif md_struct.CJK.match(prev[-1]) and md_struct.CJK.match(x[0]) and w(prev) >= 0.75 * mx:
            out += x
        else:
            out += "<br>" + x
    return out


def _grid_spans(t, data):
    """cell bbox → {(r, c): (rowspan, colspan)}（cell 右緣跨過幾條欄起點＝colspan、下緣跨過幾條列起點＝rowspan）。"""
    R = len(data)
    C = max((len(r) for r in data), default=0)
    rows = t.rows
    col_x = [None] * C
    for row in rows:
        for c, bb in enumerate(row.cells[:C]):
            if bb is not None:
                col_x[c] = bb[0] if col_x[c] is None else min(col_x[c], bb[0])
    for c in range(C):
        if col_x[c] is None:
            col_x[c] = (col_x[c - 1] if c and col_x[c - 1] is not None else t.bbox[0]) + 0.01
    row_y = [row.bbox[1] for row in rows]
    spans = {}
    for r, row in enumerate(rows[:R]):
        for c, bb in enumerate(row.cells[:C]):
            if bb is None:
                continue
            cs = 1 + sum(1 for c2 in range(c + 1, C) if col_x[c2] < bb[2] - 1)
            rs = 1 + sum(1 for r2 in range(r + 1, R) if row_y[r2] < bb[3] - 1)
            spans[(r, c)] = (rs, cs)
    return spans, R, C


def _table_grid(t, spans, rows_subset):
    """table_to_md 第一段：抽格、去插錯／頁首尾字、棋盤檢查、破碎偵測、假欄刪除。"""
    data = t.extract()
    if spans:
        data = _fix_interleaved(t, data, spans)
        data = _drop_furniture(t, data, spans)
    sp, R, C = _grid_spans(t, data)
    keep = [r for r in range(R) if any((v or "").strip() for v in data[r])
            and (rows_subset is None or r in rows_subset)]
    if not keep or C == 0:
        return None
    kset = set(keep)
    idx = {r: i for i, r in enumerate(keep)}
    sp2 = {}
    for (r, c), (rs, cs) in sp.items():
        if r in kset:
            sp2[(idx[r], c)] = (max(1, sum(1 for x in range(r, r + rs) if x in kset)), cs)
    data = [data[r] for r in keep]
    R = len(data)
    if not _tiles(sp2, R, C):
        if rows_subset is not None:
            return None
        sp2 = _spans_from_none(t, keep, C)
        if not _tiles(sp2, R, C):
            return None
    # 破碎偵測：非空起點格中「只有標點、沒有任何字」者 ≥ 2 ⇒ 表格線切壞（附件二 p4「、」格）
    frag = sum(1 for (r, c) in sp2 if (data[r][c] or "").strip()
               and not ("".join((data[r][c] or "").split()).strip("、，,。．；;：:（）()「」")))
    if frag >= 2:
        return None
    # 格幾何（供「span 是否由此格承載」判定；只認 span 落在格內且字串在該格文字中）
    cells_geo = []
    for (r, c) in sp2:
        cl = t.rows[keep[r]].cells[c] if c < len(t.rows[keep[r]].cells) else None
        bb = cl if cl is not None else t.rows[keep[r]].bbox
        cells_geo.append((tuple(bb), xc.norm(data[r][c] or "")))
    # 假欄
    origin_cols = {c for (r, c) in sp2}
    drop = [c for c in range(C) if c not in origin_cols]
    if drop:
        sp3 = {}
        for (r, c), (rs, cs) in sp2.items():
            sp3[(r, c - sum(1 for d in drop if d < c))] = (rs, cs - sum(1 for d in drop if c < d < c + cs))
        data = [[v for c, v in enumerate(row[:C]) if c not in drop] for row in data]
        sp2, C = sp3, C - len(drop)
    return data, sp2, R, C, cells_geo, drop


def _table_layout(data, sp2, R, C, cells_geo, drop):
    """table_to_md 第二段：表名／表頭合併／假列假欄 → (cap, h, head, grid, C, body_rows, section, info)。"""
    txt = {(r, c): _cell_text(data[r][c] if c < len(data[r]) else "") for (r, c) in sp2}
    info = {"merged": any(v != (1, 1) for v in sp2.values()), "dropped_cols": len(drop), "cells": cells_geo}
    cap, r0 = None, 0
    if R > 1 and sp2.get((0, 0), (0, 0))[1] == C and sp2[(0, 0)][0] == 1:
        cap, r0 = txt[(0, 0)], 1
    h = max((rs for (r, c), (rs, cs) in sp2.items() if r == r0), default=1)
    h = max(1, min(h, R - r0))
    grid = [[""] * C for _ in range(R)]
    cont = [[False] * C for _ in range(R)]  # 此格值來自仍延續到下一列的 rowspan（i06 空列判定）
    section = set()
    for (r, c), (rs, cs) in sp2.items():
        v = txt[(r, c)]
        if r >= r0 + h and cs == C and C > 1:
            section.add(r)
        for i in range(r, min(R, r + rs)):
            for j in range(c, min(C, c + cs)):
                grid[i][j] = v if (j == c or i < r0 + h) else ""
                cont[i][j] = i < min(R, r + rs) - 1
    head = []
    for j in range(C):
        vals = []
        for i in range(r0, r0 + h):
            if grid[i][j] and (not vals or vals[-1] != grid[i][j]):
                vals.append(grid[i][j])
        head.append("<br>".join(vals))
    # i06（p22）：跨欄表頭下方無子表頭 ⇒ 值只留首欄（不再「計畫效益｜計畫效益｜計畫效益」）
    for j in range(C - 1, 0, -1):
        if head[j] and head[j] == head[j - 1]:
            head[j] = ""
    # 假列：表身某列除了「延續到下一列的 rowspan 重複值」外全空 ⇒ 刪（值在下一列仍在，零損失）
    body_rows = [i for i in range(r0 + h, R)
                 if i in section or not all(grid[i][j] == "" or cont[i][j] for j in range(C))]
    dropped_rows = (R - r0 - h) - len(body_rows)
    # 假欄：表頭空且表身全空 ⇒ 刪（p22 直排合併格右側的空欄）
    empty_cols = [j for j in range(C) if not head[j] and all(grid[i][j] == "" for i in body_rows)]
    if empty_cols and len(empty_cols) < C:
        keepc = [j for j in range(C) if j not in empty_cols]
        head = [head[j] for j in keepc]
        grid = [[row[j] for j in keepc] for row in grid]
        C = len(keepc)
        info["dropped_cols"] += len(empty_cols)
    info["dropped_rows"] = dropped_rows
    return cap, h, head, grid, C, body_rows, section, info


def _table_gfm(cap, h, head, grid, C, body_rows, section, info):
    """table_to_md 第三段：輸出 GFM。"""
    out = []
    if cap:
        out += [f"**{md_struct.cell_esc(cap)}**", ""]

    def row(cells):
        return "| " + " | ".join(md_struct.cell_esc(x).replace("&lt;br>", "<br>") for x in cells) + " |"
    out.append(row(head))
    out.append("|" + "---|" * C)
    for i in body_rows:
        cells = list(grid[i])
        line = row(cells)
        if i in section and cells[0]:
            line = "| **" + md_struct.cell_esc(cells[0]).replace("&lt;br>", "<br>") + "** |" + " |" * (C - 1)
        out.append(line)
    info.update({"format": "gfm", "caption": bool(cap), "header_rows": h})
    return "\n".join(out), 1 + len(body_rows), C, info


def table_to_md(t, spans=None, rows_subset=None):
    """find_tables() 表格 → (md, rows, cols, info)；無法組成棋盤（偵測破碎）⇒ None（呼叫端改以文字行保留）。
    GFM 優先（業界做法，同 Docling export_to_markdown）：
      ‧ 首列單一整列合併格 ⇒ 表名（粗體段落，置於表前）
      ‧ 多列表頭（首列含 rowspan）⇒ 逐欄合併成單列表頭（上層<br>下層，跨欄表頭每欄重複）
      ‧ 表身 rowspan ⇒ 各列重複該值；colspan ⇒ 值置首格、其餘空；整列合併格（分節列）⇒ 首格粗體
      ‧ 從未當過格起點、永遠被左側 colspan 蓋住的欄（偵測假欄）⇒ 刪除
      ‧ 同時跨列又跨欄的格 ⇒ 每列首欄重複、其餘欄空
    不再輸出 HTML <table>：能組成棋盤的表一律可無損展開成 GFM；組不成棋盤（偵測破碎）⇒ 回 None 改文字行，
    因為 HTML 也只會把錯誤的格線原樣固化（附件二 p4 實例）。HTML 只剩 VLM 自帶且解析失敗的表（md_struct）。
    rows_subset：只取這些列（容器表格拆出的普通列段）。"""
    g = _table_grid(t, spans, rows_subset)
    if g is None:
        return None
    return _table_gfm(*_table_layout(*g))


def plan_tables(page, spans):
    """find_tables() → 表格段清單 [{bbox, md, rows, cols, info}] 與 sidecar 摘要。
    容器表格（框內另有表格，如申請書外框）⇒ 不含子表的列各自成段，含子表的列拆回文字行（避免整頁內容重複兩次）；
    破碎表格 ⇒ 不成表，文字行保留。"""
    tabs = [(t, "lines") for t in page.find_tables().tables]
    # 預設 lines 策略會把填色矩形當格線：同一張表在 lines_strict（只認真實線段）下欄數較少 ⇒ 前者多出幻影欄
    # （附件二 p4「平台分層」8 欄→3 欄、並在框內多偵測一張幻影小表）⇒ 改用 lines_strict 版本、丟其框內幻影表
    try:
        strict = list(page.find_tables(strategy="lines_strict").tables)
    except Exception:  # noqa: BLE001
        strict = []
    for S in strict:
        sb = pymupdf.Rect(S.bbox)
        for k, (t, _) in enumerate(tabs):
            tb = pymupdf.Rect(t.bbox)
            if (tb & sb).get_area() >= 0.9 * max(tb.get_area(), sb.get_area()) and t.col_count > S.col_count:
                tabs[k] = (S, "lines_strict")
                tabs = [(u, g) for (u, g) in tabs if u is S or not contains(sb, u.bbox, 0.9)]
                break
    segs, side, regions = [], [], []
    for i, (t, strat) in enumerate(tabs):
        ex = [r for r in t.extract() if any((v or "").strip() for v in r)]
        ent = {"src": [len(ex), len(ex[0]) if ex else 0], "md": [], "strategy": strat}
        inner = [u for j, (u, _) in enumerate(tabs) if j != i and contains(t.bbox, u.bbox, 0.9)]
        runs = []
        if inner:
            ent["mode"] = "container"
            cur = []
            for r, row in enumerate(t.rows):
                rb = pymupdf.Rect(row.bbox)
                if any((rb & pymupdf.Rect(u.bbox)).get_area() > 0.05 * max(rb.get_area(), 1e-6) for u in inner):
                    if cur:
                        runs.append(cur)
                    cur = []
                else:
                    cur.append(r)
            if cur:
                runs.append(cur)
            inrun = {r for run in runs for r in run}
            for r, row in enumerate(t.rows):
                if r not in inrun:  # 拆回文字的容器列：每格一區，區內自成閱讀單元（左欄標籤先於右欄內容）
                    regions += [pymupdf.Rect(cl) for cl in row.cells if cl is not None]
        else:
            ent["mode"] = "table"
            runs = [None]
        for run in runs:
            res = table_to_md(t, spans, set(run) if run is not None else None)
            if res is None:
                continue
            mdx, R, C, info = res
            bb = pymupdf.Rect(t.bbox) if run is None else \
                pymupdf.Rect(t.rows[run[0]].bbox) | pymupdf.Rect(t.rows[run[-1]].bbox)
            cells = info.pop("cells", [])
            segs.append({"bbox": bb, "md": mdx, "rows": R, "cols": C, "info": info, "cells": cells})
            ent["md"].append([R, C, info.get("format")])
        if ent["mode"] == "table" and not ent["md"]:
            ent["mode"] = "dissolved"
        side.append(ent)
    return segs, side, regions
