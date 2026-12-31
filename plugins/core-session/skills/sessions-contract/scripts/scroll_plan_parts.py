#!/usr/bin/env python3
"""scroll_plan_parts.py — plan_consume 的兩段純計算（PasteReply 併入、AckUpto 口令範圍），自 scroll_plan.py 抽出（SizeLaw 棘輪：
scroll_plan.py 只准縮；261111 SnoozeMark 接線時搬出）。"""
import scroll_model as _m  # noqa: F401
import scroll_parse as _pa
import scroll_rank as _rk  # I46 排序帳本


def _block_head(e, ledger_dir=None):
    import scroll_plan   # 延遲取：scroll_plan 匯入本檔
    return scroll_plan._block_head(e, ledger_dir)


def _ask_base(e, units, acs_dir):
    """登記等答的基準 sha：畫著＝現檔本文；收起中的等答塊沿用原基準（否則 ask_body 對不上，答案接回時你的「?」會不見）。"""
    if e["uid"] in units:
        return _m.sha(_m.norm(units[e["uid"]][1]))
    return e.get("asked_sha") or _m.sha(_m.norm(_m.render_body(e, acs_dir)))


def _typed(e, units, acs_dir):
    """等答塊裡你後來又補、還沒送的字（塊本文與等答基準不符）；沒補 → ""。比不出哪些是你的字 → 整塊本文，寧可多送不可漏。"""
    body = units.get(e["uid"], (None, ""))[1] or ""
    if not body.strip() or _m.sha(_m.norm(body)) == e.get("asked_sha"):
        return ""
    said = _pa.user_said(e, body, acs_dir)
    return (body if said is None else said).strip()


def _join(*parts):
    return "\n\n".join(x.strip() for x in parts if (x or "").strip())


def _keep_waiting(p, chat):
    """收起中的等答塊：貼路徑＝再點名，不是看過答案 → 仍等答，不清（p.waiting 就地更新）。"""
    done_u = {e["uid"] for e in p.reply + p.ack + p.ask + p.waiting}
    p.waiting += [e for e in p.ents if e["uid"] not in done_u and not e.get("rendered") and e.get("asked_sha")
                  and _m.uid_match(e["uid"], p.only_ids or [])]
    _said_on_waiting(p, chat)


def _said_on_waiting(p, chat):
    """貼等答塊的路徑又附字（舊：字無聲丟掉）：答案已接上且畫著＝你的回覆，照回覆送出並清；還沒答＝追問，字送出、塊仍等答。
    塊內另有未送的補字 → 一起送，否則清塊或重設等答基準後那些字就不見了。"""
    said_u, ask_said = chat["by_uid"], chat["ask_by_uid"]
    for e in list(p.waiting):
        uid = e["uid"]
        if uid in said_u and e.get("answered_at") and uid in p.units:
            p.waiting.remove(e)
            p.reply.append(e)
            p.bodies[uid] = _typed(e, p.units, p.acs_dir)
        elif uid in said_u or uid in ask_said:
            ask_said[uid] = _join(_typed(e, p.units, p.acs_dir), ask_said.get(uid), said_u.pop(uid, ""))
            chat["ask_uids"].add(uid)
        elif uid in chat["ask_bare"] and _typed(e, p.units, p.acs_dir):
            ask_said[uid] = _join(_typed(e, p.units, p.acs_dir), BARE_ASK)


BARE_ASK = "（使用者在路徑旁標「？」，沒有附字：請把這份講白話、補背景上下文）"


