"""comfyui_autostart：ComfyUI 沒起來時自動拉起、用完只關自己拉起的（261129）。

流程：server 已在 → 不動（owned=False，結束也不關）；沒起 → flock 單例 → 取得鎖後再查一次 →
resgate wait --vram（不足就等，逾時＝明確報錯，絕不強殺語音服務；語音服務由 speech_guard 看守腳本協調）→
Popen 啟動（恆加 --reserve-vram 2.5）→ 輪詢 /system_stats 就緒。結束時 shutdown() 只在 owned 且佇列空時關。
啟動指令與 image-create SKILL.md 環境 Gate 一致；COMFYUI_DIR／COMFYUI_PORT／COMFYUI_API 讀環境變數 ≻ .ai-core/config/.env
（只取該鍵、去行尾註解，不印其他行）。
埠（261130）：預設 8300；8188 曾落在 Windows 動態保留埠段（Hyper-V，重開機會變）致啟動必敗 → 啟動前讀
`netsh int ipv4 show excludedportrange`，預設埠落在保留段就往上找第一個不在段內的埠；明定 COMFYUI_API 或 --api 則照用，
落在保留段直接報錯不啟動。"""
import fcntl, json, os, re, subprocess, sys, time, urllib.parse, urllib.request
from pathlib import Path

RESERVE_VRAM = "2.5"
NEED_VRAM = os.environ.get("COMFYUI_AUTOSTART_VRAM", "6G")
VRAM_WAIT_S = int(os.environ.get("COMFYUI_AUTOSTART_VRAM_TIMEOUT", "900"))
READY_S = int(os.environ.get("COMFYUI_AUTOSTART_READY_TIMEOUT", "240"))
LOCK_PATH = "/tmp/comfyui-autostart.lock"
LOG_PATH = "/tmp/comfyui-autostart.log"
DEFAULT_PORT = 8300
HERE = Path(__file__).resolve()


# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _xpkg_find(skill, rel):
    """XpkgLocateLaw：跨包找兄弟 skill 檔；找不到回 None。"""
    for d in _xpkg_dirs(skill, Path(__file__).resolve().parents[3]):
        if (d / rel).exists():
            return d / rel
    return None


class AutostartError(RuntimeError):
    pass


def reachable(api, timeout=5):
    try:
        urllib.request.urlopen(api + "/system_stats", timeout=timeout).read(1)
        return True
    except Exception:  # noqa: BLE001
        return False


def env_value(key, env=None):
    """環境變數 ≻ .ai-core/config/.env 的 key；值去引號與行尾註解（`X=/a/b  # 說明`）。"""
    env = os.environ if env is None else env
    if env.get(key):
        return env[key]
    for p in HERE.parents:
        f = p / ".ai-core" / "config" / ".env"
        if f.is_file():
            return _dotenv_get(f.read_text(encoding="utf-8", errors="replace"), key)
    return None


def _dotenv_get(text, key):
    for line in text.splitlines():
        if line.startswith(key + "="):
            v = line.split("=", 1)[1].strip()
            if v[:1] in "'\"" and v[:1] and v.find(v[0], 1) > 0:
                return v[1:v.find(v[0], 1)]
            return re.split(r"\s+#", v, maxsplit=1)[0].strip() or None
    return None


def comfyui_dir(env=None):
    return env_value("COMFYUI_DIR", env)


def excluded_ranges(run=subprocess.run):
    """Windows TCP 保留埠段 [(lo, hi)]；非 Windows／netsh 失敗 → []（不擋）。"""
    try:
        r = run(["netsh.exe", "int", "ipv4", "show", "excludedportrange", "protocol=tcp"],
                capture_output=True, timeout=20)
        out = r.stdout.decode("utf-8", "replace") if isinstance(r.stdout, bytes) else (r.stdout or "")
    except Exception:  # noqa: BLE001
        return []
    return [(int(a), int(b)) for a, b in re.findall(r"^\s*(\d+)\s+(\d+)", out, re.M)]


def reserved(port, ranges):
    return any(lo <= port <= hi for lo, hi in ranges)


