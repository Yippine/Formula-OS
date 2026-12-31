#!/usr/bin/env python3
"""voice_preset.py — VoicePresetLaw：`--voice-map host=preset:<名>` → 讀使用者層聲音配方，依序跑整條聲音鏈。

鏈（順序固定）：synth（合成引擎＋參考音）→ convert（選用換音色）→ pitch（變調半音數）→ post[]（後期鏈，依配方順序）→ loudness。
本檔只有機制與 schema；參考音、模型參數、後期參數一律寫在使用者層配方檔（不隨 FOS 發布）。

配方目錄：--voice-presets ≻ TTS_VOICE_PRESETS ≻ {AI_CORE_USER_DIR｜~/.ai-core}/config/voices；每條聲線一檔 <名>.json。
配方 schema（voice-preset/1）：
  {"schema": "voice-preset/1", "name": "host-zh", "lang": "zh",
   "synth":   {"engine": "gpt-sovits|cosyvoice3|chatterbox|kokoro", "seed": 0, "seed_mult": 1, "line_gap_sec": 0.3, ...引擎欄},
   "convert": null | {"engine": "seed-vc", "target_ref": "…wav", "f0_condition": true, "auto_f0_adjust": true,
                      "diffusion_steps": 40, "cfg_rate": 0.7, "semitone_shift": 0},
   "pitch_semitones": 0,
   "post": [{"op": "wpe|deepfilter|compact_pauses|tempo|ffmpeg|echo|match_eq|expander", ...}],
   "loudness": {"lufs": -16, "true_peak": -1.5, "lra": 7, "trim": false},
   "sample_rate": 48000, "meta": {…定案來源、試聽檔等，不影響合成…}}
引擎欄：gpt-sovits{ref, prompt_text, aux?, prompt_lang?, text_lang?, speed?, params?}｜
        cosyvoice3{mode: zero_shot|zero_shot_instruct|instruct2, ref, ref_text?, instruct?, model?}｜
        chatterbox{ref, exaggeration, cfg_weight}｜kokoro{voice}
種子：第 i 句（或第 i 段）＝seed × seed_mult ＋ i。路徑欄（ref／aux／target_ref／target）支援 ~、${VAR}、相對配方檔目錄。
直譯器（缺時報錯）：VOICE_ENH_PYTHON（後期）、COSYVOICE_PYTHON／COSYVOICE_ROOT、CHATTERBOX_PYTHON、SEEDVC_PYTHON／SEEDVC_ROOT、
        GSV_PYTHON／GSV_ROOT、KOKORO_PYTHON。

CLI：
  voice_preset.py validate [名…]                       檢查配方（缺欄、未知 op、檔案不存在）
  voice_preset.py show <名>                            印鏈順序
  voice_preset.py render <名> --text 句 [--text 句…] --out o.wav [--keep-stages DIR]
  voice_preset.py post <名> --in stage.wav --out o.wav  只跑 pitch→post→loudness（起點＝convert 後；無 convert 則 synth 後）
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from tts_engines import GsvWorker, KokoroWorker, SynthError, pct_to_float  # noqa: E402

SCHEMA = "voice-preset/1"
TOP_REQUIRED = ("schema", "name", "synth", "pitch_semitones", "post", "loudness")
SYNTH_REQUIRED = {"gpt-sovits": ("ref", "prompt_text"), "cosyvoice3": ("mode", "ref"),
                  "chatterbox": ("ref", "exaggeration", "cfg_weight"), "kokoro": ("voice",)}
MODE_REQUIRED = {"zero_shot": ("ref_text",), "zero_shot_instruct": ("ref_text", "instruct"), "instruct2": ("instruct",)}
CONVERT_REQUIRED = {"seed-vc": ("target_ref",)}
POST_REQUIRED = {"wpe": (), "deepfilter": (), "compact_pauses": (), "tempo": ("factor",), "ffmpeg": ("filter",),
                 "echo": ("delays_ms", "decays"), "match_eq": ("target", "strength"), "expander": ("max_att_db",)}
PATH_KEYS = ("ref", "aux", "target_ref", "target")
GPU_NEED = {"cosyvoice3": 8, "chatterbox": 6, "seed-vc": 6, "gpt-sovits": 4}   # GB VRAM（resgate 申報）


class PresetError(ValueError):
    pass


def presets_dir(override: str | None = None) -> Path:
    if override:
        return Path(override).expanduser()
    if os.environ.get("TTS_VOICE_PRESETS"):
        return Path(os.environ["TTS_VOICE_PRESETS"]).expanduser()
    base = os.environ.get("AI_CORE_USER_DIR") or str(Path.home() / ".ai-core")
    return Path(base).expanduser() / "config" / "voices"


def preset_path(name: str, d: Path) -> Path:
    if name.endswith(".json") or "/" in name:
        return Path(name).expanduser()
    return d / f"{name}.json"


def _expand(v, base: Path):
    if isinstance(v, list):
        return [_expand(x, base) for x in v]
    p = Path(os.path.expandvars(os.path.expanduser(str(v))))
    return str(p if p.is_absolute() else (base / p))


def validate(p: dict) -> list[str]:
    """回傳全部錯誤（空＝合格）；一次列完，不逐項報。"""
    err = [f"缺欄 {k}" for k in TOP_REQUIRED if k not in p]
    if "schema" in p and p["schema"] != SCHEMA:
        err.append(f"schema 須為 {SCHEMA}（收到 {p.get('schema')}）")
    s = p.get("synth") or {}
    eng = s.get("engine")
    if "synth" in p:
        if eng not in SYNTH_REQUIRED:
            err.append(f"synth.engine 不支援 {eng}（可用 {sorted(SYNTH_REQUIRED)}）")
        else:
            err += [f"synth 缺欄 {k}（engine={eng}）" for k in SYNTH_REQUIRED[eng] if k not in s]
            if eng == "cosyvoice3" and s.get("mode") is not None:
                if s["mode"] not in MODE_REQUIRED:
                    err.append(f"synth.mode 不支援 {s['mode']}（可用 {sorted(MODE_REQUIRED)}）")
                else:
                    err += [f"synth 缺欄 {k}（mode={s['mode']}）" for k in MODE_REQUIRED[s["mode"]] if k not in s]
    c = p.get("convert")
    if c:
        if c.get("engine") not in CONVERT_REQUIRED:
            err.append(f"convert.engine 不支援 {c.get('engine')}（可用 {sorted(CONVERT_REQUIRED)}）")
        else:
            err += [f"convert 缺欄 {k}" for k in CONVERT_REQUIRED[c["engine"]] if k not in c]
    if "pitch_semitones" in p and not isinstance(p["pitch_semitones"], (int, float)):
        err.append("pitch_semitones 須為數字（不變調寫 0）")
    post = p.get("post")
    if "post" in p and not isinstance(post, list):
        err.append("post 須為陣列（無後期寫 []）")
    for i, o in enumerate(post if isinstance(post, list) else []):
        op = (o or {}).get("op")
        if op == "pitch":
            err.append(f"post[{i}] 不可放 pitch：變調只寫 pitch_semitones（鏈順序固定在 convert 之後）")
        elif op not in POST_REQUIRED:
            err.append(f"post[{i}].op 不支援 {op}（可用 {sorted(POST_REQUIRED)}）")
        else:
            err += [f"post[{i}]（{op}）缺欄 {k}" for k in POST_REQUIRED[op] if k not in o]
    L = p.get("loudness")
    if "loudness" in p and (not isinstance(L, dict) or "lufs" not in L):
        err.append("loudness 須含 lufs")
    return err


def _check_files(p: dict) -> list[str]:
    miss = []
    for sect in [p.get("synth") or {}, p.get("convert") or {}] + list(p.get("post") or []):
        for k in PATH_KEYS:
            for f in ([sect[k]] if isinstance(sect.get(k), str) else sect.get(k) or []):
                if not Path(f).exists():
                    miss.append(f"檔案不存在 {k}={f}")
    return miss


def load_preset(name: str, d: str | Path | None = None, check_files: bool = True) -> dict:
    path = preset_path(name, presets_dir(str(d) if d else None))
    if not path.exists():
        raise PresetError(f"找不到聲音配方 {path}（配方目錄：--voice-presets ≻ TTS_VOICE_PRESETS ≻ ~/.ai-core/config/voices）")
    try:
        p = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise PresetError(f"配方 JSON 格式錯誤 {path}：{e}") from e
    err = validate(p)
    if err:
        raise PresetError(f"配方 {path.name} 不合格：\n  " + "\n  ".join(err))
    base = path.parent
    for sect in [p["synth"], p.get("convert") or {}] + p["post"]:
        for k in PATH_KEYS:
            if k in sect and sect[k]:
                sect[k] = _expand(sect[k], base)
    if check_files:
        miss = _check_files(p)
        if miss:
            raise PresetError(f"配方 {path.name} 引用的檔案不存在：\n  " + "\n  ".join(miss))
    p["_path"] = str(path)
    p["_fingerprint"] = fingerprint(p)
    return p


def fingerprint(p: dict) -> str:
    """合成相關欄位的雜湊（meta、_ 開頭不算）→ tts_segments --resume 快取鍵；改配方即重合成。"""
    core = {k: v for k, v in p.items() if k != "meta" and not k.startswith("_")}
    return hashlib.sha1(json.dumps(core, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def stages(p: dict) -> list[tuple[str, dict]]:
    """鏈順序（固定）：synth → convert? → pitch?（≠0） → post[]… → loudness。"""
    out = [("synth", p["synth"])]
    if p.get("convert"):
        out.append(("convert", p["convert"]))
    if p.get("pitch_semitones"):
        out.append(("pitch", {"op": "pitch", "semitones": p["pitch_semitones"]}))
    out += [("post", o) for o in p["post"]]
    out.append(("loudness", p["loudness"]))
    return out


def post_ops(p: dict) -> list[dict]:
    """交給 voice_post.py 的 op 序列（pitch＋post；loudness 另傳）。"""
    return [s for k, s in stages(p) if k in ("pitch", "post")]


def seed_for(synth: dict, i: int) -> int:
    return int(synth.get("seed", 0)) * int(synth.get("seed_mult", 1)) + int(i)


def _python(env: str, default: Path, what: str) -> str:
    py = os.environ.get(env) or str(default)
    if not Path(py).exists():
        raise SynthError(f"{what} 直譯器不存在：{py}（請設 {env}）")
    return py


class _Jsonl:
    """一行 JSON 協定的常駐子程序。"""

    def __init__(self, cmd: list[str], what: str):
        self.cmd, self.what, self.proc = cmd, what, None

    def call(self, req: dict) -> dict:
        if self.proc is None or self.proc.poll() is not None:
            self.proc = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=sys.stderr if
                                         os.environ.get("VOICE_PRESET_DEBUG") else subprocess.DEVNULL, text=True, bufsize=1)
        self.proc.stdin.write(json.dumps(req, ensure_ascii=False) + "\n"); self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise SynthError(f"{self.what} 子程序結束（{self.cmd[0]}；設 VOICE_PRESET_DEBUG=1 看錯誤）")
        res = json.loads(line)
        if not res.get("ok"):
            raise SynthError(f"{self.what} 失敗：{res.get('err')}")
        return res

    def close(self):
        if self.proc and self.proc.poll() is None:
            self.proc.stdin.close(); self.proc.wait(timeout=60)


class PresetWorker:
    """tts_segments 的 preset: 引擎；同 KokoroWorker.synth 介面。詞級時碼不提供（後期變速會位移；字幕走 clause_cues 估時）。"""

    def __init__(self, presets: str | None = None, gsv_python: str | None = None, kokoro_python: str | None = None):
        self.dir = presets_dir(presets)
        self.cache, self.srv, self._lease = {}, {}, None
        self.gsv, self.kokoro = GsvWorker(gsv_python), KokoroWorker(kokoro_python)
        self.warned = set()
        self.seed_bump = 0   # SeedBumpLaw：重生換種子（--seed-bump N）；只影響本次實際合成的段，快取命中的段不動

    def preset(self, name: str) -> dict:
        if name not in self.cache:
            try:
                self.cache[name] = load_preset(name, self.dir)
            except PresetError as e:
                raise SynthError(str(e)) from e
        return self.cache[name]

    def fingerprint(self, name: str) -> str:
        return self.preset(name)["_fingerprint"]

    def _gpu(self, p: dict):
        if self._lease is not None:
            return
        need = sum(GPU_NEED.get(s.get("engine"), 0) for s in (p["synth"], p.get("convert") or {})
                   if s.get("engine") in ("cosyvoice3", "chatterbox", "seed-vc"))
        if not need:
            return
        from resgate_client import lease
        self._lease = lease("tts", mem=f"{need + 4}G", cpu=4, vram=f"{need}G", key="tts-voice-preset")
        self._lease.__enter__()

    def _server(self, engine: str) -> _Jsonl:
        if engine not in self.srv:
            if engine == "post":
                py = _python("VOICE_ENH_PYTHON", Path.home() / ".cache/venvs/voice-enh/bin/python", "後期鏈（numpy／scipy／librosa）")
                self.srv[engine] = _Jsonl([py, str(HERE / "voice_post.py"), "--serve"], "後期鏈")
            else:
                env, dflt = {"cosyvoice3": ("COSYVOICE_PYTHON", ".cache/venvs/cosyvoice/bin/python"),
                             "chatterbox": ("CHATTERBOX_PYTHON", ".cache/venvs/wc-tts/bin/python"),
                             "seed-vc": ("SEEDVC_PYTHON", ".cache/venvs/seedvc/bin/python")}[engine]
                py = _python(env, Path.home() / dflt, engine)
                self.srv[engine] = _Jsonl([py, str(HERE / "voice_engine_server.py"), "--engine", engine], engine)
        return self.srv[engine]

    def synth_raw(self, p: dict, text: str, rate: str, out: Path, i: int) -> None:
        s = p["synth"]; eng = s["engine"]; speed = round(1 + pct_to_float(rate), 3); seed = seed_for(s, i) + int(self.seed_bump)
        spec = {k: v for k, v in s.items() if k not in ("engine", "seed", "seed_mult", "line_gap_sec")}
        if eng == "gpt-sovits":
            self.gsv.synth(text, p["name"], rate, out, spec=spec, seed=seed)
        elif eng == "kokoro":
            self.kokoro.synth(text, s["voice"], rate, out)
        else:
            if eng == "chatterbox" and speed != 1.0 and "chatterbox-rate" not in self.warned:
                self.warned.add("chatterbox-rate")
                print(f"WARN: chatterbox 不支援語速（{rate} 已忽略）；變速請在配方 post 加 tempo", file=sys.stderr)
            self._gpu(p)
            self._server(eng).call({"text": text, "out": str(out), "seed": seed, "speed": speed, "spec": spec})

    def convert(self, p: dict, src: Path, out: Path) -> None:
        c = p["convert"]; self._gpu(p)
        self._server(c["engine"]).call({"src": str(src), "out": str(out), "spec": {k: v for k, v in c.items() if k != "engine"}})

    def post(self, p: dict, src: Path, out: Path) -> dict:
        return self._server("post").call({"in": str(src), "out": str(out), "ops": post_ops(p),
                                          "sample_rate": p.get("sample_rate", 48000), "loudness": p["loudness"]})["info"]

    def run(self, p: dict, src_stage: Path, out: Path, work: Path) -> dict:
        """從 synth 輸出起跑 convert → pitch → post → loudness。"""
        cur = src_stage
        if p.get("convert"):
            cur = work / "convert.wav"; self.convert(p, src_stage, cur)
        return self.post(p, cur, out)

    def synth(self, text: str, voice: str, rate: str, out_path: Path, pitch: str = "+0Hz", volume: str = "+0%",
              index: int = 0) -> list[dict]:
        p = self.preset(voice)
        if pitch not in ("", "+0Hz", "-0Hz", "+0%", None) and "pitch" not in self.warned:
            self.warned.add("pitch")
            print(f"WARN: preset 聲線的變調只認配方 pitch_semitones（{pitch} 已忽略）", file=sys.stderr)
        work = Path(tempfile.mkdtemp(prefix="voice-preset-"))
        try:
            raw = work / "synth.wav"; self.synth_raw(p, text, rate, raw, index)
            self.run(p, raw, Path(out_path), work)
            g = 1 + pct_to_float(volume)
            if abs(g - 1) > 1e-3:
                tmp = Path(out_path).with_suffix(".vol.wav")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out_path), "-af", f"volume={g:.3f}", str(tmp)], check=True)
                os.replace(tmp, out_path)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        return []

    def close(self):
        try:
            for s in self.srv.values():
                s.close()
            self.gsv.close(); self.kokoro.close()
        finally:
            if self._lease is not None:
                self._lease.__exit__(None, None, None); self._lease = None


def _concat(parts: list[Path], out: Path, gap: float) -> None:
    """逐句合成檔以 gap 秒靜音串接（取第一檔取樣率）。"""
    import wave
    with wave.open(str(parts[0])) as w0:
        prm = w0.getparams()
    sil = b"\x00" * int(prm.framerate * gap) * prm.sampwidth * prm.nchannels
    with wave.open(str(out), "wb") as o:
        o.setparams(prm)
        for k, f in enumerate(parts):
            with wave.open(str(f)) as w:
                if (w.getframerate(), w.getsampwidth(), w.getnchannels()) != (prm.framerate, prm.sampwidth, prm.nchannels):
                    raise SynthError(f"串接格式不一致：{f}")
                o.writeframes(w.readframes(w.getnframes()))
            if k < len(parts) - 1:
                o.writeframes(sil)


def _to_pcm16(src: Path, dst: Path) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-c:a", "pcm_s16le", str(dst)], check=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="VoicePresetLaw 聲音配方工具")
    ap.add_argument("cmd", choices=["validate", "show", "render", "post"])
    ap.add_argument("names", nargs="*")
    ap.add_argument("--voice-presets", default=None)
    ap.add_argument("--text", action="append", default=[])
    ap.add_argument("--in", dest="inp", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--rate", default="+0%")
    ap.add_argument("--keep-stages", default=None, help="render 時保留各階段檔的目錄")
    a = ap.parse_args(argv)
    d = presets_dir(a.voice_presets)
    try:
        if a.cmd == "validate":
            names = a.names or sorted(f.stem for f in d.glob("*.json"))
            for n in names:
                p = load_preset(n, d); print(f"OK {n}  {p['_fingerprint']}  {' → '.join(k for k, _ in stages(p))}")
            return 0
        p = load_preset(a.names[0], d)
        if a.cmd == "show":
            for k, s in stages(p):
                print(k, json.dumps({x: y for x, y in s.items() if x != "op"}, ensure_ascii=False) if k != "synth" else s.get("engine"),
                      s.get("op", "") if k == "post" else "")
            return 0
        if not a.out:
            ap.error("render／post 需要 --out")
        w = PresetWorker(str(d))
        try:
            if a.cmd == "post":
                if not a.inp:
                    ap.error("post 需要 --in（convert 後檔；無 convert 則 synth 後檔）")
                print(json.dumps(w.post(p, Path(a.inp).resolve(), Path(a.out).resolve()), ensure_ascii=False)); return 0
            if not a.text:
                ap.error("render 需要至少一個 --text")
            work = Path(a.keep_stages).resolve() if a.keep_stages else Path(tempfile.mkdtemp(prefix="voice-render-"))
            work.mkdir(parents=True, exist_ok=True)
            parts = []
            for i, t in enumerate(a.text):
                f = work / f"synth-{i}.wav"; w.synth_raw(p, t, a.rate, f, i)
                g = work / f"synth-{i}.s16.wav"; _to_pcm16(f, g); parts.append(g)
            raw = work / "synth.wav"; _concat(parts, raw, float(p["synth"].get("line_gap_sec", 0.3)))
            print(json.dumps(w.run(p, raw, Path(a.out).resolve(), work), ensure_ascii=False))
            if not a.keep_stages:
                shutil.rmtree(work, ignore_errors=True)
            return 0
        finally:
            w.close()
    except (PresetError, SynthError) as e:
        print(f"ERROR: {e}", file=sys.stderr); return 2


if __name__ == "__main__":
    sys.exit(main())
