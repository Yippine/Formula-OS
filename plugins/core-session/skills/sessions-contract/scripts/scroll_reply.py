#!/usr/bin/env python3
"""scroll_reply.py — 使用者動作流程（I44 P4 自 scroll.py 逐字搬出）：consume（送出）、FastClear／GhostHeal 剪塊、forward／響鈴、AnswerInline、pending／target／status／find／snapshots。"""
import argparse
import contextlib
import datetime
import fcntl
import hashlib
import importlib.util
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import session_views as sv  # noqa: E402
import scroll_store as _store  # noqa: E402
import scroll_model as _m, paste_unwrap as _pw  # noqa: E402
import scroll_flush as _fl  # noqa: E402
import scroll_ingest as _in, scroll_paste as _pp  # noqa: E402
import scroll_refs as _rf  # noqa: E402
import scroll_state as _st, scroll_lead as _sl  # noqa: E402
import scroll_rank as _rk  # noqa: E402  I46 排序帳本（讀 rank）
import scroll_parse as _pa  # noqa: E402
import scroll_plan as _pl  # noqa: E402
import scroll_qmark as _qk, scroll_ask as _ak  # noqa: E402  AskChain／AskSent／AskDurable（261113 i11）
import scroll_extract as _ex, scroll_dismiss as _ud, scroll_relay as _rl, scroll_named_confirm as _nc  # noqa: E402  UserDismiss（427 c）／ReplyRelay（261113）
import scroll_consume_steps as _cs  # noqa: E402


def _plan_early(plan, res, data, tdir, text, apply, chat_used, expect=None):
    """送出計畫無可送（empty／no_match／missing）→ 補完 res 回傳；否則 None（自 consume 抽出，I44 P4）。"""
    if plan["result"] == "empty":
        res["note"] = "卷軸無內容：turn 記「卷軸無內容」，不轉送" + ("；對話原話改 session-send 送開發端" if chat_used else "")
        return res
    if plan["result"] == "no_match":
        res["only"], res["unmatched"] = plan["only"], plan.get("unmatched") or []
        if plan.get("suggest"): res.update(suggest=plan["suggest"], did_you_mean="；".join(x["note"] for x in plan["suggest"]))   # noqa: E701 R7 你是否指
        res["units"] = [e["uid"] for e in data["entries"]]
        res["note"] = ("選擇器對不到單位（unmatched）：看 units 改用正確寫法（389Q1｜389/Q1｜389Q1-389Q4｜389-401｜389Q3-391D1；"
                       "可省略 acs）；整批未送")
        return res
    if plan["result"] == "missing":
        res["reason"] = plan.get("reason")
        res["note"] = ("SCROLL.md 缺檔、被清空或全文刪除，無法分辨「全看過」與誤刪 → 已依正本重產（正本未清），"
                       "請在 turn 請使用者確認後再 /session-reply（確認全看過＝原樣再送即靜默同意）")
        if apply:
            snap = _fl._snap(data["entries"])
            if _store.write_md(tdir, _m.full_text(data["entries"], tdir), data, base=text):
                data["seen_upto"], data["edited"] = 0, False
            else:
                _fl._restore(snap)
                res["md"] = "conflict"
            _store.save(tdir, data)
        res["sections"] = [e["uid"] for e in data["entries"]]
        return res
    return _nc.hold(plan, expect, tdir, data, apply or res.get("fast_held"))   # NamedConfirm（D5595.1）：點名超過 5 塊且有沒改字的 → 先列清單


def _hub_meta_sent(data, plan, route_pend, res):
    """送出後中心 meta：你指定的單位不再收回、子卷軸延後清的單位記 routed_pending（自 consume 抽出，I44 P4）。"""
    manual_sent = [e["uid"] for e in plan["reply_entries"] + plan["ack_entries"] if (e.get("hub") or {}).get("basis") == "manual"]
    if manual_sent:   # 你指定的單位送出後不再收回（子卷軸本來就沒有的 plain 也算）
        meta = data.get("hub") or {}
        meta["manual_done"] = sorted(set(meta.get("manual_done") or []) | set(manual_sent))
        data["hub"] = meta
    if route_pend:   # 子卷軸編輯中延後清的單位：中心下次 hub 補清，期間不再聚合回來
        res["route_pending"] = sorted(route_pend)
        meta = data.get("hub") or {}
        rp = meta.get("routed_pending") or {}
        for a, us in route_pend.items():
            rp[a] = sorted(set(rp.get(a) or []) | set(us))
        meta["routed_pending"] = rp
        data["hub"] = meta


