#!/usr/bin/env python3
"""hub_expand_fast.py — LocalExpand：中心卷軸展開／點名補收只重算被點名的單位（自 hub_body 全量重排旁路，SizeLaw）。

背景（261115 個人中心）：`scroll expand {中心} {選擇器…} --apply` 與 `scroll unit {中心} show|top|expand` 原本一律走 hub() 全量重排
（四十幾張子卡、上千單位逐一重判可見性＋重渲染），一次 20–30 秒。點名只要「這幾塊出現在卷軸上」，其餘單位不必重判。

快路徑（run）：
  1. 前置（任一不成立 → 回 None，呼叫端退回全量重排）：卷軸有內容、現檔＝機器最後寫出的版本（你沒改過未送的字）。
     擴充編輯中／安靜期 → 回 deferred（同全量路徑，不硬寫）。
  2. 點名規格照全量路徑同一入口（hub_body._hub_specs：ExpandTTL、ReopenLaw 重新列回中心自己的 turn、已隱藏現身）；
     子卡單位只對「這次點名」跑 collect_manual（不跑整卷 collect／HubOnce／housekeep），正本已有者同步 hub 註記，沒有者新增（TombHash 照擋）。
  3. 被點名單位解除隱藏／省略（scroll_state.user_show，與 hub --add 同一個轉移）；
     位置＝全量版面（hub_layout._layout 於複本上跑）中它前一個「已在卷軸上的單位」之後；其餘單位相對順序不動。
  4. 組稿只畫被點名單位：其他已在卷軸上的單位沿用現文（compose keep），沒在卷軸上的單位不畫（不順便帶出背景新到的單位）；
     版首目錄依新狀態重算（只改標頭，不重渲染本文）。
  5. 單次寫盤（write_batch＋CompareBeforeWrite）；回傳與全量 expand 同格式（manual_report／line），另帶 fast＝{used, ms}。
補收（collect）：`scroll collect {中心} {acs} --turn 60 --turn 61-63` → 選擇器 {acs}/{turn}，走同一快路徑；不能快就回原因，不退回全量重排。
"""
import json
import time
from pathlib import Path

import scroll as sc
import scroll_state as _st
import hub_collect as _hc
import hub_layout as _hl
import hub_seen as _hs
import hub_body as _hb


def _hit(specs, sels, e):
    return (e.get("hub") or {}).get("manual") in sels or any(
        _hc._sel_hit(x, e) for x in specs)


def _on(e, reuse, named):
    """組稿範圍：沿用現文的、被點名的、已畫但現檔認不出（版首掛載單位等，照全量重畫）的；背景新到未畫的不帶出。"""
    return e["uid"] in reuse or e["uid"] in named or (e.get("rendered") and _st.visible(e)) or bool(e.get("hub_lead"))


def _place(cur_order, lay_order, named):
    """其餘單位照現序；被點名單位插到全量版面中它前一個非點名單位之後（沒有 → 最前）。"""
    rest = [e for e in cur_order if e["uid"] not in named]
    pos = {e["uid"]: i for i, e in enumerate(rest)}
    prev, slots = None, {}
    for u in lay_order:
        if u in named:
            slots.setdefault(prev, []).append(u)
        elif u in pos:
            prev = u
    by = {e["uid"]: e for e in cur_order}
    out = [by[u] for u in slots.get(None, []) if u in by]
    for e in rest:
        out.append(e)
        out += [by[u] for u in slots.get(e["uid"], []) if u in by]
    seen = {e["uid"] for e in out}
    return out + [e for e in cur_order if e["uid"] not in seen]


def _lay(order, lay_args, cap, text, name, card_rank, stats=None):
    """全量版面（只在複本上跑）：card_rank 有給 → 補上 _rank（卡序，同全量首輪排版）；None → 不補（同全量組稿迴圈重算目錄那一輪）。"""
    cp = []
    for e in order:
        x = dict(e)
        if x.get("hub") and card_rank is not None:
            x["_rank"] = (card_rank.get(x.get("acs"), 10 ** 6), (x["hub"].get("src_seq") or 0))
        cp.append(x)
    return _hl._layout(cp, *lay_args, cap=(cap, sc.nlines(text), name), stats=stats)


