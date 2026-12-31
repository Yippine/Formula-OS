#!/usr/bin/env python3
"""delatex — 去掉 formula 的 LaTeX 排版標記，符號與文字原樣保留（純機械；SSOT＝formula-contract R4 SymbolLaw）。

  delatex.py FILE…            只試算：字數前後、殘留指令、無損比對
  delatex.py --apply FILE…    通過無損比對且零殘留才寫回；任一檔不過 → 該檔不寫、exit 4

規則：
  R1 只動 `$$…$$` 與含反斜線的行內 `$…$`；程式碼區塊、行內程式碼、一般文字一字不改
  R2 `$$` 外框保留（refine_lint 靠它分辨公式行與白話行、數 R_n 條數）；行內 `$` 去掉
  R3 無損：轉換前後各自去掉標記與標點後的字與運算符號順序必須相同，且每段程式碼（反引號、\\texttt）逐字相同（verify）
     ∵ 只比字序看不到反斜線與空白，曾把 `\\d{6}` 變成 `\\ d{6}`（261226 審查退回）；判斷不了的寫法一律擋下，不猜
  R4 轉出的字放回 markdown 會變成表格欄、標題、斜體、連結等語法 → 不轉、整份擋下，請先手動改寫
  R5 重跑不變：沒有反斜線的公式不動；`&` 只在 cases 內當欄位分隔
∵ 給 AI 讀的 formula 每次開窗整份進上下文，標記占 14–34% tokens，讀懂率沒有因此較高
"""
import argparse
import re
import sys
from pathlib import Path

GREEK = {"delta": "δ", "theta": "θ", "Delta": "Δ", "Omega": "Ω", "Psi": "Ψ", "psi": "ψ", "varphi": "φ", "phi": "φ", "Phi": "Φ",
         "Pi": "Π", "pi": "π", "Sigma": "Σ", "sigma": "σ", "sum": "Σ", "prod": "∏", "alpha": "α", "beta": "β", "gamma": "γ", "lambda": "λ",
         "mu": "μ", "tau": "τ", "rho": "ρ", "omega": "ω", "varepsilon": "ε", "epsilon": "ε", "partial": "∂"}
SYM = {"to": "→", "rightarrow": "→", "Rightarrow": "⇒", "implies": "⇒", "Longrightarrow": "⇒", "longrightarrow": "→", "leftarrow": "←",
       "gets": "←", "Leftarrow": "⇐", "Leftrightarrow": "⇔", "iff": "⇔", "leftrightarrow": "↔", "nrightarrow": "↛", "nRightarrow": "⇏",
       "mapsto": "↦", "uparrow": "↑", "downarrow": "↓", "neg": "¬", "lnot": "¬", "not": "¬", "wedge": "∧", "land": "∧", "vee": "∨",
       "lor": "∨", "in": "∈", "notin": "∉", "ni": "∋", "cup": "∪", "bigcup": "∪", "cap": "∩", "setminus": "∖", "subseteq": "⊆",
       "subset": "⊂", "supseteq": "⊇", "supset": "⊃", "forall": "∀", "exists": "∃", "nexists": "∄", "emptyset": "∅", "varnothing": "∅",
       "ne": "≠", "neq": "≠", "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ll": "≪", "gg": "≫", "lt": "<", "gt": ">",
       "because": "∵", "therefore": "∴", "times": "×", "cdot": "·", "circ": "∘", "oplus": "⊕", "perp": "⊥", "succ": "≻", "prec": "≺",
       "succeq": "⪰", "preceq": "⪯", "equiv": "≡", "approx": "≈", "sim": "~", "mid": "|", "parallel": "∥", "vert": "|", "quad": " ",
       "qquad": " ", "ldots": "…", "dots": "…", "cdots": "…", "vdash": "⊢", "checkmark": "✓", "sharp": "#", "ast": "*", "star": "*",
       "lceil": "⌈", "rceil": "⌉", "lfloor": "⌊", "rfloor": "⌋", "langle": "⟨", "rangle": "⟩", "infty": "∞", "pm": "±", "bullet": "•",
       "triangleright": "▷", "backslash": "\\", "textasciitilde": "~", "textasciicircum": "^", "frown": "⌢", "colon": ":", "left": "", "right": "", "big": "", "Big": "", "bigl": "", "bigr": "",
       "textstyle": "", "displaystyle": "", "limits": "", "bigoplus": "⊕", "bigwedge": "∧", "bigvee": "∨", "square": "□", "Box": "□"}
