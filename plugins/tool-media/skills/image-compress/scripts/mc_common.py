"""mc_common — media_compress 共用：常數、XpkgLocateLaw、紀錄、圖庫偵測（Eagle／Excire）、掃描。"""
import contextlib
import datetime
import errno
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

JPEG_EXT = {".jpg", ".jpeg", ".jpe", ".jfif"}
PNG_EXT = {".png"}
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}
THUMB_SUFFIX = "_thumbnail.png"
LOG_NAME = "compress-log.ndjson"
IMG_RATIO_MAX = 0.95   # 新檔 ≥ 此比例 → 不划算丟棄
VID_RATIO_MAX = 0.90
PKG_ROOT = Path(__file__).resolve().parents[3]  # {包根}/skills/image-compress/scripts/ → 包根


# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def locate_skill_file(skill, rel):
    """XpkgLocateLaw：跨包找兄弟 skill 內檔案（resgate 在 core-foundation、video_render 在 core-video）；找不到回 None。"""
    for d in _xpkg_dirs(skill, PKG_ROOT):
        if (d / rel).is_file():
            return d / rel
    return None


class Skip(Exception):
    """該檔不處理（最終狀態，不重試）。"""


class Fail(Exception):
    """處理失敗（下次重跑會重試）。"""


# ───────────────────────── 通用 ─────────────────────────
def now_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(p, bs=1 << 20):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(bs)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def stat_sig(p):
    st = os.stat(p)
    return st.st_size, st.st_mtime_ns


def eid(src):
    return hashlib.sha1(str(src).encode("utf-8")).hexdigest()[:16]


def atomic_write(path, data: bytes):
    tmp = f"{path}.mc-tmp"
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def safe_move(a, b):
    """搬檔：同裝置 rename；跨裝置 copy2→驗 size／sha→刪來源。"""
    os.makedirs(os.path.dirname(b), exist_ok=True)
    try:
        os.rename(a, b)
        return
    except OSError as ex:
        if ex.errno != errno.EXDEV:
            raise
    tmp = b + ".mc-partial"
    shutil.copy2(a, tmp)
    if os.path.getsize(tmp) != os.path.getsize(a) or sha256_file(tmp) != sha256_file(a):
        os.unlink(tmp)
        raise Fail(f"跨裝置複製驗證失敗：{a}")
    os.replace(tmp, b)
    os.unlink(a)


def set_mtime(p, mtime_ns):
    os.utime(p, ns=(mtime_ns, mtime_ns))


def mb(n):
    return f"{n / 1048576:.1f}MB"


# ───────────────────────── 紀錄 ─────────────────────────
class Log:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, ev):
        ev = {"ts": now_iso(), **ev}
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def events(self):
        out = []
        if not self.path.exists():
            return out
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # 中斷造成的半行：忽略
        return out

    def state(self):
        """src → {'apply': 最後 apply 事件, 'fin': 最後 finalize 系事件, 'rb': 最後 rollback 事件}（以時間序覆蓋）。"""
        st = {}
        for e in self.events():
            s = e.get("src")
            if not s:
                continue
            d = st.setdefault(s, {})
            ev = e.get("event")
            if ev == "apply":
                d["apply"] = e
                d.pop("fin", None)
                d.pop("rb", None)
            elif ev in ("finalize_begin", "finalize"):
                d["fin"] = e
                d.pop("rb", None)
            elif ev == "rollback":
                d["rb"] = e
        return st


