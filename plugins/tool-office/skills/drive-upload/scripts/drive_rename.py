#!/usr/bin/env python3
"""drive_rename.py — RenameLaw（261120 i111）：Drive 同一 file id 就地改名＋本機改名＋drive_upload 帳本同步（不重傳）。

用法：python3 drive_rename.py OLD_PATH NEW_PATH     （exit 0 成功｜4 帳本查無可改名的雲端檔或 gws 失敗）
      python3 drive_rename.py titles [--key K] [--dry-run] [--json]
          TitleRenameLaw（261122）：依影片主檔 title_zh／title_en 批次把 Drive 檔名改成 `{yyMMdd} - {中} | {英}.mp4`；
          掃 layout 整棵樹（片種目錄＋日期目錄），每檔以 layout.namer 取應有名，不同才就地改名（同一 file id、不重傳、不動位置）；
          無標題者略過並列為「待補標題」；已是正確名者不動；可重跑。exit 0 完成｜4 有改名失敗。
SSOT＝drive-upload SKILL.md RenameLaw；登記／帳本讀寫沿用 drive_upload（同一帳本）。
"""
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from drive_account import account, for_folders, gws_env  # noqa: E402
from drive_upload import load_ledger, save_ledger  # noqa: E402


def gws_rename(file_id, new_name):
    """Drive 就地改名（files.update name；同一 file id、不重傳、保留 revision 與分享連結）。"""
    r = subprocess.run(["gws", "drive", "files", "update", "--params",
                        json.dumps({"fileId": file_id, "fields": "id,name", "supportsAllDrives": True}),
                        "--json", json.dumps({"name": new_name}, ensure_ascii=False)], capture_output=True, text=True, timeout=120, env=gws_env())
    try:
        j = json.loads(r.stdout[r.stdout.find("{"):]) if "{" in r.stdout else {}
    except ValueError:
        j = {}
    if r.returncode or j.get("error") or j.get("name") != new_name:
        raise RuntimeError((j.get("error") or {}).get("message") or r.stderr.strip()[:300] or "gws rename 失敗")
    return j["name"]


def _norm(p, ledger):
    """路徑正規化（i119）：帳本登記絕對真實路徑；repo 內 .ai-core/ 符號連結或相對路徑一律 realpath 後再查。"""
    p = str(p)
    if p in ledger["uploaded"]:
        return p
    return str(Path(p).expanduser().resolve())


def rename_file(old, new, renamer=None, ledger=None):
    """RenameLaw：本機 old→new（new 已存在則只動雲端與帳本）＋雲端同一 file id 改名＋帳本鍵／remote_name／superseded_by 同步。
    只處理帳本有 file_id 且未入垃圾桶的檔（work 目錄的舊版同樣就地改名、不收回）。→ dict(file_id, remote_name)。"""
    renamer = renamer or gws_rename
    ledger = ledger if ledger is not None else load_ledger()
    old, new = _norm(old, ledger), _norm(new, ledger)
    ent = ledger["uploaded"].get(old)
    if ent is None and new in ledger["uploaded"]:
        ent = ledger["uploaded"][new]  # 重跑：帳本已搬，仍確認雲端名
        old = new
    if not ent or not ent.get("file_id") or ent.get("trashed_at"):
        raise RuntimeError("帳本查無可改名的雲端檔：%s" % old)
    name = Path(new).name
    import drive_upload as D
    with account(for_folders(D.folders(), ent.get("folders"))):
        renamer(ent["file_id"], name)
    if old != new:
        if Path(old).exists() and not Path(new).exists():
            Path(old).rename(new)
        ledger["uploaded"][new] = dict(ledger["uploaded"].pop(old), remote_name=name)
        for v in ledger["uploaded"].values():
            if v.get("superseded_by") == old:
                v["superseded_by"] = new
    else:
        ent["remote_name"] = name
    save_ledger(ledger)
    return {"file_id": ent["file_id"], "remote_name": name}


def _walk_files(layout, lister):
    """layout 整棵樹的檔（片種目錄＋其下日期目錄）→ [(路徑標籤, file dict)]。"""
    import drive_layout as DL
    if DL.status_mode(layout):   # StatusTreeLaw：{狀態}/{頻道}/{片種} 樹與舊樹都要掃（否則狀態樹內的檔永遠核不到標題）
        api = type("A", (), {"list": staticmethod(lister)})
        return [(r["where"], r["file"]) for r in DL.tree_files(layout, api) if not DL.review_sub(r) and not DL.is_sample(r["file"]["name"])]   # ReviewFolderLaw：待審核子目錄（影片／封面短名）由 relocate 依 TitleName 換子目錄名，不走 titles 改名
    out = []
    for ch in layout["channels"].values():
        for ge in ch["genres"].values():
            base = "%s/%s" % (ch["name"], ge["name"])
            if not ge.get("folder_id"):   # LazyFolderLaw：未建跳過
                continue
            for f in lister(ge["folder_id"]):
                if f["mimeType"] == DL.FOLDER:
                    out += [("%s/%s" % (base, f["name"]), g) for g in lister(f["id"]) if g["mimeType"] != DL.FOLDER]
                else:
                    out.append((base, f))
    return out


