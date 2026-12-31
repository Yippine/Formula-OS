#!/usr/bin/env python3
"""sub_metrics — 字幕實測寬度（SingleLineLaw 量尺，261123）。

用片子實際渲染的字型量像素，不再用估寬：
  英文  IBM Plex Sans 500（v6-engine.css #sub）；無本機檔時從 Google Fonts 抓到 ~/.cache/aicore-fonts/
  中文  Noto Sans TC（本機以 Noto Sans CJK TC 同度量替代：人聲中文 700＋字距 0.06em；輔語言中文 500＋0.05em）
量不到字型時退回估寬 × 1.08（保守）並標 source=estimate。
SSOT：videos-contract/references/bilingual-layout-law.formula.md §三。
"""
from __future__ import annotations

import os
import re
import urllib.request
from pathlib import Path

LINE = {"16:9": (1240, 42), "9:16": (900, 46)}   # 字幕列可用寬 px、字級 px（中英同字級）
CACHE = Path(os.environ.get("AICORE_FONT_CACHE", Path.home() / ".cache" / "aicore-fonts"))
_PLEX_CSS = "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@500&display=swap"
_CJK_PATHS = {700: ["/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/mnt/c/Windows/Fonts/msjhbd.ttc"],
              500: ["/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc", "/mnt/c/Windows/Fonts/msjh.ttc"]}
_CJK = re.compile(r"[　-鿿＀-￯…—]")
_cache: dict = {}


def _pil():
    try:
        from PIL import ImageFont
        return ImageFont
    except Exception:
        return None


def _en_path() -> Path | None:
    for p in (os.environ.get("AICORE_SUB_FONT_EN"), str(CACHE / "IBMPlexSans-500.ttf")):
        if p and Path(p).is_file():
            return Path(p)
    try:
        css = urllib.request.urlopen(urllib.request.Request(_PLEX_CSS, headers={"User-Agent": "Mozilla/5.0 Chrome/120"}), timeout=15).read().decode()
        url = re.search(r"url\((https://[^)]+\.ttf)\)", css).group(1)
        CACHE.mkdir(parents=True, exist_ok=True)
        (CACHE / "IBMPlexSans-500.ttf").write_bytes(urllib.request.urlopen(url, timeout=30).read())
        return CACHE / "IBMPlexSans-500.ttf"
    except Exception:
        return None


def _font(kind: str, size: int):
    k = (kind, size)
    if k in _cache:
        return _cache[k]
    IF, f = _pil(), None
    if IF:
        try:
            if kind == "en":
                p = _en_path()
                f = IF.truetype(str(p), size) if p else None
            else:
                for p in _CJK_PATHS[700 if kind == "zh7" else 500]:
                    if not Path(p).is_file():
                        continue
                    for idx in range(6):
                        try:
                            g = IF.truetype(p, size, index=idx)
                        except Exception:
                            break
                        if "TC" in " ".join(g.getname()) or p.endswith("msjh.ttc") or p.endswith("msjhbd.ttc"):
                            f = g
                            break
                    if f:
                        break
        except Exception:
            f = None
    _cache[k] = f
    return f


def kind_of(text: str, primary: bool) -> str:
    """primary＝人聲語言那一行（字幕上方）。中文人聲＝700 粗、輔語言中文＝500。"""
    if _CJK.search(text):
        return "zh7" if primary else "zh5"
    return "en"


def _estimate(t: str, fs: float) -> float:
    w = 0.0
    for ch in t:
        w += 1.05 if _CJK.match(ch) else (0.62 if ch.isupper() else 0.28 if ch == " " else 0.3 if ch in ".,;:!?'\"()[]-/|" else 0.82 if ch in "mwMW" else 0.26 if ch in "iljtfI" else 0.55 if ch.isdigit() else 0.53)
    return w * fs * 1.08


def px(text: str, fs: float = 42, primary: bool = True) -> float:
    """實測單行像素寬；回傳 float。含中文字距（CSS letter-spacing）。"""
    return measure(text, fs, primary)[0]


def measure(text: str, fs: float = 42, primary: bool = True) -> tuple[float, str]:
    """(寬, source)；source＝pil／estimate。含中文的整行都用 Noto Sans TC（拉丁字母也用它的字形）並套字距到每個字元。"""
    if not text:
        return 0.0, "pil"
    kind = kind_of(text, primary)
    f = _font(kind, int(round(fs)))
    if f is None:
        return _estimate(text, fs), "estimate"
    ls = (0.06 if kind == "zh7" else 0.05) * fs if kind != "en" else 0.0
    return f.getlength(text) + len(text) * ls, "pil"


def font_source() -> str:
    return "pil" if (_font("en", 42) and _font("zh5", 42) and _font("zh7", 42)) else "estimate"
