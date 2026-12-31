"""CueSplitLaw（261125 i263）：一句字幕橫跨「欄位轉場點」（客廳幕邊界／近景切換使字幕欄位置中↔右欄改變）時，
於轉場點最近的詞邊界拆成兩條 cue（前半原欄位、後半新欄位），中英同步拆；字幕整句內不再換位（SubStillLaw 的資料層根治）。
詞級時間用 TTS word-timeline（en）；zh 無詞級時間，只在標點處切、沒有合適標點就兩半都顯示整句（不切斷詞）；zh 與相鄰 cue 共用（zh_carry）者保留原文。"""
from __future__ import annotations

import re

MIN_SIDE = 0.3    # 轉場點離 cue 兩端 < 此值不拆（尾段太短，交給淡出）
MAX_OFF = 0.25   # 英文切在句中時，中文標點離時間比例的上限（占全句）
PUNCT = "，。！？、；：,.!?;:…—～"
CLOSERS = "」』）】》〉)]”’\"'"
_CJK = re.compile(r"[㐀-鿿豈-﫿]")
_nrm = lambda w: re.sub(r"[^a-z0-9一-鿿']+", "", str(w).lower().replace("’", "'"))


def zone_change_times(zone_at, t0: float, t1: float, step: float = 0.05) -> list[float]:
    """回 (t0,t1) 內欄位改變的時間點（取樣步 step，回新欄位起點）。zone_at：t→欄位名。"""
    out, t, prev = [], t0, zone_at(t0)
    while t < t1:
        z = zone_at(t)
        if z != prev:
            out.append(round(t, 3))
            prev = z
        t += step
    return out


def _word_starts(v: dict, words: list) -> list[float]:
    toks = (v.get("en") or "").split()
    ws = [w for w in words if v["t0"] - 0.08 <= w["start_abs_sec"] < v["t1"] and _nrm(w["word"])]
    if toks and len(ws) == len([t for t in toks if _nrm(t)]):
        it = iter(ws)
        return [next(it)["start_abs_sec"] if _nrm(t) else None for t in toks]   # 純標點 token 沒有詞時間
    d = v["t1"] - v["t0"]
    tot = max(1, sum(len(t) for t in toks))
    acc, out = 0, []
    for t in toks:
        out.append(v["t0"] + d * acc / tot)
        acc += len(t)
    return out


def split_en(v: dict, T: float, words: list):
    """回 (en_a, en_b, Ts)：Ts＝後半起點（詞邊界）；找不到可拆處回 None。偏好前一詞以標點結尾。"""
    toks = (v.get("en") or "").split()
    if len(toks) < 2:
        return None
    st = _word_starts(v, words)
    best, bc = None, 1e9
    for i in range(1, len(toks)):
        s = st[i]
        if s is None:
            continue
        c = abs(s - T) - (0.15 if toks[i - 1][-1:] in ",.!?;:，。！？" else 0)
        if c < bc:
            best, bc = i, c
    if best is None:
        return None
    return " ".join(toks[:best]), " ".join(toks[best:]), round(st[best], 3)


def _zh_breaks(zh: str) -> list[int]:
    """可切位置：一串標點（含收引號）之後、下一個字之前；數字裡的 . , : 不算；前後兩半都要有字。"""
    out = []
    for i in range(1, len(zh)):
        a, b = zh[i - 1], zh[i]
        if b in PUNCT or b in CLOSERS or b.isspace():
            continue
        if a.isspace():                                      # 空白：前面是標點、或左右都是中文（以空白斷句）才算
            left = zh[:i].rstrip()[-1:]
            ok = bool(left) and (left in PUNCT or left in CLOSERS or bool(_CJK.match(left) and _CJK.match(b)))
        elif a in CLOSERS:
            ok = zh[:i].rstrip(CLOSERS)[-1:] in tuple(PUNCT)      # 只有「……！」這種收尾才斷，「沙盒」這種引詞不斷
        else:
            ok = a in PUNCT and not (a in ".,:" and b.isascii() and b.isalnum())
        if ok and _nrm(zh[:i]) and _nrm(zh[i:]):
            out.append(i)
    return out


def split_zh(zh: str, frac: float, after_punct: bool = False):
    """只在標點切。回 (a, b)；沒有合適標點回 (zh, "")，由呼叫端兩半都顯示整句。
    after_punct＝英文也切在標點後（語意對得上）→ 取最近的標點；否則標點離時間比例超過 MAX_OFF 就不切。"""
    n = len(zh)
    cand = _zh_breaks(zh)
    if not cand:
        return zh, ""
    k = min(cand, key=lambda i: abs(i - n * frac))
    if not after_punct and abs(k / n - frac) > MAX_OFF:
        return zh, ""
    return zh[:k].strip(), zh[k:].strip()


def split_subs(subs: list, zone_at, words: list) -> list:
    """逐 cue 於欄位改變點拆句。回新 subs（原清單不改）；拆出的兩半帶 split=1。"""
    out = []
    for k, v in enumerate(subs):
        prev, nxt = (subs[k - 1] if k else None), (subs[k + 1] if k + 1 < len(subs) else None)
        pieces = [dict(v)]
        for T in zone_change_times(zone_at, v["t0"], v["t1"]):
            a = pieces[-1]
            if not (a["t0"] + MIN_SIDE <= T <= a["t1"] - MIN_SIDE):
                continue
            r = split_en(a, T, words)
            if not r:
                continue
            ea, eb, Ts = r
            if not (a["t0"] + 0.1 < Ts < a["t1"] - 0.1):
                continue
            shared = bool(a.get("zh")) and ((prev and prev.get("zh") == a["zh"]) or (nxt and nxt.get("zh") == a["zh"]))
            if shared or not a.get("zh"):
                za = zb = a.get("zh", "")
            else:
                za, zb = split_zh(a["zh"], (Ts - a["t0"]) / (a["t1"] - a["t0"]), ea.rstrip(CLOSERS)[-1:] in tuple(PUNCT))
                if not za or not zb:
                    za = zb = a["zh"]
            b = dict(a, t0=Ts, en=eb, zh=zb, split=1)
            a.update(t1=Ts, en=ea, zh=za, split=1)
            if "ren" in a:   # run id 分開，NoFlickerLaw 不把兩半橋接成同一行
                b["ren"] = "%sb" % a["ren"]
                if za != zb:
                    b["rzh"] = "%sb" % a["rzh"]
            pieces.append(b)
        out.extend(pieces)
    return out
