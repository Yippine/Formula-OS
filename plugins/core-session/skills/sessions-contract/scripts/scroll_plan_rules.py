#!/usr/bin/env python3
"""scroll_plan_rules.py — /session-reply 送出計畫的各條律（I48 自 scroll_plan.plan_consume 拆出，行為不變）。

plan_consume 原為 CC 181 的單一函式；依 I48 SESE∥Pareto 結論拆成：PlanState（原 15+ 個纏繞的局部變數）＋
階段函式（一律一函式，切點＝原「律名（日期）」註解）＋分類規則清單 SECTION_RULES（每節依序套規則，命中即停）。
特徵安全網：tests/test_plan_consume_char.py＋全套測試 plan_consume 呼叫錄製比對（I48 報告）。"""
import scroll_model as _m
import scroll_parse as _pa
import scroll_rank as _rk
import scroll_refs as _rf
import scroll_snooze as _sn
import scroll_state as _st


def _ids(es):
    return [e["uid"] for e in es]


def _plan_mod():
    import scroll_plan   # 延遲取：scroll_plan 匯入本檔（_block_head、_chat_merge、_ack_cmd 都掛在它上面）
    return scroll_plan


# ---------------------------------------------------------------- 前置檢查（Guard Clauses）
def precheck(data, text):
    """空卷軸／檔不見／只剩分隔線（全文刪除）→ 早退結果；否則 None。"""
    ents = data["entries"]
    if not ents and not (text or "").strip():
        return {"result": "empty"}
    if ents and not (text or "").strip():
        return {"result": "missing", "reason": "absent"}
    if ents and not [l for l in text.split("\n") if l.strip() and not _m.SEP_RE.match(l)]:
        return {"result": "missing", "reason": "wiped"}   # 只剩分隔線＝全文刪除
    return None


class PlanState:
    """一次送出計畫的全部中間狀態（原 plan_consume 局部變數）。"""

    def __init__(self, acs_dir, data, text, verbatim_all, only):
        self.acs_dir, self.data, self.verbatim = acs_dir, data, verbatim_all
        self.ents = list(data["entries"])
        self.cur_sha = _m.sha(text)   # 存檔判定以原文為準（口令行也是使用者存的字）
        self.text, self.ack_n, self.cmd_lines, self.scopes = _pa._strip_ack_cmds(text, data, acs_dir)   # AckUpto：口令行本身不當回覆內容
        self.only_ids, self.only_miss, self.only_sug = __import__("scroll_resolve").resolve_sel(only, data, acs_dir) if only else (None, [], [])   # ResolveUnitLaw（i28 S7）
        self.kinds, self.blocks, self.ack, self.reply, self.broken, self.bodies, self.hide = {}, [], [], [], [], {}, []
        self.untouched = []   # 點名但沒改字而算已閱的單位（NamedConfirm）
        self.asked = _st.asked_map(data)   # AskMark（P4 單位欄 asked_sha）：原樣未動＝仍在等答
        self.ask, self.waiting, self.ask_blocks, self.ask_sha, self.snz = [], [], set(), {}, {}   # snz：「@」稍後再看 {uid: 規格}
        self.snz_off = {}   # 「@」塊裡另寫了字 → 照字送出、沒延後 {uid: 你寫的時間}
        self.beyond, self.unseen, self.deleted, self.dismiss, self.cmd, self.superseded = [], [], [], [], [], []
        self.ghosts = []

    def lim(self, e):
        """此單位適用的口令上限：一般卷軸＝全域 N；中心卷軸＝所屬卡（中心自己＝""）的 N（D316.2）。"""
        if self.scopes is None:
            return self.ack_n
        return self.scopes.get(_pa.ack_card(e, self.acs_dir))

    @property
    def named(self):
        return self.only_ids is not None

    @property
    def unchanged_whole(self):
        return self.whole_unchanged and not self.named


def no_match(p, only):
    """任一選擇器對不到就整批不送（防錯字只送一半）→ 早退結果；否則 None。"""
    if p.named and (p.only_miss or not any(_m.uid_match(e["uid"], p.only_ids) for e in p.ents)):
        return {"result": "no_match", "only": p.only_ids, "unmatched": p.only_miss or _m._sel_tokens(only), "suggest": p.only_sug}
    return None


