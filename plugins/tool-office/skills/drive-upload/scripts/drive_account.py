#!/usr/bin/env python3
"""drive_account.py — 雲端登入帳號（AccountLaw）：容量算檔案擁有者，所以每個雲端目錄用哪個帳號操作寫在登記表，不寫死。
drive-folders.json 頂層 `gws_config_dir`＝預設，`folders.{key}.gws_config_dir`＝該目錄覆寫（皆為 gws 的設定目錄，可用 ~）。
所有 gws 子行程一律 env=gws_env()；逐目錄動作包 `with account(entry):`。兩處都沒寫 → 沿用外層環境（原行為）。
背景觸發的 PATH 可能沒有 gws（261225 reconcile 找不到指令）→ 補上 nvm 底下有 gws 的 bin。"""
import contextlib
import json
import os
import shutil
from pathlib import Path

FIELD = "gws_config_dir"
_STACK = []


def _default():
    import drive_upload as D
    try:
        return D.load_registry().get(FIELD)
    except (AttributeError, json.JSONDecodeError):
        return None


@contextlib.contextmanager
def account(entry):
    """這段期間的 gws 一律用該登記的帳號；登記沒寫欄位 → 用登記表預設。"""
    _STACK.append((entry or {}).get(FIELD))
    try:
        yield
    finally:
        _STACK.pop()


def for_folders(fs, keys):
    """第一個查得到的登記（帳本 folders 欄 → account 用）。"""
    return next((fs[k] for k in keys or () if k in (fs or {})), None)


def _with_gws_path(path):
    if shutil.which("gws", path=path):
        return path
    hits = sorted((p for p in Path.home().glob(".nvm/versions/node/*/bin/gws") if p.exists()), key=lambda p: p.stat().st_mtime, reverse=True)
    return os.pathsep.join([str(hits[0].parent)] + ([path] if path else [])) if hits else path


def gws_env():
    """gws 子行程環境。設定的目錄不存在 → 拋例外：退回別的帳號會把容量算錯人、也搬不動檔案。"""
    env = dict(os.environ)
    env["PATH"] = _with_gws_path(env.get("PATH", ""))
    d = (_STACK[-1] if _STACK else None) or _default()
    if d:
        p = Path(d).expanduser()
        if not p.is_dir():
            raise RuntimeError("登記表指定的 gws 帳號目錄不存在：%s（先跑 account-gws-setup 或改 drive-folders.json 的 %s）" % (d, FIELD))
        env["GOOGLE_WORKSPACE_CLI_CONFIG_DIR"] = str(p)
        if p.parent.name == ".gws-accounts":   # 具名帳號以檔案金鑰登入（account-gws-setup）；少設時 gws 可能刪掉解不開的憑證
            env["GOOGLE_WORKSPACE_CLI_KEYRING_BACKEND"] = "file"
    return env
