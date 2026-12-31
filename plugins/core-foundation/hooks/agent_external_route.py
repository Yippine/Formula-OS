"""h31 的外家路由檢查（R9 的實作）。

定義：Claude 直派帳本類別、而 pick 建議外家時，要求寫明理由。
規則：pick ∈ {codex, agy} ∧ 無理由 ∧ 無外家後審宣告 → 回擋訊息；Claude 專屬代理、其他情形與出錯 → None。
架構：由 h31_agent_model_gate 呼叫；讀 model_choice.py。test=test_h31_agent_model_gate.py
流程：δ = 類別 → 宣告 → pick → 訊息
"""
import os
import re
import shlex
import sys
from pathlib import Path

EXTERNAL_REASON = r"不派外家[ \t]*[:：][ \t]*[^\s｜|]"
EXTERNAL_REASON_LINE_RE = re.compile(r"(?m)^[ \t]*" + EXTERNAL_REASON)
EXTERNAL_REVIEW_RE = re.compile(r"(?im)^[ \t]*外家後審[ \t]*[:：][ \t]*(?:codex|agy)[ \t]*[｜|][ \t]*已完成[ \t]*[｜|][ \t]*[^\s｜|]")
CLAUDE_ONLY_TYPES = ("Explore", "claude-code-guide", "web-fetch", "statusline-setup")


def external_route_reason(cls, fit, prompt, book, session_id=None):
    """Claude 直派跳過外家時的擋訊息。後審採信 prompt 內的完成宣告與結果引用。"""
    reason = re.split(r"[｜|]", fit[1], 1)[-1]
    if re.search(EXTERNAL_REASON, reason) or EXTERNAL_REASON_LINE_RE.search(prompt) or EXTERNAL_REVIEW_RE.search(prompt):
        return None
    try:
        import model_choice
        from aicore_paths import resolve_aicore_root, skill_path
        from persona_paths import window_hub

        hub = window_hub(resolve_aicore_root(), session_id)
        route = model_choice.pick(book, cls, quota=model_choice.quota_state(hub=hub), hub=hub)
        provider = (route["pick"] or {}).get("provider")
        if provider not in ("codex", "agy"):
            return None
        script = skill_path("agy-delegate", "scripts/agy_delegate.py")
        delegate = f"python3 {shlex.quote(str(script))}" if script else "agy-delegate"
        return (f"⟪h31 AgentModelGate⟫ model_choice.py pick {cls} 建議派 {provider}。擇一修正：\n"
                "1. 改用 agy-delegate，將原任務貼進引號並填寫 ModelFit 理由。\n"
                f"   {delegate} {route['args']} '貼上原任務'  # {route['model_fit']}\n"
                "2. 保留 Claude，在 prompt 補下列一行，於冒號後填寫本次實際原因。\n"
                "   不派外家：")
    except Exception:
        return None


def routed(verdict, cls, fit, prompt, book, subagent_type=None, *, session_id=None):
    """帳本判定放行且需查路由時，缺理由改為擋下。"""
    if subagent_type in CLAUDE_ONLY_TYPES:
        return verdict
    reason = verdict[0] and cls and external_route_reason(cls, fit, prompt, book, session_id)
    return (False, reason) if reason else verdict


def model_book():
    """模型帳本（FOS 預設 ⊕ 人格覆寫）；讀不到 → None（不擋，只走舊判準）。"""
    try:
        from aicore_paths import skill_path  # 找不到 → None.parent 丟例外，走下面的 except
        sys.path.insert(0, str(skill_path("ai-core-contract", "scripts/model_choice.py").parent))
        import model_choice
        return model_choice.resolved()
    except Exception:
        return None


def new_user():
    """R7 NewUserLaw：專案沒啟用，而且任何使用者層都沒有套用到本窗的模型帳本。"""
    try:
        import fos_gate
        fos_gate.fill_project_dir()   # 子目錄執行且沒給專案根時往上找（fos_gate R8）
        if fos_gate.managed():
            return False
        raw = os.environ.get("AI_CORE_USER_DIR")
        roots = ([Path(raw).expanduser()] if raw else []) + [Path(h) / ".ai-core" for h in fos_gate.home_dirs()]
        return not any(_applies(path) for root in roots
                       for pattern in ("ledgers/model-choice.yaml", "*/ledgers/model-choice.yaml",
                                       "*/ledgers/accounts/*/model-choice.yaml")
                       for path in (root / "personas").glob(pattern))
    except Exception:
        return False


def _applies(path):
    """限定別的帳號的帳本，對本窗視同不存在；讀不出內容照舊算有帳本。"""
    scoped = path.parent.parent.name == "accounts"
    try:
        import yaml
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        values = doc.get("values", doc)
        if scoped:
            values = {"only_account": path.parent.name}
        if "only_account" not in values:
            return True
        scoped = True
        from aicore_paths import skill_path
        sys.path.insert(0, str(skill_path("ledgers-contract", "scripts/ledger_account.py").parent))
        import ledger_account
        return ledger_account.applies(values)
    except Exception:
        return not scoped
