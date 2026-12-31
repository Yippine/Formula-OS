#!/usr/bin/env python3
"""yt_store — OkFlowLaw 三份紀錄的唯一寫入口：publish/yt.review.json（通知）、publish/yt.said.json（原話）、videos/.yt-replies.json（按送出）。

LockLaw  所有讀改寫都在 locked(root) 內、取鎖後重讀；同一把鎖 videos/.yt-flow.lock（同執行緒可重入，不會自己卡自己）；寫檔＝暫存檔＋原子改名。
         等鎖有上限（hook 每次 2 秒、每個行程合計 4 秒）→ Busy；慢的事（查 transcript、算指紋）一律在鎖外先做完。
SpillLaw 拿不到鎖也不能弄丟使用者的話：原話改寫成 videos/.yt-spill/ 下的獨立檔，下一個拿到鎖的人先併入；
         併入的原話只會擋排程、不會當同意；還沒併入時 yt_gate.check 一律不放行。
"""
import contextlib
import fcntl
import json
import os
import sys
import threading
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

NOTICE = Path("publish") / "yt.review.json"
SAID = Path("publish") / "yt.said.json"
ARMS = Path("videos") / ".yt-replies.json"
LOCK = Path("videos") / ".yt-flow.lock"
SPILL = Path("videos") / ".yt-spill"
MAX_ROWS = 200
KEEP_ARMS = timedelta(hours=24)
TICK = timedelta(microseconds=1)
HOOK_WAIT, budget = 2.0, [4.0]
_held = threading.local()


class Busy(Exception):
    """等鎖逾時。"""


def read(p, default):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d if isinstance(d, type(default)) else default
    except (OSError, ValueError):
        return default


def write(p, d):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(".%s.%s.tmp" % (p.name, uuid.uuid4().hex))
    try:
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    finally:
        tmp.unlink(missing_ok=True)


def at(s):
    try:
        d = datetime.fromisoformat(str(s))
        return d if d.tzinfo else d.astimezone()
    except ValueError:
        return None


def now_(now=None):
    return now or datetime.now().astimezone()


def iso(now=None):
    return now_(now).isoformat(timespec="microseconds")


def root_of(vd):
    """videos/{系列}/resources/{slug} → root。"""
    return Path(vd).parents[3]


@contextlib.contextmanager
def locked(root, wait=None):
    """跨行程的唯一一把鎖。wait=None＝hook 用的短等待；逾時丟 Busy。"""
    p = (Path(root) / LOCK).absolute()
    held = _held.__dict__.setdefault("paths", set())
    if p in held:
        yield
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    limit = min(HOOK_WAIT, budget[0]) if wait is None else wait
    t0 = time.monotonic()
    with open(p, "a") as fh:
        while True:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() - t0 >= limit:
                    if wait is None:
                        budget[0] = max(0.0, budget[0] - limit)
                    raise Busy("等鎖逾時") from None
                time.sleep(0.02)
        if wait is None:
            budget[0] = max(0.0, budget[0] - (time.monotonic() - t0))
        held.add(p)
        try:
            _absorb(root)
            yield
        finally:
            held.discard(p)


def waiting(root):
    """等使用者看 YouTube 的片 → [(製作目錄, 通知)]。"""
    out = []
    for p in sorted((Path(root) / "videos").glob("*/resources/*/" + str(NOTICE))):
        n = read(p, {})
        if n.get("state") == "wait" and n.get("videoId"):
            out.append((p.parents[1], n))
    return out


def seen_films(root):
    return [(vd, n) for vd, n in waiting(root) if at(n.get("seen_at"))]


# ── 原話 ────────────────────────────────────────────────────────────────────────────

def key(r):
    return r.get("id") or json.dumps([r.get(k) for k in ("at", "pid", "src", "text")], ensure_ascii=False)


def add(root, row, now=None, arm=False):
    """存一句原話到每部「看過通知、還在等」的片。arm＝這句是 /session-reply，另記一次送出。拿不到鎖 → 獨立檔。"""
    films = seen_films(root)
    if not films:
        return
    row = dict(row, id=uuid.uuid4().hex)
    try:
        with locked(root):
            _add(root, row, now_(now), arm)
    except Busy:
        write(Path(root) / SPILL / (row["id"] + ".json"),
              {"row": dict(row, spill=True), "now": iso(now), "arm": arm, "films": [[vd.name, n["videoId"]] for vd, n in films]})


def _add(root, row, now, arm, only=None):
    """（鎖內）對話框的話照收到的順序排：時鐘往回跳也不會排到前一句之前。卷軸原話用按送出的時刻。"""
    films = [(vd, n, read(vd / SAID, [])) for vd, n in seen_films(root) if only is None or [vd.name, n["videoId"]] in only]
    if not films:
        return
    batch = row.get("batch")
    if not batch:
        marks = [at(n["seen_at"]) for _, n, _r in films] + [at(r.get("at")) for _, _n, rows in films for r in rows]
        now = max([now] + [t + TICK for t in marks if t])
    for vd, n, rows in films:
        if batch and (now <= at(n["seen_at"]) or any(r.get("src") == row.get("src") for r in rows)):
            continue
        rows.append(dict(row, at=iso(now), videoId=n["videoId"]))
        rows.sort(key=lambda r: at(r.get("at")) or now)
        write(vd / SAID, rows[-MAX_ROWS:])
    if arm:
        arms = [a for a in read(Path(root) / ARMS, []) if (at(a.get("at")) or now) > now - KEEP_ARMS]
        write(Path(root) / ARMS, arms + [{"id": row["id"], "pid": row.get("pid"), "tp": row.get("tp"), "at": iso(now), "human": False}])


def spilled(root):
    return sorted((Path(root) / SPILL).glob("*.json"))


def _absorb(root):
    for p in spilled(root):
        d = read(p, {})
        if isinstance(d.get("row"), dict):
            _add(root, d["row"], at(d.get("now")) or now_(), bool(d.get("arm")), d.get("films"))
        else:       # 讀不懂的也當成有話沒聽清楚
            _add(root, {"id": p.stem, "text": "", "cut": True, "human": False, "spill": True}, now_(), False)
        p.unlink(missing_ok=True)


def edit(root, p, fn, wait=None):
    """鎖內重讀 p → fn(現值) → 有變才寫。"""
    with locked(root, wait):
        old = read(p, [])
        new = fn([dict(r) for r in old])
        if new != old:
            write(p, new)


def warn(msg):
    print("⚠ " + msg, file=sys.stderr)
