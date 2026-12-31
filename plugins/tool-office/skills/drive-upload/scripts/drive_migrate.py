#!/usr/bin/env python3
"""drive_migrate.py — CompressLaw＋既有檔遷移入口（261122）。

CompressLaw：
  layout.compressor（命令字串，{src}／{out} 代入；例 video-package `media_backup.py compress {src} --out-dir {out} --json`）
  → stdout JSON {path, note, encode, compressed}；Drive 只放壓縮版，原檔只留 KC videos；檔名永不帶 .av1。
  壓縮失敗／不划算（compressed:false）→ 仍上傳原檔，帳本 encode 記原因。

migrate（`drive_upload.py migrate [--key K] [--dry-run] [--json]`；冪等可重跑）逐檔：
  ① compress：帳本該檔 encode 為空（＝當初傳原檔）→ compressor 壓縮後以同一 file id 就地更新內容（連結不變）並補帳
  ② move：ChannelByLedgerLaw 該在的 {頻道}/{種類} ≠ 現在所在 → 移動改 parent（路由來源＝fallback 的未知片不動）
  ③ rename：Drive 名 ≠ namer 應有名（TitleName）→ 就地改名
  最後 normalize 收斂日期目錄，再 prune_empty 收回空種類／日期目錄（LazyFolderLaw）。dry-run 只列每檔將做的動作。
"""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import drive_layout as DL


def compress_via(layout, path, out_dir, runner=None):
    """layout.compressor 壓縮 → dict(path, note, encode, compressed)；無 compressor／非影片 → None；失敗 → compressed False 指回原檔。"""
    cmd = layout.get("compressor")
    if not cmd or Path(path).suffix.lower() not in DL.VIDEO_EXT:
        return None
    try:
        r = (runner or subprocess.run)(DL.cmd_args(cmd, src=str(path), out=str(out_dir)), capture_output=True, text=True,
                                       cwd=layout.get("cwd") or None, timeout=7200)
        out = r.stdout or ""
        j = json.loads(out[out.find("{"):]) if r.returncode == 0 and "{" in out else None
    except Exception as e:  # noqa: BLE001
        return {"path": str(path), "note": "壓縮失敗：%s" % e, "encode": "壓縮失敗：%s" % e, "compressed": False}
    if not j or not j.get("path") or not Path(j["path"]).is_file():
        why = "壓縮失敗：%s" % ((getattr(r, "stderr", "") or out or "無輸出").strip()[-200:])
        return {"path": str(path), "note": why, "encode": why, "compressed": False}
    comp = bool(j.get("compressed")) and Path(j["path"]).resolve() != Path(path).resolve()
    enc = j.get("encode") or j.get("note") or ""
    return {"path": j["path"] if comp else str(path), "note": j.get("note") or enc, "encode": enc, "compressed": comp}


def remote_fields(res, md5fn):
    """壓縮結果 → 帳本欄位（remote_md5／remote_size 為 Drive 上那份的 md5／大小）。"""
    p = Path(res["path"])
    return {"remote_md5": md5fn(p), "remote_size": p.stat().st_size, "encode": res["encode"], "compressed": res["compressed"]}


class Api:
    """可注入（測試用假物件取代）。"""
    list = staticmethod(DL.gws_list)
    move = staticmethod(DL.gws_move)
    mkdir = staticmethod(DL.gws_mkdir)
    trash = staticmethod(DL.gws_trash)

    @staticmethod
    def rename(fid, name):
        import drive_rename
        return drive_rename.gws_rename(fid, name)

    @staticmethod
    def upload(path, folder, fid, name=None):
        import drive_upload
        return drive_upload.gws_upload(path, folder, fid, name=name)


def walk(layout, lister):
    """layout 整棵樹的檔 → [(where, file, genre_folder_id, parent_id)]（片種目錄＋其下日期目錄）。"""
    out = []
    for ch in layout["channels"].values():
        for ge in ch["genres"].values():
            base = "%s/%s" % (ch["name"], ge["name"])
            if not ge.get("folder_id"):   # LazyFolderLaw：未建跳過
                continue
            for f in lister(ge["folder_id"]):
                if f["mimeType"] == DL.FOLDER:
                    out += [("%s/%s" % (base, f["name"]), g, ge["folder_id"], f["id"]) for g in lister(f["id"])
                            if g["mimeType"] != DL.FOLDER]
                else:
                    out.append((base, f, ge["folder_id"], ge["folder_id"]))
    return out


