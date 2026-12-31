#!/usr/bin/env python3
"""scroll_ledger.py — 中心卷軸帳本維護入口（LedgerOpLaw）。

事故：work 中心討論端想撤卷軸塊，用 `scroll hub --drop` 回 ok 卻沒生效（--drop 只撤「你指定」展開，從來不藏塊），
又憑 grep 卷軸檔誤報「已退掉」。本檔給中心兩端一個明確入口：先查帳本 → 改狀態 → 重排 → 回讀帳本＋卷軸驗證，回報逐單位證據。

  session_views.py scroll unit {中心} list [sel…] [--state S…]   查單位狀態（唯讀）：uid／狀態／原因／是否真的畫在卷軸（行號）／排序
  session_views.py scroll unit {中心} hide   sel… --apply        你隱藏（hidden_user；重排不回來，展開或 show 才現身）
  session_views.py scroll unit {中心} show   sel… --apply        解除隱藏／稍後再看並置頂一小時（＝展開；仍守 5000 行上限）
  session_views.py scroll unit {中心} snooze sel… --until 字 --apply   稍後再看（字同「@」寫法：下午／3h／半小時後；空＝等該卡新 turn）
  session_views.py scroll unit {中心} top    sel… --apply        排隊置頂（＝展開，1 小時後回一般排序）
  session_views.py scroll unit {中心} untop  sel… --apply        撤銷置頂（取消展開）
  session_views.py scroll unit {中心} set    sel… --state S [--why W] [--reopen] --apply   直接轉移（照轉移表；sent／hidden_user／snoozed → pending 須 --reopen）

  session_views.py scroll unit {中心} expand sel… --apply        ＝show（展開）
  session_views.py scroll unit {中心} seen   sel… --q 原話 [--expect 塊數] --apply   使用者明說已閱 → 離開卷軸（scroll_ledger_ops）
  session_views.py scroll unit {中心} adopt  sel… --q 原話 --apply   使用者授權照建議做 → 只記授權，塊留著
  session_views.py scroll unit {中心} ask    sel… [--q 原話] --apply   提問（? 塊；SelAsk）
  session_views.py scroll unit {中心} apply  --apply             一鍵套用：重排＋回讀＋逐單位回報（404 Q1）
  session_views.py scroll unit {中心} rules                      卷軸開關現值＋帳本來源（406，ScrollSwitchLedger）
  session_views.py scroll unit {中心} purge  [sel…] [--ledger-seen] --apply   刪看過的：移出正本只留去重鍵（SeenPurge，scroll_purge；261113 i14）
  session_views.py scroll unit {中心} restore-unseen [sel…] --from 名單 [--apply]   推導過期墓碑放回帳本未看（RestoreUnseen，scroll_restore；
                                                                 規則隱藏可復原、不記成你點名；D／T 之後一般重排優先畫）
  list --history：附逐單位事件歷史（UnitEventLog，SCROLL-events.ndjson；appeared／last_seen 由事件推導）。
入口 skill＝/session-scroll-update。
選擇器＝`{acs}`｜`{acs}/{turn}`｜`{acs}/{turn}/{item}`｜`{acs}/{A}-{B}`（同 hub --add）；`/`、`|` 兩種分隔、兩旁空格皆可（LooseSel）。
回報（機器可驗）：result∈{ok, partial, missing, rejected, deferred, dry-run}；units[]＝{uid, before, after, expect, ok, on_scroll, line, why}；
ok 只在「帳本 state 符合預期 ∧ 卷軸上實際有無與預期一致」時為真；任一不符 → result≠ok、exit 2。選擇器一個都沒點到 → missing（不再回 ok）。
"""
import json
import re

import scroll as sc
import scroll_events as _ev
import scroll_state as _st
import scroll_snooze as _sn
import session_views as sv, scroll_sel as _ssel  # noqa: E401

