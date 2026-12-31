#!/usr/bin/env python3
"""voice_engine_server.py — VoicePresetLaw 的 GPU 引擎常駐子程序（一行 JSON 請求 → 一行 JSON 回應；模型只載一次）。

  --engine cosyvoice3  合成；直譯器 COSYVOICE_PYTHON，原始碼 COSYVOICE_ROOT（含 third_party/Matcha-TTS 與 pretrained_models/）
                       請求 {text, out, seed, speed, spec{model, mode: zero_shot|zero_shot_instruct|instruct2, ref, ref_text, instruct}}
  --engine chatterbox  合成；直譯器 CHATTERBOX_PYTHON（pip chatterbox-tts）
                       請求 {text, out, seed, spec{ref, exaggeration, cfg_weight}}
  --engine seed-vc     換音色；直譯器 SEEDVC_PYTHON，原始碼 SEEDVC_ROOT（Plachta/seed-vc，含 inference.py）
                       請求 {src, out, spec{target_ref, f0_condition, auto_f0_adjust, diffusion_steps, cfg_rate, semitone_shift, seed?}}
回應 {ok, sr} 或 {ok: false, err}。GPU 租約由呼叫端（voice_preset.PresetWorker）以 resgate 取得。
本檔只有機制；參考音、指令、種子等全部來自使用者層聲音配方（VoicePresetLaw）。
"""
import argparse
import glob
import json
import os
import shutil
import sys

OUT = os.fdopen(os.dup(1), "w")
os.dup2(2, 1)   # 模型內部 print 改走 stderr，stdout 只留協定
CWD0 = os.getcwd()


def reply(o):
    OUT.write(json.dumps(o, ensure_ascii=False) + "\n"); OUT.flush()


def _abs(p):
    return p if os.path.isabs(p) else os.path.join(CWD0, p)


class CosyVoice3:
    SYS = "You are a helpful assistant."

    def __init__(self):
        root = os.environ.get("COSYVOICE_ROOT") or os.path.expanduser("~/.cache/cosyvoice-src")
        if not os.path.isdir(root):
            raise RuntimeError(f"COSYVOICE_ROOT 不存在：{root}（FunAudioLLM/CosyVoice 原始碼）")
        sys.path[:0] = [root, f"{root}/third_party/Matcha-TTS"]
        self.root, self.models = root, {}

    def model(self, name):
        if name not in self.models:
            from cosyvoice.cli.cosyvoice import AutoModel
            d = name if os.path.isabs(name) else f"{self.root}/pretrained_models/{name}"
            self.models[name] = AutoModel(model_dir=d)
        return self.models[name]

    def __call__(self, req):
        import torch
        import torchaudio
        s = req["spec"]; m = self.model(s.get("model", "Fun-CosyVoice3-0.5B")); mode = s.get("mode", "zero_shot")
        torch.manual_seed(int(req.get("seed", 0))); spd = float(req.get("speed", 1.0)); t = req["text"]
        if mode == "zero_shot_instruct":   # 指令放 <|endofprompt|> 前，LLM 同時看到指令與參考音語音 token（保留口音）
            gen = m.inference_zero_shot(t, f"{self.SYS} {s['instruct']}<|endofprompt|>{s['ref_text']}", s["ref"], stream=False, speed=spd)
        elif mode == "instruct2":          # 指令模式：參考音語音 token 不進 LLM（口音回到模型先驗）
            gen = m.inference_instruct2(t, f"{self.SYS} {s['instruct']}<|endofprompt|>", s["ref"], stream=False, speed=spd)
        elif mode == "zero_shot":
            gen = m.inference_zero_shot(t, f"{self.SYS}<|endofprompt|>{s['ref_text']}", s["ref"], stream=False, speed=spd)
        else:
            raise ValueError(f"cosyvoice3.mode 不支援 {mode}")
        torchaudio.save(_abs(req["out"]), torch.cat([j["tts_speech"] for j in gen], 1), m.sample_rate)
        return m.sample_rate


class Chatterbox:
    def __init__(self):
        from chatterbox.tts import ChatterboxTTS
        self.tts = ChatterboxTTS.from_pretrained(device=os.environ.get("CHATTERBOX_DEVICE", "cuda"))

    def __call__(self, req):
        import torch
        import torchaudio
        s = req["spec"]; torch.manual_seed(int(req.get("seed", 0)))
        w = self.tts.generate(req["text"], audio_prompt_path=s["ref"], exaggeration=float(s.get("exaggeration", 0.5)),
                              cfg_weight=float(s.get("cfg_weight", 0.5)))
        torchaudio.save(_abs(req["out"]), w.cpu(), self.tts.sr)
        return self.tts.sr


class SeedVC:
    def __init__(self):
        root = os.environ.get("SEEDVC_ROOT") or os.path.expanduser("~/.cache/seedvc-src")
        if not os.path.exists(f"{root}/inference.py"):
            raise RuntimeError(f"SEEDVC_ROOT 無 inference.py：{root}（Plachta/seed-vc 原始碼）")
        sys.path.insert(0, root); os.chdir(root)
        import inference as I
        self.I, cache, orig = I, {}, I.load_models

        def cached(args):
            k = (args.f0_condition, args.checkpoint, args.config)
            if k not in cache:
                cache[k] = orig(args)
            return cache[k]
        I.load_models = cached

    def __call__(self, req):
        s = req["spec"]; tmpd = f"/tmp/voice-seedvc-{os.getpid()}"; shutil.rmtree(tmpd, ignore_errors=True)
        if s.get("seed") is not None:   # 擴散取樣有隨機性：配方給 seed 才可重現
            import torch
            torch.manual_seed(int(s["seed"]))
        f0 = bool(s.get("f0_condition", True))
        a = argparse.Namespace(source=_abs(req["src"]), target=s["target_ref"], output=tmpd,
                               diffusion_steps=int(s.get("diffusion_steps", 40)), length_adjust=float(s.get("length_adjust", 1.0)),
                               inference_cfg_rate=float(s.get("cfg_rate", 0.7)), f0_condition=f0,
                               auto_f0_adjust=bool(s.get("auto_f0_adjust", f0)), semi_tone_shift=float(s.get("semitone_shift", 0)),
                               checkpoint=s.get("checkpoint"), config=s.get("config"), fp16=bool(s.get("fp16", True)))
        self.I.main(a); shutil.move(glob.glob(f"{tmpd}/*.wav")[0], _abs(req["out"]))
        return 44100 if f0 else 22050


ENGINES = {"cosyvoice3": CosyVoice3, "chatterbox": Chatterbox, "seed-vc": SeedVC}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--engine", required=True, choices=sorted(ENGINES))
    eng, run = ap.parse_args().engine, None
    for line in sys.stdin:
        req = json.loads(line)
        try:
            run = run or ENGINES[eng]()
            reply({"ok": True, "sr": run(req)})
        except Exception as e:  # noqa: BLE001
            reply({"ok": False, "err": f"{type(e).__name__}: {e}"[-400:]})
