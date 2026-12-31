"""打包批（TarPack）：幾萬個小檔先在記憶體碟合成一個 tar 再上傳（雲端瓶頸是檔數，不是容量）。
來源兩種：7z＝先由 archive_stage 解到記憶體碟，邊打包邊刪解出的檔（尖峰≈包大小＋最大單檔）；
dir＝直接讀來源目錄（來源只讀，不寫、不刪）。捷徑與空目錄一起進 tar。
旁邊附 {id}.files.tsv（路徑、大小、捷徑指向），找單一檔案先查它在哪一包。"""
from __future__ import annotations

import fnmatch
import hashlib
import os
import shutil
import tarfile
from pathlib import Path

from archive_stage import (_stage_root, _write_list, mem_available, stage_clean, stage_dir, stage_extract,
                           stage_meta_dir)
from nu_common import atomic_write

PACK_DIR = "_pack"
TAR_OVERHEAD = 2048   # 每檔檔頭＋補齊
# 明文批跳過、另排加密批帶走的金鑰類檔（小寫比對）。寧可多收：誤判只是改走加密批，漏判是明文上雲。
# 本技能會單獨複製到筆電跑，不匯入 agy-delegate；test_pack_tar 核對本表涵蓋 agy_core 的全部判定。
SECRET_GLOBS = (
    ".env", ".env.*", ".envrc", "*.env", "*.pem", "*.key", "*.p12", "*.pfx", "*.jks", "*.keystore", "*.kdbx", "*.kdb",
    "*.ppk", "*.ovpn", "*.tfvars", "*.tfvars.json", "*.tfstate", "*.tfstate.*", "id_rsa*", "id_ed25519*", "id_ecdsa*",
    "id_dsa*", "auth.json", "site_config.json", "rclone.conf*", "kubeconfig*", ".netrc", "_netrc", ".pypirc", ".npmrc",
    ".pgpass", ".htpasswd", ".git-credentials", "service-account*", "service_account*", "serviceaccountkey*",
    "firebase-adminsdk-*.json", "*.local", "*.local.json", "*recoverycode*", "* api key*.md", "* token.md", "* pat.md",
    "* personal key.md", "* account.md", "* serial number.md", "* activation code.md", "*應用程式密碼*", "*密碼*", "*密庫*")
# 字樣比對：原始碼與網頁檔名含這些字多半是程式（如 secret_guard.py），不算
SECRET_WORDS = ("*credential*", "*secret*", "*password*", "*passwd*", "*vault*", "*oauth*token*", "*token*.json",
                "*token*.txt", "token", "*.token")
CODE_EXT = (".py", ".ts", ".tsx", ".js", ".go", ".rs", ".java", ".rb", ".mdx", ".css", ".html", ".vue")
SECRET_DIRS = {"secrets", "secret", ".secrets", ".ssh", ".gnupg", ".aws"}   # 路徑任一層命中，其下全算
SECRET_RULE = hashlib.sha256(repr((SECRET_GLOBS, SECRET_WORDS, CODE_EXT, sorted(SECRET_DIRS))).encode()).hexdigest()[:12]


def is_secret(name: str) -> bool:
    *dirs, low = name.replace("\\", "/").lower().split("/")
    if SECRET_DIRS.intersection(dirs) or any(fnmatch.fnmatchcase(low, g) for g in SECRET_GLOBS):
        return True
    return not low.endswith(CODE_EXT) and any(fnmatch.fnmatchcase(low, g) for g in SECRET_WORDS)


def _excluded(rel: str, patterns) -> bool:
    """rclone --exclude 的近似判定：/ 開頭從來源根比，其餘比檔名或任一層起的路徑。"""
    base = rel.rsplit("/", 1)[-1]
    return any(fnmatch.fnmatchcase(rel, p[1:]) if p.startswith("/") else
               fnmatch.fnmatchcase(base, p) or fnmatch.fnmatchcase(rel, p) or fnmatch.fnmatchcase(rel, "*/" + p)
               for p in patterns)


def plain_block_msg(names, excludes=()) -> str | None:
    """明文批入列前的把關：名單內有金鑰類檔且沒排除 → 回說明（只列檔名）。"""
    hits = [n for n in names if is_secret(n) and not _excluded(n, excludes)]
    if not hits:
        return None
    more = f"\n  …另有 {len(hits) - 20} 個" if len(hits) > 20 else ""
    return (f"未加入：這是明文批，來源有 {len(hits)} 個金鑰類檔\n  " + "\n  ".join(hits[:20]) + more +
            "\n改法擇一：--crypt 加密上傳；add 用 --exclude 排除、add-archive 用 --secrets skip；確認不是金鑰才加 --allow-secrets")


