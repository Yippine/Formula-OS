#!/usr/bin/env python3
"""hub_fresh_chat.py — FreshChatPin：中心討論端最新一則直答可限時置頂（261113 個人中心；261123 起預設關，PIN_S＝0）。

使用者回饋

  只多一層、不改既有排序：FreeKind（i12）把中心討論端直答輪（turns/discuss/NNN-ai.md，整輪單位、沒有六類標題）歸「自由格式」藏起；
  本層只讓「每中心最新一則」直答在寫成後 PIN_S（預設 0 秒，設定 AI_CORE_HUB_CHAT_PIN_S 為正秒數才啟用）內：不藏、畫全文（fresh_pin）、
  所有中心由 scroll_visible 將 fresh_pin 列入置頂。
  消失：你已送出／刪塊／親手藏／稍後再看（狀態帳）→ 不再置頂；有更新的直答 → 舊的回到自由格式；
  逾 PIN_S 沒回 → 回到自由格式藏起（帳本未看，不另增生單位）。
"""
import os
import time

# 使用者回饋
#   → 預設關（0＝完全不置頂）；對話直出單位記成已過期「自由格式」（scroll_visible.apply），保留期 EXPIRE_KEEP_S 滿移出帳本。要重開置頂設環境變數 AI_CORE_HUB_CHAT_PIN_S=秒數。
PIN_S = int(os.environ.get("AI_CORE_HUB_CHAT_PIN_S") or 0)
GONE = ("sent", "deleted", "hidden_user", "snoozed")   # 你的動作＝已閱／送出／不要看


def _n(e):
    import scroll_src as ss
    m = ss.DISCUSS_AI_RE.search(str(e.get("path") or ""))
    return int(m.group("n")) if m and not e.get("item") and not e.get("hub") else -1


def _written(e, center_dir):
    """直答寫成時間：原檔 mtime；讀不到 → 單位 ts。"""
    import scroll as sc
    try:
        return sc.src_file(e, center_dir).stat().st_mtime
    except Exception:  # noqa: BLE001
        pass
    try:
        import datetime as dt
        return dt.datetime.fromisoformat(str(e.get("ts"))).timestamp()
    except (TypeError, ValueError):
        return 0.0


def pin_uid(own_now, center_dir, now=None, ok=lambda e: True):
    """中心自己單位 → 該置頂的直答 uid｜None：最新一則「夠格（ok）」的討論端直答、未被你處理、寫成 PIN_S 內。
    SkipChatRecord（261121 個人中心急件 3196→3198）：h3 收工自動入檔的對話直出紀錄（如「卷軸回覆已送出……」一句旁白）不算新直答，
    不得頂掉前一則真直答——舊版取最新一則再判 ok，旁白一到就把真直答的置頂拿掉、兩則都不上卷軸。"""
    import scroll_state as st
    if PIN_S <= 0:   # 預設關（261123 對話直出不進卷軸）
        return None
    cands = [e for e in own_now if _n(e) >= 0 and ok(e)]
    if not cands:
        return None
    e = max(cands, key=_n)
    now = time.time() if now is None else now
    if st.state_of(e) in GONE or now - _written(e, center_dir) > PIN_S:
        return None
    return e["uid"]


def mark(own_now, center_dir, ok=lambda e: True, now=None):
    """標 fresh_pin（置頂者 True、其餘拿掉）→ 置頂 uid｜None。ok＝是否真是對話直出（有六類結構的直答照一般規則，不置頂）；
    置頂者照歸自由格式（free=chat），渲染改畫全文。"""
    uid = pin_uid(own_now, center_dir, now, ok)
    for e in own_now:
        if e["uid"] == uid:
            if not e.get("fresh_pin"):
                e["rendered"] = False
            e["fresh_pin"], e["free"] = True, "chat"
        elif e.pop("fresh_pin", None):
            e["rendered"] = False
    return uid
