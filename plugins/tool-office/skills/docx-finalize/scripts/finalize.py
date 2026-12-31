#!/usr/bin/env python3
"""docx-finalize：_v{n}.docx → _final.docx（去標記）＋ 責任底色 ＋ md 回寫（預設 dry-run，--apply 才覆寫）。
命名（OutputNameLaw）：{stem}_v{n}.docx → {stem}_final.docx；{stem}（講義版）_v{n}.docx → {stem}（講義版）_final.docx（stem 無 CJK 為 {stem} (handout)_…；變體隨來源）。
舊式 _pro_v{n}／_pro_final 僅唯讀相容（解析為 handout，不再產生）。
md／stem 輸入：取同 stem 全變體最大 n 的那一檔，其變體決定 final 檔名。

用法：
  finalize.py <v{n}.docx|md|stem> [--no-resp-colors] [--force] [--no-writeback] [--md PATH] [--allow-attention] [--no-pdf]
  FinalFollowLaw：既有 final 的 finalized_from 比來源舊（v{m}<v{n}）→ 直接覆蓋（final 隨最新版號變化，不備份、免 --force）；同版或更新才需 --force。
  FinalPdfLaw：產出後以 Word 更新目錄／頁碼欄位並同步轉 {final}.pdf 覆蓋（--no-pdf 關閉；Word 不可用→LibreOffice 後備並警告）。
  finalize.py <同上> --apply          # 讀已審閱的候選檔覆寫 md（先備份 .bak）；須先跑過上一行並看過 diff
  finalize.py <v{n}.docx|final.docx> --derive 標籤 [--from-md] [--audience AUD] [--no-resp-colors]
                                     # 衍生輸出（版本鏈外）：{來源檔名}（標籤）.docx；不回寫 md、不動版本鏈
exit：0 成功｜2 防呆中止｜3 --apply 前置不符（未 dry-run／md 已變動）｜6 仍有未處理的注意標記（紫底 DocxAttention／DocxAttentionPara；--allow-attention 才放行並保留）｜1 其他錯誤
"""
import argparse
import datetime
import difflib
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REVISE_SCRIPTS = HERE.parent.parent / "docx-revise" / "scripts"
if not REVISE_SCRIPTS.exists():
    sys.exit(f"找不到共用函式庫目錄：{REVISE_SCRIPTS}（docx-finalize 依賴同 plugin 的 docx-revise）")
sys.path.insert(0, str(REVISE_SCRIPTS))
from docx import Document  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402

from revise_lib import (accept_marks, ds, OpError, final_name, find_matches, find_versions, isolate, list_versions, mk_shd, now_iso,  # noqa: E402
                        p_runs, parse_final_name, parse_version_name, read_props, rpr_put, run_has_content, run_kind,
                        set_props, unbox_paragraph, unmark_run, version_conflicts, p_box_kind)

import ntd_locate  # noqa: E402
sys.path.insert(0, str(ntd_locate.locate_scripts()))
mirror_lib = ntd_locate.load_mirror()  # resources-mirror（tool-dev）
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "drive-upload" / "scripts"))  # 同包 skill drive-upload
try:
    import drive_upload  # noqa: E402  DriveUploadLaw：定稿後雲端交付（個人自動上傳／工作只提醒；SSOT＝drive-upload skill）
except ImportError:  # 未裝 drive-upload → 略過，不擋定稿
    drive_upload = None

RESP = {"〔中台〕": "FFFF00", "〔甲廠〕": "00FF00"}  # 〔雙方〕不上色


def die(code, msg):
    print(msg, file=sys.stderr)
    sys.exit(code)


