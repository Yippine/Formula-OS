#!/usr/bin/env python3
"""V2 一鍵全片粗略預演（animatic）：定格依分鏡時長串成影片＋暫用音（i39，i25 V0–V3 的 V2；types.yaml previz_scale）。

用法：animatic.py <video-dir> [--stills DIR] [--audio PATH|none] [--res 640] [--fps 12] [--out PATH] [--no-label]
  幕表：scenes.json scenes[].dur_plan_s（優先）→ comp/motion-log.json scenes[t0,t1]（Compose 後的實際時長）
        → shots.json／design/shots.json shots[]（cinematic 鏡頭表；dur_plan_s 或 t1−t0）。
  定格：--stills（預設 qa/stills；render.py stills 產物 t{秒}.png）或 {scene_id}.png；
        依幕時間窗挑最接近 35% 時點的一張；整幕沒有定格 → 字卡（幕號＋intent／on_screen_text）。
  暫用音：--audio → audio/mix/mix.wav → beats.json 的 source → beats 拍音（click）→ 無聲。
  字幕：不出字幕（字卡只在缺定格時代替畫面）；要帶字幕版自己用 ffmpeg 疊 srt。
  產物：out/{slug}.animatic.mp4（預設）＋ qa/animatic.json（幕數、秒數、定格／字卡、音源）；
        秒數即 first-gate.md previz_actual 的 V2 值。
exit：0 成功／1 失敗／2 用法錯誤。
"""
import argparse, json, pathlib, re, shutil, subprocess, sys, tempfile, wave, struct, math

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("video_dir")
ap.add_argument("--stills")
ap.add_argument("--audio")
ap.add_argument("--res", type=int, default=640, help="輸出寬（px），高依 ratio")
ap.add_argument("--fps", type=int, default=12)
ap.add_argument("--out")
ap.add_argument("--no-label", action="store_true", help="不疊幕號／秒數角標")
a = ap.parse_args()

vd = pathlib.Path(a.video_dir).resolve()
if not vd.is_dir():
    print(f"找不到製作目錄：{vd}", file=sys.stderr); sys.exit(2)
if not shutil.which("ffmpeg"):
    print("缺 ffmpeg", file=sys.stderr); sys.exit(1)
from PIL import Image, ImageDraw, ImageFont  # noqa: E402


def jload(p):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


# ---- 幕表 ----
sj = jload(vd / "scenes.json") or {}
ratio = str(sj.get("ratio") or "16:9")
scenes, t = [], 0.0
src = ""
for src, key in (("scenes.json", "scenes"), ("comp/motion-log.json", "scenes"), ("shots.json", "shots"), ("design/shots.json", "shots")):
    if src == "comp/motion-log.json":   # 合成後有實際時長 → 比鏡頭表的計畫時長準
        for s in (jload(vd / src) or {}).get("scenes") or []:
            scenes.append({"id": s["id"], "t0": float(s["t0"]), "t1": float(s["t1"]), "text": s.get("intent") or ""})
        if scenes:
            src = "motion-log.json"   # 報告欄沿用原本的值
            break
        continue
    for i, s in enumerate((jload(vd / src) or {}).get(key) or []):
        d = float(s.get("dur_plan_s") or 0)
        if d <= 0 and key == "shots":
            d = float(s.get("t1") or 0) - float(s.get("t0") or 0)
        if d <= 0:
            continue
        scenes.append({"id": s.get("id") or f"s{i+1:02d}", "t0": t, "t1": t + d,
                       "text": s.get("on_screen_text") or s.get("intent") or s.get("function") or ""})
        t += d
    if scenes:
        break
if not scenes:
    print("沒有幕表：scenes.json、shots.json 皆無時長，comp/motion-log.json 也無 scenes", file=sys.stderr); sys.exit(2)
total = scenes[-1]["t1"]

rw, rh = (int(x) for x in ratio.split(":")) if re.match(r"^\d+:\d+$", ratio) else (16, 9)
W = a.res - a.res % 2
H = int(round(W * rh / rw)); H -= H % 2

# ---- 定格 ----
sd = pathlib.Path(a.stills).resolve() if a.stills else vd / "qa/stills"
timed, named = [], {}
if sd.is_dir():
    for f in sorted(sd.glob("*.png")) + sorted(sd.glob("*.jpg")):
        m = re.match(r"^t(\d+(?:\.\d+)?)$", f.stem)
        if m:
            timed.append((float(m.group(1)), f))
        else:
            named[f.stem] = f


def pick(sc):
    if sc["id"] in named:
        return named[sc["id"]]
    inwin = [(tt, f) for tt, f in timed if sc["t0"] <= tt < sc["t1"]]
    if not inwin:
        return None
    target = sc["t0"] + 0.35 * (sc["t1"] - sc["t0"])
    return min(inwin, key=lambda x: abs(x[0] - target))[1]


FONT = None
for cand in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"):
    if pathlib.Path(cand).exists():
        FONT = cand; break
if not FONT:
    try:
        FONT = subprocess.run(["fc-match", "-f", "%{file}", "Noto Sans CJK TC"], capture_output=True, text=True).stdout.strip() or None
    except Exception:
        FONT = None


def font(sz):
    try:
        return ImageFont.truetype(FONT, sz) if FONT else ImageFont.load_default()
    except Exception:
        return ImageFont.load_default()


