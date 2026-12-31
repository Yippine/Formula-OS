"""tts_engines.py — 本機引擎常駐子程序（自 tts_segments.py 拆出，size-law）：Kokoro（Apache-2.0）與 GPT-SoVITS（MIT，經聲音配方 preset:）。
兩者同一行 JSON 協定：{text, voice, speed, gain, out} → {ok, words|err}。"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path


class SynthError(RuntimeError):
    pass


# Kokoro（hexgrad/Kokoro-82M，Apache-2.0）：常駐子程序，一行 JSON 請求 → 一行 JSON 回應（模型只載一次）
KOKORO_SNIPPET = r"""
import json, os, sys, warnings
warnings.filterwarnings("ignore")
import numpy as np, soundfile as sf
from kokoro import KPipeline
pipes = {}
for line in sys.stdin:
    req = json.loads(line)
    try:
        lang = req["voice"][0]
        if lang not in pipes:
            pipes[lang] = KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M", device=os.environ.get("KOKORO_DEVICE", "cpu"))
        audio, words, off = [], [], 0.0
        for r in pipes[lang](req["text"], voice=req["voice"], speed=float(req["speed"])):
            a = r.audio.numpy() if hasattr(r.audio, "numpy") else np.asarray(r.audio)
            for tk in (getattr(r, "tokens", None) or []):
                if tk.start_ts is None or not any(ch.isalnum() for ch in tk.text):
                    continue
                words.append({"word": tk.text, "offset_sec": round(off + tk.start_ts, 3),
                              "duration_sec": round(max(0.0, (tk.end_ts or tk.start_ts) - tk.start_ts), 3)})
            audio.append(a * float(req.get("gain", 1.0))); off += len(a) / 24000
        if not audio:
            raise RuntimeError("empty audio")
        sf.write(req["out"], np.concatenate(audio).clip(-1, 1), 24000, subtype="PCM_16")
        print(json.dumps({"ok": True, "words": words}), flush=True)
    except Exception as e:
        print(json.dumps({"ok": False, "err": repr(e)[-400:]}), flush=True)
"""


def find_kokoro_python(override: str | None = None) -> str:
    for cand in (override, os.environ.get("KOKORO_PYTHON")):
        if cand:
            return cand
    for c in (Path.home() / ".cache/venvs/wc-tts/bin/python3", Path.home() / "venvs/kokoro/bin/python3"):
        if c.exists():
            return str(c)
    return sys.executable


def pct_to_float(spec: str, default: float = 0.0) -> float:
    m = re.match(r"^([+-]?\d+(?:\.\d+)?)%$", str(spec or "").strip())
    return float(m.group(1)) / 100 if m else default


class KokoroWorker:
    """lazy 啟動的常駐 Kokoro 子程序。rate→speed、volume→增益；pitch 不支援（只警告一次）。"""

    def __init__(self, python: str | None = None):
        self.python = find_kokoro_python(python)
        self.proc = None
        self.warned_pitch = False
        self._lease = None

    def _acquire(self):
        """ResourceAdmissionLaw：Kokoro 是本機重工作（CPU 約 3G）→ 首次啟動子程序前取全機租約，close() 釋放。
        edge-tts（雲端）不取租約。KOKORO_DEVICE=cuda 時改申報 VRAM。"""
        if self._lease is not None:
            return
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from resgate_client import lease
        cuda = os.environ.get("KOKORO_DEVICE", "cpu").startswith("cuda")
        self._lease = lease("tts", mem="3G", cpu=4, vram="2G" if cuda else None, key="tts-kokoro-" + ("cuda" if cuda else "cpu"))
        self._lease.__enter__()

    def synth(self, text: str, voice: str, rate: str, out_path: Path, pitch: str = "+0Hz", volume: str = "+0%") -> list[dict]:
        if pitch not in ("", "+0Hz", "-0Hz", "+0%", None) and not self.warned_pitch:
            self.warned_pitch = True
            print(f"WARN: kokoro 不支援 pitch（{pitch} 已忽略）；要換音色請換聲線", file=sys.stderr)
        if self.proc is None or self.proc.poll() is not None:
            self._acquire()
            self.proc = subprocess.Popen([self.python, "-c", KOKORO_SNIPPET], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        req = {"text": text, "voice": voice, "speed": round(1 + pct_to_float(rate), 3),
               "gain": round(1 + pct_to_float(volume), 3), "out": str(out_path)}
        self.proc.stdin.write(json.dumps(req, ensure_ascii=False) + "\n"); self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise SynthError(f"kokoro 子程序結束（直譯器 {self.python}；需 pip install kokoro soundfile）")
        res = json.loads(line)
        if not res.get("ok") or not out_path.exists() or out_path.stat().st_size == 0:
            raise SynthError(f"kokoro 合成失敗：{res.get('err', 'empty audio')}")
        return res["words"]

    def close(self):
        try:
            if self.proc and self.proc.poll() is None:
                self.proc.stdin.close(); self.proc.wait(timeout=30)
        finally:
            if self._lease is not None:
                self._lease.__exit__(None, None, None)
                self._lease = None


class GsvWorker(KokoroWorker):
    """GPT-SoVITS 本人聲音複製（MIT，本機；只由 voice_preset.PresetWorker 呼叫，synth.engine＝gpt-sovits）。
    同 Kokoro 子程序協定，跑 scripts/gsv_server.py；參考音等聲線參數由每個請求的 spec 帶入（VoicePresetLaw，不讀設定檔）。
    直譯器序＝--gsv-python ≻ GSV_PYTHON ≻ $GSV_ROOT/.venv/bin/python。
    GPU 約 3–4 GB；首次啟動前取 resgate 租約（vram 4G），close() 釋放。"""

    def __init__(self, python: str | None = None):
        super().__init__(python)
        root = os.environ.get("GSV_ROOT") or str(Path.home() / "Projects/GPT-SoVITS")
        self.python = python or os.environ.get("GSV_PYTHON") or str(Path(root) / ".venv/bin/python")

    def _acquire(self):
        if self._lease is not None:
            return
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from resgate_client import lease
        self._lease = lease("tts", mem="6G", cpu=4, vram="4G", key="tts-gsv")
        self._lease.__enter__()

    def synth(self, text: str, voice: str, rate: str, out_path: Path, pitch: str = "+0Hz", volume: str = "+0%",
              spec: dict | None = None, seed: int | None = None) -> list[dict]:
        if pitch not in ("", "+0Hz", "-0Hz", "+0%", None) and not self.warned_pitch:
            self.warned_pitch = True
            print(f"WARN: gsv 不支援 pitch（{pitch} 已忽略）；音色由參考音決定", file=sys.stderr)
        if self.proc is None or self.proc.poll() is not None:
            self._acquire()
            self.proc = subprocess.Popen([self.python, str(Path(__file__).resolve().parent / "gsv_server.py")],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                         text=True, bufsize=1)
        req = {"text": text, "voice": voice, "speed": round(1 + pct_to_float(rate), 3),
               "gain": round(1 + pct_to_float(volume), 3), "out": str(Path(out_path).resolve()), "spec": spec or {}, "seed": seed}
        self.proc.stdin.write(json.dumps(req, ensure_ascii=False) + "\n"); self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise SynthError(f"gsv 子程序結束（直譯器 {self.python}；檢查 GSV_ROOT）")
        res = json.loads(line)
        if not res.get("ok") or not out_path.exists() or out_path.stat().st_size == 0:
            raise SynthError(f"gsv 合成失敗：{res.get('err', 'empty audio')}")
        return res["words"]
