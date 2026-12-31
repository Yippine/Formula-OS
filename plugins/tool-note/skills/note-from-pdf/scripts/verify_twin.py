#!/usr/bin/env python3
"""verify_twin.py — PDF 逐字孿生逐頁比對閘（i01 報告 §9；以 OCR venv python 執行）。

Usage:
  verify_twin.py <pdf> <twin.md> [--sidecar side.json] [--json out.json] [--min-ocr 0.98]
  verify_twin.py --regression [--vlm none|olmocr-2-7b-fp8|qwen3-vl-8b] [--fixtures DIR]

閘：
  AnchorGate       <!-- Page N … --> 錨點數＝頁數且依序；每頁錨點後接可見頁標題「## 第 N 頁」（i06 PageBlockLaw）
  TextLayerGate    每頁可見文字層（CJK＋英數）多重集保留率＝1.000，且 span 完整率 ≥ 0.98（每個可見 span 字串
                   在孿生中連續出現；與內容流順序之 LCS 只作參考）（失敗＝中止寫檔）
  OcrCoverageGate  路線 A 的 image／hybrid 頁 L1 行級 OCR 字元（低可讀圖、頁角標誌 skipped 除外；conf ≥ 0.85，低於者
                   已入 ocr_review 不插回）在孿生中的涵蓋率 ≥ 0.98；另列全信心涵蓋率 coverage_all_conf 供參考
  VisionPageGate   路線 B 頁（i06 VisionPass 看圖轉錄）：L1 OCR 詞元（CJK 單字＋英數詞，conf ≥ 0.85）在該頁正文的召回率 ≥ 0.95（漏字檢查；
                   OCR 本身有誤讀，故門檻低於 0.98）且無非原文註解（〔?〕、「註：」起頭而 OCR／文字層皆無、「圖中…」等）；
                   尚未換入（pending）者列出，不判敗——note-import Gate 前 MUST 先完成 VisionPass
  StructureGate    text／hybrid 頁 find_tables() 之（列, 欄）＝sidecar 記錄之來源表，且孿生該頁表格（GFM／HTML）＝
                   sidecar 記錄之渲染尺寸（容器表拆段／破碎表改文字／多列表頭併列）；無 sidecar 表格資訊 ⇒ 舊法直接比
  BlockSpacingGate i07：清單後緊接非清單行（CommonMark lazy continuation，p18「圖片五：」縮進清單）、標籤段
                   （頁碼／圖片N／備註）前後缺空行 ⇒ fail（md_struct.spacing_violations）
  ImageGate        i07：每個 <img src>／![](…) 相對孿生解析後檔案存在；![](…) 路徑含空格或非 ASCII ⇒ fail
                   （Markdown Preview Enhanced 雙重百分號編碼破圖；一律 <img>）
  FigLabelGate     i07：每個「圖片N：」正上方（隔一空行）必是 alt="圖片N" 的 <img>；整頁圖頁（sidecar
                   full_page_image）不得有「圖片N：」
  OcrReview        帶審閱編號的行數（sidecar provenance；舊孿生＝ocr-review 行尾標記），資訊，交使用者 OcrReviewGate
Regression（§9-6）：fixtures＝sample6.pdf（原 p1/4/11/13/14/19）＋gt/p1.txt、p4.txt；
  p1／p4 GT recall ≥ 0.99、文字層頁 recall＝1.000、simp（非 Big5 漢字）＝0；缺 fixtures／OCR venv ⇒ SKIP（exit 0）。
Exit：0 全過｜1 有閘失敗
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter
from pathlib import Path

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(HERE))
KEEP = re.compile("[\u3400-\u9fff\uf900-\ufaffA-Za-z0-9]")


def CJK_RANGE(c):
    return "\u3400" <= c <= "\u9fff"

ANCHOR = re.compile(r"^<!-- Page (\d+)\b[^>]*-->\s*$", re.M)
PAGE_H = re.compile(r"^##\s+第\s*(\d+)\s*頁\s*$", re.M)
VISION_MIN = 0.95
# 非原文註解（看圖轉錄禁加）：占位、轉錄註、圖面描述
ANNOT = re.compile(r"〔[^〕]*〕|^\s*[-*]?\s*[（(]?\s*(?:轉錄)?註\s*[:：]|圖中(?:標籤|文字|小字)|[（(]旁有|依序以箭頭|示意圖[：:]", re.M)


def chars(s, nfkc=False):
    if nfkc:
        s = unicodedata.normalize("NFKC", s)
    return KEEP.findall(s)


TOK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]|[A-Za-z0-9]+")


def tokens(s):
    """VisionPageGate 計數單位：CJK 單字＋英數「詞」（小寫、NFKC）；拉丁字母逐字計數會讓不同行互相扣用而失真。"""
    return [t.lower() for t in TOK.findall(unicodedata.normalize("NFKC", s))]


def strip_md(s):
    s = PAGE_H.sub("", s)  # 頁標題「第 N 頁」是加的導覽字，不算正文
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"!\[[^\]]*\]\(<?[^)>]*>?\)", "", s)
    s = re.sub(r"<[^>]+>", "", s)
    return s


def split_pages(md):
    md = re.sub(r"^---\n.*?\n---\n", "", md, flags=re.S)
    ms = list(ANCHOR.finditer(md))
    pages = {}
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(md)
        pages.setdefault(int(m.group(1)), "")
        pages[int(m.group(1))] += md[m.end():end]
    return [int(m.group(1)) for m in ms], pages


def lcs_len(a, b):
    """bit-parallel LCS（Hyyrö）。"""
    if not a or not b:
        return 0
    M = {}
    for i, c in enumerate(a):
        M[c] = M.get(c, 0) | (1 << i)
    mask = (1 << len(a)) - 1
    V = mask
    for c in b:
        U = V & M.get(c, 0)
        V = ((V + U) | (V - U)) & mask
    return len(a) - bin(V).count("1")


def retention(src, dst):
    cs, cd = Counter(src), Counter(dst)
    return sum((cs & cd).values()) / max(len(src), 1)


def md_tables(sec):
    """回傳 [(rows, cols)]：GFM（連續 | 行，扣分隔列）與 HTML <table>。"""
    out = []
    for t in re.findall(r"<table>.*?</table>", sec, flags=re.S):
        rows = re.findall(r"<tr>(.*?)</tr>", t, flags=re.S)
        if rows:
            c0 = sum(int(m.group(1) or 1) for m in re.finditer(r"<td(?: rowspan=\d+)?(?: colspan=(\d+))?>", rows[0]))
            out.append((len(rows), c0))
    rest = re.sub(r"<table>.*?</table>", "", sec, flags=re.S)
    block = []
    for ln in rest.split("\n") + [""]:
        if ln.startswith("|"):
            block.append(ln)
        elif block:
            body = [b for b in block if not re.match(r"^\|(\s*:?-+:?\s*\|)+\s*$", b)]
            cols = len(re.findall(r"(?<!\\)\|", block[0])) - 1
            out.append((len(body), cols))
            block = []
    return out


def run_hybrid(pdf, vlm="none", pages=None):
    side = tempfile.NamedTemporaryFile(suffix=".json", delete=False).name
    cmd = [sys.executable, str(HERE / "hybrid_extract.py"), str(pdf), "--vlm", vlm, "--sidecar", side]
    if pages:
        cmd += ["--pages", pages]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout), json.loads(Path(side).read_text(encoding="utf-8"))


IMG_REF = re.compile(r"""<img\b[^>]*\bsrc="([^"]+)"|!\[[^\]]*\]\(<([^>]+)>\)|!\[[^\]]*\]\(([^)\s]+)\)""")
FIG_LINE = re.compile(r"^(?:\s*(?:[-*+]|\d+[.)])\s+)?圖片([一二三四五六七八九十]+)[:：]")


