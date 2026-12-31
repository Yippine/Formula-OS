#!/usr/bin/env python3
r"""media_names — 影片發布檔命名律唯一實作（NamingLaw，261127 D1423.1；SSOT＝videos-contract/references/naming-law.formula.md）。

$$\text{Thumb}=\texttt{thumb.\{stage\}.\{lang\}.v\{N\}.\{jpg|png|json|meta.json\}},\;stage\in\{draft,candidate,final,readback\}；\;\text{Bg}=\texttt{thumb.bg.v\{N\}.png}$$
$$\text{Sub}=\texttt{\{slug\}.\{lang\}.v\{N\}.srt},\;lang\in\{zh\text{-}TW,zh\text{-}CN,en,\dots\}\cup\{bilingual\}；\;\text{publish/ 頂層}=\text{各語言現行 final}\;\cup\;\text{現行字幕}\;\cup\;\text{現行 bg}$$
$$\text{其餘}(\text{舊版},draft,candidate,readback,\text{未編號舊字幕})\to\texttt{publish/archive/}；\;\text{簡中版本號}=\text{來源繁中版本號}$$

用法（gate／plan 純讀；只有 migrate_naming.py --apply 會動檔）：
  media_names.py gate DIR      # DIR＝製作目錄或 vN 目錄；publish/ 有舊名或頂層多版 → exit 2，逐行印「舊名 → 應改為」
  media_names.py plan DIR      # 印遷移計畫 JSON（ops／edits／conflicts）
"""
from __future__ import annotations

import argparse
import filecmp
import json
import re
import shutil
import sys
from pathlib import Path

STAGES = ("draft", "candidate", "final", "readback")
LANG_ALIAS = {"zh-Hant": "zh-TW", "zh-hant": "zh-TW", "zh": "zh-TW", "zh-Hant-TW": "zh-TW", "zh-tw": "zh-TW",
              "zh-Hans": "zh-CN", "zh-hans": "zh-CN", "zh-cn": "zh-CN", "zh-SG": "zh-CN"}
LANG_PAT = r"[a-z]{2,3}(?:-[A-Z]{2})?"
THUMB_RE = re.compile(rf"^thumb\.(draft|candidate|final|readback)\.({LANG_PAT})\.v(\d+)\.(jpg|png|json|meta\.json)$")
BG_RE = re.compile(r"^thumb\.bg\.v(\d+)\.png$")
SUB_TAIL_RE = re.compile(rf"^\.({LANG_PAT}|bilingual)\.v(\d+)\.srt$")
ARCHIVE = "archive"
LAYOUTS_DIR = "archive/layouts"
EYES_FILE = "thumb.eyes.json"      # 封面目視清單（video-thumbnail）：不分語言版號，不是舊名


def norm_lang(lang: str | None) -> str | None:
    if not lang:
        return lang
    return LANG_ALIAS.get(lang, lang)


# ── 組名 ──────────────────────────────────────────────────────

def thumb_name(stage: str, lang: str, v: int, ext: str = "jpg") -> str:
    assert stage in STAGES, stage
    return f"thumb.{stage}.{norm_lang(lang)}.v{int(v)}.{ext}"


def bg_name(v: int) -> str:
    return f"thumb.bg.v{int(v)}.png"


def sub_name(slug: str, lang: str, v: int) -> str:
    return f"{slug}.{norm_lang(lang)}.v{int(v)}.srt"


def stage_dir(pub: Path, stage: str) -> Path:
    """final 住 publish/ 頂層；draft／candidate／readback 一律住 publish/archive/。"""
    return Path(pub) if stage == "final" else Path(pub) / ARCHIVE


def thumb_path(pub: Path, stage: str, lang: str, v: int, ext: str = "jpg") -> Path:
    return stage_dir(pub, stage) / thumb_name(stage, lang, v, ext)


# ── 解析 ──────────────────────────────────────────────────────

def parse_thumb(name: str) -> dict | None:
    m = THUMB_RE.match(name)
    if not m or norm_lang(m[2]) != m[2]:
        return None
    return {"stage": m[1], "lang": m[2], "v": int(m[3]), "ext": m[4]}