WORDS = {"min": "min", "max": "max", "arg": "arg", "ell": "l", "log": "log"}
WRAP = {"texttt": "`%s`", "textbf": "**%s**", "text": "%s", "textit": "%s", "mathrm": "%s", "mathbf": "%s", "mathit": "%s",
        "mathcal": "%s", "mathbb": "%s", "operatorname": "%s", "boxed": "%s", "mathrel": "%s", "mathbin": "%s", "mathop": "%s", "textsf": "%s"}
SEG = re.compile(r"(?P<fence>^[ \t]*(```|~~~).*?^[ \t]*\2[^\n]*$)|(?P<code>`[^`\n]+`)|\$\$(?P<disp>.+?)\$\$|(?<![\\$])\$(?P<inl>[^$\n`]+)\$(?!\$)",
                 re.S | re.M)
CMD = re.compile(r"\\[a-zA-Z]+")
TIGHT = "∈∉∋→←⇒⇐⇔∧∨∪∩≥≤≠≻≺⊆⊕⊥｜，。；、（）：∵"
ESC = "{}_$%#&"
CHARCMD = {"textbackslash": "\\", "backslash": "\\", "textasciitilde": "~", "textasciicircum": "^"}
TABLE = {**GREEK, **SYM, **WORDS, **CHARCMD}
CODE = re.compile(r"`[^`\n]+`")
PUA = 0xF0000   # 收起的程式碼片段：每段一個私用字元
ATOM = re.compile(r"[\w-]+|[%s-%s]" % (chr(PUA), chr(PUA + 0xFFFD)))


class _Parser:
    """一次掃過 LaTeX 片段。認不得的指令原樣留下（residue 會擋）；程式碼片段判斷不了就丟 ValueError（整段不轉、同樣被擋）。"""

    def __init__(self, s):
        self.s, self.i, self.kept = s, 0, []

    def keep(self, code):
        self.kept.append(code)
        return chr(PUA + len(self.kept) - 1)

    def raw_group(self):
        """目前位置起（可先跳空白）的 {…} 原文；不是 { 開頭 → None。"""
        m = re.compile(r"\s*\{").match(self.s, self.i)
        if not m:
            return None
        d, j = 1, m.end()
        while j < len(self.s):
            c = self.s[j]
            if c == "\\":
                j += 2
                continue
            d += (c == "{") - (c == "}")
            j += 1
            if d == 0:
                self.i = j
                return self.s[m.end():j - 1]
        raise ValueError("大括號不配對")

    def group(self, env=False):
        g = self.raw_group()
        return None if g is None else self.sub(g, env)

    def sub(self, g, env=False):
        p = _Parser(g)
        p.kept = self.kept
        return p.run(env)

    def run(self, env=False):
        s, out = self.s, []
        while self.i < len(s):
            c = s[self.i]
            if c == "{":
                g = self.raw_group()
                out.append(g if re.fullmatch(r"[=<>:|,]", g) else "{%s}" % self.sub(g, env))   # `{=}` 只是間距寫法
            elif c == "&" and env:                          # 只有 cases 內才是欄位分隔；別處的 & 是內容
                out.append("｜")
                self.i += 1
            elif c == "\\":
                out.append(self.command(env))
            else:
                out.append(c)
                self.i += 1
        return "".join(out)

    def command(self, env):
        s, i = self.s, self.i
        m = CMD.match(s, i)
        if not m:
            c = s[i + 1:i + 2]
            self.i += 2
            if c == "\\":
                self.i = re.compile(r"(?:\[[\d.]+(?:pt|em|ex|mm)\])?").match(s, self.i).end()   # `\\\\[6pt]` 的行距
                return "；"
            if c == "{":                                    # 字面 `{=}` 加空白，再跑一次才不會被當成間距寫法
                k = re.compile(r"([=<>:|,])\\\}").match(s, self.i)
                if k:
                    self.i = k.end()
                    return "{ %s }" % k[1]
            if c and c in ESC:
                return c
            if c and c in ";,!: ":
                return " "
            if c and c in "^~" and s.startswith("{}", self.i):
                self.i += 2
                return c
            return "\\" + c
        w, self.i = m[0][1:], m.end()
        if w == "begin" and s.startswith("{cases}", self.i):
            return self.cases()
        if w in ("left", "right"):
            self.i += s.startswith(".", self.i)
            return ""
        if w in CHARCMD:
            self.i = re.compile(r"\{\}|\s*").match(s, self.i).end()
            return CHARCMD[w]
        if w in TABLE:
            return TABLE[w]
        start = self.i
        if w == "texttt":
            g = self.raw_group()
            if g is not None:
                return self.keep("`%s`" % _code_text(g))
        elif w in WRAP or w in ("overline", "xrightarrow", "xleftarrow", "underbrace", "overbrace") or re.fullmatch("[td]?frac", w):
            a = self.group(env)
            if a is not None:
                if w in WRAP:
                    return WRAP[w] % a
                if w == "overline":                         # 只有單一名稱才免括號，否定範圍才不變
                    a = a.strip()
                    return "¬%s\ue000" % a if ATOM.fullmatch(a) else "¬(%s)" % a
                if w[0] == "x":
                    return "%s〔%s〕" % ("→" if w == "xrightarrow" else "←", a)
                if w.endswith("brace"):
                    n = re.compile(r"\s*[_^](?=\s*\{)").match(s, self.i)
                    if n:
                        self.i = n.end()
                        a += "〔%s〕" % self.group(env)
                    return a
                b = self.group(env)
                if b is not None:
                    return "(%s)/(%s)" % (a, b)
        self.i = start
        return m[0]

    def cases(self):
        rx, d, j = re.compile(r"\\(begin|end)\{cases\}"), 1, self.i + len("{cases}")
        for k in rx.finditer(self.s, j):
            d += 1 if k[1] == "begin" else -1
            if d == 0:
                self.i = k.end()
                return "{%s}" % self.sub(self.s[j:k.start()], True)
        raise ValueError("cases 不配對")


