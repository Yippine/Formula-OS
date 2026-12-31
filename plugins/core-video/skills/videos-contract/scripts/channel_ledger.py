"""channel_ledger — 頻道歸屬＋人聲語言帳（references/channel-voice-ledger.yaml）的唯一讀取模組（261123 i237）。
消費者：video_slate_merge.route_hint（ingest 頻道提示）、video-audit route_gate（Route 閘）、video-plan／video-create 查語言。純函式，不寫檔。"""
from pathlib import Path

LEDGER = Path(__file__).resolve().parents[1] / "references" / "channel-voice-ledger.yaml"


def load(path=LEDGER):
    import yaml_fast
    return yaml_fast.safe_load(Path(path).read_text(encoding="utf-8"))


def hits(text, kws):
    low = str(text).lower()
    return [k for k in kws if (k.lower() in low if k.isascii() and len(k) > 3 else k in str(text))]


def classify(text, led=None):
    """TopicOwnRouteLaw（v2）判讀 → {"channel": 頻道|None, "kw": 命中詞, "tier": strong|weak|ambiguous|none}。
    優先序：強詞單邊 ≻ 兩邊強詞＝歧義（交人）≻ 弱詞單邊 ≻ 無。強詞永遠壓過弱詞（大腦／神經 ≻ 睡眠／情緒）。pins 由呼叫端先查。"""
    led = led or load()
    ch, wk = led["channels"], led.get("weak") or {}
    a, m = hits(text, ch["ai-brain"]), hits(text, ch["mind-science"])
    if a and m:
        return {"channel": None, "kw": "%s／%s" % (a[0], m[0]), "tier": "ambiguous"}
    if a or m:
        return {"channel": "ai-brain" if a else "mind-science", "kw": (a or m)[0], "tier": "strong"}
    wa, wm = hits(text, wk.get("ai-brain") or []), hits(text, wk.get("mind-science") or [])
    if bool(wa) != bool(wm):
        return {"channel": "ai-brain" if wa else "mind-science", "kw": (wa or wm)[0], "tier": "weak"}
    return {"channel": None, "kw": "%s／%s" % (wa[0], wm[0]) if wa else "", "tier": "ambiguous" if wa else "none"}


def channel_hint(text, led=None):
    """→ (頻道|None, 命中詞)；歧義或無命中＝None。"""
    r = classify(text, led)
    return r["channel"], (r["kw"] if r["channel"] else "")


def pin_of(slug, led=None):
    """使用者已裁個案（pins）→ dict|None。"""
    led = led or load()
    return (led.get("pins") or {}).get(slug) if slug else None


def voice_expect(text, led=None):
    """題材 → (應有人聲語言|None, 命中詞)。en_only 先於 zh_only（能量法則等西方通用題）。"""
    led = led or load()
    v = led["voice"]
    for lang, key in (("en", "en_only"), ("zh", "zh_only")):
        h = hits(text, v[key])
        if h:
            return lang, h[0]
    return None, ""


def voice_for(text, led=None):
    """video-create 選人聲：命中表用表，否則預設 en。"""
    led = led or load()
    return voice_expect(text, led)[0] or led["voice"].get("default", "en")
