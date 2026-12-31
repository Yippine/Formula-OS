"""monitor_ident.py — 監看的身分判斷（純函式，monitor.py 匯入並原名轉出）：程序是不是當初那支、卡是不是同一張、窗是不是同一個。"""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path


def alive(pid) -> bool:
    if not pid:
        return False
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def proc_start(pid) -> str:
    """程序啟動時刻（開機後的 tick 數）；讀不到 /proc（非 Linux、程序已死）→ ''。"""
    try:
        return Path(f"/proc/{int(pid)}/stat").read_text().rpartition(")")[2].split()[19]
    except (OSError, ValueError, TypeError, IndexError):
        return ""


def same_proc(pid, start) -> bool:
    """pid 還活著，而且是當初登記的那支：重開機後編號會被別的程式拿走，只看編號會把死的當活的。
    沒記啟動時刻（舊紀錄）或讀不到 → 退回只看編號。"""
    return alive(pid) and (not start or not proc_start(pid) or proc_start(pid) == str(start))


def _before_boot(ts: str | None) -> bool:
    """開始時間早於這次開機 → 那支程序必已不在（與 sessions-contract chain_guard 同判法）。"""
    try:
        boot = next(int(x.split()[1]) for x in Path("/proc/stat").read_text().splitlines() if x.startswith("btime"))
        return dt.datetime.fromisoformat(ts).timestamp() < boot - 2
    except (OSError, ValueError, TypeError, StopIteration):
        return False


def _bare(acs: str | None) -> str:
    return str(acs or "").rpartition(":")[2]


def same_card(a: str | None, b: str | None) -> bool:
    """repo:name 與 name 視為同卡；兩邊都帶 repo 時 repo 也要相同。"""
    ra, _, na = str(a or "").rpartition(":")
    rb, _, nb = str(b or "").rpartition(":")
    return na == nb and (not ra or not rb or ra == rb)


def ccs8(sid):
    """8 碼視窗代號：Codex 編號開頭是時間戳、一分鐘內開的窗會相同 → 取末 8；其餘取前 8（與 sessions-contract sv_notify_state.ccs8 同義，本包不跨包 import）。"""
    s = str(sid or "")
    return s[-8:] if len(s) == 36 and s[14] == "7" else s[:8]


def same_ccs(a, b) -> bool:
    """同一窗：全碼相等，或一邊只存 8 碼時比 8 碼。"""
    a, b = str(a or ""), str(b or "")
    return bool(a and b) and (a == b or (min(len(a), len(b)) <= 8 and ccs8(a) == ccs8(b)))


def norm_until(u: str | None) -> str:
    kind, _, arg = str(u or "").partition(":")
    if kind == "acs-idle":
        return "acs-idle:" + ",".join(sorted({_bare(x.strip()) for x in arg.split(",") if x.strip()}))
    return f"{kind}:{arg.strip()}" if u else ""
