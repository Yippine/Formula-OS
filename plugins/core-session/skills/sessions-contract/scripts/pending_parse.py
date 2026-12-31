#!/usr/bin/env python3
"""pending_parse.py — T1 `⊢ 待裁／待批` 行 → 一筆待裁（decision_ledger 用；自該檔拆出）。

定義：嚴格寫法＝建議與問題同一行、前面有分隔號；寬鬆寫法（loose，i70）＝「問題？rec＝」或建議寫在緊接的子彈。
規則：先試嚴格再試寬鬆，嚴格讀得到的結果不變；兩種都沒有建議 → None。test=tests/test_todo_items.py、test_decision_ledger.py
"""
import re

PEND_RE = re.compile(r"^\s*⊢\s*待(?:裁|批)(?!延續)\s*[:：]?\s*(?P<rest>.*)$")
ID_HEAD_RE = re.compile(r"^\[?(?P<id>D\d+\.\d+|D\d{1,2})(?![\d.])\]?\s*")
LIST_ID = r"\[?D\d+(?:\.\d+)?\]?"
MULTI_HEAD_RE = re.compile(
    rf"{LIST_ID}(?:(?:(?<=\])(?=\[)|\s*(?:[、，,／/+＋；;]|以及|及|與|和)\s*|\s+){LIST_ID})+"
    r"(?:\s*共?[一二兩三四五六七八九十百\d]+題)?[。.]?"
)
EMPTY_RE = re.compile(r"(?:無(?:（本輪沒有）)?|沒有|（無）|本輪無|none|—)[。.！!]?", re.I)
LINK_RE = re.compile(r"\[[^\]]+\]\((?:[^()]|\([^()]*\))+\)")
FORWARD_RE = re.compile(r"\[[^|｜\]]+[|｜][^|｜\]]+[|｜]\s*D\d+(?:\.\d+)?\s*\]\([^)]+\)\s*轉列")
ORIGINAL_SUFFIX_RE = re.compile(r"[|｜]\s*D\d+\.\d+\s*[:：]\s*[＝=]原文$")
POINTER_TURN_RE = re.compile(
    r"(?:(?:（舊題）|\(舊題\))\s*)?(?:→\s*)?看\s*turn\s*\d+"
    r"(?:\s*(?:（[^（）？?]+\.md[` ]*）|\([^()？?]+\.md[` ]*\)))?\s*[。.]?",
    re.I,
)
RANGE_COUNT = r"共?[一二兩三四五六七八九十百\d]+題"
RANGE_SUMMARY_RE = re.compile(
    r"\[?D\d+\.\d+\s*(?:[–\-~～]\s*(?:D\d+\.\d+|\d+)|[到至]\s*D\d+\.\d+)\]?"
    rf"(?:\s*(?:{RANGE_COUNT}|（{RANGE_COUNT}）|\({RANGE_COUNT}\)))?"
    rf"\s*(?:[。.]?|{POINTER_TURN_RE.pattern}|(?:→\s*)?詳表見\s*(?:turn\s*\d+|[^\s，,；;。？?→｜|]+)[。.]?)",
    re.I,
)
# 符號區間開頭（D5.1–D5.5、D5.1-3）不論後面接什麼都不當推薦項，避免彙整行搶走細項編號。
SYMBOL_RANGE_HEAD_RE = re.compile(r"\[?D\d+\.\d+\s*[–\-~～]\s*D?\d")
TAG_RE = re.compile(r"^(?:\[\s*#(?P<a>[\w-]+)[^\]]*\]|#(?P<b>[\w-]+))\s*(?:（[^）]{0,12}卡）)?\s*")
LOOSE_REC_RE = re.compile(r"(?:(?<=[？?！!])|^\s*-\s+\*{0,2})(?:rec|推薦|建議)(?![A-Za-z])\*{0,2}\s*[＝=:：]\s*")   # i70：「問題？rec＝」與換行子彈
REC_RE = re.compile(r"(?:→\s*|(?<=[：:｜|；;，,（(—。\s]))(?:rec|推薦)(?![A-Za-z])\s*[＝=:：]?\s*")
ALT_RE = re.compile(r"\s*[|｜]\s*alt(?![A-Za-z])\s*[＝=:：]?\s*")


