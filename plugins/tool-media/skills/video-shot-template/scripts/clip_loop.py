"""LoopHoldLaw (i152 R2) — how a short AI clip fills a longer scene.
  plan(t, dur, mode, hold=1.5, push=0.012, ret=0.4, span=None, turn=0.15) mirrors FOS.loopClip in video-create/scripts/fos-motion.js
  and CLIPPLAN.planClip in video-create/assets/v6-kit/clip-plan.js (pingpong＝ReverseSafeLaw 同速倒放＋折返減速).
CLI:
  clip_loop.py check <video_dir>      every clip row in design/shots.md must declare clip:loop|flf-loop|xfade|pingpong|hold;
                                      hold rows whose scene needs > 2 cycles are flagged (split the shot instead);
                                      ReverseSafeLaw (i156 W2/W3/W5): pingpong rows need `causal:false（理由）` and must not
                                      describe a causal action (倒水、落下、走路……); rows that mention 倒放／倒轉／rewind
                                      must be clip:pingpong (same-speed reverse; fast rewind is banned).
  clip_loop.py seam <clip.mp4> [thr]  mean abs diff first vs last frame (0–255, 64×36 gray); ≤ thr (default 6) ⇒ seamless.
exit 0 pass / 1 violations."""
import math, pathlib, re, subprocess, sys

SEAMLESS = {"loop", "flf-loop", "xfade", "pingpong"}
MODES = SEAMLESS | {"hold"}
HOLD_S, PUSH, RET, TURN = 1.5, 0.012, 0.4, 0.15
# ReverseSafeLaw：倒放後看起來違反因果（咖啡回到咖啡機）的動作 → pingpong 禁用（使用者 W2 原話例：泡咖啡）
CAUSAL = re.compile(r"倒水|倒咖啡|泡咖啡|倒入|倒酒|斟|落下|掉落|掉下|墜落|落地|走路|走向|走進|走出|前進|跑向|奔跑|寫字|書寫|點燃|點火|燃燒|"
                    r"打破|碎裂|煙往上|升起|關門|開門|丟|拋|投擲|灑")
REWIND = re.compile(r"倒放|倒轉|倒退|倒帶|rewind|reverse", re.I)
CAUSAL_OK = re.compile(r"causal:false\s*[（(:：]\s*[^）)\s|]{2,}")


def pingpong_src(t, dur, turn=TURN):
    """ReverseSafeLaw：正播 → 同一段影格反序同速倒放（|v|=1）；兩端折返點 ±turn 秒拋物線減速（速度連續、不急停）。"""
    w = min(turn, dur / 4)
    P, p = 2 * dur, t % (2 * dur)
    soft = lambda x: x * x / (2 * w) + w / 2  # noqa: E731
    if p < w:
        return soft(p)
    if p > P - w:
        return soft(p - P)
    if abs(p - dur) < w:
        return dur - soft(p - dur)
    return p if p < dur else P - p


def plan(t, dur, mode="seamless", hold=HOLD_S, push=PUSH, ret=RET, span=None, turn=TURN):
    t = max(0.0, t)
    if mode == "pingpong":
        return {"src": pingpong_src(t, dur, turn), "zoom": 1.0, "back": 0.0, "cycle": math.floor(t / (2 * dur))}
    if mode != "hold":
        return {"src": t % dur, "zoom": 1.0, "back": 0.0, "cycle": math.floor(t / dur)}
    cyc = dur + hold
    kmax = math.inf if span is None else max(0, math.floor((span - dur) / cyc))
    k = min(math.floor(t / cyc), kmax)
    u = t - k * cyc
    if u < dur:
        return {"src": u, "zoom": 1.0, "back": 0.0, "cycle": k}
    h = u - dur
    e = 1 - (1 - min(max(h / hold, 0), 1)) ** 3
    r = min(max((h - (hold - ret)) / ret, 0), 1) if k < kmax else 0.0
    return {"src": max(0.0, dur - 1e-3), "zoom": 1 + push * e, "back": r * r * (3 - 2 * r), "cycle": k}


def _span(cell):
    m = re.search(r"([\d.]+)\s*[–-]\s*([\d.]+)", cell)
    return float(m.group(2)) - float(m.group(1)) if m else None


def check(vd: pathlib.Path, clip_len=3.0) -> list[str]:
    f = vd / "design/shots.md"
    if not f.exists():
        return [f"missing {f}"]
    errs = []
    for ln in f.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cells) < 4 or cells[3] != "clip" or not _span(cells[1]):
            continue
        modes = set(re.findall(r"clip:([a-z-]+)", ln))
        if not modes & MODES:
            errs.append(f"{cells[0]}：clip 幕未標循環法（clip:loop｜flf-loop｜xfade｜pingpong｜hold）")
        elif "hold" in modes and _span(cells[1]) > 2 * (clip_len + HOLD_S) + clip_len:
            errs.append(f"{cells[0]}：hold 幕 {_span(cells[1]):.1f}s > 3 輪播放，應拆鏡或換第二段 clip")
        if "pingpong" in modes:
            if not CAUSAL_OK.search(ln):
                errs.append(f"{cells[0]}：pingpong 幕須標 causal:false（理由），只准倒放後仍合理的動作（坐著、呼吸、隨風擺、鏡頭緩推）")
            elif CAUSAL.search(ln):
                errs.append(f"{cells[0]}：pingpong 幕含因果動作「{CAUSAL.search(ln).group(0)}」，倒放會違反因果 → 改 clip:flf-loop 重生或 clip:hold")
        elif REWIND.search(ln):
            errs.append(f"{cells[0]}：寫了倒放／倒退卻不是 clip:pingpong；倒放只准同速（pingpong），禁快速倒退回首格")
    return errs


def seam(clip: str, thr=6.0):
    def frame(sel):
        cmd = ["ffmpeg", "-v", "error", *sel, "-i", clip, "-frames:v", "1", "-vf", "scale=64:36,format=gray", "-f", "rawvideo", "-"]
        return subprocess.run(cmd, capture_output=True, check=True).stdout
    a, b = frame([]), frame(["-sseof", "-0.1"])
    d = sum(abs(x - y) for x, y in zip(a, b)) / max(1, len(a))
    return d, d <= thr


def main(argv):
    if len(argv) >= 3 and argv[1] == "check":
        errs = check(pathlib.Path(argv[2]))
        for e in errs:
            print("FAIL", e)
        print("PASS" if not errs else f"{len(errs)} 項違規")
        return 1 if errs else 0
    if len(argv) >= 3 and argv[1] == "seam":
        d, ok = seam(argv[2], float(argv[3]) if len(argv) > 3 else 6.0)
        print(f"seam diff={d:.2f} → {'seamless（可 loop）' if ok else '非無縫（用 clip:hold）'}")
        return 0 if ok else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
