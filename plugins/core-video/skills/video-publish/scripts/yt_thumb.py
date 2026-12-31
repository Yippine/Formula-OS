#!/usr/bin/env python3
r"""yt_thumb — 缺 final 封面時從成片 HTML 合成頁截封面（261124 為 23 部補封面的做法收編為正本）。

$$t=\begin{cases}title_{首幕}.t0+DT & \text{首幕有 title 元件}\\ title_{末}.t0+DT & \text{否則（例：結語卡）}\end{cases},\;t\le scene.t1-0.3;\;DT=1.8$$
$$\text{Shot}=\text{playwright}(v\{N\}/comp/index.html)\to\_\_ready\to\_\_seek(t)\to\text{hide}(\#sub,.pn.card)\to1920\times1080\;png\to\text{ffmpeg}\;1280\times720\;jpg$$

已存在的 thumb 不覆蓋（--force 例外）；產完必目視：標題清楚、無字幕、非黑畫面（腳本只做亮度下限粗檢）。
用法：yt_thumb.py VD --version N [--out publish/archive/thumb.candidate.{lang}.v{N}.jpg] [--lang zh-TW] [--dt 1.8] [--force]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "videos-contract" / "scripts"))   # NamingLaw 唯一實作
import media_names as N  # noqa: E402

HIDE_CSS = ".pn.card,#sub,#sub1,#sub2,[data-fos-sub]{display:none!important}"
DT = 1.8


def load_spec(comp: Path) -> dict:
    t = (comp / "data" / "spec.js").read_text(encoding="utf-8")
    return json.loads(t[t.index("=") + 1:].strip().rstrip(";"))


def pick_time(spec: dict, dt: float = DT) -> float | None:
    """首幕 title 進場＋dt；首幕無 title → 最後一個 title 幕；全片無 title → None。"""
    hits = []
    for i, sc in enumerate(spec.get("scenes") or []):
        e = next((e for e in sc.get("el") or [] if e.get("w") == "title"), None)
        if e:
            hits.append((i, float(e["t0"]), float(sc["t1"])))
    if not hits:
        return None
    i, t0, t1 = hits[0] if hits[0][0] == 0 else hits[-1]
    return round(min(t0 + dt, t1 - 0.3), 3)


def shoot(comp: Path, t: float, png: Path) -> None:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--disable-gpu", "--allow-file-access-from-files"])
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.goto("file://" + str(comp / "index.html"))
        pg.wait_for_function("window.__ready===true", timeout=60000)
        pg.evaluate("t=>window.__seek(t)", t)
        pg.add_style_tag(content=HIDE_CSS)
        pg.wait_for_timeout(500)
        pg.evaluate("t=>window.__seek(t)", t)          # 再 seek 一次，確保隱藏後重繪
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(png))
        b.close()


def mean_luma(jpg: Path) -> float:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(jpg), "-vf", "scale=1:1,format=gray", "-f", "rawvideo", "-"],
                       capture_output=True, check=True)
    return r.stdout[0] if r.stdout else 0.0


def make(vd: Path, version: int, out: Path | None = None, dt: float = DT, force: bool = False, lang: str = "zh-TW") -> dict:
    """截圖只當候選（candidate，住 archive/）；上傳用的 final 須走 video-thumbnail make（含 meta／SpecGate）。"""
    pub = vd / "publish"
    out = out or N.thumb_path(pub, "candidate", lang, N.max_version(pub) + 1 if not N.thumbs(pub, "candidate", lang) else N.thumbs(pub, "candidate", lang)[-1][0]["v"], "jpg")
    if out.is_file() and not force:
        return {"thumb": str(out), "made": False, "reason": "exists"}
    comp = vd / f"v{version}" / "comp"
    if not (comp / "index.html").is_file():
        return {"thumb": None, "made": False, "reason": f"缺 {comp}/index.html"}
    t = pick_time(load_spec(comp), dt)
    if t is None:
        return {"thumb": None, "made": False, "reason": "spec 無 title 元件"}
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        png = Path(td) / "shot.png"
        shoot(comp, t, png)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(png), "-vf", "scale=1280:720", "-q:v", "3", str(out)], check=True)
    luma = mean_luma(out)
    return {"thumb": str(out), "made": True, "t": t, "luma": luma, "dark": luma < 16,
            "review": "必目視：標題清楚、無字幕、非黑畫面"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("vd"); ap.add_argument("--version", type=int, required=True)
    ap.add_argument("--out"); ap.add_argument("--lang", default="zh-TW"); ap.add_argument("--dt", type=float, default=DT); ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    r = make(Path(a.vd), a.version, Path(a.out) if a.out else None, a.dt, a.force, a.lang)
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r.get("thumb") and not r.get("dark") else 1


if __name__ == "__main__":
    sys.exit(main())
