#!/usr/bin/env python3
"""scroll_dismiss.py — UserDismiss。擁有者：卡 260101-demo-0e386e。

現況（查證）：這類批註被 classify 判成一般回覆（reply）→ 送出即清（state sent、記 sent_book 墓碑、原話逐字轉回子卡／寫進 writer）；
同 uid／alias 的單位靠 sent_book 與身分送出帳不再收。缺口：墓碑有保留期、同一來源的另一份副本（不同中心輪號、同來源 uid）再進正本時
沒有「你明說不要再顯示」的記錄，只能靠內容雜湊碰運氣；也沒有一筆事件說明「是你批註清掉的」。

規則：
  記帳（送出當下，consume 呼叫 leave_sent 包一層，不改 scroll_reply 行數）：回覆單位中你加的字（扣掉機器原文行）命中 DISMISS_RE
    → data["dismiss_book"][uid／alias]＝{ts, said}，並記事件 user_dismiss（原話前 80 字）。送出照舊（原話照轉、單位照清）。
  套用（中心重排，hub_autohide.apply；開關 scroll.dismiss_out，預設關）：之後進正本的單位 uid／來源 uid 命中 dismiss_book
    → 你隱藏（hidden_user，「已隱藏」）：只藏不刪、展開看得到、不會自己回來。"""
import re
import time

DISMISS_RE = re.compile(r"過期|已清掉|清掉了|不是清掉|已經清掉|不應(?:該)?(?:再)?顯示|不要再?顯示|不用再?顯示|不需要再?顯示|不該顯示|垃圾")
EXPIRE_WORD = "已過期"
# ExpireMark：
# 行首「%」（全形「％」同義）＝在塊內寫「已過期」——不用「~」：261111 使用者回饋。
# 比照「@」：你加的行（AI 原文沒有）以「%」開頭、且後接空白／行尾／中文才算（`%d`、`%s` 這類格式字不算）；後面的字＝說明，照轉。
EXPIRE_MARK_RE = re.compile(r"^(?P<lead>\s*(?:>\s*)*)[%％](?P<glue>\s?)\s*(?P<rest>.*)$")
_CJK_RE = re.compile(r"^[\u4e00-\u9fff]")
BOOK_KEY = "dismiss_book"
BOOK_MAX = 2000


def expire_line(line):
    """ExpireMark 單行判定 → 換成「已過期（說明）」的行｜None（不是標記）。"""
    m = EXPIRE_MARK_RE.match(line or "")
    if not m or not (m.group("glue") or not m.group("rest") or _CJK_RE.match(m.group("rest"))):
        return None
    rest = m.group("rest").strip()
    return "%s%s%s" % (m.group("lead"), EXPIRE_WORD, "：%s" % rest if rest else "")


def expire_mark(e, body, tdir):
    """ExpireMark：卷軸單位本文中你加的「%」行 → 「已過期」行（之後走既有「已過期」回覆流程：轉回子卡＋UserDismiss 記帳）。
    AI 原文本來就有的「%」行不動；沒有標記 → 原樣。"""
    lines = (body or "").split("\n")
    if not any(expire_line(l) for l in lines):
        return body
    try:
        import scroll_model as _m
        mach = {l.strip() for l in _m.norm(_m.render_body(e, tdir)).splitlines()}
    except Exception:  # noqa: BLE001
        mach = set()
    return "\n".join(l if l.strip() in mach else (expire_line(l) or l) for l in lines)


def said_of(e, body, tdir):
    """你在塊上加的字：本文逐行扣掉機器原文行（render_body）；讀不到原文 → 整段本文。"""
    try:
        import scroll_model as _m
        mach = {l.strip() for l in _m.render_body(e, tdir).splitlines() if l.strip()}
    except Exception:  # noqa: BLE001
        mach = set()
    return "\n".join(l.strip() for l in (body or "").splitlines() if l.strip() and l.strip() not in mach)


def record(data, plan, tdir):
    """送出當下：回覆單位命中清掉類批註 → 記帳＋事件。→ 命中 uid 清單。"""
    import scroll_events as _ev
    book = dict(data.get(BOOK_KEY) or {})
    hits = []
    for e in plan.get("reply_entries") or []:
        said = said_of(e, (plan.get("units") or {}).get(e["uid"], ("", ""))[1], tdir)
        if not DISMISS_RE.search(said):
            continue
        rec = {"ts": int(time.time()), "said": said[:80]}
        for k in (e.get("uid"), e.get("alias")):
            if k:
                book.pop(k, None)
                book[k] = rec
        _ev.push(data, e["uid"], "user_dismiss", said=said[:80])
        hits.append(e["uid"])
    if hits:
        data[BOOK_KEY] = dict(list(book.items())[-BOOK_MAX:])
    return hits


def leave_sent(data, gone, plan, tdir, how, quote=None):
    """consume 送出呼叫點：scroll_exit.leave ＋ UserDismiss 記帳。"""
    import scroll_exit as _x
    book = _x.leave_as(data, gone, _x.basis(plan, how, quote), quote)
    try:
        record(data, plan, tdir)
    except Exception:  # noqa: BLE001 — 記帳失敗不擋送出
        pass
    try:   # BindLaw：卷軸總帳記已看＋AutoChain task-update --item；只在開 scroll.query 的中心
        plan["hub_ledger"] = __import__("hub_ledgers").after_reply(tdir, gone, plan)
    except Exception as err:  # noqa: BLE001 — 帳本離線不擋送出
        plan["hub_ledger"] = {"error": str(err)[:160]}
    return book


def hit(data, e):
    book = data.get(BOOK_KEY) or {}
    return bool(book) and any(k and k in book for k in (e.get("uid"), e.get("alias")))


def hide(data, e):
    """命中 dismiss_book → 你隱藏（已是就不動）。→ True＝目前為你隱藏。"""
    import scroll_state as _st
    import scroll_model as _m
    if _st.hide_tag(e) == _m.HIDE_TAG:
        return True
    return bool(_st.user_hide(e))
