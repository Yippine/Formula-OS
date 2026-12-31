"""attention_classify — h7 的 prompt 分類（通知／門鈴／使用者原話）

定義：prompt 文字 → {通知, 門鈴, 使用者原話} 類別；自 h7_attention_inject 搬出。
規則：
  R1 只做分類判斷，不寫檔、不阻斷
架構：被 h7_attention_inject import；test=test_h7_user_turn_fidelity.py
流程：δ = prompt → 分類旗標
"""
import json
import os
import re
import sys
from pathlib import Path

NOTIF_RE = re.compile(r"^\s*(<task-notification>|\[?SYSTEM NOTIFICATION)")
# 跨視窗門鈴（SendMessage／session-notify，DoorbellLaw）：非人類 prompt，261012 i21 補漏
DOORBELL_RE = re.compile(r"^\s*<cross-session-message[\s>]")
TRANSCRIPT_TAIL_BYTES = 262144
SECRET_RE = re.compile(r"(?i)(sk-[A-Za-z0-9_\-]{8,}|(?:api[_-]?key|secret|token|password)\s*[=:]\s*\S+)")


def _entry_text(d: dict) -> str:
    c = (d.get("message") or {}).get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return " ".join(x.get("text", "") for x in c if isinstance(x, dict))
    return ""


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def _kind_of_entry(d: dict):
    """PromptOriginLaw：transcript 首筆 user entry 的來源欄位 → 非 user kind；人類/sdk/無標記 → None。
    origin.kind：human→None、task-notification→notification、其他→原值；
    promptSource=system：turnOrigin=scheduled→scheduled，餘→system；其餘（typed/sdk/缺）→None。"""
    ok = (d.get("origin") or {}).get("kind")
    if ok and ok != "human":
        return "notification" if ok == "task-notification" else str(ok)
    if ok == "human":
        return None
    if d.get("promptSource") == "system":
        return "scheduled" if d.get("turnOrigin") == "scheduled" else "system"
    return None


def classify_prompt(data: dict, prompt: str):
    """NotificationLaw 分類器（回傳 kind 或 None=真 user prompt）。fail-open：無法判定 → None。
    UserPromptSubmit stdin 無 origin 欄（僅 session_id/prompt_id/transcript_path/cwd/prompt…），
    故：(1) 內容規則 NOTIF_RE（不依賴 transcript，確定性）；
        (2) transcript 規則：以 prompt_id（缺則 prompt 全文）定位首筆 user entry，讀其 origin/promptSource。
    真 user 誤判成通知的風險以 fail-open 壓制：只有『定位成功且來源欄明示非 human』才判非 user。"""
    if NOTIF_RE.match(prompt or ""):
        return "notification"
    if DOORBELL_RE.match(prompt or ""):
        return "doorbell"
    tp = data.get("transcript_path") or ""
    if not tp:
        return None
    pid = data.get("prompt_id") or ""
    want = (prompt or "").strip()
    import time
    for attempt in range(3):
        try:
            head, exact = _locate(_tail_user_entries(tp), pid, want)
        except Exception:
            return None
        if exact:   # 原文相符（或無 pid 時以全文定位）→ 依其來源欄判
            return _kind_of_entry(head)
        if head is not None and attempt == 2:   # 同 pid 只見原文不符者：isMeta 伴隨訊息（送達通知等）不算定位成功 → fail-open 當真人；
            return None if head.get("isMeta") else _kind_of_entry(head)   # 其餘（指令展開等原文改寫）照舊依首筆判
        if attempt < 2:
            time.sleep(0.1)       # transcript 寫入可能略晚於 hook
    return None


def _tail_user_entries(tp: str):
    with open(tp, "rb") as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - TRANSCRIPT_TAIL_BYTES))
        lines = f.read().decode("utf-8", "ignore").splitlines()
    for raw in lines:   # 正序
        if '"type":"user"' not in raw and '"type": "user"' not in raw:
            continue
        try:
            d = json.loads(raw)
        except Exception:
            continue
        if d.get("type") == "user":
            yield d


def _locate(entries, pid: str, want: str):
    """→ (entry, exact)。QueuedPidLaw（261114 user-turn-fidelity）：排隊送入的真人訊息可與先到的系統通知
    （Cross-session delivery notice，promptSource=system）共用 promptId；同 pid 取原文相符者（exact），
    只見原文不符者回 (首筆, False) 交呼叫端重讀／fail-open——舊版取首筆即判 system，整則不寫 user turn。
    無 prompt_id：取最後一筆全文相符者。"""
    head, nw = None, _norm(want)
    for d in entries:
        if pid and d.get("promptId") == pid:
            if nw and _norm(_entry_text(d)) == nw:
                return d, True
            head = head or d
        elif not pid and nw and _entry_text(d).strip() == want:
            head = d
    if head is not None and (not pid or not nw):
        return head, True
    return head, False


def summarize_notification(prompt: str) -> str:
    m = re.search(r"<summary>(.*?)</summary>", prompt, re.S)
    txt = (m.group(1) if m else prompt).strip()
    txt = SECRET_RE.sub("<REDACTED>", re.sub(r"\s+", " ", txt))
    return txt[:200]