# ---------- 輸入解析與防呆 ----------
def resolve(arg: str):
    """回傳 (md_or_None, n, v_docx, nvers)。"""
    p = Path(arg)
    if p.suffix.lower() == ".docx":
        if not p.exists():
            die(2, f"中止：路徑不存在：{p}")
        if parse_final_name(p.name):
            die(2, f"中止：{p.name} 已是定稿（_final），不可再 finalize。\n下一步：要重做定稿請指定來源 _v{{n}}.docx（含（講義版）_v{{n}}）並加 --force。")
        pv = parse_version_name(p.name)
        if not pv:
            die(2, f"中止：檔名不符 `{{stem}}_v{{n}}.docx`／`{{stem}}（講義版）_v{{n}}.docx`：{p.name}\n下一步：finalize 只接受 docx-revise／note-to-docx 產出的版本檔；請先 /docx-revise 產生版本。")
        stem, variant, n = pv
        vs = list_versions(p.parent, stem)
        bad = version_conflicts(vs)
        if bad:
            die(2, f"中止：同一版號同時存在兩種變體（n={bad}）：" + ", ".join(f.name for _, _, f in vs) + "\n下一步：人工確認版本鏈後重跑。")
        if max(k for k, _, _ in vs) > n:
            print(f"[注意] {p.name} 不是最新版本（最新 v{max(k for k, _, _ in vs)}）。", file=sys.stderr)
        return None, n, p.resolve(), len(vs)
    # md 或 stem
    md = p if p.suffix.lower() == ".md" else None
    if md is None:
        for cand in (p.with_suffix(".md"), Path(str(p) + ".md")):
            if cand.exists():
                md = cand
                break
    if md is None or not md.exists():
        die(2, f"中止：路徑不存在或不是 md／_v{{n}}.docx／stem：{arg}\n下一步：提供 _v{{n}}.docx（含（講義版）_v{{n}}），或對應的 md 路徑。")
    vs = find_versions(md)
    if not vs:
        die(2, "中止：尚無版本 docx，請先 /docx-revise 產生 v1。")
    bad = version_conflicts(vs)
    if bad:
        die(2, f"中止：同一版號同時存在兩種變體（n={bad}）：" + ", ".join(f.name for _, _, f in vs) + "\n下一步：人工確認版本鏈後重跑。")
    n, variant, path = vs[-1]
    return md.resolve(), n, path.resolve(), len(vs)


# ---------- Clean ----------
def clean(doc):
    """移除 Deleted、清除 Prev/New 標記（步驟 1–4 為 revise_lib.accept_marks 共用）＋TableTailLaw。回傳統計。"""
    body = doc.element.body
    st = accept_marks(doc)
    # 5. TableTailLaw：刪除後以表格收尾 → 補極小段落（Word 表後必有段落，正常高度會被推到新頁成空白頁）
    blocks = [e for e in body if e.tag in (qn("w:p"), qn("w:tbl"))]
    if blocks and blocks[-1].tag == qn("w:tbl"):
        p = OxmlElement("w:p")
        blocks[-1].addnext(p)
        blocks.append(p)
        st["tail_para_added"] = 1
    if len(blocks) > 1 and blocks[-2].tag == qn("w:tbl") and not "".join(blocks[-1].itertext()).strip() \
            and blocks[-1].find(qn("w:pPr") + "/" + qn("w:sectPr")) is None:
        shrink_paragraph(blocks[-1])
    return st


def shrink_paragraph(p):
    """表後空段落縮到 1pt 行高、0 段距，避免溢出成空白頁。"""
    ppr = p.find(qn("w:pPr"))
    if ppr is None:
        ppr = OxmlElement("w:pPr"); p.insert(0, ppr)
    for o in list(ppr):  # 空段落只留 pStyle，其餘重建以守 pPr 子元素順序
        if o.tag != qn("w:pStyle"):
            ppr.remove(o)
    sp = OxmlElement("w:spacing")
    for k, v in (("w:before", "0"), ("w:after", "0"), ("w:line", "20"), ("w:lineRule", "exact")):
        sp.set(qn(k), v)
    ppr.append(sp)
    rpr = OxmlElement("w:rPr")
    for tag in ("w:sz", "w:szCs"):
        e = OxmlElement(tag); e.set(qn("w:val"), "2"); rpr.append(e)
    ppr.append(rpr)


