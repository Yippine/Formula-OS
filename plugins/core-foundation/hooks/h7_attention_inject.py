#!/usr/bin/env python3
"""h7 AttentionInject（UserPromptSubmit；G^v4_1 主注入點）

定義：每 turn 前讀 Ω index top-k salience digest，注入 additionalContext（承載 turn_hints）。
規則：
  R1 非 KC 專案 → exit 0；認領鎖被他人持有 → exit 0
  R2 認領鎖＝自我連續性帳本單寫權（TTL 依 mode 分級，主動釋在 h8）；鎖守 STATE/RELATIONS/DEPTH/ledger；WAL/access-log/events append 無鎖
  R3 WAL 非空 ∨ index 過舊（>24h）→ omega_index rebuild（G^v4_2）
  R4 budget 超限（cap/day ∨ floor）→ exit 0；否則 top-k salience digest（≤2K）注入＋留痕＋記帳
  R5 attention 只感知供料（F_self salience map）；surface 與否屬 conscience
  R6 fail-silent：任何異常 exit 0，不阻斷 turn
架構：UserPromptSubmit；State 於 .claude/state/：attention-lock.json、attention-ledger.json、seam.json、rewake-ack.json（asyncRewake ack）、index-wal.jsonl（h6 WAL）、attention-trace.log；子模組 h7_direct_ask；test=test_h7_h3_notification.py，test_h7_hub_chat_mode.py，test_h7_user_turn_fidelity.py，test_h7_full_discuss_gate.py，test_h7_paste_reply.py，test_h7_direct_ask.py，test_ring_intent.py，test_reply_gate.py，test_item25_multi_discuss.py，test_turns_dir_and_roles.py
流程：δ = KC 專案∧持鎖 → rebuild？→ budget 檢查 → digest 注入 → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import os
import re
import subprocess
import sys
from datetime import datetime, date
from pathlib import Path

import state_paths

import aicore_paths
import persona_paths  # PersonaPorts：中心卡路徑唯一入口
from session_plain_hint import home_for_discuss, plain_flow_line

HOOKS_DIR = Path(__file__).resolve().parent
KC_ROOT = HOOKS_DIR.parents[1]
AI_CORE = aicore_paths.resolve_aicore_root()
STATE_DIR = aicore_paths.resolve_state_dir()   # 與 attention_digest 各自求值（h7 reload 時隨環境重算）
from attention_digest import (  # noqa: E402  搬移後重新匯出（測試／他腳本以 h7.X 取用不變）
    INDEX_PATH,
    WEIGHTS_PATH,
    WAL_PATH,
    LOCK_PATH,
    LEDGER_PATH,
    SEAM_PATH,
    TRACE_PATH,
    REWAKE_ACK_PATH,
    TTL_BY_MODE,
    DAILY_CAP,
    COOLDOWN_FLOOR_SECONDS,
    INDEX_STALE_SECONDS,
    IDLE_SEAM_SECONDS,
    TOP_K,
    DIGEST_CHAR_LIMIT,
    STATUS_WHITELIST,
    THETA_BASE,
    THETA_FLOOR,
    read_json,
    acquire_lock,
    maybe_rebuild_index,
    budget_ok,
    record_fire,
    seam_type,
    subagent_wake_line,
    event_line,
    emit_check_line,
    self_digest_line,
    build_digest,
    compose_digest_extras,
)


# session-mode：常駐同步開關狀態檔 + TTL
SESSION_MODE_TTL_SECONDS = 2 * 60 * 60
SESSIONS_ROOT = AI_CORE / "sessions"


def session_mode_state_path(session_id: str) -> Path:
    return STATE_DIR / f"session-mode-{session_id}.json"


EXPIRE_REASON = {}   # session_id → persistent 失效原因（session_mode_line 一次性提示用）


def persistent_invalid(state: dict, session_id: str):
    """persistent：不做 TTL，以登記為準——本窗仍登記於 SESSION.md（develop_ccs／discuss_ccs）且 ACS status=active 才有效。
    → 失效原因字串｜None（有效）。SESSION.md 不在 sessions/{acs}（已封存）→ 失效；讀檔異常 → 視為有效（fail-open，不誤關）。"""
    md = SESSIONS_ROOT / str(state.get("acs_session_id") or "") / "SESSION.md"
    if not state.get("acs_session_id") or not md.is_file():
        return "ACS 已不在 sessions/（封存或刪除）"
    try:
        ok, why = aicore_paths.mode_registration_ok(aicore_paths.read_card_seat(md.parent).unwrap(),
                                                    state.get("role") or "develop", session_id)
    except Exception:
        return None
    return None if ok else why


def read_session_mode(session_id: str, now: datetime):
    """讀 session-mode 狀態檔；不存在 → (None, None)；逾 TTL → (None, 待清路徑)。fail-silent。
    persistent=true → 改判 persistent_invalid，不看 TTL；失效原因記 EXPIRE_REASON。"""
    if not session_id:
        return None, None
    path = session_mode_state_path(session_id)
    if not path.exists():
        return None, None
    state = read_json(path, {})
    if state.get("persistent") and state.get("acs_session_id"):
        why = persistent_invalid(state, session_id)
        if why:
            EXPIRE_REASON[session_id] = why
            return None, path
        return state, None
    try:
        enabled_at = datetime.fromisoformat(state.get("enabled_at", ""))
        try:   # SlidingTTL：TTL 自最近活動起算＝max(enabled_at, last_heartbeat)
            hb = datetime.fromisoformat(state.get("last_heartbeat") or "")
            enabled_at = max(enabled_at, hb)
        except Exception:
            pass
        if (now - enabled_at).total_seconds() > SESSION_MODE_TTL_SECONDS:
            return None, path  # 逾期，交還呼叫端清除 + 一次性提示
    except Exception:
        return None, path
    if not state.get("acs_session_id"):
        return None, None
    return state, None


from attention_classify import (  # noqa: E402  搬移後重新匯出；classify_prompt 仍由 h7 內呼叫端以 h7 全域取用（測試補丁點不變）
    NOTIF_RE,
    DOORBELL_RE,
    TRANSCRIPT_TAIL_BYTES,
    SECRET_RE,
    _entry_text,
    _kind_of_entry,
    classify_prompt,
    summarize_notification,
)


def _entry_dir(t: dict, session_dir: Path):
    """SESSIONLIST entry 的 turn 檔所在目錄（相對 ACS 的 posix 字串）；無路徑資訊 → None。"""
    for k in ("user", "ai"):
        v = t.get(k)
        if isinstance(v, str) and v:
            return str(Path(v).parent.as_posix())
    return None


def next_free_index(session_dir: Path, td: Path = None) -> int:
    """SingleCounterLaw：全 ACS 單一計數線 max+1，不分角色目錄（td 僅為相容保留）。"""
    sl = read_json(session_dir / "SESSIONLIST.json", {"turns": []})
    return aicore_paths.global_max_turn_index(session_dir, sl.get("turns", [])) + 1


def state_turns_dir(state: dict, session_dir: Path) -> Path:
    return aicore_paths.turns_dir(session_dir, state.get("role") or "develop", state.get("topic") or None)


def append_notification_log(state: dict, kind: str, prompt: str, data: dict, now: datetime):
    """NotificationLaw：非 user prompt 不開 turn、不占 index，只 append 一行至 sessions/{acs}/notifications.ndjson。
    冪等：同 dedup key（prompt_id，缺則 kind+全文 hash）在最近 50 行已存在 → 不重記。→ (logged, next_index)"""
    import hashlib
    acs = state["acs_session_id"]
    session_dir = SESSIONS_ROOT / acs
    if not session_dir.is_dir():
        return False, None
    log = session_dir / "notifications.ndjson"
    key = data.get("prompt_id") or hashlib.sha1((kind + prompt).encode("utf-8")).hexdigest()[:16]
    try:
        if log.exists():
            for l in log.read_text(encoding="utf-8").splitlines()[-50:]:
                try:
                    if json.loads(l).get("key") == key:
                        return False, next_free_index(session_dir, state_turns_dir(state, session_dir))
                except Exception:
                    continue
        rec = {"ts": now.isoformat(timespec="seconds"), "kind": kind,
               "summary": summarize_notification(prompt),
               "cc_session_id": data.get("session_id", ""), "key": key}
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return True, next_free_index(session_dir, state_turns_dir(state, session_dir))
    except Exception:
        return False, None


def session_mode_append_user_turn(state: dict, prompt: str, now: datetime, data: dict = None):
    """確定性寫 user 半步：IndexAllocLaw(max+1) + SESSIONLIST + SESSION.md.modified。
    不寫 INBOX.marker（本窗自身輸入，非跨寫）。fail-silent。"""
    data = data or {}
    try:
        acs = state["acs_session_id"]
        session_dir = SESSIONS_ROOT / acs
        turns_dir = state_turns_dir(state, session_dir)
        list_path = session_dir / "SESSIONLIST.json"
        session_md = session_dir / "SESSION.md"
        if not session_dir.is_dir() or not list_path.exists():
            return None
        turns_dir.mkdir(parents=True, exist_ok=True)
        with aicore_paths.turn_index_lock(session_dir):
            return _append_user_turn_locked(session_dir, turns_dir, list_path, session_md, prompt, now, data)
    except Exception:
        return None


def snapshot_user_attachments(state: dict, prompt: str, written: str, data: dict, now: datetime):
    """UserAttachLaw：user 半步引用的 tmp/ 暫存檔快照進 {acs}/attachments/（實作見 user_attach）。"""
    import user_attach
    bases = [data.get("cwd"), os.environ.get("CLAUDE_PROJECT_DIR"), str(KC_ROOT)]
    return user_attach.snapshot(SESSIONS_ROOT / state["acs_session_id"], prompt, written, bases, now)


RESEND_WINDOW_S = 120   # ResendMergeLaw


def _merge_resend(session_dir, rel_dir, sl, prompt, now, data):
    """ResendMergeLaw：同目錄最新 entry 為未答 user、距今 ≤ RESEND_WINDOW_S、新訊息為其延伸（開頭相同）
    → 沿用同號覆寫 user 檔，舊文字留 entry.superseded[]，回傳 rel_path；否則 None（照常取新號）。"""
    turns = sl.get("turns", [])
    if not turns or (data.get("prompt_id") and any(t.get("prompt_id") == data["prompt_id"] for t in turns)):
        return None
    last = max(turns, key=lambda t: int(t.get("index", 0) or 0))
    up = last.get("user")
    if "writer" in last or not isinstance(up, str) or last.get("ai") or Path(up).parent.as_posix() != rel_dir:
        return None
    me = data.get("session_id") or ""   # 只併同作者（他窗相近文字不得互蓋）；舊 entry 無 ccs 照舊
    if last.get("ccs") and me and not aicore_paths.ccs_match(last.get("ccs"), me):
        return None
    try:
        created = datetime.fromisoformat(last.get("updated") or last.get("created"))
        if (now - created).total_seconds() > RESEND_WINDOW_S:
            return None
        old = (session_dir / up).read_text(encoding="utf-8")
    except Exception:
        return None
    o, n = old.strip(), (prompt or "").strip()
    head = o[:max(8, int(len(o) * 0.8))]
    if not o or n == o or not n.startswith(head):
        return None
    aicore_paths.atomic_text(session_dir / up, prompt)
    last.setdefault("superseded", []).append({"text": old, "at": now.isoformat(timespec="seconds")})
    last["updated"] = now.isoformat(timespec="seconds")
    if data.get("prompt_id"):
        last["prompt_id"] = data["prompt_id"]
    sl["generated_at"] = now.isoformat(timespec="seconds")
    return up


def _append_user_turn_locked(session_dir, turns_dir, list_path, session_md, prompt, now, data):
    """持 .turn-index.lock 取號（與 turn-write 共用）：SingleCounterLaw 全 ACS max+1，實檔占用續遞增、絕不覆蓋。"""
    atomic = aicore_paths.atomic_text
    rel_dir = turns_dir.relative_to(session_dir).as_posix()
    sl = read_json(list_path, {"turns": []})
    merged = _merge_resend(session_dir, rel_dir, sl, prompt, now, data)
    if merged is not None:
        atomic(list_path, json.dumps(sl, ensure_ascii=False, indent=2) + "\n")
        return merged
    idx = aicore_paths.global_max_turn_index(session_dir, sl.get("turns", [])) + 1
    while any(turns_dir.glob(f"{idx:03d}-*")):  # 二重保險：實檔已占用則遞增，絕不覆蓋
        idx += 1
    rel_path = f"{rel_dir}/{idx:03d}-user.md"
    # 非 user prompt 已在 session_mode_line 分流，此處只寫真 user 半步。
    # prompt_id 冪等（雙觸發不重寫）。QueuedPromptLaw：忙碌時排隊的訊息（queued_command）與進行中那輪共用 prompt_id，
    # 故 prompt_id 相同「且原文相同」才算雙觸發；原文不同＝新訊息，照常取新號（否則整則漏寫）。
    pid = data.get("prompt_id") or ""
    if pid:
        for t in sl.get("turns", []):
            if t.get("prompt_id") == pid and t.get("user"):
                try:
                    same = (session_dir / t["user"]).read_text(encoding="utf-8").strip() == (prompt or "").strip()
                except OSError:
                    same = True
                if same:
                    return t["user"]
    atomic(session_dir / rel_path, prompt)
    host = data.get("fos_host")
    if host not in ("claude", "codex", "agy"):
        try:
            host = aicore_paths.sessions_module("host_seat").resolve()[0]
        except (ImportError, OSError):
            host = "claude"
    entry = {
        "index": idx,
        "user": rel_path,
        "host": host,
        "ai": None,  # Stop hook 端待補
        "created": now.isoformat(timespec="seconds"),
    }
    if pid:
        entry["prompt_id"] = pid
    if data.get("session_id"):   # 作者欄：user 半步即帶 ccs（8 碼），ai 半步繼承
        entry["ccs"] = aicore_paths.ccs8(data["session_id"])
    sl.setdefault("turns", []).append(entry)
    sl["turn_count"] = aicore_paths.global_max_turn_index(session_dir, sl["turns"])  # turn_count＝最大編號
    sl["generated_at"] = now.isoformat(timespec="seconds")
    atomic(list_path, json.dumps(sl, ensure_ascii=False, indent=2) + "\n")
    if session_md.exists():
        try:
            import re as _re
            content = session_md.read_text(encoding="utf-8")
            content = _re.sub(r"^turn_count:\s*.*$", f"turn_count: {sl['turn_count']}",
                              content, count=1, flags=_re.MULTILINE)
            content = _re.sub(
                r"^modified:\s*.*$",
                f"modified: {now.isoformat(timespec='seconds')}",
                content, count=1, flags=_re.MULTILINE,
            )
            atomic(session_md, content)
        except Exception:
            pass
    return rel_path


def work_main_line(state: dict, acs: str, written: str) -> str:
    """develop／discuss 主提示；HubChatMode：/session-hub-chat 進場的討論端改出聊天模式行。"""
    if state.get("chat") and (state.get("role") or "develop") == "discuss":
        return HUB_CHAT_MODE_LINE.format(card=state.get("chat_acs") or "（未設）", acs=acs)
    if state_direct_out(state, SESSIONS_ROOT):   # HubDirectOutLaw：中心討論端恆直出，不注入 T4 指標規格
        return HUB_DIRECT_OUT_LINE.format(written=written)
    return (f"⟪session-mode⟫ 啟用中：本輪回覆依 ZeroReplyGate 寫入 {acs}"
            f"（本輪 user 半步已寫 {written}），對話依 chat-template 列標頭與指標（PathOnlyChatLaw），照抄腳本 t4"
            "（待裁、提示、錯誤寫 turn）；討論端依 ⟪直出⟫ 與 ShortDirectLaw 判定是否完整直答，長答不得自行判急。"
            "寫其他實體（note/task/event/…）的操作照常執行。")


def _mode_extras(state: dict, session_id: str, data: dict) -> list:
    """session-mode 主行前的附加行；任一來源出錯只略過該行。"""
    home = home_for_discuss(state, SESSIONS_ROOT)
    out = []
    for fn in (lambda: plain_flow_line(state, home), lambda: demote_line(state, session_id),
               lambda: model_hint_line(state, data), lambda: hub_line(state, home=home), lambda: prod_line(state)):
        try:
            line = fn()
        except Exception:
            continue
        if line:
            out.append(line)
    return out


def session_mode_line(session_id: str, prompt: str, now: datetime, data: dict = None):
    """session-mode 常駐開關主入口：短路優先（單 stat），逾期連帶清除 + 一次性提示。
    回傳 additionalContext 附加行（None = 不介入）。
    NotificationLaw：classify_prompt 判非 user → 只記 notifications.ndjson，不開 turn。"""
    data = data or {}
    state, expired_path = read_session_mode(session_id, now)
    if expired_path is not None:
        try:
            expired_path.unlink()
        except Exception:
            pass
        why = EXPIRE_REASON.pop(session_id, None)
        if why:   # persistent 失效：舊窗被 resume／已被接手／ACS 已收尾 → 不再寫入該 ACS
            return (f"⟪session-mode⟫ 已自動關閉（{why}）：本視窗不再同步寫入該 ACS。"
                    f"若要繼續請重新 /session-develop、/session-discuss 或 /session-solo")
        return "⟪session-mode⟫ 已逾時自動關閉，如需繼續請重新 `/session-mode on`"
    if state is None:
        return None
    acs = state["acs_session_id"]
    try:   # SlidingTTL：每輪 prompt（含門鈴／通知）續期
        state["last_heartbeat"] = now.isoformat(timespec="seconds")
        session_mode_state_path(session_id).write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    kind = classify_prompt(data, prompt)
    try:   # 證據留痕：payload 欄位形（僅鍵名，不含 prompt 內容）＋分類結果，供日後驗證 H2 假設
        import log_rotate
        shape = STATE_DIR / "h7-payload-shape.jsonl"
        log_rotate.rotate(shape)
        with open(shape, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": now.isoformat(timespec="seconds"), "keys": sorted(data.keys()),
                                "kind": kind or "user", "notif_re": bool(NOTIF_RE.match(prompt or ""))}) + "\n")
    except Exception:
        pass
    extras = _mode_extras(state, session_id, data)
    main_line, written = None, None
    if kind:
        append_notification_log(state, kind, prompt, data, now)
        role = state.get("role") or "develop"
        # 不顯示任何編號，turn 檔唯一寫入口＝turn-write（防手寫檔名繞過取號鎖）
        main_line = (f"⟪session-mode⟫ 本輪為系統通知（kind={kind}），非使用者輸入：未開 turn、未占 index，"
                     f"已記 {acs}/notifications.ndjson。若本輪有實質產出，只准用 "
                     f"{_th.turn_write_hint(acs, role)} 落檔"
                     f"（自動取號登記；ai 不登 INBOX.marker，D154.1），禁手寫 turn 檔名；否則不寫任何 turn。"
                     f"寫其他實體的操作照常執行。" + ("；" + HUB_DIRECT_OUT_TAIL if state_direct_out(state, SESSIONS_ROOT) else "")
                     + _th.tails(state, session_id, SESSIONS_ROOT, STATE_DIR, now, kind))
    else:
        try:
            cl = card_rank_line(state, now)
            if cl:
                extras.append(cl)
            session_mode_state_path(session_id).write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        written = session_mode_append_user_turn(state, prompt, now, data)
        if written is not None:
            snapshot_user_attachments(state, prompt, written, data, now)
        if written is not None and (state.get("role") or "develop") == "solo":
            main_line = (f"⟪session-mode⟫ solo 端啟用中：本輪回覆直寫白話 turn（T2，不寫 formula、不轉 plain）"
                         f"{_th.turn_write_hint(acs, 'solo')}"
                         f"（本輪 user 半步已寫 {written}；收工時 h3 自動接進 {acs}/SCROLL.md 卷軸）；"
                         "對話依 chat-template 的 solo 組列標頭與指標；內部 task-run／workflow 照用 formula／DSL；寫其他實體照常。")
        elif written is not None:
            main_line = work_main_line(state, acs, written)
    if not kind and written is not None:
        try:
            pr = turn_hints(state, prompt, written, session_id)
            if pr:
                main_line = "\n".join(x for x in (main_line, pr) if x)
        except Exception:
            pass
    parts = extras + ([main_line] if main_line else [])
    return "\n".join(parts) if parts else None


import h7_turn_hints as _th  # noqa: E402  ReplyFirst／⟪直出⟫／PasteReply（SizeLaw 拆檔）
from h7_turn_hints import PASTE_HINT_RE, REPLY_FIRST_RE  # noqa: E402,F401
from h7_direct_ask import (DIRECT_ASK_LINE, HUB_DIRECT_OUT_LINE, HUB_DIRECT_OUT_TAIL,  # noqa: E402,F401  DirectAskLaw／HubDirectOutLaw
                           direct_ask_line, state_direct_out)


def turn_hints(state: dict, prompt: str, written: str, session_id: str = None) -> str:
    return _th.turn_hints(state, prompt, written, SESSIONS_ROOT, session_mode_state_path(session_id) if session_id else None) + _th.tails(state, session_id, SESSIONS_ROOT, STATE_DIR)


def reply_first_line(state: dict, prompt: str, written: str):
    return _th.reply_first_line(state, prompt, written, SESSIONS_ROOT)


def paste_reply_line(state: dict, prompt: str, written: str):
    return _th.paste_reply_line(state, prompt, written, SESSIONS_ROOT)


def _fm_scalar(text: str, key: str):
    """SESSION.md frontmatter 取鍵值。回傳 (存在?, 值字串|None)；null/~/空 → None。"""
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
    if not m:
        return False, None
    km = re.search(rf"^{key}:[ \t]*(.*)$", m.group(1), re.MULTILINE)
    if not km:
        return False, None
    v = km.group(1).strip().strip("\"'")
    if v.lower() in ("", "null", "~", "none"):
        return True, None
    return True, v


HUB_DUTY = {
    "formal": "收回報待裁、提案排序、組合衛生、派送與廣播、跟進；實作交子卡",
    "temp": "只對子 ACS 委派／廣播，實作交子卡；不接個人脈絡、不自行排卡",
}

# HubChatMode：聊天是明確模式切換——/session-hub-chat 進聊天、/session-hub-discuss 回工作；
# 工作模式不逐輪判斷轉入聊天卡（防汙染聊天卡）。只限正式中心討論端。
HUB_CHAT_HINT = "想閒聊請 /session-hub-chat 切聊天模式（對話直出、逐輪寫進聊天卡）；工作模式的輸出一律照路徑式"
HUB_CHAT_HINT_DIRECT = "想閒聊請 /session-hub-chat 切聊天模式（逐輪寫進聊天卡）；工作模式同樣對話直出結果與回覆（HubDirectOutLaw），不給卷軸指標"
HUB_CHAT_MODE_LINE = ("⟪session-hub-chat⟫ 聊天模式（本窗以 /session-hub-chat 進場）：直接在對話自然回覆，不寫 turn、不走路徑式輸出、不響鈴；"
                      "h3 收工時把你這則原話＋回覆逐字寫進聊天卡 {card}（中心 {acs} 的 user 半步標 chat、不進工作卷軸）；"
                      "可順手查檔回答，但不派工、不寫工作卷軸／他卡、不 session-send；本則若是工作交辦（派工、回待裁、要改檔）"
                      "→ 簡短回應並在回覆末行提示「要正式處理請 /session-hub-discuss 切回工作模式」，不在聊天模式代辦。")


def hub_line(state: dict, *, home=None):
    """SESSION.md hub: true（正式）或 hub_temp: true（臨時）→ 每輪一行職責提示（非只在進場印一次）。
    一般版進場也照印，並提示改用 hub 版。"""
    md = SESSIONS_ROOT / state["acs_session_id"] / "SESSION.md"
    text = md.read_text(encoding="utf-8")
    kind = "formal" if card_hub_name(_fm_scalar(text, "hub")[1]) else (   # 具名中心（hub: work 等）同屬正式
        "temp" if _fm_scalar(text, "hub_temp")[1] == "true" else None)
    if not kind:
        return None
    role = state.get("role") or "develop"
    line = (f"⟪hub {kind}⟫ {role} 端先找卡（card_open.py find），補建與派送由開發端走 delegate.py；{HUB_DUTY[kind]}。"
            f"見 sessions-contract/references/hub-acs.formula.md")
    if kind == "formal" and role == "discuss" and state.get("chat"):
        return line   # 聊天模式：職責行只留首句，聊天指引由 main_line 給（HUB_CHAT_MODE_LINE）
    if kind == "formal" and role == "discuss":
        line += "。" + (HUB_CHAT_HINT_DIRECT if state_direct_out(state, SESSIONS_ROOT) else HUB_CHAT_HINT)
        tl = None if home else hub_trim_line(SESSIONS_ROOT / state["acs_session_id"])
        if tl:
            line += "。" + tl
    if not state.get("hub_entry"):
        line += f"；下次請用 /session-hub-{role} 進場"
    return line


def prod_line(state: dict):
    """ACS 所在 repo 在 prod 分支 → 每輪一行 ⟪prod 開發機|正式機⟫（事實標記，prod.auto=false 也照印）。"""
    import subprocess
    acs_dir = SESSIONS_ROOT / state["acs_session_id"]
    r = subprocess.run(["git", "-C", str(acs_dir), "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True, timeout=5)
    if r.returncode != 0 or r.stdout.strip() != "prod":
        return None
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "prod_share", Path(__file__).resolve().parent.parent / "skills" / "prod-mode" / "scripts" / "prod_share.py")
    ps = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ps)
    repo = ps.repo_root(acs_dir)
    label = {"dev": "開發機", "prod": "正式機"}.get(ps.host_role(repo)[0], "未登記主機")
    role = state.get("role") or "develop"
    mode = _fm_scalar((acs_dir / "SESSION.md").read_text(encoding="utf-8"), "mode")[1]
    line = (f"⟪prod {label}⟫ 本 repo 在 prod 分支（prod 模式）：turn 寫後自動只推本 ACS 到 prod；"
            f"壓縮合併前須 /prod-mode off；對端在另一台時不響鈴，T1 末行請使用者到對端執行 /session-prod-*")
    if mode != "prod" and ps.prod_auto(repo):
        line += f"；本 ACS 尚未以 prod 模式進場，建議改用 /session-prod-{role}"
    return line


def demote_line(state: dict, session_id: str):
    """DemoteCond：role=develop ∧ SESSION.md 存在 develop_ccs 鍵 ∧ 值≠本 cc id（null 也算）→ 降級提示。
    無 develop_ccs 鍵（舊 ACS）→ 不降級。值若為 ≥8 碼前綴且為本 id 前綴亦視為本窗。"""
    if (state.get("role") or "develop") != "develop":
        return None
    seat = aicore_paths.read_card_seat(SESSIONS_ROOT / state["acs_session_id"])
    exists, val = _fm_scalar(seat.unwrap(), "develop_ccs")
    if not exists:
        return None
    if val is not None and (val == session_id or (len(val) >= 8 and session_id.startswith(val))):
        return None
    acs = state["acs_session_id"]
    shown = val if val is not None else "null"
    return (f"⟪demote⟫ 本視窗已非開發端（develop_ccs={shown}）。禁止開發與 /session-check；"
            f"若要留作討論請 /session-discuss {acs}，並 /model 換討論端模型。")


CARD_DIRTY = state_paths.account_state() / "card-rank" / "dirty.json"
CARD_RANK_SCRIPT = aicore_paths.sessions_script("card_rank.py")
CARD_STALE_S = 1800


def card_hub_name(val):
    """SESSION.md hub 值 → 中心名：true → personal；小寫名（personal／work…）→ 該名；其餘 → None。"""
    v = str(val or "").strip().strip('"\'')
    if v.lower() == "true":
        return "personal"
    if v and v.lower() != "false" and not any(persona_paths.hub_cards_path(r, v).is_file()
                                             for r in (AI_CORE, Path.home() / ".ai-core")):
        v = hub_alias(v)   # 中心別稱（中心自己那張卡的卡名／帶 hub、中心端）→ 正式中心名
    return v if re.fullmatch(r"[a-z0-9][a-z0-9_-]*", v) and v != "false" else None


def hub_trim_pending(hub_dir: Path, key: str = "paths") -> list:
    """HubTrimWatch：卷軸正畫出、卻不合新寫法的中心白話（hub_trim.pending）。SCROLL.json 未變 → 直接讀快取，不載腳本。
    key＝"paths"（待重寫）｜"stale"（過期舊白話，建議藏）。"""
    try:
        mt = (hub_dir / "SCROLL.json").stat().st_mtime_ns
        c = json.loads((hub_dir / ".hub-trim-pending.json").read_text(encoding="utf-8"))
        if c.get("mtime") == mt and "stale" in c:
            return c.get(key) or []
    except (OSError, ValueError):
        pass
    try:
        import importlib.util
        p = aicore_paths.sessions_script("hub_trim.py")
        sys.path.insert(0, str(Path(p).parent))
        spec = importlib.util.spec_from_file_location("hub_trim", p)
        ht = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ht)
        return ht.pending(hub_dir) if key == "paths" else ht.stale_pending(hub_dir)
    except Exception:  # noqa: BLE001 — hook fail-silent
        return []


def hub_trim_line(hub_dir: Path):
    """正式中心討論端（personal／work 同套）：有待重寫的舊中心白話 → 一行提示；無 → None。"""
    paths, stale = hub_trim_pending(hub_dir), hub_trim_pending(hub_dir, "stale")
    out = []
    if paths:
        names = "、".join(Path(p).name for p in paths[:3]) + ("…等 %d 份" % len(paths) if len(paths) > 3 else "")
        out.append("⟪HubTrimWatch⟫ 卷軸正顯示 %d 份不合新寫法的舊中心白話（%s）：本輪先依 HubTrimSweep 重寫——"
                   "`hub_trim.py scan %s` 看理由 → 重寫成重點 → `hub_trim.py apply … --apply`" % (len(paths), names, hub_dir.name))
    if stale:   # 過期舊白話不值得重寫 → 建議藏
        turns = [re.search(r"(\d+)-ai\.plain\.md$", p) for p in stale]
        sel = " ".join("%s/%s" % (hub_dir.name, m.group(1)) for m in turns if m)
        names = "、".join(Path(p).name for p in stale[:3]) + ("…等 %d 份" % len(stale) if len(stale) > 3 else "")
        out.append("⟪HubTrimWatch⟫ 卷軸正顯示 %d 份過期舊中心白話（%s；來源輪早於 24 小時、已有更新輪）：建議藏，不必重寫——"
                   "`scroll unit %s set %s --state hidden_rule --why 舊中心白話 --apply`" % (len(stale), names, hub_dir.name, sel))
    return "\n".join(out) or None


def hub_alias(v: str) -> str:
    """HubCardAlias：委派 session_views.canon_hub（執行時讀 hub-cards-*.yaml 中心卡名）；失敗 → 原樣。"""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("session_views", aicore_paths.sessions_script("session_views.py"))
        sv = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(Path(spec.origin).parent))
        spec.loader.exec_module(sv)
        return sv.canon_hub(v)
    except Exception:  # noqa: BLE001 — hook fail-silent
        return v


def card_rank_line(state: dict, now: datetime):
    """ReRankSignal／AutoSortLaw：只在中心 ACS（SESSION.md hub: true）且非本窗第一句使用者發話時，
    dirty.json 標「該重排」且這份差未提醒過 → 一行自動排序指示（同一份差只一次）。
    訊號舊於 30 分 → 背景重算供下一句用，不擋本輪。"""
    md = SESSIONS_ROOT / state["acs_session_id"] / "SESSION.md"
    exists, val = _fm_scalar(md.read_text(encoding="utf-8"), "hub")
    hub = card_hub_name(val) if exists else None
    if not hub:
        return None
    dirty = CARD_DIRTY.parent / hub / CARD_DIRTY.name   # HubSlotLaw：dirty.json 依中心分槽
    state["hub_prompts"] = int(state.get("hub_prompts") or 0) + 1
    try:
        d = json.loads(dirty.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    try:
        age = (now - datetime.fromisoformat(d["ts"])).total_seconds() if d.get("ts") else None
    except (TypeError, ValueError):
        age = None
    if (age is None or age > CARD_STALE_S) and CARD_RANK_SCRIPT.exists():
        try:
            subprocess.Popen([sys.executable, str(CARD_RANK_SCRIPT), "--check"], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except Exception:
            pass
    if state["hub_prompts"] < 2 or not d.get("dirty") or d.get("fp") == d.get("nudged_fp"):
        return None   # 第一句多半是急著交辦，不打斷
    d["nudged_fp"] = d.get("fp")
    try:
        dirty.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    bits = [f"{d.get('moves', 0)} 張卡名次可調整" if d.get("moves") else "",
            f"{d.get('tags', 0)} 個已結束項目可補標 [status]" if d.get("tags") else "",
            f"{d.get('hints', 0)} 則狀態不一致提示" if d.get("hints") else ""]
    acs = state["acs_session_id"]
    return (f"⟪card-rank⟫ 背景判準：{'、'.join(b for b in bits if b)}。先處理使用者本輪交辦，"
            f"收尾前執行 card_rank.py --auto --acs {acs} --turn {{本輪 turn}} 自動排序（AutoSortLaw 261027：留痕＋可撤銷），"
            f"T1 附一行「已自動排序 n 張，撤銷：/hub-cards-ledger sort --revert」；每週容量與 task 的 P 級／期限仍只提案不自改。")


def model_hint_line(state: dict, data: dict):
    """從 transcript 尾端最後 assistant 的 message.model 比對 config.roles[role].models；不符 → 建議切換。讀不到略過。"""
    import session_budget
    model = session_budget.last_assistant_model(data.get("transcript_path") or "")
    if not model:
        return None
    role = state.get("role") or "develop"
    models = ((aicore_paths.load_session_config(AI_CORE).get("roles") or {}).get(role) or {}).get("models") or []
    if not models or any(m.lower() in model.lower() for m in models):
        return None
    return f"⟪model⟫ 本視窗 {model} 不在 {role} 預設 {models}，建議 /model 切換"


RING_WORD_RE = re.compile(r"廣播|推播|喚醒|叫醒|響鈴|敲門|叫他|請他|立刻執行|馬上執行|通知(?:開發|討論)端"
                          r"|(?<![\w./:\\-])(?:call|ping|wake)(?![\w./:\\-])", re.I)


ACS_ID_RE = re.compile(r"\b\d{6}-(?:\d{6}-)?[a-z0-9][a-z0-9-]*[a-z0-9]")
# 非使用者原話的識別字：ACS id（可帶 repo: 前綴）、路徑（含 / 或 \）、檔名（name.ext）、slash 指令、kebab 識別字
_RING_STRIP_RES = (
    re.compile(r"(?:[\w.-]+:)?\b\d{6}-(?:\d{6}-)?[\w-]+"),
    re.compile(r"\S*[/\\]\S*"),
    re.compile(r"\b[\w-]+\.[A-Za-z0-9]{1,8}\b"),
    re.compile(r"\b[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)+\b"),
)


def ring_words_body(prompt: str) -> str:
    """RingIntent 只看使用者親手打的話：剔除 > 引文行、`…` 引用，再剔除 ACS id／路徑／檔名／kebab 識別字。"""
    body = re.sub(r"`[^`]*`", "", "\n".join(l for l in (prompt or "").splitlines() if not l.lstrip().startswith(">")))
    for rx in _RING_STRIP_RES:
        body = rx.sub(" ", body)
    return body


def ring_intent_path(session_id: str) -> Path:
    return STATE_DIR / f"ring-intent-{session_id}.json"


def ring_missed_line(session_id: str):
    """上一輪送件／回報／本卡收尾仍須補鈴才提示一次。"""
    p = STATE_DIR / f"ring-missed-{session_id}.json"
    try:
        items = json.loads(p.read_text(encoding="utf-8")).get("items") or []
        p.unlink()
    except Exception:
        return None
    from stop_gate_scans import missed_hint
    return missed_hint(items)


def scroll_write_line(session_id: str, now: datetime):
    """WriteQueue：本窗 ACS 卷軸有未回報的補寫結果或待寫 → 注入一行讓模型照轉；
    待寫而補寫程序不在（重開機）→ 腳本重新拉起。fail-silent。"""
    try:
        state, _ = read_session_mode(session_id, now)
        acs = (state or {}).get("acs_session_id")
        if not acs or not (SESSIONS_ROOT / acs / "SCROLL-queue.json").is_file():
            return None
        sv = aicore_paths.sessions_script("session_views.py")
        r = subprocess.run([sys.executable, str(sv), "scroll", "write-report", acs], capture_output=True, text=True, timeout=10)
        line = json.loads(r.stdout).get("line")
        return f"⟪scroll-write⟫ 回覆第一行照轉這句給使用者（不受 PathOnlyChatLaw 限制）：{line}" if line else None
    except Exception:
        return None


def ring_intent_line(session_id: str, prompt: str, now: datetime, data: dict):
    """→ 提示行或 None；命中即寫 ring-intent 旗（acs／to／ts），由 h3 H3-RINGINTENT 驗收。fail-silent。"""
    try:
        if not session_id or classify_prompt(data, prompt) is not None:
            return None
        m = RING_WORD_RE.search(ring_words_body(prompt))
        if not m:
            return None
        state, _ = read_session_mode(session_id, now)
        if not state:
            return None
        acs = state["acs_session_id"]
        if (state.get("role") or "develop") == "solo":   # solo 端無對端可喚醒（他 ACS 點名仍走 session-notify，自行判斷）
            return None
        to = "develop" if (state.get("role") or "develop") == "discuss" else "discuss"
        others = sorted(a for a in set(ACS_ID_RE.findall(prompt or "")) - {acs}   # 點名他 ACS → 驗他 ACS 的響鈴（不以本 ACS 收工鈴抵銷）
                        if (SESSIONS_ROOT / a).is_dir() or not (AI_CORE / "tasks" / a).is_dir())   # IdFormatLaw：task 與 ACS 同格式，只是 task 名者不算點名
        ring_intent_path(session_id).write_text(json.dumps({"ts": now.isoformat(timespec="seconds"), "acs": acs, "to": to,
                                                            "targets": others, "word": m.group(0)}, ensure_ascii=False), encoding="utf-8")
        where = ("、".join(f"/session-notify {a} --to develop" for a in others) if others else f"/session-notify {acs} --to {to}")
        return (f"⟪RingIntent⟫ 使用者用了「{m.group(0)}」＝要喚醒對端：本輪須 /session-send（內容走檔）"
                f"＋{where}（響鈴）；收工時 h3 會查 notify 稽核，未響鈴擋一次。")
    except Exception:
        return None


BELL_BODY_RE = re.compile(r"請 /(session-check|text-to-template plain) ([A-Za-z0-9_.-]+(?::[A-Za-z0-9_.-]+)?)")
NO_USER_WINDOW = "禁止要求使用者開新窗／新端（接班端一律由系統背景開，NoUserWindowLaw 261203）"


def wake_successor(session_id: str, prompt: str, popen=None):
    """NoUserWindowLaw：退場端被門鈴喚醒 → 本 hook 背景開接班端接手此門鈴
    （討論端 discuss-successor；開發端 notify-run --to develop）。→ 成功 True
    不用「SendMessage 回發送端請改開新端」：該句非門鈴句，必被 h20 DoorbellGuard 擋，接班端永遠沒人開。"""
    m = BELL_BODY_RE.search(prompt or "")
    if not m:
        return False
    acs = m.group(2)
    sv = aicore_paths.sessions_script("session_views.py")
    if m.group(1) == "text-to-template plain":
        cmd = [sys.executable, str(sv), "discuss-successor", acs, "--ccs", session_id, "--apply"]
    else:
        cmd = [sys.executable, str(sv), "notify-run", acs, "--to", "develop", "--from-role", "discuss",
               "--reason", "交棒接班"]
    try:
        with open(STATE_DIR / f"wake-successor-{session_id}.log", "a", encoding="utf-8") as fh:
            (popen or subprocess.Popen)(cmd, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        return True
    except Exception:
        return False


def wake_guard_line(session_id: str, prompt: str, popen=None):
    """WakeLaw＋NoUserWindowLaw：本窗名稱已標 N／O／A 而被門鈴喚醒 →
    首次：背景開接班端接手，本窗不回不做；其後：不回不做。None＝放行。"""
    if not session_id or not DOORBELL_RE.match(prompt or ""):
        return None
    try:
        sv = aicore_paths.sessions_script("session_views.py")
        r = subprocess.run([sys.executable, str(sv), "wake-guard", session_id], capture_output=True, text=True, timeout=60)
        g = json.loads(r.stdout or "{}")
    except Exception:
        return None
    if g.get("action") == "refuse":
        done = wake_successor(session_id, prompt, popen)
        tail = "已在背景開接班端接手此門鈴" if done else "接班端由發送端下一次 notify-run 自動開"
        return (f"⟪WakeLaw⟫ 本端已標 {g['code']}，{tail}。本輪不 SendMessage（h20 只放門鈴句）、不執行門鈴指令、"
                f"不寫 turn，直接結束；{NO_USER_WINDOW}。")
    if g.get("action") == "ignore":
        return f"⟪WakeLaw⟫ 本端已標 {g['code']} 且已交接過：本輪不回覆、不執行任何動作、不寫 turn，直接結束；{NO_USER_WINDOW}。"
    return None


def _discuss_over(session_id: str):
    """FullDiscussGate 判準：本窗 session-mode role=discuss ∧ 最後已知 ctx（不論新舊——ctx 只增不減，閒置窗快照不刷新）≥ θ。
    → {acs, used, theta}｜None（豁免 off、非討論端、無快照 → None）。"""
    try:
        st = json.loads(session_mode_state_path(session_id).read_text(encoding="utf-8"))
        if st.get("role") != "discuss" or not st.get("acs_session_id"):
            return None
        import session_budget
        theta = session_budget.threshold("discuss", "normal", session_id)
        used = float(session_budget.last_ctx(session_id)["used_percentage"])
        return {"acs": st["acs_session_id"], "used": used, "theta": theta} if theta is not None and used >= theta else None
    except Exception:
        return None


def retired_o_flag(session_id: str) -> Path:
    """與 h3 BudgetRetire 共用的「本窗已因滿額標 O」旗（h3 _mode_state_path 同目錄）。"""
    return STATE_DIR / f"retired-O-{session_id}.flag"


def full_discuss_line(session_id: str, prompt: str, popen=None, run=None):
    """FullDiscussGate：討論端超門檻但尚未標 O 而被門鈴喚醒 → 當下自標 O＋背景開接手討論端
    （已有在線現任討論端則不另開），本窗不執行門鈴、不寫 turn、不回覆。None＝放行。
    不靠 h3 BudgetRetire：它在收工尾段才標，常被前面的閘擋掉輪不到。
    使用者直接輸入不擋（滿額舊窗仍可用，輸出規則見 retired_reply_line）。"""
    if not session_id or not DOORBELL_RE.match(prompt or ""):
        return None
    over = _discuss_over(session_id)
    if not over:
        return None
    flag = retired_o_flag(session_id)
    tail = "接手討論端已由先前流程處理"
    if not flag.exists():
        try:
            sv = aicore_paths.sessions_script("session_views.py")
            r = (run or subprocess.run)([sys.executable, str(sv), "mark-retired", session_id, "--role", "discuss", "--apply"],
                                        capture_output=True, text=True, timeout=60)
            if r.returncode != 0:
                return None   # 標記失敗 → 不擋（寧放勿卡死），h3 收工仍會再試
            flag.write_text((r.stdout or "").strip() or "{}", encoding="utf-8")
            log = STATE_DIR / f"discuss-successor-{session_id}.log"
            with open(log, "a", encoding="utf-8") as fh:
                (popen or subprocess.Popen)([sys.executable, str(sv), "discuss-successor", str(over["acs"]), "--ccs", session_id,
                                             "--apply"], stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                            start_new_session=True)
            tail = "已在背景開接手討論端（已有在線現任討論端則不另開），門鈴內容由新端處理"
        except Exception:
            return None
    return (f"⟪FullDiscussGate⟫ 本討論端 ctx {over['used']:g}% ≥ θ{over['theta']:g}，已自動標 O；{tail}。"
            "本輪不執行門鈴指令（含 /text-to-template plain、回報）、不寫 turn、不回覆，直接結束；" + NO_USER_WINDOW + "。")


def retired_reply_line(session_id: str, prompt: str):
    """RetiredReplyLaw：本窗已因滿額標 O ∧ 使用者直接輸入 → 注入輸出邊界
    （照常回應、只出已回覆／已推播；回報與待裁交新討論端）。"""
    if not session_id or DOORBELL_RE.match(prompt or "") or NOTIF_RE.match(prompt or ""):
        return None
    if not retired_o_flag(session_id).exists():
        return None
    return ("⟪RetiredReplyLaw⟫ 本討論端已滿額標 O：照常回應使用者這句（需開發就 session-send 推播；使用者問開發端結果就直接讀開發端 turn 回答）；"
            + NO_USER_WINDOW + "；"
            "T4 採 chat-template 的滿額窗規則；不處理白話、callback 回報或待裁"
            "——回報與待裁一律交新討論端；有 ⟪直出⟫ 或短答（約 ≤ 300 字、無待裁、不送開發端，ShortDirectLaw 261124）照樣在對話完整直答。"
            + ("；" + HUB_DIRECT_OUT_TAIL + "（上述組別改寫成白話）" if _state_direct_out_of(session_id) else ""))


def _state_direct_out_of(session_id: str) -> bool:
    try:
        return state_direct_out(json.loads(session_mode_state_path(session_id).read_text(encoding="utf-8")), SESSIONS_ROOT)
    except Exception:  # noqa: BLE001
        return False


def main():
    try:
        data = json.loads(sys.stdin.read())
        session_id = data.get("session_id", "")
        cwd = Path(data.get("cwd", "") or ".")
        now = datetime.now().astimezone()

        wl = wake_guard_line(session_id, data.get("prompt", "")) or full_discuss_line(session_id, data.get("prompt", ""))
        if wl:   # 先於 session-mode：退場端不寫 user 半步
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": wl}},
                             ensure_ascii=False))
            sys.exit(0)

        # KC 專案守衛（project settings 已隔離，雙保險）
        if not AI_CORE.is_dir() or not (KC_ROOT / ".ai-core").is_dir():
            sys.exit(0)
        try:
            cwd.resolve().relative_to(KC_ROOT)
        except ValueError:
            sys.exit(0)

        # session-mode：結構義務——不受 attention 認領鎖/budget 節流（同 wake_line 層級）
        sm_line_text = None
        try:
            sm_line_text = session_mode_line(session_id, data.get("prompt", ""), now, data)
            ri = ring_intent_line(session_id, data.get("prompt", ""), now, data)
            sm_line_text = "\n".join(x for x in (sm_line_text, ri, ring_missed_line(session_id), scroll_write_line(session_id, now),
                                                  retired_reply_line(session_id, data.get("prompt", ""))) if x) or None
        except Exception:
            pass

        # 單一 session 認領鎖：非持有者一律跳過（session-mode 輸出不受鎖擋，僅 attention 邏輯受鎖）
        if not session_id or not acquire_lock(session_id, now):
            if sm_line_text:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                                         "additionalContext": sm_line_text}}, ensure_ascii=False))
            sys.exit(0)

        maybe_rebuild_index(now)

        # 消化 access-log → depth_engine（spacing 閥在引擎端）
        # archived:true 事件走 revive（S6 復活），其餘走 reinforce（S2 強化）
        try:
            import depth_engine
            acc = STATE_DIR / "access-log.jsonl"
            leftovers = sorted(acc.parent.glob("access-log.digesting.*.jsonl"))  # 前次中斷遺留（持鎖者唯一，故必為遺留）
            if (acc.exists() and acc.stat().st_size > 0) or leftovers:
                # 先 rename 取走（並行 append 落新檔不丟）＋逐行容錯：
                # 否則一行殘片即整批 except，log 永不清空、depth 凍結
                takes = list(leftovers)
                if acc.exists() and acc.stat().st_size > 0:
                    taking = acc.with_name(f"access-log.digesting.{os.getpid()}.jsonl")
                    os.replace(acc, taking)
                    takes.append(taking)
                events, bad = [], []
                lines = [l for t in takes for l in t.read_text(encoding="utf-8", errors="replace").splitlines()]
                for l in lines:
                    if not l.strip():
                        continue
                    try:
                        ev = json.loads(l)
                        if isinstance(ev, dict) and ev.get("id"):
                            events.append(ev)
                        else:
                            bad.append(l)
                    except ValueError:
                        bad.append(l)
                if bad:
                    with open(acc.with_name("access-log.bad.jsonl"), "a", encoding="utf-8") as bf:
                        bf.write("\n".join(bad) + "\n")
                revive_evs = [e for e in events if e.get("archived")]
                reinforce_evs = [e for e in events if not e.get("archived")]
                for ev in revive_evs: depth_engine.revive(ev["id"], source=ev.get("source", "read"))
                if reinforce_evs: depth_engine.reinforce(reinforce_evs)
                for t in takes: t.unlink(missing_ok=True)
            else:
                depth_engine.settle()
        except Exception:
            pass

        # 消化非持鎖 emit 的未結算情緒事件（貢獻=事件 append，結算=持鎖聚合）
        try:
            import emotion_state
            emotion_state.apply_pending()
        except Exception:
            pass

        # 四通道調制：唯讀導出（O-注意/O-主動性機械施加；T-θ 文字提示；A-語氣=mood_line）
        mod = {}
        try:
            import emotion_state
            mod = emotion_state.modulation()
        except Exception:
            pass

        # asyncRewake 感知：完成信號屬任務事實回報，不受 attention budget 節流
        wake_line = subagent_wake_line(now)

        if not budget_ok(now, mod.get("cooldown_factor", 1.0)):
            extra = "\n".join(l for l in (wake_line, sm_line_text) if l)
            if extra:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                                         "additionalContext": extra}}, ensure_ascii=False))
            sys.exit(0)

        digest, top_ids, top_score_sum = build_digest(now, mod)
        if not digest:
            extra = "\n".join(l for l in (wake_line, sm_line_text) if l)
            if extra:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                                         "additionalContext": extra}}, ensure_ascii=False))
            sys.exit(0)

        digest = compose_digest_extras(digest, now, mod)

        if wake_line:
            digest = (wake_line + "\n" + digest)[:DIGEST_CHAR_LIMIT + 1000]

        # session-mode：與既有 attention 注入共存，不互斥
        if sm_line_text:   # 結構義務行不截：整串一起截會切掉尾端的 PasteReply／RingIntent 指示
            digest = digest[:DIGEST_CHAR_LIMIT + 1300] + "\n" + sm_line_text

        record_fire(now, top_ids, mod)
        # 積分器：每 fire 累積 top-k salience 總分（Smallville 閾值觸發源，零 token）
        try:
            import reflection_state
            reflection_state.add(top_score_sum, now)
        except Exception:
            pass
        # 參數型回流：新 fire = 前窗機會關閉 → 結算前輪採納信號，再開本輪 pending
        try:
            import rank_nudge
            rank_nudge.settle("new_fire")
            rank_nudge.record_pending(now.isoformat(timespec="seconds"), top_ids)
        except Exception:
            pass
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": digest,
            }
        }, ensure_ascii=False))
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
