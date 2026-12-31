"""S10 render + QG4 stills for a FOS-SP comp.
usage:
  render.py stills <video_dir> <t1,t2,...|auto> [--cols 4]     → qa/stills/t*.png + qa/contact-stills.jpg（指定秒數且 ≤6 格＝小抽格 → qa/stills-part/ + qa/contact-stills.part.jpg，每格放大、不蓋全片總覽）
  render.py full   <video_dir> [--audio audio/mix/mix.wav] [--engine hf|playwright] [--workers N] [--slug S]
                                                                → out/<final_stem>.mp4（帳本有序號＝{yyMMdd}-{NNN}-{其餘}，否則 <slug>）+ render.manifest.json(engine＋audio/voice/subtitle) + qa/hf-check.json
  render.py full   <video_dir> --sample [--only s3,s4] [--film <全片目錄>] [--audio …]   # SampleFirstLaw 樣片：不受核可閘擋，但受 SampleForm 涵蓋閘（缺段 exit 6）；無 --only → work/<slug>.sample.mp4（不落 out/、manifest 寫 work/sample.manifest.json）
  render.py full   <video_dir> --only s3,s4 [--splice] [--audio …] [--post film]
  render.py full   <video_dir> --only s3,s4 --splice-from work/<slug>.only-s3-s4.mp4   # 既有完整段落檔直接回寫，免重渲
                                                                → work/<slug>.only-s3-s4.mp4；--splice 再把該段幀回寫進 out/<slug>.mp4（成功即刪段落檔）
                                                                  （有 work/<slug>.raw.mp4 則回寫 raw 後重跑 --post，顆粒連續）
Engine: HyperFrames (pinned, GSAP-free frame-source clock via adapt.py) → on failure falls back to Playwright
parallel capture (recorded in manifest.engine.fallback).
SampleFirstLaw（2026-12-17）：full 整支正式渲染（無 --sample、無 --only）前查 sample_verdict.check——使用者未核可樣片 → exit 6；
  舊片（製作目錄建立日 < 261217）、已有成片的重渲／換版、已排程／已公開者豁免（SSOT＝references/sample-gate.formula.md）。
  SampleForm（2026-12-20 i194）：full --sample 進場查 sample_verdict.coverage——樣片不是全片縮影（開場＋每段 1 鏡＋收尾）→ exit 6；
  越過只有使用者原話 sample_verdict.py partial；--only 不帶 --sample（單幕修補）不受影響。
ResourceAdmissionLaw：stills／full／--only／--splice-from 進重階段前經 resgate_client 取全機租約（排隊＋限額）；
workers 未指定時由租約依設備配給；ffmpeg 執行緒＝--threads ＞ RESGATE_THREADS（租約給）＞ ffmpeg 自決。"""
import argparse, atexit, contextlib, json, math, os, re, pathlib, shutil, subprocess, sys, time, concurrent.futures as cf
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from resgate_client import lease as _rg_lease, threads as _rg_threads
from fa_common import serve, open_page, load_json, dump_json, HF_BIN, hf_env, hf_version, pinned_version, gpu_mode, gpu_launch_kwargs

