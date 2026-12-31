"""scroll_consume_steps.py — I48 將 scroll_reply.consume 的送出流程依執行順序拆成各階段。"""
import json
import re

import session_views as sv
import paste_unwrap as _pw
import scroll_ask as _ak
import scroll_dismiss as _ud
import scroll_extract as _ex
import scroll_flush as _fl
import scroll_ingest as _in
import scroll_model as _m
import scroll_paste as _pp
import scroll_plan as _pl
import scroll_rank as _rk
import scroll_refs as _rf
import scroll_relay as _rl
import scroll_state as _st
import scroll_store as _store


class ConsumeState:
    """一次送出的共用狀態。text 供計畫判讀，md_base 追蹤剪塊後的寫盤基準。"""

    def __init__(self, acs_dir, tdir, apply, role, to_develop, ccs, relay, seen_quote, t_start):
        self.acs_dir, self.tdir, self.apply = acs_dir, tdir, apply
        self.role, self.to_develop, self.ccs = role, to_develop, ccs
        self.relay, self.seen_quote, self.t_start = relay, seen_quote, t_start
        self.data = _store.load(tdir)
        self.text = self.md_base = _store.read_md(tdir)
        self.outbox = self.fc0 = self.rl = None


def recover_and_check(s, saved):
    tdir, data, text, apply = s.tdir, s.data, s.text, s.apply
    b_ = _store._BATCH.get(_store._bkey(tdir)) if (_store._BATCH and apply) else None
    if b_ is not None and b_["text"] is None:   # CutBase（261110 I43）：批次基準＝SaveReq 存檔之後讀到的這份（原本取在存檔前 → 送出必判衝突、清空作廢）
        b_["disk"] = text
    # StaleRead（10–16:14，577／579／581 三份 writer turn）：請擴充存檔逾時（磁碟還是舊版）或讀檔當下 buffer
    # 仍有未存的字 → 讀到的不是你畫面上的卷軸，照舊判 silent 會把你沒存進去的回覆當沒寫 → 拒送，不寫 writer turn、不動卷軸
    if apply:
        # 送出不再寫 user_saved_at：送出後 30 分鐘正是等回報的時候
        _ex.recover(tdir, data)   # ReplyExtractFirst ②：上一次送出中途失敗留下的 WAL → 先補送、補標 sent
        _rl.kick(tdir)   # ReplyRelay：上次背景轉送中斷 → 補拉 drainer
    if apply and ((saved["asked"] and not saved["saved"]) or _store.edit_dirty(tdir)):
        _store.write_log(tdir, "refused", "consume", why="buffer_unsaved")
        return {"result": "deferred", "reason": "buffer_unsaved", "apply": False,
                "scroll": _m.rel_of(tdir, _store.md_path(tdir)),
                "note": "卷軸 buffer 還有沒存進磁碟的字（請擴充存檔逾時）：這次不送、不寫 writer turn、不動卷軸。"
                        "請在編輯器存檔（Ctrl+S）後再 /session-reply"}


def early_cut(s, paste, verbatim_all, only, fast, expect, chat_text):
    tdir, data, text, apply = s.tdir, s.data, s.text, s.apply
    if apply and _fl.hub_cap(tdir) is not None and paste is None and not verbatim_all:
        # EarlyCut：先以未剪原文算一次送出計畫，
        # 回覆原文落 WAL 後立刻剪掉已送單位落地；之後 prune／正式計畫照舊讀「你存的原文」（text），只有寫盤基準換成剪後版本（md_base）
        # --fast 也走（261113 i10）：計畫要能免預覽直送（無補回／待批 y）才先剪，與下方 fast_held 同口徑
        plan0 = _pl.plan_consume(tdir, json.loads(json.dumps(data)), text, verbatim_all, only, None)
        if _rl.early_ok(plan0, fast, expect, data):
            s.outbox, s.fc0, s.rl = _rl.cut_first(
                tdir, data, text, plan0, chat_text, s.acs_dir, s.role, s.to_develop,
                s.t_start, s.ccs, s.relay, quote=s.seen_quote)
            if s.fc0["landed"]:
                s.md_base = s.fc0["text"]


def prune(s):
    tdir, data, text, apply = s.tdir, s.data, s.text, s.apply
    pp = _rf.prune_plan(tdir, data, text)   # ReplyRef＋DecidedOut（D389.1）：別的通道已回／已裁的單位先移出（Preserve 優先）
    if pp["drops"] or pp["pending_decided"]:
        early = s.md_base is not text
        s.text = _rf.prune_apply(tdir, data, text, pp, apply and not early)["text"]   # EarlyCut 已落地：prune 只算記憶體，寫盤交送出後那一次
        if not early:
            s.md_base = s.text
        if apply:
            _store.save(tdir, data)
    return pp


