#!/usr/bin/env python3
"""Web ADE 交接快照、回收與封存。"""
import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from fnmatch import fnmatchcase
from pathlib import Path
from tempfile import NamedTemporaryFile
from unittest.mock import patch

CLAUDE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(CLAUDE / "skills/drive-upload/scripts"))
import drive_guard
from drive_account import account, gws_env
from drive_verify import md5

FOLDER = drive_guard.FOLDER
FIELDS = "id,name,mimeType,md5Checksum,size,parents,trashed"
STATES = ("merged", "rejected", "tracked", "recorded")
SNAPSHOT = "fos_center_snapshot.md"
SECRET = re.compile(r"(?i)((?:password|passwd|secret|token|api[_-]?key|密碼|金鑰)\s*[:=：]\s*)\S+|\b(?:sk-|ghp_|gho_|AIza|ya29\.)[\w.-]{8,}")


def mask(text):
    return SECRET.sub(lambda m: (m.group(1) or "") + "<REDACTED>", text)


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        staged = Path(tmp.name)
        try:
            json.dump(data, tmp, ensure_ascii=False, indent=2)
            tmp.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)


def gws(method, params, body=None, *, cwd=None, extra=()):
    cmd = ["gws", "drive", "files", method, "--params", json.dumps(params)]
    if body is not None:
        cmd += ["--json", json.dumps(body, ensure_ascii=False)]
    result = subprocess.run(cmd + list(extra), cwd=cwd, env=gws_env(), capture_output=True,
                            text=True, timeout=600)
    require(result.returncode == 0, f"gws {method} 失敗（exit {result.returncode}）")
    return {} if params.get("alt") == "media" else json.loads(result.stdout)


def name_part(name):
    require(name not in ("", ".", "..") and not any(c in name for c in "/\\\x00"),
            f"無效路徑名稱 {name!r}")
    return name


class Drive:
    def __init__(self, call):
        self.call = call

    def __call__(self, method, params, body=None, **options):
        params = dict(params, supportsAllDrives=True)
        if method == "list":
            params["fields"] = "incompleteSearch," + params["fields"]
        try:
            response = self.call(method, params, body, **options)
        except RuntimeError as exc:
            # guard 視 not found 為已移除，交接流程遇 API 錯誤一律中止。
            raise RuntimeError(f"Drive {method} 失敗") from exc
        require(isinstance(response, dict) and "error" not in response, f"gws {method} 回應有誤")
        if method == "list":
            require(isinstance(response.get("files"), list) and not response.get("incompleteSearch"),
                    "Drive 清單不完整")
        return response

    def get(self, fid):
        return self("get", {"fileId": fid, "fields": FIELDS})

    def children(self, parent):
        escaped = parent.replace("\\", "\\\\").replace("'", "\\'")
        params = {"q": f"'{escaped}' in parents and trashed=false", "pageSize": 200,
                  "fields": f"nextPageToken,files({FIELDS})",
                  "includeItemsFromAllDrives": True}
        seen = set()
        while True:
            page = self("list", params)
            yield from page["files"]
            token = page.get("nextPageToken")
            if not token:
                break
            require(token not in seen, "Drive 分頁重複")
            seen.add(token)
            params["pageToken"] = token

    def download(self, fid, dest):
        self("get", {"fileId": fid, "alt": "media"}, cwd=dest.parent, extra=("--output", "./" + dest.name))

    def named(self, parent, name):
        return [row for row in self.children(parent) if row["name"] == name]

    def folder(self, parent, name):
        matches = self.named(parent, name)
        if matches:
            require(len(matches) == 1 and matches[0]["mimeType"] == FOLDER, f"目錄名稱衝突 {name}")
            return matches[0]["id"]
        return self("create", {"fields": "id"},
                    {"name": name, "mimeType": FOLDER, "parents": [parent]})["id"]

    def tree(self, root):
        files, folders, paths, ids = [], [], set(), {root}

        def walk(parent, prefix):
            for item in sorted(self.children(parent), key=lambda row: row["name"]):
                relpath = prefix + name_part(item["name"])
                fid = item["id"]
                require(relpath not in paths and fid not in ids, f"Drive 路徑或 ID 重複 {relpath}")
                paths.add(relpath)
                ids.add(fid)
                row = dict(id=fid, relpath=relpath, parent=parent)
                if item["mimeType"] == FOLDER:
                    folders.append(row)
                    walk(fid, relpath + "/")
                else:
                    files.append(dict(row, md5=item.get("md5Checksum"), size=item.get("size")))

        walk(root, "")
        return files, folders

    def archive_parent(self, fid, root):
        current = self.get(fid)
        archive, seen = current["id"], {root}
        while True:
            current_id = current["id"]
            require(current_id not in seen and current["mimeType"] == FOLDER and current.get("trashed") is False,
                    "封存上層必須是交接樹外的有效目錄")
            seen.add(current_id)
            parents = current.get("parents", [])
            if not parents:
                return archive
            require(len(parents) == 1, "無法確認封存上層的祖先")
            current = self.get(parents[0])

    def trash(self, row, twin):
        # 保留 guard 的鎖、稽核與 SecondCopyLaw，並讓它走同一個注入點。
        fid = row["id"]
        pages = set()

        def guarded_call(method, params, body=None):
            if method == "update" and not twin:
                require(not list(self.children(fid)), f"資料夾仍有內容 {row['relpath']}")
            result = self(method, params, body)
            if method == "list":
                page = (params["q"], params.get("pageToken"))
                require(page not in pages, "Drive 分頁重複")
                pages.add(page)
                if twin and params["q"].startswith("name = "):
                    result["files"] = [item for item in result["files"] if item["id"] == twin]
            elif method == "get" and params["fileId"] == fid:
                require(result.get("trashed") is False and result.get("parents") == [row["parent"]] and
                        result.get("name") == Path(row["relpath"]).name and
                        (result.get("md5Checksum"), result.get("size")) == (row.get("md5"), row.get("size")),
                        f"Drive 原件已變更 {row['relpath']}")
            return result

        with patch.object(drive_guard, "_gws", guarded_call):
            drive_guard.trash(fid, twins=[twin] if twin else [])


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True, stderr=subprocess.PIPE)


