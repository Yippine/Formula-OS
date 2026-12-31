#!/usr/bin/env python3
"""xcheck.py — L2 VLM 轉錄 vs L1 行級 OCR 交叉核對（純 stdlib，零 LLM）。

每條 OCR 行以局部對齊（Smith-Waterman，只比 CJK＋英數，NFKC＋小寫）找 VLM 全頁文字中的對應段：
  對齊率 ≥ 0.75 → 已涵蓋；段內差異（VLM 讀 ≠ OCR 讀）→ ocr_review kind=diff
  對齊率 < 0.75 → VLM 漏讀 → kind=ocr_only，conf ≥ 0.85 者依 bbox 最近錨點插回 VLM 主體（inserted-by=xcheck）
VLM 文字未被任何 OCR 行涵蓋的連續段 → kind=vlm_only（疑 VLM 自加／OCR 漏偵測）

API：xcheck(vlm_lines:list[str], ocr_lines:list[dict{text,conf,bbox[,tl]}]) -> {"reviews", "inserts", "flags", "line_boxes"}
     tl=True＝該頁可見文字層行：只參與涵蓋（避免 VLM 讀到的頁內文字被誤標 vlm_only），不插回、不產差異
CLI：xcheck.py --selftest [--json]
"""
import re
import sys
import unicodedata

KEEP = re.compile("[\u3400-\u9fff\uf900-\ufaffA-Za-z0-9]")
ALIGN_MIN = 0.75  # OCR 行在 VLM 中的對齊率門檻；低於 ⇒ 視為 VLM 漏讀而插回
INSERT_MIN_CONF = 0.85  # VLM 漏讀行的插回信心門檻；低於 ⇒ 只列 ocr_review 不插回（避免 OCR 亂碼進孿生）
CJK = re.compile("[\u3400-\u9fff\uf900-\ufaff]")


TAG = re.compile(r"<[^>]+>|!\[[^\]]*\]\([^)]*\)")


def norm_chars(s):
    """去 HTML 標籤（VLM 表格）與 md 圖片語法後，取 CJK＋英數（NFKC、小寫）。"""
    return KEEP.findall(unicodedata.normalize("NFKC", TAG.sub(" ", s)).lower())


def norm(s):
    return "".join(norm_chars(s))


def _big5(ch):
    try:
        ch.encode("cp950")
        return True
    except UnicodeEncodeError:
        return False


def local_align(b, A, covered):
    """Smith-Waterman：b（OCR 行）對 A（VLM 全頁串）。已被其他 OCR 行用過的位置配分低（重複標籤分流）。
    回傳 (score, a_start, a_end, ops, b_head, b_tail)；ops=[(op, a_char, b_char)]，op ∈ {M,S,I(VLM 多),D(OCR 多)}；
    b_head／b_tail＝局部對齊外的 OCR 前後字。"""
    n, m = len(b), len(A)
    if n == 0 or m == 0:
        return 0, 0, 0, [], b, ""
    H = [[0.0] * (m + 1) for _ in range(n + 1)]
    best, bi, bj = 0.0, 0, 0
    for i in range(1, n + 1):
        bc, Hi, Hp = b[i - 1], H[i], H[i - 1]
        for j in range(1, m + 1):
            if A[j - 1] == bc:
                s = Hp[j - 1] + (0.3 if covered[j - 1] else 2.0)
            else:
                s = Hp[j - 1] - 1.0
            v = max(0.0, s, Hp[j] - 1.0, Hi[j - 1] - 1.0)
            Hi[j] = v
            if v > best:
                best, bi, bj = v, i, j
    ops, i, j = [], bi, bj
    while i > 0 and j > 0 and H[i][j] > 0:
        diag = H[i - 1][j - 1] + ((0.3 if covered[j - 1] else 2.0) if A[j - 1] == b[i - 1] else -1.0)
        if abs(H[i][j] - diag) < 1e-9:
            ops.append(("M" if A[j - 1] == b[i - 1] else "S", A[j - 1], b[i - 1])); i -= 1; j -= 1
        elif abs(H[i][j] - (H[i - 1][j] - 1.0)) < 1e-9:
            ops.append(("D", "", b[i - 1])); i -= 1
        else:
            ops.append(("I", A[j - 1], "")); j -= 1
    ops.reverse()
    return best, j, bj, ops, b[:i], b[bi:]


