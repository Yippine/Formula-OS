"""guard_edit — h18、h24 共用的路徑解析與編輯模擬

定義：GuardEdit = real_path（工具參數路徑 → 實體絕對路徑）＋simulate_edit（工具呼叫 → 寫入前後全文）。
規則：
  R1 只依賴標準庫 ⇒ 任一打包含 h18／h24 的外掛都能載入
架構：被 h18_pre_cards_guard、h24_plain_guard import；test=test_d561_plugin_layout.py
流程：δ = 解析路徑 → 讀現檔 → 套用 Write／Edit／MultiEdit → 回 (before, after)；無法模擬 → (None, None)
"""
import os


def real_path(p: str, cwd: str) -> str:
    """工具參數裡的路徑 → 實體絕對路徑（h18、h24 共用）。"""
    p = os.path.expanduser(p)
    if not os.path.isabs(p):
        p = os.path.join(cwd or os.getcwd(), p)
    return os.path.realpath(p)


def simulate_edit(tool, ti, path):
    """→ (寫入前全文, 寫入後全文)；無法模擬 → (None, None)。"""
    try:
        before = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    except Exception:
        return None, None
    if tool == "Write":
        c = ti.get("content")
        return (before, c) if isinstance(c, str) else (None, None)
    edits = ti.get("edits") if tool == "MultiEdit" else [ti]
    after = before
    for e in edits or []:
        if not isinstance(e, dict):
            return None, None
        old, new = e.get("old_string"), e.get("new_string")
        if not isinstance(old, str) or not isinstance(new, str) or (old and old not in after):
            return None, None
        after = after.replace(old, new) if e.get("replace_all") else after.replace(old, new, 1)
    return before, after
