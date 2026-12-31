#!/usr/bin/env python3
"""夜間分批備份上傳（rclone copy → Google Drive）。Python 3 標準庫，Linux／Windows 通用。

子指令：status | plan | run | add | add-archive | reset ID | ssd-before-read | ssd-before-unplug | install-tasks
鐵律：只准 rclone copy／copyto；move／sync／delete／purge 寫死禁止（見 FORBIDDEN_SUBCMDS）。
解包批（ArchiveStage）：來源在虛擬碟／壓縮檔裡（例：WSL ext4.vhdx）→ add-archive 依清單切成每包 ≤ 上限，
夜裡逐包 7zz 唯讀解到記憶體碟（權限 700）→ 上傳 → 逐檔核對 → 刪暫存；7zz 只准 l／x（不改原檔）。
上傳前檢查（ConflictPrecheck）：每批先看雲端目的地；已存在且不是本批自己傳過的 → 逐檔比對
（check／cryptcheck，唯讀），有同名不同內容（Eagle 素材庫、Git repo 只要不完全相同）→ 整批改傳到
旁邊的「{名}@{設備}-{日期}」，不混進既有內容；所有批再帶保險：被覆蓋的舊檔先進 _舊版留存（加密批改名留原處）。
不寫密碼、不裝 crontab／排程、不自動提權。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nu_lock import Lock, proc_start, tools_running  # noqa: E402,F401
from nu_common import ForbiddenCommand, atomic_write, new_batch  # noqa: E402,F401
from archive_stage import (SEVENZIP_OK, SEVENZIP_SUBCMDS, add_archive_batches, parse_7z_list,  # noqa: E402,F401
                           parse_size, plan_packs, run_7z, stage_clean, stage_dir, stage_extract,
                           stage_meta_dir)
from pack_tar import plain_block_msg, room_reason, set_pack, stage_prepare, walk_entries  # noqa: E402
from queue_store import load_queue, save_queue  # noqa: E402
from nu_window import (STALL_WINDOWS, _hm, cur_window_end, next_window_start, read_attention,  # noqa: E402,F401
                       stall_reasons, window_end, window_for, write_attention)

ALLOWED_SUBCMDS = frozenset({"copy", "copyto"})
READONLY_SUBCMDS = frozenset({"lsf", "check", "cryptcheck"})   # 上傳前檢查專用，只讀
FORBIDDEN_SUBCMDS = frozenset({"move", "moveto", "sync", "bisync", "delete", "deletefile",
                               "purge", "cleanup", "rmdir", "rmdirs", "dedupe"})
STATUSES = ("pending", "running", "done", "failed")
LIMIT_PATTERNS = ("upload limit", "uploadlimit", "ratelimitexceeded", "quotaexceeded",
                  "daily limit", "user rate limit")
EXIT_FATAL = 7          # rclone「fatal error」：搭配 --drive-stop-on-upload-limit 即每日上限
EXIT_MAX_DURATION = 10  # rclone「transfer limit reached」：到時間截止
MAX_FAILS = 3           # 連續失敗達此數標 failed（需人工 reset）
EXIT_NO_PROGRESS = 6    # --until-done 連續 N 輪沒進度而停（同時寫 ATTENTION 檔）
SLEEP_CHUNK_S = 300     # --until-done 等下個時段時每次最多睡幾秒（再醒來重算時刻）
DEFAULTS = {
    "window": {"start": "22:00", "end": "07:00"},
    "min_remaining_min": 30,
    "stop_before_end_min": 10,   # --max-duration 到 end 前 10 分（06:50）
    "rclone": "rclone",
    "remote": "gdo",
    "bwlimit": "40M",
    "transfers": 4,
    "weekend_window": None,          # 可選：週六日用的時段（例 {"start":"00:00","end":"23:59"}）；不給就沿用 window
    "max_idle_rounds": 5,            # --until-done：連續幾輪沒進度就停
    "attention_path": None,          # 需人工的停滯告警檔；預設與 config 同目錄的 ATTENTION.txt
    "status_upload": False,
    "status_dest_folder_id": None,   # 設定檔指定（狀態檔上傳的雲端資料夾）
    "status_dest_path": "_Inbox/上傳紀錄",
    "sevenzip": "7zz",
    "stage_root": "/dev/shm/night-stage",   # 解包暫存（記憶體碟）；目錄名必須是 night-stage
    "stage_min_free_mb": 2048,              # 解包前：記憶體可用量至少＝包大小＋此值
}


# ---------------------------------------------------------------- config / queue
def default_config_path() -> Path:
    env = os.environ.get("NIGHT_UPLOAD_CONFIG")
    return Path(env) if env else Path.home() / ".night-upload" / "config.json"


def load_config(path: Path) -> dict:
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {**DEFAULTS, **cfg}
    out["window"] = {**DEFAULTS["window"], **cfg.get("window", {})}
    if cfg.get("weekend_window"):
        out["weekend_window"] = {**out["window"], **cfg["weekend_window"]}
    base = Path(path).parent
    for k, name in (("queue_path", "queue.json"), ("log_path", "night-upload.log"),
                    ("lock_path", "night-upload.lock"), ("attention_path", "ATTENTION.txt")):
        out[k] = str(Path(out.get(k) or base / name).expanduser())
    return out


# ---------------------------------------------------------------- device
def detect_device(devices: list, hostname: str, os_name: str) -> dict | None:
    """依 hostname（不分大小寫）＋ OS（linux／windows）比對 devices 表。"""
    h = (hostname or "").strip().lower()
    for d in devices:
        if d.get("hostname", "").strip().lower() == h and \
                d.get("os", os_name).lower() == os_name.lower():
            return d
    return None


def current_os() -> str:
    return "windows" if os.name == "nt" else "linux"


def list_disks_windows() -> list:
    cmd = ["powershell", "-NoProfile", "-Command",
           "Get-Disk | Select-Object Number,FriendlyName,Size,IsOffline,IsReadOnly,BusType"
           " | ConvertTo-Json"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    return parse_disks_json(r.stdout)


def parse_disks_json(text: str) -> list:
    text = (text or "").strip()
    if not text:
        return []
    data = json.loads(text)
    return data if isinstance(data, list) else [data]


def find_ssd(disks: list, ssd_cfg: dict) -> dict | None:
    """以卷標（FriendlyName 子字串）或大小（GiB，容差 2%）找 SSD 外接盒磁碟。"""
    label = (ssd_cfg.get("label") or "").lower()
    size_gb = ssd_cfg.get("size_gb")
    for d in disks:
        if label and label in str(d.get("FriendlyName", "")).lower():
            return d
        if size_gb:
            gib = float(d.get("Size") or 0) / 2 ** 30
            if abs(gib - float(size_gb)) <= float(size_gb) * 0.02:
                return d
    return None


def device_state(cfg: dict, hostname=None, os_name=None, disks=None) -> dict:
    hostname = hostname or socket.gethostname()
    os_name = os_name or current_os()
    dev = detect_device(cfg.get("devices", []), hostname, os_name)
    st = {"hostname": hostname, "os": os_name, "device": dev["name"] if dev else None,
          "ssd_online": None, "ssd_disk": None}
    if dev and dev.get("ssd") and os_name == "windows":
        if disks is None:
            try:
                disks = list_disks_windows()
            except Exception:
                disks = []
        d = find_ssd(disks, dev["ssd"])
        st["ssd_online"] = d is not None
        st["ssd_disk"] = d
    return st


def needs_ssd(cfg: dict, src: str, hostname=None, os_name=None) -> bool:
    """來源是否在外接 SSD：本機設備表有 `ssd` 的 Windows 機，來源磁碟代號＝`ssd.drive`；
    沒設 `ssd.drive` 就把系統碟以外的代號都當外接碟（寧可離線時跳過，不對不在的碟開傳）。"""
    os_name = os_name or current_os()
    dev = detect_device(cfg.get("devices", []), hostname or socket.gethostname(), os_name)
    m = re.match(r"\s*([A-Za-z]):", str(src))
    if not (dev and dev.get("ssd") and os_name == "windows" and m):
        return False
    drive = str(dev["ssd"].get("drive") or "").strip()[:1]
    if drive:
        return m.group(1).lower() == drive.lower()
    return m.group(1).lower() != (os.environ.get("SystemDrive") or "C:")[:1].lower()


# ---------------------------------------------------------------- time window
# ---------------------------------------------------------------- rclone
def run_rclone(cfg: dict, sub: str, args: list, env=None, timeout=None):
    """唯一的 rclone 出口。只放行 copy／copyto。"""
    s = sub.strip().lower()
    if s in FORBIDDEN_SUBCMDS or s not in ALLOWED_SUBCMDS:
        raise ForbiddenCommand(f"rclone {sub} 禁止：只准 {sorted(ALLOWED_SUBCMDS)}")
    exe = shutil.which(cfg.get("rclone", "rclone")) or cfg.get("rclone", "rclone")
    return subprocess.run([exe, s, *args], capture_output=True, text=True,
                          errors="replace", env=env, timeout=timeout)


def run_rclone_ro(cfg: dict, sub: str, args: list, env=None, timeout=None):
    """上傳前檢查的唯讀出口。只放行 lsf／check／cryptcheck。"""
    s = sub.strip().lower()
    if s in FORBIDDEN_SUBCMDS or s not in READONLY_SUBCMDS:
        raise ForbiddenCommand(f"rclone {sub} 禁止：唯讀出口只准 {sorted(READONLY_SUBCMDS)}")
    exe = shutil.which(cfg.get("rclone", "rclone")) or cfg.get("rclone", "rclone")
    return subprocess.run([exe, s, *args], capture_output=True, text=True,
                          errors="replace", env=env, timeout=timeout)


def dest_spec(cfg: dict, b: dict) -> str:
    remote = cfg["remote"]
    base = f"{remote},root_folder_id={b['dest_folder_id']}:{b['dest_path']}"
    if b.get("crypt"):
        return f":crypt,remote='{base}':"
    return base


def recycle_tag(device: str, now: dt.datetime) -> str:
    return f"覆蓋-{device or 'unknown'}-{now:%y%m%d}"


def recycle_args(cfg: dict, b: dict, device: str, now: dt.datetime) -> list:
    """保險：被覆蓋的舊檔不消失。明文批→同一領域根的 _舊版留存/{tag}/{批}；
    加密批（rclone 限 backup-dir 須同一 crypt 根）→ 原處改名加 .{tag}。"""
    tag = recycle_tag(device, now)
    if b.get("crypt"):
        return ["--suffix", f".{tag}", "--suffix-keep-extension"]
    return ["--backup-dir",
            f"{cfg['remote']},root_folder_id={b['dest_folder_id']}:_舊版留存/{tag}/{b['id']}"]


def build_args(cfg: dict, b: dict, max_seconds: int, log_file: str,
               device: str = None, now: dt.datetime = None) -> list:
    a = [b["src"], dest_spec(cfg, b),
         "--bwlimit", str(cfg["bwlimit"]), "--transfers", str(cfg["transfers"]),
         "--checkers", "8", "--drive-stop-on-upload-limit", "--drive-chunk-size", "64M",
         "--retries", "5", "--low-level-retries", "20",
         "--max-duration", f"{max_seconds}s", "--cutoff-mode", "soft",
         "--log-file", log_file, "-v"]
    for ex in b.get("excludes", []):
        a += ["--exclude", ex]
    a += recycle_args(cfg, b, device, now or dt.datetime.now())
    return a


# ---------------------------------------------------------------- conflict precheck
def src_kind(src: str) -> str:
    """eagle＝Eagle 素材庫（整包，有自己的索引）；repo＝Git repo；general＝一般目錄。"""
    p = Path(src)
    if p.name.lower().endswith(".library") or ((p / "metadata.json").is_file() and (p / "images").is_dir()):
        return "eagle"
    if (p / ".git").exists():
        return "repo"
    return "general"


def dest_exists(cfg: dict, b: dict, env=None) -> bool | None:
    """True 已存在；False 不存在；None 查不到（網路／授權錯）。"""
    r = run_rclone_ro(cfg, "lsf", [dest_spec(cfg, b), "--max-depth", "1"], env=env, timeout=600)
    if r.returncode == 0:
        return True
    if r.returncode == 3 or "directory not found" in (r.stderr or "").lower():
        return False
    return None


def crypt_pass_ok(cfg: dict, b: dict, env=None) -> bool | None:
    """加密批密碼核對（只讀，PassGuard）：目的地已有檔，用目前密碼一個名稱都解不開＝密碼和上次不同。
    True 相符或目的地還沒檔；False 不符（照傳會用新密碼再傳一整份，且兩份要兩組密碼才解得開）；None 查不到。"""
    plain = f"{cfg['remote']},root_folder_id={b['dest_folder_id']}:{b['dest_path']}"
    raw = run_rclone_ro(cfg, "lsf", [plain, "--max-depth", "1", "-q"], env=env, timeout=600)
    if raw.returncode == 3 or "directory not found" in (raw.stderr or "").lower():
        return True
    if raw.returncode != 0:
        return None
    if not (raw.stdout or "").strip():
        return True
    dec = run_rclone_ro(cfg, "lsf", [dest_spec(cfg, b), "--max-depth", "1", "-q"], env=env, timeout=600)
    if dec.returncode != 0:
        return None
    return bool((dec.stdout or "").strip())


def parse_combined(text: str) -> dict:
    c = {"=": 0, "*": 0, "+": 0, "-": 0, "!": 0}
    for line in text.splitlines():
        if len(line) > 2 and line[1] == " " and line[0] in c:
            c[line[0]] += 1
    return c


def precheck(cfg: dict, b: dict, log_dir: Path, env=None, timeout=None) -> tuple:
    """回傳 (verdict, info)：new｜own｜ok｜conflict｜error。只讀，不改雲端。"""
    ex = dest_exists(cfg, b, env)
    if ex is None:
        return "error", {"msg": "查不到目的地（網路或授權）"}
    if not ex:
        return "new", {}
    if b.get("dest_owned") or b.get("last_run"):   # 本批自己傳過＝續傳
        return "own", {}
    kind = src_kind(b["src"])
    listf = Path(log_dir) / f"{b['id']}.precheck.txt"
    args = [b["src"], dest_spec(cfg, b), "--one-way", "--combined", str(listf)]
    for e in b.get("excludes", []):
        args += ["--exclude", e]
    r = run_rclone_ro(cfg, "cryptcheck" if b.get("crypt") else "check", args, env=env, timeout=timeout)
    text = listf.read_text(encoding="utf-8", errors="replace") if listf.exists() else (r.stdout or "")
    c = parse_combined(text)
    if r.returncode not in (0, 1) and not any(c.values()):
        return "error", {"msg": f"比對失敗 exit {r.returncode}", "kind": kind}
    info = {"kind": kind, "differ": c["*"], "unreadable": c["!"], "missing": c["+"],
            "same": c["="], "list": str(listf)}
    bad = c["*"] + c["!"]
    if kind in ("eagle", "repo"):
        bad += c["+"]          # 整包類：不完全相同就不混
    return ("conflict" if bad else "ok"), info


def divert(cfg: dict, b: dict, device: str, now: dt.datetime, env=None) -> str | None:
    """撞到就改傳旁邊的 {名}@{設備}-{日期}（已存在再加 -2…-9）。回傳新路徑；全被占則 None。"""
    base = b.get("orig_dest_path") or b["dest_path"]
    stem = f"{base}@{device or 'unknown'}-{now:%y%m%d}"
    for i in range(1, 10):
        cand = stem if i == 1 else f"{stem}-{i}"
        if dest_exists(cfg, {**b, "dest_path": cand}, env) is False:
            b["orig_dest_path"], b["dest_path"] = base, cand
            return cand
    return None


# ---------------------------------------------------------------- verify after upload
def verify_upload(cfg: dict, b: dict, log_dir: Path, env=None, timeout=None) -> dict:
    """傳完逐檔核對（只讀）：明文 check、加密 cryptcheck，--one-way 只看本包的檔。"""
    listf = Path(log_dir) / f"{b['id']}.verify.txt"
    args = [b["src"], dest_spec(cfg, b), "--one-way", "--combined", str(listf)]
    for e in b.get("excludes", []):
        args += ["--exclude", e]
    r = run_rclone_ro(cfg, "cryptcheck" if b.get("crypt") else "check", args, env=env, timeout=timeout)
    text = listf.read_text(encoding="utf-8", errors="replace") if listf.exists() else ""
    c = parse_combined(text)
    bad = c["*"] + c["!"] + c["+"]
    ok = r.returncode == 0 and bad == 0
    return {"ok": ok, "exit": r.returncode, "same": c["="], "differ": c["*"], "missing": c["+"],
            "unreadable": c["!"], "list": str(listf)}


def is_limit(exit_code: int, text: str) -> bool:
    low = (text or "").lower()
    return exit_code == EXIT_FATAL or any(p in low for p in LIMIT_PATTERNS)


def tail(path: str, n=4000) -> str:
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - n))
            return f.read().decode("utf-8", "replace")
    except OSError:
        return ""


def parse_bytes(text: str) -> int:
    """取最後一行「Transferred: 1.2 GiB / …」的量；只有數字的「Transferred: 5 / 5」是檔數，不算。"""
    m = list(re.finditer(r"Transferred:\s+([\d.]+)\s*([KMGT]?i?)B(?:ytes?)?\s*/", text))
    if not m:
        return 0
    v, u = float(m[-1].group(1)), m[-1].group(2).upper().rstrip("I")
    return int(v * {"": 1, "K": 2 ** 10, "M": 2 ** 20, "G": 2 ** 30, "T": 2 ** 40}[u])


# ---------------------------------------------------------------- logging / status
def log_line(cfg: dict, rec: dict) -> None:
    p = Path(cfg["log_path"])
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def push_status(cfg: dict, device: str, q: dict) -> None:
    if not cfg.get("status_upload") or not device:
        return
    summary = {"device": device, "updated": dt.datetime.now().isoformat(timespec="seconds"),
               "batches": [{k: b.get(k) for k in ("id", "status", "last_run", "bytes", "note",
                                                   "dest_path", "conflict") if k in b or k != "conflict"}
                           for b in q["batches"]]}
    f = Path(cfg["log_path"]).parent / f"status-{device}.json"
    atomic_write(f, json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    if not cfg.get("status_dest_folder_id"):
        return
    dest = f"{cfg['remote']},root_folder_id={cfg['status_dest_folder_id']}:" \
           f"{cfg['status_dest_path']}/status-{device}.json"
    try:
        run_rclone(cfg, "copyto", [str(f), dest], timeout=300)
    except Exception as e:  # 狀態回傳失敗不影響主流程
        log_line(cfg, {"event": "status-upload-failed", "err": str(e)})


# ---------------------------------------------------------------- planning
def batch_skip_reason(cfg, b, attempted, ssd_online=None):
    if b["status"] != "pending":
        return f"status={b['status']}"
    if b["id"] in attempted:
        return "本晚已試過"
    if b.get("needs_ssd") and ssd_online is False:
        return "SSD 不在線"
    if b.get("crypt") and not os.environ.get("RCLONE_CRYPT_PASSWORD"):
        return "needs-password"
    return None


def ordered_batches(q) -> list:
    """執行順序：有密碼時加密批優先（最慢、最怕等不到），其餘維持佇列順序（穩定排序）。"""
    bs = list(q["batches"])
    if os.environ.get("RCLONE_CRYPT_PASSWORD"):
        bs.sort(key=lambda b: 0 if b.get("crypt") else 1)
    return bs


def next_batch(cfg, q, attempted, ssd_online=None):
    for b in ordered_batches(q):
        if batch_skip_reason(cfg, b, attempted, ssd_online) is None:
            return b
    return None


# ---------------------------------------------------------------- run
def _fail(b: dict, note: str) -> None:
    b["fails"] = b.get("fails", 0) + 1
    b["status"] = "failed" if b["fails"] >= MAX_FAILS else "pending"
    b["note"] = note


def _stage_step(cfg, q, b, now, stop_s, out) -> bool:
    """解包批：記憶體夠才解；解不出就記失敗。回傳 True＝可以往下傳。"""
    why = room_reason(cfg, b)
    if why:
        b["note"] = why
        out(f"{b['id']}：{why}，本晚跳過")
        return False
    out(f"[{now:%H:%M:%S}] 解包 {b['id']}（{b['stage']['files']} 檔，"
        f"{b['stage']['bytes'] / 2 ** 30:.1f}GB）到記憶體碟")
    try:
        sx = stage_prepare(cfg, b, timeout=max(stop_s, 60))
    except ForbiddenCommand:
        raise
    except Exception as e:
        sx = {"ok": False, "exit": -1, "files": 0, "missing": 0, "msg": str(e)}
    b["stage_result"] = {k: sx.get(k, 0) for k in ("exit", "files", "missing", "symlinks", "packed", "loose")}
    if not sx["ok"]:
        _fail(b, f"stage-error exit {sx['exit']}：{sx['msg']}")
        out(f"{b['id']}：解包失敗（{b['note']}）")
        return False
    if sx["missing"]:
        out(f"{b['id']}：{sx['missing']} 檔讀不出或大小不符，清單在 stage/{b['id']}.unreadable.txt")
    if sx.get("symlinks"):
        out(f"{b['id']}：{sx['symlinks']} 個捷徑不會上傳，清單在 stage/{b['id']}.symlinks.txt")
    return True


def _precheck_step(cfg, q, b, device, now, log_dir, stop_s, out) -> bool:
    """上傳前檢查（ConflictPrecheck）。回傳 True＝可以傳（可能已改道）。"""
    if b.get("crypt"):
        try:
            pw = crypt_pass_ok(cfg, b, env=os.environ.copy())
        except ForbiddenCommand:
            raise
        except Exception:
            pw = None
        if pw is False:
            b["note"] = "wrong-password"
            out(f"{b['id']}：這組密碼解不開雲端已傳的檔＝和上次不同，不傳（避免多傳一整份）；請用上次那組重開")
            log_line(cfg, {"ts": dt.datetime.now().isoformat(timespec="seconds"), "device": device,
                           "batch": b["id"], "event": "wrong-password"})
            write_attention(cfg, stall_reasons(cfg, q), now)
            return False
        if pw is None:
            b["note"] = "precheck-error：查不到加密目的地，無法核對密碼"
            out(f"{b['id']}：查不到加密目的地，無法核對密碼，本晚跳過")
            return False
    if not cfg.get("precheck", True):
        return True
    try:
        verdict, pinfo = precheck(cfg, b, log_dir, env=os.environ.copy(), timeout=max(stop_s, 60))
    except ForbiddenCommand:
        raise
    except Exception as e:
        verdict, pinfo = "error", {"msg": str(e)}
    if verdict == "error":
        b["note"] = f"precheck-error：{pinfo.get('msg')}"
        out(f"{b['id']}：上傳前檢查失敗（{pinfo.get('msg')}），本晚跳過")
        return False
    if verdict != "conflict":
        return True
    newp = divert(cfg, b, device, now, env=os.environ.copy())
    b["conflict"] = {**pinfo, "orig": b.get("orig_dest_path"), "diverted_to": newp,
                     "at": now.isoformat(timespec="seconds")}
    out(f"{b['id']}：目的地已有不同內容（{pinfo.get('kind')}，不同 {pinfo.get('differ')}、"
        f"缺 {pinfo.get('missing')}）→ " + (f"改傳到 {newp}" if newp else "旁路名稱全被占，這批跳過"))
    log_line(cfg, {"ts": dt.datetime.now().isoformat(timespec="seconds"), "device": device,
                   "batch": b["id"], "event": "conflict", **b["conflict"]})
    if not newp:
        b["note"] = "conflict-no-slot"
        return False
    return True


def _copy_step(cfg, b, device, now, log_dir, stop_s) -> tuple:
    logf = str(log_dir / f"{b['id']}.log")
    try:
        r = run_rclone(cfg, "copy", build_args(cfg, b, stop_s, logf, device, now), env=os.environ.copy())
        return r.returncode, (r.stderr or "") + tail(logf)
    except ForbiddenCommand:
        raise
    except Exception as e:
        return -1, str(e)


def _verify_step(cfg, b, log_dir, stop_s) -> dict | None:
    if not (b.get("stage") or b.get("verify")):
        return None
    try:
        vr = verify_upload(cfg, b, log_dir, env=os.environ.copy(), timeout=max(stop_s, 600))
    except ForbiddenCommand:
        raise
    except Exception as e:
        vr = {"ok": False, "exit": -1, "msg": str(e)}
    b["verify_result"] = {k: v for k, v in vr.items() if k != "list"}
    return vr


def _settle(b: dict, code: int, limit: bool, vr: dict | None) -> None:
    """依 rclone 結束碼＋傳後核對定 status／note。"""
    if code == 0 and vr is not None and not vr["ok"]:
        _fail(b, f"verify-fail（不同 {vr.get('differ')}、缺 {vr.get('missing')}、"
                 f"讀不出 {vr.get('unreadable')}，exit {vr.get('exit')}）")
    elif code == 0:
        b["status"], b["fails"] = "done", 0
        notes = ["diverted"] if b.get("conflict") else []
        if (b.get("stage_result") or {}).get("missing"):
            notes.append(f"unreadable {b['stage_result']['missing']}")
        if (b.get("stage_result") or {}).get("symlinks"):
            notes.append(f"symlinks-skipped {b['stage_result']['symlinks']}")
        b["note"] = "；".join(notes)
    elif code == EXIT_MAX_DURATION:
        b["note"] = "time-cutoff"
        b["status"] = "failed" if b.get("fails", 0) >= MAX_FAILS else "pending"
    else:
        _fail(b, "upload-limit" if limit else f"exit {code}")
    b["last_exit"] = code


def run_one(cfg, q, b, device, now, end, log_dir, out) -> bool:
    """跑一批（解包→檢查→copy→核對→清暫存）。回傳 True＝碰到每日上限，當晚停。"""
    stop_s = int((end - now).total_seconds() - cfg["stop_before_end_min"] * 60)
    try:
        if b.get("stage") and not _stage_step(cfg, q, b, now, stop_s, out):
            return False
        if not _precheck_step(cfg, q, b, device, now, log_dir, stop_s, out):
            return False
        b["dest_owned"] = True
        b["status"], b["last_run"] = "running", now.isoformat(timespec="seconds")
        save_queue(cfg["queue_path"], q, {b["id"]})
        out(f"[{now:%H:%M:%S}] 開始 {b['id']}：{b['src']}")
        code, err = _copy_step(cfg, b, device, now, log_dir, stop_s)
        b["bytes"] = parse_bytes(err) or b.get("bytes", 0)
        limit = code != 0 and is_limit(code, err)
        _settle(b, code, limit, _verify_step(cfg, b, log_dir, stop_s) if code == 0 else None)
        save_queue(cfg["queue_path"], q, {b["id"]})
        log_line(cfg, {"ts": dt.datetime.now().isoformat(timespec="seconds"), "device": device,
                       "batch": b["id"], "status": b["status"], "exit": code, "bytes": b["bytes"],
                       "note": b.get("note", "")})
        push_status(cfg, device, q)
        out(f"結束 {b['id']}：exit {code} → {b['status']}")
        return limit
    finally:
        save_queue(cfg["queue_path"], q, {b["id"]})
        if b.get("stage"):
            stage_clean(cfg, b)


def _recover(cfg, q) -> None:
    if any(b.get("stage") for b in q["batches"]):
        stage_clean(cfg)   # 持鎖＝上次殘留的解包暫存可清
    hit = [b for b in q["batches"] if b["status"] == "running"]   # 持鎖才能碰到的 running＝上次當機殘留
    for b in hit:
        b["status"] = "pending"
        b["note"] = "recovered-from-crash"
    save_queue(cfg["queue_path"], q, {b["id"] for b in hit})


def _loop_stop_reason(cfg, now, end) -> str | None:
    if end is None:
        return "夜間時段已結束"
    if (end - now).total_seconds() < cfg["min_remaining_min"] * 60:
        return f"離結束不到 {cfg['min_remaining_min']} 分鐘，不開新批"
    return None


def _run_window(cfg, q, info, now_fn, log_dir, out, attempted) -> dict:
    """跑完一個夜間時段。回傳 started（真的開過迴圈）、progressed（本時段有進度的批 id）、limit。"""
    res = {"started": False, "progressed": set(), "limit": False}
    while True:
        now = now_fn()
        end = cur_window_end(cfg, now)
        why = _loop_stop_reason(cfg, now, end)
        if why:
            out(why)
            break
        res["started"] = True
        save_queue(cfg["queue_path"], q, ())   # 先同步磁碟：本晚新加、重排、重設的批都算數
        nopw = [] if os.environ.get("RCLONE_CRYPT_PASSWORD") else \
            [b for b in q["batches"] if b["status"] == "pending" and b.get("crypt")]
        for b in nopw:   # needs-password 標記（不寫密碼）
            b["note"] = "needs-password"
        if nopw:
            save_queue(cfg["queue_path"], q, {b["id"] for b in nopw})
        b = next_batch(cfg, q, attempted, info.get("ssd_online"))
        if b is None:
            out("沒有可跑的批次")
            break
        attempted.add(b["id"])
        res["limit"] = run_one(cfg, q, b, info["device"], now, end, log_dir, out)
        if b["status"] == "done" or b.get("last_exit") == EXIT_MAX_DURATION:
            res["progressed"].add(b["id"])
        if res["limit"]:
            out("碰到每日上傳上限，當晚停止全部")
            break
    return res


def _close_window(cfg, q, res, attempted, now) -> None:
    """時段結束記帳：沒進度的待傳批 stalled_windows+1，有進度歸零；再重算告警檔。"""
    if res["started"]:
        touched = set()
        for b in q["batches"]:
            if b["status"] != "pending":
                continue
            n = 0 if b["id"] in res["progressed"] else b.get("stalled_windows", 0) + 1
            if n != b.get("stalled_windows", 0):
                b["stalled_windows"] = n
                touched.add(b["id"])
        save_queue(cfg["queue_path"], q, touched)
    write_attention(cfg, stall_reasons(cfg, q), now)


def _sleep_until_next_window(cfg, now_fn, sleep_fn, out) -> None:
    nxt = next_window_start(cfg, now_fn())
    out(f"等到下一個時段 {nxt:%m-%d %H:%M}（密碼只留在本行程記憶體）")
    while True:
        left = (nxt - now_fn()).total_seconds()
        if left <= 0:
            return
        sleep_fn(min(left, SLEEP_CHUNK_S))


def run_night(cfg: dict, now_fn=dt.datetime.now, device_info=None, out=print,
              until_done=False, sleep_fn=time.sleep, max_idle=None) -> int:
    """回傳碼：0 正常結束；3 時段外；4 已有實例；5 設備未識別；6 --until-done 連續沒進度而停。
    until_done：時段外不退出，睡到下個時段再續，直到沒有可跑批次；密碼只在本行程環境變數。"""
    info = device_info or device_state(cfg)
    if not info["device"]:
        out(f"設備未識別（hostname={info['hostname']}, os={info['os']}）：請檢查 config 的 devices")
        return 5
    if not until_done and cur_window_end(cfg, now_fn()) is None:
        w = window_for(cfg, now_fn())
        out(f"現在不在夜間時段 {w['start']}–{w['end']}，不執行")
        return 3
    lock = Lock(cfg["lock_path"])
    if not lock.acquire():
        out("已有另一個 night_upload 在跑（鎖檔存在），或上次被強制結束後 rclone／7z 還沒停，結束。"
            f"確定沒有上傳在跑卻仍出現這行 → 刪掉鎖檔再試：{lock.path}")
        if lock.residual:   # 正常的「另一個還在跑」不告警，只有殘留鎖要人工看
            write_attention(cfg, stall_reasons(cfg, load_queue(cfg["queue_path"])) + [
                f"上次上傳已中斷，但還有 rclone／7z 在跑，這次沒有上傳；確認後結束它，或刪掉鎖檔：{lock.path}"], now_fn())
        return 4
    old_term = None
    try:   # 被 kill（TERM）也要走 finally：清記憶體碟暫存、放鎖
        old_term = signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    except ValueError:   # 非主執行緒（測試）
        pass
    try:
        q = load_queue(cfg["queue_path"])
        _recover(cfg, q)
        log_dir = Path(cfg["log_path"]).parent / "rclone-logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        limit_idle = max_idle or cfg.get("max_idle_rounds", 5)
        idle = 0
        while True:
            if until_done and cur_window_end(cfg, now_fn()) is None:
                _sleep_until_next_window(cfg, now_fn, sleep_fn, out)
                continue
            attempted: set = set()
            res = _run_window(cfg, q, info, now_fn, log_dir, out, attempted)
            _close_window(cfg, q, res, attempted, now_fn())
            if not until_done:
                return 0
            if next_batch(cfg, q, set(), info.get("ssd_online")) is None:
                out("佇列已沒有可跑的批次，結束")
                return 0
            if attempted:
                idle = 0 if res["progressed"] else idle + 1
            if idle >= limit_idle:
                reasons = stall_reasons(cfg, q) + [f"--until-done 連續 {idle} 輪沒進度而停"]
                write_attention(cfg, reasons, now_fn())
                out(f"連續 {idle} 輪沒進度，停止（見 {cfg['attention_path']}）")
                return EXIT_NO_PROGRESS
            _sleep_until_next_window(cfg, now_fn, sleep_fn, out)
    finally:
        if old_term is not None:
            signal.signal(signal.SIGTERM, old_term)
        lock.release()


# ---------------------------------------------------------------- ssd / tasks
def rclone_running() -> bool:
    return tools_running(("rclone",))


RO_YES = re.compile(r"read-only(?: state)?\s*:\s*yes|唯讀(?:狀態)?\s*[:：]\s*是", re.I)
RO_NO = re.compile(r"read-only(?: state)?\s*:\s*no|唯讀(?:狀態)?\s*[:：]\s*否", re.I)


def readonly_verified(text: str) -> bool:
    return bool(RO_YES.search(text)) and not RO_NO.search(text)


def read_text_any(path: Path) -> str:
    raw = Path(path).read_bytes()
    for enc in ("utf-16", "utf-8", "cp950", "cp1252"):
        try:
            t = raw.decode(enc)
            if enc != "utf-16" or raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
                return t
        except UnicodeError:
            continue
    return raw.decode("utf-8", "replace")


def disk_number(args, info) -> int | None:
    if args.disk is not None:
        return args.disk
    d = info.get("ssd_disk")
    return int(d["Number"]) if d else None


def cmd_ssd_before_read(args, cfg, out=print) -> int:
    if args.check:
        ok = readonly_verified(read_text_any(Path(args.check)))
        out("OK：已驗證唯讀（Read-only : Yes）。可以執行 online 腳本。" if ok else
            "FAIL：沒看到「Read-only : Yes／唯讀：是」。不要上線，拍照回報。")
        return 0 if ok else 1
    n = disk_number(args, device_state(cfg))
    if n is None:
        out("找不到 SSD 磁碟編號：請加 --disk N（先在 diskpart 用 list disk 確認）")
        return 2
    d = Path(args.out)
    d.mkdir(parents=True, exist_ok=True)
    lock = d / "ssd-lock-readonly.txt"
    online = d / "ssd-online.txt"
    lock.write_text(f"select disk {n}\nattributes disk set readonly\ndetail disk\n", encoding="ascii")
    online.write_text(f"select disk {n}\nonline disk\ndetail disk\n", encoding="ascii")
    py = f'python "{Path(__file__).resolve()}"'
    out(f"""SSD（disk {n}）上線前流程；SSD 必須先以「離線」狀態插上。
