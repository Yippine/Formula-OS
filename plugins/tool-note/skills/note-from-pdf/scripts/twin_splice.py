#!/usr/bin/env python3
"""twin_splice.py — VisionPass 後把路線 B 頁的看圖轉錄片段換進逐字孿生（i06；note-from-pdf SKILL「VisionPass」）。

本 skill「不寫孿生」律的有限例外（SKILL.md／note-io-laws L2 明列）：
  只換 B 頁正文（錨點行、「## 第 N 頁」、整頁頁圖行原樣不動）；被換掉的暫置正文（L0＋L1）與片段雜湊、
  補回的文字層、取代的 OCR 審閱項全部記入 sidecar pages[N].vision（零刪減 provenance）。

Usage:
  twin_splice.py <twin.md> <sidecar.json> --list [--image-dir D]
      列出待 VisionPass 的 B 頁：「N<TAB>整頁圖絕對路徑<TAB>可標圖片清單」（頁圖＝D 或 sidecar 同目錄〔note-import
      資產目錄〕的 page_image；都找不到 ⇒ 依孿生頁圖連結相對孿生解析）；清單＝「圖片一=裁圖絕對路徑@x0,y0,x1,y1;…」
      或「無」（整頁圖頁／無可裁圖 ⇒ 該頁不得用「圖片N：」）；末行「{furn}<TAB>跨頁重複標誌原字」（i08，代入提示詞）
  twin_splice.py <twin.md> <sidecar.json> --fragments DIR [--pdf PDF] [--engine sonnet-vision] [--pages 1,4] [--dry-run]
      DIR/p{N}.md ＝ [sub] 依 references/vision-pass.prompt.md 產出的片段；--pdf ⇒ 以 PDF 文字層補回片段漏抄的
      可見文字（PDF_FIRST，需 OCR venv 的 pymupdf；頁碼除外）
  twin_splice.py --selftest
  add: -o/--out PATH（--list 清單原子落檔）、--json（stdout 恰一行 JSON；--list 需 --out）
片段正規化：去整段 code fence／誤帶的錨點、頁標題、任何圖片行；頁內標題映到 ### 起（HeadingLaw）；
  「頁碼：」去重後只留一行置於頁尾（文字層頁碼優先）；i07「圖片N：」只留 sidecar pages[N].pictures 清單內者並在
  其正上方插 <img> 裁圖，其餘去標籤轉正文（md_struct.relabel_figs）；最後 md_struct.fix_spacing（標籤前後、
  清單與非清單之間補空行，防 lazy continuation）。
Exit：0 成功｜2 用法／輸入錯（缺片段、錨點不符…）｜5 輸入檔不存在｜1 未預期
"""
import contextlib
import datetime
import hashlib
import html
import io
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(HERE))
import md_struct  # noqa: E402
import cli_common as cli  # noqa: E402  Law 22 shared shell (same dir)
import sensitivity  # noqa: E402  NoAiPaths 複本（VisionPass 入口閘：敏感孿生／來源 ⇒ 拒絕）

ANCHOR = re.compile(r"^<!-- Page (\d+)\b[^>]*-->\s*$")
PAGE_H = re.compile(r"^##\s+第\s*(\d+)\s*頁\s*$")
PAGE_IMG = re.compile(r"^(?:!\[第\s*\d+\s*頁\]\(|<img\b[^>]*\balt=\"第\s*\d+\s*頁\")")
ANY_IMG = re.compile(r"^\s*(?:!\[[^\]]*\]\(.*\)|<img\b[^>]*>)\s*$")
IMG_SRC = re.compile(r"""^(?:!\[[^\]]*\]\(<?([^)>]+)>?\)|<img\b[^>]*\bsrc="([^"]+)")""")
PN_LINE = re.compile(r"^\s*頁碼[:：]\s*(.*?)\s*$")
KEEP = re.compile("[㐀-鿿豈-﫿A-Za-z0-9]")


def core(s):
    return "".join(KEEP.findall(unicodedata.normalize("NFKC", s)))


def dedupe_pn(v):
    """「12　12」「12 12」⇒「12」（疊印）；不同值保留，以全形空白分隔。"""
    out = []
    for tok in re.split(r"[\s　]+", v.strip()):
        if tok and tok not in out:
            out.append(tok)
    return "　".join(out)


