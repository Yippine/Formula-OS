#!/usr/bin/env python3
"""SyllablePace — 逐句音節語速（語速不該只看英文單字數）。

舊法（complete_gate.pace／speech-stats）：全片或每角色「詞／分」「字／分」一個平均數 → 單句念很快會被平均掉，且詞數不等於念的長度
（"GPT" 與 "unbelievably" 都算 1 詞）。
新法：每個配音段（segments-timeline.json 的 speech 段＝一句）算「音節／有聲秒」，單句超上限即擋。
- 英文：規則式母音群計音節＋例外表；數字、年份、單位、縮寫先展開成實際念法再數（GPT＝jee-pee-tee 3 音節、16 GB＝sixteen gigabytes 5、2024＝twenty twenty-four 5）。
- 中文：一字一音節（CJK 字數）；夾雜的英文／數字照英文法展開後併入。
- 中英換算：兩者都以「音節／秒」為單位，語言各自門檻（見 LIMITS 註解，由已過審片實測分布定標）。
離線純 python，無外部套件（沒有 CMU 字典可用時的規則式實作；誤差以逐句上限 + 餘裕吸收）。
本模組的 syllables()／seg_units() 也是 pace_fit 調速與 speech-stats 的唯一計數（261222）。
用法：syllable_pace.py VDIR_OR_TIMELINE [--lang en|zh]   exit 0 過｜1 有太快句
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

CJK = re.compile(r"[㐀-鿿豈-﫿]")
# 本檔＝全鏈唯一音節計數（pace_fit 調速、tts_segments 語速統計／警示、complete_gate C4 共用；禁他處另寫一份）。
# 舊詞數口徑 → 音節口徑換算：認可錨點（英文主持人 177.5 WPM）所在的既有稿實測音節／詞。
# 算法（261222）：life 片各自最新版 segments-timeline 的英文 speech 段，Σen_syllables(spoken) ÷ Σ英數詞：
#   41 片 947 句＝13566／10206＝1.329；主持人 832 句＝1.338（其段長口徑 177.6 WPM，正好對上 177.5 錨點）。取 1.33。
SYL_PER_WORD = 1.33


def from_wpm(wpm: float) -> float:
    """舊「詞／分」→「音節／秒」。"""
    return round(wpm * SYL_PER_WORD / 60, 2)
# ---------- 數字念法 ----------
_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
         "seventeen eighteen nineteen").split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def int_words(n: int) -> str:
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + (" " + _ONES[n % 10] if n % 10 else "")
    if n < 1000:
        return _ONES[n // 100] + " hundred" + (" " + int_words(n % 100) if n % 100 else "")
    for div, name in ((10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand")):
        if n >= div:
            return int_words(n // div) + " " + name + (" " + int_words(n % div) if n % div else "")
    return str(n)


def number_words(tok: str) -> str:
    t = tok.replace(",", "")
    if re.fullmatch(r"\d+\.\d+", t):
        a, b = t.split(".")
        return number_words(a) + " point " + " ".join(_ONES[int(c)] for c in b)
    if not t.isdigit():
        return tok
    n = int(t)
    if 1100 <= n <= 2099 and len(t) == 4 and not (2000 <= n <= 2009):   # 年份：twenty twenty-four；2000–2009 照整數念
        hi, lo = divmod(n, 100)
        return int_words(hi) + (" " + ("oh " + _ONES[lo] if lo < 10 else int_words(lo)) if lo else " hundred")
    if len(t) > 9 or (len(t) > 1 and t[0] == "0"):   # 超長／前導 0 → 逐位念
        return " ".join(_ONES[int(c)] for c in t)
    return int_words(n)


UNITS = {"gb": "gigabytes", "mb": "megabytes", "kb": "kilobytes", "tb": "terabytes", "ms": "milliseconds",
         "ghz": "gigahertz", "hz": "hertz", "km": "kilometers", "kg": "kilograms", "fps": "f p s", "b": "billion",
         "k": "thousand", "m": "million", "x": "times", "s": "seconds", "min": "minutes", "px": "pixels"}
# 當單字念的縮寫（其餘全大寫縮寫逐字母念）
ACRO_WORD = {"RAM": 1, "ROM": 1, "NASA": 2, "JSON": 2, "LORA": 2, "LoRA": 2, "GUI": 2, "SQL": 2, "YAML": 2, "NPM": 3, "CUDA": 2,
             "SaaS": 1, "REACT": 2, "ReAct": 2, "BERT": 1, "LLAMA": 2, "WASM": 2, "OAuth": 2, "SOP": 3, "UU": 2, "AI": 2, "OK": 2,
             "UI": 2, "TV": 2, "PC": 2, "ID": 2, "IQ": 2, "HR": 2, "KV": 2, "PDF": 3, "CSV": 3, "USB": 3, "API": 3, "GPU": 3,
             "CPU": 3, "LLM": 3, "GPT": 3, "SDK": 3, "CLI": 3, "MCP": 3, "RAG": 3, "URL": 3, "HTML": 4, "FP16": 6, "INT8": 4, "INT4": 4}
LETTER_SYL = {c: 1 for c in "ABCDEFGHIJKLMNOPQRSTUVXYZ"}
LETTER_SYL["W"] = 3   # double-u

# 規則式易錯字（母音群法會錯的常見字）
EXC = {"the": 1, "are": 1, "were": 1, "one": 1, "once": 1, "two": 1, "every": 2, "everything": 3, "everyone": 3, "different": 3,
       "business": 2, "interesting": 3, "evening": 2, "family": 3, "camera": 3, "average": 3, "several": 3, "memory": 3,
       "memories": 3, "chocolate": 3, "comfortable": 3, "vegetable": 3, "natural": 3, "general": 3, "usually": 3, "really": 2,
       "idea": 3, "ideas": 3, "area": 3, "real": 1, "being": 2, "doing": 2, "going": 2, "seeing": 2, "agent": 2, "agents": 2,
       "quiet": 2, "science": 2, "scientist": 3, "diet": 2, "client": 2, "lion": 2, "violin": 3, "create": 2, "created": 3,
       "creating": 3, "creative": 3, "video": 3, "radio": 3, "audio": 3, "ratio": 3, "studio": 3, "per": 1, "people": 2,
       "whole": 1, "who": 1, "whose": 1, "okay": 2, "ok": 2, "poem": 2, "poet": 2, "quantization": 4, "quantize": 2,
       "quantized": 2, "embedding": 3, "embeddings": 3, "token": 2, "tokens": 2, "prompt": 1, "prompts": 1, "cache": 1,
       "cached": 1, "queue": 1, "gigabyte": 3, "gigabytes": 3, "megabytes": 3, "kilobytes": 3, "terabytes": 3,
       "milliseconds": 4, "twenty": 2, "thirty": 2, "forty": 2, "fifty": 2, "sixty": 2, "seventy": 3, "eighty": 2, "ninety": 2,
       "eleven": 3, "twelve": 1, "seven": 2, "billion": 2, "million": 2, "thousand": 2, "hundred": 2, "times": 1, "oh": 1,
       "point": 1, "hertz": 1, "kilometers": 4, "kilograms": 3, "gigahertz": 3, "pixels": 2, "its": 1, "it's": 1,
       "mind": 1, "science": 2, "karma": 2, "workflow": 2, "loop": 1, "human": 2, "stop": 1, "tool": 1, "permission": 3,
       "react": 2, "chatgpt": 4, "openai": 4, "github": 2, "youtube": 2, "iphone": 2, "python": 2, "linux": 2, "nvidia": 3}

_V = re.compile(r"[aeiouy]+")


def word_syllables(w: str) -> int:
    lw = w.lower().strip("'’")
    if not lw:
        return 0
    if lw in EXC:
        return EXC[lw]
    base = lw
    for suf in ("'s", "’s"):
        if base.endswith(suf):
            base = base[: -len(suf)]
    base = base.replace("'", "").replace("’", "")
    if base in EXC:
        return EXC[base]
    n = len(_V.findall(base))
    if base.endswith("e") and not base.endswith(("le", "ee", "ie", "ye", "oe")) and n > 1:
        n -= 1   # 尾無聲 e
    elif base.endswith("le") and len(base) > 2 and base[-3] in "aeiouy" and n > 1:
        n -= 1   # "able" 之外的 "-ale/-ole" 等
    if re.search(r"[^aeiouy]ed$", base) and not re.search(r"[td]ed$", base) and n > 1:
        n -= 1   # jumped／played 的 -ed 不成音節
    if re.search(r"(?:[^aeiouylsxzc]|[^aeiouy][cgs]h?)es$", base) and not re.search(r"(?:ch|sh|[sxz]|ge|ce|se)s$", base) and n > 1:
        n -= 1   # makes／takes
    n += len(re.findall(r"[^aeiouy]ia|io(?!u)|ua(?!r)|eo|iu", base)) if len(base) > 4 else 0   # 母音分讀：-ial/-ion 例外極多，保守少加
    n += len(re.findall(r"(?<![tcgx])iou", base))
    n -= len(re.findall(r"tion|sion|cian|tious|cious|gion", base))   # -tion／-sion 的 io 是一個音節（上面誤加）
    return max(1, n)


def split_camel(tok: str) -> list:
    return re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", tok) or [tok]


def token_syllables(tok: str) -> int:
    t = tok.strip(".,;:!?()[]{}\"“”‘’—–-/")
    if not t:
        return 0
    if t in ACRO_WORD:
        return ACRO_WORD[t]
    if t.upper() in ACRO_WORD and t.isupper():
        return ACRO_WORD[t.upper()]
    if re.fullmatch(r"\d[\d,]*(?:\.\d+)?%?", t):
        pct = t.endswith("%")
        return sum(word_syllables(w) for w in number_words(t.rstrip("%")).replace("-", " ").split()) + (2 if pct else 0)
    m = re.fullmatch(r"(\d[\d,]*(?:\.\d+)?)\s*([A-Za-z]{1,3})", t)   # 16GB／3x／70B
    if m and m.group(2).lower() in UNITS:
        return token_syllables(m.group(1)) + token_syllables(UNITS[m.group(2).lower()])
    if t.isupper() and t.isalpha() and len(t) <= 6:   # 未收錄縮寫：逐字母念
        return sum(LETTER_SYL.get(c, 1) for c in t)
    if "-" in tok.strip("-") or "/" in tok:
        return sum(token_syllables(p) for p in re.split(r"[-/]", tok) if p)
    parts = split_camel(t) if re.search(r"[a-z][A-Z]|[A-Za-z]\d|\d[A-Za-z]", t) else [t]
    if len(parts) > 1:
        return sum(token_syllables(p) for p in parts)
    return word_syllables(t)


def en_syllables(text: str) -> int:
    text = re.sub(r"【[^】]*】|\[[^\]]*\]", " ", str(text or ""))
    text = re.sub(r"\b(\d[\d,]*(?:\.\d+)?)\s+([A-Za-z]{1,3})\b",
                  lambda m: m.group(1) + m.group(2) if m.group(2).lower() in UNITS else m.group(0), text)
    return sum(token_syllables(tok) for tok in re.split(r"\s+|…|\.{2,}", text) if tok)


def zh_syllables(text: str) -> int:
    """中文一字一音節；夾雜的英文／數字照英文法展開（GPT-4 → 3＋1）。"""
    text = re.sub(r"【[^】]*】|\[[^\]]*\]", " ", str(text or ""))
    n = len(CJK.findall(text))
    for m in re.finditer(r"[A-Za-z0-9][A-Za-z0-9.,%'’/-]*", text):
        n += token_syllables(m.group(0))
    return n


def syllables(text: str, lang: str) -> int:
    return zh_syllables(text) if lang == "zh" else en_syllables(text)


def seg_units(seg: dict, lang: str) -> int:
    """一個 speech 段的音節數：以實際念出的字為準（{{…}} 只顯示不念者已從 say／spoken 去除；舊 timeline 退回 text）。"""
    return syllables(seg.get("say") or seg.get("spoken") or seg.get("text") or "", lang)


# ---------- 門檻 ----------
# 單位：音節／有聲秒（逐句，speech 段 duration_sec；段長含頭尾 60 ms 殘響）。
# 來源（261128 實測：38 部已配音片最新版 segments-timeline，各取 ≥1.5 s 的句，重現見 tests/test_syllable_pace.py::test_calibration_note）：
#   英文 1112 句：中位 3.81、p90 4.73、p95 5.00、p99 5.69、最大 7.42（少數離群 quantization 7.42、tokens 6.82）
#   中文  415 句：中位 4.38、p90 5.08、p95 5.36、p99 6.05、最大 6.15
# 上限＝各語言 p99 之上留 0.3 餘裕取整：en 6.0、zh 6.3（約 1% 的既有句會被擋＝真正偏快的離群句）。
# 中英換算：兩者皆以「音節／秒」為單位；中文一字一音節，實測中位 4.38 vs 英文 3.81（中文密度高約 15%，故 zh 上限略高）。
# 短句（<1.5 s，語氣詞如 "Wait."）量測誤差大，不判。
LIMITS = {"en": {"max": 6.0, "min_sec": 1.5}, "zh": {"max": 6.3, "min_sec": 1.5}}


def sentences(tl: list):
    for s in tl:
        if s.get("kind") == "speech" and s.get("text"):
            yield s


def check(timeline: list, lang: str, limits: dict | None = None) -> dict:
    lim = limits or LIMITS[lang]
    rows, bad = [], []
    for s in sentences(timeline):
        sec = float(s.get("duration_sec") or 0)
        syl = seg_units(s, lang)
        rate = round(syl / sec, 2) if sec else 0.0
        row = {"index": s.get("index"), "role": s.get("role"), "text": s["text"], "syl": syl, "sec": sec, "rate": rate}
        rows.append(row)
        if sec >= lim["min_sec"] and rate > lim["max"]:
            bad.append(row)
    rates = sorted(r["rate"] for r in rows if r["sec"] >= lim["min_sec"])
    return {"ok": not bad, "lang": lang, "n": len(rows), "bad": bad,
            "p50": rates[len(rates) // 2] if rates else 0, "max": rates[-1] if rates else 0,
            "issues": ["句 %s（%s）%.1f 音節／秒 > %.1f：%s…（需放慢該句 rate 或拆句；需補 %.1fs）" % (
                b["index"], b["role"], b["rate"], lim["max"], b["text"][:40], b["syl"] / lim["max"] - b["sec"]) for b in bad]}


def load_timeline(p) -> tuple[list, str]:
    p = Path(p)
    vd = p if p.is_dir() else None
    tl = p / "audio" / "voice" / "segments-timeline.json" if vd else p
    lang = "en"
    if vd:
        st = vd / "audio" / "voice" / "speech-stats.json"
        if st.is_file():
            lang = json.loads(st.read_text(encoding="utf-8")).get("lang", "en")
    return json.loads(tl.read_text(encoding="utf-8")), lang


def run(vd) -> dict:
    tl, lang = load_timeline(vd)
    return check(tl, lang)


def main(argv=None) -> int:
    a = list(argv if argv is not None else sys.argv[1:])
    if not a:
        print(__doc__)
        return 2
    try:
        tl, lang = load_timeline(a[0])
        if "--lang" in a:
            lang = a[a.index("--lang") + 1]
        r = check(tl, lang)
    except Exception as e:  # noqa: BLE001 — 閘出錯＝不過
        print("SyllablePace 不過：閘出錯 %s: %s" % (type(e).__name__, e))
        return 1
    if r["ok"]:
        print("✔ SyllablePace：%d 句，中位 %s、最快 %s 音節／秒（上限 %s）" % (r["n"], r["p50"], r["max"], LIMITS[lang]["max"]))
        return 0
    print("SyllablePace 不過：" + "；".join(r["issues"]))
    return 1


if __name__ == "__main__":
    sys.exit(main())
