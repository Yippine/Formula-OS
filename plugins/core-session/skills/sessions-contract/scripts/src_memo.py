"""src_memo.py — SrcMemo（一次重排對 1200 單位查 2.3 萬次 is_file，/mnt/c 上約 5 秒）。
只快取「找到」的來源檔、10 秒內不重查；找不到每次重查（新檔一落地就認得）。"""
import time

TTL = 10.0
_HIT = {}


def get(entry, ledger_dir, resolve):
    key = (str(ledger_dir), entry.get("acs") or "", (entry.get("hub") or {}).get("repo") or "", entry.get("path") or "")
    hit = _HIT.get(key)
    now = time.monotonic()
    if hit and now - hit[0] < TTL:
        return hit[1]
    p = resolve(entry, ledger_dir)
    if p.is_file():
        _HIT[key] = (now, p)
    return p
