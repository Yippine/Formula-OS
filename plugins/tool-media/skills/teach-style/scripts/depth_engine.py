#!/usr/bin/env python3
"""CompleteDepthEngine — 教學片深度判斷（夠深／過薄→併題）。

SSOT 判準：teach-style/references/complete-depth-engine.formula.md
讀講稿（`N. EN ‖ 中` 行格式＋【靜 Xs】）算可量化特徵，對照閾值給 verdict；
帶 --slate 時依發片帳本 prereqs 圖列出可併的相鄰原子主題。
D8 概念演化鏈（i114）：講稿 `## 概念演化鏈` 段宣告「前身／邊界／接手」三欄並標講稿行號，
引擎核對時間節點、出處與講稿行是否真的唸到。

用法：
  depth_engine.py SCRIPT.md [SCRIPT2.md ...] [--slate video-slate.yaml] [--topic T-C6] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

WPM = 142  # PaceLaw 實測含停頓（production-bible-v6）
TARGET_SEC = (165, 225)  # ≈3 分鐘章節
LEN_WPM = 160  # AtomLengthLaw（i123）：成片實測含停頓語速（v7 兩片：詞數÷160＋【靜】≈ 實際片長 ±3 s）
LEN_SEC = {"target": 180, "warn": 195, "max": 225}  # 原子片約 3 分鐘；3:35＝偏多（警告），4:30＝太多（使用者 261120）
TH = {
    "est_sec_min": 150,       # D1 低於即疑薄
    "aha_min": 4,             # D2 原來如此（機制層）下限（i114 依使用者「工具呼叫片還行」校準 5→4）
    "aha_per_min_min": 1.2,   # D2 密度（i114 校準 1.4→1.2；工具呼叫片原稿 1.63）
    "evidence_min": 4,        # D3 數字／研究／年份錨點
    "goal_link_min": 1,       # D4 主持人第一人稱接回終極目標（i114 降警告級）
    "time_anchor_min": 1,     # D5 時間結構錨點（警告級）
    "recap_ratio_max": 0.10,  # D6 回扣比（LinkRatioLaw）
    "banter_ratio_max": 0.30, # D7 UU 插話比（警告級）
}
HARD = ("D1", "D2", "D8")  # 任一不過＝過薄（i114：D4 降警告、D8 概念演化鏈升硬項）
THIN = ("D1", "D2")  # 只有這兩項不過才建議併題；D8 不過＝補演化鏈段落，不併題

CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫"
NUM_WORDS = r"(?:hundred|thousand|million|billion|trillion|percent|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|dozen|half)"
LINE_RE = re.compile(r"^\s*(\d+)\.\s+(.*)$")
PAUSE_RE = re.compile(r"【靜\s*([\d.]+)\s*s】")
TAG_RE = re.compile(r"【[^】]*】")
EVIDENCE_RE = re.compile(
    rf"\b(?:\d[\d,.]*|{NUM_WORDS}|(?:19|20)\d\d|research(?:ers)?|stud(?:y|ies)|paper|et al)\b", re.I)
YEAR_RE = re.compile(r"\b(?:1[89]\d\d|20\d\d)\b|\b(?:years? ago|back in|was invented|used to|before (?:that|this)|first (?:came|appeared))\b", re.I)
RECAP_RE = re.compile(r"\b(?:remember|last time|we(?:'ve| have)? (?:seen|learned)|as we saw)\b", re.I)
GOAL_RE = re.compile(r"\bmy (?:own )?(?:AI|agent|assistant|system|skills?|setup|team|bot)\b|"
                     r"\bI (?:once|built|made|set up|use|run|stopped|started|tried|gave|wrote|keep|hand)\b", re.I)
QUOTE_RE = re.compile(r"\"[^\"]*\"|“[^”]*”|「[^」]*」")
SIGN_RE = re.compile(r"^Next,|watch \"", re.I)
# D8 概念演化鏈：- 前身：…｜時間：2023-06｜出處：URL｜行：8-10
LINEAGE_KEYS = ("前身", "邊界", "接手")
LINEAGE_RE = re.compile(r"^\s*-\s*(前身|本體|邊界|接手)\s*[:：](.*)$")
LN_RE = re.compile(r"行\s*[:：]\s*([\d\s,，、\-–]+)")
DATE_RE = re.compile(r"(?<!\d)(?:1[0-9]|20)\d\d(?!\d)")
SRC_RE = re.compile(r"https?://\S+|公認史實")
SPOKEN_YEAR_RE = re.compile(r"(?<!\d)(?:1[0-9]|20)\d\d(?!\d)|\b(?:nineteen|twenty)[- ](?:ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\b", re.I)
LIMIT_RE = re.compile(r"\b(?:can(?:'|’)?t|cannot|couldn(?:'|’)?t|never|only|limit\w*|fail\w*|break\w*|problem|risk\w*|cost\w*|slow\w*|wrong|trick\w*|weak\w*|downside|catch|but)\b", re.I)
HANDOFF_ZH_RE = re.compile(r"下一步|下一格|下一個|下一集|下一關|Pit|接手|接著|於是|因此|所以(?:大家|工程師|研究者|人們)|解法|解決|標準|協定|防護|改用|換成|後來")
HANDOFF_RE = re.compile(r"\b(?:next|that(?:'|’)s why|so (?:people|engineers|companies|researchers|labs)|fix\w*|solution|standard|instead|took over|answer(?:ed)? (?:to|it)|came along|built|invented|protocol|guard\w*)\b", re.I)


def _cjk(s: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", s))


def parse_script(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    fm = {}
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if m:
        for ln in m.group(1).splitlines():
            if ":" in ln and not ln.startswith(" "):
                k, v = ln.split(":", 1)
                fm[k.strip()] = v.strip().strip('"')
    body = text.split("## 講稿", 1)[1] if "## 講稿" in text else text
    body = re.split(r"\n## (?!講稿)", body, maxsplit=1)[0]
    lines, pauses = [], 0.0
    for raw in body.splitlines():
        for p in PAUSE_RE.findall(raw):
            pauses += float(p)
        mm = LINE_RE.match(raw)
        if not mm or "‖" not in mm.group(2):
            continue
        en, zh = mm.group(2).split("‖", 1)
        zh_first = _cjk(en) > _cjk(zh)
        if zh_first:   # voice_lang: zh 講稿＝中文在前，英文在 ‖ 後
            en, zh = zh, en
        speaker_ai = "【AI】" in en
        en = TAG_RE.sub("", en).replace("／", " ").strip()
        if not en:
            continue
        lines.append({"n": int(mm.group(1)), "ai": speaker_ai, "en": en, "zh": zh.strip(), "zh_first": zh_first})
    aha = 0
    for ln in text.splitlines():
        if "原來如此" in ln:
            aha = max(aha, sum(ln.count(c) for c in CIRCLED))
    return {"fm": fm, "lines": lines, "pauses": pauses, "aha_declared": aha, "lineage": parse_lineage(text)}


def _expand(spec: str) -> list[int]:
    out = []
    for part in re.split(r"[,，、\s]+", spec.strip()):
        m = re.match(r"^(\d+)\s*[-–]\s*(\d+)$", part)
        if m:
            out += list(range(int(m.group(1)), int(m.group(2)) + 1))
        elif part.isdigit():
            out.append(int(part))
    return out


def parse_lineage(text: str) -> dict:
    """讀 `## 概念演化鏈` 段：前身／邊界／接手 三必填欄＋選填「本體」（可多行同欄，行號合併；一行多組「行：」皆收）。"""
    if "## 概念演化鏈" not in text:
        return {}
    sec = re.split(r"\n## ", text.split("## 概念演化鏈", 1)[1], maxsplit=1)[0]
    out: dict = {}
    for ln in sec.splitlines():
        m = LINEAGE_RE.match(ln)
        if not m:
            continue
        f = out.setdefault(m.group(1), {"text": "", "lines": []})
        f["text"] += m.group(2)
        for lm in LN_RE.finditer(m.group(2)):   # 同一欄可多組「行：」
            f["lines"] += _expand(lm.group(1))
    return out


def lineage_check(p: dict) -> dict:
    """D8：①前身＋時間節點＋出處且講稿唸出年份 ②邊界≥2 行且講到做不到 ③接手講到下一個概念。"""
    by_n = {l["n"]: l["en"] for l in p["lines"]}
    res = {}
    body = p.get("lineage", {}).get("本體")   # 選填：有寫就驗行號存在，沒寫不擋
    if body:
        be = [n for n in body["lines"] if n in by_n]
        res["本體"] = {"ok": bool(be), "issues": [] if be else ["未標講稿行或行號不存在"], "lines": body["lines"]}
    for k in LINEAGE_KEYS:
        f = p.get("lineage", {}).get(k)
        if not f:
            res[k] = {"ok": False, "issues": ["未宣告"], "lines": []}
            continue
        ens = [by_n[n] for n in f["lines"] if n in by_n]
        issues = [] if ens else ["未標講稿行或行號不存在"]
        if k == "前身":
            if not DATE_RE.search(f["text"]):
                issues.append("缺時間節點")
            if not SRC_RE.search(f["text"]):
                issues.append("缺出處")
            if ens and not any(SPOKEN_YEAR_RE.search(e) for e in ens):
                issues.append("講稿沒唸出年份")
        elif k == "邊界":
            if len(ens) < 2:
                issues.append("至少 2 行（上下限／優缺點）")
            if ens and not any(LIMIT_RE.search(e) for e in ens):
                issues.append("沒講到做不到之處")
        elif ens and not any(HANDOFF_RE.search(e) or HANDOFF_ZH_RE.search(e) for e in ens):
            issues.append("沒講下一個概念怎麼接手")
        res[k] = {"ok": not issues, "issues": issues, "lines": f["lines"]}
    return res


def measure(p: dict, aha_override: int | None = None) -> dict:
    lines = p["lines"]
    words = sum(len(l["en"].split()) for l in lines)
    est = words / WPM * 60 + p["pauses"]
    content = [l for l in lines if not SIGN_RE.search(l["en"])]
    host = [l for l in content if not l["ai"]]
    ev = sum(len(EVIDENCE_RE.findall(l["en"])) for l in content)
    goal = [l["n"] for l in host if GOAL_RE.search(QUOTE_RE.sub("", l["en"]))]
    time_a = [l["n"] for l in content if YEAR_RE.search(l["en"])]
    recap = [l["n"] for l in content if RECAP_RE.search(l["en"])]
    banter = sum(1 for l in content if l["ai"])
    aha = aha_override if aha_override is not None else p["aha_declared"]
    n = max(len(content), 1)
    met = {
        "words": words, "est_sec": round(est, 1), "aha": aha,
        "est_len_sec": round(words / LEN_WPM * 60 + p["pauses"], 1),
        "aha_per_min": round(aha / (est / 60), 2) if est else 0,
        "evidence": ev, "goal_link_lines": goal, "time_anchor_lines": time_a,
        "recap_lines": recap, "recap_ratio": round(len(recap) / n, 2),
        "banter_ratio": round(banter / n, 2),
    }
    checks = {
        "D1": met["est_sec"] >= TH["est_sec_min"],
        "D2": aha >= TH["aha_min"] and met["aha_per_min"] >= TH["aha_per_min_min"],
        "D3": ev >= TH["evidence_min"],
        "D4": len(goal) >= TH["goal_link_min"],
        "D5": len(time_a) >= TH["time_anchor_min"],
        "D6": met["recap_ratio"] <= TH["recap_ratio_max"],
        "D7": met["banter_ratio"] <= TH["banter_ratio_max"],
    }
    checks["D9"] = met["est_len_sec"] <= LEN_SEC["max"]   # AtomLengthLaw：過長＝拆題或砍，不是過薄
    lin = lineage_check(p)
    checks["D8"] = all(v["ok"] for v in lin.values())
    met["lineage"] = lin
    hard_fail = [k for k in HARD if not checks[k]]
    too_long = not checks["D9"]
    soft_fail = [k for k in checks if k not in HARD and k != "D9" and not checks[k]]
    if met["est_len_sec"] > LEN_SEC["warn"] and not too_long:
        soft_fail.append("D9")   # 3:15–3:45 偏多：警告
    verdict = "過薄" if hard_fail else ("過長" if too_long else ("夠深（有警告）" if soft_fail else "夠深"))
    gap_sec = max(0, TARGET_SEC[0] - met["est_sec"])
    gap_aha = max(0, TH["aha_min"] - aha)
    thin = [k for k in THIN if not checks[k]]
    over = met["est_len_sec"] > LEN_SEC["warn"]
    cut_sec = max(0, round(met["est_len_sec"] - LEN_SEC["target"])) if over else 0
    return {"metrics": met, "checks": checks, "hard_fail": hard_fail, "soft_fail": soft_fail,
            "too_long": too_long, "verdict": verdict,
            "need": {"sec": round(gap_sec), "aha": gap_aha,
                     "cut_sec": cut_sec, "cut_words": round(cut_sec * LEN_WPM / 60),
                     "merge_atoms": max(1, -(-gap_aha // 2)) if thin else 0,
                     "lineage": [k for k, v in lin.items() if not v["ok"]]}}


def neighbors(slate_path: Path, topic: str) -> list[dict]:
    import yaml
    data = yaml.safe_load(slate_path.read_text(encoding="utf-8"))
    items = {i["id"]: i for i in data.get("items", []) if isinstance(i, dict) and i.get("section") == "topics"}
    me = items.get(topic)
    if not me:
        return []
    ch, mine, d0 = me.get("channel"), set(me.get("prereqs") or []), me.get("depth") or 0
    out = []
    for tid, it in items.items():
        if tid == topic or it.get("channel") != ch:
            continue
        pr = set(it.get("prereqs") or [])
        rel = []
        if tid in mine:
            rel.append("前備")
        if topic in pr:
            rel.append("後繼")
        if abs((it.get("depth") or 0) - d0) > 1:
            continue  # 只併相鄰層，遠層屬另一章
        shared = {x for x in mine & pr if (items.get(x) or {}).get("depth", 0) > 0}  # 共根 depth0 不算同源
        if shared:
            rel.append("同源:" + ",".join(sorted(shared)))
        if rel:
            out.append({"id": tid, "title": it.get("title"), "kind": it.get("kind"),
                        "depth": it.get("depth"), "rel": rel,
                        "score": 3 * ("後繼" in rel) + 2 * ("前備" in rel) + len(shared)})
    return sorted(out, key=lambda x: (-x["score"], x.get("depth") or 0))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("scripts", nargs="+")
    ap.add_argument("--slate")
    ap.add_argument("--topic", help="單一講稿時覆寫 frontmatter topic")
    ap.add_argument("--aha", type=int, help="人工核定的機制層原來如此數（覆寫自報）")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    results = []
    for s in a.scripts:
        p = parse_script(Path(s))
        r = measure(p, a.aha)
        r["script"] = s
        topic = a.topic or p["fm"].get("topic")
        r["topic"] = topic
        if a.slate and topic and r["need"]["merge_atoms"]:
            r["merge_candidates"] = neighbors(Path(a.slate), topic)[:6]
        results.append(r)
    if a.json:
        print(json.dumps(results, ensure_ascii=False, indent=1))
    else:
        for r in results:
            m = r["metrics"]
            print(f"## {r['script']}（{r['topic']}）→ {r['verdict']}")
            print(f"  est {m['est_sec']}s｜len {m['est_len_sec']}s｜aha {m['aha']}（{m['aha_per_min']}/min）｜evidence {m['evidence']}｜"
                  f"goal {len(m['goal_link_lines'])}｜time {len(m['time_anchor_lines'])}｜recap {m['recap_ratio']}｜banter {m['banter_ratio']}")
            print(f"  hard_fail={r['hard_fail']} soft_fail={r['soft_fail']} need={r['need']}")
            for k, v in m["lineage"].items():
                print(f"  D8 {k}：{'過' if v['ok'] else '不過'} 行 {v['lines']} {'／'.join(v['issues'])}")
            for c in r.get("merge_candidates", []):
                print(f"   - 併題候選 {c['id']} {c['title']}（{c['kind']}，depth {c['depth']}，{'／'.join(c['rel'])}）")
    return 1 if any(r["hard_fail"] or r.get("too_long") for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
