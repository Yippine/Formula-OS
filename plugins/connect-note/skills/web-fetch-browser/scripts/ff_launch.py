#!/usr/bin/env python3
"""ff_launch.py — Ubuntu／Linux Firefox 版 web-fetch-browser 啟動器（FirefoxLaunchLaw＋CookieSeedLaw，261208）。

Firefox 正式版（含 Ubuntu Snap）只准「暫時載入」未簽章擴充，重開即失 ⇒ AI 自開一個獨立設定檔的 Firefox：
  1. seed：從使用者主設定檔把白名單網域（預設 Google／知乎）的 cookie 帶進 AI 設定檔
     （根因：新設定檔沒有 Google 登入 cookie ⇒ Google 判陌生瀏覽器頻跳 /sorry/ 人機驗證；Edge 版直接用主設定檔所以沒事）
  2. 起 Firefox（--no-remote --profile AI 設定檔 --start-debugger-server PORT），已在跑就不重開
  3. 經遠端除錯協定（RDP）installTemporaryAddon 載入 AICORE_EXT_DEST
  4. 補擴充的網站權限（Firefox MV3 host_permissions 預設不授予）

用法：ff_launch.py [launch]｜seed [--dry-run]｜status｜stop       stdout＝一個 JSON；exit 0 成功｜1 失敗｜2 用法錯
環境變數：AICORE_EXT_DEST（擴充部署目錄，必要）｜AICORE_FF_PROFILE（AI 設定檔，預設 ~/ai-core-ff-profile）
  AICORE_FF_MAIN_PROFILE（主設定檔，預設自動找 Snap／deb 的 profiles.ini 預設檔）｜AICORE_FF_PORT（預設 6000）
  AICORE_FF_SEED_DOMAINS（逗號分隔，預設 google.com,google.com.tw,zhihu.com；設 "-" 關閉帶入）
安全：只讀主設定檔（複本讀取，不鎖不寫）；只帶白名單網域；AI 設定檔目錄 0700；cookie 值不印出、不落 log。
"""
from __future__ import annotations

import configparser
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HOME = Path.home()
PROFILE = Path(os.environ.get("AICORE_FF_PROFILE") or HOME / "ai-core-ff-profile").expanduser()
PORT = int(os.environ.get("AICORE_FF_PORT") or 6000)
EXT_ID = "web-fetch@formula-os.local"
DEFAULT_DOMAINS = "google.com,google.com.tw,zhihu.com"
FF_ROOTS = (HOME / "snap/firefox/common/.mozilla/firefox", HOME / ".mozilla/firefox")


def seed_domains() -> list[str]:
    raw = os.environ.get("AICORE_FF_SEED_DOMAINS", DEFAULT_DOMAINS).strip()
    return [] if raw in ("", "-") else [d.strip().lstrip(".").lower() for d in raw.split(",") if d.strip()]


def host_match(host: str, domains: list[str]) -> bool:
    h = host.lstrip(".").lower()
    return any(h == d or h.endswith("." + d) for d in domains)


def main_profile() -> Path | None:
    """主設定檔：AICORE_FF_MAIN_PROFILE ＞ profiles.ini 的 [Install*] Default ＞ Default=1 的 Profile。"""
    env = os.environ.get("AICORE_FF_MAIN_PROFILE", "").strip()
    if env:
        p = Path(env).expanduser()
        return p if (p / "cookies.sqlite").exists() else None
    for root in FF_ROOTS:
        ini = root / "profiles.ini"
        if not ini.exists():
            continue
        cp = configparser.ConfigParser()
        cp.read(ini, encoding="utf-8")
        cands = [cp[s]["Default"] for s in cp.sections() if s.startswith("Install") and cp[s].get("Default")]
        cands += [cp[s]["Path"] for s in cp.sections() if s.startswith("Profile") and cp[s].get("Default") == "1"]
        cands += [cp[s]["Path"] for s in cp.sections() if s.startswith("Profile") and cp[s].get("Path")]
        for c in cands:
            p = Path(c) if Path(c).is_absolute() else root / c
            if (p / "cookies.sqlite").exists() and p.resolve() != PROFILE.resolve():
                return p
    return None


def _snapshot(db: Path, td: Path) -> Path:
    """主設定檔 Firefox 可能正在跑（WAL 未併入）⇒ 連同 -wal 複製到暫存再讀，不鎖不寫原檔。"""
    dst = td / "src.sqlite"
    shutil.copy2(db, dst)
    wal = db.with_name(db.name + "-wal")
    if wal.exists():
        shutil.copy2(wal, td / "src.sqlite-wal")
    return dst


