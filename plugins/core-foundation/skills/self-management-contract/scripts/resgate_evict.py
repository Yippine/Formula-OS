#!/usr/bin/env python3
"""resgate_evict：免 root 釋放頁快取（WSL 下 Windows 把 VM 的頁快取算成已用 → 主機記憶體低時釋放）。

做法＝對近期讀寫過的大檔逐檔 posix_fadvise(DONTNEED)（只丟乾淨快取頁，不影響資料；無需 drop_caches／root）。
取代任務暫存腳本 evict_cache.py（261122）。只用標準庫。

CLI：resgate_evict.py [--root DIR ...] [--min-mb 20] [--days 3] [--budget 60] [--json]
預設根＝$HOME 與 /tmp；不跟隨符號連結、不跨檔案系統（不碰 /mnt/c 等掛載）。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

SKIP_DIRS = {"proc", "sys", "dev"}


def evict(roots=None, min_bytes=20 << 20, days=3.0, budget_s=60.0, now=None, advise=None):
    """→ {"files": n, "bytes": 已建議釋放總量, "scanned": 掃描檔數, "truncated": 是否因時間預算中止}。"""
    roots = roots or [os.path.expanduser("~"), "/tmp"]
    now = now or time.time()
    cutoff = now - days * 86400
    t0 = time.monotonic()
    can = hasattr(os, "posix_fadvise")
    out = {"files": 0, "bytes": 0, "scanned": 0, "truncated": False, "supported": can}
    if advise is None:
        if not can:
            return out
        advise = lambda fd: os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)  # noqa: E731
    for root in roots:
        try:
            dev = os.stat(root).st_dev
        except OSError:
            continue
        for dp, dn, fn in os.walk(root, onerror=lambda e: None):
            if time.monotonic() - t0 > budget_s:
                out["truncated"] = True
                return out
            keep = []
            for d in dn:
                if d in SKIP_DIRS:
                    continue
                try:
                    if os.lstat(os.path.join(dp, d)).st_dev != dev:   # 不跨檔案系統
                        continue
                except OSError:
                    continue
                keep.append(d)
            dn[:] = keep
            for f in fn:
                p = os.path.join(dp, f)
                out["scanned"] += 1
                try:
                    st = os.lstat(p)
                    if not os.path.isfile(p) or os.path.islink(p) or st.st_size < min_bytes:
                        continue
                    if max(st.st_mtime, st.st_atime) < cutoff:
                        continue
                    fd = os.open(p, os.O_RDONLY)
                    try:
                        advise(fd)
                    finally:
                        os.close(fd)
                    out["files"] += 1
                    out["bytes"] += st.st_size
                except OSError:
                    continue
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="resgate_evict", description="免 root 釋放頁快取（posix_fadvise DONTNEED）")
    ap.add_argument("--root", action="append")
    ap.add_argument("--min-mb", type=float, default=20)
    ap.add_argument("--days", type=float, default=3)
    ap.add_argument("--budget", type=float, default=60)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="結果另寫此 JSON 檔（watch 用）")
    a = ap.parse_args(argv)
    r = evict(a.root, int(a.min_mb * (1 << 20)), a.days, a.budget)
    r["ts"] = round(time.time(), 1)
    if a.out:
        try:
            tmp = a.out + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(r, f)
            os.replace(tmp, a.out)
        except OSError:
            pass
    print(json.dumps(r) if a.json else
          f"evict: {r['files']} 檔、{r['bytes'] / (1 << 30):.1f} GiB 建議釋放（掃 {r['scanned']}{'，時間預算截止' if r['truncated'] else ''}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