def _claim(p, chat, e):
    """附了字的塊不再照塊內的「@／隱藏／整塊刪掉／標頭不見」處理：你對它說了話，以說的話為準。
    「@」塊裡你寫的行整段一起送（含「@ 明天 …」同一行後面的字、引用行、@提及）：分不準哪些只是時間，寧可多送不可漏。"""
    uid = e["uid"]
    own = _typed(e, p.units, p.acs_dir) if uid in p.snz else ""
    if own:
        if uid in chat["by_uid"]:
            p.bodies[uid] = own
        else:
            chat["ask_by_uid"][uid] = _join(own, chat["ask_by_uid"].get(uid) or BARE_ASK)
    for name in ("hide", "dismiss", "unseen", "unplaced"):
        setattr(p, name, [x for x in getattr(p, name) if x["uid"] != uid])
    p.snz.pop(uid, None)


def _to_ask(p, chat):
    """貼路徑提問的單位：移出已閱／回覆、登記等答（清單就地更新）；沒附字又被你藏起／延後／刪掉的塊照你的標記，不改成提問。"""
    off = {e["uid"] for e in p.hide + p.dismiss} | set(p.snz)
    for e in [x for x in p.ents if x["uid"] in chat["ask_uids"] and x["uid"] not in off]:
        for lst in (p.ack, p.reply):
            if e in lst:
                lst.remove(e)
        if e in p.waiting and any(b.startswith(_block_head(e, p.acs_dir)) for b in p.ask_blocks):
            p.waiting.remove(e)   # 追問有字要送：列入提問，子卡單位才路由得到
        if e not in p.ask and e not in p.waiting:
            p.ask.append(e)
            p.ask_sha[e["uid"]] = _ask_base(e, p.units, p.acs_dir)


def _reply_to_ask(p, chat, by):
    """同一塊已有回覆（塊內寫的，或同則訊息先附的字）又被「路徑 ？」點名：塊改成提問，回覆的字併進提問一起送。
    不併的話，子卡分流只看提問清單，那些字送不到子卡。"""
    for uid in [u for u in by if u in chat["ask_uids"]]:   # 照卷軸順序，送出順序才固定
        e = by[uid]
        if e not in p.reply:
            continue
        p.reply.remove(e)
        head = _block_head(e, p.acs_dir) + "\n\n"
        p.blocks = [b for b in p.blocks if not b.startswith(head)]
        chat["ask_by_uid"][uid] = _join(p.bodies.pop(uid, ""), chat["ask_by_uid"].get(uid) or BARE_ASK)


def _ask_block(p, e, hint, text):
    ab = "%s　？提問%s\n\n%s" % (_block_head(e, p.acs_dir), hint, text)
    p.blocks.append(ab)
    p.ask_blocks.add(ab)


def _chat_merge(p, chat):
    """PasteReply：你直接讀了 plain，點名 turn 的單位不論是否已渲染都算看過；路徑下的字掛在該 turn 首單位當回覆（PlanState 就地更新）。
    SaidNeverLost（i43）：附的字一定送出——塊內已是提問＝併成提問；其他（含塊內寫 @／隱藏、整塊刪掉、標頭不見）＝回覆。"""
    chat = dict(chat, by_uid={u: v for u, v in (chat.get("by_uid") or {}).items() if v.strip()},
                ask_by_uid={u: v for u, v in (chat.get("ask_by_uid") or {}).items() if v.strip()},
                ask_uids=set(chat.get("ask_uids") or ()), ask_bare=list(chat.get("ask_bare") or ()))   # 貼路徑加「？」＝提問：該 turn 的單位留卷軸不清
    _keep_waiting(p, chat)
    done_u = {e["uid"] for e in p.reply + p.ack + p.ask + p.waiting}
    undrawn = [e for e in p.ents if e["uid"] not in done_u and not e.get("rendered") and _m.uid_match(e["uid"], p.only_ids or [])
               and e.get("group") != "待批" and e["uid"] not in chat["ask_uids"]]
    p.ack += undrawn
    p.untouched += undrawn   # NamedConfirm：沒畫在卷軸上的塊你沒看到，超過上限同樣先列清單
    by = {e["uid"]: e for e in p.ents}
    for uid in {**chat["by_uid"], **chat["ask_by_uid"], **dict.fromkeys(chat["ask_bare"])}:
        _claim(p, chat, by[uid])
    for uid, said in chat["by_uid"].items():
        e = by[uid]
        if e in p.ask:   # 塊內已寫「?」：附字跟著同一個提問走
            chat["ask_by_uid"][uid] = _join(chat["ask_by_uid"].get(uid), said)
            chat["ask_uids"].add(uid)
            continue
        if e in p.ack:
            p.ack.remove(e)
        if e not in p.reply:
            p.reply.append(e)
        p.bodies[uid] = _join(p.bodies.get(uid), "（對話框原話）\n\n%s" % said.strip())
        head = _block_head(e, p.acs_dir)
        p.blocks = [b for b in p.blocks if not b.startswith(head + "\n\n")] + ["%s\n\n%s" % (head, p.bodies[uid])]
    _reply_to_ask(p, chat, by)
    for uid, said in chat["ask_by_uid"].items():
        _ask_block(p, by[uid], "", "（對話框原話）\n\n%s" % said.strip())
    for uid in chat["ask_bare"]:   # 只標「？」沒附字＝整份講白話補背景（SelAsk 429 A；無字不可靜默吞掉）
        if not any(b.startswith(_block_head(by[uid], p.acs_dir)) for b in p.blocks):
            _ask_block(p, by[uid], "（請把這份講白話、補背景上下文）", "（使用者在路徑旁標「？」，沒有附字）")
    _to_ask(p, chat)
    if (chat.get("lead") or "").strip():
        p.blocks.insert(0, "（對話框原話）\n\n%s" % chat["lead"].strip())