def bullets(lines, i):
    """第 i 行下面緊接的子彈（`+` 行與空行不中斷，同 t1_source）。"""
    out = []
    for x in lines[i + 1:]:
        if re.match(r"\s*-\s+", x):
            out.append(x)
        elif x.strip() and not x.startswith("+"):
            break
    return out


def _extract_head(rest, turn):
    """剝掉開頭的 D 編號、#tag、冒號 → (did|None, inferred, cat|None, body)。"""
    did, inferred = None, True
    im = ID_HEAD_RE.match(rest)
    if im:
        raw = im.group("id")
        did, inferred = (raw, False) if "." in raw else ("D%d.%d" % (turn, int(raw[1:])), True)
        rest = rest[im.end():]
    tm = TAG_RE.match(rest)
    cat = (tm.group("a") or tm.group("b")) if tm else None
    if tm:
        rest = rest[tm.end():]
    rest = re.sub(r"^[:：]\s*", "", rest)
    if did is None:   # 「⊢ 待裁: D602.1 問題」：編號寫在冒號後
        im = ID_HEAD_RE.match(rest)
        if im:
            raw = im.group("id")
            did, inferred = (raw, False) if "." in raw else ("D%d.%d" % (turn, int(raw[1:])), True)
            rest = re.sub(r"^[:：]\s*", "", rest[im.end():])
    return did, inferred, cat, rest


def is_skip_pending(rest):
    """空白、區間彙整（D5.1–D5.5）、指路行（看 turn N）→ 不算待裁項。"""
    s = (rest or "").strip()
    pointer = ID_HEAD_RE.sub("", s).lstrip("：: ")
    link = ORIGINAL_SUFFIX_RE.sub("", s)
    body = ID_HEAD_RE.sub("", link.strip("［］ ").strip()).strip("［］ ：:").strip()
    return (not s or bool(RANGE_SUMMARY_RE.fullmatch(s)) or bool(POINTER_TURN_RE.fullmatch(pointer))
            or bool(EMPTY_RE.fullmatch(s)) or bool(LINK_RE.fullmatch(body))
            or bool(MULTI_HEAD_RE.fullmatch(s)) or bool(FORWARD_RE.fullmatch(body)))


def parse_pending(line, turn, k, subs=()):
    """`⊢ 待裁` 行（建議可寫在緊接的子彈 subs）→ dict(id, id_inferred, cat, q, rec, alt, loose)｜None（無 rec／區間指路行不算推薦項）。"""
    m = PEND_RE.match(line)
    if not m:
        return None
    rest = m.group("rest")
    # 到／至只用於未解析列的彙整判斷，含建議的列沿用 dev 的解析方式。
    if SYMBOL_RANGE_HEAD_RE.match(rest.strip()):
        return None
    did, inferred, cat, rest = _extract_head(rest, turn)
    rm, loose = REC_RE.search(rest), False
    if not rm:
        loose, rm = True, LOOSE_REC_RE.search(rest)
        if not rm:
            hit = next((x for x in subs if LOOSE_REC_RE.match(x)), None)
            if hit is None:
                return None
            rest = rest.rstrip() + "\n" + hit
            rm = re.compile(LOOSE_REC_RE.pattern, re.M).search(rest, rest.index("\n") + 1)
    if not rm or not rest[:rm.start()].strip():
        return None
    q = rest[:rm.start()].strip().rstrip("—-–｜|，,；;：:（(").strip()
    tail = rest[rm.end():]
    am = ALT_RE.search(tail)
    rec, alt = (tail[:am.start()], tail[am.end():]) if am else (tail, None)
    return {"id": did or "D%03d.%d" % (turn, k), "id_inferred": inferred, "cat": cat,
            "q": q, "rec": rec.strip(), "alt": alt.strip() if alt else None, "loose": loose}


def unparsed_pending(line, turn, subs=()):
    """`⊢ 待裁／待批` 行若非區間／看 turn N 指路行、且 parse_pending 解析不出 → dict(id, cat, q, unparsed=True)；否則 None。"""
    m = PEND_RE.match(line)
    if not m:
        return None
    rest = m.group("rest")
    if is_skip_pending(rest) or parse_pending(line, turn, 1, subs) is not None:
        return None
    did, _inferred, cat, body = _extract_head(rest, turn)
    return {"id": did, "cat": cat, "q": body.strip(), "unparsed": True}
