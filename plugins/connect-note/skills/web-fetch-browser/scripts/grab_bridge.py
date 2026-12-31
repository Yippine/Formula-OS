#!/usr/bin/env python3
"""GrabBridge（261016）：WSL 端小橋，讓瀏覽器擴充功能（extension/）接受 AI 下指令、回傳分頁清單與擷取結果。
只聽 127.0.0.1（mirrored networking 下 Windows 端 Edge 可直達）；只做檔案 I/O，不碰網頁內容語意。
安全（261016 使用者要求補答）：每個請求必帶 X-AICore-Token（隨機 32 bytes，存 ~/.cache/aimode-grab/token 0600，ext_build.py 寫進部署端 config.js，
不進 repo）＋Origin 若有帶必須是擴充功能來源（chrome-extension:// 或 Firefox 的 moz-extension://；擴充功能背景頁 GET 不帶 Origin 故允許缺）；自訂標頭會觸發 CORS 預檢，本橋對 OPTIONS 一律 403 ⇒ 一般網頁無法下指令或灌假結果。
指令只有 list／grab／reload／diag／open 五種（白名單）；狀態目錄 0700、檔案 0600。

  grab_bridge.py serve [--port 47321]          起橋（背景跑）
  grab_bridge.py send '<json 指令>'             排一道指令給擴充功能（≤30 秒內被取走）
      {"op":"list"}                             列出所有視窗中 google 搜尋／AI 模式分頁（含睡眠分頁）→ tabs.json（加 "site":"zhihu" 改列知乎分頁）
      {"op":"grab","tab_ids":[..],"close":true} 擷取指定分頁（睡眠分頁先喚醒重載；依網址分派 Google／知乎擷取器）→ inbox/*.json；close＝成功才關
      {"op":"reload"}                           擴充功能從磁碟重新載入自己（ext_build.py 部署新版後用，免手動）
      {"op":"open","urls":[..]}                 在你的瀏覽器背景開 share.google/aimode 或知乎回答／文章／想法或 findbiz 公司頁連結（其他網址一律忽略）→ 載完自動抓、成功才關
      {"op":"diag","tab_ids":[..]}              注入排錯：主機權限是否被收回＋指定分頁／新開測試分頁能否注入 → log
  grab_bridge.py status                         看最近 log 與待收件數
  grab_bridge.py status 另含 "captcha"（Google /sorry/ 驗證旗標 {since,url,tab_id} 或 null；成功擷取自動清）與 "last_grab"（epoch 秒）
  grab_bridge.py ensure                         原始碼 manifest 版號≠已裝版號 → 重跑 ext_build＋排 reload（plugin update 後自動跟上；未裝過不動）
  grab_bridge.py online [--wait 40] [--port 47321]  ExtFirstLaw 在線檢查：橋不在先背景起橋→ensure→有界等待擴充取指令
                                                （last_poll 45 秒內）；在線 exit 0、離線 exit 4（需人開瀏覽器）——
                                                note-from-google-ai／zhihu 共用（261028 i13 SharedLiftLaw，原兩支各寫一份）
狀態目錄：~/.cache/aimode-grab/{captcha.json,last_grab,queue.json,tabs.json,last_poll,inbox/,log.ndjson}；收件：run.py ingest --dir ~/.cache/aimode-grab/inbox
知乎（261018 note-from-zhihu）：擷取結果（site=zhihu）另落 ~/.cache/zhihu-grab/inbox/，由 note-from-zhihu/scripts/run.py ingest 收件
設定注入：AICORE_GRAB_STATE_DIR（預設 ~/.cache/aimode-grab）、AICORE_ZHIHU_INBOX（預設 ~/.cache/zhihu-grab/inbox）、
         AICORE_EXT_DEST（預設 /mnt/c/Users/<user>/.ai-core-ext/web-fetch-browser）；serve 另收 --port。

Exit（FetchExitLaw，SSOT notes-contract/references/fetch-laws.formula.md；本橋不依賴 core-note，碼值鏡像於此）：
  0 成功｜1 內部錯（ext_build 失敗、port 被占等）｜2 用法錯（未知子指令、send 非 JSON 或 op 不在白名單）｜4 online：擴充未在線
send／ensure／status／online 的 stdout＝一個 JSON 物件 {"ok","code","status",…}；serve 為常駐行程，事件只進 log.ndjson。
所有狀態檔（queue／tabs／收件 JSON）先寫同目錄暫存檔再 os.replace（AtomicWriteLaw），擴充或收件端不會讀到半檔。
"""
import getpass, json, os, secrets, socket, subprocess, sys, tempfile, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

