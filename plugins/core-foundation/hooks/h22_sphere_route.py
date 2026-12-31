#!/usr/bin/env python3
"""h22 SphereRoute（UserPromptSubmit；composition-grammar PhaseInfer／NLEntry）

定義：使用者只下動詞指令而未帶 /task-run → 注入一行 AutoSelect 偏好球提示。
規則：
  R1 動詞指令（請調研／請排查／請開發…）且未帶 /task-run 才注入（調研→思維球、開發部署→系統球）；其餘零輸出
  R2 未帶 --sphere 時另注入 StackPack 偵測結果（stack_detect.py）
  R3 fail-silent：異常放行，只提示不擋
  R4 只管使用者直接打字的 prompt；開發端由檔案收到的交辦歸 develop-enter 的 RoleEntryLaw（sv_role_entry.py）
架構：UserPromptSubmit；import fos_gate（ManagedGate）；呼叫 stack_detect.py；test=tests/test_h22_sphere_route.py
流程：δ = prompt → 動詞指令且無 /task-run → 注入提示（＋StackPack）→ exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op（i68 R2 隨 core-foundation 發布）
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import re
import sys

ROUTES = [
    (re.compile(r"請(?:幫我|你|開發端)?\s*(?:調研|研究|分析|比較|評估)"), "thought", "調研"),
    (re.compile(r"請(?:幫我|你|開發端)?\s*(?:排查|偵錯|除錯|找根因|debug)", re.I), "thought→system", "排查"),
    (re.compile(r"請(?:幫我|你|開發端)?\s*(?:優化|重構)"), "system", "優化"),
    (re.compile(r"請(?:幫我|你|開發端)?\s*(?:開發|實作|部署|測試|安全審查|上線)"), "system", "開發"),
]


def stack_line():
    """StackPack 機械偵測（261116）：跑 system-sphere-contract/scripts/stack_detect.py，回一行命中棧＋entry＋掛格表絕對路徑。"""
    try:
        import os, pathlib
        sd = pathlib.Path(__file__).resolve().parents[1] / "skills" / "system-sphere-contract" / "scripts"
        sys.path.insert(0, str(sd))
        import stack_detect
        hits = stack_detect.detect(os.getcwd())
    except Exception:
        return ""
    for h in hits:  # 遙測自動落帳（背景、24h 節流，不拖慢本輪）
        try:
            import subprocess
            subprocess.Popen([sys.executable, str(sd / "stack_usage.py"), "--prefix", f"{h['stack']}-", "--record", "--throttle-hours", "24"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, start_new_session=True)
        except Exception:
            pass
    plan = f"；先跑 python3 {sd / 'stack_detect.py'} --plan --phase {{階段}} 把 stack 區塊寫進 def.md、DSL 以 entry 收尾，寫完 --check-def {{def.md}} 過 StackGate" if hits else ""
    return "；".join(f"技術棧 {h['stack']}（命中 {h['matched']}）→ 掛格表 {h['mount_table']} 該階段 skill 併入候選、entry {h['entry']} 為驗證節點（FAIL 依 {h['checks']} 修→重審）" for h in hits) + plan


def emit(ctx):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": ctx}}, ensure_ascii=False))


def main():
    try:
        p = json.load(sys.stdin).get("prompt", "") or ""
    except Exception:
        return
    if not p or "<task-notification>" in p:
        return
    if p.lstrip().startswith("/task-run"):  # 斜線入口：未指定 --sphere 才補 StackPack 偵測結果，球仍由 PhaseInfer 判
        if "--sphere" not in p:
            st = stack_line()
            if st:
                emit(f"⟪stack-pack⟫ /task-run 未帶 --sphere；本 repo {st}；PhaseInfer 屬需求／架構／實作／整合／測試／部署／維運 → system 優先")
        return
    if "/task-run" in p or p.lstrip().startswith("/"):
        return
    for rx, sphere, verb in ROUTES:
        if rx.search(p):
            st = stack_line() if "system" in sphere else ""
            stack = f"；{st}" if st else ""
            emit(f"⟪sphere-route⟫ 偵測「{verb}」類指令 → 依 /task-run AutoSelect（偏好球 {sphere}，ReuseFirst 先查 role 池{stack}）；使用者顯式旗標優先")
            return

if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
