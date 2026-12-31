#!/usr/bin/env python3
r"""media_names_plan — NamingLaw 遷移計畫與套用（舊名 → 新名；gate 與 migrate_naming.py 共用；命名／解析在 media_names.py）。"""
from __future__ import annotations

import filecmp
import json
import re
from pathlib import Path

from media_names import (ARCHIVE, LANG_ALIAS, LANG_PAT, LAYOUTS_DIR, _files, bg_name, is_thumb_file, max_version,  # noqa: F401
                         norm_lang, parse_bg, parse_sub, parse_thumb, sub_name, thumb_name, thumbs, work_sub)

def _text_lang(text) -> str:
    t = "".join(text or []) if isinstance(text, list) else str(text or "")
    lat, cjk = len(re.findall(r"[A-Za-z]", t)), len(re.findall(r"[㐀-鿿]", t))
    if lat > cjk:
        return "en"
    try:                                                    # 簡中字（繁轉簡後不變、簡轉繁會變）多 → zh-CN
        import opencc
        if cjk and opencc.OpenCC("s2t").convert(t) != t and opencc.OpenCC("t2s").convert(t) == t:
            return "zh-CN"
    except ImportError:
        pass
    return "zh-TW"


def _json(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _versions(vd: Path) -> list[int]:
    return sorted((int(p.name[1:]) for p in Path(vd).glob("v[0-9]*") if p.is_dir() and p.name[1:].isdigit()), reverse=True)


def _sub_version(vd: Path, slug: str, lang: str, src: Path) -> int | None:
    """未編號字幕：與哪一版 v{N}/subs 內容一致（逐位元）→ 該版號；都不一致＝None。"""
    for v in _versions(vd):
        w = work_sub(vd, slug, lang, v) if lang != "bilingual" else (Path(vd) / f"v{v}/subs/{slug}.bilingual.srt")
        if w and w.is_file() and filecmp.cmp(src, w, shallow=False):
            return v
    return None


def _legacy_sub(name: str, slug: str) -> tuple[str, int | None] | None:
    """舊字幕名 → (正規語言, 版號|None)：{slug}.v{N}.{lang}.srt／{slug}.{lang}.srt／{slug}.{zh-Hant}.v{N}.srt。"""
    if not name.startswith(slug + ".") or not name.endswith(".srt") or parse_sub(name, slug):
        return None
    mid = name[len(slug) + 1:-4]
    m = re.fullmatch(r"v(\d+)\.([A-Za-z-]+)", mid) or re.fullmatch(r"([A-Za-z-]+)\.v(\d+)", mid)
    if m:
        lang, v = (m[2], int(m[1])) if m[1].isdigit() else (m[1], int(m[2]))
        return norm_lang(lang) if lang != "bilingual" else lang, v
    if re.fullmatch(r"[A-Za-z]{2,3}(-[A-Za-z]+)*|bilingual", mid):
        return (norm_lang(mid) if mid != "bilingual" else mid), None
    return None


def _legacy_thumb_dst(d: Path, n: str, rel: str, L: str, n_cur: int, n_prev: int) -> str | None:
    """單一舊封面檔 → 新相對路徑（None＝無法判讀，列 unknown）。"""
    A = ARCHIVE + "/"
    m = re.fullmatch(r"thumb(?:\.(draft))?(\.meta\.json|\.json|\.jpg|\.png)", n)
    if m and not m[1]:                                           # thumb.jpg／thumb.json／thumb.meta.json＝現行定稿
        return rel + thumb_name("final", L, n_cur, m[2][1:])
    if m:                                                        # thumb.draft.jpg／thumb.draft.meta.json
        dm = d / "thumb.draft.meta.json"
        dl = _text_lang(_json(dm).get("text")) if dm.is_file() else L
        return A + thumb_name("draft", dl, n_cur, m[2][1:])
    if n == "thumb.prev.jpg":                                    # 舊截圖封面留底
        return A + thumb_name("final", L, n_prev, "jpg")
    if re.fullmatch(r"thumb\.(yt-)?readback\.jpg", n):
        return A + thumb_name("readback", L, n_cur, "jpg")
    if (mm := re.fullmatch(r"thumb\.alt-([a-z]+)\.jpg", n)):
        return f"{LAYOUTS_DIR}/{mm[1]}.{L}.v{n_cur}.jpg"
    if re.fullmatch(r"thumb\.bg(?:[-.][A-Za-z0-9_-]+)?\.png", n):
        return rel + bg_name(n_cur)
    if (mm := re.fullmatch(rf"thumb\.({LANG_PAT}|zh-Hant|zh-Hans)(\.meta\.json|\.json|\.jpg)", n)) and mm[1] not in ("tmp", "meta"):
        return rel + thumb_name("final", norm_lang(mm[1]), n_cur, mm[2][1:])
    if (mm := re.fullmatch(r"thumb\.([A-Za-z0-9][A-Za-z0-9._-]*?)(\.meta\.json|\.json|\.jpg|\.png)", n)):
        name, ext = mm[1], mm[2][1:]
        if name in ("tmp", "meta") or name.endswith(".tmp"):
            return None
        vm = re.search(r"v(\d+)", name)
        sj, sm = d / f"thumb.{name}.json", d / f"thumb.{name}.meta.json"
        cl = _text_lang((_json(sj) or _json(sm)).get("text")) if (sj.is_file() or sm.is_file()) else L
        return A + thumb_name("candidate", cl, int(vm[1]) if vm else n_cur, ext)
    return None


def _ctx(vd: Path, slug: str | None) -> dict:
    """遷移上下文：publish 目錄、slug、封面語言 L、新舊版號基準。"""
    vd = Path(vd)
    pub = vd / "publish"
    yt = _json(pub / "yt.json")
    spec = _json(pub / "thumb.json") or _json(pub / "thumb.meta.json")
    has_new = bool(thumbs(pub, None, None, None))
    L = _text_lang(spec.get("text")) if spec.get("text") else (norm_lang(yt.get("defaultLanguage")) or "zh-TW")
    legacy_cur = any((pub / n).is_file() for n in ("thumb.jpg", "thumb.json", "thumb.meta.json"))
    if has_new:                                                  # 新舊混住：舊名一律接在新版號之後
        n_cur, n_prev = max_version(pub) + 1, 0
    else:                                                        # 第一版寫 v1；有 thumb.prev（舊截圖）＝v1、現行＝v2
        n_cur, n_prev = (2 if (pub / "thumb.prev.jpg").is_file() and legacy_cur else 1), 1
    return {"vd": vd, "pub": pub, "slug": slug or vd.name, "yt": yt, "L": L, "n_cur": n_cur, "n_prev": n_prev}


def _legacy_ops(c: dict) -> tuple[list, list]:
    """① 舊封面名 ② 舊字幕名 → (ops, unknown)。"""
    vd, pub, slug = c["vd"], c["pub"], c["slug"]
    ops, unknown = [], []
    for d in (pub, pub / ARCHIVE):
        rel = "" if d == pub else ARCHIVE + "/"
        for p in _files(d):
            n = p.name
            if not is_thumb_file(n) or parse_thumb(n) or parse_bg(n) is not None or n.endswith(".naming-mv"):
                continue
            dst = _legacy_thumb_dst(d, n, rel, c["L"], c["n_cur"], c["n_prev"])
            if dst:
                ops.append({"src": rel + n, "dst": dst})
            else:
                unknown.append(rel + n)
    for d in (pub, pub / ARCHIVE):
        rel = "" if d == pub else ARCHIVE + "/"
        for p in _files(d):
            if not p.name.endswith(".srt") or parse_sub(p.name, slug):
                continue
            ls = _legacy_sub(p.name, slug)
            if not ls:
                unknown.append(rel + p.name)
                continue
            lang, v = ls
            if v is None:                                        # 未編號：內容＝某版 v{N}/subs → 該版號；否則 archive v0
                v = _sub_version(vd, slug, lang, p) if d == pub else None
                dst = sub_name(slug, lang, v) if v is not None else ARCHIVE + "/" + sub_name(slug, lang, 0)
            else:
                dst = rel + sub_name(slug, lang, v)
            ops.append({"src": rel + p.name, "dst": dst})
    return ops, unknown


def _best_versions(top: dict, slug: str) -> dict:
    best = {}
    for dst in top:
        t, s = parse_thumb(dst), parse_sub(dst, slug)
        if t and t["stage"] == "final":
            best[("t", t["lang"])] = max(best.get(("t", t["lang"]), -1), t["v"])
        elif s:
            best[("s", s["lang"])] = max(best.get(("s", s["lang"]), -1), s["v"])
    return best


def _keep_bg(top: dict, best: dict, pub: Path, ops: list) -> set:
    ren_name = {Path(o["src"]).name: Path(o["dst"]).name for o in ops}
    used = set()
    for dst, src in top.items():
        t = parse_thumb(dst)
        if t and t["stage"] == "final" and t["ext"] == "json" and t["v"] == best.get(("t", t["lang"])):
            bi = _json(pub / src).get("bg_image")
            if bi:
                used.add(ren_name.get(Path(bi).name, Path(bi).name))
    bgs = sorted((parse_bg(d), d) for d in top if parse_bg(d) is not None)
    return used or ({bgs[-1][1]} if bgs else set())


def _demote_stale(c: dict, ops: list) -> list:
    """③ 頂層只留各語言最高版 final／字幕＋現行 final 引用的 bg；draft／candidate／readback 一律 archive。"""
    pub, slug = c["pub"], c["slug"]
    moved = {o["src"] for o in ops}
    top = {o["dst"]: o["src"] for o in ops if "/" not in o["dst"]}
    top.update({p.name: p.name for p in _files(pub) if p.name not in moved and (parse_thumb(p.name) or parse_bg(p.name) is not None or parse_sub(p.name, slug))})
    best = _best_versions(top, slug)
    keep_bg = _keep_bg(top, best, pub, ops)
    for dst, src in top.items():
        t, s, b = parse_thumb(dst), parse_sub(dst, slug), parse_bg(dst)
        stale = (t and (t["stage"] != "final" or t["v"] != best[("t", t["lang"])])) or (s and s["v"] != best[("s", s["lang"])]) \
            or (b is not None and dst not in keep_bg)
        if not stale:
            continue
        hit = next((o for o in ops if o["src"] == src), None)
        if hit:
            hit["dst"] = ARCHIVE + "/" + dst
        else:
            ops.append({"src": src, "dst": ARCHIVE + "/" + dst})
    return ops


def _resolve_conflicts(pub: Path, ops: list) -> tuple[list, list]:
    """④ 衝突：多來源撞同名，或目的地已有不同內容的檔（且該檔不會被搬走）→ 跳過並列出。"""
    conflicts, ok = [], []
    srcs = {o["src"] for o in ops}
    by_dst = {}
    for o in ops:
        by_dst.setdefault(o["dst"], []).append(o["src"])
    for o in ops:
        dst = pub / o["dst"]
        if len(by_dst[o["dst"]]) > 1:
            conflicts.append(f"{o['src']} → {o['dst']}：多個來源撞名（{', '.join(by_dst[o['dst']])}）")
        elif dst.exists() and o["dst"] not in srcs and not filecmp.cmp(pub / o["src"], dst, shallow=False):
            conflicts.append(f"{o['src']} → {o['dst']}：目的地已存在且內容不同")
        elif o["src"] != o["dst"]:
            ok.append(o)
    while True:                                              # 目的地的占位檔自己沒搬走（撞名被剔除）→ 連帶列衝突，免得蓋掉它
        moving = {o["src"] for o in ok}
        bad = [o for o in ok if o["dst"] not in moving and (pub / o["dst"]).exists() and not filecmp.cmp(pub / o["src"], pub / o["dst"], shallow=False)]
        if not bad:
            return ok, conflicts
        conflicts += [f"{o['src']} → {o['dst']}：目的地的原檔沒有搬走，內容不同" for o in bad]
        ok = [o for o in ok if o not in bad]


def _pointer_edits(pub: Path, yt: dict, ops: list) -> list:
    """⑤ 內部指向：yt.json thumbnail／captions、thumb spec bg_image（bg_image 只寫檔名；thumb_render 先找 publish/ 再找 archive/）。"""
    edits = []
    ren_full = {o["src"]: o["dst"] for o in ops}
    ren_name = {Path(o["src"]).name: Path(o["dst"]).name for o in ops}
    if yt:
        th = yt.get("thumbnail")
        if th in ren_full:
            edits.append({"file": "yt.json", "key": "thumbnail", "old": th, "new": ren_full[th]})
        for i, cap in enumerate(yt.get("captions") or []):
            if cap.get("file") in ren_full:
                edits.append({"file": "yt.json", "key": f"captions[{i}].file", "old": cap["file"], "new": ren_full[cap["file"]]})
    specs = [(o["src"], o["dst"]) for o in ops] + [(r, r) for d in (pub, pub / ARCHIVE) for p in _files(d)
                                                   for r in [str(p.relative_to(pub))] if r not in ren_full]
    for src, dst in specs:
        if not dst.endswith(".json") or dst.endswith(".meta.json") or not Path(dst).name.startswith("thumb."):
            continue
        bi = _json(pub / src).get("bg_image")
        if bi and not Path(bi).is_absolute() and Path(bi).name in ren_name:
            edits.append({"file": dst, "key": "bg_image", "old": bi, "new": ren_name[Path(bi).name]})
    return edits


def plan(vd: Path, slug: str | None = None) -> dict:
    """回 {"ops": [{src, dst}], "edits": [{file, key, old, new}], "conflicts": [str], "unknown": [str]}；路徑皆相對 publish/。"""
    c = _ctx(vd, slug)
    if not c["pub"].is_dir():
        return {"ops": [], "edits": [], "conflicts": [], "unknown": []}
    ops, unknown = _legacy_ops(c)
    ops = _demote_stale(c, ops)
    ops, conflicts = _resolve_conflicts(c["pub"], ops)
    return {"ops": ops, "edits": _pointer_edits(c["pub"], c["yt"], ops), "conflicts": conflicts, "unknown": unknown}


def apply_plan(vd: Path, pl: dict) -> list[str]:
    """照 plan 搬檔＋改內部指向；回日誌行。不碰網路。"""
    pub = Path(vd) / "publish"
    log = []
    tmp = []
    for o in pl["ops"]:                                     # 兩段搬，避免 A→B、B→C 鏈互蓋
        src = pub / o["src"]
        mid = src.with_name(src.name + ".naming-mv")
        src.rename(mid)
        tmp.append((mid, pub / o["dst"], o))
    for mid, dst, o in tmp:
        if dst.exists() and filecmp.cmp(mid, dst, shallow=False):
            mid.unlink()
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            mid.rename(dst)
        log.append(f"mv {o['src']} → {o['dst']}")
    by_file = {}
    for e in pl["edits"]:
        by_file.setdefault(e["file"], []).append(e)
    for f, es in by_file.items():
        p = pub / f
        d = _json(p)
        if not d:
            continue
        for e in es:
            if e["key"] == "thumbnail" or e["key"] == "bg_image":
                d[e["key"]] = e["new"]
            elif (m := re.fullmatch(r"captions\[(\d+)\]\.file", e["key"])):
                d["captions"][int(m[1])]["file"] = e["new"]
            log.append(f"edit {f} {e['key']}: {e['old']} → {e['new']}")
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1 if f.startswith("thumb.") else 2) + "\n", encoding="utf-8")
    return log
