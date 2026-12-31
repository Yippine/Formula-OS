#!/usr/bin/env python3
"""gsv_server.py — GPT-SoVITS（MIT，本機）常駐子程序：一行 JSON 請求 → 一行 JSON 回應（與 Kokoro 子程序同協定）。

由 voice_preset.PresetWorker（synth.engine＝gpt-sovits）以 $GSV_ROOT/.venv/bin/python 啟動。
聲線參數（VoiceIdentityLaw：參考音只准本人錄音、只用於本人頻道）＝**每個請求自帶 spec**，取自使用者層聲音配方
（VoicePresetLaw，`voice_preset.py`；不寫進 skill、不再讀環境變數設定檔）：
  spec = {"ref": "…wav", "prompt_text": "…", "aux": ["…wav"], "prompt_lang": "zh", "text_lang": "auto|zh|en",
          "speed": 1.0, "sample_rate": 24000, "params": {"top_k": 15, "seed": 1234}}
語言：text_lang＝auto 時請求文字拉丁字母多於中日韓字 → en，否則 zh。
整句合成（text_split_method=cut0，ProsodyUnit＝整句，不逐子句起頭）；speed_factor＝spec.speed × 請求 speed（標記近似）；
請求 seed（呼叫端依配方 seed＋序號算好）覆寫 params.seed。
"""
import json
import os
import re
import sys

OUT = os.fdopen(os.dup(1), "w")
os.dup2(2, 1)   # GSV 內部 print 改走 stderr，stdout 只留協定


def reply(o):
    OUT.write(json.dumps(o, ensure_ascii=False) + "\n"); OUT.flush()


GSV = os.environ.get("GSV_ROOT") or os.path.expanduser("~/Projects/GPT-SoVITS")
CWD0 = os.getcwd()
sys.path.insert(0, GSV); sys.path.insert(0, os.path.join(GSV, "GPT_SoVITS")); os.chdir(GSV)
import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
from scipy.signal import resample_poly  # noqa: E402

DEFAULT_PARAMS = {"top_k": 15, "top_p": 1, "temperature": 1, "text_split_method": "cut0", "batch_size": 1,
                  "seed": 1234, "parallel_infer": True, "repetition_penalty": 1.35, "sample_steps": 32}
_CJK = re.compile(r"[㐀-鿿豈-﫿]")
_LAT = re.compile(r"[A-Za-z]+")
tts = None


def load():
    global tts
    from TTS_infer_pack.TTS import TTS, TTS_Config
    import torch
    free = torch.cuda.mem_get_info()[0] / 2**30 if torch.cuda.is_available() else 0
    dev = os.environ.get("GSV_DEVICE") or ("cuda" if free >= 3.5 else "cpu")
    torch.set_num_threads(8)
    pm = "GPT_SoVITS/pretrained_models"
    conf = TTS_Config({"custom": {"bert_base_path": f"{pm}/chinese-roberta-wwm-ext-large", "cnhuhbert_base_path": f"{pm}/chinese-hubert-base",
                                  "device": dev, "is_half": dev == "cuda", "version": os.environ.get("GSV_VERSION", "v2ProPlus"),
                                  "t2s_weights_path": os.environ.get("GSV_T2S", f"{pm}/s1v3.ckpt"),
                                  "vits_weights_path": os.environ.get("GSV_VITS", f"{pm}/v2Pro/s2Gv2ProPlus.pth")}})
    conf.configs_path = os.path.join(os.environ.get("TMPDIR", "/tmp"), "gsv-server-unused.yaml")
    tts = TTS(conf)
    print(f"gsv device={dev} free={free:.1f}GB", file=sys.stderr, flush=True)


def pick_lang(text):
    return "en" if len(_LAT.findall(text)) > len(_CJK.findall(text)) else "zh"


for line in sys.stdin:
    req = json.loads(line)
    try:
        if tts is None:
            load()
        R = req.get("spec") or {}
        if not R.get("ref") or not R.get("prompt_text"):
            raise ValueError("gsv 請求缺 spec.ref／spec.prompt_text（聲音配方 synth 區，見 VoicePresetLaw）")
        lang = R.get("text_lang", "auto")
        lang = pick_lang(req["text"]) if lang == "auto" else lang
        text = req["text"].replace("〇", "零")
        r = dict(DEFAULT_PARAMS, **R.get("params", {}))
        if req.get("seed") is not None:
            r["seed"] = int(req["seed"])
        r.update({"text": text, "text_lang": lang, "ref_audio_path": R["ref"], "aux_ref_audio_paths": R.get("aux", []),
                  "prompt_text": R["prompt_text"], "prompt_lang": R.get("prompt_lang", "zh"),
                  "speed_factor": round(float(R.get("speed", 1.0)) * float(req.get("speed", 1.0)), 3)})
        sr, chunks = None, []
        for sr, c in tts.run(r):
            chunks.append(c)
        a = np.concatenate(chunks)
        a = a.astype(np.float32) / 32768.0 if a.dtype == np.int16 else a.astype(np.float32)
        osr = int(R.get("sample_rate", 24000))
        a = resample_poly(a, osr, sr) if sr != osr else a
        sf.write(os.path.join(CWD0, req["out"]), (a * float(req.get("gain", 1.0))).clip(-1, 1), osr, subtype="PCM_16")
        reply({"ok": True, "words": []})
    except Exception as ex:
        reply({"ok": False, "err": repr(ex)[-400:]})