def download_as_binary(cfg, drive, root, row, dest):
    """gws 把 JSON 型別的內容印到 stdout 不落檔：改抓二進位型別的暫時副本，抓完經 guard 移除。"""
    parent = drive.archive_parent(cfg["archive_parent_id"], root)
    body = {"name": dest.name, "parents": [parent], "mimeType": "application/octet-stream"}
    temp = drive("copy", {"fileId": row["id"], "fields": "id"}, body)["id"]
    drive.download(temp, dest)
    require(dest.exists() and md5(dest) == row["md5"], f"下載 MD5 不符 {row['relpath']}")
    drive.trash(dict(row, id=temp, relpath=dest.name, parent=parent), row["id"])


def collect(cfg, repo, path, drive):
    root = drive.get(cfg["root_folder_id"])
    require(root["mimeType"] == FOLDER and root.get("trashed") is False, "交接根目錄無效")
    files, folders = drive.tree(root["id"])
    keys = [row["relpath"] for row in folders if "/" not in row["relpath"] and row["relpath"] != "Hub"]
    branches = git(repo, "for-each-ref", "--format=%(refname:strip=2)", "refs/heads").splitlines()
    branches = [b for b in branches if fnmatchcase(b, cfg["branch_glob"]) and any(
        line.startswith("+ ") for line in git(repo, "cherry", "dev", f"refs/heads/{b}").splitlines())]
    require(not set(keys).intersection(branches), "資料夾及分支鍵重複")
    keys = sorted(keys + branches)
    copies = path / "files"
    copies.mkdir()
    for row in folders:
        (copies / row["relpath"]).mkdir()
    blockers = []
    for row in files:
        dest = copies / row["relpath"]
        if not row["md5"]:
            blockers.append(f"{row['relpath']} 缺少 Drive MD5")
            continue
        drive.download(row["id"], dest)
        if not dest.exists():
            download_as_binary(cfg, drive, root["id"], row, dest)
        require(md5(dest) == row["md5"], f"下載 MD5 不符 {row['relpath']}")
    entries = "\n".join(f"- {key}" for key in keys)
    downloads = "\n".join(f"- files/{row['relpath']}" for row in files if row["md5"])
    issues = "\n".join(f"- {issue}" for issue in blockers)
    (path / "report.md").write_text(
        f"# Web ADE 回收 {path.name}\n\n## 待回灌鍵\n{entries}\n\n## 下載檔案\n{downloads}\n\n"
        f"## 阻擋項目\n{issues}\n", encoding="utf-8")
    save(path / "manifest.json", dict(run=path.name, root=root["id"], files=files, folders=folders,
                                     keys={key: {"state": None} for key in keys},
                                     blockers=blockers, cleanup={}))
    require(not blockers, f"有檔案無法下載，請查看 {path / 'report.md'}")


