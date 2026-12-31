#!/usr/bin/env python3
"""scroll_flush.py — 閱讀面寫出（I44 P4 自 scroll.py 逐字搬出）：LineCap 行數上限、GhostSweep、flush 接尾／重排、ReplyLand、Preserve（逐單位比對＋重畫）。
實際落地一律經 scroll_store.write_md。"""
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
import scroll_model as _m  # noqa: E402
import scroll_parse as _pa  # noqa: E402
import scroll_state as _st, scroll_lead as _sl  # noqa: E402  I45 狀態帳讀寫入口
import scroll_rank as _rk  # noqa: E402  I46 排序帳本（讀 rank）
import scroll_reply as _rp  # noqa: E402


# ---------------------------------------------------------------- LineCap（261105 I37：中心卷軸 ≤ 5000 行硬上限）

HUB_CAP_LINES = 5000        # 使用者 261105：中心卷軸不可以超過 5000 行（AI_CORE_HUB_MAX_LINES 只能調低）
HUB_CAP_MIN = 200
_CAP_CACHE = {}


def hub_cap(acs_dir):
    """中心卷軸（SESSION.md 有 hub 欄）→ 行數上限；一般 ACS → None（不設限）。"""
    p = Path(acs_dir) / "SESSION.md"
    try:
        key = (str(p), p.stat().st_mtime_ns)
    except OSError:
        return None
    if key not in _CAP_CACHE:
        try:
            _CAP_CACHE[key] = bool(sv.hub_name(sv.read_session_fm(Path(acs_dir))))
        except Exception:  # noqa: BLE001 — 判不出不設限（一般卷軸行為不變）
            _CAP_CACHE[key] = False
    if not _CAP_CACHE[key]:
        return None
    try:
        n = int(os.environ.get("AI_CORE_HUB_MAX_LINES") or HUB_CAP_LINES)
    except ValueError:
        n = HUB_CAP_LINES
    return max(HUB_CAP_MIN, min(HUB_CAP_LINES, n))


def nlines(text):
    """行數（同 wc -l：換行字元數）。"""
    return (text or "").count("\n")


def _cap_droppable(e, keep, lead_ok=False):
    """上限閘可省略的單位：你改過未送（keep）、待批、你點名（ShowWins pin:top／pin:show，i28 S8）的單位不省略；
    帶版首目錄的單位只在 lead_ok（其餘都省不動時）才省，版首改由 orphan_lead 獨立畫（LeadAlways）。"""
    return (e["uid"] not in keep and e.get("group") != "待批" and (lead_ok or not e.get("hub_lead"))
            and not __import__("scroll_visible").user_pick(e))


def _cap_pass(secs, protect, excess, tag, lead_ok):
    """上限閘一趟：從版尾省略可省略單位直到超出行數歸零（secs 原地改）→ 有無省略。"""
    hit = False
    for i in range(len(secs) - 1, -1, -1):
        e, t = secs[i]
        if excess <= 0:
            break
        if t is None or not _cap_droppable(e, protect, lead_ok):
            continue
        excess -= nlines(t) + 4   # 一節＝本身行數＋分隔（空行、---、空行）
        _st.hide(e, tag)
        e["rendered"], e["body_sha"] = False, None
        secs[i], hit = (e, None), True
    return hit


def tail_join(cur, sections):
    """AppendLaw：回傳接在 cur 之後的文字（cur 本身一字不動）。"""
    if not sections:
        return ""
    body = "\n\n---\n\n".join(x.rstrip("\n") for x in sections) + "\n"
    lead = "" if not cur or cur.endswith("\n") else "\n"
    if not (cur or "").strip():
        return lead + body
    return lead + "\n---\n\n" + body


def _snap(entries):
    return [(e, e.get("rendered"), e.get("body_sha")) for e in entries]


def _restore(snap):
    """寫盤被 CompareBeforeWrite 擋下 → 還原 compose 標的 rendered／body_sha（沒寫到磁碟的單位不得算已渲染，否則會被當已閱）。"""
    for e, r, b in snap:
        e["rendered"], e["body_sha"] = r, b


def _note_user_saved(acs_dir, data, cur):
    """寫盤前：現檔≠上次機器寫入 → 使用者存過檔，之前已渲染的節都算看過（seen_upto）。"""
    rendered = [e["seq"] for e in data["entries"] if e.get("rendered")]
    if rendered and _store.user_edited(acs_dir, data, cur):
        data["seen_upto"] = max(rendered)
        data["edited"] = True


