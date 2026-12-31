#!/usr/bin/env python3
"""scroll_ask.py — 「?」提問塊的送出串接、答題區形態與耐久副本。
擁有者：卡 260101-demo-3d955a。

使用者回饋。

919 事故三段：①討論端先跑 `scroll answer` 回 not_asked（該塊還沒被 consume --apply 登記等答）；②補跑 consume 再 answer 後「答：」接上，
但你夾帶的 reply 長文整段留在塊裡；③送出 34 秒後背景重排以 FocusLaw「焦點外」把等答塊藏掉，連同你的 ? 與答案一起消失
（再浮出也只會畫回 AI 原文，你的字只在 SCROLL-edits 流水裡）。

  AskChain    answer 遇等答帳沒登記、但卷軸上該塊有你的「?」行 → 先 consume --apply 只送這一塊（原話逐字進 writer、登記等答）再答；
              討論端不必分兩步，順序錯也不會再 not_asked。
  AskSent     consume 登記等答時把這塊送出的每一行記成行雜湊（ask_sent）＋提問時間（asked_at）；答題時 scroll_qmark.answered_trim
              只清「已逐字送出、又不屬於 ? 片段」的夾帶回覆——沒送出的字一個都不清。舊單位沒有 ask_sent → 掃本 ACS 近期 writer turn 的引文行。
  AskDurable  等答塊整塊（? 片段＋保留的原文＋答：）存在單位上（ask_body）；重排時這塊不在現檔（被藏過再浮出、重產）就照存的畫，
              不再退回 AI 原文。只在 ask_body 與等答基準 sha（asked_sha）相符時用——你又改過就以現檔為準；你整塊刪掉照 DeletedOut 不畫回。
  FreeKind    等答塊歸第七類「自由格式」的 ? 提問塊（單位欄 free=qmark）；對話直出歸 free=chat（hub_focus_own.src_hide）。
"""
import time
from pathlib import Path

import scroll_model as _m
import scroll_state as _st



def line_key(line):
    """一行的比對鍵（去頭尾空白後雜湊）；writer 引文行先剝「> 」。"""
    return _m.sha((line or "").strip())


ASK_TAG = "等答中"   # AskHide：? 提問塊送出即從卷軸清掉，答案接上才浮出


def mark_asked(data, plan, keep=None, hub=False):
    """consume 登記新提問（plan["ask_sha"]）之後：記 asked_at、ask_sent（送出行雜湊）、ask_body（送出時整塊）、free=qmark。
    AskHide（中心卷軸）：送出即藏（標「等答中」＋HoldHide，規則層不得翻回）、從本次閱讀面剪掉（keep 拿掉）；scroll answer 接上答案才浮出。"""
    by = {e["uid"]: e for e in data.get("entries") or []}
    now = time.time()
    for u in plan.get("ask_sha") or {}:
        e, unit = by.get(u), (plan.get("units") or {}).get(u)
        if e is None or not unit:
            continue
        body = unit[1] or ""
        e["asked_at"], e["free"] = now, "qmark"
        e["ask_sent"] = sorted({line_key(l) for l in body.split("\n") if l.strip()})
        e["ask_body"] = body.strip("\n")
        e.pop("answered_at", None)
        if hub and ask_hide(e):
            e[_st.HOLD_KEY], e["rendered"] = int(now), False
            if keep is not None:
                keep.pop(u, None)


# ---------------------------------------------------------------- AskGuard（i28 P1：R1–R4 唯一入口）
def ask_hide(e):
    """R1：你打過字的 ? 塊是 edited，轉移表不准 edited→hidden_rule → 先轉 asked（送出即登記等答）再藏「等答中」。"""
    if _st.state_of(e) == "edited":
        _st.set_state(e, "asked", "ask_send")
    return _st.hide(e, ASK_TAG)


def answer_queued(tdir, uid):
    """R3：此單位有排隊中的 answer（SCROLL-queue.json 未完成項）→ True。"""
    try:
        import scroll_queue as _q
        return any(it.get("op") == "answer" and (it.get("args") or {}).get("uid") == uid
                   for it in _q._load(tdir).get("items") or [])
    except Exception:  # noqa: BLE001 — 佇列讀不到＝當沒排隊
        return False


def _revive(data, real, tdir):
    """送出後只剩墓碑（單位已離開正本）→ 依 uid 找回來源 turn 重建單位（叫回）。找不到來源 → None。"""
    if real not in (data.get("sent_book") or {}):
        return None
    parts = str(real).split("/")
    if len(parts) < 2:
        return None
    src = _m._entry_dir({"acs": parts[0]}, tdir)
    cands = sorted(src.glob("turns/**/%s-*.plain.md" % parts[1])) or sorted(src.glob("turns/**/%s-ai.md" % parts[1]))
    if not cands:
        return None
    data["seq"] = int(data.get("seq") or 0) + 1
    e = {"seq": data["seq"], "uid": real, "acs": parts[0], "item": parts[2] if len(parts) > 2 else None, "group": "plain",
         "path": _m.rel_of(tdir, cands[0]), "ts": _m.now_iso(), "state": "sent"}
    data.setdefault("entries", []).append(e)
    return e


