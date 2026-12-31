#!/usr/bin/env python3
"""
tts_segments.py — 分段文字轉語音 + 時間軸產出（edge-tts／Kokoro 封裝）

用途：影片口白／工作 Demo 口白（調用即同意 AI 配音，ConsentLaw）。

輸入：
  --input <path>   JSON 陣列或 markdown／純文字講稿（每行一段）
                   JSON 段：{"text", "role", "voice", "rate", "pitch", "volume", "gap", "pre"} 或 {"silence": 秒}
                   講稿標記（md／txt）：行首【AI】＝role ai；【重】＝該段 rate 再 −8%（相對角色／全域 rate）、volume +10%；
                   行內／＝短停 0.3 s、／／＝長停 0.8 s（在該處切段；切出 < 5 字的短段併入下一段，免 NoAudioReceived）；
                   【靜 2.2s】單獨一行＝純靜音段；
                   表演標記【升】【落】【輕】【情 X】見 tts_marks.py（v5 §6.1）；
                   以 # > | ``` 開頭的行略過
  --voice <name>    預設 zh-TW-HsiaoChenNeural（role 未對應 --voice-map 時用）
  --rate/--pitch/--volume  全域預設（如 +18%、-2Hz、+10%）
  --voice-map       角色表：host=zh-TW-YunJheNeural,ai=zh-TW-HsiaoYuNeural|+20%|+3Hz（voice|rate|pitch|volume）
                    voice 可帶引擎前綴：edge:<edge 聲線>（預設）｜kokoro:<am_michael 等>（本機 Apache-2.0；
                    rate +10%→speed 1.10、volume 換成增益、pitch 不支援會警告；詞級時間戳取 Kokoro token 時碼）｜
                    preset:<名>（VoicePresetLaw：讀使用者層聲音配方，跑 合成→換音色→變調→後期→響度 整條鏈；見 voice_preset.py）
  --voice-presets   聲音配方目錄（亦可 TTS_VOICE_PRESETS；預設 ~/.ai-core/config/voices）
  --kokoro-python   Kokoro 直譯器（亦可 KOKORO_PYTHON；預設 ~/.cache/venvs/wc-tts → ~/venvs/kokoro）；KOKORO_DEVICE 預設 cpu
  --lexicon         只改「送去合成」的文字、不改時間軸與字幕：Name=Pronunciation（逗號分隔；人名讀音取 creator-profile creator_name）
  （片內讀音落檔：講稿同目錄 name-lexicon.json；帶 --lexicon 會合併寫回，--resume 補段免再帶，PieceLexiconLaw）
  雙語講稿：一行內「英文 ‖ 中文」→ 只合成 ‖ 左側，右側寫入該段 gloss（兩側以／切段時段數須一致），供 video-subtitle clause_cues.py 出雙語逐子句字幕
  --out <dir>       輸出目錄（預設 ./tts_out）
  --gap <sec>       段間靜音秒數（段未指定 gap 時用；預設 0.5；--resume 未帶 --gap 時沿用上輪時間軸最常見段間停頓，ResumeGapLaw）
  --no-trim         不修頭尾靜音（edge-tts 每段頭尾約 0.1／0.5 s 靜音；預設修到 −45 dBFS 各留 60 ms）
  --no-merge        跳過合併步驟
  --python <path>   edge-tts 所在直譯器（亦可設 EDGE_TTS_PYTHON；預設 ~/venvs/edge-tts）
  --retries <n>     每段失敗重試次數（預設 6，指數退避；0 位元組輸出視同失敗）
  --resume          依內容快取鍵（sha1(text+voice+rate+pitch+volume)，seg_NNN.key）沿用既有段落；
                    插入／刪除段落後段號位移也命中（無 .key 的舊段退回段號比對，但須上輪時間軸／詞級文字與本段一致才沿用，否則重生）
  --lead <sec>      合併時前置靜音秒數（調片長免重合成）
  --no-auto-upgrade 偵測到 403（Sec-MS-GEC 過舊）時不自動 pip install -U edge-tts
  --align auto|off  結尾對「詞級時間為空的英文段」（preset: 不回詞級時間／重生段）補跑 align_en.py（wc-tts）；--resume 沿用段的 words 保留

負數值請寫 --rate=-10%／--pitch=-2Hz（亦已自動相容空白寫法）。
退出碼：0＝全部段落完成且統計檔已寫；2＝有段落未完成（stdout 最後一行固定 `TTS_INCOMPLETE k/N → 加 --resume 續跑`）。

輸出（於 --out 目錄）：
  seg_001.mp3（edge）／seg_001.wav（kokoro）, ...（原始合成）＋ seg_NNN.key（內容快取鍵）
  segments-timeline.json  [{index, kind, text, role, voice, rate, pitch, volume, file, duration_sec,
                            raw_duration_sec, trim_head_sec, pre_sec, gap_after_sec, cum_start_sec}]
  word-timeline.json      [{seg, word, offset_sec（相對修剪後段首）, duration_sec, start_abs_sec}]
  speech-stats.json       {chars, voiced_sec, cpm, lang, wpm?, method, by_role}（QG-S2 唯一量法：修頭尾後段長合計；
                          英文稿 lang=en 另出 wpm＝英文詞數 ÷ 有聲分鐘）
  combined.wav（＋ --combined-name 指定的 mp3／m4a）；多角色時另出 combined.{role}.wav 分軌
"""

# RESGATE_SELF_LEASE：各引擎（tts_engines／voice_preset／voice_engine_server）自行依實際用量向 resgate 申報；外層 `resgate run` 包本腳本會直通不再排隊（261125 rc=241 雙重排隊）
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tts_marks import apply_marks, finish_pieces, parse_heads  # noqa: E402
import tts_align  # noqa: E402
import zh_reading  # noqa: E402
from tts_engines import (KOKORO_SNIPPET, KokoroWorker, SynthError,  # noqa: E402,F401
                         find_kokoro_python, pct_to_float)
from voice_preset import PresetWorker  # noqa: E402