def resolve_src(layout, name, runner=None):
    """Drive 上沒入帳的 TitleName → 主檔 stem＋.mp4（layout.resolver，`video_title.py slug {name}`）；查無 → Drive 名本身。"""
    cmd = layout.get("resolver")
    if cmd and DL.TITLE_RE.match(name):
        try:
            r = (runner or subprocess.run)(DL.cmd_args(cmd, name=name), capture_output=True, text=True,
                                           cwd=layout.get("cwd") or None, timeout=60)
            s = (r.stdout or "").strip()
            if r.returncode == 0 and s:
                return s + Path(name).suffix
        except Exception:  # noqa: BLE001
            pass
    return name


def plan(layout, ledger, api=Api, runner=None, compress=True):
    """→ [{where, id, name, src, ledger_path, acts:[compress|move|rename], to, new_name, why}]。"""
    by_id = {e.get("file_id"): p for p, e in (ledger.get("uploaded") or {}).items()
             if e.get("file_id") and not e.get("trashed_at")}
    rows = []
    for where, f, gid, par in walk(layout, api.list):
        lp = by_id.get(f["id"])
        src = lp if lp and lp.lower().endswith(tuple(DL.VIDEO_EXT)) else resolve_src(layout, f["name"], runner)
        row = {"where": where, "id": f["id"], "name": f["name"], "src": src, "ledger_path": lp, "acts": [], "parent": par}
        e = (ledger["uploaded"].get(lp) or {}) if lp else {}
        if compress and lp and not e.get("encode") and layout.get("compressor") and Path(lp).is_file() \
                and Path(lp).suffix.lower() in DL.VIDEO_EXT:
            row["acts"].append("compress")
        info = DL.route(layout, src, runner)
        ch = layout["channels"][info["channel"]]
        want_gid = ch["genres"][info["genre"]].get("folder_id")
        if want_gid != gid and info["source"] != "fallback":   # 帳本查無的未知片（fallback）不搬，免誤歸實驗
            row["acts"].append("move")
            row["to"], row["to_key"] = want_gid, (info["channel"], info["genre"])
            row["to_label"] = "%s/%s%s" % (ch["name"], ch["genres"][info["genre"]]["name"], "" if want_gid else "（目錄未建，搬移時建立）")
            row["why"] = "路由 %s" % info["source"]
        want = row["want"] = DL.expected_name(layout, src, runner)
        if DL.TITLE_RE.match(want) and want != f["name"]:
            row["acts"].append("rename")
            row["new_name"] = want
        rows.append(row)
    return dedupe(rows, bool(layout.get("trash_hold")))


def dedupe(rows, hold=False):
    """SupersedeLaw（同片只留最新版，使用者 261122）：同應有名的多檔中有入帳者 → 其餘未入帳舊版改為 trash（可還原），不改名不搬；
    hold（TrashHoldLaw）→ 舊版留在原位、不動。"""
    tracked = {r["want"] for r in rows if r.get("ledger_path") and DL.TITLE_RE.match(r.get("want") or "")}
    for r in rows:
        if not r.get("ledger_path") and r.get("want") in tracked:
            r["acts"], r["why"] = ([], "同片舊版，留在原位（trash_hold）") if hold else (["trash"], "同片舊版（已有入帳的現行版）")
            r.pop("new_name", None)
    return rows


def apply(layout, ledger, rows, api=Api, runner=None, md5fn=None, now=None):
    """執行 plan 列 → 每列補 status（done｜failed: …）；回 ledger 是否變更。"""
    import drive_verify as DV
    md5fn = md5fn or DV.md5
    changed = False
    for row in rows:
        if not row["acts"]:
            continue
        try:
            if "compress" in row["acts"]:
                tmp = Path(tempfile.mkdtemp(prefix="drive-compress-"))
                try:
                    res = compress_via(layout, row["ledger_path"], tmp, runner)
                    if res["compressed"]:
                        if layout.get("trash_hold"):
                            DL.keep_revision(row["id"])
                        api.upload(res["path"], row["parent"], row["id"], name=row.get("new_name") or row["name"])
                        if "rename" in row["acts"]:
                            row["acts"].remove("rename")   # 同一 file id 更新內容時已一併對齊應有名
                    if res["compressed"] or not res["encode"].startswith("壓縮失敗"):
                        ledger["uploaded"][row["ledger_path"]].update(remote_fields(res, md5fn), at=now or "")
                        changed = True
                    else:
                        raise RuntimeError(res["encode"])
                finally:
                    shutil.rmtree(tmp, ignore_errors=True)
            if "trash" in row["acts"]:
                api.trash(row["id"])
            if "move" in row["acts"]:
                to = row["to"] or DL.ensure_genre(layout, *row["to_key"], api=api if hasattr(api, "mkdir") else DL.Api)
                api.move(row["id"], to, row["parent"])
            if "rename" in row["acts"]:
                api.rename(row["id"], row["new_name"])
                for e in ledger["uploaded"].values():
                    if e.get("file_id") == row["id"]:
                        e["remote_name"] = row["new_name"]
                        changed = True
            row["status"] = "done"
        except Exception as e:  # noqa: BLE001
            row["status"] = "failed: %s" % e
    return changed