def fit(im):
    im = im.convert("RGB"); im.thumbnail((W, H))
    bg = Image.new("RGB", (W, H), (0, 0, 0)); bg.paste(im, ((W - im.width) // 2, (H - im.height) // 2))
    return bg


def card(sc, idx):
    im = Image.new("RGB", (W, H), (28, 30, 36)); dr = ImageDraw.Draw(im)
    f1, f2 = font(max(18, H // 9)), font(max(12, H // 20))
    dr.text((W * 0.06, H * 0.18), f"{idx+1:02d}  {sc['id']}", font=f1, fill=(240, 200, 90))
    txt = sc["text"] if isinstance(sc["text"], str) else "／".join(map(str, sc["text"]))
    line, lines, maxw = "", [], W * 0.88
    for ch in txt:
        if dr.textlength(line + ch, font=f2) > maxw:
            lines.append(line); line = ch
        else:
            line += ch
    lines.append(line)
    for j, ln in enumerate(lines[:6]):
        dr.text((W * 0.06, H * 0.42 + j * f2.size * 1.4), ln, font=f2, fill=(220, 220, 220))
    dr.text((W * 0.06, H * 0.88), "（無定格，字卡代替）", font=f2, fill=(140, 140, 140))
    return im


def label(im, sc, idx):
    dr = ImageDraw.Draw(im); f = font(max(11, H // 24))
    s = f"{idx+1:02d} {sc['id']}  {sc['t0']:.1f}–{sc['t1']:.1f}s"
    w = dr.textlength(s, font=f)
    dr.rectangle([6, 6, 14 + w, 10 + f.size * 1.3], fill=(0, 0, 0))
    dr.text((10, 8), s, font=f, fill=(255, 255, 255))
    return im


tmp = pathlib.Path(tempfile.mkdtemp(prefix="animatic-"))
used = []
try:
    lst = []
    for i, sc in enumerate(scenes):
        f = pick(sc)
        im = fit(Image.open(f)) if f else card(sc, i)
        if not a.no_label:
            im = label(im, sc, i)
        p = tmp / f"f{i:03d}.png"; im.save(p)
        dur = round(sc["t1"] - sc["t0"], 3)
        lst.append(f"file '{p}'\nduration {dur}\n")
        used.append({"id": sc["id"], "dur_s": dur, "still": str(f.relative_to(vd)) if f and f.is_relative_to(vd) else (str(f) if f else None)})
    lst.append(f"file '{tmp / f'f{len(scenes)-1:03d}.png'}'\n")  # concat demuxer：末幀需重列才吃到 duration
    (tmp / "list.txt").write_text("".join(lst), encoding="utf-8")

    # ---- 暫用音 ----
    aud, asrc = None, "none"
    if a.audio and a.audio != "none":
        aud, asrc = pathlib.Path(a.audio).resolve(), "--audio"
    elif a.audio != "none":
        bj = jload(vd / "audio/bed/beats.json") or jload(vd / "audio/beats.json") or {}
        cands = [(vd / "audio/mix/mix.wav", "mix")]
        if bj.get("source"):
            cands.append((vd / "audio" / bj["source"], "beats.source"))
        for p, tag in cands:
            if p.exists():
                aud, asrc = p, tag; break
        if not aud and bj.get("beats_s"):  # 拍音：44.1k mono，每拍 30ms 1kHz，強拍 1.6kHz
            sr, n = 44100, int(total * 44100)
            buf = bytearray(n * 2)
            down = {round(x, 2) for x in bj.get("downbeats_s") or []}
            for b in bj["beats_s"]:
                if b >= total:
                    break
                fq = 1600 if round(b, 2) in down else 1000
                for k in range(int(0.03 * sr)):
                    j = int(b * sr) + k
                    if j >= n:
                        break
                    v = int(9000 * math.sin(2 * math.pi * fq * k / sr) * (1 - k / (0.03 * sr)))
                    struct.pack_into("<h", buf, j * 2, v)
            aud = tmp / "click.wav"
            with wave.open(str(aud), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(bytes(buf))
            asrc = "beats-click"
        if aud and not aud.exists():
            aud, asrc = None, "none"

    out = pathlib.Path(a.out).resolve() if a.out else vd / "out" / f"{vd.name}.animatic.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt")]
    if aud:
        cmd += ["-i", str(aud)]
    cmd += ["-vf", f"fps={a.fps},format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "28"]
    if aud:
        cmd += ["-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "128k", "-af", f"apad,atrim=0:{total}"]
    cmd += ["-t", f"{total}", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-2000:], file=sys.stderr); sys.exit(1)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                           capture_output=True, text=True).stdout.strip() or 0)
rep = {"ok": True, "out": str(out), "scene_source": src, "scenes": len(scenes), "plan_s": round(total, 2),
       "actual_s": round(dur, 2), "stills": sum(1 for u in used if u["still"]), "cards": sum(1 for u in used if not u["still"]),
       "audio": asrc, "size": f"{W}x{H}@{a.fps}", "previz_actual_v2_s": round(dur, 1), "rows": used}
(vd / "qa").mkdir(exist_ok=True)
(vd / "qa/animatic.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in rep.items() if k != "rows"}, ensure_ascii=False))