@_store._home.when_frozen(_store._home.no_consume, _store._home.no_consume_live)
def consume(acs_dir, apply=False, role="discuss", to_develop=False, verbatim_all=False, ccs=None, supplement=None,
            only=None, paste=None, brief=False, chat_text=None, paste_from_sel=False, fast=False, relay=False, seen_quote=None, expect=None):
    """/session-reply 機械段：讀 SCROLL.md → ReplyEdge 判定 → 回覆逐字寫 writer turn（不引卷軸路徑）→
    送出單位（有改＋已閱）就清空（只推進 consumed_seq；Accumulate）；未讀、--only 未點名、改了未送的單位原文原位留下（Preserve）；未 y 待批項重列。to_develop → 同時登 INBOX.marker（＝session-send 給開發端）。
    relay（中心 CLI 送出，ReplyRelay 261113）→ 子卡轉送／重排／響鈴寫待送紀錄交背景（scroll_relay），剪塊即真寫盤、不再組全文重寫。"""
    acs_dir = Path(acs_dir)
    t_start = time.time()
    if role not in ("discuss", "solo"):
        raise RuntimeError("role 須為 discuss|solo")
    tdir = _m.target_dir(acs_dir)
    saved = _store.request_save(tdir)   # SendCut：buffer 裡還沒存的字先存進磁碟，切點＝這一刻（之後打的字留在卷軸不送）
    with _store.scroll_lock(tdir, apply, urgent=apply):   # ReplyYield：背景 report 重排持鎖時讓位給送出
        s = _cs.ConsumeState(acs_dir, tdir, apply, role, to_develop, ccs, relay, seen_quote, t_start)
        early = _cs.recover_and_check(s, saved)
        if early is not None:
            return early
        _cs.early_cut(s, paste, verbatim_all, only, fast, expect, chat_text)
        pp = _cs.prune(s)
        early = _cs.prepare_plan(s, paste, only, verbatim_all, paste_from_sel, chat_text)
        if early is not None:
            return early
        _cs.start_result(s, saved, pp, fast)
        early = _plan_early(s.plan, s.res, s.data, tdir, s.text, s.apply, bool(s.chat_said), expect)
        if early is not None:
            return early
        _cs.fast_clear(s)
        _cs.route_turns(s, supplement)
        _cs.describe_plan(s)
        if s.apply:
            _cs.write_turns(s)
            _cs.record_sent(s)
            _cs.preserve_edits(s)
            _cs.mark_asked(s)
            _cs.relist_pending(s)
            _cs.write_scroll(s)
            _cs.update_progress(s)
            _hub_meta_sent(s.data, s.plan, s.route_pend, s.res)
            _store.save(tdir, s.data)
            _ex.done(s.outbox)   # writer turn 與正本都落地後才刪 WAL
            s.res["turns"] = s.turn_rels
        else:
            s.res["preview"] = s.contents
        return _pl.brief_view(s.res, s.plan, tdir) if brief else s.res


def _head_spans(lines, entries, acs_dir):
    """→ [(標頭行號, 正本 uid|None)]（依行序）。"""
    amap = _m.alias_map(entries, acs_dir)
    out = []
    for i in range(len(lines)):
        m = _m.match_head(lines, i)
        if m:
            u = m.group("uid")
            out.append((i, amap.get(u, u)))
    return out


