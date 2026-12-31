#!/usr/bin/env python3
"""hub_named.py — NamedHubForwardLaw。

事故：使用者回饋——
judge 只對整段判一次（整段兩邊都有 → ask）、又不認得「personal／work hub」這種中心點名，討論端把指名 work 的指令
改寫成「建議 work 中心……」吞掉，移交只帶公司事項。

本模組（唯讀、無副作用）：
  named_hubs(句)  → 句中「點名中心」的集合：`personal, work hub`、`work 中心`、`個人中心`、`兩中心`……
  split(原話, from_hub) → 逐句（行／句號）切分；點名本中心 → local（本中心必執行）；點名他中心 → forward[他中心]（必逐字送）；
                          點名兩中心 → 兩邊都進。未點名句不在此處理（仍走 judge 關鍵字）。
  gap(原話, from_hub, 已送文字[]) → forward 中沒有逐字出現在任何已送文字的句子 → missing（空白／引用符號正規化後比對）。
  sent_since(中心 ACS 目錄, since_epoch) → 該中心 INBOX.marker 在 since 之後收到的 writer 檔全文（Stop 閘用）。
"""
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path

HUB_ALIAS = {"personal": "personal", "個人": "personal", "work": "work", "工作": "work", "公司": "work"}
_NAME = r"(?:personal|work|個人|工作|公司)"
_HUBW = r"\s*(?:hubs?|中心)"
_SEP = r"\s*(?:[,，、/／&＆+＋]|和|及|與|跟|還有|以及|and)\s*"
# 一串中心名、以 hub／中心 收尾：「personal, work hub」「work 中心」「個人中心」「personal hub 和 work hub」
CHAIN_RE = re.compile(r"(?<![A-Za-z])(%s(?:%s)?(?:%s%s(?:%s)?)*)%s(?![A-Za-z])" % (_NAME, _HUBW, _SEP, _NAME, _HUBW, _HUBW),
                      re.IGNORECASE)
NAME_RE = re.compile(r"(?<![A-Za-z])(%s)(?![A-Za-z])" % _NAME, re.IGNORECASE)
# 「雙中心」不收：卡名「雙中心 Feed 流」會誤中（卡名點名歸 judge 卡判斷）
BOTH_RE = re.compile(r"兩(?:個|邊)?\s*(?:hubs?|中心)|兩邊中心|both\s+hubs|all\s+hubs|所有\s*(?:hubs?|中心)",
                     re.IGNORECASE)
SENT_SPLIT_RE = re.compile(r"(?<=[。！？!?；;])|\n")
TAG_RE = re.compile(r"</?pasted_content[^>]*>")
DIRECTIVE_RE = re.compile(r"請|幫|麻煩|要|迭代|更新|處理|排查|推播|轉|改|查|做|跑|排序|評分|整理|記得|務必|順便")


def _hubs():
    try:
        import hub_route as hr
        return set(hr.hub_list()) or {"personal", "work"}
    except Exception:
        return {"personal", "work"}


_RE_CACHE = {}


def _regexes(hubs):
    """中心名不寫死（ReviewRouteLaw 261119）：hub 帳本新增的中心 id 也當點名名稱；personal／work 另認中文別名。"""
    extra = tuple(sorted(h for h in hubs if h and h.lower() not in HUB_ALIAS))
    if not extra:
        return CHAIN_RE, NAME_RE
    if extra not in _RE_CACHE:
        name = r"(?:personal|work|個人|工作|公司|%s)" % "|".join(re.escape(h) for h in extra)
        chain = re.compile(r"(?<![A-Za-z])(%s(?:%s)?(?:%s%s(?:%s)?)*)%s(?![A-Za-z])" % (name, _HUBW, _SEP, name, _HUBW, _HUBW),
                           re.IGNORECASE)
        _RE_CACHE[extra] = (chain, re.compile(r"(?<![A-Za-z])(%s)(?![A-Za-z])" % name, re.IGNORECASE))
    return _RE_CACHE[extra]


# BackgroundMentionLaw：「我剛才都在忙 work hub」這類背景描述不算點名——
# 中心名前緊接「在／忙／待在／於／從」（可隔「都」「剛才」等副詞已在前）且同一子句（，,）沒有對人的請託詞 → 略過。
BG_PRE_RE = re.compile(r"(?:在|忙|待在|於|從)\s*(?:忙(?:著)?|弄|看|開著)?\s*$")
REQUEST_RE = re.compile(r"請|幫|麻煩|叫|讓|交給|轉給|轉到|送給|送到|交辦|派給")
CLAUSE_CUT_RE = re.compile(r"[，,、]")
# 中心名後緊接該中心的物件（「在 work hub scroll」「於 personal hub cards 檔」）＝講那個中心的東西，仍算點名
HUB_OBJ_RE = re.compile(r"^\s*(?:的\s*)?(?:scroll|cards?|personas?|卷軸|帳本|卡|檔|plain|白話|turn)", re.IGNORECASE)


