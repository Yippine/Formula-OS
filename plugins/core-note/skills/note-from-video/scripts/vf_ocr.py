#!/usr/bin/env python3
"""vf_ocr.py — 畫面文字 OCR（note-from-video LocalVideo D2 站；跑在 OCR venv：rapidocr＋numpy＋opencv）。

Usage:
  vf_ocr.py probe  <video> <out.json> [--samples 40]
      全片「分層均勻取樣」K 幀（不是只抽開頭 10–20 幀；i05 審計：會漏中段字幕）→ 偵測
      ① 浮水印／台標：同位置同文字出現 ≥ 50% 樣本 → 排除（不寫死任何頻道名）
      ② 燒錄字幕帶：下方 45% 區域、水平置中、≥ 30% 樣本有字且文字會變 → burned=true＋band [y0,y1]（0–1）
  vf_ocr.py subs   <video> <probe.json> <out.json> [--fps 1]
      只對字幕帶裁切條做逐秒 OCR（比整幀快數倍）→ 相鄰相似（≥ 0.85）合併成 [start,end] 段
  vf_ocr.py frames <probe.json> <out.json> <img>...
      對關鍵幀整張 OCR，回「字幕帶以外、非浮水印」的畫面文字（〔畫面〕來源）＋文字面積比（看圖分級用）
輸出皆 JSON；stdout 一行摘要。exit 0 ok｜2 用法／依賴｜1 內部。
"""
import argparse
import difflib
import json
import os
import subprocess
import sys

W, H = 1280, 720


def engine():
    try:
        from rapidocr import RapidOCR            # rapidocr ≥ 3（PP-OCRv5 mobile 預設；影片重速度不用 server）
        return RapidOCR(params={"Global.log_level": "warning"})
    except ImportError:
        from rapidocr_onnxruntime import RapidOCR   # 舊版套件名
        return RapidOCR()


def ocr_lines(eng, img, w=W, h=H, y_off=0.0, h_scale=1.0):
    """回 [{x0,y0,x1,y1（0–1，對整幀）, text, score}]。"""
    r = eng(img)
    if hasattr(r, "txts"):
        items = list(zip(r.boxes.tolist(), r.txts, r.scores)) if r.txts else []
    else:
        items = [(b, t, s) for b, t, s in (r[0] or [])]
    out = []
    for box, txt, sc in items:
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        out.append({"x0": round(min(xs) / w, 4), "x1": round(max(xs) / w, 4),
                    "y0": round(y_off + min(ys) / h * h_scale, 4), "y1": round(y_off + max(ys) / h * h_scale, 4),
                    "text": txt.strip(), "score": round(float(sc), 3)})
    return [l for l in out if l["text"]]