def prepare_plan(s, paste, only, verbatim_all, paste_from_sel, chat_text):
    tdir, data, text, apply = s.tdir, s.data, s.text, s.apply
    early, only, chat, paste_sel, paste_miss, paste_items = _pp.paste_pick(paste, data, tdir, only, apply)
    if early is not None:
        return early
    plan = _pl.plan_consume(tdir, data, text, verbatim_all, only, chat)
    s.plan = plan
    s.paste_args = paste, paste_sel, paste_miss, paste_items
    if paste_sel and plan["result"] not in ("empty", "no_match", "missing"):
        plan["paste"] = paste_sel
        if plan["blocks"]:
            plan["result"] = "reply"
    # ChatFile：本輪 user turn 去掉首行 /session-reply 指令 token，其餘（附註＋對話原話）逐字置頂併入同一份 writer
    chat_said = "" if paste is not None and not paste_from_sel else re.sub(r"\A\s*/session-reply\b[ \t]*", "", _pw.unpaste(chat_text).strip("\n"))
    chat_said = re.sub(r"\A[\w ,，/\-.:`?？]*(?:\n|\Z)", "", chat_said, count=1, flags=re.A).strip()   # 首行只剩 acs／選擇器 → 略
    chat_used = bool(chat_said)
    if chat_used and plan["result"] not in ("empty", "no_match", "missing"):
        plan["blocks"].insert(0, "（對話框原話）\n\n%s" % chat_said)
        plan["result"] = "reply"
    s.chat_said = chat_said


def fast_hold(s, fast):
    plan, fc0, apply = s.plan, s.fc0, s.apply
    # FastClear：先清卷軸、分流後補——只有回覆／已閱／未改且無標頭錯位、補回、待批 y 才免預覽直接送；否則退回乾跑
    return bool(fast and apply and not (fc0 and fc0["landed"]) and (plan["result"] not in ("reply", "silent", "unchanged") or plan["broken"]
                                                                      or plan.get("restored") or plan["pending_done"]))


def start_result(s, saved, pp, fast):
    fast_held = fast_hold(s, fast)
    s.apply = bool(s.apply and not fast_held)
    plan, tdir, apply = s.plan, s.tdir, s.apply
    res = {"result": plan["result"], "scroll": _m.rel_of(tdir, _store.md_path(tdir)), "apply": bool(apply),
           "answered": pp["answered"], "decided": pp["decided"], "pending_decided": pp["pending_decided"],
           "preserved": pp["preserved"]}
    if saved["asked"]:
        res["buffer_saved"] = saved["saved"]   # False＝擴充沒在時限內存檔：buffer 裡未存的字這次沒算進來
    res.update(_pp.paste_view(*s.paste_args))
    if fast_held:
        res["fast_held"] = True
    s.res = res


def fast_clear(s):
    if s.apply and _fl.hub_cap(s.tdir) is not None:
        # EarlyCut 沒走或沒落地 → 正式計畫算完再剪一次，沿用已有的 WAL／待送紀錄
        if s.fc0 is None or not s.fc0["landed"]:
            s.outbox, s.fc0, s.rl = _rl.cut_first(
                s.tdir, s.data, s.md_base, s.plan, s.chat_said, s.acs_dir, s.role, s.to_develop,
                s.t_start, s.ccs, s.relay, s.outbox, s.rl, s.seen_quote)
            if s.fc0["landed"]:
                s.md_base = s.fc0["text"]
        _rl.fc_view(s.res, s.fc0, s.rl)


def route_turns(s, supplement):
    plan_c, routed, route_lines, s.route_pend = _rl.route_plan(s.acs_dir, s.plan, s.apply, s.ccs, s.role, s.rl)
    data, res = s.data, s.res
    contents = _pl.compose_turns(dict(plan_c, landed=data.get("landed_note") or []), supplement)
    if route_lines:
        if not plan_c["blocks"] and any(x["reply"] for x in routed):
            contents[0] = contents[0].replace("（使用者以 /session-reply 送出卷軸：只有清空本文或標閱／可／y 的單位＝已閱、靜默同意；未改的留在卷軸）",
                                              "（使用者以 /session-reply 送出中心卷軸：回覆都屬子卡，已逐字轉回各子 ACS，見末段對照行）", 1)
        contents[-1] = contents[-1].rstrip("\n") + "\n" + "\n".join("+ " + x for x in route_lines) + "\n"
    res["routed"] = routed
    s.contents = contents