以下指令都在「系統管理員」命令提示字元執行（本腳本不自動提權）：
  1. mountvol /N                      （暫停自動掛載）
  2. diskpart /s "{lock}" > "{d / 'ssd-lock-out.txt'}"
  3. {py} --config "{args.config}" ssd-before-read --check "{d / 'ssd-lock-out.txt'}"
     → 必須印 OK（Read-only : Yes）才繼續；FAIL 就停。
  4. diskpart /s "{online}"
  5. mountvol /E                      （恢復自動掛載；SSD 已唯讀）
腳本：{lock}
      {online}""")
    return 0


def cmd_ssd_before_unplug(args, cfg, out=print) -> int:
    if rclone_running():
        out("拒絕：偵測到 rclone 還在跑（或無法確認）。先停掉（Ctrl+C，已傳完的檔不會壞）再下線。")
        return 1
    n = disk_number(args, device_state(cfg))
    if n is None:
        out("找不到 SSD 磁碟編號：請加 --disk N")
        return 2
    d = Path(args.out)
    d.mkdir(parents=True, exist_ok=True)
    off = d / "ssd-offline.txt"
    off.write_text(f"select disk {n}\noffline disk\n", encoding="ascii")
    out(f"""已確認沒有 rclone 在跑。以系統管理員命令提示字元執行：
  diskpart /s "{off}"