# AAC 封裝碼率：256k／192k 會讓真峰值從 −2.2 升到 −1.3 dBTP（QG5 A2 必擋），320k 實測 −2.0（r3 技術片 T6）
AAC_BITRATE = "320k"
ap = argparse.ArgumentParser()
ap.add_argument("mode", choices=["stills", "full"]); ap.add_argument("video_dir"); ap.add_argument("times", nargs="?", help="stills 用：逗號分隔的片內秒數（例 1.5,8,21.3）；省略或 auto＝每鏡兩格；指定秒數且不超過 6 格時另存 qa/contact-stills.part.jpg，不蓋全片總覽")
ap.add_argument("--audio"); ap.add_argument("--engine", default="hf", choices=["hf", "playwright"])
ap.add_argument("--workers", type=int, default=0); ap.add_argument("--slug"); ap.add_argument("--cols", type=int, default=4)
ap.add_argument("--crf", type=int, default=16)
ap.add_argument("--samples", type=int, default=1, help="動態模糊：每幀子幀數（>1 強制 Playwright；吸收 pdoom render.ts 多子幀平均）")
ap.add_argument("--shutter", type=float, default=0.5, help="快門（幀時長比例）；子幀均勻分佈於 [t, t+shutter/fps)")
ap.add_argument("--post", default="none", choices=["none", "film"], help="film＝ffmpeg 後製：亮部 bloom＋halation 暖暈＋底片顆粒＋暗角（整幀含 DOM 字；決定性）")
ap.add_argument("--tone", default="none", choices=["none", "filmic"], help="與 --post film 併用：filmic＝黑位抬升 3%%＋高光肩部壓到 94%%（i38 拆解：標竿片 luma p5≈0.035／p95≈0.63，我方 0／0.83＝死黑＋硬白）")
ap.add_argument("--gpu", default=None, choices=["auto", "on", "off"], help="Playwright 瀏覽器 GPU（i38）：auto＝探測到實體 GPU 就用（WSL2 經 Mesa d3d12，免 render 群組）；等同環境變數 FOS_GPU")
ap.add_argument("--encoder", default="auto", choices=["auto", "x264", "nvenc"], help="成片編碼：auto＝有 h264_nvenc 就用 NVENC（-cq 對應 --crf）；x264＝CPU libx264 slow")
ap.add_argument("--linear-blur", type=int, default=1, choices=[0, 1], help="子幀平均在線性光做（sRGB→linear→平均→sRGB，i36 #6）；0＝舊版 gamma 域平均（A/B 用）")
ap.add_argument("--only", help="逗號分隔 scene id：stills auto 只取這些幕；full 只渲染這些幕的時間段 → work/<slug>.only-<ids>.mp4（Playwright；中間檔不落 out/，免被 Drive 同步上傳）")
ap.add_argument("--splice", action="store_true", help="與 full --only 併用：把重渲段落回寫成片（幀精準替換，音軌沿用成片），manifest.engine.splices 記錄")
ap.add_argument("--post-crf", type=int, default=21, help="--post film 重編品質（顆粒每格不同，crf/cq 16 會到 ~16 Mbps；21 約 6–9 Mbps）")
ap.add_argument("--post-maxrate", default="12M", help="--post film 位元率上限")
ap.add_argument("--threads", type=int, default=0, help="ffmpeg 編碼執行緒（0＝租約 RESGATE_THREADS，再無則 ffmpeg 自決）")
ap.add_argument("--sample", action="store_true", help="SampleFirstLaw 樣片渲染：不受樣片閘擋；未給 --only＝全片寫 work/<slug>.sample.mp4，不落 out/、不寫 render.manifest.json")
ap.add_argument("--film", help="與 --sample 併用：樣片所屬全片製作目錄（SampleForm 涵蓋閘比對段落用；省略＝design/sample-form.json film ≻ {名}-sample 兄弟 ≻ 本目錄）")
ap.add_argument("--splice-from", help="與 full --only 併用：直接以既有完整段落檔回寫成片，免重渲（幀數須等於該段幀數）")
a = ap.parse_args()
if a.engine == "playwright":
    from fa_common import ensure_pw_env; ensure_pw_env(__file__)
if a.gpu:
    os.environ["FOS_GPU"] = a.gpu
GPU = gpu_mode()  # 'gpu'|'software'；全片所有 worker 同一後端（不同後端像素有微差）
vd = pathlib.Path(a.video_dir).resolve(); comp = vd / "comp"
if a.mode == "full":  # PublishedFreezeLaw：已在 YouTube 公開的片不重渲（exit 78，無越過旗標；進任何前置前先判）
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "videos-contract" / "scripts"))
    try:
        import publish_freeze as _pf
    except ImportError:
        _pf = None
    if _pf and _pf.guard(str(vd) if "resources" in vd.parts else (a.slug or vd.name).split(".")[0], "重渲（render.py full）"):
        sys.exit(_pf.FROZEN_EXIT)


def resolve_audio(arg):
    """--audio 相對路徑先找製作目錄、再找 cwd；都沒有 → 渲染前 exit 2（261106 r2：從 repo 根照範例跑，HF 找不到音檔
    → 誤降級 Playwright 全片渲染 5,640 格後 mux 才再失敗）。"""
    if not arg:
        return None
    p = pathlib.Path(arg)
    for c in ([p] if p.is_absolute() else [vd / p, pathlib.Path.cwd() / p]):
        if c.is_file():
            return c.resolve()
    print("ERROR: --audio 找不到 %s（已試 %s；相對路徑以製作目錄為準）" % (arg, vd / p if not p.is_absolute() else p), file=sys.stderr)
    sys.exit(2)


