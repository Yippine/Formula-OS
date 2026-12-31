#!/usr/bin/env python3
"""docx 家族冒煙測試（不需 Word／mermaid）：命名（checkpoint 無標籤）、注意標記語法與樣式、三版型轉換、
checkpoint 結構（H1 另起頁、SEQ 題註、TOC 欄位、前置／正文節）、docx-revise rebase 對注意標記的保留（紫底優先）與 finalize 警示。
用法：python3 smoke_test.py   → 全過 exit 0"""
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SK = HERE.parent.parent


def _find_office_skills():
    """docx-revise／docx-finalize 屬 tool-office：同層兄弟 > env DOCX_OFFICE_SKILLS > plugin cache tool-office/<最高版>/skills > FOS 開發佈局。"""
    import os
    cands = [SK, Path(os.environ.get("DOCX_OFFICE_SKILLS", "/nonexistent"))]
    root = SK.parent  # <...>/tool-note/<ver>
    for base in {root.parent.parent, root.parent}:
        cands += sorted(base.glob("tool-office/*/skills"), reverse=True)
    cands.append(root.parent / "tool-office" / "skills")
    for c in cands:
        if (c / "docx-revise" / "scripts" / "docx_revise.py").is_file():
            return c
    return SK


SKO = _find_office_skills()
sys.path.insert(0, str(HERE))
import docx_style as ds  # noqa: E402

MD = """---
checkpoint_code: X1-1
checkpoint_name: 範例
---

::: {custom-style="Cover"}
封面標題

1. 爬蟲核心架構報告
:::

1. 正文清單不受影響


# 版本修訂紀錄

| 版次 | 內容 |
|---|---|
| V1 | 初版 |

# 壹、概述

請 [待補：填寫單位]{.attn} 後送出。

: 表 1-1 範例表

| a | b |
|---|---|
| 1 | 2 |

::: {custom-style="Image Caption"}
圖 1-1 範例圖
:::

::: attn
整段提示
:::

# 貳、結論

結束。
"""
fails = []


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def py(*a):
    return subprocess.run([sys.executable, *map(str, a)], capture_output=True, text=True)


