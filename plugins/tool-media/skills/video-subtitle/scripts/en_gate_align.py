#!/usr/bin/env python3
"""video-subtitle en path: IntelligibilityGate + ForcedAlign.

Usage: en_gate_align.py <en_audio> <en_script.txt> <out_prefix> [--sim 0.8] [--model large-v3-turbo]
  en_script.txt: one sentence per line.
Outputs: <out_prefix>.en.srt + gate report on stdout (exit 3 if re-record list non-empty).
"""
import re
import sys

from rapidfuzz import fuzz

SIM_TH = 0.8


def fmt_ts(t):
    s, ms = divmod(round(t * 1000), 1000)     # 先四捨五入成毫秒再拆，免得 2.3 變成 2,299
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d},{ms:03d}"


def norm(s):
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def main():
    audio, script_path, prefix = sys.argv[1:4]
    sim_th = float(sys.argv[sys.argv.index("--sim") + 1]) if "--sim" in sys.argv else SIM_TH
    model_name = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else "large-v3-turbo"
    lines = [l.strip() for l in open(script_path, encoding="utf-8") if l.strip()]

    import stable_whisper
    model = stable_whisper.load_faster_whisper(model_name, device="cpu", compute_type="int8")

    # --- IntelligibilityGate: transcribe & per-sentence fuzzy match ---
    tr = model.transcribe(audio, language="en", vad=True)
    heard = " ".join(seg.text.strip() for seg in tr.segments)
    heard_norm = norm(heard)
    rerecord = []
    for i, line in enumerate(lines, 1):
        score = fuzz.partial_ratio(norm(line), heard_norm) / 100.0
        if score < sim_th:
            rerecord.append((i, line, round(score, 2)))
    print(f"[gate] sentences={len(lines)} pass={len(lines)-len(rerecord)} rerecord={len(rerecord)}")
    for i, line, score in rerecord:
        print(f"  [rerecord] #{i} sim={score} | {line}")

    # --- ForcedAlign: known text -> timestamps ---
    result = model.align(audio, " ".join(lines), language="en")
    segs = [(s.start, s.end, s.text.strip()) for s in result.segments if s.text.strip()]
    srt = [f"{n}\n{fmt_ts(a)} --> {fmt_ts(b)}\n{t}\n" for n, (a, b, t) in enumerate(segs, 1)]
    out = f"{prefix}.en.srt"
    open(out, "w", encoding="utf-8").write("\n".join(srt))
    print(f"[align] cues={len(segs)} -> {out}")
    sys.exit(3 if rerecord else 0)


def _resgate_main(fn, *a):
    """ResourceAdmissionLaw：重運算入口取全機資源租約（紅燈排隊、黃燈降併發；已在租約內則直通）。"""
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from resgate_client import lease
    with lease("audio", mem="4G", cpu=2):
        return fn(*a)


if __name__ == "__main__":
    _resgate_main(main)