def duration(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def frames_iter(video, fps, crop=None):
    """ffmpeg 解碼 → (t, rgb ndarray)。crop=(y0,y1) 0–1 時只輸出該水平條。"""
    import numpy as np
    vf = f"fps={fps},scale={W}:{H}"
    hh = H
    if crop:
        y0, hh = int(crop[0] * H) // 2 * 2, max(2, int((crop[1] - crop[0]) * H) // 2 * 2)
        vf += f",crop={W}:{hh}:0:{y0}"
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", video, "-vf", vf, "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    i, n = 0, W * hh * 3
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        yield round(i / fps, 2), np.frombuffer(buf, np.uint8).reshape(hh, W, 3), hh
        i += 1
    p.wait()


def center(l):
    return (l["x0"] + l["x1"]) / 2, (l["y0"] + l["y1"]) / 2


def is_wm(l, wms):
    """同位置（中心差 < 0.06）且文字相同或為其片段（OCR 只讀到「青|知乎」之類）＝浮水印。"""
    cx, cy = center(l)
    for w in wms:
        if abs(cx - w["cx"]) < 0.08 and abs(cy - w["cy"]) < 0.06:
            if l["text"] == w["text"] or l["text"] in w["text"] or \
                    difflib.SequenceMatcher(None, l["text"], w["text"]).ratio() >= 0.5:
                return True
    return False


def in_band(l, band):
    cx, cy = center(l)
    return band and band[0] <= cy <= band[1] and abs(cx - 0.5) < 0.2


def subtitle_block(ls, wms, line_h=None):
    """字幕區塊：置中、畫面下 80%、由最下行往上串接（行距 < 0.04；全螢幕字卡首行常在 0.2–0.4，i11 實測）；line_h（probe 測得字幕行高中位數）給定時，
    行高不在 0.55–1.8 倍者排除（網頁截圖小字、標題大字不算字幕）。"""
    sub = [l for l in ls if not is_wm(l, wms) and center(l)[1] > 0.2 and abs(center(l)[0] - 0.5) < 0.15
           and (l["x1"] - l["x0"]) > 0.04
           and (not line_h or 0.55 * line_h <= l["y1"] - l["y0"] <= 1.8 * line_h)]
    sub.sort(key=lambda l: -l["y1"])
    block = sub[:1]
    for l in sub[1:]:
        if block[-1]["y0"] - l["y1"] < 0.04:
            block.append(l)
        else:
            break
    return block


def cmd_probe(a):
    dur = duration(a.video)
    if dur <= 0:
        print("無法讀取影片時長", file=sys.stderr)
        return 2
    k = max(8, min(a.samples, int(dur)))
    eng = engine()
    samples = [(t, ocr_lines(eng, img)) for t, img, _ in frames_iter(a.video, k / dur)]
    n = len(samples) or 1
    # ① 浮水印：(文字, 位置格) 出現率
    from collections import Counter
    cnt, pos = Counter(), {}
    for _, ls in samples:
        seen = set()
        for l in ls:
            cx, cy = center(l)
            key = (l["text"], round(cx * 20), round(cy * 20))
            if key not in seen:
                cnt[key] += 1
                seen.add(key)
                pos[key] = (cx, cy)
    wms = [{"text": k[0], "cx": round(pos[k][0], 3), "cy": round(pos[k][1], 3), "ratio": round(c / n, 2)}
           for k, c in cnt.items() if c / n >= 0.5]
    # ② 字幕帶：下方 45%、水平置中、非浮水印
    cand = []
    for t, ls in samples:
        block = subtitle_block(ls, wms)
        if block:
            cand.append((t, block))
    if cand:   # 字幕底線位置取眾數區：底行中心偏離中位數 > 0.06 的（全螢幕大字卡等）不參與定帶
        med = sorted(center(b[0])[1] for _, b in cand)[len(cand) // 2]
        core = [(t, b) for t, b in cand if abs(center(b[0])[1] - med) <= 0.06 and b[0]["y1"] - b[-1]["y0"] <= 0.25]
    else:
        core = []
    texts = {"".join(l["text"] for l in s) for _, s in cand}
    burned = len(cand) / n >= 0.3 and len(texts) >= max(3, len(cand) // 3)
    band = None
    if burned:
        ys0 = sorted(l["y0"] for _, s in (core or cand) for l in s)
        ys1 = sorted(l["y1"] for _, s in (core or cand) for l in s)
        lo, hi = ys0[int(len(ys0) * 0.1)], ys1[min(len(ys1) - 1, int(len(ys1) * 0.95))]
        pad = max(0.02, (hi - lo) * 0.15)
        band = [round(max(0.0, lo - pad), 3), round(min(1.0, hi + pad), 3)]
    hs = sorted(l["y1"] - l["y0"] for _, b in (core or cand) for l in b)
    line_h = round(hs[len(hs) // 2], 4) if hs else None
    out = {"video": os.path.abspath(a.video), "duration": round(dur, 2), "samples": n, "watermarks": wms,
           "line_h": line_h,
           "burned_subs": burned, "sub_ratio": round(len(cand) / n, 2), "band": band,
           "text_ratio": round(sum(1 for _, ls in samples if any(not is_wm(l, wms) for l in ls)) / n, 2)}
    dump(a.out, out)
    print(f"probe samples={n} burned={burned} band={band} watermarks={len(wms)}")
    return 0


def cmd_subs(a):
    pr = json.load(open(a.probe, encoding="utf-8"))
    if not pr.get("band"):
        dump(a.out, {"fps": a.fps, "segments": [], "note": "no burned subtitles"})
        print("subs skipped (no band)")
        return 0
    band = pr["band"]
    eng = engine()
    segs = []
    # 整幀 OCR，只取「置中、在畫面下 80%、由最下行往上串接」的文字區塊＝字幕／全螢幕字卡（皆為旁白原文）；
    # 不裁帶：i11 實測同一部片字幕位置會在 0.57–0.91 間變動（大字卡與底部字幕混用），固定帶會漏字
    for t, img, hh in frames_iter(a.video, a.fps):
        ls = subtitle_block(ocr_lines(eng, img), pr["watermarks"], pr.get("line_h"))
        ls.sort(key=lambda l: (round(l["y0"], 2), l["x0"]))
        text = "".join(l["text"] for l in ls)
        score = round(min((l["score"] for l in ls), default=0), 3)
        if segs and difflib.SequenceMatcher(None, segs[-1]["text"], text).ratio() >= 0.85:
            segs[-1]["end"] = round(t + 1 / a.fps, 2)
            if score > segs[-1]["score"] or len(text) > len(segs[-1]["text"]):
                segs[-1].update(text=text, score=score)
            continue
        segs.append({"start": t, "end": round(t + 1 / a.fps, 2), "text": text, "score": score})
    segs = [s for s in segs if s["text"]]
    dump(a.out, {"fps": a.fps, "band": band, "segments": segs})
    print(f"subs segs={len(segs)}")
    return 0


def cmd_frames(a):
    import numpy as np
    from PIL import Image
    pr = json.load(open(a.probe, encoding="utf-8"))
    eng = engine()
    res = {}
    for f in a.imgs:
        im = Image.open(f).convert("RGB")
        w, h = im.size
        ls = ocr_lines(eng, np.asarray(im), w=w, h=h)
        sub = subtitle_block(ls, pr.get("watermarks", []), pr.get("line_h")) if pr.get("burned_subs") else []
        keep = [l for l in ls if not is_wm(l, pr.get("watermarks", [])) and l not in sub]
        keep.sort(key=lambda l: (round(l["y0"], 2), l["x0"]))
        area = sum((l["x1"] - l["x0"]) * (l["y1"] - l["y0"]) for l in keep)
        res[os.path.basename(f)] = {"lines": keep, "subtitle": "".join(l["text"] for l in sorted(sub, key=lambda l: l["y0"])),
                                    # 遮罩用寬鬆版（不限行高）：同片字卡大字與底部小字幕混用時，行高門檻會漏掉小字幕
                                    "sub_boxes": [{k: l[k] for k in ("x0", "x1", "y0", "y1")}
                                                  for l in (subtitle_block(ls, pr.get("watermarks", []))
                                                            if pr.get("burned_subs") else [])], "n": len(keep), "area": round(area, 4),
                                    "low_conf": sum(1 for l in keep if l["score"] < 0.8)}
    dump(a.out, res)
    print(f"frames ocr={len(res)}")
    return 0


def dump(path, obj):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(path + ".tmp", path)


def main(argv):
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("probe")
    p.add_argument("video")
    p.add_argument("out")
    p.add_argument("--samples", type=int, default=40)
    p = sp.add_parser("subs")
    p.add_argument("video")
    p.add_argument("probe")
    p.add_argument("out")
    p.add_argument("--fps", type=float, default=1.0)
    p = sp.add_parser("frames")
    p.add_argument("probe")
    p.add_argument("out")
    p.add_argument("imgs", nargs="+")
    a = ap.parse_args(argv)
    try:
        return {"probe": cmd_probe, "subs": cmd_subs, "frames": cmd_frames}[a.cmd](a)
    except ImportError as e:
        print(f"缺依賴：{e}（先跑 vf_setup.sh 或 note-from-pdf ocr_setup.sh）", file=sys.stderr)
        return 2


def _resgate_main(fn, *a):
    """ResourceAdmissionLaw：重運算入口取全機資源租約（紅燈排隊、黃燈降併發；已在租約內則直通）。"""
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from resgate_client import lease
    with lease("generic", mem="2G", cpu=2):
        return fn(*a)


if __name__ == "__main__":
    sys.exit(_resgate_main(main, sys.argv[1:]))