def ai_pids(profile: Path = PROFILE) -> list[int]:
    """只認 argv[0] 是 firefox 且 argv 含「--profile {AI 設定檔}」的行程（pgrep -f 會連帶命中含同字串的 shell）。"""
    pids, want = [], str(profile)
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            argv = (d / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        a = [x.decode(errors="replace") for x in argv if x]
        if a and "firefox" in Path(a[0]).name and any(a[i] == "--profile" and a[i + 1] == want for i in range(len(a) - 1)):
            pids.append(int(d.name))
    return pids


def ai_running(profile: Path = PROFILE) -> bool:
    return bool(ai_pids(profile))


def seed(main: Path | None, profile: Path = PROFILE, domains: list[str] | None = None, dry: bool = False) -> dict:
    """CookieSeedLaw：主設定檔白名單網域 cookie → AI 設定檔（同 host/name/path/originAttributes 覆蓋，其餘不動）。
    AI 設定檔的 Firefox 在跑時 cookies.sqlite 會被它覆寫 ⇒ 不寫，回 skipped。"""
    domains = seed_domains() if domains is None else domains
    if not domains:
        return {"seed": "off"}
    if main is None:
        return {"seed": "no_main_profile"}
    if not dry and ai_running(profile):
        return {"seed": "skipped", "why": "AI Firefox 正在跑（關窗後下次啟動才帶入）"}
    with tempfile.TemporaryDirectory() as t:
        src = sqlite3.connect(_snapshot(main / "cookies.sqlite", Path(t)))
        src.row_factory = sqlite3.Row
        schema = [r[0] for r in src.execute("select sql from sqlite_master where name='moz_cookies' or tbl_name='moz_cookies'") if r[0]]
        rows = [r for r in src.execute("select * from moz_cookies") if host_match(r["host"], domains)]
        now_us = int(time.time() * 1_000_000)
        rows = [r for r in rows if not r["expiry"] or r["expiry"] * (1 if r["expiry"] > 10**12 else 1000) > now_us // 1000]
        hosts = sorted({r["host"].lstrip(".") for r in rows})
        out = {"seed": "dry_run" if dry else "ok", "main": str(main), "cookies": len(rows), "hosts": hosts[:20]}
        if dry or not rows:
            src.close()
            return out
        profile.mkdir(parents=True, exist_ok=True)
        os.chmod(profile, 0o700)
        dst = sqlite3.connect(profile / "cookies.sqlite")
        if not dst.execute("select 1 from sqlite_master where name='moz_cookies'").fetchone():
            for sql in schema:
                dst.execute(sql)
        dcols = [r[1] for r in dst.execute("pragma table_info(moz_cookies)")]
        cols = [c for c in rows[0].keys() if c in dcols and c != "id"]
        uniq = [c for c in ("name", "host", "path", "originAttributes") if c in dcols]
        with dst:
            for r in rows:
                dst.execute(f"delete from moz_cookies where {' and '.join(c + '=?' for c in uniq)}", [r[c] for c in uniq])
                dst.execute(f"insert into moz_cookies ({','.join(cols)}) values ({','.join('?' * len(cols))})", [r[c] for c in cols])
        dst.close()
        src.close()
        os.chmod(profile / "cookies.sqlite", 0o600)
        return out


class Rdp:
    """Firefox 遠端除錯協定（長度前綴 JSON）。"""

    def __init__(self, port: int, tries: int = 60):
        for _ in range(tries):
            try:
                self.s = socket.create_connection(("127.0.0.1", port), timeout=15)
                break
            except OSError:
                time.sleep(1)
        else:
            raise RuntimeError(f"Firefox 遠端除錯埠 {port} 未開")
        self.buf = b""
        self.recv()

    def recv(self) -> dict:
        while b":" not in self.buf:
            self.buf += self.s.recv(65536)
        n, rest = self.buf.split(b":", 1)
        n = int(n)
        while len(rest) < n:
            rest += self.s.recv(65536)
        self.buf = rest[n:]
        return json.loads(rest[:n])

    def send(self, o: dict) -> None:
        b = json.dumps(o).encode()
        self.s.sendall(str(len(b)).encode() + b":" + b)

    def until(self, key: str) -> dict:
        while True:
            r = self.recv()
            if key in r or "error" in r:
                return r

    def install_addon(self, path: Path) -> dict:
        self.send({"to": "root", "type": "getRoot"})
        r = self.until("addonsActor")
        self.send({"to": r["addonsActor"], "type": "installTemporaryAddon", "addonPath": str(path)})
        return self.until("addon")

    def eval_chrome(self, js: str) -> dict:
        self.send({"to": "root", "type": "getProcess", "id": 0})
        p = self.until("processDescriptor")
        self.send({"to": p["processDescriptor"]["actor"], "type": "getTarget"})
        t = self.until("process")
        self.send({"to": t["process"]["consoleActor"], "type": "evaluateJSAsync", "text": js})
        self.until("resultID")
        while True:
            r = self.recv()
            if r.get("type") == "evaluationResult":
                res = r.get("result")
                if isinstance(res, dict) and res.get("class") == "Promise":   # evaluateJSAsync 回 Promise 預覽 ⇒ 取 <value>
                    res = ((res.get("preview") or {}).get("ownProperties") or {}).get("<value>", {}).get("value")
                return {"result": res, "error": r.get("exceptionMessage")}


GRANT_JS = ('(async()=>{const {ExtensionPermissions:E}=ChromeUtils.importESModule("resource://gre/modules/ExtensionPermissions.sys.mjs");'
            f'const p=WebExtensionPolicy.getByID("{EXT_ID}");if(!p)return "no_addon";'
            'await E.add(p.id,{permissions:[],origins:p.extension.manifest.host_permissions},p.extension);return "granted";})()')

PREFS = {  # 遠端除錯免確認；AI 設定檔專用，不碰主設定檔
    "devtools.debugger.remote-enabled": "true", "devtools.chrome.enabled": "true",
    "devtools.debugger.prompt-connection": "false", "browser.shell.checkDefaultBrowser": "false",
    "datareporting.policy.dataSubmissionEnabled": "false", "browser.aboutwelcome.enabled": "false",
}


def write_prefs(profile: Path = PROFILE) -> None:
    profile.mkdir(parents=True, exist_ok=True)
    os.chmod(profile, 0o700)
    uj = profile / "user.js"
    old = uj.read_text(encoding="utf-8") if uj.exists() else ""
    add = "".join(f'user_pref("{k}", {v});\n' for k, v in PREFS.items() if f'"{k}"' not in old)
    if add:
        uj.write_text(old + add, encoding="utf-8")


def gui_env() -> dict:
    """背景工作窗常沒有 DISPLAY ⇒ 補登入中桌面工作階段的 DISPLAY／XAUTHORITY／DBUS（已有則不動）。"""
    env = dict(os.environ)
    uid = os.getuid()
    env.setdefault("DISPLAY", ":1" if Path(f"/run/user/{uid}/gdm/Xauthority").exists() else ":0")
    xa = Path(f"/run/user/{uid}/gdm/Xauthority")
    if "XAUTHORITY" not in env and xa.exists():
        env["XAUTHORITY"] = str(xa)
    env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path=/run/user/{uid}/bus")
    return env


def launch() -> dict:
    ext = os.environ.get("AICORE_EXT_DEST", "").strip()
    if not ext or not (Path(ext).expanduser() / "manifest.json").exists():
        return {"ok": False, "error": "AICORE_EXT_DEST 未設或沒有 manifest.json（先跑 ext_build.py --firefox --dest DIR）"}
    ext_p = Path(ext).expanduser()
    out: dict = {"profile": str(PROFILE)}
    was = ai_running()
    out.update(seed(main_profile()))
    write_prefs()
    if not was:
        firefox = shutil.which("firefox")
        if not firefox:
            return {"ok": False, "error": "找不到 firefox"}
        subprocess.Popen([firefox, "--no-remote", "--profile", str(PROFILE), "--start-debugger-server", str(PORT), "about:blank"],
                         cwd=str(HOME), env=gui_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    out["started"] = not was
    try:
        rdp = Rdp(PORT)
        a = rdp.install_addon(ext_p)
        out["addon"] = (a.get("addon") or {}).get("id") or a.get("error")
        out["grant"] = rdp.eval_chrome(GRANT_JS).get("result")
    except (RuntimeError, OSError, ValueError, KeyError) as e:
        return {**out, "ok": False, "error": f"{type(e).__name__}: {e}"}
    out["ok"] = out["addon"] == EXT_ID and out["grant"] == "granted"
    return out


def status() -> dict:
    main = main_profile()
    return {"profile": str(PROFILE), "running": ai_running(), "main": str(main) if main else None,
            "seed_domains": seed_domains(), "ext_dest": os.environ.get("AICORE_EXT_DEST")}


def cli(argv: list[str]) -> int:
    cmd = argv[0] if argv else "launch"
    if cmd == "launch":
        r = launch()
    elif cmd == "seed":
        r = seed(main_profile(), dry="--dry-run" in argv)
        r["ok"] = r["seed"] in ("ok", "dry_run", "off", "skipped")
    elif cmd == "stop":   # 只關 AI 設定檔的 Firefox（使用者主 Firefox 不動）
        import signal
        pids = ai_pids()
        for pid in pids:
            os.kill(pid, signal.SIGTERM)
        r = {"ok": True, "stopped": pids}
    elif cmd == "status":
        r = {"ok": True, **status()}
    else:
        print(json.dumps({"ok": False, "error": f"未知指令 {cmd}（launch｜seed [--dry-run]｜status｜stop）"}, ensure_ascii=False))
        return 2
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:]))