def cut_units(text, entries, acs_dir, drop_at):
    """剪掉 drop_at（標頭行號集合）所標的單位：標頭＋本文＋其後分隔線；尾端屬下一單位的機器區首（卡片標題／目錄）保留；
    其餘位元組一字不動。→ 新文字。"""
    lines = (text or "").split("\n")
    heads = [i for i, _u in _head_spans(lines, entries, acs_dir)]
    kill = set()
    for k, i in enumerate(heads):
        if i not in drop_at:
            continue
        end = heads[k + 1] if k + 1 < len(heads) else len(lines)
        j = end
        while j > i + 1 and (not lines[j - 1].strip() or _m.SEP_RE.match(lines[j - 1]) or _pa.LEAD_RE.match(lines[j - 1])):
            j -= 1
        tail_ = range(j, end)
        lead = next((x for x in tail_ if _pa.LEAD_RE.match(lines[x])), None)
        stop = lead if lead is not None else (end if end < len(lines) else j)
        kill.update(range(i, stop))
    if not kill:
        return text
    out = [l for n, l in enumerate(lines) if n not in kill]
    clean, last_sep = [], None   # 剪後相鄰兩條分隔線（中間只有空行）只留一條
    for l in out:
        if _m.SEP_RE.match(l):
            if last_sep is not None and all(not x.strip() for x in clean[last_sep + 1:]):
                continue
            last_sep = len(clean)
        elif l.strip():
            last_sep = None
        clean.append(l)
    while clean and (not clean[-1].strip() or _m.SEP_RE.match(clean[-1])) and any(_m.SEP_RE.match(x) for x in clean[-3:]):
        clean.pop()
    res = "\n".join(clean)
    return res if res.endswith("\n") or not res else res + "\n"


def ghost_drop_at(acs_dir, data, text):
    """殘塊（標頭 uid 已不在正本、送出帳有記、且本文只含送出當下看得到的字）的標頭行號集合；切點後又寫字的殘塊不剪（下次送出 GhostRescue 收）。"""
    import scroll_hub
    lines = (text or "").split("\n")
    live = {e.get("uid") for e in data.get("entries") or []}
    known = scroll_hub.sent_shown(acs_dir)
    sent_u, _h = scroll_hub._read_sent(acs_dir)
    sent_u = set(sent_u)
    heads = _head_spans(lines, data.get("entries") or [], acs_dir)
    out = set()
    for k, (i, u) in enumerate(heads):
        if not u or u in live or u not in sent_u or not _m.ACS_ID_RE.match(u):
            continue
        end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        body = [l.strip() for l in lines[i + 1:end] if l.strip() and not _m.SEP_RE.match(l) and not _pa.LAYOUT_SKIP_RE.match(l.strip())]
        if all(scroll_hub._line_hash(l)[1:] in known.get(u, ()) for l in body):
            out.add(i)
    return out


def ghost_heal(acs_dir, data, why="ghost_heal"):
    """GhostHeal：中心卷軸、不在打字 → 剪掉可剪的殘塊並落地（LandGuard 比對現檔）。→ 剪掉的 uid 清單（沒剪＝[]）。"""
    b = _store._BATCH.get(_store._bkey(acs_dir)) if _store._BATCH else None
    if (_fl.hub_cap(acs_dir) is None or _store.editing(acs_dir) or (b is not None and b["text"] is not None)
            or (_store._BG[0] and not _store._USER_ACT[0] and not _store.moment_of(acs_dir))):   # ReplyOnly（11:47 背景剪殘塊時你開著卷軸、編輯器沒重載 → 舊畫面存回）：背景不剪
        return []
    cur = _store._read_disk(acs_dir)
    if not (cur or "").strip():
        return []
    at = ghost_drop_at(acs_dir, data, cur)
    if not at:
        return []
    lines = cur.split("\n")
    ids = [u for i, u in _head_spans(lines, data.get("entries") or [], acs_dir) if i in at]
    new = cut_units(cur, data.get("entries") or [], acs_dir, at)
    if new == cur or not _store.cut_land(acs_dir, new, cur, why, {"uids": ids}):
        return []
    return ids


def fast_clear(acs_dir, data, text, plan):
    """FastClear：已送單位（回覆＋已閱）與可剪殘塊從你剛存的卷軸剪掉、立刻落地（不進 OneWrite 批次，不等重排）。
    → {landed, ms, cut, text}；buffer 又有未存的字 → landed=False（交 SendCut 既有延後）。"""
    t0 = time.time()
    gone = {e["uid"] for e in plan["reply_entries"] + plan["ack_entries"]}
    lines = (text or "").split("\n")
    at = {i for i, u in _head_spans(lines, data["entries"], acs_dir) if u in gone}
    if not plan.get("only"):
        at |= ghost_drop_at(acs_dir, data, text)
    res = {"landed": False, "cut": 0, "text": text}
    if not at:
        return res
    new = cut_units(text, data["entries"], acs_dir, at)
    if new == text:
        return res
    def stamp():
        res["ms"] = int((time.time() - t0) * 1000)
        return {"cut": len(at), "ms": res["ms"]}

    if _store.edit_dirty(acs_dir) or not _store.cut_land(acs_dir, new, text, "consume_fast", stamp):
        _store.write_log(acs_dir, "deferred", "consume_fast", why="editing_or_saved")
        return res
    res.update(landed=True, cut=len(at), text=new)
    return res


