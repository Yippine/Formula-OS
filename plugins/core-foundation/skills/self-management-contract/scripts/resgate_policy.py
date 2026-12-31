#!/usr/bin/env python3
"""resgate_policy：推導預算／准入／取樣／燈號（resgate.py 拆檔 I45，純搬移；入口與 CLI＝resgate.py）"""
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

from resgate_core import CLASSES, GiB, MiB, PRIO_RANK, THRESHOLDS, _now, parse_size  # noqa: F401
from resgate_health import health_reasons, read_kernel_errors, sample_frag
from resgate_probe import _cgroup_path, _ok, detect_gpus, read_meminfo, wsl_host_mem, wsl_host_query  # noqa: F401


# ───────────────────────── 推導預算 ─────────────────────────
def _gpu_part(facts, cfg):
    """GPU／VRAM 推導 → (gpus, unified, vtot, vres, vram)。"""
    gpus = [] if str(cfg.get("gpu", "auto")).lower() == "off" else (facts.get("gpus") or [])
    unified = bool(facts.get("unified_gpu")) and bool(gpus)
    big = max((g for g in gpus if g.get("total")), key=lambda g: g["total"], default=None)
    # 261122：桌面保留 max(2G, 12%)（原 1G 不足，生圖吃滿顯存 → Windows 當機），config vram_reserve 可覆寫
    vtot = big["total"] if big and not unified else 0
    vres = parse_size(cfg.get("vram_reserve")) if cfg.get("vram_reserve") is not None else int(max(2 * GiB, 0.12 * vtot))
    vram = max(0, vtot - vres) if vtot else 0
    return gpus, unified, vtot, vres, vram


def _host_part(facts, lim):
    if facts.get("host_total") and lim:
        ht = facts["host_total"]
        return max(0, int(ht - lim - max(6 * GiB, 0.12 * ht)))
    return None


def _derive_overrides(b, cfg):
    """使用者覆寫（最後套用，明示值優先於自動降級）。"""
    bo = cfg.get("budget") or {}
    for k in ("ram", "vram", "host"):
        if bo.get(k) is not None:
            b[k] = parse_size(bo[k])
    if bo.get("cpu") is not None:
        b["cpu"] = int(bo["cpu"])
    if cfg.get("max_heavy") is not None:
        b["max_heavy"] = max(1, int(cfg["max_heavy"]))
    if cfg.get("total_heavy_max") is not None:
        b["total_heavy_max"] = max(1, int(cfg["total_heavy_max"]))
    lm = str(cfg.get("limiter", "auto")).lower()
    if lm in ("none", "rlimit") or (lm == "systemd" and b["limiter"] == "systemd"):
        b["limiter"] = lm
    if cfg.get("workers_cap") is not None:
        b["workers_cap"] = int(cfg["workers_cap"])


