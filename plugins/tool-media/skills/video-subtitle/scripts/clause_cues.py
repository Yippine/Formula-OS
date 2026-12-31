#!/usr/bin/env python3
"""clause_cues.py — TTS 時間軸 → 逐句雙語字幕（SentenceRevealLaw，261114 i29；取代 261107 ClauseRevealLaw 的「逢逗號就切」）。

使用者回饋；反例 `下一步，請看《提示詞與技能` ／ `寫給 AI 的工作說明書》`。
輸入：text-to-speech 的 segments-timeline.json＋word-timeline.json（同目錄）；雙語講稿行「英文 ‖ 中文」已把譯文寫進 gloss。
規則：
  - 句塊（block）：同一句可能被講稿 ／ 切成數段 → 後段帶 gloss_cont、或前段沒以句號收尾且同角色、停頓 ≤ 0.85 s 時併成同一塊。
  - 一個 cue＝一句（. ? ! 。？！… 收尾）；短於 0.83 s 的句子併入下一句。
  - 太長（主語言英文 > 42 字元／中文 > 14 字；9:16 為 30／12；或 > 5 s）才切成兩半，遞迴到放得下：
      切點優先序＝子句標點（, ; : — ，、；：）≈ 括號／引號整段的邊界 ≈ 講稿 ／ 停頓 ≻ 連接詞前 ≻ 詞界（中文在虛詞後）；
      取最接近中點者（強切點加權），兩半都須 ≥ 0.83 s；超長不到 1.2 倍且只剩弱切點 → 整句不切（lint 提示）。
  - **保護區不可切**：〈〉《》「」『』（）()【】“”‘’ 與成對 "…" 之內一律不落切點；英文詞、中英混排詞組（`AI 的`）不從中切斷。
  - 譯文跟著主語言同步切：在譯文的強切點裡挑比例位置最接近者；找不到切點 → 譯文整句掛前半，後半沿用（GlossCarryLaw）。
  - 時碼取詞級實測（WordBoundaryLaw）：cue 起＝首詞起、迄＝末詞迄＋0.15 s 殘留（不越過下一 cue 起點）；
    詞對不上原文時退回段內字數比例內插，並在 cue 標 timing=interp。
  - 輸出列：VoicePrimacy（261120 i120）——人聲語言在上、輔語言在下（--order auto 預設；en-zh／zh-en 強制）；每語 1 行。
  - PunctTailLaw（i120）：切點一律吸收其後的標點／收尾括號，標點永遠留在上一句尾，字幕不以「，、。；：」開頭（lint lead_punct）。
  - GlossAlignLaw（i120）：譯文以語意單位（。？！；：， 斷，「、」列舉不斷）單調對齊主語言 cue；一個譯文單位可跨數個主語言 cue
    重複顯示（例：英文切三段、中文兩段 → 第二段中文在後兩段英文下重複），寧重複不斷語意；單位超長才在詞界補切（lint zh_phrase_cut）。
  - SingleLineLaw（i120）：每語一行；以字幕列寬（預設 1240 px、字級 42 px，中英同字級）估算像素寬，超出 → lint wrap。
用法：
  clause_cues.py <voice_dir> [--out <dir>] [--stem NAME] [--aspect 16:9|9:16] [--order en-zh|zh-en]
輸出：{out}/{stem}.clauses.json（cues＋lint）、{stem}.{en,zh-TW,bilingual}.srt；lint 超標 exit 0 但列 warn（--strict 改 exit 1）。
"""
import argparse
import json
import re
import sys
from pathlib import Path