def pick_port(preferred, ranges):
    """preferred 不在保留段就用；否則往上找第一個不在段內的埠。"""
    port = preferred
    while reserved(port, ranges) and port < 65535:
        port += 1
    return port


def default_api(env=None, ranges_fn=excluded_ranges):
    """COMFYUI_API 明定照用；否則 http://127.0.0.1:{COMFYUI_PORT 或 8300，避開保留段}。"""
    api = env_value("COMFYUI_API", env)
    if api:
        return api.rstrip("/")
    port = int(env_value("COMFYUI_PORT", env) or DEFAULT_PORT)
    return "http://127.0.0.1:%d" % pick_port(port, ranges_fn())


def api_port(api):
    return urllib.parse.urlparse(api).port or 80


def resgate_path():
    return (_xpkg_find("self-management-contract", "scripts/resgate.py") or HERE.parents[2] / "self-management-contract" / "scripts" / "resgate.py")


def launch_cmd(port=DEFAULT_PORT):
    return ["./python_embeded/python.exe", "-s", "ComfyUI/main.py", "--windows-standalone-build",
            "--disable-auto-launch", "--reserve-vram", RESERVE_VRAM, "--port", str(port)]


def wait_vram(run=subprocess.run):
    """顯存不足就等（resgate wait，綠燈且即時剩餘足才 0）；逾時／失敗 → AutostartError。不碰語音服務。"""
    rg = resgate_path()
    if not rg.exists():
        raise AutostartError("找不到 resgate.py，無法確認顯存，不啟動 ComfyUI")
    r = run([sys.executable, str(rg), "wait", "--vram", NEED_VRAM, "--timeout", str(VRAM_WAIT_S)])
    if r.returncode != 0:
        raise AutostartError("可用顯存不足 %s（resgate wait rc=%s，等 %ds）；語音服務佔用請由 speech_guard 看守處理，本腳本不強殺"
                             % (NEED_VRAM, r.returncode, VRAM_WAIT_S))


def ensure_server(api, popen=subprocess.Popen, run=subprocess.run, sleep=time.sleep, up=reachable,
                  ranges_fn=excluded_ranges):
    """→ proc 或 None（None＝本來就在跑，不歸我關）。失敗 raise AutostartError。"""
    if up(api):
        return None
    d = comfyui_dir()
    if not d or not Path(d).is_dir():
        raise AutostartError("COMFYUI_DIR 未設定或目錄不存在（.ai-core/config/.env）")
    port = api_port(api)
    if reserved(port, ranges_fn()):
        raise AutostartError("埠 %d 落在 Windows 保留埠段（netsh int ipv4 show excludedportrange），"
                             "改設 COMFYUI_PORT 或省略 --api 讓預設自動避開" % port)
    with open(LOCK_PATH, "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)   # 多 worker 同時拉起只讓一個動手
        if up(api):
            return None
        wait_vram(run)
        log = open(LOG_PATH, "ab")
        proc = popen(launch_cmd(port), cwd=d, stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)
        deadline = time.time() + READY_S
        while time.time() < deadline:
            if proc.poll() is not None:
                raise AutostartError("ComfyUI 啟動後立即退出 rc=%s（log：%s）" % (proc.returncode, LOG_PATH))
            if up(api):
                return proc
            sleep(3)
        stop(proc)
        raise AutostartError("ComfyUI 啟動 %ds 內未就緒（log：%s）" % (READY_S, LOG_PATH))


def queue_busy(api):
    try:
        q = json.load(urllib.request.urlopen(api + "/queue", timeout=5))
        return bool(q.get("queue_running") or q.get("queue_pending"))
    except Exception:  # noqa: BLE001
        return False


def stop(proc):
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=20)
    except Exception:  # noqa: BLE001
        proc.kill()


def shutdown(proc, api, busy_fn=queue_busy):
    """只關自己拉起的（proc 非 None）；佇列仍有他人工作 → 不關。→ True=已關。"""
    if proc is None:
        return False
    if busy_fn(api):
        print("ComfyUI 佇列仍有工作，保留 server 不關", file=sys.stderr)
        return False
    stop(proc)
    return True