def layout_gates(md_text, side, twin_path=None):
    """i07 BlockSpacing／Image／FigLabel 三閘（純 md 層，不需 PDF）。"""
    import html as _html
    import md_struct as MS
    body = re.sub(r"^---\n.*?\n---\n", "", md_text, flags=re.S)
    off = md_text[:len(md_text) - len(body)].count("\n")
    lines = body.split("\n")
    sv = [(i + off, k, ln[:40]) for i, k, ln in MS.spacing_violations(lines)]
    base = Path(twin_path).resolve().parent if twin_path else None
    missing, unsafe, n_img = [], [], 0
    for m in IMG_REF.finditer(body):
        n_img += 1
        src = _html.unescape(m.group(1)) if m.group(1) else (m.group(2) or m.group(3))
        if not m.group(1) and (not src.isascii() or " " in src):
            unsafe.append(src)
        if base is not None and not re.match(r"^[a-z]+:", src) and not (base / src).exists():
            missing.append(src)
    fig_bad, page = [], 0
    full = {int(k) for k, v in (side.get("pages") or {}).items() if v.get("full_page_image")}
    for i, ln in enumerate(lines):
        am = ANCHOR.match(ln)
        if am:
            page = int(am.group(1))
        fm = FIG_LINE.match(ln)
        if not fm:
            continue
        j = i - 1
        while j >= 0 and not lines[j].strip():
            j -= 1
        ok = j >= 0 and re.match(rf'^<img\b[^>]*\balt="圖片{fm.group(1)}"', lines[j].strip()) is not None
        if not ok or page in full:
            fig_bad.append({"page": page, "line": i + 1 + off, "label": ln[:30],
                            "why": "整頁圖頁不得標" if page in full else "正上方無對應裁圖"})
    return {"BlockSpacingGate": {"pass": not sv, "violations": len(sv), "first": sv[:5]},
            "ImageGate": {"pass": not missing and not unsafe, "images": n_img, "missing": missing[:10],
                          "md_syntax_unsafe": unsafe[:10], "checked_files": base is not None},
            "FigLabelGate": {"pass": not fig_bad, "labels": sum(1 for ln in lines if FIG_LINE.match(ln)),
                             "bad": fig_bad[:10]}}


