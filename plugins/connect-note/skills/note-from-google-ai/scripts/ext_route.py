#!/usr/bin/env python3
"""ext_route.py — note-from-google-ai 的擴充功能（ExtFirst）路線：在線檢查／AICORE_FF_LAUNCH 重開／節流／驗證暫停等待。
由 run.py 匯入（SizeLaw 拆檔，入口 CLI 不變）。Stdlib only。"""
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path

BRIDGE_PY = Path(__file__).resolve().parent.parent.parent / "web-fetch-browser" / "scripts" / "grab_bridge.py"
GRAB_ST = Path(os.environ.get("AICORE_GRAB_STATE_DIR") or Path.home() / ".cache" / "aimode-grab").expanduser()
GRAB_INBOX = GRAB_ST / "inbox"
PACE_GAP, PACE_MIN, PACE_MAX = 60, 8, 20   # PaceLaw：距上次成功擷取 <60 秒 => 睡 8-20 秒
CAPTCHA_WAIT, CAPTCHA_POLL, MAX_LAUNCH = 1800, 5, 2   # 驗證暫停上限 30 分、輪詢 5 秒、AICORE_FF_LAUNCH 每次最多重開 2 次


def ext_online(wait: int = 40) -> bool:
    """261023 ExtFirstLaw：委派 web-fetch-browser/scripts/grab_bridge.py online（起橋＋ensure＋有界等待擴充取指令；
    同包 CLI 呼叫，261028 i13 由本支與 note-from-zhihu 各寫一份收斂）；在線＝exit 0。"""
    r = subprocess.run([sys.executable, str(BRIDGE_PY), "online", "--wait", str(wait)],
                       capture_output=True, text=True, check=False)
    return r.returncode == 0


def bridge_status() -> dict:
    """橋 status 的 JSON（含 captcha／last_grab）；橋不通或輸出壞 ⇒ {}（不擋流程）。"""
    try:
        r = subprocess.run([sys.executable, str(BRIDGE_PY), "status"], capture_output=True, text=True, check=False, timeout=20)
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return {}


def pace_delay(last_grab, now: float, gap: float = PACE_GAP, rng=None) -> float:
    """PaceLaw：距上次成功擷取 < gap 秒 ⇒ 隨機 PACE_MIN–PACE_MAX 秒；否則 0（批次連抓不貼身，降低 Google 風控觸發）。"""
    if last_grab is None or now - last_grab >= gap:
        return 0.0
    return (rng or random.uniform)(PACE_MIN, PACE_MAX)


def captcha_wait_default() -> int:
    try:
        return max(1, int(os.environ.get("AICORE_CAPTCHA_WAIT", CAPTCHA_WAIT)))
    except ValueError:
        return CAPTCHA_WAIT


def default_launcher() -> str:
    """FirefoxLaunchLaw（261208）：未設 AICORE_FF_LAUNCH 但已部署的是 Firefox 版擴充（manifest 帶 gecko）⇒ 用 web-fetch-browser 內建 ff_launch.py；
    Edge／Windows（無 gecko）回空字串＝行為不變。"""
    dest = os.environ.get("AICORE_EXT_DEST", "").strip()
    if not dest:
        return ""
    try:
        mf = json.loads((Path(dest).expanduser() / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    if "gecko" not in json.dumps(mf.get("browser_specific_settings") or mf.get("applications") or {}):
        return ""
    ff = Path(__file__).resolve().parents[2] / "web-fetch-browser" / "scripts" / "ff_launch.py"
    return str(ff) if ff.exists() else ""


def ensure_ext_online(wait: int = 40, launch_wait: int = 60, max_launch: int = MAX_LAUNCH,
                      online=None, run=None) -> bool:
    """擴充不在線時，若 AICORE_FF_LAUNCH 指向可執行的啟動器（AI 自有 Firefox，使用者關窗後重開）⇒ 執行一次→等擴充取指令 ≤launch_wait 秒；
    每次 run.py 最多 max_launch 次。未設環境變數＝行為不變（Windows／Edge 不受影響）。"""
    online = online or ext_online
    if online(wait):
        return True
    launcher = os.environ.get("AICORE_FF_LAUNCH", "").strip() or default_launcher()
    if not launcher or not os.access(os.path.expanduser(launcher), os.X_OK):
        return False
    run = run or subprocess.run
    for i in range(1, max_launch + 1):
        print(f"擴充功能未在線，重開 Firefox（AICORE_FF_LAUNCH，第 {i}/{max_launch} 次）", file=sys.stderr)
        try:
            run([os.path.expanduser(launcher)], capture_output=True, text=True, check=False, timeout=180)
        except (OSError, subprocess.SubprocessError) as e:
            print(f"啟動器失敗：{type(e).__name__}", file=sys.stderr)
        if online(launch_wait):
            return True
    return False


def ext_grab(url: str, wait: int, captcha_wait: int | None = None, status_fn=None, sleep=None, now=None) -> tuple[Path | None, str]:
    """請使用者瀏覽器背景開分享連結（擴充功能載完自動抓、成功才關分頁）→ 等橋 inbox 出現同 source_url 的 JSON。
    回 (檔|None, state)：state＝ok｜timeout（一般逾時）｜captcha_timeout（驗證頁久未過）。
    CaptchaPauseLaw：橋 status 出現 captcha 旗標 ⇒ 只提示一次請使用者在 Firefox 視窗過驗證，暫停一般逾時計時、每 5 秒輪詢，
    最多 captcha_wait 秒（預設 1800，AICORE_CAPTCHA_WAIT／--captcha-wait）；旗標清掉後一般計時重新給滿 wait 秒；期間不走 headless。"""
    sleep, now = sleep or time.sleep, now or time.time
    status_fn = status_fn or bridge_status
    captcha_wait = captcha_wait_default() if captcha_wait is None else captcha_wait
    before = set(GRAB_INBOX.glob("*.json"))
    subprocess.run([sys.executable, str(BRIDGE_PY), "send", json.dumps({"op": "open", "urls": [url]})],
                   capture_output=True, text=True, check=False)
    print(f"⏳ 已交給你的瀏覽器（Formula OS Web Fetch 背景分頁）擷取，最多等 {wait} 秒；"
          "分頁若出現驗證，請在那個分頁自行通過即可（AI 不代解）", file=sys.stderr)
    t0, cap_t0, told, last_chk = now(), None, False, None
    while True:
        for f in sorted(set(GRAB_INBOX.glob("*.json")) - before):
            try:
                if json.loads(f.read_text(encoding="utf-8")).get("source_url", "").rstrip("/") == url.rstrip("/"):
                    return f, "ok"
            except (OSError, ValueError):
                continue
        t = now()
        if last_chk is None or t - last_chk >= CAPTCHA_POLL:
            last_chk = t
            cap = status_fn().get("captcha")
            if cap and cap_t0 is None:
                cap_t0 = t
            elif not cap and cap_t0 is not None:
                cap_t0, told, t0 = None, False, t   # 使用者過完 ⇒ 一般計時重新給滿
            if cap and not told:
                told = True
                print("🧩 Google 要求驗證（unusual traffic）：請到 Firefox 視窗通過驗證（AI 不代解），過完會自動續抓；"
                      f"最多等 {captcha_wait} 秒", file=sys.stderr)
        if cap_t0 is not None:
            if t - cap_t0 >= captcha_wait:
                return None, "captcha_timeout"
        elif t - t0 >= wait:
            return None, "timeout"
        sleep(2)
