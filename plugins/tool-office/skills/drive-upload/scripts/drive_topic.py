#!/usr/bin/env python3
"""drive_topic.py — SupersedeLaw 的純函式（261122 自 drive_upload.py 拆出）：檔名 → 原子主題鍵、同主題誰取代誰。
無 IO、無 Drive；drive_upload 以 re-export 保持 `drive_upload.topic_of` 等舊介面。"""
import datetime
import re
from pathlib import Path

TOPIC_VER_RE = re.compile(r"^(?P<base>.+?)[-_](?:v(?P<n>\d+)|(?P<final>final))$", re.I)  # SupersedeLaw：-v{n}／_v{n}／_final
VARIANT_RE = re.compile(r"^[a-z][a-z0-9-]*$", re.I)  # 變體標籤（.av1／.post／.only-s2-s5／.raw），須含字母，排除 v1.2 之類
TITLE_RE = re.compile(r"^(?:\d{6}(?:[|-]\d{3})?|\d{3}) - .+ \| [^|]+$")  # TitleName stem：{yyMMdd} - … ｜ {NNN} - …（SerialFlatLaw 261122）｜舊 {yyMMdd}-{NNN} - … 仍認
TEMP_RE = re.compile(r"(?:^|[-_. ])(?:voice-sample|sample|test|draft|preview|trial|tmp|試聽|測試|草稿|樣本)(?=$|[-_. \d])", re.I)


def topic_of(path):
    """→ dict(dir, suffix, base, rank, variant, temp)；base＝去變體標籤、去版號的 stem。"""
    p = Path(path)
    if TITLE_RE.match(p.stem):  # TitleNameLaw：標題名去序號後整個 stem 就是主題鍵（帶／不帶序號＝同一支影片）
        base = p.stem.split(" - ", 1)[1]   # SerialFlatLaw：序號名無日期 → 主題鍵＝「中 | 英」標題（日期／序號前綴皆不分主題）
        return dict(dir=str(p.parent), suffix=p.suffix.lower(), base=base, rank=1, variant="", temp=False)
    stem, variant = re.sub(r"^(\d{6})-\d{3}-", r"\1-", p.stem), ""  # SerialLaw：序號不分主題
    if "." in stem:
        head, tail = stem.split(".", 1)
        if head and all(VARIANT_RE.match(x) for x in tail.split(".")):
            stem, variant = head, tail
    m = TOPIC_VER_RE.match(stem)
    base, rank = (m.group("base"), float("inf") if m.group("final") else int(m.group("n"))) if m else (stem, 1)
    return {"dir": str(p.parent), "suffix": p.suffix.lower(), "base": base, "rank": rank, "variant": variant,
            "temp": bool(TEMP_RE.search(p.stem))}

VDIR_RE = re.compile(r"^v(\d+)$", re.I)


def vout_version(path):
    """resources/{slug}/vN/out/ 下的正式成品 → N；非此結構、或為中間檔（.main／.v2 等變體、-v{k}≠N 的引擎預覽）→ None。"""
    p = Path(path)
    m = VDIR_RE.match(p.parent.parent.name) if p.parent.name == "out" else None
    if not m:
        return None
    n = int(m.group(1))
    if "." in p.stem:
        return None
    t = TOPIC_VER_RE.match(p.stem)
    if t and not t.group("final") and int(t.group("n")) != n:
        return None
    if not (TITLE_RE.match(p.stem) or _is_slug_stem(t.group("base") if t else p.stem, p.parent.parent.parent.name)):
        return None   # BodyLaw（261122）：-v11body／-body 等引擎中間檔，主幹≠片 slug → 非成品
    return n


def _is_slug_stem(base, slug):
    """主幹＝片 slug，或插入序號的 {yyMMdd}-{NNN}-{rest}（slug＝{yyMMdd}-{rest}）。"""
    if base == slug:
        return True
    m = re.match(r"^(\d{6})-\d{3}-(.+)$", base)
    return bool(m) and f"{m.group(1)}-{m.group(2)}" == slug


def cap_rank(rank, ledger_version):
    """版號以帳本 slate.version 為準：檔名版號高於帳本版（頂層 out/ 殘留的引擎預覽）不得壓過正式成品 → rank 0。"""
    if ledger_version and isinstance(rank, int) and rank > int(ledger_version):
        return 0
    return rank


def _mtime(path, entry):
    try:
        return Path(path).stat().st_mtime
    except OSError:
        try:
            return datetime.datetime.fromisoformat(entry.get("at", "")).timestamp()
        except ValueError:
            return 0.0

def _decide(uni):
    """→ {被取代 path: 取代者 path}。"""
    groups, dirs = {}, {}
    for v in uni.values():
        if v["temp"]:
            continue
        groups.setdefault((v["dir"], v["suffix"], v["base"]), []).append(v)
    out = {}
    for g in groups.values():
        best = max(g, key=lambda v: (not v["variant"], v["rank"], v["mtime"], v["path"]))
        dk = (best["dir"], best["suffix"])
        if dk not in dirs or (dirs[dk]["rank"], dirs[dk]["mtime"]) < (best["rank"], best["mtime"]):
            dirs[dk] = best
        for v in g:
            if v is not best:
                out[v["path"]] = best["path"]
    for v in uni.values():
        if v["temp"] and (v["dir"], v["suffix"]) in dirs:
            out[v["path"]] = dirs[(v["dir"], v["suffix"])]["path"]
    return out
