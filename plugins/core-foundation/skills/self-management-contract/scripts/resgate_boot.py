#!/usr/bin/env python3
"""resgate_boot：開機後判斷上次是不是不正常關機，通知中心，並暫時限制重活（先輕後重、一件一件放）。只用標準庫。

判別（watch 啟動時一次，同一 boot_id 不重做；結果寫 {sd}/boot.json）：
  最後取樣晚於本次開機 → same（監控自己重啟）；Windows 開機時間早於最後取樣 → wsl-restart（只有 WSL 重啟）；
  Windows 重開且最後取樣後有事件 41 → crash（斷電、當機、長按電源）；重開但沒有 41 → reboot；問不到 Windows → unknown。
限制：crash／unknown → boot_light_only 秒內不收重活，之後到 boot_single 秒為止同時只放一件；其餘不限制。
通知：sessions-contract center_notice.py → 個人中心開發端收件；背景子行程送，watch 不等它。SSOT＝references/resgate.formula.md §九。"""
from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from resgate_act import alert  # noqa: E402
from resgate_core import _now, log_dir  # noqa: E402
from resgate_probe import _ok, _powershell, detect_platform  # noqa: E402

HOLD_KINDS = ("crash", "unknown")
KIND_TEXT = {"crash": "上次是不正常關機（斷電、當機或長按電源）", "unknown": "電腦重新開機，但問不到 Windows 紀錄，先當成不正常關機",
             "reboot": "正常重新開機", "wsl-restart": "只有 WSL 重新啟動，Windows 沒重開", "same": "監控重啟"}
PS = ("$ErrorActionPreference='SilentlyContinue';"
      "'B:'+[DateTimeOffset]::new((Get-CimInstance Win32_OperatingSystem).LastBootUpTime).ToUnixTimeSeconds();"
      "Get-WinEvent -FilterHashtable @{LogName='System';Id=41;ProviderName='Microsoft-Windows-Kernel-Power';"
      "StartTime=(Get-Date).AddDays(-7)} | ForEach-Object {'E:'+[DateTimeOffset]::new($_.TimeCreated).ToUnixTimeSeconds()};"
      "exit 0")   # 查無事件 41 時 Get-WinEvent 會讓結束碼變 1，連開機時間一起被丟掉


def last_sample_ts(sd, logs=None):
    """最後一次取樣時間：light.json，壞了就倒讀取樣紀錄（斷電會留下一段 NUL 位元組）→ epoch｜None。"""
    with contextlib.suppress(OSError, ValueError, AttributeError):
        ts = json.loads((Path(sd) / "light.json").read_text(encoding="utf-8")).get("ts")
        if ts:
            return float(ts)
    for f in sorted(Path(logs or log_dir()).glob("[0-9]*.ndjson"), reverse=True)[:2]:
        with contextlib.suppress(OSError):
            with open(f, "rb") as fh:
                fh.seek(max(0, f.stat().st_size - (1 << 20)))
                lines = fh.read().replace(b"\0", b"").splitlines()
            for ln in reversed(lines):
                with contextlib.suppress(ValueError, KeyError, TypeError):
                    return float(json.loads(ln)["ts"])
    return None


def windows_boot(env, timeout=20):
    """→ (Windows 開機時間, [近 7 天事件 41 的時間])｜None（非 WSL、問不到）。"""
    ps = _powershell(env)
    out = _ok(env, [ps, "-NoProfile", "-NonInteractive", "-Command", PS], timeout) if ps else None
    got = {k: [int(x[2:]) for x in (out or "").split() if x.startswith(k) and x[2:].isdigit()] for k in ("B:", "E:")}
    return (got["B:"][0], got["E:"]) if got["B:"] else None


def classify(last, btime, win, wsl):
    if last is None or btime is None or last >= btime:
        return "same"
    if not wsl:
        return "reboot"       # 原生 Linux／macOS：沒有事件來源可分辨，不限制、不通知（每次正常重開都誤報更糟）
    if not win:
        return "unknown"
    if win[0] <= last:
        return "wsl-restart"
    return "crash" if any(e > last for e in win[1]) else "reboot"


