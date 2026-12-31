"""片尾段接片（OutroCardLaw）：正片（到 t0 為止有畫面；t0 之後的黑色佔位被捨棄）與 render_outro 的 outro.mp4 以 xfade 交疊接上，
不硬切、不 tpad 停格；正片混音（含片尾人聲）整條保留，補靜音到總長，再疊 outro.mp4 的金幣音效（對齊本地 0 秒＝t0−xfade）。
總長＝(t0−xfade)＋outro 長。用法：python3 splice_outro.py --main 正片.mp4 --outro outro.mp4 --cues design/outro.cues.json --out 成品.mp4"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from resgate_client import lease  # noqa: E402


def dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True, check=True).stdout)


def build_filter(t0, xf, tot, fps, sig0=None, fo=0.4):
    """sig0 給定＝預錄收尾人聲（OutroVoiceLaw）：正片混音在 sig0 截斷（正片不再含逐片 TTS 的結尾句），預錄檔 [2:a] 於 sig0 進場。"""
    o = t0 - xf; ms = int(round(o * 1000))
    fc = (f"[0:v]trim=0:{t0:.3f},setpts=PTS-STARTPTS,fps={fps},scale=1920:1080,format=yuv420p[a];"
          f"[1:v]setpts=PTS-STARTPTS,fps={fps},scale=1920:1080,format=yuv420p[b];"
          f"[a][b]xfade=transition=fade:duration={xf}:offset={o:.3f}[v];")
    cut = f"atrim=0:{sig0:.3f}," if sig0 is not None else ""
    fc += (f"[0:a]aresample=48000,{cut}atrim=0:{tot:.3f},apad=whole_dur={tot:.3f}[m];"
           f"[1:a]aresample=48000,adelay={ms}|{ms}[s];")
    if sig0 is None:
        return fc + f"[m][s]amix=inputs=2:normalize=0:duration=longest,atrim=0:{tot:.3f},afade=t=out:st={tot - fo:.3f}:d={fo}[a]"
    vs = int(round(sig0 * 1000))
    return fc + (f"[2:a]aresample=48000,adelay={vs}|{vs}[vo];"
                 f"[m][s][vo]amix=inputs=3:normalize=0:duration=longest,atrim=0:{tot:.3f},afade=t=out:st={tot - fo:.3f}:d={fo}[a]")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--main", required=True); ap.add_argument("--outro", required=True); ap.add_argument("--cues", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--outro-voice", help="預錄收尾人聲檔（OutroVoiceLaw）；於 cues.sig[0] 進場，正片混音在該點截斷")
    ap.add_argument("--fps", type=int, default=30); ap.add_argument("--threads", type=int, default=8); ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    cj = json.loads(Path(a.cues).read_text(encoding="utf-8")); t0 = float(cj["t0"]); xf = float(cj.get("xfade", 0.5)); o = t0 - xf
    if a.outro_voice and not cj.get("prerecorded_sig"):
        print("WARN cues 無 prerecorded_sig：sig[0] 可能不是自介句起點（預設＝最後一句），預錄檔會與逐片 TTS 自介重疊；請以 outro_cues.py --sig-intro 重產 cues", file=sys.stderr)
    od = dur(a.outro); tot = o + od
    fc = build_filter(t0, xf, tot, a.fps, float(cj["sig"][0]) if a.outro_voice else None)
    part = str(Path(a.out).with_suffix(".part.mp4")); Path(part).unlink(missing_ok=True)
    with lease("render", mem="2G", cpu=2):
      subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-threads", str(a.threads), "-i", a.main, "-i", a.outro, *(["-i", a.outro_voice] if a.outro_voice else []), "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
                      "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "medium", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", part], check=True)
    os.replace(part, a.out)   # AtomicOutputLaw：完成才改名，斷電只留 .part.mp4
    d = dur(a.out)
    print(json.dumps({"out": a.out, "duration": round(d, 3), "expected": round(tot, 3), "xfade_from": round(o, 3)}) if a.json else f"{a.out}: {d:.2f}s（預期 {tot:.2f}s；交疊 {o:.2f}–{t0:.2f}s）")


if __name__ == "__main__":
    main()