def _code_text(g):
    """\\texttt 內文 → 字面值；有多種讀法的（`\\\\`、後面沒接 {} 的 `\\^`、不認得的指令）→ ValueError，不猜。"""
    out, i = [], 0
    while i < len(g):
        if g[i] in "`\n" or ord(g[i]) >= PUA:
            raise ValueError("程式碼片段含反引號或換行")
        if g[i] != "\\":
            out.append(g[i])
            i += 1
            continue
        m = CMD.match(g, i)
        c = g[i + 1:i + 2]
        if m and m[0][1:] in TABLE:
            out.append(TABLE[m[0][1:]])
            i = re.compile(r"\{\}|\s*").match(g, m.end()).end()   # 指令後的空白只是指令結束，不是內容
        elif c and c in ESC:
            out.append(c)
            i += 2
        elif c and c in "^~" and g.startswith("{}", i + 2):
            out.append(c)
            i += 4
        elif c == " ":
            out.append(" ")
            i += 2
        else:
            raise ValueError("程式碼片段判斷不了：%s" % g[i:i + 12])
    if not "".join(out).strip():
        raise ValueError("空的程式碼片段")
    return "".join(out)


def _math(m):
    p = _Parser("")
    p.s = CODE.sub(lambda x: p.keep(x[0]), m)   # 原本就是反引號的先收起：一字不改，裡面的括號也不參與配對
    m = p.run()
    m = re.sub("\ue000(?=\\w)", " ", m).replace("\ue000", "")   # `¬A` 後面緊接文字要隔開，否定範圍才不會變大
    m = re.sub("(?<=[%s])[ \t]+|[ \t]+(?=[%s])" % (TIGHT, TIGHT), "", m)
    m = re.sub(r"(?<=\S)[ \t]{2,}", " ", m)
    pua = "[%s-%s]" % (chr(PUA), chr(PUA + 0xFFFD))
    m = re.sub("(%s)(?=%s)" % (pua, pua), r"\1 ", m)   # 兩段程式碼緊鄰會黏成 ``，中間隔一格
    m = re.sub(pua, lambda x: p.kept[ord(x[0]) - PUA], m).strip(" \t")
    if "$$" in m or m[:1] == "$" or m[-1:] == "$":
        raise ValueError("轉出的 $ 會和公式外框混淆")
    return m