_CJK = re.compile(r"[㐀-鿿豈-﫿]")
_WORD = re.compile(r"[A-Za-z0-9]+(?:[.'\-][A-Za-z0-9]+)*")
TAIL_ADV = re.compile(r"\s*(?:too|either|though|anyway|as well|again|instead)\s*(?:[.,!?;:…—]|$)", re.I)
# 無標點句尾 too／as well（`perfectionism too let go`）：後接新子句起頭詞（代名詞／let／連接詞／大寫字）才算句尾；`too much`、`as well as` 不算
_CLAUSE_HEAD = r"(?:I|you|we|they|he|she|it|let|let's|now|then|so|and|but|this|that|there|here|[A-Z][\w']*)\b"
TAIL_ADV_BARE = re.compile(r"\s*(?i:too|as well)(?=\s+" + _CLAUSE_HEAD + ")")
CONJ = re.compile(r"\s(?=(?:and|but|so|because|which|that|when|while|or|if)\b)", re.I)
MIN_CUE_S, MAX_CUE_S, TAIL_S = 0.83, 5.0, 0.15
LIMITS = {"16:9": {"en": 42, "zh": 14, "cps": 20}, "9:16": {"en": 30, "zh": 12, "cps": 17}}
MIN_SPLIT_S = 0.6       # 強切點（標點／保護區邊界／停頓）切出的半句最短秒數（顯示時另加 0.15 s 殘留）
SOFT_OVER = 1.2          # 只剩弱切點時，長度 ≤ 上限 × 1.2 整句不切
JOIN_GAP_S = 0.85        # 跨段併句的最大停頓
TTS_MARK = re.compile(r"【(?:重|靜|停|慢|快|輕|強)[^】]{0,6}】\s*")   # 配音指示標記（TtsMarkLaw）
PAIRS = {"〈": "〉", "《": "》", "「": "」", "『": "』", "（": "）", "(": ")", "【": "】", "“": "”", "‘": "’", "[": "]"}
CLOSERS = set(PAIRS.values()) | {'"'}
SENT_END = set(".?!。？！…")
CLAUSE_PUNCT = set(",;:—，、；：")
CJK_FUNC = set("的了是在和與及就也都而但把被讓給從向對到著過嗎呢吧啊")
BONUS = {"punct": 0.3, "span": 0.3, "seg": 0.3, "conj": 0.12, "func": 0.08, "space": 0.0, "cjk": 0.0}
STRONG = {"punct", "span", "seg"}
LEAD_BAN = set("，、。；：！？,.;:!?）」』》〉】”’)]")            # PunctTailLaw：不得出現在字幕開頭的標點
def is_cjk_text(t: str) -> bool:
    return len(_CJK.findall(t)) >= len(_WORD.findall(t))


def units(t: str) -> int:
    """中文顯示長度：漢字＋英數詞各算 1。"""
    return len(_CJK.findall(t)) + len(_WORD.findall(t))


def protected_spans(text: str) -> list[tuple[int, int]]:
    """頂層保護區 [s, e)：成對括號／書名號／引號；未閉合者保護到結尾。"""
    spans, stack = [], []
    for i, ch in enumerate(text):
        if ch == '"':
            if stack and stack[-1][0] == '"':
                s = stack.pop()[1]
                if not stack:
                    spans.append((s, i + 1))
            else:
                stack.append(('"', i))
        elif ch in PAIRS:
            stack.append((ch, i))
        elif stack and stack[-1][0] in PAIRS and ch == PAIRS[stack[-1][0]]:
            s = stack.pop()[1]
            if not stack:
                spans.append((s, i + 1))
    if stack:
        spans.append((stack[0][1], len(text)))
    return spans


def absorb(text: str, p: int) -> int:
    """PunctTailLaw：切點吸收其後的標點／收尾括號（標點留在上一句尾）。"""
    while p < len(text) and text[p] in LEAD_BAN:
        p += 1
    return p


def _inside(p: int, spans) -> bool:
    return any(s < p < e for s, e in spans)


def _skip_closers(text: str, j: int) -> int:
    while j < len(text) and (text[j] in CLOSERS or text[j] in SENT_END):
        j += 1
    return j


def sentence_ends(text: str, spans) -> list[int]:
    """句尾位置（句號類＋其後的收尾引號）；英文句號後須接空白／結尾／中文，避開 3.5、e.g.。"""
    out = []
    for i, ch in enumerate(text):
        if ch not in SENT_END:
            continue
        j = _skip_closers(text, i + 1)
        if j < len(text) and not (text[j].isspace() or _CJK.match(text[j])):
            continue
        if not _inside(j, spans) and (not out or out[-1] != j):
            out.append(j)
    return out


