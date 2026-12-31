#!/usr/bin/env python3
"""drive_guard.py — SecondCopyLaw：雲端檔移垃圾桶（或 _Recycle）前的唯一關卡。

規則：雲端是最終備份點，只能去重；雲端上沒有指紋相同的第二份，就不能刪。
規則（check 即時讀雲端判定，任一項不符或讀不到 → 擋，不當通過）：
  R1 檔案：另有一個 file id 不同、未在垃圾桶、同一擁有者、md5 與大小皆相同、不在 _Recycle 樹下的檔 → 准
  R2 唯一例外「影片舊版成片」：superseded_by＝同一支片的新版；兩者都在上傳帳本且 slug 相同、新版版號較大、
     新版即時讀回存在且 md5 與帳本（或本機原檔）相符 → 准。退回草稿、逐字稿、圖表、封面都不例外
  R3 「已封存」（改名前叫「舊版留存」）與另一個封存處「Archived」樹下的檔一律不清（即使有第二份）；夜間備份的「_舊版留存」同樣保護
  R4 資料夾：遞迴確認裡面沒有任何檔 → 准；Google 文件等沒有 md5 的檔 → 擋
  R5 一次只處理一個（檔鎖）：避免兩個程序各拿對方當第二份、同時刪掉兩份
第二份的來源＝呼叫端給的 twins ∪ 雲端同名搜尋（Drive 不能用 md5 搜尋；第二份檔名不同時要用 --twin 指明）。
所有放行都記到 ~/.cache/fos-media/cloud-trash.ndjson。
用法：python3 drive_guard.py check ID… [--twin ID] [--superseded-by ID]     只判定
      python3 drive_guard.py trash ID… [--twin ID] [--superseded-by ID]     判定通過才移垃圾桶（可還原）
exit：0＝全部通過｜3＝有被擋下的
"""
import argparse
import contextlib
import datetime
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

FOLDER = "application/vnd.google-apps.folder"
FIELDS = "id,name,mimeType,md5Checksum,size,trashed,parents,ownedByMe,owners(emailAddress)"
RECYCLE_DIR = "_Recycle"
OLD_ROOT = "6 - 已封存"                            # 現行目錄名（261224 使用者改名；同層「N - 名稱」）
OLD_ROOT_ALIASES = ("6 - 舊版留存", "舊版留存 | Old Versions")   # 改名前的名字（新→舊）：找得到就沿用，不另建一個
KEEP_RE = re.compile(r"^\s*(?:\d+\s*-\s*)?_?(?:已封存|舊版留存|Archived\b)", re.I)   # 保護判定：編號、底線、改名前後都算；寧可多保護，但名稱中段出現（「關於已封存」）不算
MAX_DEPTH = 30


class NoSecondCopy(RuntimeError):
    """沒有第二份（或無法確認）→ 不得移除。"""


def _gws(*a, **k):
    import drive_layout as DL
    return DL._gws(*a, **k)


def live(fid):
    """即時讀回；不存在 → None；其餘錯誤照拋。"""
    try:
        return _gws("get", {"fileId": fid, "fields": FIELDS, "supportsAllDrives": True})
    except RuntimeError as e:
        if "not found" in str(e).lower():
            return None
        raise


def _query(q):
    out, tok = [], None
    while True:
        p = {"q": q, "fields": "nextPageToken,files(%s)" % FIELDS, "pageSize": 200,
             "supportsAllDrives": True, "includeItemsFromAllDrives": True}
        if tok:
            p["pageToken"] = tok
        j = _gws("list", p)
        out += j.get("files", [])
        tok = j.get("nextPageToken")
        if not tok:
            return out


def children(fid):
    return _query("'%s' in parents and trashed=false" % fid)


def same_name(name):
    return _query("name = '%s' and trashed=false" % name.replace("\\", "\\\\").replace("'", "\\'"))


def ancestors(meta):
    """上層資料夾名稱（近→遠）。讀不到上層 → 拋例外（不能確認位置）。"""
    names, cur = [], meta
    if not meta.get("parents"):   # 單獨分享進來的檔看不到上層，不能確認是不是在已封存
        raise NoSecondCopy("看不到上層資料夾，無法確認位置")
    for _ in range(MAX_DEPTH):
        ps = cur.get("parents") or []
        if not ps:
            return names
        cur = live(ps[0])
        if cur is None:
            raise NoSecondCopy("讀不到上層資料夾，無法確認位置")
        names.append(cur.get("name") or "")
    raise NoSecondCopy("資料夾層數過深，無法確認位置")


