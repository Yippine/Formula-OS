#!/usr/bin/env python3
"""drive_film.py — FilmFolderLaw（給的連結打開是垃圾桶）：一部片只有一個專屬資料夾，連結一直有效。

規則：
  R1 資料夾一旦建立就跟著片走：換狀態、排程、公開、退回、改片名、換版都搬移／改名同一個資料夾，不丟垃圾桶再重建；影片與封面整夾一起走。
  R2 登記＝上傳帳本 film_folders {slug: 資料夾 id}（缺者由 review_folders {影片 file_id: 資料夾 id} 補）；認片順序：登記 ≻ 夾內影片 ≻ 資料夾名反查。
  R3 登記的資料夾在垃圾桶 → 還原同一個（舊連結恢復）再搬到定位；真的永久刪除才建新的，並列出「舊連結作廢」。
  R4 登記的資料夾就算暫時空了也不收（換版、退回審稿期間會空）；沒登記的空資料夾照舊回收。
  R6 同一部片有兩個以上資料夾（舊程式丟掉 A 另建 B）→ settle 是唯一判定：影片所在的夾 ≻ 登記且現存的夾 ≻ 其他現存的夾；都不在了才還原垃圾桶裡的。
     多出來的夾照樣整夾跟著走（不把裡面的影片抽走，連結不變空殼），並列警告。
  R7 一個資料夾只屬於一部片（settle 記在 layout["_film_owner"]，各步都認這份）：登記的那部片是主人；別部片的影片被放進來 → 不改名、不當舊版收、不登記，
     主人換狀態時整夾走，別部片依自己的狀態歸位。沒有主人又混放多部片＝使用者的合輯：不登記、不搬夾、不動內容，兩部片都登記同一個夾也一樣。
  R5 已公開 → 停在「4 - 可發布」；已捨棄 → 留在原位；帳本查無 → 不動。
架構：drive_layout.relocate 先呼叫 follow_status（settle 定登記 → 整夾搬移並就地更新 rows）→ 逐檔歸位 → drive_review.sync_review 用 folder_for 取夾。
"""
import re
from pathlib import Path

DATE_DIR_RE = re.compile(r"^\d{6}$")
SERIAL_DIR_RE = re.compile(r"^\d{6}-\d{3} - ")


def _L():
    import drive_layout as L   # 延遲匯入避免循環
    return L


def entry_for_fid(fid, smap, upmap):
    hit = smap.get("fid:" + fid)
    if hit is None and fid in upmap:
        return smap.get("video:" + _L().base_slug(upmap[fid][0]))
    return hit


def load_book(layout, api, smap=None, upmap=None):
    """→ {slug: 資料夾 id}。假雲端（persist 非真）記在 layout["_film_book"]，不讀寫本機帳本。"""
    if not getattr(api, "persist", False):
        return layout.setdefault("_film_book", {})
    import drive_upload as D
    led = D.load_ledger()
    layout["_film_ledger"] = led
    book, alts = dict(led.get("film_folders") or {}), {}
    for fid, sid in (led.get("review_folders") or {}).items():
        slug = (entry_for_fid(fid, smap or {}, upmap or {}) or {}).get("video")
        if slug:
            alts.setdefault(slug, []).insert(0, sid)   # 後記的在前；哪一個現存由 settle／folder_for 判
    for slug, sids in alts.items():
        book.setdefault(slug, sids[0])
    layout["_film_alts"] = alts
    return book


def save_book(layout, api, book):
    if not getattr(api, "persist", False):
        layout["_film_book"] = book
        return
    import drive_upload as D
    led = layout.get("_film_ledger")
    if led is None:
        led = layout["_film_ledger"] = D.load_ledger()
    gone = set(layout.pop("_film_gone", ()))
    old = led.get("review_folders") or {}
    live = {k: v for k, v in old.items() if v not in gone}   # 永久刪除的舊登記一併拿掉，否則每輪都補回來再報一次
    if book != (led.get("film_folders") or {}) or live != old:
        led["film_folders"] = dict(book)
        if live != old:
            led["review_folders"] = live
        D.save_ledger(led)


def book_ids(layout, api):
    """登記中的資料夾 id（含只記在 review_folders 的舊登記）；不得當空資料夾收掉。"""
    ids = set(load_book(layout, api).values())
    if getattr(api, "persist", False):
        import drive_upload as D
        ids |= set((D.load_ledger().get("review_folders") or {}).values())
    return ids


