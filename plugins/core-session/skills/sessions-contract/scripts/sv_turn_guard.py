"""開發端回合保護。巡檢共用一次觀測，實際動手必須重新抓清單。"""
import fcntl
import json
import math
import os
import re
import subprocess
import time
from pathlib import Path

DEFAULT_MIN = 90
UNKNOWN = "回合狀態未知"
BUSY = "回合執行中"
SID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.I)


def snapshot():
    from session_views import agents_json
    try:
        return agents_json(timeout=10)
    except (OSError, RuntimeError, ValueError, TypeError, subprocess.SubprocessError):
        return None


def _registry():
    return Path(os.environ.get("SUPERVISE_SESSIONS_DIR") or
                Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "sessions")


def _session(sid, pid=None):
    """本機登記只採信完整 ID、仍屬同程序的 PID。"""
    from sv_watch import _same_process
    root = _registry()
    files = [root / f"{int(pid)}.json"] if pid else root.glob("*.json")
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        except ValueError:
            if pid:
                raise
            continue
        if (isinstance(data, dict) and data.get("sessionId") == sid
                and (not pid or data.get("pid") == pid) and _same_process(data)):
            return data
    return {}


def _observe(sid, row, now):
    """程序起點不等於本輪起點。缺輪次資料時，以第一次連續忙碌觀測起算，跨程序共用。"""
    root = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "turn-guard"
    path = root / sid
    if not row and not path.exists():
        return ""
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        raw = f.read()
        if not row:
            f.truncate(0)
            return ""
        stamp = row.get("statusUpdatedAt")
        token = [row.get("id"), row.get("pid"), stamp]
        prev = json.loads(raw) if raw else {}
        start = stamp / 1000 if isinstance(stamp, (int, float)) else None
        if not start or not 0 < start <= now:
            start = prev.get("since", now) if prev.get("token") == token else now
        start = min(start, now)
        if prev != {"token": token, "since": start}:
            f.truncate(0)
            json.dump({"token": token, "since": start}, f)
    try:
        limit = float(os.environ.get("SESSION_TURN_MAX_MIN", DEFAULT_MIN))
    except ValueError:
        limit = DEFAULT_MIN
    if not math.isfinite(limit) or limit <= 0:
        limit = DEFAULT_MIN
    return BUSY if now - start < limit * 60 else ""


def _match(sid, jobs, job):
    if not isinstance(sid, str) or not SID.fullmatch(sid) or jobs is None:
        return None, UNKNOWN
    matches = [j for j in jobs if j.get("sessionId") == sid or (job is not None and j.get("id") == job)]
    if not matches and job is None:
        return None, ""
    if len(matches) != 1:
        return None, UNKNOWN
    row = matches[0]
    if row.get("sessionId") != sid or (job is not None and row.get("id") != job):
        return None, "job 與完整 session ID 不符"
    return row, ""


def _busy(row):
    return row.get("state") == "working" or row.get("status") == "busy"


def _known(row):
    return (row.get("state") in (None, "done", "blocked", "idle", "stopped", "failed", "completed")
            and row.get("status") in (None, "idle", "waiting", "done", "stopped")
            and (row.get("state") or row.get("status")))


def running(row, explicit=False):
    """停止程序前任一忙碌訊號都有效，不讀寫回合計時。"""
    sid, pid = row.get("sessionId"), row.get("pid")
    if not sid:
        return _busy(row)
    try:
        reg = _session(sid, pid)
    except (OSError, ValueError, TypeError):
        return True
    if reg.get("status") in ("busy", "shell"):
        return True
    # 明示停窗只可清理無 PID 且無存活登記的清單殘留。
    return _busy(row) and (not explicit or bool(pid or reg))


def stop_guard(sid, jobs, *, job=None, explicit=False):
    row, why = _match(sid, jobs, job)
    if not row:
        return why or UNKNOWN
    if running(row, explicit):
        return BUSY
    return "" if _known(row) or _busy(row) else UNKNOWN


def guard(sid, jobs, *, job=None, offline=False, now=None, explicit=False):
    """只供催辦、停滯與換主判斷。stop／rm 必須另用 stop_guard。"""
    row, why = _match(sid, jobs, job)
    if why or (not row and not offline):
        return why or UNKNOWN
    if explicit:
        return ""
    busy = _busy(row or {})
    if row and not busy and not _known(row):
        return UNKNOWN
    try:
        if busy:
            pid = row.get("pid")
            reg = _session(sid, pid) if pid else {}
            if row.get("state") == "working" and not reg:
                busy = False
            row = dict(row, statusUpdatedAt=reg.get("statusUpdatedAt"))
        return _observe(sid, row if busy else None, time.time() if now is None else now)
    except (OSError, ValueError, TypeError, AttributeError):
        return UNKNOWN


def recheck(sid, job, refresh, *, explicit=False, check=guard):
    try:
        return check(sid, refresh(), job=job, explicit=explicit)
    except (OSError, RuntimeError, ValueError, TypeError, subprocess.SubprocessError):
        return UNKNOWN


def stop_recheck(sid, job, refresh, *, explicit=False):
    return recheck(sid, job, refresh, explicit=explicit, check=stop_guard)


def absent(sid, job, jobs):
    """已清出的舊窗只可從退出紀錄還原，須證實未重新出現。"""
    from session_views import live_from_sessions
    if not job or not SID.fullmatch(sid or "") or jobs is None:
        return False
    live = live_from_sessions()
    unknown = getattr(live, "unknown", ())
    return (sid not in live and sid not in unknown and None not in unknown
            and not any(j["id"] == job or j.get("sessionId") == sid for j in jobs))


def observe(sid, cache=None, now=None, directory=None):
    if not sid:
        return ""
    if not SID.fullmatch(sid):
        return UNKNOWN
    from session_views import live_from_sessions
    from sv_host_bell import seat_presence
    if cache is None:
        cache = {}
    if "jobs" not in cache:
        cache.update(jobs=snapshot(), live=live_from_sessions(_registry()))
    jobs, live = cache["jobs"], cache["live"]
    if any(j.get("sessionId") == sid for j in jobs or ()):
        return guard(sid, jobs, now=now)
    try:
        reg = _session(sid)
        if reg:
            return _observe(sid, None if reg.get("status") in ("idle", "waiting") else reg,
                            time.time() if now is None else now)
        seat = seat_presence([sid], live, directory or ".")[sid]
        status = seat["status"]
        if os.environ.get("SUPERVISE_SESSIONS_DIR") and seat.get("host") == "claude":
            # 監督指定的本機登記目錄與預設宿主清單可能不同，須排除 PID 重用。
            if getattr(live, "registry_visible", False) and not getattr(live, "unknown", ()):
                status = "offline"
        if status == "online":
            return _observe(sid, {"id": "interactive"}, time.time() if now is None else now)
        if status == "offline":
            return _observe(sid, None, now)
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return UNKNOWN


def queue_busy(row, force, takeover):
    if force or takeover or not row or row.get("state") != "working":
        return False
    return bool(guard(row.get("sessionId"), [row]))


def suffix(plan):
    return "：" + plan["turn_guard"] if plan.get("turn_guard") else ""


def marked(rc, code):
    return "spawn+舊端 %s" % code if rc in (0, None) else "spawn（舊端未標記）"