OPS = ("list", "hide", "show", "expand", "snooze", "top", "untop", "set", "ack", "adopt", "seen", "ask", "apply", "rules", "purge", "states", "restore-unseen")
EXTRA = ("ack", "adopt", "seen", "ask", "apply", "rules", "states")   # 新入口（scroll_ledger_ops）：採用、已閱、提問（ack 只回改用說明）、一鍵套用、work 開關帳


def _norm_sel(tokens):
    """選擇器正規化（LooseSel 261112）：`/`、`|` 兩種分隔、兩旁有無空格都收 → `{acs}/{turn}/{item}`（與 hub --add、consume 同一份 _sel_tokens）。"""
    return sc._sel_tokens(tokens)


def _hc():
    import hub_collect
    return hub_collect


def _match(data, specs, center_dir=None):
    """ResolveUnitLaw：→ (hits, miss, suggest)，唯一入口 scroll_model.resolve_unit（同標頭多塊取畫著的；查無附「你是否指」）。"""
    return __import__("scroll_resolve").resolve_unit(None, data, center_dir, specs=specs)


def _md_lines(center_dir):
    """卷軸上實際畫出的單位標頭 → {指標頭: 行號}（不信 rendered 欄，直接看檔）。"""
    out = {}
    for i, l in enumerate((sc.read_md(center_dir) or "").splitlines(), 1):
        m = re.match(r"\s*\[([^\]]+)\]\(", l)
        if m:
            out.setdefault(_ssel.unfrom(m.group(1)).strip(), i)   # SrcFromLabel：標頭可帶「（來自 …）」
    return out


def _line_of(e, heads):
    """i18 F7（置頂 089 回 rejected 實際已落地）：標頭可能畫顯示值（OneIdLaw 中心編號／SrcDisp 原始卡）→ 一併比對。"""
    for u in (__import__("scroll_model").disp_uid(e), e.get("src_disp"), e.get("alias"), e["uid"]):
        if not u:
            continue
        p = sv.uid_pointer(u)
        if p in heads:
            return heads[p]
    return None


def line_owners(ents, heads):
    """標頭行 → 擁有它的單位 uid：多個單位對到同一行（alias／顯示值相同）時，歸可見且已畫的那個（都不是就歸第一個）。"""
    out, rank = {}, {}
    for e in ents:
        ln = _line_of(e, heads)
        if ln is None:
            continue
        r = 2 if _st.visible(e) and e.get("rendered") else (1 if _st.visible(e) else 0)
        if ln not in out or r > rank[ln]:
            out[ln], rank[ln] = e["uid"], r
    return out


def _row(e, heads, center_dir=None, view=None, owner=None):
    s = _st.state_of(e)
    ln = _line_of(e, heads)
    if ln is not None and owner is not None and owner.get(ln, e["uid"]) != e["uid"]:
        ln = None   # SharedHead：這行屬於畫著的另一個單位
    n = _ev.appeared(center_dir, e, view) if center_dir is not None else 0   # UnitEventLog：出現次數＝landed 事件推導（非計數欄）
    return {"uid": e["uid"], "appeared": n, "last_seen": _ev.last_seen(center_dir, e, view) if center_dir is not None else None, "state": s, "label": _st.label_of(e), "why": e.get("state_why"),
            "on_scroll": ln is not None, "line": ln, "rank": e.get("rank"), "manual": e.get("manual"),
            "until": (e.get("snooze") or {}).get("until") if s == "snoozed" else None}


def list_units(center_dir, sel=None, states=None, history=False):
    data = sc.load(center_dir)
    heads = _md_lines(center_dir)
    if sel:
        ents, miss, sugg = _match(data, _hc().parse_sel(_norm_sel(sel)), center_dir)
    else:
        ents, miss = list(data.get("entries") or []), []
    view = _ev.view(center_dir)
    owner = line_owners(data.get("entries") or [], heads)
    rows = [_row(e, heads, center_dir, view, owner) for e in ents if not states or _st.state_of(e) in states]
    if history:   # UnitEventLog：逐單位事件歷史（轉移／落地／送出／展開，含時間、原因、觸發操作）
        for r in rows:
            r["history"] = _ev.history(center_dir, [x for x in (r["uid"], next((e.get("alias") for e in ents if e["uid"] == r["uid"]), None)) if x])
    rows.sort(key=lambda r: (r["rank"] if isinstance(r["rank"], int) else 10 ** 9, r["uid"]))
    return {"result": "missing" if sel and not ents else "ok", "center": center_dir.name, "n": len(rows),
            "summary": {k: v["n"] for k, v in _st.summary(data).items() if v["n"]}, "unmatched": miss, "suggest": sugg if sel else [], "units": rows}


