"""file_memo.py — FileMemo（261223 i65）：Windows 掛載（/mnt/{x}）上逐檔解析的結果跨次留用；中心每次彙整都要重讀上千個 turn，內容多半沒變。

定義：同一檔（路徑、mtime_ns、大小）＋同一版卷軸程式 → 解析結果相同，直接沿用，不開檔。
規則：
  R1 只在 hub_body.run_scope 內生效、只收 /mnt/{x} 路徑；本機檔讀得快，照常直讀
  R2 解析函式只能取決於該檔的路徑與內容；結果要能存成 JSON（別檔相依的不可用）
  R3 先取檔案狀態再讀內容：讀的同時被改寫 → 下次狀態不同，自動重算。本次彙整稍早已讀過該檔（drvfs_memo 留有內容）→ 先丟掉再重取狀態與內容，
     否則舊內容會配上新狀態永久留用；讀檔失敗由解析函式拋出，不存
  R4 快取檔＝~/.ai-core/tmp/hub-file-memo.json（可隨時刪）；壞檔、寫不進去＝當沒有快取；程式一改整份作廢；沒用到的滿 MAX 筆才淘汰
架構：被 hub_body.run_scope（enter／leave）、sv_relay._decided_scan、turn_verdicts._void_scan、scroll_src._file_srcs 使用；test=tests/test_file_memo.py
流程：enter → get（狀態相同沿用｜不同就算）… → leave（有新結果才寫檔）
"""
import json
import os
from pathlib import Path

import drvfs_memo
import fsio

MAX = 20000
_S = {"depth": 0, "rows": None, "dirty": False}


def _path():
    return Path.home() / ".ai-core" / "tmp" / "hub-file-memo.json"


def _token():
    import scroll_hash_memo
    return scroll_hash_memo.code_token()


def _load():
    try:
        d = json.loads(_path().read_text(encoding="utf-8"))
        return d["rows"] if d["tok"] == _token() and isinstance(d["rows"], dict) else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def enter():
    _S["depth"] += 1


def leave():
    _S["depth"] -= 1
    if _S["depth"]:
        return
    rows, dirty = _S["rows"], _S["dirty"]
    _S.update(rows=None, dirty=False)
    if dirty and _path().parent.is_dir():
        try:
            fsio._atomic_write(_path(), json.dumps({"tok": _token(), "rows": dict(list(rows.items())[-MAX:])}, ensure_ascii=False))
        except OSError:
            pass


def _forget(p):
    """丟掉 drvfs_memo 稍早暫存的該檔內容與狀態；本來就沒有內容 → False。"""
    with drvfs_memo._LOCK:
        if drvfs_memo._RD.pop(p, None) is None:
            return False
        drvfs_memo._ST.pop(p, None)
        return True


def get(kind, path, compute):
    """→ compute() 的結果；檔案沒變就沿用上次的。kind 區分同一檔的不同解析。"""
    p = str(path)
    if not _S["depth"] or not drvfs_memo._SLOW.match(p):
        return compute()
    if _S["rows"] is None:
        _S["rows"] = _load()
    try:
        st = os.stat(p)
    except OSError:
        return compute()
    rows, key, sig = _S["rows"], kind + "\0" + p, [st.st_mtime_ns, st.st_size]
    hit = rows.pop(key, None)
    if not hit or hit[0] != sig:
        if _forget(p):
            try:
                st = os.stat(p)
            except OSError:
                return compute()
            sig = [st.st_mtime_ns, st.st_size]
        hit = [sig, compute()]
        _S["dirty"] = True
    rows[key] = hit   # 重放到最後＝最近用過，淘汰從最久沒用的開始
    return hit[1]