def _inline(m):
    out = _math(m)
    if "$" in CODE.sub("", out) or "\\" in CODE.sub("", out):
        raise ValueError("行內片段去掉外框後會變義")
    return out


def _walk(text, disp, inl):
    def r(x):
        if x["disp"] is not None:
            return disp(x["disp"], x[0])
        if x["inl"] is not None and "\\" in x["inl"]:
            return inl(x["inl"], x[0])
        return x[0]
    return SEG.sub(r, text)


FRONT = re.compile(r"\A---\n.*?\n---[ \t]*(?:\n|\Z)", re.S)
LEAD = re.compile(r"[ \t]*(?:(?:>|[-*+]|\d+[.)])[ \t]+)*$")                      # 這之後就是該行（或清單項）開頭
BLOCK = re.compile(r"[ \t]*(?:[#>+=~|:-]|\d+[.)])")                              # 放在開頭會變標題、引用、清單、表格
SPAN = re.compile(r"\*|~~|<[a-zA-Z/!?]|\]\(|!?\[|(?<!\w)_|_(?!\w)|&#?\w+;|\bhttps?:")   # 放在行內會變斜體、標籤、連結


def _clash(text, a, b, out, inline):
    """轉出的字放回 markdown 會不會變成語法（公式外框去掉後就沒有保護）。會 → 不轉。"""
    la, lb = text.rfind("\n", 0, a) + 1, text.find("\n", b)
    before, after = text[la:a], text[b:len(text) if lb < 0 else lb]
    if "|" in before + after and out.count("|") != text[a:b].count("|"):   # 表格列：多一個 | 就多一欄
        return True
    if not inline:
        return False
    f = FRONT.match(text)
    bare = CODE.sub("", re.sub(r"\*\*[^*]+\*\*", "", out))
    return bool((f and a < f.end()) or SPAN.search(bare)
                or (LEAD.fullmatch(before) and BLOCK.match(out))
                or (before[-1:] and before[-1:] in "`*_~[]<!\\&" + "$" or after[:1] and after[:1] in "`*_~($"))


def convert(text):
    def r(x):
        disp = x["disp"] is not None
        m = x["disp"] if disp else x["inl"]
        if m is None or "\\" not in CODE.sub("", m):   # 已無 LaTeX 標記 → 再跑一次不動它
            return x[0]
        try:
            out = "$$%s$$" % _math(m) if disp else _inline(m)
        except ValueError:
            return x[0]
        return x[0] if _clash(text, x.start(), x.end(), out, not disp) else out
    return SEG.sub(r, text)


OPS = set("".join(SYM.values())) - set(" *\\…□") | set("&^=<>|+")   # 驗證時連運算符號的順序一起比


def _skeleton(m, converted):
    """去標記後的字與運算符號序列。與 _Parser 各寫各的，才驗得出對方的錯。"""
    kept = []
    if not converted:
        m = CODE.sub(lambda x: kept.append(x[0]) or chr(PUA + len(kept) - 1), m)
        m = re.sub(r"\\\\(\[[\d.]+(pt|em|ex|mm)\])?", " ", m)
        rx = re.compile(r"\\begin\{cases\}((?:(?!\\begin\{cases\}|\\end\{cases\}).)*)\\end\{cases\}", re.S)
        while rx.search(m):
            m = rx.sub(lambda x: " %s " % re.sub(r"(?<!\\)&", " ", x[1]), m)
        extra = {"overline": "¬", "xrightarrow": "→", "xleftarrow": "←"}
        m = CMD.sub(lambda x: {**TABLE, **extra}.get(x[0][1:], " "), m)
        m = re.sub("[%s-%s]" % (chr(PUA), chr(PUA + 0xFFFD)), lambda x: kept[ord(x[0]) - PUA], m)
    return "".join(c for c in m if c in OPS or re.match(r"[^\W_]", c))