OK, INTERNAL, USAGE, BLOCKED = 0, 1, 2, 4
STATUS = {OK: "ok", INTERNAL: "internal_error", USAGE: "usage_error", BLOCKED: "blocked"}
ST = Path(os.environ.get("AICORE_GRAB_STATE_DIR") or Path.home() / ".cache" / "aimode-grab").expanduser()
QUEUE, TABS, INBOX, LOG, TOKEN = ST / "queue.json", ST / "tabs.json", ST / "inbox", ST / "log.ndjson", ST / "token"
CAPTCHA, LAST_GRAB = ST / "captcha.json", ST / "last_grab"   # 驗證旗標（since／url）；最近一次成功擷取時間（epoch 秒，run.py 節流用）
PAIR = ST / "pair_until"   # PairLaw：配對窗截止時間（epoch 秒）；grab_bridge.py pair 開、/pair 取走一次即關
POLL = ST / "last_poll"   # 擴充功能最近一次取指令的時間（epoch 秒）
ZINBOX = Path(os.environ.get("AICORE_ZHIHU_INBOX") or Path.home() / ".cache" / "zhihu-grab" / "inbox").expanduser()   # 知乎收件匣（與 Google AI 分開）
OPS = {"list", "grab", "reload", "diag", "open"}
EXT_SRC = Path(__file__).resolve().parent.parent / "extension"
EXT_DEST = Path(os.environ.get("AICORE_EXT_DEST") or f"/mnt/c/Users/{getpass.getuser()}/.ai-core-ext/web-fetch-browser")   # 同 ext_build.py 預設


def atomic_write(path: Path, text: str) -> None:
    """AtomicWriteLaw：同目錄暫存（. 前綴、.tmp 後綴，不被 *.json glob 撿到）→ os.replace；權限 0600（mkstemp 預設）。"""
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name[:40]}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _jl(line: str):
    try:
        return json.loads(line)
    except ValueError:
        return line


def emit(code: int, **kw) -> int:
    print(json.dumps({"ok": code == OK, "code": code, "status": STATUS[code], **kw}, ensure_ascii=False), flush=True)
    return code


def _float(p):
    try:
        return float(p.read_text())
    except (OSError, ValueError):
        return None


