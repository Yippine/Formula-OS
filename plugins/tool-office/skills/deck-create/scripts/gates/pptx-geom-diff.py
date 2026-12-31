#!/usr/bin/env python3
"""
pptx-geom-diff.py — 逐 slide 逐 shape 幾何/文字屬性 diff 工具（python-pptx 1.0.2）

用法:
    python3 pptx-geom-diff.py 目標.pptx 自製.pptx [--out report.md] [--json out.json] [--tol-in 0.005]
    delta = B − A（自製 − 目標）：正值＝自製偏大需減。兩檔張數必須一致，否則 ABORT。

比對範圍:
  - 幾何: left/top/width/height（EMU -> in，3 位小數）、rotation
  - 文字框 bodyPr: lIns/tIns/rIns/bIns（in）、wrap、anchor、autofit type
  - 段落: spcBef/spcAft（pt）、lnSpc（pct 或 pt）、對齊 alignment
  - run: size(pt)/bold/italic/font name/color(hex)
  - 圖片: crop（srcRect left/top/right/bottom, 百分比）
  - group 內遞迴；表格 cell 逐格比對其文字與位置（table 本身位置/大小）
  - shape 配對：先 name+text-hash 精準配對；失敗則同 slide 內按幾何最近鄰配對（貪婪）；
    無法配對者列為 added / removed。

差異 <= tol_in（僅對長度類屬性適用）視為相同，不列入報告。
"""

import sys
import json
import argparse
import hashlib
from collections import defaultdict, Counter

from pptx import Presentation
from pptx.util import Emu
from pptx.enum.shapes import MSO_SHAPE_TYPE

EMU_PER_IN = 914400


def emu_to_in(v):
    if v is None:
        return None
    return round(v / EMU_PER_IN, 3)


def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def text_of_shape(shape):
    if shape.has_text_frame:
        return shape.text_frame.text or ""
    if getattr(shape, "has_table", False):
        try:
            cells = []
            for row in shape.table.rows:
                for cell in row.cells:
                    cells.append(cell.text or "")
            return "\t".join(cells)
        except Exception:
            return ""
    return ""


def name_text_hash(shape):
    name = shape.name or ""
    txt = text_of_shape(shape)
    h = hashlib.sha1((name + "||" + txt).encode("utf-8")).hexdigest()[:12]
    return h


def get_geom(shape):
    return {
        "left_in": emu_to_in(safe(lambda: shape.left)),
        "top_in": emu_to_in(safe(lambda: shape.top)),
        "width_in": emu_to_in(safe(lambda: shape.width)),
        "height_in": emu_to_in(safe(lambda: shape.height)),
        "rotation": safe(lambda: round(shape.rotation, 2)),
    }


def color_hex(color_format):
    try:
        if color_format is None:
            return None
        if color_format.type is None:
            return None
        t = str(color_format.type)
        if "RGB" in t:
            return str(color_format.rgb)
        if "SCHEME" in t or "THEME" in t:   # python-pptx 的主題色型別字串是 SCHEME
            return f"THEME:{color_format.theme_color}"
        return t
    except Exception:
        return None


def get_bodypr(shape):
    """讀取文字框 bodyPr 底層 XML 屬性（python-pptx 高階 API 未完整封裝）。"""
    out = {
        "lIns_in": None, "tIns_in": None, "rIns_in": None, "bIns_in": None,
        "wrap": None, "anchor": None, "autofit": None,
    }
    if not shape.has_text_frame:
        return out
    tf = shape.text_frame
    try:
        bodyPr = tf._txBody.bodyPr
    except Exception:
        return out
    if bodyPr is None:
        return out

    def attr_in(name):
        v = bodyPr.get(name)
        if v is None:
            return None
        try:
            return round(int(v) / EMU_PER_IN, 3)
        except Exception:
            return None

    out["lIns_in"] = attr_in("lIns")
    out["tIns_in"] = attr_in("tIns")
    out["rIns_in"] = attr_in("rIns")
    out["bIns_in"] = attr_in("bIns")
    out["wrap"] = bodyPr.get("wrap")
    out["anchor"] = bodyPr.get("anchor")
    # autofit: normAutofit / spAutoFit / noAutofit 子節點
    ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    for tag in ("normAutofit", "spAutoFit", "noAutofit"):
        if bodyPr.find(ns + tag) is not None:
            out["autofit"] = tag
            break
    return out