def snapshot(cfg, repo, path, drive, upload, now):
    lines = ["# Web ADE 交接快照", "", f"時間 {now.isoformat(timespec='seconds')}", "",
             "回報格式 `W{N}/turn/NNN-turn.md`，附分支與 commit，禁止 push。", "", "## 待辦"]
    for task in sorted(cfg["hub_tasks"]):
        items = read_json(repo / ".ai-core/tasks" / name_part(task) / "TASKLIST.json")["items"]
        for item in sorted(items, key=lambda row: str(row["id"])):
            if item["status"] not in ("completed", "cancelled"):
                lines.append(f"- {task} {item['id']} {item['title']} [{item['status']}]")
    lines.extend(["", "## Worktrees", "", "```", git(repo, "worktree", "list").rstrip(), "```", "",
                  "## dev 最近 20 筆提交", "", "```",
                  git(repo, "log", "-20", "--format=%h %s", "refs/heads/dev", "--").rstrip(), "```", ""])
    dest = path / SNAPSHOT
    dest.write_text(mask("\n".join(lines)), encoding="utf-8")
    if upload:
        root = drive.get(cfg["root_folder_id"])
        require(root["mimeType"] == FOLDER and root.get("trashed") is False, "交接根目錄無效")
        hub = drive.folder(root["id"], "Hub")
        matches = drive.named(hub, SNAPSHOT)
        require(len(matches) <= 1 and all(row.get("md5Checksum") for row in matches), "快照名稱衝突")
        method, params, body = ("update", {"fileId": matches[0]["id"]}, None) if matches else (
            "create", {}, {"name": SNAPSHOT, "parents": [hub], "mimeType": "text/markdown"})
        uploaded = drive(method, dict(params, fields="id,md5Checksum"), body, cwd=path,
                         extra=("--upload", dest.name))
        require(uploaded.get("md5Checksum") == md5(dest), "上傳快照 MD5 不符")