看到「已順利將選取的磁碟設為離線」才拔線。不要執行 attributes disk clear readonly。
之後休眠：shutdown /h（不要睡眠）。""")
    return 0


def task_xml(py: str, script: str, config: str, start="22:05") -> str:
    today = dt.date.today().isoformat()
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Night batch upload to Google Drive (rclone copy only)</Description></RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>{today}T{start}:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay>
    </CalendarTrigger>
  </Triggers>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>true</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>true</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT9H</ExecutionTimeLimit>
    <StartWhenAvailable>false</StartWhenAvailable>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{py}</Command>
      <Arguments>"{script}" --config "{config}" run</Arguments>
    </Exec>
  </Actions>
</Task>
"""


def cmd_install_tasks(args, cfg, out=print) -> int:
    script = str(Path(__file__).resolve())
    config = str(Path(args.config).resolve())
    cron = f'5 22 * * * {sys.executable} "{script}" --config "{config}" run >> "{Path(cfg["log_path"]).parent / "cron.out"}" 2>&1'
    out("Linux：自行執行 crontab -e 貼上這一行（腳本不自動改 crontab）：")
    out("  " + cron)
    d = Path(args.out)
    d.mkdir(parents=True, exist_ok=True)
    x = d / "night-upload-task.xml"
    x.write_text(task_xml(sys.executable, script, config), encoding="utf-16")
    out(f"Windows：已產生 {x}\n  系統管理員命令提示字元執行：schtasks /Create /TN NightUpload /XML \"{x}\"")
    return 0