def clean_fragment(text, n):
    """片段 → (正文行, 片段內頁碼)。"""
    text = text.lstrip("﻿").strip("\n")
    m = re.fullmatch(r"```[a-zA-Z]*\n(.*)\n```\s*", text, flags=re.S)
    if m:
        text = m.group(1)
    lines, pns = [], []
    for ln in text.split("\n"):
        if ANCHOR.match(ln) or PAGE_H.match(ln) or ANY_IMG.match(ln):
            continue  # 片段不得自帶圖：頁圖由程式置頂、裁圖由 relabel_figs 依清單插入
        pm = PN_LINE.match(ln)
        if pm:
            if pm.group(1):
                pns.append(dedupe_pn(pm.group(1)))
            continue
        lines.append(ln.rstrip())
    lines = md_struct.normalize_headings(lines)
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    res = []
    for ln in lines:  # 壓連續空行
        if not ln.strip() and res and not res[-1].strip():
            continue
        res.append(ln)
    return res, (pns[0] if pns else "")


def sections(md_lines):
    """[(page, start, end)]：start＝錨點行 index，end＝下一錨點（或檔尾）。"""
    idx = [(int(m.group(1)), i) for i, ln in enumerate(md_lines) for m in [ANCHOR.match(ln)] if m]
    return [(n, s, idx[k + 1][1] if k + 1 < len(idx) else len(md_lines)) for k, (n, s) in enumerate(idx)]


def split_head(sec):
    """頁區段 → (頭：錨點／頁標題／頁圖, 舊正文, 舊頁碼)。"""
    head_end = 1
    for i, ln in enumerate(sec):
        if PAGE_H.match(ln) or PAGE_IMG.match(ln.strip()):
            head_end = i + 1
        elif ln.strip() and i > 0:
            break
    body = sec[head_end:]
    pn = ""
    for ln in body:
        m = PN_LINE.match(ln)
        if m:
            pn = m.group(1)
    return sec[:head_end], body, pn


def backfill(pdf, n, frag_lines):
    """PDF 可見文字層行（頁碼除外）在片段中找不到連續字串者 ⇒ 依閱讀序補回（PDF_FIRST）。"""
    try:
        import pymupdf
        import hybrid_extract as H
    except Exception as e:  # noqa: BLE001
        sys.stderr.write(f"WARN: 無 pymupdf，略過文字層補回：{e}\n")
        return []
    doc = pymupdf.open(pdf)
    page = doc[n - 1]
    _, spans, _ = H.analyze(page)
    pn, _ = H.page_numbers(spans, page.rect)
    vis = [s for s in spans if not s["hidden"] and not any(s is x for x in pn)]
    fc = core("\n".join(frag_lines))
    out = []
    for L in H.text_lines(vis):
        c = core(L["text"])
        if c and c not in fc:
            out.append(L["text"].strip())
    return out