def resp_colors(doc):
    """〔中台〕上黃、〔甲廠〕上綠（標籤本身，含括號；跨 run 會先切割）；〔雙方〕不上色。"""
    cnt = {k: 0 for k in RESP}
    for label, fill in RESP.items():
        # 同一段落可能多處／同 run 多處：由後往前處理，前面的偏移不受切割影響
        ms = find_matches(doc, label)
        by_p = {}
        for m in ms:
            by_p.setdefault(id(m.p), []).append(m)
        for lst in by_p.values():
            for m in sorted(lst, key=lambda x: x.start, reverse=True):
                for r in isolate(m):
                    rpr = r.find(qn("w:rPr"))
                    if rpr is None:
                        rpr = OxmlElement("w:rPr"); r.insert(0, rpr)
                    rpr_put(rpr, mk_shd(fill))
                cnt[label] += 1
    return cnt


# ---------- 回寫 md ----------
FM_RE = re.compile(r"\A(---\s*\n.*?\n---\s*(?:\n|\Z))", re.S)


def sha(b: bytes):
    return hashlib.sha256(b).hexdigest()


def find_md(vdoc: Path, props, md_arg):
    if md_arg:
        return Path(md_arg).resolve()
    rel = props.get("source_md_rel_docx")
    if rel and (vdoc.parent / rel).resolve().exists():
        return (vdoc.parent / rel).resolve()
    sm = props.get("source_md")
    if sm:
        for d in [vdoc.parent, *vdoc.parents]:
            if (d / ".ai-core").exists() or (d / ".git").exists():
                if (d / sm).exists():
                    return (d / sm).resolve()
    return None


def build_candidate(final_docx: Path, md: Path):
    raw = md.read_text(encoding="utf-8")
    fm = FM_RE.match(raw)
    fm_text = fm.group(1) if fm else ""
    if fm_text:
        today = datetime.date.today().isoformat()
        if re.search(r"^updated:.*$", fm_text, re.M):
            fm_text = re.sub(r"^updated:.*$", f"updated: {today}", fm_text, count=1, flags=re.M)
        else:
            fm_text = re.sub(r"\n---\s*(\n|\Z)$", f"\nupdated: {today}\n---\n", fm_text)
    r = subprocess.run(["pandoc", str(final_docx), "-f", "docx", "-t", "gfm", "--wrap=none"],
                       capture_output=True, text=True)
    if r.returncode:
        die(1, "pandoc docx→gfm 失敗：" + r.stderr)
    body = r.stdout.strip("\n") + "\n"
    return fm_text + ("\n" if fm_text else "") + body, raw, bool(re.search(r"!\[[^\]]*\]\([^)]*\)", body))


