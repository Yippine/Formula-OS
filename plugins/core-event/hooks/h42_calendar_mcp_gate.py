#!/usr/bin/env python3
"""h42 CalendarMcpGate（PreToolUse：mcp__*Google_Calendar__create_event｜update_event｜delete_event＋Bash；SingleWriterLaw；SSOT＝events-contract §零 AuthorityLaw）

定義：直接寫 Google 日曆的 MCP／gws 呼叫 → deny（exit 2）並指向 /event-* skill。
規則：
  R1 建／改／刪日曆事件只走 /event-create｜update｜archive（經 event_sync.py）
  R2 MCP create_event／update_event／delete_event → deny
  R3 Bash 直呼 gws calendar events insert／patch／update／delete／move／import／quickAdd → deny；
     官方 gwscli calendar create_event／update_event／delete_event 同擋（GwsRouteLaw：gwscli＝AI 端預設，日曆寫入仍只經 event skills）
  R4 例外：本輪使用者原話點名用 MCP／gws 直寫 → 放行
  R5 讀取類（list／get／search／suggest_time／respond_to_event）不擋
  R6 deny＝exit 2；出錯放行
  R7 成因：create_event 未給 calendarId → 落主日曆 AI Team，繞過 RouteLaw
架構：PreToolUse（matcher 見標題）；test=test_h42_calendar_mcp_gate.py
流程：δ = 讀 stdin → 日曆寫入 → 點名直寫 exit 0｜否則 exit 2
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import os
import re
import sys

MCP_OPS = {"create_event": "create", "update_event": "update", "delete_event": "archive"}
GWS_WRITE_RE = re.compile(r"\bgws\b[^\n;&|]*\bcalendar\b[^\n;&|]*\bevents\b[^\n;&|]*\b(insert|patch|update|delete|move|import|quickAdd)\b")
GWSCLI_WRITE_RE = re.compile(r"\bgwscli\b[^\n;&|]*\bcalendar\b[^\n;&|]*\b(create_event|update_event|delete_event)\b")
USER_OK_RE = re.compile(r"(?i)((日曆|行事曆|calendar)[^\n。]{0,12}(MCP|gws)|(MCP|gws)[^\n。]{0,12}(日曆|行事曆|calendar))")
_BLOCK_RE = re.compile(r"<(system-reminder|task-notification|cross-session-message|local-command-stdout|local-command-caveat)\b[^>]*>.*?</\1(?:\s[^>]*)?>", re.S)
_SKIP_CONT = ("Base directory for this skill", "Stop hook feedback")


def user_prompt(transcript_path: str) -> str:
    """本輪使用者本人原話（剝注入段；門鈴／系統注入 isMeta → 空；斜線指令只取 args）"""
    last = None
    try:
        with open(transcript_path, encoding="utf-8") as f:
            for line in f:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                if o.get("type") != "user":
                    continue
                c = (o.get("message") or {}).get("content")
                if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
                    continue
                s = c if isinstance(c, str) else " ".join(
                    b.get("text") or "" for b in c or [] if isinstance(b, dict) and b.get("type") == "text")
                if not s.strip() or s.lstrip().startswith(_SKIP_CONT):
                    continue
                last = (o, s)
    except (OSError, TypeError):
        return ""
    if not last or last[0].get("isMeta"):
        return ""
    s = last[1]
    if "<command-name>" in s:
        m = re.search(r"<command-args>(.*?)</command-args>", s, re.S)
        s = m.group(1) if m else ""
    return _BLOCK_RE.sub("", s).strip()


def decide(tool_name: str, tool_input: dict, prompt: str = "") -> str | None:
    """→ deny 訊息｜None"""
    if tool_name == "Bash":
        cmd = tool_input.get("command") or ""
        m = GWS_WRITE_RE.search(cmd)
        if not m:
            m2 = GWSCLI_WRITE_RE.search(cmd)
            if not m2:
                return None
            return _deny(f"gwscli calendar {m2.group(1)}", MCP_OPS[m2.group(1)], prompt)
        what, op = f"gws calendar events {m.group(1)}", {"insert": "create", "delete": "archive"}.get(m.group(1), "update")
    elif "Google_Calendar__" in tool_name and tool_name.rsplit("__", 1)[-1] in MCP_OPS:
        what, op = tool_name.rsplit("__", 1)[-1], MCP_OPS[tool_name.rsplit("__", 1)[-1]]
    else:
        return None
    return _deny(what, op, prompt)


def _deny(what: str, op: str, prompt: str) -> str | None:
    if prompt and USER_OK_RE.search(prompt):
        return None
    return (f"✖ [h42 calendar-mcp-gate] 禁止繞過 event skills 直寫 Google 日曆（{what}）：建／改／刪事件改用 "
            f"/event-{op}（落哪本日曆依 events-contract RouteLaw：公事／私事 × 誰執行）。"
            "唯一例外：使用者本輪原話點名用日曆 MCP／gws 直寫。")


def main() -> int:
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return 0
    name, ti = data.get("tool_name") or "", data.get("tool_input") or {}
    if decide(name, ti) is None:          # 不命中就不讀 transcript
        return 0
    msg = decide(name, ti, user_prompt(data.get("transcript_path") or ""))
    if msg:
        sys.stderr.write(msg + "\n")
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(1 if os.environ.get("FOS_FAIL_CLOSED") else 0)   # agy：出錯要擋（fos_gate R7）