def parse_bg(name: str) -> int | None:
    m = BG_RE.match(name)
    return int(m[1]) if m else None


def parse_sub(name: str, slug: str) -> dict | None:
    if not name.startswith(slug + "."):
        return None
    m = SUB_TAIL_RE.match(name[len(slug):])
    if not m or (m[1] != "bilingual" and norm_lang(m[1]) != m[1]):
        return None
    return {"lang": m[1], "v": int(m[2])}


def is_thumb_file(name: str) -> bool:
    return name != EYES_FILE and (name.startswith("thumb.") or name.startswith("thumb-"))


def _files(d: Path) -> list[Path]:
    return sorted(p for p in Path(d).iterdir() if p.is_file()) if Path(d).is_dir() else []


def thumbs(pub: Path, stage: str | None = None, lang: str | None = None, ext: str = "jpg", top_only: bool = False) -> list[tuple[dict, Path]]:
    dirs = [Path(pub)] + ([] if top_only else [Path(pub) / ARCHIVE])
    out = []
    for d in dirs:
        for p in _files(d):
            t = parse_thumb(p.name)
            if t and (stage is None or t["stage"] == stage) and (lang is None or t["lang"] == norm_lang(lang)) and (ext is None or t["ext"] == ext):
                out.append((t, p))
    return sorted(out, key=lambda x: (x[0]["v"], x[1].parent == Path(pub)))


def latest(pub: Path, stage: str, lang: str | None, ext: str = "jpg") -> Path | None:
    """某階段某語言最新版（final 只看頂層；其餘看 archive）。"""
    hits = [p for t, p in thumbs(pub, stage, lang, ext) if p.parent == stage_dir(pub, stage)]
    return hits[-1] if hits else None


def final_langs(pub: Path) -> list[str]:
    return sorted({t["lang"] for t, _ in thumbs(pub, "final", None, "jpg", top_only=True)})


def max_version(pub: Path) -> int:
    vs = [t["v"] for t, _ in thumbs(pub, None, None, None)]
    for d in (Path(pub), Path(pub) / ARCHIVE):
        vs += [v for v in (parse_bg(p.name) for p in _files(d)) if v is not None]
    return max(vs) if vs else 0


def latest_sub(pub: Path, slug: str, lang: str, v: int | None = None) -> Path | None:
    lang = norm_lang(lang)
    hits = sorted(((s["v"], p) for p in _files(pub) for s in [parse_sub(p.name, slug)] if s and s["lang"] == lang and (v is None or s["v"] == int(v))),
                  key=lambda x: x[0])
    return hits[-1][1] if hits else None


def work_sub(vd: Path, slug: str, lang: str, v: int) -> Path | None:
    """製作端 v{N}/subs 字幕（clause_cues 產；zh-TW 檔名，261127 前舊檔為 zh-Hant）。"""
    lang = norm_lang(lang)
    names = [lang] + [k for k, x in LANG_ALIAS.items() if x == lang and k in ("zh-Hant", "zh-Hans")]
    return next((p for n in names for p in [Path(vd) / f"v{v}" / "subs" / f"{slug}.{n}.srt"] if p.is_file()), None)


# ── 寫入時的頂層整理（只動本律檔名，不碰其他檔） ──────────────────

def _move(src: Path, dst: Path) -> Path | None:
    if dst.exists():
        if dst.is_file() and filecmp.cmp(src, dst, shallow=False):
            src.unlink()
            return dst
        print(f"⚠ NamingLaw：{dst} 已存在且內容不同，{src.name} 留在原處（請人工判斷）", file=sys.stderr)
        return None
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))
    return dst


def archive_older_finals(pub: Path, lang: str, keep_v: int) -> list[Path]:
    """寫入 final.{lang}.v{keep_v} 後：頂層同語言其他版 final（jpg／json／meta）移 archive。"""
    moved = []
    for t, p in thumbs(pub, "final", lang, None, top_only=True):
        if t["v"] != keep_v:
            r = _move(p, Path(pub) / ARCHIVE / p.name)
            moved += [r] if r else []
    return moved


