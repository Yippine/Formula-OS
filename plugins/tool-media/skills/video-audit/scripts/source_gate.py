#!/usr/bin/env python3
"""SourceGate — 影片文獻來源分級閘（說明欄文獻檔＋事實行覆蓋＋主來源等級）。

SSOT 判準：videos-contract/references/source-law.formula.md（261120 i122）
讀製作目錄（或版本目錄 vN/）的 publish/sources.md 與 design/script.md：
  S1 檔在     sources.md 有「說明欄複製區」code block 與「查證表」
  S2 分級     事實列主來源 L1／L2；L3 須註「最高可得」；L4／L5 當主來源＝FAIL
  S3 覆蓋     講稿事實行（年份／數字／研究／產品名）都被查證表某列「行」涵蓋
  S4 判定     無 待查／錯誤；原文未取得＝警告
  S5 複製區   事實列主來源 URL 都在複製區；複製區不得出現 L4／L5 URL
  S6 查日     事實列有查日；> 30 天警告
  S7 可信耐久 複製區 URL 不得是百科／個人部落格／社群／影片／短網址／分享頁／追蹤參數；
              新聞網域須標 L3＋最高可得；知名個人部落格限「命名史實」或「最高可得」（i152 R5）
用法：
  source_gate.py DIR [--sources S] [--script S] [--today YYYY-MM-DD] [--json]
exit 1＝任一硬項不過。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

LINE_RE = re.compile(r"^\s*(\d+)\.\s+(.*)$")
TAG_RE = re.compile(r"【[^】]*】")
# 網址遇空白、半形收尾符或任何全形／CJK 標點即截斷（「（」「。」「、」等不得吃進網址）
URL_RE = re.compile(r"https?://[^\s)｜|,\u3000-\u303f\uff00-\uffef\u2018-\u201f]+")
GRADE_RE = re.compile(r"\bL([1-5])\b")
DATE_RE = re.compile(r"(20\d\d)-(\d\d)-(\d\d)")
SIGN_RE = re.compile(r"^Next,|watch \"", re.I)
NUM_WORDS = r"(?:hundred|thousand|million|billion|percent|eighteen|twenty|thirty|forty|fifty|dozen)"
FACT_RE = re.compile(
    rf"(?<!\d)(?:19|20)\d\d(?!\d)|\d|\b{NUM_WORDS}\b|\b(?:research(?:ers)?|stud(?:y|ies)|paper|tested|test of)\b|"
    r"\b(?:Claude|ChatGPT|OpenAI|Anthropic|GPT-?\d*|MCP|Gemini|Google|NCSC|OWASP)\b", re.I)
TYPES = ("事實", "機制推論", "本人經驗", "隱喻", "示意")
BAD_VERDICT = ("待查", "錯誤")
STALE_DAYS = 30
# S7 CredDurableLaw
LOW_DOMAINS = ("wikipedia.org", "wikiwand.com", "baike.baidu.com", "baike.com", "medium.com", "substack.com",
               "blogspot.com", "wordpress.com", "dev.to", "hashnode.dev", "juejin.cn", "jianshu.com", "csdn.net",
               "zhihu.com", "quora.com", "reddit.com", "stackoverflow.com", "news.ycombinator.com",
               "youtube.com", "youtu.be", "bilibili.com", "tiktok.com", "x.com", "twitter.com", "facebook.com",
               "threads.net", "instagram.com", "linkedin.com", "pixnet.net", "vocus.cc", "matters.town")
EPHEMERAL = ("bit.ly", "t.co", "tinyurl.com", "goo.gl", "reurl.cc", "lnkd.in", "google.com/search", "bing.com/search",
             "vertexaisearch", "chatgpt.com/share", "chat.openai.com/share", "claude.ai/share", "g.co/gemini",
             "gemini.google.com/share", "perplexity.ai", "webcache.googleusercontent")
NEWS_DOMAINS = ("techcrunch.com", "fortune.com", "theverge.com", "reuters.com", "apnews.com", "bbc.", "cnn.com",
                "nytimes.com", "wired.com", "arstechnica.com", "bloomberg.com", "cnbc.com", "venturebeat.com",
                "businessinsider.com", "theinformation.com", "axios.com", "ithome.com.tw", "technews.tw")
FAMOUS_BLOGS = ("simonwillison.net", "karpathy.github.io", "lilianweng.github.io", "paulgraham.com",
                "colah.github.io", "jalammar.github.io")


def _host(u: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", u).lower()


def cred_issues(u: str, row_json: str) -> tuple[list[str], list[str]]:
    """回（硬錯, 警告）。row_json＝該 URL 所屬查證列（無則空字串）。"""
    h, hard, warn = _host(u), [], []
    dom = h.split("/")[0]
    if any(e in h for e in EPHEMERAL) or re.search(r"[?&](utm_|fbclid|gclid)", u):
        hard.append(f"不耐久連結（短網址／分享頁／搜尋頁／追蹤參數）：{u}")
    elif any(dom == d or dom.endswith("." + d) for d in LOW_DOMAINS):
        hard.append(f"低可信來源進複製區（百科／部落格／社群／影片，改附原始出處）：{u}")
    elif any(d in dom for d in NEWS_DOMAINS) and not ("L3" in row_json and "最高可得" in row_json):
        hard.append(f"新聞網域須標 L3 並註「最高可得：理由」（先找官方公告）：{u}")
    elif any(dom.endswith(d) for d in FAMOUS_BLOGS) and not ("命名史實" in row_json or "最高可得" in row_json):
        warn.append(f"知名個人部落格只限命名史實或最高可得，請註明：{u}")
    return hard, warn


def _expand(s: str) -> list[int]:
    out = []
    for part in re.split(r"[,，、\s]+", s.strip()):
        m = re.match(r"^(\d+)\s*[-–~]\s*(\d+)$", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            out += list(range(min(a, b), max(a, b) + 1))
        elif part.isdigit():
            out.append(int(part))
    return out


def section(text: str, name: str) -> str | None:
    m = re.search(rf"^##\s*{re.escape(name)}[^\n]*\n", text, re.M)
    if not m:
        return None
    rest = text[m.end():]
    nxt = re.search(r"^##\s", rest, re.M)
    return rest[: nxt.start()] if nxt else rest


def parse_table(sec: str) -> list[dict]:
    rows, head = [], None
    for ln in sec.splitlines():
        ln = ln.strip()
        if not ln.startswith("|"):
            continue
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if head is None:
            head = cells
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        rows.append(dict(zip(head, cells + [""] * (len(head) - len(cells)))))
    return rows


def script_fact_lines(script: Path) -> dict[int, str]:
    text = script.read_text(encoding="utf-8")
    body = section(text, "講稿") or text
    out = {}
    for ln in body.splitlines():
        m = LINE_RE.match(ln)
        if not m:
            continue
        n, raw = int(m.group(1)), m.group(2)
        if "【AI】" in raw:
            continue
        en = TAG_RE.sub("", raw.split("‖")[0]).strip()
        if not en or SIGN_RE.search(en):
            continue
        if FACT_RE.search(en):
            out[n] = en
    return out


def resolve(d: Path, a) -> dict:
    src = Path(a.sources) if a.sources else d / "publish" / "sources.md"
    if not a.sources and not src.is_file():   # 傳製作目錄 → 取最新有 sources.md 的 vN
        vs = sorted((p for p in d.glob("v*/publish/sources.md")), key=lambda p: int(re.sub(r"\D", "", p.parts[-3]) or 0))
        if vs:
            src = vs[-1]
    base = src.parent.parent if src.is_file() else d
    scr = Path(a.script) if a.script else base / "design" / "script.md"
    return {"sources": src, "script": scr}


def run(d: Path, a) -> dict:
    p = resolve(d, a)
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    res = {"dir": str(d), "paths": {k: str(v) for k, v in p.items()}, "gates": {}, "warn": []}
    g = res["gates"]
    if not p["sources"].is_file():
        g["S1_檔在"] = {"ok": False, "issues": [f"缺 {p['sources']}"]}
        res["hard_fail"] = ["S1_檔在"]
        return res
    text = p["sources"].read_text(encoding="utf-8")
    copy_sec, table_sec = section(text, "說明欄複製區"), section(text, "查證表")
    m = re.search(r"```[^\n]*\n(.*?)```", copy_sec or "", re.S)
    copy = m.group(1) if m else ""
    s1 = [] if m else ["缺「說明欄複製區」code block"]
    if table_sec is None:
        s1.append("缺「查證表」")
    g["S1_檔在"] = {"ok": not s1, "issues": s1}
    rows = parse_table(table_sec or "")
    s2, s4, s5, s6, covered = [], [], [], [], set()
    copy_urls = {u.rstrip(".") for u in URL_RE.findall(copy)}
    for r in rows:
        lines = _expand(r.get("行", ""))
        covered.update(lines)
        tag = f"行 {r.get('行', '?')}"
        typ = r.get("類型", "").strip()
        if typ not in TYPES:
            s2.append(f"{tag} 類型「{typ}」不在 {'/'.join(TYPES)}")
            continue
        verdict = r.get("判定", "")
        if any(b in verdict for b in BAD_VERDICT):
            s4.append(f"{tag} 判定＝{verdict}")
        elif "未取得" in verdict:
            res["warn"].append(f"{tag} 原文未取得：發布前人工開瀏覽器補驗")
        aux_urls = URL_RE.findall(r.get("輔助", ""))
        aux_low = GRADE_RE.findall(r.get("輔助", ""))
        if aux_low and any(int(x) >= 4 for x in aux_low):
            for u in aux_urls:
                if u.rstrip(".") in copy_urls:
                    s5.append(f"{tag} 低等級輔助 URL 進了複製區：{u}")
        if typ != "事實":
            continue
        gm = GRADE_RE.search(r.get("等級", ""))
        main_urls = URL_RE.findall(r.get("主來源", ""))
        if not gm:
            s2.append(f"{tag} 事實列缺等級")
        else:
            lv = int(gm.group(1))
            if lv >= 4:
                s2.append(f"{tag} 主來源 L{lv}（社群／個人）不可當主來源")
            elif lv == 3 and "最高可得" not in json.dumps(r, ensure_ascii=False):
                s2.append(f"{tag} 主來源 L3 須註「最高可得：理由」")
        if not main_urls:
            s2.append(f"{tag} 事實列主來源無 URL")
        for u in main_urls:
            if u.rstrip(".") not in copy_urls:
                s5.append(f"{tag} 主來源未進複製區：{u}")
        dm = DATE_RE.search(r.get("查日", ""))
        if not dm:
            s6.append(f"{tag} 缺查日")
        elif (today - dt.date(*map(int, dm.groups()))).days > STALE_DAYS:
            res["warn"].append(f"{tag} 查日距今 > {STALE_DAYS} 天，發布前重查")
    g["S2_分級"] = {"ok": not s2, "issues": s2}
    facts = script_fact_lines(p["script"]) if p["script"].is_file() else {}
    miss = {n: t for n, t in facts.items() if n not in covered}
    # 無講稿（無旁白的卡點／圖片池片、僅 script.tts.md 的舊故事片）且 frontmatter exempt: personal → S3 豁免（i239）
    no_script_exempt = (not p["script"].is_file()) and bool(re.search(r"^exempt:\s*personal\s*$", text, re.M))
    if no_script_exempt:
        res["warn"].append("無 design/script.md，依 exempt: personal 豁免 S3 覆蓋")
    g["S3_覆蓋"] = {"ok": not miss and (p["script"].is_file() or no_script_exempt),
                  "issues": ([] if (p["script"].is_file() or no_script_exempt) else [f"缺講稿 {p['script']}"]) +
                            [f"行 {n} 未列：{t[:50]}" for n, t in miss.items()],
                  "fact_lines": sorted(facts)}
    g["S4_判定"] = {"ok": not s4, "issues": s4}
    g["S5_複製區"] = {"ok": not s5, "issues": s5, "urls": len(copy_urls)}
    g["S6_查日"] = {"ok": not s6, "issues": s6}
    s7 = []
    for u in sorted(copy_urls):
        rj = " ".join(json.dumps(r, ensure_ascii=False) for r in rows if u in json.dumps(r, ensure_ascii=False))
        h7, w7 = cred_issues(u, rj)
        s7 += h7
        res["warn"] += w7
    if not any(r.get("類型", "").strip() == "事實" for r in rows) and "exempt: personal" not in text:
        res["warn"].append("查證表無事實列：若屬個人沉澱／故事片，frontmatter 寫 exempt: personal（PersonalExempt）")
    g["S7_可信耐久"] = {"ok": not s7, "issues": s7}
    res["rows"] = len(rows)
    res["hard_fail"] = [k for k, v in g.items() if not v["ok"]]
    return res


def show(r: dict) -> None:
    print(f"## SourceGate：{r['dir']}")
    for k, v in r["gates"].items():
        print(f"  {k}：{'過' if v['ok'] else '不過'} {'／'.join(v['issues'][:12])}")
    for w in r.get("warn", []):
        print(f"  ⚠ {w}")
    print(f"  VERDICT：{'PASS' if not r['hard_fail'] else 'FAIL ' + '、'.join(r['hard_fail'])}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dir")
    ap.add_argument("--sources")
    ap.add_argument("--script")
    ap.add_argument("--today", help="測試用：覆寫今天日期")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    r = run(Path(a.dir), a)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        show(r)
    return 1 if r["hard_fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