def seen_window(p):
    """SeenUpto：哪些已渲染單位算「你看過」；全部已渲染單位參與切節（未讀單位的文字不得混進前一單位）；殘標頭略過（GhostGuard）。"""
    data = p.data
    p.rendered = __import__("scroll_drawn").drawn(p.ents, p.text, p.acs_dir)   # DrawnTruth：標頭在現檔＝畫著，不當殘標頭
    lw = __import__("scroll_store").last_written(p.acs_dir, data)
    saved_after = lw is None or p.cur_sha != lw
    p.whole_unchanged = not saved_after and not data.get("edited")
    upto = max([e["seq"] for e in p.rendered] or [0]) if (saved_after or p.whole_unchanged) else int(data.get("seen_upto") or 0)
    p.seen_all = [e for e in p.rendered if e["seq"] <= upto]
    p.seen = [e for e in p.rendered if _m.uid_match(e["uid"], p.only_ids)] if p.named else p.seen_all
    p.seen_seq = {e["seq"] for e in p.seen}
    p.preface, secs, unplaced = _pa.parse(p.text, p.rendered, p.ghosts, ledger_dir=p.acs_dir)
    _dm = __import__("scroll_dismiss")   # ExpireMark（261120）：「%」＝塊內寫「已過期」，先換字再分類（之後同「已過期」回覆流程）
    secs = [(x[0], _dm.expire_mark(x[0], x[1], p.acs_dir)) + tuple(x[2:]) for x in secs]
    p.units = {e["uid"]: (hdr, body, __import__("drive_link").edited(e, body, p.acs_dir))
               for e, body, _how, hdr in secs}
    p.secs = [x for x in secs if x[0]["seq"] in p.seen_seq]
    p.unplaced = [e for e in unplaced if e["seq"] in p.seen_seq]


def turn_ceiling(p):
    """AckUpto：單位所屬 turn 上限（附帶報告等非 turn 檔隨其前一單位；I46 前一＝版面序）。"""
    p.hi_of, last = {}, {}
    for e in _rk.ranked(p.ents):
        r = _rf._unit_range(e)
        src = _pa.ack_unit(e, p.acs_dir) if p.scopes is not None and not e.get("hub") else None
        if src and src[2] is not None:   # i28 S9：中心轉寫單位比來源子卡輪號
            r = (src[2], src[2])
        p.hi_of[e["uid"]] = r[1] if r else last.get(e.get("acs"))
        if r:
            last[e.get("acs")] = r[1]


def whole_unchanged(p):
    """UnchangedKeep：整份未改＝全部還沒看（一般／中心卷軸同規則）；提問塊等答中也不清。"""
    p.preface, p.secs = "", []
    p.waiting = [e for e in p.seen if e["uid"] in p.asked]
    p.unseen = [e for e in p.seen if e["uid"] not in p.asked]


# ---------------------------------------------------------------- 分類規則清單（每節依序，命中即停）
def _r_hide(p, e, body, how, c):
    if c == "hide" and not p.verbatim:   # ScrollWords：已隱藏＝拿出卷軸、不算已閱讀
        p.hide.append(e)
        return True
    return False


def _r_asked(p, e, body, how, c):
    if e["uid"] not in p.asked or c == "deleted":
        return False
    if _m.sha(_m.norm(body)) == p.asked[e["uid"]]:
        p.waiting.append(e)   # 提問原樣再送＝仍在等答：不重送、不清
        return True
    if _pa._ack_over_sha(p.asked[e["uid"]], body):
        p.ack.append(e)       # 答完在提問塊加「閱」＝清
        return True
    if c == "reply" and __import__("scroll_ask").answer_queued(p.acs_dir, e["uid"]):
        p.waiting.append(e)   # AskGuard R3：答案還在排隊時你補的字＝追問，塊與等答都留著，答案接上後一起回
        return True
    return False


def _r_ask(p, e, body, how, c):
    """①：item 內任一行（使用者加的）是「?」或以其開頭 → 整塊提問（提問不改待裁，AskMark）。"""
    if not (c == "reply" and not p.verbatim and _pa.is_ask(e, body, p.acs_dir)):
        return False
    ab = "%s　？提問%s\n\n%s" % (_plan_mod()._block_head(e, p.acs_dir), _pa.ask_hint(e, body, p.acs_dir), body)
    p.blocks.append(ab)
    p.ask_blocks.add(ab)
    p.ask.append(e)
    p.ask_sha[e["uid"]] = _m.sha(_m.norm(body))
    return True


def _r_beyond(p, e, body, how, c):
    """口令範圍外、未改＝你說還沒看到那裡 → 留在卷軸（不當靜默同意）。"""
    lim = p.lim(e)
    if (c == "unchanged" and lim is not None and not p.named and not p.verbatim
            and (p.hi_of.get(e["uid"]) is None or p.hi_of[e["uid"]] > lim)):
        p.beyond.append(e)
        return True
    return False


def _r_unchanged(p, e, body, how, c):
    """LineCap：省略中的單位就算被點名也不當已閱；UnchangedKeep：未改＝還沒看（「N 以下閱」口令另收）。"""
    if c == "unchanged" and not p.verbatim and (_st.omit_kind(e) or not p.named):
        p.unseen.append(e)
        return True
    return False


