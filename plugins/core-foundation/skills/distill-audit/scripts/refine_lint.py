#!/usr/bin/env python3
"""refine-lint（RefineGate 量測器；SSOT＝formula-contract RefineLaw）。

  rs(f) = patch + forbid + enum + prose + quote + log （規則海分數，只算 NL 行；patch／log 連 formula 行一起算）
    patch  行含 yyMMdd 且帶律名／原話／交辦痕跡      → 事故補丁（應進 cases.ndjson）
    forbid NL 行以 ❌ 起頭                          → 逐案禁令
    enum   NL 條列／表格列且含規範詞（禁／一律／必須…） → 正面表列條文
    quote  NL 行含「使用者…原話」或長引號            → 事故原話入律文
    log    律文行（非 code fence）含 yyMMdd／turn・中心編號／使用者引號原話／「使用者說・大怒」敘述
                                                     → 流水帳（formula-contract R2 無時間性；應進 cases／lessons 帳本）
  nl = NL 字數 /（NL＋formula 字數）

用法：
  refine_lint.py scan [--json] [--top 40] [--sort log] 全 FOS 排行（skills md＋人格帳本 yaml；--sort 依分項）
  refine_lint.py gate [--staged|--changed] [--json] 與 HEAD 比：任一檔 rs 變大 → exit 2（h43 提交閘用）
  refine_lint.py file PATH...                       單檔量測
  refine_lint.py wrap OLD NEW [--json]               包殼偵測：舊白話塞進 \\text{}（原樣，或換幾個符號但中文字數沒少）且 nl 驟降 → exit 2
  refine_lint.py drap [--skill N...] [--json]       skill-def-template 四格（定義／規則／架構／流程）缺哪格；|R|>7 警告
  refine_lint.py dup [--skill PREFIX...] [--json]   跨 skill 重複（唯讀）：同一行出現在 ≥3 個 skill 的字數比；SKILL.md 兩兩相似 ≥0.4 列為合併候選
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
SKILLS = HERE.parents[2]
REPO = HERE.parents[4]
LEDGERS = Path.home() / ".ai-core" / "personas"

DATE = re.compile(r"(?<!\d)2[56](?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])(?!\d)")
LAW = re.compile(r"[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]+)*(?:Law|Rule|Gate|Guard)")
TRACE = re.compile(r"使用者|原話|交辦|中心|turn|卡\s*\d|D\d{2,}")
NORM = re.compile(r"禁|不得|不准|不可|一律|必須|務必|嚴禁|只准|恆|應該|不要")
ITEM = re.compile(r"^\s*(?:[-*+]\s|\d+[.)、]\s*|\|)")
QUOTE = re.compile(r"(使用者[^。]{0,12}(?:原話|說|：)|原話[：:]|「[^」]{15,}」|『[^』]{15,}』)")  # 『』同計：防換標點逃分（R6）
LOG = re.compile(  # 流水帳：時間戳／對話編號／原話／情緒敘述（formula-contract R2）
    r"(?<!\d)2[56](?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])(?!\d)"
    r"|[（(][^）)\n]{0,20}?(?:中心|turn|卡|ACS)\s*#?\d{2,}[^）)\n]{0,12}[）)]"
    r"|(?:中心|turn)\s*#?\d{3,}"
    r"|使用者[^。\n]{0,8}[「『“]"
    r"|使用者(?:說|大怒|動怒|生氣|抱怨|警告|再次|第.次)|大怒")
FENCE = re.compile(r"^\s*(```|~~~)")


def classify(text: str):
    """yield (kind, line)；kind ∈ {F, N, C}（formula／NL／code）。"""
    in_f = in_c = False
    for line in text.splitlines():
        s = line.strip()
        if FENCE.match(line):
            in_c = not in_c
            yield "C", line
            continue
        if in_c:
            yield "C", line
            continue
        if in_f:
            yield "F", line
            if s.endswith("$$"):
                in_f = False
            continue
        if s.startswith("$$"):
            yield "F", line
            if not (len(s) > 2 and s.endswith("$$")):
                in_f = True
            continue
        if s.startswith("---") or not s:
            continue
        yield "N", line


def measure_text(text: str) -> dict:
    m = {"patch": 0, "forbid": 0, "enum": 0, "prose": 0, "quote": 0, "log": 0, "nl_c": 0, "f_c": 0}
    for kind, line in classify(text):
        s = line.strip()
        if kind == "C":
            if DATE.search(s) and LAW.search(s):  # fence 內「律名＋日期」仍是補丁（防藏 fence 逃分，R6）
                m["patch"] += 1
            continue
        if DATE.search(s) and (LAW.search(s) or TRACE.search(s)):
            m["patch"] += 1
        if LOG.search(s):
            m["log"] += 1
        if kind == "F":
            m["f_c"] += len(s)
            continue
        m["nl_c"] += len(s)
        if s.startswith(("❌", "- ❌", "* ❌")):
            m["forbid"] += 1
        elif ITEM.match(line) and NORM.search(s):
            m["enum"] += 1
        elif not s.startswith("#") and NORM.search(s):  # 散文律條（非列表也非 φ）同計：防改寫成段落逃分
            m["prose"] += 1
        if QUOTE.search(s):
            m["quote"] += 1
    m["rs"] = m["patch"] + m["forbid"] + m["enum"] + m["prose"] + m["quote"] + m["log"]
    tot = m["nl_c"] + m["f_c"]
    m["nl"] = round(m["nl_c"] / tot, 2) if tot else 0.0
    return m


def measure_yaml(text: str) -> dict:
    """人格帳本：逐條 text 含規範詞＝規則條文（帳本應先 MECE 成情境，不逐案列規則）。"""
    items = re.findall(r"^\s*(?:-\s+)?text:\s*(.+)$", text, re.M)
    rules = sum(1 for t in items if NORM.search(t))
    return {"patch": 0, "forbid": 0, "enum": rules, "prose": 0, "quote": 0, "log": 0, "rs": rules, "items": len(items), "nl": 1.0}


def _skip(p: str) -> bool:
    return ("/archived/" in p or p.endswith(".plain.md") or re.search(r"/cases[./]", p)
            or "/resources/ledgers/" in p or "/__pycache__/" in p)


def measure_path(p: Path) -> dict:
    t = p.read_text(encoding="utf-8", errors="replace")
    return measure_yaml(t) if p.suffix in (".yaml", ".yml") else measure_text(t)


def scan(top: int, as_json: bool, sort: str = "rs") -> int:
    rows = []
    for p in sorted(SKILLS.rglob("*.md")):
        if _skip(str(p)):
            continue
        m = measure_path(p)
        if m["rs"]:
            rows.append((str(p.relative_to(REPO)), m))
    if LEDGERS.is_dir():
        for p in sorted(LEDGERS.glob("*/ledgers/*.yaml")):
            m = measure_path(p)
            if m["rs"]:
                rows.append(("~/" + str(p.relative_to(Path.home())), m))
    rows.sort(key=lambda r: (-r[1][sort], -r[1]["rs"]))
    tot = {k: sum(r[1][k] for r in rows) for k in ("patch", "forbid", "enum", "quote", "log", "rs")}
    if as_json:
        print(json.dumps({"total": tot, "files": len(rows), "rows": [{"path": a, **b} for a, b in rows]},
                         ensure_ascii=False))
        return 0
    print(f"規則海總分 rs={tot['rs']}（patch {tot['patch']}｜forbid {tot['forbid']}｜enum {tot['enum']}｜quote {tot['quote']}｜log {tot['log']}）｜{len(rows)} 檔")
    print("| rs | patch | forbid | enum | quote | log | nl | 檔 |\n|---|---|---|---|---|---|---|---|")
    for a, b in rows[:top]:
        print(f"| {b['rs']} | {b['patch']} | {b['forbid']} | {b['enum']} | {b['quote']} | {b['log']} | {b['nl']} | `{a}` |")
    return 0


TEXT_OPEN = re.compile(r"\\(?:text|texttt|textbf|mathrm)\{")  # 防把識別字移進 \texttt 逃偵測
WRAP_STRIP = re.compile(r"\*\*|`|\\(?=[_{}&%#$])|\s|^[-*+>]+")


def _texts(s: str):
    """formula 行內每個 \\text{…} 的內文（大括號配對）。"""
    for m in TEXT_OPEN.finditer(s):
        i, d = m.end(), 1
        while i < len(s) and d:
            d += {"{": 1, "}": -1}.get(s[i], 0) if s[i - 1] != "\\" else 0
            i += 1
        yield s[m.end():i - 1]


def _norm(s: str) -> str:
    return WRAP_STRIP.sub("", s.strip().lstrip("-*+> "))


CLAUSE = re.compile(r"[；;。：:，,（）()]")


HAN = re.compile(r"[\u4e00-\u9fff]")
MOVED_MIN, MOVED_RATIO = 300, 0.6  # 實測：已收各批最高 0.49，退回的包殼版 0.74 起


def _han(text: str) -> dict:
    """白話行（N）與公式行（F）各有幾個中文字。"""
    n = {"N": 0, "F": 0, "C": 0}
    for k, line in classify(text):
        n[k] += len(HAN.findall(line))
    return n


def wrap_block(old_t: str, new_t: str, min_len: int = 12, ratio: float = 0.4, nl_drop: float = 0.15):
    """包殼偵測（BRIEF-video 禁包殼）：nl 驟降≥nl_drop 且下列任一 → 回 dict，否則 None。
    原樣：舊 NL 子句（≥min_len 字）出現在新檔公式行（\\text{} 內，或沒有 \\text 的整行）的字數占舊 NL ≥ratio
    搬家：白話少掉的中文字（≥MOVED_MIN）有 ≥MOVED_RATIO 又長在公式行裡（換符號、改幾個字也算；真精煉是總量變少）"""
    W = "".join(_norm(t) for k, line in classify(new_t) if k == "F" for t in (_texts(line) if TEXT_OPEN.search(line) else [line]))
    tot = hit = 0
    sample = ""
    for k, s in classify(old_t):
        if k != "N" or s.strip().startswith("#"):
            continue
        for c in CLAUSE.split(s):
            n = _norm(c)
            tot += len(n)
            if len(n) >= min_len and n in W:
                hit += len(n)
                sample = sample or c.strip()
    a, b = measure_text(old_t)["nl"], measure_text(new_t)["nl"]
    r = round(hit / tot, 2) if tot else 0.0
    o, n = _han(old_t), _han(new_t)
    gone, grown = o["N"] - n["N"], n["F"] - o["F"]
    moved = round(grown / gone, 2) if gone >= MOVED_MIN else 0.0
    if a - b >= nl_drop and (r >= ratio or moved >= MOVED_RATIO):
        return {"wrapped": r, "moved": moved, "nl": [a, b], "sample": sample[:60]}
    return None


def wrap(old: str, new: str, as_json: bool) -> int:
    v = wrap_block(Path(old).read_text(encoding="utf-8"), Path(new).read_text(encoding="utf-8"))
    if as_json:
        print(json.dumps({"block": v}, ensure_ascii=False))
    elif v:
        print(f"WrapGate ✗ {new} 舊白話 {v['wrapped']:.0%} 原樣包進 \\text{{}}、少掉的白話有 {v['moved']:.0%} 搬進公式行，nl {v['nl'][0]}→{v['nl'][1]}；例：{v['sample']}")
    return 2 if v else 0


def _git(*a) -> str:
    return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True, timeout=30).stdout


DRAP = {"D": re.compile(r"^##\s*定義", re.M), "R": re.compile(r"^##\s*規則", re.M),
        "A": re.compile(r"^##\s*架構", re.M), "P": re.compile(r"^##\s*(流程|Step)", re.M)}
PHI = re.compile(r"^\$\$\s*R_\{?\d", re.M)


ITERATIONS = ("eternal", "converge", "static")   # skills-contract IterationField；h33 只認得這三個值


def iteration_bad(text: str):
    """frontmatter 的 iteration 值不在允許清單 → 回該值，否則 None（缺欄≡static）。
    寫錯值不會報錯，只會讓 h33 迭代先行永遠不提醒，所以在寫檔與提交時擋。"""
    fm = re.match(r"^---\n(.*?)\n---", text, re.S)
    m = fm and re.search(r"^iteration:[ \t]*([^#\n]*)", fm.group(1), re.M)
    v = m.group(1).strip().strip("'\"") if m else None
    return None if v is None or v in ITERATIONS else (v or "（空）")


def drap_block(new_t: str, old_t: str):
    """SKILL.md 寫入／提交檢查，違反回 dict，否則 None：iteration 值無效；
    DRAP 棘輪（skill-def-template R6）：新 skill（old 空）或已四段者 → 不得缺格／|R|>7 且變多。"""
    it = iteration_bad(new_t)
    if it:
        return {"iteration": "%s 無效，只准 %s（IterationField）" % (it, "／".join(ITERATIONS))}
    miss = [k for k, rx in DRAP.items() if not rx.search(new_t)]
    had = not old_t or not [k for k, rx in DRAP.items() if not rx.search(old_t)]
    k_new, k_old = len(PHI.findall(new_t)), len(PHI.findall(old_t))
    if had and (miss or (k_new > 7 and k_new > k_old)):
        return {"drap_missing": "".join(miss) or "—", "rules": k_new}
    return None


TEX = re.compile(r"\\(?:text|texttt|textbf|textit|mathrm|operatorname)\{")


def tex_block(new_t: str, old_t: str):
    """SymbolLaw 棘輪（formula-contract R4）：公式行已無 LaTeX 排版標記的檔，不得再加回；未轉換的舊檔不擋。"""
    def count(t):
        rows = [ln for k, ln in classify(t) if k == "F"]
        return len(rows), sum(len(TEX.findall(re.sub(r"`[^`]*`", "", ln))) for ln in rows)
    (rows, old), new = count(old_t), count(new_t)[1]
    return {"tex": "公式行多了 %d 個 \\text 類標記，跑 formula-contract/scripts/delatex.py --apply" % new} if rows and not old and new else None


SKILL_MD = re.compile(r"\.claude/skills/[^/]+/SKILL\.md")


def gate(mode: str, as_json: bool) -> int:
    args = ["diff", "--cached", "--name-only"] if mode == "staged" else ["diff", "HEAD", "--name-only"]
    names = _git(*args, "--", ".claude/skills").splitlines()
    if mode != "staged":  # --changed＝同指令 add＋commit：未追蹤新檔也算（h43 再以 commit_scope 收斂）
        names += _git("ls-files", "--others", "--exclude-standard", "--", ".claude/skills").splitlines()
    files = [f for f in dict.fromkeys(names) if f.endswith(".md") and not _skip("/" + f)]
    bad = []
    for f in files:
        new_t = _git("show", f":{f}") if mode == "staged" else (
            (REPO / f).read_text(encoding="utf-8", errors="replace") if (REPO / f).exists() else "")
        if not new_t:
            continue
        old_t = _git("show", f"HEAD:{f}")
        a, b = measure_text(old_t), measure_text(new_t)
        if b["rs"] > a["rs"]:
            d = {k: b[k] - a[k] for k in ("patch", "forbid", "enum", "prose", "quote", "log") if b[k] > a[k]}
            bad.append({"path": f, "rs": [a["rs"], b["rs"]], "up": d})
        v = drap_block(new_t, old_t) if SKILL_MD.fullmatch(f) else None
        for u in (v, tex_block(new_t, old_t)):
            if u:
                bad.append({"path": f, "rs": [a["rs"], b["rs"]], "up": u})
    if as_json:
        print(json.dumps({"block": bad}, ensure_ascii=False))
    for x in bad:
        print(f"RefineGate ✗ {x['path']} rs {x['rs'][0]}→{x['rs'][1]} 增 {x['up']}")
    return 2 if bad else 0


def drap(names: list, as_json: bool) -> int:
    dirs = [SKILLS / n for n in names] if names else sorted(d for d in SKILLS.iterdir() if (d / "SKILL.md").is_file())
    rows = []
    for d in dirs:
        t = (d / "SKILL.md").read_text(encoding="utf-8", errors="replace")
        miss = [k for k, rx in DRAP.items() if not rx.search(t)]
        k = len(PHI.findall(t))
        rows.append({"skill": d.name, "missing": miss, "rules": k, "over": k > 7, "iteration_bad": iteration_bad(t)})
    if as_json:
        print(json.dumps(rows, ensure_ascii=False))
    else:
        full = sum(1 for r in rows if not r["missing"])
        print(f"DRAP 四格齊備 {full}／{len(rows)}")
        for r in rows:
            if r["missing"] or r["over"] or r["iteration_bad"]:
                print(f"  {r['skill']}：缺 {''.join(r['missing']) or '—'}" + ("｜規則 %d>7" % r["rules"] if r["over"] else "")
                      + ("｜iteration 無效：%s" % r["iteration_bad"] if r["iteration_bad"] else ""))
    return 0


DUP_MIN_LINE, DUP_MIN_SKILLS, DUP_PAIR, DUP_N = 30, 3, 0.4, 6
FRONT = re.compile(r"\A---\n.*?\n---\n", re.S)
ENTITY = re.compile(r"(?<![A-Za-z])(?:agent|task|workflow|hub)s?(?![A-Za-z])", re.I)  # 實體名互換後同文也算像
TOKEN = re.compile(r"[A-Za-z_]+|[\u4e00-\u9fff]")


def _shingles(text: str) -> set:
    t = TOKEN.findall(ENTITY.sub("E", text))
    return {tuple(t[i:i + DUP_N]) for i in range(len(t) - DUP_N + 1)}


def dup(prefixes: list, as_json: bool) -> int:
    """相似度只指出該看哪一對，不代表能合併；分母取較短一份，短檔包在長檔裡也看得到。"""
    lines, bodies, where = {}, {}, {}
    for d in sorted(SKILLS.iterdir()):
        if not (d / "SKILL.md").is_file() or (prefixes and not d.name.startswith(tuple(prefixes))):
            continue
        got = []
        for p in sorted(d.rglob("*.md")):
            if _skip("/" + str(p.relative_to(SKILLS))):
                continue
            t = FRONT.sub("", p.read_text(encoding="utf-8", errors="replace"))
            if p == d / "SKILL.md":
                bodies[d.name] = _shingles(t)
            t = re.sub(rf"(?<![\w-]){re.escape(d.name)}(?![\w-])", "{SELF}", t)  # 只換完整名稱，不換進別的字
            norm = (re.sub(r"\s+", " ", x).strip() for x in t.splitlines())
            got += [x for x in norm if len(x) >= DUP_MIN_LINE]
        lines[d.name] = got
        for x in set(got):
            where.setdefault(x, set()).add(d.name)
    total = sum(len(x) for v in lines.values() for x in v)
    rep = sum(len(x) for v in lines.values() for x in v if len(where[x]) >= DUP_MIN_SKILLS)
    names, pairs = sorted(bodies), []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            m = min(len(bodies[a]), len(bodies[b]))
            r = len(bodies[a] & bodies[b]) / m if m else 0.0
            if r >= DUP_PAIR:
                pairs.append({"a": a, "b": b, "ratio": round(r, 2)})
    pairs.sort(key=lambda x: (-x["ratio"], x["a"], x["b"]))
    top = sorted(((len(v), k) for k, v in where.items() if len(v) >= DUP_MIN_SKILLS),
                 key=lambda x: (-(x[0] - 1) * len(x[1]), x[1]))[:20]
    out = {"skills": len(names), "chars": total, "dup_chars": rep,
           "dup_ratio": round(rep / total, 3) if total else 0.0, "pairs": pairs,
           "lines": [{"skills": n, "text": x} for n, x in top]}
    if as_json:
        print(json.dumps(out, ensure_ascii=False))
        return 0
    if not names:
        print("沒有符合的 skill")
        return 0
    print(f"{len(names)} 個 skill｜同一行出現在 ≥{DUP_MIN_SKILLS} 個 skill 的字數 {rep}／{total}（{out['dup_ratio']:.1%}）")
    for x in pairs:
        print(f"  像 {x['ratio']:.2f}  {x['a']} ↔ {x['b']}")
    for n, x in top:
        print(f"  同行 ×{n}  {x[:120]}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["scan", "gate", "file", "drap", "wrap", "dup"])
    ap.add_argument("--skill", nargs="*", default=[])
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--sort", default="rs", choices=["rs", "patch", "forbid", "enum", "prose", "quote", "log"])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--staged", action="store_true")
    g.add_argument("--changed", action="store_true")
    a = ap.parse_args()
    if a.cmd == "scan":
        return scan(a.top, a.json, a.sort)
    if a.cmd == "drap":
        return drap(a.skill, a.json)
    if a.cmd == "dup":
        return dup(a.skill, a.json)
    if a.cmd == "gate":
        return gate("changed" if a.changed else "staged", a.json)
    if a.cmd == "wrap":
        return wrap(*a.paths[:2], a.json)
    for p in a.paths:
        print(p, json.dumps(measure_path(Path(p)), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
