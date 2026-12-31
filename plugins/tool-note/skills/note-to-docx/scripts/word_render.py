#!/usr/bin/env python3
"""Word 實機轉 PDF（驗收渲染標準）＋自動檢查。Word 實機為準，LibreOffice 僅為後備。

用法：word_render.py <docx>... [--outdir DIR] [--check] [--dpi 60] [--lo] [--update-fields]
  - --update-fields：以 Word COM 更新所有欄位（TOC／圖目錄／表目錄／SEQ／PAGE）並原檔存回（word_update_fields.ps1），
    之後掃描「找不到目錄項目」殘留；Word 不可用 → 在 settings.xml 設 w:updateFields（開檔時提示更新）並警告。
  - WSL 下以 powershell.exe 呼叫 word_render.ps1（Word COM ExportAsFixedFormat），docx 先複製到 Windows Temp。
  - Word 不可用（或 --lo）→ 退回 soffice，並印 [warn] LibreOffice 後備：版面不代表 Word（頁尾、圖片、表格分頁可能不同）。
  - --check：對 PDF 做自動檢查（見 check_pdf）；有問題 exit 1。
  - 輸出 PDF 與 <name>.pages.txt 同置 outdir（預設 docx 同目錄下 .word_render/）。
"""
import argparse, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _ps(args, timeout=60):
    """呼叫 powershell.exe；輸出以 bytes 取回再寬鬆解碼（Windows 主控台可能是 cp950）。"""
    r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass"] + args, capture_output=True, timeout=timeout)
    return r.returncode, r.stdout.decode("utf-8", "replace").replace("\r", ""), r.stderr.decode("utf-8", "replace")


def _win(p):
    return subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True, check=True).stdout.strip()


def _wsl(p):
    return subprocess.run(["wslpath", "-u", p], capture_output=True, text=True, check=True).stdout.strip()


def word_available():
    if not shutil.which("powershell.exe"):
        return False
    _, out, _ = _ps(["-Command", "if (Test-Path 'HKLM:\\SOFTWARE\\Classes\\Word.Application') {'yes'}"])
    return "yes" in out


def render_word(docxs, outdir):
    """回傳 {docx: (pdf_path, pages)}。"""
    tmp_win = _ps(["-Command", "[IO.Path]::GetTempPath()"])[1].strip()
    tmp = Path(_wsl(tmp_win)) / "kc_word_render"
    tmp.mkdir(parents=True, exist_ok=True)
    ps1 = tmp / "word_render.ps1"
    shutil.copy(HERE / "word_render.ps1", ps1)
    lines, jobs = [], {}
    for i, d in enumerate(docxs):
        d = Path(d).resolve()
        win_in, win_out = tmp / f"{i}.docx", tmp / f"{i}.pdf"
        shutil.copy(d, win_in)
        if win_out.exists():
            win_out.unlink()
        lines.append(f"{_win(win_in)}\t{_win(win_out)}")
        jobs[i] = (d, win_out)
    lst = tmp / "list.txt"
    lst.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
    _, out, err = _ps(["-File", _win(ps1), _win(lst)], timeout=300 + 120 * len(docxs))
    res = {}
    for ln in out.splitlines():
        print("[word]", ln, file=sys.stderr)
    for i, (d, win_out) in jobs.items():
        if not win_out.exists():
            raise RuntimeError(f"Word 匯出失敗：{d.name}\n{out}\n{err}")
        pdf = Path(outdir) / (d.stem + ".pdf")
        shutil.copy(win_out, pdf)
        res[d] = (pdf, pdf_pages(pdf))
    return res


TOC_NOT_FOUND = ("找不到目錄項目", "No table of contents entries found", "沒有找到圖表目錄項目", "找不到圖表項目")


def docx_text(path):
    import zipfile
    x = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8")
    return "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", x))


def set_update_fields_flag(docx):
    """Word 不可用時的後備：settings.xml 加 w:updateFields（Word 開檔會提示更新欄位）。"""
    import zipfile
    tmp = Path(str(docx) + ".tmp")
    with zipfile.ZipFile(docx) as zi, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        for it in zi.infolist():
            data = zi.read(it.filename)
            if it.filename == "word/settings.xml":
                t = data.decode("utf-8")
                if "w:updateFields" not in t:
                    t = re.sub(r"(<w:settings\b[^>]*>)", r'\1<w:updateFields w:val="true"/>', t, count=1)
                data = t.encode("utf-8")
            zo.writestr(it, data)
    tmp.replace(docx)