def split_candidates(text: str, spans, seg_bounds=()) -> list[tuple[int, str]]:
    """可切位置 (pos, kind)；pos＝切在 text[:pos] 之後。"""
    c = {}
    for i, ch in enumerate(text):
        if ch in CLAUSE_PUNCT or ch in SENT_END:
            if ch == "," and i + 1 < len(text) and text[i + 1].isdigit():
                continue
            if ch in ".?!" and i + 1 < len(text) and not (text[i + 1].isspace() or _CJK.match(text[i + 1]) or text[i + 1] in CLOSERS or text[i + 1] in SENT_END):
                continue   # CLAUDE.md、3.5、e.g. 不是句界
            j = _skip_closers(text, i + 1)
            if not _inside(j, spans):
                c.setdefault(j, "punct")
    for s, e in spans:
        for p in (s, absorb(text, e)):
            if 0 < p < len(text) and not _inside(p, spans):
                c.setdefault(p, "span")
    for p in seg_bounds:
        p = absorb(text, p)
        if 0 < p < len(text) and not _inside(p, spans):
            c.setdefault(p, "seg")
    for m in CONJ.finditer(text):
        if not _inside(m.start(), spans):
            c.setdefault(m.start(), "conj")
    from semantic_cut import en_space_ok, zh_word_ok   # SemanticCutLaw（i152）：中英都不切斷詞
    for i, ch in enumerate(text):
        if ch == " " and not _inside(i, spans) and en_space_ok(text, i):
            c.setdefault(i, "space")
    for i in range(1, len(text)):
        a, b = text[i - 1], text[i]
        if _CJK.match(a) and _CJK.match(b) and not _inside(i, spans) and zh_word_ok(text, i):
            c.setdefault(i, "func" if a in CJK_FUNC else "cjk")
    # TailAdverbLaw（261125 i264）：句尾副詞 too／either（`…perfectionism, too.`）綁前面的子句，不准獨自被切到下一條字幕開頭
    for p in [p for p in c if TAIL_ADV.match(text[p:]) or TAIL_ADV_BARE.match(text[p:])]:
        del c[p]
    for m in TAIL_ADV_BARE.finditer(text):   # 無標點時改切在 too 之後（新子句前）
        if m.start() > 0 and text[m.start() - 1] != "," and not _inside(m.end(), spans):
            c[m.end()] = "conj"
    return sorted(c.items())


def split_sentences(text: str) -> list[str]:
    sp = protected_spans(text)
    out, a = [], 0
    for p in sentence_ends(text, sp) + [len(text)]:
        piece = text[a:p].strip()
        if piece:
            if out and not (_CJK.search(piece) or _WORD.search(piece)):
                out[-1] += piece
            else:
                out.append(piece)
        a = p
    return out


def distribute(gloss: list[str], n: int) -> list[str]:
    """譯文句數 ≠ 主句數：按字數比例把譯文句併成 n 組（多→併；少→後段留空沿用前句）。"""
    if n <= 0:
        return []
    if len(gloss) == n:
        return gloss
    if len(gloss) < n:
        return gloss + [""] * (n - len(gloss))
    total = sum(len(g) for g in gloss) or 1
    out, acc = [""] * n, 0
    for g in gloss:
        idx = min(n - 1, int(acc / total * n))
        out[idx] = (out[idx] + g) if out[idx] else g
        acc += len(g)
    return out


def norm(w: str) -> str:
    return re.sub(r"[^0-9a-z㐀-鿿豈-﫿]", "", w.lower())


def word_char_spans(text: str, words: list[dict]) -> list[tuple[int, dict]]:
    """把詞依序定位到原文字元位置；定位不到的詞略過。回 [(char_index, word)]。"""
    low = text.lower(); pos = 0; out = []
    for w in words:
        key = w["word"].strip()
        if not key:
            continue
        i = low.find(key.lower(), pos)
        if i < 0:
            k2 = norm(key)
            i = low.find(k2, pos) if k2 else -1
        if i < 0:
            continue
        out.append((i, w)); pos = i + len(key)
    return out


