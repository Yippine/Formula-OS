"""workload_run — RunLaw 掛牌執行（自 workload.py 拆出，SizeLaw）：等候閘→resgate 租約→執行中監看（輕載暫停／限速／停止、磁碟暫停、StallLaw 卡死終止）。
入口仍為 `workload.py run`（CLI 相容）；SSOT＝references/workload-law.formula.md〈RunLaw〉〈StallLaw〉。
test=tests/test_workload_book_run.py
"""
from __future__ import annotations

import contextlib
import os
import shutil
import signal
import subprocess
import sys
import time as _time
from datetime import datetime
from pathlib import Path

from workload import (EX_DEFER, EX_STALL, EX_TIMEOUT, HERE, STALL_DEFAULT_S, TZ, _job_drop, _job_write, decide, disk_low, light_cpus, load_state, presence_tick, profile)


# ---- RunLaw：任意重型任務掛牌執行 ----
def _descendants(pid):
    """pid 底下所有子孫行程（/proc children；不含 pid 本身）。"""
    out, todo = [], [pid]
    while todo:
        p = todo.pop()
        for tdir in Path(f"/proc/{p}/task").glob("*") if Path(f"/proc/{p}/task").is_dir() else []:
            try:
                kids = (tdir / "children").read_text().split()
            except OSError:
                continue
            for k in kids:
                k = int(k)
                if k not in out:
                    out.append(k)
                    todo.append(k)
    return out


def _signal_tree(pid, sig):
    n = 0
    for k in [pid] + _descendants(pid):
        with contextlib.suppress(OSError):
            os.kill(k, sig)
            n += 1
    return n


def _throttle_tree(pid, nice, cpus):
    n = 0
    for k in _descendants(pid):
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            if cpus:
                subprocess.run(["taskset", "-a", "-p", "-c", cpus, str(k)], capture_output=True, timeout=5)
            subprocess.run(["renice", "-n", str(nice), "-p", str(k)], capture_output=True, timeout=5)
            n += 1
    return n


def _tree_io(pid):
    """整棵行程樹的讀寫字元數總和（/proc/*/io rchar+wchar，含頁快取命中；卡死者兩者皆不動）＋任一行程是否被凍結。"""
    tot, frozen = 0, False
    for k in [pid] + _descendants(pid):
        with contextlib.suppress(OSError, ValueError, IndexError):
            for line in Path(f"/proc/{k}/io").read_text().splitlines():
                if line.startswith(("rchar:", "wchar:")):
                    tot += int(line.split()[1])
            if Path(f"/proc/{k}/stat").read_text().rsplit(")", 1)[1].split()[0] == "T":
                frozen = True   # SIGSTOP（本檔暫停或 resgate 凍結）
            cg = Path(f"/proc/{k}/cgroup").read_text().strip().split("::", 1)[-1]
            ev = Path(f"/sys/fs/cgroup{cg}/cgroup.events")
            if ev.is_file() and "frozen 1" in ev.read_text():
                frozen = True   # resgate cgroup.freeze
    return tot, frozen


class StallWatch:
    """StallLaw：執行中（非暫停／凍結）連續 limit 秒行程樹讀寫毫無進展 → 判卡死。暫停或凍結期間計時歸零。"""

    def __init__(self, limit):
        self.limit, self.last_io, self.since = limit, None, None

    def check(self, pid, now, paused=False):
        if not self.limit:
            return False
        io, frozen = _tree_io(pid)
        if paused or frozen or io != self.last_io:
            self.last_io, self.since = io, now
            return False
        return now - (self.since or now) >= self.limit


def _beat(msg):
    print(f"[workload] {msg} {datetime.now(TZ):%H:%M:%S}", file=sys.stderr, flush=True)


def _tick_s():
    try:
        return max(0.05, float(os.environ.get("WORKLOAD_TICK", "60")))
    except ValueError:
        return 60.0


def _terminate(proc, tree_kill=False):
    """先解凍再 SIGTERM；30 秒不走 → SIGKILL（tree_kill＝連子孫一起）。"""
    _signal_tree(proc.pid, signal.SIGCONT)
    if tree_kill:
        _signal_tree(proc.pid, signal.SIGTERM)
    else:
        proc.send_signal(signal.SIGTERM)
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        if tree_kill:
            _signal_tree(proc.pid, signal.SIGKILL)
        proc.kill()