def writeback(final_docx: Path, md: Path, props, apply: bool):
    cand_path = final_docx.with_name(final_docx.stem + ".md.candidate")
    meta_path = final_docx.with_name(final_docx.stem + ".md.candidate.json")
    raw_bytes = md.read_bytes()
    md_sha = sha(raw_bytes)
    rec = props.get("source_md_sha256")
    if rec and rec != md_sha:
        print(f"[警告] SourceCheck：md 現在的 sha256（{md_sha[:8]}）≠ v1 記錄（{rec[:8]}）。"
              "v1 之後 md 被改過，回寫將蓋掉那些改動；請看 diff 確認。", file=sys.stderr)
    elif not rec:
        print("[警告] docx 無 source_md_sha256 記錄，無法 SourceCheck。", file=sys.stderr)
    if apply:
        if not cand_path.exists() or not meta_path.exists():
            die(3, "中止 --apply：找不到已審閱的候選檔。須先執行不帶 --apply 的 dry-run，並讓使用者看過 diff。")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("md_sha256") != md_sha or Path(meta.get("md")) != md:
            die(3, "中止 --apply：md 自候選檔產生後已被改動（或目標不同）。請重跑 dry-run 並重新審閱 diff。")
        bak = md.with_name(md.name + ".bak")
        if bak.exists():
            bak = md.with_name(md.name + f".bak.{datetime.datetime.now():%y%m%d%H%M%S}")
        bak.write_bytes(raw_bytes)
        md.write_text(cand_path.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"[apply] 已覆寫 {md}\n        備份：{bak}")
        return
    cand, raw, has_img = build_candidate(final_docx, md)
    cand_path.write_text(cand, encoding="utf-8")
    meta_path.write_text(json.dumps({"md": str(md), "md_sha256": md_sha, "final": str(final_docx),
                                     "generated_at": now_iso()}, ensure_ascii=False, indent=1), encoding="utf-8")
    diff = "".join(difflib.unified_diff(raw.splitlines(True), cand.splitlines(True),
                                         fromfile=f"{md.name} (現行)", tofile=f"{md.name} (候選)", n=2))
    diff_path = final_docx.with_name(final_docx.stem + ".md.diff")
    diff_path.write_text(diff, encoding="utf-8")
    print(f"[dry-run] md 候選檔：{cand_path}\n          diff：{diff_path}（{len(diff.splitlines())} 行）")
    if has_img:
        print("[風險] 候選 md 含圖片連結（docx 內嵌圖在回寫後不會自動還原成原路徑／mermaid 原始碼）；請在 diff 逐項確認。")
    print("[Gate] 請讓使用者看過 diff；確認後才可加 --apply 覆寫 md。\n")
    print(diff if diff else "（無差異）")


# ---------- 衍生輸出（DeriveLaw：版本鏈外的對外副本） ----------
def derive(src: Path, a):
    """src＝_v{n}.docx 或 _final.docx。預設：Clean(src)＋責任底色；--from-md／--audience：由來源 md 重轉（受眾版）＋責任底色。"""
    label = a.derive.strip()
    if not label or re.search(r"[（）()/\\]", label):
        die(2, f"中止：--derive 標籤不可空白或含括號／斜線：{label!r}")
    if not src.exists():
        die(2, f"中止：路徑不存在：{src}")
    if not (parse_version_name(src.name) or parse_final_name(src.name)):
        die(2, f"中止：--derive 來源須為 `_v{{n}}.docx` 或 `_final.docx`：{src.name}")
    out = src.with_name(ds.derived_name(src.name, label))
    if out.exists() and not a.force:
        die(2, f"中止：{out.name} 已存在。覆寫須加 --force。")
    src_doc = Document(str(src))
    props = read_props(src_doc)
    if a.from_md or a.audience:
        md = find_md(src, props, a.md)
        if not md or not md.exists():
            die(2, "中止：找不到來源 md；請以 --md 指定。")
        sys.path.insert(0, str(ntd_locate.locate_scripts()))
        import md_to_docx  # noqa: E402
        md_to_docx.convert(md, out, template=ds.file_variant(src), stamp_out=out,
                           version=props.get("version", ""), verbose=True, audience=a.audience)
        doc = Document(str(out))
        how = f"由 md 重轉（{md.name}{'，受眾 ' + a.audience if a.audience else ''}）"
    else:
        doc = src_doc
        st = clean(doc)
        how = f"去標記（刪除 run {st['runs_removed']}／段 {st['paras_removed']}／列 {st['rows_removed']}；還原 {st['marks_cleared']} run）"
    attn = ds.attention_items(doc)
    if attn and not a.allow_attention:
        for i, (kind, txt) in enumerate(attn, 1):
            print(f"  {i}. [{'整段' if kind == 'para' else '字元'}] {txt[:70]}", file=sys.stderr)
        if out.exists() and (a.from_md or a.audience):
            out.unlink()
        die(6, f"中止：殘留注意標記 {len(attn)} 處（紫底）；處理後重跑，或加 --allow-attention。")
    rc = resp_colors(doc) if a.resp else None
    set_props(doc, {"derived_from": src.name, "derived_label": label, "derived_at": now_iso(),
                    **({"audience": a.audience} if a.audience else {})})
    doc.save(str(out))
    print(f"OK {out}\n  來源 {src.name}（保留不動）；{how}")
    print("  責任底色：" + (f"〔中台〕黃 {rc['〔中台〕']} 處、〔甲廠〕綠 {rc['〔甲廠〕']} 處" if rc else "關閉"))
    mirror_lib.mirror(out, a.mirror)