# ---------------------------------------------------------------- simple commands
def cmd_status(cfg, out=print, as_json=False) -> int:
    info = device_state(cfg)
    q = load_queue(cfg["queue_path"])
    att = read_attention(cfg)
    if as_json:
        out(json.dumps({"device": info["device"], "ssd_online": info["ssd_online"],
                        "attention": att, "batches": q["batches"]}, ensure_ascii=False))
        return 0
    if att:
        out("!!! ATTENTION（需人工，必須推播給使用者）!!!")
        out(att)
        out("!" * 40)
    out(f"device={info['device']} hostname={info['hostname']} ssd_online={info['ssd_online']}")
    for b in q["batches"]:
        out(f"  {b['id']:<24} {b['status']:<8} crypt={int(b['crypt'])} last_run={b.get('last_run')} "
            f"bytes={b.get('bytes', 0)} {b.get('note', '')}")
    cnt = {s: sum(b["status"] == s for b in q["batches"]) for s in STATUSES}
    out("  合計 " + " ".join(f"{k}={v}" for k, v in cnt.items()))
    return 0


def cmd_plan(cfg, now_fn=dt.datetime.now, out=print) -> int:
    info = device_state(cfg)
    q = load_queue(cfg["queue_path"])
    now = now_fn()
    end = cur_window_end(cfg, now)
    out(f"device={info['device']}；" + (f"目前在夜間時段，結束 {end:%H:%M}" if end else "目前不在夜間時段（dry-run 仍列出）"))
    n = 0
    for b in ordered_batches(q):
        why = batch_skip_reason(cfg, b, set(), info.get("ssd_online"))
        if why:
            out(f"  跳過 {b['id']}：{why}")
        else:
            n += 1
            extra = f"（{'打包' if b['stage'].get('pack') else '解包'} {b['stage']['files']} 檔 {b['stage']['bytes'] / 2 ** 30:.1f}GB）" if b.get("stage") else ""
            out(f"  第 {n} 批 {b['id']}{extra}：{b['src']} → {dest_spec(cfg, b)}")
    out("（一次只跑一批，依序；實際能跑幾批看當晚剩餘時間）")
    return 0


