#!/usr/bin/env python3
"""script_md_tidy.py — 影片稿 script.md 給使用者看的兩件事（使用者 261225：公式沒正常顯示、看不到講稿在哪）。

1. 裸公式：沒有用 $…$ 包起來的 \\text{…}、\\rightarrow 等在頁面上會原樣露出 → 換成看得懂的文字與符號。
2. 講稿併檔：`## 講稿` 段只寫「見 script.tts.md」→ 把講稿正本逐句抄進標記區塊（正本仍是 script.tts.md；重跑即更新，區塊內勿手改）。

  script_md_tidy.py {script.md …}          只檢查（有裸公式或看不到講稿 → exit 1）
  script_md_tidy.py {script.md …} --apply  就地修正
"""
import argparse
import re
import sys
from pathlib import Path

CMD_RE = re.compile(r"(?<![A-Za-z0-9:\\])\\[A-Za-z]{2,}")   # 任何反斜線指令都算（列名單會漏，實例 \\circlearrowleft）；C:\\Users 這類路徑不算
SYM = {"rightarrow": "→", "to": "→", "Rightarrow": "⇒", "leftarrow": "←", "leftrightarrow": "↔", "circlearrowleft": "↺", "wedge": "且", "vee": "或", "neg": "非 ", "quad": " ",
       "cdot": "·", "times": "×", "approx": "≈", "ne": "≠", "neq": "≠", "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "setminus": "，不含 ", "oplus": "＋"}
SAFE_RE = re.compile(r"(`[^`]*`|\$\$.*?\$\$|(?<!\\)\$[^$\n]+?(?<!\\)\$)", re.S)
FENCE_RE = re.compile(r"(^[ >]*(?:```|~~~).*?^[ >]*(?:```|~~~)[^\n]*$)", re.S | re.M)
SEC_RE = re.compile(r"^## 講稿[^\n]*\n(.*?)(?=^## |\Z)", re.S | re.M)
BEGIN, END = "<!-- script-tts:begin 由 script_md_tidy.py 自講稿正本產生，勿手改 -->", "<!-- script-tts:end -->"
BLOCK_RE = re.compile(re.escape(BEGIN) + ".*?" + re.escape(END), re.S)


def _outside(text, fn):
    """只對程式碼、公式區以外的文字套 fn。"""
    return "".join(seg if i % 2 else "".join(s if j % 2 else fn(s) for j, s in enumerate(SAFE_RE.split(seg)))
                   for i, seg in enumerate(FENCE_RE.split(text)))


def bare(text):
    """→ 有裸公式的行號與內容。"""
    blank = lambda s: re.sub(r"[^\n]", " ", s)  # noqa: E731
    seen = "".join(blank(seg) if i % 2 else "".join(blank(s) if j % 2 else s for j, s in enumerate(SAFE_RE.split(seg)))
                   for i, seg in enumerate(FENCE_RE.split(text)))
    src = text.split("\n")
    return [(n, src[n - 1]) for n, ln in enumerate(seen.split("\n"), 1) if CMD_RE.search(ln)]


def _plain(s):
    def line(ln):
        if not CMD_RE.search(ln):
            return ln
        ln = re.sub(r"\\text\{truth\}[:：]", "", ln)   # 判準行的欄名，讀者不需要
        old = None
        while old != ln:
            old, ln = ln, re.sub(r"\\(?:text|texttt|mathrm)\{([^{}]*)\}", r"\1", ln)
        ln = re.sub(r" ?\\([A-Za-z]+)(?![A-Za-z]) ?", lambda m: SYM.get(m.group(1), m.group(0)), ln)
        ln = re.sub(r"\\[;,! ]", "", ln)
        ln = re.sub(r"(?<=[→⇒且或])\{([^{}]*)\}|\{([^{}]*)\}(?=[→⇒且或])", lambda m: m.group(1) or m.group(2), ln)
        return re.sub(r"(?<=[^\x00-\x7f])=|=(?=[^\x00-\x7f])", "＝", re.sub(r"(?<=[^\x00-\x7f]); ?", "；", ln))
    return "\n".join(line(x) for x in s.split("\n"))


def tts_of(script):
    """審稿包 review-*/script.md → 該片最新版講稿正本（vN 取數字最大，無版本目錄退 design/）。"""
    vd = Path(script).resolve().parent.parent
    vs = [(int(p.parents[1].name[1:]), p) for p in vd.glob("v*/design/script.tts.md") if p.parents[1].name[1:].isdigit()]
    f = max(vs)[1] if vs else vd / "design" / "script.tts.md"
    return f if f.is_file() else None


def needs_text(text):
    """講稿段只有指路、沒有逐句內容（或已是本工具產生的區塊）→ True。"""
    m = SEC_RE.search(text)
    if not m:
        return False
    return BEGIN in m.group(1) or ("script.tts.md" in m.group(1) and len(re.findall(r"‖", m.group(1))) < 5)


def numbered(tts):
    """逐句編號；停頓與情緒標記照留；`{顯示|念法}` 只留顯示字。"""
    out, n = [], 0
    for ln in tts.splitlines():
        ln = re.sub(r"\{([^{}|]*)\|[^{}]*\}", r"\1", ln.strip())
        if not ln or ln.startswith(("#", "<!--", "---")):
            continue
        if re.fullmatch(r"(?:【[^】]*】\s*)+", ln):
            out += [ln, ""]
            continue
        n += 1
        out.append("%d. %s" % (n, ln))
    return "\n".join(out).strip()


def tidy(path):
    """→ (新內容, 說明 list)。"""
    p, notes = Path(path), []
    old = p.read_text(encoding="utf-8")
    new = _outside(old, _plain)
    if new != old:
        notes.append("裸公式 %d 行" % len(bare(old)))
    if needs_text(new):
        f = tts_of(p)
        if f is None:
            notes.append("⚠ 找不到講稿正本 script.tts.md")
        else:
            block = "%s\n%s\n%s" % (BEGIN, numbered(f.read_text(encoding="utf-8")), END)
            if BLOCK_RE.search(new):
                put = BLOCK_RE.sub(lambda _: block, new, count=1)
            else:
                at = SEC_RE.search(new).start(1)
                put = new[:at] + block + "\n\n" + new[at:]
            if put != new:
                new = put
                notes.append("講稿併入")
    return new, notes


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--apply", action="store_true")
    a, rc = ap.parse_args(argv), 0
    for f in sorted({Path(x).resolve() for x in a.files}):
        new, notes = tidy(f)
        left = bare(new)
        if a.apply and new != f.read_text(encoding="utf-8"):
            f.write_text(new, encoding="utf-8")
        if left:
            notes.append("⚠ 仍有裸公式：" + "；".join("第 %d 行 %s" % (n, s[:60]) for n, s in left))
        if notes:
            print("%s｜%s" % (f, "、".join(notes)))
        rc |= bool(left or any("⚠" in x for x in notes) or (notes and not a.apply))
    return rc


if __name__ == "__main__":
    sys.exit(main())
