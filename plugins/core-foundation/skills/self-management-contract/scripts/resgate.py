#!/usr/bin/env python3
"""resgate — 全機共用資源閘（ResourceAdmissionLaw；self-management-contract §四之三，SSOT＝references/resgate.formula.md）。

全機（跨視窗、跨 repo）共用 FIFO 排隊＋RAM／VRAM／主機 RAM／CPU 申報量加權准入；可用時以 systemd-run --user --scope
限單程序記憶體，子行程 oom_score_adj=+500；跨設備自動偵測（Linux／WSL2／macOS／Windows）推導預算，
~/.ai-core/personas/fos/ledgers/resgate.yaml 覆寫；偵測失敗或平台不支援 → safe（一次一個重工作）。只用標準庫（PyYAML 可選）。

CLI：
  resgate.py run --class render --mem 6G [--vram 4G|all] [--host 24G] [--cpu 8] [--prio low|normal|high]
                 [--key K] [--timeout S] [--no-limit] -- cmd ...        # 結束碼＝cmd；排隊逾時 75
  resgate.py status [--json]      resgate.py probe [--json] [--refresh]      resgate.py classes
  resgate.py watch [--interval 5] [--once] [--idle-exit 600]              resgate.py thaw
  resgate.py wait [--vram 6G] [--mem 4G] [--host 8G] [--cpu [N]] [--timeout 1800]    # 綠燈且資源足 → 0；逾時 → 3（取代任務自寫 hwguard）
Python：
  from resgate import acquire
  with acquire("tts", mem="3G") as lease: ...   # lease.workers / lease.gpu / lease.mode / lease.env
環境變數：RESGATE_CONFIG、RESGATE_STATE_DIR（預設 ~/.cache/fos-resgate）、RESGATE_LOG_DIR、RESGATE_NO_AUTOWATCH=1。
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import json
import math
import os
import platform
import random
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

# I45 拆檔：公開名稱自子模組重新匯出（`from resgate import acquire` 等照舊可用）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resgate_core import (
    CLASSES,
    CPU_WEIGHT,
    EX_TEMPFAIL,
    GiB,
    HostEnv,
    KiB,
    MiB,
    PRIO_RANK,
    PROBE_TTL,
    THRESHOLDS,
    WATCH_DEFAULTS,
    _now,
    _user_home,
    config_path,
    fcntl,
    fmt_size,
    load_config,
    log_dir,
    msvcrt,
    parse_size,
    state_dir,
)  # noqa: F401
from resgate_probe import (
    _cgroup_ancestors,
    _cgroup_path,
    _ok,
    _powershell,
    cgroup_cpu_limit,
    cgroup_mem_limit,
    detect_gpus,
    detect_limiter,
    detect_platform,
    probe,
    probe_cached,
    read_meminfo,
    wsl_host_mem,
    wsl_host_query,
)  # noqa: F401
from resgate_policy import (
    _order,
    admit,
    allowed_heavy,
    class_spec,
    headroom,
    reason_kind,
    vram_fits,
    vram_free_live,
    derive,
    light_of,
    load_baseline,
    read_psi,
    resolve_request,
    sample,
    light_ok,
    soft_yellow,
    YELLOW_MAX_WAIT,
    admit_live,
    cpu_waited,
    host_fits,
    pending_cores,
    read_cpu_busy,
    load_only,
    cpu_fits,
    cpu_used,
    suggest_workers,
    thresholds,
    worse,
)  # noqa: F401
from resgate_ledger import (
    Lease,
    Ledger,
    ResgateTimeout,
    _fallback_lock,
    _lock,
    _try_lock,
    _unlock,
    calibrated,
    calibration,
    record_peak,
    rusage_peak,
)  # noqa: F401
from resgate_watch import (
    _append_log,
    _freeze,
    _print_status,
    _watch_light,
    _watch_state,
    LIVE_KEYS,
    plan_actions,
    status,
    watch,
)  # noqa: F401

from resgate_boot import apply_boot_hold, boot_check, notify_center  # noqa: E402
from resgate_windows import inventory, print_windows, windows_round  # noqa: E402
from resgate_act import alert, comfy_free, comfy_free_throttled, kill_ticket, recent_alerts, spawn_evict  # noqa: F401,E402

EX_WAIT_TIMEOUT = 3


def _merge_live(s, ws):
    """watch 狀態（light.json）補齊本次取樣缺的即時量（主機、顯存、load…）。"""
    for k, v in (ws or {}).items():
        if k in LIVE_KEYS and s.get(k) is None and v is not None:
            s[k] = v
    return s


def _autostart_watch(sd, cfg):
    w = dict(WATCH_DEFAULTS, **((cfg or {}).get("watch") or {}))
    if not w.get("autostart") or os.environ.get("RESGATE_NO_AUTOWATCH"):
        return
    fd = os.open(Path(sd) / "watch.lock", os.O_RDWR | os.O_CREAT, 0o600)
    free = _try_lock(fd)
    if free:
        _unlock(fd)
    os.close(fd)
    if free:
        with contextlib.suppress(OSError):
            subprocess.Popen([sys.executable, os.path.abspath(__file__), "watch", "--idle-exit", str(w["idle_exit"])],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True, env=dict(os.environ, RESGATE_STATE_DIR=str(sd)))


def _live_budget(facts, cfg, cfg_err, sd):
    """derive＋不正常關機後的暫時限制（resgate_boot）。"""
    return apply_boot_hold(derive(facts, cfg, cfg_err), sd)


def _acquire_fallback(cls, mem, vram, host, cpu, prio, key, timeout, env, cfg, cfg_err):
    """狀態目錄壞 → 序列鎖退路。"""
    facts = probe(env)
    budget = derive(facts, cfg, cfg_err or "state-dir-unwritable")
    req = resolve_request(cls, budget, cfg, mem, vram, host, cpu, prio, key)
    fd = _fallback_lock(timeout)
    return Lease(None, None, None, req, budget, suggest_workers(req, budget, cfg), fallback_fd=fd)


def _acquire_round(ledger, ticket, req, budget, facts, th, sd, env, winterval):
    """單輪准入評估（呼叫端持有 ledger 鎖）→ (ok, why, vram_hot)。
    黃燈只因負載：核數放得下紅燈線、或已排隊 ≥ YELLOW_MAX_WAIT → 軟准入（不再整條佇列餓死）。"""
    others = [t for t in ledger.tickets() if t["id"] != ticket["id"]]
    s = sample(env, facts, gpu=bool(req.get("vram")))
    ws = _watch_state(sd, winterval)
    _merge_live(s, ws)
    lt, lreasons = light_of(s, th, load_baseline(sd))
    lt = worse(lt, (ws or {}).get("light", "green"))
    allr = list(lreasons) + list((ws or {}).get("reasons") or [])
    vram_hot = any(reason_kind(r) == "vram" for r in allr)
    now = _now()
    if lt == "yellow" and load_only(allr):   # 只累計「被 CPU 黃燈擋」的連續時間；原因換了就歸零
        ticket["cpu_since"] = ticket.get("cpu_since") or now
    else:
        ticket.pop("cpu_since", None)
    ok, why = admit_live(req, others, budget, lt, allr, s, ws, th, now, cpu_waited(ticket, lt, allr, now))
    return ok, why, vram_hot


def acquire(cls="generic", mem=None, vram=None, host=None, cpu=None, prio="normal", key=None, timeout=None,
            sd=None, env=None, poll=1.0, cmd=None, quiet=True, freezable=False, oom=False, record=True):
    """排隊＋准入 → Lease（with 區塊結束即釋放）。逾時 → ResgateTimeout。狀態目錄壞 → 序列鎖退路。"""
    env = env or HostEnv()
    cfg, cfg_err = load_config()
    sd = Path(sd or state_dir())
    try:
        ledger = Ledger(sd)
        facts = probe_cached(sd, env)
    except OSError:
        return _acquire_fallback(cls, mem, vram, host, cpu, prio, key, timeout, env, cfg, cfg_err)
    base = derive(facts, cfg, cfg_err)
    budget = apply_boot_hold(dict(base), sd)
    k = key or cls
    cv, low = calibration(sd, k)
    req = resolve_request(cls, budget, cfg, mem, vram, host, cpu, prio, k, cv, low)
    th = thresholds(cfg)
    wcfg = dict(WATCH_DEFAULTS, **(cfg.get("watch") or {}))
    winterval = wcfg["interval"]
    with contextlib.suppress(Exception):
        read_cpu_busy(env)   # 鎖外先暖 CPU 取樣（首次需 0.3s 間隔），免在全域佇列鎖內睡
    with ledger.locked():
        ticket, fd = ledger.create(req, cmd=(cmd or "")[:200], freezable=freezable)
    _autostart_watch(sd, cfg)
    t0, delay, last, last_beat, last_cs = _now(), poll, None, _now(), None
    try:
        while True:
            budget = apply_boot_hold(dict(base), sd)   # 每輪重套：排隊期間才寫入的暫停（power.json）也要擋到，到期也要放
            with ledger.locked():
                ok, why, vram_hot = _acquire_round(ledger, ticket, req, budget, facts, th, sd, env, winterval)
                if ok:
                    ticket.update(status="running", t_start=round(_now(), 1), reason=why)
                    if oom:
                        _raise_oom_score()
                    ledger.write(ticket)
                    break
                if why == "vramfree" or (req.get("vram") and vram_hot):   # 常駐 ComfyUI 空閒佔顯存 → 佇列空時卸模型（跨行程節流）
                    comfy_free_throttled(sd, wcfg["comfy_url"])
                if ticket.get("cpu_since") != last_cs:   # 看守算讓位要讀到同一個值
                    last_cs = ticket.get("cpu_since")
                    ledger.write(ticket)
                if why != last or _now() - last_beat >= WAIT_BEAT:
                    ticket["reason"] = why
                    ledger.write(ticket)
                    if not quiet:   # 原因變了或每 WAIT_BEAT 秒一行心跳：讓呼叫端／開發端看得到「為何在等、等多久」
                        print(f"[resgate] 排隊中 {(_now() - t0) / 60:.0f} 分：{why}", file=sys.stderr, flush=True)
                    last, last_beat = why, _now()
            if timeout is not None and _now() - t0 > timeout:
                raise ResgateTimeout(f"waited {timeout}s ({last})")
            time.sleep(delay * (0.8 + 0.4 * random.random()))
            delay = min(3.0, delay * 1.3)
    except BaseException:
        with contextlib.suppress(OSError):
            with ledger.locked():
                ledger.remove(ticket["id"], fd)
        raise
    return Lease(ledger, ticket, fd, req, budget, suggest_workers(req, budget, cfg), record=record)


def _raise_oom_score(v=500):
    with contextlib.suppress(OSError):
        p = Path("/proc/self/oom_score_adj")
        cur = int(p.read_text().strip() or 0)
        if cur < v:
            p.write_text(str(v))


# ───────────────────────── run：受限執行＋峰值記帳 ─────────────────────────
def _proc_cgroup(pid):
    with contextlib.suppress(OSError):
        for line in Path(f"/proc/{pid}/cgroup").read_text().splitlines():
            if line.startswith("0::"):
                return line[3:].strip()
    return None


def _read_int(p):
    with contextlib.suppress(OSError, ValueError):
        return int(Path(p).read_text().strip())
    return None


def hard_cap(req, cfg):
    """硬上限（RSS／cgroup MemoryMax 用）：申報量×係數。GPU 類（申報顯存）係數取 gpu_hard_factor（預設 2.5）：
    CUDA／PyTorch 載模型時主機端 RSS（pinned、模型暫存、CUDA context）遠高於申報（261124 emotion-layers tts 被 1.5× 無聲殺掉）。"""
    f = float((cfg or {}).get("hard_factor", 1.5))
    if req.get("vram"):
        f = max(f, float((cfg or {}).get("gpu_hard_factor", 2.5)))
    return int(max(req["declared_mem"], req["mem"]) * f)


KILL_RCS = (137, 247, -9)
TERM_RCS = (143, 241, -15)   # systemd scope OOMPolicy=stop：MemoryMax 觸發 OOM 後整個 scope 被 SIGTERM（261125 tts rc=241 無聲失敗）


def explain_kill(rc, peak, cap, limiter):
    """子行程疑被限額殺掉 → 原因訊息（否則 None）；無聲失敗禁止（261124）。
    SIGKILL 類一律判；SIGTERM 類（143／241／-15）只在 systemd 限額且峰值已頂到上限（≥ 95%）時判（OOMPolicy=stop）。"""
    if not limiter:
        return None
    if rc in TERM_RCS:
        if not (limiter == "systemd" and peak and cap and peak >= 0.95 * cap):
            return None
    elif rc not in KILL_RCS:
        return None
    kind = "cgroup MemoryMax（實體記憶體 RSS）" if limiter == "systemd" else "RLIMIT_AS（虛擬位址空間）"
    pk = f"，峰值 {fmt_size(int(peak))}" if peak else ""
    return (f"[resgate] 子行程被限額殺掉（rc={rc}）：疑超過 {kind} 上限 {fmt_size(cap)}{pk}；"
            f"請調高 --mem 申報量（GPU 類另有 gpu_hard_factor）或確認非自身 OOM；--no-limit 可略過限額（不建議）")


def build_prefix(lease, cfg, no_limit=False):
    b, r = lease.budget, lease.req
    if no_limit or b.get("limiter") != "systemd":
        return []
    cap = hard_cap(r, cfg)
    swap = parse_size((cfg or {}).get("swap_max", "1G"))
    return ["systemd-run", "--user", "--scope", "-q", "--collect", f"--unit=resgate-{lease.id}",
            "-p", f"MemoryMax={cap}", "-p", f"MemorySwapMax={swap}",
            "-p", f"CPUWeight={CPU_WEIGHT.get(r['prio'], 80)}", "-p", f"CPUQuota={max(1, int(r.get('cpu') or 2)) * 100}%", "-p", f"IOWeight={CPU_WEIGHT.get(r['prio'], 80)}", "--"]


def _pinned_per_core(total):
    """各核上有幾支限核的使用者行程（核心執行緒不算）；讀不到 → 空，退化為純隨機。"""
    count = {}
    with contextlib.suppress(OSError):
        for pid in filter(str.isdigit, os.listdir("/proc")):
            with contextlib.suppress(OSError, ValueError, IndexError):
                mask = os.sched_getaffinity(int(pid))
                if len(mask) >= total:
                    continue
                with open(f"/proc/{pid}/stat") as f:
                    if f.read().rpartition(")")[2].split()[1] == "2":
                        continue
                for c in mask:
                    count[c] = count.get(c, 0) + 1
    return count


def _cap_affinity(ncores):
    """單支重活 CPU 上限：sched_setaffinity 限制最多 ncores 核（在 exec 前套用，之後建立的全部執行緒／子行程繼承；
    與 taskset 等效。避開 core 0，挑目前被最少限核行程占用的核、同數隨機；
    261225：原恆取末端核 → 全部單核工作擠在同一顆，其餘核閒置）。→ 實際核集合或 None。"""
    try:
        cpus = sorted(os.sched_getaffinity(0))
        if ncores and len(cpus) > ncores:
            load = _pinned_per_core(len(cpus))
            keep = set(sorted(cpus[1:], key=lambda c: (load.get(c, 0), random.random()))[:ncores])
            os.sched_setaffinity(0, keep)
            return keep
    except (AttributeError, OSError):
        pass
    return None


def _make_preexec(plat, nice, rl, cap, ncores=None):
    def pre():
        if ncores:
            _cap_affinity(ncores)
        if plat in ("linux", "wsl"):
            with contextlib.suppress(OSError):
                with open("/proc/self/oom_score_adj", "w") as f:
                    f.write("500")
        with contextlib.suppress(OSError):
            os.nice(nice)
        if rl:
            import resource
            with contextlib.suppress(ValueError, OSError):
                resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    return pre


def _install_forwarders(p, pgid):
    """SIGINT／SIGTERM 轉送給子行程群組 → 舊 handler 表。"""
    def fwd(sig, _f):
        with contextlib.suppress(OSError):
            os.killpg(pgid, sig) if pgid else p.send_signal(sig)

    old = {}
    for sg in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(ValueError, OSError):
            old[sg] = signal.signal(sg, fwd)
    return old


def _poll_cgroup(p, lease, prefix, plat, cg, peak):
    """尚未找到 cgroup 時探測；有 cgroup 則更新峰值 → (cg, peak)。"""
    if cg is None and prefix and plat in ("linux", "wsl"):
        c = _proc_cgroup(p.pid)
        if c and "resgate-" in c:
            cg = c
            lease.update(cgroup=cg)
    if cg:
        v = _read_int(f"/sys/fs/cgroup{cg}/memory.peak") or _read_int(f"/sys/fs/cgroup{cg}/memory.current")
        peak = max(peak, v or 0)
    return cg, peak


def _wait_child(p, lease, prefix, plat, sd, winterval):
    """等子行程結束，沿途量峰值並防永久凍結 → (rc, peak, cg)。"""
    peak, rc, cg = 0, None, None
    while rc is None:
        try:
            rc = p.wait(timeout=1)
        except subprocess.TimeoutExpired:
            pass
        cg, peak = _poll_cgroup(p, lease, prefix, plat, cg, peak)
        # watch 已死而自己仍被凍結 → 自解凍（防永久凍結）
        t = lease.ledger.read(lease.id) if lease.ledger else None
        if t and t.get("frozen") and not _watch_light(sd, winterval)[1]:
            _freeze(t, False)
            lease.update(frozen=False)
    return rc, peak, cg


def _rusage_peak():
    with contextlib.suppress(Exception):
        import resource
        m = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        return m if sys.platform == "darwin" else m * KiB
    return 0


def _finish_run(lease, sd, cls, plat, rc, peak, cg, t0):
    """峰值記帳（被 watch 終止則只告警）並釋放。"""
    t = lease.ledger.read(lease.id) if lease.ledger else None
    if t and t.get("killed"):
        print(f"[resgate] 本工作被 watch 終止（{t.get('kill_reason', '')}）：資源紅燈持續、凍結無效；"
              f"見 {state_dir() / 'alerts.ndjson'}", file=sys.stderr)
    elif lease.ledger:
        record_peak(sd, lease.req["key"], cls, lease.req["declared_mem"], int(peak), rc, _now() - t0, plat,
                    src="cgroup" if cg else "rusage")
    lease.release()


SELF_LEASE_MARK = "RESGATE_SELF_LEASE"


def self_leasing(argv):
    """argv 跑的 Python 腳本檔內有明示標記 RESGATE_SELF_LEASE（＝所有重活路徑都經 resgate_client 自行依實際引擎申報）→ 腳本路徑｜None。
    外層 run 再包＝雙重排隊，且外層以類別預設低申報（例 tts 3G、無顯存）套 MemoryMax，內層因 RESGATE_TICKET 直通而不再申報真實用量
    → 被限額殺（261125 tts_segments rc=241）。只認明示標記（只 import resgate_client 不算：可能只有部分路徑自帶租約）。"""
    for x in argv[:4]:
        if str(x).endswith(".py"):
            with contextlib.suppress(OSError):
                if SELF_LEASE_MARK in Path(x).read_text(encoding="utf-8", errors="ignore"):
                    return str(x)
    return None


def _run_direct(argv, why, quiet=False):
    """不取租約直接執行（訊號轉送照舊）→ rc。"""
    if not quiet:
        print(f"[resgate] {why} → 外層 run 直通執行，不再排隊", file=sys.stderr)
    try:
        p = subprocess.Popen(list(argv), start_new_session=os.name != "nt")
    except OSError as e:
        print(f"[resgate] 無法啟動：{e}", file=sys.stderr)
        return 127
    pgid = None
    with contextlib.suppress(OSError, AttributeError):
        pgid = os.getpgid(p.pid)
    old = _install_forwarders(p, pgid)
    try:
        return p.wait()
    finally:
        for sg, h in old.items():
            with contextlib.suppress(ValueError, OSError):
                signal.signal(sg, h)


def run_cmd(argv, cls="generic", mem=None, vram=None, host=None, cpu=None, prio="normal", key=None, timeout=None,
            no_limit=False, env=None, sd=None, quiet=False, wrap_self_lease=False):
    # NestedLeaseLaw（261125）：已在租約內（RESGATE_TICKET）＝已准入，再排隊＝雙重排隊（與 wait／resgate_client 同律）
    if os.environ.get("RESGATE_TICKET"):
        return _run_direct(argv, f"已在租約內（RESGATE_TICKET={os.environ['RESGATE_TICKET']}）", quiet)
    sl = None if wrap_self_lease else self_leasing(argv)
    if sl:
        return _run_direct(argv, f"{Path(sl).name} 自帶租約（RESGATE_SELF_LEASE：依實際引擎申報記憶體／顯存）；"
                                 f"外層 --class {cls} 再包＝雙重排隊且低申報會被限額殺（--wrap-self-lease 可強制外層包）", quiet)
    cfg, _ = load_config()
    sd = Path(sd or state_dir())
    try:
        lease = acquire(cls, mem, vram, host, cpu, prio, key, timeout, sd=sd, env=env, cmd=" ".join(argv),
                        quiet=quiet, freezable=True, record=False)
    except ResgateTimeout as e:
        print(f"[resgate] 逾時未准入：{e}", file=sys.stderr)
        return EX_TEMPFAIL
    plat = lease.budget.get("platform")
    nice = {"high": 0, "normal": 5, "low": 10}.get(lease.req["prio"], 5)
    # GPU 類（申報顯存）不套 RLIMIT_AS：CUDA／PyTorch 保留大量虛擬位址，會在載入時無聲失敗（261124）
    rl = lease.budget.get("limiter") == "rlimit" and not no_limit and not lease.req.get("vram")
    cap = hard_cap(lease.req, cfg)
    pre = _make_preexec(plat, nice, rl, cap, lease.req.get("cpu"))
    prefix = build_prefix(lease, cfg, no_limit)
    cenv = dict(os.environ, **lease.env)
    t0 = _now()
    try:
        p = subprocess.Popen(prefix + list(argv), env=cenv, preexec_fn=pre if os.name != "nt" else None,
                             start_new_session=os.name != "nt")
    except OSError as e:
        lease.release()
        print(f"[resgate] 無法啟動：{e}", file=sys.stderr)
        return 127
    pgid = None
    with contextlib.suppress(OSError, AttributeError):
        pgid = os.getpgid(p.pid)
    old = _install_forwarders(p, pgid)
    lease.update(child_pid=p.pid, pgid=pgid)
    winterval = dict(WATCH_DEFAULTS, **(cfg.get("watch") or {}))["interval"]
    try:
        rc, peak, cg = _wait_child(p, lease, prefix, plat, sd, winterval)
    finally:
        for sg, h in old.items():
            with contextlib.suppress(ValueError, OSError):
                signal.signal(sg, h)
    lim = None if no_limit else ("systemd" if prefix else ("rlimit" if rl else None))
    msg = explain_kill(rc, peak, cap, lim)
    if msg and not (lease.ledger and (lease.ledger.read(lease.id) or {}).get("killed")):
        print(msg, file=sys.stderr)
    _finish_run(lease, sd, cls, plat, rc, peak or _rusage_peak(), cg, t0)
    return rc


# ───────────────────────── wait：shell 友善守門（取代任務自寫 hwguard.sh） ─────────────────────────
def _wait_shortfalls(s, budget, v, m, h, vram, sd, w, comfy_fn):
    """vram／mem／host 申報量不足項（vram 不足順便請 ComfyUI 卸模型）→ miss 片段清單。"""
    miss = []
    if v and not vram_fits({"vram": v}, s, budget):
        miss.append(f"vram:{fmt_size(vram_free_live(s, budget))}<{fmt_size(v)}")
        (comfy_fn or (lambda: comfy_free_throttled(sd, w["comfy_url"], w["comfy_free_gap"])))()
    if m and s.get("avail") is not None and s.get("ram_limit") \
            and m > s["avail"] - max(GiB, int(0.05 * s["ram_limit"])):
        miss.append(f"mem:{fmt_size(s['avail'])}")
    if h and s.get("host_total") and s.get("host_free") is not None \
            and h > s["host_free"] - max(6 * GiB, int(0.12 * s["host_total"])):
        miss.append(f"host:{fmt_size(s['host_free'])}")
    return miss


CACHE_EVICT_PCT = 40      # 頁快取占 WSL 記憶體上限超過此比例 → wait 先釋放頁快取（免 root，posix_fadvise）
CACHE_EVICT_GAP = 60.0    # 兩次釋放最小間隔（秒）


WAIT_BEAT = 60.0          # 秒：排隊中每隔此時間印一行心跳（原只在原因變化時印 → 開發端看到空白輸出）


def _cpu_shortfall(s, th, cores=4, waited=0.0):
    """CPU 重活排隊（--cpu）：load1＋申報核數 > 紅燈線（red.load_ratio×核數）→ 不放行；已等滿 YELLOW_MAX_WAIT 則只在超紅線時擋。
    261123：原以黃燈線（0.35×）判，連已在跑重活自身與卷軸腳本的負載都算進去 → 佇列全餓死。"""
    r = (th.get("red") or {}).get("load_ratio")
    u = cpu_used(s)
    if not (r and u is not None and s.get("cpus")):
        return None
    need = 0 if waited >= YELLOW_MAX_WAIT else cores   # waited＝被 CPU 擋的連續秒數
    if u + need > r * s["cpus"]:
        return f"cpu:busy{u:.1f}+{need}>{r}x{s['cpus']}"
    return None


def _maybe_evict(s, last_evict, now, evict_fn=None):
    """buff/cache 高 → 釋放頁快取（resgate_evict，不需 root）。→ 新的 last_evict。"""
    lim, cached = s.get("ram_limit"), s.get("cached")
    if not (lim and cached) or cached < lim * CACHE_EVICT_PCT / 100 or now - last_evict < CACHE_EVICT_GAP:
        return last_evict
    if evict_fn is None:
        import resgate_evict
        evict_fn = resgate_evict.evict
    with contextlib.suppress(Exception):
        evict_fn()
    return now


def wait_ready(vram=None, mem=None, host=None, timeout=1800, interval=5.0, env=None, sd=None, quiet=False,
               comfy_fn=None, sleep=time.sleep, now_fn=time.monotonic, cpu=False, evict_fn=None, cores=4):
    """等到綠燈且資源足 → 0；逾時 → 3。不取租約（只守門）；重工作仍須經 run／acquire。
    vram：即時剩餘顯存（扣桌面保留）≥ 申報；不足且 ComfyUI 佇列空 → 打 /free。mem：WSL 可用 − max(1G,5%) ≥ 申報。
    host（WSL）：Windows 可用 − max(6G,12%) ≥ 申報。
    已在租約內（RESGATE_TICKET）→ 立即放行：租約已是准入，外層再等＝雙重排隊（261123 i241）。"""
    if os.environ.get("RESGATE_TICKET"):
        if not quiet:
            print("[resgate wait] 已在租約內，放行", file=sys.stderr)
        return 0
    env = env or HostEnv()
    sd = Path(sd or state_dir())
    cfg, cfg_err = load_config()
    w = dict(WATCH_DEFAULTS, **(cfg.get("watch") or {}))
    th = thresholds(cfg)
    v, m, h = parse_size(vram), parse_size(mem), parse_size(host)
    with contextlib.suppress(OSError):
        sd.mkdir(parents=True, exist_ok=True)
        _autostart_watch(sd, cfg)
    t0, last_host, last, last_beat, cpu_since = now_fn(), -1e18, None, now_fn(), None
    last_evict = -1e18
    hostc = {}
    while True:
        facts = probe_cached(sd, env)
        budget = _live_budget(facts, cfg, cfg_err, sd)
        ws = _watch_state(sd, w["interval"])
        want_host = budget.get("platform") == "wsl" and not ws and now_fn() - last_host >= w["host_interval"]
        s = sample(env, facts, host=want_host, gpu=True, host_timeout=w["host_timeout"])
        if want_host:
            last_host = now_fn()
            if s.get("host_total"):
                hostc = {"host_total": s["host_total"], "host_free": s["host_free"]}
        s.update({k: x for k, x in hostc.items() if s.get(k) is None})
        _merge_live(s, ws)
        lt, reasons = light_of(s, th, load_baseline(sd))
        light = worse(lt, (ws or {}).get("light", "green"))
        allr = list(reasons or []) + list((ws or {}).get("reasons") or [])
        # 黃燈只因負載 → 不在此擋（CPU 排隊只由 --cpu 以紅燈線＋申報核數判，見 _cpu_shortfall）
        hard = light == "red" or (light == "yellow" and not load_only(allr))
        miss = [f"light:{light}({','.join(reasons or (ws or {}).get('reasons') or [])})"] if hard else []
        if budget.get("light_only_until"):
            miss.append(budget.get("light_only_why") or "boot:light-only")   # 不正常關機後先只恢復輕工作；供電紅燈重複時暫停重活
        last_evict = _maybe_evict(s, last_evict, now_fn(), evict_fn)
        miss += _wait_shortfalls(s, budget, v, m, h, vram, sd, w, comfy_fn)
        c = _cpu_shortfall(s, th, cores, now_fn() - cpu_since if cpu_since is not None else 0.0) if cpu else None
        cpu_since = (cpu_since if cpu_since is not None else now_fn()) if c else None   # 只累計被 CPU 擋的連續時間
        if c:
            miss.append(c)
        if not miss:
            if not quiet:
                print("[resgate wait] 放行", file=sys.stderr)
            return 0
        msg = "；".join(miss)
        key = re.sub(r"[0-9.]+", "#", msg)   # 數字跳動不算原因改變（免每 5 秒洗一行）
        if (key != last or now_fn() - last_beat >= WAIT_BEAT) and not quiet:
            print(f"[resgate wait] 等待 {(now_fn() - t0) / 60:.0f} 分：{msg}", file=sys.stderr, flush=True)
            last, last_beat = key, now_fn()
        if timeout is not None and now_fn() - t0 >= timeout:
            if not quiet:
                print(f"[resgate wait] 逾時 {timeout:.0f}s（{msg}）", file=sys.stderr)
            return EX_WAIT_TIMEOUT
        sleep(interval)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="resgate", description="全機共用資源閘（ResourceAdmissionLaw）")
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run")
    r.add_argument("--class", dest="cls", default="generic")
    for k in ("mem", "vram", "host", "key"):
        r.add_argument("--" + k)
    r.add_argument("--cpu", type=int)
    r.add_argument("--prio", default="normal", choices=list(PRIO_RANK))
    r.add_argument("--timeout", type=float)
    r.add_argument("--no-limit", action="store_true")
    r.add_argument("--quiet", action="store_true")
    r.add_argument("--wrap-self-lease", action="store_true", help="腳本自帶租約時仍由外層取租約（預設直通）")
    r.add_argument("argv", nargs=argparse.REMAINDER)
    s = sp.add_parser("status")
    s.add_argument("--json", action="store_true")
    p = sp.add_parser("probe")
    p.add_argument("--json", action="store_true")
    p.add_argument("--refresh", action="store_true")
    sp.add_parser("classes")
    w = sp.add_parser("watch")
    w.add_argument("--interval", type=float)
    w.add_argument("--once", action="store_true")
    w.add_argument("--idle-exit", type=float)
    sp.add_parser("thaw")
    ww = sp.add_parser("windows", help="盤點各視窗的子代理、背景指令、監看、脫離視窗的程序與計時器，附記憶體／CPU")
    ww.add_argument("--json", action="store_true")
    wt = sp.add_parser("wait")
    for k in ("vram", "mem", "host"):
        wt.add_argument("--" + k)
    wt.add_argument("--cpu", nargs="?", const=4, type=int, default=None, metavar="CORES",
                    help="CPU 重活：load＋申報核數（預設 4）超過紅燈線才排隊；等滿 10 分鐘只在超紅線時擋")
    wt.add_argument("--timeout", type=float, default=1800)
    wt.add_argument("--interval", type=float, default=5)
    wt.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "wait":
        return wait_ready(a.vram, a.mem, a.host, a.timeout, a.interval, quiet=a.quiet, cpu=a.cpu is not None, cores=a.cpu or 4)
    if a.cmd == "run":
        cmd = a.argv[1:] if a.argv[:1] == ["--"] else a.argv
        if not cmd:
            ap.error("run 需要 -- cmd ...")
        return run_cmd(cmd, a.cls, a.mem, a.vram, a.host, a.cpu, a.prio, a.key, a.timeout, a.no_limit, quiet=a.quiet,
                       wrap_self_lease=a.wrap_self_lease)
    if a.cmd == "status":
        d = status()
        print(json.dumps(d, ensure_ascii=False, indent=2)) if a.json else _print_status(d)
        return 0
    if a.cmd == "probe":
        cfg, err = load_config()
        f = probe_cached(refresh=a.refresh)
        out = {"facts": f, "budget": derive(f, cfg, err)}
        print(json.dumps(out, ensure_ascii=False, indent=2) if a.json else
              f"{f['platform']} cpus={f['cpus']} ram={fmt_size(f['ram_limit'])} gpus={[g['name'] for g in f['gpus']]}"
              f" host={fmt_size(f.get('host_total'))} limiter={f['limiter']} degraded={f['degraded']}")
        return 0
    if a.cmd == "classes":
        cfg, _ = load_config()
        for c in CLASSES:
            print(c, json.dumps(class_spec(c, cfg), ensure_ascii=False))
        return 0
    if a.cmd == "watch":
        return watch(interval=a.interval, once=a.once, idle_exit=a.idle_exit,
                     windows_fn=windows_round, boot_fn=boot_check, notify_fn=notify_center)
    if a.cmd == "windows":
        d = inventory(state_dir())
        print(json.dumps(d, ensure_ascii=False, indent=2)) if a.json else print_windows(d)
        return 0
    if a.cmd == "thaw":
        led = Ledger()
        n = 0
        with led.locked():
            for t in led.tickets():
                if t.get("frozen") and _freeze(t, False):
                    t["frozen"] = False
                    led.write(t)
                    n += 1
        print(f"已解凍 {n} 支")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
