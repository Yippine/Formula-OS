#!/usr/bin/env python3
"""stop_chat_record — h3 Stop 收工的 ChatRecordLaw 段（自 h3_stop_gate 拆出，SizeLaw）

定義：討論端／solo 端直接回在對話的內容 → 入檔；聊天模式轉入聊天卡（HubChatRoute）。
規則：
  R1 h3 以 `from stop_chat_record import …` 重新匯出，他處以 h3.X 取用
  R2 對外函式：chat_record(session_id, cwd_path, transcript_path, last_msg)、direct_out_of(session_id, cwd_path)；其餘 _ 前綴為內部
  R3 HubDirectOutLaw：中心討論端直出 → 入檔時放行指標連結閘與 NamedWaitGate（SESSION_ALLOW_UNLINKED／SESSION_CHAT_RECORD），直出內容不因指標格式寫不進而觸發孤兒閘
架構：被 h3_stop_gate import；import aicore_paths／stop_gate_scans／h7_direct_ask；test=test_h3_chat_record.py
流程：δ = transcript 本輪回覆 → 判聊天模式／目標卡 → 寫 turn 或聊天卡
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import aicore_paths
from stop_gate_scans import _session_mode_state
from h7_direct_ask import state_direct_out


def direct_out_of(session_id: str, cwd_path: Path) -> bool:
    """本窗是否中心討論端直出（HubDirectOutLaw；判準 SSOT＝h7_direct_ask.hub_direct_out）。fail-silent＝False。"""
    try:
        return state_direct_out(_session_mode_state(session_id, cwd_path), aicore_paths.resolve_aicore_root() / "sessions")
    except Exception:  # noqa: BLE001
        return False


# ChatRecordLaw：討論端／solo 端直接回在對話的內容（聊天模式、使用者要求直接回、solo 忘了寫檔）
# 也入檔——Stop 時取本輪 assistant 文字，去掉 T4 路徑行後仍有實質內容 → 逐字寫成本輪 ai turn（配對 h7 的 user 半步），
# 隨後 scroll_sync 接進卷軸；對話照樣直接顯示。開發端不收（T1 恆寫檔＋孤兒閘／響鈴閘）。
_CHAT_SEP = r"[ \t]*\\?[|｜][ \t]*"
_CHAT_PTR = (r"`?(?P<acs>[0-9]{6}-[\w.-]*?)" + _CHAT_SEP
             + r"(?:(?P<round>第[ \t]*[0-9]+[ \t]*輪)|(?P<value>[A-Za-z]*[0-9]+(?:-[0-9]+)?))"
             + r"(?:" + _CHAT_SEP + r"(?P<item>[SDTQRNIW][0-9.]*))?`?")
CHAT_POINTER_RE = re.compile(r"^\s*" + _CHAT_PTR + r"\s*$")
_CHAT_LABEL = r"(?:已寫入|已推播|已投遞|已回覆|已回報|待裁決|已整理|已展開|未展開|已入摘要帳)"
# 標籤後面只認路徑、代號或空白；接中文句子（「已整理三張重複的卡」）是要留的白話
_CHAT_REF = r"(?:`?(?:[^\s，。；、]*/[^\s，。；、]*|[^\s，。；、]+\.(?:md|json|yaml)|[!-~]+)`?|無新檔。?|無。?)"
CHAT_T4_RE = re.compile(
    r"^\s*(?:" + _CHAT_LABEL + r"[：:]?\s*" + _CHAT_REF + r"?|無新檔。?|等 [0-9]+ 項|寫入失敗[：:].+|"
    r"[\w./~-]+\.(?:md|json|yaml)|(?:" + _CHAT_LABEL + r"[：:]\s*)?" + _CHAT_PTR
    + r"(?:[ \t]*[（(][^）)\n]+[）)])?)\s*$")
CHAT_MIN_CHARS = 10
# RepeatGate：scroll.py 每輪印的寫入狀態行（「卷軸：仍在等 N 筆…」「卷軸：已延後→已補寫…」）是工具回報，
# 每次 /session-reply 都一樣——不入檔，避免同一句一再成為新 turn
CHAT_STATUS_RE = re.compile(r"^\s*卷軸：(?:仍在等|已延後)(?!.*未寫入).*$")


def _turn_assistant_text(transcript_path: str) -> str:
    """transcript 最後一則真使用者輸入（非 tool_result）之後的 assistant 文字塊，依序串接。"""
    out = []
    try:
        with open(transcript_path, encoding="utf-8") as f:
            for line in f:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                t = o.get("type")
                c = (o.get("message") or {}).get("content")
                if t == "user":
                    if isinstance(c, str) or (isinstance(c, list) and any(
                            isinstance(b, dict) and b.get("type") == "text" for b in c)):
                        out = []
                elif t == "assistant" and isinstance(c, list):
                    out += [b.get("text") or "" for b in c if isinstance(b, dict) and b.get("type") == "text"]
    except OSError:
        return ""
    return "\n\n".join(x.strip() for x in out if x and x.strip())


def _tail_reply(transcript_path: str):
    """本輪最後一個工具呼叫之後的 assistant 文字塊 → (文字列, 尾端是否仍為工具呼叫)；讀檔失敗 → None。"""
    out, tail_tool = [], False
    try:
        with open(transcript_path, encoding="utf-8") as f:
            rows = [json.loads(l) for l in f if l.strip().startswith("{")]
    except (OSError, ValueError):
        return None
    for o in rows:
        c = (o.get("message") or {}).get("content")
        if o.get("type") == "user" and (isinstance(c, str) or (isinstance(c, list) and any(
                isinstance(b, dict) and b.get("type") == "text" for b in c))):
            out, tail_tool = [], False
        elif o.get("type") == "assistant" and isinstance(c, list):
            for b in (x for x in c if isinstance(x, dict)):
                if b.get("type") == "tool_use":
                    out, tail_tool = [], True
                elif b.get("type") == "text" and (b.get("text") or "").strip():
                    out, tail_tool = out + [b["text"].strip()], False
    return out, tail_tool


def _turn_reply_text(transcript_path: str, last_msg: str = "") -> str:
    """ReplyOnlyLaw：
    ChatRecordLaw 只收「給使用者的回答」＝本輪最後一個工具呼叫之後的 assistant 文字，不收工具間旁白。
    來源優先 Stop 輸入 last_assistant_message（Claude Code 2.1.x 起提供）——Stop 觸發時 transcript 常尚未寫入
    最後一則回答（實查 60e9f809：4464／4468／4469 無旁白 → 讀到空、整輪漏記；4465 只讀到旁白）；
    缺欄位（舊版）→ 讀 transcript 尾段，讀不到尾段回答時短暫重讀（最多約 1.8 秒）。"""
    if last_msg and last_msg.strip():
        return last_msg.strip()
    import time
    for _ in range(6):
        r = _tail_reply(transcript_path)
        if r is None:
            return ""
        if r[0] and not r[1]:
            return "\n\n".join(r[0])
        time.sleep(0.3)
    return ""


# HubChatRoute（使用者回饋）：正式中心討論端的聊天輪
# → 原話＋回覆寫進該中心的聊天 ACS（hubs/{中心}.json chat_acs；缺鍵 → SESSION.md 標 `chat: {中心}` 的 active 卡），
# 中心 user 半步標 ai_skipped=chat:{acs}|{n}，不進中心工作卷軸；找不到聊天卡或聊天卡非 active → 照舊寫進中心。
# 聊天輪判準：以 /session-hub-chat 進場
# （session-mode state.chat=true）整窗即聊天模式；/session-hub-discuss 重進＝切回工作。舊標記若殘留入檔前仍去除。
CHAT_MARK = "⟪聊天⟫"
CHAT_MARK_RE = re.compile(r"^\s*" + re.escape(CHAT_MARK) + r"\s*", re.M)
def _chat_target(acs_dir: Path, sv: Path):
    """正式中心 → 該中心聊天卡 ACS 目錄｜None（判準 SSOT＝sv_config.hub_chat_card）。"""
    if str(sv.parent) not in sys.path:
        sys.path.insert(0, str(sv.parent))
    import sv_config
    name = sv_config.hub_chat_card(acs_dir)
    return acs_dir.parent / name if name else None


def _chat_turn_target(st: dict, acs_dir: Path, sv: Path):
    """HubChatMode：只有以 /session-hub-chat 進場（state.chat）的討論端才轉入聊天卡，
    整輪不論有無工具、標記；工作模式（/session-hub-discuss）不再逐輪判斷轉入，防汙染聊天卡。查卡失敗 → None（退回寫進本 ACS）。"""
    if (st.get("role") or "develop") != "discuss" or not st.get("chat"):
        return None
    try:
        return _chat_target(acs_dir, sv)
    except Exception:
        return None


def _chat_route(session_id: str, acs_dir: Path, tdir: Path, last: dict, body: str, sv: Path):
    import fcntl
    try:
        said = (acs_dir / str(last.get("user") or "")).read_text(encoding="utf-8").strip()
    except OSError:
        said = ""
    draft = tdir / (".chat-route-%s.md" % aicore_paths.ccs8(session_id))
    draft.write_text("> 聊天（HubChatRoute：自中心 %s 對話直出，h3 收工時轉入）\n\n**你：** %s\n\n%s\n"
                     % (acs_dir.name, said or "（原話缺）", body), encoding="utf-8")
    try:
        r = subprocess.run([sys.executable, str(sv), "turn-write", tdir.name, "--role", "discuss", "--kind", "ai",
                            "--from-file", str(draft), "--new", "--keep", "--distinct", "--apply"],
                           capture_output=True, text=True, timeout=60, env={**os.environ, "CLAUDE_CODE_SESSION_ID": session_id})
    finally:
        draft.unlink(missing_ok=True)
    if r.returncode != 0:
        return {"rc": r.returncode, "out": (r.stderr or r.stdout or "")[-200:], "route": tdir.name}
    try:
        idx = json.loads(r.stdout).get("index")
    except ValueError:
        idx = None
    fd = os.open(str(acs_dir / aicore_paths.TURN_LOCK_NAME), os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        lp = acs_dir / "SESSIONLIST.json"
        sl = json.loads(lp.read_text(encoding="utf-8"))
        for t in sl.get("turns", []):
            if t.get("index") == last.get("index") and t.get("user") == last.get("user") and not t.get("ai"):
                t["ai_skipped"] = "chat:%s|%s" % (tdir.name, idx if idx is not None else "?")
        tmp = lp.with_suffix(".json.chat-tmp")
        tmp.write_text(json.dumps(sl, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, lp)
    finally:
        os.close(fd)
    return {"rc": 0, "route": tdir.name, "index": idx}


def chat_record(session_id: str, cwd_path: Path, transcript_path: str, last_msg: str = ""):
    """ChatRecordLaw：見上；fail-silent，只寫不擋。回傳寫入結果 dict 或 None。"""
    try:
        st = _session_mode_state(session_id, cwd_path)
        role = (st or {}).get("role") or "develop"
        if not st or role not in ("discuss", "solo") or not (transcript_path or last_msg):
            return None
        text = _turn_reply_text(transcript_path, last_msg)
        body = "\n".join(l for l in text.splitlines() if not CHAT_T4_RE.match(l) and not CHAT_STATUS_RE.match(l)).strip()
        if len(re.sub(r"\s", "", body)) < CHAT_MIN_CHARS:
            return None
        sv = aicore_paths.sessions_script("session_views.py")
        acs_dir = aicore_paths.resolve_aicore_root() / "sessions" / st["acs_session_id"]
        sl = json.loads((acs_dir / "SESSIONLIST.json").read_text(encoding="utf-8"))
        rel = aicore_paths.turns_dir(acs_dir, role, st.get("topic") or None).relative_to(acs_dir).as_posix()
        mine = aicore_paths.entries_of(
            [t for t in sl.get("turns", []) if "user" in t and t.get("kind") not in ("notification", "doorbell", "scheduled", "system")],
            session_id, lambda t: Path(str(t.get("user") or "")).parent.as_posix() == rel)
        last = max(mine, key=lambda t: int(t.get("index") or 0), default=None)
        if not last or last.get("ai") or last.get("ai_skipped") or not sv.is_file():
            return None   # 本輪已有 ai 檔（或無 user 半步）＝已入檔，不重寫
        me = aicore_paths.ccs8(session_id)
        tgt = _chat_turn_target(st, acs_dir, sv)
        body = CHAT_MARK_RE.sub("", body).strip() or body
        if tgt is not None:
            return _chat_route(session_id, acs_dir, tgt, last, body, sv)
        draft = acs_dir / (".chat-record-%s.md" % me)
        draft.write_text("> 對話直出（ChatRecordLaw：本輪直接回在對話的內容，h3 收工時逐字入檔）\n\n" + body + "\n", encoding="utf-8")
        env = {**os.environ, "CLAUDE_CODE_SESSION_ID": session_id}
        if state_direct_out(st, acs_dir.parent):   # HubDirectOutLaw：對話寫給人看的白話，不套 turn 指標格式閘
            env.update(SESSION_ALLOW_UNLINKED="1", SESSION_CHAT_RECORD="1")
        # solo 對話直出可能只是中途答問，保留處理中的認領，故不帶 --solo-close。
        try:
            r = subprocess.run([sys.executable, str(sv), "turn-write", st["acs_session_id"], "--role", role, "--kind", "ai",
                                "--from-file", str(draft), "--apply"],
                               capture_output=True, text=True, timeout=60, env=env)
        finally:
            draft.unlink(missing_ok=True)
        return {"rc": r.returncode, "out": (r.stdout or r.stderr or "")[-200:]}
    except Exception:
        return None