def _r_reply_or_ack(p, e, body, how, c):
    if how == "by_order":
        p.broken.append(e)
    if (c == "reply" or p.verbatim) and _m.norm(body).strip():   # EmptyNoReply：空本文（清空＝已閱）永不成空回覆，--verbatim-all 亦同
        said = None if p.verbatim else _pa.user_said(e, body, p.acs_dir)   # SaidOnly（D427.2）：只轉你寫的字
        if said == "":   # DrawnBase（個人中心 19:16）：對機器畫的版本比不出任何你的字 → 是已閱，不是回覆（不搬機器字）
            p.ack.append(e)
            p.untouched.append(e)
            return True
        body_out = "（只附你寫的字；AI 原文見上方路徑）\n\n%s" % said if said else body
        p.blocks.append("%s\n\n%s" % (_plan_mod()._block_head(e, p.acs_dir), body_out))
        p.reply.append(e)
        p.bodies[e["uid"]] = body_out
    else:
        p.ack.append(e)
        if c == "unchanged":
            p.untouched.append(e)
    return True


SECTION_RULES = (_r_hide, _r_asked, _r_ask, _r_beyond, _r_unchanged, _r_reply_or_ack)


def classify_sections(p):
    for e, body, how in [(x[0], x[1], x[2]) for x in p.secs]:
        if not p.verbatim and _sn.take(e, body, p.acs_dir, p.asked, p.snz, p.snz_off):   # SnoozeMark：不改不回、暫時拿下，到時再出現
            continue
        c = _pa.classify(e, body, p.acs_dir)
        p.kinds[e["seq"]] = c
        for rule in SECTION_RULES:
            if rule(p, e, body, how, c):
                break


def ask_consent(p):
    """AskConsent（261106 交辦 237）：「前面 ? 的 item block 靜默同意」→ 被點到／已答的等答塊清。"""
    if not p.waiting:
        return
    said = "\n".join([p.preface or ""] + [p.units[x["uid"]][1] for x in p.reply + p.ask if x["uid"] in p.units])
    hit = _pa.ask_consent_hits(said, p.waiting, p.acs_dir, {u: v[1] for u, v in p.units.items()})
    if hit:
        p.waiting = [e for e in p.waiting if e not in hit]
        p.ack += hit


def wiped_unsure(p):
    """全文刪除：已讀單位標頭全不見且無總回覆 → 分不出看過或誤刪，先確認（標頭在、本文清空＝明確已閱）。"""
    return (not p.named and p.seen and not p.preface.strip() and p.ack_n is None
            and all(p.kinds.get(e["seq"]) is None for e in p.seen))


def _deleted_cand(p):
    return p.rendered + [e for e in p.ents if _st.is_deleted(e) and not e.get("rendered")]


def deleted_out(p):
    """DeletedOut（261104）：整塊砍掉＝看過；StaleBase／DeleteSticks：證實存回舊 buffer 時只放過你舊畫面上沒有的單位。
    選擇器點名時，其餘被整塊砍掉的單位這次不送也不補回（dismiss）。"""
    exempt = _rf.stale_exempt(p.data, p.ghosts, p.acs_dir)
    p.stale_base = bool(exempt)
    exempt = exempt | _rf.late_landed(p.data, p.units)   # LateLand：剛落地的單位你還沒看到，缺塊不算刪
    cut = _rf.deleted_by_user(_deleted_cand(p), set(p.units), exempt, p.acs_dir)
    if not p.named:
        done_u = {e["uid"] for e in p.reply + p.ack + p.ask + p.waiting + p.hide} | set(p.snz)
        p.deleted = [e for e in cut if e["uid"] not in done_u and (e["seq"] in p.seen_seq or _st.is_deleted(e))]
        p.ack += p.deleted
        p.unseen = [e for e in p.unseen if e not in p.deleted]
        p.unplaced = [e for e in p.unplaced if e not in p.deleted]
    else:
        done_u = {e["uid"] for e in p.reply + p.ack + p.ask + p.waiting}
        p.dismiss = [e for e in cut if e["uid"] not in done_u]
        p.unplaced = [e for e in p.unplaced if e not in p.dismiss]   # 砍掉的不算「標頭不見待補回」


def ack_upto(p):
    p.cmd = _plan_mod()._ack_cmd(p.ack_n, p.reply, p.ack, p.rendered, p.hi_of, p.lim, p.asked, p.units, p.ask, p.snz)
    p.ack += p.cmd
    p.unseen = [e for e in p.unseen if e not in p.cmd]


