"""定義：主工作樹共用任務帳的項目認領。
規則：可執行項才可領取；持有人釋放，或憑原行程退出證據及認領編號換手。
架構：沿用 tasklist_io 的鎖與認領檢查。test=tests/test_item_claim.py
流程：定位項目 → 檢查意圖與持有人 → 鎖內更新。
"""
import argparse
import copy
import hashlib
import json
import os
import re
import uuid
from pathlib import Path
import subprocess
import sys

import tasklist_io as io


def task_path(task):
    if not task or task in (".", "..") or Path(task).name != task:
        raise ValueError("需要 task slug")
    result = subprocess.check_output(
        ["git", "worktree", "list", "--porcelain", "-z"]
    ).split(b"\0", 1)[0].decode()
    root = Path(result.removeprefix("worktree "))
    path = root / ".ai-core" / "tasks" / task / "TASKLIST.json"
    if not path.is_file():
        raise ValueError(f"主工作樹找不到任務 {task}")
    return str(path.resolve())


def _scope(seat):
    return hashlib.sha256(json.dumps(seat._proc_scope()).encode()).hexdigest()


def _home(host):
    if host == "claude":
        return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").resolve()
    if host == "codex":
        return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve()


def _home_id(host):
    return hashlib.sha256(os.fsencode(str(_home(host)))).hexdigest()


def _registrations(directory):
    """整份登記只讀一次。壞檔、無法觀測或列表變動都不能用來證明離線。"""
    def entries():
        return {p: p.stat() for p in directory.iterdir() if p.suffix == ".json"}

    before = entries()
    rows = []
    for path, meta in before.items():
        if not meta.st_mode & 0o444 or path.is_symlink():
            raise ValueError("登記不可查驗")
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("登記格式不明")
        sid, pid = data.get("sessionId"), data.get("pid")
        if not isinstance(sid, str) or not sid.strip() or type(pid) is not int or pid <= 0:
            raise ValueError("登記不完整")
        rows.append((sid, pid, data.get("procStart")))
    after = entries()
    if before.keys() != after.keys() or any(
            not os.path.samestat(st, after[p]) or st.st_mtime_ns != after[p].st_mtime_ns
            for p, st in before.items()):
        raise ValueError("登記變動中")
    return rows


def _codex_fds(seat, sid):
    """另查無控制終端、背景及由其他程序啟動的同一對話，不讀逐字稿內容。"""
    suffix = "-" + sid + ".jsonl"
    try:
        for proc in seat.PROC.iterdir():
            if not proc.name.isdecimal():
                continue
            try:
                if proc.stat().st_uid != os.geteuid():
                    continue
                comm, fields = seat._proc_stat(proc.name)
                if not re.fullmatch(r"codex(?:-[\w.-]+)?", comm):
                    continue
                for fd in (proc / "fd").iterdir():
                    name = Path(os.readlink(fd)).name.removesuffix(" (deleted)")
                    if name.startswith("rollout-") and name.endswith(suffix):
                        return "online"
                if seat._proc_stat(proc.name)[1][19] != fields[19]:
                    return "unknown"
            except FileNotFoundError:
                if proc.exists():
                    return "unknown"
    except (IndexError, ValueError, OSError):
        return "unknown"
    return "offline"


def _process(seat, host):
    try:
        near = seat.nearest_host()
        if near and near[0] == host and not seat.sandboxed():
            record = {"pid": near[1], "start": near[2], "scope": _scope(seat), "home_id": _home_id(host)}
            if host == "claude":
                directory = _home(host) / "sessions"
                try:
                    meta = directory.stat()
                    rows = _registrations(directory)
                    sid = seat.resolve()[1]
                    if any(name == sid and pid == near[1] and start in (None, str(near[2]))
                           for name, pid, start in rows):
                        record["registry"] = [meta.st_dev, meta.st_ino]
                except (OSError, ValueError):
                    # 仍可證明行程身分，登記證據交由重認領時核對。
                    pass
            if host == "codex":
                info = seat.host_info(seat.resolve()[1]) or {}
                record["interactive"] = bool(info.get("window_scope") and info.get("pid") == near[1])
            return record
    except (AttributeError, OSError, ValueError):
        pass
    return None


def _session_state(seat, owner):
    host, sid, proc = owner["host"], owner["session"], owner["process"]
    if not sid or host not in ("claude", "codex") or proc.get("home_id") != _home_id(host):
        return "unknown"
    home = _home(host)
    if host == "claude":
        directory = home / "sessions"
        meta = directory.stat()
        states = set()
        for name, pid, start in _registrations(directory):
            if name != sid:
                continue
            if (pid == proc["pid"] and start == str(proc["start"])
                    and isinstance(start, str) and re.fullmatch(r"[1-9][0-9]*", start)):
                # 只排除與原認領完全相符、現已被別的行程重用的舊登記。
                seen = seat._stat(pid)
                if seen and re.fullmatch(r"[1-9][0-9]*", str(seen[2])) and int(seen[2]) > int(start):
                    continue
            states.add(seat.pid_presence(pid))
        if "online" in states:
            return "online"
        if "unknown" in states or proc.get("registry") != [meta.st_dev, meta.st_ino]:
            return "unknown"
        return "offline"
    if proc.get("interactive") is not True or not (home / "sessions").is_dir():
        return "unknown"
    info = dict(proc, name=host, home=str(home), window_scope=seat._proc_scope())
    status = seat.presence(sid, info)[0]
    return _codex_fds(seat, sid) if status == "offline" else status