def carry_frame(acs_dir, gone, entries, preface, keep):
    """LeadCarry：
    中心版首目錄（hub_lead）掛在版面第一個單位、底區（hub_trail）掛在最後一個——那個單位被送出清掉時，目錄／底區跟著消失，
    要等下一次中心彙整才補回（真空期）。送出重寫當下就把它們移給留下來、實際畫得出來的第一／最後一個單位（文字沿用，數字下次彙整更新）。
    → compose 成品文字（無需搬移時＝原 compose）。"""
    lead = next((e.get("hub_lead") for e in gone if e.get("hub_lead")), None)
    trail = next((e.get("hub_trail") for e in gone if e.get("hub_trail")), None)
    live = [e for e in entries if _st.visible(e)]
    if lead and any(e.get("hub_lead") for e in live):
        lead = None
    if trail and any(e.get("hub_trail") for e in live):
        trail = None
    text = _sl.compose_keep_lead(acs_dir, entries, preface, keep, lead, live)   # LeadAlways：全送光也留版首
    if not (lead or trail) or not live:
        return text
    head = lead.strip().split("\n")[0] if lead else None
    tail_ = trail.strip().split("\n")[0] if trail else None
    for i, e in enumerate(live):   # compose 可能略過某些單位（空殼 S／待批已在卷軸）→ 逐一試到成品裡真的出現為止
        if lead and not (head in text):
            for x in live:
                x.pop("hub_lead", None)
            e["hub_lead"] = lead
            if e["uid"] not in keep:
                e["rendered"] = False
        if trail and not (tail_ in text):
            for x in live:
                x.pop("hub_trail", None)
            live[-1 - i]["hub_trail"] = trail
            if live[-1 - i]["uid"] not in keep:
                live[-1 - i]["rendered"] = False
        text = _fl.compose(acs_dir, entries, preface, keep)
        if (not lead or head in text) and (not trail or tail_ in text):
            break
    return text


def callback_register(acs_dir, src, turn_path):
    """CallbackLaw 補登：卷軸轉送寫進 acs_dir 的 writer turn，登記結案回報給 src（中心 ACS）。
    → register 單一 JSON 的精簡版；失敗不擋轉送（回 error 欄）。"""
    import callbacks
    try:
        r = callbacks.register(Path(acs_dir), src, str(turn_path), apply=True)
        return {"from": src, "result": r.get("result"), "id": (r.get("callback") or {}).get("id")}
    except Exception as e:  # noqa: BLE001
        return {"from": src, "result": "error", "error": str(e)}


def callback_source(acs_dir, data=None):
    """本 ACS 卷軸回覆的回報對象：本身非中心 ∧ SCROLL.json taken_by 指向中心 → 該中心；否則 None（自己寫給自己不登記）。"""
    if sv.hub_kind(sv.read_session_fm(acs_dir)):
        return None
    if data is None:
        try:
            data = _store.load(_m.target_dir(acs_dir))
        except Exception:  # noqa: BLE001
            return None
    tb = data.get("taken_by")
    if not tb:
        return None
    try:
        h, _, _, _ = sv.acs_dir_of(tb)
        return tb if sv.hub_kind(sv.read_session_fm(h)) else None
    except (RuntimeError, OSError):
        return None


def forward(acs_dir, rels, apply=False):
    """把 consume 寫的 writer turn 登進 INBOX.marker（開發端下次進場即消費）＝ session-send 的寫信箱那一步。"""
    acs_dir = Path(acs_dir)
    out = []
    lock = sv.TURN_LOCK_NAME
    fd = os.open(str(acs_dir / lock), os.O_RDWR | os.O_CREAT, 0o644) if apply else None
    try:
        if apply:
            fcntl.flock(fd, fcntl.LOCK_EX)
        for r in rels:
            r = r.split("/sessions/%s/" % acs_dir.name, 1)[-1]
            if not (acs_dir / r).is_file():
                raise RuntimeError("找不到 turn：%s" % r)
            if apply:
                sv._tw_marker_register(acs_dir / "INBOX.marker", _m.now_iso(), "main", r)
                sv.ring_ledger_add(acs_dir.name, r)   # PushDefaultLaw：補轉送同 --to-develop 入帳
            out.append(r)
    finally:
        if fd is not None:
            os.close(fd)
    res = {"result": "ok", "forwarded": out, "apply": bool(apply)}
    hub = callback_source(acs_dir)
    if hub and apply:   # 被接管子卡的轉送＝中心交辦，同 session-send 登記回報（register 依 writer_turn 去重）
        res["callbacks"] = [callback_register(acs_dir, hub, acs_dir / r) for r in out]
    return res