def supersede_out(p):
    """SupersedeOut（261104）：整份送出時同卡你已回到 turn N → 該卡 turn ≤ N 仍未改的單位一併清；
    HubNoSupersede（261106）：中心卷軸不做；選擇器、整份未改、待批、等答亦不收。"""
    if p.named or p.whole_unchanged or p.data.get("hub"):
        return
    top = {}
    for e in p.reply + [x for x in p.ack if x not in p.deleted]:
        k = _rf.turn_key(e, p.acs_dir, None)
        if k:
            top[k[0]] = max(top.get(k[0], 0), k[1])
    if not top:
        return
    for e in p.unseen:
        k = _rf.turn_key(e, p.acs_dir, None)
        if k and k[0] in top and k[1] <= top[k[0]] and e.get("group") != "待批" and e["uid"] not in p.asked:
            p.superseded.append(e)
    p.ack += p.superseded
    p.unseen = [e for e in p.unseen if e not in p.superseded]


def compose_reply(p, chat):
    """總回覆置頂、PasteReply 併入、待批：回覆原文已回的待批單位一併清；pending_y 依回覆判已答。"""
    p.preface_kept = bool(p.named and p.preface.strip())
    if p.preface.strip() and not p.named:
        p.blocks.insert(0, p.preface)
    if chat is not None:   # PasteReply（見 _chat_merge）
        _plan_mod()._chat_merge(p, chat)
    reply_text = "\n\n".join(b for b in p.blocks if b not in p.ask_blocks)   # 提問不改待裁（AskMark）
    resp = _pa.pending_replied_src(p.reply, p.acs_dir)
    p.ack += [e for e in p.ents if e.get("group") == "待批" and e not in p.reply and e not in p.ack
              and _m.alias_of(e, p.acs_dir) in resp]

    def answered(x):
        return _pa._pending_resolved(x["id"], reply_text) or _pa.pending_src_uid(x, p.acs_dir) in resp
    p.pending_left = [x for x in p.data.get("pending_y") or [] if not answered(x)]
    p.pending_done = [x["id"] for x in p.data.get("pending_y") or [] if answered(x)]
    p.pending_left, p.pending_moved = __import__("scroll_ledger").pending_focus_split(p.acs_dir, p.pending_left)   # PendingFocus（261112）


def result(p, chat):
    """組回傳 dict（欄位與拆分前逐一相同）。NotShown（261110）：沒畫在卷軸上的單位≠存檔後才接上；只藏不刪的兩邊都不列。"""
    gone = {e["uid"] for e in p.reply + p.ack}
    kept = [e for e in p.ents if e["uid"] not in gone]
    seen_all_seq = {e["seq"] for e in p.seen_all}
    carried = [e for e in kept if e["seq"] not in seen_all_seq]
    not_shown = [e for e in carried if _st.omit_kind(e) and not _st.hide_tag(e)]
    carried = [e for e in carried if not _st.omit_kind(e) and not _st.hide_tag(e)]
    res = "unchanged" if p.unchanged_whole else ("reply" if p.blocks else "silent")
    return {"result": res, "blocks": p.blocks, "reply": _ids(p.reply), "ack": _ids(p.ack), "untouched": _ids(p.untouched),
            "reply_entries": p.reply, "ack_entries": p.ack, "bodies": p.bodies, "broken": p.broken, "carried": carried,
            "kept": kept, "not_shown": not_shown, "dismiss": p.dismiss, "hide": p.hide, "units": p.units,
            "preface_text": p.preface if p.preface_kept else "", "preface_kept": p.preface_kept,
            "seen_all": seen_all_seq, "only": p.only_ids, "pending_left": p.pending_left, "pending_done": p.pending_done, "pending_moved": p.pending_moved,
            "preface": bool(p.preface.strip()), "ack_upto": p.ack_n, "ack_cmd": _ids(p.cmd),
            "ack_beyond": _ids(p.beyond),
            "ack_cmd_lines": p.cmd_lines, "ack_scopes": p.scopes,
            "lead_block": bool(chat is not None and (chat.get("lead") or "").strip()),
            "ask": _ids(p.ask), "ask_entries": p.ask, "ask_blocks": p.ask_blocks, "ask_sha": p.ask_sha,
            "waiting": _ids(p.waiting), "waiting_entries": p.waiting, "ghost": [g for g, _b in p.ghosts],
            "ghost_bodies": dict(p.ghosts),
            "unseen": _ids(p.unseen), "unseen_entries": p.unseen, "restored": _ids(p.unplaced),
            "deleted": _ids(p.deleted), "deleted_entries": p.deleted, "stale_base": p.stale_base,
            "superseded": _ids(p.superseded), "superseded_entries": p.superseded, "snooze": p.snz, "snooze_off": p.snz_off}
