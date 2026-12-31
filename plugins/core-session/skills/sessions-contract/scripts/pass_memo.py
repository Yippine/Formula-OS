"""pass_memo.py — PassMemo（第 46 項）：一段只讀不寫的判定內，同一份 turn 檔只讀、只解析一次。

定義：scope() 內，memo(fn) 對同一組引數只算一次；離開最外層 scope 即全丟，不跨段殘留；scope 外照常直算。
規則：
  R1 scope 只包「不寫 turn 檔」的段落（scroll_visible.facts、scroll_state.mark_stale_own、scroll_src.attach_alias）；
     段落進行中別的程序寫入的檔，下一段才看到（等同整段用同一刻的檔案內容）
  R2 被包的函式只能取決於引數與檔案內容；引數要能當鍵（路徑先轉字串）；拋例外不留用；只收位置引數；
     scroll_query._fresh() 只能在段落開頭、讀任何暫存之前呼叫（_latest_todo_ai 靠它清的快取）
  R3 回傳值共用同一份，呼叫端不得改動
架構：被 scroll_facts._fm_created、turn_verdicts.index、scroll_query._ai_blocks、scroll_query._latest_todo_ai、scroll_src._reply_dir、scroll_src.reply_srcs、scroll_said._raw_items、scroll_state._turns_after、hub_route._turn_files、scroll_visible.carried 使用；test=tests/test_pass_memo.py
流程：scope → memo 查表（有就回｜沒有就算並存）→ 最外層離開清空
"""
import contextlib
import functools
import os
import re
from pathlib import Path

_S = {"depth": 0}
_C = {}


@contextlib.contextmanager
def scope():
    if not _S["depth"]:
        _C.clear()
    _S["depth"] += 1
    try:
        yield
    finally:
        _S["depth"] -= 1
        if not _S["depth"]:
            _C.clear()


def scoped(fn):
    """整個函式就是一段 scope。"""
    @functools.wraps(fn)
    def run(*a, **kw):
        with scope():
            return fn(*a, **kw)
    return run


def memo(fn):
    @functools.wraps(fn)
    def run(*a):
        if not _S["depth"]:
            return fn(*a)
        k = (fn, tuple(map(str, a)))
        if k not in _C:
            _C[k] = fn(*a)
        return _C[k]
    return run


@memo
def names(d):
    """目錄下的檔名集合（目錄不在＝空）：先問有沒有這個名字，不必逐一去開不存在的檔。"""
    try:
        return frozenset(os.listdir(d))
    except OSError:
        return frozenset()


@memo
def text(f):
    """整檔文字（錯碼以替代字代換）；讀不到照樣拋 OSError。"""
    return Path(f).read_text(encoding="utf-8", errors="replace")


_TURN_NO = re.compile(r"^(\d+)-ai(?:\.plain)?\.md$")


@memo
def ai_files(d):
    """turns 目錄下的 ai／白話檔 → [(輪號, 檔)]。"""
    return [(int(m.group(1)), f) for f in Path(d).rglob("*-ai*.md") for m in [_TURN_NO.match(f.name)] if m]
