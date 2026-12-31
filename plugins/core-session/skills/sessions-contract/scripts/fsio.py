#!/usr/bin/env python3
"""fsio.py — 無相依的檔案寫入原語（I44 P1 G5：scroll_store 的底層不再回頭依賴 8000 行的 session_views）。
_atomic_write 自 session_views 逐字下沉（session_views 以同名重新匯出）；touch＝寫入後的程序結束補推掛勾
（ProdTrailLaw：已載入的 session_views.prod_touch；未載入＝無 prod 補推需求）。"""
import contextlib
import contextvars
import os
import sys
import tempfile


_before_write = contextvars.ContextVar("before_write", default=None)


@contextlib.contextmanager
def journal_writes(paths, record):
    """僅在本執行上下文、指定路徑原子換檔前，記錄實際將落盤的全文。"""
    token = _before_write.set({str(p): record for p in paths})
    try:
        yield
    finally:
        _before_write.reset(token)


def _atomic_write(path, text, mode=None):
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".sv-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        if mode is not None:
            os.chmod(tmp, mode & 0o7777)
        callbacks = _before_write.get()
        if callbacks and str(path) in callbacks:
            callbacks[str(path)](str(path), text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def touch(acs_dir):
    """ProdTrailLaw（261110 交辦 024）：中心程序改到 prod 卡卷軸 → 程序結束補推（委派 session_views.prod_touch）。"""
    sv = sys.modules.get("session_views")
    if sv is not None:
        sv.prod_touch(acs_dir)


def open_lock(path):
    """卷軸鎖檔的唯一開檔點 → fd（TestLockGuard：測試行程開正式鎖直接報錯，見 scroll_locks）。"""
    from scroll_locks import _test_guard
    return os.open(_test_guard(path), os.O_RDWR | os.O_CREAT, 0o644)
