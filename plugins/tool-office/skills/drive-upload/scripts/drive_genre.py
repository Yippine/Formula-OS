#!/usr/bin/env python3
"""drive_genre.py — 片種目錄收斂（日期子目錄進出、序號頻道攤平）與空目錄回收（自 drive_layout.py 拆出，不直接執行，名稱照舊可由 drive_layout 取用）。

律文見 drive_layout 模組說明：LayoutLaw、SerialFlatLaw、LazyFolderLaw。本檔函式彼此呼叫也經 drive_layout 取名，換掉該處名稱即全部生效。
"""
import re


def _L():
    import drive_layout as L   # 延遲匯入避免循環
    return L


def confirm_empty(api, fid, tries=2, wait=3.0, sleep=None):
    """EmptyGuard（261122）：Drive 列檔偶發回空（實測同一目錄先回 0 再回 7）→ trash 前隔 wait 秒再列 tries 次，皆空才算空。"""
    import time
    for _ in range(tries):
        (sleep or time.sleep)(wait)
        if api.list(fid):
            return False
    return True


def _empty_rec(api, fid):
    """資料夾內只剩空資料夾（遞迴）→ True。"""
    L = _L()
    return all(k["mimeType"] == L.FOLDER and L._empty_rec(api, k["id"]) for k in api.list(fid))


def confirm_empty_rec(api, fid, sleep=None):
    L = _L()
    import time
    (sleep or time.sleep)(2.0)
    return L._empty_rec(api, fid)


def prune_empty(layout, api=None, dry_run=False, persist=True, sleep=None):
    """逐一檢查種類目錄（及其下日期目錄）：0 檔且無子資料夾才 trash，並清登記 id。→ rows[{name,id,url,action,reason}]。"""
    L = _L()
    api = L.Api if api is None else api
    rows = []
    url = "https://drive.google.com/drive/folders/%s"
    for ck, c in layout["channels"].items():
        for gk, g in c["genres"].items():
            gid, gname = g.get("folder_id"), "%s/%s" % (c["name"], g["name"])
            if not gid:
                rows.append({"name": gname, "id": None, "url": None, "action": "none", "reason": "未建（LazyFolderLaw）"})
                continue
            kids, left = api.list(gid), 0
            for k in kids:
                if k["mimeType"] != L.FOLDER:
                    left += 1
                    continue
                sub = api.list(k["id"])
                row = {"name": "%s/%s" % (gname, k["name"]), "id": k["id"], "url": url % k["id"]}
                if sub:
                    left += 1
                    row.update(action="keep", reason="內有 %d 項" % len(sub))
                elif not dry_run and not L.confirm_empty(api, k["id"], sleep=sleep):
                    left += 1
                    row.update(action="keep", reason="複查非空（EmptyGuard）")
                else:
                    row.update(action="would-trash" if dry_run else "trash", reason="空日期目錄")
                    if not dry_run:
                        api.trash(k["id"])
                rows.append(row)
            row = {"name": gname, "id": gid, "url": url % gid}
            if left:
                row.update(action="keep", reason="內有 %d 項" % left)
            elif not dry_run and not L.confirm_empty(api, gid, sleep=sleep):
                row.update(action="keep", reason="複查非空（EmptyGuard）")
            else:
                row.update(action="would-trash" if dry_run else "trash", reason="0 檔且無子資料夾")
                if not dry_run:
                    api.trash(gid)
                    g.pop("folder_id", None)
                    if persist:
                        L.persist_ids(layout, ck, gk, clear=True)
            rows.append(row)
    return rows


def date_of(name):
    L = _L()
    m = L.DATE_RE.match(name)
    return m.group(1) if m else None


def _flatten_genre(gid, dirs, api, dry_run):
    """SerialFlatLaw：日期目錄內的檔全搬回種類目錄，空日期目錄 trash（EmptyGuard）。"""
    L = _L()
    acts = []
    for d, k in sorted(dirs.items()):
        for f in api.list(k["id"]):
            if f["mimeType"] != L.FOLDER:
                acts.append("移出 %s/：%s" % (d, f["name"]))
                if not dry_run:
                    api.move(f["id"], gid, k["id"])
        if not dry_run and not L.confirm_empty(api, k["id"], tries=1, wait=1.0):
            acts.append("空日期目錄複查非空，保留：%s" % d)
            continue
        acts.append("空日期目錄移垃圾桶：%s" % d)
        if not dry_run:
            api.trash(k["id"])
    return acts


def normalize_genre(gid, api=None, dry_run=False, flat=False):
    """收斂單一片種目錄。flat＝序號頻道（不分日期，SerialFlatLaw）。→ 動作清單（人讀字串）。"""
    L = _L()
    api = L.Api if api is None else api
    kids = api.list(gid)
    dirs = {k["name"]: k for k in kids if k["mimeType"] == L.FOLDER and re.fullmatch(r"\d{6}", k["name"])}
    if flat:
        return L._flatten_genre(gid, dirs, api, dry_run)
    files = {}  # date -> [(file, parent_id)]
    for k in kids:
        if k["mimeType"] != L.FOLDER and L.date_of(k["name"]):
            files.setdefault(L.date_of(k["name"]), []).append((k, gid))
    for d, k in dirs.items():
        for f in api.list(k["id"]):
            if f["mimeType"] != L.FOLDER:
                files.setdefault(d, []).append((f, k["id"]))
    acts = []
    for d in sorted(set(files) | set(dirs)):
        fl = files.get(d, [])
        if len(fl) >= 2:
            did = dirs[d]["id"] if d in dirs else None
            for f, par in fl:
                if par == gid:
                    acts.append("移入 %s/：%s" % (d, f["name"]))
                    if not dry_run:
                        did = did or api.mkdir(d, gid)
                        api.move(f["id"], did, gid)
        else:
            for f, par in fl:
                if par != gid:
                    acts.append("移出 %s/：%s" % (d, f["name"]))
                    if not dry_run:
                        api.move(f["id"], gid, par)
            if d in dirs:
                if not dry_run and not L.confirm_empty(api, dirs[d]["id"], tries=1, wait=1.0):
                    acts.append("空日期目錄複查非空，保留：%s" % d)
                    continue
                acts.append("空日期目錄移垃圾桶：%s" % d)
                if not dry_run:
                    api.trash(dirs[d]["id"])
    return acts
