#!/usr/bin/env python3
"""fit_split — 每語單行：實測超界的 cue 在語義單位處拆成兩個（以上）cue（SingleLineLaw／SemanticBreakLaw，261123）。

規則（依據 Netflix Timed Text Style Guide／BBC Subtitle Guidelines，見 bilingual-layout-law §三）：
  1. 只在「標點之後」或「詞界」切；優先 。？！ ≻ ；： ≻ ，、 ≻ 連接詞／介系詞之前（英）／詞界（中）。
  2. 不切碎：英文不在冠詞／介系詞／連接詞／助動詞之後切（它們與後面連成一個語義單位）；中文不讓「的了著過嗎呢吧啊」
     與標點開頭下一 cue；不在英文詞、數字、保護區（引號／括號／檔名）中間切。
  3. 特例（前句自成完整句、後句以已經／正在／就／才／還／都開頭）：副詞與後面的動詞同一語義單位，
     寧可在副詞之前切、上一 cue 不補句號；只有找不到任何一行放得下的切法，才把副詞掛在上一 cue 尾（最後手段）。
  4. 時間軸依兩半實測寬度比例分割；另一語言若本來放得下，就在兩個 cue 都重複顯示（GlossCarry），放不下才一起切。
"""
from __future__ import annotations

import re

import sub_metrics as SM

STRONG, MID, WEAK = "。？！?!.", "；：;:", "，、,"
EN_TAIL_BAD = set("a an the of to in on at for from with by and or but that which who whom whose is are was were be been being have has had will would can could should may might not no as if than so nor into onto about over under between".split())
EN_HEAD_GOOD = set("and but or because while when which that with for of in on to as if so than".split())
ZH_TAIL_BAD = "已經正在將曾會要能可就才還都也又再把被讓給從向對到而但所因如與和跟及或"   # 往右依附的字（作上一 cue 尾＝懸空）
ZH_HEAD_BAD = "的了著過嗎呢吧啊啦呀麼"                                                  # 往左依附的助詞（不可開頭）
LEAD_BAN = set("，、。；：！？,.;:!?）」』》〉】”’)]")
ZH_HEAD_GOOD = ("而不是", "不是", "但是", "可是", "所以", "因為", "如果", "然後", "並且", "還有", "之後", "以後", "之前", "而且", "或者", "或是", "以及", "而", "但", "並", "且")   # 子句起頭詞：在它之前切
MIN_ZH, MIN_EN = 3, 8


def _spans(t: str):
    try:
        from clause_cues import protected_spans
        return protected_spans(t)
    except Exception:
        return []


def _cands(t: str) -> list[tuple[int, float]]:
    """(切點, 基礎成本)；切點＝A 的長度。"""
    sp, out = _spans(t), []
    for p in range(1, len(t)):
        a, b = t[p - 1], t[p]
        if any(s < p < e for s, e in sp) or b in LEAD_BAN or b.isspace() and False:
            continue
        if a.isspace():
            continue
        if re.match(r"[A-Za-z0-9]", a) and re.match(r"[A-Za-z0-9.'’\-_/]", b):
            continue                                   # 英文詞／數字／檔名內部
        if a in "'\"“‘(（[「『" or (a == "-" and b.isalnum()):
            continue
        if a in STRONG and not (a == "." and re.match(r"\S", b) and not b in "”’\"'」』"):
            c = -3.0
        elif a in MID:
            c = -2.5
        elif a in WEAK:
            c = -2.0
        elif b == " " or re.match(r"[　-鿿]", a + b) or re.match(r"[　-鿿]", b) or re.match(r"[　-鿿]", a):
            c = 0.0
        else:
            continue
        out.append((p, c))
    return out


def _word_before(t: str, p: int) -> str:
    m = re.search(r"([A-Za-z']+)\W*$", t[:p])
    return m.group(1).lower() if m else ""


def _word_after(t: str, p: int) -> str:
    m = re.match(r"\s*([A-Za-z']+)", t[p:])
    return m.group(1).lower() if m else ""