# ---------------------------------------------------------------- AnswerInline
def ring_targets(res):
    """FourEndRing：consume／forward 寫進開發端信箱的 ACS（--to-develop／forward 本卡＋中心轉回的子卡）。"""
    out = [row["acs"] for row in res.get("routed") or [] if row.get("turns")]
    if res.get("forwarded"):
        out.insert(0, res["acs"])
    return list(dict.fromkeys(out))


def ring_after(res, acs_name, no_notify=False):
    """送件當場算鈴，免模型另記 /session-notify：result=待送鈴 → 模型逐筆 SendMessage（同 session send）；spawn／resume 腳本已做完。"""
    res = dict(res, acs=res.get("acs") or acs_name)
    targets = ring_targets(res)
    if not targets or not res.get("apply", True):
        return res
    if no_notify:
        res["notify"] = [{"acs": t, "result": "已投遞：--no-notify"} for t in targets]
        return res
    ns = argparse.Namespace(config=None, cards=None, to="develop", from_role=None, live_ccs="", card=None, force=False)
    try:
        res["notify"] = sv.notify_run_multi(ns, targets)
    except Exception as e:  # noqa: BLE001 — 響鈴失敗不回滾已落檔之送件；h3 帳仍會擋收工
        res["notify"] = [{"acs": t, "result": "錯誤：%s" % e} for t in targets]
    return res


def _block_end(lines, heads, k):
    """第 k 塊的內容終點：下一塊標題（或檔尾）往回略過空行與「---」。"""
    end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
    while end > heads[k][0] + 1 and (not lines[end - 1].strip() or lines[end - 1].strip() == "---"):
        end -= 1
    return end


