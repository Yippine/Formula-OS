#!/usr/bin/env python3
"""vf_keyframes.py — 換場關鍵幀抽取＋去重（note-from-video LocalVideo D2 站；系統 python3＋numpy＋Pillow）。

Usage:
  vf_keyframes.py <video> <out_dir> [--probe probe.json] [--scene 0.30] [--floor 10] [--max-frames N]
                  [--width 1280] [--dedup 8] [--window 4]

借鑑（i07 clone＋scan，REPO.md 有行號證據）：
  - claude-real-video：ffmpeg 單趟 select＝gt(scene,S)＋保底間隔、showinfo 取真實 pts；雙通道去重
    （全域 16×16 簽章 ∪ 局部細節通道抓「只多一行字」）、滑動窗比對最近 4 張防 A-B-A
  - claude-video：首幀強制保留；幀預算均勻縮減（覆蓋全片，不是截斷前段）
優化（三者皆無）：
  - 去重前**遮掉字幕帶**（probe.json band，置中 60% 寬）：只換字幕不算換場，字幕已在逐字軌，不重複存圖
  - 去重比對**全部已保留幀**（crv 只比最近 4 張）：模板型影片的空白底圖、回放的同一張投影片只存一次
  - 檔名帶時間 t{mmss}.jpg（≥ 1 小時 t{hhmmss}），md 嵌圖可直接對回逐字軌時間碼
輸出：out_dir/t*.jpg＋out_dir/keyframes.json {"frames":[{"file","t"}],"candidates","kept","params"}；stdout 一行摘要。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile


def fmt_t(t, long_video):
    t = int(t)
    return f"t{t // 3600:02d}{t % 3600 // 60:02d}{t % 60:02d}" if long_video else f"t{t // 60:02d}{t % 60:02d}"


def extract(video, tmp, scene, floor, width):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=avg_frame_rate:format=duration", "-of", "json", video], capture_output=True, text=True)
    info = json.loads(r.stdout or "{}")
    num, _, den = (info.get("streams", [{}])[0].get("avg_frame_rate") or "25/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 25.0
    dur = float(info.get("format", {}).get("duration") or 0)
    n = max(1, round(fps * floor))
    sel = f"select='eq(n\\,0)+gt(scene\\,{scene})+not(mod(n\\,{n}))',showinfo,scale={width}:-2"
    p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "info", "-i", video, "-vf", sel, "-fps_mode", "vfr",
                        "-q:v", "3", os.path.join(tmp, "c%06d.jpg")], capture_output=True, text=True)
    pts = [float(m) for m in re.findall(r"showinfo.*?pts_time:([\d.]+)", p.stderr)]
    files = sorted(f for f in os.listdir(tmp) if f.startswith("c"))
    return dur, list(zip(files, pts))


def load(path, size, mask):
    import numpy as np
    from PIL import Image
    im = Image.open(path).convert("RGB")
    a = np.asarray(im.resize(size), dtype=np.int16)
    if mask:
        h, w = a.shape[:2]
        a = a.copy()
        a[int(mask[0] * h):int(mask[1] * h) + 1, int(0.2 * w):int(0.8 * w)] = 0
    return a


def changed(a, b, dedup):
    """雙通道：全域 16×16（變動格比例 > dedup%）∪ 局部 192×108 灰階（變動像素 > dedup/4 %，抓細字增減）。"""
    import numpy as np
    g = (np.abs(a["g"] - b["g"]).max(axis=2) > 25).mean() * 100
    loc = (np.abs(a["l"] - b["l"]) > 80).mean() * 100
    return g > dedup or loc > dedup / 4, round(g, 1), round(loc, 2)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("out_dir")
    ap.add_argument("--probe")
    ap.add_argument("--scene", type=float, default=0.30)
    ap.add_argument("--floor", type=float, default=10.0, help="保底：每 N 秒至少一張候選（再經去重）")
    ap.add_argument("--max-frames", type=int, default=0, help="0＝依片長自動（每 8 秒 1 張，下限 10、上限 150）")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--dedup", type=float, default=8.0)
    ap.add_argument("--window", type=int, default=0, help="去重比對最近 N 張；0＝全部已保留幀（同一模板空畫面、回放的投影片只存一次）")
    a = ap.parse_args(argv)
    try:
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError as e:
        print(f"缺依賴：{e}（pip install numpy pillow）", file=sys.stderr)
        return 2
    mask = None
    if a.probe and os.path.exists(a.probe):
        pr = json.load(open(a.probe, encoding="utf-8"))
        band = pr.get("band")
        if band and band[1] - band[0] <= 0.3:   # 帶太寬（字卡型片）不遮，避免遮掉圖表本體
            mask = band
    os.makedirs(a.out_dir, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="vfkf-")
    try:
        dur, cands = extract(a.video, tmp, a.scene, a.floor, a.width)
        kept, recent = [], []
        for f, t in cands:
            p = os.path.join(tmp, f)
            sig = {"g": load(p, (16, 16), mask), "l": load(p, (192, 108), mask).mean(axis=2)}
            if sig["l"].std() < 6 and kept:   # 全黑／全白轉場幀
                continue
            if not recent or all(changed(sig, r, a.dedup)[0] for r in recent):
                kept.append((f, t))
                recent = recent + [sig]
                if a.window:
                    recent = recent[-a.window:]
        cap = a.max_frames or min(150, max(10, int(dur // 8)))
        if len(kept) > cap:   # 均勻縮減，首幀恆留
            step = (len(kept) - 1) / (cap - 1)
            kept = [kept[round(i * step)] for i in range(cap)]
        long_video = dur >= 3600
        frames, used = [], set()
        for f, t in kept:
            name = fmt_t(t, long_video)
            k = 1
            while name in used:
                k += 1
                name = f"{fmt_t(t, long_video)}-{k}"
            used.add(name)
            shutil.move(os.path.join(tmp, f), os.path.join(a.out_dir, name + ".jpg"))
            frames.append({"file": name + ".jpg", "t": round(t, 2)})
        meta = {"video": os.path.abspath(a.video), "duration": round(dur, 2), "candidates": len(cands),
                "kept": len(frames), "cap": cap, "params": {"scene": a.scene, "floor": a.floor, "dedup": a.dedup,
                "window": a.window, "mask": mask, "width": a.width}, "frames": frames}
        with open(os.path.join(a.out_dir, "keyframes.json"), "w", encoding="utf-8") as fh:
            json.dump(meta, fh, ensure_ascii=False, indent=1)
        print(f"keyframes candidates={len(cands)} kept={len(frames)} cap={cap} mask={mask}")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _resgate_main(fn, *a):
    """ResourceAdmissionLaw：重運算入口取全機資源租約（紅燈排隊、黃燈降併發；已在租約內則直通）。"""
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from resgate_client import lease
    with lease("ffmpeg", mem="2G", cpu=4):
        return fn(*a)


if __name__ == "__main__":
    sys.exit(_resgate_main(main, sys.argv[1:]))
