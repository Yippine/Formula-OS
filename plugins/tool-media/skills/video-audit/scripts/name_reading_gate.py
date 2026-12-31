#!/usr/bin/env python3
"""name_reading_gate.py — NameReadingGate（261125 i265）：英文段講稿含專名（讀音詞表內的名字）卻沒換讀音送 TTS → FAIL。
證據＝audio/voice/segments-timeline.json 該段 `lex` 含該名（tts_segments 預設詞表＝包內 references/name-pronunciation.json ⊕ 使用者層 ~/.ai-core/config/name-pronunciation.json 寫入）。
舊片無 `lex` 欄＝配音時未換讀音（念成益派恩）→ FAIL，修法：重跑 tts_segments（--resume 只重生含專名的段，刪該段 .key）。
用法：name_reading_gate.py <製作目錄>   exit 1＝FAIL（末行 NAME_READING_BAD n）"""
import json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "text-to-speech" / "scripts"))
import name_lexicon  # noqa: E402
_CJK = re.compile(r"[㐀-鿿]")


def prerecorded_from(d):
    """OutroVoiceLaw：design/outro.cues.json 帶 prerecorded_sig（鏈已套預錄收尾人聲）→ 回 sig[0]（正片自此截斷，逐片 TTS 自介段不會進成品）；否則 None。"""
    f = Path(d) / "design" / "outro.cues.json"
    try:
        cj = json.loads(f.read_text(encoding="utf-8"))
        return float(cj["sig"][0]) if cj.get("prerecorded_sig") else None
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return None


def check(timeline, names, skip_from=None):
    bad = []
    for seg in timeline:
        if seg.get("kind") != "speech":
            continue
        if skip_from is not None and float(seg.get("cum_start_sec", -1)) >= skip_from - 0.05:
            continue   # 該段被預錄人聲取代，不驗
        t = seg.get("spoken") or seg.get("text", "")
        if _CJK.search(t):
            continue
        for n in names:
            if re.search(r"\b%s\b" % re.escape(n), t) and n not in (seg.get("lex") or []):
                bad.append((seg.get("index"), n, t[:40]))
    return bad


def main(argv=None):
    d = Path((argv or sys.argv[1:])[0])
    f = d / "audio" / "voice" / "segments-timeline.json"
    if not f.is_file():
        print("NAME_READING_SKIP（無 segments-timeline.json）"); return 0
    names = [k for k, _ in name_lexicon.load_lexicon()]
    bad = check(json.loads(f.read_text(encoding="utf-8")), names, prerecorded_from(d))
    for i, n, t in bad:
        print(f"seg {i}: 「{n}」未換讀音（會念成益派恩）：{t}")
    print(f"NAME_READING_BAD {len(bad)}" if bad else "NAME_READING_OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