@_store._home.when_frozen(None, _store._home.no_answer)
def answer(acs_dir, uid, text, apply=False, role="discuss", ccs=None, turn=True):
    """提問塊答覆接在原塊下（「答：」），你以任一已閱方式表示（回覆、刪掉、標閱／y／可、範圍口令、靜默同意）才清；問答同處、不另起單位（同 GitHub 審查串）。正本寫一則 ai turn（sync seen 排除，不再成新單位）；asked 基準 sha 更新 → 原樣再送仍算等答、加「閱」即清。"""
    acs_dir = Path(acs_dir)
    tdir = _m.target_dir(acs_dir)
    chain = _ak.chain(acs_dir, uid, role, ccs, apply)   # AskChain（i11）：塊上有你的「?」卻沒登記 → 先 consume 這塊再答
    with _store.scroll_lock(tdir, apply):
        data = _store.load(tdir)
        amap = _m.alias_map(data.get("entries") or [], tdir)
        real = __import__("scroll_resolve").real_uid(uid, data, tdir)   # ResolveUnitLaw：顯示寫法 `{acs} | {turn} | {item}` 也收
        asked = _st.asked_map(data)
        if real not in asked:
            queued = apply and (_ak.answer_queued(tdir, uid) or _ak.answer_queued(tdir, real))
            if not _ak.sent_tail(data, real, queued, tdir):   # SentTail（R3 後半）：已送出單位的排隊答案 → 叫回接尾端浮出，不直接 failed
                return _ak.not_asked(uid, apply, chain)
            asked = _st.asked_map(data)
        text0 = _store.read_md(tdir)
        why = _store.hold(tdir, data) if apply else None
        if why:
            return {"result": "deferred", "uid": uid, "why": why, "apply": True, "note": "使用者正在編輯卷軸"}
        lines = (text0 or "").split("\n")
        heads = [(i, m.group("uid")) for i in range(len(lines)) for m in [_m.match_head(lines, i)] if m]
        hit = _ak.head_hits(lines, heads, data, real, amap)   # DispHead 後備（261123）
        lines, heads, hit = _ak.tail_hit(data, real, lines, tdir, amap, heads, hit)   # AskHide（i17 A16）：等答中的塊不在卷軸 → 接在卷軸尾端再答
        if not hit:
            return {"result": "missing", "uid": uid, "apply": bool(apply), "note": "卷軸已無此塊"}
        k = hit[0]
        end = _block_end(lines, heads, k)
        block = ["", "答：", ""] + text.strip().split("\n")
        res = {"result": "ok", "uid": uid, "apply": bool(apply), "pointer": sv.uid_pointer(heads[k][1]), "chain": chain}   # AnswerPointer
        if apply and text.strip() in "\n".join(lines[heads[k][0]:end]):   # 補寫重試：答案已在塊內 → 不重複
            res["already"] = True
            return res
        prev = [i for i in range(heads[k][0], end) if lines[i].strip() == "答：" and i <= end]
        if prev:   # AnswerOnce：新答案取代塊內舊答案，不疊加
            cut = prev[0]
            while cut > heads[k][0] + 1 and not lines[cut - 1].strip():
                cut -= 1
            lines = lines[:cut] + lines[end:]
            end = cut
            res["replaced"] = True
        if not apply:
            res["preview"] = "\n".join(block)
            return res
        new = lines[:end] + block + lines[end:]
        start = heads[k][0] + heads_span(lines, heads[k][0])
        end2 = end + len(block)
        ent = next((e for e in data.get("entries") or [] if e.get("uid") == real), None)
        trimmed = _qk.answered_trim(new[start:end2], ent, tdir)   # AnswerKeepsOriginal：原文保留、答案附塊尾
        new = new[:start] + trimmed + new[end2:]
        end2 = start + len(trimmed)
        asked[real] = _m.sha(_m.norm("\n".join(new[start:end2])))
        _st.set_asked(data, asked)
        _ak.after_answer(data, real, new[start:end2])   # AskDurable（AskHide：等答中答案接上＝浮出）：整塊（? 片段＋原文＋答：）存單位上，被藏再浮出照畫
        if not _store.write_md(tdir, "\n".join(new), data, base=text0):   # 先寫卷軸再寫 turn：衝突時什麼都沒動，WriteQueue 可乾淨重試
            return {"result": "conflict", "uid": uid, "why": "conflict", "apply": True, "note": "使用者剛存檔：未寫入"}
        _store.save(tdir, data)
        if not turn:   # AskLink：答案已在來源 plain／turn，不另寫回答 turn
            return res
        tw = sv.turn_write(acs_dir, role, "ai", "## 回答 %s\n\n%s\n" % (uid, text.strip()), ccs=ccs, apply=True, distinct=True, link_gate=False)
        src = data if tdir == acs_dir else _store.load(acs_dir)
        st = src.get("sync")
        if st is not None:   # 正本不再成新單位
            st["seen"] = sorted(set(st.get("seen") or []) | {tw["rel"], _m.rel_of(acs_dir, acs_dir / tw["rel"])})
            _store.save(acs_dir, src)
        res["turn"] = _m.rel_of(acs_dir, acs_dir / tw["rel"])
        return res

