#!/usr/bin/env python3
"""QG-A3 證據：三分軌（人聲／配樂／音效）短期響度曲線圖＋逐段人聲對配樂＋音效落點電平表。
AI 審片聽不到聲音，這張圖是聲音的唯一證據（製作聖經 v2 第九節 QG-A3）。
環境：系統 python3（numpy＋PIL）＋ffmpeg；不需 soundfile（fos-audio venv 沒有 PIL，qg6.py 以子行程呼叫本檔）。
用法：stems_curve.py --mix-dir DIR/audio/mix [--out PNG] [--json JSON]
輸入：{mix-dir}/stems/{voice,bgm,sfx}.wav（mix.py 寫的成片電平分軌）、loudness.json（voice_active_s／shows_s／low_s／sfx_events）
輸出：預設 {mix-dir}/stems-curve.png＋stems-curve.json；最後一行印 PNG 路徑。
"""
import argparse, json, re, subprocess, sys
from pathlib import Path
import numpy as np

COL = {"voice": (59, 130, 246), "bgm": (245, 158, 11), "sfx": (239, 68, 68)}


def curve(p, key):
    """ffmpeg ebur128 逐 0.1 s 的 M（0.4 s）或 S（3 s）值。"""
    r = subprocess.run(["ffmpeg", "-nostdin", "-i", str(p), "-af", f"ebur128=metadata=1,ametadata=print:key=lavfi.r128.{key}:file=-",
                        "-f", "null", "-"], capture_output=True, text=True).stdout
    t = [float(x) for x in re.findall(r"pts_time:([\d.]+)", r)]
    v = [float(x) if x not in ("nan", "-nan") else -120.0 for x in re.findall(rf"lavfi.r128.{key}=(-?(?:[\d.]+|inf|nan))", r)]
    v = [-120.0 if x == float("-inf") else x for x in v]
    n = min(len(t), len(v))
    return np.array(t[:n]), np.array(v[:n])


def summary(p):
    r = subprocess.run(["ffmpeg", "-nostdin", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    b = r[r.rfind("Summary"):]
    g = lambda k: float(b.split(k)[1].split()[0])
    return {"I": g("I:"), "LRA": g("LRA:"), "TP": g("Peak:")}


def peak_dbfs(p):
    x = np.frombuffer(subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(p), "-f", "f32le", "-"],  # 不降混（-ac 1 會 +3 dB）
                                     capture_output=True).stdout, np.float32)
    return float(20 * np.log10(np.abs(x).max() + 1e-9)) if len(x) else -120.0


def voice_minus_bgm(CM, active, lows):
    """每段口白（去頭 0.3 s、去尾 0.2 s）M 值中位數差；低點段另列。"""
    tv, vv = CM["voice"]; tb, vb = CM["bgm"]
    rows = []
    for a, b in active:
        a2, b2 = a + 0.3, b - 0.2
        if b2 <= a2: continue
        m = (tv >= a2) & (tv <= b2) & (vv > -70); mb = (tb >= a2) & (tb <= b2)
        if m.sum() and mb.sum():
            low = any(lo <= a and b <= hi + 0.5 for lo, hi in lows)
            rows.append({"t0": a, "t1": b, "diff_db": round(float(np.median(vv[m]) - np.median(vb[mb])), 1), "low": low})
    return rows


def draw(png, dur, C, L, events, info):
    from PIL import Image, ImageDraw
    Wd, Hd, Lm, Rm, Tm, Bm = 2000, 620, 70, 20, 50, 40
    im = Image.new("RGB", (Wd, Hd), "white"); d = ImageDraw.Draw(im)
    X = lambda t: Lm + (Wd - Lm - Rm) * t / max(dur, 1e-9)
    Y = lambda v: Tm + (Hd - Tm - Bm) * (0 - max(-60, min(0, v))) / 60
    for a, b in L.get("shows_s") or []: d.rectangle([X(a), Tm, X(b), Hd - Bm], fill=(226, 232, 240))
    for a, b in L.get("low_s") or []: d.rectangle([X(a), Tm, X(b), Hd - Bm], fill=(219, 234, 254))
    for s in L.get("energy_sections") or []:
        d.line([X(s["t0"]), Tm, X(s["t0"]), Hd - Bm], fill=(203, 213, 225))
        if s.get("energy"): d.text((X(s["t0"]) + 3, Tm + 2), s["energy"], fill=(100, 116, 139))
    for v in range(0, -61, -10):
        d.line([Lm, Y(v), Wd - Rm, Y(v)], fill=(240, 240, 240)); d.text((8, Y(v) - 6), str(v), fill="black")
    step = 5 if dur <= 60 else 10
    for t in range(0, int(dur) + 1, step): d.text((X(t) - 6, Hd - Bm + 6), str(t), fill="black")
    for k in ("bgm", "voice", "sfx"):
        t, v = C[k]
        pts = [(X(a), Y(b)) for a, b in zip(t[::2], v[::2]) if b > -90]
        if len(pts) > 1: d.line(pts, fill=COL[k], width=2)
    for e in events:
        if e.get("peak_dbfs") is None: continue
        x, y = X(e["t_cue_s"]), Y(e["peak_dbfs"])
        d.polygon([(x - 5, y - 8), (x + 5, y - 8), (x, y)], fill=(127, 29, 29))
    d.text((Lm, 10), "stems short-term loudness (S, LUFS): voice=blue  bgm=orange  sfx=red  triangles=sfx peak dBFS  "
                     "grey=pure-show  blue=low  | I %.1f  TP %.1f  LRA %.1f | voice-bgm median %s dB"
           % (info["mix"]["I"], info["mix"]["TP"], info["mix"]["LRA"], info["voice_minus_bgm_db"].get("median")), fill="black")
    im.save(png)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mix-dir", required=True); ap.add_argument("--out"); ap.add_argument("--json")
    a = ap.parse_args()
    md = Path(a.mix_dir)
    L = json.loads((md / "loudness.json").read_text(encoding="utf-8"))
    S = {k: md / "stems" / f"{k}.wav" for k in ("voice", "bgm", "sfx")}
    if not all(p.exists() for p in S.values()):
        sys.exit("缺 stems/{voice,bgm,sfx}.wav（先跑 mix.py）")
    C = {k: curve(p, "S") for k, p in S.items()}
    CM = {k: curve(p, "M") for k, p in S.items()}
    lows = L.get("low_s") or []
    rows = voice_minus_bgm(CM, L.get("voice_active_s") or [], lows)
    main_ = [r["diff_db"] for r in rows if not r["low"]]
    vpk = peak_dbfs(S["voice"]) if L.get("has_voice") else None
    ev = L.get("sfx_events") or []
    info = {"mix": summary(md / "mix.wav"), "voice_peak_dbfs": None if vpk is None else round(vpk, 1),
            "voice_minus_bgm_db": ({"median": round(float(np.median(main_)), 1), "min": min(main_), "max": max(main_)} if main_ else {}),
            "per_segment": rows,
            "sfx": [{"t": e["t_cue_s"], "kind": e["kind"], "tag": e.get("tag"), "peak_dbfs": e.get("peak_dbfs"),
                     "vs_voice_peak_db": None if (vpk is None or e.get("peak_dbfs") is None) else round(e["peak_dbfs"] - vpk, 1)} for e in ev],
            "shows_s": L.get("shows_s"), "low_s": lows}
    png = Path(a.out) if a.out else md / "stems-curve.png"
    js = Path(a.json) if a.json else png.with_suffix(".json")
    js.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    draw(png, L["duration_s"], C, L, ev, info)
    print(png)


if __name__ == "__main__":
    main()