def update_fields(docxs):
    """Word COM 更新全部欄位並存回。回傳 {docx: 'word'|'flag'}；Word 不可用時退為 updateFields 旗標。"""
    docxs = [Path(d).resolve() for d in docxs]
    if not word_available():
        print("[warn] Word 不可用：僅設 w:updateFields（開檔時 Word 會提示更新欄位），目錄／頁碼未預先更新。", file=sys.stderr)
        for d in docxs:
            set_update_fields_flag(d)
        return {d: "flag" for d in docxs}
    tmp_win = _ps(["-Command", "[IO.Path]::GetTempPath()"])[1].strip()
    tmp = Path(_wsl(tmp_win)) / "kc_word_render"
    tmp.mkdir(parents=True, exist_ok=True)
    ps1 = tmp / "word_update_fields.ps1"
    shutil.copy(HERE / "word_update_fields.ps1", ps1)
    jobs = []
    for i, d in enumerate(docxs):
        w_in = tmp / f"u{i}.docx"
        shutil.copy(d, w_in)
        jobs.append((d, w_in))
    lst = tmp / "ulist.txt"
    lst.write_text("\n".join(_win(j[1]) for j in jobs) + "\n", encoding="utf-8-sig")
    _, out, err = _ps(["-File", _win(ps1), _win(lst)], timeout=300 + 180 * len(docxs))
    for ln in out.splitlines():
        print("[word-update]", ln, file=sys.stderr)
    res = {}
    for d, w_in in jobs:
        shutil.copy(w_in, d)
        res[d] = "word"
        txt = docx_text(d)
        for pat in TOC_NOT_FOUND:
            if pat in txt:
                print(f"[check] {d.name}: 更新後仍含「{pat}」", file=sys.stderr)
                res[d] = "word-toc-missing"
    if "error=" in out:
        raise RuntimeError("Word 更新欄位失敗：" + out)
    return res


def render_lo(docxs, outdir):
    res = {}
    for d in docxs:
        d = Path(d).resolve()
        subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(outdir), str(d)],
                       capture_output=True, check=True, timeout=300)
        pdf = Path(outdir) / (d.stem + ".pdf")
        res[d] = (pdf, pdf_pages(pdf))
    return res


def pdf_pages(pdf):
    import fitz
    return len(fitz.open(str(pdf)))


# ---------------- 自動檢查 ----------------
def docx_template(docx):
    import zipfile
    try:
        z = zipfile.ZipFile(docx)
        m = re.search(r'name="template"[^>]*>\s*<vt:lpwstr>([^<]*)<', z.read("docProps/custom.xml").decode("utf-8", "replace"))
        return m.group(1) if m else "default"
    except Exception:
        return "default"