def ghost_sweep(acs_dir, data, cur):
    """GhostSweep（261105 I38）：磁碟還留著已送單位的殘標頭（consume 寫盤被擋或延後）→ 依 parse 切節重寫：
    在的單位原文原位保留、殘標頭整塊拿掉、殘標頭下切點後才寫的字（GhostRescue）移到最上成總回覆（不丟、這次不送）。
    → None（沒有殘標頭，旗標撤掉）｜{"mode": swept|deferred, ...}"""
    rendered = [e for e in data["entries"] if e.get("rendered")]
    ghosts = []
    preface, secs, _ = _pa.parse(cur, rendered, ghosts, ledger_dir=acs_dir)
    if not ghosts:
        data.pop("md_conflict", None)
        return None
    keep = {e["uid"]: (hdr, body) for e, body, _how, hdr in secs}
    protect = {e["uid"] for e, body, _how, _h in secs if __import__("drive_link").edited(e, body, acs_dir)}
    entries = [e for e in _rk.ranked(data["entries"]) if e["uid"] in keep]   # 未渲染單位交給後續接尾；I46 版面序讀 rank
    snap = _snap(entries)
    if not _store.write_md(acs_dir, compose(acs_dir, entries, preface, keep, protect=protect), data, base=cur):
        _restore(snap)
        return {"mode": "deferred", "why": "conflict", "seqs": []}
    if protect or preface.strip():   # 你改過的單位與救回的字（總回覆）下一次 /session-reply 要讀到（同 rebuild：重寫後 machine_sha 換新，靠 edited 記著）
        data["edited"] = True
        data["seen_upto"] = max([int(data.get("seen_upto") or 0)] + [e["seq"] for e in entries])
    _store.write_log(acs_dir, "swept", "ghost_sweep", ids=[g for g, _b in ghosts])
    return {"mode": "swept", "ghost": [g for g, _b in ghosts]}


@_store._home.when_frozen(_store._home.no_flush, _store._home.no_flush)
def flush(acs_dir, data, force=False, hub_ok=False):
    """未渲染單位寫進 SCROLL.md（AppendLaw）。擴充編輯中 → 延後（交 buffer 接尾）；缺檔／清空且有已渲染單位 → 整份重產。
    使用者存過檔 → 先把改過的單位記進 Preserve 帳（接尾本身不動既有位元組）。
    → {"mode": deferred|appended|rebuilt|noop|frozen, "seqs": [...]}"""
    _restore_missing_sources(acs_dir, data)
    todo = _pending_entries(data)
    cur = _store.read_md(acs_dir)
    had_rendered = any(e.get("rendered") for e in data["entries"])
    why = None if force else _store.hold(acs_dir, data)
    cur = _heal_before_flush(acs_dir, data, cur, why)

    result = _request_arrival(acs_dir, cur, todo, force, hub_ok)
    if result is not None:
        return result
    result = _flush_freeze(acs_dir, data, cur, todo, why, force, hub_ok)
    if result is not None:
        return result
    cur, todo, result = _sweep_before_flush(acs_dir, data, cur, todo, why)
    if result is not None:
        return result

    # write_md／write_log 以呼叫端函式名填寫帳本的 op，直接由 flush 呼叫。
    rebuild = had_rendered and not (cur or "").strip()   # 壞掉（缺檔／清空）→ 依正本重產，不吞已渲染單位
    if not rebuild and not todo:
        return {"mode": "noop", "seqs": []}
    # 使用者剛清空存檔（安靜期內）→ 不搶寫，下一次再判
    # 擴充編輯中／QuietGuard 安靜期 → 延後（單位維持未渲染，下一次 sync／session-reply 接尾）
    if why:
        _store.write_log(acs_dir, "deferred", why=why, seqs=[e["seq"] for e in todo])
        return {"mode": "deferred", "why": why, "seqs": [e["seq"] for e in todo]}
    if rebuild:
        snap = _snap(data["entries"])
        if not _store.write_md(acs_dir, _m.full_text(_rk.ranked(data["entries"]), acs_dir), data, base=cur):   # I46：整份重產照 rank
            _restore(snap)
            return {"mode": "deferred", "why": "conflict", "seqs": [e["seq"] for e in todo]}
        data["seen_upto"], data["edited"] = 0, False
        return {"mode": "rebuilt", "seqs": [e["seq"] for e in data["entries"]]}
    if _hub_layout_applies(acs_dir, cur, force, hub_ok):
        if _store.user_edited(acs_dir, data, cur) and _store.user_frozen(acs_dir, data, cur):
            return {"mode": "frozen", "why": "user_edited", "seqs": [e["seq"] for e in todo]}   # UserFreeze：不排隊空轉，送出時一次重排
        _cap_resort(acs_dir, "hub_layout")
        _store.write_log(acs_dir, "deferred", why="hub_layout", seqs=[e["seq"] for e in todo])
        return {"mode": "deferred", "why": "hub_layout", "seqs": [e["seq"] for e in todo]}

    secs, capped = _prepare_append(acs_dir, data, cur, todo)
    if not todo:
        return {"mode": "noop", "seqs": [], "capped": bool(capped)}
    new = _append_text(cur, secs)
    if not _store.write_md(acs_dir, new, data, base=cur):
        return {"mode": "deferred", "why": "conflict", "seqs": [e["seq"] for e in todo]}
    for e in todo:
        e["rendered"] = True
    return {"mode": "appended", "seqs": [e["seq"] for e in todo]}