def verify(pdf, md_text, side, min_ocr=0.98, conf_min=None, twin_path=None):
    import pymupdf
    import hybrid_extract as H
    import xcheck as XC
    conf_min = XC.INSERT_MIN_CONF if conf_min is None else conf_min
    doc = pymupdf.open(pdf)
    order, sec = split_pages(md_text)
    res = {"pages": {}, "gates": {}}
    exp = list(range(1, doc.page_count + 1))
    heads = [int(m.group(1)) for m in PAGE_H.finditer(re.sub(r"^---\n.*?\n---\n", "", md_text, flags=re.S))]
    res["gates"]["AnchorGate"] = {"pass": order == exp and heads in ([], exp), "anchors": len(order),
                                  "pages": doc.page_count, "page_titles": len(heads)}
    tl_fail, st_fail, ocr_hit, ocr_tot, all_hit, all_tot = [], [], 0, 0, 0, 0
    vis_fail, vis_pend, vis_done = [], [], []
    tl_src = {}
    for m in ANCHOR.finditer(md_text):
        sm = re.search(r"\bsrc=([AB])", m.group(0))
        tl_src[int(m.group(1))] = sm.group(1) if sm else "A"
    for n in exp:
        page = doc[n - 1]
        info, spans, _ = H.analyze(page)
        body = strip_md(sec.get(n, ""))
        mc = chars(body)
        pn, _ = H.page_numbers(spans, page.rect)  # 疊印頁碼（大小兩個「12」）去重為一個「頁碼：12」
        seen_pn, dup = set(), set()
        for x in pn:
            if x["text"].strip() in seen_pn:
                dup.add(id(x))
            seen_pn.add(x["text"].strip())
        vis = [s["text"] for s in spans if not s["hidden"] and id(s) not in dup]
        tl = chars("".join(vis))
        keep = retention(tl, mc) if tl else 1.0
        # 順序：每個可見 span 的字串須在孿生中連續出現（span 內不被打散）；版面間順序由 XY-cut 決定，
        # 與 PDF 內容流順序的 LCS 只作參考（多欄／表格重排時天然 < 1）
        mjoin = "".join(mc)
        sp = [x for x in ("".join(chars(v)) for v in vis) if x]
        intact = sum(len(x) for x in sp if x in mjoin) / max(sum(len(x) for x in sp), 1) if sp else 1.0
        order_r = lcs_len(tl, mc) / max(len(tl), 1) if tl else 1.0
        pr = {"type": info["type"], "tl_chars": len(tl), "tl_keep": round(keep, 4), "tl_intact": round(intact, 4),
              "tl_lcs_stream": round(order_r, 4)}
        if keep < 1.0 or intact < 0.98:
            tl_fail.append(n)
        sp_ = (side.get("pages", {}).get(str(n)) or {})
        route = sp_.get("route") or tl_src.get(n, "A")
        pr["route"] = route
        if route == "B":
            vst = (sp_.get("vision") or {}).get("status", "pending")
            pr["vision"] = vst
            if vst != "done":
                vis_pend.append(n)
            else:
                vis_done.append(n)
                kept = [(x, 1.0) if isinstance(x, str) else tuple(x)
                        for x in (side.get("l1", {}).get(str(n)) or {}).get("kept", [])]
                l1 = [x for t, c in kept if c >= conf_min for x in tokens(t)]
                bc = tokens(body)
                rec = retention(l1, bc) if l1 else 1.0
                bcount = Counter(bc)
                miss = []
                for t, c in kept:  # 漏抄線索：高信心（≥0.9）OCR 行過半字元在正文找不到（依序扣用，重複字不重算）
                    cc = Counter(tokens(t))
                    hit = cc & bcount
                    bcount -= hit
                    if c >= 0.9 and sum(cc.values()) >= 1 and sum(hit.values()) < 0.5 * sum(cc.values()):
                        miss.append(t)
                ann = [m.group(0).strip() for m in ANNOT.finditer(sec.get(n, ""))]
                pr.update({"vision_recall": round(rec, 4), "vision_missing_lines": miss[:20], "annotations": ann})
                if rec < VISION_MIN or ann:
                    vis_fail.append(n)
        elif info["type"] != "text":
            kept = [(x, 1.0) if isinstance(x, str) else tuple(x)
                    for x in (side.get("l1", {}).get(str(n)) or {}).get("kept", [])]
            bc = chars(body, nfkc=True)
            l1_all = chars("".join(t for t, _ in kept), nfkc=True)
            l1 = chars("".join(t for t, c in kept if c >= conf_min), nfkc=True)
            if l1_all:
                pr["ocr_cov_all"] = round(retention(l1_all, bc), 4)
                all_hit += pr["ocr_cov_all"] * len(l1_all)
                all_tot += len(l1_all)
            if l1:
                cov = retention(l1, bc)
                pr["ocr_chars"], pr["ocr_cov"] = len(l1), round(cov, 4)
                ocr_hit += cov * len(l1)
                ocr_tot += len(l1)
        if info["type"] != "image" and route == "A":  # B 頁表格由看圖轉錄重建，不比 find_tables
            ft, fts = [], []
            for strat, acc in (("lines", ft), ("lines_strict", fts)):
                for t in page.find_tables(strategy=strat).tables:
                    data = [r for r in t.extract() if any((v or "").strip() for v in r)]
                    if data:
                        acc.append((len(data), len(data[0])))
            mt = md_tables(sec.get(n, ""))
            pr["tables"] = {"find_tables": ft, "twin": mt}
            tinfo = (side.get("pages", {}).get(str(n)) or {}).get("tables")
            if tinfo is None:
                tinfo = (side.get("tables") or {}).get(str(n))
            if tinfo is not None:
                # 結構化渲染（i04）：容器表格拆段、破碎表格改文字、多列表頭併一列、表名移出 ⇒ 比對「來源表＝find_tables」
                # 且「孿生表＝sidecar 記錄的渲染尺寸」
                exp = sorted(tuple(m[:2]) for e in tinfo for m in e.get("md", []))
                pr["tables"]["expected_twin"] = exp
                srcs_ok = all(tuple(e["src"]) in (fts if e.get("strategy") == "lines_strict" else ft)
                              for e in tinfo if e["src"][0])
                if not srcs_ok or sorted(mt) != exp:
                    st_fail.append(n)
            elif sorted(ft) != sorted(mt):
                st_fail.append(n)
        plines = (side.get("pages", {}).get(str(n)) or {}).get("lines")
        if route == "B" and pr.get("vision") == "done":
            plines = []  # 暫置 OCR 正文已被看圖轉錄取代，其審閱項移入 sidecar vision.superseded_reviews
        pr["ocr_review"] = (sum(1 for x in plines if x.get("review")) if plines is not None
                            else len(re.findall(r"ocr-review=", sec.get(n, ""))))
        res["pages"][n] = pr
    res["gates"]["TextLayerGate"] = {"pass": not tl_fail, "fail_pages": tl_fail,
                                     "min_keep": min(p["tl_keep"] for p in res["pages"].values()),
                                     "min_intact": min(p["tl_intact"] for p in res["pages"].values())}
    cov = ocr_hit / ocr_tot if ocr_tot else 1.0
    low = [n for n, p in res["pages"].items() if p.get("ocr_cov", 1) < min_ocr]
    res["gates"]["OcrCoverageGate"] = {"pass": cov >= min_ocr, "coverage": round(cov, 4), "ocr_chars": ocr_tot,
                                       "conf_min": conf_min, "pages_below": low,
                                       "coverage_all_conf": round(all_hit / all_tot, 4) if all_tot else 1.0}
    res["gates"]["StructureGate"] = {"pass": not st_fail, "fail_pages": st_fail}
    vr = [res["pages"][n]["vision_recall"] for n in vis_done]
    res["gates"]["VisionPageGate"] = {"pass": not vis_fail, "fail_pages": vis_fail, "done": len(vis_done),
                                      "pending": vis_pend, "min_recall": min(vr) if vr else None,
                                      "recall_min": VISION_MIN}
    res["gates"].update(layout_gates(md_text, side, twin_path))
    res["gates"]["OcrReview"] = {"pass": True, "markers": sum(p["ocr_review"] for p in res["pages"].values()),
                                 "listed": len((side.get("hybrid") or {}).get("ocr_review", []))}
    res["pass"] = all(g["pass"] for g in res["gates"].values())
    return res