AUDIO = resolve_audio(a.audio) if a.mode == "full" else None
pm = load_json(comp / "page.meta.json")
_META_CMD = "python3 %s %s" % (pathlib.Path(__file__).resolve().with_name("meta.py"), vd)
if not pm:
    sys.exit("META_MISSING: comp/page.meta.json 不存在 → 先跑：%s，再重跑 render.py %s" % (_META_CMD, a.mode))
if a.mode == "stills" and (comp / "index.html").exists() and (comp / "page.meta.json").stat().st_mtime < (comp / "index.html").stat().st_mtime:
    # StaleMetaLaw（與 lint.py 一致）：頁面改過但 meta 沒更新 → 抽格尺寸／片長可能是舊的
    sys.exit("STALE_META: comp/page.meta.json 比 comp/index.html 舊（改檔後 meta 未更新）→ 先跑：%s，再重跑 render.py stills" % _META_CMD)
W, H, FPS, DUR = pm["w"], pm["h"], pm["fps"], pm["dur"]
NF = int(round(DUR * FPS))
slug = a.slug or vd.name
try:  # SerialLaw（261120）：成片檔名帶發片帳本序號 {yyMMdd}-{NNN}-{其餘}；帳本無號／讀不到＝沿用 slug
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "videos-contract" / "scripts"))
    from video_paths import final_stem as _final_stem
    out_stem = _final_stem(slug)
except Exception:
    out_stem = slug
if a.mode == "full":  # FormulaReviewGate（261120 i129）：教學片 formula def list 未經使用者通過（或版本不符）→ 不渲染
    import cfg_gate as _cfg
    _r = _cfg.check(vd, slug)
    if not _r["ok"]:
        sys.exit("✖ CFG 擋渲染（%s v%s）：\n  - %s" % (_r["slug"], _r.get("target") or "?", "\n  - ".join(_r["reason"])))
if a.mode == "full" and not a.sample and not a.only:  # SampleFirstLaw（2026-12-17）：整支正式渲染前要有使用者核可的樣片紀錄
    import sample_verdict as _sv
    _sr = _sv.check(vd, slug)
    if not _sr["ok"]:
        print(_sv.block_message(_sr), file=sys.stderr)
        sys.exit(_sv.EXIT_BLOCK)
SAMPLE_FORM = None
if a.mode == "full" and a.sample:  # SampleForm（R1／R4，2026-12-20 i194）：樣片＝全片縮影，只挑部分段落 → exit 6（越過只有使用者原話 partial）
    import sample_verdict as _sv
    _cv = _sv.coverage(vd, only=a.only, film=a.film)
    if not _cv["ok"]:
        print(_sv.coverage_message(_cv), file=sys.stderr)
        sys.exit(_sv.EXIT_BLOCK)
    if _cv.get("warn"):
        print(_cv["warn"], file=sys.stderr)
    SAMPLE_FORM = {k: _cv.get(k) for k in ("state", "film_dir", "parts", "covered", "missing", "basis", "waiver", "only")}
_RG = contextlib.ExitStack(); atexit.register(_RG.close)


def gate(cls, **kw):
    """ResourceAdmissionLaw：重階段進場前取全機租約（已在租約內則直通）；行程結束自動釋放。"""
    return _RG.enter_context(_rg_lease(cls, **kw))


def _thr():
    t = a.threads or _rg_threads(0)
    return ["-threads", str(t)] if t else []


def _shooter(pg):
    """CDP captureScreenshot(optimizeForSpeed)：無損 PNG、較快的 zlib 等級；GPU 模式下讀回 ≈ Playwright screenshot 的 1/3 時間（i38 實測）"""
    import base64
    cdp = pg.context.new_cdp_session(pg)
    return lambda: base64.b64decode(cdp.send("Page.captureScreenshot", {"format": "png", "optimizeForSpeed": True})["data"])


_LUT = {}


def _lin(im):  # uint8 sRGB → float32 linear 0–1（查表，1080p 一張 <10 ms）
    np = __import__("numpy")
    if "l" not in _LUT:
        x = np.arange(256, dtype=np.float64) / 255.0
        _LUT["l"] = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4).astype(np.float32)
    return _LUT["l"][im]


