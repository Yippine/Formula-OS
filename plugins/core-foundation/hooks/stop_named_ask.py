"""stop_named_ask — h3 Stop 的待決內容閘（NamedAskLaw；判準正本＝sessions-contract scripts/todo_content.py named_ask_missing）

定義：討論端直接回在對話的內容提到「等你決定」卻只列名稱 → 擋一次，要求每項補上是什麼、選項、建議。
規則：
  R1 只管 session-mode 開啟中的討論端與 solo；開發端的 ⊢ 你／⊢ 待裁 由 t1_lint 管
  R2 只看本輪最後一則回答（last_assistant_message）；缺欄位、包未裝、任何例外 → 靜默放行；第二次 Stop 必放行（Law 5）
架構：被 h3_stop_gate import；import todo_content；test=test_h3_named_ask.py
流程：δ = Stop → 討論端？→ named_ask_missing(last_msg) → 非空 → 擋｜放
"""
import sys

import aicore_paths


def named_ask_gate(data: dict, state, block):
    """H3-NAMED-ASK：列了等使用者決定的事卻只有名稱 → 擋一次並點名是哪幾項。"""
    if not (state or {}).get("acs_session_id") or state.get("role") not in ("discuss", "solo"):
        return
    try:
        sc = aicore_paths.sessions_script("todo_content.py")
        if str(sc.parent) not in sys.path:
            sys.path.insert(0, str(sc.parent))
        import todo_content as tc
        msg = data.get("last_assistant_message") or ""
        reask = tc.permission_reask(msg)
        bad = tc.named_ask_missing(msg)
    except Exception:
        return
    if reask:
        return block({"type": "hook_feedback", "hook": "H3-NAMED-ASK",
                      "reason": "AskedOnceLaw：回覆含再次請示許可的句式。",
                      "remediation": "例外以 NeverFree 為準，危險動作本身已明確吩咐就不再問。其餘已吩咐的事直接做完回報。誤判可再次停止。"})
    if bad:
        block({"type": "hook_feedback", "hook": "H3-NAMED-ASK",
               "reason": "H3 待決內容閘：提到等使用者決定，卻只列名稱沒寫內容——" + "；".join(
                   "「%s」底下：%s" % (h[:40], "、".join(n[:24] for n in names[:7])) for h, names in bad),
               "remediation": tc.NAMED_ASK_HINT + "。把這幾項重寫成完整版直接回在對話；屬誤判可直接再次停止（第二次 Stop 必放行，Law 5）。"})
