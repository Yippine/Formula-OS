#!/usr/bin/env python3
"""semantic_cut.py — SemanticCutLaw＋NoFlickerLaw 產生器層（261122 i152 R1，使用者 583 行 19／49／73／135／145）。

SemanticCutLaw：字幕切點只落在語義／詞的邊界，中英都不得切斷詞。
  - 中文：標點優先；一個語義單位一行放得下就整段不切；放不下才在「語義單位邊界」切成 A｜BC 或 AB｜C。
    字與字之間不再是預設可切點——只有：虛詞／助詞之後、前綴虛詞（從在把被…）之前、名詞片語起頭（一／這／那／每＋量詞）之前、
    「、」列舉之後、中英交界。反例（005 2:08）：`從一張幾｜乎全空的稿紙` 把「幾乎」切斷。
    有 jieba 時以其分詞再加一道「詞內不切」保險；沒有就只靠上列白名單（寧可不切，不可切斷詞）。
  - 英文：只在空白切；空白前一詞是冠詞／介系詞／所有格／助動詞時不切（反例 009 2:50 `written in｜stone`）。
NoFlickerLaw（產生器層）：相鄰 cue 某一行文字相同（譯文同句跨多個主語言 cue）＝同一段 run：
  - 標 `run_zh`／`run_en`（同 id＝同一段，渲染端整段不重新淡入、不熄滅，只換另一行）；
  - 段內 cue 間的停頓 ≤ HOLD_GAP_S 一律橋接（前一 cue 的 end 延到下一 cue 的 start），SRT／任何渲染器都不會在停頓中閃掉；
  - lint `flicker`：同一行文字相同但停頓 > HOLD_GAP_S（橋不起來，會閃）→ 回講稿調整。
反例（003 1:22、002 1:00、009 2:50）：中文一句、英文兩句，中英停頓 0.41–1.21 s 超過舊引擎 0.35 s 門檻 → 中文閃一下再出現。
"""
import re

_CJK = re.compile(r"[㐀-鿿豈-﫿]")
HOLD_GAP_S = 1.5
FUNC_AFTER = set("的了著過嗎呢吧啊是和與及或且並")        # 之後可切（助詞／連接）
PREFIX_BEFORE = set("都就也還把被讓給從向對到而但所因如才又再會要能可在往當")  # 之前可切（綁後面的字）
NP_START = set("一這那每各某幾兩")                              # 名詞片語起頭：後接量詞才算
MEASURE = set("個張隻本件條次種位天年份篇段句頁台臺輛把支塊片間家層步點")
NEVER = {"幾乎", "一樣", "一起", "一定", "一直", "一些", "一般", "一切", "一旦", "這樣", "那樣", "這麼", "那麼",
         "可以", "可能", "因為", "所以", "如果", "而且", "但是", "還是", "就是", "才能", "要是", "到底", "對於", "從來"}
EN_BIND = {"a", "an", "the", "in", "of", "to", "for", "with", "on", "at", "from", "by", "into", "onto", "about",
           "my", "your", "his", "her", "its", "our", "their", "this", "these", "those",
           "is", "are", "was", "were", "be", "will", "would", "can", "could", "should", "must", "i'll", "i'm",
           "you'll", "it's", "not", "very", "so", "too", "more", "most"}

try:  # 可選：有 jieba 就多一道詞內保險
    import jieba  # type: ignore
    jieba.setLogLevel(60)
except Exception:  # noqa: BLE001
    jieba = None


def _jieba_bounds(text: str) -> set[int]:
    out, p = set(), 0
    for w in jieba.cut(text):
        p += len(w); out.add(p)
    return out