def _expect(op, state):
    if op == "hide":
        return "hidden_user", False
    if op == "snooze":
        return "snoozed", False
    if op in ("show", "top", "expand"):
        return "visible", True
    if op == "set":
        return state, (True if state in _st.VIS else False)
    return None, None


_NOW = {}


def _mutate(center_dir, data, ents, op, state=None, why=None, reopen=False, until=None):
    """改帳本（由 scroll_store.mutate 持鎖、一次存檔）→ [(uid, before, ok, reason)]。被轉移表擋 → reason。"""
    out = []
    by = {e["uid"]: e for e in data.get("entries") or []}
    for t in ents:
        e = by.get(t["uid"])
        if e is None:
            out.append((t["uid"], None, False, "帳本已無此單位（他窗剛送出／移出）"))
            continue
        before = _st.state_of(e)
        del _st._REJ[:]
        if before == "deleted" and not e.get(_st.DELETED_BY):   # DeleteOrigin：舊帳的 deleted 沒記來源 → 依落地帳補判（從沒上過你畫面＝inferred，可叫回）
            e[_st.DELETED_BY] = _st.delete_origin(e, center_dir)
        if op == "hide":   # ShowHideOneWay（261112）：與卷軸「已隱藏」手勢同一個 scroll_state 入口
            ok = _st.user_hide(e)
        elif op == "snooze":   # 與卷軸「@」同一個入口
            ok = _st.snooze(e, _sn.spec_for(e, _sn.parse(until or ""), center_dir))
        elif op in ("show", "top", "expand"):   # 與 hub --add 展開同一個入口
            ok = True if _st.visible(e) else _st.user_show(e)
            e["rendered"] = False   # ShowRedraw：帳本說可見、卷軸上卻沒有（沒落地）→ 重畫，不被當成你整塊刪掉
            if ok and op == "top":
                e["pin_top"] = _NOW.setdefault(id(ents), __import__("time").time())   # 置頂最前（i17 P6）：同一次 top 同一時間戳（區內照原序）
        elif op == "set":
            ok = _st.set_state(e, state, why, "reopen" if (reopen or (state in _st.VIS and e.get(_st.HOLD_KEY))) else None)   # 你明說 set 可見＝你的動作（解 HoldHide）
            if ok and state not in _st.VIS:
                e["rendered"] = False
            if ok and state == "hidden_rule":
                e[_st.HOLD_KEY] = int(__import__("time").time())   # HoldHide：重排的規則層不得翻回 shown
        else:
            ok = True
        rej = _st._REJ[-1]["why"] if (not ok and _st._REJ) else None
        out.append((e["uid"], before, ok, rej))
    if op in ("hide", "snooze"):
        _unpin(data, [by[u] for u, _b, ok, _r in out if ok and u in by])
    return out


def _unpin(data, ents):
    """藏／稍後再看＝不要現在看：撤掉點到這些單位的你指定展開（否則重排時 ReopenLaw 立刻把它叫回來）。"""
    meta = data.get("hub") or {}
    specs = meta.get("manual") or []
    keep = [x for x in specs if not any(_hc()._sel_hit(x, e) for e in ents)]
    if len(keep) != len(specs):
        meta["manual"] = keep


