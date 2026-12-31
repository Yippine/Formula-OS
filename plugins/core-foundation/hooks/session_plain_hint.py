"""session-mode 討論端的白話流程提示。"""
import sys
from pathlib import Path

import aicore_paths


def home_for_discuss(state, sessions_root):
    if state.get("role") != "discuss" or state.get("chat"):
        return None
    try:
        script = aicore_paths.sessions_script("session_views.py").resolve()
        if str(script.parent) not in sys.path:
            sys.path.insert(0, str(script.parent))
        from hub_feed_live import card_live
        return card_live(sessions_root / state["acs_session_id"], Path.home() / ".ai-core")
    except Exception:  # noqa: BLE001 — 查不到首頁設定沿用舊流程
        return None


def plain_flow_line(state, hub):
    if state.get("role") != "discuss" or state.get("chat"):
        return None
    flow = "sessions-contract/references/plain-flow.formula.md"
    if hub:
        return (f"⟪首頁模式⟫ 此卡由 {hub} 中心彙總。白話依 {flow} 的首頁流程寫 item.plain，不轉逐輪白話；"
                "T4 採 chat-template 的首頁組。")
    return f"⟪白話流程⟫ 依 {flow} 的舊卷軸流程轉白話，T4 採 chat-template 的舊卷軸組。"