def _restore_missing_sources(acs_dir, data):
    for e in data["entries"]:   # MissingOut：來源檔找回來了（例：卡搬回作用中）→ 解除，照常接尾
        if _st.omit_kind(e) == "missing" and not _m.src_missing(e, acs_dir):
            _st.unhide(e)


def _pending_entries(data):
    return [e for e in data["entries"] if _st.to_draw(e)]   # DeletedOut／LineCap（I45：待畫＝可見且未上卷軸）


def _heal_before_flush(acs_dir, data, cur, why):
    if why != "editing" and (cur or "").strip() and _rp.ghost_heal(acs_dir, data):   # GhostHeal：已送殘塊先剪（不受凍結限制）
        return _store.read_md(acs_dir)
    return cur


def _request_arrival(acs_dir, cur, todo, force, hub_ok):
    if not force and not hub_ok and todo and (cur or "").strip() and hub_cap(acs_dir) is not None \
            and not _store.moment_of(acs_dir):
        # WriteMoment（261111，取代 ReplyLand 直插）：新單位到中心＝回報到達 → 請求一次 report 時機（連發合併），
        # 由中心彙整走完全部規則後一次重排落地；這裡不寫 SCROLL.md
        import scroll_moment
        how = scroll_moment.request(acs_dir, "arrive", [e["uid"] for e in todo])
        return {"mode": "moment", "why": how, "seqs": [e["seq"] for e in todo]}
    return None


def _flush_freeze(acs_dir, data, cur, todo, why, force, hub_ok):
    if not force and not hub_ok and (cur or "").strip() and _store.reply_only(acs_dir):   # ReplyOnly：新單位留正本，送出時一次重排（不排 hub-refresh 空轉）
        _store.REPLY_ONLY_HIT[0] = True
        return {"mode": "frozen", "why": "reply_only", "seqs": [e["seq"] for e in todo], "landed": []}
    if not why and not force and (cur or "").strip() and _store.user_frozen(acs_dir, data, cur):   # UserFreeze：你最近存過／送過 → 背景不寫盤
        return {"mode": "frozen", "why": "user_edited", "seqs": [e["seq"] for e in todo]}
    return None


def _sweep_before_flush(acs_dir, data, cur, todo, why):
    if not why and data.get("md_conflict") and (cur or "").strip():   # GhostSweep：上次寫盤被擋（送出後殘標頭還在）→ 停手了，先重寫掉
        sw = ghost_sweep(acs_dir, data, cur)
        if sw:
            if sw["mode"] != "swept":
                return cur, todo, sw
            cur = _store.read_md(acs_dir)
            todo = _pending_entries(data)
            if not todo:
                return cur, todo, dict(sw, seqs=[])
    return cur, todo, None


def _hub_layout_applies(acs_dir, cur, force, hub_ok):
    # OneWriter：中心卷軸版面只歸中心彙整（_hub）一個寫入者——
    # 舊做法 sync 先把新單位接尾（寫一次）、緊接的 hub-refresh 再整份重排把它搬到該卡位置（又寫一次），兩個版面來回擺盪。
    # 改成：新單位留在正本，排一次 hub-refresh，由彙整一次寫到正確位置（使用者改過卷軸時彙整本身走接尾，照樣只寫一次）
    return hub_cap(acs_dir) is not None and not hub_ok and not force and (cur or "").strip()   # 卷軸還沒成形（缺檔／空）照舊直接寫


def _prepare_append(acs_dir, data, cur, todo):
    _note_user_saved(acs_dir, data, cur)
    if cur and _store.user_edited(acs_dir, data, cur):
        log_edits(acs_dir, data, cur)
    cap = hub_cap(acs_dir)
    if cap is not None:   # DispatchOnly（261106 交辦 234）：中心只寫「已派出」、無你要動作的輪次，sync／--flush 接尾也不畫（只藏不刪）
        _filter_hub_entries(acs_dir, todo)
    _hide_missing_sources(acs_dir, todo)
    secs, capped = _render_append_sections(acs_dir, cur, todo, cap)
    if capped:   # AppendFull：接尾額度用完 → 立刻排一次中心重排
        _cap_resort(acs_dir)   # （CapResort：擠掉最舊的省略候選、新到的必經各卡最新／中心近 24h 層，重新留 300 行）
    return secs, capped