def _redraw(center_dir, op, sel):
    import scroll_hub
    with sc.user_act(), __import__("scroll_store").ledger_first():   # UserLedgerFirst（i18 F1）：帳本指令不受 QuietGuard 延後
        if op in ("show", "expand", "recall"):   # recall＝RecallSent：展開快路徑依原檔叫回已送出單位（全量重排的 HubOnce 會把看過的再收掉）   # LocalExpand（261115）：只重算點名單位
            return __import__("hub_expand_fast").expand(center_dir.name, sel, apply=True)
        if op == "untop":
            return scroll_hub.hub(center_dir.name, apply=True, drop=sel)
        return scroll_hub.hub(center_dir.name, apply=True, resort=True)


def _untop(center_dir, sels, data0, apply):
    """撤銷置頂（取消你指定展開）：只撤真的在展開清單裡的；一個都沒點到 → missing。"""
    got = {x["sel"] for x in (data0.get("hub") or {}).get("manual") or []}
    hit = [x for x in sels if x in got]
    res = {"result": "dry-run", "center": center_dir.name, "op": "untop", "untop": hit,
           "unmatched": [x for x in sels if x not in got], "manual_now": sorted(got)}
    if not hit:
        return dict(res, result="missing", why="這些選擇器不在置頂（你指定）清單；要藏塊請用 hide")
    if not apply:
        return res
    sp_hit = _hc().parse_sel(hit)
    __import__("scroll_store").mutate(center_dir, lambda d: [e.pop("pin_top", None) for e in d.get("entries") or []
                                                             if any(_hc()._sel_hit(x, e) for x in sp_hit)])
    r = _redraw(center_dir, "untop", hit)
    left = {x["sel"] for x in (sc.load(center_dir).get("hub") or {}).get("manual") or []}
    still = [x for x in hit if x in left]
    ok = "ok" if not still and not res["unmatched"] else "partial"
    return dict(res, result="deferred" if r.get("mode") == "deferred" else ok, still_manual=still, redraw=r.get("mode"))


def _verify(center_dir, muts, exp_state, exp_on):
    """回讀帳本＋卷軸：帳本 state 符合預期 ∧ 卷軸上實際有無與預期一致 → ok。"""
    by1 = {e["uid"]: e for e in sc.load(center_dir).get("entries") or []}
    heads = _md_lines(center_dir)
    units = []
    for uid, before, okm, rej in muts:
        e = by1.get(uid)
        after = _st.state_of(e) if e else None
        ln = _line_of(e, heads) if e else None
        st_ok = (after in _st.VIS) if exp_state == "visible" else after == exp_state
        vis_ok = (ln is not None) == bool(exp_on)
        reason = rej
        if okm and not st_ok:
            reason = "重排後狀態變成 %s（%s）" % (after, (e or {}).get("state_why"))
        elif okm and not vis_ok:
            reason = sc_why(center_dir, uid) if exp_on else "帳本已改但卷軸仍畫著（第 %s 行）" % ln
        good = bool(okm and st_ok and vis_ok)
        units.append({"uid": uid, "before": before, "after": after, "expect": exp_state, "ok": good,
                      "on_scroll": ln is not None, "line": ln, "why": None if good else reason})
    return units


def run(center_arg, op, sel=None, apply=False, states=None, state=None, why=None, reopen=False, until=None, history=False, q=None,
        seen=False, from_file=None, expect=None):
    if op == "restore-unseen":   # RestoreUnseen（261122）：推導過期墓碑放回帳本未看（scroll_restore 自帶 op 標記與持鎖）
        import scroll_hub
        center_dir, name = scroll_hub.resolve_center(center_arg)
        return __import__("scroll_restore").run(center_dir, name, _norm_sel(sel) if sel else [], from_file, apply)
    with _ev.op("ledger:%s" % op):   # UnitEventLog：本入口造成的轉移都記觸發操作 ledger:{op}
        return _run(center_arg, op, sel, apply, states, state, why, reopen, until, history, q, seen, expect)