def _disk_step(proc, job, a, m2, on_light):
    """MidRunDiskGate：執行中任一監看碟跌破門檻 → 暫停整棵行程（不論時段），回到門檻以上才續跑。→ True＝本 tick 到此為止。"""
    jid = job["id"]
    dl = (False,) if a.ignore_disk else disk_low(load_state(), a.disk_path or ())
    if dl[0]:
        if job.get("paused_by") != "disk":
            if job["state"] != "paused":
                _signal_tree(proc.pid, signal.SIGSTOP)
            job.update(state="paused", paused_by="disk")
            print(f"WORKLOAD_PAUSE {jid} 磁碟 {dl[3]} 可用 {dl[1]:.1f}GB<{dl[2]:.0f}GB 暫停（/disk-clean）", flush=True)
            _job_write(job)
        return True
    if job.get("paused_by") == "disk":
        if m2 == "light" and on_light == "pause":
            job["paused_by"] = "light"   # 空間回來但仍輕載：維持暫停，交給時段規則
        else:
            n = _signal_tree(proc.pid, signal.SIGCONT)
            job.update(state="running", paused_by=None)
            print(f"WORKLOAD_RESUME {jid} 磁碟空間回復續跑 {n} 支", flush=True)
        _job_write(job)
    return False


def _mode_step(proc, job, m2, why2, on_light, p_light):
    """時段翻轉處理。→ EX_DEFER（stop 交回）｜None。"""
    jid = job["id"]
    if m2 == "light" and job["state"] == "running":
        if on_light == "pause":
            n = _signal_tree(proc.pid, signal.SIGSTOP)
            job.update(state="paused", paused_by="light")
            print(f"WORKLOAD_PAUSE {jid} 轉輕載暫停 {n} 支行程（{why2}）", flush=True)
        elif on_light == "throttle":
            n = _throttle_tree(proc.pid, p_light["nice"], light_cpus(p_light["cpus"]))
            job["state"] = "throttled"
            print(f"WORKLOAD_THROTTLE {jid} 轉輕載限速 {n} 支（nice {p_light['nice']}、限核）（{why2}）", flush=True)
        else:  # stop
            print(f"WORKLOAD_STOP {jid} 轉輕載停止，交回佇列（{why2}）", flush=True)
            _terminate(proc)
            return EX_DEFER
        _job_write(job)
    elif m2 == "heavy" and job["state"] in ("paused", "throttled"):
        if job["state"] == "paused":
            n = _signal_tree(proc.pid, signal.SIGCONT)
            print(f"WORKLOAD_RESUME {jid} 回重載續跑 {n} 支（{why2}）", flush=True)
        else:  # 限速只放寬核數；nice 調高後非特權無法調回（Linux），維持到結束
            _throttle_tree(proc.pid, p_light["nice"], ",".join(str(c) for c in sorted(os.sched_getaffinity(0))))
            print(f"WORKLOAD_UNTHROTTLE {jid} 回重載放寬核數（nice 維持）（{why2}）", flush=True)
        job.update(state="running", paused_by=None)
        _job_write(job)
    return None


def _monitor(proc, job, a, on_light, p_light, tick, sw):
    """執行中每 tick 監看 → (結束碼, 自然結束?)；EX_STALL／EX_DEFER＝本檔終止。"""
    while True:
        try:
            return proc.wait(timeout=tick), True
        except subprocess.TimeoutExpired:
            pass
        if sw.check(proc.pid, _time.time(), paused=job["state"] == "paused"):
            print(f"WORKLOAD_STALL {job['id']} 已 {sw.limit:.0f} 秒無讀寫進度，判卡死：終止並交回（class={a.cls} cmd={job['cmd'][:120]}）", flush=True)
            _terminate(proc, tree_kill=True)
            return EX_STALL, False
        presence_tick()
        m2, why2 = decide()
        if _disk_step(proc, job, a, m2, on_light):
            continue
        if _mode_step(proc, job, m2, why2, on_light, p_light) == EX_DEFER:
            return EX_DEFER, False