def is_film_dir(item, kids, ids):
    """片種目錄下的子資料夾是不是一部片的專屬資料夾（使用者自建的合輯不是）：有登記，或名稱帶序號且內有短名影片／封面。"""
    from drive_review import COVER_STEM_SET, VIDEO_SHORT
    return item["id"] in ids or bool(SERIAL_DIR_RE.match(item["name"])) and any(
        Path(k["name"]).stem == VIDEO_SHORT or Path(k["name"]).stem in COVER_STEM_SET for k in kids)


def target(layout, hit, d):
    """這部片的資料夾該在哪 → (狀態, 頻道, 片種)｜None（不動）。"""
    L, dirs = _L(), layout["status_dirs"]
    st = "approved" if (hit or {}).get("frozen") or (hit or {}).get("status") == "published" else (hit or {}).get("status")
    if st in L.STUB_STATUSES:
        st = "plan_review" if "plan_review" in dirs else "on_hold"
    ch, ge = L.ledger_channel(layout, hit, d["channel"], d["genre"])
    if ch == L.experiment_channel(layout) and st == "approved" and "on_hold" in dirs:
        st = "on_hold"
    return (st, ch, ge) if st in dirs else None


def film_of(layout, row, smap, upmap, runner):
    """雲端的檔 → (帳本紀錄｜None, 片代號｜None)：帳本 file_id ≻ 上傳帳本 ≻ 檔名反查。"""
    L, f = _L(), row["file"]
    hit = entry_for_fid(f["id"], smap, upmap)
    slug = None if hit else L._resolve_slug(layout, f["name"], runner)
    hit = hit or (smap.get("video:" + slug) if slug else None)
    return hit, (hit or {}).get("video") or slug


def is_guest(layout, row):
    """R7：這支影片放在合輯、或別部片的專屬資料夾裡 → 資料夾名不是它的片名，也不照專屬資料夾處理。"""
    sid = row["parent"]
    return sid in layout.get("_film_mixed", ()) or layout.get("_film_owner", {}).get(sid, row.get("slug")) != row.get("slug")


def own_title(layout, row, runner=None):
    """寄放在別的夾裡的影片搬出來時用自己的片名 → 檔名主幹｜None（不是寄放，或查無片名）。"""
    if not (row.get("slug") and is_guest(layout, row)):
        return None
    return Path(_L().title_name(layout, row["slug"] + ".mp4", runner) or row["slug"]).stem


def _videos_in(d, rows, smap):
    """夾內影片 → [(slug|None, 建立時間)]。"""
    from drive_sample import is_sample
    return [((smap.get("fid:" + r["file"]["id"]) or {}).get("video") or r.get("slug"), r["file"].get("createdTime") or "")
            for r in rows if r["parent"] == d["id"] and _L().is_video(r["file"]["name"]) and not is_sample(r["file"]["name"])]


def identify(layout, d, rows, smap, claims, runner):
    """資料夾 → slug｜None（R2、R7）。只有一部片登記 → 就是它（夾內混進別部片也一樣，連結不能變）；兩部都登記或沒登記 → 看內容，混放就不屬於任何片。
    登記的片代號帳本已查無（改名過）→ 不算登記。"""
    inside = {s for s, _ in _videos_in(d, rows, smap) if s}
    if len(claims) == 1:
        return next(iter(claims))
    if len(inside) > 1 or len(claims) > 1 and not inside:
        layout["_film_mixed"].add(d["id"])
        return None
    return next(iter(inside), None) or _L()._resolve_slug(layout, d["name"] + ".mp4", runner)


