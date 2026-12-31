#!/usr/bin/env python3
"""scroll_text_guard.py — 寫盤前後的純文字比對（自 scroll_store 拆出，SizeLaw）：寫盤診斷摘要、FffdGuard。只讀不寫。"""

FFFD = "\ufffd"


def _sc():
    import scroll
    return scroll


def _diff_hint(old, new):
    """寫盤診斷（查同一事件後版面來回）：改了幾行＋第一處不同（各 60 字）。"""
    if old is None or new is None:
        return None
    a, b = old.splitlines(), new.splitlines()
    i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    sa, sb = set(a), set(b)
    return {"line": i + 1, "minus": sum(1 for x in a if x not in sb), "plus": sum(1 for y in b if y not in sa),
            "old": a[i][:60] if i < len(a) else "", "new": b[i][:60] if i < len(b) else ""}


def _fffd_added(acs_dir, text, disk, data):
    """FffdGuard（261105）：新內容的 U+FFFD 數 > 現檔已有 ＋ 各單位來源原文所含 → True（拒寫）。
    現檔原有的（使用者存進去的）與來源本來就有的照常放行，只擋機器這次新帶進來的亂碼。"""
    n = (text or "").count(FFFD)
    if not n or n <= (disk or "").count(FFFD):
        return False
    src = 0
    for e in (data or {}).get("entries") or []:
        try:
            src += _sc().render_body(e, acs_dir).count(FFFD)
        except Exception:  # noqa: BLE001
            pass
    return n > (disk or "").count(FFFD) + src
