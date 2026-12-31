#!/usr/bin/env python3
"""drive_verify.py — UploadVerifyLaw（261120 i129）：有 layout 的個人影片目錄，上傳前定位、上傳後逐檔核對。

上傳前（PlaceLaw＋VersionLedgerLaw）：
  子目錄＝Drive 既有結構 {頻道}/{片種}/[{yyMMdd}/]：頻道／片種由發片帳本 route 判定；片種目錄下已有同日期目錄 → 直接放進去
  （仍由 drive_layout.normalize 收斂）；Drive 檔名不帶版號（版號記在帳本 slate.version）；本機檔名若帶 -v{版} 須與帳本相等，不符拒傳。
上傳後（逐檔核對）：Drive 檔名＝layout.namer 的 TitleName（缺標題＝本機檔名）、md5／大小＝帳本 remote_md5／remote_size（CompressLaw 壓縮版）≻ 本機原檔、未在垃圾桶、所在目錄＝{片種} 或其下 {日期} 目錄；任一不符 → 列為失敗（sync exit 4）。全過且 layout 設 recorder → 回寫帳本 Drive 位置。
用法：python3 drive_verify.py verify [FILE…] [--key KEY] [--status 狀態鍵] [--json] [--no-record]   （exit 0 全過｜4 有不符）
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import drive_layout as DL  # noqa: E402

NAME_VER = re.compile(r"-v(\d+)$", re.I)
TEMP_RE = re.compile(r"(?:^|[-_. ])(?:voice-sample|sample|test|draft|preview|trial|tmp|試聽|測試|草稿|樣本)(?=$|[-_. \d])", re.I)


def gws_meta(file_id):
    return DL._gws("get", {"fileId": file_id, "fields": "id,name,md5Checksum,size,parents,trashed,modifiedTime,videoMediaMetadata(durationMillis)",
                           "supportsAllDrives": True})


class Api:
    """可注入（測試用假物件取代）。"""
    meta = staticmethod(gws_meta)
    list = staticmethod(DL.gws_list)


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def name_version(name):
    """檔名 → 版號（-v{n}，變體標籤前）；無 → None。"""
    stem = Path(name).name
    stem = re.sub(r"\.(mp4|mov|mkv|webm)$", "", stem, flags=re.I)
    stem = stem.split(".", 1)[0]
    m = NAME_VER.search(stem)
    return int(m.group(1)) if m else None


def route_info(layout, path, runner=None):
    """→ {channel, genre, video, version, source, prepublish, gated}；同 drive_layout.route（含 PrepublishLaw）。"""
    return DL.route(layout, path, runner)


def place(layout, path, api=Api, runner=None):
    """上傳目的地 → {folder_id, genre_id, rel, info}；片種目錄下已有同日期目錄就直接放進去。"""
    info = route_info(layout, path, runner)
    if DL.status_mode(layout):   # StatusTreeLaw（i235）：新上傳進 {status_upload}/{頻道}/{片種}，扁平
        fid, rel = DL.status_folder(layout, DL.upload_status(layout), info["channel"], info["genre"],
                                    api if hasattr(api, "mkdir") else DL.Api)
        return {"folder_id": fid, "genre_id": fid, "rel": rel, "info": info}
    ch = layout["channels"][info["channel"]]
    g = ch["genres"][info["genre"]]
    if not g.get("folder_id"):   # LazyFolderLaw：有檔要放才建種類目錄（回寫登記表）
        DL.ensure_genre(layout, info["channel"], info["genre"], api if hasattr(api, "mkdir") else DL.Api)
    gid, rel, fid = g["folder_id"], "%s/%s" % (ch["name"], g["name"]), g["folder_id"]
    d = None if DL.is_flat(layout, info["channel"]) else DL.date_of(Path(path).name)   # SerialFlatLaw：序號頻道不進日期目錄
    if d:
        hit = next((k for k in api.list(gid) if k.get("mimeType") == DL.FOLDER and k.get("name") == d), None)
        if hit:
            fid, rel = hit["id"], rel + "/" + d
    return {"folder_id": fid, "genre_id": gid, "rel": rel, "info": info}


def precheck(info, path):
    """VersionLedgerLaw（261122）：Drive 檔名不帶版號，版號以發片帳本 slate.version 為準；
    本機檔名若帶 -v{版}（工作檔名）須與帳本相等。→ 錯誤字串或 None。"""
    name = Path(path).name
    if TEMP_RE.search(Path(name).stem):
        return None
    v = name_version(name)
    if v is not None and info.get("version") and int(info["version"]) != v:
        return ("版本號不符：本機檔名 v%d ≠ 帳本 v%s。以本機為準 → `video_slate.py version %s --set %d`（videos-contract skill）；"
                "以帳本為準 → 把檔名改成 -v%s") % (v, info["version"], info["video"], v, info["version"])
    return None


def verify_one(layout, path, file_id, api=Api, runner=None, local=None):
    """逐檔核對 → {path, file_id, drive_path, problems[], md5, size, ok, info}。local＝{md5,size} 免重算（測試）。"""
    p = Path(path)
    info = route_info(layout, path, runner)
    ch = layout["channels"][info["channel"]]
    g = ch["genres"][info["genre"]]
    probs = []
    try:
        m = api.meta(file_id)
    except Exception as e:  # noqa: BLE001
        return {"path": str(p), "file_id": file_id, "drive_path": None, "problems": ["Drive 查無或讀取失敗：%s" % e],
                "ok": False, "info": info}
    if local is None:   # CompressLaw：帳本有 remote_md5（Drive 放壓縮版）→ 呼叫端傳入；否則比本機原檔
        local = {"md5": md5(p), "size": p.stat().st_size} if p.is_file() else {}
    if m.get("trashed"):
        probs.append("在垃圾桶")
    want = DL.expected_name(layout, p, runner)   # NameLaw：有標題＝TitleName，否則本機檔名
    parents = m.get("parents") or []
    rsub = None   # ReviewFolderLaw：待審核子目錄內 `影片.mp4`（子目錄名＝TitleName 去副檔名）仍算同一部片的合規形態
    if DL.status_mode(layout) and Path(m.get("name") or "").stem == "影片" and parents:
        try:
            pm = api.meta(parents[0])
            if Path(want).stem == pm.get("name") and Path(m["name"]).suffix == Path(want).suffix:
                rsub, parents, want = pm["name"], pm.get("parents") or [], m["name"]
        except Exception:  # noqa: BLE001
            pass
    if m.get("name") != want:
        probs.append("檔名不符：Drive「%s」≠ 應為「%s」%s" % (m.get("name"), want, "（標題已補：跑 drive_rename.py titles）" if want != p.name else ""))
    if local.get("md5") and m.get("md5Checksum") != local["md5"]:
        probs.append("md5 不符（Drive 不是本機這版）")
    if local.get("size") is not None and str(m.get("size")) != str(local["size"]):
        probs.append("大小不符：Drive %s ≠ 本機 %s" % (m.get("size"), local["size"]))
    rel = "%s/%s" % (ch["name"], g["name"])
    if DL.status_mode(layout):   # StatusTreeLaw：任一狀態目錄下的 {頻道}/{片種} 皆算對（狀態歸位由 relocate 負責）
        rel = None
        for st in layout["status_dirs"]:   # 專屬資料夾在任何狀態都合規（FilmFolderLaw）
            fid, r = DL.status_folder(layout, st, info["channel"], info["genre"], api, create=False)
            if fid and fid in parents:
                rel = r
                break
        if rel and rsub:
            rel += "/" + rsub
        if rel is None:
            probs.append("所在目錄不對：應在 {狀態}/%s/%s（跑 drive_layout.py normalize 歸位）" % (ch["name"], g["name"]))
    elif not g.get("folder_id"):
        probs.append("所在目錄不對：應在 %s（目錄未建；跑 drive_upload.py migrate）" % rel)
        rel = None
    elif g["folder_id"] in parents:
        pass
    else:
        d = None if DL.is_flat(layout, info["channel"]) else DL.date_of(p.name)   # 日期＝本機工作檔名前 6 碼；序號頻道不分日期
        sub = next((k for k in api.list(g["folder_id"]) if k.get("mimeType") == DL.FOLDER and k.get("id") in parents), None)
        if sub and sub.get("name") == d:
            rel += "/" + d
        else:
            probs.append("所在目錄不對：應在 %s/%s（跨頻道／種類歸位跑 drive_upload.py migrate）" % (rel, "[%s/]" % d if d else ""))
            rel = None
    lv = name_version(p.name)   # 版號只在本機工作檔名；Drive 名不帶版號，內容一致性由上方 md5 保證
    if lv is not None and info.get("version") and lv != int(info["version"]):
        probs.append("本機檔名版號 v%s ≠ 帳本 v%s" % (lv, info["version"]))
    return {"path": str(p), "file_id": file_id, "drive_path": "%s/%s" % (rel, m.get("name")) if rel else None,
            "problems": probs, "ok": not probs, "md5": m.get("md5Checksum"), "size": m.get("size"), "info": info}


def verify_status(layout, status, ledger, api=Api, runner=None):
    """StatusTreeLaw 全量核對：列出狀態目錄（status＝in_review 等鍵）下 {頻道}/{片種} 的每個影片檔，對上傳帳本逐檔核對
    （名稱／md5／大小／所在目錄）；帳本無此 file_id → 列為不符。→ rows（同 verify_one）。"""
    rows, by_fid = [], {}
    # 同一 file_id 可有多筆帳本（舊路徑／舊版被取代者帶 trashed_at）：取「未收回」優先、再取 at 最新者，避免拿舊版 md5 比對現行雲端檔
    def rank(e):
        return (not e.get("trashed_at"), str(e.get("at") or ""))
    for p, e in (ledger.get("uploaded") or {}).items():
        if e.get("file_id") and (e["file_id"] not in by_fid or rank(e) >= rank(by_fid[e["file_id"]][1])):
            by_fid[e["file_id"]] = (p, e)
    for t in DL.tree_files(layout, api):
        if t["status"] != status or DL.is_sample(t["file"]["name"]):   # 樣片不進上傳帳本 uploaded，由 sync_samples 核對
            continue
        f = t["file"]
        hit = by_fid.get(f["id"])
        if not hit or not Path(hit[0]).is_file():
            rows.append({"path": f["name"], "file_id": f["id"], "drive_path": "%s/%s" % (t["where"], f["name"]),
                         "problems": ["上傳帳本查無此 file id（或本機原檔不在），無法核對"], "ok": False, "info": {}})
            continue
        p, e = hit
        local = {"md5": e["remote_md5"], "size": e.get("remote_size")} if e.get("remote_md5") else None
        rows.append(verify_one(layout, p, f["id"], api, runner, local))
    return rows


def record(layout, row, ts, runner=None):
    """核對通過 → layout.recorder 回寫帳本 Drive 位置（失敗只回錯誤字串，不擋）。"""
    cmd = layout.get("recorder")
    if not cmd or not row.get("ok"):
        return None
    args = [x.replace("{video}", row["info"]["video"]) for x in cmd.split()]
    args += ["--drive-path", row["drive_path"], "--file-id", row["file_id"], "--md5", row["md5"] or "",
             "--size", str(row["size"] or 0), "--verified", ts]
    try:
        r = (runner or subprocess.run)(args, capture_output=True, text=True, cwd=layout.get("cwd") or None, timeout=60)
        if r.returncode == 0:
            return None
        msg = (r.stderr or r.stdout or "recorder 失敗").strip()
        if "slate 無此片" in msg:   # 展示片／樣片／實驗片不在發片帳本 → 無 slate.drive 可回寫，不算回寫失敗（帳本指向本身正確）
            return None
        return msg[:200]
    except Exception as e:  # noqa: BLE001
        return str(e)


def render(rows):
    lines = []
    for r in rows:
        mark = "✔" if r["ok"] else "✖"
        lines.append("%s %s → %s%s" % (mark, Path(r["path"]).name, r.get("drive_path") or "?",
                                       "" if r["ok"] else "｜" + "；".join(r["problems"])))
    return "\n".join(lines)


def dest(entry, path, cwd, vapi=None, runner=None):
    """上傳目的 folder_id；有 layout → PlaceLaw＋VersionNameLaw（不符 raise，sync 列失敗）。"""
    lay = entry.get("layout")
    if not lay:
        return entry["folder_id"]
    pl = place(dict(lay, cwd=cwd), path, vapi or Api, runner)
    err = precheck(pl["info"], path)
    if err:
        raise RuntimeError(err)
    return pl["folder_id"]


def remote_name(entry, path, cwd, runner=None):
    """上傳用 Drive 檔名（NameLaw）：有 layout.namer 且有標題 → TitleName；否則本機檔名。"""
    lay = entry.get("layout")
    return DL.expected_name(dict(lay, cwd=cwd), path, runner) if lay else Path(path).name


def upload_to(uploader, entry, path, cwd, fid, vapi=None, runner=None, content=None, find=None):
    """PlaceLaw＋NameLaw 上傳一個目的地 → (file_id, Drive 名)；定位／取名一律依原檔 path，上傳內容＝content（CompressLaw 壓縮檔）≻ path；
    Drive 名＝內容檔名時不傳 name（相容舊 uploader 簽名）。"""
    rname, dst = remote_name(entry, path, cwd, runner), dest(entry, path, cwd, vapi, runner)
    if fid is None and find:   # SameNameLaw：同準發布名已在雲端 → 更新同一 file id
        fid = find(rname, dst)
    body = content or path
    return (uploader(body, dst, fid) if rname == Path(body).name else uploader(body, dst, fid, name=rname)), rname


def verify_entries(fs, ledger, keys, cwd, ts, paths=None, names=None, vapi=None, runner=None, write=True):
    """layout 登記下仍在雲端的帳本項（限 paths／names）逐檔核對；全過且 write → recorder 回寫。→ rows。"""
    rows = []
    for path, e in sorted(ledger["uploaded"].items()):
        ks = [k for k in (e.get("folders") or []) if k in keys and (fs.get(k) or {}).get("layout")]
        if not ks or e.get("trashed_at") or not e.get("file_id") or not Path(path).is_file():
            continue
        if paths is not None and path not in paths and (e.get("remote_name") or Path(path).name) not in (names or ()):
            continue
        lay = dict(fs[ks[0]]["layout"], cwd=cwd)
        local = {"md5": e["remote_md5"], "size": e.get("remote_size")} if e.get("remote_md5") else None
        row = verify_one(lay, path, e["file_id"], vapi or Api, runner, local)
        if row["ok"] and write:
            row["record_error"] = record(lay, row, ts, runner)
        rows.append(row)
    return rows


def after_upload(fs, ledger, keys, done, report, cwd, ts, real, vapi=None, runner=None):
    """sync 上傳＋normalize 後：本輪上傳者＋被 normalize 搬動者逐檔核對 → 不符者 [(item, err)]。"""
    if not done or not (real or vapi):
        return []
    moved = {x.rsplit("：", 1)[-1] for x in report.get("layout") or []}
    rows = verify_entries(fs, ledger, keys, cwd, ts, {it["path"] for it in done}, moved, vapi, runner)
    report["verified"] = rows
    by = {it["path"]: it for it in done}
    return [(by.get(r["path"]) or {"path": r["path"]}, "上傳後核對不符：" + "；".join(r["problems"])) for r in rows if not r["ok"]]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="drive_verify.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("verify")
    s.add_argument("files", nargs="*")
    s.add_argument("--key")
    s.add_argument("--repo-root", default=os.getcwd())
    s.add_argument("--json", action="store_true")
    s.add_argument("--no-record", action="store_true")
    s.add_argument("--status", help="全量核對 Drive 狀態目錄（status_dirs 鍵，如 in_review）下所有影片檔")
    a = ap.parse_args(argv)
    import drive_upload as D
    fs = D.folders()
    keys = {D.resolve_key(a.key, fs)} if a.key else {k for k, v in fs.items() if v.get("layout")}
    paths = ({str(Path(f).resolve()) for f in a.files} | {os.path.abspath(f) for f in a.files}) if a.files else None
    if a.status:
        key = next(iter(keys))
        lay = dict(fs[key]["layout"], cwd=str(D.main_root(a.repo_root)))
        if a.status not in (lay.get("status_dirs") or {}):
            print("狀態鍵不在 status_dirs：%s" % a.status, file=sys.stderr)
            return 2
        rows = verify_status(lay, a.status, D.load_ledger())
        print(json.dumps(rows, ensure_ascii=False) if a.json else (render(rows) or "（該狀態目錄無檔）"))
        return 4 if any(not r["ok"] for r in rows) else 0
    rows = verify_entries(fs, D.load_ledger(), keys, str(D.main_root(a.repo_root)), D.now(), paths, write=not a.no_record)
    if a.json:
        print(json.dumps(rows, ensure_ascii=False))
    else:
        print(render(rows) or "（無可核對項）")
        for r in rows:
            if r.get("record_error"):
                print("WARN 帳本回寫失敗 %s：%s" % (Path(r["path"]).name, r["record_error"]), file=sys.stderr)
    return 4 if any(not r["ok"] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