def answer_once_fix(tdir, data, text0):
    """AnswerOnce 回溯：AnswerOnce 只管新答案，
    修版前已疊在卷軸上的舊答案不會自己消失 → 等答塊內 ≥ 2 段「答：」且整塊仍是機器寫入的原樣（asked 基準 sha 相符＝你沒動過）
    → 只留最後一段答案；中間夾著你的追問（? 開頭行）不動。純計算 →（新全文 or None, [uid]）；asked 基準 sha 就地更新。"""
    lines = (text0 or "").split("\n")
    asked = _st.asked_map(data)
    if not asked or not lines:
        return None, []
    amap = _m.alias_map(data.get("entries") or [], tdir)
    ents = {e["uid"]: e for e in data.get("entries") or []}
    heads = [(i, m.group("uid")) for i in range(len(lines)) for m in [_m.match_head(lines, i)] if m]
    fixed = []
    for k in range(len(heads) - 1, -1, -1):   # 由後往前改，前面的行號不動
        h, u = heads[k]
        real = amap.get(u, u)
        if real not in asked:
            continue
        end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        while end > h + 1 and (not lines[end - 1].strip() or lines[end - 1].strip() == "---"):
            end -= 1
        start = h + heads_span(lines, h)
        if _m.sha(_m.norm("\n".join(lines[start:end]))) != asked[real]:
            continue   # 你動過（加了閱／追問）→ 不碰
        ent = ents.get(real)
        ans = [i for i in range(h, end) if lines[i].strip() == "答："]
        changed = False
        if len(ans) >= 2 and not any(l.lstrip().startswith(("?", "？")) for l in lines[ans[0]:ans[-1]]):
            cut = ans[0]
            while cut > h + 1 and not lines[cut - 1].strip():
                cut -= 1
            keep_from = ans[-1]
            while keep_from > cut and not lines[keep_from - 1].strip():
                keep_from -= 1
            lines = lines[:cut] + lines[keep_from:]
            end -= keep_from - cut
            changed = True
        if ans:   # AnswerKeepsOriginal：被舊版拿掉原文的已答塊依來源檔補回原文
            blk = _qk.answered_trim(lines[start:end], ent, tdir)
            if blk != lines[start:end]:
                lines = lines[:start] + blk + lines[end:]
                end = start + len(blk)
                changed = True
        if not changed:
            continue
        asked[real] = _m.sha(_m.norm(body := "\n".join(lines[start:end]).strip("\n")))
        ents.get(real, {})["ask_body"] = body   # AskDurable：修過的副本與 asked_sha 一起更新，重排才能照副本畫
        fixed.append(real)
    if not fixed:
        return None, []
    _st.set_asked(data, asked)
    return "\n".join(lines), sorted(fixed)


def ask_clear(acs_dir, uids, apply=False):
    """AskClear：已解釋過的提問塊整塊清掉——移出卷軸、離開等答清單、記入送出帳（下次彙整不載回）。不寫 writer turn。"""
    tdir = _m.target_dir(Path(acs_dir))
    with _store.scroll_lock(tdir, apply):
        data = _store.load(tdir)
        amap = _m.alias_map(data.get("entries") or [], tdir)
        want = {__import__("scroll_resolve").real_uid(u, data, tdir) for u in uids}   # ResolveUnitLaw
        drops = [e for e in data["entries"] if e["uid"] in want]
        res = {"result": "ok" if drops else "missing", "cleared": [e["uid"] for e in drops], "apply": bool(apply)}
        if not drops or not apply:
            return res
        why = _store.hold(tdir, data)
        if why:
            return dict(res, result="deferred", why=why, cleared=[])
        import scroll_hub
        text = _store.read_md(tdir)
        pr = _rf.prune_apply(tdir, data, text, {"drops": drops, "pending_decided": []}, apply=True)
        if pr["mode"] == "conflict":   # 使用者剛存檔：不存正本，整筆重試
            return dict(res, result="conflict", why="conflict", cleared=[])
        scroll_hub.record_sent(tdir, drops)
        _st.set_asked(data, {u: v for u, v in _st.asked_map(data).items() if u not in want})
        _store.save(tdir, data)
        return res


def heads_span(lines, i):
    m = _m.match_head(lines, i)
    return m.span if m else 1


# ---------------------------------------------------------------- pending／target／status

def pending(acs_dir, op, pid=None, text=None, src=None, apply=False):
    acs_dir = Path(acs_dir)
    with _store.scroll_lock(acs_dir, apply):
        data = _store.load(acs_dir)
        lst = data.get("pending_y") or []
        if op == "add":
            if not pid:
                raise RuntimeError("add 需 --id")
            if all(p["id"] != pid for p in lst):
                lst.append({"id": pid, "note": text or "", "src": src or "", "ts": _m.now_iso()})
        elif op == "resolve":
            lst = [p for p in lst if p["id"] != pid]
        data["pending_y"] = lst
        if apply and op != "list":
            _store.save(acs_dir, data)
        return {"result": "ok", "pending_y": lst, "apply": bool(apply)}


@_store._home.when_frozen(_store._home.same_target_only)
def set_target(acs_dir, center=None, clear=False, apply=False):
    """TakenBy（r02 §五；261115 TakeoverTruthLaw）：接管／撤管＝寫 hub cards 卡欄 Takeover（sv.takeover_cmd；卡不在該中心 hub → 拒絕），再同步 hub_managed 與 taken_by 快取。"""
    acs_dir = Path(acs_dir)
    writes, want = sv.takeover_cmd(acs_dir.name, center, clear, apply) if (center or clear) else ([], None)
    with _store.scroll_lock(acs_dir, apply):
        data = _store.load(acs_dir)   # load 以 hub cards 真相校正 taken_by 快取
        if not apply and (center or clear) and data.get("taken_by") != want:   # 乾跑：卡檔未寫 → 以預期值呈現
            data["taken_by"], data["taken_at"] = want, (_m.now_iso() if want else None)
        if apply:
            _store.save(acs_dir, data)
        return {"result": "ok", "taken_by": data["taken_by"], "taken_at": data.get("taken_at"), "cards": writes, "apply": bool(apply)}


