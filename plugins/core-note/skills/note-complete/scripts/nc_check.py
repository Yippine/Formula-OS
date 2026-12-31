#!/usr/bin/env python3
"""nc_check.py — note-complete 產物驗收（唯讀、零 LLM、零寫入）。

只驗程式判得了的：欄位、層級與完成雜湊、連結、四槽字樣、簡體字、網址開不開得了、有沒有做過獨立抽驗。
驗不了的（交 references/verify-brief.md 的抽驗代理）：漏主概念、一篇混多主題、網址打得開但不支持該句。

用法：nc_check.py [--out DIR ...] [--source-hash H] [--expect N] [--no-net] [--no-verify] [--aicore-root R] [--json]
  --out 省略＝掃 ai-core 各容器 references/ 的補完帳；--expect＝至少該有幾份原文（預設 1，防空輸入假通過）
  --no-net／--no-verify＝略過網址／抽驗紀錄檢查，輸出會標明「未驗」，不可當全過
網址：死＝404／410／查無主機（算失敗）；擋＝其他打不開（無法判定，只列出）。
退出碼：0 全過｜2 參數｜4 有不過｜5 找不到任何補完帳。
"""
import argparse
import concurrent.futures as cf
import json
import re
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import nc_ledger as L
from nc_ledger import verify_problem

NEED = ("title", "status", "created", "level", "derived_from", "persona")
NEED_IN_NOTES = ("domain", "tags")
URL = re.compile(r"https?://[^\s<>\"'`）」』】，。；、]+")
WIKI = re.compile(r"\[\[([^\]|#]+)")
MDLINK = re.compile(r"\]\((?!https?:|#|mailto:)([^)#]+\.md)[^)]*\)")
SLOTS = {"定義": r"定義|是什麼", "機制": r"機制|原理|怎麼運作|為什麼|步驟|做法",
         "例": r"(?<!反)(?<!比)(?<!慣)例", "反例": r"反例|不適用|例外|限制|失效|邊界"}
SPLIT_HEAD = "## 已分化"
UNREAD_MARK = "僅見搜尋摘要"
# 繁體文章也會用、但 s2t 會轉掉的字（不算簡體）
TW_OK = set("台只才里后干面准云松岳余制布了游占升吃周群床污秘線温晒栗谷板卷采家冲凶刮厘咸奸姜尸志恒拐挂向梁汇注烟杰托于划表并症舍鑒霉幸伙佣佔致系历念愿仆扎折斗朴杆欲沈漓獲着繮肴胡艷蔑蘇蠟赞辟郁酸鈎雇須呆叹同回姪弦恤撑昆熏痴背岩峰裏粽綫蹤闢隻")


def probe(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) link-check"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return "ok", str(r.status)
    except urllib.error.HTTPError as e:
        return ("dead" if e.code in (404, 410) else "blocked"), str(e.code)
    except urllib.error.URLError as e:
        gone = isinstance(e.reason, socket.gaierror) and e.reason.errno == socket.EAI_NONAME
        return ("dead" if gone else "blocked"), type(e.reason).__name__
    except Exception as e:  # 壞網址、斷線、逾時：無法判定，不當死連結
        return "blocked", type(e).__name__


def s2t_convert():
    try:
        import opencc
        return opencc.OpenCC("s2t").convert
    except Exception:
        return None


def has_key(fm, key):
    """純量或清單有值才算；不用 YAML 解析器（零第三方依賴）。"""
    m = re.search(r"^%s\s*:[ \t]*(.*)\n((?:[ \t]*-[ \t]+\S.*\n?|[ \t]+\S.*\n?)*)" % re.escape(key), fm + "\n", re.M)
    return bool(m and (m.group(1).strip().strip("'\"") not in ("", "[]", "null", "~") or m.group(2).strip()))


def link_names(text):
    wiki = [x.strip() for x in WIKI.findall(text)]
    return {Path(x).name.removesuffix(".md") for x in wiki}, [urllib.parse.unquote(x) for x in MDLINK.findall(text)]


def check_note(path, state, src_stem, notes, digest, stems, root, conv):
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    fm, body = L.split_fm(text)
    bad = []
    if not fm:
        return ["沒有 frontmatter"]
    need = NEED + (NEED_IN_NOTES if (root / "notes") in path.parents else ())
    miss = [k for k in need if not has_key(fm, k)]
    if miss:
        bad.append("缺欄 " + "、".join(miss))
    level = L.fm_value(fm, "level")
    if SPLIT_HEAD in body and state == "split":      # 再拆過的母篇：連到至少兩篇子檔即可
        kids = {n + ".md" for n in link_names(body.split(SPLIT_HEAD, 1)[1])[0]} & {Path(n).name for n in notes}
        if len(kids) < 2 or level != "split":
            bad.append("已分化母篇沒連到至少兩篇子檔，或 level 不是 split")
        return bad
    if state != "needs-human":
        if L.RANK.get(state, 0) < L.RANK["whole"] or level != state:
            bad.append("層級不符 帳=%s 檔=%s" % (state, level))
        if L.fm_value(fm, "complete_hash") != L.note_hash(path):
            bad.append("完成雜湊不符（寫完又改過，或沒寫）")
    wiki, md = link_names(body)
    dead = sorted(n for n in wiki if n not in stems)
    dead += sorted(m for m in md if not (path.parent / m).exists() and not Path(m).exists())
    if dead:
        bad.append("死內連 " + "、".join(dead[:4]))
    if src_stem not in wiki and src_stem not in {Path(m).stem for m in md}:
        bad.append("沒連回原文")
    if not (wiki | {Path(m).stem for m in md}) - {src_stem, path.stem}:
        bad.append("除了原文沒有連到任何筆記")
    if path.stem not in digest:
        bad.append("總檔沒列")
    lacks = [k for k, rx in SLOTS.items() if not re.search(rx, body)]
    if lacks and "n/a" not in body.lower():
        bad.append("疑缺槽 " + "、".join(lacks))
    if conv:
        sc = sorted({c for c in body if not c.isascii() and c not in TW_OK and conv(c) != c})
        if len(sc) >= 3:
            bad.append("疑簡體 " + "".join(sc[:8]))
    return bad


