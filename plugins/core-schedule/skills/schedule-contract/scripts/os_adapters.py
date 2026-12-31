#!/usr/bin/env python3
"""os_adapters.py — schedule 平台 adapter：observe（唯讀查 OS 實況）＋ plan（產生同步動作）。

平台鍵（entry.platform）：
  windows-task  Windows Task Scheduler（經 WSL interop 呼叫 schtasks.exe／powershell.exe）
  systemd-user  systemd user timer（~/.config/systemd/user/{os_ref}.timer/.service）
  systemd-system  systemd 系統層 timer（/etc/systemd/system/；需 sudo，sync 只出計畫不 apply）
  crontab       使用者 crontab（以 `# schedule:{slug}` 標記行管理）
  hook          Claude Code hook（事件觸發，無牆鐘；只登記、只查檔存在，永不 apply）
  bot           預留：未來 bot 實體（Line／Telegram）；目前只登記，sync 跳過

observe() 永遠唯讀。plan() 只回傳「將執行的指令」，真正執行由 schedule.py sync --apply 決定。
補跑（reconcile.py）用：runnable()＝當前環境能否安全執行、run_now()＝請 OS 跑已登記排程、last_success()＝OS 端成功證據。
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

import cron_expr

SYSTEMD_DIR = Path.home() / ".config/systemd/user"
SYSTEMD_SYS_DIR = Path("/etc/systemd/system")
LOCAL_TZ = datetime.now().astimezone().tzinfo
WSL_WIN_DIRS = ("/mnt/c/Windows/System32", "/mnt/c/Windows/System32/WindowsPowerShell/v1.0")
WIN_DAYS = {"sun": "Sunday", "mon": "Monday", "tue": "Tuesday", "wed": "Wednesday",
            "thu": "Thursday", "fri": "Friday", "sat": "Saturday"}


if os.environ.get("WSL_DISTRO_NAME") or Path("/proc/sys/fs/binfmt_misc/WSLInterop").exists():
    # systemd／cron 叫起來時 PATH 沒有 Windows 目錄；補上才找得到 schtasks.exe／powershell.exe
    os.environ["PATH"] = os.pathsep.join([os.environ.get("PATH", ""), *WSL_WIN_DIRS])


def _run(cmd, timeout=40):
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, b"", str(e).encode()


def _iso_duration_minutes(text):
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", text or "")
    if not m:
        return None
    d, h, mi, _ = (int(x or 0) for x in m.groups())
    return d * 1440 + h * 60 + mi


# ------------------------------------------------------------------ windows
def _decode_schtasks(raw):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    raw = raw.replace(b"\x00", b"")
    for enc in ("utf-8", "cp950"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def _win_trigger_times(trig, ns):
    start = trig.findtext(f"{ns}StartBoundary") or ""
    m = re.search(r"T(\d\d):(\d\d)", start)
    if not m:
        return [], None
    t0 = int(m.group(1)) * 60 + int(m.group(2))
    rep = trig.find(f"{ns}Repetition")
    if rep is None:
        return [f"{t0 // 60:02d}:{t0 % 60:02d}"], None
    iv = _iso_duration_minutes(rep.findtext(f"{ns}Interval"))
    du = _iso_duration_minutes(rep.findtext(f"{ns}Duration")) if rep.find(f"{ns}Duration") is not None else None
    if not iv:
        return [f"{t0 // 60:02d}:{t0 % 60:02d}"], None
    span = du if du is not None else 1440 - iv
    times = [t0 + k * iv for k in range(span // iv + 1) if t0 + k * iv < 1440]
    return [f"{t // 60:02d}:{t % 60:02d}" for t in times], {"interval_min": iv, "duration_min": du}


def observe_windows(name):
    if not shutil.which("schtasks.exe"):
        return {"exists": None, "error": "schtasks.exe 不可用（非 WSL interop 環境）"}
    rc, out, err = _run(["schtasks.exe", "/query", "/tn", name, "/xml"])
    if rc != 0:
        return {"exists": False}
    text = re.sub(r"<\?xml[^>]*\?>", "", _decode_schtasks(out)).strip()
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        return {"exists": True, "error": f"XML 解析失敗：{e}"}
    ns = "{http://schemas.microsoft.com/windows/2004/02/mit/task}"
    st = root.find(f"{ns}Settings")
    flag = lambda k, d="false": ((st.findtext(f"{ns}{k}") if st is not None else None) or d) == "true"
    times, reps, days = [], [], []
    for trig in root.iter(f"{ns}CalendarTrigger"):
        t, rep = _win_trigger_times(trig, ns)
        times += t
        if rep:
            reps.append(rep)
        wk = trig.find(f"{ns}ScheduleByWeek/{ns}DaysOfWeek")
        if wk is not None:
            days += [c.tag.replace(ns, "")[:3].lower() for c in wk]
    ex = root.find(f".//{ns}Exec")
    command = ""
    if ex is not None:
        command = f'{ex.findtext(f"{ns}Command") or ""} {ex.findtext(f"{ns}Arguments") or ""}'.strip()
    info = {}
    ps = f"Get-ScheduledTaskInfo -TaskName '{name}' | Select LastRunTime,LastTaskResult,NextRunTime,NumberOfMissedRuns | ConvertTo-Json -Compress"
    rc2, out2, _ = _run(["powershell.exe", "-NoProfile", "-Command", ps])
    if rc2 == 0:
        try:
            raw = json.loads(out2.decode("utf-8", "replace"))
            conv = lambda v: datetime.fromtimestamp(int(re.search(r"\d+", v).group()) / 1000, LOCAL_TZ).isoformat() if v else None
            res = raw.get("LastTaskResult")
            info = {"last_run": conv(raw.get("LastRunTime")), "next_run": conv(raw.get("NextRunTime")),
                    "last_result": f"0x{res & 0xFFFFFFFF:08X}" if isinstance(res, int) else None,
                    "missed": raw.get("NumberOfMissedRuns")}
        except (ValueError, AttributeError):
            pass
    enabled = (st.findtext(f"{ns}Enabled") if st is not None else None) != "false"
    return {"exists": True, "enabled": enabled, "times": sorted(set(times)), "days": sorted(set(days)),
            "repetition": reps, "wake": flag("WakeToRun"), "catch_up": flag("StartWhenAvailable"),
            "logon": root.findtext(f".//{ns}LogonType"), "command": command, **info}


def plan_windows(entry, c):
    if not c:  # 事件觸發（喚醒／登入／解鎖）無牆鐘，XML 註冊；只出計畫，交管理員執行
        import wake_setup
        return {"kind": "powershell", "script": wake_setup.windows_script(entry["os_ref"], entry["command"])}
    w = cron_expr.to_windows_triggers(c)
    trig = []
    for t in w["times"]:
        if w["kind"] == "weekly":
            days = ",".join(WIN_DAYS[d] for d in w["days"])
            trig.append(f"New-ScheduledTaskTrigger -Weekly -DaysOfWeek {days} -At '{t}'")
        else:
            trig.append(f"New-ScheduledTaskTrigger -Daily -At '{t}'")
    exe, _, args = (entry.get("command") or "").partition(" ")
    tr = entry.get("trigger") or {}
    lines = [
        f"$name = '{entry['os_ref']}'",
        "$triggers = @(" + ", ".join(f"({x})" for x in trig) + ")",
        f"$action = New-ScheduledTaskAction -Execute '{exe}' -Argument '{args.replace(chr(39), chr(39) * 2)}'",
        "$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 15)"
        + (" -StartWhenAvailable" if tr.get("catch_up") else "") + (" -WakeToRun" if tr.get("wake") else ""),
        "Register-ScheduledTask -TaskName $name -Trigger $triggers -Action $action -Settings $settings -Force | Out-Null",
    ]
    return {"kind": "powershell", "script": "\n".join(lines)}


# ------------------------------------------------------------------ systemd
def _unit_kv(path):
    kv = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith(("#", ";", "[")):
                k, v = line.split("=", 1)
                kv.setdefault(k.strip(), []).append(v.strip())
    return kv


def observe_systemd(unit, system=False):
    base = unit[:-6] if unit.endswith(".timer") else unit
    d = SYSTEMD_SYS_DIR if system else SYSTEMD_DIR
    tpath, spath = d / f"{base}.timer", d / f"{base}.service"
    if not tpath.exists():
        return {"exists": False}
    t, s = _unit_kv(tpath), _unit_kv(spath)
    obs = {"exists": True, "calendar": t.get("OnCalendar", []), "every": (t.get("OnUnitActiveSec") or [None])[0],
           "on_boot": (t.get("OnBootSec") or [None])[0], "catch_up": (t.get("Persistent") or ["false"])[0] == "true",
           "command": (s.get("ExecStart") or [""])[0], "command_post": s.get("ExecStartPost", [])}
    if shutil.which("systemctl"):
        rc, out, _ = _run(["systemctl", *([] if system else ["--user"]), "show", f"{base}.timer", "-p",
                           "ActiveState,UnitFileState,LastTriggerUSec,NextElapseUSecRealtime"])
        if rc == 0:
            p = dict(l.split("=", 1) for l in out.decode().splitlines() if "=" in l)
            obs.update(active=p.get("ActiveState"), enabled=p.get("UnitFileState") == "enabled",
                       last_run=p.get("LastTriggerUSec") or None, next_run=p.get("NextElapseUSecRealtime") or None)
    return obs


def plan_systemd(entry, c, system=False):
    base = entry["os_ref"][:-6] if entry["os_ref"].endswith(".timer") else entry["os_ref"]
    d, ctl = (SYSTEMD_SYS_DIR, "sudo systemctl") if system else (SYSTEMD_DIR, "systemctl --user")
    tr = entry.get("trigger") or {}
    timer = ["[Unit]", f"Description={entry.get('title', base)} (schedule:{entry['slug']})", "", "[Timer]"]
    if c:
        timer.append(f"OnCalendar={cron_expr.to_systemd_oncalendar(c)}")
    if entry.get("every"):
        timer.append(f"OnUnitActiveSec={entry['every']}")
    if tr.get("on_boot"):
        timer.append(f"OnBootSec={tr['on_boot']}")
    if tr.get("catch_up"):
        timer.append("Persistent=true")
    timer += ["", "[Install]", "WantedBy=timers.target", ""]
    svc = ["[Unit]", f"Description={entry.get('title', base)} (schedule:{entry['slug']})", "", "[Service]",
           "Type=oneshot"]
    if entry.get("cwd"):
        svc.append(f"WorkingDirectory={entry['cwd']}")
    svc.append(f"ExecStart={entry['command']}")
    svc += [f"ExecStartPost={x}" for x in entry.get("command_post") or []] + [""]
    return {"kind": "systemd-system" if system else "systemd",
            "files": {str(d / f"{base}.timer"): "\n".join(timer), str(d / f"{base}.service"): "\n".join(svc)},
            "after": [f"{ctl} daemon-reload", f"{ctl} enable --now {base}.timer"]}


# ------------------------------------------------------------------ crontab
def observe_crontab(slug):
    if not shutil.which("crontab"):
        return {"exists": None, "error": "crontab 不可用"}
    rc, out, _ = _run(["crontab", "-l"])
    lines = out.decode("utf-8", "replace").splitlines() if rc == 0 else []
    for i, line in enumerate(lines):
        if line.strip() == f"# schedule:{slug}" and i + 1 < len(lines):
            parts = lines[i + 1].split(None, 5)
            return {"exists": True, "cron": " ".join(parts[:5]), "command": parts[5] if len(parts) > 5 else ""}
    return {"exists": False}


def plan_crontab(entry, c):
    return {"kind": "crontab", "marker": f"# schedule:{entry['slug']}",
            "line": f"{c['norm']} {entry['command']}"}


# ------------------------------------------------------------------ hook / bot
def observe_hook(entry, repo_root):
    ref = entry.get("os_ref") or ""
    p = (repo_root / ref) if ref else None
    return {"exists": bool(p and p.exists()), "path": ref}


def observe(entry, repo_root):
    plat = entry.get("platform")
    if plat == "windows-task":
        return observe_windows(entry["os_ref"])
    if plat in ("systemd-user", "systemd-system"):
        return observe_systemd(entry["os_ref"], system=plat == "systemd-system")
    if plat == "crontab":
        return observe_crontab(entry["slug"])
    if plat == "hook":
        return observe_hook(entry, repo_root)
    return {"exists": None, "note": f"{plat}：登記簿條目，無 OS 實體可查"}


# ------------------------------------------------------------------ 補跑用
def _unit_base(ref):
    return ref[:-6] if ref.endswith(".timer") else ref


def runnable(entry):
    """當前環境能否安全補跑：(True, None) 或 (False, reason)。reason∈env_unavailable｜sudo_needed｜unsupported。"""
    plat = entry.get("platform")
    if plat == "systemd-system":
        return False, "sudo_needed"
    if plat == "systemd-user":
        base = _unit_base(entry.get("os_ref") or "")
        ok = shutil.which("systemctl") and (SYSTEMD_DIR / f"{base}.service").exists()
        if ok and _run(["systemctl", "--user", "show", f"{base}.service", "-p", "Id"], 15)[0] == 0:
            return True, None
        return False, "env_unavailable"
    if plat == "windows-task":
        if shutil.which("schtasks.exe") and _run(["schtasks.exe", "/query", "/tn", entry.get("os_ref") or ""])[0] == 0:
            return True, None
        return False, "env_unavailable"
    if plat == "crontab":
        cwd = entry.get("cwd")
        return (True, None) if entry.get("command") and (not cwd or Path(cwd).is_dir()) else (False, "env_unavailable")
    return False, "unsupported"


def _ps_state(name):
    rc, out, _ = _run(["powershell.exe", "-NoProfile", "-Command", f"(Get-ScheduledTask -TaskName '{name}').State"], 40)
    return out.decode("utf-8", "replace").strip() if rc == 0 else ""


def _win_direct(entry, timeout):
    """schtasks /Run 被 ACL 擋（使用者對工作只有讀取權）時，以同一使用者身分直接跑已登記的 command；不提權。"""
    args = [a.strip('"') for a in shlex.split(entry.get("command") or "", posix=False)]
    if not args:
        return {"status": "failed", "detail": "無 command 可直接執行"}
    rc, _, err = _run(args, timeout)
    return {"status": "ok" if rc == 0 else "failed", "detail": f"direct exit {rc} {_decode_schtasks(err).strip()[:120]}".strip()}


def _run_windows(entry, timeout, poll=20):
    name = entry["os_ref"]
    rc, out, err = _run(["schtasks.exe", "/Run", "/TN", name])
    if rc != 0:
        return _win_direct(entry, timeout)
    deadline = time.monotonic() + timeout
    time.sleep(min(poll, 5))
    while time.monotonic() < deadline:
        if _ps_state(name) != "Running":
            res = observe_windows(name).get("last_result")
            return {"status": "ok" if res == "0x00000000" else "failed", "detail": f"schtasks /Run，結果 {res}"}
        time.sleep(poll)
    return {"status": "timeout", "detail": f"逾 {timeout}s 仍在執行（交 OS 的 IgnoreNew 防疊跑）"}


def run_now(entry, timeout):
    """請 OS 跑已登記的排程（環境、權限與單實例保護都沿用）；回 {status: ok|failed|timeout, detail}。"""
    plat = entry.get("platform")
    if plat == "systemd-user":
        base = _unit_base(entry["os_ref"])
        rc, _, err = _run(["systemctl", "--user", "start", f"{base}.service"], timeout)
        return {"status": "ok" if rc == 0 else ("timeout" if rc == 127 else "failed"),
                "detail": f"systemctl start exit {rc} {err.decode('utf-8', 'replace').strip()[:120]}".strip()}
    if plat == "windows-task":
        return _run_windows(entry, timeout)
    if plat == "crontab":
        try:
            p = subprocess.run(["bash", "-c", entry["command"]], cwd=entry.get("cwd") or None, capture_output=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as e:
            return {"status": "timeout", "detail": str(e)[:120]}
        return {"status": "ok" if p.returncode == 0 else "failed", "detail": f"exit {p.returncode}"}
    return {"status": "failed", "detail": f"{plat} 不支援補跑"}


def last_success(entry):
    """OS 端「上次成功」時刻（aware datetime）；查不到或失敗回 None。"""
    plat = entry.get("platform")
    if plat == "windows-task" and shutil.which("schtasks.exe"):
        o = observe_windows(entry["os_ref"])
        if o.get("last_run") and o.get("last_result") in ("0x00000000", "0x00041301"):
            return datetime.fromisoformat(o["last_run"])
    if plat in ("systemd-user", "systemd-system") and shutil.which("systemctl"):
        base = _unit_base(entry["os_ref"])
        rc, out, _ = _run(["systemctl", *([] if plat == "systemd-system" else ["--user"]), "show", f"{base}.service", "--timestamp=unix",
                           "-p", "ExecMainExitTimestamp", "-p", "Result"], 15)
        kv = dict(l.split("=", 1) for l in out.decode("utf-8", "replace").splitlines() if "=" in l) if rc == 0 else {}
        m = re.fullmatch(r"@(\d+)", kv.get("ExecMainExitTimestamp", ""))
        if m and kv.get("Result") == "success":
            return datetime.fromtimestamp(int(m.group(1)), LOCAL_TZ)
    return None


def plan(entry, c):
    plat = entry.get("platform")
    if plat == "windows-task":
        return plan_windows(entry, c)
    if plat in ("systemd-user", "systemd-system"):
        return plan_systemd(entry, c, system=plat == "systemd-system")
    if plat == "crontab" and c:
        return plan_crontab(entry, c)
    return None
