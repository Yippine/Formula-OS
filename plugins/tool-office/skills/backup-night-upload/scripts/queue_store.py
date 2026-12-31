"""佇列讀寫（SizeLaw 拆檔）。夜裡上傳程式跑著時，白天的 add／reset 也會改同一份 queue.json：
存檔前在鎖內重讀磁碟，只覆寫「這次真的改到的批」，別人新加、重排、重設的批都保留。"""
from __future__ import annotations

import contextlib
import json
import os
import time
from pathlib import Path

from nu_common import atomic_write

LOCK_WAIT_S = 15
LOCK_STALE_S = 60   # 鎖只包一次讀寫（毫秒級），逾 60 秒＝持鎖者當掉


def load_queue(path) -> dict:
    p = Path(path)
    if not p.exists():
        return {"batches": []}
    return json.loads(p.read_text(encoding="utf-8"))


@contextlib.contextmanager
def queue_lock(path):
    """O_EXCL 鎖檔（不用 fcntl，Windows 通用）。"""
    lk = Path(str(path) + ".lk")
    lk.parent.mkdir(parents=True, exist_ok=True)
    end = time.monotonic() + LOCK_WAIT_S
    while True:
        try:
            os.close(os.open(lk, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            with contextlib.suppress(OSError):
                if time.time() - lk.stat().st_mtime > LOCK_STALE_S:
                    lk.unlink()
                    continue
            if time.monotonic() > end:
                raise RuntimeError(f"佇列被鎖住逾 {LOCK_WAIT_S} 秒：{lk}")
            time.sleep(0.05)
    try:
        yield
    finally:
        lk.unlink(missing_ok=True)


def merge_batches(disk: list, mine: list, touched) -> list:
    """以磁碟順序為準：touched 用記憶體版，其餘用磁碟版；touched 但磁碟沒有的補在最後。"""
    mem = {b["id"]: b for b in mine if b["id"] in touched}
    out = [mem.pop(b["id"], b) for b in disk]
    return out + list(mem.values())


def save_queue(path, q: dict, touched=None) -> None:
    """touched＝這次改到的批 id：只寫這幾批，q 同步成合併後的最新佇列。None＝整份覆寫。"""
    with queue_lock(path):
        if touched is not None and Path(path).exists():
            q["batches"][:] = merge_batches(load_queue(path)["batches"], q["batches"], set(touched))
        atomic_write(Path(path), json.dumps(q, ensure_ascii=False, indent=2) + "\n")
