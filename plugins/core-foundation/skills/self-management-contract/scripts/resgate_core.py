#!/usr/bin/env python3
"""resgate_core：常數／小工具／config／HostEnv（resgate.py 拆檔 I45，純搬移；入口與 CLI＝resgate.py）"""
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

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))   # PersonaPorts：core-foundation 同包 hooks/persona_paths.py
import persona_paths as PP  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


msvcrt = None  # I45：非 Windows 時供子模組 import 的佔位
try:
    import fcntl  # POSIX
except ImportError:  # Windows
    fcntl = None
    import msvcrt  # noqa: F401

KiB, MiB, GiB = 1 << 10, 1 << 20, 1 << 30
# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


EX_TEMPFAIL = 75
PROBE_TTL = 600
PRIO_RANK = {"high": 0, "normal": 1, "low": 2}
CPU_WEIGHT = {"high": 100, "normal": 80, "low": 40}

# 類別保守預設（首跑用；之後依 peaks 的 p95×1.2 自動校準）。vram="all"＝整張卡；host＝WSL 下 Windows 端 RAM（ComfyUI）。
CLASSES = {
    "render":  {"mem": "6G", "cpu": 8, "per_worker": "1G", "base": "1G"},
    "ffmpeg":  {"mem": "4.5G", "cpu": 4},   # 261125 peaks 實測 1078 筆 p95 3.73G／max 3.88G（rusage）×1.2
    "tts":     {"mem": "3G", "cpu": 4},
    "audio":   {"mem": "4G", "cpu": 2},
    "comfyui": {"mem": "1G", "vram": "all", "host": "24G", "cpu": 2, "singleton": True},
    "depth":   {"mem": "4G", "cpu": 4},
    "rembg":   {"mem": "3G", "cpu": 4},
    "upscale": {"mem": "4G", "vram": "4G", "cpu": 4},
    "browser": {"mem": "2G", "cpu": 2},
    "light":   {"mem": "512M", "cpu": 1, "heavy": False},
    "generic": {"mem": "2G", "cpu": 2},
}

# 燈號門檻（全部相對量，跨設備免手調）。主訊號＝PSI memory；swap 看「相對監控基線的增量／增速」，
# 舊頁殘留（基線）不算壓力；swap 近乎用盡（swap_free_pct）恆為紅燈；無 PSI 的平台才退回絕對 swap_pct。
# 261122 補：顯存剩餘＝max(vram_free_min, vram_free_pct×總量)；磁碟剩餘％（狀態目錄與 $HOME 分割區取最小）；
# load1 相對 CPU 數（黃 0.35×／紅 0.7×；261123 由 1.5×／3× 收緊：32 核機 load 11–12 即拖垮 Windows 桌面，舊門檻要 load 48 才黃、96 才紅＝永不觸發）；load_ratio 口徑＝實際忙碌核數（cpu_busy，缺才退回 load1）；red.frag_kb＝Normal 區 order≥4 空閒量低於此值只觸發頁快取釋放、不亮燈（261123 i241：碎片紅燈與實際配置失敗零重疊）；wsl_err＝近 wsl_err_window_min 分鐘 dmesg 錯誤筆數（resgate_health）；WSL 主機查詢連續逾時 host_timeouts 次＝WSL／主機將失聯 → 紅。
THRESHOLDS = {
    "yellow": {"avail_pct": 20, "psi_some": 10, "host_pct": 15,
               "swap_delta_pct": 15, "swap_rate_pct_min": 5, "swap_pct": 25,
               "vram_free_pct": 12, "vram_free_min": "2G", "disk_pct": 10, "load_ratio": 0.35,
               "wsl_err": 1, "gpu_margin": 5, "gpu_temp": 83, "surge": 0.6},
    "red":    {"avail_pct": 8, "psi_full": 5, "host_pct": 8,
               "swap_delta_pct": 35, "swap_free_pct": 10, "swap_pct": 50,
               "vram_free_pct": 6, "vram_free_min": "1G", "disk_pct": 3, "host_timeouts": 3, "load_ratio": 0.7,
               "frag_kb": 256, "wsl_err": 10, "gpu_margin": 0, "gpu_temp": 88, "gpu_brake": True},
}
# gpu_margin＝離最高工作溫度的度數（tlimit，驅動有給才用），沒有才看 gpu_temp；gpu_brake＝顯卡回報硬體過熱或外部供電煞車；
# surge＝相鄰兩筆取樣間 CPU 忙碌比例與 GPU 功耗比例的合計增幅，黃燈維持 surge_hold 秒，讓重活錯開起跑。
# preempt_after／unpreempt_after／preempt_retry＝等滿幾秒可要求讓位／解凍前須連續成立幾秒／白讓一次後的延後（逐次加倍）。
# boot_light_only／boot_single＝不正常關機後只放輕工作的秒數／之後同時只放一件重活的秒數（resgate_boot）。
# kill_after_*＝紅燈持續秒數後終止最低優先 run 工作（261122 推翻「watch 不殺行程」）；kill_grace＝SIGTERM→SIGKILL 間隔；
# comfy_url＝ComfyUI 常駐 server（顯存紅且佇列空 → POST /free）；evict_gap＝頁快取釋放最短間隔；host_timeout＝主機查詢逾時秒數。
WATCH_DEFAULTS = {"interval": 5, "host_interval": 30, "resume_after": 60, "freeze_gap": 15,
                  "autostart": True, "idle_exit": 600,
                  "kill_after_vram": 30, "kill_after_mem": 60, "kill_grace": 10, "kill_gap": 30,
                  "comfy_url": "http://127.0.0.1:8300", "comfy_free_gap": 30, "evict_gap": 120, "host_timeout": 8,
                  "wsl_err_window_min": 10, "surge_hold": 30, "windows_interval": 60, "red_notice_after": 60,
                  "boot_light_only": 600, "boot_single": 3600,
                  "preempt_after": 60, "unpreempt_after": 120, "preempt_retry": 600,
                  "power_window": 7200, "power_gap": 30, "power_wait_max": 1800}


