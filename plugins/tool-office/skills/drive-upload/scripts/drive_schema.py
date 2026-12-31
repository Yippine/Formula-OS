#!/usr/bin/env python3
"""drive_schema.py — 登記表 layout 的片種補齊（GenreFillLaw）與欄位檢查（自 drive_layout.py 拆出，名稱照舊可由 drive_layout 取用）。"""
import re

GENRE_KEYS = ("story", "lecture", "micro")
GENRE_NAME_RE = re.compile(r"^\S.* \| [a-z]+$")   # 片種資料夾名＝「{中文} | {英文}」


def fill_genres(layout):
    """GenreFillLaw：任一頻道登記過的片種，其他頻道沒登記 → 沿用同一個目錄名（只補記憶體、不寫登記表）。
    ∵ 帳本已判定頻道與片種，只因登記表漏列就退到「0 - 實驗測試」會放錯地方；目錄仍是有檔才建。→ layout。"""
    names = {}
    for c in layout["channels"].values():
        for k, g in c["genres"].items():
            names.setdefault(k, g["name"])
    for c in layout["channels"].values():
        for k, n in names.items():
            c["genres"].setdefault(k, {"name": n})
    return layout


def lint_layout(key, lay, entry=None):
    """登記 layout 檢查 → 錯誤清單。"""
    if not lay:
        return []
    chs, errs = lay.get("channels") or {}, []
    if (entry or {}).get("gws_config_dir"):   # AccountLaw：狀態樹整理只拿得到 layout，帳號一律用登記表頂層預設
        errs.append(f"{key}: 有 layout 的目錄不可自設 gws_config_dir，請改登記表頂層預設")
    for ch, c in chs.items():   # LazyFolderLaw：folder_id 可缺（有檔才建），name 必填
        if not c.get("name") or not c.get("genres"):
            errs.append(f"{key}: layout.channels.{ch} 須有 name 與 genres")
        if c.get("only_genre") is not None and c["only_genre"] not in (c.get("genres") or {}):
            errs.append(f"{key}: layout.channels.{ch}.only_genre 須為該頻道已登記的片種")
        for ge, g in (c.get("genres") or {}).items():
            if ge not in GENRE_KEYS:
                errs.append(f"{key}: layout.channels.{ch}.genres.{ge} 鍵須為 {'／'.join(GENRE_KEYS)}（GenreKeyLaw）")
            if not GENRE_NAME_RE.match(g.get("name") or ""):
                errs.append(f"{key}: layout.channels.{ch}.genres.{ge}.name 須為「{{中文}} | {{英文}}」（現為 {g.get('name')!r}）")
    fb = (lay.get("fallback") or "").split("/")
    if len(fb) != 2 or fb[1] not in (chs.get(fb[0]) or {}).get("genres", {}):
        errs.append(f"{key}: layout.fallback 須為 channel/genre 且存在於 channels")
    for fld, need in (("compressor", ("{src}", "{out}")), ("resolver", ("{name}",)), ("namer", ("{stem}",)),
                      ("classifier", ("{stem}",)), ("recorder", ("{video}",))):
        v = lay.get(fld)
        if v is not None and (not isinstance(v, str) or any(n not in v for n in need)):
            errs.append(f"{key}: layout.{fld} 須為指令字串且含 {'、'.join(need)}")
    sd = lay.get("status_dirs")
    if sd is not None and (not isinstance(sd, dict) or not sd or any(not isinstance(v, str) or not v for v in sd.values())):
        errs.append(f"{key}: layout.status_dirs 須為 {{狀態鍵: 目錄名}}")
    if sd and lay.get("status_upload") and lay["status_upload"] not in sd:
        errs.append(f"{key}: layout.status_upload 須為 status_dirs 之一")
    if not isinstance(lay.get("trash_hold", False), bool):
        errs.append(f"{key}: layout.trash_hold 須為 true／false")
    if lay.get("experiment") and lay["experiment"] not in chs:
        errs.append(f"{key}: layout.experiment 須為 channels 之一")
    for ch in lay.get("prepublish_exempt") or []:
        if ch not in chs:
            errs.append(f"{key}: layout.prepublish_exempt 的 {ch} 不在 channels")
    return errs
