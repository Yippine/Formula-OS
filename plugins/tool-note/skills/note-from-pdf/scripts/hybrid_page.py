#!/usr/bin/env python3
"""hybrid_extract.py 的逐頁組裝 helper：provenance、VLM 交叉比對 blocks、頁碼 block、敏感（零 AI）閘。行為與原 main 內嵌段相同。"""
import sys

import md_struct
import ocr_engines
import xcheck as xc


def _prov_text(L):
    p = {"src": "text", "text": L["text"]}
    if L.get("hidden"):
        p["occluded"] = True  # 被後繪圖片覆蓋（視覺上不可見）；保留不刪（L2）
    if L.get("garbled"):
        p["garbled"] = True
    return p


def _prov_ocr(L, inserted=False, review=None):
    p = {"src": "ocr", "engine": ocr_engines.L1_TAG, "text": L["text"], "conf": round(L["conf"], 2)}
    if L.get("s2t"):
        p["s2t"] = L["s2t"]
    if inserted:
        p["inserted_by"] = "xcheck"
    if review:
        p["review"] = review
    return p


def vlm_page(n, vo, vlm_key, keep, tl, reviews, ocr_body):
    """VLM 頁：xcheck 後 -> (page_reviews, blocks, vlm_meta)。vo＝vlm_out[n]。"""
    page_reviews = []
    vlines = vo["text"].split("\n")
    vlines = [v for v in vlines if not v.lstrip().startswith("![")]  # olmOCR 自生圖片佔位（不存在的檔）
    ocr_in = [{"text": L["text"], "conf": L["conf"], "bbox": tuple(L["bbox"])} for L in keep]
    ocr_in += [{"text": L["text"], "conf": 1.0, "bbox": tuple(L["bbox"]), "tl": True}
               for L in tl if not L["hidden"]]
    r = xc.xcheck(vlines, ocr_in)
    base = len(reviews)
    for i, rv in enumerate(r["reviews"]):
        page_reviews.append(dict(rv, id=base + i + 1, page=n))
    ins = {}
    for x in r["inserts"]:
        ins.setdefault(x["after"], []).append(x["ocr_index"])
    ocr_only_ids = {rv["ocr"]: rv["id"] for rv in page_reviews if rv["kind"] == "ocr_only"}
    vl, geo = [], []

    def emit_ins(after):
        for k in ins.get(after, []):
            rid = ocr_only_ids.get(keep[k]["text"])
            vl.append({"text": keep[k]["text"], "prov": _prov_ocr(keep[k], True, [rid] if rid else None)})
            geo.append(keep[k]["bbox"].height if keep[k]["conf"] >= 0.9 else None)
    emit_ins(-1)
    for li, v in enumerate(vlines):
        ids = [page_reviews[i]["id"] for i in r["flags"].get(li, [])]
        pv = {"src": "vlm", "engine": vlm_key, "text": v}
        if ids:
            pv["review"] = ids
        vl.append({"text": v, "prov": pv})
        bxs = r["line_boxes"].get(li)
        geo.append(max(b[3] - b[1] for b in bxs) if bxs else None)
        emit_ins(li)
    blocks = md_struct.vlm_blocks(vl, geo, ocr_body)
    blocks.append({"k": "sep"})
    n_v = sum(1 for x in page_reviews if x["kind"] in ("vlm_only", "diff"))
    n_o = sum(1 for x in page_reviews if x["kind"] == "ocr_only")
    vmeta = {"engine": vlm_key, "finish": vo["finish"], "xcheck_vlm": n_v, "xcheck_ocr_only": n_o}
    return page_reviews, blocks, vmeta


def pagenum_block(pn_label, pn_spans, pn_ocr):
    seen_pn, pv = set(), []
    for sp in pn_spans:
        v = sp["text"].strip()
        pv.append(dict({"src": "text", "text": sp["text"], "role": "page_number"},
                       **({"dedup": True} if v in seen_pn else {})))
        seen_pn.add(v)
    pv += [dict(_prov_ocr(L), role="page_number") for L in pn_ocr]
    return {"k": "pagenum", "text": pn_label, "prov": pv}


def apply_sensitivity(a):
    """NoAiPaths（同目錄 sensitivity 複本；直接被呼叫時也生效）：敏感 ⇒ 強制 vision off＋vlm none；回 sens。"""
    import sensitivity
    sens, why = sensitivity.is_no_ai(a.pdf)
    if sens:
        a.vision, a.vlm = "off", "none"
        sys.stderr.write(f"敏感：零 AI〔{why}〕：VisionPass 關閉、VLM 關閉；輸出標 sensitivity: no-ai\n")
    return sens