SEG_KEYS = ("text", "role", "voice", "rate", "pitch", "volume", "gap", "pre", "emph", "gloss", "tone", "soft", "emotion", "level_db", "slow")
GLOSS_SEP = "‖"
SHORT_PAUSE, LONG_PAUSE = 0.3, 0.8
EMPH_RATE_DELTA, EMPH_VOLUME = -8, "+10%"   # 【重】：相對該段 rate 再 −8%（v3；v2 固定 +0% 在負 rate 片種反而變快）
MIN_SEG_CHARS, MIN_SEG_WORDS = 5, 3         # ／ 切出的段 < 5 個中文字（英文 < 3 詞）併入下一段（261106 r3 T1：4 字段 NoAudioReceived）
_CJK_END = re.compile(r"[㐀-鿿豈-﫿，。、！？；：「」『』（）]$")


def is_short(txt: str) -> bool:
    cjk = len(_CJK.findall(txt)); words = len(_WORD.findall(txt))
    return (words < MIN_SEG_WORDS) if words > cjk else (cjk + words < MIN_SEG_CHARS)
_SILENCE_LINE = re.compile(r"^【靜\s*([\d.]+)\s*s?[^】]*】")


def parse_markup_line(line: str) -> list[dict]:
    """講稿一行 → 0..n 段。【AI】→role ai；【重】→emph（rate 相對 −8%、volume +10%）；行內／／＝0.8 s、／＝0.3 s 停頓並切段
    （切出的段 < MIN_SEG_CHARS 字時不切，併入下一段，停頓改由標點承擔）；【靜 Ns】＝靜音段。"""
    line = line.strip()
    m = _SILENCE_LINE.match(line)
    if m:
        return [{"silence": float(m.group(1))}]
    line = zh_reading.protect_note_slash(line)   # TermNoteLaw：{{註}} 內的「／」不是停頓
    gloss_parts = None
    if GLOSS_SEP in line:
        line, gl = (x.strip() for x in line.split(GLOSS_SEP, 1))
        gloss_parts = [x.strip() for x in re.split(r"／／|／", gl) if x.strip()]
    base, line = parse_heads(line)
    out = []
    parts = re.split(r"(／／|／)", line)
    carry = ""
    for i in range(0, len(parts), 2):
        txt = carry + parts[i].strip()
        carry = ""
        sep = parts[i + 1] if i + 1 < len(parts) else ""
        if txt and sep and i + 2 < len(parts) and is_short(txt):
            carry = txt + ("" if _CJK_END.search(txt) else " ")
            continue
        if txt:
            seg = dict(base, text=txt)
            _inline(seg)
            if sep:
                seg["gap"] = LONG_PAUSE if sep == "／／" else SHORT_PAUSE
            out.append(seg)
        elif sep and out:            # 連續標記：停頓加到前一段
            out[-1]["gap"] = max(out[-1].get("gap", 0), LONG_PAUSE if sep == "／／" else SHORT_PAUSE)
    gloss_parts = zh_reading.restore_note_slash(out, gloss_parts)
    if gloss_parts is not None:
        if len(gloss_parts) == len(out):
            for o, g in zip(out, gloss_parts):
                o["gloss"] = g
        elif out:                         # 段數不一致（含短段併入）：整句譯文掛第一段，其餘段標 gloss_cont
            out[0]["gloss"] = ("" if _CJK_END.search(gloss_parts[0]) else " ").join(gloss_parts)
            for o in out[1:]:
                o["gloss_cont"] = True
    return out


def _inline(seg: dict) -> dict:
    """ReadingLaw 行內標記 {顯示|讀}：text 只留顯示字，原文存 inline 供送 TTS 換字；{{註}} 見 zh_reading.apply_notes。"""
    if not zh_reading.apply_notes(seg) and zh_reading.INLINE.search(seg.get("text", "")):
        seg["inline"] = seg["text"]
        seg["text"] = zh_reading.strip_inline(seg["text"])
    return seg


def load_segments(input_path: Path) -> list[dict]:
    """回傳段落 dict 清單（text 或 silence 段）。JSON 字串元素、md 行皆解析講稿標記。"""
    text = input_path.read_text(encoding="utf-8")
    segs: list[dict] = []
    if input_path.suffix.lower() == ".json":
        data = json.loads(text)
        for item in data:
            if isinstance(item, str):
                segs += parse_markup_line(item)
            elif isinstance(item, dict):
                if item.get("silence"):
                    segs.append({"silence": float(item["silence"])}); continue
                d = {k: item[k] for k in SEG_KEYS if item.get(k) not in (None, "")}
                d["text"] = str(item.get("text", "")).strip()
                if d["text"]:
                    segs.append(_inline(d))
        return segs
    # markdown / plain text：每個非空行視為一段（去除 "1. " 等有序清單前綴）
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("#", ">", "|", "```")):
            continue
        line = re.sub(r"^\s*(\d+[.)]|[-*])\s+", "", line)
        if line:
            segs += parse_markup_line(line)
    return segs


def parse_voice_map(spec: str | None) -> dict:
    """host=zh-TW-YunJheNeural,ai=zh-TW-HsiaoYuNeural|+20%|+3Hz → {role: {voice, rate?, pitch?, volume?}}"""
    out = {}
    for item in (spec or "").split(","):
        if "=" not in item:
            continue
        role, val = item.split("=", 1)
        f = [x.strip() for x in val.split("|")]
        d = {"voice": f[0]}
        for k, v in zip(("rate", "pitch", "volume"), f[1:]):
            if v:
                d[k] = v
        out[role.strip()] = d
    return out


def split_engine(voice: str) -> tuple[str, str]:
    """'kokoro:am_michael' → ('kokoro', 'am_michael')；無前綴或 edge: → ('edge', 聲線)。"""
    if ":" in voice:
        eng, v = voice.split(":", 1)
        if eng in ("edge", "kokoro", "preset"):
            return eng, v
    return "edge", voice


def parse_lexicon(spec: str | None) -> list[tuple[str, str]]:
    out = []
    for item in (spec or "").split(","):
        if "=" in item:
            a, b = item.split("=", 1)
            if a.strip():
                out.append((a.strip(), b.strip()))
    return out


def default_name_lexicon() -> list[tuple[str, str]]:
    """NameReadingLaw：預設專名讀音（包內通用範例 ⊕ 使用者人格帳本 name-pronunciation.json），各片鏈腳本不必記得帶 --lexicon。"""
    import name_lexicon
    return name_lexicon.load_lexicon()


def merge_lexicon(user: list, default: list | None = None) -> list:
    """預設在前、片內同名鍵覆寫（不重複）。"""
    d = dict(default_name_lexicon() if default is None else default)
    d.update(dict(user))
    return list(d.items())