def cleanup(cfg, path, m, drive, apply):
    root = drive.get(cfg["root_folder_id"])
    require(root["id"] == m["root"] and root["mimeType"] == FOLDER and root.get("trashed") is False,
            "交接根目錄已變更")
    require(not m["blockers"] and all(k["state"] in STATES for k in m["keys"].values()), "回灌尚未完成")
    for row in m["files"]:
        base = path / "files"
        local = base / row["relpath"]
        require(local.resolve() == base.resolve() / row["relpath"] and local.is_file() and
                md5(local) == row["md5"], f"本機副本缺失或 MD5 不符 {row['relpath']}")
    archive_parent = drive.archive_parent(cfg["archive_parent_id"], m["root"])
    journal = m["cleanup"]
    require(m.get("archive_parent", archive_parent) == archive_parent, "封存上層已變更")
    live_files, live_folders = drive.tree(m["root"])
    live_ids = {row["id"] for row in live_files + live_folders}

    def expected(rows):
        for row in rows:
            fid = row["id"]
            progress = journal.get(fid, {})
            if fid in live_ids or "twin" not in progress:
                require(not progress.get("trashed"), f"Drive 上的原件已復原 {row['relpath']}")
                yield row
            else:
                require(drive.get(fid).get("trashed") is True, f"Drive 原件已移動 {row['relpath']}")

    require(list(expected(m["files"])) == live_files and list(expected(m["folders"])) == live_folders,
            "Drive 清單與 manifest 不符，請重新 collect")
    if not apply:
        for row in live_files + list(reversed(live_folders)):
            print(f"預計移垃圾桶 {row['relpath']}")
        return
    if not (m["files"] or m["folders"]):
        return
    archive = archive_parent
    for name in ("6 - 已封存", "Web ADE", path.name):
        archive = drive.folder(archive, name)
        require(archive != m["root"] and archive not in live_ids, "封存路徑進入交接樹")
    destinations = {m["root"]: archive}
    for row in m["folders"]:
        destinations[row["id"]] = drive.folder(destinations[row["parent"]], Path(row["relpath"]).name)

    twins = {}
    for row in m["files"]:
        fid, name = row["id"], Path(row["relpath"]).name
        twin = journal.get(fid, {}).get("twin")
        parent = destinations[row["parent"]]
        if not twin:
            candidates = drive.named(parent, name)
            twin = next((item["id"] for item in candidates if item.get("md5Checksum") == row["md5"]), None)
            if not twin:
                twin = drive("copy", {"fileId": fid, "fields": "id"},
                             {"name": name, "parents": [parent]})["id"]
        copy = drive.get(twin)
        require(twin != fid and copy.get("trashed") is False and copy.get("name") == name and
                copy.get("parents") == [parent] and copy.get("md5Checksum") == row["md5"] and
                copy.get("size") == row["size"], f"封存副本驗證失敗 {row['relpath']}")
        twins[fid] = twin

    require(drive.tree(m["root"]) == (live_files, live_folders), "封存期間 Drive 清單已變更")
    m["archive_parent"] = archive_parent
    manifest_path = path / "manifest.json"
    for row in m["files"] + list(reversed(m["folders"])):
        fid = row["id"]
        twin = twins.get(fid)
        if fid in live_ids:
            journal[fid] = {"twin": twin, "trashed": False}
            save(manifest_path, m)
            drive.trash(row, twin)
            require(drive.get(fid).get("trashed") is True, f"無法確認已移垃圾桶 {row['relpath']}")
            print(f"已移垃圾桶 {row['relpath']}")
        if journal[fid]["trashed"] is False:
            journal[fid]["trashed"] = True
            save(manifest_path, m)


def main(argv=None, *, call=gws, now=None):
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="command", required=True)
    cmds.add_parser("snapshot").add_argument("--upload", action="store_true")
    cmds.add_parser("collect")
    mark, status, clean = (cmds.add_parser(cmd) for cmd in ("mark", "status", "cleanup"))
    for sub in (mark, status, clean):
        sub.add_argument("--run", required=True)
    mark.add_argument("key")
    mark.add_argument("--state", required=True, choices=STATES)
    mark.add_argument("--evidence", required=True)
    clean.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    now = now or datetime.now().astimezone()
    try:
        cfg = read_json(Path(os.environ.get("WEB_ADE_CONFIG", "~/.ai-core/config/web-ade.json")).expanduser())
        repo = Path(cfg["repo"]).expanduser().resolve()
        run = getattr(args, "run", now.strftime("%y%m%d-%H%M%S"))
        require(re.fullmatch(r"[0-9]{6}-[0-9]{6}", run), "run 格式應為 yyMMdd-HHMMSS")
        path = repo / ".ai-core/web-ade" / run
        if args.command in ("collect", "cleanup") or getattr(args, "upload", False):
            require(cfg.get("gws_config_dir"), "缺少 gws_config_dir")
        manifest = path / "manifest.json"
        if args.command == "status":
            print(json.dumps(read_json(manifest), ensure_ascii=False, indent=2))
            return 0
        with account(cfg):
            drive = Drive(call)
            if args.command in ("collect", "snapshot"):
                path.mkdir(parents=True)
                if args.command == "collect":
                    collect(cfg, repo, path, drive)
                else:
                    snapshot(cfg, repo, path, drive, args.upload, now)
                print(path)
                return 0
            with (path / ".lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                data = read_json(manifest)
                if args.command == "cleanup":
                    cleanup(cfg, path, data, drive, args.apply)
                else:
                    require(args.key in data["keys"] and args.evidence.strip(), "鍵不存在或憑據為空")
                    data["keys"][args.key] = dict(state=args.state, evidence=args.evidence)
                    save(manifest, data)
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(mask(f"Web ADE {args.command} 中止：{exc}"), file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
