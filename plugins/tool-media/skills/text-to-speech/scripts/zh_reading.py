"""zh_reading.py — ReadingLaw（261114 i33）：字幕顯示原字、送 TTS 的文字換成同音單一讀音字。

為何是「換字」而不是 SSML phoneme：edge-tts 免費端點自 5.0 起只收 voice＋prosody，自訂 SSML（含 <phoneme>）被擋；
Kokoro／GPT-SoVITS 也沒有逐字讀音的 API。換成同音、只有一個讀音的字是三個引擎都吃的唯一共同介面。
替換字須與原字「同底層聲調」，三聲連讀、一／不變調仍由引擎前端照常處理（GPT-SoVITS＝g2pW＋tone_sandhi）。

三種來源（後者覆寫前者同 id）：
  1. 預設詞表   references/zh-reading-lexicon.json
  2. 片內詞表   --reading-lexicon design/reading.json（同格式；可多個，逗號分隔）
  3. 行內標記   講稿寫 {顯示|讀}，例：春節還{沒|梅}到 → 字幕「春節還沒到」、送 TTS「春節還梅到」

規則 kind：char（單字，可帶 except 詞）｜word（整詞）｜regex（pattern，say 取代整個 match）。
profile：預設 tw（台灣讀音規則也套）；--reading-profile base 只套通用規則。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

DEFAULT_LEXICON = Path(__file__).resolve().parents[1] / "references" / "zh-reading-lexicon.json"
INLINE = re.compile(r"\{([^{}|]+)\|([^{}|]+)\}")
# TermNoteLaw（261120 i120）：{{…}}＝字幕顯示、人聲不念（術語白話後括號註明正式名，例 小幫手{{（子代理／subagent）}}）
NOTE = re.compile(r"\{\{([^{}]+)\}\}")


def strip_notes(text: str) -> str:
    """{{註}} 整段拿掉（送 TTS／ASR 回聽參考用），並收掉因此多出的空白。"""
    return re.sub(r"[ \t]{2,}", " ", NOTE.sub("", text)).strip()


def unwrap_notes(text: str) -> str:
    """{{註}} → 註（字幕顯示用）。"""
    return NOTE.sub(lambda m: m.group(1), text)


NOTE_SLASH = "\u0000"   # {{註}} 內的「／」暫換，避免被講稿停頓標記切段


def protect_note_slash(line: str) -> str:
    return NOTE.sub(lambda m: "{{" + m.group(1).replace("／", NOTE_SLASH) + "}}", line)


def restore_note_slash(segs: list[dict], gloss_parts: list[str] | None) -> list[str] | None:
    """段內文字還原「／」；譯文（不念）直接展開 {{註}}。回傳處理後的譯文段。"""
    for o in segs:
        for k in ("text", "spoken", "inline"):
            if o.get(k):
                o[k] = o[k].replace(NOTE_SLASH, "／")
    return None if gloss_parts is None else [unwrap_notes(g.replace(NOTE_SLASH, "／")) for g in gloss_parts]


def apply_notes(seg: dict) -> bool:
    """TermNoteLaw：seg.text 含 {{註}} → text＝顯示（含註）、spoken＝實念（去註）、inline＝含 {顯示|讀} 的實念原文。有註回 True。"""
    raw = seg.get("text", "")
    if not NOTE.search(raw):
        return False
    spoken_raw = strip_notes(raw)
    if INLINE.search(spoken_raw):
        seg["inline"] = spoken_raw
    seg["spoken"] = strip_inline(spoken_raw)
    seg["text"] = strip_inline(unwrap_notes(raw))
    return True
# i33 實測：注音會被念成「第二聲」、拼音數字調號被念成「二／三」→ 「讀」只准漢字
UNSAFE_SAY = re.compile(r"[\u3100-\u312f\u31a0-\u31bfˊˇˋ˙]|[A-Za-z]+[1-5]")


def check_say(say: str, where: str) -> str:
    if UNSAFE_SAY.search(say):
        raise ValueError(f"ReadingLaw：{where} 的讀音「{say}」含注音或拼音調號——引擎會把符號／數字念出來（i33 實測），請改用同音單音字")
    return say


def load_rules(extra: list[str | Path] | None = None, profile: str = "tw", default: bool = True) -> list[dict]:
    """預設詞表 ⊕ 片內詞表（同 id 覆寫）；profile 不符的規則略過。"""
    paths = ([DEFAULT_LEXICON] if default else []) + [Path(p) for p in (extra or []) if p]
    rules: dict[str, dict] = {}
    for p in paths:
        data = json.loads(Path(p).read_text(encoding="utf-8"))
        for i, r in enumerate(data.get("rules", data if isinstance(data, list) else [])):
            r = dict(r)
            r.setdefault("id", f"{Path(p).stem}-{i}")
            r.setdefault("kind", "word" if len(r.get("word", "")) > 1 else "char")
            if r.get("enabled") is False:
                rules.pop(r["id"], None)
                continue
            check_say(r.get("say", ""), f"{Path(p).name}#{r['id']}")
            rules[r["id"]] = r
    out = []
    for r in rules.values():
        if r.get("profile") and r["profile"] != profile and profile != "all":
            continue
        out.append(r)
    # 整詞（word／regex）先於單字（char）：先到先贏不重疊，整詞規則才能連鄰字一起鎖住讀音
    return sorted(out, key=lambda r: 1 if r["kind"] == "char" else 0)


def _spans(text: str, rule: dict) -> list[tuple[int, int, str]]:
    """回 [(start, end, say)]。"""
    k = rule["kind"]
    if k == "char":
        ch = rule["char"]
        ex = rule.get("except") or []
        blocked = set()
        for w in ex:
            for m in re.finditer(re.escape(w), text):
                blocked.update(range(m.start(), m.end()))
        return [(i, i + 1, rule["say"]) for i, c in enumerate(text) if c == ch and i not in blocked]
    if k == "word":
        return [(m.start(), m.end(), rule["say"]) for m in re.finditer(re.escape(rule["word"]), text)]
    if k == "regex":
        return [(m.start(), m.end(), rule["say"]) for m in re.finditer(rule["pattern"], text)]
    raise ValueError(f"未知 kind：{k}")


def strip_inline(text: str) -> str:
    """{顯示|讀} → 顯示（字幕／時間軸用）。"""
    return INLINE.sub(lambda m: m.group(1), text)


def to_say(text: str, rules: list[dict]) -> tuple[str, list[dict], list[tuple[int, int, int, int]]]:
    """顯示文字（可含 {顯示|讀}）→ (送 TTS 文字, 命中清單, 片段對照表)。

    片段對照表＝[(say0, say1, disp0, disp1)]，供引擎詞級時間戳把 say 片段換回顯示字（restore_words）。
    命中清單每筆 {id, disp, say, pinyin, at}；at＝在 say 文字中的起點（reading_check 用）。
    """
    # 1) 行內標記先解：建立 display 與初版 say
    disp_parts: list[tuple[str, str, str | None]] = []   # (display, say, rule_id)
    pos = 0
    for m in INLINE.finditer(text):
        if m.start() > pos:
            disp_parts.append((text[pos:m.start()], text[pos:m.start()], None))
        disp_parts.append((m.group(1), check_say(m.group(2), "行內標記"), "inline"))
        pos = m.end()
    if pos < len(text):
        disp_parts.append((text[pos:], text[pos:], None))
    # 2) 詞表規則只套在非行內片段；先標記每個字元要換成什麼（先到先贏、不重疊）
    out_parts: list[tuple[str, str, str | None, str | None]] = []
    for disp, say, rid in disp_parts:
        if rid:
            out_parts.append((disp, say, rid, None))
            continue
        taken: dict[int, tuple[int, str, dict]] = {}
        used: set[int] = set()
        for r in rules:
            for s, e, sy in _spans(disp, r):
                if used.intersection(range(s, e)):
                    continue
                taken[s] = (e, sy, r)
                used.update(range(s, e))
        i = 0
        buf = ""
        for s in sorted(taken):
            e, sy, r = taken[s]
            if s > i:
                buf += disp[i:s]
            if buf:
                out_parts.append((buf, buf, None, None)); buf = ""
            out_parts.append((disp[s:e], sy, r["id"], r.get("pinyin")))
            i = e
        buf += disp[i:]
        if buf:
            out_parts.append((buf, buf, None, None))
    say_text, hits, table = "", [], []
    d_cur = 0
    for disp, say, rid, py in out_parts:
        s0 = len(say_text)
        say_text += say
        table.append((s0, len(say_text), d_cur, d_cur + len(disp)))
        if rid:
            hits.append({"id": rid, "disp": disp, "say": say, "pinyin": py, "at": s0})
        d_cur += len(disp)
    return say_text, hits, table


def restore_words(words: list[dict], say: str, display: str, table: list[tuple[int, int, int, int]]) -> list[dict]:
    """引擎詞級時間戳的 word 是 say 文字 → 換回顯示字（依片段對照表；找不到就原樣）。"""
    if say == display:
        return words
    out, cur = [], 0
    for w in words:
        t = w.get("word", "")
        k = say.find(t, cur) if t else -1
        if k < 0:
            out.append(w); continue
        e = k + len(t)
        d0 = next((d0 + (k - s0) if (s1 - s0) == (d1 - d0) else d0 for s0, s1, d0, d1 in table if s0 <= k < s1), None)
        d1 = next((d0 + (e - s0) if (s1 - s0) == (d1 - d0) else d1 for s0, s1, d0, d1 in table if s0 < e <= s1), None)
        out.append(dict(w, word=display[d0:d1]) if d0 is not None and d1 is not None and d1 > d0 else w)
        cur = e
    return out


def watch_chars(path: str | Path | None = None) -> str:
    """PreTtsWatch：預設詞表的 watch.chars（多音字／實測易錯字）。"""
    data = json.loads(Path(path or DEFAULT_LEXICON).read_text(encoding="utf-8"))
    w = data.get("watch") or {}
    return w.get("chars", "") if isinstance(w, dict) else ""


def watch_hits(say: str, chars: str) -> list[dict]:
    """送 TTS 文字裡仍留著的 watch 字（已被規則換掉的不會再出現）→ [{char, context}]。"""
    out = []
    for i, ch in enumerate(say):
        if ch in chars:
            out.append({"char": ch, "context": say[max(0, i - 4):i + 5]})
    return out


# ── PolyPinGate（261122 i156 W16）：配音前逐一鎖讀音；ASR 抓不到純聲調錯（〈干支〉「癸→葵」「數年→樹年」漏網） ──
def load_pins(paths: list[str | Path] | None) -> list[str]:
    """片內詞表的 "pinned"：寫稿者確認過讀音、不需換字的詞（list 或 {詞: 拼音}）。"""
    out: list[str] = []
    for p in paths or []:
        if p and Path(p).exists():
            pin = json.loads(Path(p).read_text(encoding="utf-8")).get("pinned") or []
            out += list(pin.keys() if isinstance(pin, dict) else pin)
    return out


def unpinned(say: str, chars: str, pins: list[str]) -> list[dict]:
    """watch_hits 再扣掉落在 pinned 詞內的字。"""
    cover: set[int] = set()
    for w in pins:
        for m in re.finditer(re.escape(w), say):
            cover.update(range(m.start(), m.end()))
    return [{"char": ch, "at": i, "context": say[max(0, i - 4):i + 5]}
            for i, ch in enumerate(say) if ch in chars and i not in cover]


def scan(lines: list[str], rules: list[dict], chars: str, pins: list[str]) -> list[dict]:
    """講稿每行（字幕原文，可含 {顯示|讀}／{{註}}；雙語行只看 ‖ 左側）→ 未鎖讀音的多音／易錯字 [{line, char, context}]。"""
    out = []
    for n, raw in enumerate(lines, 1):
        text = strip_notes(raw.split("‖")[0])
        if not re.search(r"[一-鿿]", text):
            continue
        out += [dict(h, line=n) for h in unpinned(to_say(text, rules)[0], chars, pins)]
    return out


def _main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="PolyPinGate：配音前列出未鎖讀音的多音／易錯字（POLY_UNPINNED → exit 1）")
    ap.add_argument("cmd", choices=["scan"])
    ap.add_argument("script", help="講稿（design/script.tts.md 等，逐行）")
    ap.add_argument("--reading-lexicon", default="", help="片內詞表（逗號分隔）；省略＝講稿同目錄 reading.json")
    ap.add_argument("--reading-profile", default="tw")
    a = ap.parse_args(argv)
    sp = Path(a.script)
    auto = sp.parent / "reading.json"
    extra = [x for x in a.reading_lexicon.split(",") if x] or ([str(auto)] if auto.exists() else [])
    hits = scan(sp.read_text(encoding="utf-8").splitlines(), load_rules(extra, profile=a.reading_profile), watch_chars(), load_pins(extra))
    for h in hits:
        print(f"POLY_UNPINNED L{h['line']}「{h['char']}」…{h['context']}…")
    print(f"POLY_UNPINNED {len(hits)}（加詞表規則、行內 {{顯示|讀}}，或片內 reading.json \"pinned\": [\"詞\"] 確認讀音）" if hits else "POLY_OK")
    return 1 if hits else 0


if __name__ == "__main__":
    import sys
    sys.exit(_main(sys.argv[1:]))
