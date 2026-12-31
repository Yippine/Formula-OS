"""QG5 technical gate on the rendered mp4 (evidence = product, not HTML).
usage: qa.py <video_dir> [--expect-lufs -14（預設，全片種）] [--threads N]  → qa/qa-report.json + qa/contact-film.jpg ; exit 1 on error
checks: ffprobe spec (#15) · blackdetect/freezedetect (#13) · HF check summary (console/overflow/contrast V6) ·
        frame-diff pause test (M14 approx) · cut-side motion (M9 approx) · loudness/true-peak (A1/A2) · contact sheet from film ·
        E4 drop 亮度／動量百分位（口白片禁全黑 drop；r4 S-4）·
        F1 body-no-face（faces.py；帳上有 identifiable_person 才跑，warn only，命中幀交 QG7 複查；已登記轉場時段排除）.
停格登記（holds）來源＝motion-log.holds ∪ scenes.json holds／scenes[].hold ∪ manifest.holds；三者皆無（輕觸／故事片 scenes 空）
→ 停格類發現降為 info 並提示登記，不再誤報。ResourceAdmissionLaw：ffmpeg 解碼前取全機租約；執行緒＝--threads ＞ RESGATE_THREADS。"""
import argparse, atexit, contextlib, json, math, pathlib, re, subprocess, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from fa_common import load_json, dump_json
from resgate_client import lease as _rg_lease, threads as _rg_threads
from qa_rules import registered_holds, in_transition, drop_check

ap = argparse.ArgumentParser(); ap.add_argument("video_dir"); ap.add_argument("--expect-lufs", type=float, default=None)
ap.add_argument("--threads", type=int, default=0, help="ffmpeg 解碼執行緒（0＝租約 RESGATE_THREADS，再無則 ffmpeg 自決）")
a = ap.parse_args()
vd = pathlib.Path(a.video_dir).resolve()
man = load_json(vd / "render.manifest.json", {}); mp4 = vd / man.get("out", "out/%s.mp4" % vd.name)
# 開頭先把舊報告標 stale（或本次失敗時不會誤讀上次結果）；成功時會被新報告覆寫
_old = vd / "qa/qa-report.json"
if _old.is_file():
    try:
        _o = json.loads(_old.read_text(encoding="utf-8")); _o["stale"] = True; _o["stale_note"] = "qa.py 重跑中／失敗，本檔為上一次結果，勿採信"
        _old.write_text(json.dumps(_o, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        _old.unlink()
if not mp4.is_file():
    print("QA_ERROR 找不到成片 %s（manifest.out＝%s）；run_v6 預覽留在 <工程>/out，請確認渲染完成且未被搬走" % (mp4, man.get("out")), file=sys.stderr); sys.exit(1)
# 開頭先把舊報告標 stale（本次失敗時下游不會誤讀上次結果）；成功時會被新報告覆寫
_old = vd / "qa/qa-report.json"
if _old.is_file():
    try:
        _o = json.loads(_old.read_text(encoding="utf-8")); _o["stale"] = True; _o["stale_note"] = "qa.py 重跑中／失敗，本檔為上一次結果，勿採信"
        _old.write_text(json.dumps(_o, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        _old.unlink()
if not mp4.is_file():
    print("QA_ERROR 找不到成片 %s（manifest.out＝%s）；run_v6 預覽留在 <工程>/out，確認渲染完成且未被搬走" % (mp4, man.get("out")), file=sys.stderr); sys.exit(1)
pm = load_json(vd / "comp/page.meta.json"); ml = load_json(vd / "comp/motion-log.json", {}) or {}
if not pm:  # livefx（實拍逐幀合成，無 HTML comp）：規格取 manifest.spec
    sp = man.get("spec") or {}; pm = {"w": sp["w"], "h": sp["h"], "fps": sp["fps"], "dur": sp["dur_s"]}
W, H, FPS, DUR = pm["w"], pm["h"], pm["fps"], pm["dur"]
F = []; add = lambda r, s, m, **e: F.append({"rule": r, "severity": s, "msg": m, **({"evidence": e} if e else {})})
_RG = contextlib.ExitStack(); atexit.register(_RG.close)
_RG.enter_context(_rg_lease("ffmpeg", mem="2G", cpu=4, key="qa-v2"))   # 261123：faces.py 改串流後峰值 13G→0.3G；換 key 讓舊 20.7G 校準樣本不再拖住准入
_T = a.threads or _rg_threads(0)
THR = ["-threads", str(_T)] if _T else []   # 輸入端選項（放 -i 前）：解碼執行緒


# --- spec
pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4)], capture_output=True, text=True, check=True).stdout)
v = next(s for s in pr["streams"] if s["codec_type"] == "video"); au = [s for s in pr["streams"] if s["codec_type"] == "audio"]
spec = {"codec": v["codec_name"], "pix_fmt": v["pix_fmt"], "w": v["width"], "h": v["height"], "fps": v["r_frame_rate"],
        "frames": int(v.get("nb_frames", 0)), "dur": float(pr["format"]["duration"]), "audio": bool(au)}
