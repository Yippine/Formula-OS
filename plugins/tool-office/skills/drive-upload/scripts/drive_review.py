#!/usr/bin/env python3
"""drive_review.py — 「2 - 待審核」影片＋封面（ReviewFolderLaw；律文見 drive_layout 模組說明）。

ReviewFolderLaw（261226 併入 FilmFolderLaw，見 drive_film.py）：該片只有影片（本機找不到封面）且還沒有專屬資料夾 → 平放 `{T}.mp4`；
待審核中有封面 → 建專屬資料夾 `{T}/`，內為 `影片.mp4` 加每個語言最新版封面（英文是主要封面 →
`封面-英文（主）.{jpg|png}`、繁中 `封面-繁中.*`、簡中 `封面-簡中.*`；副檔名照實際檔，只有某些語言就只放有的；
舊名 `封面.*`＝繁中、`封面-英文.*`＝英文仍認得，同語言同 md5 → 就地改名，不重傳、不刪）；
建立後資料夾跟著片走：離開待審核、排程、公開、改名都搬同一個夾，封面留在夾內；任一封面 md5 變了 → 新版先上、舊版移走（可還原）。
TrashHoldLaw（261223，drive_layout 說明）：layout.trash_hold＝true → 換下的封面不進垃圾桶，搬到根目錄 `6 - 已封存/封面圖 | Covers/`，
檔名前加片名（`{T} - 封面.jpg`）。影片是大檔：只在 Drive 內 move＋rename（update parents＋name），絕不重傳；影片任何時刻不零份。
對帳靠 file id（帳本 fid 鍵），不靠檔名：子目錄內 `影片.mp4` 仍認得回同一部片。封面來源：本機 `{videos_root}/*/resources/{slug}/publish/thumb.final.{lang}.v{N}.(jpg|png)`，
每個語言（zh-TW／zh-CN／en）取最高版；三語都找不到 → 視為只有影片（平放）。
"""
import hashlib
import re
from pathlib import Path

from drive_guard import OLD_ROOT, OLD_ROOT_ALIASES, NoSecondCopy

REVIEW_STATUS = "in_review"
VIDEO_SHORT = "影片"
COVER_SHORT = "封面"
# 語言 → 待審核封面短檔名主幹；順序＝動作列出順序（英文是主要封面）
COVER_STEMS = {"en": COVER_SHORT + "-英文（主）", "zh-TW": COVER_SHORT + "-繁中", "zh-CN": COVER_SHORT + "-簡中"}
STEM_LANG = {**{v: k for k, v in COVER_STEMS.items()}, COVER_SHORT: "zh-TW", COVER_SHORT + "-英文": "en"}   # 含舊名
COVER_STEM_SET = frozenset(STEM_LANG)
COVER_EXTS = (".png", ".jpg", ".jpeg", ".webp")
OLD_VIDEO_DIR = (OLD_ROOT, "影片舊版 | Old Videos")
OLD_DIR = (OLD_ROOT, "封面圖 | Covers")   # TrashHoldLaw：舊封面存放處（relocate 不掃此樹）
THUMB_RE = re.compile(r"^thumb\.final\.(?P<lang>[A-Za-z-]+)\.v(?P<n>\d+)\.(?:jpg|jpeg|png)$")


def _L():
    import drive_layout as L   # 延遲匯入避免循環
    return L


def review_sub(r):
    """tree_files 一列在某部片的專屬資料夾內（任何狀態）→ 資料夾名；否則 None（日期目錄、舊樹不算）。"""
    parts = r["where"].split("/")
    return parts[3] if r.get("status") and len(parts) == 4 and not re.fullmatch(r"\d{6}", parts[3]) else None


def is_short_video(r):
    nm = r["file"]["name"]
    return bool(review_sub(r)) and Path(nm).stem == VIDEO_SHORT and Path(nm).suffix.lower() in _L().VIDEO_EXT


def is_cover_row(r):
    nm = r["file"]["name"]
    return bool(review_sub(r)) and Path(nm).stem in COVER_STEM_SET and Path(nm).suffix.lower() in COVER_EXTS


def review_cover(slug, videos_root=None):
    """依 slug 取最新版本機封面 → Path｜None（找不到＝只有影片，平放）。"""
    root = Path(videos_root) if videos_root else Path.home() / ".ai-core" / "videos"
    found = []
    for fp in root.glob("*/resources/%s/publish/thumb.final.*" % slug):
        m = THUMB_RE.match(fp.name)
        if m and fp.is_file():
            found.append((m.group("lang") != "zh-TW", -int(m.group("n")), fp.name, fp))
    return sorted(found)[0][3] if found else None


