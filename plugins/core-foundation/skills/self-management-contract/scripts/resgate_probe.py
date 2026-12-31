#!/usr/bin/env python3
"""resgate_probe：跨設備偵測與 probe（resgate.py 拆檔 I45，純搬移；入口與 CLI＝resgate.py）"""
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

from resgate_core import HostEnv, KiB, MiB, PROBE_TTL, _now, state_dir  # noqa: F401


def _ok(env, argv, timeout=3):
    rc, out = env.run(argv, timeout)
    return out if rc == 0 else None


# ───────────────────────── 偵測（probe） ─────────────────────────
def detect_platform(env):
    if env.os_name == "nt":
        return "windows"
    if env.system == "Darwin":
        return "macos"
    v = (env.read("/proc/version") or "").lower()
    if "microsoft" in v or env.environ.get("WSL_DISTRO_NAME"):
        return "wsl"
    return "linux"


def read_meminfo(env):
    t = env.read("/proc/meminfo")
    if not t:
        return {}
    out = {}
    for line in t.splitlines():
        k, _, rest = line.partition(":")
        parts = rest.split()
        if parts and parts[0].isdigit():
            out[k.strip()] = int(parts[0]) * (KiB if len(parts) > 1 else 1)
    return out


def _cgroup_path(env):
    for line in (env.read("/proc/self/cgroup") or "").splitlines():
        if line.startswith("0::"):
            return line[3:].strip() or "/"
    return None


def _cgroup_ancestors(path):
    parts = [p for p in path.split("/") if p]
    return ["/" + "/".join(parts[:i]) if i else "" for i in range(len(parts), -1, -1)]


def cgroup_mem_limit(env):
    """自身 cgroup 及祖先 memory.max 最小值；無限制 → None。"""
    p = _cgroup_path(env)
    if p is None:
        return None
    best = None
    for a in _cgroup_ancestors(p):
        v = (env.read(f"/sys/fs/cgroup{a}/memory.max") or "").strip()
        if v.isdigit():
            best = int(v) if best is None else min(best, int(v))
    return best


def cgroup_cpu_limit(env):
    p = _cgroup_path(env)
    if p is None:
        return None
    best = None
    for a in _cgroup_ancestors(p):
        if "/resgate-" in a or a.endswith(".scope"):
            continue   # 單一工作的限核 scope（resgate run 的 CPUQuota、systemd-run --scope）不代表全機預算
        v = (env.read(f"/sys/fs/cgroup{a}/cpu.max") or "").split()
        if len(v) == 2 and v[0].isdigit() and v[1].isdigit() and int(v[1]):
            n = max(1, math.ceil(int(v[0]) / int(v[1])))
            best = n if best is None else min(best, n)
    return best


NV_BASE = "name,memory.total,memory.used,utilization.gpu"
NV_POWER = NV_BASE + ",temperature.gpu,temperature.gpu.tlimit,power.draw,power.limit,clocks_event_reasons.active"


def _num(x):
    try:
        return float(x)
    except ValueError:
        return None   # [N/A]／[Not Supported]


def _nvidia_power(f):
    """第 5 欄起＝溫度、離最高工作溫度的餘裕、功耗、功耗上限、降頻原因位元；缺欄或不支援 → 不帶該鍵。"""
    g = {k: _num(v) for k, v in zip(("temp", "tlimit", "power", "power_limit"), f[4:8])}
    if len(f) >= 9:
        try:
            g["throttle"] = int(f[8], 16)
        except ValueError:
            pass
    return {k: v for k, v in g.items() if v is not None}


def _parse_nvidia(out):
    gpus = []
    for line in (out or "").splitlines():
        f = [x.strip() for x in line.split(",")]
        if len(f) >= 3 and f[1].replace(".", "").isdigit():
            gpus.append({"name": f[0], "total": int(float(f[1]) * MiB),
                         "used": int(float(f[2]) * MiB) if f[2].replace(".", "").isdigit() else None,
                         "util": float(f[3]) if len(f) >= 4 and f[3].replace(".", "").isdigit() else None, **_nvidia_power(f)})
    return gpus


def _nvidia_gpus(env, plat):
    cands = [env.which("nvidia-smi"), env.which("nvidia-smi.exe")]
    if plat == "wsl":
        cands.append("/usr/lib/wsl/lib/nvidia-smi")
    for b in [c for c in cands if c]:
        if not (env.which(b) or env.exists(b)):
            continue
        for q in (NV_POWER, NV_BASE):   # 舊驅動不認得新欄位時整個查詢失敗 → 退回基本欄位
            rc, out = env.run([b, "--query-gpu=" + q, "--format=csv,noheader,nounits"], 6)
            gpus = _parse_nvidia(out if rc == 0 else None)
            if gpus:
                return gpus
            if rc is None:
                break   # 逾時／起不來：再問一次只會多等
    return []


def _rocm_gpus(env):
    if not env.which("rocm-smi"):
        return []
    out = _ok(env, ["rocm-smi", "--showmeminfo", "vram", "--json"], 6)
    try:
        gpus = []
        for k, v in (json.loads(out or "{}") or {}).items():
            tot = v.get("VRAM Total Memory (B)")
            if tot:
                gpus.append({"name": k, "total": int(tot), "used": int(v.get("VRAM Total Used Memory (B)") or 0)})
        return gpus
    except (ValueError, AttributeError):
        return []


