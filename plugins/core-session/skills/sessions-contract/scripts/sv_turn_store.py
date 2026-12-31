"""turn 取號鎖、落檔與帳本寫入。由 sv_autodecide 共用既有的取號與原子寫入原語。"""
import contextlib
import fcntl
import json
import os
import re
import time
from uuid import uuid4

import host_seat
import sv_autodecide as _a


@contextlib.contextmanager
def _card_lock(path, *, timeout=None, mode=0o644):
    flags = os.O_RDWR | os.O_CREAT
    if timeout is not None:
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, mode)
    try:
        if timeout is None:
            fcntl.flock(fd, fcntl.LOCK_EX)
        else:
            deadline = time.monotonic() + timeout
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise RuntimeError("ACS %s 等待 %s 逾時，請稍後重試" % (path.parent.name, path.name)) from None
                    time.sleep(min(0.05, remaining))
        yield
    finally:
        os.close(fd)


def _turn_entry(idx, rel, created, role, kind, writer, me, model, sup, paired):
    if kind == "writer":
        entry = {"index": idx, "writer": writer, "path": rel, "created": created}
    elif paired is None:
        entry = {"index": idx, "user": None, "ai": rel, "created": created, "role": role}
    else:
        entry = dict(paired)
        entry.update(ai=rel, role=role)
    host = host_seat.resolve()[0]
    if paired is None:
        entry["host"] = host
    else:
        entry.update(ai_host=host, ai_ccs=me)
    if kind == "ai" and sup:
        entry["supersedes"] = sup   # RepeatGate：卷軸據此移出被取代的舊輪
    if me and "ccs" not in entry:   # 無作者欄的舊半步沿用原本補值行為
        entry["ccs"] = me
    if kind == "ai" and model:
        entry["model"] = model
    return entry


def _turn_slot(acs_dir, tdir, turns, paired):
    if paired is not None and not (tdir / ("%03d-ai.md" % int(paired["index"]))).exists():
        return int(paired["index"]), paired
    return _a._tw_global_max(acs_dir, turns) + 1, None


def _publish_receipted_turn(path, content, staging=None):
    """寫完整才以硬連結發布；送件收據保留 staging 到 written 落盤，供中斷後比對。"""
    temporary = staging or path.with_name(".turn-%s.tmp" % uuid4().hex)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        try:
            os.link(temporary, path)
        except FileExistsError:
            return False
        return True
    finally:
        if staging is None:
            temporary.unlink()


def _write_numbered_turn(acs_dir, tdir, suffix, idx, paired, entry_for, settle, apply, before_write, staging=None):
    while True:
        while paired is None and tdir.is_dir() and any(tdir.glob("%03d-*" % idx)):
            idx += 1
        path = tdir / ("%03d-%s.md" % (idx, suffix))
        rel = path.relative_to(acs_dir).as_posix()
        if not apply:
            return path, idx, rel, None, None
        entry = entry_for(idx, rel)
        if before_write is not None:
            content = settle(idx)
            before_write(entry, content)
        tdir.mkdir(parents=True, exist_ok=True)
        if before_write is not None:
            if not _publish_receipted_turn(path, content, staging):
                reason = "配對檔已存在" if paired is not None else "預定 turn 檔已存在"
                raise RuntimeError("%s：%s" % (reason, rel))
            return path, idx, rel, entry, content
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            if paired is not None:
                raise RuntimeError("配對檔已存在：%s" % rel)
            idx += 1
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            content = settle(idx)
            f.write(content if content.endswith("\n") else content + "\n")
        return path, idx, rel, entry, content


def _write_turn_ledger(acs_dir, ledger, created):
    tc = _a._tw_global_max(acs_dir, ledger["turns"])
    ledger.update(turn_count=tc, generated_at=created)
    _a._atomic_write(acs_dir / "SESSIONLIST.json", json.dumps(ledger, ensure_ascii=False, indent=2) + "\n")
    return tc


def _write_turn_count(acs_dir, tc, created, *, ensure=False):
    path = acs_dir / "SESSION.md"
    md = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n.*?\n---", md, re.S)
    if m:
        fm = m.group(0)
        fm = re.sub(r"(?m)^modified:.*$", lambda _: "modified: %s" % created, fm, count=1)
        fm, replaced = re.subn(r"(?m)^turn_count:.*$", lambda _: "turn_count: %d" % tc, fm, count=1)
        if ensure and not replaced:
            fm = fm[:-3] + "turn_count: %d\n---" % tc
        _a._atomic_write(path, fm + md[m.end():])