def splice(twin, side_path, frag_dir, pdf=None, engine="sonnet-vision", pages=None, dry=False):
    twin, side_path, frag_dir = Path(twin), Path(side_path), Path(frag_dir)
    md = twin.read_text(encoding="utf-8")
    side = json.loads(side_path.read_text(encoding="utf-8"))
    lines = md.split("\n")
    secs = sections(lines)
    b_pages = [int(k) for k, v in side.get("pages", {}).items() if v.get("route") == "B"]
    todo = [n for n in sorted(b_pages) if pages is None or n in pages]
    report, new_lines, cursor = [], [], 0
    sec_by = {n: (s, e) for n, s, e in secs}
    missing = [n for n in todo if not (frag_dir / f"p{n}.md").exists()]
    if missing:
        sys.stderr.write(f"ERROR: 缺片段 {', '.join(f'p{n}.md' for n in missing)}（{frag_dir}）\n")
        return 1
    if any(n not in sec_by for n in todo):
        sys.stderr.write("ERROR: 孿生缺少 B 頁錨點\n")
        return 1
    reviews = (side.get("hybrid") or {}).get("ocr_review", [])
    for n in todo:
        s, e = sec_by[n]
        head, old_body, old_pn = split_head(lines[s:e])
        fp = frag_dir / f"p{n}.md"
        raw = fp.read_text(encoding="utf-8")
        frag, frag_pn = clean_fragment(raw, n)
        pg = side["pages"][str(n)]
        src0 = next((IMG_SRC.match(h.strip()) for h in head if PAGE_IMG.match(h.strip())), None)
        prefix = os.path.dirname((src0.group(1) or html.unescape(src0.group(2)))) if src0 else ""
        allowed = {i: (f"{prefix}/{pc['path']}" if prefix else pc["path"])
                   for i, pc in enumerate([x for x in pg.get("pictures") or [] if x.get("path")], 1)}
        frag, lab = md_struct.relabel_figs(frag, allowed)
        fx = md_struct.fix_spacing(frag)
        frag = [x for i, x in enumerate(fx) if x.strip() or (i and fx[i - 1].strip())]  # 壓連續空行
        while frag and not frag[0].strip():
            frag.pop(0)
        bf = backfill(pdf, n, frag) if pdf else []
        pn = old_pn or frag_pn
        body = list(frag)
        if bf:
            body += [""] + [x for b in bf for x in (b, "")][:-1]
        if pn:
            body += ["", md_struct.LBL_PAGE + pn]
        body += ["", ""]
        new_lines += lines[cursor:s] + head + [""] * (0 if head[-1] == "" else 1) + body
        cursor = e
        sup = [r for r in reviews if r.get("page") == n]
        pg["src"] = "B"
        pg["vision"] = {"status": "done", "engine": engine, "fragment": str(fp),
                        "sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                        "page_number": pn or None, "backfilled": bf, "superseded_reviews": sup,
                        "fig_labels_kept": lab["kept"], "fig_labels_demoted": lab["demoted"],
                        "replaced_body": "\n".join(old_body).strip("\n"),
                        "spliced": datetime.date.today().isoformat()}
        report.append((n, len(frag), len(bf), pn, lab))
    new_lines += lines[cursor:]
    out = "\n".join(new_lines)
    out = re.sub(r"\n{4,}", "\n\n\n", out)
    done = {r[0] for r in report}
    if side.get("hybrid") is not None:
        side["hybrid"]["ocr_review"] = [r for r in reviews if r.get("page") not in done]
        cnt = len(side["hybrid"]["ocr_review"])
        out = re.sub(r"^(ocr_review_count:\s*)\d+\s*$", lambda m: f"{m.group(1)}{cnt}", out, count=1, flags=re.M)
    for n, nf, nb, pn, lab in report:
        print(f"p{n}: 片段 {nf} 行｜文字層補回 {nb} 行｜頁碼 {pn or '—'}｜圖片標籤 留 {len(lab['kept'])}／去 {len(lab['demoted'])}")
    if dry:
        print("dry-run：未寫檔")
        return 0
    cli.atomic_write(twin, out)
    cli.atomic_write(side_path, json.dumps(side, ensure_ascii=False, indent=1))
    print(f"已換入 {len(report)} 頁 → {twin}")
    return 0


def list_pending(twin, side_path, image_dir=None):
    side = json.loads(Path(side_path).read_text(encoding="utf-8"))
    bases = [Path(image_dir).resolve()] if image_dir else []
    bases.append(Path(side_path).resolve().parent)
    links = {}
    for ln in Path(twin).read_text(encoding="utf-8").split("\n"):
        pm = re.match(r"^(?:!\[第\s*(\d+)\s*頁\]|<img\b[^>]*\balt=\"第\s*(\d+)\s*頁\")", ln.strip())
        im = IMG_SRC.match(ln.strip())
        if pm and im:
            rel = im.group(1) or html.unescape(im.group(2))
            links[pm.group(1) or pm.group(2)] = (Path(twin).resolve().parent / rel).resolve()
    n_out = 0
    for k, v in sorted(side.get("pages", {}).items(), key=lambda kv: int(kv[0])):
        if v.get("route") == "B" and (v.get("vision") or {}).get("status") != "done":
            cands = [b / v["page_image"] for b in bases if v.get("page_image")] + ([links[k]] if k in links else [])
            img = next((c for c in cands if c.exists()), None)
            pics = [x for x in v.get("pictures") or [] if x.get("path")]
            pl = ";".join(f"{md_struct.fig_label(i).rstrip('：')}={(img.parent if img else bases[-1]) / x['path']}"
                          f"@{','.join(str(round(c)) for c in x['bbox'])}" for i, x in enumerate(pics, 1)) or "無"
            print(f"{k}\t{img or '（無頁圖：請以 --image-dir 重跑 extract 或指定 --image-dir）'}\t{pl}")
            n_out += 1
    if not n_out:
        print("無待 VisionPass 的 B 頁")
    else:  # i08：{furn}＝跨頁重複頁角標誌的原字（sidecar skipped=logo_glyph），讓 [sub] 分辨「該略過的標誌」與本頁獨有標誌
        print(f"{{furn}}\t{furn_text(side)}")
    return 0


