#!/usr/bin/env python3
"""hybrid_extract.py — PDF 逐頁判型＋文字層優先＋圖片區 OCR（L0＋L1）＋image 頁 VLM 轉錄（L2）＋xcheck。

輸出與 extract.py 相容的 JSON（stdout）；每頁另加 type／img_cov／vis_chars／blocks，頂層加 hybrid{…}。
convert.py 見到 blocks 即依序渲染（頁錨點帶 type、OCR 行尾 provenance、表格 GFM／HTML、嵌圖）。

Usage:
  hybrid_extract.py <pdf> [--image-dir D] [--vlm olmocr-2-7b-fp8|qwen3-vl-8b|none] [--vlm-url URL]
                    [--no-ocr] [--pages 1,4] [--dpi 216] [--sidecar F] [--classify-only]
  --image-dir：寫整頁圖 p{N}.jpg 與區塊圖 p{N}-{x}-{y}.jpg（L6：resources/{stem}/）；省略＝不存圖、不嵌圖
  --vlm：預設 olmocr-2-7b-fp8；只用於 image 頁；按需啟動 vllm serve、轉完關閉；失敗／無 GPU ⇒ 降級 L0＋L1 並記錄
  --vlm-url：改用既有 OpenAI 相容端點（不啟停 server）
  --vlm-cache：VLM 逐頁原始轉錄快取目錄（p{N}.{model}.md；命中即不再起 GPU，重組／重驗可重現）
  --vision on|off：混合路線（i06，預設 on；環境變數 NFP_VISION=0 ⇒ off）。on ⇒ 路線 B 頁（image，或 hybrid 且
                img_cov≥0.5 ∧ vis_chars<150）不跑 L2，正文先以 L0＋L1 暫置，待 SKILL VisionPass（Sonnet 看整頁圖）
                以 twin_splice.py 換入；off ⇒ 全部走路線 A（image 頁 L2 VLM，離線／機密文件用）
Needs（OCR venv）：pymupdf>=1.27、rapidocr、onnxruntime、opencc、numpy（ocr_setup.sh）。

設計（i01 報告 §6）：
- Visible(span)：bboxlog 繪製序，被後繪圖片覆蓋 ≥60% ⇒ occluded（保留＋標註，不刪）；alpha=0 同。
- PageType：vis_chars<30 ∧ img_cov≥0.5 ⇒ image；img_cov≥0.05 ⇒ hybrid；否則 text（img_cov 只計 ≥0.3% 頁面之圖，低解析遮罩求聯集）。
- OCR 只跑「剔除可見文字層」的渲染圖（fz_new_pixmap_from_display_list_culling_text2），只收落在圖片 bbox 內、
  與可見文字重疊 <30% 的行（PDF_FIRST）；低可讀圖（mean conf<0.85 或中位字高<6pt）丟 OCR 改嵌圖。
- Big5 門檻 s2t：只換「非 cp950 且 s2t 後屬 cp950」單字，逐筆記錄。
- 閱讀順序：遞迴 XY-cut（每層取最大空白帶）；表格 find_tables()+extract()，合併格 ⇒ HTML。
- 頁面區塊（i06）：每頁存整頁圖 p{N}.jpg（--image-dir）；頁碼（右下角純數字 span，疊印去重）⇒ pagenum block；
  被後繪圖片遮蔽的文字層不輸出（只入 sidecar，occluded）；跨頁同位置重複的頁角小圖（機關標誌）上的 OCR 字
  ⇒ 正文跳過、sidecar 記 skipped=logo_glyph；文字／混合頁嵌圖 OCR ⇒ 依圖分組成「圖片一：」；小字附註 ⇒「備註：」。
"""
import argparse
import json
import math
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402
import pymupdf  # noqa: E402
from pymupdf import mupdf  # noqa: E402

import ocr_engines  # noqa: E402
import cli_common as clc  # noqa: E402  Law 22 shared shell (same dir)
import xcheck as xc  # noqa: E402
import md_struct  # noqa: E402
from hybrid_page import _prov_text, _prov_ocr, vlm_page, pagenum_block, apply_sensitivity  # noqa: E402,F401  逐頁組裝 helper

REVIEW_CONF = 0.85  # L0＋L1 路徑：低於此信心的 OCR 行列入 ocr_review
LOWREAD_CONF, LOWREAD_H = 0.85, 6.0  # 低可讀圖：該圖 OCR 行平均 conf 或中位字高（pt）低於此 ⇒ 丟 OCR 改嵌圖
# i06 混合路線：image 頁，或 hybrid 且以圖為主（樣本：p12 img_cov 0.70／vis 65 ⇒ B；p13 0.70／375、p15 0.12／395、
# p11 0.07／672 ⇒ A）⇒ 路線 B（VisionPass）。vis_chars 含頁尾與頁碼（本樣本約 55 字），故門檻取 150。
VISION_COV, VISION_VIS = 0.5, 150
PN_X, PN_Y = 0.85, 0.94  # 頁碼區：中心 x ≥ 0.85 頁寬、中心 y ≥ 0.94 頁高，且整串為 1–4 位數字
FURN_MIN, FURN_FRAC = 3, 0.3  # 跨頁重複（頁首尾、機關標誌）：出現頁數 ≥ max(3, 30% 頁數)
LOGO_MAX_AREA, LOGO_BAND = 0.05, 0.2  # 標誌圖：面積 < 5% 頁面且位於上／下 20% 帶
PIC_MIN, PIC_FULL = 0.01, 0.5  # i07 可標圖片：面積 ≥ 1% 頁面（圖示／徽章 ≤ 0.5%、證書縮圖 1.9%）；任一可見圖 ≥ 50% ⇒ 整頁圖頁
NOTE_SIZE, NOTE_Y = 0.8, 0.75  # 小字附註：字級 ≤ 0.8×本頁內文且位於頁面下 1/4（頁尾重複行除外）