# ───────────────────────── 小工具 ─────────────────────────
def parse_size(v):
    """'6G'／'512M'／'1.5g'／int bytes／'all' → int bytes｜'all'｜None。"""
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v).strip().lower()
    if s == "all":
        return "all"
    mult = {"k": KiB, "m": MiB, "g": GiB, "t": 1 << 40}
    s = s.rstrip("ib").rstrip("b") if s.endswith(("ib", "b")) and s[:-1] else s
    if s and s[-1] in mult:
        return int(float(s[:-1]) * mult[s[-1]])
    return int(float(s))


def fmt_size(n):
    if n is None:
        return "?"
    if n == "all":
        return "all"
    return f"{n / GiB:.1f}G" if abs(n) >= GiB else f"{n / MiB:.0f}M"


def _now():
    return time.time()


def _user_home():
    return Path(os.path.expanduser("~"))


def config_path():
    return Path(os.environ.get("RESGATE_CONFIG") or _aic_cfg("resgate.yaml", _user_home() / ".ai-core"))


def state_dir():
    return Path(os.environ.get("RESGATE_STATE_DIR") or _user_home() / ".cache" / "fos-resgate")


def alerts_path():
    """警報通知檔（凍結／終止／釋放每次一筆；status 顯示最近幾筆）。"""
    return state_dir() / "alerts.ndjson"


def log_dir():
    if os.environ.get("RESGATE_LOG_DIR"):
        return Path(os.environ["RESGATE_LOG_DIR"])
    aic = _user_home() / ".ai-core"
    return PP.self_path(aic, "resgate") if aic.is_dir() else state_dir() / "log"


def load_config(path=None):
    """→ (cfg dict, 錯誤原因|None)。不存在＝空設定；讀不懂＝空設定＋原因（呼叫端會降 safe）。"""
    p = Path(path) if path else config_path()
    if not p.is_file():
        return {}, None
    try:
        text = p.read_text(encoding="utf-8")
        try:
            import yaml
            data = yaml.safe_load(text)
        except ImportError:
            data = json.loads(text)
        return (data if isinstance(data, dict) else {}), None
    except Exception as e:  # noqa: BLE001
        return {}, f"config-unreadable:{type(e).__name__}"


# ───────────────────────── 主機環境抽象（測試注入點） ─────────────────────────
class HostEnv:
    """真實主機。測試以同介面的假物件注入不同硬體設定檔。"""

    def __init__(self):
        self.system = platform.system()
        self.os_name = os.name
        self.environ = os.environ

    def read(self, path):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            return None

    def run(self, argv, timeout=3):
        """→ (rc, stdout)；找不到／逾時 → (None, '')。逾時另記 self.last_timed_out（WSL 主機失聯偵測用）。"""
        self.last_timed_out = False
        try:
            r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
            return r.returncode, r.stdout
        except subprocess.TimeoutExpired:
            self.last_timed_out = True
            return None, ""
        except (OSError, subprocess.SubprocessError):
            return None, ""

    def kernel_clock(self):
        """與 dmesg 時間戳同源的秒數（CLOCK_MONOTONIC_RAW，不受校時調速）｜None（平台無此時鐘）。"""
        try:
            return time.clock_gettime(time.CLOCK_MONOTONIC_RAW)
        except (AttributeError, OSError):
            return None

    def disk_usage(self, path):
        """→ (total, free) bytes｜None。"""
        try:
            u = shutil.disk_usage(path)
            return u.total, u.free
        except OSError:
            return None

    def which(self, name):
        return shutil.which(name)

    def exists(self, path):
        return os.path.exists(path)

    def cpu_affinity(self):
        """全機可用核（PID 1 的 affinity，容器 cpuset 會反映在此）；讀不到才退回本行程。
        261123：原讀本行程 → 限核的重活（taskset／_cap_affinity）內呼叫 resgate 時把全機預算寫成 4、6 核，佇列以 cpu 不足互擋。"""
        for pid in (1, 0):
            try:
                return len(os.sched_getaffinity(pid))
            except (AttributeError, OSError):
                continue
        return None

    def cpu_count(self):
        return os.cpu_count()

    def win_memstatus(self):
        """Windows 原生：GlobalMemoryStatusEx → (total, avail)。"""
        try:
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return int(m.ullTotalPhys), int(m.ullAvailPhys)
        except Exception:  # noqa: BLE001
            pass
        return None
