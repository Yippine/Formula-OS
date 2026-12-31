#!/usr/bin/env python3
"""video-redact：錄屏／截圖機敏資訊偵測 → 自動馬賽克；遮不掉判「需重錄」。

用法：
  redact.py <file|dir>... [--out DIR] [--every 0.5] [--max-area 0.25] [--max-secret-boxes 8] [--extra a,b] [--dry-run]
  redact.py --text-layer <dir|file>...      # 文字層掃描（comp／字幕／腳本原始檔），只報不改
輸入：影片（mp4／mov／mkv／webm）或圖片（png／jpg／webp）；目錄取其中媒體檔。
產物：{stem}.redacted.{ext}（命中才產）＋ {stem}.redact.json（類別、時間、框；值一律遮成前 3 字＋****）。
exit：0 乾淨或已全數遮好（verdict=clean|masked）／2 需重錄或文字層有命中（verdict=redo|text-hit）／1 錯誤。

偵測：RapidOCR PP-OCRv5（設定同 note-from-pdf ocr_engines；venv＋模型＝~/.cache/ai-core/ocr/{venv,models}，缺則跑 note-from-pdf 的 ocr_setup.sh）。
影片每 --every 秒抽一幀；與上一次 OCR 幀相同（逐像素比，容許壓縮雜訊）才沿用結果；每個框套用到 ±--every 秒（保守覆蓋）。
"""
import argparse, json, os, pathlib, re, subprocess, sys

HERE = pathlib.Path(__file__).resolve()

# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


_OCR_SETUP = next((str(d / "scripts/ocr_setup.sh") for d in _xpkg_dirs("note-from-pdf", HERE.parents[3])   # note-from-pdf 屬 tool-note 包
                   if (d / "scripts/ocr_setup.sh").is_file()), "<note-from-pdf>/scripts/ocr_setup.sh（XPKG_MISSING：/formula-os-deploy）")
OCR_PY = pathlib.Path(os.environ.get("AI_CORE_CACHE_DIR") or pathlib.Path.home() / ".cache/ai-core") / "ocr/venv/bin/python"
try:
    import numpy as np, cv2  # noqa: F401
except ImportError:
    if OCR_PY.exists() and not os.environ.get("_REDACT_REEXEC"):
        os.environ["_REDACT_REEXEC"] = "1"
        os.execv(str(OCR_PY), [str(OCR_PY), str(HERE)] + sys.argv[1:])
    if "--text-layer" not in sys.argv:
        sys.exit("缺 OCR 環境：bash " + _OCR_SETUP)
    np = cv2 = None

VID_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
TEXT_EXT = {".html", ".htm", ".js", ".mjs", ".css", ".json", ".md", ".srt", ".vtt", ".txt", ".py", ".yaml", ".yml", ".env"}

