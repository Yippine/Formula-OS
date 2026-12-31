"""pit_match.py — 片尾提示和字幕的配對（PitAnchorLaw）。render_outro.py（渲片尾）與 pit_sync.py（渲前、渲後閘）共用這一套。

一條字幕可以配多張提示：游標＝（第幾條字幕, 人聲語言下一個子句, 譯文下一個子句）。兩語子句數相同時一起前進，不同時各走各的。
顯示秒數：字幕裡的第一張＝字幕起點；同一條字幕的第二張起＝配到的子句第一個詞的時間（cue["words"]＝[[詞, 秒]…]，沒有就按字元比例）。
"""
from __future__ import annotations

import re

_STOP = {"the", "a", "an", "to", "of", "in", "and", "or", "is", "are", "do", "does", "how", "what", "where", "should", "it"}
_CUT = re.compile(r"[?!。？！…，、；：;—]+[\"'”’」』）)]*|[.,:]+[\"'”’」』）)]*(?=\s|$|[㐀-鿿])|／"
                  r"|\s(?=(?:and|but|so|because|which|that|when|while|or|if)\b)", re.I)   # 字幕可能切開的地方：標點、講稿／、連接詞前


def _toks(x):
    return {w for w in re.findall(r"[a-z0-9']+|[\u3400-\u9fff]", (x or "").lower()) if w not in _STOP}


def pit_hit(p, c, lang):
    """一張小卡配不配得到這段字。"""
    if p.get("at"):
        return str(p["at"]).lower() in (str(c.get("en", "")) + " " + str(c.get("zh", ""))).lower()
    pw = _toks(p.get(lang, "")); both = len(pw & _toks(c.get(lang, "")))
    return both >= 2 or bool(pw and both / len(pw) >= 0.6)


def _clauses(t):
    """→ [(起, 迄)…]，依字幕可能的切點把一段字切成最細的子句。"""
    ends = [m.end() for m in _CUT.finditer(t)] + [len(t)]
    out, a = [], 0
    for b in ends:
        if re.search(r"\w", t[a:b]):
            out.append((a, b)); a = b
        elif out:
            out[-1] = (out[-1][0], b); a = b
    return out


def _find(p, text, spans, start, lang, key):
    """從第 start 個子句起累加到配到為止，再從左邊縮到最短 → (首子句, 末子句)｜None。"""
    hit = lambda a, b: pit_hit(p, {key: text[spans[a][0]:spans[b][1]]}, lang)  # noqa: E731
    for e in range(start, len(spans)):
        if hit(start, e):
            return next(a for a in range(e, start - 1, -1) if hit(a, e)), e
    return None


def _when(cue, text, pos):
    """字幕裡第 pos 個字元開始講的秒數：詞級時間優先，沒有就按字元比例。"""
    low, at = text.lower(), 0
    for word, sec in cue.get("words") or []:
        i = low.find(str(word).strip().lower(), at)
        if i < 0 or not str(word).strip():
            continue
        if i >= pos:
            return float(sec)
        at = i + len(str(word).strip())
    t0, t1 = float(cue["t0"]), float(cue.get("t1", cue["t0"]))
    return round(t0 + (t1 - t0) * pos / max(1, len(text)), 3)


def anchor_pit_times(pits, cues, lang):
    """PitAnchorLaw（261125 i258；261225 一條字幕可配多張）：每張挖坑小卡在主持人講到它的那句開頭才顯示。
    pit.at＝講稿片語（比對人聲字幕或譯文，大小寫不拘）；無 at 時以 pit 人聲語言文字做關鍵詞重疊（≥ 2 個非停用詞，或 ≥ 60%）。
    依序往後配（後一張只用前一張之後的子句）。配不到＝拒渲。回絕對秒清單。"""
    other = "zh" if lang == "en" else "en"
    out, j, c, g, first = [], 0, 0, 0, None          # first＝目前這條字幕已經放過提示
    for p in pits:
        while True:
            if j >= len(cues):
                raise SystemExit("PitAnchorLaw：挖坑小卡「%s」配不到任何 cue（請在 endcard.yaml pits[].at 填講稿片語）" % (p.get(lang) or p.get("zh")))
            cue = cues[j]
            main, alt = str(cue.get(lang, "")), str(cue.get(other, ""))
            mc, ac = _clauses(main), _clauses(alt)
            paired = len(mc) == len(ac)
            hit = _find(p, main, mc, c, lang, lang)
            if hit:
                pos = mc[hit[0]][0]
                c = hit[1] + 1
                g = c if paired else g
                break
            hit = _find(p, alt, ac, g, lang, other) if p.get("at") else None
            if hit:
                k = hit[0]
                pos = mc[k][0] if paired else int(len(main) * ac[k][0] / max(1, len(alt)))
                g = hit[1] + 1
                c = g if paired else c
                break
            j, c, g, first = j + 1, 0, 0, None
        pos += len(main[pos:]) - len(main[pos:].lstrip())
        t = float(cue["t0"]) if first != j else max(out[-1], _when(cue, main, pos))
        out.append(t); first = j
    return out
