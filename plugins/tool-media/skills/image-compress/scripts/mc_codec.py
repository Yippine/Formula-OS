"""mc_codec — media_compress 編碼端：JPEG 區段搬運、SSIM、圖片／影片壓縮與驗證、重載閘。"""
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from mc_common import *  # noqa: F401,F403
from mc_video_check import (color_tags, color_args, color_must_match, sample_only_policy, video_ssim_points,  # noqa: F401
                            chromium_playback_check, is_hdr)
from mc_common import Fail, Skip, locate_skill_file, IMG_RATIO_MAX, VID_RATIO_MAX  # noqa: F401

# ───────────────────────── JPEG 區段（metadata 搬運） ─────────────────────────
def jpeg_segments(data):
    """回傳 (segments[(marker,payload)], scan_start_offset, trailing_bytes)。只解析到 SOS。"""
    if data[:2] != b"\xff\xd8":
        raise Skip("非 JPEG")
    i, segs = 2, []
    n = len(data)
    while i + 4 <= n:
        if data[i] != 0xFF:
            raise Skip("JPEG 區段結構異常")
        m = data[i + 1]
        if m == 0xFF:
            i += 1
            continue
        if m == 0xDA:
            break
        ln = int.from_bytes(data[i + 2:i + 4], "big")
        segs.append((m, data[i + 4:i + 2 + ln]))
        i += 2 + ln
    else:
        raise Skip("JPEG 無 SOS")
    # 掃描資料到 EOI
    j = i
    end = None
    while j + 1 < n:
        if data[j] == 0xFF and data[j + 1] not in (0x00, 0xFF) and not (0xD0 <= data[j + 1] <= 0xD7):
            if data[j + 1] == 0xD9:
                end = j + 2
                break
            # 其他標記（多掃描 progressive 的 DHT／SOS 等）：跳過其區段
            ln = int.from_bytes(data[j + 2:j + 4], "big")
            j += 2 + ln
            continue
        j += 1
    trailing = n - end if end else 0
    return segs, end, trailing


def jpeg_meta(data):
    """抽出需保留的區段：exif／xmp／xmp_ext／icc（依序串接）／app13／com；及 MPF／trailing 旗標。"""
    segs, end, trailing = jpeg_segments(data)
    meta = {"exif": [], "xmp": [], "xmp_ext": [], "icc": [], "app13": [], "com": [], "mpf": False}
    for m, p in segs:
        if m == 0xE1 and p.startswith(b"Exif\x00\x00"):
            meta["exif"].append(p)
        elif m == 0xE1 and p.startswith(b"http://ns.adobe.com/xap/1.0/\x00"):
            meta["xmp"].append(p)
        elif m == 0xE1 and p.startswith(b"http://ns.adobe.com/xmp/extension/\x00"):
            meta["xmp_ext"].append(p)
        elif m == 0xE2 and p.startswith(b"ICC_PROFILE\x00"):
            meta["icc"].append(p)
        elif m == 0xE2 and p.startswith(b"MPF\x00"):
            meta["mpf"] = True
        elif m == 0xED:
            meta["app13"].append(p)
        elif m == 0xFE:
            meta["com"].append(p)
    meta["trailing"] = trailing
    return meta


def inject_jpeg_meta(new_bytes, meta):
    """新 JPEG 去除其 APP1／APP2-ICC／APP13／COM，插回原檔的（在 JFIF APP0 之後）。"""
    data = new_bytes
    segs, _, _ = jpeg_segments(data)
    # 找到 SOS 起點
    i = 2
    kept = []
    while True:
        m = data[i + 1]
        if m == 0xDA:
            break
        ln = int.from_bytes(data[i + 2:i + 4], "big")
        seg = data[i:i + 2 + ln]
        payload = data[i + 4:i + 2 + ln]
        drop = (m == 0xE1) or (m == 0xE2 and payload.startswith(b"ICC_PROFILE\x00")) or m in (0xED, 0xFE)
        if not drop:
            kept.append((m, seg))
        i += 2 + ln
    tail = data[i:]

    def mk(m, p):
        return b"\xff" + bytes([m]) + (len(p) + 2).to_bytes(2, "big") + p

    inject = b"".join(mk(0xE1, p) for p in meta["exif"] + meta["xmp"] + meta["xmp_ext"])
    inject += b"".join(mk(0xE2, p) for p in meta["icc"])
    inject += b"".join(mk(0xED, p) for p in meta["app13"]) + b"".join(mk(0xFE, p) for p in meta["com"])
    head = b"\xff\xd8"
    out = [head]
    placed = False
    for m, seg in kept:
        out.append(seg)
        if m == 0xE0 and not placed:
            out.append(inject)
            placed = True
    if not placed:
        out.insert(1, inject)
    out.append(tail)
    return b"".join(out)