def detect_gpus(env, plat):
    """→ (gpus[{name,total,used}], unified:bool)。Apple Silicon＝共用 RAM（unified）。"""
    if plat == "macos":
        brand = _ok(env, ["sysctl", "-n", "machdep.cpu.brand_string"]) or ""
        return ([{"name": brand.strip() or "Apple GPU", "total": None, "used": None}], True) if "Apple" in brand else ([], False)
    return (_nvidia_gpus(env, plat) or _rocm_gpus(env)), False


def _powershell(env):
    return env.which("powershell.exe") or ("/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
                                          if env.exists("/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe") else None)


def wsl_host_query(env, timeout=3):
    """WSL 下 Windows 主機 RAM → ((total, free) bytes｜None, 是否逾時)。逾時＝interop／主機卡住（將失聯的前兆）。"""
    ps = _powershell(env)
    if not ps:
        return None, False
    out = _ok(env, [ps, "-NoProfile", "-NonInteractive", "-Command",
                    '$o=Get-CimInstance Win32_OperatingSystem; "$($o.TotalVisibleMemorySize) $($o.FreePhysicalMemory)"'], timeout)
    f = (out or "").split()
    if len(f) == 2 and f[0].isdigit() and f[1].isdigit():
        return (int(f[0]) * KiB, int(f[1]) * KiB), False
    return None, bool(getattr(env, "last_timed_out", False))


def wsl_host_mem(env, timeout=3):
    """WSL 下 Windows 主機 RAM → (total, free) bytes｜None。"""
    return wsl_host_query(env, timeout)[0]


def detect_limiter(env, plat):
    if plat not in ("linux", "wsl"):
        return "none"
    if not env.which("systemd-run"):
        return "none"
    state = (env.run(["systemctl", "--user", "is-system-running"], 3)[1] or "").strip()
    if state not in ("running", "degraded"):
        return "none"
    if not env.read("/sys/fs/cgroup/cgroup.controllers"):
        return "none"
    if _ok(env, ["systemd-run", "--user", "--scope", "-q", "-p", "MemoryMax=64M", "true"], 5) is None:
        return "none"
    return "systemd"


def _probe_cpus(env, plat):
    cpus = None
    if plat == "macos":
        v = _ok(env, ["sysctl", "-n", "hw.logicalcpu"])
        cpus = int(v) if v and v.strip().isdigit() else None
    if cpus is None:
        cpus = env.cpu_affinity() or env.cpu_count()
    if plat in ("linux", "wsl"):
        q = cgroup_cpu_limit(env)
        if q and cpus:
            cpus = min(cpus, q)
    return cpus


def _probe_ram(env, plat, f):
    """→ (total, swap)；linux／wsl 另寫 f["cgroup_max"]。"""
    total = swap = None
    if plat in ("linux", "wsl"):
        mi = read_meminfo(env)
        total, swap = mi.get("MemTotal"), mi.get("SwapTotal")
        cg = cgroup_mem_limit(env)
        f["cgroup_max"] = cg
        if total and cg:
            total = min(total, cg)
    elif plat == "macos":
        v = _ok(env, ["sysctl", "-n", "hw.memsize"])
        total = int(v) if v and v.strip().isdigit() else None
    elif plat == "windows":
        ms = env.win_memstatus()
        total = ms[0] if ms else None
    return total, swap


def probe(env=None):
    """偵測硬體事實（不含 config）。任何一項失敗記入 degraded（呼叫端據此降 safe）。"""
    env = env or HostEnv()
    plat = detect_platform(env)
    f = {"platform": plat, "ts": _now(), "degraded": [], "unified_gpu": False, "host_total": None}
    cpus = _probe_cpus(env, plat)
    if not cpus:
        f["degraded"].append("cpu-unknown")
    f["cpus"] = cpus
    total, swap = _probe_ram(env, plat, f)
    if not total:
        f["degraded"].append("ram-unknown")
    f["ram_limit"], f["swap_total"] = total, swap or 0
    # GPU
    try:
        gpus, unified = detect_gpus(env, plat)
    except Exception:  # noqa: BLE001
        gpus, unified = [], False
        f["degraded"].append("gpu-probe-error")
    f["gpus"], f["unified_gpu"] = gpus, unified
    # WSL 主機 RAM
    if plat == "wsl":
        hm = wsl_host_mem(env)
        if hm:
            f["host_total"] = hm[0]
        else:
            f["degraded"].append("host-ram-unknown")
    f["limiter"] = detect_limiter(env, plat)
    if plat == "windows":
        f["degraded"].append("platform-windows-serial")
    f["boot_id"] = (env.read("/proc/sys/kernel/random/boot_id") or "").strip() or None
    return f


def probe_cached(sd=None, env=None, refresh=False):
    sd = Path(sd or state_dir())
    p = sd / "probe.json"
    env = env or HostEnv()
    boot = (env.read("/proc/sys/kernel/random/boot_id") or "").strip() or None
    if not refresh and p.is_file():
        try:
            c = json.loads(p.read_text(encoding="utf-8"))
            if c.get("boot_id") == boot and _now() - c.get("ts", 0) < PROBE_TTL:
                return c
        except (ValueError, OSError):
            pass
    f = probe(env)
    try:
        sd.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(f), encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass
    return f