def _suggest_diff(vseg, oseg, conf):
    if oseg and any(not _big5(c) for c in oseg if CJK.match(c)):
        return "照 VLM（OCR 非 Big5 字形）"
    if conf is not None and conf < 0.9:
        return f"傾向 VLM（OCR conf={conf:.2f}）"
    if not oseg:
        return "VLM 多字：看圖裁定"
    if not vseg:
        return "VLM 少字：看圖裁定"
    return "看圖裁定"


def xcheck(vlm_lines, ocr_lines):
    pos2line, A = [], []
    for li, v in enumerate(vlm_lines):
        for c in norm_chars(v):
            A.append(c)
            pos2line.append(li)
    A = "".join(A)
    covered = [False] * len(A)
    reviews, aligned, missing = [], [], []
    line_boxes = {}  # VLM 行號 → 對到的 OCR／文字層行 bbox（供結構化渲染估字高、定標題）
    # 長行先對齊（先佔位），短行（logo「示範發展部」這類與長行重複的片段）才不會吃掉長行的位置
    for k in sorted(range(len(ocr_lines)), key=lambda i: -len(norm(ocr_lines[i]["text"]))):
        o = ocr_lines[k]
        b = norm(o["text"])
        if not b:
            continue
        score, a0, a1, ops, head, tail = local_align(b, A, covered)
        # 只計對到「尚未被其他 OCR 行佔用」位置的相符字（重複片段如頁首 logo 文字不得藉長行過關）
        nmatch, p = 0, a0
        for op, ac, bc in ops:
            if op == "M" and not covered[p]:
                nmatch += 1
            if ac:
                p += 1
        if (len(b) >= 2 and nmatch / len(b) < ALIGN_MIN) or nmatch == 0:
            if len(b) >= 2 and not o.get("tl"):
                missing.append(k)
            continue
        for p in range(a0, a1):
            covered[p] = True
        aligned.append((k, pos2line[a1 - 1], pos2line[a0], len(b)))
        if o.get("bbox") is not None:
            for li in sorted(set(pos2line[a0:a1])):
                line_boxes.setdefault(li, []).append(tuple(o["bbox"]))
        # 差異段：連續非 M 操作合併；對齊外前後 OCR 多字（≥2）另列
        segs, seg_v, seg_o, p = [], [], [], a0
        for op, ac, bc in ops:
            if op == "M":
                if seg_v or seg_o:
                    segs.append(("".join(seg_v), "".join(seg_o), p - 1 if p > a0 else a0))
                    seg_v, seg_o = [], []
                p += 1
            else:
                seg_v.append(ac)
                seg_o.append(bc)
                if ac:
                    p += 1
        if seg_v or seg_o:
            segs.append(("".join(seg_v), "".join(seg_o), max(a0, p - 1)))
        # 局部對齊外的前後 OCR 字：與 VLM 同一行相鄰未涵蓋字配對成替換（行尾「門閾↔門閥」型）
        if tail:
            ln, q = pos2line[a1 - 1], a1
            while len(tail) <= 2 and q < len(A) and q - a1 < len(tail) and pos2line[q] == ln and not covered[q]:
                covered[q] = True
                q += 1
            if q > a1 or len(tail) >= 2:
                segs.append((A[a1:q], tail, a1 if q > a1 else a1 - 1))
        if head:
            ln, q = pos2line[a0], a0
            while len(head) <= 2 and q > 0 and a0 - q < len(head) and pos2line[q - 1] == ln and not covered[q - 1]:
                q -= 1
                covered[q] = True
            if q < a0 or len(head) >= 2:
                segs.append((A[q:a0], head, q if q < a0 else a0))
        if o.get("tl"):
            continue  # 可見文字層行只用來涵蓋 VLM（原文另行逐字保留），不產差異審閱
        for vseg, oseg, at in segs:
            li = pos2line[min(at, len(pos2line) - 1)]
            reviews.append({"kind": "diff", "vlm_line": li, "vlm": vseg, "ocr": oseg,
                            "conf": o.get("conf"), "context": vlm_lines[li].strip(),
                            "suggest": _suggest_diff(vseg, oseg, o.get("conf"))})
    # VLM 漏讀行：依 bbox 找最近的前一條已對齊 OCR 行，插在其 VLM 行之後
    # 錨點只用「長度 ≥ 4 的已對齊 OCR 行」（「補助」這類短詞易對到別處）；上方最近者 ⇒ 插其 VLM 行之後，
    # 下方最近者 ⇒ 插其 VLM 行之前；取幾何距離較近者（垂直優先）
    # 同列（垂直重疊 > 50%）的漏讀行聚成一組、組內左→右，整組共用組首的錨點（「甲詞 乙詞 丙詞…」整條帶）
    anchors = [t for t in aligned if t[3] >= 4 and ocr_lines[t[0]].get("bbox") is not None]  # 含文字層行

    def anchor_of(bx):
        """bx＝整組列的聯集框。優先取「水平重疊」的錨點：上方最貼近者（底緣差 12pt 內取 VLM 行號最大＝跨欄帶狀
        插在各欄之後）⇒ 插其後；否則下方最貼近者（取 VLM 行號最小）⇒ 插其前；皆無 ⇒ 幾何距離最近者。"""
        ov = [t for t in anchors if ocr_lines[t[0]]["bbox"][0] < bx[2] and ocr_lines[t[0]]["bbox"][2] > bx[0]]
        above = [t for t in ov if ocr_lines[t[0]]["bbox"][1] <= bx[1] + 2]
        if above:
            ymax = max(ocr_lines[t[0]]["bbox"][3] for t in above)
            return max(t[1] for t in above if ocr_lines[t[0]]["bbox"][3] >= ymax - 12)
        below = [t for t in ov if ocr_lines[t[0]]["bbox"][1] > bx[1] + 2]
        if below:
            ymin = min(ocr_lines[t[0]]["bbox"][1] for t in below)
            return min(t[2] for t in below if ocr_lines[t[0]]["bbox"][1] <= ymin + 12) - 1
        after, best = -1, float("inf")
        for t in anchors:
            ob = ocr_lines[t[0]]["bbox"]
            if ob[1] <= bx[1] + 2:
                d, pos = (bx[1] - ob[3]) ** 2 + (bx[0] - ob[0]) ** 2 * 0.25, t[1]
            else:
                d, pos = (ob[1] - bx[3]) ** 2 + (bx[0] - ob[0]) ** 2 * 0.25, t[2] - 1
            if d < best:
                best, after = d, pos
        return after
    rows = []
    for k in sorted(missing, key=lambda i: ((ocr_lines[i].get("bbox") or (0, 0, 0, 0))[1], i)):
        bx = ocr_lines[k].get("bbox")
        for r in rows:
            rb = ocr_lines[r[0]].get("bbox")
            if bx is not None and rb is not None and \
                    min(bx[3], rb[3]) - max(bx[1], rb[1]) > 0.5 * min(bx[3] - bx[1], rb[3] - rb[1]):
                r.append(k)
                break
        else:
            rows.append([k])
    def ubox(ids):
        bbs = [ocr_lines[i]["bbox"] for i in ids if ocr_lines[i].get("bbox") is not None]
        return (min(b[0] for b in bbs), min(b[1] for b in bbs), max(b[2] for b in bbs), max(b[3] for b in bbs)) \
            if bbs else None
    for r in rows:
        r.sort(key=lambda i: (ocr_lines[i].get("bbox") or (0, 0, 0, 0))[0])
    # 相鄰列（垂直間距 < 列高、水平重疊）再併成區塊（右上角資訊框這類多列標籤整塊插回）
    blocks = []
    for r in rows:
        rb = ubox(r)
        if blocks and rb is not None:
            bb = ubox([i for g in blocks[-1] for i in g])
            if bb is not None and rb[1] - bb[3] < (rb[3] - rb[1]) and rb[0] < bb[2] and rb[2] > bb[0]:
                blocks[-1].append(r)
                continue
        blocks.append([r])
    order, row_after = [], {}
    for blk in blocks:
        r = [i for g in blk for i in g]
        bbs = [ocr_lines[i]["bbox"] for i in r if ocr_lines[i].get("bbox") is not None]
        bx = (min(b[0] for b in bbs), min(b[1] for b in bbs), max(b[2] for b in bbs), max(b[3] for b in bbs)) \
            if bbs else None
        a = anchor_of(bx) if bx is not None else -1
        for k in r:
            row_after[k] = a
            order.append(k)
    inserts = []
    for k in order:
        o = ocr_lines[k]
        after = row_after[k]
        low = o.get("conf") is not None and o["conf"] < INSERT_MIN_CONF
        if not low:
            inserts.append({"after": after, "ocr_index": k})
        reviews.append({"kind": "ocr_only", "vlm_line": after, "vlm": "", "ocr": o["text"], "conf": o.get("conf"),
                        "context": (vlm_lines[after].strip() if after >= 0 else "（頁首）"),
                        "suggest": (f"OCR 低信心（conf={o['conf']:.2f}）未插回：看圖裁定" if low
                                    else "已插回（VLM 漏讀）；確認保留")})
    # VLM 未被 OCR 涵蓋的連續段
    run, start = [], None
    for p in range(len(A) + 1):
        endrun = p == len(A) or covered[p] or (run and pos2line[p] != pos2line[start])
        if endrun and run:
            s = "".join(run)
            if CJK.search(s) or len(s) >= 2:
                li = pos2line[start]
                reviews.append({"kind": "vlm_only", "vlm_line": li, "vlm": s, "ocr": "", "conf": None,
                                "context": vlm_lines[li].strip(), "suggest": "疑 VLM 自加或 OCR 漏偵測：看圖裁定"})
            run, start = [], None
        if p < len(A) and not covered[p]:
            if not run:
                start = p
            run.append(A[p])
    seen, uniq = set(), []
    for r in reviews:  # 兩條 OCR 行對到同一差異時去重
        key = (r["kind"], r["vlm_line"], r["vlm"], r["ocr"])
        if key not in seen:
            seen.add(key)
            uniq.append(r)
    reviews = uniq
    flags = {}
    for i, r in enumerate(reviews):
        if r["kind"] != "ocr_only" and r["vlm_line"] >= 0:
            flags.setdefault(r["vlm_line"], []).append(i)
    return {"reviews": reviews, "inserts": inserts, "flags": flags, "line_boxes": line_boxes}


