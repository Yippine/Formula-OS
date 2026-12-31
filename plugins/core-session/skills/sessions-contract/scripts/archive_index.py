"""archive_index.py — 封存目錄索引（261223 i61）：`{archived}/*/{名}` 的查詢，一次彙整內每個封存根只掃一次。

定義：find(archived, name) ≡ sorted(archived.glob("*/" + name))。
規則：只在 hub_body.run_scope 內留索引，彙整結束即丟；範圍外照舊直接查，不留舊狀態。
架構：被 card_rank、sv_pointer import；enter／leave 由 run_scope 呼叫；test=tests/test_refresh_merge.py
流程：find → 範圍內查索引（沒有就掃一次）｜範圍外 glob
"""
import os
from pathlib import Path

_IDX = {}
_DEPTH = [0]


def enter():
    _DEPTH[0] += 1


def leave():
    _DEPTH[0] -= 1
    if not _DEPTH[0]:
        _IDX.clear()


def _scan(root):
    out = {}
    try:
        days = [e.path for e in os.scandir(root) if e.is_dir()]
    except OSError:
        return out
    for d in days:
        try:
            for e in os.scandir(d):
                out.setdefault(e.name, []).append(Path(e.path))
        except OSError:
            continue
    return out


def find(archived, name):
    archived = Path(archived)
    if not _DEPTH[0]:
        return sorted(archived.glob("*/%s" % name))
    k = str(archived)
    if k not in _IDX:
        _IDX[k] = _scan(archived)
    return sorted(_IDX[k].get(str(name), []))
