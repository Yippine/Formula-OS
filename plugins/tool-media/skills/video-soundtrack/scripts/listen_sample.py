#!/usr/bin/env python3
"""QG-U1 試聽樣本一鍵產出：混音某 30 s 窗 → 暗底＋字幕（主講白、AI 搭檔青）mp4＋m4a，交使用者用耳機聽。
環境：系統 python3（標準庫）＋ffmpeg（libass）。
用法：listen_sample.py <video-dir> [--from A --to B | --auto] [--len 30] [--title T] [--mix audio/mix/mix.wav]
      [--timeline audio/voice/segments-timeline.json] [--name STEM] [--out DIR] [--no-m4a]
自動選窗（--auto，預設）：每 1 s 滑動，分數＝含 AI 搭檔句 +3、含純展示段 ≥1 s +3、含 hit／impact／drop／riser +2、
      口白覆蓋 30–80% +2、最大音效峰值（越大越好）+峰值/10；同分取較早。
輸出：預設 {video-dir}/qa/listen-sample-30s.mp4（＋同名 .m4a）；out/ 只放最終成片（Drive 同步會上傳 out/，r3 技術片 T3），
      要交使用者時用 --out 指定。最後一行印 JSON。
"""
import argparse, json, subprocess, sys
from pathlib import Path

HEAVY = {"hit", "impact", "drop", "boom", "riser", "swell"}


def ts(t):
    t = max(0.0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def load_timeline(p):
    """segments-timeline.json（text-to-speech）→ [{t0,t1,text,role}]。"""
    if not p.exists(): return []
    out = []
    for s in json.loads(p.read_text(encoding="utf-8")):
        if s.get("kind", "speech") != "speech" or not s.get("text"): continue
        t0 = s.get("cum_start_sec", s.get("start"))
        if t0 is None: continue                      # 片內自製時間軸缺時碼：不畫字幕，免全部疊在 0 s
        t1 = t0 + s["duration_sec"] if "duration_sec" in s else s.get("end", t0)
        out.append({"t0": float(t0), "t1": float(t1), "text": s["text"], "role": s.get("role", "host")})
    return out


def overlap(a0, a1, b0, b1): return max(0.0, min(a1, b1) - max(a0, b0))


def score(a, L, segs, length):
    b = a + length; sc = 0.0
    if any(s["role"] != "host" and overlap(a, b, s["t0"], s["t1"]) >= 0.9 * (s["t1"] - s["t0"]) for s in segs): sc += 3
    if any(overlap(a, b, x, y) >= 1.0 for x, y in (L.get("shows_s") or [])): sc += 3
    ev = [e for e in (L.get("sfx_events") or []) if a <= e["t_cue_s"] <= b]
    if any(e["kind"] in HEAVY for e in ev): sc += 2
    cov = sum(overlap(a, b, x, y) for x, y in (L.get("voice_active_s") or [])) / length
    if 0.3 <= cov <= 0.8: sc += 2
    pk = [e["peak_dbfs"] for e in ev if e.get("peak_dbfs") is not None]
    if pk: sc += (max(pk) + 30) / 10
    return sc


def pick_window(L, segs, length):
    dur = L["duration_s"]
    if dur <= length: return 0.0, dur
    best = max(range(0, int(dur - length) + 1), key=lambda a: (score(a, L, segs, length), -a))
    return float(best), float(best + length)


def write_ass(path, A, B, segs, title):
    hdr = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1920\nPlayResY: 1080\n\n[V4+ Styles]\n"
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, "
           "StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
           "Style: host,Noto Sans CJK TC,54,&H00F4F1EC,&H00FFFFFF,&H00201810,&H80000000,1,0,0,0,100,100,0,0,1,3,0,2,120,120,90,1\n"
           "Style: ai,Noto Sans CJK TC,50,&H00F2D96B,&H00FFFFFF,&H00301808,&H80000000,1,0,0,0,100,100,0,0,1,3,0,8,120,120,140,1\n"
           "Style: tag,Noto Sans CJK TC,30,&H80C8C0B8,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,2,0,1,0,0,7,60,60,50,1\n\n"
           "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    ev = [f"Dialogue: 0,{ts(0)},{ts(B - A)},tag,,0,0,0,,{title} 試聽樣本（{A:.1f}–{B:.1f} s）｜畫面為粗版，請專心聽人聲／配樂／音效比例"]
    for s in segs:
        if s["t1"] < A or s["t0"] > B: continue
        st = "host" if s["role"] == "host" else "ai"
        txt = ("我的 AI：" if st == "ai" else "") + s["text"]
        ev.append(f"Dialogue: 1,{ts(s['t0'] - A)},{ts(s['t1'] - A + 0.15)},{st},,0,0,0,,{txt}")
    path.write_text(hdr + "\n".join(ev) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video_dir"); ap.add_argument("--from", dest="a", type=float); ap.add_argument("--to", dest="b", type=float)
    ap.add_argument("--auto", action="store_true"); ap.add_argument("--len", type=float, default=30.0)
    ap.add_argument("--title", default=""); ap.add_argument("--mix", default="audio/mix/mix.wav")
    ap.add_argument("--timeline", default="audio/voice/segments-timeline.json"); ap.add_argument("--no-video", action="store_true")
    ap.add_argument("--name", help="輸出檔名主幹（預設 listen-sample-{N}s）")
    ap.add_argument("--out", help="輸出目錄（預設 {video-dir}/qa；相對路徑以影片目錄為基準）")
    ap.add_argument("--no-m4a", action="store_true", help="有 mp4 時不保留 m4a（中間檔移到 work/）")
    a = ap.parse_args()
    vd = Path(a.video_dir)
    mix = vd / a.mix
    if not mix.exists(): sys.exit(f"缺 {mix}（先跑 mix.py）")
    L = json.loads((mix.parent / "loudness.json").read_text(encoding="utf-8"))
    segs = load_timeline(vd / a.timeline)
    if a.a is not None:
        A, B = a.a, a.b if a.b is not None else a.a + a.len
    else:
        A, B = pick_window(L, segs, a.len)
    od = Path(a.out) if a.out and Path(a.out).is_absolute() else vd / (a.out or "qa")
    od.mkdir(parents=True, exist_ok=True)
    stem = a.name or f"listen-sample-{int(round(B - A))}s"
    m4a = od / f"{stem}.m4a"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{A:.3f}", "-t", f"{B - A:.3f}", "-i", str(mix),
                    "-af", "afade=t=in:d=0.3,afade=t=out:st=%.3f:d=0.5" % max(0, B - A - 0.5), "-c:a", "aac", "-b:a", "192k", str(m4a)], check=True)
    res = {"from": A, "to": B, "m4a": str(m4a), "score": round(score(A, L, segs, B - A), 2)}
    if not a.no_video:
        wd = vd / "work"; wd.mkdir(exist_ok=True)
        ass = wd / "listen-sample.ass"; write_ass(ass, A, B, segs, a.title or vd.resolve().name)
        mp4 = m4a.with_suffix(".mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x101418:s=1920x1080:r=30:d={B - A:.3f}",
                        "-i", str(m4a), "-vf", f"ass={ass}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
                        "-c:a", "copy", "-shortest", str(mp4)], check=True)
        res["mp4"] = str(mp4)
        if a.no_m4a:
            dst = wd / m4a.name; m4a.replace(dst); res["m4a"] = str(dst)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