def furn_text(side):
    """sidecar 各頁 skipped=logo_glyph 的 OCR 原字（去重、依出現序）→「di／示範發展部示範管理署／…」；無 ⇒「無」。"""
    seen = []
    for _, v in sorted(side.get("pages", {}).items(), key=lambda kv: int(kv[0])):
        for L in v.get("lines") or []:
            t = (L.get("text") or "").strip()
            if L.get("skipped") == "logo_glyph" and re.search(r"[A-Za-z\u3400-\u9fff]{2}", t) and t not in seen:
                seen.append(t)
    return "／".join(seen) or "無"


def _selftest():
    import tempfile
    d = Path(tempfile.mkdtemp())
    twin = d / "t.md"
    twin.write_text("---\ntitle: x\nocr_review_count: 2\n---\n\n<!-- Page 1 type=image src=B -->\n\n## 第 1 頁\n\n"
                    "![第 1 頁](<a/p1.jpg>)\n\n舊 OCR 行\n\n頁碼：1\n\n\n<!-- Page 2 type=text src=A -->\n\n## 第 2 頁\n\n"
                    "文字層\n", encoding="utf-8")
    side = d / "s.json"
    side.write_text(json.dumps({"hybrid": {"ocr_review": [{"id": 1, "page": 1}, {"id": 2, "page": 2}]},
                                "pages": {"1": {"route": "B", "vision": {"status": "pending"}, "page_image": "p1.jpg"},
                                          "2": {"route": "A"}}}, ensure_ascii=False), encoding="utf-8")
    fr = d / "frag"
    fr.mkdir()
    (fr / "p1.md").write_text("```markdown\n# 大標\n\n## 小標\n\n- 甲鋭 45,5%\n\n頁碼：1　1\n```\n", encoding="utf-8")
    assert splice(twin, side, fr) == 0
    t = twin.read_text(encoding="utf-8")
    assert "### 大標\n\n#### 小標\n\n- 甲鋭 45,5%\n\n頁碼：1\n" in t and "舊 OCR 行" not in t, t
    assert "<!-- Page 1 type=image src=B -->\n\n## 第 1 頁\n\n![第 1 頁](<a/p1.jpg>)\n\n### 大標" in t, t
    assert "ocr_review_count: 1" in t and "<!-- Page 2 type=text src=A -->\n\n## 第 2 頁\n\n文字層" in t, t
    s = json.loads(side.read_text(encoding="utf-8"))
    v = s["pages"]["1"]["vision"]
    assert v["status"] == "done" and v["replaced_body"].startswith("舊 OCR 行") and len(s["hybrid"]["ocr_review"]) == 1
    assert dedupe_pn("12　12") == "12" and dedupe_pn("12 13") == "12　13"
    # i07：<img> 頁圖、可標圖片清單（1 張）⇒ 圖片一留＋插裁圖；圖片二不在清單 ⇒ 去標籤；p18 型清單後標籤補空行
    t2 = d / "t2.md"
    t2.write_text('<!-- Page 3 type=hybrid src=B -->\n\n## 第 3 頁\n\n<img src="../res/a b/p3.jpg" alt="第 3 頁">\n\n'
                  "暫置\n", encoding="utf-8")
    s2 = d / "s2.json"
    s2.write_text(json.dumps({"pages": {"3": {"route": "B", "vision": {"status": "pending"}, "page_image": "p3.jpg",
                                              "pictures": [{"img": 1, "bbox": [10, 20, 300, 200], "path": "p3-10-20.jpg"}]}}}),
                  encoding="utf-8")
    (fr / "p3.md").write_text("### 標\n- 甲\n- 乙\n圖片一：GPU\n圖片二：\n- 丙\n- 丁\n頁碼：3\n", encoding="utf-8")
    assert splice(t2, s2, fr, pages={3}) == 0
    t = t2.read_text(encoding="utf-8")
    exp = ('<img src="../res/a b/p3.jpg" alt="第 3 頁">\n\n### 標\n\n- 甲\n- 乙\n\n'
           '<img src="../res/a b/p3-10-20.jpg" alt="圖片一">\n\n圖片一：GPU\n\n- 丙\n- 丁\n\n頁碼：3\n')
    assert exp in t and "圖片二" not in t, t
    v = json.loads(s2.read_text(encoding="utf-8"))["pages"]["3"]["vision"]
    assert v["fig_labels_kept"] == [1] and v["fig_labels_demoted"] == [2], v
    # i08：{furn} 取 sidecar skipped=logo_glyph 原字（去重）
    fs = {"pages": {"1": {"lines": [{"text": "di", "skipped": "logo_glyph"}, {"text": "LEO"}]},
                    "2": {"lines": [{"text": "di", "skipped": "logo_glyph"}, {"text": "moda", "skipped": "logo_glyph"}]}}}
    assert furn_text(fs) == "di／moda" and furn_text({"pages": {}}) == "無"
    print("twin_splice selftest OK")
    return 0


