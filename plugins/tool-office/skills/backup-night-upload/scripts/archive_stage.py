"""解包批（ArchiveStage）：虛擬碟／壓縮檔內的目錄切包、7zz 唯讀解到記憶體碟、逐檔核對、清暫存。
night_upload.py 的子模組（SizeLaw 拆檔）；7zz 只准 l／x。"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

from nu_common import ForbiddenCommand, atomic_write, new_batch

SEVENZIP_SUBCMDS = frozenset({"l", "x"})   # 7zz 只讀：列清單、解出；a／d／u／rn 等改檔指令禁止
SEVENZIP_OK = (0, 1, 2)  # 2＝Headers Error（未正常關機的虛擬碟日誌沒套用）→ 以逐檔核對為準

def run_7z(cfg: dict, sub: str, args: list, timeout=None):
    """唯一的 7zz 出口。只放行 l／x（讀壓縮檔或虛擬碟，不改原檔）。"""
    s = sub.strip().lower()
    if s not in SEVENZIP_SUBCMDS:
        raise ForbiddenCommand(f"7zz {sub} 禁止：只准 {sorted(SEVENZIP_SUBCMDS)}")
    exe = shutil.which(cfg.get("sevenzip", "7zz")) or cfg.get("sevenzip", "7zz")
    return subprocess.run([exe, s, *args], capture_output=True, text=True,
                          errors="replace", timeout=timeout)


def parse_7z_list(lines) -> list:
    """`7zz l -ba` 輸出（固定欄寬：屬性 20–24、大小 26–37、名稱自 53 起）→ [(路徑, 大小, 是否目錄)]。"""
    out = []
    for ln in lines:
        ln = ln.rstrip("\r\n")
        if len(ln) < 54 or ln[4] != "-" or ln[19] != " ":
            continue
        size = ln[26:38].strip()
        out.append((ln[53:], int(size) if size.isdigit() else 0, ln[20] == "D"))
    return out


def _under(p: str, base: str) -> bool:
    return p == base or p.startswith(base + "/")


def plan_packs(entries, root: str, paths, max_bytes: int, exclude_paths=(), exclude_dirnames=()) -> list:
    """把 root 下的 paths 切成每包 ≤ max_bytes：整個目錄放得下就整個放；放不下往下拆到子目錄／單檔。
    含排除路徑的目錄一律往下拆（整目錄解出會把排除項帶出來）；單檔大於上限獨立成包。"""
    pre = root.strip("/") + "/" if root.strip("/") else ""
    sel = [pre + x.strip("/") for x in paths]
    exc = [pre + x.strip("/") for x in exclude_paths]
    xd = set(exclude_dirnames)
    files = {}
    for name, size, isdir in entries:
        if isdir or not any(_under(name, s) for s in sel) or any(_under(name, e) for e in exc):
            continue
        if xd & set(name.split("/")[:-1]):
            continue
        files[name] = size
    tot, kids = {}, {}
    for f, sz in files.items():
        parts = f.split("/")
        for i in range(1, len(parts)):
            d = "/".join(parts[:i])
            t = tot.setdefault(d, [0, 0])
            t[0] += sz
            t[1] += 1
            kids.setdefault(d, set()).add("/".join(parts[:i + 1]))
    tainted = {"/".join(e.split("/")[:i]) for e in exc for i in range(1, e.count("/") + 2)}
    units = []

    def walk(p):
        if p in files:
            units.append((p, files[p], 1))
        elif p in tot:
            b, n = tot[p]
            if b <= max_bytes and p not in tainted:
                units.append((p, b, n))
            else:
                for c in sorted(kids[p]):
                    walk(c)

    for s_ in sel:
        walk(s_)
    packs, cur = [], None
    for p, b, n in units:
        if cur is None or (cur["items"] and cur["bytes"] + b > max_bytes):
            cur = {"items": [], "bytes": 0, "files": 0}
            packs.append(cur)
        cur["items"].append(p)
        cur["bytes"] += b
        cur["files"] += n
    for pk in packs:
        pk["manifest"] = sorted((f, sz) for f, sz in files.items()
                                if any(_under(f, it) for it in pk["items"]))
    return packs


def stage_meta_dir(cfg: dict) -> Path:
    return Path(cfg["queue_path"]).parent / "stage"


def _stage_root(cfg: dict) -> Path:
    r = Path(cfg["stage_root"])
    if r.name != "night-stage":   # 防呆：清暫存只准清這個專用目錄
        raise ValueError(f"stage_root 目錄名必須是 night-stage：{r}")
    return r


def stage_dir(cfg: dict, b: dict) -> Path:
    return _stage_root(cfg) / b["id"]


def stage_clean(cfg: dict, b: dict = None) -> None:
    """刪解包暫存：給 b 只刪該批，否則清整個 night-stage（啟動時清上次殘留）。"""
    root = _stage_root(cfg)
    targets = [stage_dir(cfg, b)] if b else (list(root.iterdir()) if root.is_dir() else [])
    for t in targets:
        if t.parent != root:
            continue
        if t.is_dir() and not t.is_symlink():
            shutil.rmtree(t, ignore_errors=True)
        elif t.exists() or t.is_symlink():
            t.unlink(missing_ok=True)


def mem_available() -> int | None:
    try:
        for ln in Path("/proc/meminfo").read_text().splitlines():
            if ln.startswith("MemAvailable:"):
                return int(ln.split()[1]) * 1024
    except OSError:
        return None
    return None


def symlink_lines(d: Path) -> list:
    """解出目錄內所有捷徑 → ["相對路徑\\t指向"]。7zz 會在絕對指向前補上暫存目錄，這裡還原成原本的指向。"""
    out = []
    for root, dirs, files in os.walk(d):
        for name in dirs + files:
            p = os.path.join(root, name)
            if os.path.islink(p):
                to = os.readlink(p)
                if to.startswith(f"{d}/"):
                    to = to[len(str(d)):]
                out.append(f"{os.path.relpath(p, d)}\t{to}")
    return sorted(out)


def _write_list(path: Path, lines: list) -> None:
    """有內容就寫清單；沒有就刪掉上次留下的同名清單。"""
    if lines:
        atomic_write(path, "\n".join(lines) + "\n")
    else:
        path.unlink(missing_ok=True)


def stage_extract(cfg: dict, b: dict, timeout=None) -> dict:
    """7zz 唯讀解出本包到 night-stage/{id}（700），再對 manifest 逐檔核對大小。
    回傳 {ok, exit, files, missing, symlinks, msg}；讀不出的檔寫到 stage/{id}.unreadable.txt，
    捷徑（rclone 略過、不進雲端）連同指向寫到 stage/{id}.symlinks.txt。"""
    st = b["stage"]
    meta = stage_meta_dir(cfg)
    d = stage_dir(cfg, b)
    stage_clean(cfg, b)
    _stage_root(cfg).mkdir(parents=True, exist_ok=True)
    os.chmod(_stage_root(cfg), 0o700)
    d.mkdir(mode=0o700)
    args = [st["archive"], f"-o{d}", "-y", "-bso0", "-bsp0", "-spd", f"@{meta / (b['id'] + '.items')}"]
    args += [f"-xr!{x}" for x in st.get("xr", [])]
    r = run_7z(cfg, "x", args, timeout=timeout)
    missing = []
    man = meta / f"{b['id']}.manifest.tsv"
    n = 0
    for ln in man.read_text(encoding="utf-8").splitlines():
        rel, _, sz = ln.rpartition("\t")
        n += 1
        f = d / rel
        if f.is_symlink():   # 清單大小＝指向字串長度，不可拿來比本體
            continue
        try:
            if f.stat().st_size != int(sz):
                missing.append(f"{rel}\tsize {f.stat().st_size}≠{sz}")
        except OSError:
            missing.append(f"{rel}\tmissing")
    links = symlink_lines(d)
    _write_list(meta / f"{b['id']}.unreadable.txt", missing)
    _write_list(meta / f"{b['id']}.symlinks.txt", links)
    ok = r.returncode in SEVENZIP_OK and len(missing) < n
    msg = (r.stderr or r.stdout or "").strip().splitlines()[-1:] if r.returncode else []
    return {"ok": ok, "exit": r.returncode, "files": n, "missing": len(missing),
            "symlinks": len(links), "msg": msg[0] if msg else ""}



def add_archive_batches(cfg: dict, q: dict, a) -> list:
    """依虛擬碟／壓縮檔／來源目錄的清單切包，加進佇列。回傳新批 id。"""
    import pack_tar   # 延後匯入：pack_tar 也用本檔
    is_dir = Path(a.archive).is_dir()
    tar, secrets = is_dir or getattr(a, "pack_tar", False), getattr(a, "secrets", None)
    if secrets and not tar:
        raise ValueError("--secrets 只能配 --pack-tar（散檔批沒有過濾）")
    if is_dir:
        top = Path(a.archive) / a.root.strip("/")
        pre = a.root.strip("/") + "/" if a.root.strip("/") else ""
        entries = [(pre + n, sz, d) for n, sz, d in pack_tar.walk_entries(top, a.path, a.exclude_dir)]
        lines = []
    elif a.listing:
        lines = Path(a.listing).read_text(encoding="utf-8", errors="replace").splitlines()
    else:
        r = run_7z(cfg, "l", ["-ba", a.archive])
        if r.returncode not in SEVENZIP_OK:
            raise RuntimeError(f"7zz l 失敗 exit {r.returncode}")
        lines = r.stdout.splitlines()
    entries = [e for e in (entries if is_dir else parse_7z_list(lines)) if pack_tar.secret_ok(secrets, e[0])]
    if not (a.crypt or secrets or getattr(a, "allow_secrets", False)):
        msg = pack_tar.plain_block_msg([e[0] for e in entries if not e[2]])
        if msg:
            raise ValueError(msg)
    packs = plan_packs(entries, a.root, a.path, parse_size(a.max_pack), a.exclude_path, a.exclude_dir)
    meta = stage_meta_dir(cfg)
    meta.mkdir(parents=True, exist_ok=True)
    os.chmod(meta, 0o700)
    ids, have = [], {b["id"] for b in q["batches"]}
    for i, pk in enumerate(packs, 1):
        bid = f"{a.id_prefix}-{i:02d}"
        if bid in have:
            raise RuntimeError(f"批次 {bid} 已存在")
        atomic_write(meta / f"{bid}.items", "\n".join(
            [f for f, _ in pk["manifest"]] if secrets == "only" else pk["items"]) + "\n")
        atomic_write(meta / f"{bid}.manifest.tsv", "".join(f"{f}\t{sz}\n" for f, sz in pk["manifest"]))
        b = new_batch(bid, str(Path(cfg["stage_root"]) / bid / a.root.strip("/")),
                      a.dest_folder_id, a.dest_path, a.crypt)
        b["stage"] = {"kind": "dir" if is_dir else "7z", "archive": a.archive, "root": a.root.strip("/"),
                      "files": pk["files"], "bytes": pk["bytes"], "xr": list(a.exclude_dir)}
        if tar:
            b["stage"]["secrets"] = secrets
            if secrets:
                b["stage"]["secrets_rule"] = pack_tar.SECRET_RULE
            pack_tar.set_pack(cfg, b, getattr(a, "loose_ext", None) or ())
        q["batches"].append(b)
        ids.append(bid)
    return ids


def parse_size(s: str) -> int:
    m = re.fullmatch(r"\s*([\d.]+)\s*([KMGT]?)i?B?\s*", str(s), re.I)
    if not m:
        raise ValueError(f"大小格式錯：{s}")
    return int(float(m.group(1)) * {"": 1, "K": 2 ** 10, "M": 2 ** 20, "G": 2 ** 30,
                                     "T": 2 ** 40}[m.group(2).upper()])