def derive(facts, cfg=None, cfg_err=None):
    """facts＋config → budget。safe 條件：probe 有 degraded、config 讀不懂、或 mode: safe。"""
    cfg = cfg or {}
    reasons = list(facts.get("degraded") or [])
    if cfg_err:
        reasons.append(cfg_err)
    lim = facts.get("ram_limit")
    ram = int(lim - max(2 * GiB, 0.15 * lim)) if lim else None
    cpus = facts.get("cpus")
    cpu = max(1, cpus - 2) if cpus else None
    gpus, unified, vtot, vres, vram = _gpu_part(facts, cfg)
    host = _host_part(facts, lim)
    max_heavy = max(1, min(4, int(ram // (8 * GiB)))) if ram else 1
    b = {"platform": facts.get("platform"), "ram": ram, "cpu": cpu, "vram": vram, "host": host,
         "unified_gpu": unified, "gpu": bool(gpus), "max_heavy": max_heavy, "limiter": facts.get("limiter", "none"),
         "vram_total": vtot, "vram_reserve": vres if vtot else 0, "gpu_heavy_max": max(1, int(cfg.get("gpu_heavy_max", 1))),
         "ram_limit": lim, "host_total": facts.get("host_total"), "swap_total": facts.get("swap_total") or 0,
         "workers_cap": None, "mode": "normal", "reasons": reasons}
    if reasons or str(cfg.get("mode", "auto")).lower() == "safe" or ram is None:
        b["mode"], b["max_heavy"], b["workers_cap"] = "safe", 1, 2
        if str(cfg.get("mode", "")).lower() == "safe" and "config-mode-safe" not in reasons:
            reasons.append("config-mode-safe")
    _derive_overrides(b, cfg)
    return b


def class_spec(cls, cfg=None):
    spec = dict(CLASSES.get(cls) or CLASSES["generic"])
    spec.update(((cfg or {}).get("classes") or {}).get(cls) or {})
    return spec


def _apply_vram(req, budget, v):
    """VRAM 申報量套進請求（unified／獨立顯卡／無 GPU 三路）。"""
    if budget.get("unified_gpu"):
        req["mem"] += budget["ram"] // 2 if v == "all" and budget.get("ram") else (0 if v == "all" else int(v))
        req["notes"].append("unified-gpu:vram→ram")
    elif budget.get("vram"):
        req["vram"] = budget["vram"] if v == "all" else int(v)
    else:  # 無 GPU 卻申報 VRAM → 走 CPU 路線、獨佔重工作槽（一次一個）
        req["gpu"], req["exclusive"] = False, True
        req["notes"].append("no-gpu:cpu-fallback-exclusive")


def resolve_request(cls, budget, cfg=None, mem=None, vram=None, host=None, cpu=None, prio="normal", key=None,
                    calib=None, calib_lowerable=True):
    """申報量 → 准入用請求。明示值＞類別預設；校準值（≥3 筆 p95×1.2）覆蓋准入量。"""
    spec = class_spec(cls, cfg)
    declared = parse_size(mem) if mem is not None else parse_size(spec.get("mem", "2G"))
    eff = declared
    if calib and (cfg or {}).get("calibrate", True) is not False:
        eff = calib if calib_lowerable else max(declared, calib)
    v = parse_size(vram) if vram is not None else parse_size(spec.get("vram"))
    h = parse_size(host) if host is not None else parse_size(spec.get("host"))
    c = int(cpu) if cpu is not None else int(spec.get("cpu", 2))
    req = {"cls": cls, "key": key or cls, "mem": int(eff), "declared_mem": int(declared), "calibrated": bool(calib),
           "vram": 0, "host": int(h or 0), "cpu": c, "heavy": bool(spec.get("heavy", True)),
           "singleton": bool(spec.get("singleton", False)), "prio": prio if prio in PRIO_RANK else "normal",
           "gpu": True, "exclusive": False, "notes": [],
           # 即時剩餘顯存檢查：comfyui 類（顯存由常駐 server 自己持有）與 vram=all（單例／獨佔）不適用
           "vram_live": bool(spec.get("vram_live", True)) and v != "all"}
    if v:
        _apply_vram(req, budget, v)
    if req["host"] and budget.get("platform") != "wsl":
        req["host"] = 0  # 非 WSL：主機 RAM 即本機 RAM，已含在 mem
    return clamp_to_budget(req, budget)


def clamp_to_budget(req, budget):
    """申報量（含校準值）＞預算總量 → 夾到預算上限＋標 over_budget（261123 qa 校準 20.7G＞RAM 預算 19.9G：
    任何燈號都放不進、鏈不失敗只掛著，同車道後票全被 FIFO 擋死）。夾後＝只在場上清空時單獨進場，不再無限等。"""
    over = []
    for k, bk in (("mem", "ram"), ("vram", "vram"), ("host", "host")):
        cap = budget.get(bk)
        if cap and req.get(k, 0) > cap:
            over.append(f"{k}:{req[k] // MiB}M>{cap // MiB}M")
            req[k] = int(cap)
    if over:
        req["over_budget"] = over
        req["notes"].append("clamped:" + ",".join(over))
    return req


def suggest_workers(req, budget, cfg=None):
    spec = class_spec(req["cls"], cfg)
    n = max(1, req["cpu"])
    if spec.get("per_worker"):
        per, base = parse_size(spec["per_worker"]), parse_size(spec.get("base", "1G")) or 0
        n = min(n, max(1, (req["declared_mem"] - base) // per))
    if budget.get("workers_cap"):
        n = min(n, budget["workers_cap"])
    return int(n)


# ───────────────────────── 准入判定（純函式） ─────────────────────────
def _order(t):
    return PRIO_RANK.get(t.get("prio", "normal"), 1), t.get("seq", 0)


GPU_HEAVY_VRAM = 2 * GiB   # 申報顯存 ≥ 此值＝重 GPU 工作（走 GPU 車道、計入 gpu_heavy_max）；小顯存（NVENC 編碼等）走 CPU 車道、只看顯存總量


def lane(t):
    """資源車道：gpu（申報顯存 ≥ GPU_HEAVY_VRAM）｜cpu。261123 i241：GPU 配音與 CPU 語音辨識／ffmpeg 被同一個 max_heavy 壓成單列。"""
    return "gpu" if (t.get("vram") or 0) >= GPU_HEAVY_VRAM else "cpu"


def _admit_heavy(me, running, budget):
    """重工作並發／獨佔檢查 → reason｜None。並發名額分車道：max_heavy 只數同為 CPU 車道的重工作；
    GPU 車道由 gpu_heavy_max＋顯存總量把關（_admit_vram）；RAM 由總量＋即時 memfree 把關。獨佔仍全域。"""
    heavy_run = [t for t in running if t.get("heavy", True) and not (t.get("preempted") and t.get("frozen"))]   # 讓位凍結票不佔名額
    if me.get("exclusive") and heavy_run:
        return "exclusive:wait-alone"
    if any(t.get("exclusive") for t in heavy_run):
        return "exclusive:held"
    tot = budget.get("total_heavy_max")
    if tot and len(heavy_run) >= tot:   # 跨車道總數（CPU＋GPU 合計）；預設不設
        return f"total_heavy_max:{tot}"
    if lane(me) == "gpu":
        return None
    if sum(1 for t in heavy_run if lane(t) == "cpu") >= budget.get("max_heavy", 1):
        return f"max_heavy:{budget.get('max_heavy', 1)}"
    return None


def _admit_host(me, running, budget):
    used = [t for t in running if t.get("host")]
    if budget.get("host") is None:
        return "host:unknown-serial" if used else None
    return "host" if sum(t["host"] for t in used) + me["host"] > budget["host"] else None


def _admit_vram(me, running, budget):
    if sum(t.get("vram", 0) for t in running) + me["vram"] > (budget.get("vram") or 0):
        return "vram"
    # 讓位凍結票不佔名額（顯存總量仍計）：算進去＝讓位者等對方離場、對方等名額，互等停擺（261225 訓練讓位後 6 支顯卡工作全停）
    if lane(me) == "gpu" and sum(1 for t in running if lane(t) == "gpu" and not (t.get("preempted") and t.get("frozen"))) \
            >= budget.get("gpu_heavy_max", 1):
        return f"gpu_heavy_max:{budget.get('gpu_heavy_max', 1)}"   # 重 GPU 工作同時只准 N 個（預設 1）
    return None


def _admit_totals(me, running, budget):
    """量的檢查（singleton／ram／vram／host／cpu）→ reason｜None。"""
    if me.get("singleton") and any(t.get("cls") == me.get("cls") for t in running):
        return f"singleton:{me.get('cls')}"
    if budget.get("ram") is not None and sum(t.get("mem", 0) for t in running) + me.get("mem", 0) > budget["ram"]:
        return "ram"
    r = _admit_vram(me, running, budget) if me.get("vram") else None
    if r:
        return r
    r = _admit_host(me, running, budget) if me.get("host") else None
    if r:
        return r
    if budget.get("cpu") and sum(t.get("cpu", 0) for t in running if not (t.get("preempted") and t.get("frozen"))) \
            + me.get("cpu", 0) > budget["cpu"]:
        return "cpu"
    return None


YELLOW_MAX_WAIT = 600   # 秒：只因負載亮黃燈時，排隊超過此時間且未達紅燈線 → 准入（防餓死，261123 影片卡閒置）


def load_only(reasons):
    """黃燈原因全是 CPU 負載（load>）→ True。記憶體／顯存／swap／主機等其他原因仍硬擋。"""
    return bool(reasons) and all(str(r).startswith("load>") for r in reasons)


def cpu_fits(s, th, cores, pending=0):
    """負載黃燈下的軟准入：忙碌核數＋剛放行尚未吃滿者（pending）＋本工作申報核數 ≤ 紅燈線（red.load_ratio×核數）。缺訊號 → True。"""
    r = ((th or THRESHOLDS).get("red") or {}).get("load_ratio")
    if not r or cpu_used(s) is None or not s.get("cpus"):
        return True
    return cpu_used(s) + (pending or 0) + (cores or 0) <= r * s["cpus"]


RAMP_SEC = 30   # 剛開始跑的工作在此秒數內還量不到滿負載 → 以申報核數計入 pending


def pending_cores(running, now):
    """近 RAMP_SEC 秒內才開始跑的工作申報核數總和（防連續軟准入衝過紅線）。"""
    return sum(t.get("cpu") or 0 for t in running if t.get("t_start") and now - t["t_start"] < RAMP_SEC)


def soft_yellow(light, reasons, s, th, cores, waited=0.0, pending=0):
    """黃燈只因負載 ∧（核數放得下紅燈線之下 ∨ 被 CPU 黃燈擋滿 YELLOW_MAX_WAIT）→ 視為可准入（併發減半）。
    waited＝『因 CPU 黃燈被擋』的連續秒數（非總排隊時間：等顯存／記憶體／名額的時間不算）。
    261123：0.35× 黃燈把『已在跑的重活自身負載＋卷軸腳本／測試』都算進去，佇列全餓死、開發端空等 40 分鐘。"""
    if light != "yellow" or not load_only(reasons):
        return False
    return cpu_fits(s, th, cores, pending) or waited >= YELLOW_MAX_WAIT


LIGHT_MEM, LIGHT_PGFAIL = GiB, 3   # 小型工作的記憶體上限；近視窗配置失敗達此筆數 → 小型工作也擋


def light_ok(light, reasons, req, s, th, pending=0):
    """SmallJobLaw（261224）：黃燈只因零星 page allocation failure（可夾帶放得下的 CPU 負載）→ 不擋小型工作（非重活、非獨佔、不用顯存與主機記憶體、≤1G）。
    實例：核心列 /mnt/c 目錄要 64KB 連續記憶體失敗 1 次，全機合併前測試停 10 分鐘。dxg 錯誤、失敗 ≥ LIGHT_PGFAIL 筆、讀不到筆數 → 照擋。"""
    if light != "yellow" or req.get("heavy", True) or req.get("exclusive") or req.get("vram") or req.get("host") or (req.get("mem") or 0) > LIGHT_MEM:
        return False
    if not reasons or not all(str(r).startswith(("load>", "wsl_err")) for r in reasons):
        return False
    if s.get("pgalloc_fail") is None or s["pgalloc_fail"] >= LIGHT_PGFAIL or s.get("dxg_err"):
        return False
    return cpu_fits(s, th, req.get("cpu") or 0, pending)


CROSS_LANE_FIFO = 600   # 秒：異車道前票等滿此時間 → 恢復嚴格 FIFO，讓它先過（防 GPU 大票被 CPU 小票持續插隊餓死）


def admit(me, others, budget, light="green", soft=False, now=None):
    """→ (ok, reason)。FIFO（重工作嚴格排隊、輕工作可插隊）＋加權總量；場上無工作時恆可單獨進場（防死等）。
    soft＝黃燈只因負載且核數放得下（soft_yellow），或小型工作遇零星配置失敗（light_ok）→ 不以黃燈擋，改走併發減半的量檢查。"""
    if light == "red":
        return False, "light:red"
    running = [t for t in others if t.get("status") == "running"]
    now = _now() if now is None else now
    if me.get("heavy", True) and now < (budget.get("light_only_until") or 0):
        return False, budget.get("light_only_why") or "boot:light-only"   # 不正常關機後先只恢復輕工作（場上無工作也擋）
    if not running:
        return True, "idle"
    if me.get("heavy", True):
        # FIFO 分車道：異車道的前票只在已等滿 CROSS_LANE_FIFO 秒後才擋（防餓死），否則不因它等顯存／記憶體而卡住本車道
        ahead = [t for t in others if t.get("status") == "waiting" and t.get("heavy", True) and _order(t) < _order(me)
                 and (lane(t) == lane(me) or now - (t.get("t_enq") or now) >= CROSS_LANE_FIFO)]
        if ahead:
            return False, f"queue:{len(ahead)}-ahead"
    if light == "yellow" and not soft:
        return False, "light:yellow"
    if light == "yellow":
        budget = dict(budget, max_heavy=max(1, budget.get("max_heavy", 1) // 2))
    r = _admit_heavy(me, running, budget) if me.get("heavy", True) else None
    r = r or _admit_totals(me, running, budget)
    return (False, r) if r else (True, "fit")


# ───────────────────────── 即時取樣與燈號 ─────────────────────────
def read_psi(env):
    t = env.read("/proc/pressure/memory")
    out = {}
    for line in (t or "").splitlines():
        f = line.split()
        if f and f[0] in ("some", "full"):
            for kv in f[1:]:
                k, _, v = kv.partition("=")
                if k == "avg10":
                    out[f[0]] = float(v)
    return out


def _disk_paths():
    """磁碟剩餘監看點：狀態目錄與 $HOME 所在分割區。"""
    from resgate_core import _user_home, state_dir
    out = []
    for p in (state_dir(), _user_home()):
        q = Path(p)
        while not q.exists() and q != q.parent:
            q = q.parent
        out.append(str(q))
    return list(dict.fromkeys(out))


def _sample_linux(env, facts, s):
    mi = read_meminfo(env)
    avail = mi.get("MemAvailable")
    cg = facts.get("cgroup_max")
    p = _cgroup_path(env)
    if cg and p is not None and avail is not None:
        cur = (env.read(f"/sys/fs/cgroup{p}/memory.current") or "").strip()
        if cur.isdigit():
            avail = min(avail, cg - int(cur))
    s["avail"] = avail
    if mi.get("Cached") is not None:   # 頁快取（WSL 下 Windows 視為 VM 已用 → 主機記憶體低時釋放）
        s["cached"] = mi["Cached"]
    la = (env.read("/proc/loadavg") or "").split()
    if la:
        with contextlib.suppress(ValueError):
            s["load1"] = float(la[0])
    busy = read_cpu_busy(env, s.get("cpus"))
    if busy is not None:
        s["cpu_busy"] = busy
        if _CPU_PREV.get("ncpu"):
            s["cpus"] = _CPU_PREV["ncpu"]   # 燈號以全機核數為分母（facts.cpus 可能是限核行程的 affinity）
    st, sf = mi.get("SwapTotal") or 0, mi.get("SwapFree") or 0
    s["swap_total"], s["swap_used"] = st, max(0, st - sf)
    s.update(sample_frag(env))
    psi = read_psi(env)
    s["psi_some"], s["psi_full"] = psi.get("some"), psi.get("full")


def _sample_macos(env, s):
    out = _ok(env, ["vm_stat"]) or ""
    page = 4096
    pages = {}
    for line in out.splitlines():
        if "page size of" in line:
            page = int("".join(ch for ch in line.split("page size of")[1] if ch.isdigit()) or 4096)
        k, _, v = line.partition(":")
        v = v.strip().rstrip(".")
        if v.isdigit():
            pages[k.strip()] = int(v)
    if pages:
        s["avail"] = page * sum(pages.get(k, 0) for k in ("Pages free", "Pages inactive", "Pages speculative", "Pages purgeable"))


def _sample_gpu(env, plat, s):
    gs, _ = detect_gpus(env, plat)
    if gs:
        s["vram_total"] = sum(g["total"] or 0 for g in gs)
        s["vram_used"] = sum(g["used"] or 0 for g in gs)
        us = [g["util"] for g in gs if g.get("util") is not None]
        if us:
            s["gpu_util"] = max(us)
        for k, src, pick in (("gpu_temp", "temp", max), ("gpu_margin", "tlimit", min), ("gpu_power", "power", sum),
                             ("gpu_power_limit", "power_limit", sum)):
            v = [g[src] for g in gs if g.get(src) is not None]
            if v:
                s[k] = pick(v)
        for g in gs:
            if g.get("throttle") is not None:
                s["gpu_throttle"] = (s.get("gpu_throttle") or 0) | g["throttle"]


def _sample_disk(env, s, disks):
    du = getattr(env, "disk_usage", None)
    if not du:
        return
    worst = None
    for d in (disks if disks is not None else _disk_paths()):
        r = du(d)
        if r and r[0]:
            pct = 100.0 * r[1] / r[0]
            if worst is None or pct < worst[0]:
                worst = (pct, d, r[1])
    if worst:
        s["disk_free_pct"], s["disk_path"], s["disk_free"] = round(worst[0], 1), worst[1], worst[2]


_CPU_PREV = {}          # 每行程上一筆 /proc/stat：{"v": (busy, total, ncpu, ts), "busy": 上次算出的核數}
CPU_FIRST_GAP = 0.3     # 無前值或前值過舊：隔此秒數再讀一次得到差值
CPU_MIN_GAP = 0.25      # 兩讀數間隔短於此 → 沿用上次結果（tick 太少會抖 ±10 核）
CPU_MAX_GAP = 10.0      # 前值舊於此 → 重新短取樣（長駐行程跨數分鐘平均會失真）


def _cpu_stat(env, now_fn=time.monotonic):
    lines = (env.read("/proc/stat") or "").splitlines()
    f = (lines or [""])[0].split()
    if len(f) < 8 or f[0] != "cpu":
        return None
    ncpu = sum(1 for ln in lines[1:] if ln.startswith("cpu") and ln[3:4].isdigit())
    with contextlib.suppress(ValueError):
        v = [int(x) for x in f[1:9]]
        idle = v[3] + v[4]                      # idle＋iowait
        return sum(v) - idle, sum(v), ncpu, now_fn()
    return None


def read_cpu_busy(env, cpus=None, sleep=time.sleep, now_fn=time.monotonic):
    """實際忙碌核數＝/proc/stat 兩次讀數的 (非閒置 jiffies 差／總 jiffies 差)×全機核數（/proc/stat 的 cpuN 行數；
    不用 facts.cpus——那是本行程 affinity／cgroup 配額，限核內呼叫會寫成 3、4 核）。
    261123 實測：load average 17 時 top 顯示 77% 閒置（實用約 7 核）——WSL 的 load 把短命行程／D 狀態都算進去，
    嚴重高估，拿它當黃燈會把佇列全擋死。讀不到 → None（呼叫端退回 load1）。"""
    cur = _cpu_stat(env, now_fn)
    if cur is None:
        return None
    prev = _CPU_PREV.get("v")
    if prev is not None and cur[3] - prev[3] < CPU_MIN_GAP and _CPU_PREV.get("busy") is not None:
        return _CPU_PREV["busy"]
    if prev is None or cur[3] - prev[3] > CPU_MAX_GAP:
        sleep(CPU_FIRST_GAP)
        prev, cur = cur, _cpu_stat(env, now_fn)
        if cur is None:
            return None
    _CPU_PREV["v"] = cur
    db, dt = cur[0] - prev[0], cur[1] - prev[1]
    n = cur[2] or cpus
    if dt <= 0 or not n:
        return _CPU_PREV.get("busy")
    _CPU_PREV["busy"] = round(max(0.0, db / dt) * n, 1)
    _CPU_PREV["ncpu"] = cur[2] or None
    return _CPU_PREV["busy"]


def cpu_used(s):
    """CPU 燈號口徑：實際忙碌核數優先，缺則退回 load1。"""
    return s.get("cpu_busy") if s.get("cpu_busy") is not None else s.get("load1")


def sample(env, facts, host=False, gpu=False, host_timeout=3, disks=None, health_min=None):
    """health_min＝讀 dmesg 近幾分鐘（None＝不讀；dmesg 較貴，由呼叫端節流）。"""
    plat = facts.get("platform")
    s = {"ts": round(_now(), 1), "ram_limit": facts.get("ram_limit"), "cpus": facts.get("cpus")}
    if plat in ("linux", "wsl"):
        _sample_linux(env, facts, s)
    elif plat == "macos":
        _sample_macos(env, s)
    elif plat == "windows":
        ms = env.win_memstatus()
        if ms:
            s["avail"] = ms[1]
    if host and plat == "wsl":
        hm, to = wsl_host_query(env, host_timeout)
        if hm:
            s["host_total"], s["host_free"] = hm
        s["host_timeout"] = to
    if gpu and plat != "macos":
        _sample_gpu(env, plat, s)
    if health_min and plat in ("linux", "wsl"):
        s.update(read_kernel_errors(env, health_min))
    _sample_disk(env, s, disks)
    return s


def vram_floor(total, t):
    """顯存剩餘門檻＝max(vram_free_min, vram_free_pct×總量)。"""
    return max(parse_size(t.get("vram_free_min")) or 0, int(total * (t.get("vram_free_pct") or 0) / 100))


def reason_kind(r):
    """燈號原因 → 類別（決定紅燈行動）：vram｜mem（RAM／swap／PSI／主機）｜disk｜cpu｜health｜power。"""
    if r.startswith(("gpu_", "surge")):
        return "power"    # 溫度／供電／突然升載：紅燈凍結全部可凍結的重活，不終止
    if r.startswith("vram"):
        return "vram"
    if r.startswith("disk"):
        return "disk"
    if r.startswith("load"):
        return "cpu"
    if r.startswith(("frag<", "wsl_err")):
        return "health"   # 碎片化／核心錯誤：凍結＋頁快取釋放，不終止工作
    return "mem"


VRAM_IDLE_FLOOR = 5 * 1024 ** 3 // 2   # 桌面／驅動／他人 ffmpeg 解碼底噪上限 2.5G（261123 實測桌面閒置 2.1G 即死鎖 OverCap 的 14G tts）


def vram_free_live(s, budget):
    """即時剩餘顯存（扣桌面保留量）｜None（無 GPU 取樣）。"""
    if not s.get("vram_total") or s.get("vram_used") is None:
        return None
    return s["vram_total"] - s["vram_used"] - (budget.get("vram_reserve") or 0)


def vram_fits(req, s, budget):
    """申報 VRAM 的工作要看即時剩餘顯存（扣保留量），不只看加總預算。無取樣 → 不擋。"""
    if not req.get("vram") or not req.get("vram_live", True):
        return True
    free = vram_free_live(s, budget)
    if free is None or req["vram"] <= free:
        return True
    # OverCapLaw（261122）：申報量超過「整卡扣保留與桌面底噪」上限者永遠等不到 → 卡閒置（已用≤底噪）即放行，防死鎖
    ceiling = s["vram_total"] - (budget.get("vram_reserve") or 0) - VRAM_IDLE_FLOOR
    return req["vram"] > ceiling and s["vram_used"] <= VRAM_IDLE_FLOOR


def headroom(s):
    """各項餘裕（0..1）：RAM 可用、主機可用、顯存剩餘、CPU（1−load/cpus）、磁碟剩餘。缺訊號略過。"""
    h = {}
    if s.get("ram_limit") and s.get("avail") is not None:
        h["ram"] = s["avail"] / s["ram_limit"]
    if s.get("host_total") and s.get("host_free") is not None:
        h["host"] = s["host_free"] / s["host_total"]
    if s.get("vram_total") and s.get("vram_used") is not None:
        h["vram"] = 1 - s["vram_used"] / s["vram_total"]
    if s.get("cpus") and cpu_used(s) is not None:
        h["cpu"] = 1 - cpu_used(s) / s["cpus"]
    if s.get("disk_free_pct") is not None:
        h["disk"] = s["disk_free_pct"] / 100
    return h


HALVE_AT = 0.3   # 餘裕 ≤ 此值才把 CPU 車道併發減半（261123 i241：原 0.5，WSL 可用 46% 就把 max_heavy 2 壓成 1；記憶體另有 ram 總量＋即時 memfree 把關，黃燈在 20%）


def allowed_heavy(budget, light, s, soft=False):
    """CPU 車道動態併發：紅／黃 → 0（不收新工作；黃燈只因負載 soft → max(1, max_heavy//2)）；綠且各項餘裕（不含顯存）> HALVE_AT → max_heavy；綠但有一項 ≤ HALVE_AT → max(1, max_heavy//2)。"""
    if light == "red" or (light == "yellow" and not soft):
        return 0
    mh = budget.get("max_heavy", 1)
    if light == "yellow":
        return max(1, mh // 2)
    h = {k: v for k, v in headroom(s).items() if k != "vram"}   # 顯存另有 gpu_heavy_max／即時剩餘把關，不拖累 CPU 車道
    return mh if all(v > HALVE_AT for v in h.values()) else max(1, mh // 2)


def host_fits(req, ws):
    """即時主機剩餘量檢查（WSL：Windows 端 ComfyUI 等）。ws＝watch 狀態；無即時資料 → 不擋（靠預算）。"""
    if not req.get("host") or not ws or ws.get("host_free") is None or not ws.get("host_total"):
        return True
    floor = max(6 * GiB, int(0.12 * ws["host_total"]))
    return req["host"] <= ws["host_free"] - floor


def cpu_waited(ticket, light, reasons, now):
    """票「因 CPU 黃燈被擋」的連續秒數（准入端記在 cpu_since）；現在不是純負載黃燈 → 0。"""
    return now - (ticket.get("cpu_since") or now) if light == "yellow" and load_only(reasons) else 0


def admit_live(req, others, budget, light, reasons, s, ws, th, now, waited=0.0):
    """完整准入判定＝admit＋軟准入（soft_yellow／light_ok）＋即時檢查 hostfree／vramfree／memfree → (ok, why)。
    唯一判定處：准入端（resgate.acquire）與看守的讓位規劃（resgate_watch._plan_preempt）共用；看守少看一項就會凍了人卻沒人進得來。"""
    running = [t for t in others if t.get("status") == "running"]
    pend = pending_cores(running, now)
    soft = soft_yellow(light, reasons, s, th, req.get("cpu") or 0, waited, pend) or light_ok(light, reasons, req, s, th, pend)
    # 動態併發：綠燈且各項餘裕 > HALVE_AT 才放行到 max_heavy，否則減半（紅／非負載黃由 admit 擋；負載黃 soft 由 admit 減半）
    b_eff = dict(budget, max_heavy=max(1, allowed_heavy(budget, light, s))) if light == "green" else budget
    ok, why = admit(req, others, b_eff, light, soft=soft, now=now)
    if ok and running and not host_fits(req, ws):
        return False, "hostfree"
    if ok and not vram_fits(req, s, budget):   # 即時剩餘顯存（扣桌面保留）不足 → 排隊（場上無工作亦然）
        return False, "vramfree"
    if ok and running and s.get("avail") is not None and budget.get("ram_limit"):
        floor = max(GiB, int(0.05 * budget["ram_limit"]))
        if req.get("mem", 0) > s["avail"] - floor:  # GNU parallel --memfree 式：實際剩餘不足不開新工作
            return False, "memfree"
    return ok, why


PSI_CALM_SOME, PSI_CALM_FULL = 1.0, 0.5   # 與 resgate_watch._swap_rebase 的「平靜」同口徑


def _swap_reasons(s, t, base_used, has_psi):
    st, used = s.get("swap_total") or 0, s.get("swap_used") or 0
    out = []
    if not st:
        return out
    if t.get("swap_free_pct") is not None and st - used < st * t["swap_free_pct"] / 100:
        out.append(f"swap_free<{t['swap_free_pct']}%")
    if has_psi:
        # 261130 i378：swap 增量只在 PSI 有壓力時算數。PSI 平靜（some<1／full<0.5，與 watch 基線上移同口徑）＝換出的是閒置程序冷頁
        # （實測 63 個 Claude 窗 9 GB 被陸續換出、PSI full≈0.1），不是渲染缺記憶體；舊判把它當紅燈連殺 005 三次。增速與 swap 近滿照舊。
        calm = (s.get("psi_some") or 0) < PSI_CALM_SOME and (s.get("psi_full") or 0) < PSI_CALM_FULL
        if not calm and t.get("swap_delta_pct") is not None and used - base_used > st * t["swap_delta_pct"] / 100:
            out.append(f"swap_delta>{t['swap_delta_pct']}%")
        if t.get("swap_rate_pct_min") is not None and (s.get("swap_rate") or 0) * 60 > st * t["swap_rate_pct_min"] / 100:
            out.append(f"swap_rate>{t['swap_rate_pct_min']}%/min")
    elif t.get("swap_pct") is not None and used > st * t["swap_pct"] / 100:
        out.append(f"swap>{t['swap_pct']}%")
    return out


def _host_reasons(s, t):
    out = []
    if s.get("host_total") and s.get("host_free") is not None and t.get("host_pct") is not None \
            and s["host_free"] < s["host_total"] * t["host_pct"] / 100:
        out.append(f"host<{t['host_pct']}%")
    if t.get("host_timeouts") and (s.get("host_fail") or 0) >= t["host_timeouts"]:
        out.append(f"host-unreachable×{s['host_fail']}")   # WSL 主機查詢連續逾時＝將失聯
    return out


def _psi_reasons(s, t):
    out = []
    if t.get("psi_some") is not None and (s.get("psi_some") or 0) > t["psi_some"]:
        out.append(f"psi_some>{t['psi_some']}")
    if t.get("psi_full") is not None and (s.get("psi_full") or 0) > t["psi_full"]:
        out.append(f"psi_full>{t['psi_full']}")
    return out


def _vram_disk_load_reasons(s, t):
    out = []
    if s.get("vram_total") and s.get("vram_used") is not None and \
            (t.get("vram_free_pct") is not None or t.get("vram_free_min") is not None):
        fl = vram_floor(s["vram_total"], t)
        if s["vram_total"] - s["vram_used"] < fl:
            out.append(f"vram_free<{fl / GiB:.1f}G")
    if t.get("disk_pct") is not None and s.get("disk_free_pct") is not None and s["disk_free_pct"] < t["disk_pct"]:
        out.append(f"disk<{t['disk_pct']}%")
    if t.get("load_ratio") and cpu_used(s) is not None and s.get("cpus") and cpu_used(s) > t["load_ratio"] * s["cpus"]:
        out.append(f"load>{t['load_ratio']}x")   # 口徑＝實際忙碌核數（cpu_busy），缺才用 load1；原因字首沿用 load 供 reason_kind
    return out


HW_THERMAL, HW_BRAKE = 0x40, 0x80   # NVML clocks event reasons：HwThermalSlowdown、HwPowerBrakeSlowdown


def load_share(s):
    """整機用電代理值＝CPU 忙碌比例＋GPU 功耗比例（無功耗讀數用 GPU 使用率）；兩者都缺 → None。"""
    c = s["cpu_busy"] / s["cpus"] if s.get("cpu_busy") is not None and s.get("cpus") else None
    if s.get("gpu_power") is not None and s.get("gpu_power_limit"):
        g = s["gpu_power"] / s["gpu_power_limit"]
    else:
        g = s["gpu_util"] / 100 if s.get("gpu_util") is not None else None
    return None if c is None and g is None else (c or 0) + (g or 0)


def _power_reasons(s, t):
    out = []
    if s.get("gpu_margin") is not None:
        if t.get("gpu_margin") is not None and s["gpu_margin"] <= t["gpu_margin"]:
            out.append(f"gpu_margin≤{t['gpu_margin']}C")
    elif t.get("gpu_temp") is not None and (s.get("gpu_temp") or 0) >= t["gpu_temp"]:
        out.append(f"gpu_temp≥{t['gpu_temp']}C")
    if t.get("gpu_brake") and (s.get("gpu_throttle") or 0) & (HW_THERMAL | HW_BRAKE):
        out.append("gpu_brake:" + ("power" if s["gpu_throttle"] & HW_BRAKE else "thermal"))
    if t.get("surge") and (s.get("surge") or 0) >= t["surge"]:
        out.append(f"surge≥{t['surge']}")
    return out


def _level_reasons(s, t, base_used, has_psi):
    """單一燈級（red／yellow）門檻下觸發的原因清單。"""
    out = []
    lim, avail = s.get("ram_limit"), s.get("avail")
    if lim and avail is not None and t.get("avail_pct") is not None and avail < lim * t["avail_pct"] / 100:
        out.append(f"avail<{t['avail_pct']}%")
    out += _swap_reasons(s, t, base_used, has_psi)
    out += _psi_reasons(s, t)
    out += _host_reasons(s, t)
    out += _vram_disk_load_reasons(s, t)
    out += health_reasons(s, t)
    out += _power_reasons(s, t)
    return out


def light_of(s, th=None, base=None):
    """取樣（＋swap 基線）→ (green|yellow|red, reasons)。缺的訊號略過（不因缺資料亮燈）。
    base＝{"swap_used": 監控起始以來最低 swap 用量}；s["swap_rate"]＝每秒 swap 增量（watch 由前後兩筆取樣算）。
    有 PSI → swap 只看增量（相對 swap 總量）與增速（每分鐘增量相對 swap 總量）；無 PSI → 退回絕對 swap 百分比。"""
    th = th or THRESHOLDS
    has_psi = s.get("psi_some") is not None or s.get("psi_full") is not None
    used = s.get("swap_used") or 0
    b_used = min(used, (base or {}).get("swap_used", used))
    for lvl in ("red", "yellow"):
        r = _level_reasons(s, th[lvl], b_used, has_psi)
        if r:
            return lvl, r
    return "green", []


def load_baseline(sd):
    """watch 維護的 swap 基線（監控起始以來最低用量）；無 watch → None（acquire 只看 PSI／可用量／swap 近滿）。"""
    try:
        return json.loads((Path(sd) / "baseline.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def thresholds(cfg):
    th = json.loads(json.dumps(THRESHOLDS))
    for lvl in ("yellow", "red"):
        th[lvl].update(((cfg or {}).get("thresholds") or {}).get(lvl) or {})
    return th


def worse(a, b):
    order = {"green": 0, "yellow": 1, "red": 2}
    return a if order.get(a, 0) >= order.get(b, 0) else b