def best_split(t: str, limit: float, fs: float, primary: bool, depth: int = 0) -> list[str]:
    """回傳 ≥ 1 段；每段實測 ≤ limit（若做得到）。"""
    if SM.px(t, fs, primary) <= limit or depth > 3 or len(t) < 2:
        return [t]
    best = None
    for p, c in _cands(t):
        A, B = t[:p].strip(), t[p:].strip()
        if not A or not B:
            continue
        cj = bool(re.search(r"[　-鿿]", t))
        if c >= 0 and min(len(A.replace(" ", "")), len(B.replace(" ", ""))) < (MIN_ZH if cj else MIN_EN):
            continue
        wa, wb = SM.px(A, fs, primary), SM.px(B, fs, primary)
        over = max(0, wa - limit) + max(0, wb - limit)
        cost = c + (6.0 + 30.0 * over / limit if over else 0) + 0 * over / limit + 1.5 * abs(wa - wb) / (wa + wb)
        if cj:
            if A[-1] in ZH_TAIL_BAD:
                cost += 3.0 + (1.0 if A[-2:] in ("已經", "正在") else 0)
            if A[-1] not in STRONG + MID + WEAK:
                cost += 0.2 if B.startswith(ZH_HEAD_GOOD) else 1.2   # 無標點、不在子句詞前：可能切到詞中間
                cost -= 1.0 if B.startswith(ZH_HEAD_GOOD) else 0
            if B[0] in ZH_HEAD_BAD:
                cost += 6.0
        else:
            if _word_before(t, p) in EN_TAIL_BAD and A[-1] not in STRONG + MID + WEAK:
                cost += 3.0
            if _word_after(t, p) in EN_HEAD_GOOD and A[-1] in STRONG + MID + WEAK + "abcdefghijklmnopqrstuvwxyz":
                cost -= 0.8
        if best is None or cost < best[0]:
            best = (cost, A, B)
    if not best:
        return [t]
    return best_split(best[1], limit, fs, primary, depth + 1) + best_split(best[2], limit, fs, primary, depth + 1)


def _map(parts: list[str], n: int) -> list[str]:
    if len(parts) == n:
        return parts
    if len(parts) == 1:
        return parts * n                                # GlossCarry：放得下的那語言重複顯示
    return [parts[min(len(parts) - 1, int(j * len(parts) / n))] for j in range(n)]


def fit_cues(cues: list[dict], aspect: str = "16:9", primary_cjk: bool | None = None) -> int:
    """就地把實測超界的 cue 拆開（text＝主語言、gloss＝譯文）；回傳新增 cue 數。"""
    lim, fs = SM.LINE[aspect]
    out, added = [], 0
    for c in cues:
        t, g = c.get("text") or "", c.get("gloss") or ""
        pc = bool(re.search(r"[　-鿿]", t)) if primary_cjk is None else primary_cjk
        pt, pg = best_split(t, lim, fs, True), best_split(g, lim, fs, False) if g else [""]
        n = max(len(pt), len(pg))
        if n == 1:
            out.append(c); continue
        pt, pg = _map(pt, n), _map(pg, n)
        base, bp = (pt, True) if len(set(pt)) > 1 else (pg, False)
        w = [max(1.0, SM.px(x, fs, bp)) for x in base]
        tot = sum(w)
        t0, dur, acc = c["start"], max(0.05, c["end"] - c["start"]), 0.0
        for j in range(n):
            d = dict(c)
            a, b = t0 + dur * acc / tot, t0 + dur * (acc + w[j]) / tot
            acc += w[j]
            d.update(text=pt[j], gloss=pg[j], start=round(a, 3), end=round(b - (0.02 if j < n - 1 else 0), 3),
                     timing="fit_split", split_of=c.get("split_of") or t)
            if g and pg[j] == g and n > 1:
                d["gloss_carry"] = True
            if len(set(pt)) < n and pt[j] == t:
                d["text_carry"] = True
            out.append(d)
        added += n - 1
    cues[:] = out
    for i, c in enumerate(cues):
        c["id"] = "c%03d" % (i + 1)
    return added
