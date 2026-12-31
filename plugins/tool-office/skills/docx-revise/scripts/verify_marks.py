#!/usr/bin/env python3
"""驗證 v{n} → v{n+1} 的所有差異都落在標記內。

用法：verify_marks.py <v{n}.docx> <v{n+1}.docx> [--accept-old]（--accept-old＝迭代式：舊檔先接受全部標記）
exit：0 通過｜1 有未標記差異／標記不一致｜2 其他錯誤

方法（逐段、逐字）：
  1. 取 v{n+1} 扣掉本輪 DocxRevNew 內容後的全文（含 DocxRevDeleted 文字），須與 v{n} 全文逐段相同；
     否則即「未標記差異」（例如使用者在 Word 直接手改）。
  2. 逐字標記狀態只能依規則遷移：無標記→無標記或刪除；New/Prev→Prev 或刪除；Deleted→Deleted。
  3. 本輪 New run 不得為空文字。
  4. 圖片同理：v{n+1} 扣掉本輪 New 圖後的圖片序列（內容雜湊）須等於 v{n}，標記遷移規則同上（replace_image 的舊圖→Deleted）。
  等價於：接受標記後（移除 Deleted 文字、去樣式）v{n} 與 v{n+1} 的差異，全部由本輪 New 與本輪新增的 Deleted 解釋。
"""
import difflib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docx import Document  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402

from revise_lib import accept_marks, all_paragraphs, p_runs, run_has_content, run_kind, run_text, toc_paragraphs  # noqa: E402

A_BLIP = "{http://schemas.openxmlformats.org/drawingml/2006/main}blip"
R_EMBED = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"


def _para_model(p):
    """[(text, kind)]，kind∈None/Prev/New/Deleted。"""
    return [(run_text(r), run_kind(r)) for r in p_runs(p) if run_text(r)]


def _model(doc):
    toc = toc_paragraphs(doc)  # 目錄欄位結果不屬內容
    paras = [p for p in all_paragraphs(doc) if p not in toc]
    # 整列皆為本輪新增（insert_row）者，整列段落略過
    skip = set()
    for tr in doc.element.body.iter(qn("w:tr")):
        kinds = [k for p in tr.iter(qn("w:p")) if p not in toc for _, k in _para_model(p)]
        if kinds and "New" in kinds and all(k == "New" for k in kinds):
            skip.update(id(p) for p in tr.iter(qn("w:p")))
    out = []
    for p in paras:
        m = _para_model(p)
        ck = [run_kind(r) for r in p_runs(p) if run_has_content(r)]  # 含圖片 run（replace_image 的新圖段落無文字）
        if id(p) in skip:
            out.append((p, m, True))
        elif ck and "New" in ck and all(k == "New" for k in ck):
            out.append((p, m, True))  # 本輪整段新增
        else:
            out.append((p, m, False))
    return out


def _chars(m, rotate):
    res = []
    for t, k in m:
        if rotate and k == "New":
            k = "Prev"
        for ch in t:
            res.append((ch, k))
    return res


