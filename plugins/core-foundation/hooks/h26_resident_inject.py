#!/usr/bin/env python3
"""h26 ResidentInject（SessionStart＋SubagentStart）

定義：讀 AI Core 常駐層整份注入 additionalContext（主線與每個子代理）。
規則：
  R1 注入常駐層（δ(M0..5)、Entity-First、Trigger Map、Top-5 Schema、SecretHygiene、工程紀律），整份讀 ai-core-resident.formula.md；SessionStart 進主線，SubagentStart 進每個子代理
  R2 取代全域 CLAUDE.md 受管區塊
  R3 Layout：hook 上一層＝KC `.claude/` 或外掛根；trigger-map、fos-catalog.md（FosGapLaw）與技能檔位置（SkillGrammarFallback，D7.3 B：
     Codex 清單放不下的技能照 {實體}-{動作} 自讀）解析成實際路徑附在末行（只附路徑）
  R4 Gate：fos_gate（未掛 .ai-core 的 repo no-op）；AI_CORE_RESIDENT=0 關閉
  R5 Cap：additionalContext 約 1 萬字元上限 → 正文＋尾端 > LIMIT 只截正文並附原檔路徑，尾端路徑恆保留
  R6 宿主差異：agy 由 fos_gate R6 認專案根、輸出改 injectSteps.ephemeralMessage；agy、Codex 不代換 ${CLAUDE_SKILL_DIR} → 尾端附一行說明
  R7 fail-silent：例外 exit 0 無輸出
架構：SessionStart＋SubagentStart；讀 ai-core-resident.formula.md、trigger-map.md、fos-catalog.md；import fos_gate；test=test_i68r03_inject_acsid.py,test_host_payloads.py
流程：δ = fos_gate∧AI_CORE_RESIDENT≠0 → 讀 formula → 附路徑 → 超 LIMIT 截斷 → additionalContext｜injectSteps JSON → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）
    try:
        import fos_gate; fos_gate.exit_if_unmanaged(agy_events=("SessionStart",))
    except ImportError:
        pass
import json
import os
import re
import sys
from pathlib import Path

LIMIT = 9000
REL = ("skills", "ai-core-contract", "references", "ai-core-resident.formula.md")
CATALOG = ("skills", "ai-core-contract", "references", "fos-catalog.md")   # fos_catalog.py 產生
EVENTS = ("SessionStart", "SubagentStart")


def strip_frontmatter(text):
    return re.sub(r"\A---\n.*?\n---\s*\n", "", text, count=1, flags=re.S).strip()


def trigger_map(root):
    for p in (root / "trigger-map.md", root / "references" / "trigger-map.md"):
        if p.is_file():
            return p
    return None


def skill_glob(root):
    """{名} 的 SKILL.md 在哪：KC 佈局＝{root}/skills/{名}；外掛佈局（root 有 .claude-plugin）＝各包並列於 root 上兩層，任意深度。"""
    if (root / ".claude-plugin").is_dir():
        return f"{root.parent.parent}/**/skills/{{名}}/SKILL.md"
    return f"{root}/skills/{{名}}/SKILL.md"


SKILL_DIR_NOTE = ("\n`${CLAUDE_SKILL_DIR}`：本工具不會代換；技能檔裡看到它，就是該 `SKILL.md` 所在資料夾的絕對路徑，"
                  "執行指令前先換成實際路徑")


def build(root, event, note=""):
    src = root.joinpath(*REL)
    try:
        body = strip_frontmatter(src.read_text(encoding="utf-8"))
    except OSError:
        return ""
    if not body:
        return ""
    tm = trigger_map(root)
    tail = f"\n\ntrigger-map 實際路徑：`{tm}`" if tm else "\n\ntrigger-map：本佈局找不到（缺 core-foundation 包？）"
    cat = root.joinpath(*CATALOG)
    if cat.is_file():   # FosGapLaw（261104）：只附路徑、不注入內容，缺能力時才按需 Read
        tail += f"\nFOS 能力目錄（FosGapLaw）實際路徑：`{cat}`"
    tail += f"\n技能檔：`{skill_glob(root)}`"   # D7.3 B：宿主清單截掉的技能照文法自讀
    tail += note
    room = LIMIT - len(tail)   # TailKeep（261130）：先截正文再附尾端路徑，路徑永不被切
    if len(body) > room:
        note = f"\n\n…（超過 {LIMIT} 字元已截斷，全文 Read `{src}`）"
        body = body[:room - len(note)].rstrip() + note
    return body + tail


def main():
    if os.environ.get("AI_CORE_RESIDENT", "").strip().lower() in ("0", "off", "false"):
        return
    try:
        payload = json.load(sys.stdin) if not sys.stdin.isatty() else {}
    except Exception:
        payload = {}
    event = payload.get("hook_event_name") or "SessionStart"
    if event not in EVENTS:
        return
    root = Path(__file__).resolve().parents[1]
    agy = payload.get("fos_host") == "agy"
    filled = getattr(sys.modules.get("fos_gate"), "PROJECT_DIR_FILLED", False)   # fos_gate R8：Codex 的是補的
    claude = bool(os.environ.get("CLAUDE_PROJECT_DIR")) and not agy and not filled
    ctx = build(root, event, "" if claude else SKILL_DIR_NOTE)
    if ctx:
        out = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": ctx}}
        if agy:   # fos_gate R6：agy 只收 injectSteps
            out = {"injectSteps": [{"ephemeralMessage": ctx}]}
        print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