def run(center_arg, sel, apply=False, force=False):
    """→ 結果 dict（同 hub() expand 欄位＋fast）；不適用快路徑 → {"result": "fallback", "why": …}（呼叫端決定退回全量與否）。"""
    t0 = time.time()
    center_dir, name = _hc.resolve_center(center_arg)
    if any(x["lo"] is None for x in _hc.parse_sel(sel)):
        return {"result": "fallback", "why": "整卡點名（{acs}）交全量重排的預算分配"}
    if not force:
        why = _hb.cross_hub_guard(center_dir, name, sel)
        if why:
            return {"result": "拒絕", "hub": name, "center": center_dir.name, "why": why, "mode": "rejected", "apply": bool(apply)}
    with _hb.run_scope(), sc.write_batch(center_dir), sc.user_act():
        r = _run(center_dir, name, sel, apply, force)
    r.setdefault("fast", {})["ms"] = int((time.time() - t0) * 1000)
    return r


def _gate(center_dir, data, cur):
    """快路徑前置：→ (preface, units) 或不適用原因字串（無卷軸 → 全量重排）。
    EditTolerant（30–21:20）：舊版只要卷軸有你改過的字就退回
    全量重排（30–40 秒），你邊看邊改時重排算完前你又存檔 → 寫前比對作廢 → 重試又作廢，展開一直落不了地。現在你改過的字（版首與
    沒點名的塊）原文沿用不重畫，只有「點名的塊本身被你改過」才退回全量（那時要 Preserve 合併你的字）。"""
    if not (cur and cur.strip()):
        return "卷軸是空的"
    return sc.edited_units(center_dir, data, cur)


def _absorb(center_dir, name, data, meta, fresh, skipped):
    """只對這次點名收子卡單位：正本已有 → 同步 hub 註記；沒有 → 新增（TombHash 照擋）。→ 新增的 uid 集合。"""
    man = _hc.collect_manual(center_dir, name, fresh, meta.get("manual_done"), None,
                             su=_hs.SeenUids(center_dir, name), skipped=skipped, fresh={x["sel"] for x in fresh})
    by = {e["uid"]: e for e in data["entries"]}
    add = []
    for k, w in man:
        e = by.get(w["uid"])
        if e is None:
            add.append((k, w))
        elif e.get("hub"):
            e["hub"].update(card=w["hub"]["card"], repo=w["hub"]["repo"], zone=w["hub"]["zone"],
                            basis=w["hub"].get("basis"), manual=w["hub"].get("manual"), para_fold=w["hub"].get("para_fold"))
    new, _tomb = _st.drop_sent_by_hash(data, add, center_dir)
    for _k, e in new:
        data["seq"] = int(data.get("seq") or 0) + 1
        e["seq"], e["rendered"] = data["seq"], False
        data["entries"].append(e)
    return {e["uid"] for _k, e in new}


def _name(data, fresh, sels, zone):
    """被點名單位現身（user_show，同 hub --add）；TurnAtomic（budget T1）：同 turn 只被版面省略的其他 item 一併收；
    全部標 _zone＝zone（budget 收進的層：查詢中心＝T0 必留 0、其餘＝T1 你指定 2，版面 R1 置頂）。→ 現身的 uid 集合。"""
    named = set()
    for e in data["entries"]:
        if _hit(fresh, sels, e):
            if not _st.visible(e):
                _st.user_show(e)
            if _st.visible(e):
                named.add(e["uid"])
    tks, asked = {_hl._tk(e) for e in data["entries"] if e["uid"] in named}, set(_st.asked_map(data))
    for e in data["entries"]:
        if e["uid"] in named:
            e["_zone"] = zone
        elif _hl._tk(e) in tks and not _st.hide_tag(e) and e.get("group") != "待批" and e["uid"] not in asked:   # 等答／待批屬 T0，不隨點名移層
            if _st.visible(e) or (_st.omit_kind(e) in ("budget", "stale", "cap") and _st.unhide(e)):
                e["rendered"], e["_zone"] = False, zone
                named.add(e["uid"])
    return named