def get_paragraphs(shape):
    """回傳每段落的 spcBef/spcAft(pt)/lnSpc/alignment 及每個 run 的樣式。"""
    if not shape.has_text_frame:
        return []
    paras = []
    for p in shape.text_frame.paragraphs:
        spc_bef = safe(lambda: p.space_before.pt if p.space_before else None)
        spc_aft = safe(lambda: p.space_after.pt if p.space_after else None)
        line_spc = safe(lambda: p.line_spacing)
        align = safe(lambda: str(p.alignment) if p.alignment else None)
        runs = []
        for r in p.runs:
            f = r.font
            runs.append({
                "text_head": (r.text or "")[:20],
                "sz_pt": safe(lambda: f.size.pt if f.size else None),
                "bold": safe(lambda: f.bold),
                "italic": safe(lambda: f.italic),
                "font_name": safe(lambda: f.name),
                "color": safe(lambda: color_hex(f.color)),
            })
        paras.append({
            "spcBef_pt": spc_bef, "spcAft_pt": spc_aft,
            "lnSpc": line_spc, "align": align, "runs": runs,
        })
    return paras


def get_image_crop(shape):
    if shape.shape_type != MSO_SHAPE_TYPE.PICTURE:
        return None
    try:
        return {
            "crop_left": round(shape.crop_left, 4),
            "crop_top": round(shape.crop_top, 4),
            "crop_right": round(shape.crop_right, 4),
            "crop_bottom": round(shape.crop_bottom, 4),
        }
    except Exception:
        return None


def flatten_shapes(shapes, path_prefix="", offset=(0, 0)):
    """遞迴展開 group，回傳 [(path, shape)]；path 記錄巢狀路徑方便對照。"""
    out = []
    for idx, shape in enumerate(shapes):
        path = f"{path_prefix}/{shape.shape_type}[{idx}]:{shape.name}"
        out.append((path, shape))
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            try:
                out.extend(flatten_shapes(shape.shapes, path))
            except Exception:
                pass
    return out


def build_record(path, shape):
    rec = {
        "path": path,
        "name": shape.name,
        "shape_type": str(shape.shape_type),
        "text_head": (text_of_shape(shape) or "")[:20],
        "geom": get_geom(shape),
        "bodyPr": get_bodypr(shape),
        "paragraphs": get_paragraphs(shape),
        "image_crop": get_image_crop(shape),
        "is_table": bool(getattr(shape, "has_table", False)),
    }
    if rec["is_table"]:
        try:
            rows = []
            for r in shape.table.rows:
                cells = []
                for c in r.cells:
                    cells.append({"text": (c.text or "")[:20]})
                rows.append(cells)
            rec["table_cells"] = rows
        except Exception:
            rec["table_cells"] = None
    rec["hash"] = name_text_hash(shape)
    return rec


def extract_slide_records(slide):
    flat = flatten_shapes(slide.shapes)
    return [build_record(path, shape) for path, shape in flat]


def match_shapes(a_recs, b_recs):
    """回傳 (pairs, only_a, only_b)。pairs: list of (a_rec, b_rec)"""
    a_by_hash = defaultdict(list)
    for r in a_recs:
        a_by_hash[r["hash"]].append(r)
    b_by_hash = defaultdict(list)
    for r in b_recs:
        b_by_hash[r["hash"]].append(r)

    pairs = []
    used_a, used_b = set(), set()

    for h, a_list in a_by_hash.items():
        b_list = b_by_hash.get(h, [])
        n = min(len(a_list), len(b_list))
        for i in range(n):
            pairs.append((a_list[i], b_list[i]))
            used_a.add(id(a_list[i]))
            used_b.add(id(b_list[i]))

    remain_a = [r for r in a_recs if id(r) not in used_a]
    remain_b = [r for r in b_recs if id(r) not in used_b]

    def center(r):
        g = r["geom"]
        l = g["left_in"] or 0
        t = g["top_in"] or 0
        w = g["width_in"] or 0
        h = g["height_in"] or 0
        return (l + w / 2, t + h / 2)

    used_b2 = set()
    for a in remain_a:
        best, best_d = None, None
        ca = center(a)
        for b in remain_b:
            if id(b) in used_b2:
                continue
            if b["shape_type"] != a["shape_type"]:
                continue
            cb = center(b)
            d = (ca[0] - cb[0]) ** 2 + (ca[1] - cb[1]) ** 2
            if best_d is None or d < best_d:
                best_d, best = d, b
        if best is not None:
            pairs.append((a, best))
            used_b2.add(id(best))

    remain_a2 = [r for r in remain_a if id(r) not in {id(p[0]) for p in pairs if p[0] in remain_a}]
    only_a = [r for r in remain_a if r not in [p[0] for p in pairs]]
    only_b = [r for r in remain_b if id(r) not in used_b2]

    return pairs, only_a, only_b


def near_eq(a, b, tol):
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    return a == b


LEN_ATTRS = {"left_in", "top_in", "width_in", "height_in",
             "lIns_in", "tIns_in", "rIns_in", "bIns_in"}


