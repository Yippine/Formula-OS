#!/usr/bin/env python3
r"""workload.py — WorkloadLaw（重型任務輕／重載排程；261130 由 video_render.py 升級改名，律文 SSOT＝
self-management-contract/references/workload-law.formula.md）。

管「什麼時候可以跑重活」：時段（平日 06–18 輕、其餘重、週末全天輕）＋使用者在用電腦自動降輕（PresenceLaw）＋
不在電腦前（閒置 ≥10 分鐘）自動升重、一回來立即降輕（IdleBoostLaw，261130 使用者原話）＋
預約未來時段（BookLaw）＋硬碟閘（DiskGate）＋任意重型任務掛牌執行（RunLaw：只在重載跑、輕載時暫停／限速）。
「現在資源夠不夠」仍由同目錄 resgate.py（ResourceAdmissionLaw，紅黃綠燈）管；run 子命令＝兩者串接。

$$mode(t)=\begin{cases}book & \exists b:\;b.start\le t<b.end\\
force & force\in\{light,heavy\}\\
light & weekend(t)\\
light & weekday(t)\wedge L_s\le t<L_e\;(\text{預設 06:00–18:00})\\
light & auto\_light\;(\text{PresenceLaw：在用電腦降排程重載})\\
heavy & auto\_heavy\;(\text{IdleBoostLaw：不在電腦前升排程輕載；預約／force 不升})\\
heavy & \text{otherwise}\end{cases}\quad(t\in\text{Asia/Taipei})$$

狀態檔（使用者層，沿用舊名以相容所有舊呼叫端；env WORKLOAD_STATE｜RENDER_WINDOW_STATE 覆寫）＝
`~/.ai-core/config/render-window.json`：{force, force_until?, updated, window?, bookings?, profile?, disk_min_gb?（數字｜{路徑: GB, "*": GB}）, disk_paths?, auto_light?, auto_heavy?, presence?, auto_events?}
受管任務登記＝`~/.cache/fos-workload/jobs/{id}.json`（env WORKLOAD_JOBS_DIR）。

CLI（exit：0＝成功｜2＝用法錯｜3＝磁碟不足｜75＝等候逾時｜76＝輕載延後）：
  workload.py mode [--json] [--now ISO]          → light｜heavy
  workload.py profile [--now ISO]                → shell 可 eval：RW_MODE／RW_NICE／RW_CPUS／RW_DEFER_TTS／RW_DISK_PAUSE／RW_REASON
  workload.py status [--now ISO]                 → 一行模式＋預約＋受管任務
  workload.py force light|heavy|auto [--sticky]   撐到下一個改寫點（06:00／18:00／週末起訖／預約起訖）自動回 auto
  workload.py window 06:00-18:00 [--weekend light|weekday]   （平日輕載時段；週末全天輕或比照平日）
  workload.py book light|heavy FROM [TO] [--note N] [--replace]  FROM／TO＝ISO｜HH:MM（下一次）｜TO 可為 3h／90m｜省略＝到下一個改寫點
  workload.py books [--json]                     workload.py unbook ID|all
  workload.py disk [--path P]...                 → 逐碟列（預設 ~＋/mnt/c）；任一不足 stderr 警告、exit 3
  workload.py presence [--now EPOCH]             → 取樣 Windows 最後輸入時間一次（建議每 60s）
  workload.py run --class C [--when heavy|any] [--on-light pause|throttle|stop] [--defer] [--timeout S]
                  [--ignore-disk] [--disk-path P] [--label L] [--stall S（無進度秒數→exit 79）] [resgate 參數 --mem/--vram/--host/--cpu/--prio/--key] -- cmd ...
舊名 videos-contract/scripts/video_render.py、render_window.py 為相容轉接（同一 main）。
"""
import argparse
import contextlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time as _time
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

TZ = ZoneInfo("Asia/Taipei")
LIGHT_START = time(6, 0)
LIGHT_END = time(18, 0)
MODES = ("light", "heavy")
EX_DISK, EX_TIMEOUT, EX_DEFER, EX_STALL = 3, 75, 76, 79
# StallLaw（.mov 裝 AV1 的 ffmpeg 卡死仍佔名額）：預設無進度上限（秒）；0＝不偵測
STALL_DEFAULT_S = {"ffmpeg": 900, "compress": 900, "image": 900}
# 自訂預設（原話只定時段、未定輕重內容；261127 i320）：輕＝nice 15＋限 8 核（末端核，避開 core 0）＋延後需大型 TTS 重配音的片；重＝全速
DEFAULT_PROFILE = {
    "light": {"nice": 15, "cpus": 8, "defer_tts": True},
    "heavy": {"nice": 0, "cpus": 0, "defer_tts": False},
}
HERE = Path(__file__).resolve().parent


def state_path():
    p = os.environ.get("WORKLOAD_STATE") or os.environ.get("RENDER_WINDOW_STATE")
    return Path(p) if p else Path.home() / ".ai-core" / "config" / "render-window.json"