def _run(center_arg, op, sel, apply, states, state, why, reopen, until, history, q, seen=False, expect=None):
    import scroll_hub
    center_dir, _name = scroll_hub.resolve_center(center_arg)
    if op == "list":
        return list_units(center_dir, sel, states, history)
    if op in EXTRA:
        import scroll_ledger_ops as _lo
        return _lo.run(center_dir, _name, op, _norm_sel(sel), apply, q=q, expect=expect)
    if op == "purge" and not sel:
        if not seen:
            return {"result": "rejected", "why": "purge 要指定單位（選擇器）或 --ledger-seen（刪 hub-scroll 總帳已看過的）"}
        return __import__("scroll_purge").run(center_dir, [], True, apply)
    if not sel:
        return {"result": "rejected", "why": "要指定單位（選擇器）；先跑 list 查 uid"}
    if op == "set" and state not in _st.STATES:
        return {"result": "rejected", "why": "--state 要是：%s" % "／".join(_st.STATES)}
    if op == "set" and state == "sent":
        return {"result": "rejected", "why": "送出只走 /session-reply（要寫回覆並轉回子卡）；不想看請用 hide"}
    sels = _norm_sel(sel)
    try:
        specs = _hc().parse_sel(sels)
    except RuntimeError as ex:
        return {"result": "rejected", "why": str(ex)}
    data0 = sc.load(center_dir)
    if op == "untop":
        return _untop(center_dir, sels, data0, apply)
    ents, miss, sugg = _match(data0, specs, center_dir)
    if apply and (op == "top" or (op in ("show", "expand") and miss)):   # RecallSent（i17 P5）：帳本已移除（送出過）的單位 → 先依原檔叫回再套用（top 一律先叫回整個選擇器範圍）
        _redraw(center_dir, "recall", sels)
        data0 = sc.load(center_dir)
        ents, miss, sugg = _match(data0, specs, center_dir)
    if op == "purge" and ents:   # SeenPurge：點名＋（可選）--ledger-seen 一起算
        return dict(__import__("scroll_purge").run(center_dir, ents, seen, apply), unmatched=miss)
    if not ents:
        return {"result": "missing", "center": center_dir.name, "op": op, "unmatched": miss,
                "suggest": sugg,
                "why": "帳本沒有這些單位（可能已送出、不在本中心、或 turn／item 寫錯）；先跑 list 查" + "".join("；" + x["note"] for x in sugg)}
    exp_state, exp_on = _expect(op, state)
    plan = [{"uid": e["uid"], "before": _st.state_of(e), "expect": exp_state} for e in ents]
    if not apply:
        return {"result": "dry-run", "center": center_dir.name, "op": op, "units": plan, "unmatched": miss}
    muts = __import__("scroll_store").mutate(center_dir, lambda d: _mutate(center_dir, d, ents, op, state, why, reopen, until))
    r = _redraw(center_dir, op, sels)
    units = _verify(center_dir, muts, exp_state, exp_on)
    good = all(u["ok"] for u in units)
    retry = None
    if r.get("mode") == "deferred":
        result = "deferred"
        retry = _retry(center_dir)   # i18 F2：延後必排重試（到期即重排）並回報預計生效秒數
    elif good and not miss:
        result = "ok"
    elif any(u["ok"] for u in units):
        result = "partial"
    else:
        result = "rejected"
    try:
        sc.write_log(center_dir, "ledger_op", op, ids=[u["uid"] for u in units][:20], why=result)
    except Exception:  # noqa: BLE001 — 記帳失敗不影響回報
        pass
    obs = __import__("scroll_want").note(center_dir, op, [u["uid"] for u in units if u["ok"]])   # WantLedger／ObserveCase
    out = {"result": result, "center": center_dir.name, "op": op, "redraw": r.get("mode"), "unmatched": miss, "units": units, "observe": obs}
    if retry:
        out.update(retry)
        out["hint"] = DEFER_HINT
    return out


DEFER_HINT = ("帳本已改好，卷軸畫面這次沒寫：你正在改卷軸（或剛存檔），機器不蓋你的字。"
              "按一次存檔、停手 3 秒就會自動落地，不必等；超過 3 分鐘還沒落地會主動回報中心。")