if (v["width"], v["height"]) != (W, H): add("#15", "error", "size %sx%s ≠ %sx%s" % (v["width"], v["height"], W, H))
if v["pix_fmt"] != "yuv420p" or v["codec_name"] != "h264": add("#15", "error", "codec/pix_fmt %s/%s" % (v["codec_name"], v["pix_fmt"]))
if abs(spec["dur"] - DUR) > 2 / FPS: add("#15", "warn", "duration %.3fs vs planned %.3fs" % (spec["dur"], DUR))
if not au: add("#15", "warn", "no audio stream")

# --- black / freeze
log = subprocess.run(["ffmpeg", "-nostats"] + THR + ["-i", str(mp4), "-vf", "blackdetect=d=0.5:pix_th=0.10,freezedetect=n=0.001:d=1.2", "-an", "-f", "null", "-"],
                     capture_output=True, text=True).stderr
blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)
freezes = re.findall(r"freeze_start: ([\d.]+)[\s\S]*?freeze_duration: ([\d.]+)", log)
holds, holds_known = registered_holds(ml, load_json(vd / "scenes.json", {}) or {}, man)
HOLD_SEV = "warn" if holds_known else "info"   # 無任何停格登記：可能是刻意停格的輕觸／故事片 → 降級提示，不誤報
if not holds_known:
    add("#13", "info", "無停格登記（motion-log／scenes.json／manifest 皆無 holds）；刻意停格請在 scenes.json 寫 holds:[{t0,t1,what}] 或 scenes[].hold=true")
for s, e in blacks:
    add("#13", "warn", "black segment %.2f–%.2fs" % (float(s), float(e)))
for s, d in freezes:
    s, d = float(s), float(d)
    if not any(h0 - 0.2 <= s and s + d <= h1 + 0.4 for h0, h1 in holds) and s + d < DUR - 0.3:
        add("#13", HOLD_SEV, "frozen %.2fs from %.2fs (not a registered hold)" % (d, s))

# --- frame diffs at 8 fps (gray 160px) → pause test (M14) and cut motion (M9)
sw = 160; sh = int(sw * H / W)
raw = subprocess.run(["ffmpeg", "-v", "error"] + THR + ["-i", str(mp4), "-vf", "fps=8,scale=%d:%d,format=gray" % (sw, sh), "-f", "rawvideo", "-"],
                     capture_output=True, check=True).stdout
fr = np.frombuffer(raw, np.uint8).reshape(-1, sh, sw).astype(np.int16)
diff = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))  # diff[i] between frame i and i+1 at t=(i+0.5)/8
still_secs = []
for sec in range(int(DUR)):
    seg = diff[sec * 8: sec * 8 + 8]
    if len(seg) and seg.max() < 0.15 and not any(h0 - 0.2 <= sec and sec + 1 <= h1 + 0.2 for h0, h1 in holds):
        still_secs.append(sec)
if len(still_secs) > max(1, DUR * 0.1):
    add("M14", HOLD_SEV, "%d seconds with no visible change outside registered holds" % len(still_secs), seconds=still_secs)
for tr in ml.get("transitions", []):
    i = int(tr["t"] * 8)
    pre, post = diff[max(0, i - 3):i], diff[i:i + 3]
    in_hold = any(h0 - 0.4 <= tr["t"] <= h1 + 0.4 for h0, h1 in holds)  # 刻意停留（M.hold）不算 seam 靜止
    if len(pre) and len(post) and (pre.mean() < 0.2 or post.mean() < 0.2) and not in_hold:
        add("M9", "warn", "cut %s→%s at %.2fs: one side is static (pre %.2f / post %.2f)" % (tr["from"], tr["to"], tr["t"], pre.mean(), post.mean()))
energy = [round(float(diff[s * 8:s * 8 + 8].mean()), 2) for s in range(int(math.ceil(DUR)))]

# --- E4 drop 畫面（261107 r4 QG7 S-4）：有口白的片，energy.json 的 E4 起 3 s 亮度／動量須在全片前 10%；
# 亮度落在全片後 25%（＝全黑底 drop，技術片 r4 171.7 s 實測 p3）→ error；未達前 10% → warn。
e4_rep = drop_check(fr, diff, load_json(vd / "design/energy.json", {}) or {}, voiced=(vd / "audio/voice").is_dir() or bool(
    (load_json(vd / "scenes.json", {}) or {}).get("speech_kind")))
for r in e4_rep:
    if r["luma_pct"] < 0.25:
        add("E4", "error", "E4 drop %.2f–%.2fs 畫面過暗：亮度 %.1f 位於全片第 %d 百分位（口白片禁全黑 drop；讓主視覺亮回來）" % (
            r["t0"], r["t1"], r["luma"], round(r["luma_pct"] * 100)))
    elif r["luma_pct"] < 0.9 or r["motion_pct"] < 0.9:
        add("E4", "warn", "E4 drop %.2f–%.2fs 亮度第 %d／動量第 %d 百分位（目標皆 ≥ 90）" % (
            r["t0"], r["t1"], round(r["luma_pct"] * 100), round(r["motion_pct"] * 100)))