def _load(sd):
    try:
        return json.loads((Path(sd) / "boot.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(sd, d):
    tmp = Path(sd) / "boot.tmp"
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, Path(sd) / "boot.json")


def _btime(env):
    for ln in (env.read("/proc/stat") or "").splitlines():
        if ln.startswith("btime "):
            return float(ln.split()[1])
    return None


def boot_check(sd, env, w, notify=None, logs=None, sleep=time.sleep, tries=3):
    """watch 啟動時呼叫 → boot.json 內容。判別前先寫 unknown（限制立刻生效），問到 Windows 再改寫。"""
    bid = (env.read("/proc/sys/kernel/random/boot_id") or "").strip()
    old = _load(sd)
    same = old.get("boot_id") == bid
    if not bid or (same and not old.get("pending")):
        return old
    last, btime, wsl = old.get("last_sample") if same else last_sample_ts(sd, logs), _btime(env), detect_platform(env) == "wsl"
    now = _now()
    d = {"boot_id": bid, "kind": classify(last, btime, None, wsl), "last_sample": last, "boot": btime}
    if d["kind"] == "same":
        _save(sd, d)
        return d
    d.update(light_only_until=now + w["boot_light_only"], single_until=now + w["boot_single"], pending=True)   # 中途被中斷 → 下次啟動重判
    _save(sd, d)
    win = None
    for i in range(tries if wsl else 0):   # 剛開機時 Windows 可能還沒回應
        win = windows_boot(env)
        if win:
            break
        sleep(5)
    d["kind"] = classify(last, btime, win, wsl)
    d.pop("pending")
    if d["kind"] not in HOLD_KINDS:
        d.pop("light_only_until"), d.pop("single_until")
    _save(sd, d)
    alert(sd, "boot", result=d["kind"], last_sample=last, boot=btime)
    if d["kind"] in HOLD_KINDS:
        hm = lambda t: time.strftime("%m/%d %H:%M", time.localtime(t))  # noqa: E731
        (notify or notify_center)(sd, "resgate-boot|" + bid[:8], "%s：最後一筆監控紀錄 %s，重新開機 %s。%d 分鐘內只放輕工作，之後到 %s 同時只放一件重活。"
                                  "請分批恢復：先看各卡背景鏈死了哪些，一次只重啟一張卡的重活" % (
                                      KIND_TEXT[d["kind"]], hm(last), hm(btime), w["boot_light_only"] // 60, hm(d["single_until"])))
    return d


def apply_boot_hold(budget, sd, now=None):
    """不正常關機後的暫時限制併入 budget（時間到自動失效）。"""
    d, now = _load(sd), _now() if now is None else now
    if now < (d.get("light_only_until") or 0):
        budget["light_only_until"] = d["light_only_until"]
    if now < (d.get("single_until") or 0):
        budget["total_heavy_max"] = 1
    p = power_hold(sd, now)
    if p:
        budget.update(light_only_until=max(p["until"], budget.get("light_only_until") or 0), light_only_why="power:repeat")
    return budget


def power_hold(sd, now=None):
    """過熱／供電紅燈短時間重複（watch 寫 power.json）→ {until, n}｜None（沒有或已到期）。"""
    now = _now() if now is None else now
    with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
        p = json.loads((Path(sd) / "power.json").read_text(encoding="utf-8"))
        if now < float(p["until"]):
            return p
    return None


def boot_line(sd, now=None):
    d, now = _load(sd), _now() if now is None else now
    p = power_hold(sd, now)
    if p:
        return f"過熱／供電紅燈 2 小時內第 {p['n']} 次：重活暫停到 {time.strftime('%H:%M', time.localtime(p['until']))}"
    if now >= (d.get("single_until") or 0):
        return None
    until = time.strftime("%H:%M", time.localtime(d["single_until"]))
    return f"開機後恢復中：{KIND_TEXT.get(d.get('kind'), '')}；" + (
        "目前只放輕工作" if now < d["light_only_until"] else "目前同時只放一件重活") + f"，{until} 解除"


def _center_script():
    """sessions-contract 的 center_notice.py → Path｜None（沒裝該包）。"""
    root = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(root / "skills" / "ai-core-contract" / "scripts"))
    with contextlib.suppress(ImportError, OSError):
        from xpkg import _xpkg_dirs
        return next((f for p in _xpkg_dirs("sessions-contract", root) if (f := p / "scripts" / "center_notice.py").is_file()), None)
    return None


def notify_center(sd, key, msg):
    """背景通知個人中心開發端（同 key 2 小時內只一次）→ 是否已開始送；結果由子行程記警報 notify_sent／notify_failed，細節在 {sd}/notify.log。
    用獨立 systemd scope 送：中心離線時會開新窗，若留在 watch 服務的 cgroup 內，服務重啟會連新窗一起殺掉。"""
    f = _center_script()
    if not f:
        alert(sd, "notify_failed", result="沒有安裝 sessions-contract", key=key)
        return False
    argv = [sys.executable, str(Path(__file__).resolve()), "--send", str(sd), str(f), key, msg]
    if shutil.which("systemd-run"):
        scope = ["systemd-run", "--user", "--scope", "--collect", "-q"]
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            if subprocess.run(scope + ["true"], capture_output=True, timeout=10).returncode == 0:
                argv = scope + argv
    try:
        with open(Path(sd) / "notify.log", "ab") as log:
            subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True, cwd=str(Path.home()))
    except OSError as e:
        alert(sd, "notify_failed", result=str(e), key=key)
        return False
    return True


def send_main(sd, script, key, msg):
    """子行程：跑 center_notice 並把結果記成警報。"""
    try:
        p = subprocess.run([sys.executable, script, "--key", key, "--source", "resgate", "--msg", msg, "--ring-tries", "3"],
                           capture_output=True, text=True, timeout=600)
        print(p.stdout + p.stderr, flush=True)
        out = json.loads(p.stdout.strip().splitlines()[-1])
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as e:
        out = {"ok": False, "result": repr(e)[:200]}
    ok = bool(out.get("ok")) and out.get("ring") is not False
    alert(sd, "notify_sent" if ok else "notify_failed", result=out.get("result"), key=key)
    return 0 if ok else 1


if __name__ == "__main__" and sys.argv[1:2] == ["--send"] and len(sys.argv) == 6:
    sys.exit(send_main(*sys.argv[2:]))