def archive_unused_bg(pub: Path) -> list[Path]:
    """頂層 bg 只留現行 final spec 引用的那張；其他版移 archive。"""
    used = set()
    for _, sp in thumbs(pub, "final", None, "json", top_only=True):
        try:
            used.add(Path(json.loads(sp.read_text(encoding="utf-8")).get("bg_image") or "").name)
        except (OSError, ValueError):
            pass
    moved = []
    for p in _files(pub):
        if parse_bg(p.name) is not None and p.name not in used:
            r = _move(p, Path(pub) / ARCHIVE / p.name)
            moved += [r] if r else []
    return moved


def archive_older_subs(pub: Path, slug: str, lang: str, keep_v: int) -> list[Path]:
    moved = []
    for p in _files(pub):
        s = parse_sub(p.name, slug)
        if s and s["lang"] == norm_lang(lang) and s["v"] != keep_v:
            r = _move(p, Path(pub) / ARCHIVE / p.name)
            moved += [r] if r else []
    return moved


def publish_sub(vd: Path, slug: str, lang: str, v: int) -> Path | None:
    """v{N}/subs/{slug}.{lang}.srt → publish/{slug}.{lang}.v{N}.srt（字幕發布檔唯一寫手；舊版移 archive）。"""
    src = work_sub(vd, slug, lang, v)
    if not src:
        return None
    pub = Path(vd) / "publish"
    dst = pub / sub_name(slug, lang, v)
    if not dst.is_file():
        pub.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    archive_older_subs(pub, slug, lang, v)
    return dst


# ── 遷移計畫（實作在 media_names_plan.py；此處薄委派，避免循環 import） ────────

def plan(vd: Path, slug: str | None = None) -> dict:
    import media_names_plan as P
    return P.plan(vd, slug)


def apply_plan(vd: Path, pl: dict) -> list[str]:
    import media_names_plan as P
    return P.apply_plan(vd, pl)


def naming_errors(vd: Path, slug: str | None = None) -> list[str]:
    """NamingGate：publish/ 有舊名、頂層多版、或遷移衝突 → 每條一行（含應改成的新名）。"""
    pl = plan(vd, slug)
    errs = [f"舊名 {o['src']} → 應改為 {o['dst']}" for o in pl["ops"]]
    errs += [f"命名衝突 {c}" for c in pl["conflicts"]]
    errs += zh_cn_version_errors(vd, slug)
    if errs:
        errs.append("修法：python3 videos-contract/scripts/migrate_naming.py " + str(Path(vd)) + " --apply（預設 dry-run）")
    return errs


def zh_cn_version_errors(vd: Path, slug: str | None = None) -> list[str]:
    """ZhCnVersionLaw：publish/ 頂層簡中字幕版號必須等於繁中來源版號（261127 示範片 B zh-CN.v1 對 zh-TW.v11 漏抓，i327）。"""
    pub = Path(vd) / "publish"
    slug = slug or Path(vd).name
    if not pub.is_dir():
        return []
    vs: dict[str, list[int]] = {}
    for f in _files(pub):
        info = parse_sub(f.name, slug)
        if info and info["lang"] in ("zh-TW", "zh-CN"):
            vs.setdefault(info["lang"], []).append(info["v"])
    if "zh-TW" not in vs or "zh-CN" not in vs:
        return []
    tw = max(vs["zh-TW"])
    return [f"簡中版號 {slug}.zh-CN.v{v}.srt → 應改為 {sub_name(slug, 'zh-CN', tw)}（簡中版號＝繁中來源 v{tw}）"
            for v in sorted(set(vs["zh-CN"])) if v != tw]


def vd_root(d: Path) -> Path:
    d = Path(d).resolve()
    return d.parent if re.fullmatch(r"v\d+", d.name) else d


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["gate", "plan"])
    ap.add_argument("dir")
    ap.add_argument("--slug")
    a = ap.parse_args(argv)
    vd = vd_root(Path(a.dir))
    if a.cmd == "plan":
        print(json.dumps(plan(vd, a.slug), ensure_ascii=False, indent=1))
        return 0
    errs = naming_errors(vd, a.slug)
    for e in errs:
        print("FAIL NamingLaw " + e)
    if not errs:
        print("PASS NamingLaw publish/ 檔名合律")
    return 2 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