def cmd_pack_tar(cfg, args, out=print) -> int:
    q = load_queue(cfg["queue_path"])
    hit = [b for b in q["batches"] if b["id"].startswith(args.id_prefix) and b.get("stage")
           and b["status"] == "pending" and not b.get("last_run") and not b["stage"].get("pack")]
    for b in hit:
        set_pack(cfg, b, args.loose_ext)
    save_queue(cfg["queue_path"], q, {b["id"] for b in hit})
    out(f"改成打包 {len(hit)} 批：" + "、".join(b["id"] for b in hit))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default=str(default_config_path()))
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("status").add_argument("--json", action="store_true", dest="as_json")
    sp.add_parser("plan")
    ru = sp.add_parser("run")
    ru.add_argument("--until-done", action="store_true",
                    help="時段外不退出，睡到下個時段續跑，直到沒有可跑批次（密碼只留在本行程記憶體）")
    ru.add_argument("--max-idle-rounds", type=int, help="--until-done 連續幾輪沒進度就停（預設 5）")
    a = sp.add_parser("add")
    a.add_argument("--id", required=True)
    a.add_argument("--src", required=True)
    a.add_argument("--dest-folder-id", required=True)
    a.add_argument("--dest-path", required=True)
    a.add_argument("--crypt", action="store_true")
    a.add_argument("--exclude", action="append", default=[])
    a.add_argument("--allow-secrets", action="store_true", help="明文批含金鑰類檔名仍加入（確認過不是金鑰）")
    x = sp.add_parser("add-archive", help="虛擬碟／壓縮檔裡的目錄：切成每包 ≤ 上限的解包批")
    x.add_argument("--id-prefix", required=True)
    x.add_argument("--archive", required=True)
    x.add_argument("--root", required=True, help="壓縮檔內的起點，例 home/user；上傳後雲端從這層之下開始")
    x.add_argument("--path", action="append", required=True, help="root 之下要傳的目錄或檔（可多個）")
    x.add_argument("--exclude-path", action="append", default=[], help="root 之下要跳過的路徑")
    x.add_argument("--exclude-dir", action="append", default=[], help="任何層級要跳過的目錄名，例 node_modules")
    x.add_argument("--max-pack", default="4G")
    x.add_argument("--listing", help="已存的 `7zz l -ba` 輸出（省一次列清單）")
    x.add_argument("--dest-folder-id", required=True)
    x.add_argument("--dest-path", required=True)
    x.add_argument("--crypt", action="store_true")
    x.add_argument("--pack-tar", action="store_true", help="每包先合成一個 tar 再傳（來源是目錄時恆開）")
    x.add_argument("--loose-ext", action="append", default=[], help="打包時留在 tar 外的副檔名，例 .mp4（只限壓縮檔來源）")
    x.add_argument("--allow-secrets", action="store_true", help="明文批含金鑰類檔名仍加入（確認過不是金鑰）")
    x.add_argument("--secrets", choices=("skip", "only"), help="skip＝不收金鑰類檔（明文批用）；only＝只收金鑰類檔")
    k = sp.add_parser("pack-tar", help="把還沒傳過的解包批改成先打包再傳")
    k.add_argument("--id-prefix", required=True)
    k.add_argument("--loose-ext", action="append", default=[])
    r = sp.add_parser("reset")
    r.add_argument("id")
    for name in ("ssd-before-read", "ssd-before-unplug"):
        s = sp.add_parser(name)
        s.add_argument("--disk", type=int)
        s.add_argument("--out", default=str(Path.home() / ".night-upload" / "diskpart"))
        if name == "ssd-before-read":
            s.add_argument("--check", help="diskpart detail disk 輸出檔，驗證唯讀")
    t = sp.add_parser("install-tasks")
    t.add_argument("--out", default=str(Path.home() / ".night-upload"))
    args = ap.parse_args(argv)

    if args.cmd == "ssd-before-read" and args.check:
        return cmd_ssd_before_read(args, {})
    cfg = load_config(Path(args.config))
    if args.cmd == "status":
        return cmd_status(cfg, as_json=args.as_json)
    if args.cmd == "plan":
        return cmd_plan(cfg)
    if args.cmd == "run":
        return run_night(cfg, until_done=args.until_done, max_idle=args.max_idle_rounds)
    if args.cmd == "add":
        q = load_queue(cfg["queue_path"])
        if any(b["id"] == args.id for b in q["batches"]):
            print(f"批次 {args.id} 已存在")
            return 1
        if not (args.crypt or args.allow_secrets):
            src = Path(args.src)
            if not src.exists():
                print(f"提醒：{src} 目前讀不到，沒檢查是否含金鑰類檔；這是明文批")
            else:
                top, sub = (src, "") if src.is_dir() else (src.parent, src.name)
                names = [n.removeprefix("./") for n, _, d in walk_entries(top, [sub]) if not d]
                msg = plain_block_msg(names, args.exclude)
                if msg:
                    print(msg)
                    return 1
        b = new_batch(args.id, args.src, args.dest_folder_id, args.dest_path, args.crypt, args.exclude)
        if needs_ssd(cfg, args.src):
            b["needs_ssd"] = True
        q["batches"].append(b)
        save_queue(cfg["queue_path"], q, {args.id})
        print(f"已加入 {args.id}")
        return 0
    if args.cmd == "add-archive":
        q = load_queue(cfg["queue_path"])
        try:
            ids = add_archive_batches(cfg, q, args)
        except (RuntimeError, ValueError) as e:
            print(e)
            return 1
        if needs_ssd(cfg, args.archive):
            for b in q["batches"]:
                if b["id"] in ids:
                    b["needs_ssd"] = True
        save_queue(cfg["queue_path"], q, set(ids))
        for b in q["batches"]:
            if b["id"] in ids:
                print(f"已加入 {b['id']}：{b['stage']['files']} 檔 {b['stage']['bytes'] / 2 ** 30:.2f}GB")
        return 0
    if args.cmd == "pack-tar":
        return cmd_pack_tar(cfg, args)
    if args.cmd == "reset":
        q = load_queue(cfg["queue_path"])
        for b in q["batches"]:
            if b["id"] == args.id:
                b.update(status="pending", fails=0, note="", last_exit=None)
                save_queue(cfg["queue_path"], q, {args.id})
                print(f"{args.id} 已重設為 pending")
                return 0
        print(f"找不到批次 {args.id}")
        return 1
    if args.cmd == "ssd-before-read":
        return cmd_ssd_before_read(args, cfg)
    if args.cmd == "ssd-before-unplug":
        return cmd_ssd_before_unplug(args, cfg)
    if args.cmd == "install-tasks":
        return cmd_install_tasks(args, cfg)
    return 2


if __name__ == "__main__":
    sys.exit(main())
