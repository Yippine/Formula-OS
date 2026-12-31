#!/usr/bin/env python3
"""docx_style 子模組：版型常數＋版本檔命名（OutputNameLaw regex 單一來源）。由 docx_style 重新匯出（I45 拆檔），外部一律 import docx_style as ds。"""
import re


TEMPLATES = ("default", "handout", "checkpoint")
DEFAULT_TEMPLATE = "default"
LABELED_VARIANTS = ("handout",)    # 檔名帶版型標籤的變體；default／checkpoint 檔名無標籤（同一檔名空間，variant 以 custom property `template` 區分）



# ---------------- 版本檔命名（三個 skill 共用的唯一 regex 來源） ----------------
# OutputNameLaw（note-io-laws L1）：檔名＝{stem}＋版型標籤（人讀層，括號）＋迭代層（_v{n}｜_final，底線）＋.docx
#   default：`{stem}_v{n}.docx`（無標籤）｜handout：`{stem}（講義版）_v{n}.docx`（stem 含 CJK）／`{stem} (handout)_v{n}.docx`
#   定稿：`{stem}_final.docx`｜`{stem}（講義版）_final.docx`／`{stem} (handout)_final.docx`
# 唯讀相容舊式 `{stem}_pro_v{n}.docx`／`{stem}_pro_final.docx`（解析成 handout，不再產生）。
# 已知歧義（僅舊式相容時存在）：md 檔名本身以 `_pro` 結尾（stem=x_pro）時，其 default 版 `x_pro_v1.docx`
#   會被解析成 stem=x、variant=handout；新式括號標籤無此歧義。
_CJK_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\u3000-\u303f\uff00-\uffef]")
HANDOUT_LABEL = ("講義版", "handout")   # (中文, 英文)
_LABEL_PAT = r"(?P<lab>[（(]講義版[）)]| ?\(handout\)|_pro)?"   # `_pro`＝舊式；半形括號／無空格 handout＝容錯，皆唯讀相容（產出只用 edition_label）
VERSION_RE = re.compile(rf"^(?P<stem>.+?){_LABEL_PAT}_v(?P<n>\d+)\.docx$")
FINAL_RE = re.compile(rf"^(?P<stem>.+?){_LABEL_PAT}_final\.docx$")


# 衍生輸出（版本鏈外，docx-finalize --derive 產生）：`{版本檔或定稿檔名去 .docx}（{標籤}）.docx`
#   例：`x (handout)_v4（審閱版）.docx`、`x (handout)_v4（甲廠審閱版）.docx`、`x (handout)_final（乾淨版）.docx`
#   結尾非 `_v{n}.docx`／`_final.docx` → VERSION_RE／FINAL_RE 不會命中，不影響版號推算。
DERIVE_RE = re.compile(r"^(?P<base>.+?(?:_v\d+|_final))（(?P<label>[^（）]+)）\.docx$")


def derived_name(src_name, label):
    return f"{src_name[:-5] if src_name.lower().endswith('.docx') else src_name}（{label}）.docx"


def parse_derived_name(name):
    """衍生檔名 -> (stem, label, 來源版本檔名) 或 None。"""
    m = DERIVE_RE.match(name)
    if not m:
        return None
    base = m.group("base") + ".docx"
    pv = parse_version_name(base) or parse_final_name(base)
    return (pv[0], m.group("label"), base) if pv else None


def doc_kind(name):
    """檔名 -> (stem, kind, rank)；kind＝衍生標籤｜'final'｜'version'；rank 供挑最新（final 最大）。非本體系檔名回 None。"""
    pd = parse_derived_name(name)
    if pd:
        stem, label, base = pd
        _, kind, rank = doc_kind(base)
        return stem, label, rank
    pv = parse_version_name(name)
    if pv:
        return pv[0], "version", pv[2]
    pf = parse_final_name(name)
    if pf:
        return pf[0], "final", 10 ** 6
    return None


def edition_label(stem):
    """handout 版型標籤。同步 SSOT＝note-to-pdf n2p_common.edition_label（OutputNameLaw）：stem 含 CJK → （講義版），否則 ' (handout)'。"""
    zh, en = HANDOUT_LABEL
    return f"（{zh}）" if _CJK_RE.search(stem) else f" ({en})"


def parse_version_name(name):
    """'{stem}[版型標籤]_v{n}.docx'（亦收舊式 _pro）-> (stem, variant, n) 或 None。"""
    m = VERSION_RE.match(name)
    if not m:
        return None
    return m.group("stem"), ("handout" if m.group("lab") else "default"), int(m.group("n"))


def parse_final_name(name):
    """'{stem}[版型標籤]_final.docx'（亦收舊式 _pro）-> (stem, variant) 或 None。"""
    m = FINAL_RE.match(name)
    if not m:
        return None
    return m.group("stem"), ("handout" if m.group("lab") else "default")