def diff_records(a, b, tol):
    diffs = []

    for k, av in a["geom"].items():
        bv = b["geom"].get(k)
        tolerance = tol if k in LEN_ATTRS or k == "rotation" and False else (tol if k != "rotation" else 0.1)
        if k == "rotation":
            tolerance = 0.1
        if not near_eq(av, bv, tolerance):
            diffs.append({"attr": f"geom.{k}", "a": av, "b": bv,
                           "delta": (round(bv - av, 3) if isinstance(av, (int, float)) and isinstance(bv, (int, float)) else None)})

    for k, av in a["bodyPr"].items():
        bv = b["bodyPr"].get(k)
        tolerance = tol if k in LEN_ATTRS else 0
        if isinstance(av, str) or isinstance(bv, str):
            if av != bv:
                diffs.append({"attr": f"bodyPr.{k}", "a": av, "b": bv, "delta": None})
        elif not near_eq(av, bv, tolerance):
            diffs.append({"attr": f"bodyPr.{k}", "a": av, "b": bv,
                           "delta": (round(bv - av, 3) if isinstance(av, (int, float)) and isinstance(bv, (int, float)) else None)})

    pa, pb = a["paragraphs"], b["paragraphs"]
    for i in range(max(len(pa), len(pb))):
        ea = pa[i] if i < len(pa) else None
        eb = pb[i] if i < len(pb) else None
        if ea is None or eb is None:
            diffs.append({"attr": f"paragraph[{i}]", "a": "∃" if ea else "∅",
                           "b": "∃" if eb else "∅", "delta": None})
            continue
        for k in ("spcBef_pt", "spcAft_pt", "lnSpc", "align"):
            av, bv = ea.get(k), eb.get(k)
            tolerance = 0.5 if k in ("spcBef_pt", "spcAft_pt") else (0.01 if k == "lnSpc" else 0)
            if isinstance(av, str) or isinstance(bv, str) or av is None or bv is None:
                if av != bv:
                    diffs.append({"attr": f"paragraph[{i}].{k}", "a": av, "b": bv, "delta": None})
            elif not near_eq(av, bv, tolerance):
                diffs.append({"attr": f"paragraph[{i}].{k}", "a": av, "b": bv,
                               "delta": round(bv - av, 3) if isinstance(av, (int, float)) else None})

        ra, rb = ea["runs"], eb["runs"]
        for j in range(max(len(ra), len(rb))):
            rra = ra[j] if j < len(ra) else None
            rrb = rb[j] if j < len(rb) else None
            if rra is None or rrb is None:
                diffs.append({"attr": f"paragraph[{i}].run[{j}]", "a": "∃" if rra else "∅",
                               "b": "∃" if rrb else "∅", "delta": None})
                continue
            for k in ("sz_pt", "bold", "italic", "font_name", "color"):
                av, bv = rra.get(k), rrb.get(k)
                tolerance = 0.25 if k == "sz_pt" else 0
                if isinstance(av, str) or isinstance(bv, str) or isinstance(av, bool) or isinstance(bv, bool) or av is None or bv is None:
                    if av != bv:
                        diffs.append({"attr": f"paragraph[{i}].run[{j}].{k}", "a": av, "b": bv, "delta": None})
                elif not near_eq(av, bv, tolerance):
                    diffs.append({"attr": f"paragraph[{i}].run[{j}].{k}", "a": av, "b": bv,
                                   "delta": round(bv - av, 3) if isinstance(av, (int, float)) else None})
            if rra.get("text_head") != rrb.get("text_head"):
                diffs.append({"attr": f"paragraph[{i}].run[{j}].text", "a": rra.get("text_head"),
                               "b": rrb.get("text_head"), "delta": None})

    ca, cb = a["image_crop"], b["image_crop"]
    if ca or cb:
        for k in ("crop_left", "crop_top", "crop_right", "crop_bottom"):
            av = ca.get(k) if ca else None
            bv = cb.get(k) if cb else None
            if not near_eq(av, bv, 0.002):
                diffs.append({"attr": f"image_crop.{k}", "a": av, "b": bv,
                               "delta": round(bv - av, 4) if isinstance(av, (int, float)) and isinstance(bv, (int, float)) else None})

    if a.get("is_table") and b.get("is_table"):
        ta, tb = a.get("table_cells") or [], b.get("table_cells") or []
        for ri in range(max(len(ta), len(tb))):
            ra = ta[ri] if ri < len(ta) else []
            rb = tb[ri] if ri < len(tb) else []
            for ci in range(max(len(ra), len(rb))):
                cta = ra[ci]["text"] if ci < len(ra) else None
                ctb = rb[ci]["text"] if ci < len(rb) else None
                if cta != ctb:
                    diffs.append({"attr": f"table_cell[{ri}][{ci}].text", "a": cta, "b": ctb, "delta": None})

    return diffs


