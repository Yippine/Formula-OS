"""night_upload 的單例鎖與持有者程序查詢（SizeLaw 拆檔）。"""
from __future__ import annotations

import datetime as dt
import os
import re
import subprocess
from pathlib import Path

from queue_store import queue_lock


def _win_proc(pid: int) -> tuple:
    """Windows：（是否還在跑, 啟動時間字串）。不可用 os.kill(pid, 0)，那會送出 CTRL_C。"""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    k.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ctypes.get_last_error() == 5, ""   # 5＝拒絕存取＝程序存在
    try:
        code = wintypes.DWORD()
        alive = not k.GetExitCodeProcess(h, ctypes.byref(code)) or code.value == 259   # STILL_ACTIVE
        t = [wintypes.FILETIME() for _ in range(4)]
        ok = k.GetProcessTimes(h, *[ctypes.byref(x) for x in t])
        return alive, f"{t[0].dwHighDateTime}-{t[0].dwLowDateTime}" if ok else ""
    finally:
        k.CloseHandle(h)


def pid_alive(pid: int) -> bool:
    if os.name == "nt":
        return _win_proc(pid)[0]
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, OverflowError):
        return False
    except PermissionError:
        return True
    return True


def proc_start(pid: int) -> str:
    """程序啟動時間的識別字串（含開機代號，防重開機後 pid 重用）；查不到回空字串。"""
    if os.name == "nt":
        return _win_proc(pid)[1]
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        return f"{boot}-{stat.rsplit(')', 1)[1].split()[19]}"
    except (OSError, IndexError):
        return ""


def _boot_of(token: str) -> str:
    """識別字串裡的 Linux 開機代號；Windows 或舊格式沒有就回空字串。"""
    m = re.match(r"([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})-\d+$", token)
    return m.group(1) if m else ""


def rebooted_since(token: str) -> bool:
    """建鎖之後重開過機：上次的程序與它開的 rclone／7z 都不可能還在。查不到開機代號就當沒有。"""
    then, now = _boot_of(token), _boot_of(proc_start(os.getpid()))
    return bool(then and now and then != now)


def tools_running(names) -> bool:
    """names 裡任一外部工具還在跑（rclone、7z）；查不出就當有在跑（安全方向）。"""
    try:
        if os.name == "nt":
            r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace",
                               timeout=20)
            return r.returncode != 0 or any(f'"{n}.exe"' in r.stdout.lower() for n in names)
        r = subprocess.run(["pgrep", "-x", "|".join(names)], capture_output=True, timeout=20)
        return r.returncode != 1   # 1＝確定沒有；其他非 0＝pgrep 自己出錯
    except Exception:
        return True


def children_running() -> bool:
    """上傳程式被強殺時，它開的子程序會變孤兒繼續跑。"""
    return tools_running(("rclone", "7z", "7za", "7zz", "7zr"))


class Lock:
    """單例鎖：O_EXCL 建檔（不用 fcntl）。持有者程序已不在、或無法確認（舊格式、查不到啟動時間）但已逾 12 小時，
    才算過期；只要還有 rclone／7z 在跑，不論鎖多舊都不接管（--until-done 會連跑好幾晚，鎖齡不代表已停）。
    例外：建鎖後重開過機 → 直接接管。acquire 失敗後 residual=True＝持有者已不在、被還在跑的 rclone／7z 擋下。"""
    STALE_SEC = 12 * 3600

    def __init__(self, path, busy=children_running):
        self.path = Path(path)
        self.busy = busy
        self.mark = ""
        self.residual = False

    def _create(self) -> bool:
        mark = f"{os.getpid()} {dt.datetime.now().isoformat()} {proc_start(os.getpid())}"
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            return False
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(mark.encode())
        except OSError:   # 磁碟滿等：不留空鎖擋住之後 12 小時
            self.path.unlink(missing_ok=True)
            raise
        self.mark = mark
        return True

    def acquire(self) -> bool:
        self.residual = False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self._create():
            return True
        try:   # 判定過期→刪→重建整段互斥，兩個程序同時接管只有一個成功
            with queue_lock(self.path):
                if self.path.exists():
                    if not self._stale():
                        return False
                    self.path.unlink()
                return self._create()
        except (OSError, RuntimeError):
            return False

    def _stale(self) -> bool:
        old = dt.datetime.now().timestamp() - self.path.stat().st_mtime > self.STALE_SEC
        parts = self.path.read_text(encoding="utf-8", errors="replace").split()
        if not parts or not parts[0].isdigit():   # 剛建檔還沒寫完，或內容壞了
            return self._free(old)
        pid, token = int(parts[0]), parts[2] if len(parts) > 2 else ""
        if rebooted_since(token):
            return True
        cur = proc_start(pid) if pid_alive(pid) else None
        if cur is not None and token and cur == token:
            return False   # 同一個程序還在跑，跑多久都不接管
        gone = cur is None or bool(token and cur)   # 已結束，或 pid 被別的程序重用
        return self._free(old or gone)

    def _free(self, expired: bool) -> bool:
        self.residual = expired and self.busy()
        return expired and not self.residual

    def release(self):
        if not self.mark:
            return
        try:
            if self.path.read_text(encoding="utf-8") == self.mark:   # 已被接管就不刪別人的鎖
                self.path.unlink()
        except OSError:
            pass
        self.mark = ""