def sent_tail(data, real, queued, tdir=None):
    """R3 後半（SentTail，i28 S3）：答案排隊時該單位已被送出（state sent／送出墓碑）→ 叫回（墓碑拿掉、回 pending）並登記等答中，
    交 tail_hit 接到卷軸尾端浮出；舊：answer 回 not_asked → 佇列 failed，答案只剩 ai turn。只在有排隊中的 answer 時作用。→ True＝已叫回。"""
    if not queued:
        return False
    e = next((x for x in data.get("entries") or [] if x.get("uid") == real), None)
    if e is None and tdir is not None:
        e = _revive(data, real, tdir)
    if e is None or _st.state_of(e) != "sent":
        return False
    book = data.get("sent_book") or {}
    for k in (real, e.get("alias")):
        book.pop(k, None)
    if not _st.set_state(e, "pending", None, "reopen"):
        return False
    e["ask_body"] = e.get("ask_body") or "（此塊已送出；下面是排隊中補寫的答案）"
    _st.set_asked(data, dict(_st.asked_map(data), **{real: "sent_tail"}))
    ask_hide(e)
    return True


def answer_lost_alarm(d, item, reason):
    """R4：answer 補寫失敗（drain_failed）→ 主動推播本中心討論端並響鈴（比照 StarveAlarm），不只標 reported 由 h7 吞掉。"""
    uid = (item.get("args") or {}).get("uid")
    msg = ("⚠️ ? 提問的答案沒接回卷軸：%s（%s）。答案沒有遺失，原文已存 ai turn；請到該 turn 看答案，或重下 /session-scroll-update 後再問一次。"
           % (__import__("scroll_resolve").pointer_of(uid or "?"), reason))
    try:
        import sv_autodecide as sa
        sa.send_multi([Path(d).name], [msg], writer="scroll-queue", role="develop", to="discuss", apply=True)
        return True
    except Exception as e:  # noqa: BLE001
        __import__("scroll").write_log(d, "answer_alarm_error", "answer", why=repr(e)[-200:], ids=[item.get("id")])
        return False


def tail_lines(data, real, lines, tdir):
    """AskHide：等答中（不在卷軸）的提問塊 → 卷軸全文行＋尾端接上「標頭＋ask_body（去掉舊答案）」；不是等答中 → None。"""
    e = next((x for x in data.get("entries") or [] if x.get("uid") == real), None)
    if e is None or not e.get("ask_body") or _st.hide_tag(e) != ASK_TAG:
        return None
    body = e["ask_body"].split("\n")
    if "答：" in [l.strip() for l in body]:
        body = body[:[l.strip() for l in body].index("答：")]
    while body and not body[-1].strip():
        body.pop()
    base = list(lines)
    heads = [i for i in range(len(base)) if _m.match_head(base, i)]
    if heads:   # 已答提問放 item 區最前面（比照已回報、待裁等通知），不接尾端
        i = heads[0]
        return base[:i] + [_m.header_line(e, tdir), ""] + body + ["", "---", ""] + base[i:]
    while base and not base[-1].strip():
        base.pop()
    return base + ["", "---", "", _m.header_line(e, tdir), ""] + body


def head_hits(lines, heads, data, real, amap):
    """answer 定位：卷軸標頭 uid 對到 real（alias 對照或原 uid）；都沒有 → DispHead 後備：標頭顯示值＝real 的顯示 uid
    且連結路徑＝real 的來源檔（261123 personal 重放：中心轉寫 alias 項目號 Y713.1 ≠ 顯示 T1，答案找不到塊；同顯示的子卡原塊路徑不同不誤中）。"""
    e = next((x for x in data.get("entries") or [] if x.get("uid") == real), None)
    path = str((e or {}).get("path") or "").lstrip("/")

    def same_path(i):
        mm = _m.match_head(lines, i)
        return bool(mm) and str(mm.group("path") or "").lstrip("/") == path

    hit = [k for k, (_, u) in enumerate(heads) if amap.get(u, u) == real or u == real]
    if len(hit) > 1 and e is not None:   # 同顯示兩塊（子卡原塊＋中心轉寫）→ 以連結路徑選對的那塊
        hit = [k for k in hit if same_path(heads[k][0])] or hit
    if hit or e is None:
        return hit
    disp = _m.disp_uid(e)
    return [k for k, (i, u) in enumerate(heads) if u == disp and same_path(i)]


def tail_hit(data, real, lines, tdir, amap, heads, hit):
    """answer 用：塊不在卷軸（hit 空）且是等答中 → (尾端接上後的行, 新標頭表, 命中索引)；否則原樣。"""
    t = None if hit else tail_lines(data, real, lines, tdir)
    if t is None:
        return lines, heads, hit
    hs = [(i, m.group("uid")) for i in range(len(t)) for m in [_m.match_head(t, i)] if m]
    return t, hs, head_hits(t, hs, data, real, amap)