def settle(layout, rows, smap, book, runner=None):
    """R6 唯一判定：每部片登記哪個資料夾（就地改 book）→ ({資料夾 id: slug}, 警告清單)。之後各步只認 book，不各自再判。"""
    alts, claims, first = layout.get("_film_alts") or {}, {}, {}
    for slug, sids in [(k, [v]) for k, v in book.items()] + list(alts.items()):
        for sid in sids if "video:" + slug in smap else []:
            claims.setdefault(sid, set()).add(slug)
            first.setdefault(sid, slug)
    owner, mine, acts = {}, {}, []
    layout["_film_owner"], layout["_film_mixed"] = owner, set()
    for d in layout.get("_film_dirs") or []:
        slug = identify(layout, d, rows, smap, claims.get(d["id"], ()), runner)
        if slug and "video:" + slug in smap:
            owner[d["id"]] = slug
            mine.setdefault(slug, []).append(d)
    shown = {d["id"] for d in layout.get("_film_dirs") or []}
    for slug, sid in list(book.items()):     # R7：不是（或不只是）這部片的夾 → 拿掉登記；看不到的夾（在垃圾桶）被兩部片登記 → 只留先登記的
        if len(claims.get(sid, ())) > 1 and (owner.get(sid) != slug if sid in shown else first[sid] != slug):
            book.pop(slug)
            acts.append("⚠️ 資料夾裡放了不只一部片，不當成專屬資料夾：%s（%s）" % (slug, sid))
    for slug in alts:
        alts[slug] = [s for s in alts[slug] if len(claims.get(s, ())) < 2 or (owner.get(s) if s in shown else first.get(s)) == slug]
    for slug, ds in mine.items():
        reg = book.get(slug)

        def rank(d):
            vids = [t for s, t in _videos_in(d, rows, smap) if s == slug]
            return bool(vids), max(vids, default=""), d["id"] == reg
        win = max(ds, key=rank)
        for old in [k for k, v in book.items() if v == win["id"] and k != slug]:   # 片代號改名前的舊登記
            book.pop(old)
        book[slug] = win["id"]
        if reg and reg != win["id"]:
            acts.append("登記改為影片現在所在的資料夾：%s（%s → %s）" % (win["where"], reg, win["id"]))
        acts += ["⚠️ 同一部片另有一個資料夾，一起搬、不清空：%s（%s）" % (d["where"], d["id"]) for d in ds if d is not win]
    return owner, acts


def follow_status(layout, api, rows, smap, book, dry_run=False, runner=None):
    """R1：每個專屬資料夾整夾搬到該片目前狀態的目錄（片名變了同時改名）；rows 就地改成搬完後的位置。→ 動作清單。"""
    owner, acts = settle(layout, rows, smap, book, runner)
    L = _L()
    for d in layout.get("_film_dirs") or []:
        slug = owner.get(d["id"])
        if not slug:   # 帳本查無
            continue
        to = target(layout, smap["video:" + slug], d)
        name = Path(L.title_name(layout, slug + ".mp4", runner) or "").stem or d["name"]
        if to is None or ((to == (d["status"], d["channel"], d["genre"])) and name == d["name"]):
            continue
        dst, rel = L.status_folder(layout, *to, api, create=not dry_run)
        acts.append("資料夾整個搬移（連結不變）：%s → %s/%s" % (d["where"], rel, name))
        if not dry_run:
            api.move(d["id"], dst, d["parent"], name=name)
        where = "%s/%s" % (rel, name)
        for r in rows:
            if r["parent"] == d["id"]:
                r.update(status=to[0], channel=to[1], genre=to[2], where=where)
        d.update(status=to[0], channel=to[1], genre=to[2], where=where, name=name, parent=dst)
    return acts


def folder_for(layout, api, slug, name, dst, rel, book, acts, create, dry_run=False):
    """這部片的專屬資料夾 id（R3：在垃圾桶就還原同一個）→ id｜None（沒有且 create=False，或乾跑）。"""
    sid = book.get(slug) if slug else None
    if sid and any(d["id"] == sid for d in layout.get("_film_dirs") or []):
        return sid
    if sid and hasattr(api, "info"):
        found = []
        for x in dict.fromkeys([sid] + (layout.get("_film_alts") or {}).get(slug, [])):
            m = api.info(x)
            if m:
                found.append((bool(m.get("trashed")), x, m))
            else:
                layout.setdefault("_film_gone", []).append(x)
                acts.append("⚠️ 原資料夾已永久刪除，舊連結作廢：%s（%s）" % (name, x))
        if found:
            trashed, sid, m = min(found, key=lambda t: t[0])   # 現存的先，再來才還原垃圾桶裡的
            acts.append("%s（連結不變）：%s/%s" % ("從垃圾桶還原原資料夾" if trashed else "原資料夾搬回", rel, name))
            if not dry_run:
                api.restore(sid, dst, m.get("parents") or [], name)
                book[slug] = sid
            return sid
    if sid and not dry_run:
        book.pop(slug, None)
    if not create:
        return None
    acts.append("新建專屬資料夾：%s/%s" % (rel, name))
    if dry_run or not dst:
        return None
    sid = _L()._child(api, dst, name, True)
    if slug:
        book[slug] = sid
        save_book(layout, api, book)   # 建完立刻登記：後面任何一步失敗，下一輪也認得這個夾
    return sid