def check_pdf(pdf, template="default"):
    """回傳問題清單（空＝通過）。檢查：
    (1) 圖片可見：每個嵌入圖的 bbox 須落在頁面內（Word 把圖推出頁面上緣時 bbox 為負）。
    (2) 孤頭表頭：頁面最後一個表格內容只有一列（表頭）且下頁開頭重複同一表頭。
    (3) 近空白頁：除末頁外，頁面文字 <5 字元且無圖。
    (4) 頁尾：每頁頁尾區含「第 … 頁／共 … 頁」。
    template=checkpoint：頁尾為置中純數字；封面＋前置節無頁碼，正文節頁碼自 1 起連續遞增（首頁＝封面須無頁碼）。"""
    import fitz
    issues = []
    doc = fitz.open(str(pdf))
    n = len(doc)
    cp_nums = []
    for pg in doc:
        H, W = pg.rect.height, pg.rect.width
        for im in pg.get_image_info():
            x0, y0, x1, y1 = im["bbox"]
            if y0 < -2 or x0 < -2 or y1 > H + 2 or x1 > W + 2:
                issues.append(f"p{pg.number + 1} 圖片 bbox 超出頁面（{[round(v) for v in im['bbox']]}）→ Word 不可見")
        txt = pg.get_text().strip()
        if pg.number < n - 1 and len(txt) < 5 and not pg.get_image_info():
            issues.append(f"p{pg.number + 1} 近空白頁")
        words = [w for w in pg.get_text("words") if w[1] > H - 66]
        ftxt = re.sub(r"\s+", "", "".join(w[4] for w in sorted(words, key=lambda w: (round(w[1]), w[0]))))
        if template == "checkpoint":
            cp_nums.append(int(ftxt) if re.fullmatch(r"\d{1,4}", ftxt) else None)
            if ftxt and not re.fullmatch(r"\d{1,4}", ftxt):
                issues.append(f"p{pg.number + 1} 頁尾內容異常：「{ftxt[:20]}」")
        elif not re.search(r"第\d+頁／共\d+頁", ftxt):
            issues.append(f"p{pg.number + 1} 頁尾缺「第 X 頁／共 Y 頁」")
        elif len({round(w[1] / 3) for w in words}) > 2:  # 頁尾行數 >2＝欄寬壞、頁碼逐字換行
            issues.append(f"p{pg.number + 1} 頁尾多行（頁碼逐字換行？欄寬壞）")
    if template == "checkpoint":
        first = next((i for i, v in enumerate(cp_nums) if v is not None), None)
        if first is None:
            issues.append("全文件無頁碼（正文節應有）")
        else:
            if first == 0:
                issues.append("封面（p1）不應有頁碼")
            exp = list(range(1, n - first + 1))
            if cp_nums[first:] != exp:
                issues.append(f"正文頁碼應自 1 起連續遞增，實得 {cp_nums[first:]}")
    # 孤頭表頭：以 find_tables 取各頁最後一表
    try:
        prev_last = None
        for pg in doc:
            tabs = pg.find_tables().tables
            if prev_last is not None and tabs:
                first = tabs[0]
                fr = first.extract()
                if fr and prev_last["rows"] == 1 and fr[0] == prev_last["row0"] and len(fr) > 1:
                    issues.append(f"p{pg.number} 表格孤頭：頁底只有表頭列「{'／'.join((c or '').strip() for c in prev_last['row0'])[:40]}」，下頁 p{pg.number + 1} 重複表頭")
            prev_last = None
            if tabs:
                last = max(tabs, key=lambda t: t.bbox[3])
                ex = last.extract()
                # 表格需貼近頁底（距 bottom margin 內）才算「頁底最後一表」
                if ex and last.bbox[3] > pg.rect.height - 110:
                    prev_last = {"rows": len(ex), "row0": ex[0]}
    except Exception as e:  # PyMuPDF 版本不支援 find_tables 時略過
        print(f"[warn] 表格孤頭檢查略過：{e}", file=sys.stderr)
    return issues


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("docx", nargs="+")
    ap.add_argument("--outdir")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--update-fields", action="store_true", help="Word 更新全部欄位（目錄／頁碼／SEQ）並存回原檔")
    ap.add_argument("--lo", action="store_true", help="強制使用 LibreOffice（後備）")
    ap.add_argument("--dpi", type=int, default=0, help=">0 時另以 pdftoppm 輸出 PNG（<name>-NN.png）")
    a = ap.parse_args()
    docxs = [Path(x).resolve() for x in a.docx]
    if a.update_fields:
        r = update_fields(docxs)
        for d, how in r.items():
            print(f"update-fields\t{how}\t{d}")
        if not (a.check or a.dpi):
            sys.exit(1 if any(v == "word-toc-missing" for v in r.values()) else 0)
    outdir = Path(a.outdir) if a.outdir else docxs[0].parent / ".word_render"
    outdir.mkdir(parents=True, exist_ok=True)
    engine = "word"
    if a.lo or not word_available():
        print("[warn] LibreOffice 後備：版面不代表 Word 實機（頁尾／圖片／表格分頁可能不同），不得據此宣稱通過。", file=sys.stderr)
        engine, res = "libreoffice", render_lo(docxs, outdir)
    else:
        res = render_word(docxs, outdir)
    bad = 0
    for d, (pdf, pages) in res.items():
        print(f"{engine}\t{pages}頁\t{pdf}")
        if a.dpi:
            subprocess.run(["pdftoppm", "-png", "-r", str(a.dpi), str(pdf), str(pdf.with_suffix(""))], check=True)
        if a.check:
            iss = check_pdf(pdf, docx_template(d))
            for s in iss:
                print(f"[check] {d.name}: {s}")
            bad += len(iss)
            if not iss:
                print(f"[check] {d.name}: OK")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
