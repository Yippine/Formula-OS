#!/usr/bin/env python3
"""h7 子模組 TurnHints（由 h7_attention_inject 呼叫；自 h7_attention_inject 拆出，SizeLaw 261119）

定義：本輪 user 輸入（state, prompt, written, root）→ 提示字串（⟪ReplyFirst⟫＋⟪直出⟫＋⟪PasteReply⟫ 合併，無則空）。
規則：
  R1 順序：reply_first_line、direct_decide 的 line（⟪直出⟫）、paste_reply_line，非空才換行相接
  R2 direct_decide 回報 changed 且有 state_path → 黏性寫回 session-mode 狀態檔（失敗忽略）
  R3 role 預設 develop
  R4 HubDirectOutLaw：中心討論端直出（h7_direct_ask.state_direct_out）→ 不判 ⟪直出⟫（主提示已恆直出），ReplyFirst／PasteReply 照常
  R5 SteerLaw（agents-contract）：本窗有子代理在跑（steer_line，由 h7 對使用者輸入與門鈴呼叫；系統完成通知不提示）→ ⟪Steer⟫ 改方向就續傳同一支，不作廢重開
  R6 SuperviseSeat（monitor-contract climb-law）：正式中心最新討論端、執行目標進行中卻沒有活監督 → ⟪監督⟫ 附照抄指令（supervise_tail；每窗 30 分查一次，∵ 目標可能在進場後才設、監督可能意外結束）
架構：被 h7_attention_inject 在 user 半步寫好後呼叫；import h7_direct_ask；test=test_h7_feed.py,test_reply_gate.py,test_h7_paste_reply.py,test_h7_steer.py,test_h7_supervise.py
流程：δ = turn_hints → direct_decide →（changed ⊕ 寫回 state_path）→ join 非空者
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import aicore_paths
from h7_direct_ask import direct_decide, state_direct_out


def _compact(data):
    if data.get("apply") is not True or data["result"] not in {"unchanged", "ok", "partial", "busy", "blocked", "error"}:
        raise ValueError("無法確認送出結果")
    if not isinstance(data["files"], list) or not isinstance(data["rings"], list):
        raise ValueError("缺少逐檔或門鈴結果")
    out = {k: data[k] for k in ("result", "rings", "ring_todo", "ring_error", "chat", "old_scroll", "log_error", "note") if k in data}
    out["files"] = []
    for row in data["files"]:
        brief = {k: v for k, v in row.items() if v and (k.startswith("snooze") or k in
                 ("hub", "file", "result", "why", "error", "held", "held_why", "restored", "blocked", "quiet_why", "expired"))}
        for k in ("cards", "moved"):
            errors = [x for x in row.get(k, []) if x.get("error")]
            if errors:
                brief[k] = errors
        for k in ("home", "rerender"):
            if k in row and row[k]["result"] != "ok":
                brief[k] = row[k]
        out["files"].append(brief)
    return json.dumps(out, ensure_ascii=False, separators=(",", ":"))


def _home_hint(state, prompt, root):
    if state.get("role") != "discuss" or not prompt.strip():
        return
    reply = re.match(r"^[ \t]*/session-reply(?=\s|$)", prompt)
    if not reply and prompt.lstrip().startswith(("/", "<command-", "<system-", "<cross-session-message")):
        return
    try:
        script = aicore_paths.sessions_script("session_views.py").resolve()
        if str(script.parent) not in sys.path:
            sys.path.insert(0, str(script.parent))
        import hub_feed_live as live
        center = (Path(root) / state["acs_session_id"]).resolve()
        hub = live.center_live(center)
        if not hub:
            return
        if not reply:
            run = f"python3 {script.with_name('hub_ledgers.py')} {hub}"
            missed = ("這段話提到 /session-reply 但不在開頭，掛鉤沒有自動送出首頁的改動：使用者若是要送出，先跑 "
                      f"python3 {script} scroll consume {center.name} --role discuss --apply，再處理這段話；只是談到它就不用跑。"
                      if "/session-reply" in prompt else "")
            return (missed + f"若這段話是在回首頁上的某一項，先用 {run} task-list 查 uid，"
                    f"轉送或回答後跑 {run} task-replied {{uid}} --quote '使用者原話' --apply。")
        only, _ = live.split_prompt(prompt, live.live_centers(center))
        cmd = [sys.executable, str(script), "scroll", "consume", center.name, *only, "--role", "discuss", "--apply", "--rings", "later"]
        env = dict(os.environ, SESSION_VIEWS_AI_CORE=str(center.parents[1]), PYTHONUTF8="1")
        run = subprocess.run(cmd, cwd=str(script.parent), env=env, stdin=subprocess.DEVNULL,
                             capture_output=True, timeout=15, check=True)
        data = json.loads(run.stdout)
        result = _compact(data)
        ring = (f"先跑 python3 {script} scroll consume {center.name} --role discuss --apply --rings only 響鈴（不會再送字），"
                "再逐筆 SendMessage 它回的 rings[]。" if data.get("ring_todo") else "")
        return (f"⟪ReplyFirst⟫ 掛鉤已執行送出並刷新，逐檔結果如下，勿再跑一般的 consume。{ring}"
                "照 files 的 error、held、blocked、restored、snooze 與其他異常轉告，再處理 chat。 " + result)
    except Exception:
        return None  # 無法確認時由原 ReplyFirst 指引重跑


def turn_hints(state: dict, prompt: str, written: str, root, state_path=None) -> str:
    """本輪 user 輸入的附加提示：⟪直出⟫（DirectAskLaw 指令點名＋DirectStickyLaw 連續追問黏性）＋貼 plain 路徑指路（PasteReply）。"""
    line, changed = (None, False) if state_direct_out(state, root) else direct_decide(state, prompt)
    if changed and state_path:
        try:
            Path(state_path).write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
    cmd = aicore_paths.unpaste(prompt)   # 整段貼上的指令也算數；⟪直出⟫與貼路徑仍看原文
    hint = _home_hint(state, cmd, root)
    if hint and hint.startswith("⟪ReplyFirst⟫"):
        return hint
    return "\n".join(x for x in (reply_first_line(state, cmd, written, root), hint, line,
                                  paste_reply_line(state, prompt, written, root)) if x)


# ReplyFirst（261119 ReplyGateFix）：
# 首行 /session-reply（不論後面帶不帶字）→ 第一個動作固定是 consume --fast；後面的字＝附言，清完再答。Stop 端由 h3 H3-REPLY-CONSUME 保底。
REPLY_FIRST_RE = re.compile(r"\A\s*/(?:[\w-]+:)?session-reply(?![\w-])|<command-name>/(?:[\w-]+:)?session-reply</command-name>")


def reply_first_line(state: dict, prompt: str, written: str, root):
    """discuss／solo 端且本輪首行是 /session-reply → 注入「第一個呼叫＝scroll consume --fast」；否則 None。"""
    role = state.get("role") or "develop"
    if role not in ("discuss", "solo") or not REPLY_FIRST_RE.search(prompt or ""):
        return None
    acs = state["acs_session_id"]
    chat = (Path(root) / acs / written).as_posix()
    return (f"⟪ReplyFirst⟫ 本輪是 /session-reply：後面帶的字＝附言，不是改成一般問答。第一個工具呼叫必須是 "
            f"`python3 {{sessions-contract/scripts/session_views.py}} scroll consume {acs} [{{選擇器}}…] --role {role} --brief --fast "
            f"--chat-file {chat}`（附言若是選擇器／子 ACS 照 session-reply Step 1–2 放進去；送回覆與已閱單位、未改單位照 UnchangedKeep 留卷軸），"
            f"清完才回答附言；本輪沒跑 consume，Stop 閘 H3-REPLY-CONSUME 會擋一次。")


# PasteReply：行首貼 plain 路徑＝/session-reply {acs} {n}；解析與對位由 scroll.py consume --paste 判，此處只粗篩
PASTE_HINT_RE = re.compile(r"^[\[`\s]*(?:[？?]\s*)?[\[`\s]*(?:[^\s`\[\]()]*/)?\d{3,}(?:-\d{3,})?-(?:ai|writer-[\w.-]+?)\.plain\.md"
                           r"|^[ 	]*(?:[？?][ 	]*)?`?\[?\d{6}-(?:\d{6}-)?[\w-]+?"
                           r"(?:(?:/|[ 	]*\\?[|｜][ 	]*)\d{1,5}(?:-\d{1,5})?(?:(?:/|[ 	]*\\?[|｜][ 	]*)[SDTQRNIW]\d*)?"
                           r"|[ 	]*\\?[|｜][ 	]*(?:[A-Za-z]*[0-9]+|第[ 	]*[0-9]+[ 	]*輪))"
                           r"\]?`?(?:[ 	]*[（(]來自[^）)\n]*[）)])?[ 	]*[？?]?[ 	]*$", re.M)


def paste_reply_line(state: dict, prompt: str, written: str, root):
    """discuss／solo 端且有行首 plain 路徑 → 指路 session-reply（consume --paste 本輪 user 半步）。None＝不介入。"""
    role = state.get("role") or "develop"
    if role not in ("discuss", "solo") or not PASTE_HINT_RE.search(prompt or ""):
        return None
    acs = state["acs_session_id"]
    src = (Path(root) / acs / written).as_posix()
    return (f"⟪PasteReply⟫ 使用者在對話框行首貼了 plain 路徑或整行指標＝/session-reply（點名該項目、turn 或塊；"
            f"塊內未改＝已閱清掉；其餘文字＝對它的回覆，逐字）："
            f"本輪照 session-reply Step 2–7 執行，選擇器改用 `scroll consume {acs} --paste {src} --role {role}`"
            f"（先 dry-run 看 paste／paste_unmatched，Classify 後加 --apply〔＋--to-develop〕）；"
            f"路徑前後加「？」＝提問（AskMark，D414.1）：ask[] 的塊由你回答，單位留卷軸不清，答不了轉開發端也照留；"
            f"有 paste_items 或 paste_turns 時照 session-reply 的指標流程處理；result=paste_none／paste_no_unit → 照一般對話處理，不轉送。")


# SteerLaw
STEER_WINDOW_H = 2


def running_agents(rows, ccs, now):
    """h31 帳：本窗 STEER_WINDOW_H 小時內派出、尚無同 ph stop 的子代理描述（SendMessage 續跑者帳上無 pre，不列；agy 委派只記 pre 不記 stop，也不列）。"""
    lo = now - dt.timedelta(hours=STEER_WINDOW_H)
    stopped, out = {}, []
    for r in rows:
        if r.get("ccs") == ccs and r.get("ev") == "stop":
            stopped[r.get("ph")] = max(stopped.get(r.get("ph"), ""), r.get("ts") or "")
    for r in rows:
        if r.get("ccs") != ccs or r.get("ev") != "pre" or str(r.get("fam") or "").startswith("ext:") or (r.get("ts") or "") <= stopped.get(r.get("ph"), ""):
            continue
        try:
            if dt.datetime.fromisoformat(r["ts"]) >= lo:
                out.append(r.get("desc") or "未命名")
        except (KeyError, ValueError):
            pass
    return out


def steer_line(ccs, now, kind=None, rows=None):
    """使用者輸入（kind=None）或門鈴（kind=doorbell）且本窗有子代理在跑 → ⟪Steer⟫ 一行；其餘 None。"""
    if not ccs or kind not in (None, "doorbell"):
        return None
    if rows is None:
        import h31_agent_model_gate
        rows = h31_agent_model_gate.ledger_rows(now)
    names = running_agents(rows, ccs, now)
    if not names:
        return None
    return (f"⟪Steer⟫ 本窗還有 {len(names)} 支子代理可能在跑（{'、'.join(names[:4])}）：本輪若改了方向 → 用 SendMessage 告訴同一支"
            f"「保留什麼／改什麼／停做什麼」，不停掉重開；只有整份產出都用不到、或即將做不可逆動作才 TaskStop；沒改方向就不用理。")


def steer_tail(ccs, now=None, kind=None):
    """steer_line 的接尾形（前置換行；無提示或任何例外 → 空字串），供 h7 兩個出口直接相加。"""
    try:
        line = steer_line(ccs, now or dt.datetime.now().astimezone(), kind)
    except Exception:  # noqa: BLE001
        return ""
    return "\n" + line if line else ""


SUPERVISE_HINT_S = 1800


def _supervise_query(acs, ccs):
    import aicore_paths
    r = subprocess.run([sys.executable, str(aicore_paths.sessions_script("sv_supervise.py")), acs, "--ccs", ccs],
                       capture_output=True, text=True, timeout=20)
    return json.loads(r.stdout or "{}")


def supervise_tail(state, ccs, root, state_dir, query=_supervise_query):
    """正式中心最新討論端缺監督 → 前置換行的一行提示；其餘或任何例外 → 空字串。節流戳記在查詢前寫，查不到也不重試。"""
    try:
        if state.get("role") != "discuss" or not ccs:
            return ""
        acs = state["acs_session_id"]
        import persona_paths as pp
        import yaml
        md = (Path(root) / acs / "SESSION.md").read_text(encoding="utf-8")
        stamp = Path(state_dir) / ("supervise-hint-%s" % ccs)
        if pp.fm_scalar(md, "discuss_last") != ccs or (stamp.exists() and time.time() - stamp.stat().st_mtime < SUPERVISE_HINT_S):
            return ""
        if not pp.hub_of_fm_root(next(yaml.safe_load_all(md)), Path(root).parent):
            return ""
        stamp.touch()
        v = query(acs, ccs)
    except Exception:  # noqa: BLE001
        return ""
    if v.get("register"):
        return "\n⟪監督⟫ 執行目標進行中但沒有監督：本輪順手照抄掛上（monitor-create Step 2–4；平常靜默）：%s" % v["register"]
    if v.get("via") == "inherit":
        return "\n⟪監督⟫ 執行目標的監督還在舊討論端：重跑 discuss-enter，照 monitors.inherit[].recreate 接手。"
    return ""


def tails(state, ccs, root, state_dir, now=None, kind=None):
    """h7 兩個出口共用的接尾提示。"""
    return steer_tail(ccs, now, kind) + supervise_tail(state, ccs, root, state_dir)


def turn_write_hint(acs, role):
    # solo 無 develop-close，交辦完成時須明示結清，避免換窗重派。
    close = " --solo-close" if role == "solo" else ""
    hint = "（手上交辦還沒做完就拿掉 --solo-close）" if close else ""
    return f"`session_views.py turn-write {acs} --role {role} --kind ai{close} --from-file {{草稿}} --apply`{hint}"
