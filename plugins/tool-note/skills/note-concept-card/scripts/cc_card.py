#!/usr/bin/env python3
"""cc_card.py — 概念卡（Concept Card）骨架／欄位檢查／演化鏈匯出（note-concept-card，261122 i152 R5）。

SSOT：note-concept-card/references/concept-card.formula.md
  new    CONCEPT [--slug S] [--out DIR] [--history]  建骨架（--history 加出現朝代／取代沿襲鏈）（欄位填［缺］），印路徑
  check  CARD [--json]                   欄位齊全、每欄簡短、誕生／鼎盛時間有年份、定義者有出處；缺欄列 AutoChain 補法
  lineage CARD                            匯出 teach-style `## 概念演化鏈` 三欄（前身／邊界／接手）草稿
  match  CARD SCRIPT [--json]            卡片↔講稿對得上（CardMatch，261123 i907）：M1 講稿有演化鏈 M2 誕生年份唸出
                                          M3 演化鏈前身＝卡片前身 M4 演化鏈接手＝卡片下一演化／突破點
exit 1＝check／match 未過；exit 2＝檔案錯誤。零 LLM。
欄位 v2（261123 i907 使用者原話：誕生時間、鼎盛時間、功能、用途、場景、上限、下線、邊界、優點、缺點、下一個演化或突破點）：
  舊卡欄名「時期」＝誕生時間、「下一知識點」＝下一演化／突破點（別名照收，不必改檔）；新增鼎盛時間／用途／場景／下線為必填。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

FIELDS = ["誕生時間", "前身", "發明／定義者", "鼎盛時間", "功能", "用途", "場景", "上限", "下限", "邊界",
          "優點", "缺點", "下線", "待解問題", "下一演化／突破點"]
ALIASES = {"時期": "誕生時間", "下一知識點": "下一演化／突破點"}   # 舊卡欄名 → v2 正名
OPTIONAL = ["前備", "完整內容"]
HISTORY = ["出現朝代", "取代／沿襲鏈"]   # 歷史型概念（心靈科學／八字等）另加必填，W23 W37；鼎盛時間 v2 起全卡必填

MAX_CHARS = 120          # 每欄（不含出處 URL）上限：卡片不是論文
MISSING = ("［缺］", "[缺]", "［待查］", "[待查]", "TODO", "")
CHAIN = {               # 缺欄 → AutoChain 補法（formula §4）
    "誕生時間": "note-complete（收集箱原文）→ 仍缺 /task-run -w research",
    "鼎盛時間": "/task-run -w research（何時最盛、為何盛；尚未鼎盛寫「上升中（至 YYYY）」）",
    "用途": "note-complete（拿來解決誰的什麼問題）",
    "場景": "note-complete ≻ /task-run -w research（一兩個具體使用情境）",
    "下線": "/task-run -w research -> compare（退場年份＋被誰取代；仍在用寫「仍在用（YYYY）＋退場訊號」）",
    "前身": "note-prereq（樹內前備）≻ /task-run -w research",
    "發明／定義者": "/task-run -w research（找 L1 論文／官方文件原文）",
    "功能": "note-complete",
    "上限": "/task-run -w research -> compare（同代方案對照找失效點）",
    "下限": "/task-run -w research -> compare（門檻＋觸及廣度）",
    "邊界": "由上限＋下限推導；仍缺 /task-run --sphere thought",
    "優點": "由下限／功能推導",
    "缺點": "由上限推導",
    "待解問題": "/task-run --sphere thought（邊界外最痛的一件）",
    "下一演化／突破點": "/task-run -w research（誰打破此邊界、何時）",
    "出現朝代": "/task-run -w research（典籍首見朝代與年代，標出處）",
    "取代／沿襲鏈": "/task-run -w research -> compare（誰承誰、被誰取代、現況換哪一套）",
}
ROW_RE = re.compile(r"^\|\s*([^|]+?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*$")
URL_RE = re.compile(r"https?://\S+")
YEAR_RE = re.compile(r"(?<!\d)(1[5-9]\d\d|20\d\d)(?!\d)|西元前|公元前|世紀|朝|年代")


def slugify(s: str) -> str:
    s = re.sub(r"[^0-9A-Za-z一-鿿]+", "-", s.strip().lower()).strip("-")
    return s or "concept"


def is_history(text: str) -> bool:
    """frontmatter 有 history: true，或卡內已有任一歷史欄＝歷史型，歷史欄必填。"""
    return bool(re.search(r"^history:\s*true\s*$", text, re.M)) or any(
        re.search(rf"^\|\s*{re.escape(h)}\s*\|", text, re.M) for h in HISTORY)


def skeleton(concept: str, history: bool = False) -> str:
    today = dt.date.today().isoformat()
    rows = "\n".join(f"| {f} | ［缺］ | ［待查］ |" for f in FIELDS + (HISTORY if history else []) + OPTIONAL)
    hist = "history: true\n" if history else ""
    return (f"---\ntitle: \"概念卡：{concept}\"\npersona: fos\ndomain: learning\ntags: [concept-card]\n"
            f"status: draft\ncreated: {today}\nconcept: \"{concept}\"\n{hist}---\n# 概念卡：{concept}\n\n"
            f"## 卡片\n| 欄 | 內容（一兩句） | 出處 |\n|---|---|---|\n{rows}\n")


def parse(text: str) -> dict[str, dict]:
    out = {}
    for ln in text.splitlines():
        m = ROW_RE.match(ln.strip())
        if not m or m.group(1) in ("欄", "---") or set(m.group(1)) <= set("-: "):
            continue
        out[ALIASES.get(m.group(1), m.group(1))] = {"v": m.group(2), "src": m.group(3)}
    return out


def check(text: str) -> dict:
    rows, issues, gaps = parse(text), [], []
    for f in FIELDS + (HISTORY if is_history(text) else []):
        r = rows.get(f)
        if not r or r["v"].strip() in MISSING or "［缺］" in r["v"]:
            gaps.append({"field": f, "chain": CHAIN[f]})
            continue
        body = URL_RE.sub("", r["v"])
        if len(body) > MAX_CHARS:
            issues.append(f"{f} 超過 {MAX_CHARS} 字（{len(body)}）：卡片只放重點，完整內容用 note-link 連出")
    for k in ("誕生時間", "鼎盛時間"):
        t = rows.get(k, {}).get("v", "")
        if t and "［缺］" not in t and not YEAR_RE.search(t):
            issues.append(f"{k}沒有年份或年代")
    o = rows.get("發明／定義者", {})
    if o and "［缺］" not in o.get("v", "") and not (URL_RE.search(o.get("src", "") + o.get("v", "")) or "本人沉澱" in o.get("src", "")):
        issues.append("發明／定義者缺出處 URL（或註「本人沉澱」）")
    return {"ok": not gaps and not issues, "gaps": gaps, "issues": issues}


def lineage(text: str) -> str:
    r = parse(text)
    g = lambda k: r.get(k, {}).get("v", "［缺］")
    src = r.get("發明／定義者", {}).get("src", "") or r.get("誕生時間", {}).get("src", "")
    yr = YEAR_RE.search(g("誕生時間"))
    hist = ""
    if is_history(text):
        hist = f"- 朝代：{g('出現朝代')}｜鼎盛：{g('鼎盛時間')}｜沿襲：{g('取代／沿襲鏈')}｜行：［填講稿行］\n"
    return ("## 概念演化鏈\n" + hist +
            f"- 前身：{g('前身')}｜時間：{yr.group(0) if yr else '［待查］'}（鼎盛 {g('鼎盛時間')}；下線 {g('下線')}）｜出處：{src or '［待查］'}｜行：［填講稿行］\n"
            f"- 邊界：上限＝{g('上限')}；下限＝{g('下限')}；{g('邊界')}｜行：［填講稿行］\n"
            f"- 接手：{g('待解問題')} → {g('下一演化／突破點')}｜行：［填講稿行］\n")


SPLIT_RE = re.compile(r"[，、；。,;（）()\s/／：:「」『』—→＋+|｜]+")
DIGIT_YEAR = re.compile(r"(?<!\d)(1[5-9]\d\d|20\d\d)(?!\d)")


def _terms(v: str) -> list[str]:
    return [t[:4] for t in SPLIT_RE.split(URL_RE.sub("", v)) if len(t) >= 2 and t not in MISSING]


def _grams(v: str) -> set[str]:
    """中文字二元組＋英文 ≥4 字母詞（小寫）：比對用，容許換句話說。"""
    v = URL_RE.sub("", v)
    zh = {a + b for seg in re.findall(r"[一-鿿]+", v) for a, b in zip(seg, seg[1:])}
    return zh | {w.lower() for w in re.findall(r"[A-Za-z]{4,}", v)}


def _overlap(card_v: str, line: str) -> bool:
    g = _grams(card_v)
    need = 1 if len(g) <= 3 else 2
    return not g or sum(x in line.lower() for x in g) >= need


def match(card_text: str, script_text: str) -> dict:
    """CardMatch：卡片與講稿對得上（不是只看卡片自己 PASS）。"""
    r, issues = parse(card_text), []
    if "## 概念演化鏈" not in script_text:
        return {"ok": False, "issues": ["M1 講稿缺 `## 概念演化鏈`（cc_card.py lineage 匯出貼入）"]}
    sec = re.split(r"\n## ", script_text.split("## 概念演化鏈", 1)[1], maxsplit=1)[0]
    line = lambda k: next((ln for ln in sec.splitlines() if re.match(rf"^\s*-\s*{k}[:：]", ln)), "")
    body = script_text.replace(sec, "")
    y = DIGIT_YEAR.search(r.get("誕生時間", {}).get("v", ""))
    if y and y.group(0) not in body:
        issues.append(f"M2 卡片誕生時間 {y.group(0)} 講稿沒唸出（演化鏈外的講稿本文找不到）")
    for code, fld, key in (("M3", "前身", "前身"), ("M4", "下一演化／突破點", "接手")):
        v, ln = r.get(fld, {}).get("v", ""), line(key)
        ts = _terms(v)
        if ts and not _overlap(v, ln):
            issues.append(f"{code} 演化鏈「{key}」與卡片{fld}對不上（卡：{'／'.join(ts[:3])}）→ 依卡片改講稿，或先改卡再重匯 lineage")
    return {"ok": not issues, "issues": issues}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    n = sp.add_parser("new"); n.add_argument("concept"); n.add_argument("--slug"); n.add_argument("--out", default="."); n.add_argument("--history", action="store_true", help="歷史型概念：加出現朝代／取代沿襲鏈兩必填欄")
    c = sp.add_parser("check"); c.add_argument("card"); c.add_argument("--json", action="store_true")
    l = sp.add_parser("lineage"); l.add_argument("card")
    mt = sp.add_parser("match"); mt.add_argument("card"); mt.add_argument("script"); mt.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "new":
        p = Path(a.out) / f"card-{a.slug or slugify(a.concept)}.md"
        if p.exists():
            print(f"已存在：{p}"); return 2
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".md.tmp")
        tmp.write_text(skeleton(a.concept, a.history), encoding="utf-8")
        tmp.replace(p)   # 原子寫入
        print(p); return 0
    p = Path(a.card)
    if not p.is_file():
        print(f"找不到 {p}", file=sys.stderr); return 2
    text = p.read_text(encoding="utf-8")
    if a.cmd == "lineage":
        print(lineage(text)); return 0
    if a.cmd == "match":
        sp_ = Path(a.script)
        if not sp_.is_file():
            print(f"找不到 {sp_}", file=sys.stderr); return 2
        r = match(text, sp_.read_text(encoding="utf-8"))
        if a.json:
            print(json.dumps(r, ensure_ascii=False, indent=1))
        else:
            for i in r["issues"]:
                print(f"  ✗ {i}")
            print(f"## CardMatch：{p.name} ↔ {sp_.name}  {'PASS' if r['ok'] else 'FAIL'}")
        return 0 if r["ok"] else 1
    r = check(text)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        print(f"## ConceptCard：{p.name}  {'PASS' if r['ok'] else 'FAIL'}")
        for gp in r["gaps"]:
            print(f"  缺 {gp['field']} → {gp['chain']}")
        for i in r["issues"]:
            print(f"  ✗ {i}")
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