def version_name(stem, variant, n):
    """checkpoint 與 default 同為無標籤檔名（`{stem}_v{n}.docx`）；變體以 custom property `template` 為準。"""
    return f"{stem}{edition_label(stem) if variant == 'handout' else ''}_v{n}.docx"


def final_name(stem, variant):
    return f"{stem}{edition_label(stem) if variant == 'handout' else ''}_final.docx"


def name_variant(variant):
    """檔名層級的變體：handout｜label-less（default／checkpoint 共用）。"""
    return "handout" if variant == "handout" else "default"


def file_variant(path):
    """docx 實際變體：custom property `template`（default|handout|checkpoint）優先，缺則由檔名推斷。"""
    import zipfile
    from pathlib import Path as _P
    path = _P(path)
    try:
        with zipfile.ZipFile(path) as z:
            if "docProps/custom.xml" in z.namelist():
                x = z.read("docProps/custom.xml").decode("utf-8", "replace")
                m = re.search(r'name="template"[^>]*>\s*<vt:lpwstr>([^<]*)<', x)
                if m and m.group(1) in TEMPLATES:
                    return m.group(1)
    except (OSError, zipfile.BadZipFile):
        pass
    pv = parse_version_name(path.name) or (None, None, None)
    pf = parse_final_name(path.name) or (None, None)
    return pv[1] or pf[1] or "default"


def chain_key(stem):
    """同鏈判定鍵（ChainKeyLaw）：NFKC（全形↔半形括號／空白／英數一致）＋去頭尾空白。
    `x（交件版）` 與 `x(交件版)` 同鏈；檔名本身不改寫，只影響比對。"""
    import unicodedata
    return unicodedata.normalize("NFKC", stem).strip()


def list_versions(directory, stem):
    """目錄內同鏈（chain_key 相同）的所有版本檔（跨變體）→ [(n, variant, Path)]，依 n、variant、檔名排序。"""
    from pathlib import Path
    out = []
    d = Path(directory)
    if not d.is_dir():
        return out
    key = chain_key(stem)
    for f in d.iterdir():
        pv = parse_version_name(f.name)
        if pv and chain_key(pv[0]) == key:
            out.append((pv[2], pv[1], f))
    return sorted(out, key=lambda t: (t[0], t[1], t[2].name))


def list_finals(directory, stem):
    """目錄內同鏈的定稿檔（`_final`，跨變體）→ [Path]。"""
    from pathlib import Path
    d = Path(directory)
    if not d.is_dir():
        return []
    key = chain_key(stem)
    return sorted(f for f in d.iterdir() if (pf := parse_final_name(f.name)) and chain_key(pf[0]) == key)


def next_version(versions):
    """下一版號＝max(n)+1（單調遞增，不回填刪除留下的空號；空鏈＝1）。"""
    return max((n for n, _, _ in versions), default=0) + 1


def publish_exclusive(tmp, out, force=False):
    """暫存檔 → 正式檔名的原子發布（NoClobberLaw）：預設 os.link（目標已存在 → FileExistsError，不覆寫、無競態窗口），
    檔案系統不支援硬連結時退回 open(out,'xb') 獨占建檔後複製；force → os.replace 原子覆寫。成功後刪暫存檔。"""
    import os
    import shutil
    from pathlib import Path
    tmp, out = Path(tmp), Path(out)
    try:
        if force:
            os.replace(tmp, out)
            return
        try:
            os.link(tmp, out)
        except FileExistsError:
            raise
        except OSError:
            with open(tmp, "rb") as r, open(out, "xb") as w:
                shutil.copyfileobj(r, w)
    finally:
        if tmp.exists():
            tmp.unlink()


def gate_stem(out_name, fallback):
    """版本守門的計號 stem＝輸出檔名解析出的完整 stem（含衍生標籤，如 `x（交件版）`）；解析不到才用來源 md stem。
    `--out x（交件版）_v5.docx` 與既有 `x_v4.docx` 分屬兩條版本鏈，各自計號、互不擋。"""
    pv = parse_version_name(out_name) or parse_final_name(out_name)
    return pv[0] if pv else fallback


def version_conflicts(versions):
    """同一 n 同時存在無標籤（default／checkpoint，同檔名）與 handout → 回傳衝突的 n 清單。
    default 與 checkpoint 同 n 不可能並存（同檔名），故不視為衝突。
    同一 n 同變體卻有兩個檔名（`x_v1`／`x_v01`、全形／半形括號別名）亦視為衝突（版號歧義）。"""
    seen, files = {}, {}
    for n, v, p in versions:
        seen.setdefault(n, set()).add(name_variant(v))
        files.setdefault((n, name_variant(v)), set()).add(p)
    return sorted(n for n, vs in seen.items() if len(vs) > 1 or any(len(files[(n, x)]) > 1 for x in vs))