def review_covers(slug, videos_root=None):
    """依 slug 取各語言最新版本機封面 → {短檔名: Path}（主幹＝COVER_STEMS）；空＝只有影片（平放）。"""
    root = Path(videos_root) if videos_root else Path.home() / ".ai-core" / "videos"
    best = {}
    for fp in root.glob("*/resources/%s/publish/thumb.final.*" % slug):
        m = THUMB_RE.match(fp.name)
        if not (m and fp.is_file()) or m.group("lang") not in COVER_STEMS:
            continue
        key = (int(m.group("n")), fp.name)
        if m.group("lang") not in best or key > best[m.group("lang")][0]:
            best[m.group("lang")] = (key, fp)
    return {COVER_STEMS[lg] + fp.suffix.lower(): fp for lg, (_, fp) in sorted(best.items(), key=lambda kv: list(COVER_STEMS).index(kv[0]))}


def _md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def _title_stem(layout, row, sub, upmap, runner):
    f = row["file"]
    ext = Path(f["name"]).suffix
    src = ((upmap or {}).get(f["id"]) or (None,))[0] or ((sub + ext) if sub else f["name"])
    return Path(_L().title_name(layout, src, runner) or "").stem or sub or Path(f["name"]).stem


def hold_move(layout, api, fid, parent, dirs, name):
    """TrashHoldLaw：把被換下的檔搬到根目錄下 dirs（逐層補建）並改名，不進垃圾桶。"""
    L, dst = _L(), None
    for d in dirs:
        cur = dst or L.root_id(layout)
        old = next(filter(None, (L._child(api, cur, n, False) for n in (d, *OLD_ROOT_ALIASES))), None) if d == OLD_ROOT else None
        dst = old or L._child(api, cur, d, True)   # 雲端還是改名前的名字就沿用，不另建第二個
    api.move(fid, dst, parent, name=name)


def retire_cover(layout, api, c, why, where, dry_run=False):
    """收掉一張舊封面：trash_hold → 搬到 OLD_DIR 並冠片名（雲端不刪唯一一份）；否則移垃圾桶。→ 動作說明。"""
    f, hold = c["file"], bool(layout.get("trash_hold"))
    if not dry_run:
        if not hold:
            try:
                api.trash(f["id"])
            except NoSecondCopy:   # SecondCopyLaw：沒有第二份 → 改搬已封存
                hold = True
        if hold:
            hold_move(layout, api, f["id"], c["parent"], OLD_DIR, "%s - %s" % (where.rsplit("/", 1)[-1], f["name"]))
    return "封面%s（%s）：%s/%s" % ("移到已封存" if hold else "移垃圾桶", why, where, f["name"])


def _record_folders(homes, smap=None, upmap=None):
    """該片專屬資料夾（影片＋封面）記進上傳帳本 review_folders {影片 file_id: 資料夾 id}，影片帳本頁與叫審清單據此給資料夾網址；
    平放（沒有專屬資料夾）→ 移除。有變才寫並重產頁面。"""
    import drive_sample as S
    import drive_upload as D
    from drive_film import entry_for_fid
    led = D.load_ledger()
    book = dict(led.get("review_folders") or {})
    for fid, sid in homes.items():
        if sid:
            book[fid] = sid
        else:
            book.pop(fid, None)
    for fid in list(book):
        hit = entry_for_fid(fid, smap or {}, upmap or {})
        if hit and (hit.get("frozen") or hit.get("status") and hit["status"] != REVIEW_STATUS):
            book.pop(fid)
    if book != (led.get("review_folders") or {}):
        led["review_folders"] = book
        D.save_ledger(led)
        S._refresh_board()


def _match_cover(have, keeps, wname, wpath):
    """雲端既有封面中與本機這張相同者：同檔名（無 md5 可比時也算）≻ 同語言同 md5（舊檔名）。"""
    free = [c["file"] for c in have if c["file"]["id"] not in keeps]
    md5, lang = _md5(wpath), STEM_LANG.get(Path(wname).stem)
    same = next((f for f in free if f["name"] == wname and f.get("md5Checksum") in (None, "", md5)), None)
    return same or next((f for f in free if STEM_LANG.get(Path(f["name"]).stem) == lang and f.get("md5Checksum") == md5), None)


def _older_out(layout, api, rows, sid, fid, slugs, T, acts, dry_run):
    """換版後資料夾裡還留著同片的舊影片（片代號相同才算；別部片、樣片、認不出的不動）（雲端沒有第二份、收不掉）→ 搬到已封存並冠片名，不刪；資料夾裡只有一支 `影片`。
    夾內那支比較新 → 回 False（這支不進夾）。"""
    mine = next(r["file"] for r in rows if r["file"]["id"] == fid)
    olds = [r["file"] for r in rows if r["parent"] == sid and r["file"]["id"] != fid and _L().is_video(r["file"]["name"])
            and slugs.get(fid) and slugs.get(r["file"]["id"]) == slugs[fid]]
    if any((o.get("createdTime") or "") > (mine.get("createdTime") or "") for o in olds):
        return False
    for o in olds:
        acts.append("舊版影片移到已封存：%s/%s" % (T, o["name"]))
        if not dry_run:
            hold_move(layout, api, o["id"], sid, OLD_VIDEO_DIR, "%s - 舊版 %s%s" % (T, o["id"][:6], Path(o["name"]).suffix))
        next(r for r in rows if r["file"]["id"] == o["id"])["parent"] = None   # 已離開這個夾
    return True