def cmd_run(a):
    argv = list(a.cmd)
    if argv and argv[0] == "--":
        argv = argv[1:]
    if not argv:
        print("用法：run --class C [...] -- cmd ...", file=sys.stderr)
        sys.exit(2)
    on_light = a.on_light or ("pause" if a.when == "heavy" else "throttle")
    tick = _tick_s()
    t0 = _time.time()
    jid = f"w{datetime.now(TZ):%m%d%H%M%S}-{os.getpid()}"
    job = {"id": jid, "pid": os.getpid(), "class": a.cls, "when": a.when, "on_light": on_light, "label": a.label or "",
           "cmd": " ".join(argv), "state": "waiting", "since": datetime.now(TZ).isoformat(timespec="seconds")}
    _job_write(job)
    try:
        # 1) 准入前等候：磁碟閘＋時段閘（QueueBeatLaw：每 tick 一行原因）
        last = None
        while True:
            presence_tick()
            st = load_state()
            m, why = decide(None, st)
            low, free, mn, dp = disk_low(st, a.disk_path or ())
            wait = None
            if low and not a.ignore_disk:
                wait = f"磁碟 {dp} 可用 {free:.1f}GB<{mn:.0f}GB，等清理（/disk-clean）"
            elif a.when == "heavy" and m == "light":
                if a.defer:
                    print(f"WORKLOAD_DEFER {jid} 輕載時段延後（{why}）", flush=True)
                    return EX_DEFER
                wait = f"等重載時段（{why}）"
            if not wait:
                break
            if a.timeout and _time.time() - t0 > a.timeout:
                print(f"WORKLOAD_TIMEOUT {jid} {wait}", flush=True)
                return EX_TIMEOUT
            if wait != last:
                print(f"WORKLOAD_WAIT {jid} {wait}", flush=True)
                last = wait
            _beat(f"排隊中 {(_time.time() - t0) / 60:.0f} 分：{wait}")
            _time.sleep(tick)
        # 2) 啟動：resgate 取租約（資源紅綠燈）→ 輕載套 nice＋限核
        p_light = profile("light", st)
        light_now = m == "light"
        pre = []
        if light_now:
            pre = ["nice", "-n", str(p_light["nice"])]
            cs = light_cpus(p_light["cpus"])
            if cs and shutil.which("taskset"):
                pre += ["taskset", "-c", cs]
        rg = os.environ.get("WORKLOAD_RESGATE") or str(HERE / "resgate.py")
        if a.no_resgate or not Path(rg).is_file():
            full = pre + argv
            if not a.no_resgate:
                print(f"[workload] 找不到 resgate.py（{rg}），不經資源閘直接執行", file=sys.stderr)
        else:
            ra = ["--class", a.cls]
            for k in ("mem", "vram", "host", "cpu", "prio", "key"):
                v = getattr(a, k)
                if v:
                    ra += [f"--{k}", str(v)]
            full = [sys.executable, rg, "run", *ra, "--", *pre, *argv]
        proc = subprocess.Popen(full, start_new_session=os.name != "nt")

        def fwd(sig, _f):
            with contextlib.suppress(OSError):
                if job["state"] == "paused":
                    _signal_tree(proc.pid, signal.SIGCONT)
                proc.send_signal(sig)

        for sg in (signal.SIGINT, signal.SIGTERM):
            with contextlib.suppress(ValueError, OSError):
                signal.signal(sg, fwd)
        job.update(state="throttled" if light_now else "running", child=proc.pid)
        _job_write(job)
        print(f"WORKLOAD_START {jid} mode={m}（{why}）class={a.cls} on_light={on_light}", flush=True)
        stall_s = a.stall if a.stall is not None else STALL_DEFAULT_S.get(a.cls, 0)
        sw = StallWatch(stall_s)
        # 3) 執行中監看：模式翻轉 → 暫停／限速／停止；回重載 → 續跑；卡死 → 終止（StallLaw）
        rc, natural = _monitor(proc, job, a, on_light, p_light, tick, sw)
        if not natural:
            return rc
        print(f"WORKLOAD_DONE {jid} rc={rc} {(_time.time() - t0) / 60:.1f} 分", flush=True)
        return rc
    finally:
        _job_drop(jid)
