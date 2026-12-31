#!/usr/bin/env python3
"""drive_covers.py — 封存夾裡的封面只留最新版（CoverLatestLaw）。

使用者自己掛 YouTube 封面時從「6 - 已封存/封面圖 | Covers」找圖，多版並存得靠檔名猜 → 該夾每部片、每個語言只留最後上傳的一張，
其餘搬到隔壁「封面圖舊版 | Old Covers」，檔名不變、不刪、不進垃圾桶。
同一部片＝檔名開頭的序號（`{yyMMdd}-{NNN}` 或 `{NNN}`），不看片名（會改名）；語言看 `封面`／`封面-{語}`／`cover [vN] [zh-CN]`。
認不出序號或語言、缺上傳時間、版號比時間新的那組 → 不動。
"""
import re

from drive_review import OLD_DIR
from drive_guard import OLD_ROOT, OLD_ROOT_ALIASES

STALE_NAME = "封面圖舊版 | Old Covers"
_IMG = r"\.(?:png|jpe?g|webp)$"
_ID_RE = re.compile(r"^(\d{6}-\d{3}|\d{3}) - ")
_ZH_RE = re.compile(r" - 封面(?:-(繁中|簡中|英文|中英並列|雙語)(?:（主）)?)?(?:-v(\d+))?(?: 定稿)?(?: \([\w-]+\))?" + _IMG, re.I)
_EN_RE = re.compile(r" cover(?: v(\d+))?(?: (zh-CN|zh-TW|en))?" + _IMG, re.I)


def cover_key(name):
    """→ ((片序號, 語言), 版號|None)；認不出 → (None, None)。"""
    sid = _ID_RE.match(name or "")
    if not sid:
        return None, None
    m = _ZH_RE.search(name)
    if m:
        return (sid.group(1), m.group(1) or "繁中"), int(m.group(2)) if m.group(2) else None
    m = _EN_RE.search(name)
    return ((sid.group(1), (m.group(2) or "主").lower()), int(m.group(1)) if m.group(1) else None) if m else (None, None)


def stale_covers(files):
    """同片同語言多張 → 該搬走的舊檔（依上傳時間）；缺上傳時間、或版號與時間順序矛盾 → 整組不動。"""
    groups = {}
    for f in files:
        key, ver = cover_key(f["name"])
        if key:
            groups.setdefault(key, []).append((f.get("createdTime") or "", ver, f))
    out = []
    for rows in groups.values():
        if len(rows) < 2 or not all(t for t, _, _ in rows):
            continue
        rows.sort(key=lambda r: (r[0], r[1] or 0, r[2]["id"]))
        newest = rows[-1][1]
        if newest is not None and any(v is not None and v > newest for _, v, _ in rows):
            continue
        out += [f for _, _, f in rows[:-1]]
    return out


def sync_covers(layout, api, dry_run=False):
    """封面夾收斂成每片每語一張。→ 動作清單。"""
    import drive_layout as L   # 延遲匯入避免循環
    try:
        root = L.root_id(layout)
    except RuntimeError:   # 沒登記根目錄 → 沒有封存夾可整理
        return []
    base = next(filter(None, (L._child(api, root, n, False) for n in (OLD_ROOT, *OLD_ROOT_ALIASES))), None)
    src = base and L._child(api, base, OLD_DIR[1], False)
    old = stale_covers(api.list(src)) if src else []
    if old and not dry_run:
        dst = L._child(api, base, STALE_NAME, True)
        for f in old:
            api.move(f["id"], dst, src)
    return ["舊版封面 → %s：%s" % (STALE_NAME, f["name"]) for f in old]