def _under(meta, prefix):
    return any(n.startswith(prefix) for n in ancestors(meta))


def is_keep(name):
    """「已封存」目錄名（含編號前綴、底線與改名前的「舊版留存」）。"""
    return bool(KEEP_RE.match(name or ""))


def _folder_empty(fid, depth=0):
    if depth > MAX_DEPTH:
        return False
    return all(k.get("mimeType") == FOLDER and _folder_empty(k["id"], depth + 1) for k in children(fid))


def _owner(m):
    return ((m.get("owners") or [{}])[0]).get("emailAddress") or ("me" if m.get("ownedByMe") else None)


def _same_owner(meta, cand):
    """第二份須與要刪的檔同一擁有者（登入帳號可能不是擁有者）：別人的檔隨時可能被對方刪掉，不算備份。"""
    return bool(_owner(cand)) and _owner(cand) == _owner(meta)


def is_twin(meta, cand):
    return bool(cand and cand.get("id") != meta["id"] and not cand.get("trashed") and _same_owner(meta, cand)
                and meta.get("md5Checksum") and cand.get("md5Checksum") == meta["md5Checksum"]
                and cand.get("size") == meta.get("size"))


def _version(path):
    import drive_topic as DT
    n = DT.vout_version(path)
    return DT.topic_of(path)["rank"] if n is None else n


def _work_dir(path):
    """製作目錄 resources/{slug} → slug；不在此結構 → 檔案所在目錄。"""
    ps = Path(path).parts
    return ps[ps.index("resources") + 1] if "resources" in ps[:-2] else str(Path(path).parent)


def _md5(path):
    import drive_verify as DV
    return DV.md5(path)


def newer_version_ok(meta, new_fid, ledger=None):
    """R2：→ (准否, 理由)。"""
    import drive_layout as DL
    if ledger is None:
        import drive_upload as D
        ledger = D.load_ledger()
    by = {}
    for p, e in (ledger.get("uploaded") or {}).items():
        if e.get("file_id") in (meta["id"], new_fid) and not e.get("trashed_at"):
            by.setdefault(e["file_id"], []).append((p, e))
    if new_fid == meta["id"] or len(by.get(meta["id"], [])) != 1 or len(by.get(new_fid, [])) != 1:
        return False, "上傳帳本對不出新舊兩版"
    (op, _), (np, ne) = by[meta["id"]][0], by[new_fid][0]
    if DL.base_slug(op) != DL.base_slug(np) or _work_dir(op) != _work_dir(np):
        return False, "新舊檔不是同一支片"
    if not _version(np) > _version(op):
        return False, "取代者的版號沒有比較新"
    new = live(new_fid)
    if not new or new.get("trashed"):
        return False, "新版不在雲端"
    if not all(str(m.get("mimeType") or "").startswith("video/") for m in (meta, new)):
        return False, "不是影片成片"
    want = ne.get("remote_md5") or (_md5(np) if Path(np).is_file() else None)
    if not want or new.get("md5Checksum") != want:
        return False, "新版讀回的指紋與帳本不符"
    if _under(new, RECYCLE_DIR):
        return False, "新版在 _Recycle"
    return True, "影片舊版成片，新版已讀回：%s" % new.get("name")


