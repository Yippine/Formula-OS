#!/usr/bin/env python3
"""h5 StopMemoryReview（Stop＋UserPromptSubmit；延遲提醒型 PromptInjection Hook；261119 DeferLaw）

定義：Stop 到期只寫旗標，下一則 UserPromptSubmit 才注入「記憶審查」提醒；Stop 永不 block、永不輸出。
規則：
  R1 Stop：stop_hook_active=true 或 cooldown 未到期 → exit 0；否則寫 memory-review-due-{sid}.json 旗標＋記 last_review_at，stdout 空
  R2 UserPromptSubmit：有旗標 → additionalContext=⟪memory-review-due⟫… 並刪旗標；無旗標 → stdout 空
  R3 Cooldown＝30 min；fail-silent
  R4 不阻擋：exit 1／decision=block 皆顯示 Stop hook 錯誤 → 261119 改永不 block
  R5 以 Skill tool（memory-*）執行，非 Write tool
架構：Stop＋UserPromptSubmit；Covers .ai-core/memory/；import fos_gate；test=無
流程：δ = Stop：判 stop_hook_active／cooldown → 寫旗標｜UserPromptSubmit：有旗標 → 注入＋刪旗標 → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

COOLDOWN_SECONDS = 30 * 60   # 30 分鐘跨 session cooldown
REVIEW_STATE_FILENAME = "memory-review-state.json"
NATIVE_MEMORY_WARN_LINES = 180
NATIVE_MEMORY_CRITICAL_LINES = 200

# i43 P1：跨 plugin lib 解析用（同 aicore_paths.resolve_state_dir 的 bootstrap 慣例）。
# 允許 import 失敗（fail-silent，退回本檔 legacy 行為，不阻斷 Stop）。
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from aicore_paths import resolve_state_dir  # noqa: E402
except Exception:
    resolve_state_dir = None


def _state_dir() -> Path:
    """i43 P1 修復：state 檔須 per-project 分隔，不可共用 plugin 安裝目錄。
    優先呼叫 aicore_paths.resolve_state_dir()（${CLAUDE_PROJECT_DIR}/.claude/state，
    與 h7/h9 等既有 hook 的 state 目錄慣例對齊）；解析失敗才退回 Path(__file__).parent
    （legacy 行為，維持 fail-silent，不因新邏輯出錯而阻斷 Stop）。
    """
    if resolve_state_dir is not None:
        try:
            return resolve_state_dir()
        except Exception:
            pass
    # 261130：core-memory 包無 aicore_paths → 舊退路寫進 plugin hooks/（目錄型 marketplace＝FOS 工作樹），
    # 執行期旗標混入包造成 fos_drift 假落差；改比照 resolve_state_dir 同錨點，最後才退 plugin 目錄。
    try:
        pd = os.environ.get("CLAUDE_PROJECT_DIR")
        p = Path(pd).expanduser() / ".claude" / "state" if pd else Path.home() / ".claude" / "state"
        p.mkdir(parents=True, exist_ok=True)
        return p
    except Exception:
        return Path(__file__).resolve().parent


def _resolve_depth_engine_path() -> str | None:
    """i43 P2 修復：跨 plugin lib 解析（i30.P2 bootstrap 模式，比照 aicore_paths 慣例）。

    本地佈局（KC 開發樹 / 非 plugin 安裝）：depth_engine.py 與本檔同目錄
    （.claude/hooks/depth_engine.py）。
    Plugin 安裝佈局：h5 屬 core-memory plugin，depth_engine.py 屬兄弟 plugin
    core-foundation；${CLAUDE_PLUGIN_ROOT} 指向本 plugin 版本化根目錄
    （.../formula-os/core-memory/{version}/），兄弟 plugin 位於
    parent.parent/"core-foundation"/{version}/"hooks"/"depth_engine.py"
    （version 目錄可能與本 plugin 不同，取字典序最新者）。
    找不到則回傳 None（呼叫端省略該步驟，不報錯）。
    """
    local = Path(__file__).resolve().parent / "depth_engine.py"
    if local.exists():
        return str(local)

    plugin_root = os.environ.get("CLAUDE_PLUGIN_ROOT", "")
    if plugin_root:
        try:
            formula_os_dir = Path(plugin_root).resolve().parent.parent
            candidates = sorted(
                formula_os_dir.glob("core-foundation/*/hooks/depth_engine.py")
            )
            if candidates:
                return str(candidates[-1])
        except Exception:
            pass

    return None


def load_review_state(hooks_dir: Path) -> dict:
    state_file = hooks_dir / REVIEW_STATE_FILENAME
    if not state_file.exists():
        return {}
    try:
        return json.loads(state_file.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_review_state(hooks_dir: Path, state: dict):
    state_file = hooks_dir / REVIEW_STATE_FILENAME
    try:
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass  # fail-silent


def check_native_memory_lines(cwd: str) -> dict:
    """
    檢查 native memory MEMORY.md 行數。
    key = cwd 路徑將所有 '/' 換成 '-'（Claude Code 的命名規則）。
    回傳 {"lines": N, "level": "ok"|"warn"|"critical", "path": str}
    fail-silent：任何讀取失敗回傳 {"lines": 0, "level": "ok"}。
    """
    try:
        key = cwd.replace("/", "-")
        memory_dir = Path.home() / ".claude" / "projects" / key / "memory"
        memory_md = memory_dir / "MEMORY.md"
        if not memory_md.exists():
            return {"lines": 0, "level": "ok", "path": str(memory_md)}
        lines = len(memory_md.read_text(encoding="utf-8").splitlines())
        if lines >= NATIVE_MEMORY_CRITICAL_LINES:
            level = "critical"
        elif lines >= NATIVE_MEMORY_WARN_LINES:
            level = "warn"
        else:
            level = "ok"
        return {"lines": lines, "level": level, "path": str(memory_md)}
    except Exception:
        return {"lines": 0, "level": "ok", "path": ""}


def build_prompt(cwd: str) -> str:
    # 檢查 native memory 行數
    native_check = check_native_memory_lines(cwd)
    native_lines = native_check["lines"]
    native_level = native_check["level"]

    native_alert = ""
    if native_level == "critical":
        native_alert = (
            f"\n\n⚠️ Native Memory 警報：MEMORY.md 已達 {native_lines} 行（超過 200 行截斷門檻）。"
            f"最新條目已對系統不可見。建議立即執行 /native-to-memory 進行清理與遷移。"
        )
    elif native_level == "warn":
        native_alert = (
            f"\n\n📋 Native Memory 提醒：MEMORY.md 已達 {native_lines} 行（警戒線 180 行）。"
            f"建議執行 /native-to-memory 進行清理，避免截斷損失。"
        )

    depth_engine_path = _resolve_depth_engine_path()
    if depth_engine_path:
        depth_engine_step = (
            "\n\n6. 【access 自報（M01' 記憶深度訊號）】回顧本次對話實際消費了哪些記憶/實體"
            "（含原生 MEMORY.md 自動召回的條目——它們無工具訊號，只能自報），執行：\n"
            f"   python3 {depth_engine_path} report '[\"memory:xxx\",\"task:yyy\",...]'\n"
            "   id 規則同 Ω index（{type}:{stem}）；誠實列出，未消費不虛報（spacing 閥會過濾同鏈重複）。"
        )
    else:
        depth_engine_step = ""

    return (
        "【H5 Memory Review】請判斷 AI Core 記憶系統（.ai-core/memory/）需要哪些操作並直接執行。\n\n"
        "判斷流程（依序逐一評估）：\n"
        "1. 本次對話有值得持久化的新洞察、決策、偏好、里程碑？\n"
        "   → 直接呼叫 /memory-create 執行記錄\n"
        "2. 有既有記憶條目需補充或修正？\n"
        "   → 先 /memory-read 確認內容，再 /memory-update 更新\n"
        "3. 有已過期、失效或已被取代的記憶？\n"
        "   → 提示使用者：「建議執行 /memory-archive {topic}」（危險操作，不自行執行）\n"
        "4. 新舊記憶間有應建立的關聯？\n"
        "   → 直接呼叫 /memory-link 建立雙向連結\n"
        "5. 執行了批量操作？\n"
        "   → 最後呼叫 /memory-sort 重新整理索引\n\n"
        "執行規範：使用 Skill tool 呼叫 memory-* skills（路徑由 skill 自身規則強制為 .ai-core/memory/）。\n"
        "若本次對話無任何值得記憶的新資訊，直接略過（不必回報）。\n\n"
        + depth_engine_step
        + native_alert
    )


DUE_PREFIX = "memory-review-due-"


def _due_file(state_dir: Path, session_id: str) -> Path:
    safe = "".join(c for c in (session_id or "nosid") if c.isalnum() or c in "-_")[:64] or "nosid"
    return state_dir / f"{DUE_PREFIX}{safe}.json"


def on_stop(data: dict):
    if data.get("stop_hook_active", False):   # Law 5
        return
    session_id = data.get("session_id", "") or ""
    cwd = data.get("cwd", "") or ""
    state_dir = _state_dir()
    now = datetime.now().astimezone()
    state = load_review_state(state_dir)
    last_review_str = state.get("last_review_at", "")
    if last_review_str:
        try:
            last_review = datetime.fromisoformat(last_review_str)
            if last_review.tzinfo is None:
                last_review = last_review.replace(tzinfo=now.tzinfo)
            if (now - last_review).total_seconds() < COOLDOWN_SECONDS:
                return
        except Exception:
            pass
    state["last_review_at"] = now.isoformat()
    state["last_session_id"] = session_id
    save_review_state(state_dir, state)
    try:
        f = _due_file(state_dir, session_id)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"due_at": now.isoformat(), "cwd": cwd}, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    try:   # 舊旗標 GC（> 7 天未被消費＝視窗已關）
        for g in state_dir.glob(f"{DUE_PREFIX}*.json"):
            if now.timestamp() - g.stat().st_mtime > 7 * 86400:
                g.unlink()
    except Exception:
        pass


def on_prompt(data: dict):
    session_id = data.get("session_id", "") or ""
    f = _due_file(_state_dir(), session_id)
    if not f.exists():
        return
    try:
        cwd = json.loads(f.read_text(encoding="utf-8")).get("cwd") or data.get("cwd", "") or ""
    except Exception:
        cwd = data.get("cwd", "") or ""
    try:
        f.unlink()
    except Exception:
        return   # 刪不掉就不注入，防每則訊息重複
    ctx = ("⟪memory-review-due⟫ 距上次記憶審查已逾 30 分鐘。先處理使用者這則訊息；"
           "回覆收尾前順帶做一次記憶審查（不另起一輪、不向使用者報告；無新資訊就略過）：\n\n" + build_prompt(cwd))
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                             "additionalContext": ctx}}, ensure_ascii=False))


def main():
    try:
        data = json.loads(sys.stdin.read())
        if isinstance(data, dict):
            if data.get("hook_event_name") == "UserPromptSubmit":
                on_prompt(data)
            else:
                on_stop(data)
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