def jobs_dir():
    p = os.environ.get("WORKLOAD_JOBS_DIR")
    return Path(p) if p else Path.home() / ".cache" / "fos-workload" / "jobs"


def load_state():
    try:
        d = json.loads(state_path().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(d):
    p = state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, p)


@contextlib.contextmanager
def state_lock():
    """讀改寫狀態檔的跨行程鎖（多支 run 監看＋presence 看守會同時寫；無 fcntl 平台直通）。"""
    if fcntl is None:
        yield
        return
    p = state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(str(p) + ".lock", "a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def parse_now(s):
    if not s:
        return datetime.now(TZ)
    t = datetime.fromisoformat(s)
    return t.replace(tzinfo=TZ) if t.tzinfo is None else t.astimezone(TZ)


DISK_MIN_GB = 30.0


def disk_free_gb(p=None):
    p = p or os.environ.get("VIDEO_RENDER_DISK_PATH") or os.environ.get("WORKLOAD_DISK_PATH") or str(Path.home())
    try:
        return shutil.disk_usage(p).free / 2**30
    except OSError:
        return None


WSL_HOST_DISK = "/mnt/c"   # WSL 的 ext4.vhdx 與 Windows 暫存都在 C 槽：C 槽滿＝WSL 寫不進去而崩潰


def disk_paths(st=None, extra=()):
    """監看的分割區（MultiDiskGate，261130）：env 指定單一路徑＝只看它（舊行為）；否則 env WORKLOAD_DISK_PATHS（: 分隔）｜
    state.disk_paths｜預設 [~, /mnt/c（存在時）]；extra＝run --disk-path（本工作輸出所在）。同分割區只留一個。"""
    one = os.environ.get("VIDEO_RENDER_DISK_PATH") or os.environ.get("WORKLOAD_DISK_PATH")
    if one:
        base = [one]
    elif os.environ.get("WORKLOAD_DISK_PATHS"):
        base = [x for x in os.environ["WORKLOAD_DISK_PATHS"].split(":") if x]
    elif (st or {}).get("disk_paths"):
        base = list(st["disk_paths"])
    else:
        base = [str(Path.home())] + ([WSL_HOST_DISK] if os.path.isdir(WSL_HOST_DISK) else [])
    out, seen = [], set()
    for p in list(base) + list(extra or ()):
        q = Path(os.path.expanduser(p))
        while not q.exists() and q != q.parent:
            q = q.parent
        try:
            dev = os.stat(q).st_dev
        except OSError:
            continue
        if dev not in seen:
            seen.add(dev)
            out.append(str(q))
    return out


def _disk_min(st, path):
    env = os.environ.get("VIDEO_RENDER_DISK_MIN_GB") or os.environ.get("WORKLOAD_DISK_MIN_GB")
    v = env or (st or {}).get("disk_min_gb") or DISK_MIN_GB
    if isinstance(v, dict):   # 每碟門檻：{"/mnt/c": 50, "*": 30}
        v = v.get(path, v.get("*", DISK_MIN_GB))
    try:
        return float(v)
    except (TypeError, ValueError):
        return DISK_MIN_GB


def disk_report(st=None, extra=()):
    """→ [(path, free_gb|None, min_gb, low)]；取不到空間的碟不擋（free=None）。"""
    st = load_state() if st is None else st
    out = []
    for p in disk_paths(st, extra):
        free, mn = disk_free_gb(p), _disk_min(st, p)
        out.append((p, free, mn, free is not None and free < mn))
    return out


def disk_low(st=None, extra=()):
    """任一監看碟可用空間 < 門檻 → (True, free_gb, min_gb, path)；全足 → (False, 最緊碟 free, min, path)。"""
    rep = disk_report(st, extra)
    lows = [r for r in rep if r[3]]
    if lows:
        p, free, mn, _ = lows[0]
        return True, free, mn, p
    ok = [r for r in rep if r[1] is not None]
    if not ok:
        return False, None, DISK_MIN_GB, None
    p, free, mn, _ = min(ok, key=lambda r: r[1] - r[2])
    return False, free, mn, p


def window_of(st):
    w = st.get("window") or {}
    try:
        ls = time.fromisoformat(w.get("light_start", "06:00"))
        le = time.fromisoformat(w.get("light_end", "18:00"))
    except (TypeError, ValueError):
        ls, le = LIGHT_START, LIGHT_END
    weekend = w.get("weekend", "light") if w.get("weekend") in ("light", "weekday") else "light"
    return ls, le, weekend


def _in_light_window(now, ls, le):
    t = now.time()
    return ls <= t < le if ls <= le else (t >= ls or t < le)   # 支援跨午夜（例 22:00-07:00）


# ---- BookLaw：預約未來時段 ----
def _parse_point(s, base):
    """ISO（無時區＝台北）｜HH:MM（base 之後的下一次）→ datetime。"""
    s = s.strip()
    if re.fullmatch(r"\d{1,2}:\d{2}", s):
        hh, mm = map(int, s.split(":"))
        t = base.replace(hour=hh, minute=mm, second=0, microsecond=0)
        return t if t > base else t + timedelta(days=1)
    return parse_now(s.replace(" ", "T"))


def _parse_end(s, start):
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([hm])", s.strip().lower())
    if m:
        v = float(m.group(1))
        return start + (timedelta(hours=v) if m.group(2) == "h" else timedelta(minutes=v))
    return _parse_point(s, start)


def active_bookings(st, now):
    out = []
    for b in st.get("bookings") or []:
        try:
            s, e = parse_now(b["start"]), parse_now(b["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if e > now:
            out.append((s, e, b))
    return sorted(out, key=lambda x: x[0])


def booking_at(st, now):
    for s, e, b in active_bookings(st, now):
        if s <= now < e and b.get("mode") in MODES:
            return b
    return None


def prune_bookings(st, now):
    keep = [b for _, _, b in active_bookings(st, now)]
    if len(keep) != len(st.get("bookings") or []):
        st["bookings"] = keep
        return True
    return False


# ---- PresenceLaw：使用者在用電腦 → 排程重載自動降 light（只降不升；手動 force／預約不動）----
# 判準（業界對照：BOINC「使用者在用時暫停」以輸入閒置 3 分鐘判斷、Windows 工作排程「閒置才跑」要求無輸入一段時間、
# Folding@home 同為輸入閒置制）：連續活動才降（防瞄一眼）、降後閒置夠久才恢復（遲滯，防抖動）。
ACTIVE_IDLE_S = 120    # 距最後輸入 ≤120s 算「活動中」（容忍閱讀停頓）
SUSTAIN_S = 180        # 活動連續 ≥3 分鐘才降 light；全螢幕（遊戲／簡報／影片）立即算認真用
RESTORE_IDLE_S = 600   # 降後閒置 ≥10 分鐘且非全螢幕才解除，回排程制
TICK_GAP_S = 180       # 兩次取樣相隔 >3 分鐘＝取樣斷檔，連續活動計時重來
PROBE_TIMEOUT_S = 8
AUTO_EVENTS_MAX = 20
AUTO_LIGHT_TTL_S = 7200  # 最後一次取樣後 2 小時內 auto_light 才有效
# IdleBoostLaw：排程輕載時段內
# 使用者閒置 ≥IDLE_HEAVY_S 且非全螢幕 → auto_heavy；一有活動（idle ≤ACTIVE_IDLE_S 或全螢幕）立即解除（不等遲滯，日常使用優先）。
IDLE_HEAVY_S = 600
AUTO_HEAVY_TTL_S = 300   # 失效保護：取樣斷 5 分鐘（看守死掉）auto_heavy 即失效回輕載——升載要有人持續確認不在
_PS_SCRIPT = r"""
Add-Type -TypeDefinition 'using System;using System.Runtime.InteropServices;public static class RwIn{[StructLayout(LayoutKind.Sequential)]public struct LII{public uint cbSize;public uint dwTime;}[DllImport("user32.dll")]public static extern bool GetLastInputInfo(ref LII p);[DllImport("shell32.dll")]public static extern int SHQueryUserNotificationState(out int s);public static long Idle(){LII l=new LII();l.cbSize=8;if(!GetLastInputInfo(ref l))return -1;return (long)unchecked((uint)Environment.TickCount-l.dwTime);}public static int Fs(){int s;if(SHQueryUserNotificationState(out s)!=0)return 0;return s;}}'
Write-Output ('RW_IDLE_MS=' + [RwIn]::Idle())
Write-Output ('RW_FS=' + [RwIn]::Fs())
"""


_LAST_PROBE_ERR = [None]


def probe_presence():
    """→ (idle_s, fullscreen_busy) 或 None（取不到＝不動作）。powershell 路徑 env RW_POWERSHELL（測試用 mock）。"""
    ps = os.environ.get("RW_POWERSHELL") or shutil.which("powershell.exe") or "powershell.exe"
    try:
        r = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command", _PS_SCRIPT],
                           capture_output=True, text=True, timeout=PROBE_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        _LAST_PROBE_ERR[0] = f"powershell 逾時 {PROBE_TIMEOUT_S}s（{ps}）"
        return None
    except (OSError, subprocess.SubprocessError) as e:
        _LAST_PROBE_ERR[0] = f"powershell 無法執行（{ps}）：{e}"
        return None
    if r.returncode != 0:
        _LAST_PROBE_ERR[0] = f"powershell rc={r.returncode}：{(r.stderr or '').strip()[-160:]}"
        return None
    _LAST_PROBE_ERR[0] = "powershell 輸出缺 RW_IDLE_MS"
    kv = {}
    for ln in r.stdout.splitlines():
        if "=" in ln:
            k, _, v = ln.strip().partition("=")
            kv[k] = v
    try:
        idle_ms = int(kv["RW_IDLE_MS"])
        fs = int(kv.get("RW_FS", "0"))
    except (KeyError, ValueError):
        return None
    if idle_ms < 0:
        return None
    # QUNS：2＝全螢幕忙碌、3＝D3D 全螢幕、4＝簡報模式
    return idle_ms / 1000.0, fs in (2, 3, 4)


def _log_auto(st, now_epoch, event, why):
    ev = st.setdefault("auto_events", [])
    ev.append({"t": datetime.fromtimestamp(now_epoch, TZ).isoformat(timespec="seconds"), "event": event, "why": why})
    del ev[:-AUTO_EVENTS_MAX]


def effective_force(st, now):
    """force 已過 force_until＝視為 auto（261130 修：舊版 presence 只看 force 欄位，heavy 到期後仍記 skip 不切換）。"""
    f = st.get("force", "auto")
    fu = st.get("force_until") if f in MODES else None
    if fu:
        try:
            if now >= parse_now(fu):
                return "auto"
        except (TypeError, ValueError):
            pass
    return f if f in MODES else "auto"


def _sched_light(st, now):
    """排程（不含 auto_light／auto_heavy）此刻判 light 且來源是時段／週末（非預約、非 force）。"""
    if booking_at(st, now) or effective_force(st, now) != "auto":
        return False
    sched = {k: v for k, v in st.items() if k not in ("auto_light", "auto_heavy")}
    return decide(now, sched)[0] == "light"


def presence_tick(now_epoch=None, probe=None):
    """取樣一次並更新 state.presence／auto_light／auto_heavy；回傳 "on"｜"off"｜"heavy_on"｜"heavy_off"｜None。
    恆取樣並記 last_idle_s（可觀測；261130 修：舊版 force≠auto 時跳過取樣，last_idle_s 永遠「?」看起來像壞掉）。
    auto_light 只在 force=auto 時作用（手動 force heavy＝使用者明示，不覆寫；force light 本就輕）；預約時段由 decide 優先。
    取不到輸入時間 → 記 presence.probe_error（PresenceProbeCheck：不靜默），auto_light 不動作。"""
    now_epoch = _time.time() if now_epoch is None else now_epoch
    st0 = load_state()
    if st0.get("auto_light_enabled") is False:
        if "auto_light" in st0 or "auto_heavy" in st0:
            with state_lock():
                st = load_state()
                st.pop("auto_light", None)
                st.pop("auto_heavy", None)
                save_state(st)
        return None
    pr = (probe or probe_presence)()   # 取樣在鎖外（powershell 最多 8s）
    with state_lock():
        st = load_state()
        p = st.setdefault("presence", {})
        stamp = datetime.fromtimestamp(now_epoch, TZ).isoformat(timespec="seconds")
        if pr is None:
            p["probe_error"] = {"t": stamp, "why": _LAST_PROBE_ERR[0] or "取不到 Windows 輸入時間"}
            p["probe_fail_streak"] = p.get("probe_fail_streak", 0) + 1
            if st.pop("auto_heavy", None):   # 確認不了人不在＝不准留在升載
                _log_auto(st, now_epoch, "auto_heavy_off", "取樣失敗，回輕載")
            save_state(st)
            return None
        p.pop("probe_error", None)
        p["probe_fail_streak"] = 0
        idle_s, fs = pr
        event = None
        now_dt = datetime.fromtimestamp(now_epoch, TZ)
        f = effective_force(st, now_dt)
        active = idle_s <= ACTIVE_IDLE_S or fs
        if f != "auto":
            p["skip"] = f"force={f}：只記閒置秒數，不切 auto_light／auto_heavy"
            st.pop("auto_light", None)
            st.pop("auto_heavy", None)
            p["active_since"] = None
        elif _sched_light(st, now_dt):
            # IdleBoostLaw：排程輕載時段 → 人不在升重、人回來立即降輕
            p.pop("skip", None)
            st.pop("auto_light", None)
            p["active_since"] = now_epoch if active else None
            if st.get("auto_heavy") and active:
                why = ("全螢幕／簡報中" if fs else f"使用者回到電腦（距上次輸入 {idle_s:.0f}s）") + "，回輕載"
                st.pop("auto_heavy")
                _log_auto(st, now_epoch, "auto_heavy_off", why)
                event = "heavy_off"
            elif not st.get("auto_heavy") and not active and idle_s >= IDLE_HEAVY_S:
                why = f"使用者閒置 {idle_s / 60:.0f} 分鐘（不在電腦前）"
                st["auto_heavy"] = {"since": stamp, "why": why}
                _log_auto(st, now_epoch, "auto_heavy_on", why)
                event = "heavy_on"
        else:
            p.pop("skip", None)
            st.pop("auto_heavy", None)
            if active:
                if p.get("active_since") is None or now_epoch - p.get("last_tick", 0) > TICK_GAP_S:
                    p["active_since"] = now_epoch
                streak = now_epoch - p["active_since"]
                if not st.get("auto_light") and (fs or streak >= SUSTAIN_S):
                    why = (f"全螢幕／簡報中（距上次輸入 {idle_s:.0f}s）" if fs else
                           f"使用者連續使用電腦 {streak / 60:.1f} 分鐘（距上次輸入 {idle_s:.0f}s）")
                    st["auto_light"] = {"since": stamp, "why": why}
                    _log_auto(st, now_epoch, "auto_light_on", why)
                    event = "on"
            else:
                p["active_since"] = None
                if st.get("auto_light") and idle_s >= RESTORE_IDLE_S:
                    why = f"閒置 {idle_s / 60:.0f} 分鐘，回排程制"
                    st.pop("auto_light")
                    _log_auto(st, now_epoch, "auto_light_off", why)
                    event = "off"
        p["last_tick"] = now_epoch
        p["last_idle_s"] = round(idle_s, 1)
        p["last_fs"] = bool(fs)
        save_state(st)
    return event


def decide(now=None, st=None):
    """→ (mode, reason)。預約 ≻ force ≻ auto_heavy（只升週末／平日時段輕載）≻ 週末 ≻ 平日時段 ≻ auto_light（只降排程重載）。"""
    now = now or datetime.now(TZ)
    st = load_state() if st is None else st
    b = booking_at(st, now)
    fa = st.get("force_at") if st.get("force") in MODES else None
    if b and fa and st.get("force_until"):
        try:   # 預約開始後才手動改＝最後寫入者勝（到預約結束的改寫點為止）
            if parse_now(b["start"]) <= parse_now(fa) and now < parse_now(st["force_until"]):
                b = None
        except (TypeError, ValueError):
            pass
    if b:
        return b["mode"], f"預約 {b.get('id', '?')}：{b['mode']} 到 {parse_now(b['end']):%m-%d %H:%M}" + (
            f"（{b['note']}）" if b.get("note") else "")
    f = st.get("force", "auto")
    fu = st.get("force_until") if f in MODES else None
    expired = False
    if fu:
        try:
            expired = now >= parse_now(fu)
        except (TypeError, ValueError):
            expired = False
    if f in MODES and not expired:
        return f, f"force={f}" + (f"（到 {parse_now(fu):%m-%d %H:%M} 自動回 auto）" if fu else "")
    ls, le, weekend = window_of(st)
    ah = st.get("auto_heavy")
    ah_ok = ah and now.timestamp() - st.get("presence", {}).get("last_tick", 0) <= AUTO_HEAVY_TTL_S
    sched_light = (now.weekday() >= 5 and weekend == "light") or _in_light_window(now, ls, le)
    if ah_ok and sched_light:
        return "heavy", f"auto-heavy：{ah.get('why', '使用者不在電腦前')}（{ah.get('since', '?')} 起；一回到電腦即回輕載）"
    if now.weekday() >= 5 and weekend == "light":
        return "light", "weekend 全天輕載（不自動重載）"
    if _in_light_window(now, ls, le):
        return "light", f"weekday {ls:%H:%M}–{le:%H:%M} 輕載"
    al = st.get("auto_light")
    # 失效保護：超過 AUTO_LIGHT_TTL_S 沒有任何取樣（沒人在恢復它）→ 視為過期，回排程制
    if al and now.timestamp() - st.get("presence", {}).get("last_tick", 0) <= AUTO_LIGHT_TTL_S:
        return "light", f"auto-light：{al.get('why', '使用者在用電腦')}（{al.get('since', '?')} 起；閒置 {RESTORE_IDLE_S // 60} 分鐘後回重載）"
    return "heavy", f"weekday {le:%H:%M}–{ls:%H:%M} 重載"


def _sched_only(st):
    return {k: v for k, v in st.items() if k not in ("force", "force_until", "force_at", "bookings", "auto_light", "auto_heavy")}


def next_rewrite(now, st, horizon_d=8):
    """RewriteLaw：下一個改寫點＝排程邊界（平日 06:00／18:00、週末起訖）∪ 預約起訖，取 now 之後最近者 → datetime｜None。"""
    sched = _sched_only(st)
    marks = sorted(x for s_, e_, _ in active_bookings(st, now) for x in (s_, e_) if x > now)
    t = now.replace(second=0, microsecond=0) + timedelta(minutes=1)
    prev = decide(now, sched)[0]
    for _ in range(horizon_d * 24 * 60):
        if marks and t >= marks[0]:
            return marks[0]
        m = decide(t, sched)[0]
        if m != prev:
            return t
        t += timedelta(minutes=1)
    return marks[0] if marks else None


def force_expiry(now, st, horizon_d=8, mode=None):
    """ForceExpiryLaw：手動 light／heavy 撐到下一個改寫點（next_rewrite），之後回該時刻預設；mode 參數保留相容。"""
    return next_rewrite(now, st, horizon_d)


def light_cpus(n):
    """限 n 核：取目前 affinity 的末端 n 核（同 resgate _cap_affinity），回 taskset -c 用字串；n=0 或核數不足 → ''。"""
    try:
        cpus = sorted(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return ""
    if not n or len(cpus) <= n:
        return ""
    return ",".join(str(c) for c in cpus[-n:])


def profile(mode, st=None):
    st = load_state() if st is None else st
    p = dict(DEFAULT_PROFILE[mode])
    p.update({k: v for k, v in (st.get("profile", {}).get(mode) or {}).items() if k in p})
    return p


# ---- 受管任務登記（status 列出；死行程自動清）----
def _alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def list_jobs():
    out = []
    d = jobs_dir()
    for f in sorted(d.glob("*.json")) if d.is_dir() else []:
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not _alive(int(j.get("pid", 0) or 0)):
            with contextlib.suppress(OSError):
                f.unlink()
            continue
        out.append(j)
    return out


def _job_write(j):
    d = jobs_dir()
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{j['id']}.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, f)


def _job_drop(jid):
    with contextlib.suppress(OSError):
        (jobs_dir() / f"{jid}.json").unlink()


# ---- CLI ----
def cmd_mode(a):
    m, why = decide(parse_now(a.now))
    print(json.dumps({"mode": m, "reason": why}, ensure_ascii=False) if a.json else m)


def cmd_presence(a):
    """取樣一次；取不到閒置時間 → stderr PRESENCE_PROBE_FAIL＋exit 4（PresenceProbeCheck，不再靜默印「?」）。"""
    ev = presence_tick(float(a.now) if a.now else None)
    st = load_state()
    al = st.get("auto_light")
    p = st.get("presence", {})
    if st.get("auto_light_enabled") is False:
        print("PRESENCE disabled（auto_light_enabled=false）")
        return 0
    if p.get("probe_error"):
        print(f"PRESENCE_PROBE_FAIL {p['probe_error']['why']}（連續 {p.get('probe_fail_streak', 1)} 次）", file=sys.stderr)
        return 4
    ah = st.get("auto_heavy")
    print(f"PRESENCE event={ev or '-'} auto_light={'on：' + al['why'] if al else 'off'}"
          f" auto_heavy={'on：' + ah['why'] if ah else 'off'} idle_s={p.get('last_idle_s')}"
          f" fullscreen={'y' if p.get('last_fs') else 'n'}" + (f" skip={p['skip']}" if p.get("skip") else ""))
    return 0


def cmd_profile(a):
    if not a.now:  # 開工順帶取樣（指定 --now 的模擬情境不取樣）
        presence_tick()
    st = load_state()
    m, why = decide(parse_now(a.now), st)
    p = profile(m, st)
    out = {"RW_MODE": m, "RW_NICE": p["nice"], "RW_CPUS": light_cpus(p["cpus"]) if m == "light" else "",
           "RW_DEFER_TTS": 1 if p["defer_tts"] else 0,
           "RW_DISK_PAUSE": 1 if disk_low(st)[0] else 0, "RW_REASON": why}
    for k, v in out.items():
        print(f"{k}={shlex.quote(str(v))}")


def _next_change(now, st, horizon_h=72):
    """下一次模式切換的時刻（逐 15 分鐘掃，含預約邊界）→ (datetime, mode) 或 None。"""
    sched = {k: v for k, v in st.items() if k not in ("auto_light", "auto_heavy")}   # 自動升降何時解除不可預知，只看排程＋預約
    cur = decide(now, sched)[0]
    base = now.replace(minute=now.minute - now.minute % 15, second=0, microsecond=0)
    pts = sorted({base + timedelta(minutes=15 * i) for i in range(1, horizon_h * 4 + 1)}
                 | {x for s, e, _ in active_bookings(st, now) for x in (s, e) if x > now})
    for t in pts:
        m = decide(t, sched)[0]
        if m != cur:
            return t, m
    return None


def cmd_status(a):
    st = load_state()
    now = parse_now(a.now)
    m, why = decide(now, st)
    low, free, mn, dp = disk_low(st)
    nx = _next_change(now, st)
    books = [b for s, e, b in active_bookings(st, now)][:3]
    jobs = list_jobs()
    fv = st.get("force", "auto")
    if fv in MODES and st.get("force_until") and parse_now(st["force_until"]) <= now:
        fv = f"auto（{fv} 已於 {parse_now(st['force_until']):%m-%d %H:%M} 到期）"
    print(f"WORKLOAD {m}（{why}）force={fv} 整部重配音={'僅重載時' if m == 'light' else '可跑'}"
          + (f" 下次切換 {nx[0]:%m-%d %H:%M}→{nx[1]}" if nx else "")
          + (f" force 到期 {parse_now(st['force_until']):%m-%d %H:%M}" if st.get("force") in MODES and st.get("force_until")
             and parse_now(st["force_until"]) > now else "")
          + (f" 磁碟不足 {dp} {free:.1f}GB<{mn:.0f}GB 暫停重活" if low else "") + f" {now:%Y-%m-%d %a %H:%M} Asia/Taipei")
    print("  磁碟 " + "｜".join(f"{p} {'?' if f is None else f'{f:.0f}'}GB/門檻{m:.0f}{'（不足）' if lo else ''}"
                               for p, f, m, lo in disk_report(st)))
    for b in books:
        print(f"  預約 {b['id']} {b['mode']} {parse_now(b['start']):%m-%d %H:%M}–{parse_now(b['end']):%m-%d %H:%M}"
              + (f" {b['note']}" if b.get("note") else ""))
    for j in jobs:
        print(f"  任務 {j['id']} [{j.get('state', '?')}] class={j.get('class')} when={j.get('when')} on_light={j.get('on_light')} "
              f"pid={j.get('pid')} {j.get('label') or j.get('cmd', '')[:80]}")


def cmd_disk(a):
    rep = disk_report(None, a.path or ())
    for p, f, m, lo in rep:
        print(f"{p}\t{'?' if f is None else f'{f:.1f}'}GB\t門檻 {m:.0f}GB\t{'LOW' if lo else 'ok'}")
    lows = [r for r in rep if r[3]]
    if lows:
        for p, f, m, _ in lows:
            print(f"WORKLOAD 磁碟 {p} 可用 {f:.1f}GB < {m:.0f}GB：暫停重活，請清理（/disk-clean）", file=sys.stderr)
        sys.exit(EX_DISK)


def cmd_force(a):
    with state_lock():
        st = load_state()
        st["force"] = a.value
        st.pop("force_until", None)
        st["force_at"] = parse_now(a.now).isoformat(timespec="seconds")
        if a.value in MODES and not a.sticky:
            fx = force_expiry(parse_now(a.now), st, mode=a.value)
            if fx:
                st["force_until"] = fx.isoformat(timespec="minutes")
        st.pop("auto_light", None)  # 使用者親下 force／auto＝以其為準，清自動升降載
        st.pop("auto_heavy", None)
        st["updated"] = datetime.now(TZ).isoformat()
        save_state(st)
    cmd_status(a)


def cmd_window(a):
    m = re.fullmatch(r"(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})", a.span or "")
    if not m:
        print("用法：window HH:MM-HH:MM [--weekend light|weekday]（例 06:00-18:00）", file=sys.stderr)
        sys.exit(2)
    ls, le = (time.fromisoformat(x.zfill(5)) for x in m.groups())
    if ls == le:
        print("輕載起訖不可相同", file=sys.stderr)
        sys.exit(2)
    with state_lock():
        st = load_state()
        w = st.setdefault("window", {})
        w.update({"light_start": f"{ls:%H:%M}", "light_end": f"{le:%H:%M}"})
        if a.weekend:
            w["weekend"] = a.weekend
        st["updated"] = datetime.now(TZ).isoformat()
        save_state(st)
    a.now = None
    cmd_status(a)


def cmd_book(a):
    now = parse_now(a.now)
    try:
        s = _parse_point(a.start, now)
        e = _parse_end(a.end, s) if a.end else next_rewrite(s, {k: v for k, v in load_state().items() if k != "bookings"})
        if e is None:
            raise ValueError("找不到下一個改寫點，請給 TO")
    except ValueError as ex:
        print(f"時間看不懂：{ex}（FROM／TO＝ISO 或 HH:MM，TO 也可 3h／90m）", file=sys.stderr)
        sys.exit(2)
    if e <= s or e <= now:
        print(f"結束 {e:%m-%d %H:%M} 須晚於開始 {s:%m-%d %H:%M} 且晚於現在", file=sys.stderr)
        sys.exit(2)
    with state_lock():
        st = load_state()
        prune_bookings(st, now)
        clash = [b for bs, be, b in active_bookings(st, now) if bs < e and s < be]
        if clash and not a.replace:
            print("與既有預約重疊：" + "、".join(f"{b['id']}({b['mode']} {parse_now(b['start']):%m-%d %H:%M}–"
                                              f"{parse_now(b['end']):%H:%M})" for b in clash) + "；加 --replace 取代",
                  file=sys.stderr)
            sys.exit(2)
        ids = {b["id"] for b in clash}
        st["bookings"] = [b for b in st.get("bookings") or [] if b["id"] not in ids]
        bid = f"b{s:%m%d%H%M}{a.mode[0]}"
        st["bookings"].append({"id": bid, "mode": a.mode, "start": s.isoformat(timespec="minutes"),
                               "end": e.isoformat(timespec="minutes"), "note": a.note or "",
                               "created": datetime.now(TZ).isoformat(timespec="seconds")})
        save_state(st)
    print(f"BOOKED {bid} {a.mode} {s:%Y-%m-%d %a %H:%M}–{e:%m-%d %H:%M}" + (f"（取代 {'、'.join(sorted(ids))}）" if ids else ""))


def cmd_books(a):
    st = load_state()
    now = parse_now(a.now)
    bs = [b for _, _, b in active_bookings(st, now)]
    if a.json:
        print(json.dumps(bs, ensure_ascii=False))
        return
    if not bs:
        print("無預約")
    for b in bs:
        print(f"{b['id']} {b['mode']} {parse_now(b['start']):%Y-%m-%d %a %H:%M}–{parse_now(b['end']):%m-%d %H:%M} {b.get('note', '')}")


def cmd_unbook(a):
    with state_lock():
        st = load_state()
        before = st.get("bookings") or []
        st["bookings"] = [] if a.id == "all" else [b for b in before if b.get("id") != a.id]
        n = len(before) - len(st["bookings"])
        save_state(st)
    print(f"UNBOOKED {n} 筆")
    if not n and a.id != "all":
        sys.exit(2)


def cmd_run(a):
    from workload_run import cmd_run as _run   # RunLaw 拆檔（SizeLaw）；延遲載入避免循環 import
    return _run(a)


def main(argv=None):
    ap = argparse.ArgumentParser(description="重型任務輕／重載排程（WorkloadLaw）")
    sp = ap.add_subparsers(dest="cmd", required=True)
    m = sp.add_parser("mode")
    m.add_argument("--json", action="store_true")
    m.add_argument("--now")
    m.set_defaults(fn=cmd_mode)
    p = sp.add_parser("profile")
    p.add_argument("--now")
    p.set_defaults(fn=cmd_profile)
    s = sp.add_parser("status")
    s.add_argument("--now")
    s.set_defaults(fn=cmd_status)
    pr = sp.add_parser("presence")
    pr.add_argument("--now", help="epoch 秒（測試用）")
    pr.set_defaults(fn=cmd_presence)
    d = sp.add_parser("disk")
    d.add_argument("--path", action="append", help="另外檢查的路徑（可多次）")
    d.set_defaults(fn=cmd_disk)
    f = sp.add_parser("force")
    f.add_argument("value", choices=["light", "heavy", "auto"])
    f.add_argument("--sticky", action="store_true", help="不自動失效（預設 heavy 到下一個輕載起點、light 到下一個平日 06:00 回 auto）")
    f.add_argument("--now")
    f.set_defaults(fn=cmd_force)
    w = sp.add_parser("window")
    w.add_argument("span")
    w.add_argument("--weekend", choices=["light", "weekday"])
    w.set_defaults(fn=cmd_window)
    b = sp.add_parser("book")
    b.add_argument("mode", choices=list(MODES))
    b.add_argument("start")
    b.add_argument("end", nargs="?", help="省略＝到下一個排程改寫點（06:00／18:00）")
    b.add_argument("--note")
    b.add_argument("--replace", action="store_true")
    b.add_argument("--now")
    b.set_defaults(fn=cmd_book)
    bl = sp.add_parser("books")
    bl.add_argument("--json", action="store_true")
    bl.add_argument("--now")
    bl.set_defaults(fn=cmd_books)
    ub = sp.add_parser("unbook")
    ub.add_argument("id")
    ub.set_defaults(fn=cmd_unbook)
    r = sp.add_parser("run")
    r.add_argument("--class", dest="cls", default="generic")
    r.add_argument("--when", choices=["heavy", "any"], default="heavy")
    r.add_argument("--on-light", choices=["pause", "throttle", "stop"])
    r.add_argument("--defer", action="store_true", help="輕載時不等，直接 exit 76")
    r.add_argument("--timeout", type=float, help="等候上限秒數，逾時 exit 75")
    r.add_argument("--ignore-disk", action="store_true")
    r.add_argument("--disk-path", action="append", help="本工作寫入處（另列入磁碟閘，可多次）")
    r.add_argument("--no-resgate", action="store_true", help="不經資源閘（測試用；正式重活勿用）")
    r.add_argument("--label")
    r.add_argument("--stall", type=float, help="無讀寫進度上限秒數，逾時判卡死終止、exit 79（預設 ffmpeg／compress／image 900，其餘 0＝不偵測）")
    for k in ("mem", "vram", "host", "cpu", "prio", "key"):
        r.add_argument(f"--{k}")
    r.add_argument("cmd", nargs=argparse.REMAINDER)
    r.set_defaults(fn=cmd_run)
    a = ap.parse_args(argv)
    rc = a.fn(a)
    if isinstance(rc, int) and rc:
        sys.exit(rc)


if __name__ == "__main__":
    main()