def _ver(d):
    try:
        return json.loads((d / "manifest.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError):
        return None


def _is_firefox(d):
    try:
        return "browser_specific_settings" in json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False


def ensure():
    """PluginUpdateLaw（261023）：plugin update 只換原始碼；已裝副本版號落後就重建＋自重載。首次安裝仍須使用者「載入未封裝項目」。"""
    src, dst = _ver(EXT_SRC), _ver(EXT_DEST)
    if dst is None or src == dst:
        return {"action": "not_installed" if dst is None else "up_to_date", "installed": dst, "source": src,
                "message": f"擴充 {'未安裝（首次須手動載入）' if dst is None else '已是 ' + dst}"}
    ff = ["--firefox"] if _is_firefox(EXT_DEST) else []   # 既有部署帶 gecko 設定＝Firefox 版，重建須保留
    subprocess.run([sys.executable, str(EXT_SRC / "ext_build.py"), "--dest", str(EXT_DEST), *ff], check=True,
                   stdout=subprocess.DEVNULL)
    if ff:   # 261208 FirefoxNoReloadLaw：暫時附加元件 runtime.reload() 後 Firefox 不保留 host_permissions ⇒ open 能開分頁但 executeScript 失敗；不送 reload，改請重開（ff_launch.py／AICORE_FF_LAUNCH）
        log({"ev": "ensure", "from": dst, "to": src, "firefox": "no-reload; relaunch required"})
        return {"action": "rebuilt_relaunch", "installed": dst, "source": src,
                "message": f"Firefox 擴充 {dst} → {src}：已重建；不送 reload（會失去 host 權限），請用 scripts/ff_launch.py stop＋launch（或 AICORE_FF_LAUNCH）重開 Firefox 載入新版"}
    atomic_write(QUEUE, json.dumps({"op": "reload"}))
    log({"ev": "ensure", "from": dst, "to": src})
    return {"action": "rebuilt", "installed": dst, "source": src, "message": f"擴充 {dst} → {src}：已重建並排入 reload"}


def _up(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def online(wait: int, port: int = 47321) -> dict:
    """ExtFirstLaw（261023）：橋不在就背景起橋；ensure 失敗不擋檢查；擴充每 30 秒取一次指令，wait 秒內有取＝在線（有界等待，P5）。"""
    started = False
    if not _up(port):
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "serve", "--port", str(port)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                         start_new_session=True)
        started = True
        for _ in range(20):
            if _up(port):
                break
            time.sleep(0.25)
    try:
        ext = ensure()["action"]
    except (OSError, subprocess.CalledProcessError) as e:
        ext = f"ensure_failed: {type(e).__name__}"
    deadline = time.time() + wait
    for _ in range(int(wait // 2) + 2):   # 至少查一次；有界（約 wait 秒）
        try:
            if time.time() - float(POLL.read_text()) < 45:
                return {"online": True, "bridge_started": started, "ext": ext}
        except (OSError, ValueError):
            pass
        if time.time() >= deadline:
            break
        time.sleep(2)
    return {"online": False, "bridge_started": started, "ext": ext}


def captcha_set(url: str = "", tab_id=None) -> bool:
    """CaptchaPauseLaw：擴充回報 Google /sorry/ 驗證頁 ⇒ 落旗標；旗標在期間重複回報不重寫、不重複 log（一次發生只一筆 captcha 事件）。回傳是否為新發生。"""
    if CAPTCHA.exists():
        return False
    atomic_write(CAPTCHA, json.dumps({"since": time.time(), "url": url, "tab_id": tab_id}, ensure_ascii=False))
    log({"ev": "captcha", "url": url, "tab_id": tab_id})
    return True


def captcha_clear(why: str = "cleared") -> bool:
    if not CAPTCHA.exists():
        return False
    CAPTCHA.unlink(missing_ok=True)
    log({"ev": "captcha_clear", "why": why})
    return True


def captcha_get():
    try:
        return json.loads(CAPTCHA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def token():
    if not TOKEN.exists():
        TOKEN.write_text(secrets.token_hex(32))
        TOKEN.chmod(0o600)
    return TOKEN.read_text().strip()


def log(rec):
    rec["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


class H(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass

    def _authed(self):
        tok_ok = secrets.compare_digest(self.headers.get("X-AICore-Token", ""), token())
        origin = self.headers.get("Origin")
        # 擴充功能背景頁的 GET 不帶 Origin（261016 實測）；有帶就必須是擴充功能來源，網頁跨站請求必帶 Origin＋預檢故仍被擋
        ok = tok_ok and (origin is None or origin.startswith(("chrome-extension://", "moz-extension://")))  # 261207 Firefox 暫時性附加元件（Ubuntu 正式機）
        if not ok:
            log({"ev": "denied", "path": self.path, "origin": origin, "token_ok": tok_ok,
                 "has_token": bool(self.headers.get("X-AICore-Token"))})
            self._send(403, {})
        return ok

    def do_OPTIONS(self):
        self._send(403, {})

    def _pair(self):
        """PairLaw：簽章版擴充不內嵌 token（XPI 會上傳 Mozilla）⇒ 首次以 /pair 取 token；
        只在 `grab_bridge.py pair` 開的配對窗內（預設 120 秒）、Origin 缺或為擴充來源時給一次，給完即關窗。"""
        origin = self.headers.get("Origin")
        until = _float(PAIR) or 0
        if time.time() > until or not (origin is None or origin.startswith(("chrome-extension://", "moz-extension://"))):
            log({"ev": "pair_denied", "origin": origin, "window": time.time() <= until})
            return self._send(403, {})
        PAIR.unlink(missing_ok=True)
        log({"ev": "paired", "origin": origin})
        self._send(200, {"token": token()})

    def do_GET(self):
        if self.path == "/pair":
            return self._pair()
        if not self._authed():
            return
        if self.path != "/cmd":
            return self._send(404, {})
        POLL.write_text(str(time.time()), encoding="utf-8")   # 261023 ExtFirst：run.py 據此判斷擴充功能在線
        cmd = {}
        if QUEUE.exists():
            cmd = json.loads(QUEUE.read_text(encoding="utf-8") or "{}")
            QUEUE.unlink()
            ACTIVE[0] = time.time()
            log({"ev": "cmd_taken", "cmd": cmd})
        self._send(200, cmd)

    def do_POST(self):
        if not self._authed():
            return
        n = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return self._send(400, {"ok": False})
        if self.path == "/tabs":
            atomic_write(TABS, json.dumps(body, ensure_ascii=False, indent=1))
            log({"ev": "tabs", "n": len(body.get("tabs", []))})
        elif self.path == "/grab":
            name = f"{body.get('tab_id', 'x')}-{int(time.time() * 1000)}.json"
            box = ZINBOX if body.get("site") == "zhihu" else INBOX
            atomic_write(box / name, json.dumps(body, ensure_ascii=False))
            log({"ev": "grab", "file": name, "turns": len(body.get("data") or []), "tab_id": body.get("tab_id"),
                 **({"site": "zhihu"} if box is ZINBOX else {})})
            if body.get("site") != "zhihu":   # 成功擷取 ⇒ 清驗證旗標、記時間給 run.py 節流
                captcha_clear("grab")
                atomic_write(LAST_GRAB, str(time.time()))
        elif self.path == "/captcha":   # 擴充回報驗證頁：{status:"captcha",url,tab_id}；分頁離開 /sorry/ 或被關：{status:"clear"}
            if body.get("status") == "clear":
                captcha_clear("tab_left")
            else:
                captcha_set(str(body.get("url", ""))[:300], body.get("tab_id"))
        elif self.path == "/log":
            log({"ev": "ext", **body})
        else:
            return self._send(404, {})
        self._send(200, {"ok": True})


ACTIVE = [time.time()]   # 最近一次有事（serve 起、取走指令、收件）


def ff_idle_stop_once(idle_s: float, now: float | None = None, pids_fn=None, kill=None) -> list[int]:
    """FirefoxIdleStopLaw：AI 自開的 Firefox（ff_launch 獨立設定檔）閒置 ≥idle_s 秒 ∧ 無待取指令 ∧ 無驗證中 ⇒ 關掉；
    使用者主 Firefox／Edge 不動（只認 --profile AI 設定檔）。回傳被關的 pid。"""
    now = time.time() if now is None else now
    last = max(ACTIVE[0], _float(LAST_GRAB) or 0)
    if idle_s <= 0 or now - last < idle_s or QUEUE.exists() or CAPTCHA.exists():
        return []
    if pids_fn is None:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import ff_launch
        pids_fn = ff_launch.ai_pids
    pids = pids_fn()
    for pid in pids:
        try:
            (kill or os.kill)(pid, 15)
        except OSError:
            pass
    if pids:
        log({"ev": "ff_idle_stop", "pids": pids, "idle_s": round(now - last)})
    return pids


def _ff_idle_loop(idle_s: float) -> None:
    while True:
        time.sleep(60)
        try:
            ff_idle_stop_once(idle_s)
        except Exception as e:  # noqa: BLE001 — 背景守門不得拖垮橋
            log({"ev": "ff_idle_err", "err": f"{type(e).__name__}: {e}"[:200]})


def main(argv):
    try:
        return _main(argv)
    except Exception as e:  # noqa: BLE001 — 結構化結局（FetchJsonLaw）
        print(f"grab_bridge 內部錯誤：{type(e).__name__}: {e}", file=sys.stderr)
        return emit(INTERNAL, error=f"{type(e).__name__}: {str(e)[:200]}")


def _main(argv):
    ST.mkdir(parents=True, exist_ok=True)
    INBOX.mkdir(exist_ok=True)
    ZINBOX.mkdir(parents=True, exist_ok=True)
    ZINBOX.parent.chmod(0o700)
    ST.chmod(0o700)
    token()
    if argv[:1] == ["serve"]:
        port = int(argv[argv.index("--port") + 1]) if "--port" in argv else 47321
        log({"ev": "serve", "port": port})
        import threading
        idle_s = float(os.environ.get("AICORE_FF_IDLE_STOP") or 600)   # 0＝不自動關
        if idle_s > 0:
            threading.Thread(target=_ff_idle_loop, args=(idle_s,), daemon=True).start()
        ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
    elif argv[:1] == ["send"] and len(argv) == 2:
        try:
            cmd = json.loads(argv[1])
        except ValueError as e:
            print(f"send 參數不是 JSON：{e}", file=sys.stderr)
            return emit(USAGE, error="bad_json")
        if not isinstance(cmd, dict) or cmd.get("op") not in OPS:
            print(f"只收 {sorted(OPS)}", file=sys.stderr)
            return emit(USAGE, error="op_not_allowed", allowed=sorted(OPS))
        atomic_write(QUEUE, json.dumps(cmd, ensure_ascii=False))
        print(f"已排入：{argv[1]}（擴充功能 ≤30 秒內取走）", file=sys.stderr)
        return emit(OK, action="queued", op=cmd["op"])
    elif argv[:1] == ["pair"]:
        secs = int(argv[argv.index("--secs") + 1]) if "--secs" in argv else 120
        atomic_write(PAIR, str(time.time() + secs))
        print(f"配對窗已開 {secs} 秒：在已安裝擴充的瀏覽器按一下工具列 Formula OS Web Fetch 按鈕（或等 30 秒自動輪詢）", file=sys.stderr)
        return emit(OK, action="pair_open", secs=secs)
    elif argv[:1] == ["ensure"]:
        info = ensure()
        print(info["message"], file=sys.stderr)
        return emit(OK, **info)
    elif argv[:1] == ["online"]:
        wait = int(argv[argv.index("--wait") + 1]) if "--wait" in argv else 40
        info = online(wait, int(argv[argv.index("--port") + 1]) if "--port" in argv else 47321)
        print("擴充功能在線" if info["online"] else "擴充功能未在線（瀏覽器沒開或未載入 Formula OS Web Fetch）", file=sys.stderr)
        return emit(OK if info["online"] else BLOCKED, **info)
    elif argv[:1] == ["status"]:
        tail = LOG.read_text(encoding="utf-8").splitlines()[-8:] if LOG.exists() else []
        try:
            last_poll = float(POLL.read_text())
        except (OSError, ValueError):
            last_poll = None
        return emit(OK, pending=len(list(INBOX.glob('*.json'))), pending_zhihu=len(list(ZINBOX.glob('*.json'))),
                    queue="busy" if QUEUE.exists() else "empty", last_poll=last_poll,
                    captcha=captcha_get(), last_grab=_float(LAST_GRAB),
                    log_tail=[_jl(x) for x in tail])
    else:
        print(__doc__, file=sys.stderr)
        return emit(USAGE, error="usage")
    return OK


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
