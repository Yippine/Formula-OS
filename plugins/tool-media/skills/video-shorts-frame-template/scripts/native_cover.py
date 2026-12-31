#!/usr/bin/env python3
r"""native_cover — 直版（1080x1920）Shorts 封面＝本樣板＋推薦關鍵幀（R6）。

$$\text{Cover}=\text{模糊同格背景}\oplus\text{上招牌板}\oplus\underbrace{\text{清晰片窗 }1080{\times}760}_{\text{推薦關鍵幀 }cfg.cover.ts}\oplus\text{下資訊列}\to\le2MB\;jpg\to\texttt{.meta.json}$$
$$score(f)=rank(\sigma^2_{Lap})\cdot(1-rank(\Delta_{\pm0.25s}))\cdot clip(\tfrac{\bar L-12}{40},0,1)；\;\text{前後各 1 秒不取；候選間隔}\ge3s\text{ 取前 }N$$

  pick  --config cfg.json [--out-dir D] [--n 12]   # 候選秒數＋聯絡表 {out_name}.cover-cand.png（標秒數），供人挑格
  make  --config cfg.json [--out PATH]             # 依 cfg.cover {ts, focus[, override]} 出封面＋同名 .meta.json
  check FILE                                       # 封面閘：1080x1920、≤2MB、meta 在、ts 為推薦候選（或寫明 override）；
                                                   # 公式短片封面（formula_cover.py）改驗版位檢查與 sha256

cfg.cover：ts＝原片秒數（從 pick 候選挑：清晰、不晃、最關鍵一幕、避開片中字幕）；focus＝片窗中心在 1920 高中的 y
（預設 960）；override＝不在候選內仍要用時寫理由（meta 照記，閘放行但列 warnings）。
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageStat  # noqa: E402

W, H = 1080, 1920
WIN_H = 760                      # 中間清晰片窗高
COVER_SAFE_Y = (120, 1800)       # 封面不受播放器 UI 限制，整組仍以 y=960 置中
MAX_BYTES = 2_000_000            # YouTube 縮圖上限 2MB
SCAN_W, SCAN_H, SCAN_FPS = 270, 480, 4
EDGE_SKIP = 4                    # 前後各 4 格（1 秒）不取：淡入淡出
GAP_S = 3.0
TOP_N = 12
NEAR_S = 0.5                     # cfg.cover.ts 與候選差 ≤ 0.5 秒算「推薦關鍵幀」
KIND = "shorts-cover"
FORMULA_KIND = "shorts-formula-cover"   # formula_cover.py 產出（公式短片，R7）：不取單一關鍵幀，改驗版位與 sha256
LAP = ImageFilter.Kernel((3, 3), [0, -1, 0, -1, 4, -1, 0, -1, 0], scale=1, offset=128)


# ---------------------------------------------------------------------------
# 關鍵幀評分（純函式，可測）
# ---------------------------------------------------------------------------
def sharpness(im: Image.Image) -> float:
    g = im.convert("L").filter(LAP)
    return float(ImageStat.Stat(g.crop((1, 1, g.width - 1, g.height - 1))).var[0])


def motion(prev: Optional[Image.Image], cur: Image.Image, nxt: Optional[Image.Image]) -> float:
    if prev is None or nxt is None:
        return 1e9
    d = lambda a, b: ImageStat.Stat(ImageChops.difference(a, b)).mean[0]  # noqa: E731
    return (d(cur, prev) + d(nxt, cur)) / 2.0


def _rank(xs: Sequence[float]) -> List[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    for k, i in enumerate(order):
        r[i] = k / len(xs)
    return r


def score_frames(sharp: Sequence[float], mot: Sequence[float], luma: Sequence[float], edge: int = EDGE_SKIP) -> List[float]:
    """清晰度名次 ×（1－晃動名次）× 亮度係數；頭尾 edge 格歸零。"""
    n = len(sharp)
    rs, rm = _rank(sharp), _rank(mot)
    out = [rs[i] * (1 - rm[i]) * min(1.0, max(0.0, (luma[i] - 12) / 40.0)) for i in range(n)]
    for i in list(range(min(edge, n))) + list(range(max(0, n - edge), n)):
        out[i] = 0.0
    return out


def pick_top(scores: Sequence[float], fps: float = SCAN_FPS, n: int = TOP_N, gap_s: float = GAP_S) -> List[float]:
    """分數由高到低，間隔 ≥ gap_s 取前 n 名；回秒數（遞增）。分數 0 不取。"""
    pick: List[int] = []
    for i in sorted(range(len(scores)), key=lambda i: -scores[i]):
        if scores[i] <= 0:
            break
        if all(abs(i - j) >= gap_s * fps for j in pick):
            pick.append(i)
        if len(pick) == n:
            break
    return [round(i / fps, 2) for i in sorted(pick)]


def nearest(ts: float, cands: Sequence[float]) -> Optional[float]:
    return min(cands, key=lambda c: abs(c - ts)) if cands else None


# ---------------------------------------------------------------------------
# 取格
# ---------------------------------------------------------------------------
def scan(src: str, fps: int = SCAN_FPS) -> List[Image.Image]:
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", src, "-vf",
                                   f"fps={fps},scale={SCAN_W}:{SCAN_H},format=gray", "-f", "rawvideo", "-"])
    sz = SCAN_W * SCAN_H
    return [Image.frombytes("L", (SCAN_W, SCAN_H), raw[i:i + sz]) for i in range(0, len(raw) - sz + 1, sz)]


def candidates(src: str, n: int = TOP_N) -> List[float]:
    F = scan(src)
    sharp = [sharpness(f) for f in F]
    mot = [motion(F[i - 1] if i else None, F[i], F[i + 1] if i + 1 < len(F) else None) for i in range(len(F))]
    luma = [ImageStat.Stat(f).mean[0] for f in F]
    return pick_top(score_frames(sharp, mot, luma), n=n)


def grab(src: str, ts: float, vf: str) -> Image.Image:
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", f"{ts:.3f}", "-i", src, "-frames:v", "1",
                                   "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    return Image.frombytes("RGB", (W, H), raw)


def contact_sheet(src: str, ts_list: Sequence[float], out: Path) -> None:
    cols = 6
    rows = max(1, (len(ts_list) + cols - 1) // cols)
    sheet = Image.new("RGB", (SCAN_W * cols, SCAN_H * rows))
    font = ImageFont.load_default(24) if hasattr(ImageFont, "load_default") else None
    for k, t in enumerate(ts_list):
        png = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1",
                                       "-vf", f"scale={SCAN_W}:{SCAN_H}", "-f", "image2pipe", "-vcodec", "png", "-"])
        im = Image.open(io.BytesIO(png)).convert("RGB")
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 120, 34), fill=(0, 0, 0))
        d.text((6, 4), f"{t:.2f}s", fill=(255, 255, 0), font=font)
        sheet.paste(im, ((k % cols) * SCAN_W, (k // cols) * SCAN_H))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)


# ---------------------------------------------------------------------------
# 封面
# ---------------------------------------------------------------------------
def window_y0(focus: float, win_h: int = WIN_H) -> int:
    return int(max(0, min(H - win_h, int(focus - win_h / 2))))


def save_cover(im: Image.Image, out: Path) -> Path:
    """jpg q92；仍 > 2MB 依序降 q 至 80。png 指定時超過上限改存同名 .jpg。"""
    out.parent.mkdir(parents=True, exist_ok=True)
    rgb = im.convert("RGB")
    if out.suffix.lower() == ".png":
        rgb.save(out)
        if out.stat().st_size <= MAX_BYTES:
            return out
        out.unlink()
        out = out.with_suffix(".jpg")
    for q in (92, 88, 84, 80):
        rgb.save(out, quality=q)
        if out.stat().st_size <= MAX_BYTES:
            break
    return out


def meta_path(img: Path) -> Path:
    return img.with_name(img.name + ".meta.json")


def make(cfg_path: Path, out: Optional[Path] = None, cands: Optional[List[float]] = None) -> Dict:
    import native_card as NC
    from shorts_common import CX
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    cov = cfg.get("cover") or {}
    if cov.get("ts") is None:
        return {"ok": False, "error": "cfg.cover.ts 未填：先跑 pick 從候選挑格"}
    ts, focus = float(cov["ts"]), float(cov.get("focus", H / 2))
    spec, _ = NC.load_cfg(cfg_path, band=WIN_H, safe_y=COVER_SAFE_Y)
    cands = candidates(spec.src) if cands is None else cands
    near = nearest(ts, cands)
    recommended = near is not None and abs(near - ts) <= NEAR_S
    if not recommended and not cov.get("override"):
        return {"ok": False, "error": f"ts={ts} 不在推薦關鍵幀內（最近 {near}）；改挑候選，或於 cfg.cover.override 寫理由",
                "candidates": cands}

    class CoverAssets(NC.OverlayAssets):     # 中間帶不鋪深色玻璃（要露出片窗）
        def __init__(self, s):
            super().__init__(s)
            kw = ImageDraw.Draw(Image.new("RGBA", (8, 8))).textlength(s.kicker, font=self.f_kicker)
            self.kicker_l_x0, self.kicker_l_x1 = 198, max(230, int(CX - kw / 2.0 - 20))
            self.kicker_r_x0, self.kicker_r_x1 = 882, min(882 - 24, int(CX + kw / 2.0 + 20))

    A = CoverAssets(spec)
    L = spec.layout
    sharp = grab(spec.src, ts, f"scale={W}:{H}")
    bg = NC.grab_bg(spec.src, ts)
    y0 = window_y0(focus)
    bg.paste(sharp.crop((0, y0, W, y0 + WIN_H)), (0, L.vy))
    bg.alpha_composite(NC.render_card_overlay(A, 2.0))
    out = out or cfg_path.with_name(f"{spec.out_name}.cover.jpg")
    out = save_cover(bg, out)
    meta = {"kind": KIND, "w": W, "h": H, "bytes": out.stat().st_size, "ts": ts, "focus": focus, "win": [y0, y0 + WIN_H],
            "band": [L.vy, L.vy_end], "candidates": cands, "nearest": near, "recommended": recommended,
            "override": cov.get("override"), "src": spec.src, "config": str(cfg_path)}
    meta_path(out).write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"ok": True, "cover": str(out), "meta": str(meta_path(out)), "recommended": recommended,
            "review": "必目視：片窗主體清楚、無片中字幕、字卡可讀"}


def check(img: Path) -> Dict:
    """直版封面閘（video-publish 上傳前呼叫）。"""
    fails: List[str] = []
    warnings: List[str] = []
    mp = meta_path(img)
    if not img.is_file():
        return {"pass": False, "fails": [f"缺封面檔 {img}"], "warnings": []}
    if img.suffix.lower() not in (".jpg", ".jpeg", ".png"):
        fails.append(f"格式 {img.suffix} 非 jpg／png")
    if img.stat().st_size > MAX_BYTES:
        fails.append(f"檔案 {img.stat().st_size} bytes > 2MB")
    try:
        with Image.open(img) as im:
            if im.size != (W, H):
                fails.append(f"尺寸 {im.size[0]}x{im.size[1]} ≠ {W}x{H}（直版封面）")
    except OSError as e:
        fails.append(f"讀不到圖：{e}")
    if not mp.is_file():
        fails.append(f"無 {mp.name}：非 native_cover make／formula_cover 產出（一次性腳本封面不得上架）")
    else:
        m = json.loads(mp.read_text(encoding="utf-8"))
        if m.get("kind") == FORMULA_KIND:
            if "layout_fails" not in m:
                fails.append("meta 無 layout_fails：版位沒檢查過")
            fails += [f"版位：{b}" for b in m.get("layout_fails") or []]
            if m.get("lang") != "bi":
                fails.append(f"公式短片只收一張雙語封面（英文在上較大、中文在下），這張是 {m.get('lang')}")
            if m.get("sha256") != hashlib.sha256(img.read_bytes()).hexdigest():
                fails.append("圖檔與 meta.sha256 不符：出圖後被換過，請重跑 formula_cover.py")
            return {"pass": not fails, "fails": fails, "warnings": warnings}
        if m.get("kind") != KIND:
            fails.append(f"meta.kind={m.get('kind')!r} ≠ {KIND}")
        if not m.get("recommended"):
            if m.get("override"):
                warnings.append(f"ts={m.get('ts')} 非推薦關鍵幀，override：{m['override']}")
            else:
                fails.append(f"ts={m.get('ts')} 非推薦關鍵幀且無 override")
    return {"pass": not fails, "fails": fails, "warnings": warnings}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pick"); p.add_argument("--config", required=True); p.add_argument("--out-dir"); p.add_argument("--n", type=int, default=TOP_N)
    p = sub.add_parser("make"); p.add_argument("--config", required=True); p.add_argument("--out")
    p = sub.add_parser("check"); p.add_argument("file")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        r = check(Path(a.file).expanduser())
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r["pass"] else 2
    cfg_path = Path(a.config).expanduser()
    if a.cmd == "pick":
        import native_card as NC
        spec, _ = NC.load_cfg(cfg_path)
        ts = candidates(spec.src, a.n)
        out_dir = Path(a.out_dir).expanduser() if a.out_dir else cfg_path.parent
        sheet = out_dir / f"{spec.out_name}.cover-cand.png"
        contact_sheet(spec.src, ts, sheet)
        print(json.dumps({"candidates": ts, "contact": str(sheet),
                          "next": "目視挑一格（清晰、不晃、最關鍵一幕、無片中字幕）→ cfg.cover {ts, focus} → make"}, ensure_ascii=False))
        return 0 if ts else 1
    r = make(cfg_path, Path(a.out).expanduser() if a.out else None)
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