def describe_plan(s):
    plan, res = s.plan, s.res
    res.update(reply=plan["reply"], ack=plan["ack"], broken=[e["uid"] for e in plan["broken"]],
               carried=[e["uid"] for e in plan["carried"]], not_shown=len(plan.get("not_shown") or []), kept=[e["uid"] for e in plan["kept"]],
               preface_kept=plan["preface_kept"], only=plan["only"],
               pending_left=[p["id"] for p in plan["pending_left"]], pending_done=plan["pending_done"],
               segments=len(s.contents), forwarded=bool(s.to_develop and s.role == "discuss"),
               ack_upto=plan["ack_upto"], ack_cmd=len(plan["ack_cmd"]), ack_cmd_units=plan["ack_cmd"],
               ack_beyond=len(plan["ack_beyond"]), ask=plan["ask"], waiting=plan["waiting"], ghost=plan.get("ghost") or [],
               unseen=len(plan.get("unseen") or []), restored=plan.get("restored") or [],
               deleted=plan.get("deleted") or [], superseded=plan.get("superseded") or [],
               hidden=[e["uid"] for e in plan.get("hide") or []], **__import__("scroll_snooze").sent_view(plan))


def write_turns(s):
    import scroll_reply
    res, data, tdir = s.res, s.data, s.tdir
    acs_dir, role, to_develop, ccs = s.acs_dir, s.role, s.to_develop, s.ccs
    res["landed"] = [x["uid"] for x in data.pop("landed_note", None) or []]   # 已寫進本份 writer 末段 → 清
    if res["ghost"]:   # WriteLog：舊 buffer 帶回的已送單位殘標頭略過不復活，留證據
        _store.write_log(tdir, "ghost", "consume", ids=res["ghost"])
    turns = []
    for c in s.contents:
        tw = sv.turn_write(acs_dir, role, "writer", c, writer="main", ccs=ccs,
                           inbox=bool(to_develop and role == "discuss"), apply=True, pair=False)
        turns.append(tw["rel"])
        if to_develop and role == "discuss":   # PushDefaultLaw：--to-develop 入帳，h3 收工驗真響鈴（work hub 261030 漏鈴）
            sv.ring_ledger_add(acs_dir.name, tw["rel"])
    cb_src = scroll_reply.callback_source(acs_dir, data) if to_develop and role == "discuss" else None
    if cb_src:   # consume --to-develop 於被接管子卡＝中心交辦 → 登記回報給接管中心
        res["callbacks"] = [scroll_reply.callback_register(acs_dir, cb_src, acs_dir / t) for t in turns]
    ts = _m.now_iso()
    turn_rels = [_m.rel_of(acs_dir, acs_dir / t) for t in turns]
    s.turns, s.ts, s.turn_rels = turns, ts, turn_rels


def record_sent(s):
    plan, data, tdir = s.plan, s.data, s.tdir
    # SentOut：送出單位就清空——不記任何流水、不留內容歷史（正本＝寫出去的 writer turn），只留消費指標
    gone = plan["reply_entries"] + plan["ack_entries"]
    import scroll_hub   # SentLedger：送出當下記身分＋行雜湊，之後原檔重產也認得；GhostRescue 不分中心都要
    shown = {e["uid"]: __import__("drive_link").shown_lines(e, plan["units"].get(e["uid"], ("", ""))[1], tdir) for e in gone}
    scroll_hub.record_sent(tdir, gone, shown)
    _ud.leave_sent(data, gone, plan, tdir, _pl.ack_how(plan, _st.asked_map(data)), s.seen_quote)   # 送出＝state sent（墓碑＋P6 怎樣算已閱）；UserDismiss 記帳
    if (plan.get("hub_ledger") or {}).get("deferred"):
        s.res["hub_ledger"] = plan["hub_ledger"]   # 回覆已送達，只重試項目同步
    if not plan["preface_kept"]:   # 救回的字已隨總回覆送出：磁碟殘標頭還在（conflict）時不重收
        ghost_b = plan.get("ghost_bodies") or {}
        scroll_hub.record_sent(tdir, [{"uid": g, "alias": g} for g in ghost_b], {g: (b or "").split("\n") for g, b in ghost_b.items()})
    data["consumed_seq"] = max([int(data.get("consumed_seq") or 0)] + [e["seq"] for e in gone])
    s.gone = gone


