#!/usr/bin/env python3
"""stop_sync — h3 Stop 收工後的卷軸同步 ＋ tail-sync（BgSyncLaw）

定義：Stop 收工 → scroll_sync／tail_sync 背景化；自 h3 拆出。
規則：
  R1 h3 以 `from stop_sync import ...` 重新匯出
  R2 背景入口＝`python3 stop_sync.py --bg-sync {sid} {cwd} {transcript}`，Stop 不等待
架構：被 h3_stop_gate import；import aicore_paths／stop_gate_scans／log_rotate／session_budget；對外函式 tail_sync／scroll_sync／bg_sync；test=test_d561_plugin_layout.py
流程：δ = Stop → bg_sync 派背景子行程 → scroll_sync ⊕ tail_sync
"""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aicore_paths  # noqa: E402
from stop_gate_scans import _session_mode_state  # noqa: E402


def tail_sync(session_id: str, transcript_path: str = ""):
    """CtxTagLaw＋ExitLaw（261024）：放行前更新名稱末 NN%＋模型字母（ModelSwitch：中途 /model 換模型）；
    開發端已標 N／A／C → 腳本排程延遲 retire 退出 agent views。fail-silent。"""
    try:
        sv = aicore_paths.sessions_script("session_views.py")
        model = ""
        try:
            import session_budget
            model = session_budget.last_assistant_model(transcript_path) or "" if transcript_path else ""
        except Exception:
            model = ""
        if session_id and sv.is_file():
            subprocess.run([sys.executable, str(sv), "tail-sync", session_id, "--apply"] + (["--model", model] if model else []),
                           capture_output=True, text=True, timeout=90)
    except Exception:
        return


def scroll_sync(session_id: str, cwd_path: Path):
    """r22 卷軸（261025 D303.1=y）：討論端／solo 端收工 → 本輪新 plain、回報 plain、直答／solo turn 自動接進 ACS 根 SCROLL.md
    （扣掉已推播／已投遞＝writer 檔不收），零模型成本；腳本自帶檔案鎖與 AppendLaw。fail-silent、不阻擋。
    ScrollTrace（261028 D56.1①）：每次實跑記一行 {state}/scroll-sync.log（找不到腳本／非零退出／結果摘要），
    外部 repo「h3 有跑卻沒登」從此可查，不再靜默。"""
    rec = {"sid": aicore_paths.ccs8(session_id)}
    try:
        st = _session_mode_state(session_id, cwd_path)
        if not st or (st.get("role") or "develop") not in ("discuss", "solo"):
            return
        rec["acs"] = st.get("acs_session_id")
        sv = aicore_paths.sessions_script("session_views.py")
        rec["sv"] = str(sv)
        if not sv.is_file():
            rec["result"] = "script_missing"
            return
        r = subprocess.run([sys.executable, str(sv), "scroll", "sync", st["acs_session_id"], "--apply"],
                           capture_output=True, text=True, timeout=60)
        rec["rc"] = r.returncode
        try:
            out = json.loads(r.stdout)
            rec["result"], rec["added"] = out.get("result"), len(out.get("added") or [])
        except Exception:
            rec["result"] = "unparsed"
            rec["out"] = (r.stdout or "")[-200:]
        if r.returncode:
            rec["err"] = (r.stderr or "")[-300:]
        else:   # HubRefresh（261029 D105.1）：子卡卷軸同步後背景重彙整接管它的中心卷軸（中心本身＝彙整自己），不阻擋收工
            subprocess.Popen([sys.executable, str(sv), "scroll", "hub-refresh", st["acs_session_id"], "--apply"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
            rec["hub_refresh"] = "spawned"
    except Exception as e:
        rec["result"] = "exception"
        rec["err"] = repr(e)[-300:]
    finally:
        if "acs" in rec:
            _scroll_trace(rec)


def bg_sync(session_id: str, cwd_path: Path, transcript_path: str = ""):
    """BgSyncLaw：卷軸同步＋tail-sync 改背景子行程，Stop 不再等（中心窗原約 46 秒）。
    子行程＝本檔 --bg-sync，照舊寫 scroll-sync.log（ScrollTrace 不變）；spawn 失敗退回同步執行。fail-silent。"""
    try:
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--bg-sync",
                          session_id, str(cwd_path), transcript_path or ""],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except Exception:
        scroll_sync(session_id, cwd_path)
        tail_sync(session_id, transcript_path)


def _bg_sync_main(argv: list):
    try:
        sid, cwd, tp = (argv + ["", "", ""])[:3]
        scroll_sync(sid, Path(cwd) if cwd else Path.cwd())
        tail_sync(sid, tp)
    except Exception:
        pass
    sys.exit(0)


def _scroll_trace(rec: dict):
    try:
        import log_rotate
        p = aicore_paths.resolve_state_dir() / "scroll-sync.log"
        log_rotate.rotate(p)
        rec = {"ts": datetime.now().astimezone().isoformat(timespec="seconds"), **rec}
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass



if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--bg-sync":
        _bg_sync_main(sys.argv[2:])
