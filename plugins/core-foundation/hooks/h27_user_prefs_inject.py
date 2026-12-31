#!/usr/bin/env python3
"""h27 UserPrefsInject（SessionStart＋SubagentStart）

定義：讀使用者層語言與互動偏好，注入 additionalContext。
規則：
  R1 個人偏好存於使用者層 AI Core config，不寫 CLAUDE.md、不隨 Formula-OS 公開；本 hook 只讀取注入
  R2 注入：①語言＝`config/locale.json` default.language；②偏好＝`personas/{使用者}/ledgers/user-prefs.md` → `user-prefs.local.md` → 專案 `.ai-core/config/user-prefs.md`（低→高附加）
  R3 SessionStart 進主線，SubagentStart 進每個子代理
  R4 不套 fos_gate；無檔靜默；AI_CORE_USER_PREFS=0 關閉；使用者層根＝${AI_CORE_USER_DIR:-~/.ai-core}
  R5 超過 LIMIT 截斷並附原檔路徑
  R6 agy：SessionStart 輸出改 injectSteps.ephemeralMessage，專案根由 fos_gate R6 認
  R7 fail-silent：例外 exit 0 無輸出
架構：SessionStart＋SubagentStart；讀 locale.json 與三層 user-prefs；import fos_gate；test=test_i68r03_inject_acsid.py,test_host_payloads.py
流程：δ = 讀 locale.json ⊕ 三層 user-prefs → 超 LIMIT 截斷 → additionalContext｜injectSteps → exit 0
"""
if __name__ == "__main__":  # 只認 agy 開場載荷（fos_gate R6），不套納管閘（R4）
    try:
        import fos_gate; fos_gate.adopt_agy(("SessionStart",))
    except ImportError:
        pass
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def _cfg(root, name):
    """ConfigRelocateLaw（P4）：使用者層設定經 persona_paths.config_path（新址優先、未搬才回舊址）；匯入失敗 → 舊址。"""
    try:
        import persona_paths
        return persona_paths.config_path(root, name)
    except Exception:  # noqa: BLE001
        return Path(root) / "config" / name

LIMIT = 9000
EVENTS = ("SessionStart", "SubagentStart")


def user_root():
    raw = os.environ.get("AI_CORE_USER_DIR")
    return Path(raw).expanduser() if raw else Path.home() / ".ai-core"


def strip_frontmatter(text):
    return re.sub(r"\A---\n.*?\n---\s*\n", "", text, count=1, flags=re.S).strip()


def layers(user, project):
    roots = [user]
    if project:
        try:
            if Path(project).resolve() != user.resolve() and (Path(project) / ".ai-core").resolve() != user.resolve():
                roots.append(Path(project) / ".ai-core")
        except OSError:
            pass
    out = []
    for i, r in enumerate(roots):
        names = ("user-prefs.md", "user-prefs.local.md") if i == 0 else ("user-prefs.md",)
        out += [q for q in ((_cfg(r, n) if i == 0 else r / "config" / n) for n in names) if q.is_file()]
    return out


def language(user):
    try:
        d = json.loads(_cfg(user, "locale.json").read_text(encoding="utf-8"))
        return (d.get("default") or {}).get("language") or ""
    except (OSError, ValueError):
        return ""


def build(user, project):
    parts = []
    lang = language(user)
    if lang:
        parts.append(f"回覆語言＝{lang}（使用者帳本 `locale.json`；含工具呼叫之間的旁白與確認句）")
    srcs = layers(user, project)
    for p in srcs:
        try:
            t = strip_frontmatter(p.read_text(encoding="utf-8"))
        except OSError:
            continue
        if t:
            parts.append(t)
    if not parts:
        return ""
    body = "⟪user-prefs⟫（h27 注入；來源：使用者層 AI Core config，不在 CLAUDE.md）\n\n" + "\n\n".join(parts)
    if len(body) > LIMIT:
        where = srcs[0] if srcs else _cfg(user, "user-prefs.md")
        body = body[:LIMIT - 120].rstrip() + f"\n\n…（超過 {LIMIT} 字元已截斷，全文 Read `{where}`）"
    return body


def main():
    if os.environ.get("AI_CORE_USER_PREFS", "").strip().lower() in ("0", "off", "false"):
        return
    if os.environ.get("AI_CORE_HOOKS", "").strip().lower() in ("0", "off"):  # README 的總開關
        return
    try:
        payload = json.load(sys.stdin) if not sys.stdin.isatty() else {}
    except Exception:
        payload = {}
    event = payload.get("hook_event_name") or "SessionStart"
    if event not in EVENTS:
        return
    project = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()
    ctx = build(user_root(), project)
    if ctx:
        out = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": ctx}}
        if payload.get("fos_host") == "agy":   # fos_gate R6：agy 只收 injectSteps
            out = {"injectSteps": [{"ephemeralMessage": ctx}]}
        print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
