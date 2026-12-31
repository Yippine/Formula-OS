#!/usr/bin/env python3
"""hb_ledger — heartbeat.log 單一寫入口

定義：多方（bash >>、Python open "a"、PowerShell Add-Content）寫入 → 單一 O_APPEND ＋ fcntl.flock、一行一次 write。
規則：
  R1 所有 heartbeat.log 寫入一律走本檔（Windows 端經 9P 以過期 offset 寫入會留 NUL 洞，grep 需 -a）
  R2 PowerShell 端改用 wsl.exe 呼叫本 CLI，不再直寫 UNC 路徑
  R3 append 缺 ts 自動補；repair 去 NUL／空行（持鎖原子重寫）
架構：被 dream_addonly／dream_record／heartbeat_gate／night_digest／pulse import；CLI：`append '<json object>'`｜`append-b64 <base64>`（PowerShell 用）｜`repair`；API：append(obj)／last_event(events)／repair()；test=test_heartbeat_r02.py
流程：δ = obj(+ts) → flock → O_APPEND 單次 write；repair = flock → 去 NUL／空行 → 重寫
"""
import fcntl
import json
import os
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(HOOKS_DIR))
import aicore_paths  # noqa: E402

HEARTBEAT_LOG = aicore_paths.resolve_state_dir() / "heartbeat.log"
LOCK_PATH = HEARTBEAT_LOG.with_name("heartbeat.log.lock")


def _now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


@contextmanager
def _locked():
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(LOCK_PATH, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def append(obj: dict, path: Path = None):
    path = path or HEARTBEAT_LOG
    if "ts" not in obj:
        obj = {"ts": _now_iso(), **obj}
    data = (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
    with _locked():
        fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o644)
        try:
            os.write(fd, data)
        finally:
            os.close(fd)
    return obj


def read_rows(path: Path = None):
    """容錯讀帳本：去 NUL、略過壞行。"""
    path = path or HEARTBEAT_LOG
    try:
        raw = path.read_bytes().replace(b"\x00", b"")
    except Exception:
        return []
    rows = []
    for line in raw.decode("utf-8", errors="replace").splitlines():
        line = line.strip().lstrip("﻿")
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            continue
    return rows


def last_event(events, rows=None):
    for obj in reversed(rows if rows is not None else read_rows()):
        if obj.get("event") in events:
            return obj
    return None


def repair(path: Path = None) -> dict:
    path = path or HEARTBEAT_LOG
    with _locked():
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            return {"nul": 0, "blank": 0}
        nul = raw.count(b"\x00")
        lines = raw.replace(b"\x00", b"").split(b"\n")
        kept = [l for l in lines if l.strip()]
        blank = len(lines) - len(kept) - 1  # 末行換行後的空字串不算
        if nul == 0 and blank <= 0:
            return {"nul": 0, "blank": 0}
        tmp = path.with_name(path.name + f".tmp.{os.getpid()}")
        tmp.write_bytes(b"\n".join(kept) + b"\n")
        os.chmod(tmp, path.stat().st_mode)
        os.replace(tmp, path)
    return {"nul": nul, "blank": max(blank, 0)}


def main():
    if len(sys.argv) >= 3 and sys.argv[1] in ("append", "append-b64"):
        try:
            raw = sys.argv[2]
            if sys.argv[1] == "append-b64":
                import base64
                raw = base64.b64decode(raw).decode("utf-8-sig")
            obj = json.loads(raw)
        except Exception as e:
            print(f"hb_ledger: bad json: {e}", file=sys.stderr)
            sys.exit(2)
        append(obj)
    elif len(sys.argv) == 2 and sys.argv[1] == "repair":
        print(json.dumps(repair()))
    else:
        print(__doc__, file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