def secret_ok(mode: str | None, name: str) -> bool:
    """mode：None＝全收；skip＝不收金鑰類；only＝只收金鑰類。"""
    return mode is None or is_secret(name) == (mode == "only")


def walk_entries(top: Path, paths, exclude_dirnames=()) -> list:
    """來源目錄 → 與 parse_7z_list 同形的 [(相對路徑, 大小, 是否目錄)]；捷徑不跟進去，大小記 0。"""
    out, xd = [], set(exclude_dirnames)

    for p in paths:
        base = top / p.strip("/")
        if base.is_symlink() or base.is_file():
            out.append((str(base.relative_to(top)), os.lstat(base).st_size, False))
            continue
        if not base.is_dir():
            raise RuntimeError(f"找不到 {base}")
        for d, ds, fs in os.walk(base, onerror=_raise):
            rel = os.path.relpath(d, top)
            links = [x for x in ds if os.path.islink(os.path.join(d, x))]
            ds[:] = sorted(x for x in ds if x not in xd and x not in links)
            out.append((rel, 0, True))
            for f in sorted(fs + links):
                st = os.lstat(os.path.join(d, f))
                out.append((f"{rel}/{f}", 0 if os.path.islink(os.path.join(d, f)) else st.st_size, False))
    return out


def set_pack(cfg: dict, b: dict, loose_ext=()) -> None:
    """把解包批標成打包批（傳 _pack 目錄，不傳散檔）。"""
    man = (stage_meta_dir(cfg) / f"{b['id']}.manifest.tsv").read_text(encoding="utf-8").splitlines()
    st = b["stage"]
    st["pack"] = "tar"
    st["largest"] = max((int(x.rpartition("\t")[2]) for x in man), default=0)
    st["loose_ext"] = [e.lower() for e in loose_ext]
    b["src"] = str(Path(cfg["stage_root"]) / b["id"] / PACK_DIR)


def pack_need_bytes(st: dict) -> int:
    """打包時記憶體碟尖峰。"""
    need = st["bytes"] + st["files"] * TAR_OVERHEAD
    return need + (st["largest"] if st["kind"] == "7z" else 0)


def _raise(e):
    raise RuntimeError(f"讀不到目錄：{e.filename}（{e.strerror}）")


def _iter_tree(top: Path, items, xd):
    """逐一吐出 (相對路徑, 種類 d／l／f)，順序固定（同內容＝同 tar）。"""
    for it in items:
        p = top / it
        if p.is_symlink() or p.is_file():
            yield it, "l" if p.is_symlink() else "f"
            continue
        for d, ds, fs in os.walk(p, onerror=_raise):
            rel = os.path.relpath(d, top)
            yield rel, "d"
            links = [x for x in ds if os.path.islink(os.path.join(d, x))]
            ds[:] = sorted(x for x in ds if x not in xd and x not in links)
            for f in sorted(fs + links):
                yield f"{rel}/{f}", "l" if os.path.islink(os.path.join(d, f)) else "f"


def _add_link(tar, src: Path, rel: str, strip: str | None, rows: list, missing: list) -> None:
    try:
        ti = tar.gettarinfo(str(src), rel)
    except OSError as e:   # WSL 建的捷徑在 NTFS 上讀不出指向
        missing.append(f"{rel}\tsymlink 讀不出指向（{e.strerror}）")
        return
    if strip and ti.linkname.startswith(strip + "/"):   # 7zz 在絕對指向前補的暫存目錄
        ti.linkname = ti.linkname[len(strip):]
    tar.addfile(ti)
    rows.append((rel, 0, ti.linkname))


def _add_file(tar, src: Path, rel: str, rows: list, missing: list) -> None:
    try:
        f = open(src, "rb")
    except OSError as e:
        missing.append(f"{rel}\t{e.strerror}")
        return
    with f:
        tar.inodes = {}   # 邊打包邊刪，inode 會重用；不讓 tarfile 誤判成硬連結
        ti = tar.gettarinfo(arcname=rel, fileobj=f)
        if not ti.isreg():
            missing.append(f"{rel}\t不是一般檔")
            return
        tar.addfile(ti, f)   # 讀到一半出錯會拋例外 → 整批記失敗，不留壞包
    rows.append((rel, ti.size, ""))


def verify_tar(path: Path, rows: list) -> None:
    """重讀 tar，逐項比對路徑、大小、捷徑指向；不符就拋例外。"""
    with tarfile.open(path, "r:") as t:
        got = [(m.name, m.size if m.isreg() else 0, m.linkname) for m in t if not m.isdir()]
    if got != rows:
        raise RuntimeError(f"tar 核對不符：應有 {len(rows)} 項，讀回 {len(got)} 項")


