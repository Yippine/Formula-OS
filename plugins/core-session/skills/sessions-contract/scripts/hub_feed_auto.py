#!/usr/bin/env python3
"""hub_feed_auto.py — TASKLIST 一寫，背景更新首頁檔（i71；hub_feed 的背景入口）。

定義：kick(TASKLIST 路徑)＝找出已在用首頁的中心，各留一張更新單並開一個背景行程；run(中心)＝等停手後重產首頁，直到沒有新單。
規則：沒產過首頁的中心不動（第一次由人產）；中心設定 scroll.home.auto=false＝不自動；同一中心只有一個背景行程；
  首頁檔最後一次變動（你存檔或上次重產）未滿 gap 秒不寫，免得邊看邊跳；檔上有任何手改就收單停手。
  失敗不影響 TASKLIST 寫入：錯誤記在 .scroll-feed-auto.json，更新單留著，下次寫入再試。
架構：task-update/scripts/tasklist_io.py 寫完呼叫 kick；搜尋檔不自動重產（它是你查的那一刻的結果）。test=tests/test_hub_feed_auto.py
"""
import fcntl
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REQ, LOCK, LOG, BOOK = ".scroll-feed.req", ".scroll-feed-auto.lock", ".scroll-feed-auto.json", ".scroll-feed-home.json"
QUIET, GAP, POLL, LIFE = 20, 300, 5, 3600


def _inside(p, d):
    return Path(d).resolve() in Path(p).resolve().parents


def centers(tasklist, home=None):
    """在用首頁的中心。暫存目錄裡的 TASKLIST（測試、沙箱）不牽動真的中心。"""
    root = Path(home or Path.home() / ".ai-core")
    tmp = tempfile.gettempdir()
    if _inside(tasklist, tmp) and not _inside(root, tmp):
        return []
    from sv_config import PP

    out = {}
    for h in PP.hub_identities(root):
        if h.acs and (not h.system or h.formal):
            d = root / "sessions" / h.acs
            if (d / BOOK).is_file():
                out.setdefault(h.hub, d)
    return sorted(out.items())


def missing(acs_dir, tasklist, home=None):
    """這張卡在首頁上缺白話的項目 → [{id, title, keys}]（develop-enter 用；只讀）。沒在用首頁的中心不查。"""
    import hub_feed as hf
    out = {}
    for hub, d in centers(tasklist, home):
        for r in hf.run(d, hub, "task-missing", ["9999"])["items"]:
            if r["uid"].split("#")[0] == Path(acs_dir).name:
                out[r["id"]] = {"id": r["id"], "title": str(r["title"] or "")[:60], "keys": r["keys"]}
    return list(out.values())


def kick(tasklist, home=None, spawn=None):
    """→ 開了背景行程的中心名。"""
    hit = []
    for hub, d in centers(tasklist, home):
        (d / REQ).touch()
        (spawn or _spawn)(hub, d)
        hit.append(hub)
    return hit


def _spawn(hub, center):
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), hub, str(center)], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def _wait(center, now):
    """還要等幾秒才可以寫。"""
    def left(name, keep):
        try:
            return keep - (now - (center / name).stat().st_mtime)
        except OSError:
            return 0
    return max(left(REQ, QUIET), left("SCROLL-HOME.md", GAP), 0)


def _render(hub, center):
    import hub_feed as hf
    if hf.pref(hub).get("auto") is False:
        return {"result": "off"}
    out = hf.run(center, hub, "home", [], apply=True, auto=True)
    return {k: out[k] for k in ("result", "why", "blocks", "waiting", "missing_plain") if k in out}


def _log(center, row):
    import fsio
    fsio._atomic_write(str(center / LOG), json.dumps(dict(row, ts=time.strftime("%Y-%m-%dT%H:%M:%S%z")), ensure_ascii=False))


def run(hub, center, render=_render, sleep=time.sleep, clock=time.time):
    """單一背景行程。→ 重產幾次｜None＝別的行程正在顧。"""
    center, n, end = Path(center), 0, clock() + LIFE
    while (center / REQ).exists():
        with open(center / LOCK, "a+", encoding="utf-8") as fh:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return n or None
            while (center / REQ).exists():
                left = _wait(center, clock())
                if left > 0:
                    if clock() > end:
                        return n
                    sleep(min(left, POLL))
                    continue
                (center / REQ).unlink(missing_ok=True)   # 先收單再產：產的途中又有人寫，會留下新單
                try:
                    row = render(hub, center)
                except Exception as e:  # noqa: BLE001 — 背景行程沒有人看輸出，寫進紀錄檔
                    row = {"result": "error", "why": repr(e)[:300]}
                if row["result"] == "edited":
                    continue
                _log(center, row)
                if row["result"] in ("error", "busy"):
                    (center / REQ).touch()
                    return n
                n += 1
        # 放掉鎖之後再看一次：剛好在收工前進來的單不會沒人顧
    return n


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    run(sys.argv[1], sys.argv[2])