def render(key, rows, norm):
    lab = {"compress": "壓縮換內容", "move": "搬移", "rename": "改名", "trash": "移垃圾桶"}
    lines = []
    for r in rows:
        if not r["acts"]:
            continue
        det = []
        for a in r["acts"]:
            if a == "move":
                det.append("搬移 → %s（%s）" % (r["to_label"], r["why"]))
            elif a == "trash":
                det.append("移垃圾桶（%s）" % r["why"])
            elif a == "rename":
                det.append("改名 → %s" % r.get("new_name"))
            else:
                det.append(lab[a])
        st = r.get("status", "dry-run")
        lines.append("%s %s｜%s/%s：%s" % ("→" if st == "dry-run" else ("✔" if st == "done" else "✖"), key, r["where"], r["name"],
                                          "；".join(det) + ("" if st in ("dry-run", "done") else "｜" + st)))
    cnt = {a: sum(a in r["acts"] for r in rows) for a in lab}
    lines.append("= %s：共 %d 檔；壓縮 %d、搬移 %d、改名 %d、舊版移垃圾桶 %d、不動 %d" % (
        key, len(rows), cnt["compress"], cnt["move"], cnt["rename"], cnt["trash"], sum(not r["acts"] for r in rows)))
    lines += ["  normalize：%s" % x for x in norm]
    return "\n".join(lines)


def run(D, args):
    """drive_upload.py migrate 進入點（D＝drive_upload 模組）。→ exit code。"""
    fs = D.folders()
    keys = [D.resolve_key(args.key, fs)] if args.key else [k for k, v in fs.items() if v.get("layout")]
    ledger, out, bad = D.load_ledger(), [], 0
    for k in keys:
        if not k or not (fs.get(k) or {}).get("layout"):
            print("查無 layout 登記：%s" % args.key)
            return 3
        lay = dict(fs[k]["layout"], cwd=str(D.main_root(args.repo_root)))
        rows = plan(lay, ledger, compress=not getattr(args, "no_compress", False))   # --no-compress：先只改名／搬位置（使用者 261122：名稱位置先對，壓縮後就地換）
        live = sum(1 for e in (ledger.get("uploaded") or {}).values()
                   if k in (e.get("folders") or []) and e.get("file_id") and not e.get("trashed_at"))
        if not rows and live:   # EmptyGuard：帳上有雲端檔卻列到 0 檔＝列檔失真，不清目錄
            print("✖ %s：帳本有 %d 支雲端檔但 Drive 列到 0 檔（列檔失真），本次不 normalize／prune，請稍後重跑" % (k, live))
            bad += 1
            continue
        if not args.dry_run:
            if apply(lay, ledger, rows, now=D.now()):
                D.save_ledger(ledger)
        norm = DL.normalize(lay, dry_run=args.dry_run)
        empty = DL.prune_empty(lay, dry_run=args.dry_run)   # LazyFolderLaw：最後收回空種類／日期目錄
        norm += ["%s %s（%s）%s" % (r["action"], r["name"], r["reason"], r["url"] or "") for r in empty
                 if r["action"] in ("trash", "would-trash")]
        bad += sum(str(r.get("status", "")).startswith("failed") for r in rows)
        out.append((k, rows, norm))
    if args.json:
        print(json.dumps([{"key": k, "rows": [{x: r.get(x) for x in ("where", "id", "name", "src", "acts", "to_label", "why",
                                                                        "new_name", "status")} for r in rows],
                           "normalize": n} for k, rows, n in out], ensure_ascii=False))
    else:
        print("\n".join(render(k, rows, n) for k, rows, n in out))
    return 4 if bad else 0