def print_summary(res):
    for k, g in res["gates"].items():
        print(f"{'✅' if g['pass'] else '❌'} {k}: " + json.dumps({x: y for x, y in g.items() if x != 'pass'},
                                                              ensure_ascii=False))
    types = Counter(p["type"] for p in res["pages"].values())
    print("判型：" + "／".join(f"{t} {types.get(t, 0)}" for t in ("image", "hybrid", "text")))


def find_fixtures(arg):
    if arg:
        return Path(arg)
    if os.environ.get("NFP_REGRESSION_DIR"):
        return Path(os.environ["NFP_REGRESSION_DIR"])
    rel = Path(".ai-core/tasks/260101-demo-36e3eb/references/bench")
    for base in [Path.cwd(), *Path.cwd().parents, HERE, *HERE.parents]:
        if (base / rel / "sample6.pdf").exists():
            return base / rel
    return None


def regression(fx, vlm):
    if fx is None or not (fx / "sample6.pdf").exists():
        print("SKIP regression：找不到 fixtures（sample6.pdf＋gt/；設 NFP_REGRESSION_DIR 或 --fixtures）")
        return 0
    try:
        import rapidocr  # noqa: F401
        import pymupdf
        assert tuple(int(x) for x in pymupdf.VersionBind.split(".")[:2]) >= (1, 27)
    except Exception:  # noqa: BLE001
        print("SKIP regression：需以 OCR venv python 執行（ocr_setup.sh）")
        return 0
    sys.path.insert(0, str(HERE))
    import convert as C
    data, side = run_hybrid(fx / "sample6.pdf", vlm)
    md = C.convert(data)
    res = verify(fx / "sample6.pdf", md, side)
    print_summary(res)
    orig = [1, 4, 11, 13, 14, 19]
    _, sec = split_pages(md)
    ok = res["pass"]
    import pymupdf
    doc = pymupdf.open(fx / "sample6.pdf")
    for i, n0 in enumerate(orig, 1):
        body = strip_md(sec.get(i, ""))
        # simp 只計 OCR／VLM 產生的字（扣除文字層原字，如 p19「甲鋭」之日式字形屬原文）
        extra = Counter(chars(body)) - Counter(chars(doc[i - 1].get_text()))
        simp = sum(v for c, v in extra.items() if CJK_RANGE(c) and not _big5(c))
        gt = fx / "gt" / f"p{n0}.txt"
        if gt.exists():
            r = retention(chars(gt.read_text(encoding="utf-8")), chars(body))
            good = r >= 0.99 and simp == 0
            print(f"{'✅' if good else '❌'} p{n0}（GT）recall={r:.3f} simp={simp}")
        else:
            r = res["pages"][i]["tl_keep"]
            good = (r == 1.0 or res["pages"][i]["type"] == "image") and simp == 0
            print(f"{'✅' if good else '❌'} p{n0}（文字層）recall={r:.3f} simp={simp}")
        ok &= good
    print(f"regression {'PASS' if ok else 'FAIL'}（vlm={vlm}）")
    return 0 if ok else 1


def _big5(c):
    try:
        c.encode("cp950")
        return True
    except UnicodeEncodeError:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", nargs="?")
    ap.add_argument("md", nargs="?")
    ap.add_argument("--sidecar")
    ap.add_argument("--json")
    ap.add_argument("--min-ocr", type=float, default=0.98)
    ap.add_argument("--regression", action="store_true")
    ap.add_argument("--vlm", default="none")
    ap.add_argument("--fixtures")
    a = ap.parse_args()
    if a.regression:
        return regression(find_fixtures(a.fixtures), a.vlm)
    if not (a.pdf and a.md):
        print(__doc__)
        return 1
    if a.sidecar:
        side = json.loads(Path(a.sidecar).read_text(encoding="utf-8"))
    else:
        _, side = run_hybrid(a.pdf, "none")
    res = verify(a.pdf, Path(a.md).read_text(encoding="utf-8"), side, a.min_ocr, twin_path=a.md)
    print_summary(res)
    if a.json:
        Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