# contains／表格層已拆至 hybrid_tables（I45）；此處重新匯出維持 hybrid_extract.<名稱> 相容
from hybrid_tables import contains, plan_tables, table_to_md, CELL_LEAD  # noqa: E402,F401
from hybrid_tables import (_tiles, _spans_from_none, _fix_interleaved, _drop_furniture, _cell_text, _grid_spans)  # noqa: E402,F401



def _garbled(t):
    """壞文字層：U+FFFD > 3%，或 ≥4 字且過半為私用區碼（ToUnicode 缺失）；單一符號字型項目符號（Wingdings ◆）不算。"""
    t = t.strip()
    if not t:
        return False
    fffd = t.count(chr(0xFFFD))
    pua = sum(1 for c in t if 0xE000 <= ord(c) <= 0xF8FF)
    return fffd / len(t) > 0.03 or (len(t) >= 4 and pua / len(t) > 0.5)


class Img(pymupdf.Rect):
    """圖片 bbox；hidden＝被更晚繪製的圖片覆蓋（如整頁圖蓋住的頁角標誌），不是可見圖。"""
    hidden = False


def analyze(page):
    log = page.get_bboxlog()
    texts = [(i, pymupdf.Rect(b)) for i, (k, b) in enumerate(log) if k in ("fill-text", "stroke-text")]
    imgs = [(i, pymupdf.Rect(b) & page.rect) for i, (k, b) in enumerate(log) if k == "fill-image"]
    occluded = [r for i, r in texts if any(j > i and contains(ir, r) for j, ir in imgs)]
    spans = []
    for b in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
        for ln in b.get("lines", []):
            for s in ln["spans"]:
                if not s["text"].strip():
                    continue
                r = pymupdf.Rect(s["bbox"])
                hid = any(contains(o, r, 0.6) for o in occluded) or s.get("alpha", 255) == 0
                spans.append({"bbox": r, "text": s["text"], "size": s["size"], "hidden": hid,
                              "garbled": _garbled(s["text"]),
                              "bold": bool(s["flags"] & 16) or "bold" in s.get("font", "").lower()})
    area = page.rect.get_area()
    m = np.zeros((54, 96), bool)
    sx, sy = 96 / page.rect.width, 54 / page.rect.height
    big = []
    for i, r in imgs:
        if r.is_empty or r.get_area() / area < 0.003:
            continue
        im = Img(r)
        im.hidden = any(j > i and contains(ir, r) for j, ir in imgs)
        big.append(im)
        m[int(r.y0 * sy):int(np.ceil(r.y1 * sy)), int(r.x0 * sx):int(np.ceil(r.x1 * sx))] = True
    cov = float(m.mean())
    vis = sum(len(s["text"].strip()) for s in spans if not s["hidden"])
    ptype = "image" if vis < 30 and cov >= 0.5 else ("hybrid" if cov >= 0.05 else "text")
    info = {"type": ptype, "img_cov": round(cov, 3), "vis_chars": vis,
            "hidden_chars": sum(len(s["text"].strip()) for s in spans if s["hidden"]), "n_imgs": len(big)}
    return info, spans, big


def route_of(info, vision=True):
    """i06 混合路線：B＝VisionPass（Sonnet 看整頁圖）；A＝PDF 文字層逐字＋OCR／VLM＋md 結構化。"""
    if not vision:
        return "A"
    t = info["type"]
    return "B" if t == "image" or (t == "hybrid" and info["img_cov"] >= VISION_COV
                                   and info["vis_chars"] < VISION_VIS) else "A"


def is_pagenum(text, bbox, rect):
    t = text.strip()
    return bool(re.fullmatch(r"\d{1,4}", t)) and (bbox.x0 + bbox.x1) / 2 >= PN_X * rect.width \
        and (bbox.y0 + bbox.y1) / 2 >= PN_Y * rect.height


def page_numbers(spans, rect):
    """頁面印出的頁碼：可見、純數字、位於右下角頁碼區的 span。回傳 (span 清單, 去重標籤)；疊印（大小兩個「12」）
    去重成一個。verify_twin TextLayerGate 以同一函式扣除重複者。"""
    pn = [s for s in spans if not s["hidden"] and is_pagenum(s["text"], s["bbox"], rect)]
    vals = []
    for s in pn:
        v = s["text"].strip()
        if v not in vals:
            vals.append(v)
    return pn, "　".join(vals)


def furniture(info_all):
    """跨頁重複版面元素（資料驅動，不寫死字串）：
    logos：同位置（2pt 量化）重複出現、面積 < 5% 且位於上／下 20% 帶的小圖（機關標誌；其上 OCR 字跳過）；
    同時把跨頁同位置同字的 span 標 furn（頁首尾行，不當附註、不當標題）。"""
    n = len(info_all)
    need = max(FURN_MIN, math.ceil(FURN_FRAC * n))
    ic, tc = Counter(), Counter()
    for info, spans, big in info_all.values():
        for k in {tuple(round(v / 2) for v in r) for r in big}:
            ic[k] += 1
        for k in {(s["text"].strip(), round(s["bbox"].y0 / 2)) for s in spans}:
            tc[k] += 1
    logos = {}
    for info, spans, big in info_all.values():
        for s in spans:
            s["furn"] = tc[(s["text"].strip(), round(s["bbox"].y0 / 2))] >= need
        for r in big:
            k = tuple(round(v / 2) for v in r)
            if ic[k] >= need:
                logos[k] = ic[k]
    return logos