def build_pack(cfg: dict, b: dict) -> dict:
    st, d = b["stage"], stage_dir(cfg, b)
    if st.get("secrets") and st.get("secrets_rule") != SECRET_RULE:   # 判定表改過：skip／only 兩批的切分已對不起來
        raise RuntimeError("金鑰判定規則在排批後改過，本批停止；請移除本批並以 add-archive 重排（--secrets skip 與 only 都要）")
    temp = st["kind"] == "7z"             # 只有自己解出來的暫存可以刪
    top = d if temp else Path(st["archive"])
    items = [x for x in (stage_meta_dir(cfg) / f"{b['id']}.items").read_text(encoding="utf-8").splitlines() if x]
    out = d / PACK_DIR
    out.mkdir(mode=0o700)
    loose = tuple(st.get("loose_ext") or ()) if temp else ()
    rows, missing, n_loose, newest = [], [], 0, 0
    tarp = out / f"{b['id']}.tar"
    with tarfile.open(tarp, "w:", format=tarfile.PAX_FORMAT) as tar:
        for rel, kind in _iter_tree(top, items, set(st.get("xr", []))):
            src = top / rel
            if kind == "d":
                if st.get("secrets") != "only":
                    tar.addfile(tar.gettarinfo(str(src), rel))
                continue
            if not secret_ok(st.get("secrets"), rel):
                continue
            newest = max(newest, int(os.lstat(src).st_mtime))
            if kind == "l":
                _add_link(tar, src, rel, str(d) if temp else None, rows, missing)
            elif loose and rel.lower().endswith(loose):
                (out / rel).parent.mkdir(parents=True, exist_ok=True)
                os.replace(src, out / rel)
                n_loose += 1
                continue
            else:
                _add_file(tar, src, rel, rows, missing)
            if temp:
                src.unlink()
    if not temp and len(rows) + len(missing) != st["files"]:
        raise RuntimeError(f"來源檔數不符：排批時 {st['files']}，這次讀到 {len(rows) + len(missing)}")
    verify_tar(tarp, rows)
    idx = out / f"{b['id']}.files.tsv"
    atomic_write(idx, "".join(f"{r}\t{s}\t{to}\n" for r, s, to in rows))
    for p in (tarp, idx):   # 時間固定：隔晚重打同一包，已傳完的不重傳
        os.utime(p, (newest, newest))
    return {"packed": len(rows), "loose": n_loose, "missing_list": missing}


def stage_prepare(cfg: dict, b: dict, timeout=None) -> dict:
    """解包批準備：7z 解出（＋打包）｜dir 直接打包。回傳同 stage_extract，多 packed／loose。"""
    st = b["stage"]
    if st["kind"] == "7z":
        sx = stage_extract(cfg, b, timeout=timeout)
        if not (sx["ok"] and st.get("pack")):
            return sx
    else:
        stage_clean(cfg, b)
        _stage_root(cfg).mkdir(parents=True, exist_ok=True)
        os.chmod(_stage_root(cfg), 0o700)
        stage_dir(cfg, b).mkdir(mode=0o700)
        sx = {"ok": True, "exit": 0, "files": st["files"], "missing": 0, "msg": ""}
    pk = build_pack(cfg, b)
    meta = stage_meta_dir(cfg)
    (meta / f"{b['id']}.symlinks.txt").unlink(missing_ok=True)   # 捷徑已在 tar 裡，不是漏傳
    if pk["missing_list"]:
        old = meta / f"{b['id']}.unreadable.txt"
        prev = old.read_text(encoding="utf-8").splitlines() if st["kind"] == "7z" and old.exists() else []
        _write_list(old, prev + pk["missing_list"])
    elif st["kind"] != "7z":
        _write_list(meta / f"{b['id']}.unreadable.txt", [])
    sx.update(symlinks=0, packed=pk["packed"], loose=pk["loose"],
              missing=sx["missing"] + len(pk["missing_list"]))
    if not pk["packed"] and not pk["loose"]:
        sx.update(ok=False, msg="沒有任何檔案可打包")
    return sx


def room_reason(cfg: dict, b: dict) -> str | None:
    st = b["stage"]
    need = (pack_need_bytes(st) if st.get("pack") else st["bytes"]) + cfg["stage_min_free_mb"] * 2 ** 20
    root = _stage_root(cfg)
    root.mkdir(parents=True, exist_ok=True)
    free, avail = shutil.disk_usage(root).free, mem_available()
    if free < need or (avail is not None and avail < need):
        return f"low-memory：要 {need // 2 ** 20}MB，記憶體碟剩 {free // 2 ** 20}MB、記憶體可用 " \
               f"{(avail or 0) // 2 ** 20}MB"
    return None
