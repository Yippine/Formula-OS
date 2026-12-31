"""quota-ext.json 的登入範圍和原子寫入。登入檔只取檔案中繼資料。"""
import fcntl
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path


def resolve_command(name, find, agy_env):
    exe, env = find(name)
    if not exe:
        return exe, env
    if name == "agy":
        return exe, agy_env(env)
    home = Path(env["HOME"])
    codex_home = env.get("CODEX_HOME", "").rstrip("/")
    if Path(exe) == home / ".local/acct-bin/codex" and (
            env.get("CODEX_ACCOUNT") or codex_home in ("", str(home / ".codex"))):
        # 沿用 wrapper 的路由器，並固定本次查詢帳號，避免查詢途中路由表異動。
        resolver = home / ".local/libexec/account-route/acct-route"
        try:
            acct = subprocess.check_output([str(resolver)], env={**env, "ACCT": env.get("CODEX_ACCOUNT") or env.get("ACCT", "")},
                                           stderr=subprocess.DEVNULL, text=True, timeout=2).strip()
        except (OSError, subprocess.SubprocessError):
            return exe, None
        if not re.fullmatch(r"[A-Za-z0-9_-]+", acct):
            return exe, None
        env = {**env, "CODEX_ACCOUNT": acct, "CODEX_HOME": str(home / ".codex-accounts" / acct)}
    return exe, env


def login_metadata(path):
    stat = path.stat()
    return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)


def agy_login_metadata(home):
    directory = home / ".gemini/antigravity-cli"
    fields = {}
    for name in ("antigravity-oauth-token", "antigravity-oauth-token-unified"):
        try:
            fields[name] = login_metadata(directory / name)
        except FileNotFoundError:
            continue
    return fields


def cache_scope(name, command):
    _, env = command
    if not env:
        return None, None
    home = Path(env["HOME"])
    if name == "codex":
        home = Path(env.get("CODEX_HOME") or home / ".codex")
    scope = f"{name}:{hashlib.sha256(os.fsencode(home.resolve())).hexdigest()}"
    try:
        if name == "codex":
            if "CODEX_API_KEY" in env or "OPENAI_API_KEY" in env:
                return scope, None
            fields = login_metadata(home / "auth.json")
        else:
            fields = agy_login_metadata(home)
    except OSError:
        return scope, None
    return scope, hashlib.sha256(repr(fields).encode()).hexdigest() if fields else None


def read_cache(path):
    try:
        cache = json.loads(path.read_text(encoding="utf-8"))
        return cache if isinstance(cache, dict) else {}
    except (OSError, ValueError):
        return {}


def scoped_row(cache, scope, login):
    row = cache.get(scope)
    return row if isinstance(row, dict) and row.get("login") == login else {}


def save_cache(cache_path, scope, login, got):
    with (cache_path.parent / ".quota-ext.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        cache = read_cache(cache_path)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=cache_path.parent, delete=False) as tmp:
            path = Path(tmp.name)
            try:
                json.dump({**cache, scope: {**got, "login": login}}, tmp, ensure_ascii=False)
                tmp.close()
                path.replace(cache_path)
            finally:
                path.unlink(missing_ok=True)