def _queue_len(tdir):
    import scroll_queue
    return len(scroll_queue._load(tdir)["items"])


def status(acs_dir):
    acs_dir = Path(acs_dir)
    tdir = _m.target_dir(acs_dir)
    data = _store.load(tdir)
    text = _store.read_md(tdir)
    return {"scroll": _m.rel_of(tdir, _store.md_path(tdir)), "taken_by": data.get("taken_by"), "entries": len(data["entries"]),
            "unrendered": sum(1 for e in data["entries"] if not e.get("rendered")),
            "user_saved": _store.user_edited(tdir, data, text),
            "editing": _store.editing(tdir), "quiet": _store.user_busy(tdir, data), "write_queue": _queue_len(tdir), "pending_y": [p["id"] for p in data.get("pending_y") or []],
            "units": [e["uid"] for e in data["entries"]], "consumed_seq": data.get("consumed_seq") or 0,
            "paths": list(dict.fromkeys(e["path"] for e in data["entries"])), "states": _st.summary(data)}


def find(acs_dir, queries):
    """問進度先查卷軸（session-schemas.md §二十）：使用者問「X 好了嗎／怎麼沒看到」時，先查卷軸裡仍在（＝未送出、大概率還沒看）
    且內文命中關鍵字的單位 → 回對照清單「你說的 X＝{uid…}」，不重貼舊 plain；查無 → 照常回答。"""
    acs_dir = Path(acs_dir)
    tdir = _m.target_dir(acs_dir)
    data = _store.load(tdir)
    qs = [q for q in (queries or []) if q.strip()]
    hits = {q: [] for q in qs}
    for e in data["entries"]:
        try:
            body = _m.render_body(e, tdir)
        except Exception:  # noqa: BLE001 — 單位原檔缺失不擋查詢
            continue
        for q in qs:
            if q.lower() in body.lower():
                hits[q].append(e["uid"])
    def short(u):   # 同 ACS 省略前綴：{turn}/{item} → 「turn 375 Q4」
        parts = u.split("/")
        if parts[0] == acs_dir.name:
            parts = parts[1:]
        return ("turn " + " ".join(parts)) if parts else u
    lines = ["你說的 %s＝%s" % (q, "、".join(short(x) for x in u) if u else "（卷軸中沒有，照常回答）")
             for q, u in hits.items()]
    return {"scroll": _m.rel_of(tdir, _store.md_path(tdir)), "hits": hits, "reply": lines}


def snapshots(acs_dir, restore=None, apply=False):
    """WriteSnap 清單／還原：列最近 SNAP_KEEP 份機器寫盤前快照（新→舊）；--restore N --apply → 現檔先留一份快照，再把第 N 份寫回 SCROLL.md
    （還原後的內容當成你存的檔：下次彙整照 Preserve 保留你的字）。"""
    acs_dir = _m.target_dir(Path(acs_dir))
    d = acs_dir / _store.SNAP_DIR
    snaps = sorted(d.glob("SCROLL-*.md"), reverse=True) if d.is_dir() else []
    rows = [{"n": i + 1, "file": _m.rel_of(acs_dir, f), "bytes": f.stat().st_size} for i, f in enumerate(snaps)]
    res = {"result": "ok", "scroll": _m.rel_of(acs_dir, _store.md_path(acs_dir)), "snapshots": rows, "apply": bool(apply),
           "restore_cmd": "python3 %s scroll snapshots %s --restore 1 --apply"
                          % (Path(__file__).resolve().with_name("session_views.py"), acs_dir.name)}
    if restore is None:
        return res
    if not 1 <= restore <= len(snaps):
        return dict(res, result="no_match", note="沒有第 %d 份快照" % restore)
    res["restored"] = rows[restore - 1]["file"]
    if apply:
        _store.restore_md(acs_dir, snaps[restore - 1].read_text(encoding="utf-8"), res["restored"])
    return res
