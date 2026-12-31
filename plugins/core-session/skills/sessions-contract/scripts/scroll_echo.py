"""MachineEcho（i144c 261122 個人中心）：判「改動帳／現檔文字其實是機器稿」——部分套用讓 body_sha 先換、卷軸沒重畫時，
現檔＝機器現稿的塊被比成你改過記進 SCROLL-edits，之後永遠 edited（/session-reply 可能把 AI 原文當回覆送出）。
scroll_flush.edited_units（現檔比對）與 scroll_state._ctx（改動帳 → edited）共用。"""
import json
from pathlib import Path

import scroll_model as _m
import scroll_parse as _pa
import scroll_store as _store


def _unmark(text):
    return _m.norm("\n".join(l for l in (text or "").splitlines() if not _pa.LAYOUT_SKIP_RE.match(l.strip())))


def _sibling_draft(e, text, acs_dir, entries):
    """TranscriptEcho（261123）：塊文字＝同來源 turn 的另一份機器稿（中心轉寫塊曾被讀回成子卡原塊本文）→ 不是你的字。"""
    own = str(e.get("uid") or "").split("/")[:2]
    for f in entries or ():
        if f is e or f.get("uid") == e.get("uid") or str(f.get("alias") or "").split("/")[:2] != own:
            continue
        try:
            if _unmark(text) == _unmark(_m.render_body(f, acs_dir)):
                return True
        except Exception:  # noqa: BLE001
            continue
    return False


def machine_echo(e, text, acs_dir, blind=True, entries=None):
    """MachineEcho（i144c 261122）：文字＝機器稿（sha 同 body_sha，或去機器註記行後＝現渲染）→ 不算你改過；清空本文恆算改過。
    entries 給了 → 文字＝同來源另一份機器稿（中心轉寫）也算機器稿（TranscriptEcho）。"""
    if not e or not _m.norm(text):
        return False
    e = __import__("drive_link").as_drawn(e, text, acs_dir)
    if _m.sha(_m.norm(text)) == e.get("body_sha"):
        return True
    try:
        cur = _m.render_body(e, acs_dir)   # blind＝去機器註記行再比（改動帳判定）；現檔比對只認逐字同現稿（排版差交給 LayoutBlind 層）
        if _unmark(text) == _unmark(cur) if blind else _m.norm(text) == _m.norm(cur):
            return True
    except Exception:  # noqa: BLE001
        return False
    return bool(entries) and _sibling_draft(e, text, acs_dir, entries)


def edits_live(acs_dir, entries):
    """改動帳中「仍是你的字」的 id：每 id 最後一筆 edit／cleared，扣掉 MachineEcho（帳上文字其實＝機器現稿，如部分套用誤記）。"""
    last = {}
    try:
        with open(_store.ledger_path(acs_dir, _store.EDITS_NAME), encoding="utf-8") as fh:
            for ln in fh:
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if r.get("event") in ("edit", "cleared"):
                    last[r.get("id")] = r.get("user_text") or ""
    except OSError:
        return set()
    by = {e.get("uid"): e for e in entries or ()}
    return {u for u, t in last.items() if not machine_echo(by.get(u), t, acs_dir, entries=entries)}