def piece_lexicon(args) -> list:
    """PieceLexiconLaw（補段漏帶 --lexicon 會念錯專名）：片內專名讀音落檔＝講稿同目錄 name-lexicon.json；
    --lexicon 有帶 → 合併寫回檔（之後 --resume／補段免再帶）；沒帶 → 讀檔。"""
    f = Path(args.input).resolve().parent / "name-lexicon.json"
    saved = {}
    try:
        saved = json.loads(f.read_text(encoding="utf-8")).get("lexicon", {}) if f.exists() else {}
    except (OSError, ValueError):
        saved = {}
    given = dict(parse_lexicon(args.lexicon))
    if given and any(saved.get(k) != v for k, v in given.items()):
        saved.update(given)
        try:
            f.write_text(json.dumps({"lexicon": saved}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"PieceLexicon：片內讀音寫入 {f}")
        except OSError:
            pass
    elif saved and not given:
        print(f"PieceLexicon：沿用片內讀音 {f}（{', '.join(saved)}）")
    return list(saved.items())


def lex_hits(text: str, lex: list) -> list[str]:
    return [a for a, _ in lex if re.search(r"\b%s\b" % re.escape(a), text)]


def apply_lexicon(text: str, lex: list) -> str:
    for a, b in lex:
        text = re.sub(r"\b%s\b" % re.escape(a), b, text)
    return text


def unlex_words(words: list, lex: list) -> list:
    back = {b: a for a, b in lex}
    return [dict(w, word=back.get(w["word"], w["word"])) for w in words]


def resolve_segment(seg: dict, vmap: dict, defaults: dict) -> dict:
    """段落覆寫 ≻ 角色表 ≻ 全域預設。"""
    role = seg.get("role") or "host"
    rm = vmap.get(role, {})
    r = {"role": role}
    for k in ("voice", "rate", "pitch", "volume"):
        r[k] = seg.get(k) or rm.get(k) or defaults[k]
    if seg.get("emph"):
        if not seg.get("rate"):
            r["rate"] = shift_pct(r["rate"], EMPH_RATE_DELTA)
        if not seg.get("volume"):
            r["volume"] = EMPH_VOLUME
    return apply_marks(r, seg, split_engine(r["voice"])[0])


def shift_pct(spec: str, delta: int) -> str:
    """'+18%' 加 delta 個百分點 → '+10%'；無法解析時原樣回傳。"""
    m = re.match(r"^([+-]?\d+)%$", str(spec).strip())
    if not m:
        return spec
    v = int(m.group(1)) + delta
    return f"{v:+d}%"


def seg_key(text: str, r: dict) -> str:
    """段落內容快取鍵：文字＋聲線＋語速＋音高＋音量（--resume 依此命中，段號位移不影響）。"""
    raw = "\x1f".join([text, r["voice"], r["rate"], r["pitch"], r["volume"]])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


_NORM = re.compile(r"[^0-9A-Za-z㐀-鿿豈-﫿]+")


def _norm_text(t) -> str:
    return _NORM.sub("", str(t or "")).lower()


def load_prev_texts(out: Path) -> dict:
    """上一輪 segments-timeline.json 的 {段號: 文字}（主迴圈結尾會覆寫，須先快照）；無檔或壞檔 → {}。"""
    try:
        tl = json.loads((out / "segments-timeline.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    tl = tl["segments"] if isinstance(tl, dict) else tl
    return {int(s["index"]): s.get("text") for s in tl if isinstance(s, dict) and "index" in s and s.get("text") is not None}


def load_prev_gap(out: Path):
    """ResumeGapLaw（261124）：--resume 未帶 --gap → 沿用上輪 segments-timeline.json 非末段語音段最常見的 gap_after_sec；
    防預設 0.5 s 默默改掉既有停頓（曾致主題卡時長漂移）。無檔／壞檔／無樣本 → None。"""
    try:
        tl = json.loads((out / "segments-timeline.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    tl = tl["segments"] if isinstance(tl, dict) else tl
    sp = [t for t in tl if isinstance(t, dict) and t.get("kind") == "speech" and t.get("gap_after_sec") is not None]
    gaps = [round(float(t["gap_after_sec"]), 3) for t in sp[:-1]]
    if not gaps:
        return None
    from collections import Counter
    return Counter(gaps).most_common(1)[0][0]


def legacy_seg_matches(idx: int, text: str, prev_texts: dict, words: list) -> bool:
    """ResumeTextLaw（261122）：無 .key 的舊段，依段號沿用前必須證明「文字沒變」——
    ① 上輪時間軸同段號的文字（標點／空白不計）相等；② 無時間軸時，詞級 words 串起來等於本段文字；③ 兩者皆無證據 → 不沿用（重生）。"""
    want = _norm_text(text)
    if idx in prev_texts:
        return _norm_text(prev_texts[idx]) == want
    got = _norm_text("".join(str(w.get("word", "")) for w in (words or []) if isinstance(w, dict)))
    return bool(got) and got == want


def drop_pace_backup(out: Path, seg_file: Path) -> None:
    """重生／換內容某段時同步刪該段 pace-raw 備份與 pace-applied 紀錄（舊原始音不得蓋回新段）。"""
    raw = out / "pace-raw"
    for f in raw.glob(f"{seg_file.stem}.*") if raw.is_dir() else []:
        f.unlink(missing_ok=True)
    mf = out / "pace-applied.json"
    try:
        man = json.loads(mf.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    changed = False
    for fn in [k for k in man if Path(k).stem == seg_file.stem]:
        man.pop(fn); changed = True
    if changed:
        mf.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")


def load_key_cache(out: Path) -> dict:
    """掃 out/seg_*.key → {key: (mp3 bytes, words json text)}（先讀進記憶體，改名覆寫時不互相踩）。"""
    cache = {}
    for kf in sorted(out.glob("seg_*.key")):
        words = kf.with_suffix(".words.json")
        mp3 = next((kf.with_suffix(e) for e in (".mp3", ".wav") if kf.with_suffix(e).exists()), kf.with_suffix(".mp3"))
        if mp3.exists() and mp3.stat().st_size > 0 and words.exists():
            cache.setdefault(kf.read_text(encoding="utf-8").strip(), (mp3.read_bytes(), words.read_text(encoding="utf-8")))
    return cache


_CJK = re.compile(r"[㐀-鿿豈-﫿]")
_WORD = re.compile(r"[A-Za-z0-9]+(?:[.'\-][A-Za-z0-9]+)*")


WR_PICKS = "wr-picks.json"


def _file_sha1(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def load_wr_picks(out: Path) -> dict:
    """WrPickManifest：{seg 檔名: {"key": 挑選當時的內容鍵, "sha1": 挑選後 wav 雜湊, "text": 正規化文字}}；無檔或壞檔 → {}。"""
    try:
        d = json.loads((out / WR_PICKS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def register_wr_pick(out: Path, seg_file: Path, key: str | None = None, text: str | None = None) -> dict:
    """混響挑選（WordReverbFixLaw）換入該段後登記：--resume 見（key 或文字相符）且 wav 雜湊未變 → 視為有效、不重合成、不動配速備份。
    key 缺省取該段現有 seg_NNN.key；text 缺省取 segments-timeline.json 同段號文字（聲線配方指紋變動、key 不同時以文字比對仍有效）。"""
    if key is None:
        key = seg_file.with_suffix(".key").read_text(encoding="utf-8").strip()
    if text is None:
        text = load_prev_texts(out).get(int(seg_file.stem.split("_")[1]))
    picks = load_wr_picks(out)
    picks[seg_file.name] = {"key": key, "sha1": _file_sha1(seg_file), "text": _norm_text(text) if text else None}
    (out / WR_PICKS).write_text(json.dumps(picks, ensure_ascii=False, indent=1), encoding="utf-8")
    return picks[seg_file.name]


def wr_pick_valid(picks: dict, seg_file: Path, words_file: Path, key: str, text: str = "") -> bool:
    e = picks.get(seg_file.name)
    same = bool(e) and (e.get("key") == key or (e.get("text") and e["text"] == _norm_text(text)))
    return bool(same and seg_file.exists() and seg_file.stat().st_size > 0 and words_file.exists()
                and e.get("sha1") == _file_sha1(seg_file))


def drop_wr_pick(out: Path, seg_file: Path) -> None:
    picks = load_wr_picks(out)
    if picks.pop(seg_file.name, None) is not None:
        (out / WR_PICKS).write_text(json.dumps(picks, ensure_ascii=False, indent=1), encoding="utf-8")


def count_chars(text: str) -> int:
    """語速字數：中日韓字各 1、英數詞各 1（標點不計）。"""
    return len(_CJK.findall(text)) + len(_WORD.findall(text))


def ffprobe_duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True, text=True, check=True,
    )
    return round(float(result.stdout.strip()), 3)


def find_venv_python(override: str | None = None) -> str:
    """直譯器選擇序：--python → EDGE_TTS_PYTHON → ~/venvs/edge-tts → 當前直譯器。"""
    for cand in (override, os.environ.get("EDGE_TTS_PYTHON")):
        if cand:
            return cand
    venv_py = Path.home() / "venvs" / "edge-tts" / "bin" / "python3"
    if venv_py.exists():
        return str(venv_py)
    return sys.executable


# 微軟端輪換 Sec-MS-GEC 驗證參數後，舊版 edge-tts 握手回 403（261105 7.2.8 實例）
HANDSHAKE_403 = re.compile(r"403|WSServerHandshakeError|Invalid response status", re.I)


def edge_tts_upgrade(python: str) -> bool:
    """以該直譯器 pip 升級 edge-tts；成功回 True。"""
    r = subprocess.run([python, "-m", "pip", "install", "-q", "-U", "edge-tts"],
                       capture_output=True, text=True)
    return r.returncode == 0


# WordBoundaryLaw：合成走 edge_tts.Communicate stream 模式，收 WordBoundary 事件
# （offset/duration 單位 100ns），詞級時間戳恆輸出。
SYNTH_SNIPPET = r"""
import asyncio, json, sys
import edge_tts

async def main():
    text, voice, rate, pitch, volume, out_path = sys.argv[1:7]
    # edge-tts >=7 預設 boundary="SentenceBoundary"，須顯式要求詞級事件
    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, volume=volume, boundary="WordBoundary")
    words = []
    with open(out_path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({
                    "word": chunk["text"],
                    "offset_sec": round(chunk["offset"] / 1e7, 3),
                    "duration_sec": round(chunk["duration"] / 1e7, 3),
                })
    print(json.dumps(words, ensure_ascii=False))

asyncio.run(main())
"""


def synth_segment(text: str, voice: str, rate: str, out_path: Path, *,
                  python: str | None = None, retries: int = 6,
                  auto_upgrade: bool = True, sleep=time.sleep,
                  pitch: str = "+0Hz", volume: str = "+0%") -> list[dict]:
    """合成單段並回傳該段 WordBoundary 詞級時間戳 [{word, offset_sec, duration_sec}]。

    RetryLaw：非 0 退出或 0 位元組輸出皆視為失敗，指數退避重試（多 worker 並行時
    edge-tts 偶發 NoAudioReceived／斷線）；首次見 403 握手錯誤 → pip -U edge-tts 一次再試。
    """
    py = find_venv_python(python)
    upgraded = False
    last_err = ""
    for k in range(max(1, retries)):
        r = subprocess.run([py, "-c", SYNTH_SNIPPET, text, voice, rate, pitch, volume, str(out_path)],
                           capture_output=True, text=True)
        if r.returncode == 0 and out_path.exists() and out_path.stat().st_size > 0:
            return json.loads(r.stdout.strip() or "[]")
        last_err = (r.stderr or "")[-400:] or "empty audio"
        if auto_upgrade and not upgraded and HANDSHAKE_403.search(last_err):
            upgraded = True
            print("WARN: edge-tts 握手 403（版本過舊）→ pip install -U edge-tts 後重試", file=sys.stderr)
            if edge_tts_upgrade(py):
                continue
        if k < retries - 1:
            sleep(min(2 * (2 ** k), 30))
    raise SynthError(f"edge-tts 合成失敗（{retries} 次）：{last_err}")


PCM_SR = 24000
PACE_ZH_TOTAL = (4.08, 4.5)   # PaceLaw v7（261114 i33）含停頓音節／秒（舊 245–270 字／分 ÷ 60）
PACE_EN_TOTAL = (3.1, 3.55)   # 含停頓音節／秒（舊 140–160 WPM × 1.33 ÷ 60；基準 150 WPM）
PACE_PAUSE_MAX = 0.12         # 停頓占比上限（〈文字接龍〉11%；被嫌慢的〈八字〉18%、〈颱風夜〉25%）
TRIM_DB, TRIM_KEEP_S, FADE_S = -45.0, 0.06, 0.01


def decode_pcm(path: Path) -> "array":
    """mp3 → 24 kHz mono s16 array（ffmpeg）。"""
    from array import array
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(PCM_SR), "-f", "s16le", "-"],
                       capture_output=True, check=True)
    x = array("h"); x.frombytes(r.stdout)
    return x


def trim_bounds(x, thr_db: float = TRIM_DB, keep_s: float = TRIM_KEEP_S, frame: int = 240) -> tuple[int, int]:
    """回 (start, end) 樣本：頭尾低於 thr_db 的 10 ms 框剔除，各留 keep_s。全靜音 → (0, len)。"""
    thr = 32768 * 10 ** (thr_db / 20)
    n = len(x)
    loud = [i for i in range(0, n, frame) if max(abs(max(x[i:i + frame])), abs(min(x[i:i + frame]))) >= thr]
    if not loud:
        return 0, n
    keep = int(keep_s * PCM_SR)
    return max(0, loud[0] - keep), min(n, loud[-1] + frame + keep)


def fade(x, n_fade: int):
    n = len(x); k = min(n_fade, n // 2)
    for i in range(k):
        g = i / k
        x[i] = int(x[i] * g); x[n - 1 - i] = int(x[n - 1 - i] * g)
    return x


def write_wav(path: Path, pcm) -> None:
    import wave
    part = path.with_name(path.stem + ".part" + path.suffix)   # AtomicOutputLaw（261128 斷電防護）：寫 .part 完成才改名，斷電只留 .part
    with wave.open(str(part), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(PCM_SR)
        w.writeframes(pcm.tobytes())
    os.replace(part, path)


def assemble(pieces: list, total: int, mask=None):
    """pieces=[(start_sample, pcm array, role)] → 單軌 array；mask=角色名時只留該角色。"""
    from array import array
    out = array("h", bytes(2 * total))
    for st, pcm, role in pieces:
        if mask is not None and role != mask:
            continue
        out[st:st + len(pcm)] = pcm
    return out


def transcode(src: Path, dst: Path) -> None:
    codec = {".mp3": ["-c:a", "libmp3lame", "-b:a", "128k"], ".m4a": ["-c:a", "aac", "-b:a", "160k"]}.get(dst.suffix.lower(), [])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src)] + codec + [str(dst)], check=True, capture_output=True)


def fix_negative_values(argv: list[str]) -> list[str]:
    """`--rate -4%` 會被 argparse 當成旗標 → 併成 `--rate=-4%`。"""
    out, i = [], 0
    while i < len(argv):
        a = argv[i]
        if a in ("--rate", "--gap", "--pitch", "--volume") and i + 1 < len(argv) and re.match(r"^-\d", argv[i + 1]):
            out.append(f"{a}={argv[i + 1]}")
            i += 2
            continue
        out.append(a)
        i += 1
    return out


FROZEN_EXIT = 78


def freeze_guard(path, action):
    """PublishedFreezeLaw：輸出目錄屬已在 YouTube 公開的片（…/resources/{slug}/…）→ 拒絕並回 78。
    判定唯一處＝videos-contract/scripts/publish_freeze.py；找不到（未裝 videos-contract）或不在影片目錄 → 0（不適用）。"""
    if "resources" not in Path(path).parts:
        return 0
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from resgate_client import _xpkg_dirs   # XpkgLocateLaw：videos-contract 屬別包（core-video）
    d = next((c / "scripts" for c in _xpkg_dirs("videos-contract", Path(__file__).resolve().parents[3])
              if (c / "scripts" / "publish_freeze.py").is_file()), None)
    if d is None:
        return 0
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))
    import publish_freeze
    return publish_freeze.guard(str(path), action)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="分段 TTS + 時間軸產出（逐段聲線／語速／音高／音量覆寫）")
    ap.add_argument("--input", required=True, type=Path, help="JSON 或 markdown 分段文字清單")
    ap.add_argument("--voice", default="zh-TW-HsiaoChenNeural", help="edge-tts voice 名稱")
    ap.add_argument("--rate", default="+0%", help="語速調整，如 -10%%")
    ap.add_argument("--pitch", default="+0Hz", help="音高，如 -2Hz")
    ap.add_argument("--volume", default="+0%", help="音量，如 +10%%")
    ap.add_argument("--voice-map", default=None, help="role=voice|rate|pitch|volume，逗號分隔")
    ap.add_argument("--out", default=Path("tts_out"), type=Path, help="輸出目錄")
    ap.add_argument("--gap", default=None, type=float, help="段間靜音秒數（段未指定 gap 時；預設 0.5，--resume 沿用上輪）")
    ap.add_argument("--no-trim", action="store_true", help="不修 edge-tts 頭尾靜音")
    ap.add_argument("--no-merge", action="store_true", help="跳過合併")
    ap.add_argument("--no-level-match", action="store_true", help="不做角色響度對齊（VoiceLevelLaw，預設開）")
    ap.add_argument("--combined-name", default="combined.mp3", help="合併輸出檔名（另恆出 combined.wav）")
    ap.add_argument("--python", default=None, help="edge-tts 直譯器（亦可 EDGE_TTS_PYTHON）")
    ap.add_argument("--retries", default=6, type=int, help="每段重試次數")
    ap.add_argument("--resume", action="store_true", help="依內容快取鍵沿用既有段落（段號位移也命中）")
    ap.add_argument("--lead", default=0.0, type=float, help="合併時前置靜音秒數")
    ap.add_argument("--kokoro-python", default=None, help="Kokoro 直譯器（亦可 KOKORO_PYTHON）")
    ap.add_argument("--lexicon", default=None, help="只改送去合成的文字：Name=Pronunciation（逗號分隔）")
    ap.add_argument("--no-auto-upgrade", action="store_true", help="403 時不自動升級 edge-tts")
    ap.add_argument("--align", choices=["auto", "off"], default="auto", help="結尾自動補對齊缺詞級時間的英文段（align_en.py；預設 auto）")
    ap.add_argument("--reading", choices=["auto", "off"], default="auto",
                    help="ReadingLaw：中文多音字／變調換字（字幕不變、只改送 TTS 文字；預設 auto）")
    ap.add_argument("--reading-lexicon", default=None,
                    help="片內讀音詞表（逗號分隔多檔；未給時自動讀講稿同目錄 reading.json）")
    ap.add_argument("--reading-profile", default="tw", choices=["tw", "base", "all"], help="讀音規則組（預設 tw＝含台灣讀音）")
    ap.add_argument("--seed-bump", type=int, default=0, metavar="N",
                    help="SeedBumpLaw：preset 引擎重生時種子加 N（chatterbox 同 key 同 seed＝同結果、偶發過慢時換 seed 重抽）；只影響本次實際合成的段（快取命中者不動）")
    ap.add_argument("--gsv-python", default=None, help="GPT-SoVITS 直譯器（preset 配方 synth.engine=gpt-sovits 用；亦可 GSV_PYTHON）")
    ap.add_argument("--voice-presets", default=None, help="聲音配方目錄（VoicePresetLaw；亦可 TTS_VOICE_PRESETS）")
    args = ap.parse_args(fix_negative_values(sys.argv[1:] if argv is None else argv))

    if not args.input.exists():
        print(f"ERROR: 找不到輸入檔 {args.input}", file=sys.stderr)
        return 1
    if freeze_guard(args.out.resolve(), "重配音（tts_segments）"):   # PublishedFreezeLaw：已公開片不重配音
        return FROZEN_EXIT
    args.out.mkdir(parents=True, exist_ok=True)
    segments = load_segments(args.input)
    if not any(s.get("text") for s in segments):
        print("ERROR: 輸入檔沒有任何有效分段", file=sys.stderr)
        return 1
    vmap = parse_voice_map(args.voice_map)
    defaults = {"voice": args.voice, "rate": args.rate, "pitch": args.pitch, "volume": args.volume}
    use_pcm = not (args.no_trim and args.no_merge)   # 只有「不修剪且不合併」才免解碼

    timeline, word_timeline, pieces = [], [], []
    lead = max(0.0, float(args.lead))
    cursor = int(round(lead * PCM_SR))   # 樣本（use_pcm）；否則以秒累積於 cum_start
    cum_start = lead
    n_text = sum(1 for s in segments if s.get("text"))
    k_text = 0
    key_cache = load_key_cache(args.out) if args.resume else {}
    prev_texts = load_prev_texts(args.out) if args.resume else {}
    if args.gap is None:
        pg = load_prev_gap(args.out) if args.resume else None
        args.gap = 0.5 if pg is None else pg
        if pg is not None:
            print(f"ResumeGap：未帶 --gap，沿用上輪段間停頓 {pg} s")
    lex = merge_lexicon(piece_lexicon(args))
    args.reading_rules = load_reading_rules(args)
    kokoro = KokoroWorker(args.kokoro_python)
    preset = PresetWorker(args.voice_presets, gsv_python=args.gsv_python, kokoro_python=args.kokoro_python)
    preset.seed_bump = args.seed_bump
    try:
        rc = _run(args, segments, vmap, defaults, use_pcm, timeline, word_timeline, pieces, cursor, cum_start,
                  n_text, k_text, key_cache, lex, {"kokoro": kokoro, "preset": preset}, prev_texts)
    finally:
        kokoro.close(); preset.close()
    return rc or tts_align.fill_words(args)   # 詞級時間缺的英文段（preset／重生）自動補對齊


def load_reading_rules(args) -> list | None:
    """ReadingLaw：預設詞表 ⊕ 片內詞表（--reading-lexicon，或講稿同目錄 reading.json）。off → None。"""
    if args.reading == "off":
        return None
    extra = [x.strip() for x in (args.reading_lexicon or "").split(",") if x.strip()]
    auto = Path(args.input).resolve().parent / "reading.json"
    if not extra and auto.exists():
        extra = [str(auto)]
    args.watch_chars = zh_reading.watch_chars()
    args.reading_pins = zh_reading.load_pins(extra)   # PolyPinGate：片內 "pinned" 詞已確認讀音，不再 WARN
    return zh_reading.load_rules(extra, profile=args.reading_profile)


def reading_say(args, seg, text, idx, reading_log):
    """ReadingLaw：顯示文字（含行內 {顯示|讀}）→ (送 TTS 文字, 命中, 對照表)；有命中記入 reading_log。"""
    rules = getattr(args, "reading_rules", None)
    src = seg.get("inline") or seg.get("spoken") or text
    if rules is None or not _CJK.search(text):
        return zh_reading.strip_inline(src), [], [(0, len(text), 0, len(text))]
    say_r, hits, table = zh_reading.to_say(src, rules)
    watch = zh_reading.unpinned(say_r, getattr(args, "watch_chars", None) or "", getattr(args, "reading_pins", None) or [])
    if hits or watch:
        reading_log.append({"seg": idx, "text": text, "say": say_r, "hits": hits, "watch": watch})
    return say_r, hits, table


def write_reading_report(args, reading_log):
    if reading_log or getattr(args, "reading_rules", None) is not None:
        (args.out / "reading-report.json").write_text(json.dumps(reading_log, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"讀音換字 {sum(len(x['hits']) for x in reading_log)} 處（{len(reading_log)} 段）→ reading-report.json；"
              f"GPT-SoVITS 前端核對：reading_check.py --out {args.out}")
        nw = [(x["seg"], w["context"]) for x in reading_log for w in x.get("watch", [])]
        if nw:
            print(f"WARN READING_WATCH {len(nw)} 處未被詞表覆蓋的多音／易錯字（配音前應先過 zh_reading.py scan＝PolyPinGate；確認讀音後加行內 {{顯示|讀}} 或片內 reading.json \"pinned\"）："
                  + "；".join(f"#{i}「{c}」" for i, c in nw[:12]) + ("…" if len(nw) > 12 else ""))
        print(f"TTS 後硬閘：$ASR_PYTHON asr_check.py --out {args.out}（ASR 回聽比對講稿，ASR_MISMATCH → 換字重生）")


def _syllable_pace():
    """音節計數唯一實作（video-audit/scripts/syllable_pace.py，同包 tool-media）。"""
    d = str(Path(__file__).resolve().parents[2] / "video-audit" / "scripts")
    if d not in sys.path:
        sys.path.append(d)
    import syllable_pace
    return syllable_pace


def speech_stats(args, sp, cursor, use_pcm) -> dict:
    """QG-S2 唯一量法：字數 ÷ 修頭尾後段長合計；v7 另出含停頓語速、停頓占比與 PaceLaw 警示。"""
    by_role = {}
    for t in sp:
        b = by_role.setdefault(t["role"], {"chars": 0, "voiced_sec": 0.0})
        b["chars"] += count_chars(t.get("spoken") or t["text"]); b["voiced_sec"] += t["duration_sec"]
    for b in by_role.values():
        b["voiced_sec"] = round(b["voiced_sec"], 3); b["cpm"] = round(b["chars"] / b["voiced_sec"] * 60, 1) if b["voiced_sec"] else None
    SP = _syllable_pace()
    for role, b in by_role.items():
        b["syl"] = 0
    all_lang = "en" if len(_WORD.findall(" ".join(t["text"] for t in sp))) > len(_CJK.findall(" ".join(t["text"] for t in sp))) else "zh"
    for t in sp:
        by_role[t["role"]]["syl"] += SP.seg_units(t, all_lang)
    for b in by_role.values():
        b["sps"] = round(b["syl"] / b["voiced_sec"], 2) if b["voiced_sec"] else None
    syl = sum(b["syl"] for b in by_role.values())
    chars = sum(b["chars"] for b in by_role.values()); voiced = sum(t["duration_sec"] for t in sp)
    all_text = " ".join(t["text"] for t in sp)
    n_cjk, n_words = len(_CJK.findall(all_text)), len(_WORD.findall(all_text))
    lang = "en" if n_words > n_cjk else "zh"
    stats = {"chars": chars, "voiced_sec": round(voiced, 3), "cpm": round(chars / voiced * 60, 1) if voiced else None,
             "lang": lang,
             "method": "untrimmed（非 QG-S2 口徑）" if args.no_trim else "trimmed-segments（−45 dBFS 修頭尾各留 60 ms 後段長合計）",
             "by_role": by_role, "syl": syl, "sps": round(syl / voiced, 2) if voiced else None}
    if lang == "en" and voiced:
        stats["wpm"] = round(n_words / voiced * 60, 1)
    if use_pcm and not args.no_merge:
        stats["total_sec"] = round(cursor / PCM_SR, 3)
        # PaceLaw v7：含停頓語速＋停頓占比（中文片體感比照 1114〈超大文字接龍〉英文 150 WPM 含停頓）
        if stats["total_sec"] > 0:
            stats["cpm_total"] = round(chars / stats["total_sec"] * 60, 1)
            stats["sps_total"] = round(syl / stats["total_sec"], 2)
            stats["pause_ratio"] = round(1 - voiced / stats["total_sec"], 3)
            lo, hi = PACE_ZH_TOTAL if lang == "zh" else PACE_EN_TOTAL
            if stats["total_sec"] >= 20 and not (lo <= stats["sps_total"] <= hi and stats["pause_ratio"] <= PACE_PAUSE_MAX):
                stats["pace_warn"] = (f"含停頓 {stats['sps_total']} 音節／秒（目標 {lo}–{hi}）、"
                                      f"停頓 {stats['pause_ratio']:.0%}（上限 {PACE_PAUSE_MAX:.0%}）→ 調 --rate／--gap 或刪稿")
                print("WARN PACE: " + stats["pace_warn"])
    return stats


def merge_out(args, pieces, cursor):
    """樣本級拼接 → combined.wav（＋角色分軌、轉碼）。"""
    total = cursor
    wav = args.out / "combined.wav"
    write_wav(wav, assemble(pieces, total))
    roles = sorted({p[2] for p in pieces})
    if len(roles) > 1:
        for role in roles:
            write_wav(args.out / f"combined.{role}.wav", assemble(pieces, total, role))
    named = args.out / args.combined_name
    if named.suffix.lower() != ".wav":
        transcode(wav, named)
    print(f"合併完成: {wav}（總長 {total / PCM_SR:.3f}s）" + (f"；角色分軌 {roles}" if len(roles) > 1 else ""))


def _run(args, segments, vmap, defaults, use_pcm, timeline, word_timeline, pieces, cursor, cum_start,
         n_text, k_text, key_cache, lex, workers, prev_texts=None) -> int:
    prev_texts = prev_texts or {}
    reading_log = []
    wr_picks = load_wr_picks(args.out) if args.resume else {}
    for idx, seg in enumerate(segments, start=1):
        pre = float(seg.get("pre") or 0)
        is_last = idx == len(segments)
        gap = float(seg["gap"]) if seg.get("gap") is not None else (0.0 if is_last else args.gap)
        if args.no_merge and seg.get("gap") is None:
            gap = 0.0
        if seg.get("silence"):
            dur = float(seg["silence"])
            start = cursor / PCM_SR if use_pcm else cum_start
            timeline.append({"index": idx, "kind": "silence", "text": "", "duration_sec": round(dur, 3),
                             "cum_start_sec": round(start, 3), "pre_sec": 0.0, "gap_after_sec": 0.0})
            if use_pcm:
                cursor += int(round(dur * PCM_SR))
            cum_start += dur
            continue
        k_text += 1
        r = resolve_segment(seg, vmap, defaults)
        text = seg["text"]
        engine, voice_name = split_engine(r["voice"])
        say_r, hits, table = reading_say(args, seg, text, idx, reading_log)
        seg_file = args.out / f"seg_{idx:03d}.{'mp3' if engine == 'edge' else 'wav'}"
        words_file = args.out / f"seg_{idx:03d}.words.json"
        key_file = args.out / f"seg_{idx:03d}.key"
        try:
            kr = dict(r, voice=f"{r['voice']}@{workers['preset'].fingerprint(voice_name)}") if engine == "preset" else r
        except SynthError as e:
            print(f"ERROR: 第 {idx} 段 {e}", file=sys.stderr)
            print(f"TTS_INCOMPLETE {k_text - 1}/{n_text} → 修正聲音配方後加 --resume 續跑")
            return 2
        key = seg_key(apply_lexicon(say_r, lex), kr)
        if args.resume and wr_pick_valid(wr_picks, seg_file, words_file, key, text):
            print(f"[{k_text}/{n_text}] 沿用混響挑選 {seg_file.name}（wr-picks.json 鍵與雜湊相符）")
            words = json.loads(words_file.read_text(encoding="utf-8"))
            key_file.write_text(key, encoding="utf-8")
        elif args.resume and key in key_cache:
            mp3_b, words_t = key_cache[key]
            if not (seg_file.exists() and seg_file.read_bytes() == mp3_b):
                drop_pace_backup(args.out, seg_file)
                drop_wr_pick(args.out, seg_file)
                seg_file.write_bytes(mp3_b)
            words_file.write_text(words_t, encoding="utf-8"); key_file.write_text(key, encoding="utf-8")
            print(f"[{k_text}/{n_text}] 沿用快取 {seg_file.name}")
            words = json.loads(words_t)
        elif (args.resume and not key_file.exists() and seg_file.exists() and seg_file.stat().st_size > 0 and words_file.exists()
              and apply_lexicon(say_r, lex) == say_r   # LegacyLexLaw（261126）：讀音詞表會改寫本段 → 舊段可能是詞表上線前合成，禁沿用
              and legacy_seg_matches(idx, text, prev_texts, json.loads(words_file.read_text(encoding="utf-8")))):
            print(f"[{k_text}/{n_text}] 沿用既有 {seg_file.name}（舊段無 .key，依段號；文字已比對一致）")
            words = json.loads(words_file.read_text(encoding="utf-8"))
            key_file.write_text(key, encoding="utf-8")
        else:
            print(f"[{k_text}/{n_text}] 合成（{r['role']}·{r['voice']}·{r['rate']}）: {text[:30]}...")
            say = apply_lexicon(say_r, lex)
            drop_pace_backup(args.out, seg_file)
            drop_wr_pick(args.out, seg_file)
            # AtomicOutputLaw（261128 斷電防護）：先清舊 key／words（斷電後該段＝無 key 無 words＝必重生），合成寫 seg_NNN.part.<ext>，完成才改名
            key_file.unlink(missing_ok=True); words_file.unlink(missing_ok=True)
            part_file = seg_file.with_name(seg_file.stem + ".part" + seg_file.suffix)
            part_file.unlink(missing_ok=True)
            try:
                if engine == "preset":
                    words = workers[engine].synth(say, voice_name, r["rate"], part_file, pitch=r["pitch"], volume=r["volume"],
                                                  index=k_text - 1)
                elif engine == "kokoro":
                    words = workers[engine].synth(say, voice_name, r["rate"], part_file, pitch=r["pitch"], volume=r["volume"])
                else:
                    words = synth_segment(say, voice_name, r["rate"], part_file, python=args.python,
                                          retries=args.retries, auto_upgrade=not args.no_auto_upgrade,
                                          pitch=r["pitch"], volume=r["volume"])
                os.replace(part_file, seg_file)
                words = zh_reading.restore_words(unlex_words(words, lex), say_r, seg.get("spoken") or text, table)
            except SynthError as e:
                print(f"ERROR: 第 {idx} 段 {e}（已完成段落保留，可加 --resume 續跑）", file=sys.stderr)
                print(f"TTS_INCOMPLETE {k_text - 1}/{n_text} → 加 --resume 續跑")
                return 2
            words_file.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
            key_file.write_text(key, encoding="utf-8")
        if use_pcm:
            pcm = decode_pcm(seg_file)
            raw = len(pcm) / PCM_SR
            s0, s1 = (0, len(pcm)) if args.no_trim else trim_bounds(pcm)
            pcm = fade(pcm[s0:s1], int(FADE_S * PCM_SR)) if not args.no_trim else pcm
            cursor += int(round(pre * PCM_SR))
            start = cursor / PCM_SR
            pieces.append((cursor, pcm, r["role"]))
            dur = len(pcm) / PCM_SR
            head = s0 / PCM_SR
            cursor += len(pcm) + int(round(gap * PCM_SR))
        else:
            raw = dur = ffprobe_duration(seg_file)
            head = 0.0
            cum_start += pre
            start = cum_start
            cum_start += dur + gap
        extra = {k: seg[k] for k in ("gloss", "gloss_cont", "spoken") if seg.get(k)}
        marks = {k: seg[k] for k in ("emph", "tone", "soft", "emotion", "slow") if seg.get(k)}
        if marks:
            extra["marks"] = marks   # PerSegPaceLaw SlowIntent 判定用（不入快取鍵）
        lh = lex_hits(say_r, lex)
        if lh:
            extra["lex"] = lh   # NameReadingGate 證據：這段的專名已換讀音送 TTS
        if say_r != text:
            extra["say"] = say_r
            extra["reading"] = [h["id"] for h in hits]
        timeline.append({"index": idx, "kind": "speech", "text": text, **extra, **r, "engine": engine, "file": seg_file.name, "key": key,
                         "duration_sec": round(dur, 3), "raw_duration_sec": round(raw, 3), "trim_head_sec": round(head, 3),
                         "pre_sec": pre, "gap_after_sec": gap, "cum_start_sec": round(start, 3)})
        for w in words:
            off = round(max(0.0, w["offset_sec"] - head), 3)
            word_timeline.append({"seg": idx, **w, "offset_sec": off, "start_abs_sec": round(start + off, 3)})

    done = sum(1 for t in timeline if t["kind"] == "speech")
    if done != n_text:     # 完成度閘：段數不符一律非零退出（r3：曾 exit 0 卻沒有統計檔）
        print(f"ERROR: 只完成 {done}/{n_text} 段", file=sys.stderr)
        print(f"TTS_INCOMPLETE {done}/{n_text} → 加 --resume 續跑")
        return 2
    (args.out / "segments-timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    write_reading_report(args, reading_log)
    print(f"時間軸已寫入 {args.out / 'segments-timeline.json'}")
    # WordBoundaryLaw：詞級時間戳恆輸出
    (args.out / "word-timeline.json").write_text(json.dumps(word_timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"詞級時間軸已寫入 {args.out / 'word-timeline.json'}（{len(word_timeline)} words）")

    sp = [t for t in timeline if t["kind"] == "speech"]
    stats = speech_stats(args, sp, cursor, use_pcm)
    (args.out / "speech-stats.json").write_text(json.dumps({**stats, **finish_pieces(pieces, sp, args)}, ensure_ascii=False, indent=2), encoding="utf-8")   # v6 氣音＋響度對齊
    print(f"語速 {stats['cpm']} 字／分（{stats['chars']} 字 ÷ {stats['voiced_sec']} s，{stats['method']}）")

    if not args.no_merge:
        merge_out(args, pieces, cursor)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