def sync_review(layout, api, rows, placed, slugs, dry_run=False, runner=None, upmap=None, book=None, smap=None):
    """影片與封面收進該片專屬資料夾（FilmFolderLaw）。placed＝{fid: {row, parent, sub, at:(狀態, 頻道, 片種)}}：relocate 本輪歸位後的影片。
    還沒有資料夾：只在待審核且本機有封面時才建；有資料夾：任何狀態都把影片放回同一個夾、封面補到最新版。影片只 move＋rename；封面先建新再收舊。→ 動作清單。"""
    from drive_film import folder_for, is_guest, save_book
    L, book = _L(), {} if book is None else book
    if REVIEW_STATUS not in layout.get("status_dirs", {}) or not hasattr(api, "upload_file"):
        if not dry_run:
            save_book(layout, api, book)
        return []
    covers = {}
    for r in rows:
        if is_cover_row(r):
            covers.setdefault(r["parent"], []).append(r)
    acts, homes, covered = [], {}, set()
    for fid, p in sorted(placed.items()):
        homes[fid] = None
        row, slug, (st, ch, ge) = p["row"], slugs.get(fid), p["at"]
        f, ext, sub = row["file"], Path(row["file"]["name"]).suffix, p["sub"]
        T = p.get("title") or _title_stem(layout, row, review_sub(row), upmap, runner)
        want = review_covers(slug) if slug else {}
        if sub:
            sid = p["parent"]
            if is_guest(layout, row):   # R7：合輯或別部片的夾 → 不改名、不放封面、不登記
                homes[fid] = None
                continue
        else:
            if not (slug and slug in book) and not (st == REVIEW_STATUS and want):
                continue   # 沒有資料夾也不用建：平放
            gid, rel = L.status_folder(layout, st, ch, ge, api, create=not dry_run)
            sid = folder_for(layout, api, slug, T, gid, rel, book, acts, st == REVIEW_STATUS and bool(want), dry_run)
            if not sid and not (dry_run and want and st == REVIEW_STATUS):   # 原夾已永久刪除且不在待審核 → 先平放，下次送審再建
                continue
            if sid and not _older_out(layout, api, rows, sid, fid, slugs, T, acts, dry_run):
                continue
        rel = "/".join((layout["status_dirs"][st], layout["channels"][ch]["name"], layout["channels"][ch]["genres"][ge]["name"], T))
        if not sub or f["name"] != VIDEO_SHORT + ext:   # 平放進夾；或上傳更新內容後夾內變回長名
            acts.append("影片放進專屬資料夾：%s/%s（Drive 內移動，不重傳）" % (rel, VIDEO_SHORT + ext))
            if not dry_run:
                api.move(fid, sid, p["parent"], name=VIDEO_SHORT + ext)
            row["parent"] = sid   # 同一輪還有同片別支要進夾時看得到這支
        if st == REVIEW_STATUS:
            homes[fid] = sid
        if sid and (sid in covered or sub and slug in book and book[slug] != sid):   # 這個夾本輪補過封面了；或是同片多出來的夾（settle）：不再放封面
            continue
        covered.add(sid)
        have, keeps = covers.get(sid, []), set()
        for wname, wpath in want.items():
            k = _match_cover(have, keeps, wname, wpath)
            if k is not None:
                keeps.add(k["id"])
                if k["name"] != wname:   # 舊檔名：就地改名
                    acts.append("封面改名：%s/%s → %s" % (rel, k["name"], wname))
                    if not dry_run:
                        api.move(k["id"], sid, sid, name=wname)
                continue
            acts.append("新增封面 → %s/：%s（%s）" % (rel, wname, wpath))
            if not dry_run:
                api.upload_file(wname, sid, str(wpath))   # 先建新、再收舊
        for c in have if want else []:   # 本機找不到封面 → 雲端既有的留著
            if c["file"]["id"] not in keeps:
                acts.append(retire_cover(layout, api, c, "內容已更新或改名", rel, dry_run))
    if not dry_run:
        save_book(layout, api, book)   # 先存永久索引（含舊帳本升級），再更新待審核索引
        if getattr(api, "persist", False):
            _record_folders(homes, smap, upmap)
    return acts
