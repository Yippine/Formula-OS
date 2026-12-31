"""asr_gates.py — asr_check 的比對與 ShoutGate 純邏輯（diff／stray_edges／shout_words），由 asr_check re-export。"""
import difflib, re

_TOK = re.compile(r"[㐀-鿿豈-﫿]|[A-Za-z0-9]+(?:['\-][A-Za-z0-9]+)*")
_DIGIT = re.compile(r"[0-9]")
INTERJ = {"en": {"uh", "um", "hmm", "huh", "oh", "ooh", "whoa", "wow", "ah", "aha", "nah", "shh", "hey", "yay", "oops",
                 "eh", "mm", "hm", "uh-oh", "oof", "ugh", "yeah", "so", "and", "but", "well"},
          "zh": set("嗯啊喔哦欸咦哇蛤呃那噓區嘘唉哎呀耶吼齁")}
SHOUT_ST, SHOUT_DB, SHOUT_MIN_DUR = 7.0, 6.0, 0.12
SHOUT_SUSTAIN = 0.15   # 高音要持續 ≥ 0.15 s 才算喊（濾 pyin 八度誤判：〈代理〉「list.」瞬間 455 Hz 只 7 幀）


def toks(s, lang):
    t = _TOK.findall(s)
    return [x.lower() for x in t] if lang == "en" else t


# 同音字（同聲調）備援表：環境沒有 pypinyin 時用；有 pypinyin 則以 TONE3 拼音交集為準
_HOMO = ["他她它牠祂", "在再", "做作", "的得地", "已以", "像向象", "座坐", "合和", "計記", "里裡裏哩", "于於"]


def _py(ch):
    try:
        from pypinyin import pinyin, Style
        return {x for x in pinyin(ch, style=Style.TONE3, heteronym=True)[0]}
    except Exception:  # noqa: BLE001 — 缺套件或非漢字
        return None


def same_sound(a, b):
    """HomophoneGate：兩個漢字同音（同聲調）。先看拼音（pypinyin，TONE3 讀音有交集），無套件退回備援同音表。"""
    if a == b:
        return True
    pa, pb = _py(a), _py(b)
    if pa and pb:
        return bool(pa & pb)
    return any(a in g and b in g for g in _HOMO)


def is_homophone(script, heard):
    """script／heard 為等長漢字串且逐字同音（他→它、在→再）→ True；這類是 ASR 同音誤聽，不算念錯、不需放行。"""
    return bool(script) and len(script) == len(heard) and all(same_sound(x, y) for x, y in zip(script, heard)) \
        and all(_TOK.fullmatch(x) and not x.isascii() for x in script + heard)


def diff(ref, hyp, lang):
    a, b = toks(ref, lang), toks(hyp, lang)
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        ra, hb = a[i1:i2], b[j1:j2]
        if _DIGIT.search("".join(ra + hb)):
            continue
        sep = " " if lang == "en" else ""
        if lang == "zh" and op == "replace" and is_homophone(sep.join(ra), sep.join(hb)):
            continue   # HomophoneGate：中文同音字差異（他↔它）視為通過
        ctx = sep.join(a[max(0, i1 - 3):i2 + 3])
        out.append({"op": op, "script": sep.join(ra), "heard": sep.join(hb), "context": ctx})
    return out


def is_erhua(d):
    """diff 項：ASR 多聽到「兒／儿」而講稿該處沒有 → 引擎兒化（i156 W16）。"""
    heard, script = d.get("heard") or "", d.get("script") or ""
    return any(ch in heard for ch in "兒儿") and not any(ch in script for ch in "兒儿")


def stray_edges(ref, hyp, lang):
    """句首／句尾多出講稿沒有的詞 → [{where, heard, kind}]；kind＝像語助詞（仍算怪音：沒寫進講稿）｜其他。"""
    a, b = toks(ref, lang), toks(hyp, lang)
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "insert" or i1 not in (0, len(a)):
            continue
        heard = b[j1:j2]
        if _DIGIT.search("".join(heard)):
            continue
        out.append({"where": "head" if i1 == 0 else "tail", "heard": (" " if lang == "en" else "").join(heard),
                    "kind": "像語助詞但不在講稿" if all(h in INTERJ[lang] for h in heard) else "非講稿音"})
    return out


def _semitones(x, ref):
    import math
    return 12 * math.log2(x / ref) if x > 0 and ref > 0 else 0.0


def shout_words(f, words):
    """ShoutGate：逐詞 F0／響度對整句中位數；words＝[[word, start, end, prob], ...]。回 [{word, st, db}]。"""
    try:
        import librosa
        import numpy as np
    except ImportError:
        return None
    y, sr = librosa.load(str(f), sr=16000)
    f0, vflag, _ = librosa.pyin(y, fmin=70, fmax=600, sr=sr, frame_length=1024)
    t = librosa.times_like(f0, sr=sr, hop_length=256)
    rows = []
    for k, (w, st, en, _p) in enumerate(words):
        m = (t >= st) & (t < en) & vflag
        x = y[int(st * sr):int(en * sr)]
        if en - st < SHOUT_MIN_DUR or not len(x):
            continue
        rows.append((w.strip(), f0[m] if m.any() else np.array([]),
                     float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)), k))
    allf = np.concatenate([r[1] for r in rows if len(r[1])] or [np.array([])])
    if len(rows) < 3 or not len(allf):
        return []
    f_med, d_med = float(np.median(allf)), float(np.median([r[2] for r in rows]))
    hop_s = 256 / sr
    out = []
    for w, fz, dbv, k in rows:
        high = fz[fz >= f_med * 2 ** (SHOUT_ST / 12)] if len(fz) else fz
        st_up = _semitones(float(np.median(high)), f_med) if len(high) * hop_s >= SHOUT_SUSTAIN else 0.0
        db_up = dbv - d_med
        if st_up >= SHOUT_ST or db_up >= SHOUT_DB:
            # 硬判＝響度爆、或音高爆在句首／ASR 聽成驚嘆號（喊人的典型）；其餘只列人耳複聽（句中八度誤判多）
            hard = db_up >= SHOUT_DB or k == 0 or "!" in w
            out.append({"word": w, "st": round(st_up, 1), "db": round(db_up, 1), "pos": k, "hard": bool(hard)})
    return out