def _run(center_dir, name, sel, apply, force):
    with sc.scroll_lock(center_dir, apply):
        data = sc.load(center_dir)
        cur = sc.read_md(center_dir)
        g = _gate(center_dir, data, cur)
        if isinstance(g, str):
            return {"result": "fallback", "why": g}
        preface, units = g
        draft = bool(sc.last_written(center_dir, data)) and sc.sha(cur) != sc.last_written(center_dir, data)
        if apply and not force and not draft:   # DraftHold 同全量：你有改過未送的字＝安靜期不擋（字照原樣沿用），寫盤前一刻仍看編輯標記與寫前比對
            why = sc.hold(center_dir, data)
            if why:
                return {"result": "deferred", "mode": "deferred", "why": why, "hub": name, "center": center_dir.name,
                        "apply": True, "fast": {"used": True}}
        fresh, meta, reopened, skipped, specs = _hb._hub_specs(sel, None, center_dir, data, None, name)
        added = _absorb(center_dir, name, data, meta, fresh, skipped)
        sels = {x["sel"] for x in fresh}
        named = __import__("scroll_formgate").keep_named(data, _name(data, fresh, sels, 0), center_dir)   # 單一引擎：可見集合全在 must_keep（T0）；FormGate（261123）：點名也不現身總結／不合格塊
        if any(units[u][2] for u in named if u in units):
            return {"result": "fallback", "why": "點名的塊有你改過未送的字（交全量重排的 Preserve 合併）"}
        for u in _fate(center_dir, name, data, set(units) | named):   # StateTwin（i28 S10，A3 R7）：畫面外單位的狀態帳走 v2 同一判定
            units.pop(u, None)   # PinTwinOne（i144）：點名子卡原塊 → 現文上的中心轉寫同 key 版讓位（同全量）
        _sq = __import__("scroll_query"); _sq.mark_superseded(data, center_dir, named & _sq.named_uids(data, center_dir), clear=False)   # StaleMark：點名的舊輪塊首標「已被第 N 輪取代」
        cap = sc.hub_cap(center_dir) or sc.HUB_CAP_LINES
        text = _compose(center_dir, name, data, preface, units, named, cap)
        if sc.nlines(text) >= cap - __import__("hub_once").append_reserve(cap):
            return {"result": "fallback", "why": "展開後超過行數上限，交全量重排的預算分配"}
        res = {"result": "ok", "hub": name, "center": center_dir.name, "mode": "local", "why": None,
               "budget": {"cap": cap, "lines_before": sc.nlines(cur), "lines": sc.nlines(text), "cap_resort": False},
               "manual": {"specs": [x["sel"] for x in specs], "units": len(named)}, "units_total": len(data["entries"]),
               "reopened": reopened, "apply": bool(apply), "fast": {"used": True, "named": sorted(named), "added": sorted(added)}}
        rows = _hc.manual_report(fresh, data["entries"], cap, skipped)
        res["manual_report"] = rows
        res["line"] = _hc.manual_line(rows) + _hs._hint_line(_hs.gap_hint(center_dir, [r["kind"] for r in rows if r.get("kind")]))
        if not apply:
            return res
        if not sc.write_md(center_dir, text, data, base=cur):
            return dict(res, mode="deferred", why="conflict")
        meta.update(name=name, updated=sc.now_iso())
        data["hub"] = meta
        sc.save(center_dir, data)
        return res


