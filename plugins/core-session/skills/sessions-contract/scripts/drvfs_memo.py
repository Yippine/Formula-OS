#!/usr/bin/env python3
"""drvfs_memo.py — SlowMountMemo（261115）：一次彙整內，Windows 掛載（WSL /mnt/{x}，9p 每次 stat ≈0.4ms，
本機 ext4 的百倍）上的 stat／listdir／scandir／唯讀開檔內容暫存；同程序寫入、改名、刪除即作廢該路徑與上層目錄。
只在 hub_body.run_scope 內生效（彙整結束即還原），不跨呼叫殘留；本機路徑一律照常直查。"""
import builtins
import io
import os
import re
import threading

_SLOW = re.compile(r"^/mnt/[a-z](/|$)")
_LOCK = threading.RLock()
_ST = {}      # path → os.stat_result | OSError（負結果也記，exists／is_file 反覆查不在的檔最多）
_LS = {}      # path → list[str] | OSError
_SD = {}      # path → list[os.DirEntry] | OSError（pathlib.glob 走 scandir；封存目錄逐卡重掃最多）
_RD = {}      # path → bytes（唯讀開檔內容；9p 每次開檔 ≈2.5ms）
_DEPTH = [0]
_ORIG = {}


def _key(p):
    if isinstance(p, int):
        return None
    try:
        s = os.fsdecode(p)
    except TypeError:
        return None
    return s if _SLOW.match(s) else None


def _drop(p):
    k = _key(p)
    if k is None:
        return
    with _LOCK:
        for d in (_ST, _LS, _SD, _RD):
            d.pop(k, None)
            d.pop(os.path.dirname(k), None)


def _stat(path, *a, **kw):
    k = _key(path)
    if k is None or a or kw.get("dir_fd") is not None or kw.get("follow_symlinks") is False:
        return _ORIG["stat"](path, *a, **kw)
    with _LOCK:
        hit = _ST.get(k)
    if hit is None:
        try:
            hit = _ORIG["stat"](path, **kw)
        except OSError as e:
            hit = e
        with _LOCK:
            _ST[k] = hit
    if isinstance(hit, OSError):
        raise type(hit)(hit.errno, hit.strerror, hit.filename)
    return hit


def _listdir(path="."):
    k = _key(path)
    if k is None:
        return _ORIG["listdir"](path)
    with _LOCK:
        hit = _LS.get(k)
    if hit is None:
        try:
            hit = _ORIG["listdir"](path)
        except OSError as e:
            hit = e
        with _LOCK:
            _LS[k] = hit
    if isinstance(hit, OSError):
        raise type(hit)(hit.errno, hit.strerror, hit.filename)
    return list(hit)


class _Scan:
    """os.scandir 回傳物的替身：可迭代、可 with、可 close。"""
    def __init__(self, ents):
        self._it = iter(ents)

    def __iter__(self):
        return self._it

    def __next__(self):
        return next(self._it)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def close(self):
        pass


def _scandir(path="."):
    k = _key(path)
    if k is None:
        return _ORIG["scandir"](path)
    with _LOCK:
        hit = _SD.get(k)
    if hit is None:
        try:
            with _ORIG["scandir"](path) as it:
                hit = list(it)
        except OSError as e:
            hit = e
        with _LOCK:
            _SD[k] = hit
    if isinstance(hit, OSError):
        raise type(hit)(hit.errno, hit.strerror, hit.filename)
    return _Scan(list(hit))


def _open(file, mode="r", buffering=-1, encoding=None, errors=None, newline=None, *a, **kw):
    if any(c in mode for c in "wax+"):
        _drop(file)
        return _ORIG["open"](file, mode, buffering, encoding, errors, newline, *a, **kw)
    k = _key(file)
    if k is None or a or kw or buffering == 0:
        return _ORIG["open"](file, mode, buffering, encoding, errors, newline, *a, **kw)
    with _LOCK:
        raw = _RD.get(k)
    if raw is None:
        with _ORIG["open"](file, "rb") as f:
            raw = f.read()
        with _LOCK:
            _RD[k] = raw
    b = io.BytesIO(raw)
    b.name = k
    if "b" in mode:
        return b
    return io.TextIOWrapper(b, encoding=encoding or "locale", errors=errors, newline=newline)


def _wrap2(name):
    def f(src, dst, *a, **kw):
        _drop(src)
        _drop(dst)
        return _ORIG[name](src, dst, *a, **kw)
    return f


def _wrap1(name):
    def f(path, *a, **kw):
        _drop(path)
        return _ORIG[name](path, *a, **kw)
    return f


def _off():
    return os.environ.get("AICORE_DRVFS_MEMO") == "0"   # 逃生口／對照量測


def enter():
    with _LOCK:
        if not _DEPTH[0] and not _off():
            _ST.clear()
            _LS.clear()
            _RD.clear()
            _SD.clear()
            _ORIG.clear()
            _ORIG.update(stat=os.stat, listdir=os.listdir, scandir=os.scandir, open=builtins.open, io_open=io.open,
                         replace=os.replace, rename=os.rename, unlink=os.unlink, remove=os.remove,
                         mkdir=os.mkdir, rmdir=os.rmdir, utime=os.utime)
            os.stat, os.listdir, os.scandir = _stat, _listdir, _scandir
            builtins.open = _open
            io.open = _open   # pathlib.Path.open／write_text 走 io.open
            os.replace, os.rename = _wrap2("replace"), _wrap2("rename")
            os.unlink, os.remove, os.mkdir, os.rmdir, os.utime = (
                _wrap1("unlink"), _wrap1("remove"), _wrap1("mkdir"), _wrap1("rmdir"), _wrap1("utime"))
        _DEPTH[0] += 1


def leave():
    with _LOCK:
        _DEPTH[0] -= 1
        if not _DEPTH[0] and _ORIG:
            os.stat, os.listdir, os.scandir, builtins.open = _ORIG["stat"], _ORIG["listdir"], _ORIG["scandir"], _ORIG["open"]
            io.open = _ORIG["io_open"]
            os.replace, os.rename, os.unlink, os.remove = _ORIG["replace"], _ORIG["rename"], _ORIG["unlink"], _ORIG["remove"]
            os.mkdir, os.rmdir, os.utime = _ORIG["mkdir"], _ORIG["rmdir"], _ORIG["utime"]
            _ST.clear()
            _LS.clear()
            _RD.clear()
            _SD.clear()
            _ORIG.clear()