def _filter_hub_entries(acs_dir, todo):
    import scroll_hub
    for e in list(todo):
        if tag := __import__("scroll_formgate").admit_tag(e, acs_dir):   # ChatOut／RelayMarkOut（交辦 350）＋FormGate（261123：總結／無結果／不合七類格式，子卡副本同判）不上中心卷軸
            _st.hide(e, tag)
            todo.remove(e)
        elif not e.get("hub") and scroll_hub.dispatch_only(e, acs_dir):
            _st.hide(e, "純派工")
            todo.remove(e)
        elif e.get("group") == "待批":   # TocPending（261108）：待批整合進版首目錄「待裁／待批（未顯示）」欄，不另畫成卷軸塊
            _st.hide(e, "toc")
            todo.remove(e)


def _hide_missing_sources(acs_dir, todo):
    gone_src = [e for e in todo if _m.src_missing(e, acs_dir)]
    for e in gone_src:   # MissingOut：來源檔找不到 → 不接尾、不畫佔位塊，記帳
        _st.hide(e, "missing")
        todo.remove(e)
    if gone_src:
        _store.write_log(acs_dir, "missing", "flush", ids=[e["uid"] for e in gone_src])


def _render_append_sections(acs_dir, cur, todo, cap):
    secs, capped = [], []
    for e in list(todo):
        txt, bs = _m.section(e, acs_dir)
        if cap is not None and nlines((cur or "") + tail_join(cur or "", secs + [txt])) > cap:
            _st.hide(e, "cap")   # LineCap：接尾會超過上限 → 不接（下次中心彙整依行數預算重排，省略數揭露在目錄）
            todo.remove(e)
            capped.append(e)
            continue
        e["body_sha"] = bs
        secs.append(txt)
    return secs, capped


def _append_text(cur, secs):
    cur = cur or ""
    new = cur + tail_join(cur, secs)
    if not new.startswith(cur):   # 機械驗證：既有位元組零改動
        raise RuntimeError("AppendLaw 自驗失敗：新內容不以現檔為前綴")
    return new


def _cap_resort(acs_dir, why="append_full"):
    """接尾被上限擋下（或中心卷軸新單位交彙整排版）→ 排隊一次 hub-refresh（背景補寫程序執行；fail-silent，下次收工彙整亦會 CapResort）。"""
    try:
        import scroll_queue
        scroll_queue.enqueue(Path(acs_dir), Path(acs_dir).name, "hub-refresh", {}, why)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- Preserve（逐單位比對＋SCROLL-edits.ndjson）


def edited_units(acs_dir, data, text):
    """→ (preface, {uid: (標頭行原文, 本文, edited)})：只看已渲染單位；edited＝本文≠body_sha（含只標閱、清空本文）。"""
    if not (text or "").strip():
        return "", {}
    rendered = __import__("scroll_drawn").drawn(data["entries"], text, acs_dir)   # DrawnTruth：現檔畫著的塊以現檔為準（rendered 旗標只是快取）
    preface, secs, _ = _pa.parse(text, rendered, ledger_dir=acs_dir)
    out = {}
    for e, body, _how, hdr in secs:
        out[e["uid"]] = (hdr, body, __import__("drive_link").edited(e, body, acs_dir)
                         and not __import__("scroll_echo").machine_echo(e, body, acs_dir, False, data["entries"]))   # MachineEcho：body_sha 舊了（部分套用）但現檔＝機器現稿 → 不是你的字
    return preface, out


def log_edits(acs_dir, data, text, units=None):
    """Preserve 帳：改過的單位（含總回覆）各記一筆 edit；同 id 內容未變不重記。→ 新記筆數"""
    preface, units = edited_units(acs_dir, data, text) if units is None else units
    last = _store._edits_logged(acs_dir)
    by_uid = {e["uid"]: e for e in data["entries"]}
    rows = []
    if preface.strip():
        pid = "%s/_preface" % data.get("acs")
        if last.get(pid) != _m.sha(_m.norm(preface)):
            rows.append({"id": pid, "event": "edit", "machine_sha": None, "user_text": preface})
    for uid, (_hdr, body, ed) in units.items():
        if ed and last.get(uid) != _m.sha(_m.norm(body)):   # ClearTrace：清空本文也記一筆 cleared，事後查得到誰把它載回
            rows.append({"id": uid, "event": "edit" if _m.norm(body) else "cleared", "machine_sha": by_uid[uid].get("body_sha"),
                         "user_text": body})
    return _store.ledger_append(acs_dir, rows)


