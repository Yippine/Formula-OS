"""gloss_align.py — 雙語字幕版面律（BilingualLayoutLaw，261120 i120；SSOT＝videos-contract/references/bilingual-layout-law.formula.md）。
自 clause_cues.py 拆出（SizeLaw）：
  - GlossAlignLaw：譯文切成語意單位（。？！；：， 斷，「、」列舉與保護區不斷），DP 單調對齊主語言 cue；寧重複顯示、不斷語義。
  - PunctTailLaw：fix_lead_punct 保底把開頭標點搬回上一 cue 尾。
  - SingleLineLaw：line_px 估單行像素寬；layout_lint 出 lead_punct／wrap／zh_phrase_cut。
"""
import re

from semantic_cut import en_space_ok, zh_word_ok  # noqa: E402  SemanticCutLaw（i152）

from clause_cues import _CJK, LEAD_BAN, SENT_END, SOFT_OVER, _inside, absorb, is_cjk_text, protected_spans, split_candidates, units  # noqa: F401

GLOSS_BREAK = {"。": 0.0, "？": 0.0, "！": 0.0, "?": 0.0, "!": 0.0, "…": 0.02, "；": 0.02, ";": 0.02,
               "，": 0.06, ",": 0.06, "：": 0.08, ":": 0.08, "—": 0.06}   # 譯文語意斷點與其代價（「、」列舉不斷）
LINE = {"16:9": {"px": 1240, "font": 42}, "9:16": {"px": 900, "font": 46}}   # SingleLineLaw：字幕列可用寬度與字級（中英同字級）


def _glen(t: str) -> int:
    return units(t) if is_cjk_text(t) else len(t)


def gloss_units(g: str, limit: int) -> list[tuple[str, float]]:
    """GlossAlignLaw：譯文切成語意單位 [(文字, 單位後斷點代價)]；只在 GLOSS_BREAK 標點後斷（標點留在單位尾），
    「、」列舉與保護區內不斷；單位超過 limit 才在詞界（虛詞後／中英交界／空白）補切，代價 0.3（lint zh_phrase_cut）。"""
    g = g.strip()
    if not g:
        return []
    sp = protected_spans(g)
    cuts = []
    for i, ch in enumerate(g):
        if ch in GLOSS_BREAK:
            if ch in ".?!:," and i + 1 < len(g) and not g[i + 1].isspace():
                continue
            j = absorb(g, i + 1)
            if 0 < j < len(g) and not _inside(j, sp) and (not cuts or cuts[-1][0] != j):
                cuts.append((j, GLOSS_BREAK[ch]))
    out, a = [], 0
    for j, cost in cuts + [(len(g), 0.0)]:
        piece = g[a:j].strip()
        if piece:
            out.append((piece, cost))
        a = j
    res = []
    for piece, cost in out:
        stack = [(piece, cost)]
        while stack:
            t, c = stack.pop(0)
            if _glen(t) <= limit:
                res.append((t, c)); continue
            fits = _fits(t, limit)                    # SemanticCutLaw（i152）：一行放得下（≤ 1.5 倍）→ 只認保護區邊界，否則整段不切
            best = None
            for q, bonus in phrase_cuts(t):
                if fits and bonus < 0.3:
                    continue
                L, R = t[:q].strip(), t[q:].strip()
                if not L or not R or R[0] in LEAD_BAN:
                    continue
                sc = abs(q / len(t) - 0.5) - bonus
                if best is None or sc < best[0]:
                    best = (sc, q, bonus)
            if best is None:
                res.append((t, c)); continue
            q = best[1]
            stack[:0] = [(t[:q].strip(), 0.04 if best[2] == 0.3 else 0.3), (t[q:].strip(), c)]   # 保護區邊界＝整段語義邊界（略優於逗號），詞界補切才算 phrase_cut
    return res


PREFIX_ZH = set("都就也還把被讓給從向對到而但所因如才又再會要能可")   # 綁後面的字：補切只能切在它「之前」
SUFFIX_ZH = set("的了著過嗎呢吧啊")


def _fits(t: str, limit: int) -> bool:
    """一行放得下：≤ 上限或（≤ 1.5 倍且估寬 ≤ 字幕列寬）；列寬依上限推回畫幅（14／42＝16:9）。"""
    ln = LINE["16:9"] if limit in (14, 42) else LINE["9:16"]
    return _glen(t) <= limit or (_glen(t) <= limit * 1.5 and line_px(t, ln["font"]) <= ln["px"])


