#!/usr/bin/env python3
"""查核文件主檔 md → 交件版 md（SubmitMode，預設基底）。
轉換：紫底待補 → 中性「預計／規劃」語句｜生圖 Prompt 區塊 → 預計提供句｜待補清單節刪除｜原始碼位置（repo／commit）列刪除｜
表格整格【待實測】依欄名（達成度類 → 判定；其餘 → 取得）｜一般注意標記去標記留文字｜圖片路徑改為相對交件版 md｜殘留說明句中性化。
ResidualGate：輸出仍含紫底／待補／Prompt 等字樣 → 逐筆列出並 exit 3（交付前 MUST exit 0）。
用法：python3 submit_md.py {主檔}.md [{stem}（交件版）.md] [--rules rules.json] [--no-gate]
  rules.json＝[[regex, 語句], ...]：待補標籤 → 預計語句之對照（在內建規則前比對；最後一條內建為萬用）。"""
import argparse
import json
import os
import re
import sys

PIC = "預計於系統建置完成後提供實際畫面"
TEST = "規劃於實測階段驗證"
DEFAULT_RULES = [
    (r"截圖|畫面", PIC),
    (r"真實或占位", "預計於實作完成後確認"),
    (r"標註", "預計於標註完成後確認"),
    (r"日期|期間", "預計於實測階段確定"),
    (r"型號|選型", "預計於選型定案後確定"),
    (r"版本|套件", "預計於版本定案後確定"),
    (r"調參|閾值|校準|權重|門檻|數值|逾時上限", "預計於參數校準後定案"),
    (r"法遵", "規劃經法遵確認後定案"),
    (r"裁決|決議|確認|結論|口徑|納入|規則細節|覆蓋度|查證", "規劃經權責主管確認後定案"),
    (r"案例分析|測試結果|調校紀錄|測試紀錄", "預計於測試完成後提供"),
    (r".", "預計於系統建置完成後提供"),
]
RESIDUAL_RE = re.compile(r".{0,30}(?:\{\.attn\}|::: attn|【待|生圖|Prompt|補入|待補|待實測|(?<!等)待[^|。]{0,12}回填|不預填).{0,30}")
SRC_LOC_RE = re.compile(r"原始碼[^|\n]{0,12}(?:repo|commit|版本)", re.I)


def default_dst(src):
    stem, ext = os.path.splitext(src)
    return f"{stem}（交件版）{ext or '.md'}"


def make_plan(rules):
    def plan(label):
        for k, v in rules:
            if re.search(k, label):
                return v
        return DEFAULT_RULES[-1][1]
    return plan


def _src_loc(line):
    """原始碼位置列（repo／commit）：獨立待補段，或表格／段落中以原始碼位置為主題者。"""
    if re.match(r"^\[【待補：[^】]*(repo|commit)[^】]*】\]\{\.attn\}$", line):
        return True
    head = line.strip().strip("|").split("|")[0] if line.startswith("|") else line[:24]
    return bool(SRC_LOC_RE.search(head)) or bool(line.startswith("|") and SRC_LOC_RE.search(line) and "{.attn}" in line)


def _tables(txt):
    out, hdr = [], None
    for l in txt.split("\n"):
        if l.startswith("|"):
            cells = l.strip().strip("|").split("|")
            if hdr is None:
                hdr = [c.strip() for c in cells]
            elif not l.startswith("|---"):
                for i, c in enumerate(cells):
                    if re.fullmatch(r"\s*\[【待實測】\]\{\.attn\}\s*", c):
                        h = hdr[i] if i < len(hdr) else ""
                        cells[i] = " " + ("預計於實測完成後判定" if re.search(r"達成度|比對結果|判定|計入", h) else "預計於實測階段取得") + " "
                l = "|" + "|".join(cells) + "|"
        else:
            hdr = None
        out.append(l)
    return "\n".join(out)


def convert(s, src, dst, plan):
    # 1 生圖 Prompt 區塊／待補圖塊 → 預計語句
    s = re.sub(r"::: attn\n【圖[^\n]*生圖 Prompt】.*?\n:::\n", "本圖預計於後續版本提供。\n", s, flags=re.S)
    s = re.sub(r"::: attn\n【待補[^\n]*\n.*?\n:::\n", PIC + "。\n", s, flags=re.S)
    # 2 待補清單節
    s = re.sub(r"\n#{2,3} (?:[一二三四五六七八九十]+、)?待補清單\n.*?(?=\n#{1,3} |\Z)", "\n", s, flags=re.S)
    # 3 原始碼位置
    s = "\n".join(l for l in s.split("\n") if not _src_loc(l)) + ("\n" if s.endswith("\n") else "")
    # 4 獨立成段待補 → 預計句；表格整格待實測依欄名
    s = re.sub(r"^\[【待補：([^】]*)】\]\{\.attn\}$", lambda m: plan(m.group(1)) + "。", s, flags=re.M)
    s = _tables(s)
    # 5 行內待補／待實測
    s = re.sub(r"[ 　]*\[【待實測】\]\{\.attn\}", TEST, s)
    s = re.sub(r"[ 　]*\[【待補：([^】]*)】\]\{\.attn\}", lambda m: plan(m.group(1)), s)
    s = re.sub(r"[ 　]*\[【待補】\]\{\.attn\}", "預計於系統建置完成後提供", s)
    s = re.sub(r"\|(預計|規劃)", r"| \1", s)
    # 5b 一般注意標記 → 去標記留文字
    s = re.sub(r"\[([^\[\]【】]+)\]\{\.attn\}", r"\1", s)
    # 6 圖片路徑 → 相對交件版 md
    sd, dd = os.path.dirname(os.path.abspath(src)), os.path.dirname(os.path.abspath(dst))

    def _img(m):
        a = os.path.normpath(os.path.join(sd, m.group(1)))
        return "](" + os.path.relpath(a, dd).replace(os.sep, "/") + ")"
    s = re.sub(r"\]\((?!/|[A-Za-z]:|https?:)([^)]+\.(?:png|jpe?g|gif|svg))\)", _img, s, flags=re.I)
    # 7 殘留說明句
    s = re.sub(r"(?:一律)?以紫底標示[^，。；]*", "以預計完成方式與驗證方法說明", s)
    s = re.sub(r"標示(為)?待實測", "規劃以實測資料判定", s)
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("dst", nargs="?")
    ap.add_argument("--rules", help="JSON [[regex, 語句], ...]，優先於內建規則")
    ap.add_argument("--no-gate", action="store_true", help="residual 只列不擋（exit 0）")
    a = ap.parse_args()
    dst = a.dst or default_dst(a.src)
    if os.path.abspath(dst) == os.path.abspath(a.src):
        sys.exit("拒絕：輸出與主檔同路徑（交件版為衍生檔，主檔不可覆寫）")
    rules = [tuple(r) for r in json.load(open(a.rules, encoding="utf-8"))] + DEFAULT_RULES if a.rules else DEFAULT_RULES
    s = convert(open(a.src, encoding="utf-8").read(), a.src, dst, make_plan(rules))
    open(dst, "w", encoding="utf-8").write(s)
    left = RESIDUAL_RE.findall(s)
    print(f"{dst}: residual={len(left)}")
    for x in left:
        print("  ", x)
    sys.exit(3 if left and not a.no_gate else 0)


if __name__ == "__main__":
    main()
