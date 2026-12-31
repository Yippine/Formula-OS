"""scroll_locks.py — 卷軸鎖的兩道規則（261223 i61；自 scroll_store 拆出，SizeLaw）。

定義：_test_guard＝測試行程不可鎖正式卷軸；refresh_turn＝同一中心的背景刷新合併排隊。
規則：TestLockGuard｜RefreshMerge（各函式說明）；鎖檔只當鎖用，不寫內容。
架構：fsio.open_lock（scroll_store 的 scroll_lock／file_lock 都走它）開鎖檔前呼叫 _test_guard；hub_collect.refresh 用 refresh_turn；test=tests/test_refresh_merge.py
流程：refresh → refresh_turn（搶等待位 → 等輪到 → 放掉等待位）→ 讀檔、排卡、重彙整
"""
import contextlib
import fcntl
import os
from pathlib import Path

import fsio


def _test_guard(path):
    """TestLockGuard（261223 i61）：測試（FOS_TEST_RUN／PYTEST_CURRENT_TEST）叫起的行程要鎖正式 .ai-core 的卷軸 → 直接報錯，不與正式刷新搶鎖。
    正式＝實體路徑在真實家目錄下（查 pwd，不看會被測試改掉的 HOME）、經過 .ai-core、且不在暫存目錄內。→ 路徑字串。"""
    if not (os.environ.get("FOS_TEST_RUN") or os.environ.get("PYTEST_CURRENT_TEST")):
        return str(path)
    import pwd
    import tempfile
    real = Path(os.path.realpath(str(path)))
    home = Path(os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir))
    if home in real.parents and ".ai-core" in real.parts and Path(os.path.realpath(tempfile.gettempdir())) not in real.parents:
        raise RuntimeError("TestLockGuard：測試行程不可鎖正式卷軸 %s（改用暫存目錄）" % real)
    return str(path)


_REFRESHING = set()   # 本行程正在刷新的中心（同行程巢狀呼叫不再排隊，免自己等自己）


@contextlib.contextmanager
def refresh_turn(acs_dir, lock_name, merge=True):
    """RefreshMerge（261223 i61）：同一中心的背景刷新一次一個、最多一個在等。yield True＝輪到你；False＝已有一個在等（它開始後才讀檔，你的內容它讀得到）→ 不必再排。
    refresh-wait 不等待地搶、輪到就放掉：放掉之後才到的會自己排，不會漏。merge=False（佇列補寫）＝一定輪到，不併掉。"""
    base = Path(acs_dir) / (lock_name[:-len(".lock")] + "-refresh")
    key = str(base.resolve())
    if key in _REFRESHING:
        yield True
        return
    wait = fsio.open_lock(str(base) + "-wait.lock") if merge else None
    run = None
    try:
        if wait is not None:
            try:
                fcntl.flock(wait, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                yield False
                return
        run = fsio.open_lock(str(base) + "-run.lock")
        fcntl.flock(run, fcntl.LOCK_EX)
        if wait is not None:
            os.close(wait)
            wait = None
        _REFRESHING.add(key)
        try:
            yield True
        finally:
            _REFRESHING.discard(key)
    finally:
        for fd in (wait, run):
            if fd is not None:
                os.close(fd)