def logo_of(r, logos, page_rect):
    k = tuple(round(v / 2) for v in r)
    if k not in logos or getattr(r, "hidden", False):
        return None
    small = r.get_area() / page_rect.get_area() < LOGO_MAX_AREA
    band = r.y1 <= LOGO_BAND * page_rect.height or r.y0 >= (1 - LOGO_BAND) * page_rect.height
    return logos[k] if small and band else None


def pictures(info, spans, imgs, logos, page_rect):
    """i07 FigureLabelLaw：回傳 (full_page, [imgs 索引])——只有這些圖可用「圖片N：」且必在標籤正上方嵌裁圖。
    full_page＝type=image，或任一可見非標誌圖 ≥ PIC_FULL 頁面（整頁圖已在頁首，不再裁、不標）。
    其餘可見圖須：非跨頁標誌、面積 ≥ PIC_MIN、不是底圖（其上無可見文字層 span，頁首尾重複行除外）、
    也不屬卡片族（同尺寸 ±2pt 的兄弟圖中有底圖 ⇒ 版面卡片，如 p13 四列名牌卡）。"""
    A = page_rect.get_area()
    vis = [(j, r) for j, r in enumerate(imgs) if not getattr(r, "hidden", False) and not logo_of(r, logos, page_rect)]
    if info["type"] == "image" or any(r.get_area() / A >= PIC_FULL for _, r in vis):
        return True, []

    def under_text(r):
        return any(not s["hidden"] and not s.get("furn") and r.contains(pymupdf.Point(
            (s["bbox"].x0 + s["bbox"].x1) / 2, (s["bbox"].y0 + s["bbox"].y1) / 2)) for s in spans)
    bg = {j for j, r in vis if under_text(r)}

    def same_size(a, b):
        return abs(a.width - b.width) <= 2 and abs(a.height - b.height) <= 2
    out = []
    for j, r in vis:
        if r.get_area() / A < PIC_MIN or j in bg:
            continue
        if any(k in bg and same_size(r, imgs[k]) for k, _ in vis if k != j):
            continue
        out.append(j)
    return False, sorted(out, key=lambda j: (round(imgs[j].y0 / 8), imgs[j].x0))


def pic_name(n, r):
    return f"p{n}-{int(r.x0)}-{int(r.y0)}.jpg"


def skip_reason(L, imgs, logos, page_rect):
    """OCR 行是否屬頁面雜訊（正文跳過、sidecar 留原字與理由）。"""
    j = L.get("img", -1)
    if 0 <= j < len(imgs):
        c = logo_of(imgs[j], logos, page_rect)
        if c:
            return "logo_glyph", f"跨 {c} 頁同位置重複的頁角標誌圖 {tuple(round(v) for v in imgs[j])}"
    b, W, H = L["bbox"], page_rect.width, page_rect.height
    corner = (b.x1 <= 0.15 * W or b.x0 >= 0.85 * W) and (b.y1 <= 0.18 * H or b.y0 >= 0.88 * H)
    if corner and re.fullmatch(r"[A-Za-z]{1,3}", L["text"].strip()) and L["conf"] < 0.8:
        return "noise_short_latin", "頁角 1–3 個拉丁字母且低信心"
    return None


# ------------------------------------------------------------------ s2t
class S2T:
    def __init__(self):
        try:
            import opencc
            self.cc = opencc.OpenCC("s2t")
        except Exception:  # noqa: BLE001
            self.cc = None

    def __call__(self, s):
        if not self.cc:
            return s, []
        out, ch = [], []
        for x in s:
            try:
                x.encode("cp950")
                out.append(x)
                continue
            except UnicodeEncodeError:
                pass
            t = self.cc.convert(x)
            try:
                t.encode("cp950")
                out.append(t)
                ch.append(f"{x}→{t}")
            except UnicodeEncodeError:
                out.append(x)
        return "".join(out), ch


# ------------------------------------------------------------------ L1 OCR on culled render
def culled_pixmap(page, rects, dpi):
    dl = page.get_displaylist()
    ctm = mupdf.fz_make_matrix(dpi / 72, 0, 0, dpi / 72, 0, 0)
    pm = mupdf.fz_new_pixmap_from_display_list_culling_text2(
        dl, ctm, mupdf.fz_device_rgb(), 0, [mupdf.ll_fz_make_rect(*r) for r in rects])
    return pymupdf.Pixmap(pm, 0)