def probe(seat, owner):
    proc = owner.get("process") if isinstance(owner, dict) else None
    try:
        if not proc or seat.sandboxed() or proc["scope"] != _scope(seat):
            return "unknown"
        pid, start = proc["pid"], proc["start"]
        if type(pid) is not int or pid <= 0 or not str(start).isdigit():
            return "unknown"
        seen = seat._stat(pid)
        if seen and str(start) == str(seen[2]):
            return "online"
        if not seen and seat.pid_presence(pid) != "offline":
            return "unknown"
        status = _session_state(seat, owner)
        if status == "offline":
            return "pid_reused" if seen else "exited"
        return "online" if status == "online" else "unknown"
    except (AttributeError, KeyError, OSError, ValueError, TypeError, ImportError, RuntimeError):
        pass
    return "unknown"


def operate(path, iid, action, acs=None, evidence=None, expected=None):
    def read(data):
        return io.find(data["items"], iid)

    if action == "show":
        return read(io.load(path)[0]).get("claim")
    seat = io._sessions_hook("host_seat")
    if not seat:
        raise ValueError("缺 sessions-contract")
    if action == "probe":
        owner = read(io.load(path)[0]).get("claim")
        return {"owner": owner, "state": probe(seat, owner)}
    host, sid = seat.resolve()
    if not sid:
        raise ValueError("缺本窗編號")

    def owns(owner):
        return owner and (owner["host"], owner["session"]) == (host, sid)

    if action == "check":
        owner = read(io.load(path)[0]).get("claim")
        if not owns(owner):
            raise ValueError(f"本窗未認領，現任 {owner}")
        return owner

    def recover(item, owner):
        if not isinstance(owner, dict) or not expected or owner.get("id") != expected or owns(owner):
            raise ValueError("認領已變動、缺編號或仍為本窗")
        if not (evidence or "").strip():
            raise ValueError("需 --evidence 說明停工與接手依據")
        state = probe(seat, owner)
        if state not in ("exited", "pid_reused"):
            raise ValueError(f"無法確認原行程已退出：{state}")
        item.setdefault("claim_history", []).append(dict(
            owner, recovered_by={"host": host, "session": sid, "acs": acs},
            released_at=io.now_iso(), evidence=evidence, state=state))

    transfer = None

    def change(data):
        nonlocal transfer
        item = read(data)
        owner = item.get("claim")
        if action in ("claim", "recover"):
            if item.get("intent", "run") != "run":
                raise ValueError("入帳意圖尚未允許派工")
            if not acs or any(c.isspace() for c in acs):
                raise ValueError("需要 --acs")
            if action == "recover":
                recover(item, owner)
            elif owner:
                if owns(owner) and acs == owner["acs"]:
                    current = _process(seat, host)
                    old = owner.get("process")
                    if (host == "claude" and current and old and "registry" in old
                            and "registry" not in current and all(
                                current[k] == old.get(k) for k in ("pid", "start", "scope", "home_id"))):
                        current["registry"] = old["registry"]
                    if current != old:
                        owner["process"] = current
                        owner.setdefault("id", uuid.uuid4().hex)
                        return
                    raise AlreadyOwned(owner)
                raise ValueError(f"已有人認領 {owner}")
            if action == "claim" and item.get("status") not in ("pending", "in_progress"):
                raise ValueError("只可認領待辦或進行中項目")
            # 撤銷許可只會改為 false，既有外派仍可能在跑。未登記者不讀使用者帳。
            if "offline_ok" in item:
                worker = io._sessions_hook("offline_dispatch_worker")
                if not worker:
                    raise ValueError("缺離線派工檢查")
                worker.check_manual_claim(path, item["id"])
            item["claim"] = dict(host=host, session=sid, acs=acs, at=io.now_iso(),
                                 id=uuid.uuid4().hex, process=_process(seat, host))
            if item["status"] == "pending":
                io.op_set(data, iid, {"status": "in_progress"})
            if action == "recover":
                transfer = (io._key(item, 0), owner, [copy.deepcopy(item)])
        elif action == "release":
            if not owns(owner) or not (evidence or "").strip():
                raise ValueError("限現任釋放，--evidence 填提交、PR 或交接原因")
            item.setdefault("claim_history", []).append(
                dict(item.pop("claim"), released_at=io.now_iso(), evidence=evidence)
            )
        else:
            raise ValueError(action)

    try:
        return read(io.update(path, change, reorder=True, _claim_op=lambda: transfer or True)).get("claim")
    except AlreadyOwned as same:
        return same.args[0]


class AlreadyOwned(Exception):
    """同一窗重試時保持原時間與檔案內容。"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task")
    parser.add_argument("item")
    parser.add_argument("action", choices=("claim", "release", "check", "show", "probe", "recover"))
    parser.add_argument("--expected")
    parser.add_argument("--acs")
    parser.add_argument("--evidence")
    args = parser.parse_args()
    try:
        result = operate(task_path(args.task), args.item, args.action, args.acs, args.evidence, args.expected)
        print(json.dumps(result, ensure_ascii=False))
    except (KeyError, ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