def _background(sentence, m):
    """中心名 m 只是背景描述（在忙／剛才在 X）→ True。"""
    head = CLAUSE_CUT_RE.split(sentence[:m.start()])[-1]
    tail = CLAUSE_CUT_RE.split(sentence[m.end():], 1)[0]
    return bool(BG_PRE_RE.search(head)) and not HUB_OBJ_RE.match(tail) and not REQUEST_RE.search(head + tail)


def named_hubs(sentence, hubs=None):
    hubs = hubs or {"personal", "work"}
    out = []
    if BOTH_RE.search(sentence):
        out.extend(sorted(hubs))
    chain_re, name_re = _regexes(hubs)
    low = {h.lower(): h for h in hubs}
    for m in chain_re.finditer(sentence):
        if _background(sentence, m):
            continue
        for n in name_re.findall(m.group(1)):
            h = HUB_ALIAS.get(n.lower(), HUB_ALIAS.get(n)) or low.get(n.lower())
            if h in hubs and h not in out:
                out.append(h)
    return out


def sentences(text):
    text = TAG_RE.sub("", text or "")
    return [s.strip() for s in SENT_SPLIT_RE.split(text) if s and s.strip() and not s.strip().startswith(">")]


def split(text, from_hub, hubs=None):
    hubs = set(hubs or _hubs()) | ({from_hub} if from_hub else set())
    segs, forward, local = [], {}, []
    for s in sentences(text):
        hs = named_hubs(s, hubs)
        if not hs:
            continue
        segs.append({"text": s, "hubs": hs, "directive": bool(DIRECTIVE_RE.search(s))})
        for h in hs:
            if h == from_hub:
                local.append(s)
            else:
                forward.setdefault(h, []).append(s)
    return {"from_hub": from_hub, "segments": segs, "forward": forward, "local": local}


def norm(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = re.sub(r"(?m)^\s*>+\s?", "", s)
    return re.sub(r"\s+", "", s)


def gap(text, from_hub, sent_by_hub, hubs=None):
    """sent_by_hub：{中心: [已送全文...]}（或 list＝不分中心）→ {missing: {中心: [句]}, ok}。"""
    sp = split(text, from_hub, hubs)
    missing = {}
    for h, ss in sp["forward"].items():
        pool = sent_by_hub if isinstance(sent_by_hub, list) else (sent_by_hub or {}).get(h, [])
        blob = "\n".join(norm(x) for x in pool)
        miss = [s for s in ss if norm(s) not in blob]
        if miss:
            missing[h] = miss
    return {"from_hub": from_hub, "forward": sp["forward"], "local": sp["local"], "missing": missing, "ok": not missing}


def sent_since(acs_dir, since):
    """中心 ACS 目錄 INBOX.marker 中 ts ≥ since（epoch 秒）的 writer 檔全文。"""
    out = []
    d = Path(acs_dir)
    try:
        rows = (d / "INBOX.marker").read_text(encoding="utf-8").splitlines()[-200:]
    except OSError:
        return out
    for r in rows:
        p = r.split("\t")
        if len(p) < 3:
            continue
        try:
            t = datetime.fromisoformat(p[0]).timestamp()
        except ValueError:
            continue
        if t < since - 5:
            continue
        try:
            out.append((d / p[2]).read_text(encoding="utf-8"))
        except OSError:
            continue
    return out


def hub_dirs():
    """{中心名: 中心 ACS 目錄}（正式中心）。"""
    import session_views as sv
    out = {}
    for h, acss in (sv.formal_hubs() or {}).items():
        for a in acss:
            try:
                d = sv.acs_dir_of(a)[0]
            except RuntimeError:
                continue
            if (d / "SESSION.md").is_file():
                out[h] = d
    return out


def gap_live(text, from_hub, since):
    """Stop 閘入口：他中心 INBOX 自 since 起收到的 writer 檔 → gap。"""
    dirs = hub_dirs()
    sent = {h: sent_since(d, since) for h, d in dirs.items() if h != from_hub}
    r = gap(text, from_hub, sent, hubs=set(dirs) or None)
    r["acs"] = {h: d.name for h, d in dirs.items()}
    return r


if __name__ == "__main__":
    import sys
    print(json.dumps(split(sys.stdin.read(), sys.argv[1] if len(sys.argv) > 1 else None), ensure_ascii=False, indent=1))