# ───────────────────────── SSIM（luma，numpy） ─────────────────────────
def _box(a, k):
    import numpy as np
    c = np.zeros((a.shape[0] + 1, a.shape[1] + 1), dtype=np.float64)
    c[1:, 1:] = a.cumsum(0).cumsum(1)
    s = c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
    return s / (k * k)


def ssim_gray(x, y):
    import numpy as np
    x = x.astype(np.float64)
    y = y.astype(np.float64)
    h, w = x.shape
    k = min(7, h, w)
    if k < 2:
        return 1.0 if np.array_equal(x, y) else 0.0
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    mx, my = _box(x, k), _box(y, k)
    sxx = _box(x * x, k) - mx * mx
    syy = _box(y * y, k) - my * my
    sxy = _box(x * y, k) - mx * my
    s = ((2 * mx * my + c1) * (2 * sxy + c2)) / ((mx * mx + my * my + c1) * (sxx + syy + c2))
    return float(s.mean())


def image_ssim(a, b, max_edge=2048):
    """a、b：同尺寸 PIL Image；取 luma、必要時等比縮小後比。"""
    from PIL import Image
    if a.size != b.size:
        raise Fail(f"SSIM 尺寸不一致 {a.size} vs {b.size}")
    import numpy as np
    la, lb = a.convert("L"), b.convert("L")
    m = max(la.size)
    if m > max_edge:
        f = -(-m // max_edge)
        la, lb = la.reduce(f), lb.reduce(f)
    return ssim_gray(np.asarray(la), np.asarray(lb))


# ───────────────────────── 圖片壓縮 ─────────────────────────
def find_bin(*names):
    d = os.environ.get("MEDIA_COMPRESS_BIN_DIR")
    for n in names:
        if d and os.access(os.path.join(d, n), os.X_OK):
            return os.path.join(d, n)
        w = shutil.which(n)
        if w:
            return w
        for extra in (os.path.expanduser("~/.local/bin"), "/opt/mozjpeg/bin"):
            q = os.path.join(extra, n)
            if os.access(q, os.X_OK):
                return q
    return None


def target_dims(w, h, max_edge):
    if not max_edge or max(w, h) <= max_edge:
        return w, h
    f = max_edge / max(w, h)
    return max(1, round(w * f)), max(1, round(h * f))


def jpeg_encode(im, out, quality):
    """回傳 encoder 名稱。jpegli（cjpegli）→ mozjpeg → PIL libjpeg。"""
    from PIL import Image
    cj = find_bin("cjpegli")
    moz = None if cj else find_bin("mozcjpeg", "cjpeg-moz") or (os.access("/opt/mozjpeg/bin/cjpeg", os.X_OK) and "/opt/mozjpeg/bin/cjpeg") or None
    if cj or moz:
        ppm = out + ".in.ppm"
        im.save(ppm, "PPM")
        try:
            if cj:
                cmd = [cj, ppm, out, "-q", str(quality), "--progressive_level=2"]
                name = "jpegli"
            else:
                cmd = [moz, "-quality", str(quality), "-progressive", "-outfile", out, ppm]
                name = "mozjpeg"
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 0:
                return name
        finally:
            with contextlib.suppress(OSError):
                os.unlink(ppm)
    im.save(out, "JPEG", quality=quality, optimize=True, progressive=True)
    return "pil-libjpeg"


def compress_jpeg(src, out, a):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    data = Path(src).read_bytes()
    meta = jpeg_meta(data)
    if meta["mpf"] or meta["trailing"] > 0:
        raise Skip("含 MPF／尾端附加資料（Ultra HDR／動態照片），重壓會遺失，略過")
    im = Image.open(src)
    if im.mode not in ("RGB", "L"):
        raise Skip(f"JPEG 色彩模式 {im.mode} 不支援")
    im.load()
    w0, h0 = im.size
    w1, h1 = target_dims(w0, h0, a.max_edge)
    work = im if (w1, h1) == (w0, h0) else im.resize((w1, h1), Image.LANCZOS)
    enc = jpeg_encode(work, out, a.quality)
    nb = inject_jpeg_meta(Path(out).read_bytes(), meta)
    Path(out).write_bytes(nb)
    # 驗證
    chk = Image.open(out)
    chk.load()
    if chk.size != (w1, h1):
        raise Fail(f"尺寸不符：預期 {(w1, h1)} 實得 {chk.size}")
    nm = jpeg_meta(nb)
    for k in ("exif", "xmp", "xmp_ext", "icc", "app13", "com"):
        if nm[k] != meta[k]:
            raise Fail(f"metadata 未保留：{k}")
    e0, e1 = Image.open(src).getexif(), chk.getexif()
    for tag in (274, 306, 271, 272):  # Orientation／DateTime／Make／Model
        if e0.get(tag) != e1.get(tag):
            raise Fail(f"EXIF 欄位不符 tag={tag}")
    ex0, ex1 = e0.get_ifd(0x8769), e1.get_ifd(0x8769)
    for tag in (36867, 36868):  # DateTimeOriginal／Digitized
        if ex0.get(tag) != ex1.get(tag):
            raise Fail(f"EXIF 拍攝日期不符 tag={tag}")
    ref = work
    ss = image_ssim(ref, chk)
    if ss < a.ssim_img:
        raise Fail(f"SSIM {ss:.4f} < 門檻 {a.ssim_img}")
    return {"ssim": round(ss, 5), "dims0": [w0, h0], "dims1": [w1, h1],
            "params": {"codec": "jpeg", "encoder": enc, "quality": a.quality, "max_edge": a.max_edge}}


def png_pixels_equal(a, b):
    import numpy as np
    return np.array_equal(np.asarray(a.convert("RGBA")), np.asarray(b.convert("RGBA")))


def compress_png(src, out, a):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(src)
    if getattr(im, "n_frames", 1) > 1:
        raise Skip("APNG 動畫不處理")
    if im.mode not in ("1", "L", "LA", "P", "RGB", "RGBA"):
        raise Skip(f"PNG 模式 {im.mode} 不支援")
    im.load()
    w0, h0 = im.size
    w1, h1 = target_dims(w0, h0, a.max_edge)
    resized = (w1, h1) != (w0, h0)
    lossy = resized or a.lossy_png
    encoder = "pil-optimize"
    if not lossy:
        ox = find_bin("oxipng")
        done = False
        if ox:
            r = subprocess.run([ox, "-o", "3", "--strip", "safe", "--out", out, src], capture_output=True, text=True)
            done = r.returncode == 0 and os.path.exists(out)
            encoder = "oxipng"
        if not done:
            kw = {"optimize": True, "compress_level": 9}
            if im.info.get("icc_profile"):
                kw["icc_profile"] = im.info["icc_profile"]
            if "transparency" in im.info:
                kw["transparency"] = im.info["transparency"]
            if im.info.get("dpi"):
                kw["dpi"] = im.info["dpi"]
            from PIL.PngImagePlugin import PngInfo
            pi = PngInfo()
            for k, v in (getattr(im, "text", {}) or {}).items():
                pi.add_text(k, v)
            kw["pnginfo"] = pi
            im.save(out, "PNG", **kw)
            encoder = "pil-optimize"
    else:
        work = im
        if resized:
            work = im.convert("RGBA" if im.mode in ("P", "LA", "RGBA") else "RGB").resize((w1, h1), Image.LANCZOS)
        if a.lossy_png and find_bin("pngquant"):
            tmpin = out + ".in.png"
            work.convert("RGBA").save(tmpin, "PNG")
            try:
                r = subprocess.run([find_bin("pngquant"), "--quality", "70-95", "--force", "--output", out, tmpin], capture_output=True, text=True)
                if r.returncode != 0 or not os.path.exists(out):
                    raise Skip("pngquant 無法在品質範圍內壓縮")
                encoder = "pngquant"
            finally:
                with contextlib.suppress(OSError):
                    os.unlink(tmpin)
        else:
            kw = {"optimize": True, "compress_level": 9}
            if work.info.get("icc_profile"):
                kw["icc_profile"] = work.info["icc_profile"]
            work.save(out, "PNG", **kw)
            encoder = "pil-optimize-resized" if resized else "pil-optimize"
    chk = Image.open(out)
    chk.load()
    if chk.size != (w1, h1):
        raise Fail(f"尺寸不符：預期 {(w1, h1)} 實得 {chk.size}")
    if im.info.get("icc_profile") and not chk.info.get("icc_profile") and encoder != "pngquant":
        raise Fail("ICC 未保留")
    if not lossy:
        if not png_pixels_equal(im, chk):
            raise Fail("無損壓縮像素不一致")
        if (getattr(im, "text", {}) or {}) != (getattr(chk, "text", {}) or {}):
            raise Fail("PNG 文字區塊（metadata）未保留")
        ss = 1.0
    else:
        ref = im if not resized else im.convert("RGBA" if im.mode in ("P", "LA", "RGBA") else "RGB").resize((w1, h1), Image.LANCZOS)
        ss = image_ssim(ref, chk)
        if ss < a.ssim_img:
            raise Fail(f"SSIM {ss:.4f} < 門檻 {a.ssim_img}")
    return {"ssim": round(ss, 5), "dims0": [w0, h0], "dims1": [w1, h1],
            "params": {"codec": "png", "encoder": encoder, "lossless": not lossy, "max_edge": a.max_edge}}


# ───────────────────────── 影片 ─────────────────────────
def resgate_path():
    p = locate_skill_file("self-management-contract", "scripts/resgate.py")
    return str(p) if p else None


def run_gated(cmd, a, timeout=None, label=None):
    """ffmpeg 一律經 resgate（h32）；找不到 resgate 拒絕執行。帶 label（重編碼）時改走 workload.py run（重活掛牌＋輕載限速，內部仍經 resgate）。"""
    if label:
        wl = locate_skill_file("self-management-contract", "scripts/workload.py")
        if wl:
            full = [sys.executable, str(wl), "run", "--class", a.res_class, "--when", "any", "--label", label,
                    "--mem", a.res_mem, "--cpu", str(a.res_cpu), "--prio", "low", "--"] + cmd
            return subprocess.run(full, capture_output=True, text=True, errors="replace", timeout=timeout)
    rg = resgate_path()
    if not rg:
        raise Fail("找不到 resgate.py（self-management-contract），影片壓縮需資源閘，拒絕裸跑")
    full = [sys.executable, rg, "run", "--class", a.res_class, "--mem", a.res_mem, "--cpu", str(a.res_cpu),
            "--prio", "low", "--quiet", "--"] + cmd
    return subprocess.run(full, capture_output=True, text=True, errors="replace", timeout=timeout)


def ffprobe(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(p)],
                       capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        raise Fail(f"ffprobe 失敗：{r.stderr[-200:]}")
    return json.loads(r.stdout or "{}")


def vis_dims(vs):
    w, h = vs.get("width"), vs.get("height")
    rot = None
    for sd in vs.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = sd["rotation"]
    rot = rot if rot is not None else (vs.get("tags", {}) or {}).get("rotate")
    try:
        if rot is not None and int(float(rot)) % 180 != 0:
            w, h = h, w
    except (TypeError, ValueError):
        pass
    return w, h


def streams_of(pr):
    v = [s for s in pr["streams"] if s["codec_type"] == "video"]
    au = [s for s in pr["streams"] if s["codec_type"] == "audio"]
    su = [s for s in pr["streams"] if s["codec_type"] == "subtitle"]
    da = [s for s in pr["streams"] if s["codec_type"] not in ("video", "audio", "subtitle")]
    return v, au, su, da


def audio_args(ext, acodec):
    if acodec is None:
        return []
    if ext == ".webm":
        return ["-c:a", "copy"] if acodec in ("opus", "vorbis") else ["-c:a", "libopus", "-b:a", "128k"]
    if ext == ".mkv":
        return ["-c:a", "copy"]
    return ["-c:a", "copy"] if acodec in ("aac", "mp3", "ac3", "eac3", "alac", "opus") else ["-c:a", "aac", "-b:a", "160k"]


def compress_video(src, out, a):
    pr = ffprobe(src)
    v, au, su, da = streams_of(pr)
    if len(v) != 1 or (v[0].get("disposition", {}) or {}).get("attached_pic"):
        raise Skip("多視訊流或含封面圖流，略過")
    if da and not getattr(a, "sample_only_ok", False):  # 樣片模式才允許丟資料流（只供評估，不得用於正式換檔）
        raise Skip("含資料流（時間碼／遙測），重編碼會遺失，略過")
    vs = v[0]
    if vs.get("codec_name") == "av1":
        raise Skip("已是 AV1")
    dur0 = float(pr["format"].get("duration") or 0)
    br = int(pr["format"].get("bit_rate") or 0)
    px = (vs.get("width") or 0) * (vs.get("height") or 0)
    if br and px and br < 1_500_000 * px / (1920 * 1080) and not a.no_bitrate_skip:
        raise Skip(f"碼率已低（{br // 1000} kbps），不值得重壓")
    ext = os.path.splitext(src)[1].lower()
    sample_ok = getattr(a, "sample_only_ok", False)
    sample_only_policy(vs, ext, sample_ok)
    container = getattr(a, "container", None) or ext
    acodec = au[0]["codec_name"] if au else None
    tags0 = color_tags(vs)
    if a.fast:
        venc = ["-c:v", "av1_nvenc", "-preset", "p6", "-cq", str(a.crf), "-b:v", "0"]
        encname = "av1_nvenc"
    else:
        venc = ["-c:v", "libsvtav1", "-preset", str(a.preset), "-crf", str(a.crf), "-pix_fmt", "yuv420p10le",
                "-svtav1-params", f"lp={a.res_cpu}"]
        encname = "libsvtav1"
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-v", "error", "-i", str(src),
           "-map", "0:v:0", "-map", "0:a?", "-map", "0:s?", "-map_metadata", "0"] + venc + color_args(vs) + audio_args(container, acodec) + ["-c:s", "copy"]
    if container in (".mp4", ".mov", ".m4v"):
        cmd += ["-movflags", "+faststart"]
    cmd += ["-f", {".mp4": "mp4", ".m4v": "mp4", ".mov": "mp4", ".mkv": "matroska", ".webm": "webm"}[container], out]
    t0 = time.time()
    r = run_gated(cmd, a, label=getattr(a, "work_label", None) or "媒體壓縮")
    if r.returncode != 0 or not os.path.exists(out):
        raise Fail(f"ffmpeg 編碼失敗 rc={r.returncode}：{(r.stderr or '')[-300:]}")
    enc_s = round(time.time() - t0, 1)
    # 驗證：ffprobe
    p1 = ffprobe(out)
    v1, au1, su1, da1 = streams_of(p1)
    if (len(v1), len(au1), len(su1)) != (len(v), len(au), len(su)):
        raise Fail(f"串流數不符 {(len(v), len(au), len(su))} → {(len(v1), len(au1), len(su1))}")
    if v1[0].get("codec_name") != "av1":
        raise Fail("輸出非 AV1")
    dur1 = float(p1["format"].get("duration") or 0)
    if abs(dur1 - dur0) > 0.5:
        raise Fail(f"片長不符 {dur0:.2f} → {dur1:.2f}")
    if au and au1:
        d0, d1 = au[0].get("duration"), au1[0].get("duration")
        if d0 and d1 and abs(float(d0) - float(d1)) > 0.5:
            raise Fail("音訊片長不符")
        if au1[0]["codec_name"] != (au[0]["codec_name"] if "copy" in audio_args(container, acodec) else au1[0]["codec_name"]):
            raise Fail("音訊 codec 非預期")
    if vis_dims(v1[0]) != vis_dims(vs):
        raise Fail(f"解析度不符 {vis_dims(vs)} → {vis_dims(v1[0])}")
    tags1 = color_tags(v1[0])
    color_must_match(tags0, tags1)
    # 全片解碼
    r = run_gated(["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-xerror", "-i", out, "-f", "null", "-"], a)
    if r.returncode != 0 or (r.stderr or "").strip():
        raise Fail(f"全片解碼有錯：{(r.stderr or '')[-200:]}")
    ssims = video_ssim_points(src, out, dur0, a, run_gated)
    ss = min(ssims)
    if ss < a.ssim_vid:
        raise Fail(f"SSIM {ss:.4f} < 門檻 {a.ssim_vid}（取樣 {ssims}）")
    chrome = chromium_playback_check(out, shot=getattr(a, "chromium_shot", None))
    return {"chromium": chrome, "color": tags1, "ssim": round(ss, 5), "ssim_points": [round(x, 5) for x in ssims],
            "dims0": [vs.get("width"), vs.get("height")], "dims1": [v1[0].get("width"), v1[0].get("height")],
            "duration0": dur0, "duration1": dur1, "enc_seconds": enc_s,
            "params": {"codec": "av1", "encoder": encname, "crf": a.crf, "preset": a.preset if not a.fast else "p6", "fast": a.fast}}


# ───────────────────────── 重載閘 ─────────────────────────
def load_gate_ok():
    # WorkloadLaw（261130）：workload.py 為燈號正本；video_render.py 為舊名相容轉接（同一 main）
    vr = (locate_skill_file("self-management-contract", "scripts/workload.py")
          or locate_skill_file("videos-contract", "scripts/video_render.py"))
    if not vr:
        return False, "XPKG_MISSING self-management-contract/scripts/workload.py（core-foundation 未安裝），無法判定重載"
    r = subprocess.run([sys.executable, str(vr), "profile"], capture_output=True, text=True)
    m = re.search(r"^RW_MODE=(\S+)", r.stdout, re.M)
    mode = m.group(1).strip("'\"") if m else "unknown"
    return mode == "heavy", f"workload profile RW_MODE={mode}"