def _join(parts, secs):
    body = "\n\n---\n\n".join(secs)
    if parts and body:
        return parts[0] + "\n\n" + body + "\n"
    return ((parts[0] if parts else body) + "\n") if (parts or body) else ""


def compose(acs_dir, entries, preface, keep, protect=None, limit=None):
    """閱讀面重寫：keep＝{uid: (標頭行, 本文)} 原文原位保留；其餘依正本渲染（標記 rendered、更新 body_sha）。
    LineCap（261105 I37）：omit 單位不畫（連標頭）；中心卷軸成品仍超過上限 → 從尾端（版面最低優先）逐一省略可省略單位直到 ≤ 上限
    （機械閘：不論哪條路徑重寫中心卷軸都不會超過；你改過未送的字、總回覆、待批、目錄不省略）。"""
    parts = [preface.strip("\n")] if (preface or "").strip() else []
    keep, protect = __import__("scroll_ask").durable(entries, keep, protect, acs_dir)   # protect＝真正你改過的字；AskDurable：等答塊不在現檔照存的副本畫
    secs, missing = [], []
    live = {e["uid"] for e in entries if _st.visible(e) and e.get("group") != "待批"}
    for e in entries:
        if _st.is_deleted(e) and e["uid"] not in keep:   # DeletedOut：你砍掉的單位不畫回
            continue
        if e["uid"] not in keep and e.get("item") == "S" and e.get("group") != "待批" and _m.hollow_s(_m._render_unit(e, acs_dir)):
            e["rendered"], e["body_sha"] = False, None   # HollowS：既有空殼 S（只剩標題／進度行）不畫
            continue
        if e["uid"] not in keep and _m.pending_shadowed(e, acs_dir, live):   # PendingAsPlain：來源決策項已在卷軸 → 只畫那一塊
            e["rendered"], e["body_sha"] = False, None
            continue
        if _st.omit_kind(e) and e["uid"] not in protect:   # LineCap：預算外不畫，也不算已渲染（不會被當成你刪掉＝已閱）
            e["rendered"], e["body_sha"] = False, None
            continue
        if e["uid"] not in keep and _m.src_missing(e, acs_dir):   # MissingOut：來源檔找不到 → 不畫佔位塊
            _st.hide(e, "missing")
            e["rendered"], e["body_sha"] = False, None
            missing.append(e["uid"])
            continue
        if e["uid"] in keep:   # 你改過的本文原位保留；標頭一律依正本重產（TwoLineHead：舊式標頭隨重寫改成兩行）
            _hdr, body = keep[e["uid"]]
            e["rendered"] = True   # DrawnTruth：照畫＝已渲染（否則下次改動偵測看不到這塊、你的字被當殘標頭或依正本蓋回）
            secs.append((e, (_m.lead_text(e) + _m.header_line(e, acs_dir) + "\n\n" + body.strip("\n")).rstrip("\n")))
        else:
            txt, bs = _m.section(e, acs_dir)
            e.setdefault("drawn_at", int(__import__("time").time()))   # i18 F6：首次畫上卷軸的時間（一小時保留由此起算）
            e["body_sha"], e["rendered"] = bs, True
            secs.append((e, txt.rstrip("\n")))
    out = _join(parts + _sl.orphan_lead(entries, secs), [t for _e, t in secs])   # LeadAlways（261112）：版首掛的單位沒畫 → 版首獨立畫
    cap = real = hub_cap(acs_dir)
    if cap is not None and limit:   # AppendReserve 實保留（261106 r16）：重排成品以「上限 − 接尾保留額」為閘，估算偏低也不吃掉保留額
        cap = min(cap, limit)        # （保留額內擠出的標 budget，不標 cap——cap 會讓下次接尾誤判已超限而重排）
    while cap is not None and nlines(out) > cap:
        tag = "cap" if nlines(out) > real else "budget"
        hit = _cap_pass(secs, protect, nlines(out) - cap, tag, False) or _cap_pass(secs, protect, nlines(out) - cap, tag, True)   # 省不動才省掛版首的那塊（i28 S8）
        live_secs = [(e_, t) for e_, t in secs if t is not None]
        out = _join(parts + _sl.orphan_lead(entries, live_secs), [t for _e, t in live_secs])
        if not hit:   # 只剩你的字／待批／目錄＝無可省略（上限讓位給你的手寫，不刪你的字）
            break
    return out