def miss_words(lead, path, said):
    """貼的路徑在卷軸已無單位、卻附了字，而同一則還有別的路徑對得上 → 字併進總原話送出（不可只回報路徑）。"""
    return _join(lead, "`%s`\n\n%s" % (path, said.strip())) if (said or "").strip() else lead


def ack_how(plan, asked):
    """P6 AckHow（I45 報告）：送出單位 → {uid: 怎樣算已閱}，由 plan 結果推導（優先序：回覆 ＞ 整塊刪 ＞ 同卡已回到更新輪
    ＞ 「N 以下閱」口令 ＞ 待批已回 ＞ 提問塊已答／靜默同意 ＞ 一般已閱〔閱／清空本文／點名未改〕）。"""
    tags = [("reply", set(plan.get("reply") or [])), ("deleted", set(plan.get("deleted") or [])),
            ("superseded", set(plan.get("superseded") or [])), ("ack_upto", set(plan.get("ack_cmd") or []))]
    out = {}
    for e in (plan.get("reply_entries") or []) + (plan.get("ack_entries") or []):
        u = e["uid"]
        how = next((t for t, us in tags if u in us), None)
        if how is None:
            how = "pending_y" if e.get("group") == "待批" else ("ask_answered" if u in (asked or {}) else "ack")
        out[u] = how
    return out


def _ack_cmd(ack_n, reply, ack, rendered, hi_of, lim, asked, units, ask, snz):
    """AckUpto：turn N 以下的單位（附帶報告隨其前一 turn）當已閱；改過未送者照 Preserve 留著，待批不收（需明確 y）；
    稍後再看（~）不收（自 plan_consume 抽出，SizeLaw 棘輪）。→ [entry]"""
    if ack_n is None:
        return []
    done_u = {e["uid"] for e in reply + ack} | set(snz)
    cmd = []
    for e in _rk.ranked(rendered):
        hi, n = hi_of.get(e["uid"]), lim(e)
        if (n is None or hi is None or hi > n or e.get("group") == "待批" or e["uid"] in done_u
                or (e["uid"] in asked and not _pa.ANSWERED_RE.search(units.get(e["uid"], (None, ""))[1] or ""))
                or e in ask or units.get(e["uid"], (None, None, False))[2]):   # AnsweredSeen：已答的提問塊照口令範圍清，未答的仍等答
            continue
        cmd.append(e)
    return cmd
