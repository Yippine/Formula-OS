#!/usr/bin/env python3
"""resgate_ledger：檔案鎖／Ledger／校準／Lease（resgate.py 拆檔 I45，純搬移；入口與 CLI＝resgate.py）"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import json
import math
import os
import platform
import random
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from resgate_core import KiB, MiB, _now, fcntl, state_dir  # noqa: F401


# ───────────────────────── 檔案鎖（fd 持鎖＝存活；不靠 PID） ─────────────────────────
def _lock(fd, block=True):
    if fcntl:
        fcntl.flock(fd, fcntl.LOCK_EX if block else fcntl.LOCK_EX | fcntl.LOCK_NB)
    else:
        import msvcrt as m
        m.locking(fd, m.LK_LOCK if block else m.LK_NBLCK, 1)


def _unlock(fd):
    try:
        if fcntl:
            fcntl.flock(fd, fcntl.LOCK_UN)
        else:
            import msvcrt as m
            m.locking(fd, m.LK_UNLCK, 1)
    except OSError:
        pass


def _try_lock(fd):
    try:
        _lock(fd, block=False)
        return True
    except OSError:
        return False


class Ledger:
    """狀態目錄：state.lock（全域互斥）＋tickets/{id}.json＋{id}.lock（持有者以 fd 持鎖）＋seq。"""

    def __init__(self, root=None):
        self.root = Path(root or state_dir())
        self.tdir = self.root / "tickets"
        self.tdir.mkdir(parents=True, exist_ok=True)

    @contextlib.contextmanager
    def locked(self):
        fd = os.open(self.root / "state.lock", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            _lock(fd)
            yield
        finally:
            _unlock(fd)
            os.close(fd)

    def _next_seq(self):
        p = self.root / "seq"
        try:
            n = int(p.read_text().strip() or 0) + 1
        except (OSError, ValueError):
            n = 1
        p.write_text(str(n))
        return n

    def tickets(self, gc=True):
        """須在 locked() 內呼叫。持有者 fd 已關（行程死）→ 視為過期並清除。"""
        out = []
        for j in sorted(self.tdir.glob("*.json")):
            lk = j.with_suffix(".lock")
            if gc:
                try:
                    fd = os.open(lk, os.O_RDWR | os.O_CREAT, 0o600)
                except OSError:
                    continue
                alive = not _try_lock(fd)
                if not alive:
                    _unlock(fd)
                os.close(fd)
                if not alive:
                    for p in (j, lk):
                        with contextlib.suppress(OSError):
                            p.unlink()
                    continue
            try:
                out.append(json.loads(j.read_text(encoding="utf-8")))
            except (ValueError, OSError):
                continue
        return out

    def create(self, req, **extra):
        """須在 locked() 內呼叫。→ (ticket, held_fd)。"""
        seq = self._next_seq()
        tid = f"T{seq:09d}-{os.getpid()}-{random.randint(0, 0xffff):04x}"
        fd = os.open(self.tdir / f"{tid}.lock", os.O_RDWR | os.O_CREAT, 0o600)
        _lock(fd, block=False)
        t = dict(req, id=tid, seq=seq, status="waiting", pid=os.getpid(), t_enq=round(_now(), 1), **extra)
        self.write(t)
        return t, fd

    def write(self, t):
        p = self.tdir / f"{t['id']}.json"
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(t, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, p)

    def read(self, tid):
        try:
            return json.loads((self.tdir / f"{tid}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def remove(self, tid, fd=None):
        for suf in (".json", ".lock"):
            with contextlib.suppress(OSError):
                (self.tdir / f"{tid}{suf}").unlink()
        if fd is not None:
            _unlock(fd)
            with contextlib.suppress(OSError):
                os.close(fd)


# ───────────────────────── 校準（實測峰值 p95×1.2） ─────────────────────────
def rusage_peak():
    """本行程與已回收子行程的最大 RSS（bytes）；不支援 → 0。"""
    try:
        import resource
        m = max(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
        return int(m if sys.platform == "darwin" else m * KiB)
    except Exception:  # noqa: BLE001
        return 0


def record_peak(sd, key, cls, declared, peak, rc, secs, plat, src="cgroup"):
    p = Path(sd) / "peaks.ndjson"
    with contextlib.suppress(OSError):
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": round(_now()), "key": key, "cls": cls, "declared": declared, "peak": peak,
                                "rc": rc, "secs": round(secs, 1), "platform": plat, "src": src}) + "\n")
        if p.stat().st_size > 1 << 20:
            lines = p.read_text(encoding="utf-8").splitlines()[-2000:]
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")


def calibration(sd, key, n_min=3, window=20):
    """→ (p95×1.2, 可下修?)｜(None, False)。cgroup 量到的是整棵行程樹總和 → 可上可下；
    rusage 只量到單一行程最大值（多 worker 工作會低估）→ 只准上修，不得把准入量壓低（防低估重開超量疊加）。"""
    p = Path(sd) / "peaks.ndjson"
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None, False
    rows = []
    for x in lines:   # 逐行容錯（261125：WSL 斷電留下一行 NUL，整檔 json 失敗 → 全機校準靜默失效、ffmpeg 申報卡在 2G）
        x = x.strip().strip("\x00")
        if not x:
            continue
        with contextlib.suppress(ValueError):
            r = json.loads(x)
            if isinstance(r, dict):
                rows.append(r)
    rows = [r for r in rows if r.get("key") == key and (r.get("peak") or 0) > 0][-window:]
    if len(rows) < n_min:
        return None, False
    peaks = sorted(r["peak"] for r in rows)
    p95 = peaks[min(len(peaks) - 1, math.ceil(0.95 * len(peaks)) - 1)]
    lowerable = all(r.get("src", "cgroup") == "cgroup" for r in rows)
    return max(256 * MiB, int(p95 * 1.2)), lowerable


def calibrated(sd, key, n_min=3, window=20):
    return calibration(sd, key, n_min, window)[0]


# ───────────────────────── 取得租約（Python 介面） ─────────────────────────
class ResgateTimeout(Exception):
    pass


class Lease:
    def __init__(self, ledger, ticket, fd, req, budget, workers, fallback_fd=None, record=False):
        self.ledger, self.ticket, self._fd, self.req, self.budget = ledger, ticket, fd, req, budget
        self._record, self._t0 = record, _now()
        self.workers, self._fallback_fd = workers, fallback_fd
        self.gpu = req.get("gpu", True) and (budget.get("gpu") or False)
        self.mode = budget.get("mode", "safe")
        self.id = ticket.get("id") if ticket else None
        cap = budget.get("cpu") or req.get("cpu", 2)
        self.threads = max(1, min(req.get("cpu", 2), cap, 4 if self.mode == "safe" else cap))
        self.env = {"RESGATE_TICKET": self.id or "fallback", "RESGATE_WORKERS": str(workers),
                    "RESGATE_THREADS": str(self.threads), "RESGATE_MODE": self.mode, "RESGATE_GPU": "1" if self.gpu else "0"}

    def update(self, **kw):
        if self.ledger and self.ticket:
            with self.ledger.locked():
                t = self.ledger.read(self.id) or self.ticket
                t.update(kw)
                self.ledger.write(t)
                self.ticket = t

    def release(self, rc=0):
        if self._record and self.ledger and self.ticket:
            self._record = False
            peak = rusage_peak()
            if peak:   # 腳本內建租約的峰值估計＝max(本行程, 已回收子行程) ru_maxrss（單支最大，非總和）
                record_peak(self.ledger.root, self.req["key"], self.req["cls"], self.req["declared_mem"], peak, rc,
                            _now() - self._t0, self.budget.get("platform"), src="rusage")
        if self.ledger and self.ticket:
            with contextlib.suppress(OSError):
                with self.ledger.locked():
                    self.ledger.remove(self.id, self._fd)
            self.ticket = None
        if self._fallback_fd is not None:
            _unlock(self._fallback_fd)
            os.close(self._fallback_fd)
            self._fallback_fd = None

    def __enter__(self):
        return self

    def __exit__(self, et, ev, tb):
        self.release(0 if et is None else 1)


def _fallback_lock(timeout=None):
    """狀態目錄不可用 → 全機一把序列鎖（SerialFallback）。"""
    import tempfile
    p = Path(tempfile.gettempdir()) / f"fos-resgate-{getattr(os, 'getuid', lambda: 0)()}.lock"
    fd = os.open(p, os.O_RDWR | os.O_CREAT, 0o600)
    t0 = _now()
    while not _try_lock(fd):
        if timeout is not None and _now() - t0 > timeout:
            os.close(fd)
            raise ResgateTimeout("fallback lock timeout")
        time.sleep(1)
    return fd
