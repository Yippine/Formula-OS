#!/usr/bin/env python3
"""TemplateRules：template.yaml `rules` 語意（templates-contract §template.yaml 規則語意）；純函式、唯讀。
由同目錄 template_lint.py 匯入（同 skill，不跨 skill）。check(content, rules) -> [violations]。"""
import re

HAN = re.compile(r"[\u4e00-\u9fff]")
FORMULA_SRC_RE = re.compile(r"2[0-9]{5}[^$]{0,12}?(立|使用者|中心|卡|turn)")
TEXT_OPEN = re.compile(r"\\text[a-z]*\{")


def _text_spans(s):
    """括號配對剖析 \\text{…}（含 \\textbf／\\texttt 等），回傳各內文。"""
    out, i = [], 0
    while True:
        m = TEXT_OPEN.search(s, i)
        if not m:
            return out
        j, depth = m.end(), 1
        while j < len(s):
            c = s[j]
            if c in "{}" and s[j - 1] != "\\":
                depth += 1 if c == "{" else -1
                if not depth:
                    break
            j += 1
        out.append(s[m.end():j])
        i = m.end()


def _prose_spans(blk):
    """要查散文的片段：LaTeX 寫法＝各 \\text 內文；符號寫法（formula-contract SymbolLaw）沒有 \\text → 整塊去掉反引號後以「；」斷段。"""
    return _text_spans(blk) if TEXT_OPEN.search(blk) else re.split("；", re.sub(r"`[^`\n]*`", "`", blk))


def _max_han_run(s):
    best = cur = 0
    for c in s:
        if HAN.match(c):
            cur += 1
            best = max(best, cur)
        elif c not in "，、；：（）「」　 ":   # 標點不斷段（散文判準＝一段連續中文敘述）
            cur = 0
    return best


def formula_check(text):
    """FormulaProseGate：公式內連續中文 > 20 字＝散文（有 \\text{} 看其內文；符號寫法看整塊，反引號與「；」斷段）；$$ 內「yyMMdd＋出處字樣」＝出處未搬表。δ 行豁免。"""
    bad = []
    for blk in re.findall(r"\$\$(.+?)\$\$", text or "", re.S):
        if re.match(r"\s*(?:\\delta|δ)", blk):
            continue
        long = [t for t in _prose_spans(blk) if _max_han_run(t) > 20]
        if long:
            bad.append("formula 散文：公式內連續中文超過 20 字（%d 處，如 %r）→ 理由／原話搬「出處」表" % (len(long), long[0][:24]))
        if FORMULA_SRC_RE.search(blk):
            bad.append("formula 出處入式：$$ 內含日期＋出處字樣 → 搬「出處」表")
    return bad


def _frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---", text or "", re.S)
    return m.group(1) if m else None


def _blocks(lines, head_re):
    """依 head_re 切塊：每塊＝命中行起到下一個 #／## 標題前。"""
    out, cur = [], None
    for l in lines:
        if re.search(head_re, l):
            cur = [l]
            out.append(cur)
        elif cur is not None and re.match(r"^#{1,2}\s", l):
            cur = None
        elif cur is not None:
            cur.append(l)
    return out


def r_head(lines, v, content):
    return [] if lines and re.search(v, lines[0]) else ["首行不符 %s" % v]


def r_any(lines, v, content):
    """逐行比對；以 \\A 開頭者對整份比對（限定檔頭幾行用，逐行比對時 \\A 每行都成立）。"""
    return [] if not v or any(re.search(r, l) for r in v for l in ([content] if r.startswith("\\A") else lines)) else ["缺必要行（任一）：%s" % " ｜ ".join(v)]


def r_all(lines, v, content):
    return ["缺必要行：%s" % r for r in v if not any(re.search(r, l) for l in lines)]


def r_forbid(lines, v, content):
    out = []
    for r in v:
        hit = [l for l in lines if re.search(r, l)]
        if hit:
            out.append("禁用格式 %s（%d 處，如 %r）" % (r, len(hit), hit[0][:30]))
    return out


def _missing(body, nf):
    miss = [f for f in nf.get("all") or [] if not re.search(f, body, re.M)]
    if nf.get("any") and not any(re.search(f, body, re.M) for f in nf["any"]):
        miss.append("（任一）" + " ｜ ".join(nf["any"]))
    return miss


def r_need_field(lines, v, content):
    out = []
    for nf in v:
        for blk in _blocks(lines, nf["block_re"]):
            miss = _missing("\n".join(blk), nf)
            if miss:
                out.append("區塊缺欄位：%r 缺 %s" % (blk[0][:30], "、".join(miss)))
    return out


def r_line_fields(lines, v, content):
    out = []
    for lf in v:
        for l in (l for l in lines if re.search(lf["line_re"], l)):
            miss = [f for f in lf.get("all") or [] if f not in l]
            if miss:
                out.append("行缺欄位標籤：%r 缺 %s" % (l[:30], "、".join(miss)))
    return out


def r_order(lines, v, content):
    rank = {o["label"]: i for i, o in enumerate(v)}
    seen = [next((o["label"] for o in v if re.search(o["re"], l)), None) for l in lines]
    seen = [x for x in seen if x]
    for a, b in zip(seen, seen[1:]):
        if rank[b] < rank[a]:
            return ["區塊順序錯：%s 不可排在 %s 之後（應 %s）" % (b, a, "→".join(o["label"] for o in v))]
    return []


def r_fm(lines, v, content):
    fm = _frontmatter(content)
    miss = [k for k in v if fm is None or not re.search(r"^%s:" % re.escape(k), fm, re.M)]
    return ["frontmatter 缺欄位：%s" % "、".join(miss)] if miss else []


def r_formula(lines, v, content):
    return formula_check(content) if v else []


RULES = (("head_re", r_head), ("need_any_re", r_any), ("need_all_re", r_all), ("forbid_re", r_forbid),
         ("need_field", r_need_field), ("line_fields", r_line_fields), ("order", r_order),
         ("fm_required", r_fm), ("formula", r_formula))


def check(content, rules):
    lines = [l for l in (content or "").split("\n") if l.strip()]
    bad = []
    for key, fn in RULES:
        if rules.get(key):
            bad += fn(lines, rules[key], content)
    return bad
