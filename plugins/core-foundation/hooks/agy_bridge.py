#!/usr/bin/env python3
"""agy_bridge — agy 提醒轉接

定義：agy 安裝 Claude 格式的包時會丟掉「送出訊息」事件、也收不到工具後與開場的提醒 → 小包 agy-bridge（可攜 hooks.json）把這三個事件送到本檔，
  本檔以 Claude 形狀轉呼叫各包已安裝的 hook，提醒合併成 agy 收得到的 {"additional_context"}。
規則：
  R1 登記不另抄：讀同目錄 hook-index.json（event、matcher、script、archived），腳本在任一並列包的 hooks/ 找得到才跑
  R2 只轉 UserPromptSubmit／PostToolUse／SessionStart；開場不重跑 h26／h27（它們自己認得 agy）；h30 不跑（Claude 外掛重載專用）
  R3 專案根＝fos_gate.project_root(cwd)；未納管（fos_gate.managed）→ 不輸出。帳號路由換掉 HOME 時比照 fos_gate R7 還原
  R4 工具名與欄位用 fos_gate.agy_tool 翻譯，另認讀檔、抓網頁、搜尋；翻不出來 → 不跑（提醒不是守門，出錯一律放行）
  R5 平行跑，BUDGET 秒內收得到才算（agy 對可攜 hook 固定 30 秒逾時）；合併後超過 LIMIT 字元截斷
  R6 UserPromptSubmit 被 hook 擋（exit 2｜decision=block）→ {"decision":"deny","reason"}
架構：由小包 formula-os-update/agy-bridge/hooks.json 呼叫；import fos_gate；test=tests/test_agy_bridge.py
流程：δ = 讀 stdin → 認專案 → 翻成 Claude 形狀 → 依登記挑 hook → 平行跑 → 合併 → additional_context｜deny → exit 0
"""
import json
import os
import re
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fos_gate

HOOKS = Path(__file__).resolve().parent
EVENTS = ("UserPromptSubmit", "PostToolUse", "SessionStart")
SKIP = {"h26_resident_inject.py", "h27_user_prefs_inject.py", "h30_plugin_reload_notice.py"}
BUDGET = 22
LIMIT = 9000


def claude_tool(d, cwd):
    """可攜載荷的工具 → (Claude 工具名, tool_input)；跟提醒無關或讀不懂 → None。"""
    name, args = d.get("tool_name"), d.get("tool_input")
    if not isinstance(name, str) or not isinstance(args, dict):
        return None
    prof = d.get("tool_profile") if isinstance(d.get("tool_profile"), dict) else {}
    kind, given = prof.get("name"), prof.get("input") if isinstance(prof.get("input"), dict) else {}
    if kind == "web.fetch":
        return "WebFetch", {"url": given.get("url", "")}
    if kind == "web.search":
        return "WebSearch", {"query": " ".join(q for q in given.get("queries") or [] if isinstance(q, str))}
    if kind == "file.read" or name in ("read_file", "view_file"):
        p = given.get("path") or args.get("Path") or args.get("AbsolutePath")
        return ("Read", {"file_path": os.path.join(cwd, fos_gate._plain_path(p))}) if isinstance(p, str) and p else None
    try:
        return fos_gate.agy_tool(name, args, cwd)
    except fos_gate.AgyUnreadable:
        return None


def scripts(event, tool="", hooks=HOOKS):
    """登記在此事件、matcher 符合、且已安裝的 hook 路徑（依登記順序去重）。"""
    out = []
    for h in json.loads((hooks / "hook-index.json").read_text(encoding="utf-8"))["hooks"]:
        if h.get("event") != event or h.get("archived") or h.get("script") in SKIP:
            continue
        m = h.get("matcher") or ""
        if event == "PostToolUse" and m not in ("", "*") and not re.fullmatch(m, tool):
            continue
        found = next(iter(sorted(hooks.parent.parent.glob(f"*/hooks/{h['script']}"), key=lambda p: p.parent != hooks)), None)
        if found and found not in out:
            out.append(found)
    return out


def run_one(script, body, env, cwd, deadline):
    """→ (結束碼, stdout, stderr)；逾時或起不來 → None。"""
    try:
        p = subprocess.Popen([sys.executable, str(script)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             cwd=cwd, env=dict(env, CLAUDE_PLUGIN_ROOT=str(script.parent.parent)), start_new_session=True)
    except OSError:
        return None
    try:
        out, err = p.communicate(body, timeout=max(0.1, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except OSError:
            pass
        return None
    return p.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")


def reading(event, result):
    """單支結果 → (提醒文字, 擋的原因)。純文字 stdout 只有開場與送出訊息算提醒（同 Claude Code）。"""
    if result is None:
        return "", ""
    rc, out, err = result
    if rc == 2:
        return ("", err.strip()) if event == "UserPromptSubmit" else (err.strip(), "")
    if rc != 0:
        return "", ""
    try:
        d = json.loads(out)
    except ValueError:
        d = None
    if not isinstance(d, dict):
        return ("" if event == "PostToolUse" else out.strip()), ""
    h = d.get("hookSpecificOutput") if isinstance(d.get("hookSpecificOutput"), dict) else {}
    text, why = str(h.get("additionalContext") or "").strip(), ""
    if d.get("decision") == "block":
        reason = str(d.get("reason") or "").strip()
        if event == "UserPromptSubmit":
            why = reason
        else:
            text = "\n".join(x for x in (text, reason) if x)
    return text, why


def bridge(d):
    """可攜載荷 → 要輸出的 dict；沒有提醒 → None。"""
    event, cwd = d.get("hook_event_name"), d.get("cwd")
    if event not in EVENTS or not isinstance(cwd, str) or not cwd:
        return None
    root = fos_gate.project_root(cwd)
    env = dict(os.environ, CLAUDE_PROJECT_DIR=root)
    if not fos_gate.managed(env=env):
        return None
    user = fos_gate.account_user_dir()
    if user:
        env.update(AI_CORE_USER_DIR=user, HOME=fos_gate.login_home())
    body = {"hook_event_name": event, "session_id": d.get("session_id") or "", "cwd": cwd, "transcript_path": "", "fos_host": "agy"}
    tool = ""
    if event == "UserPromptSubmit":
        body["prompt"] = d.get("prompt") or ""
    elif event == "SessionStart":
        body["source"] = "startup"
    else:
        t = claude_tool(d, cwd)
        if t is None:
            return None
        tool = t[0]
        body.update(tool_name=tool, tool_input=t[1], tool_response=d.get("tool_result"), tool_use_id=d.get("tool_use_id") or "")
    todo = scripts(event, tool)
    if not todo:
        return None
    raw, deadline = json.dumps(body, ensure_ascii=False).encode("utf-8"), time.monotonic() + BUDGET
    where = cwd if os.path.isdir(cwd) else root
    with ThreadPoolExecutor(len(todo)) as ex:
        got = [reading(event, r) for r in ex.map(lambda s: run_one(s, raw, env, where, deadline), todo)]
    deny = next((w for _, w in got if w), "")
    if deny:
        return {"decision": "deny", "reason": deny}
    text = "\n\n".join(t for t, _ in got if t)
    if len(text) > LIMIT:
        text = text[:LIMIT].rstrip() + "\n…（提醒過長已截斷）"
    return {"additional_context": text} if text else None


def main():
    d = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    out = bridge(d) if isinstance(d, dict) else None
    if out:
        print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 — 提醒出錯不影響對話
        pass
    sys.exit(0)