def _srgb(x):  # float linear 0–1 → sRGB 0–255（16 位量化查表）
    np = __import__("numpy")
    if "s" not in _LUT:
        y = np.arange(65536, dtype=np.float64) / 65535.0
        _LUT["s"] = (np.where(y <= 0.0031308, y * 12.92, 1.055 * np.power(y, 1 / 2.4) - 0.055) * 255.0).astype(np.float32)
    return _LUT["s"][(np.clip(x, 0, 1) * 65535.0 + 0.5).astype(np.uint16)]


def capture(times, outdir, names=None):
    from playwright.sync_api import sync_playwright
    srv, base = serve(comp); outdir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b, pg, errors = open_page(p, base + "index.html", W, H, gpu=GPU)
        if errors:
            b.close(); srv.shutdown(); raise RuntimeError("; ".join(errors))
        shot = _shooter(pg)
        for i, t in enumerate(times):
            pg.evaluate("t => window.__seek(t)", t)
            (outdir / (names[i] if names else "t%06.2f.png" % t)).write_bytes(shot())
        b.close()
    srv.shutdown()


PART_MAX = 6   # 指定秒數且不超過這麼多格＝小抽格


def contact_sheet(files, dst, cols, W, H, cell=None):
    """grid of stills with timestamp labels + 9:16 safe-area guides (top 200 / bottom 350 / right 150 px)."""
    from PIL import Image, ImageDraw
    sw = cell or (480 if W >= H else 300); sh = int(sw * H / W); rows = math.ceil(len(files) / cols)
    sheet = Image.new("RGB", (cols * sw, rows * sh), (60, 60, 60)); k = sw / W
    for i, f in enumerate(files):
        im = Image.open(f).convert("RGB").resize((sw, sh)); d = ImageDraw.Draw(im)
        if H > W:
            d.rectangle([0, 200 * k, sw - 150 * k, sh - 350 * k], outline=(0, 255, 120), width=1)
        lab = f.stem[1:].replace("_LAND", "s LAND") if f.stem.endswith("_LAND") else f.stem[1:] + "s"
        d.rectangle([0, 0, 8 + 7 * len(lab), 22], fill=(160, 0, 0) if "LAND" in lab else (0, 0, 0)); d.text((5, 5), lab, fill=(255, 255, 255))
        sheet.paste(im, ((i % cols) * sw, (i // cols) * sh))
    dst.parent.mkdir(parents=True, exist_ok=True); sheet.save(dst, quality=88)


if a.mode == "stills":
    land = set()
    if not a.times or a.times == "auto":  # 2 stills per scene (35% / 80% of each scene)
        ml = load_json(comp / "motion-log.json")
        ts = []
        for s in ml["scenes"]:
            if a.only and s["id"] not in a.only.split(","):
                continue
            ts += [round(s["t0"] + (s["t1"] - s["t0"]) * f, 2) for f in (0.35, 0.8)]
            if s["t0"] > 0:  # LAND：切點後 0.1 s，渲染前就抓「落拍空白」（261106 i04 F9）
                land.add(round(s["t0"] + 0.1, 2)); ts.append(round(s["t0"] + 0.1, 2))
    else:
        ts = [float(x) for x in a.times.split(",")]
    ts = sorted(set(ts))
    part = bool(a.times and a.times != "auto" and len(ts) <= PART_MAX)   # 小抽格：只複查幾格，不蓋掉全片總覽與全片單張
    od = vd / ("qa/stills-part" if part else "qa/stills"); shutil.rmtree(od, ignore_errors=True)
    sheet = vd / ("qa/contact-stills.part.jpg" if part else "qa/contact-stills.jpg")
    gate("browser", mem="2G", cpu=2)
    capture(ts, od, ["t%06.2f%s.png" % (t, "_LAND" if t in land else "") for t in ts])
    files = sorted(od.glob("t*.png"))
    contact_sheet(files, sheet, min(a.cols, 3) if part else a.cols, W, H, cell=(640 if W >= H else 400) if part else None)
    print(json.dumps({"ok": True, "stills": [str(f) for f in files], "contact": str(sheet), "partial": part}, ensure_ascii=False))
    sys.exit(0)

# ---------------- full render ----------------
out_final = vd / ("work/%s.sample.mp4" % slug if a.sample else "out/%s.mp4" % out_stem); out_final.parent.mkdir(parents=True, exist_ok=True)
# AtomicOutputLaw（261128 斷電防護）：全程寫 <stem>.part.mp4，全部（含 film 後製）完成才改名成正式檔；斷電留下的只會是 .part，不會被當成片
out = out_final.with_name(out_final.stem + ".part.mp4")   # 起渲前才清舊檔（見下方 samples 判斷前；--only 回寫分支要用既有正式檔）
audio = AUDIO
eng = {"name": None, "version": None, "gpu_mode": "hardware" if GPU == "gpu" else "software", "fallback": {"used": False, "reason": None}, "wall_s": None, "workers": None}
t0 = time.time()


def hf_check():
    """adapt.py → `hyperframes check`（版面／對比／runtime）。檢查只讀 DOM、與誰渲染無關 → 兩條渲染路徑共用（D38.1）。"""
    hfdir = comp / ".hf"
    r = subprocess.run([sys.executable, str(pathlib.Path(__file__).parent / "adapt.py"), str(vd)] + (["--audio", str(audio)] if audio else []),
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("adapt failed: " + r.stderr[-800:])
    chk = subprocess.run([str(HF_BIN), "check", "--json"], cwd=hfdir, env=hf_env(), capture_output=True, text=True)
    try:
        (vd / "qa").mkdir(exist_ok=True)
        (vd / "qa/hf-check.json").write_text(chk.stdout if chk.stdout.strip().startswith("{") else json.dumps({"raw": chk.stdout[-20000:], "rc": chk.returncode}, ensure_ascii=False))
    except Exception:
        pass
    return hfdir


def render_hf():
    hfdir = hf_check()
    cmd = [str(HF_BIN), "render", "-o", str(out), "--crf", str(a.crf), "--workers", str(a.workers or LEASE.workers)]
    henv = hf_env()
    if GPU == "gpu":  # HF linux 硬體模式＝gl-egl；WSL2 需 Mesa d3d12＋/usr/lib/wsl/lib 才落到實體 GPU（否則 llvmpipe）
        cmd += ["--browser-gpu"]; henv.update(gpu_launch_kwargs("gpu")["env"])
    else:
        cmd += ["--no-browser-gpu"]
    if _venc()[1] == "h264_nvenc":
        cmd += ["--gpu"]
    r = subprocess.run(cmd, cwd=hfdir, env=henv, capture_output=True, text=True)
    log = (r.stdout + r.stderr)
    (vd / "qa/hf-render.log").write_text(log[-60000:])
    if r.returncode or not out.exists():
        raise RuntimeError("hyperframes render failed: " + log[-1200:])
    # HF renders "successfully" even when the page threw (e.g. DOM code that breaks once adapt.py wraps body in #root)
    pe = re.findall(r"\[Browser:PAGEERROR\][^\n\"]{0,200}", log)
    try:
        rt = json.loads((vd / "qa/hf-check.json").read_text()).get("runtime", {})
        rt_err = [f.get("message") for f in rt.get("findings", []) if f.get("severity") == "error"]
    except Exception:
        rt_err = []
    if pe or rt_err:
        out.unlink(missing_ok=True)
        raise RuntimeError("page error inside HF wrapper: %s" % (pe or rt_err)[:3])
    eng.update(name="hyperframes", version=hf_version())
    if audio:  # HF's assembler applies its own limiter (-1 dBTP, "Audio lowered by x dB") → re-mux the mastered mix untouched
        tmp = out.with_suffix(".remux.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", AAC_BITRATE, "-t", "%.3f" % DUR, "-movflags", "+faststart", str(tmp)], check=True)
        tmp.replace(out)
        m = re.search(r"Audio lowered by ([\d.]+) dB", log)
        eng["audio_mux"] = {"by": "fos-remux", "hf_limiter_bypassed_db": float(m.group(1)) if m else 0.0}
    eng["gpu_mode"] = "hardware" if (GPU == "gpu" or "hardware gpu" in log) else "software"
    eng["encoder"] = "h264_nvenc" if "--gpu" in cmd else "libx264"


def _chunk(args):
    idx, frames, tmp = args
    from playwright.sync_api import sync_playwright
    srv, base = serve(comp)
    with sync_playwright() as p:
        b, pg, errors = open_page(p, base + "index.html", W, H, gpu=GPU)
        if errors:
            raise RuntimeError("; ".join(errors))
        shot = _shooter(pg)
        for fi in frames:
            if a.samples <= 1:
                pg.evaluate("t => window.__seek(t)", fi / FPS)
                (tmp / ("%06d.png" % fi)).write_bytes(shot())
                continue
            import io, numpy as np
            from PIL import Image
            acc = None
            for k in range(a.samples):  # 子幀平均＝快門內連續拖影（非雙幀混合：每個子幀都是 t 的純函數）
                pg.evaluate("t => window.__seek(t)", (fi + a.shutter * k / a.samples) / FPS)
                im = np.asarray(Image.open(io.BytesIO(shot())).convert("RGB"))
                im = _lin(im) if a.linear_blur else im.astype(np.float32)  # 線性光平均：亮部拖尾不變暗（光是在線性空間相加）
                acc = im if acc is None else acc + im
            out_im = _srgb(acc / a.samples) if a.linear_blur else acc / a.samples
            Image.fromarray(np.clip(out_im + 0.5, 0, 255).astype(np.uint8)).save(tmp / ("%06d.png" % fi), compress_level=1)
        b.close()
    srv.shutdown()
    return idx


def _venc(crf=None, maxrate=None):
    """→ (ffmpeg 視訊編碼參數, 名稱)；NVENC 只換編碼器，畫面來源不變"""
    crf = a.crf if crf is None else crf
    cap = ["-maxrate", maxrate, "-bufsize", maxrate] if maxrate else []
    nv = a.encoder in ("auto", "nvenc") and "h264_nvenc" in subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    if a.encoder == "nvenc" and not nv:
        sys.exit("--encoder nvenc: ffmpeg 無 h264_nvenc")
    if nv:
        return ["-c:v", "h264_nvenc", "-preset", "p7", "-tune", "hq", "-rc", "vbr", "-cq", str(crf), "-b:v", "0"] + cap + ["-pix_fmt", "yuv420p"], "h264_nvenc"
    return ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf), "-preset", "slow"] + cap, "libx264"


def post_film(src, dst):
    """film 後製（bloom＋halation＋顆粒＋暗角）src→dst；決定性，可對 raw 重跑。"""
    fg = ("[0:v]format=gbrp,split=3[base][b1][b2];"  # blend 必須在 RGB 做（YUV 下 screen 會把色度推成紫）
          "[b1]curves=all='0/0 0.62/0 1/1',gblur=sigma=18[bl];"            # bloom：只取亮部
          "[b2]curves=all='0/0 0.75/0 1/1',gblur=sigma=46,colorchannelmixer=rr=1:gg=0.55:bb=0.25[ha];"  # halation：暖色寬暈
          "[base][bl]blend=all_mode=screen:all_opacity=0.4[x1];[x1][ha]blend=all_mode=screen:all_opacity=0.22[x2];"
          "[x2]noise=alls=7:allf=t+u,vignette=angle=0.55" + (",curves=all='0/0.03 0.25/0.26 0.75/0.73 1/0.94'" if a.tone == "filmic" else "") + ",format=yuv420p[v]")
    tmpv = pathlib.Path(dst).with_suffix(".post.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(src), "-filter_complex", fg, "-map", "[v]", "-map", "0:a?", "-c:a", "copy"]
                   + _venc(a.post_crf, a.post_maxrate)[0] + _thr() + ["-movflags", "+faststart", str(tmpv)], check=True)
    tmpv.replace(dst)
    return {"name": "film", "tone": a.tone, "encoder": _venc()[1], "crf": a.post_crf, "maxrate": a.post_maxrate,
            "bloom_sigma": 18, "halation_sigma": 46, "grain": 7, "vignette": 0.55}


def raw_path():
    return vd / "work" / ("%s%s.raw.mp4" % (slug, ".sample" if a.sample else ""))  # 未後製版：改後製參數／單幕回寫不必重渲染（261106 移出 out/）


def splice(base, seg, f0, f1, dst):
    """以幀號把 seg 換進 base 的 [f0, f1)；音軌沿用 base（混音不變）。"""
    fc = ("[0:v]trim=end_frame=%d,setpts=PTS-STARTPTS[a];[1:v]setpts=PTS-STARTPTS[b];"
          "[0:v]trim=start_frame=%d,setpts=PTS-STARTPTS[c];[a][b][c]concat=n=3:v=1:a=0[v]" % (f0, f1))
    tmpv = pathlib.Path(dst).with_suffix(".splice.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(base), "-i", str(seg), "-filter_complex", fc,
                    "-map", "[v]", "-map", "0:a?", "-c:a", "copy", "-r", str(FPS)] + _venc()[0] + _thr() + ["-movflags", "+faststart", str(tmpv)], check=True)
    tmpv.replace(dst)


