"""tts_align.py — 詞級時間戳補洞（自 tts_segments 拆出，size-law）。
preset:（VoicePresetLaw）合成不回詞級時間 → seg_NNN.words.json＝[] → word-timeline.json 空。
本模組：①`fill_words` 在 tts_segments 結尾自動補對齊「words 為空的英文段」（--resume 時沿用段的 words 原封不動，只補重生段）；
②`rebuild_word_timeline` 由 segments-timeline.json＋各段 words.json 重建 word-timeline.json（純 Python）；
③`align_tokens` 純演算法（Whisper 詞序列 ↔ 講稿詞，difflib 對位、未命中線性內插）。Whisper 本體在 align_en.py（需 faster-whisper 直譯器）。
words.json 慣例同 tts_segments：offset_sec 相對「原始段檔」開頭（修頭尾前），rebuild 時再扣 trim_head_sec。"""
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_CJK = re.compile(r"[㐀-鿿豈-﫿]")
_WORD = re.compile(r"[A-Za-z0-9]+(?:[.'\-][A-Za-z0-9]+)*")
_TOK = re.compile(r"[㐀-鿿豈-﫿]|[A-Za-z0-9]+(?:[.'\-][A-Za-z0-9]+)*")
norm = lambda w: re.sub(r"[^a-z0-9㐀-鿿豈-﫿]", "", w.lower())  # noqa: E731


def is_en(text: str) -> bool:
    return len(_WORD.findall(text)) > len(_CJK.findall(text))


def has_words(text: str) -> bool:
    return bool(_TOK.search(text or ""))


def lang_of(text: str) -> str:
    """Whisper 語言碼：英文詞多於漢字＝en，否則 zh。"""
    return "en" if is_en(text) else "zh"


def tokenize(text: str) -> list:
    """講稿 → 對時單位：含漢字＝逐字（漢字各一、英數詞一個）；純英文＝空白切（與舊行為相同）。
    中文無空白，舊版 text.split() 會整段變單一 token → 預設 preset: 聲線的中文片 word-timeline 全空（261125 查明）。"""
    return _TOK.findall(text) if _CJK.search(text) else text.split()


def expand_whisper(whisper_words: list) -> list:
    """Whisper 詞 [(word,s,e)] → 逐字展開（同詞內字數等分時間）；含漢字的詞才展開，英文詞原樣。"""
    out = []
    for w, s, e in whisper_words:
        toks = _TOK.findall(w) if _CJK.search(w) else [w]
        for i, t in enumerate(toks):
            out.append((t, s + (e - s) * i / len(toks), s + (e - s) * (i + 1) / len(toks)))
    return out


def load_timeline(out: Path) -> list:
    tl = json.loads((Path(out) / "segments-timeline.json").read_text(encoding="utf-8"))
    return tl["segments"] if isinstance(tl, dict) else tl


def seg_words(out: Path, index: int) -> list:
    f = Path(out) / f"seg_{index:03d}.words.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    except ValueError:
        return []


def rebuild_word_timeline(out: Path) -> int:
    """由 timeline＋各段 words.json 重建 word-timeline.json（與 tts_segments 同公式）；回傳詞數。"""
    out, rows = Path(out), []
    for s in load_timeline(out):
        if s.get("kind") != "speech":
            continue
        head, start = s.get("trim_head_sec", 0.0), s["cum_start_sec"]
        for w in seg_words(out, s["index"]):
            off = round(max(0.0, w["offset_sec"] - head), 3)
            rows.append({"seg": s["index"], **w, "offset_sec": off, "start_abs_sec": round(start + off, 3)})
    (out / "word-timeline.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(rows)


def align_tokens(text: str, whisper_words: list, end: float, floor: float = 0.0) -> list:
    """講稿詞（空白切）對 Whisper 詞 [(word, start, end)…] → [{word, offset_sec, duration_sec}]（原始段檔時間）。
    end＝原始段檔總長；未命中的詞在前後命中詞之間線性內插（floor＝可內插的最早秒，通常＝trim_head）。"""
    toks = tokenize(text)
    if _CJK.search(text):
        whisper_words = expand_whisper(whisper_words)
    if not toks:
        return []
    a, b = [norm(t) for t in toks], [norm(w[0]) for w in whisper_words]
    t0, t1 = [None] * len(toks), [None] * len(toks)
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal" or (op == "replace" and i2 - i1 == j2 - j1):
            for k in range(i2 - i1):
                t0[i1 + k], t1[i1 + k] = whisper_words[j1 + k][1], whisper_words[j1 + k][2]
    n = len(toks)
    for i in range(n):
        if t0[i] is not None:
            continue
        p = i - 1
        while p >= 0 and t1[p] is None:
            p -= 1
        q = i
        while q < n and t0[q] is None:
            q += 1
        ps = t1[p] if p >= 0 else floor
        qs = t0[q] if q < n else end
        cnt, j = q - p - 1, i - p - 1
        t0[i], t1[i] = ps + (qs - ps) * j / cnt, ps + (qs - ps) * (j + 1) / cnt
    return [{"word": w, "offset_sec": round(max(0.0, t0[i]), 3), "duration_sec": round(max(0.05, t1[i] - t0[i]), 3)}
            for i, w in enumerate(toks)]


def missing_indices(out: Path) -> list:
    """words 為空的語音段（preset:／重生後；英文與中文皆補，中文逐字）。"""
    return [s["index"] for s in load_timeline(out)
            if s.get("kind") == "speech" and not seg_words(out, s["index"]) and has_words(s["text"])]


def fill_words(args) -> int:
    """tts_segments 結尾呼叫：補對齊缺詞級時間的英文段並重建 word-timeline.json；失敗只警告（不擋整條鏈）。"""
    if getattr(args, "align", "auto") == "off":
        return 0
    out = Path(args.out)
    miss = missing_indices(out)
    if not miss:
        return 0
    print(f"詞級對時：{len(miss)} 段無詞級時間（preset／重生）→ align_en.py 補齊")
    r = subprocess.run([sys.executable, str(HERE / "align_en.py"), str(out), "--only", ",".join(map(str, miss))])
    if r.returncode != 0:
        print(f"WARN ALIGN_FAILED（exit {r.returncode}）：word-timeline 缺 {len(miss)} 段；手動補跑 python3 {HERE / 'align_en.py'} {out}", file=sys.stderr)
    return 0