def _fate(center_dir, name, data, keep):
    """StateTwin（i28 S10，A3 R7；test_hub_expand_fast::expand_hidden_unit_matches_full）：快路徑只重畫點名＋沿用現文，
    但畫面外單位的狀態帳（已過期／規則隱藏／已重複）須與全量重排一致 → 在複本上跑 scroll_visible.apply（v2 單一判定入口，不另判），
    只把「不在現文、未點名、未畫」單位的結果搬回；畫面上與點名的塊不動（版面仍是快路徑）。"""
    import copy
    import scroll_visible as sv
    twin = copy.deepcopy(data)
    try:
        sv.apply(twin, center_dir, name)
    except Exception:  # noqa: BLE001 — 判不出就維持舊帳，不擋快路徑
        return set()
    by = {x["uid"]: x for x in twin.get("entries") or []}
    yielded = set()   # PinTwinOne：中心轉寫版讓位給點名子卡原塊（畫面上的也搬，免同一則兩份）→ 回傳供組稿剔除
    for e in data.get("entries") or []:
        u = e["uid"]
        tw = u in by and str(by[u].get("vis_why") or "").startswith(sv.PIN_TWIN_WHY)
        if u not in by or (not tw and (u in keep or e.get("rendered"))):
            continue
        yielded |= {u} if tw else set()
        e.clear()
        e.update(by[u])
    return yielded


PRIO_MEMO = ".hub-prio.json"


def _memo(center_dir, name):
    """PrioMemo：目錄 Priority（card_rank.card_scores，冷啟 3 秒以上）與進度欄（progress_of，逐卡讀 TASKLIST）；
    全量重排（每次報到時機都會跑）現算並留快照（lay_args），快路徑沿用最近一次快照；沒有快照才現算一次。
    → (priority_of 同格式 (dict, 視窗天數), progress dict)。"""
    try:
        m = json.loads((Path(center_dir) / PRIO_MEMO).read_text(encoding="utf-8"))
        if m.get("hub") == name:
            return (m["prio"][0], m["prio"][1]), m["progress"]
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        pass
    return _remember(center_dir, name, _hl.priority_of(name, None), _hl.progress_of(name, None))


def _remember(center_dir, name, prio, prog):
    try:
        __import__("fsio")._atomic_write(str(Path(center_dir) / PRIO_MEMO), json.dumps(
            {"hub": name, "ts": time.time(), "prio": list(prio), "progress": prog}, ensure_ascii=False))
    except Exception:  # noqa: BLE001 — 快照寫不進去不擋重排／展開
        pass
    return prio, prog


def lay_args(data, center_dir, name, cards_file=None):
    """全量重排的 _layout 參數（hub_body._hub_resort 呼叫）：現算 Priority／進度並留 PrioMemo 快照（只正式卡片檔；--cards 測試檔不留）。"""
    prio, prog = _hl.priority_of(name, cards_file), _hl.progress_of(name, cards_file)
    if cards_file is None:
        _remember(center_dir, name, prio, prog)
    return (data, center_dir, _hl.card_of_acs(name, cards_file), prio, prog, _hl.energy_lines(name, cards_file, center_dir))


def _compose(center_dir, name, data, preface, units, named, cap):
    """位置（全量版面）→ 只畫點名＋沿用現文 → 版首目錄重算（兩輪：行數揭露以成品為準）。→ 成品文字。"""
    import scroll_rank as _rk
    prio, prog = _memo(center_dir, name)
    lay_args = (data, center_dir, _hl.card_of_acs(name, None), prio, prog, _hl.energy_lines(name, None, center_dir))
    card_rank = {}
    for c in _hc.taken_cards(name):
        for a in c["acs"]:
            card_rank.setdefault(a, c["rank"])
    cur_order = _rk.ranked(data["entries"])
    lay = _lay(cur_order, lay_args, cap, "", name, card_rank)
    order = _place(cur_order, [e["uid"] for e in lay], named)
    for e in order:
        data["seq"] = int(data.get("seq") or 0) + 1
        e["seq"] = data["seq"]
    _rk.commit(order)
    data["entries"] = order
    reuse = {u: (v[0], v[1]) for u, v in units.items() if u not in named}
    for e in order:
        if e["uid"] in named and e["uid"] not in reuse:
            e["rendered"] = False
    text = ""
    for _i in range(3):
        draw = [e for e in order if _on(e, reuse, named)]
        text = sc.compose(center_dir, draw, preface, reuse, protect=set(), limit=cap - __import__("hub_once").append_reserve(cap))
        lead = next((x.get("hub_lead") for x in _lay(order, lay_args, cap, text, name, None, stats={}) if x.get("hub_lead")), None)
        host = next((e for e in order if _on(e, reuse, named) and _st.visible(e)), None)
        if host is None or (host.get("hub_lead") == lead and not any(e.get("hub_lead") for e in order if e is not host)):
            break
        for e in order:
            if e is not host:
                e.pop("hub_lead", None)
        host["hub_lead"] = lead
    return text