def render_playwright():
    if eng["fallback"]["used"]:
        eng["check"] = "hyperframes (before fallback)" if (vd / "qa/hf-check.json").exists() else "skipped: engine fallback"
    elif hf_version() != pinned_version():
        eng["check"] = "skipped: engine not installed — run preflight.sh"
    else:
        try:
            hf_check(); eng["check"] = "hyperframes"
        except Exception as e:
            eng["check"] = "skipped: " + str(e)[:200]
    tmp = vd / "out/.frames"; shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
    n = a.workers or max(1, min(8, LEASE.workers))   # 租約依設備配給（舊：cpu_count//4，每支行程都以為整台歸自己）
    per = math.ceil(NF / n)
    jobs = [(i, list(range(i * per, min(NF, (i + 1) * per))), tmp) for i in range(n)]
    with cf.ProcessPoolExecutor(n) as ex:
        list(ex.map(_chunk, jobs))
    cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(tmp / "%06d.png")]
    if audio:
        cmd += ["-i", str(audio), "-c:a", "aac", "-b:a", AAC_BITRATE, "-shortest"]
    venc, eng["encoder"] = _venc()
    cmd += venc + _thr() + ["-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    shutil.rmtree(tmp)
    import importlib.metadata as im
    eng.update(name="playwright", version="playwright-python " + im.version("playwright"), workers=n)


# ---------------- 全機資源閘（ResourceAdmissionLaw） ----------------
if a.splice_from and not a.only:
    sys.exit("--splice-from 需搭配 --only（指定段落對應的幕）")
if a.splice_from:
    LEASE = gate("ffmpeg", mem="2G", cpu=4)
elif a.workers:
    LEASE = gate("render", mem="%dG" % (1 + a.workers), cpu=a.workers, key="render-w%d" % a.workers)
else:
    LEASE = gate("render")


def _nb_frames(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=nb_read_packets", "-of", "csv=p=0", str(f)], capture_output=True, text=True)
    return int(r.stdout.strip()) if r.stdout.strip().isdigit() else None


# ---------------- isolated scene render (--only) ----------------
if a.only:
    ml = load_json(comp / "motion-log.json"); ids = a.only.split(",")
    sc = [s for s in ml["scenes"] if s["id"] in ids]
    if not sc:
        sys.exit("--only: no such scene id %s" % ids)
    t0_, t1_ = min(s["t0"] for s in sc), max(s["t1"] for s in sc)
    f0, f1 = int(round(t0_ * FPS)), min(NF, int(round(t1_ * FPS)))
    fr = list(range(f0, f1))
    if a.splice_from:   # 既有完整段落檔：驗幀數後直接回寫（工具回饋 261107：免整段重渲）
        sp = pathlib.Path(a.splice_from)
        out = (sp if sp.is_absolute() or sp.is_file() else vd / sp).resolve()
        if not out.is_file():
            print("ERROR: --splice-from 找不到 %s" % a.splice_from, file=sys.stderr); sys.exit(2)
        nb = _nb_frames(out)
        if nb is not None and nb != len(fr):
            print("ERROR: --splice-from 段落 %d 幀 ≠ 幕 %s 的 %d 幀（f%d–f%d）" % (nb, ",".join(ids), len(fr), f0, f1), file=sys.stderr)
            sys.exit(2)
        a.splice = True
    else:
        out = vd / "work" / ("%s.only-%s.mp4" % (slug, "-".join(ids))); out.parent.mkdir(parents=True, exist_ok=True)
        tmp = vd / "work/.frames-only"; shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
        n = a.workers or max(1, min(4, LEASE.workers)); per = math.ceil(len(fr) / n)
        with cf.ProcessPoolExecutor(n) as ex:
            list(ex.map(_chunk, [(i, fr[i * per:(i + 1) * per], tmp) for i in range(n)]))
        cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-start_number", str(f0), "-i", str(tmp / "%06d.png")]
        if AUDIO:
            cmd += ["-ss", "%.3f" % (f0 / FPS), "-i", str(AUDIO), "-c:a", "aac", "-b:a", AAC_BITRATE, "-shortest"]
        subprocess.run(cmd + _venc()[0] + _thr() + [str(out)], check=True)
        shutil.rmtree(tmp)
    res = {"ok": True, "out": str(out), "t0": t0_, "t1": t1_, "frames": len(fr)}
    if a.splice:
        full = vd / "out" / ("%s.mp4" % out_stem)
        if not full.exists():
            sys.exit("--splice: 找不到成片 %s（先 full 全片渲染一次）" % full)
        raw = raw_path()
        legacy = vd / "out" / ("%s.raw.mp4" % slug)
        if not raw.exists() and legacy.exists():
            raw = legacy
        if a.post == "film" and raw.exists():
            splice(raw, out, f0, f1, raw); post = post_film(raw, full); via = "raw+post"
        elif a.post == "film":
            seg_post = out.with_suffix(".post-seg.mp4"); post_film(out, seg_post)
            splice(full, seg_post, f0, f1, full); seg_post.unlink(); post = None; via = "post-seg（無 raw，顆粒於接縫可能不連續）"
        else:
            splice(full, out, f0, f1, full); post = None; via = "direct"
        man = load_json(vd / "render.manifest.json", {})
        e = man.setdefault("engine", {})
        e.setdefault("splices", []).append({"ids": ids, "t0": t0_, "t1": t1_, "frames": [f0, f1], "via": via,
                                             "from": str(out) if a.splice_from else None,
                                             "at": time.strftime("%Y-%m-%dT%H:%M:%S")})
        if post:
            e["post"] = post
        dump_json(vd / "render.manifest.json", man)
        res.update(spliced_into=str(full), via=via)
        if not a.splice_from or (vd / "work") in out.parents:   # 外部提供的段落檔不刪
            out.unlink(missing_ok=True); res["out"] = None   # 回寫成功即刪段落檔（r3 技術片 T7：殘檔曾被 Drive 同步上傳）
    if a.sample:   # 段落樣片也留 manifest：approve 依此重算涵蓋
        sm = vd / "work" / "sample.manifest.json"; smd = load_json(sm, {})
        smd.update(out=str(pathlib.Path(res["out"]).relative_to(vd)) if res.get("out") else None, sample_form=SAMPLE_FORM)
        dump_json(sm, smd)
    print(json.dumps(res, ensure_ascii=False))
    sys.exit(0)

out.unlink(missing_ok=True); out_final.unlink(missing_ok=True)   # 確定走完整渲染才清（--only 分支已在上方結束）
if a.samples > 1:
    eng["motion_blur"] = {"samples": a.samples, "shutter": a.shutter, "linear_light": bool(a.linear_blur)}
    if a.engine == "hf":
        a.engine = "playwright"; eng["motion_blur"]["note"] = "HF 無子幀 API → Playwright（刻意，非降級）"
if a.engine == "hf":
    try:
        if hf_version() != pinned_version():
            raise RuntimeError("engine not installed or version drift (installed %s, pinned %s) — run preflight.sh" % (hf_version(), pinned_version()))
        render_hf()
    except Exception as e:
        eng["fallback"] = {"used": True, "reason": str(e)[:600]}
        render_playwright()
else:
    render_playwright()
if a.post == "film":  # 後製在成片上做：DOM 字也吃顆粒／bloom（頁內 WebGL 只能處理背景層）
    raw = raw_path(); raw.parent.mkdir(parents=True, exist_ok=True)
    out.replace(raw)  # 保留未後製版於 work/：改後製參數或 --only --splice 回寫不必重渲染
    eng["post"] = post_film(raw, out)
out.replace(out_final); out = out_final   # 完成才改名（AtomicOutputLaw）
eng["resgate"] = {"mode": LEASE.mode, "workers": LEASE.workers, "threads": LEASE.threads, "lease": getattr(LEASE, "source", None) or LEASE.id}
eng["wall_s"] = round(time.time() - t0, 1)
MAN = vd / ("work/sample.manifest.json" if a.sample else "render.manifest.json")   # 樣片不蓋正式成片的 manifest（揭露表只看正式成片）
man = load_json(MAN, {})
man["engine"] = eng
man.setdefault("spec", {}).update({"w": W, "h": H, "fps": FPS, "dur_s": DUR})
man["out"] = str(out.relative_to(vd))
man["seed"] = pm.get("seed")
if a.sample:
    man["sample_form"] = SAMPLE_FORM
from manifest_media import infer, merge  # 口白／字幕／音軌欄機械推導（261106 i06：揭露表不再寫「口白：無」）
merge(man, infer(vd, audio))
if audio:
    man["audio"] = infer(vd, audio).get("audio")
dump_json(MAN, man)
print(json.dumps({"ok": True, "out": str(out), "engine": eng}, ensure_ascii=False))
