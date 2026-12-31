"""stop_relay_stall — h3 Stop 的 RelayStallWatch 兩段（自 h3 拆出）

定義：中心窗子卡接續停滯 → 背景巡檢 ＋ 擋一次的提醒閘。
規則：
  R1 kick_relay_stall：每次 Stop 背景跑 claim_watch --stall --apply，300 秒節流
  R2 relay_stall_gate（H3-RELAY-STALL）：中心窗有未提醒的子卡接續停滯急件 → 擋一次
架構：被 h3_stop_gate import；呼叫 claim_watch（_claim_watch_mod 載入）；test=test_h3_relay_stall.py
流程：δ = Stop → kick_relay_stall(R1) ⊕ relay_stall_gate(R2) → 擋｜放
"""
import json
import subprocess
import sys
from pathlib import Path

import aicore_paths


def _default_block(output):
    import h3_stop_gate   # 測試直呼用；h3 主流程傳入自己的 _block（免 __main__ 重複匯入）
    h3_stop_gate._block(output)


def kick_relay_stall():
    """RelayStallWatch：每次 Stop 背景跑 claim_watch --stall --apply（300 秒節流；不等結果、fail-silent）。"""
    try:
        s = aicore_paths.sessions_script("claim_watch.py")
        if s and s.is_file():
            subprocess.Popen([sys.executable, str(s), "--stall", "--apply", "--throttle", "300"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except Exception:
        pass


def _claim_watch_mod():
    s = aicore_paths.sessions_script("claim_watch.py")
    if not (s and s.is_file()):
        return None
    import importlib.util
    if str(s.parent) not in sys.path:
        sys.path.insert(0, str(s.parent))
    spec = importlib.util.spec_from_file_location("claim_watch", str(s))
    cw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cw)
    return cw


def relay_stall_gate(session_id: str, block=None):
    """H3-RELAY-STALL：本窗綁的是中心 ACS，且中心有未提醒的子卡接續停滯急件 → 擋一次：
    待送鈴者 SendMessage 喚醒子卡開發端＋回覆留一行提醒（只提醒一次；第二次 Stop 必放行，Law 5）。"""
    if not session_id:
        return
    try:
        st = json.loads((aicore_paths.resolve_state_dir() / f"session-mode-{session_id}.json").read_text(encoding="utf-8"))
        acs = st.get("acs_session_id")
        if not acs:
            return
        cw = _claim_watch_mod()
        if not cw:
            return
        import session_views as sv
        d = Path(sv.acs_dir_of(acs)[0])
        if not (d / cw.PENDING).exists():
            return
        todo = cw.pending_take(d, session_id)
    except Exception:
        return
    if not todo:
        return
    rings, lines = [], []
    for i in todo:
        n = i.get("notify") or {}
        tag = "急件已投" if i.get("kind") == "urgent" else "急件後仍無開發輪（升級）"
        lines.append(f"{i['acs']}「{i.get('line', '')}」後 {i.get('since_min')} 分鐘無產出，{tag}（{i.get('pointer') or i.get('path') or ''}）")
        if n.get("result") == "待送鈴" and n.get("send_to"):
            rings.append(f"SendMessage(to={n['send_to']!r}, message={n.get('message', '')!r})")
    (block or _default_block)({
        "type": "hook_feedback",
        "hook": "H3-RELAY-STALL",
        "reason": "H3 接續停滯看守：子卡「⊢ 接續」後 30 分鐘沒有新開發輪、開發窗與背景鏈也沒動（個人中心 L21）——" + "；".join(lines),
        "remediation": ((("先送鈴喚醒子卡開發端：" + "；".join(rings) + "（h20 自動登記）。") if rings else "子卡開發端已由腳本喚起（spawn／resume）。")
                        + "回覆使用者時留一行提醒：「⏰ {卡} 接續停滯 N 分鐘，已自動派急件」。已處理或屬誤判可直接再次停止（第二次 Stop 必放行，Law 5）。"),
    })