def main(argv):
    ap = cli.Parser(prog="twin_splice.py", description="VisionPass B-page splice into verbatim twin")
    ap.add_argument("twin", nargs="?")
    ap.add_argument("sidecar", nargs="?")
    ap.add_argument("--fragments")
    ap.add_argument("--pdf")
    ap.add_argument("--engine", default="sonnet-vision")
    ap.add_argument("--pages")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--image-dir")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    cli.add_out_args(ap)  # -o/--out＝--list 清單串流的落檔路徑（原子）；splice 就地改寫孿生／sidecar（JSON path＝孿生）
    a = ap.parse_args(argv)
    if a.selftest:
        return _selftest()
    if not (a.twin and a.sidecar):
        ap.error("需要 twin.md 與 sidecar.json")
    if not a.list and not a.fragments:
        ap.error("需要 --fragments DIR（或 --list）")
    if a.list and (rc := cli.need_out(a)) is not None:
        return rc
    if (rc := cli.precheck(a, a.twin, a.sidecar, out=True)) is not None:
        return rc
    # NoAiPaths：VisionPass 入口閘（--list 會吐頁圖路徑給模型看、--fragments 換入模型輸出）；孿生 frontmatter 或路徑命中 ⇒ 拒絕
    hit = [(p, w) for p in (a.twin, a.pdf, a.sidecar) if p for w in [sensitivity.is_no_ai(p)[1]] if w]
    if sensitivity.fm_no_ai(a.twin) or hit:
        why = hit[0][1] if hit else "孿生 frontmatter sensitivity: no-ai"
        return cli.fail(cli.BLOCKED, f"敏感：零 AI〔{why}〕——VisionPass 拒絕（履歷類文件不經 AI）；本機 L0＋L1 暫置正文即最終")
    if a.list:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf if a.out else sys.stdout):
            rc = list_pending(a.twin, a.sidecar, a.image_dir)
        if a.out:
            cli.atomic_write(a.out, buf.getvalue())
        return cli.emit(rc, path=a.out)
    pages = {int(x) for x in a.pages.split(",")} if a.pages else None
    rc = splice(a.twin, a.sidecar, a.fragments, a.pdf, a.engine, pages, a.dry_run)
    return cli.emit(cli.USAGE if rc == 1 else rc, path=a.twin, dry_run=a.dry_run)  # splice 的 1＝缺片段／錨點不符（輸入問題）


if __name__ == "__main__":
    sys.exit(cli.run(main))