def main():
    # 命名
    check("checkpoint 檔名無標籤", ds.version_name("x", "checkpoint", 2) == "x_v2.docx" == ds.version_name("x", "default", 2))
    check("handout 仍帶標籤", ds.version_name("x", "handout", 1) == "x (handout)_v1.docx")
    check("default/checkpoint 同 n 不算衝突", ds.version_conflicts([(1, "default", None), (1, "checkpoint", None)]) == [])
    check("label-less 與 handout 同 n 衝突", ds.version_conflicts([(1, "default", None), (1, "handout", None)]) == [1])
    check("衍生檔名不入版本鏈", ds.parse_version_name("x (handout)_v4（審閱版）.docx") is None and ds.parse_final_name("x_final（乾淨版）.docx") is None)
    check("衍生檔名解析", ds.parse_derived_name(ds.derived_name("x (handout)_v4.docx", "審閱版")) == ("x", "審閱版", "x (handout)_v4.docx")
          and ds.doc_kind("x_final（乾淨版）.docx")[1:] == ("乾淨版", 10 ** 6) and ds.doc_kind("x_v3.docx") == ("x", "version", 3))
    check("守門 stem 含衍生標籤", ds.gate_stem("x（交件版）_v5.docx", "x") == "x（交件版）" and ds.gate_stem("x（交件版）（講義版）_v1.docx", "x") == "x（交件版）"
          and ds.gate_stem("自訂.docx", "x") == "x")
    with tempfile.TemporaryDirectory() as td:
        for f in ("x_v1.docx", "x_v4.docx", "x（交件版）_v5.docx"):
            (Path(td) / f).write_bytes(b"")
        check("交件版與主檔分鏈計號", [n for n, _, _ in ds.list_versions(td, ds.gate_stem("x（交件版）_v6.docx", "x"))] == [5]
              and [n for n, _, _ in ds.list_versions(td, ds.gate_stem("x_v5.docx", "x"))] == [1, 4])
    # C2 版本守門業界慣例：同鏈正規化、別名歧義、max+1、定稿後提示、原子不覆寫
    check("全形／半形括號同鏈（chain_key）", ds.chain_key("x(交件版)") == ds.chain_key("x（交件版）") and ds.chain_key("x") != ds.chain_key("x（交件版）"))
    check("半形（講義版）容錯解析為 handout", ds.parse_version_name("x(講義版)_v2.docx") == ("x", "handout", 2)
          and ds.parse_version_name("x（講義版）_v2.docx") == ("x", "handout", 2) and ds.parse_version_name("x_v2.docx") == ("x", "default", 2))
    check("同 n 同變體兩檔名＝歧義衝突", ds.version_conflicts([(1, "default", "x_v1.docx"), (1, "default", "x_v01.docx")]) == [1])
    check("下一版＝max+1 不填空號", ds.next_version([(1, "default", None), (4, "default", None)]) == 5 and ds.next_version([]) == 1)
    with tempfile.TemporaryDirectory() as td:
        for f in ("x(交件版)_v2.docx", "x_v1.docx", "x（交件版）_final.docx", "x_final（乾淨版）.docx"):
            (Path(td) / f).write_bytes(b"")
        check("全形 out 與半形既有檔同鏈計號", [n for n, _, _ in ds.list_versions(td, ds.gate_stem("x（交件版）_v3.docx", "x"))] == [2])
        check("list_finals 同鏈且排除衍生檔", [p.name for p in ds.list_finals(td, "x(交件版)")] == ["x（交件版）_final.docx"] and ds.list_finals(td, "x") == [])
        t1, out = Path(td) / ".a.tmp", Path(td) / "x_v1.docx"
        t1.write_bytes(b"new")
        try:
            ds.publish_exclusive(t1, out)
            clobbered = True
        except FileExistsError:
            clobbered = False
        check("原子發布：目標已存在不覆寫且清暫存", not clobbered and out.read_bytes() == b"" and not t1.exists())
        t2, out2 = Path(td) / ".b.tmp", Path(td) / "y_v1.docx"
        t2.write_bytes(b"ok")
        ds.publish_exclusive(t2, out2)
        check("原子發布：新檔建立", out2.read_bytes() == b"ok" and not t2.exists())
    import md_to_docx as m2d
    src_md = "a\n| h | k |\n|---|---|\n| 1 | 2 | <!--hide:ys-->\n<!--only:ys\n| 9 | 9 |\n-->\n<!--hide:ys{-->\nsecret\n<!--}hide-->\nz\n"
    ys, _ = m2d.audience_filter(src_md, "ys")
    norm, _ = m2d.strip_html_comments(m2d.audience_filter(src_md, None)[0])
    check("受眾版：刪行／刪區塊／替代", "| 1 | 2 |" not in ys and "| 9 | 9 |" in ys and "secret" not in ys and "<!--" not in ys)
    check("一般版：受眾標記整行移除不留空行", norm == "a\n| h | k |\n|---|---|\n| 1 | 2 | \nsecret\nz\n")
    # 注意標記語法
    out, ns, nd = ds.prepare_attention_md("a [x]{.attn} b\n::: attn\nz\n:::\n```\n[y]{.attn}\n```")
    check("attn 語法轉換（code fence 不動）", ns == 1 and nd == 1 and "[y]{.attn}" in out)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "references").mkdir()
        md = td / "references" / "x.md"
        md.write_text(MD, encoding="utf-8")
        for tpl in ("default", "handout"):  # 各用獨立目錄（同 stem 的版本鏈會被 VersionGate 擋）
            (td / tpl).mkdir()
            r = py(HERE / "md_to_docx.py", md, "--template", tpl, "--out", td / tpl / ds.version_name("x", tpl, 1))
            check(f"{tpl} 轉換 exit 0", r.returncode == 0)
        (td / "fin").mkdir()
        (td / "fin" / "x_final.docx").write_bytes(b"")
        r = py(HERE / "md_to_docx.py", md, "--out", td / "fin" / "x_v1.docx")
        check("定稿後新版：exit 0＋提示＋無暫存殘檔", r.returncode == 0 and "已有定稿" in r.stderr
              and not [f for f in (td / "fin").iterdir() if f.name.endswith(".tmp")])
        r = py(HERE / "md_to_docx.py", md, "--template", "checkpoint", "--no-update-fields")
        check("checkpoint 轉換 exit 0", r.returncode == 0)
        v1 = td / "resources" / "x_v1.docx"
        z = zipfile.ZipFile(v1)
        doc, sty = z.read("word/document.xml").decode(), z.read("word/styles.xml").decode()
        check("DocxAttention 為 w:shd 紫底（非 highlight）", "E1C4FF" in sty and "w:highlight" not in sty)
        check("run 帶 DocxAttention／段落帶 DocxAttentionPara", 'w:val="DocxAttention"' in doc and 'w:val="DocxAttentionPara"' in doc)
        check("TOC＋圖／表目錄欄位", 'TOC \\o "1-3"' in doc and 'TOC \\h \\z \\c "圖"' in doc and 'TOC \\h \\z \\c "表"' in doc)
        check("題註為 SEQ 欄位", "SEQ 圖" in doc and "SEQ 表" in doc)
        check("Heading 1 page_break_before＋outlineLvl", re.search(r'w:styleId="Heading1".*?<w:pageBreakBefore/>.*?<w:outlineLvl w:val="0"/>', sty, re.S) is not None)
        check("前置節＋正文節（pgNumType start=1、titlePg）", 'w:pgNumType w:start="1"' in doc and "<w:titlePg/>" in doc)
        cov_p = re.search(r"<w:p>(?:(?!</w:p>).)*?爬蟲核心架構報告.*?</w:p>", doc, re.S)
        cov_x = cov_p.group(0) if cov_p else ""
        check("Cover 內「1. 」行保 Cover 樣式、無 numPr、文字保留「1. 」", 'w:val="Cover"' in cov_x and "<w:numPr>" not in cov_x
              and "1. 爬蟲核心架構報告" in re.sub(r"<[^>]+>", "", cov_x))
        check("custom property template=checkpoint", ds.file_variant(v1) == "checkpoint")
        # revise rebase：改文字，注意標記保留，verify 通過
        md.write_text(MD.replace("填寫單位", "填寫全名").replace("整段提示", "整段提示（改）"), encoding="utf-8")
        r = py(SKO / "docx-revise" / "scripts" / "docx_revise.py", md, "--rebase-md", "--template", "checkpoint", "--no-update-fields")
        v2 = td / "resources" / "x_v2.docx"
        check("rebase v2 產出且 verify 通過", v2.exists() and r.returncode == 0)
        if v2.exists():
            d2 = zipfile.ZipFile(v2).read("word/document.xml").decode()
            s2 = zipfile.ZipFile(v2).read("word/styles.xml").decode()
            check("衍生樣式 DocxRevNew__DocxAttention 保留紫底", "DocxRevNew__DocxAttention" in d2 and re.search(r'DocxRevNew__DocxAttention".*?E1C4FF', s2, re.S) is not None)
            r = py(SKO / "docx-finalize" / "scripts" / "finalize.py", v2, "--no-writeback")
            check("finalize 對殘留注意標記 exit 6", r.returncode == 6)
            r = py(SKO / "docx-finalize" / "scripts" / "finalize.py", v2, "--no-writeback", "--allow-attention")
            check("finalize --allow-attention 放行", r.returncode == 0 and (td / "resources" / "x_final.docx").exists())
        # RouteLaw：同文件兩種衍生版同資料夾各自帶後綴、互不覆蓋；路由外殘檔只提示不刪
        import shutil
        for lab in ("審閱版", "甲廠審閱版"):
            shutil.copy2(v1, td / "resources" / ds.derived_name(v1.name, lab))
        mir = td / "mirror"
        (mir / "A").mkdir(parents=True)
        (mir / "A" / "x.docx").write_bytes(b"old")
        (td / "routes.yaml").write_text("routes:\n"
            "  - {doc: x, accept: [審閱版], to: A/x（審閱版）.docx}\n"
            "  - {doc: x, accept: [甲廠審閱版], to: A/x（甲廠審閱版）.docx}\n", encoding="utf-8")
        (td / "TASK.md").write_text(f"---\nresources_mirror: \"{mir}\"\nresources_mirror_routes: \"routes.yaml\"\n---\n", encoding="utf-8")
        r = py(SK / "resources-mirror" / "scripts" / "resources_mirror.py", "--sync", td)
        check("路由：兩衍生版各自帶後綴並存", (mir / "A" / "x（審閱版）.docx").exists() and (mir / "A" / "x（甲廠審閱版）.docx").exists())
        check("路由：路由外殘檔只提示不刪", (mir / "A" / "x.docx").exists() and "路由外檔案" in r.stderr)
    print(f"\n{'ALL PASS' if not fails else 'FAILED: ' + ', '.join(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