def preserve_edits(s):
    plan, data, tdir, res = s.plan, s.data, s.tdir, s.res
    # 留下的單位：在閱讀面上的原文原位保留（改過的記帳），不在的依正本渲染
    kept = plan["kept"]
    keep = {u: (v[0], v[1]) for u, v in plan["units"].items() if any(e["uid"] == u for e in kept)}
    kept_units = {u: v for u, v in plan["units"].items() if u in keep}
    _fl.log_edits(tdir, data, s.text, (plan["preface_text"], kept_units))
    keep_ids = _st.edit_keep(kept, plan) | ({"%s/_preface" % data.get("acs")} if plan["preface_kept"] else set())
    res["edits_pruned"] = _store.ledger_prune(tdir, keep_ids)
    _st.kept_marks(plan, kept, keep, tdir)   # 稍後再看／已隱藏／選擇器外刪塊／待補回（狀態帳的送出轉移）
    data["entries"] = kept
    data["pending_y"], res["pending_moved"] = plan["pending_left"], __import__("scroll_ledger").pending_transfer(tdir, plan.get("pending_moved"))   # PendingFocus：焦點外待批移交預設中心
    s.keep, s.kept_units = keep, kept_units


def mark_asked(s):
    data, plan, kept, keep, tdir = s.data, s.plan, s.plan["kept"], s.keep, s.tdir
    left_u = {e["uid"] for e in kept}
    asked_new = {u: v for u, v in _st.asked_map(data).items() if u in left_u}
    asked_new.update({u: v for u, v in plan["ask_sha"].items() if u in left_u})
    _st.set_asked(data, asked_new)   # P4：等答記在單位上（data["entries"] 已換成 kept）
    _ak.mark_asked(data, plan, keep, hub=_fl.hub_cap(tdir) is not None)   # AskHide（i17 A16）＋AskSent＋AskDurable＋FreeKind（i11／i12）：送出行雜湊、提問時間、整塊副本、free=qmark


def relist_pending(s):
    acs_dir, data, plan, kept = s.acs_dir, s.data, s.plan, s.plan["kept"]
    fallback = _m.rel_of(acs_dir, acs_dir / "SESSION.md")
    listed = {e.get("id") for e in kept if e.get("group") == "待批"}
    consumed_ids = {e.get("id") for e in plan["ack_entries"] + plan["reply_entries"] if e.get("group") == "待批"}
    relist = [p for p in plan["pending_left"] if p["id"] not in listed
              and (not plan["only"] or p["id"] in consumed_ids)]
    _in._add_entries(data, [{"group": "待批", "path": p.get("src") or fallback, "id": p["id"], "note": p.get("note")}
                        for p in relist], acs_dir.name)
    data["entries"] = _rk.ranked(data["entries"])   # I46：正本序＝版面序（rank）


def write_scroll(s):
    import scroll_reply
    tdir, data, keep, res = s.tdir, s.data, s.keep, s.res
    md_entries = [e for e in data["entries"] if (e["uid"] in keep or not e.get("rendered")) and not _st.is_deleted(e)]
    snap = _fl._snap(md_entries)
    if _rl.landed_cut(data, s.fc0, s.rl):   # ReplyRelay：剪塊已真寫盤＝本時機唯一一次寫；新單位／重排交 report 時機
        res["md"] = "cut"
    elif _store.edit_dirty(tdir):   # SendCut：送出後你又打字（buffer 未存）→ 不寫盤，免得編輯器跳「檔案較新」要你選、選錯就丟字；殘標頭等停手由 GhostSweep 清
        data["md_conflict"] = _m.now_iso()
        _store.write_log(tdir, "deferred", "consume", why="editing_after_cut")
        res["md"] = "deferred_editing"
    elif not _store.write_md(tdir, scroll_reply.carry_frame(tdir, s.gone, md_entries, s.plan["preface_text"], keep), data, base=s.md_base, user_send=True):
        _fl._restore(snap)   # 讀檔後使用者又存檔（CompareBeforeWrite）：閱讀面不覆蓋；已送單位留成殘標頭，下次 GhostGuard 略過不復活
        res["md"] = "conflict"


def update_progress(s):
    data, plan, keep, kept_units = s.data, s.plan, s.keep, s.kept_units
    edited_left = any(v[2] for v in kept_units.values()) or plan["preface_kept"]
    seen_left = [e["seq"] for e in data["entries"] if e["uid"] in keep and e["seq"] in plan["seen_all"]]
    data["seen_upto"] = max(seen_left or [0])
    data["edited"] = bool(edited_left)
    data["last_consume"] = {"ts": s.ts, "turns": s.turns, "result": plan["result"], "only": plan["only"],
                            "sent": len(s.gone)}