def check_source(out, rows, key, stems, root, conv, want_verify):
    notes = {n: r["state"] for n, r in L.latest_notes(rows, key).items()}
    src = next(r["source"] for r in L.source_rows(rows, key) if r.get("source"))
    stem = Path(src).stem
    bad, urls, unread, with_url = [], {}, 0, 0
    dg = out / (stem + ".digest.md")
    digest = dg.read_text(encoding="utf-8") if dg.is_file() else ""
    if not digest:
        bad.append([dg.name, "缺整理版總檔"])
    if not any(r.get("event") == "split_done" for r in L.source_rows(rows, key)):
        bad.append([stem, "沒記拆檔完成（split-done）"])
    if not notes:
        bad.append([stem, "帳上沒有任何產物"])
    for n, state in notes.items():
        p = out / n
        if not p.is_file():
            bad.append([n, "帳上有、檔不在"])
            continue
        text = p.read_text(encoding="utf-8")
        bad += [[n, m] for m in check_note(p, state, stem, notes, digest, stems, root, conv)]
        found = {u.rstrip(").,") for u in URL.findall(text)}
        with_url += bool(found)
        unread += text.count(UNREAD_MARK)
        for u in found:
            urls.setdefault(u, []).append(n)
    if want_verify:
        why = verify_problem(rows, key)
        if why:
            bad.append([stem, why])
    return {"source": src, "source_hash": key, "notes": len(notes), "with_url": with_url,
            "complete": sum(L.RANK.get(s, 0) >= 2 for s in notes.values()),
            "needs_human": sum(s == "needs-human" for s in notes.values()),
            "unread_claims": unread, "bad": bad}, urls


def main(argv=None):
    ap = argparse.ArgumentParser(prog="nc_check.py", description="note-complete 產物驗收（唯讀、零 LLM）")
    ap.add_argument("--out", action="append")
    ap.add_argument("--source-hash")
    ap.add_argument("--expect", type=int, default=1)
    ap.add_argument("--no-net", action="store_true")
    ap.add_argument("--no-verify", action="store_true")
    ap.add_argument("--aicore-root")
    ap.add_argument("--json", action="store_true")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return L.USAGE if e.code else L.OK
    root = L.aicore_root(args.aicore_root)
    ledgers = [(d, L.read_ledger(d)) for d in L.ledger_dirs(root, args.out)]
    ledgers = [(d, rows) for d, rows in ledgers if rows]
    if not ledgers:
        return L.fail(args, L.NOT_FOUND, "找不到任何補完帳（%s）" % L.LEDGER)
    stems = {p.stem for p in (root / "notes").rglob("*.md")}
    conv, rows_out, urls = s2t_convert(), [], {}
    for out, rows in ledgers:
        stems |= {p.stem for p in out.glob("*.md")}
        for key in dict.fromkeys(r["source_hash"] for r in rows if r.get("source_hash")):
            if args.source_hash and key != args.source_hash:
                continue
            row, found = check_source(out, rows, key, stems, root, conv, not args.no_verify)
            rows_out.append(row)
            for u, ns in found.items():
                urls.setdefault(u, []).extend(ns)
    net = {"checked": not args.no_net, "total": len(urls), "ok": 0, "dead": [], "blocked": []}
    if not args.no_net and urls:
        with cf.ThreadPoolExecutor(16) as ex:
            for u, (s, why) in zip(urls, ex.map(probe, urls)):
                if s == "ok":
                    net["ok"] += 1
                else:
                    net[s].append([u, why, sorted(set(urls[u]))])
    short = max(0, args.expect - len(rows_out))
    fails = sum(len(r["bad"]) for r in rows_out) + len(net["dead"]) + short
    skipped = [n for n, off in (("網址", args.no_net), ("獨立抽驗", args.no_verify), ("簡體字（缺 opencc）", conv is None)) if off]
    code = L.BLOCKED if fails else L.OK
    if args.json:
        return L.emit(args, {"sources": rows_out, "missing_sources": short, "net": net, "skipped": skipped, "fails": fails}, code)
    for r in rows_out:
        print("%s｜%d 篇、達標 %d、需人看 %d、帶網址 %d、只看摘要未驗 %d 句｜%s" % (
            Path(r["source"]).stem, r["notes"], r["complete"], r["needs_human"], r["with_url"], r["unread_claims"],
            "過" if not r["bad"] else "%d 項不過" % len(r["bad"])))
        for n, m in r["bad"]:
            print("  - %s：%s" % (n, m))
    if short:
        print("只找到 %d／%d 份原文的產物" % (len(rows_out), args.expect))
    if net["checked"]:
        print("網址 %d：開得了 %d、被擋無法判定 %d、死連結 %d" % (net["total"], net["ok"], len(net["blocked"]), len(net["dead"])))
        for k, label in (("dead", "死"), ("blocked", "擋")):
            for u, why, ns in net[k]:
                print("  %s %s %s ← %s" % (label, why, u, "、".join(ns)))
    if skipped:
        print("未驗：" + "、".join(skipped))
    print("SCORE: %d" % fails)
    return code


if __name__ == "__main__":
    sys.exit(main())
