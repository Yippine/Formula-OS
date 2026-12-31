"""stop_model_watch — h3 Stop 的模型降級閘（ModelWatchLaw；正本＝monitor-contract scripts/model_watch.py＋references/climb-law.formula.md 第五節）

定義：開發窗收工時掃本窗對話紀錄的降級事件 → 有新事件擋一次。
規則：
  R1 只管 session-mode 開啟中的開發端；同一事件只擋一次，第二次 Stop 放行（Law 5）
  R2 判定與文字都由 model_watch.py 給，這裡只轉成擋收工格式；包未裝、逾時、壞輸出 → 靜默放行
架構：被 h3_stop_gate import；子程序呼叫 model_watch.py check；test=test_h3_model_watch.py
流程：δ = Stop → 開發端？→ check --who develop → advice 非空 → 擋｜放
"""
import json
import subprocess
import sys

import aicore_paths


def model_watch_gate(data: dict, session_id: str, state, block):
    """H3-MODEL：本窗主線或子代理被換成備援模型、或請求被拒答 → 擋一次並附處理方式。"""
    acs = (state or {}).get("acs_session_id")
    if not acs or (state.get("role") or "develop") != "develop":
        return
    try:
        sc = aicore_paths.skill_path("monitor-contract", "scripts/model_watch.py")
        if not sc:
            return
        cmd = [sys.executable, str(sc), "check", "--acs", acs, "--ccs", session_id, "--who", "develop"]
        if data.get("transcript_path"):
            cmd += ["--transcript", data["transcript_path"]]
        advice = json.loads(subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout).get("advice")
    except Exception:
        return
    if advice:
        block({"type": "hook_feedback", "hook": "H3-MODEL", "reason": f"H3 模型降級閘：{advice}",
               "remediation": f"照上面做，寫好 T1 後響討論端：`python3 {_sv()} notify-run {acs} --to discuss --reason 模型停用補鈴`"
                              "（/session-next 的例行鈴可能被省掉，這一鈴照響）；第二次 Stop 放行。"})


def _sv() -> str:
    return str(aicore_paths.sessions_script("session_views.py"))