def ocr_regions(page, spans, imgs, eng, s2t, dpi):
    """回傳 (kept_lines, figs, all_l1_lines)。kept/all 每行：{bbox,text,conf,s2t,img}；figs：{bbox,why}。"""
    vis = [s["bbox"] for s in spans if not s["hidden"] and not s["garbled"]]
    allowed = list(imgs) + [s["bbox"] for s in spans if s["garbled"]]
    if not allowed:
        return [], [], []
    pix = culled_pixmap(page, [tuple(r) for r in vis] or [tuple(page.rect)], dpi)
    img = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3][:, :, ::-1].copy()
    k = 72 / dpi
    lines = []
    for (x0, y0, x1, y1), txt, sc in eng(img):
        rb = pymupdf.Rect(x0 * k, y0 * k, x1 * k, y1 * k)
        owners = [j for j, ir in enumerate(allowed) if contains(ir, rb, 0.6)]
        if not owners:
            continue  # 圖片區外（向量圖形殘字）不收
        owners = [j for j in owners if not getattr(allowed[j], "hidden", False)] or owners  # 被蓋住的圖不當擁有者
        if any((rb & v).get_area() / max(rb.get_area(), 1e-6) > 0.3 for v in vis):
            continue  # PDF_FIRST
        t2, ch = s2t(txt)
        lines.append({"bbox": rb, "text": t2, "conf": float(sc), "s2t": ch,
                      "img": min(owners, key=lambda j: allowed[j].get_area())})
    keep, figs = [], []
    for j, ir in enumerate(allowed):
        mine = [L for L in lines if L["img"] == j]
        if not mine:
            continue
        mc = sum(L["conf"] for L in mine) / len(mine)
        mh = sorted(L["bbox"].height for L in mine)[len(mine) // 2]
        if mc < LOWREAD_CONF or mh < LOWREAD_H:
            figs.append({"bbox": ir, "why": f"ocr-skipped mean_conf={mc:.2f} median_h={mh:.1f}pt n={len(mine)}",
                         "lines": mine})
        else:
            keep += [L for L in mine if L["conf"] >= 0.6]
    return keep, figs, lines


# ------------------------------------------------------------------ layout
def text_lines(spans, tables=()):
    """span → 行：以垂直重疊（> 半行高）＋水平鄰接（間距 < 2 字寬）歸行，行內依 x 排序；span 間有可見空隙
    （> 0.25 字寬）且兩側皆非空白 ⇒ 補一個空白（同 pdfplumber 行為；逐字閘只計 CJK＋英數）。
    舊版以 round(y0/4) 分桶，中英混排（不同字型 bbox 高不同）會被切成多行並亂序（i04 退步 R1）。"""
    items = [s for s in spans if not any(contains(t, s["bbox"], 0.6) for t in tables)]
    items.sort(key=lambda s: ((s["bbox"].y0 + s["bbox"].y1) / 2, s["bbox"].x0))
    # 1) 列帶：垂直重疊 > 半行高者同帶（與帶內最近加入的 span 比，避免整段串成一帶）
    bands = []
    for s in items:
        sb = s["bbox"]
        for B in reversed(bands[-6:]):
            if any(min(x["bbox"].y1, sb.y1) - max(x["bbox"].y0, sb.y0) > 0.5 * min(x["bbox"].height, sb.height)
                   for x in B[-8:]):
                B.append(s)
                break
        else:
            bands.append([s])
    # 2) 帶內依 x 排序，水平間距 ≥ 2 字寬（分欄）或遮蔽／壞字旗標不同 ⇒ 斷成不同行；
    #    例外：左段只是序號（「壹、」「1.」「(一)」＋定位點空白）⇒ 8 字寬內仍併入（目錄、條列）
    lines = []
    for B in bands:
        B.sort(key=lambda x: x["bbox"].x0)
        cur = None
        for s in B:
            gap = s["bbox"].x0 - cur["bbox"].x1 if cur is not None else 0
            lead = cur is not None and md_struct.ENUM.fullmatch("".join(x["text"] for x in cur["spans"]).strip())
            if cur is not None and cur["hidden"] == s["hidden"] and cur["garbled"] == s["garbled"] and \
                    (gap < 2.0 * max(s["size"], cur["sz"]) or (lead and gap < 8 * s["size"])):
                cur["spans"].append(s)
                cur["bbox"] |= s["bbox"]
                cur["sz"] = max(cur["sz"], s["size"])
                continue
            cur = {"bbox": pymupdf.Rect(s["bbox"]), "spans": [s], "hidden": s["hidden"], "garbled": s["garbled"],
                   "src": "text", "sz": s["size"]}
            lines.append(cur)
    for L in lines:
        sp = sorted(L["spans"], key=lambda x: x["bbox"].x0)
        txt, prev = "", None
        for x in sp:
            t = x["text"]
            if prev is not None and txt and not txt.endswith(" ") and not t.startswith(" ") and \
                    (x["bbox"].x0 - prev["bbox"].x1 > 0.25 * x["size"] or x["bbox"].x0 < prev["bbox"].x1 - 0.5 * x["size"]):
                txt += " "
            txt += t
            prev = x
        L["text"] = txt.strip()
        n = sum(len(x["text"].strip()) for x in sp) or 1
        L["size"] = max(x["size"] for x in sp)
        L["bold"] = sum(len(x["text"].strip()) for x in sp if x.get("bold")) >= 0.8 * n
        L["furn"] = all(x.get("furn") for x in sp)
        del L["spans"], L["sz"]
    return [L for L in lines if L["text"]]


def _cuts(items, axis):
    lo, hi = ("y0", "y1") if axis == "y" else ("x0", "x1")
    iv = sorted((getattr(i["bbox"], lo), getattr(i["bbox"], hi)) for i in items)
    cuts, cur = [], iv[0][1]
    gap_min = 3 if axis == "y" else 8
    for s0, e in iv[1:]:
        if s0 - cur > gap_min:
            cuts.append(((cur + s0) / 2, s0 - cur))
        cur = max(cur, e)
    return cuts


def _row_sort(items):
    """無法再切時的閱讀序：上緣與該列首項相差 ≤ 6pt 歸同一列，列內依 x。i07：取代 round(y0/6) 固定分桶——
    上緣 212 與 213 落在桶界兩側（p13 右側徽章「示範徽章」排到左側姓名之前）。"""
    rows = []
    for it in sorted(items, key=lambda i: (i["bbox"].y0, i["bbox"].x0)):
        if rows and it["bbox"].y0 - rows[-1][0]["bbox"].y0 <= 6:
            rows[-1].append(it)
        else:
            rows.append([it])
    return [x for row in rows for x in sorted(row, key=lambda i: i["bbox"].x0)]


def xycut(items, depth=0):
    if len(items) <= 1 or depth > 60:
        return sorted(items, key=lambda i: (i["bbox"].y0, i["bbox"].x0))
    cy, cx = _cuts(items, "y"), _cuts(items, "x")
    best = max([("y", c) for c in cy] + [("x", c) for c in cx], key=lambda t: t[1][1], default=None)
    if best is None:
        return _row_sort(items)
    axis = best[0]
    cuts = [c for c, _ in (cy if axis == "y" else cx)]
    lo, hi = ("y0", "y1") if axis == "y" else ("x0", "x1")
    groups, edges = [], [-1e9] + cuts + [1e9]
    for k in range(len(edges) - 1):
        g = [i for i in items if edges[k] <= (getattr(i["bbox"], lo) + getattr(i["bbox"], hi)) / 2 < edges[k + 1]]
        if g:
            groups.append(g)
    if len(groups) <= 1:
        return _row_sort(items)
    if axis == "x" and all(len(g) == 1 for g in groups):
        # 同一列並排的單行（右上大標題＋左下小標題）：垂直中心差 > 3 成行高 ⇒ 依上緣排序（p22「十一、」先於「(一)」）
        cy = [(g[0]["bbox"].y0 + g[0]["bbox"].y1) / 2 for g in groups]
        hmax = max(g[0]["bbox"].height for g in groups)
        top = min((g[0] for g in groups), key=lambda i: i["bbox"].y0)
        # i07：只有「較高者＝最大字」（大標題）才依上緣排；右側小徽章略高於左側姓名（p13「示範徽章」）仍依 x 序
        if max(cy) - min(cy) > 0.3 * hmax and top["bbox"].height >= 0.9 * hmax:
            return sorted((g[0] for g in groups), key=lambda i: (i["bbox"].y0, i["bbox"].x0))
    return [x for g in groups for x in xycut(g, depth + 1)]


def save_clip(page, rect, path, dpi=144):
    pix = page.get_pixmap(clip=rect, dpi=dpi)
    clc.atomic_write(path, pix.tobytes("jpeg", jpg_quality=88))


def order_items(items, regions, body=None):
    """閱讀順序：容器列拆回的格（regions）各自先成一組（組內 XY-cut），再與其他項目一起 XY-cut。
    i06 頁標題帶：字級 ≥ 1.25×內文、且下緣高於其他所有內容上緣的文字行 ⇒ 最先（p15「五、實施方法」置中於右欄
    上方，XY-cut 先切左右欄會把它排到左欄「(一)」之後）。"""
    if not items:
        return []
    first = []
    if body:
        solid = [it for it in items if it["src"] != "fig"]
        for it in sorted((x for x in solid if x["src"] == "text" and x.get("size", 0) >= 1.25 * body),
                         key=lambda x: x["bbox"].y0):
            others = [o for o in solid if o is not it and o not in first]
            if others and it["bbox"].y1 <= min(o["bbox"].y0 for o in others) + 1:
                it["title"] = True  # 頁標題 ⇒ 該頁最高標題層級（i06：p11「一、」高於「(一)」、p13「(四)」高於卡片標題）
                first.append(it)
        items = [x for x in items if not any(x is f for f in first)]
    rest, groups = list(items), []
    for R in regions:
        mine = [it for it in rest if R.contains(pymupdf.Point((it["bbox"].x0 + it["bbox"].x1) / 2,
                                                               (it["bbox"].y0 + it["bbox"].y1) / 2))]
        if mine:
            ids = {id(x) for x in mine}
            rest = [x for x in rest if id(x) not in ids]
            bb = pymupdf.Rect(mine[0]["bbox"])
            for x in mine[1:]:
                bb |= x["bbox"]
            groups.append({"bbox": bb, "src": "group", "items": mine})
    out = list(first)
    for it in xycut(rest + groups):
        out += xycut(it["items"]) if it["src"] == "group" else [it]
    return out


def group_figtext(ordered, pics):
    """文字／混合頁：可標圖片（pictures()）上的 OCR 行依所屬圖片分組，於該圖第一行出現處輸出「圖片一：」區塊
    （依出現序編號；convert 在標籤正上方嵌該圖裁圖）。不在 pics 內的圖（圖示、徽章、底圖、卡片）之 OCR 字、
    garbled 文字層的 OCR 補字，照常流入正文（i07）。"""
    groups = {}
    for it in ordered:
        if it["src"] == "ocr" and it.get("img", -1) in pics:
            groups.setdefault(it["img"], []).append(it)
    out, seen = [], set()
    for it in ordered:
        j = it.get("img", -1) if it["src"] == "ocr" else None
        if j is not None and j in groups:
            if j in seen:
                continue
            seen.add(j)
            out.append({"src": "figtext", "label": md_struct.fig_label(len(seen)), "lines": groups[j],
                        "bbox": it["bbox"], "img": j})
        else:
            out.append(it)
    return out


def _wmedian(vals):
    """(值, 權重) 加權中位數。"""
    vals = sorted(vals)
    tot = sum(w for _, w in vals)
    acc = 0
    for v, w in vals:
        acc += w
        if acc >= tot / 2:
            return v
    return vals[-1][0] if vals else 12


def _review(it, n, page_reviews, reviews):
    if it["conf"] >= REVIEW_CONF:
        return None
    rid = len(reviews) + len(page_reviews) + 1
    page_reviews.append({"id": rid, "page": n, "kind": "low_conf", "vlm": "", "ocr": it["text"],
                         "conf": round(it["conf"], 2), "context": it["text"], "suggest": "看圖確認 OCR 讀法"})
    return [rid]


def _flow_lines(items, n, body, ocr_body, page_reviews, reviews, page_rect=None):
    """XY-cut 後的項目 → md_struct.flow_blocks 的輸入行。"""
    out = []
    for it in items:
        src = it["src"]
        if src == "figtext":
            out.append({"kind": "figtext", "k": "figtext", "label": it["label"], "path": it.get("path"),
                        "items": [{"text": L["text"], "prov": _prov_ocr(L, review=_review(L, n, page_reviews, reviews))}
                                  for L in it["lines"]]})
            continue
        if src == "table":
            sg = it["seg"]
            out.append({"kind": "table", "k": "table", "md": sg["md"], "rows": sg["rows"], "cols": sg["cols"],
                        "prov": {"src": "table", **sg["info"]}})
        elif src == "text":
            note = page_rect is not None and not it.get("furn") and (
                md_struct.NOTE_SELF.match(it["text"].strip()) is not None or
                (it["size"] <= NOTE_SIZE * body and (it["bbox"].y0 + it["bbox"].y1) / 2 >= NOTE_Y * page_rect.height))
            out.append({"kind": "line", "text": it["text"], "size": it["size"], "bbox": tuple(it["bbox"]),
                        "bold": it.get("bold", False), "src": "text", "prov": _prov_text(it), "note": note,
                        "title": it.get("title", False), "furn": bool(it.get("furn"))})
        elif src == "fig":
            out.append({"kind": "fig", "k": "fig", "path": it.get("path"), "alt": f"p{n}-fig",
                        "prov": {"src": "figure", "why": it["why"], "path": it.get("path")}})
        else:  # ocr
            rv = _review(it, n, page_reviews, reviews)
            size = it["bbox"].height / 1.15  # OCR 框高 ≈ 1.15×字級（pt）
            if it["conf"] < 0.9:
                size = min(size, body)
            out.append({"kind": "line", "text": it["text"], "size": size, "bbox": tuple(it["bbox"]), "bold": False,
                        "src": "ocr", "prov": _prov_ocr(it, review=rv), "nohead": it.get("img", -1) >= 0})
    return out


# ------------------------------------------------------------------ main pipeline
def _out(s, out=None):
    if out:
        return clc.atomic_write(out, s + "\n")
    sys.__stdout__.write(s + "\n")
    sys.__stdout__.flush()


def _parse_args(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--image-dir")
    ap.add_argument("--vlm", default=ocr_engines.DEFAULT_VLM)
    ap.add_argument("--vlm-url")
    ap.add_argument("--vlm-cache")
    ap.add_argument("--no-ocr", action="store_true")
    ap.add_argument("--pages")
    ap.add_argument("--dpi", type=int, default=216)
    ap.add_argument("--sidecar")
    ap.add_argument("--classify-only", action="store_true")
    ap.add_argument("--vision", choices=("on", "off"),
                    default="off" if os.environ.get("NFP_VISION") == "0" else "on")
    clc.add_out_args(ap)  # -o/--out PATH atomic instead of stdout; --json one-line result (needs --out); exit 0|2|5|1
    return ap.parse_args(argv)


def _pass1(doc, pnums, info_all, logos, eng, s2t, dpi):
    """pass 1：L0＋L1（CPU）→ per, l1_side, timing。"""
    per, l1_side, timing = {}, {}, {}
    for n in pnums:
        t0 = time.time()
        page = doc[n - 1]
        info, spans, imgs = info_all[n]
        keep, figs, all_l1 = ([], [], [])
        if eng and info["type"] != "text":
            keep, figs, all_l1 = ocr_regions(page, spans, imgs, eng, s2t, dpi)
        skipped, pn_ocr = [], []
        for L in keep:
            why = skip_reason(L, imgs, logos, page.rect)
            if why:
                skipped.append(dict(L, skipped=why[0], why=why[1]))
            elif is_pagenum(L["text"], L["bbox"], page.rect):
                pn_ocr.append(L)
        keep = [L for L in keep if not any(L is x for x in pn_ocr) and
                not any(L["text"] == x["text"] and L["bbox"] == x["bbox"] for x in skipped)]
        segs, tside, regions = plan_tables(page, spans)
        per[n] = {"spans": spans, "imgs": imgs, "keep": keep, "figs": figs, "segs": segs, "tside": tside,
                  "regions": regions, "skipped": skipped, "pn_ocr": pn_ocr}
        l1_side[n] = {"kept": [[L["text"], round(L["conf"], 3)] for L in keep],
                      "fig_skipped": [L["text"] for f in figs for L in f["lines"]],
                      "skipped": [[L["text"], round(L["conf"], 3), L["skipped"]] for L in skipped]}
        timing[n] = {"type": info["type"], "l1_s": round(time.time() - t0, 2)}
    return per, l1_side, timing


def _pass2_vlm(a, doc, pnums, info_all, routes, vision, timing, degraded):
    """pass 2：L2 VLM（只 image 頁；按需起停）→ vlm_key, vlm_out, vlm_status, load_s。"""
    vlm_key, vlm_out, vlm_status, load_s = None, {}, "off", None
    img_pages = [n for n in pnums if info_all[n][0]["type"] == "image" and routes[n] == "A"]
    if a.vlm and a.vlm != "none" and img_pages and not a.no_ocr:
        try:
            vlm_key = ocr_engines.resolve_vlm(a.vlm)
            spec = ocr_engines.VLM_MODELS[vlm_key]

            cache = Path(a.vlm_cache) if a.vlm_cache else None
            todo = []
            for n in img_pages:
                cf = cache / f"p{n}.{vlm_key}.md" if cache else None
                if cf and cf.exists():
                    vlm_out[n] = {"text": cf.read_text(encoding="utf-8"), "finish": "stop", "cached": True}
                else:
                    todo.append(n)

            def run(url):
                cli = ocr_engines.VLMClient(url, vlm_key)
                for n in todo:
                    t0 = time.time()
                    pg = doc[n - 1]
                    if "longest_px" in spec:
                        dpi = spec["longest_px"] / max(pg.rect.width, pg.rect.height) * 72
                    else:
                        dpi = spec["dpi"]
                    png = pg.get_pixmap(matrix=pymupdf.Matrix(dpi / 72, dpi / 72)).tobytes("png")
                    txt, fin = cli.transcribe(png)
                    vlm_out[n] = {"text": txt, "finish": fin}
                    if cache and fin == "stop":
                        cache.mkdir(parents=True, exist_ok=True)
                        clc.atomic_write(cache / f"p{n}.{vlm_key}.md", txt)
                    timing[n]["vlm_s"] = round(time.time() - t0, 1)
            if not todo:
                pass
            elif a.vlm_url:
                run(a.vlm_url)
            else:
                with ocr_engines.VLLMServer(vlm_key) as srv:
                    load_s = srv.load_s
                    run(srv.url)
            vlm_status = "ok"
        except Exception as e:  # noqa: BLE001
            vlm_status = f"failed: {e}"
            degraded.append(f"L2 VLM 降級為 L0＋L1：{e}")
            vlm_out = {k: v for k, v in vlm_out.items() if v.get("finish") == "stop"}
    elif a.vlm and a.vlm != "none" and not img_pages:
        vlm_status = "skipped: 無路線 A 的 image 頁" if vision else "skipped: 無 image 頁"
    return vlm_key, vlm_out, vlm_status, load_s


def _build_result(a, doc, md, pages_out, counts, engines, ocr_pages, vision, pnums, routes, logos, vlm_key, vlm_status, load_s,
                  vlm_out, degraded, reviews, l1_side, T0, timing, info_all, per):
    """組 res dict＋寫 sidecar。"""
    total_chars = sum(len(p["text"]) for p in pages_out)
    res = {
        "metadata": {"pages": doc.page_count, "title": md.get("title", ""), "author": md.get("author", ""),
                     "created": md.get("creationDate", "")},
        "extractor": "note-from-pdf/hybrid",
        "pages": pages_out, "tables": [], "tables_markdown": [],
        "image_heavy": (total_chars / max(len(pages_out), 1)) < 100,
        "full_text": "\n\n".join(p["text"] for p in pages_out if p["text"].strip()),
        "hybrid": {"type_counts": counts, "engines": engines, "ocr_pages": ocr_pages,
                   "vision": {"enabled": vision, "cov_min": VISION_COV, "vis_max": VISION_VIS,
                              "pages_b": [n for n in pnums if routes[n] == "B"]},
                   "furniture": {"logos": [[list(k), c] for k, c in logos.items()]},
                   "vlm": {"key": vlm_key, "status": vlm_status, "load_s": load_s,
                           "pages": sorted(vlm_out), "cached": sorted(n for n, v in vlm_out.items() if v.get("cached"))},
                   "degraded": degraded, "ocr_review": reviews, "l1": l1_side,
                   "seconds": round(time.time() - T0, 1), "timing": timing},
    }
    if a.sidecar:
        clc.atomic_write(a.sidecar, json.dumps({"l1": l1_side, "classify": {n: info_all[n][0] for n in pnums},
                                               "tables": {n: per[n]["tside"] for n in pnums},
                                               "hybrid": {k: v for k, v in res["hybrid"].items() if k != "l1"}},
                                              ensure_ascii=False, indent=1))
    return res


def main(argv=None):
    a = _parse_args(argv)
    if (rc := clc.precheck(a, a.pdf)) is not None:
        return rc
    sens = apply_sensitivity(a)
    vision = a.vision == "on"
    T0 = time.time()
    doc = pymupdf.open(a.pdf)
    md = doc.metadata or {}
    pnums = [int(x) for x in a.pages.split(",")] if a.pages else list(range(1, doc.page_count + 1))
    info_all = {}
    for n in pnums:
        info_all[n] = analyze(doc[n - 1])
    counts = {t: sum(1 for v in info_all.values() if v[0]["type"] == t) for t in ("image", "hybrid", "text")}
    routes = {n: route_of(info_all[n][0], vision) for n in pnums}
    for n in pnums:
        info_all[n][0]["route"] = routes[n]
    if a.classify_only:
        _out(json.dumps({"pages": {n: v[0] for n, v in info_all.items()}, "type_counts": counts},
                        ensure_ascii=False, indent=1), a.out)
        return clc.emit(clc.OK, path=a.out, pages=len(pnums), classify_only=True)
    logos = furniture(info_all)
    imgdir = Path(a.image_dir) if a.image_dir else None
    need_ocr = [n for n in pnums if info_all[n][0]["type"] != "text"]
    eng = None
    degraded = []
    if need_ocr and not a.no_ocr:
        try:
            eng = ocr_engines.RapidOCREngine()
        except Exception as e:  # noqa: BLE001
            degraded.append(f"L1 不可用：{e}")
    s2t = S2T()
    pages_out = []
    per, l1_side, timing = _pass1(doc, pnums, info_all, logos, eng, s2t, a.dpi)
    vlm_key, vlm_out, vlm_status, load_s = _pass2_vlm(a, doc, pnums, info_all, routes, vision, timing, degraded)
    # ---- pass 3：組裝結構化 blocks（md_struct；provenance 掛在 block.prov，由 convert 寫 sidecar，不進正文）
    reviews = []
    for n in pnums:
        page = doc[n - 1]
        info = info_all[n][0]
        P = per[n]
        spans, keep, figs, segs = P["spans"], P["keep"], P["figs"], P["segs"]
        blocks, pmeta = [], {"route": routes[n]}
        if imgdir:  # i06：每頁都存整頁圖（文字頁亦然），由 convert 置於「## 第 N 頁」下
            imgdir.mkdir(parents=True, exist_ok=True)
            fn = f"p{n}.jpg"
            save_clip(page, page.rect, imgdir / fn)
            pmeta["page_image"] = fn
        full, pics = pictures(info, P["spans"], P["imgs"], logos, page.rect)
        pmeta["full_page_image"] = full
        pmeta["pictures"] = [{"img": j, "bbox": [round(v, 1) for v in P["imgs"][j]],
                              "area": round(P["imgs"][j].get_area() / page.rect.get_area(), 4),
                              "path": pic_name(n, P["imgs"][j]) if imgdir else None} for j in pics]
        pn_spans, pn_label = page_numbers(spans, page.rect)
        for L in P["pn_ocr"]:
            if L["text"].strip() not in pn_label.split("　"):
                pn_label = "　".join(x for x in (pn_label, L["text"].strip()) if x)
        spans = [sp for sp in spans if not any(sp is x for x in pn_spans)]
        if P["skipped"]:
            blocks.append({"k": "skip", "prov": [dict(_prov_ocr(L), skipped=L["skipped"], why=L["why"])
                                                 for L in P["skipped"]]})
        # 表格段已成 md；框內 span 若字串在該段 md 中 ⇒ 由表格承載，否則（extract() 漏收、容器列）⇒ 文字行保留
        snorm = [(sg, xc.norm(sg["md"])) for sg in segs]

        def in_table(sp):
            """span 由表格承載：落在某格內（≥ 90%）且字串在該格文字中；跨格 span（字被切到兩格）退回整段比對。"""
            t_ = xc.norm(sp["text"])
            for sg, nm in snorm:
                if not contains(sg["bbox"], sp["bbox"], 0.6):
                    continue
                inside = [cn for cb, cn in sg["cells"] if contains(cb, sp["bbox"], 0.9)]
                if inside:
                    if any(t_ in cn for cn in inside):
                        return True
                elif t_ in nm:
                    return True
            return False
        tl = text_lines([sp for sp in spans if not in_table(sp)])
        hid = [L for L in tl if L["hidden"]]
        if hid:  # i06：被後繪圖片遮蔽（看不見）的文字層不輸出；原字留 sidecar（occluded）
            blocks.append({"k": "skip", "prov": [_prov_text(L) for L in hid]})
        tl = [L for L in tl if not L["hidden"]]
        titems = [{"bbox": pymupdf.Rect(sg["bbox"]), "src": "table", "seg": sg} for sg in segs]
        body = _wmedian([(L["size"], len(L["text"])) for L in tl if not L["hidden"]]) if tl else 12
        oh = sorted(L["bbox"].height for L in keep) or [12]
        ocr_body = oh[len(oh) // 2]
        page_reviews = []
        if n in vlm_out:
            page_reviews, vblocks, pmeta["vlm"] = vlm_page(n, vlm_out[n], vlm_key, keep, tl, reviews, ocr_body)
            blocks += vblocks
            items = tl + titems  # 可見文字層（頁尾、表格）殿後，逐字保留
            ordered = order_items(items, P["regions"])
        else:
            # 低可讀圖（figs）只記 provenance：整頁圖已在頁首，局部裁圖不另嵌（i06）
            items = tl + [dict(L, src="ocr") for L in keep] + [dict(f, src="fig", path=None) for f in figs]
            items += titems
            ordered = order_items(items, P["regions"], body)
            if info["type"] != "image":
                ordered = group_figtext(ordered, set(pics))
                for it in ordered:  # i07：有標籤的可標圖片才裁圖（裁圖＝標籤正上方那張）
                    if it["src"] == "figtext" and imgdir:
                        it["path"] = pic_name(n, P["imgs"][it["img"]])
                        if not (imgdir / it["path"]).exists():
                            save_clip(page, P["imgs"][it["img"]], imgdir / it["path"])
                lab = {it["img"]: it["label"] for it in ordered if it["src"] == "figtext"}
                for pc in pmeta["pictures"]:
                    pc["label"] = lab.get(pc["img"])
                    if routes[n] == "A" and not pc["label"]:
                        pc["path"] = None  # 無圖上文字 ⇒ 不裁、不標（整頁圖已顯示）
        if routes[n] == "B" and imgdir:  # B 頁：可標圖片全部先裁（VisionPass 依清單決定是否標），清單入 sidecar
            for pc in pmeta["pictures"]:
                if not (imgdir / pc["path"]).exists():
                    save_clip(page, P["imgs"][pc["img"]], imgdir / pc["path"])
        lines = _flow_lines(ordered, n, body, ocr_body, page_reviews, reviews, page.rect)
        blocks += md_struct.flow_blocks(lines, body)
        if pn_label:
            blocks.append(pagenum_block(pn_label, pn_spans, P["pn_ocr"]))
        pmeta["page_number"] = pn_label or None
        reviews += page_reviews
        ptext = page.get_text()
        pages_out.append({"page": n, "text": ptext, "tables": [], "heading_hints": [], **info, "struct": 2,
                          "blocks": blocks, "tables_info": P["tside"], **pmeta})
        timing[n]["review"] = len(page_reviews)
    engines = ([ocr_engines.L1_TAG] if eng and need_ocr else []) + ([vlm_key] if vlm_out else [])
    ocr_pages = [n for n in pnums if info_all[n][0]["type"] != "text"] if eng else []
    res = _build_result(a, doc, md, pages_out, counts, engines, ocr_pages, vision, pnums, routes, logos, vlm_key, vlm_status,
                        load_s, vlm_out, degraded, reviews, l1_side, T0, timing, info_all, per)
    if sens:
        res["sensitivity"] = "no-ai"
    _out(json.dumps(res, ensure_ascii=False, indent=1), a.out)
    return clc.emit(clc.OK, path=a.out, pages=len(pages_out), engines=engines)


if __name__ == "__main__":
    sys.stdout = sys.stderr  # PyMuPDF／RapidOCR 會把提示印到 stdout；只讓 JSON 走真 stdout（_out 寫 sys.__stdout__）
    with __import__("resgate_client").lease("generic", mem="2G", cpu=2): sys.exit(clc.run(main, out=sys.__stdout__))  # ResourceAdmissionLaw：全機租約（腳本目錄即 sys.path[0]）