def after_answer(data, real, block):
    """answer 落地後：整塊（含答：）存成耐久副本；asked_at 沒有就補（舊帳）。AskHide：等答中的塊答案接上 → 浮出（解 HoldHide）。"""
    e = next((x for x in data.get("entries") or [] if x.get("uid") == real), None)
    if e is None:
        return
    if _st.hide_tag(e) == ASK_TAG:
        _st.set_state(e, "pending", None, "reopen")
        e.pop(_st.HOLD_KEY, None)
        e["rendered"] = True
    e["ask_body"] = "\n".join(block).strip("\n")
    e.setdefault("asked_at", time.time())
    e["free"] = "qmark"
    e["answered_at"] = time.time()


def durable(entries, keep, protect, acs_dir):
    """AskDurable（scroll_flush.compose 入口）：等答塊不在 keep（現檔沒這塊）→ 用 ask_body 畫，並列入 protect（不被行數上限省略）。
    → (keep, protect)；protect 為 None 時同 compose 原規則（＝keep 的 uid）。"""
    protect = set(keep) if protect is None else set(protect)
    add = {}
    for e in entries:
        b, h = e.get("ask_body"), e.get("asked_sha")
        if (e["uid"] in keep or not b or not h or _st.is_deleted(e) or not _st.visible(e)
                or _m.sha(_m.norm(b)) != h or (_st.ask_waiting(e) and _st._is_hub(acs_dir))):   # AskWaitHide：沒答案的不畫
            continue
        add[e["uid"]] = ("", b)
        # compose 的 keep 路徑不標已渲染：不標 consume 看不到這塊（你加「閱」不會被收）；body_sha＝副本 → 你之後在塊上打的字算「改過」，重排照 Preserve 留現檔
        e["rendered"], e["body_sha"] = True, _m.sha(_m.norm(b))
    if not add:
        return keep, protect
    return dict(keep, **add), protect | set(add)


def _block(tdir, data, real):
    """卷軸現檔上該單位的本文（標頭之後）｜None。"""
    import scroll_parse as _pa
    import scroll_store as _store
    text = _store.read_md(tdir) or ""
    rendered = [e for e in data.get("entries") or [] if e.get("rendered")]
    _pf, secs, _un = _pa.parse(text, rendered, [], ledger_dir=tdir)
    return next((body for e, body, _how, _hdr in secs if e["uid"] == real), None)


def chain(acs_dir, uid, role="discuss", ccs=None, apply=False):
    """answer 入口：只在 --apply 時串接（乾跑不送）。"""
    return pre_answer(acs_dir, uid, role, ccs) if apply else None


def not_asked(uid, apply, ch):
    """answer 對不到等答時的回傳：AskChain 因你還在編輯沒送成 → deferred（WriteQueue 照延後重試）；否則 not_asked。"""
    if ch and ch.get("result") == "deferred":
        return dict(ch, uid=uid, why="buffer_unsaved", apply=True)
    return {"result": "not_asked", "uid": uid, "apply": bool(apply), "chain": ch, "note": "此單位不在等答清單：照一般回答"}


def pre_answer(acs_dir, uid, role="discuss", ccs=None):
    """AskChain：等答帳沒有、卷軸上該塊有你的「?」行 → 先 consume --apply 只送這塊（逐字進 writer、登記等答）。
    → None（不需串接）｜{result, turns, ask, md}（consume 摘要；result=deferred＝你還在編輯，呼叫端照延後重試）。"""
    import scroll_parse as _pa
    import scroll_store as _store
    acs_dir = Path(acs_dir)
    tdir = _m.target_dir(acs_dir)
    data = _store.load(tdir)
    real = __import__("scroll_resolve").real_uid(uid, data, tdir)   # ResolveUnitLaw
    ent = next((e for e in data.get("entries") or [] if e.get("uid") == real), None)
    if ent is None or real in _st.asked_map(data):
        return None
    body = _block(tdir, data, real)
    if body is None or not _pa.is_ask(ent, body, tdir):
        return None
    import scroll_flush as _fl
    import scroll_moment
    import scroll_reply
    import contextlib
    hub = _fl.hub_cap(tdir) is not None
    with _store.user_act(), _store.send_act(), (scroll_moment.moment(tdir, "reply", "ask_chain") if hub else contextlib.nullcontext()):
        r = scroll_reply.consume(acs_dir, apply=True, role=role, ccs=ccs, only=[real])
    return {"result": r.get("result"), "turns": r.get("turns"), "ask": r.get("ask"), "md": r.get("md"),
            "note": "AskChain：這塊還沒登記等答，已先 consume --apply 只送這塊（原話逐字進 writer），再接答案"}
