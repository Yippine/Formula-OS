#!/usr/bin/env python3
"""h40 ReviewAutoLedger（UserPromptSubmit＋Stop；SSOT＝skills/videos-contract/scripts/review_verdict.py；律文＝video-slate-ledger〈ReviewAutoLedgerLaw〉）

定義：掃審片 turn，把判讀寫進 video_slate 帳本；Stop 稽核未處理者。
規則：
  R1 UserPromptSubmit：掃新審片 turn（turns{,/discuss} 的 user｜writer-{main,acs}）→ 成片檔名或 `V-x` ＋判讀（通過→accept、意見／時間碼→feedback、暫緩→hold、捨棄→drop）→ 跑 video_slate.py 對應指令（--source；觸發 DriveReconcile）並注入結果；不確定 → 帳不動，只注入擇一指令
  R2 Stop（AuditGate）：先掃一次（YouTube 關的 OK 只在這時判，沒排成的每次 Stop 重判、上限 24h）；近 24h 仍不確定／失敗且 feedback[] 無該 source → block 一次
  R3 兩事件皆跑 WipLaw：chain.log 未收尾的片帳本非處理中 → lifecycle --sync-wip --apply＋DriveReconcile；DriveAutoSyncLaw（video_slate_autosync.auto_reconcile：≥ 10 分鐘 → 背景 reconcile）
  R4 首次執行只建基線
  R6 OkFlowLaw（videos-contract/references/ok-flow-law.formula.md）：UserPromptSubmit 先存使用者每一句原話（還有片等看 YouTube 時）再掃 turn，等看 YouTube 的通知併進注入；Stop 查證原話是否本人、收卷軸回覆、記通知已看過。查不到一律不算同意
  R5 逃生 VIDEO_SLATE_NO_REVIEW_HOOK=1；出錯放行
架構：UserPromptSubmit＋Stop；讀 turns；寫 video_slate 帳本；import fos_gate；呼叫 review_verdict.py、video_slate.py；test=hooks/tests/test_h40_ok_flow.py
流程：δ = 讀 stdin → 存／查證原話 → 掃 turn → 判讀 → 帳本指令｜擇一指令 → WipLaw／DriveAutoSync → exit 0（Stop 可 block）
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import os
import sys
from pathlib import Path

# KC：.claude/hooks → .claude/skills；外掛：{plugin}/hooks → {plugin}/skills（同包 core-video）
SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "videos-contract" / "scripts"


def ok_flow(ev, payload, project, root=None):
    """OkFlowLaw 掃 turn 前的一步；出錯只會少一次同意（不排程），不影響審片落帳。→ 要注入的通知（只在 UserPromptSubmit）。"""
    try:
        import ok_flow as OK
        import yt_said as SAID
        root = root or OK.PF.aicore()
        if ev == "Stop":
            SAID.on_stop(root, payload, project)
        elif ev == "UserPromptSubmit":
            SAID.on_prompt(root, payload)
            SAID.settle(root, project)
            if not SAID.machine(payload.get("prompt")) and OK.G.interactive():
                return lambda: OK.notice_block(OK.notices(root))
    except Exception:  # noqa: BLE001
        pass
    return lambda: ""


def handle(payload, project, RV=None, root=None):
    """→ (stdout 字串｜None)。"""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    if RV is None:
        import review_verdict as RV
    ev = payload.get("hook_event_name") or ""
    notice = ok_flow(ev, payload, project, root)   # 先存原話再掃；通知掃完才取（剛排程的不再提醒）
    done = RV.scan(project, apply=True, root=root, final=ev == "Stop")
    msg = RV.render(done)
    try:
        wip = RV.wip_sync()
    except Exception:  # noqa: BLE001 — WipLaw 保險失敗不影響審片落帳
        wip = []
    if wip:
        msg = (msg + "\n" if msg else "") + "⟪WipLaw⟫ 活鏈片已自動改處理中（Drive 背景歸位）：" + "、".join(wip)
    try:   # DriveAutoSyncLaw 保底：帳本不經指令被改／距上次 reconcile ≥ 10 分鐘 → 背景 reconcile（不注入訊息）
        import video_slate_autosync as AS
        AS.auto_reconcile(min_gap=600)
    except Exception:  # noqa: BLE001
        pass
    if ev == "Stop":
        rows = [] if payload.get("stop_hook_active") else RV.pending()
        if not rows:
            return json.dumps({"systemMessage": msg}, ensure_ascii=False) if msg else None
        RV.mark_nagged({p for p, _ in rows})
        reason = ("⟪ReviewAutoLedger AuditGate⟫ 審片 turn 引用的片，發片系列帳仍無本輪紀錄（判讀不確定或落帳失敗）。"
                  "請依使用者原話擇一落帳（寫帳即自動同步 Drive）；確認不是審片結論則回一句說明即可（本 turn 不會再擋）：\n" +
                  "\n".join("- %s：%s" % (Path(p).name, RV.cmd_hint(r)) for p, r in rows))
        return json.dumps(dict({"decision": "block", "reason": reason}, **({"systemMessage": msg} if msg else {})), ensure_ascii=False)
    try:
        msg = "\n\n".join(x for x in (msg, notice()) if x)
    except Exception:  # noqa: BLE001
        pass
    if not msg:
        return None
    return json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": msg}}, ensure_ascii=False)


def main():
    if os.environ.get("VIDEO_SLATE_NO_REVIEW_HOOK") == "1" or not (SCRIPTS / "review_verdict.py").is_file():
        return
    try:
        payload = json.load(sys.stdin)
    except Exception:  # noqa: BLE001
        payload = {}
    project = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()
    out = handle(payload, project)
    if out:
        print(out)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
