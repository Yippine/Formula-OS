#!/usr/bin/env python3
"""fos_update — 他機（非 FOS 開發機）的 Formula-OS 更新入口（261113，plugin-migration 卡 turn 363）。

只用官方 `claude plugin` CLI＋使用者層 settings.json，不讀 KC、不碰 repo；設定目錄見 claude_config_dir（多人機依帳號）：
  status            唯讀：marketplace 來源、自動更新開關、已裝／落後／未裝／已下架
  run               marketplace update → 已裝包逐一 update（沿用原 scope）→ 未裝包 install --scope user（GlobalLaw）；
                    外掛庫已下架的包只標明、不更新也不移除，不算失敗
  auto on|off       寫 {設定目錄}/settings.json extraKnownMarketplaces.formula-os.autoUpdate（啟動時自動更新）

DevGuard：marketplace 來源為 directory 且該目錄是 git 工作樹（＝FOS 開發機）→ 拒跑，改用 /formula-os-deploy；--force 可越過。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

MP = "formula-os"
HOME = Path(os.environ.get("HOME", "~")).expanduser()
ROUTES = HOME / ".account-routes"
ACCOUNTS = HOME / ".claude-accounts"


# 路由表讀法＝acct-route（正本：account-route-setup/scripts/acct-route；各包要能單獨安裝，故各留一份，改動須同步）
# 空白＝bash [[:space:]] 在 UTF-8 語系的集合（含全形空白 U+3000；不含 U+00A0、U+0085，故不能用 \s 或 .split()）
_WS = " \t\r\f\v\u1680\u2000-\u2006\u2008-\u200a\u2028\u2029\u205f\u3000"
_ROUTE_COMMENT_RE = re.compile(rf"^(.*[^{_WS}])[{_WS}]+#.*$", re.S)
_ROUTE_LINE_RE = re.compile(rf"^(.*[^{_WS}])[{_WS}]+([^{_WS}]+)$", re.S)
_ROUTE_NAME_RE = re.compile(r"[A-Za-z0-9_-]+")


def _route_account(ref: Path, routes: Path = ROUTES) -> str | None:
    """AccountDirLaw 路由表（<目錄前綴> <帳號>）→ ref 所屬帳號；無符合 → None。帳號＝最後一欄，前綴可含空白、可加引號；
    最長前綴勝、同長取先出現者；前綴為 / 或家目錄本身＝過寬，略過。同 fos_deploy_base._route_account。"""
    home = os.path.expanduser("~").rstrip("/")
    home_real = os.path.realpath(home or "/").rstrip("/")
    cwd = os.path.realpath(ref).rstrip("/") + "/"
    best, best_len = None, -1
    for line in routes.read_bytes().replace(b"\0", b"").decode("utf-8").split("\n"):   # 不轉換換行：單獨的 CR 是行內空白
        line = re.sub(rf"^[{_WS}]+|[{_WS}]+$", "", line)
        if not line or line.startswith("#"):
            continue
        m = _ROUTE_COMMENT_RE.match(line)
        m = _ROUTE_LINE_RE.match(m.group(1) if m else line)
        if not m:
            continue
        pre, acct = m.groups()
        if len(pre) >= 2 and pre[0] == pre[-1] and pre[0] in "\"'":
            pre = pre[1:-1]
        if pre == "~" or pre.startswith("~/"):
            pre = home + pre[1:]
        raw, real = pre.rstrip("/"), os.path.realpath(pre).rstrip("/")
        if not raw or not real or raw == home or real == home_real:
            continue   # 過寬：等於全機預設帳號
        n = max((len(p) for p in (real, raw) if cwd.startswith(p + "/")), default=-1)
        if n > best_len and _ROUTE_NAME_RE.fullmatch(acct):
            best, best_len = acct, n
    return best


def claude_config_dir(ref: Path | None = None, env: dict | None = None) -> Path:
    """Claude Code 使用者層設定目錄（261215）：
    ① CLAUDE_CONFIG_DIR（多人機 cc 啟動時已依目錄設好）→ ② ~/.account-routes 依 ref（預設 cwd）查帳號 → ~/.claude-accounts/{帳號}
    → ③ 無路由表（單人機，如 FOS 開發機）→ ~/.claude。有路由表卻查無帳號／帳號目錄不存在 → 拒跑（不落回他人或共用的 ~/.claude）。"""
    env = os.environ if env is None else env
    v = env.get("CLAUDE_CONFIG_DIR")
    if v:
        return Path(v).expanduser()
    if ROUTES.is_file():
        ref = Path(ref or os.getcwd())
        acct = _route_account(ref)
        if not acct:
            sys.exit(f"多人機（{ROUTES} 存在）但 {ref} 不在任何帳號目錄下：請在自己的 repo 目錄執行，或設 CLAUDE_CONFIG_DIR")
        d = ACCOUNTS / acct
        if not d.is_dir():
            sys.exit(f"帳號 {acct} 的設定目錄 {d} 不存在：先跑 /account-cc-setup")
        return d
    return HOME / ".claude"


CONFIG = claude_config_dir()
os.environ.setdefault("CLAUDE_CONFIG_DIR", str(CONFIG))   # 子程序 claude plugin 同帳號
PLUGINS = CONFIG / "plugins"
SETTINGS = CONFIG / "settings.json"


def _claude(*args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    exe = shutil.which("claude")
    if not exe:
        sys.exit("找不到 claude 指令（PATH）")
    return subprocess.run([exe, "plugin", *args], capture_output=True, text=True, timeout=timeout)


def _load(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def marketplace_entry() -> dict:
    return _load(PLUGINS / "known_marketplaces.json").get(MP, {})


def is_dev_machine(entry: dict) -> bool:
    src = entry.get("source", {})
    if src.get("source") != "directory":
        return False
    return (Path(src.get("path", "")) / ".git").exists()


def manifest_versions(entry: dict) -> dict[str, str]:
    loc = entry.get("installLocation")
    if not loc:
        return {}
    m = _load(Path(loc) / ".claude-plugin" / "marketplace.json")
    return {p.get("name"): p.get("version", "") for p in m.get("plugins", []) if p.get("name")}


def inventory() -> tuple[list[dict], list[str]]:
    r = _claude("list", "--json", "--available", timeout=120)
    if r.returncode != 0:
        sys.exit(f"claude plugin list 失敗：{r.stderr.strip()[:300]}")
    d = json.loads(r.stdout or "{}")
    inst = [x for x in d.get("installed", []) if str(x.get("id", "")).endswith(f"@{MP}")]
    avail = []
    for x in d.get("available", []):
        pid = x.get("id") or x.get("pluginId") or ""
        if not pid and x.get("name") and x.get("marketplaceName") == MP:
            pid = f"{x['name']}@{MP}"
        if pid.endswith(f"@{MP}"):
            avail.append(pid)
    return inst, sorted(set(avail))


def delisted(inst: list[dict], ver: dict[str, str]) -> list[dict]:
    """已裝但外掛庫清單已無此包（下架或改名）。清單讀不到（空）→ 無從判斷，回空，照常更新由 CLI 報錯。"""
    return [x for x in inst if x["id"].split("@")[0] not in ver] if ver else []


def auto_state() -> bool | None:
    decl = _load(SETTINGS).get("extraKnownMarketplaces", {}).get(MP, {})
    if "autoUpdate" in decl:
        return bool(decl["autoUpdate"])
    v = marketplace_entry().get("autoUpdate")
    return None if v is None else bool(v)


def cmd_status(_a) -> int:
    e = marketplace_entry()
    if not e:
        print(f"未加入 {MP} marketplace：先依 FOS README〈Install〉加入 marketplace")
        return 2
    inst, missing = inventory()
    ver = manifest_versions(e)
    behind = [f"{x['id']} {x.get('version')}→{ver[n]}" for x in inst
              if (n := x["id"].split("@")[0]) in ver and ver[n] and ver[n] != x.get("version")]
    src = e.get("source", {})
    print(json.dumps({
        "marketplace": src.get("repo") or src.get("path") or src.get("url"),
        "dev_machine": is_dev_machine(e),
        "auto_update": auto_state(),
        "last_marketplace_refresh": e.get("lastUpdated"),
        "installed": len(inst),
        "behind": behind,
        "not_installed": missing,
        "delisted": [f"{x['id']} {x.get('version')}" for x in delisted(inst, ver)],
        "hint": "run 一次補齊；auto on 之後每次啟動 Claude Code 自動更新已裝包",
    }, ensure_ascii=False, indent=1))
    return 0


def cmd_run(a) -> int:
    e = marketplace_entry()
    if not e:
        print(f"未加入 {MP} marketplace：先依 FOS README〈Install〉加入 marketplace")
        return 2
    if is_dev_machine(e) and not a.force:
        print("本機是 FOS 開發機（marketplace 指向 git 工作樹）→ 請用 /formula-os-deploy global；要硬跑加 --force")
        return 3
    steps: list[tuple[str, int, str]] = []

    def do(label: str, *args: str) -> None:
        if a.dry_run:
            steps.append((label, 0, "dry-run: claude plugin " + " ".join(args)))
            return
        r = _claude(*args)
        steps.append((label, r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1:][0] if (r.stdout + r.stderr).strip() else ""))

    do("marketplace", "marketplace", "update", MP)
    inst, missing = inventory()
    gone = delisted(inst, manifest_versions(marketplace_entry()))   # 刷新後重讀
    for x in inst:
        if x in gone:
            continue
        do(x["id"], "update", x["id"], "--scope", x.get("scope") or "user")
    if not a.no_install_missing:
        for pid in missing:
            do(pid, "install", pid, "--scope", "user")
    bad = [s for s in steps if s[1] != 0]
    for s in steps:
        print(f"{'OK ' if s[1] == 0 else 'ERR'} {s[0]}: {s[2][:160]}")
    for x in gone:
        print(f"下架 {x['id']}: 外掛庫已沒有這包，本機保留 {x.get('version')}（未更新、未移除）；"
              f"不用了可自行執行 claude plugin uninstall {x['id']} --scope {x.get('scope') or 'user'}")
    print(f"共 {len(steps)} 步，失敗 {len(bad)}，已下架 {len(gone)}；已開的 Claude Code 視窗需重開（或 /reload-plugins）才生效")
    return 1 if bad else 0


def cmd_auto(a) -> int:
    e = marketplace_entry()
    if not e:
        print(f"未加入 {MP} marketplace：先依 FOS README〈Install〉加入 marketplace")
        return 2
    want = a.state == "on"
    if want and is_dev_machine(e) and not a.force:
        print("FOS 開發機不開啟動自動更新（全域更新由 /formula-os-deploy auto-update 的安靜窗判定）；要硬開加 --force")
        return 3
    s = _load(SETTINGS) if SETTINGS.exists() else {}
    ekm = s.setdefault("extraKnownMarketplaces", {})
    decl = ekm.setdefault(MP, {})
    decl.setdefault("source", e.get("source"))
    if decl.get("autoUpdate") == want:
        print(f"autoUpdate 已是 {a.state}，未改動")
        return 0
    if a.dry_run:
        print(f"dry-run：將設 {SETTINGS} extraKnownMarketplaces.{MP}.autoUpdate={want}")
        return 0
    if SETTINGS.exists():
        shutil.copy2(SETTINGS, SETTINGS.with_name(f"settings.json.bak-{time.strftime('%y%m%d-%H%M%S')}"))
    decl["autoUpdate"] = want
    tmp = SETTINGS.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(s, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, SETTINGS)
    print(f"已設 autoUpdate={want}（已備份原 settings.json）；下次啟動 Claude Code 起生效")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fos_update", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("status")
    r = sub.add_parser("run")
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--no-install-missing", action="store_true")
    r.add_argument("--force", action="store_true")
    au = sub.add_parser("auto")
    au.add_argument("state", choices=["on", "off"])
    au.add_argument("--dry-run", action="store_true")
    au.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    return {"status": cmd_status, "run": cmd_run, "auto": cmd_auto, None: cmd_status}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