# (類別, regex, 遮法)：secret＝從命中起遮到行尾；span＝只遮命中段（左右各補 1 字寬）
RULES = [
    ("api_key", r"\b(sk|pk|rk)-[A-Za-z0-9_\-]{12,}", "secret"),
    ("api_key", r"\bAKIA[0-9A-Z]{12,}", "secret"),
    ("api_key", r"\bAIza[0-9A-Za-z_\-]{20,}", "secret"),
    ("token", r"\b(ghp|gho|ghs|ghu|github_pat|glpat|hf|xox[abprs])[-_][A-Za-z0-9_\-]{10,}", "secret"),
    ("token", r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{6,}", "secret"),
    ("password", r"(?i)(api[_\- ]?key|secret|token|passw(or)?d|pwd|client[_\- ]?secret|acme_key_\w*|密碼|金鑰)(?:\\?[\x22\x27])?\s*[:=：]\s*\S+", "secret"),
    ("env", r"^\s*(export\s+)?[A-Z][A-Z0-9_]{2,}\s*=\s*\S{4,}", "secret"),
    # 長隨機字串（≥32）：再經 _random_like 過濾（大小寫＋數字皆有、底線 ≤2、非純 hex），避開 URL、識別字與雜湊
    ("long_secret", r"(?<![/\w+\-])[A-Za-z0-9+_\-]{32,}(?![/\w])", "secret"),
    ("email", r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", "span"),
    ("user_path", r"(/home/|/Users/|[A-Za-z]:\\Users\\|\\\\wsl[^\\]*\\[^\\]+\\home\\)([^/\\\s]+)", "user"),
    ("phone", r"\b09\d{2}[- ]?\d{3}[- ]?\d{3}\b", "span"),
]
SECRET_CATS = {"api_key", "token", "password", "env", "long_secret"}


def mask_val(s):
    s = s.strip()
    return (s[:3] + "****") if len(s) > 3 else "****"


def _random_like(s):
    return (any(c.isdigit() for c in s) and any(c.islower() for c in s) and any(c.isupper() for c in s)
            and s.count("_") <= 2 and not re.fullmatch(r"[0-9a-fA-F]+", s))


def find_hits(text, extra=()):
    """回 [(cat, start, end, mode)]；extra＝使用者／本機額外字面（帳號、公司內部名）。"""
    out = []
    for cat, pat, mode in RULES:
        for m in re.finditer(pat, text):
            if cat == "long_secret" and not _random_like(m.group()):
                continue
            if mode == "user":
                out.append((cat, m.start(2), m.end(2), "span"))
            else:
                out.append((cat, m.start(), m.end(), mode))
    for w in extra:
        if w:
            for m in re.finditer(re.escape(w), text, flags=re.I):
                out.append(("extra", m.start(), m.end(), "span"))
    return out


# ---------------------------------------------------------------- 文字層
def _is_env(f):
    return f.name.startswith(".env") or f.suffix.lower() == ".env"


def text_files(p):
    """目錄 → 可掃的文字檔；排除目錄只看掃描根以下的相對路徑（掃描根自己在 vendor 內仍要掃）。"""
    if not p.is_dir():
        return [p]
    return [f for f in p.rglob("*") if f.is_file() and (f.suffix.lower() in TEXT_EXT or _is_env(f))
            and not f.name.endswith(".min.js")
            and not ({"node_modules", ".git", "vendor", ".hf"} & set(f.relative_to(p).parts))]


def text_layer(paths, extra):
    rows, unread = [], []
    paths = [pathlib.Path(p) for p in paths]
    missing = [str(p) for p in paths if not p.exists()]
    if missing:   # 沒掃到不可回 clean
        print("找不到：" + "、".join(missing), file=sys.stderr)
        return 1
    for p in paths:
        for f in text_files(p):
            try:
                lines = f.read_text(encoding="utf-8", errors="ignore").splitlines()
            except OSError:
                unread.append(str(f))
                continue
            for i, ln in enumerate(lines, 1):
                for cat, s, e, _ in find_hits(ln, extra):
                    if cat == "env" and not _is_env(f):  # 程式碼常數 X_Y = 1 非機敏；env 規則只看 .env*／*.env
                        continue
                    rows.append({"file": str(f), "line": i, "cat": cat, "value": mask_val(ln[s:e])})
    verdict = "text-hit" if rows else "error" if unread else "clean"
    print(json.dumps({"verdict": verdict, "hits": len(rows), "unread": unread, "rows": rows[:200]}, ensure_ascii=False, indent=1))
    return {"text-hit": 2, "error": 1, "clean": 0}[verdict]


# ---------------------------------------------------------------- OCR
_ENG = None


def ocr(img):
    """RapidOCR PP-OCRv5 server（設定同 note-from-pdf ocr_engines.RapidOCREngine；內嵌以免跨 plugin 相對 import）→ [((x0,y0,x1,y1), text, conf)]。"""
    global _ENG
    if _ENG is None:
        from rapidocr import RapidOCR, OCRVersion, ModelType
        root = OCR_PY.parents[2] / "models"; root.mkdir(parents=True, exist_ok=True)
        _ENG = RapidOCR(params={"Global.model_root_dir": str(root), "Global.max_side_len": 4000, "Global.log_level": "warning",
                                "Det.ocr_version": OCRVersion.PPOCRV5, "Det.model_type": ModelType.SERVER,
                                "Rec.ocr_version": OCRVersion.PPOCRV5, "Rec.model_type": ModelType.SERVER})
    r = _ENG(img)
    if not r.txts:
        return []
    return [((min(p[0] for p in bx), min(p[1] for p in bx), max(p[0] for p in bx), max(p[1] for p in bx)), t, float(sc))
            for bx, t, sc in zip(r.boxes.tolist(), r.txts, r.scores)]


def boxes_for(img, extra):
    """OCR 一幀 → [(cat, (x0,y0,x1,y1), masked_value)]。"""
    out = []
    for (x0, y0, x1, y1), txt, _conf in ocr(img):
        n = max(len(txt), 1); cw = (x1 - x0) / n
        for cat, s, e, mode in find_hits(txt, extra):
            a = x0 + cw * max(s - 1, 0)
            b = x1 if mode == "secret" else min(x1, x0 + cw * (e + 1))
            out.append((cat, (int(a) - 2, int(y0) - 3, int(b) + 2, int(y1) + 3), mask_val(txt[s:e])))
    return out


def mosaic(img, box, cat="", block=12):
    """金鑰／密碼類 → 實心色塊（馬賽克在短字串上可被還原）；email／路徑等 → 馬賽克。"""
    h, w = img.shape[:2]
    x0, y0, x1, y1 = max(0, box[0]), max(0, box[1]), min(w, box[2]), min(h, box[3])
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    roi = img[y0:y1, x0:x1]
    if cat in SECRET_CATS:
        img[y0:y1, x0:x1] = np.median(roi.reshape(-1, 3), axis=0).astype(np.uint8)
        return
    sm = cv2.resize(roi, (max(1, (x1 - x0) // block), max(1, (y1 - y0) // block)), interpolation=cv2.INTER_AREA)
    img[y0:y1, x0:x1] = cv2.resize(sm, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)


def area_ratio(boxes, w, h):
    m = np.zeros((h, w), np.uint8)
    for b in boxes:
        m[max(0, b[1]):min(h, b[3]), max(0, b[0]):min(w, b[2])] = 1
    return float(m.mean())


def judge(frames_hits, w, h, a):
    """frames_hits：[(t, [(cat, box, val)])] → (verdict, reasons)。"""
    reasons = []
    for t, hs in frames_hits:
        ar = area_ratio([b for _, b, _ in hs], w, h)
        ns = len({b[1] // 8 for c, b, _ in hs if c in SECRET_CATS})  # 依行計數（同一行多規則命中只算一次）
        if ar > a.max_area:
            reasons.append(f"{t:.1f}s 遮罩面積 {ar:.0%} > {a.max_area:.0%}（遮了就看不懂）")
        if ns > a.max_secret_boxes:
            reasons.append(f"{t:.1f}s 同畫面 {ns} 處金鑰／密碼類（疑似整份設定檔入鏡）")
    if reasons:
        return "redo", reasons[:10]
    return ("masked" if any(hs for _, hs in frames_hits) else "clean"), []


def do_image(p, outdir, a, extra, tag=None):
    img = cv2.imread(str(p))
    if img is None:
        raise RuntimeError(f"讀不到圖片：{p}")
    h, w = img.shape[:2]
    hs = boxes_for(img, extra)
    verdict, reasons = judge([(0.0, hs)], w, h, a)
    out = None
    if hs and not a.dry_run and verdict != "redo":
        for c, b, _ in hs:
            mosaic(img, b, c)
        out = outdir / f"{tag or p.stem}.redacted{p.suffix}"
        cv2.imwrite(str(out), img)
    return verdict, reasons, [{"t": 0.0, "cat": c, "box": b, "value": v} for c, b, v in hs], out, (w, h)


def _rotation(st):
    """旋轉標記（手機直拍）：新版在 side_data，舊版在 tags。"""
    vals = [d.get("rotation") for d in st.get("side_data_list") or []] + [(st.get("tags") or {}).get("rotate")]
    return next((int(float(v)) for v in vals if v not in (None, "")), 0)


def probe(p):
    """→ 顯示寬高（ffmpeg 解碼會自動轉正，90／270 度須對調）、fps、秒數。"""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate:stream_tags=rotate:stream_side_data=rotation:format=duration", "-of", "json", str(p)], capture_output=True, text=True, check=True)
    js = json.loads(r.stdout); st = js["streams"][0]
    num, den = (int(x) for x in st["r_frame_rate"].split("/"))
    w, h = int(st["width"]), int(st["height"])
    if _rotation(st) % 180:
        w, h = h, w
    return w, h, num / den, float(js["format"]["duration"])


def frames(p, w, h, fps=None):
    cmd = ["ffmpeg", "-v", "error", "-i", str(p)] + (["-vf", f"fps={fps}"] if fps else []) + ["-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    pr = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n, got = w * h * 3, 0
    while True:
        buf = pr.stdout.read(n)
        if len(buf) < n:
            break
        got += 1
        yield np.frombuffer(buf, np.uint8).reshape(h, w, 3).copy()
    if pr.wait() != 0 or not got or buf:   # 沒解出畫面或尾端不足一幀＝尺寸不符：沒掃到不可回 clean
        raise RuntimeError(f"影片解碼失敗（解出 {got} 幀），未完成掃描：{p}")


def same_frame(prev, cur):
    """逐像素比（色差 >16 的點不足 12 個＝只有壓縮雜訊）；整幀平均差會漏掉新打出的一行小字。"""
    d = np.maximum(prev, cur) - np.minimum(prev, cur)
    return int((d.max(axis=2) > 16).sum()) < 12


def do_video(p, outdir, a, extra, tag=None):
    w, h, fps, dur = probe(p)
    samples, prev, prev_hits = [], None, []
    for k, fr in enumerate(frames(p, w, h, fps=1 / a.every)):
        t = k * a.every
        if prev is not None and same_frame(prev, fr):
            hs = prev_hits
        else:
            hs = boxes_for(fr, extra); prev, prev_hits = fr, hs
        samples.append((t, hs))
    verdict, reasons = judge(samples, w, h, a)
    hits = [{"t": round(t, 2), "cat": c, "box": b, "value": v} for t, hs in samples for c, b, v in hs]
    out = None
    if hits and not a.dry_run and verdict != "redo":
        out = outdir / f"{tag or p.stem}.redacted.mp4"
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", f"{fps}",
                                "-i", "-", "-i", str(p), "-map", "0:v", "-map", "1:a?", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-crf", "18",
                                "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest", str(out)], stdin=subprocess.PIPE)
        win = a.every  # 每個取樣框覆蓋 ±every 秒
        for i, fr in enumerate(frames(p, w, h)):
            t = i / fps
            for st, hs in samples:
                if abs(st - t) <= win:
                    for c, b, _ in hs:
                        mosaic(fr, b, c)
            enc.stdin.write(fr.tobytes())
        enc.stdin.close(); enc.wait()
        if enc.returncode != 0:
            raise RuntimeError("ffmpeg 編碼失敗")
    return verdict, reasons, hits, out, (w, h)


def out_tag(p, outdir):
    """產物主檔名：預設 stem；該名的報告屬於另一個仍存在的輸入（a.png／a.jpg、異目錄同名）→ 改用完整檔名，再撞加序號。"""
    for tag in [p.stem, p.name] + [f"{p.name}-{i}" for i in range(2, 1000)]:
        try:
            owner = json.loads((outdir / f"{tag}.redact.json").read_text(encoding="utf-8")).get("input")
        except (OSError, ValueError, AttributeError):
            return tag
        if not owner or owner == str(p) or not pathlib.Path(owner).exists():
            return tag
    raise RuntimeError(f"同名產物過多：{p}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--out")
    ap.add_argument("--every", type=float, default=0.5)
    ap.add_argument("--max-area", type=float, default=0.25)
    ap.add_argument("--max-secret-boxes", type=int, default=8)
    ap.add_argument("--extra", default="", help="額外要遮的字面（逗號分隔，例：帳號、內部專案名）")
    ap.add_argument("--dry-run", action="store_true", help="只偵測不產馬賽克檔")
    ap.add_argument("--text-layer", action="store_true")
    a = ap.parse_args()
    extra = [x.strip() for x in a.extra.split(",") if x.strip()]
    if a.text_layer:
        return text_layer(a.inputs, extra)
    files = []
    for x in a.inputs:
        p = pathlib.Path(x).resolve()
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in VID_EXT | IMG_EXT and ".redacted" not in f.stem)
        elif p.exists():
            files.append(p)
        else:
            print(f"找不到：{p}", file=sys.stderr); return 1
    if not files:
        print("沒有可掃的影片或圖片：" + "、".join(a.inputs), file=sys.stderr); return 1
    worst, summary = "clean", []
    rank = {"clean": 0, "masked": 1, "redo": 2}
    for p in files:
        outdir = pathlib.Path(a.out).resolve() if a.out else p.parent
        outdir.mkdir(parents=True, exist_ok=True)
        tag = out_tag(p, outdir)
        fn = do_video if p.suffix.lower() in VID_EXT else do_image
        verdict, reasons, hits, out, (w, h) = fn(p, outdir, a, extra, tag)
        cats = sorted({x["cat"] for x in hits})
        rep = {"input": str(p), "verdict": verdict, "size": f"{w}x{h}", "every_s": a.every if fn is do_video else None,
               "hits": len(hits), "categories": cats, "output": str(out) if out else None, "redo_reasons": reasons,
               "note": "OCR 抽幀偵測：短於取樣間隔一閃而過的字可能漏；成片仍需人眼掃一次" if fn is do_video else None,
               "rows": hits[:300]}
        (outdir / f"{tag}.redact.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        summary.append({k: rep[k] for k in ("input", "verdict", "hits", "categories", "output", "redo_reasons")})
        worst = max(worst, verdict, key=rank.get)
    print(json.dumps({"verdict": worst, "files": summary}, ensure_ascii=False, indent=1))
    return 2 if worst == "redo" else 0


def _resgate_main(fn, *a):
    """ResourceAdmissionLaw：重運算入口取全機資源租約（紅燈排隊、黃燈降併發；已在租約內則直通）。"""
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from resgate_client import lease
    with lease("ffmpeg", mem="2G", cpu=4):
        return fn(*a)


if __name__ == "__main__":
    sys.exit(_resgate_main(main))