def _selftest():
    vlm = ["# 目標市場痛點", "| 項目 | 內容 |", "人機確認門閾。", "傳統人工報價週期 3 天"]
    ocr = [{"text": "目標市場痛點", "conf": 0.99, "bbox": (0, 0, 100, 10)},
           {"text": "人機確認門閥。", "conf": 0.97, "bbox": (0, 20, 100, 30)},
           {"text": "傳統人工報價期", "conf": 0.91, "bbox": (0, 40, 100, 50)},
           {"text": "3天", "conf": 0.95, "bbox": (100, 40, 120, 50)},
           {"text": "聚焦中小製造業", "conf": 0.99, "bbox": (0, 12, 100, 18)}]
    r = xcheck(vlm, ocr)
    kinds = [(x["kind"], x["vlm"], x["ocr"]) for x in r["reviews"]]
    assert ("diff", "閾", "閥") in kinds, kinds
    assert ("diff", "週", "") in kinds, kinds
    assert ("ocr_only", "", "聚焦中小製造業") in kinds, kinds
    assert any(k == "vlm_only" and "項目" in v for k, v, _ in kinds), kinds
    assert r["inserts"] == [{"after": 0, "ocr_index": 4}], r["inserts"]
    assert 2 in r["flags"] and 1 in r["flags"]
    print("xcheck selftest OK")
    return 0


if __name__ == "__main__":
    import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # noqa: E702
    import cli_common as cli  # Law 22 shared shell (same dir)
    sys.exit(cli.selftest_cli("xcheck.py", __doc__, _selftest))