def title_plan(layout, lister=None, runner=None, ledger=None):
    """→ (renames[(where, file, new_name)], pending[(where, file)], ok_count)。
    應有名來源：① 帳本中 file_id 對應的本機路徑（涵蓋「改標題」）② 否則以 Drive 現名反推 stem 給 namer（涵蓋舊工作檔名）。"""
    import drive_layout as DL
    lister = lister or DL.gws_list
    by_id = {e.get("file_id"): p for p, e in ((ledger or {}).get("uploaded") or {}).items() if e.get("file_id")}
    ren, pend, ok = [], [], 0
    for where, f in _walk_files(layout, lister):
        src = by_id.get(f["id"]) or f["name"]
        want = DL.expected_name(layout, src if str(src).lower().endswith(".mp4") else f["name"], runner)
        if DL.TITLE_RE.match(want):
            if want == f["name"]:
                ok += 1
            else:
                ren.append((where, f, want))
        elif DL.TITLE_RE.match(f["name"]):
            ok += 1       # namer 查不到（主檔改名／缺標題）但 Drive 已是標題名 → 不動
        else:
            pend.append((where, f))
    return ren, pend, ok


def cmd_titles(a):
    import drive_layout as DL
    import drive_upload as D
    fs = D.folders()
    keys = [D.resolve_key(a.key, fs)] if a.key else [k for k, v in fs.items() if v.get("layout")]
    ledger, bad, res = D.load_ledger(), 0, []
    for k in keys:
        lay = dict(fs[k]["layout"], cwd=str(D.main_root(a.repo_root)))
        ren, pend, ok = title_plan(lay, ledger=ledger)
        for where, f, new in ren:
            row = {"key": k, "where": where, "id": f["id"], "old": f["name"], "new": new, "status": "dry-run" if a.dry_run else "renamed"}
            if not a.dry_run:
                try:
                    gws_rename(f["id"], new)
                    for p, e in ledger["uploaded"].items():
                        if e.get("file_id") == f["id"]:
                            e["remote_name"] = new
                            try:   # SourceMapLaw：記本機原檔＋舊雲端名（失敗不擋改名）
                                import drive_album as DA
                                DA.record_source(fs[k]["layout"], f["id"], new, p, prev=f["name"])
                            except Exception as x:  # noqa: BLE001
                                row["source_map"] = "failed: %s" % x
                except Exception as e:  # noqa: BLE001
                    row["status"], bad = "failed: %s" % e, bad + 1
            res.append(row)
        res += [{"key": k, "where": w, "id": f["id"], "old": f["name"], "new": None, "status": "待補標題"} for w, f in pend]
        res.append({"key": k, "status": "already-ok", "count": ok})
    if not a.dry_run and any(r.get("status") == "renamed" for r in res):
        D.save_ledger(ledger)
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        for r in res:
            if r["status"] == "already-ok":
                print("= %s：已是標題名 %d 檔" % (r["key"], r["count"]))
            elif r["status"] == "待補標題":
                print("… 待補標題：%s/%s" % (r["where"], r["old"]))
            else:
                print("%s %s/%s → %s" % ("✔" if r["status"] == "renamed" else ("→" if r["status"] == "dry-run" else "✖"), r["where"], r["old"], r["new"]),
                      "" if r["status"] in ("renamed", "dry-run") else r["status"])
    return 4 if bad else 0


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if a and a[0] == "titles":
        import argparse
        ap = argparse.ArgumentParser(prog="drive_rename.py titles")
        ap.add_argument("--key")
        ap.add_argument("--repo-root", default=os.getcwd())
        ap.add_argument("--dry-run", action="store_true")
        ap.add_argument("--json", action="store_true")
        return cmd_titles(ap.parse_args(a[1:]))
    if len(a) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        r = rename_file(a[0], a[1])
    except Exception as e:  # noqa: BLE001
        print("✖ rename：%s" % e, file=sys.stderr)
        return 4
    print("✔ %s → %s（file id %s）" % (Path(a[0]).name, r["remote_name"], r["file_id"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
