#!/usr/bin/env python3
"""host_seat.py — 本窗是哪一家的哪個對話、別的窗還在不在（Claude Code｜Codex｜agy）

定義：HostSeat＝(宿主名, 對話編號, 行程)。腳本一律讀 CLAUDE_CODE_SESSION_ID，但 Codex、agy 不設它；從 Claude 叫起來的 Codex／agy
  又會繼承 Claude 的編號（261223 實測）→ CLI 入口先 adopt() 一次，把「真正的本窗」寫回該變數，其餘程式不用改。
規則：
  R1 環境沒有 Codex／agy 編號 → 原樣不動（Claude 窗零成本、行為不變）
  R2 往上找行程，最近的宿主說了算：codex／agy → 用它的編號；claude → 留 CLAUDE_CODE_SESSION_ID；都認不出 → 非 Claude 編號優先
  R3 host_info 進場時寫進本窗 session-mode 檔（宿主名、行程編號、啟動時間）；Codex 沙盒內看不到外面行程 → 只記宿主名
  R4 Codex 用登記的 CODEX_HOME、完整 session ID 及互動行程所持的 rollout 判斷。
  R5 觀測受限回 unknown；離線須有同一觀測範圍內已驗證的互動行程退出證據。
  R6 門鈴（i62、i166）：窗在 Orca 裡 → 先走 orca_bell；Orca 確定沒送出時，Codex 退回 `codex queue`（用登記的 CODEX_HOME 與執行檔）。
     agy 只有 Orca 這條路，不在 Orca 裡的 agy 窗回 unknown、只投遞（收件對象才不會選到叫不醒的窗）
  R7 沒有從外面叫醒 Claude 窗的指令 → Claude 端自己在背景跑本檔的 wait，等對方寫出新回覆（到時限自動結束）
架構：純 stdlib；被 session_views.py、callbacks.py、goal_ledger.py、chain_guard.py 的 CLI 入口與 sv_develop.py、sv_notify_plan.py、sv_notify_run.py import；
  CLI＝host_seat.py wait {回覆目錄} --after N [--timeout 秒]；test=tests/test_host_seat.py
流程：δ = adopt（R1→R2）→ 進場 host_info（R3）→ 對方在線？（R5→R4）→ 送鈴 bell（R6）｜wait（R7）
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # 共用署名器用 runpy 載入本檔，那時同目錄不在搜尋路徑
import orca_bell  # noqa: E402

PROC = Path("/proc")
IDS = {"codex": ("CODEX_SESSION_ID", "CODEX_THREAD_ID"), "agy": ("ANTIGRAVITY_CONVERSATION_ID",)}
CLAUDE_VAR = "CLAUDE_CODE_SESSION_ID"
CCS_PREFIX_LEN = 8


def ccs8(sid):
    """8 碼作者欄：Claude、agy 取前 8；Codex 取末 8。"""
    s = str(sid or "")
    if len(s) == 36 and s[14] == "7":   # Codex 編號開頭是時間戳，一分鐘內開的窗前 8 碼相同 → 取隨機段
        return s[-CCS_PREFIX_LEN:]
    return s[:CCS_PREFIX_LEN]


def same_seat(a, b, host_a=None, host_b=None):
    """已知宿主必須相同。八碼按宿主規則比對，超過八碼可比前綴。"""
    if host_a and host_b and host_a != host_b:
        return False
    a, b = str(a or ""), str(b or "")
    if not a or not b:
        return False
    if a == b:
        return True
    sh, lo = (a, b) if len(a) <= len(b) else (b, a)
    if len(sh) == CCS_PREFIX_LEN:
        return sh == ccs8(lo)
    return len(sh) > CCS_PREFIX_LEN and lo.startswith(sh)


def _proc_stat(pid):
    s = (PROC / str(pid) / "stat").read_text(encoding="utf-8", errors="replace")
    end = s.rindex(")")
    return s[s.index("(") + 1:end], s[end + 2:].split()


def _stat(pid):
    """→ (行程名, 父行程, 啟動時間)；讀不到 → None。"""
    try:
        comm, rest = _proc_stat(pid)
        return comm, int(rest[1]), rest[19]
    except (OSError, ValueError, IndexError):
        return None


def _kind(pid, comm):
    """行程 → codex｜agy｜claude｜None。Claude 背景窗的行程名是版本號，要看執行檔路徑。"""
    try:
        exe = os.readlink(PROC / str(pid) / "exe")
    except OSError:
        exe = ""
    for name in (comm, os.path.basename(exe)):
        m = re.match(r"^(codex|agy|claude)(?:$|[.-])", name)
        if m:
            return m.group(1)
    return "claude" if "/claude/versions/" in exe else None


def nearest_host(pid=None):
    """最近的宿主 → (宿主名, 行程編號, 啟動時間)｜None。"""
    pid = pid or os.getpid()
    for _ in range(64):
        st = _stat(pid)
        if not st:
            return None
        k = _kind(pid, st[0])
        if k:
            return k, pid, st[2]
        pid = st[1]
        if pid <= 0:
            return None
    return None


def sandboxed():
    """1 號行程就是宿主＝在它的沙盒裡，看不到外面的行程。"""
    st = _stat(1)
    return bool(st) and _kind(1, st[0]) in IDS


def _ids(env):
    return {h: next((env[v] for v in vs if env.get(v)), "") for h, vs in IDS.items() if any(env.get(v) for v in vs)}


def resolve(env=None, host=None):
    """→ (宿主名, 對話編號)。host＝nearest_host() 的結果（測試可給）。"""
    env = os.environ if env is None else env
    ids, claude = _ids(env), env.get(CLAUDE_VAR, "")
    if not ids:
        return "claude", claude
    near = host or nearest_host()
    if near and near[0] in ids:
        return near[0], ids[near[0]]
    if near and near[0] == "claude" and claude and claude not in ids.values():   # 相等＝adopt() 已代換過，不是真的 Claude 編號
        return "claude", claude
    h = next(iter(ids))
    return h, ids[h]


def adopt():
    """CLI 入口呼叫一次：本窗是 Codex／agy → 把它的編號寫進 CLAUDE_CODE_SESSION_ID（子行程一併沿用）。"""
    h, sid = resolve()
    if h != "claude" and sid:
        os.environ[CLAUDE_VAR] = sid
    return h, sid


def host_info(ccs, *, local_codex=False):
    """進場登記用 → {name, pid?, start?}；本窗是 Claude 或編號不是本窗的 → None。"""
    if not local_codex and not _ids(os.environ):
        return None
    h, sid = ("codex", ccs) if local_codex else resolve()
    if h == "claude" or sid != ccs:
        return None
    info = {"name": h}
    if h == "codex":
        info["home"] = str(Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve())
    near = nearest_host()
    if near and near[0] == h and not sandboxed():
        info.update(pid=near[1], start=near[2])
        try:
            info["exe"] = os.readlink(PROC / str(near[1]) / "exe")
        except OSError:
            pass
        if h == "codex":
            try:
                if _rollout_open(near[1], ccs, Path(info["home"])):
                    info["window_scope"] = _proc_scope()
            except (OSError, ValueError, IndexError):
                pass
    return info


def _proc_scope():
    return [os.readlink(PROC / "self/ns/pid"),
            (PROC / "sys/kernel/random/boot_id").read_text(encoding="ascii").strip(), os.geteuid()]


def _rollout_open(pid, sid, home):
    """只查互動 Codex 的 FD 連結，不讀對話檔內容。"""
    name = re.compile(r"rollout-\d{4}-\d{2}-\d{2}T[\d-]+-" + re.escape(sid) + r"\.jsonl")
    return _window_holds(pid, "codex", lambda t: t.is_relative_to(home / "sessions") and name.fullmatch(t.name))


def _agy_lock_open(pid, sid):
    """agy 互動窗開著 antigravity-cli/presence/{對話編號}.lock（1.6.6 實測，關窗即放開）。"""
    return _window_holds(pid, "agy", lambda t: t.name == sid + ".lock" and t.parts[-3:-1] == ("antigravity-cli", "presence"))


def _window_holds(pid, kind, match):
    """前景互動窗，且開著符合 match 的檔案。"""
    comm, fields = _proc_stat(pid)
    if not re.fullmatch(kind + r"(?:-[\w.-]+)?", comm) or fields[0] in ("Z", "X"):
        return False
    if fields[4] == "0" or fields[2] != fields[5]:  # 連著終端且在前景 process group
        return False
    for fd in (PROC / str(pid) / "fd").iterdir():
        try:
            target = Path(os.readlink(fd))
        except FileNotFoundError:
            continue
        if match(target):
            return _proc_stat(pid)[1][19] == fields[19]
    return False


def _find_window(holds):
    """→ (行程編號｜None, 是否有行程因權限看不到)。"""
    denied = False
    try:
        for proc in PROC.iterdir():
            if not proc.name.isdecimal():
                continue
            try:
                if holds(proc.name):
                    return proc.name, denied
            except FileNotFoundError:
                continue
            except (OSError, ValueError, IndexError):
                denied = True
    except OSError:
        denied = True
    return None, denied


def window_pid(sid, info):
    """持有這個對話的互動窗行程；不是 Codex／agy、找不到 → None。"""
    info = info or {}
    home = info.get("home")
    if not sid or sandboxed():
        return None
    if info.get("name") == "agy":
        return _find_window(lambda pid: _agy_lock_open(pid, sid))[0]
    if info.get("name") == "codex" and isinstance(home, str) and Path(home).is_absolute():
        return _find_window(lambda pid: _rollout_open(pid, sid, Path(home)))[0]
    return None


def pid_presence(pid):
    """Claude session 登記的 PID 探測，保留權限不足的結果。"""
    try:
        pid = int(pid)
        if pid <= 0:
            return "unknown"
        os.kill(pid, 0)
    except ProcessLookupError:
        return "offline"
    except (OSError, TypeError, ValueError, OverflowError):
        return "unknown"
    return "online"


def presence(sid, info, claude_live=()):
    """回傳 (online｜offline｜unknown, 依據)。呼叫端傳入該座位的宿主登記。"""
    if sandboxed():
        return "unknown", "沙盒內無法觀測對方窗"
    if not info or info.get("name") == "claude":
        if sid in claude_live:
            return "online", "Claude session 登記及在線清單"
        unknown = getattr(claude_live, "unknown", ())
        if None in unknown or sid in unknown:
            return "unknown", "Claude session 登記或 PID 無法查驗"
        if sid in getattr(claude_live, "offline", ()):
            return "offline", "Claude session 登記的 PID 已退出"
        visible = getattr(claude_live, "registry_visible", None)
        if sys.platform == "linux" and (visible or (visible is None and resolve()[0] == "claude")):
            return "offline", "沿用 Linux 上 Claude 本機在線清單判斷"
        return "unknown", "無法確認 Claude session 的狀態"
    if info.get("name") == "agy" and sid:
        pid = window_pid(sid, info)
        if pid and orca_bell.seat(pid):
            return "online", "互動 agy 行程持有此對話的鎖檔，且在 Orca 裡"
        return "unknown", ("agy 窗開著但不在 Orca 裡，從外面叫不醒" if pid else "找不到持有此對話的 agy 窗")
    if info.get("name") != "codex":
        return "unknown", "無法查驗 %s 座位的 session 狀態" % info.get("name")
    home = info.get("home")
    if not sid or not isinstance(home, str) or not Path(home).is_absolute():
        return "unknown", "Codex 座位缺少完整 session ID 或 CODEX_HOME"
    pid, denied = _find_window(lambda p: _rollout_open(p, sid, Path(home)))
    if pid:
        return "online", "互動 Codex 行程持有此 CODEX_HOME 下的完整 session rollout"
    retired = _registered_window_exit(info, denied)
    if retired:
        return "offline", retired
    reason = "/proc 無法完整查驗 Codex session" if denied else "沒有可查驗的 Codex 互動行程與完整 session rollout 證據"
    return "unknown", reason


def _registered_window_exit(info, denied):
    scope = info.get("window_scope")
    if scope:
        try:
            current = _proc_scope()
        except OSError:
            return None
        if isinstance(scope, list) and len(scope) == 3 and scope[1] and scope[1] != current[1]:
            return "開機編號已變更，登記的互動行程已退出"
        if scope != current:
            return None
    pid, start = info.get("pid"), info.get("start")
    if isinstance(pid, int) and pid > 0:
        observed = _stat(pid)
        if start and observed and observed[2] != str(start):
            return "PID 的啟動時間已變更，原登記行程已退出"
        if scope and not denied and pid_presence(pid) == "offline":
            return "同一 PID 觀測範圍內，已驗證的互動行程已退出"
    return None


def bell(sid, info, text, timeout=60):
    """叫醒 Codex、agy 窗 → (成功, 說明)。先 Orca；確定沒送出且對方是 Codex 才改用 codex queue（不確定就不再送，免得響兩次）。"""
    info = info or {}
    target = orca_bell.seat(window_pid(sid, info))
    if target:
        state, why = orca_bell.ring(target, text)
        if state != "refused" or info.get("name") != "codex":
            return state == "ok", why
    if info.get("name") == "agy":
        return False, "agy 窗不在 Orca 裡"
    exe = info.get("exe") or ""
    exe = exe if os.path.isfile(exe) else shutil.which("codex")   # 換版後舊執行檔會不見
    if not exe:
        return False, "找不到 codex 執行檔"
    env = dict(os.environ, **({"CODEX_HOME": info["home"]} if info.get("home") else {}))
    try:
        r = subprocess.run([exe, "queue", "--thread", sid, "--message", text], env=env, capture_output=True, text=True,
                           timeout=timeout, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, "codex queue 沒跑完（%s）" % type(e).__name__
    return r.returncode == 0, (r.stderr or r.stdout).strip()[-200:]


def new_reply(tdir, after):
    """回覆目錄裡編號大於 after 的第一則 AI 回覆；沒有 → None。"""
    hits = [(int(m.group(1)), p) for p in Path(tdir).glob("*-ai.md") for m in [re.match(r"^(\d+)", p.name)] if m]
    return next((p for n, p in sorted(hits) if n > after), None)


def main(argv=None):
    ap = argparse.ArgumentParser(description="等非 Claude 的對方寫出新回覆")
    sp = ap.add_subparsers(dest="cmd", required=True)
    w = sp.add_parser("wait")
    w.add_argument("dir")
    w.add_argument("--after", type=int, required=True)
    w.add_argument("--timeout", type=float, default=6 * 3600)
    w.add_argument("--poll", type=float, default=5)
    a = ap.parse_args(argv)
    end = time.time() + a.timeout
    while True:
        p = new_reply(a.dir, a.after)
        if p:
            print("NEW_REPLY %s" % p)
            return 0
        if time.time() >= end:
            print("WAIT_TIMEOUT 對方還沒有新回覆")
            return 1
        time.sleep(a.poll)


if __name__ == "__main__":
    sys.exit(main())