def check(fid, twins=(), superseded_by=None, ledger=None):
    """→ {ok, id, name, why, twin?, gone?}；讀取失敗也回 ok=False。"""
    out = {"ok": False, "id": fid, "name": None}
    try:
        meta = live(fid)
        if meta is None or meta.get("trashed"):
            return dict(out, ok=True, gone=True, why="已不在雲端或已在垃圾桶")
        out.update(name=meta.get("name"), md5=meta.get("md5Checksum"), size=meta.get("size"))
        if is_keep(meta.get("name")) or any(map(is_keep, ancestors(meta))):
            return dict(out, why="在「已封存」裡，一律不清")
        if meta.get("mimeType") == FOLDER:
            ok = _folder_empty(fid)
            return dict(out, ok=ok, why="空資料夾" if ok else "資料夾裡還有檔案")
        note = "雲端查無指紋相同的第二份"
        if superseded_by:
            ok, why = newer_version_ok(meta, superseded_by, ledger)
            if ok:
                return dict(out, ok=True, why=why, twin=superseded_by)
            note = "%s；舊版例外不成立：%s" % (note, why)
        if not meta.get("md5Checksum"):
            return dict(out, why="這個檔沒有指紋可比（例如 Google 文件）")
        for cand in dict.fromkeys([*twins, *(c["id"] for c in same_name(meta["name"]))]):
            cand = live(cand) if cand != fid else None   # 逐一即時重讀：搜尋結果可能還沒更新
            if not is_twin(meta, cand):
                continue
            try:
                usable = not _under(cand, RECYCLE_DIR)
            except NoSecondCopy as e:   # 這個候選看不到位置 → 不採用，繼續看下一個
                note = "有指紋相同的檔，但%s" % e
                continue
            if usable:
                return dict(out, ok=True, why="另有指紋相同的一份：%s" % cand.get("name"), twin=cand["id"])
        return dict(out, why=note)
    except Exception as e:  # noqa: BLE001  讀不到＝不能確認＝擋
        return dict(out, why="無法確認：%s" % e)


def _state_dir():
    d = Path(os.environ.get("DRIVE_GUARD_DIR") or Path.home() / ".cache" / "fos-media")
    d.mkdir(parents=True, exist_ok=True)
    return d


@contextlib.contextmanager
def _lock():
    import fcntl
    with open(_state_dir() / "cloud-trash.lock", "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def trash(fid, twins=(), superseded_by=None, ledger=None):
    """判定通過才移垃圾桶（可還原）；擋下 → NoSecondCopy。→ check 結果。"""
    with _lock():
        v = check(fid, twins, superseded_by, ledger)
        if not v["ok"]:
            raise NoSecondCopy("不移除 %s：%s" % (v.get("name") or fid, v["why"]))
        if v.get("gone"):
            return v
        with open(_state_dir() / "cloud-trash.ndjson", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(dict(v, at=datetime.datetime.now().astimezone().isoformat(timespec="seconds")), ensure_ascii=False) + "\n")
        try:
            j = _gws("update", {"fileId": fid, "fields": "id,trashed", "supportsAllDrives": True}, {"trashed": True})
        except RuntimeError as e:
            if "not found" in str(e).lower():
                return v
            raise
        if not j.get("trashed"):
            raise RuntimeError("gws trash 失敗")
        return v


def dropper(api, rows, acts, held, hold, dry_run, on_trashed):
    """relocate 用：→ drop(row, why, st)。移得掉 → 記帳、列動作；沒有第二份 → 留在原位並列入 held。
    hold（trash_hold）→ 同樹沒有相同指紋者直接留下，不逐支查雲端。"""
    by_md5 = {}
    for r in rows:
        if r["file"].get("md5Checksum"):
            by_md5.setdefault(r["file"]["md5Checksum"], []).append(r["file"]["id"])

    def drop(row, why, st):
        f = row["file"]
        twins = [i for i in by_md5.get(f.get("md5Checksum"), []) if i != f["id"]]
        if hold and not twins:
            held.append(row)
            return
        if not dry_run:
            try:
                api.trash(f["id"], **({"twins": twins} if twins else {}))
            except NoSecondCopy:
                held.append(row)
                return
            on_trashed(f["id"], st)
        acts.append("移垃圾桶（%s）：%s/%s" % (why, row["where"], f["name"]))
    return drop


def main(argv=None):
    ap = argparse.ArgumentParser(description="雲端移除前檢查第二份（SecondCopyLaw）")
    ap.add_argument("cmd", choices=["check", "trash"])
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--twin", action="append", default=[], help="第二份的 file id（檔名不同時必填）")
    ap.add_argument("--superseded-by", help="影片舊版成片：同一支片新版的 file id")
    a = ap.parse_args(argv)
    bad = 0
    for i in a.ids:
        try:
            v = (check if a.cmd == "check" else trash)(i, a.twin, a.superseded_by)
        except RuntimeError as e:
            v = {"ok": False, "id": i, "why": str(e)}
        bad += not v["ok"]
        print(json.dumps(v, ensure_ascii=False))
    return 3 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