# --- loudness
loud = {}
if au:
    el = subprocess.run(["ffmpeg", "-nostats"] + THR + ["-i", str(mp4), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r"I:\s+(-?[\d.]+) LUFS[\s\S]*?LRA:\s+([\d.]+) LU[\s\S]*?Peak:\s+(-?[\d.]+) dBFS", el.split("Summary:")[-1])
    if m:
        loud = {"I": float(m.group(1)), "LRA": float(m.group(2)), "TP": float(m.group(3))}
        tgt = a.expect_lufs if a.expect_lufs is not None else -14  # 製作聖經 v2：全片種 −14（有口白不再 −16）
        if abs(loud["I"] - tgt) > 1.0: add("A1", "error", "integrated %.1f LUFS vs target %.0f ±1" % (loud["I"], tgt))
        if loud["TP"] > -1.5: add("A2", "error", "true peak %.1f dBTP (≤ -1.5)" % loud["TP"])

# --- HF check summary (contrast/overflow/runtime)
hc = load_json(vd / "qa/hf-check.json", {}) or {}
hcs = {}
for k in ("lint", "runtime", "layout", "contrast", "motion"):
    if isinstance(hc.get(k), dict):
        hcs[k] = {"errors": hc[k].get("errorCount", 0), "warnings": hc[k].get("warningCount", 0)}
        for f in (hc[k].get("findings") or [])[:30]:
            if f.get("severity") == "error":
                msg = f.get("message") or f.get("code")
                if k == "layout" and "katex-mathml" in json.dumps(f):  # hidden MathML a11y tree — known false positive
                    continue
                _blk = k in ("runtime", "contrast")
                add("HF-" + k, "error" if _blk else "warn", str(msg)[:200] + ("" if _blk else "（hf-check 判 error，qa 僅 warn、不擋 QG5）"), at=f.get("time") or f.get("t"))

# --- F1 逐幀臉部律（261016 C2）：faces.py 走 rembg venv（cv2），失敗只記 warn 不擋閘
fc = {}
if any("identifiable_person" in (r.get("flags") or []) for r in (load_json(vd / "assets.ledger.json", {}) or {}).get("rows", [])):
    fr_ = subprocess.run([sys.executable, str(pathlib.Path(__file__).parent / "faces.py"), str(vd)], capture_output=True, text=True)
    fc = load_json(vd / "qa/faces.json", {}) or {}
    if fr_.returncode != 0:
        add("F1", "warn", "faces.py failed: %s" % (fr_.stderr.strip().splitlines() or ["?"])[-1][:200])
    trs = (ml.get("transitions") or []) + ((load_json(vd / "scenes.json", {}) or {}).get("transitions") or [])
    skipped = [f for f in fc.get("flagged", []) if in_transition(f["t"], [x for x in trs if "t" in x])]
    if skipped:
        add("F1", "info", "%d 幀落在已登記轉場時段（dip 等暗幀），不判無臉" % len(skipped), frames=[f["frame"] for f in skipped][:30])
    for f in fc.get("flagged", []):
        if f in skipped:
            continue
        add("F1", "warn", "person without visible face at frame %d (%.2fs) — QG7 must eyeball" % (f["frame"], f["t"]), sheet=fc.get("sheet"))

# --- contact sheet from the film itself (every ~DUR/16 s)
n = 16; step = DUR / n
cols = 4 if W >= H else 8
subprocess.run(["ffmpeg", "-v", "error", "-y"] + THR + ["-i", str(mp4), "-vf",
                "fps=1/%.4f,scale=%d:-1,tile=%dx%d" % (step, 480 if W >= H else 240, cols, math.ceil(n / cols)), "-frames:v", "1",
                str(vd / "qa/contact-film.jpg")], check=True)
errs = [f for f in F if f["severity"] == "error"]
rep = {"gate": "QG5", "pass": not errs, "spec": spec, "loudness": loud, "hf_check": hcs, "motion_energy_per_s": energy, "e4_drop": e4_rep,
       "faces": {k: fc.get(k) for k in ("stats", "sheet")} if fc else None, "blocking_rules": sorted({f["rule"] for f in errs}), "blocking_rules": sorted({f["rule"] for f in errs}), "findings": F, "contact": "qa/contact-film.jpg"}
dump_json(vd / "qa/qa-report.json", rep)
man.setdefault("gates", {})["QG5"] = "pass" if not errs else "fail"
man.setdefault("spec", {}).update({"lufs": loud.get("I"), "tp": loud.get("TP")})
dump_json(vd / "render.manifest.json", man)
print(json.dumps({"gate": "QG5", "pass": not errs, "spec": spec, "loudness": loud, "top": [f["rule"] + ": " + f["msg"] for f in F[:12]]}, ensure_ascii=False, indent=1))
sys.exit(0 if not errs else 1)