FAST_RETRY = 3   # QuickRetry：快路徑寫入撞你剛存檔 → 重讀現檔重組再寫（快路徑約 1–2 秒，不像全量重排一算 30 秒必撞）


def expand(center_arg, sel, apply=False, force=False):
    """展開入口（scroll expand／scroll unit show|top|expand）：先走快路徑，不適用才退回全量重排（hub --add）。"""
    sel = with_latest(center_arg, sel)
    r = run(center_arg, sel, apply, force)
    for _i in range(FAST_RETRY):
        if not (apply and r.get("mode") == "deferred" and r.get("why") == "conflict"):
            break
        r = run(center_arg, sel, apply, force)
    if r.get("result") == "fallback":
        why = r["why"]
        r = __import__("scroll_hub").hub(center_arg, apply, force=force, add=sel)
        r["fast"] = {"used": False, "why": why}
        return r
    return __import__("hub_need_plain").attach(r, apply, sel)   # NeedPlainLaw：點名輪沒有 plain → 待補指標＋補鈴（同 hub()）


def with_latest(center_arg, sel):
    """LatestAlong：點名子卡的舊輪、同卡之後已有新一輪（延續輪不算）→ 選擇器補上最新那一輪，
    一併帶出；中心自己的輪次與已點到最新者不補。判不出 → 原樣。"""
    try:
        import scroll_query as _sq
        center_dir = Path(_hc.resolve_center(center_arg)[0])
        cname = center_dir.name
        out, have = list(sel or []), {}
        for x in _hc.parse_sel(sel or []):
            if x["acs"] == cname or x["hi"] is None:
                continue
            have[x["acs"]] = max(have.get(x["acs"], 0), x["hi"])
        for acs, hi in have.items():
            d = __import__("hub_autohide")._dir_of(acs, center_dir)
            k = _sq._latest_todo_ai(d) if d is not None else -1
            if k > hi:
                out.append("%s/%d" % (acs, k))
        return out
    except Exception:  # noqa: BLE001 — 補不上就照原點名
        return list(sel or [])


def collect(center_arg, acs, turns, apply=False, force=False):
    """補收（scroll collect {中心} {acs} --turn N[-M]…）：把指定卡的指定 turn 收成卷軸單位寫進帳本與卷軸，不觸發全卷重排；
    快路徑不適用 → 回 deferred＋原因與改用全量的指令（不自動全量）。"""
    sel = ["%s/%s" % (acs, t.strip()) for x in turns for t in str(x).split(",") if t.strip()]
    r = run(center_arg, sel, apply, force)
    if r.get("result") == "fallback" and apply:   # i18 F14：快路徑不適用（你有未送的字等）→ 直接全量重排收進來（Preserve 留你的字；有草稿時只進帳本）
        full = __import__("scroll_hub").hub(center_arg, apply=True, add=sel)
        return __import__("hub_need_plain").attach(dict(full, sel=sel, fast={"used": False, "why": r.get("why")}), apply, sel)
    if r.get("result") == "fallback":
        return dict(r, result="deferred", mode="deferred", sel=sel,
                    next="python3 session_views.py scroll expand %s %s --apply（全量重排）" % (center_arg, " ".join(sel)))
    return __import__("hub_need_plain").attach(dict(r, sel=sel), apply, sel)


def add_parser(sub, common):
    p = sub.add_parser("collect", parents=[common], help="LocalExpand 補收（261115）：指定卡的指定 turn 直接收成中心卷軸單位（帳本＋卷軸），不全卷重排")
    p.add_argument("acs", metavar="中心"); p.add_argument("card", metavar="acs", help="子卡（或中心自己）的 ACS id")
    p.add_argument("--turn", action="append", required=True, help="turn 號：60｜60-63｜60/Q1｜60,61（可重複）")
    p.add_argument("--force", action="store_true"); p.add_argument("--apply", action="store_true")
    return p
