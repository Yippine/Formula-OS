#!/usr/bin/env python3
"""scroll_blank.py — BlankOut。

單位本文（render_body）去掉 h3 ChatRecordLaw 檔頭引言與空行後：
  ① 什麼都沒有（例：LineCap 預算外 render_body 回空，卻仍被畫出標頭）；或
  ② 只是一行對話直出的工具旁白（「正在對影片卡響鈴」「已寫入：」「無新檔。」這類，≤ 60 字、不含問句、不點名你）
→ 不是 item block：不畫（中心卷軸恆不收，hub_seen.out_tag）、不置頂（FreshChatPin，pin_blocked）、不佔卷軸；帳本照記，理由「空單位」。
空標頭在 /session-reply 時比對不到任何字（雜湊空）會被當成已送單位的殘標頭（ghost）略過，所以送出後清不掉——從源頭不畫即解。
"""
import re

TAG = "空單位"
CHAT_HEAD_RE = re.compile(r"^>\s*對話直出（ChatRecordLaw")
NARRATION_RE = re.compile(r"^(?:正在|開始|接著|先|已寫入|已推播|已投遞|無新檔|收到|好的|了解|OK)")
ASK_RE = re.compile(r"[？?]|你|請")


def blank_text(body):
    """渲染後本文 → True＝空單位。"""
    lines = [l.strip() for l in (body or "").split("\n") if l.strip() and not CHAT_HEAD_RE.match(l.strip())]
    if not lines:
        return True
    chat = any(CHAT_HEAD_RE.match(l.strip()) for l in (body or "").split("\n"))
    return chat and len(lines) == 1 and len(lines[0]) <= 60 and bool(NARRATION_RE.match(lines[0])) and not ASK_RE.search(lines[0])


def blank_unit(e, acs_dir):
    """帳本單位 → True＝空單位（待批、有 item 編號的單位不判：它們的空殼另有 HollowS／PendingAsPlain 處理）。讀不到不判。"""
    if e.get("group") == "待批" or e.get("item"):
        return False
    try:
        import scroll_model as m
        # HiddenNotBlank（261121 個人中心急件 3196）：已被規則藏起（state＝hidden_rule 等）的單位 render_body 回空 → 舊版判成空單位
        # → pin_blocked → 直答永遠無法置頂、永遠藏著（死結）。空不空看內容，不看版面去留：以「可見態」重渲染判定。
        return blank_text(m.render_body(dict(e, state="shown"), acs_dir))
    except Exception:  # noqa: BLE001 — 顯示層，判不出就照常畫
        return False


def pin_blocked(e, acs_dir):
    """FreshChatPin 的排除：h3 收工自動入檔的對話直出紀錄（ChatOut 本就不上中心卷軸，置頂卻繞過它＝1928 的成因）或空單位 → 不置頂。"""
    try:
        if __import__("hub_seen").chat_record(e, acs_dir):
            return True
    except Exception:  # noqa: BLE001
        pass
    return blank_unit(e, acs_dir)