class Block:
    """一個句塊：連續數段串成的文字＋字元→時間對應。"""

    def __init__(self, segs: list[dict], by_seg: dict):
        self.segs, self.offs, parts, pos = segs, [], [], 0
        cjk = is_cjk_text("".join(s["text"] for s in segs))
        for k, s in enumerate(segs):
            if k:
                sep = "" if cjk else " "
                parts.append(sep); pos += len(sep)
            self.offs.append(pos)
            parts.append(s["text"]); pos += len(s["text"])
        self.text = "".join(parts)
        self.words = []          # (char_pos, start, end, seg_k)
        for k, s in enumerate(segs):
            s0 = s["cum_start_sec"]; s1 = s0 + s["duration_sec"]
            for ci, w in word_char_spans(s["text"], by_seg.get(s["index"], [])):
                st = min(max(w["start_abs_sec"], s0), s1)
                en = min(max(w["start_abs_sec"] + w.get("duration_sec", 0), s0), s1)
                self.words.append((self.offs[k] + ci, st, en, k))
        gl = [s.get("gloss") or "" for s in segs]
        self.gloss = ("" if is_cjk_text("".join(gl)) else " ").join(g for g in gl if g)
        self.role = segs[0].get("role", "host")
        self.seg_bounds = self.offs[1:]

    def _seg_at(self, p: int) -> int:
        k = 0
        for i, o in enumerate(self.offs):
            if o <= p:
                k = i
        return k

    def _interp(self, p: int) -> float:
        k = self._seg_at(p); s = self.segs[k]
        L = max(1, len(s["text"]))
        return s["cum_start_sec"] + s["duration_sec"] * min(1.0, max(0.0, (p - self.offs[k]) / L))

    def time(self, a: int, b: int) -> tuple[float, float, str]:
        ws = [w for w in self.words if a <= w[0] < b]
        if ws:
            return ws[0][1], ws[-1][2], "words"
        return self._interp(a), self._interp(b), "interp"

    def seg_index(self, a: int) -> int:
        return self.segs[self._seg_at(a)]["index"]


def make_blocks(timeline: list[dict], by_seg: dict) -> list[Block]:
    speech = [s for s in timeline if s.get("kind", "speech") == "speech" and s.get("text")]
    groups: list[list[dict]] = []
    for s in speech:
        if groups:
            prev = groups[-1][-1]
            gap = s["cum_start_sec"] - (prev["cum_start_sec"] + prev["duration_sec"])
            same = s.get("role", "host") == prev.get("role", "host")
            open_sentence = not sentence_ends(prev["text"], protected_spans(prev["text"])) or \
                sentence_ends(prev["text"], protected_spans(prev["text"]))[-1] < len(prev["text"].rstrip())
            gloss_ok = bool(s.get("gloss_cont")) or (bool(s.get("gloss")) == any(x.get("gloss") for x in groups[-1]))
            if s.get("gloss_cont") or (same and open_sentence and gap <= JOIN_GAP_S and gloss_ok):
                groups[-1].append(s); continue
        groups.append([s])
    return [Block(g, by_seg) for g in groups]


def _trim(text: str, a: int, b: int) -> tuple[int, int]:
    while a < b and text[a].isspace():
        a += 1
    while b > a and text[b - 1].isspace():
        b -= 1
    return a, b


def _len_ok(text: str, lim: dict, factor: float = 1.0) -> bool:
    return (units(text) <= lim["zh"] * factor) if is_cjk_text(text) else (len(text) <= lim["en"] * factor)


def pick_split(blk: Block, a: int, b: int, lim: dict, cands) -> tuple[int, str] | None:
    """[a,b) 內挑切點：兩半都 ≥ MIN_CUE_S、非空；分數＝|比例−0.5|−加權。"""
    best = None
    for p, kind in cands:
        if not (a < p < b):
            continue
        L, R = blk.text[a:p].strip(), blk.text[p:b].strip()
        if not (L and R and (_CJK.search(L) or _WORD.search(L)) and (_CJK.search(R) or _WORD.search(R))):
            continue
        if kind not in STRONG and min(units(L) if is_cjk_text(L) else len(L), units(R) if is_cjk_text(R) else len(R)) < (3 if is_cjk_text(L) else 8):
            continue
        t0, t1, _ = blk.time(a, p); u0, u1, _ = blk.time(p, b)
        floor = MIN_SPLIT_S if kind in STRONG else MIN_CUE_S
        if t1 - t0 < floor - 1e-6 or u1 - u0 < floor - 1e-6:
            continue
        sc = abs((p - a) / (b - a) - 0.5) - BONUS[kind]
        if best is None or sc < best[0]:
            best = (sc, p, kind)
    return (best[1], best[2]) if best else None