def _retry(center_dir):
    """deferred → 排一筆中心重排（next_at＝安靜期解除；擴充編輯中＝5 秒後再試）→ {eta_s, retry_id}。"""
    import time
    import scroll_queue as q
    import scroll_store as store
    due = store.quiet_until(center_dir) if not store.editing(center_dir) else time.time() + 5
    try:
        iid = q.enqueue(center_dir, center_dir.name, "hub", {"resort": True}, "ledger_deferred", due=due)
    except Exception as err:  # noqa: BLE001 — 排不進佇列照回報 eta
        iid = "error:%r" % err
    sc.write_log(center_dir, "ledger_retry", "ledger", retry_id=iid, eta_s=round(max(0.0, due - time.time()), 1))
    return {"eta_s": round(max(0.0, due - time.time()), 1), "retry_id": iid}


def drop_check(center_arg, drop):
    """hub --drop 前置（DropVerify）：--drop 只撤「你指定展開」——比對展開清單，回報真的會撤哪些；一個都沒點到 → result=missing。"""
    import scroll_hub
    center_dir, _n = scroll_hub.resolve_center(center_arg)
    sels = _norm_sel(drop)
    have = {x["sel"] for x in (sc.load(center_dir).get("hub") or {}).get("manual") or []}
    hit = [x for x in sels if x in have]
    out = {"result": "ok" if hit else "missing", "drop_hit": hit, "drop_unmatched": [x for x in sels if x not in have],
           "manual_now": sorted(have)}
    if not hit:
        out["why"] = "--drop 只撤銷你指定展開（hub --add／expand），這些選擇器不在展開清單；要藏塊用 scroll unit {中心} hide"
    return out


# PendingFocus：
# 中心有焦點名單（FocusLaw）時，待批續列（pending_y）提到的 ACS 全在名單外（且不是中心自己）→ 不在本中心續列，移交預設中心（personal）的 pending_y。
_ACS_IN = re.compile(r"\b(\d{6}-(?:\d{6}-)?[a-z0-9-]+?)(?=[\s|/\]）)]|$)")


def pending_focus_split(acs_dir, items):
    """→ (留下, 移出)。無焦點名單／非中心／提不到 ACS 的照留（寧留勿漏）。"""
    items = list(items or [])
    try:
        name = sv.hub_name(sv.read_session_fm(acs_dir))
    except Exception:  # noqa: BLE001
        name = None
    fl = set(_hc().focus_of(name)) if name else set()
    if not fl or not items:
        return items, []
    keep, out = [], []
    for x in items:
        ids = set(_ACS_IN.findall(x.get("note") or "")) - {getattr(acs_dir, "name", "")}
        (out if ids and not ids & fl else keep).append(x)
    return keep, out


def pending_transfer(from_dir, moved):
    """移出的待批併入預設中心（personal）的 pending_y（同 id 不重複）；自己就是預設中心 → 不動。→ 移交的 id 清單。"""
    if not moved:
        return []
    import scroll_hub
    to_dir, _n = scroll_hub.resolve_center(sv.DEFAULT_HUB)
    if to_dir.resolve() == from_dir.resolve():
        return []

    def put(d):
        have = {p.get("id") for p in d.get("pending_y") or []}
        d["pending_y"] = (d.get("pending_y") or []) + [dict(x, moved_from=from_dir.name) for x in moved if x.get("id") not in have]
        return [x.get("id") for x in moved]
    return __import__("scroll_store").mutate(to_dir, put)


def sc_why(center_dir, uid):
    import scroll_hub
    try:
        return scroll_hub.pointer_status(center_dir, sv.uid_pointer(uid)).get("why")
    except Exception:  # noqa: BLE001
        return "未畫上卷軸"