@contextlib.contextmanager
def staging_lock(staging):
    os.makedirs(staging, exist_ok=True)
    f = open(os.path.join(staging, ".lock"), "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        sys.exit("另一個 media_compress 行程正使用此 staging（鎖定中）")
    try:
        yield
    finally:
        fcntl.flock(f, fcntl.LOCK_UN)
        f.close()


# ───────────────────────── 圖庫偵測 ─────────────────────────
def eagle_item_of(path):
    """路徑含 *.library/images/{ID}.info/ → {root, info_dir, item_id}；否則 None。"""
    parts = Path(path).resolve().parts
    for i in range(len(parts) - 3):
        if parts[i].endswith(".library") and parts[i + 1] == "images" and parts[i + 2].endswith(".info"):
            return {"type": "eagle", "root": str(Path(*parts[: i + 1])),
                    "info_dir": str(Path(*parts[: i + 3])), "item_id": parts[i + 2][: -len(".info")]}
    return None


def eagle_open_library():
    """Eagle 開著時目前開啟的圖庫根（本機路徑）；API 不通或解析失敗 → None。"""
    try:
        raw = urllib.request.urlopen("http://localhost:41595/api/library/info", timeout=3).read()
        win = json.loads(raw)["data"]["library"]["path"]
    except Exception:
        return None
    if re.match(r"^[A-Za-z]:\\", win) and shutil.which("wslpath"):
        r = subprocess.run(["wslpath", "-u", win], capture_output=True, text=True)
        win = r.stdout.strip() or win
    return os.path.normcase(os.path.abspath(win))


def eagle_gate(roots, eagle_closed=False):
    """OtherLibraryLaw（261130）：Eagle 未執行 → 放行；執行中但開啟的圖庫∉目標庫 → 放行（Eagle 只寫開啟中的庫）；
    執行中且開的是目標庫、或讀不到開啟中的庫 → 拒絕。回 (ok, 訊息)。"""
    es = eagle_state()
    if es == "not_running":
        return True, "Eagle 未執行"
    if es == "unknown":
        return (True, "無法偵測，已聲明 --eagle-closed") if eagle_closed else (False, "無法偵測 Eagle 是否執行；確認已關閉後加 --eagle-closed。")
    cur = eagle_open_library()
    tgt = {os.path.normcase(os.path.abspath(r)) for r in roots}
    if cur is None:
        return False, "Eagle 執行中且讀不到目前開啟的圖庫；請關閉 Eagle 或切到其他圖庫後重試。"
    if cur in tgt:
        return False, f"Eagle 正開著目標圖庫 {cur}；請切到其他圖庫或關閉 Eagle 後重試。"
    return True, f"Eagle 執行中但開的是其他圖庫（{cur}），目標庫不會被同時寫入"


_excire_cache = {}


def excire_lib_of(path):
    """往上找含 backend.db 的資料夾 → Excire 庫根。"""
    d = Path(path).resolve().parent
    chain = []
    found = None
    while True:
        if str(d) in _excire_cache:
            found = _excire_cache[str(d)]
            break
        chain.append(str(d))
        if (d / "backend.db").exists():
            found = str(d)
            break
        if d.parent == d:
            break
        d = d.parent
    for c in chain:
        _excire_cache[c] = found
    return {"type": "excire", "root": found} if found else None


def library_of(path):
    return eagle_item_of(path) or excire_lib_of(path)


def eagle_state():
    """'running'｜'not_running'｜'unknown'。tasklist.exe（WSL／Windows）→ pgrep（原生 Linux）→ Web API 探測。"""
    state = "unknown"
    tl = shutil.which("tasklist.exe")
    wsl = "microsoft" in (Path("/proc/version").read_text().lower() if Path("/proc/version").exists() else "")
    if tl:
        try:
            r = subprocess.run([tl, "/NH", "/FI", "IMAGENAME eq Eagle.exe"], capture_output=True, text=True, timeout=20, errors="replace")
            if r.returncode == 0:
                state = "running" if "Eagle.exe" in r.stdout else "not_running"
        except Exception:
            pass
    elif sys.platform.startswith("linux") and not wsl and shutil.which("pgrep"):
        r = subprocess.run(["pgrep", "-if", r"(^|/)eagle( |$)"], capture_output=True, text=True)
        state = "running" if r.returncode == 0 else "not_running"
    if state != "running":
        try:
            urllib.request.urlopen("http://localhost:41595/api/application/info", timeout=1).read()
            state = "running"
        except Exception:
            pass
    return state


def excire_running():
    tl = shutil.which("tasklist.exe")
    if not tl:
        return False
    try:
        r = subprocess.run([tl, "/NH"], capture_output=True, text=True, timeout=20, errors="replace")
        return "excire" in r.stdout.lower()
    except Exception:
        return False


# ───────────────────────── 掃描 ─────────────────────────
def scan(roots, skip_dirs=()):
    out = []
    skip = {os.path.realpath(s) for s in skip_dirs}
    for root in roots:
        root = os.path.abspath(root)
        if os.path.isfile(root):
            out.append(root)
            continue
        for r, ds, fs in os.walk(root):
            ds[:] = [d for d in ds if os.path.realpath(os.path.join(r, d)) not in skip
                     and d not in ("$RECYCLE.BIN", ".mc-trash") and not (d == "backup" and r.endswith(".library"))]
            for f in fs:
                p = os.path.join(r, f)
                e = os.path.splitext(f)[1].lower()
                if e not in JPEG_EXT | PNG_EXT | VIDEO_EXT:
                    continue
                if f.endswith(THUMB_SUFFIX) or ".cmp." in f or f.endswith((".mc-tmp", ".mc-partial")):
                    continue
                out.append(p)
    return sorted(set(out))


def kind_of(p):
    e = os.path.splitext(p)[1].lower()
    return "jpeg" if e in JPEG_EXT else "png" if e in PNG_EXT else "video" if e in VIDEO_EXT else None