def emit(blk: Block, a: int, b: int, lim: dict, out: list, sent: str, cands) -> None:
    """主語言切 cue（譯文由 gloss_align.realign_gloss 事後對齊）。"""
    a, b = _trim(blk.text, a, b)
    if a >= b:
        return
    text = blk.text[a:b]
    t0, t1, tm = blk.time(a, b)
    fits = _len_ok(text, lim) and t1 - t0 <= MAX_CUE_S
    choice = None if fits else pick_split(blk, a, b, lim, cands)
    if choice and choice[1] not in STRONG and _len_ok(text, lim, SOFT_OVER) and t1 - t0 <= MAX_CUE_S:
        choice = None
    if not choice:
        out.append({"text": text, "gloss": "", "start": t0, "end": t1, "timing": tm,
                     "seg_index": blk.seg_index(a), "role": blk.role, "split_of": None if text == sent else sent})
        return
    emit(blk, a, choice[0], lim, out, sent, cands)
    emit(blk, choice[0], b, lim, out, sent, cands)


def _sentence_bounds(text: str, sp) -> list[list[int]]:
    """句界 → [[起, 迄]]；只有標點的尾巴併進前一句。"""
    bounds, a = [], 0
    for p in sentence_ends(text, sp) + [len(text)]:
        s, e = _trim(text, a, p)
        if s < e and (_CJK.search(text[s:e]) or _WORD.search(text[s:e])):
            bounds.append([s, e])
        elif bounds and s < e:
            bounds[-1][1] = e
        a = p
    return bounds


def _merge_short(blk: "Block", bounds, pg, sep) -> list[list]:
    """短句（< 0.83 s）併入下一句（譯文同步併）；最後一句太短併回前一句。→ [[起, 迄, 譯文]]"""
    merged: list[list] = []
    for (s, e), g in zip(bounds, pg):
        if merged:
            t0, t1, _ = blk.time(merged[-1][0], merged[-1][1])
            if t1 - t0 < MIN_CUE_S:
                merged[-1][1] = e; merged[-1][2] = (merged[-1][2] + sep + g).strip(); continue
        merged.append([s, e, g])
    if len(merged) > 1:
        t0, t1, _ = blk.time(merged[-1][0], merged[-1][1])
        if t1 - t0 < MIN_CUE_S:
            last = merged.pop(); merged[-1][1] = last[1]; merged[-1][2] = (merged[-1][2] + sep + last[2]).strip()
    return merged


