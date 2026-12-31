#!/usr/bin/env python3
"""vf_asr.py — 本機語音辨識（note-from-video LocalVideo D1 站；跑在 ASR venv，見 vf_setup.sh）。

Usage:
  vf_asr.py <audio.wav 16k mono> <out.json> [--engine sensevoice|paraformer|whisper|breeze] [--device cuda|cpu]

引擎（AsrEngineLaw；全為免費開源授權，SSOT＝SKILL.md AsrLaw 表）：
  sensevoice（預設）  FunASR SenseVoiceSmall＋fsmn-vad 分段；i02 實測中文 CER 2.1–2.6%、14 分鐘片 11 秒
  paraformer         FunASR Paraformer-zh＋VAD＋ct-punc；CER 2.9–3.6%、句級時間碼
  whisper            faster-whisper large-v3；**關 VAD、關前文條件**（i02：開 VAD 漏 30 秒＋重複幻覺）
  breeze             faster-whisper Breeze-ASR-25（台灣華語、中英混用）；參數同 whisper
輸出 JSON：{"engine","model","elapsed_s","segments":[{"start","end","text"}]}；文字保持模型原樣（不轉繁，
轉換統一在 vf_run.py render 做 s2tw 字形級）。stdout 一行摘要；錯誤 exit 2（用法／依賴）、1（內部）。
"""
import argparse
import json
import sys
import time

MAX_CHUNK_MS = 15000   # VAD 片段合併上限（SenseVoice 建議 ≤30s；15s 兼顧時間碼粒度）
GAP_MS = 400           # 相鄰 VAD 片段間隔小於此值才合併
import re  # noqa: E402
EVENT_MARKS = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")   # SenseVoice 事件標記（🎼 音樂、😊 情緒…）


def load_wav(path):
    import numpy as np
    import wave
    with wave.open(path, "rb") as w:
        if w.getframerate() != 16000 or w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise ValueError("需 16 kHz 單聲道 s16 wav（vf_run.py 會用 ffmpeg 轉好）")
        buf = w.readframes(w.getnframes())
    return np.frombuffer(buf, np.int16).astype("float32") / 32768.0


def merge_vad(spans):
    out = []
    for s, e in spans:
        if out and s - out[-1][1] < GAP_MS and e - out[-1][0] <= MAX_CHUNK_MS:
            out[-1][1] = e
        else:
            out.append([s, e])
    return out


def run_funasr(wav, engine, device):
    from funasr import AutoModel
    audio = load_wav(wav)
    vad = AutoModel(model="fsmn-vad", device=device, disable_update=True,
                    max_single_segment_time=MAX_CHUNK_MS)   # 配樂片 VAD 會整段不斷 → 強制 ≤15s
    spans = vad.generate(input=audio)[0]["value"]           # [[start_ms, end_ms], ...]
    chunks = merge_vad(spans)
    pieces = [audio[int(s * 16):int(e * 16)] for s, e in chunks]
    if engine == "sensevoice":
        from funasr.utils.postprocess_utils import rich_transcription_postprocess
        m = AutoModel(model="iic/SenseVoiceSmall", device=device, disable_update=True)
        res = m.generate(input=pieces, language="zh", use_itn=True, batch_size=16)
        texts = [EVENT_MARKS.sub("", rich_transcription_postprocess(r["text"])) for r in res]
        model = "iic/SenseVoiceSmall"
    else:
        m = AutoModel(model="paraformer-zh", punc_model="ct-punc", device=device, disable_update=True)
        res = m.generate(input=pieces, batch_size=8)
        texts = [r.get("text", "") for r in res]
        model = "paraformer-zh+ct-punc"
    segs = [{"start": round(s / 1000, 2), "end": round(e / 1000, 2), "text": t.strip()}
            for (s, e), t in zip(chunks, texts) if t.strip()]
    return model, segs


def run_whisper(wav, engine, device):
    from faster_whisper import WhisperModel
    name = "large-v3" if engine == "whisper" else "SoybeanMilk/faster-whisper-Breeze-ASR-25"
    m = WhisperModel(name, device=device, compute_type="float16" if device == "cuda" else "int8")
    audio = load_wav(wav)   # faster-whisper 1.2.1 與 av 19 不相容 → 傳 numpy（i02）
    it, _ = m.transcribe(audio, language="zh", vad_filter=False, condition_on_previous_text=False, beam_size=5)
    return name, [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in it if s.text.strip()]


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("wav")
    ap.add_argument("out")
    ap.add_argument("--engine", default="sensevoice", choices=("sensevoice", "paraformer", "whisper", "breeze"))
    ap.add_argument("--device", default=None)
    a = ap.parse_args(argv)
    device = a.device
    if not device:
        try:
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            device = "cpu"
    t0 = time.time()
    try:
        if a.engine in ("sensevoice", "paraformer"):
            model, segs = run_funasr(a.wav, a.engine, "cuda:0" if device == "cuda" else "cpu")
        else:
            model, segs = run_whisper(a.wav, a.engine, device)
    except ImportError as e:
        print(f"缺依賴：{e}（先跑 vf_setup.sh）", file=sys.stderr)
        return 2
    out = {"engine": a.engine, "model": model, "device": device, "elapsed_s": round(time.time() - t0, 1), "segments": segs}
    with open(a.out + ".tmp", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    import os
    os.replace(a.out + ".tmp", a.out)
    print(f"asr {a.engine} segs={len(segs)} elapsed={out['elapsed_s']}s")
    return 0


def _resgate_main(fn, *a):
    """ResourceAdmissionLaw：重運算入口取全機資源租約（紅燈排隊、黃燈降併發；已在租約內則直通）。"""
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from resgate_client import lease
    with lease("audio", mem="4G", cpu=2):
        return fn(*a)


if __name__ == "__main__":
    sys.exit(_resgate_main(main, sys.argv[1:]))