def process(path_a, path_b, tol):
    prs_a = Presentation(path_a)
    prs_b = Presentation(path_b)

    slides_a = list(prs_a.slides)
    slides_b = list(prs_b.slides)
    if len(slides_a) != len(slides_b):
        # 張數不一致 → 位置索引配對必產假陽性／vacuous pass（deck-create §9.3 陷阱 1）
        sys.exit(f"ABORT: 張數不一致 A={len(slides_a)} B={len(slides_b)}；兩檔張數必須相同（單頁輸出勿與全冊比）")
    n_slides = max(len(slides_a), len(slides_b))

    result = {"file_a": path_a, "file_b": path_b, "tol_in": tol, "slides": []}

    for si in range(n_slides):
        slide_entry = {"slide_index": si + 1, "diffs": [], "added": [], "removed": []}
        if si >= len(slides_a):
            slide_entry["note"] = "slide only in B"
            result["slides"].append(slide_entry)
            continue
        if si >= len(slides_b):
            slide_entry["note"] = "slide only in A"
            result["slides"].append(slide_entry)
            continue

        a_recs = extract_slide_records(slides_a[si])
        b_recs = extract_slide_records(slides_b[si])
        pairs, only_a, only_b = match_shapes(a_recs, b_recs)

        for a_rec, b_rec in pairs:
            d = diff_records(a_rec, b_rec, tol)
            if d:
                slide_entry["diffs"].append({
                    "shape_name": a_rec["name"],
                    "text_head": a_rec["text_head"],
                    "path_a": a_rec["path"],
                    "path_b": b_rec["path"],
                    "changes": d,
                })

        for r in only_a:
            slide_entry["removed"].append({"shape_name": r["name"], "text_head": r["text_head"], "path": r["path"]})
        for r in only_b:
            slide_entry["added"].append({"shape_name": r["name"], "text_head": r["text_head"], "path": r["path"]})

        result["slides"].append(slide_entry)

    return result


def summarize(result):
    per_slide_count = []
    delta_patterns = Counter()

    for s in result["slides"]:
        n = sum(len(d["changes"]) for d in s["diffs"]) + len(s["added"]) + len(s["removed"])
        per_slide_count.append((s["slide_index"], n))
        for d in s["diffs"]:
            for c in d["changes"]:
                if c["delta"] is not None:
                    key = f"{c['attr']} Δ≈{round(c['delta'], 3)}"
                    delta_patterns[key] += 1
                else:
                    key = f"{c['attr']} 改變"
                    delta_patterns[key] += 1

    top_patterns = delta_patterns.most_common(20)
    return per_slide_count, top_patterns


def render_markdown(result):
    lines = []
    lines.append(f"# 幾何 Diff 報告: `{result['file_a']}` vs `{result['file_b']}`")
    lines.append("")
    lines.append(f"- 容忍度 (tol_in): {result['tol_in']} in")
    lines.append("")
    lines.append("| slide | shape name | 文字前20字 | 屬性 | A 值 | B 值 | Δ |")
    lines.append("|---|---|---|---|---|---|---|")

    for s in result["slides"]:
        si = s["slide_index"]
        if s.get("note"):
            lines.append(f"| {si} | — | — | note | {s['note']} | | |")
            continue
        for d in s["diffs"]:
            for c in d["changes"]:
                lines.append(f"| {si} | {d['shape_name']} | {d['text_head']} | {c['attr']} | {c['a']} | {c['b']} | {c['delta'] if c['delta'] is not None else ''} |")
        for r in s["removed"]:
            lines.append(f"| {si} | {r['shape_name']} | {r['text_head']} | REMOVED (only in A) | — | — | — |")
        for r in s["added"]:
            lines.append(f"| {si} | {r['shape_name']} | {r['text_head']} | ADDED (only in B) | — | — | — |")

    lines.append("")
    lines.append("## 摘要")
    lines.append("")
    per_slide_count, top_patterns = summarize(result)
    lines.append("### 每頁差異數")
    lines.append("")
    lines.append("| slide | diff 數 |")
    lines.append("|---|---|")
    for si, n in per_slide_count:
        lines.append(f"| {si} | {n} |")
    lines.append("")
    lines.append("### 全冊最常見 Δ 型態（Top 20）")
    lines.append("")
    lines.append("| 型態 | 次數 |")
    lines.append("|---|---|")
    for k, v in top_patterns:
        lines.append(f"| {k} | {v} |")

    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file_a")
    ap.add_argument("file_b")
    ap.add_argument("--out", default=None, help="markdown 輸出路徑")
    ap.add_argument("--json", default=None, help="json 輸出路徑")
    ap.add_argument("--tol-in", type=float, default=0.005, help="長度容忍度（in）")
    args = ap.parse_args()

    result = process(args.file_a, args.file_b, args.tol_in)
    md = render_markdown(result)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(md)
        print(f"markdown 已寫入: {args.out}")
    else:
        print(md)

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"json 已寫入: {args.json}")


if __name__ == "__main__":
    main()