def build_cues(timeline: list[dict], word_tl: list[dict], aspect: str = "16:9") -> list[dict]:
    global G
    import gloss_align as G   # noqa: F811  GlossAlignLaw／PunctTailLaw（i120；拆檔避免本檔超 SizeLaw）
    lim = LIMITS[aspect]
    by_seg: dict = {}
    for w in word_tl:
        by_seg.setdefault(w["seg"], []).append(w)
    cues: list[dict] = []
    for blk in make_blocks(timeline, by_seg):
        text, sp = blk.text, protected_spans(blk.text)
        bounds = _sentence_bounds(text, sp)
        gs = split_sentences(blk.gloss) if blk.gloss else []
        paired = bool(blk.gloss) and len(gs) == len(bounds)      # 句數相同 → 逐句對齊；否則整塊對齊（GlossAlignLaw）
        merged = _merge_short(blk, bounds, gs if paired else [""] * len(bounds), "" if is_cjk_text(blk.gloss or "") else " ")
        cands = split_candidates(text, sp, blk.seg_bounds)
        b0 = len(cues)
        for s, e, g in merged:
            k0 = len(cues)
            emit(blk, s, e, lim, cues, text[s:e], cands)
            if paired:
                G.realign_gloss(cues[k0:], g, lim)
        if blk.gloss and not paired:
            G.realign_gloss(cues[b0:], blk.gloss, lim)
    # 殘留尾巴：end + 0.15 s，但不越過下一 cue
    for i, c in enumerate(cues):
        nxt = cues[i + 1]["start"] if i + 1 < len(cues) else c["end"] + TAIL_S + 0.02
        c["end"] = round(max(c["start"] + 0.05, min(c["end"] + TAIL_S, nxt - 0.02)), 3)   # 不與下一 cue 重疊
        c["start"] = round(c["start"], 3)
        c["id"] = "c%03d" % (i + 1)
    for c in cues:   # TtsMarkLaw：【重】【靜】等配音指示標記非語音，不得進字幕（261125 工作室坐一下午 L3b 反序）
        for f in ("text", "gloss"):
            if c.get(f):
                c[f] = re.sub(r"\s{2,}", " ", TTS_MARK.sub("", c[f])).strip()
    carry_gloss(cues)
    import fit_split as FS   # SingleLineLaw 生成端（261123）：實測超界的 cue 在語義單位處拆成多個 cue
    FS.fit_cues(cues, aspect)
    G.fix_lead_punct(cues)
    return cues


def hold_runs(cues: list[dict]) -> list[dict]:
    """NoFlickerLaw 產生器層（i152）：en／zh 欄填好後標 run_zh／run_en、橋接段內停頓；回傳 lint flicker。"""
    from semantic_cut import mark_runs
    return mark_runs(cues)


CARRY_GAP_S = 1.0


def carry_gloss(cues: list[dict]) -> int:
    """GlossCarryLaw（261107 r4 QG7 S-1）：雙語片譯文少於主語言切塊時，空譯文 cue 若與上一 cue 同段或間隔 ≤ 1 s，
    沿用上一 cue 譯文（延長顯示、下排不閃掉）；跨長停頓不沿用，留給 lint zh_empty。回傳沿用數。"""
    if not any(c.get("gloss") for c in cues):
        return 0   # 單語片：不動
    n, prev = 0, None
    for c in cues:
        if c.get("gloss"):
            prev = c; continue
        if prev and (prev["seg_index"] == c["seg_index"] or c["start"] - prev["end"] <= CARRY_GAP_S):
            c["gloss"] = prev["gloss"]; c["gloss_carry"] = True; n += 1; prev = c
    return n


def broken_spans(cues: list[dict]) -> list[dict]:
    """lint：任一 cue 內括號／引號未閉合（保護區被切斷）。"""
    F = []
    for c in cues:
        for f in ("text", "gloss"):
            t = c.get(f) or ""
            sp = protected_spans(t)
            if sp and sp[-1][1] == len(t) and t[sp[-1][0]] in PAIRS and not t.endswith(PAIRS[t[sp[-1][0]]]):
                F.append({"id": c["id"], "rule": "span_cut", "msg": f"{f} 的「{t[sp[-1][0]]}」在本 cue 內沒有收尾（保護區被切斷）"})
    return F


def lint(cues: list[dict], aspect: str) -> list[dict]:
    lim = LIMITS[aspect]; F = []
    bilingual = any(c.get("gloss") for c in cues)
    for c in cues:
        d = c["end"] - c["start"]
        cjk = is_cjk_text(c["text"])
        en, zh = (c["gloss"], c["text"]) if cjk else (c["text"], c["gloss"])
        if d < MIN_CUE_S - 1e-6:
            F.append({"id": c["id"], "rule": "min_dur", "msg": "%.2f s < %.2f s" % (d, MIN_CUE_S)})
        if en and len(en) > lim["en"]:
            F.append({"id": c["id"], "rule": "en_len", "msg": "英文 %d 字元 > %d" % (len(en), lim["en"])})
        if zh and units(zh) > lim["zh"] * 1.5:   # SemanticCutLaw：一行放得下的語義單位可到 1.5 倍
            F.append({"id": c["id"], "rule": "zh_len", "msg": "中文 %d 字 > %d（譯文壓短，不縮字級）" % (units(zh), lim["zh"])})
        if en and d > 0 and len(en) / d > lim["cps"]:
            F.append({"id": c["id"], "rule": "cps", "msg": "英文 %.1f CPS > %d" % (len(en) / d, lim["cps"])})
        if bilingual and not c["gloss"]:
            F.append({"id": c["id"], "rule": "zh_empty", "msg": "雙語片此 cue 譯文空白（下排字幕會閃掉；補譯文或併入相鄰 cue）"})
    from gloss_align import layout_lint
    from semantic_cut import garden_lint   # LeadIncompleteLaw（i156 W69）
    zh_cues = [{"id": c["id"], "zh": c["text"] if is_cjk_text(c["text"]) else c["gloss"]} for c in cues]
    return F + broken_spans(cues) + layout_lint(cues, aspect) + garden_lint(zh_cues)