def phrase_cuts(t: str) -> list[tuple[int, float]]:
    """補切候選 (位置, 加分)：「、」列舉後 0.35 ≻ 保護區邊界 0.3 ≻ 前綴虛詞之前 0.15 ≻ 助詞之後 0.1 ≻ 其他中文字間／空白 0；
    前綴虛詞之後、保護區內、英文詞中不切。"""
    sp = protected_spans(t)
    out = {}
    for i in range(1, len(t)):
        if _inside(i, sp):
            continue
        a, b = t[i - 1], t[i]
        if a == "、":
            out[i] = 0.35
        elif any(i in (s0, e0) for s0, e0 in sp):
            out[i] = 0.3
        elif a in PREFIX_ZH:
            continue
        elif _CJK.match(b) and b in PREFIX_ZH and (_CJK.match(a) or a.isspace()):
            out[i] = 0.15
        elif a in SUFFIX_ZH:
            out[i] = 0.1
        elif _CJK.match(a) and _CJK.match(b) and zh_word_ok(t, i):
            out[i] = 0.0                                  # 只剩語義邊界（不切斷詞，SemanticCutLaw）
        elif a == " " and en_space_ok(t, i - 1):
            out[i] = 0.0
    return sorted(out.items())


_ASCII_AN = re.compile(r"[A-Za-z0-9]")


def join_units(parts: list[str], cjk: bool) -> str:
    """譯文單位接回：英文以空白接；中文直接接，但中英數交界補空白（SpacingLaw）。"""
    out = ""
    for t in parts:
        if out and (not cjk or (_ASCII_AN.match(out[-1]) or _ASCII_AN.match(t[0])) and out[-1] not in LEAD_BAN and t[0] not in LEAD_BAN):
            out += " "
        out += t
    return out


def _cum(ws: list[int]) -> list[float]:
    out = [0.0]
    for w in ws:
        out.append(out[-1] + w)
    return [x / out[-1] for x in out]


def _step_cost(cues, U, P, G, i0, i, j0, j, text, limit) -> float:
    """一組譯文單位 U[j0:j] 對 cues[i0:i] 的代價。"""
    m = len(U)
    over = (0.5 + 0.05 * (_glen(text) - limit)) if (not _fits(text, limit) and j - j0 > 1) else 0.0   # 一行放得下就不罰（使用者 583 行 135）
    brk = U[j - 1][1] if j < m else 0.0
    inner = sum(0.04 for _, c in U[j0:j - 1] if c == 0.0)            # 一組吞了句號：語意完整但輕罰（偏好句界對句界）
    sent = -0.03 if (cues[i - 1]["text"].rstrip()[-1:] in SENT_END and (j == m or U[j - 1][1] == 0.0)) else 0.0
    lump = 0.25 * (j - j0 - 1) if (i - i0 > 1 and j - j0 > 1) else 0.0   # 多單位整包跨多 cue 重複＝沒對齊（583 行 135：目標一樣↔Same goal）
    return abs(P[i] - G[j]) + brk + inner + sent + 0.02 * (i - i0 - 1) + 0.01 * (j - j0 - 1) + over + lump


def _align_dp(cues, U, cjk, limit):
    """DP：狀態＝(前 i 個 cue, 前 j 個譯文單位)；回傳 back 表或 None。"""
    n, m, INF = len(cues), len(U), float("inf")
    P = _cum([max(1, len(c["text"])) for c in cues])
    G = _cum([max(1, len(re.sub(r"\s", "", t))) for t, _ in U])
    f = [[INF] * (m + 1) for _ in range(n + 1)]
    back = [[None] * (m + 1) for _ in range(n + 1)]
    f[0][0] = 0.0
    for i0 in range(n):
        for j0 in range(m):
            if f[i0][j0] == INF:
                continue
            for j in range(j0 + 1, m + 1):
                text = join_units([t for t, _ in U[j0:j]], cjk)
                for i in range(i0 + 1, n + 1):
                    if (i == n) != (j == m):
                        continue
                    cost = f[i0][j0] + _step_cost(cues, U, P, G, i0, i, j0, j, text, limit)
                    if cost < f[i][j]:
                        f[i][j] = cost; back[i][j] = (i0, j0)
    return back if f[n][m] < INF else None


def realign_gloss(cues: list[dict], gloss: str, lim: dict) -> None:
    """GlossAlignLaw：把整段譯文以語意單位單調對齊到主語言 cues（就地寫 gloss）；
    一組譯文單位對一串連續 cue（重複顯示＝gloss_carry），寧重複、不斷語義。"""
    if not cues:
        return
    cjk = is_cjk_text(gloss or "")
    limit = lim["zh"] if cjk else lim["en"]
    U = gloss_units(gloss or "", limit)
    if not U:
        for c in cues:
            c["gloss"] = ""
        return
    n, m = len(cues), len(U)
    back = _align_dp(cues, U, cjk, limit)
    groups, i, j = [], n, m
    if back is None:            # 保底：整段掛全部
        groups = [(0, n, gloss.strip(), False)]
    while back is not None and i > 0:
        i0, j0 = back[i][j]
        cut = any(c >= 0.3 for _, c in U[j0:j - 1]) or (j < m and U[j - 1][1] >= 0.3)
        groups.insert(0, (i0, i, join_units([t for t, _ in U[j0:j]], cjk), cut))
        i, j = i0, j0
    for i0, i1, text, phrase_cut in groups:
        for k in range(i0, i1):
            cues[k]["gloss"] = text
            if k > i0:
                cues[k]["gloss_carry"] = True
            if phrase_cut:
                cues[k]["gloss_phrase_cut"] = True