def _literal(a):
    """\\texttt 內文 → 應有的字面值；判斷不了 → None（verify 一律當成不過）。與 _code_text 各寫各的。"""
    a = a.replace("\\\\", "\1")
    for w in sorted(TABLE, key=len, reverse=True):
        a = re.sub(r"\\%s(?![a-zA-Z])(\{\}|\s*)" % w, lambda _, w=w: "\0" if TABLE[w] == "\\" else TABLE[w], a)
    a = re.sub(r"\\([\^~])\{\}", r"\1", a)
    a = re.sub(r"\\([{}_$%#& ])", r"\1", a)
    return None if "\\" in a or "\1" in a else a.replace("\0", "\\")


def _group(s, i):
    """s[i]=='{' → (內文, 結尾後位置)；不配對 → ValueError。"""
    d = 0
    for j in range(i, len(s)):
        d += (s[j] == "{") - (s[j] == "}")
        if d == 0:
            return s[i + 1:j], j + 1
    raise ValueError("大括號不配對")


def _codes(text):
    """依序列出每段程式碼的字面值（圍欄除外）；None＝判斷不了。"""
    out = []

    def math(m, whole):
        i = 0
        rx = re.compile(r"`[^`\n]+`|\\texttt\s*(?=\{)")
        while True:
            k = rx.search(m, i)
            if not k:
                return whole
            if k[0][0] == "`":
                out.append(k[0][1:-1])
                i = k.end()
            else:
                try:
                    a, i = _group(m.replace("\\{", "\ue001\ue001").replace("\\}", "\ue002\ue002"), k.end())
                except ValueError:
                    return whole
                out.append(_literal(a.replace("\ue001\ue001", "\\{").replace("\ue002\ue002", "\\}")))

    def r(x):
        if x["code"]:
            out.append(x[0][1:-1])
        elif x["disp"] is not None:
            math(x["disp"], "")
        elif x["inl"] is not None and "\\" in x["inl"]:
            math(x["inl"], "")
        return x[0]
    SEG.sub(r, text)
    return out


def verify(old, new):
    """無損：整份檔去標記後的字與運算符號順序相同，且程式碼片段逐字相同。→ None｜第一處不同的說明。"""
    ca, cb = _codes(old), _codes(new)
    for x, y in zip(ca, cb):
        if x is None:
            return "程式碼片段判斷不了，請先手動改寫：新「%s」" % y
        if x != y:
            return "程式碼片段不同：應為「%s」／新「%s」" % (x, y)
    if len(ca) != len(cb):
        return "程式碼片段數不同：%d→%d" % (len(ca), len(cb))
    bars = [[ln.count("|") for ln in t.splitlines() if ln.lstrip().startswith("|")] for t in (old, new)]
    if bars[0] != bars[1]:
        return "表格欄數改變"
    a = _skeleton(_walk(old, lambda m, w: " %s " % _skeleton(m, False), lambda m, w: " %s " % _skeleton(m, False)), True)
    b = _skeleton(new, True)
    if a == b:
        return None
    i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return "第 %d 字起不同：原「%s」／新「%s」" % (i, a[max(0, i - 8):i + 16], b[max(0, i - 8):i + 16])


def residue(new):
    """公式內（程式碼片段除外）還剩的反斜線寫法；`\\^` 這類非字母的也算。"""
    out = []
    rx = re.compile(r"\\(?:[a-zA-Z]+|.|$)", re.S)

    def f(m, w):
        out.extend(rx.findall(CODE.sub("", m)))
        return w
    _walk(new, f, f)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    rc = 0
    for f in a.files:
        p = Path(f)
        old = p.read_text(encoding="utf-8")
        new = convert(old)
        bad = ("殘留指令：%s" % "、".join(sorted(set(residue(new)))) if residue(new) else None) or verify(old, new)
        print("%s %s 字 %d→%d%s" % ("✗" if bad else ("已寫回" if a.apply and new != old else "✓"), f, len(old), len(new), "｜" + bad if bad else ""))
        if bad:
            rc = 4
        elif a.apply and new != old:
            p.write_text(new, encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(main())