def reading_leak(cues: list[dict], timeline: list[dict]) -> list[dict]:
    """ReadingSplitLaw（v7）：字幕不得出現 text-to-speech 送 TTS 的換字（say）。
    逐段比對 text 與 say 的差異片段：cue 含 say 片段（如「孩梅」）而段原文對應片段（「還沒」）不在 cue → reading_leak。"""
    import difflib
    pairs = []
    for t in timeline:
        if t.get("say") and t.get("text") and t["say"] != t["text"]:
            sm = difflib.SequenceMatcher(None, t["text"], t["say"], autojunk=False)
            # 帶前後各 1 字上下文，避免單字換字（寶→包）誤抓別句的「包子」
            pairs += [(t["say"][max(0, j1 - 1):j2 + 1], t["text"][max(0, i1 - 1):i2 + 1])
                      for op, i1, i2, j1, j2 in sm.get_opcodes() if op == "replace"]
    F = []
    for c in cues:
        for say, orig in pairs:
            if say and say in c["text"] and orig not in c["text"]:
                F.append({"id": c["id"], "rule": "reading_leak", "msg": f"字幕出現送 TTS 的換字「{say}」（原字「{orig}」）；字幕要用 timeline text"})
    return F


def srt_ts(t: float) -> str:
    t = max(0.0, t); ms = int(round(t * 1000))
    return "%02d:%02d:%02d,%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def write_srt(path: Path, cues: list[dict], fields: list[str]) -> int:
    lines, k = [], 0
    for c in cues:
        rows = [c[f] for f in fields if c.get(f)]
        if not rows:
            continue
        k += 1
        lines += [str(k), "%s --> %s" % (srt_ts(c["start"]), srt_ts(c["end"]))] + rows + [""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return k


def sync_to_subs(out: Path, voice_dir: Path, stem: str):
    """SubsSyncLaw（261122）：build_v6 讀 <片>/subs/{stem}.clauses.json；--out 指到別處（如 work/clauses）時，
    重配後 subs/ 會留舊檔 → 把本次輸出（clauses.json＋srt）同步複製到 subs/。→ subs 目錄（有同步）或 None。"""
    import shutil
    subs = voice_dir.resolve().parent.parent / "subs"
    if out.resolve() == subs.resolve():
        return None
    subs.mkdir(parents=True, exist_ok=True)
    for f in out.glob(f"{stem}.*"):
        if f.suffix in (".json", ".srt"):
            shutil.copy2(f, subs / f.name)
    return subs


# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub

def publish_to_pub(voice_dir: Path, stem: str) -> list[str]:
    """NamingLaw：<vd>/v{N}/subs 的 en／zh-TW 字幕 → <vd>/publish/{stem}.{lang}.v{N}.srt（舊版移 archive）；無 publish/ 目錄（尚未進發布階段）則略過。"""
    vdir = voice_dir.resolve().parent.parent.parent
    m = re.fullmatch(r"v(\d+)", voice_dir.resolve().parent.parent.name)
    if not m or not (vdir / "publish").is_dir():
        return []
    vc = next((d / "scripts" for d in _xpkg_dirs("videos-contract", Path(__file__).resolve().parents[3])   # videos-contract 屬 core-video 包
               if (d / "scripts" / "media_names.py").is_file()), None)
    if vc is None:
        raise SystemExit("XPKG_MISSING: videos-contract/scripts/media_names.py（core-video 包未安裝或版本過舊 → /formula-os-deploy）")
    sys.path.insert(0, str(vc))
    import media_names as N
    return [p.name for lang in ("en", "zh-TW") for p in [N.publish_sub(vdir, stem, lang, int(m[1]))] if p]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("voice_dir", type=Path, help="text-to-speech 輸出目錄（含 segments-timeline.json、word-timeline.json）")
    ap.add_argument("--out", type=Path, help="輸出目錄（預設 <voice_dir>/../../subs）")
    ap.add_argument("--stem", default="subs")
    ap.add_argument("--aspect", choices=sorted(LIMITS), default="16:9")
    ap.add_argument("--order", choices=["auto", "en-zh", "zh-en"], default="auto", help="雙語行序（auto＝人聲語言在上，VoicePrimacy）")
    ap.add_argument("--strict", action="store_true", help="lint 有項目即 exit 1")
    ap.add_argument("--no-sync", action="store_true", help="--out 非預設 subs/ 時，不同步輸出到 build_v6 讀的 subs/")
    a = ap.parse_args(argv)
    tl_p, wt_p = a.voice_dir / "segments-timeline.json", a.voice_dir / "word-timeline.json"
    if not tl_p.exists():
        print(f"ERROR: 缺 {tl_p}（先跑 text-to-speech）", file=sys.stderr); return 2
    timeline = json.loads(tl_p.read_text(encoding="utf-8"))
    timeline = timeline["segments"] if isinstance(timeline, dict) else timeline
    words = json.loads(wt_p.read_text(encoding="utf-8")) if wt_p.exists() else []
    cues = build_cues(timeline, words, a.aspect)
    for c in cues:
        cjk = is_cjk_text(c["text"])
        c["en"], c["zh"] = (c["gloss"], c["text"]) if cjk else (c["text"], c["gloss"])
    F = hold_runs(cues) + lint(cues, a.aspect) + reading_leak(cues, timeline)
    cw = G.count_warn(cues)
    for w in cw:
        print(w["hint"], file=sys.stderr)   # 不擋、不進 lint（避免 --strict 誤擋）；全量於 clauses.json count_warn
    n_cjk = sum(1 for c in cues if is_cjk_text(c["text"]))
    voice_lang = "zh" if n_cjk * 2 > len(cues) else "en"
    order = a.order if a.order != "auto" else ("zh-en" if voice_lang == "zh" else "en-zh")
    out = a.out or (a.voice_dir.resolve().parent.parent / "subs")
    out.mkdir(parents=True, exist_ok=True)
    rep = {"law": "SentenceRevealLaw", "aspect": a.aspect, "order": order, "voice_lang": voice_lang, "limits": LIMITS[a.aspect],
           "cues": [dict({k: c[k] for k in ("id", "start", "end", "en", "zh", "role", "seg_index", "timing", "split_of", "run_zh", "run_en")},
                         **({"zh_carry": True} if c.get("gloss_carry") else {})) for c in cues],
           "lint": F, "count_warn": cw}
    (out / f"{a.stem}.clauses.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    n_en = write_srt(out / f"{a.stem}.en.srt", cues, ["en"])
    n_zh = write_srt(out / f"{a.stem}.zh-TW.srt", cues, ["zh"])
    write_srt(out / f"{a.stem}.bilingual.srt", cues, ["en", "zh"] if order == "en-zh" else ["zh", "en"])
    synced = sync_to_subs(out, a.voice_dir, a.stem) if not a.no_sync else None
    published = publish_to_pub(a.voice_dir, a.stem)
    print(json.dumps({"cues": len(cues), "en": n_en, "zh": n_zh, "lint": len(F), "out": str(out), **({"synced_to": str(synced)} if synced else {}),
                      **({"published": published} if published else {})},
                     ensure_ascii=False))
    return 1 if (a.strict and F) else 0


if __name__ == "__main__":
    raise SystemExit(main())