def fix_lead_punct(cues: list[dict]) -> int:
    """PunctTailLaw 保底：cue 文字或譯文以標點開頭 → 把開頭標點搬回上一 cue 同欄尾（重複顯示的譯文直接去頭）。回傳修正數。"""
    n = 0
    for f in ("text", "gloss"):
        for k, c in enumerate(cues):
            t = c.get(f) or ""
            j = 0
            while j < len(t) and (t[j] in LEAD_BAN or t[j].isspace()):
                j += 1
            if j == 0 or not t[:j].strip():
                continue
            head, c[f] = t[:j].strip(), t[j:].lstrip()
            n += 1
            if k and cues[k - 1].get(f) and not cues[k - 1][f].endswith(head) and cues[k - 1].get(f) != t:
                cues[k - 1][f] = cues[k - 1][f].rstrip() + head
    return n


_W_LATIN = {**{ch: 0.62 for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}, **{ch: 0.55 for ch in "0123456789"}, " ": 0.28,
            **{ch: 0.3 for ch in ".,;:!?'\"()[]-/|"}, **{ch: 0.26 for ch in "iljtfI"}, **{ch: 0.82 for ch in "mwMW"}}


def line_px(t: str, font: float) -> float:
    """SingleLineLaw：估算單行像素寬（CJK＝1.05 em 含字距，拉丁小寫平均 0.53 em）。"""
    w = 0.0
    for ch in t:
        if _CJK.match(ch) or ord(ch) >= 0x3000:
            w += 1.05
        else:
            w += _W_LATIN.get(ch, 0.53)
    return w * font


def real_px(t: str, font: float, primary: bool) -> float:
    """實測寬（sub_metrics，同渲染字型）；量不到字型時退回 line_px 估寬 × 1.08。"""
    try:
        import sub_metrics as SM
        return SM.px(t, font, primary)
    except Exception:
        return line_px(t, font) * 1.08


def layout_lint(cues: list[dict], aspect: str) -> list[dict]:
    """BilingualLayoutLaw lint：lead_punct（以標點開頭）、wrap（估寬超出字幕列）、zh_phrase_cut（譯文只能詞界補切）。"""
    F, L = [], LINE[aspect]
    for c in cues:
        for f, t in (("text", c["text"]), ("gloss", c.get("gloss") or "")):
            if t and t[0] in LEAD_BAN:
                F.append({"id": c["id"], "rule": "lead_punct", "msg": f"{f} 以「{t[0]}」開頭（標點要留在上一句尾）"})
            if t and real_px(t, L["font"], f == "text") > L["px"]:
                F.append({"id": c["id"], "rule": "wrap", "msg": f"{f} 實測寬 {real_px(t, L['font'], f == 'text'):.0f} px > {L['px']} px，會換成兩行（逢逗號句號拆句或譯文壓短）"})
        if c.get("gloss_phrase_cut") and not c.get("gloss_carry"):
            F.append({"id": c["id"], "rule": "zh_phrase_cut", "msg": "譯文單位超長，只能在詞界補切；請在講稿把譯文改成每個子句 ≤ 上限"})
    return F


def count_warn(cues: list[dict]) -> list[dict]:
    """CountAlignWarn（i150 batch10）：同一 tts 段內「主語言 cue 數」與「譯文語意單位數」皆 >1 又不等數 → 中英可能錯配，
    建議把講稿該行在逗號處拆成 min(兩者) 行（一行一句）。→ WARN 項目清單（不擋）。"""
    by_seg: dict = {}
    for c in cues:
        by_seg.setdefault(c.get("seg_index"), []).append(c)
    out = []
    for seg, cs in by_seg.items():
        glosses = []
        for c in cs:
            g = c.get("gloss") or ""
            if g and g not in glosses:
                glosses.append(g)
        if not glosses:
            continue
        n_cue = len(cs)
        n_gl = sum(len(gloss_units(g, 99)) for g in glosses)
        if n_cue > 1 and n_gl > 1 and n_cue != n_gl:
            out.append({"kind": "count_mismatch", "seg_index": seg, "en_cues": n_cue, "zh_units": n_gl,
                        "hint": "WARN seg %s：主語言 %d 個 cue、譯文 %d 個語意單位，數量不等，中英字幕可能錯配（OU1）；"
                                "建議把講稿該行在逗號處拆成 %d 行，或讓中英逗號數一致" % (seg, n_cue, n_gl, min(n_cue, n_gl))})
    return out