def _final_from(final: Path):
    """既有 final 的 finalized_from 版號（v{m}→m）；讀不到回 None。"""
    try:
        v = read_props(Document(str(final))).get("finalized_from", "")
    except Exception:
        return None
    m = re.fullmatch(r"v(\d+)", str(v).strip())
    return int(m.group(1)) if m else None


def final_pdf(final: Path):
    """FinalPdfLaw：Word 更新目錄（Clean 不會刷新 TOC 快取，舊目錄項會殘留刪除線／黃底）＋轉 PDF 同置 final 旁。"""
    wr = ntd_locate.locate_scripts() / "word_render.py"
    outdir = final.parent / ".word_render"
    u = subprocess.run([sys.executable, str(wr), "--update-fields", str(final)], capture_output=True, text=True)
    if u.returncode != 0:
        print(f"[警告] FinalPdfLaw：Word 更新目錄失敗（{(u.stderr or u.stdout).strip()[-200:]}）；仍轉 PDF", file=sys.stderr)
    r = subprocess.run([sys.executable, str(wr), "--outdir", str(outdir), str(final)], capture_output=True, text=True)
    pdf = outdir / (final.stem + ".pdf")
    if r.returncode != 0 or not pdf.exists():
        print(f"[警告] FinalPdfLaw：Word 更新欄位／轉 PDF 失敗，未產 PDF（{(r.stderr or r.stdout).strip()[-300:]}）", file=sys.stderr)
        return
    dst = final.with_suffix(".pdf")
    pdf.replace(dst)
    for f in outdir.glob(final.stem + ".*"):
        f.unlink()
    try:
        outdir.rmdir()
    except OSError:
        pass
    print(f"  PDF：{dst}（目錄／頁碼已由 Word 更新）")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target")
    ap.add_argument("--resp-colors", dest="resp", action="store_true", default=True)
    ap.add_argument("--no-resp-colors", dest="resp", action="store_false")
    ap.add_argument("--no-writeback", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--md")
    ap.add_argument("--allow-attention", action="store_true",
                    help="放行殘留的注意標記（紫底）：警示並保留於 final；預設有殘留即 exit 6、不產 final")
    ap.add_argument("--derive", metavar="標籤", help="衍生輸出（版本鏈外）：{來源檔名}（標籤）.docx，如 審閱版／乾淨版；不回寫 md")
    ap.add_argument("--from-md", action="store_true", help="--derive：由來源 md 重轉（而非清 v{n} 標記）")
    ap.add_argument("--audience", metavar="AUD", help="--derive：受眾版（套用 md 的 hide/only 受眾標記；隱含 --from-md）")
    ap.add_argument("--no-pdf", action="store_true", help="不以 Word 更新欄位、不產同名 PDF（FinalPdfLaw 預設開）")
    mirror_lib.add_arg(ap)
    a = ap.parse_args()
    if a.derive:
        if a.apply:
            die(2, "中止：--derive 與 --apply 互斥（衍生輸出不回寫 md）。")
        derive(Path(a.target).resolve(), a)
        return
    if a.from_md or a.audience:
        die(2, "中止：--from-md／--audience 只能與 --derive 併用。")

    md_in, n, vdoc, nvers = resolve(a.target)
    stem, variant, _n = parse_version_name(vdoc.name)
    final = vdoc.with_name(final_name(stem, variant))
    other_final = vdoc.with_name(final_name(stem, "default" if variant == "handout" else "handout"))
    if other_final.exists():
        print(f"[注意] 同 stem 另一變體的定稿 {other_final.name} 已存在；本次只產 {final.name}。", file=sys.stderr)
    vdoc_obj = Document(str(vdoc))
    props = read_props(vdoc_obj)

    if a.apply:
        if a.no_writeback:
            die(2, "中止：--apply 與 --no-writeback 互斥。")
        if not final.exists():
            die(3, f"中止 --apply：{final.name} 不存在，請先 dry-run。")
        md = md_in or find_md(vdoc, props, a.md)
        if not md or not md.exists():
            die(2, "中止：找不到來源 md；請以 --md 指定。")
        writeback(final, md, props, True)
        return

    if final.exists() and not a.force:
        m = _final_from(final)
        if m is None or m >= n:
            die(2, f"中止：{final.name} 已存在（finalized_from=v{m if m is not None else '?'}，來源 v{n}）。覆寫須加 --force（或先移走）。")
        print(f"[FinalFollowLaw] 既有 {final.name} 來自 v{m} ＜ v{n}：直接覆蓋（final 隨最新版號）。", file=sys.stderr)
    if nvers == 1 and n == 1 and "revised_from" not in props:
        print("[提示] 只有 v1 且從未 revise：直接 final 等於無修訂（沒有標記可去除，只會套責任底色並產生回寫候選）。", file=sys.stderr)

    st = clean(vdoc_obj)
    attn = ds.attention_items(vdoc_obj)  # Clean 之後（衍生樣式已還原為 DocxAttention／DocxAttentionPara）
    if attn:
        print(f"[注意標記] 殘留 {len(attn)} 處（紫底＝需使用者或他人注意／需替換填寫；定稿應全部處理完畢）：", file=sys.stderr)
        for i, (kind, txt) in enumerate(attn, 1):
            print(f"  {i}. [{'整段' if kind == 'para' else '字元'}] {txt[:70]}", file=sys.stderr)
        if not a.allow_attention:
            die(6, "中止：未產生 final。請處理後改 md／revise，或確認保留而加 --allow-attention（不會靜默移除）。")
        print("[警告] --allow-attention：紫底標記保留於 final。", file=sys.stderr)
    rc = resp_colors(vdoc_obj) if a.resp else None
    set_props(vdoc_obj, {"finalized_from": f"v{n}", "finalized_at": now_iso(), "version": "final"})
    vdoc_obj.save(str(final))
    print(f"OK {final}\n  來源 {vdoc.name}（保留不動）")
    if not a.no_pdf:
        final_pdf(final)
    mirror_lib.mirror(final, a.mirror)
    if drive_upload:
        drive_upload.deliver_files([final] + ([final.with_suffix('.pdf')] if final.with_suffix('.pdf').exists() else []), event="final")
    print(f"  清除：刪除列 {st['rows_removed']}／表 {st['tables_removed']}／段 {st['paras_removed']}／其餘 run {st['runs_removed']}；"
          f"標記還原 {st['marks_cleared']} run；圖片外框還原 {st.get('boxes_cleared', 0)} 段")
    if rc is not None:
        print(f"  責任底色：〔中台〕黃 {rc['〔中台〕']} 處、〔甲廠〕綠 {rc['〔甲廠〕']} 處（標籤本身；〔雙方〕不上色）")
    else:
        print("  責任底色：關閉（--no-resp-colors）")

    if a.no_writeback:
        print("  回寫 md：略過（--no-writeback）")
        return
    md = md_in or find_md(vdoc, props, a.md)
    if not md or not md.exists():
        print("[警告] 找不到來源 md，略過回寫（可用 --md 指定）。", file=sys.stderr)
        return
    writeback(final, md, props, False)


if __name__ == "__main__":
    main()