def verify(old_path, new_path, accept_old=False):
    """accept_old＝迭代式：舊檔先在記憶體內接受全部標記（Accept(v_n)）再建模；新檔不得出現 Prev。"""
    old = Document(str(old_path)); new = Document(str(new_path))
    issues, info = [], {"new_runs": 0, "new_paras": 0, "newly_deleted_chars": 0}
    if accept_old:
        accept_marks(old)
        if any(run_kind(r) == "Prev" for r in new.element.body.iter(qn("w:r"))):
            issues.append("迭代式新版不應出現 Prev（過去差異）標記")
    om = [(_chars(m, True), "".join(t for t, _ in m)) for _, m, _ in _model(old)]
    nm_all = _model(new)
    nm = []
    for p, m, is_new in nm_all:
        info["new_runs"] += sum(1 for _, k in m if k == "New")
        for t, k in m:
            if k == "New" and not t.strip():
                issues.append(f"本輪新增標記內容為空白：{locate_text(p)}")
        if is_new:
            info["new_paras"] += 1
            continue
        kept = [(t, k) for t, k in m if k != "New"]
        nm.append((_chars(kept, False), "".join(t for t, _ in kept), p))
    ot = [t for _, t in om]
    nt = [t for _, t, _ in nm]
    sm = difflib.SequenceMatcher(a=ot, b=nt, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for a, b in zip(range(i1, i2), range(j1, j2)):
                oc, nc = om[a][0], nm[b][0]
                for pos, ((c1, k1), (c2, k2)) in enumerate(zip(oc, nc)):
                    ok = (k1 is None and k2 in (None, "Deleted")) or (k1 == "Prev" and k2 in ("Prev", "Deleted")) \
                        or (k1 == "Deleted" and k2 == "Deleted")
                    if not ok:
                        issues.append(f"標記遷移異常（{k1}→{k2}）：「{nt[b][max(0, pos - 6):pos + 8]}」")
                        break
                info["newly_deleted_chars"] += sum(1 for (_, k1), (_, k2) in zip(oc, nc) if k1 != "Deleted" and k2 == "Deleted")
        else:
            for a in range(i1, i2):
                issues.append(f"v{{n}} 有、新版（扣除本輪新增）沒有或不同：「{ot[a][:60]}」" if tag != "insert" else "")
            for b in range(j1, j2):
                issues.append(f"新版有未標記的內容差異：「{nt[b][:60]}」" if tag != "delete" else "")
    issues = [x for x in issues if x]
    issues += _verify_images(old, new)
    from rebase_lib import check_boxes  # 圖片段落外框顏色須與內容標記一致（藍轉綠後仍一致）
    issues += check_boxes(new)
    return issues, info


def _images(doc, rotate):
    """內文圖片序列 [(sha1 前 12 碼, kind)]（依文件順序；kind 取所在 run 的標記）。"""
    import hashlib
    out = []
    for r in doc.element.body.iter(qn("w:r")):
        k = run_kind(r)
        if rotate and k == "New":
            k = "Prev"
        for b in r.iter(A_BLIP):
            part = doc.part.related_parts.get(b.get(R_EMBED))
            out.append((hashlib.sha1(part.blob).hexdigest()[:12] if part is not None else "?", k))
    return out


def _verify_images(old, new):
    """圖片比照文字：v{n+1} 扣掉本輪 New 圖＝v{n} 全部圖（Reject 視圖＝舊圖），標記遷移規則同文字；新圖須在本輪 New 內（Accept＝新圖）。"""
    oi = _images(old, True)
    ni = [x for x in _images(new, False) if x[1] != "New"]
    if [h for h, _ in oi] != [h for h, _ in ni]:
        return [f"圖片未標記差異：v{{n}} 有 {len(oi)} 張、新版（扣除本輪新增）{len(ni)} 張或內容不同（手動換圖請改用 replace_image）"]
    for i, ((_, k1), (_, k2)) in enumerate(zip(oi, ni), 1):
        ok = (k1 is None and k2 in (None, "Deleted")) or (k1 == "Prev" and k2 in ("Prev", "Deleted")) or (k1 == k2 == "Deleted")
        if not ok:
            return [f"圖片標記遷移異常（第 {i} 張，{k1}→{k2}）"]
    return []


def locate_text(p):
    return "".join(run_text(r) for r in p_runs(p))[:30]


def main():
    args = [x for x in sys.argv[1:] if x != "--accept-old"]
    if len(args) != 2:
        print(__doc__); sys.exit(2)
    for f in args:
        if not Path(f).is_file():
            print(f"找不到檔案：{f}", file=sys.stderr); sys.exit(2)
    issues, info = verify(args[0], args[1], accept_old="--accept-old" in sys.argv)
    print(f"本輪新增 run {info['new_runs']}｜新增整段 {info['new_paras']}｜新標刪除字元 {info['newly_deleted_chars']}")
    if issues:
        print(f"驗證失敗：{len(issues)} 項未標記差異／異常")
        for x in issues:
            print("  -", x)
        sys.exit(1)
    print("驗證通過：所有差異皆在本輪標記內")


if __name__ == "__main__":
    main()