def add_parser(sub, common):
    p = sub.add_parser("unit", parents=[common], help="LedgerOpLaw（261112）：中心卷軸帳本維護入口——查狀態／隱藏／顯示／稍後再看／置頂／轉移，回讀驗證")
    p.add_argument("acs", metavar="中心"); p.add_argument("uop", metavar="op", choices=OPS)
    p.add_argument("sel", nargs="*", help="{acs}[/turn[/item]]｜{acs}/A-B｜卷軸指標「{acs} | {turn} | {item}」")
    p.add_argument("--state", action="append", help="list：只列這些狀態（可重複）；set：目標狀態")
    p.add_argument("--why", help="set：原因標籤"); p.add_argument("--reopen", action="store_true", help="set：sent／hidden_user／snoozed → pending")
    p.add_argument("--until", default="", help="snooze：時間（同 @ 寫法；空＝等該卡新 turn）")
    p.add_argument("--history", action="store_true", help="list：附逐單位事件歷史（UnitEventLog）")
    p.add_argument("--expect", type=int, help="seen：先列過的清單塊數（超過門檻必帶；沒先列過不算）")
    p.add_argument("--q", help="seen／adopt：使用者原話；ask：提問原話（空＝請講白話補背景）")
    p.add_argument("--ledger-seen", dest="seen", action="store_true", help="purge：刪 hub-scroll 總帳已看過、且不在卷軸上的單位")
    p.add_argument("--from", dest="from_file", help="restore-unseen：uid 名單檔（JSON list／含 c_uids 的 dict／一行一個）")
    p.add_argument("--apply", action="store_true")
    __import__("hub_expand_fast").add_parser(sub, common)   # LocalExpand 補收（261115）
    return p


def cli(a, sq):
    """scroll.py 分派：hub（含 DropVerify）／expand／collect／unit。CrossHubGuard 被拒 → exit 2 不排隊。"""
    import scroll_hub
    if a.op == "unit":
        return main_cli(a)
    if a.op == "collect":   # LocalExpand 補收（261115）：不全卷重排；快路徑不適用 → deferred＋原因（exit 2）
        r = __import__("hub_expand_fast").collect(a.acs, a.card, a.turn, a.apply, a.force)
        return sv._emit(r) or (0 if r.get("result") == "ok" else 2)
    if a.op == "expand":   # LocalExpand（261115）：只重算點名單位；你改過卷軸／超上限／整卡點名才退回全量重排
        r = __import__("hub_expand_fast").expand(a.acs, a.sel, a.apply)
        if r.get("mode") == "rejected":
            return sv._emit(r) or 2
        r = {k: r.get(k) for k in ("mode", "why", "budget", "manual", "units_total", "reopened", "manual_report", "line", "apply", "fast",
                                   "need_plain")}
        r["result"] = "ok" if r.get("mode") != "deferred" else "deferred"
        return sv._emit(sq.after_cli("hub", a.acs, r, {"add": a.sel}) if a.apply else r)
    dchk = drop_check(a.acs, a.drop) if a.drop else None   # DropVerify（261112）：沒點到任何展開不再回 ok
    if dchk and not dchk["drop_hit"]:
        return sv._emit(dchk) or 2
    drop = dchk["drop_hit"] if dchk else None
    r = scroll_hub.hub(a.acs, a.apply, a.force, a.cards, a.add, drop, resort=a.resort)
    if dchk:
        r.update(drop_hit=dchk["drop_hit"], drop_unmatched=dchk["drop_unmatched"])
    if r.get("mode") == "rejected":
        return sv._emit(r) or 2
    hub_args = {"force": a.force, "cards": a.cards, "add": a.add, "drop": drop, "resort": a.resort}
    return sv._emit(sq.after_cli("hub", a.acs, r, hub_args) if a.apply else r)


def main_cli(a):
    st = a.state or []
    r = run(a.acs, a.uop, a.sel, a.apply, states=st if a.uop == "list" else None,
            state=st[0] if a.uop == "set" and st else None, why=a.why, reopen=a.reopen, until=a.until,
            history=getattr(a, "history", False), q=getattr(a, "q", None), seen=getattr(a, "seen", False),
            from_file=getattr(a, "from_file", None), expect=getattr(a, "expect", None))
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if r.get("result") in ("ok", "dry-run") else 2
