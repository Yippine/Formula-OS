#!/usr/bin/env python3
"""question_map.py — 子卡白話塊與 T1 原題號（Q 行）的對位；hub_intake／hub_render／plain-write 共用同一判準。

規則：
  R1 有 `<!-- t1: Qn -->` 以註記為準；註記破損、同題標兩塊、標了 T1 沒有的題號 → 不對位。
  R2 沒註記的 Q 塊沿用同號題；同號兩塊 → 不對位。
  R3 標題明顯是同輪別題＝該輪重排：該塊不對位，其餘沒註記的塊要標題像自己那題才對位。標題只用來否決，不用來另找候選。
  R4 T1 沒有 Q 行（或沒有 T1）→ 直接用註記或白話題號。
"""
import re
from collections import Counter
from pathlib import Path

import hub_kinds as hk

QUESTION_RE = re.compile(r"Q(?:(\d+)\.)?(\d+)")
BLOCK_ID_RE = re.compile(r"[A-Z](?:(\d+)\.)?\d+")
MARK_START_RE = re.compile(r"^\s*<!--\s*t1\b", re.I)
MARK_RE = re.compile(r"<!--\s*t1:\s*Q([0-9]+)\s*-->")
MOVED_MIN, OWN_MIN = 0.5, 0.2   # 像別題的門檻；已知重排時像自己那題的門檻


def question_key(item, turn):
    m = QUESTION_RE.fullmatch(item or "")
    if m and (m[1] is None or int(m[1]) == int(turn)):
        return "Q%d" % int(m[2])


def take_question(b):
    """取下標題下的註記 → b["question"]：Qn；破損或同塊多個＝空字串（不可退回顯示號）；沒註記＝不設。"""
    marks, end = [], 0
    for i, line in enumerate(b["lines"]):
        if not line.strip():
            continue
        if not MARK_START_RE.match(line):
            break
        marks.append(line.strip())
        end = i + 1
    if marks:
        b["lines"] = b["lines"][end:]
        m = MARK_RE.fullmatch(marks[0])
        b["question"] = "Q%d" % int(m[1]) if m and len(marks) == 1 else ""


def _grams(title):
    t = re.sub(r"[\W_]+", "", hk.bare_title(title).lower())
    return {t[i:i + 2] for i in range(len(t) - 1)} or ({t} if t else set())


def _sim(a, b):
    """兩段標題的雙字重疊率（以短者為分母）。"""
    ga, gb = _grams(a), _grams(b)
    return len(ga & gb) / min(len(ga), len(gb)) if ga and gb else 0.0


def _heads(raw):
    """T1 → {Qn: 標題}；同號出現兩次 → None。"""
    heads = {}
    for key, title, _ in hk.t1_questions(raw or ""):
        heads[key] = title if key not in heads else None
    return heads


def _unmarked(rows, heads, shifted):
    """沒註記的 (題號, 塊) → 可沿用同號題者（R2、R3）。"""
    same = Counter(t for t in heads.values() if t)
    judged = []
    for key, b in rows:
        own = _sim(b["title"], heads.get(key) or "")
        other = max([_sim(b["title"], t) for k, t in heads.items() if t and k != key] or [0.0])
        moved = other >= MOVED_MIN and other > own
        shifted = shifted or moved
        judged.append((key, b, own, moved))
    for key, b, own, moved in judged:
        if key not in heads:   # T1 沒有這號：討論端補充的項目，只有白話這塊可指
            ok = not moved
        else:
            ok = heads[key] and same[heads[key]] == 1 and not moved and (not shifted or own >= OWN_MIN)
        if ok:
            yield key, b


def question_index(blocks, turn, raw):
    """→ {Qn: 塊｜None}。None＝有塊但無法唯一對應。"""
    heads, marked, plain, shifted = _heads(raw), [], [], False
    for b in blocks:
        bid = BLOCK_ID_RE.fullmatch(b["id"] or "")
        if not bid or (bid[1] and int(bid[1]) != int(turn)):
            continue
        shown, mark = question_key(b["id"], turn), b.get("question")
        if mark is not None:
            shifted = shifted or bool(shown and mark != shown)   # 顯示號與原題號已脫鉤
            if mark and (not heads or heads.get(mark)):
                marked.append((mark, b))
        elif shown:
            plain.append((shown, b))
    index = {}
    for key, b in marked:
        index[key] = b if key not in index else None
    claimed, counts = set(index), Counter(k for k, _ in plain)
    for key, b in _unmarked(plain, heads, shifted):
        if key not in claimed:   # 註記為準
            index[key] = b if counts[key] == 1 else None
    return index


def unresolved(blocks, turn, raw):
    """要靠題號轉述、卻對不上唯一一題的塊 → [塊]。"""
    index = question_index(blocks, turn, raw)
    out = []
    for b in blocks:
        mark = b.get("question")
        key = question_key(b["id"], turn) if mark is None else mark
        if (mark is not None or key) and index.get(key) is not b:
            out.append(b)
    return out


def gate(body, acs_dir, src):
    """plain-write 寫入閘：子卡白話有塊對不上 T1 題號 → 拒絕並說明怎麼標。中心白話另行流水編號，不檢查。"""
    m = re.fullmatch(r"(\d+)-ai\.md", Path(src).name)
    if not m or acs_dir is None:
        return
    import session_views as sv
    if sv.hub_plain_template(acs_dir):
        return
    import hub_intake as hi
    blocks = hi.parse_plain(body)
    bad = {id(b): b for b in unresolved(blocks, int(m[1]), Path(src).read_text(encoding="utf-8"))}
    for b in blocks:   # 註記不在標題正下方：收件與轉述都讀不到
        if b["id"] and any(MARK_START_RE.match(l) for l in b["lines"]):
            bad[id(b)] = b
    if bad:
        raise RuntimeError("白話塊對不上 T1 的題號：%s。在塊標題下一行標 <!-- t1: Q3 -->（3＝T1 的題號，每題只標一塊）；"
                           "不是轉寫 T1 題目的塊不要標，改用 T1 沒用到的題號"
                           % "；".join("%s %s" % (b["id"], hk.bare_title(b["title"])[:24]) for b in bad.values()))