def zh_word_ok(text: str, i: int, _cache={}) -> bool:  # noqa: B006
    """text[:i]｜text[i:] 這個中文字間切點是否落在語義邊界（不切斷詞）。"""
    if not (0 < i < len(text)):
        return False
    a, b = text[i - 1], text[i]
    if not (_CJK.match(a) and _CJK.match(b)):
        return True                                    # 中英交界／空白不在此管
    for w in NEVER:                                    # 切點落在保護詞內
        k = text.find(w)
        while k >= 0:
            if k < i < k + len(w):
                return False
            k = text.find(w, k + 1)
    if jieba is not None:
        if text not in _cache:
            _cache[text] = _jieba_bounds(text)
        if i not in _cache[text]:
            return False
    if b in NP_START and i + 1 < len(text) and (text[i + 1] in MEASURE or (b in "一兩幾" and i + 2 < len(text) and text[i + 2] in MEASURE)):
        return True                                    # 名詞片語起頭（使用者 583 行 73 認可 `也是從｜一張幾乎全空的稿紙開始`）
    if a in PREFIX_BEFORE:
        return False                                   # 前綴虛詞綁後面
    if a in FUNC_AFTER:
        return True
    if b in PREFIX_BEFORE:
        return True
    return False


def en_space_ok(text: str, i: int) -> bool:
    """英文在 text[i]（空白）切：前一詞是冠詞／介系詞／所有格／助動詞 → 不切（`written in｜stone` 禁止）。"""
    m = re.search(r"([A-Za-z']+)\W*$", text[:i])
    return not (m and m.group(1).lower() in EN_BIND)


GARDEN_HEAD = ("已經", "正在", "曾經", "早已", "剛剛", "還在", "的", "所")   # 下行以修飾成分起頭＝上行的名詞其實是被修飾語
_END_PUNCT = set("，、。；：！？,.;:!?…）」』")


def garden_path(prev: str, nxt: str) -> bool:
    """LeadIncompleteLaw（i156 W69 turn 691）：上行能自成完整句、下行卻以修飾成分起頭（關係子句「…的夢想｜已經實現的人」）
    ＝觀眾腦袋先收尾再被迫重組（花園路徑）。上行以標點收尾＝本來就是句界，不算。"""
    a, b = (prev or "").strip(), (nxt or "").strip()
    if a.endswith(("那些", "這些", "那個", "這個", "一些", "每個", "那", "這")) or (a and a[-1] in PREFIX_BEFORE | FUNC_AFTER):
        return False                     # 上行停在指示詞／虛詞＝明顯未完（改寫首選）
    return bool(a) and len(a) >= 4 and a[-1] not in _END_PUNCT and b.startswith(GARDEN_HEAD)


def garden_lint(cues: list[dict], key: str = "zh") -> list[dict]:
    """→ lint garden_path：相鄰 cue 同句延續（上行無標點）且下行以「已經／正在／的……」起頭。解法：改寫成上行明顯未完（停在「那些」），或切在「已經｜實現」。"""
    out = []
    for p, c in zip(cues, cues[1:]):
        if garden_path(_line(p, key), _line(c, key)):
            out.append({"id": c.get("id"), "rule": "garden_path",
                        "msg": "「%s｜%s」上行像完整句、下行修飾它（LeadIncompleteLaw）：改寫成上行明顯未完，或把修飾詞留在上行" % (_line(p, key)[-8:], _line(c, key)[:8])})
    return out


def _line(c: dict, key: str) -> str:
    return (c.get(key) or "").strip()


def mark_runs(cues: list[dict], keys=("zh", "en"), hold=HOLD_GAP_S) -> list[dict]:
    """NoFlickerLaw：標 run_{key}、橋接段內停頓；回傳 lint flicker 清單。cues 需含 start／end 與 keys 欄。"""
    F = []
    for key in keys:
        rid = 0
        for k, c in enumerate(cues):
            p = cues[k - 1] if k else None
            same = p is not None and _line(c, key) and _line(c, key) == _line(p, key)
            gap = c["start"] - p["end"] if p is not None else 0.0
            if same and gap <= hold:
                c["run_" + key] = p["run_" + key]
                if gap > 0:
                    p["end"] = round(c["start"], 3)
            else:
                rid += 1; c["run_" + key] = rid
                if same:
                    F.append({"id": c.get("id", k), "rule": "flicker",
                              "msg": "%s 行同一句跨 cue 但停頓 %.2f s > %.1f s，會閃；請併句或縮停頓" % (key, gap, hold)})
    return F
