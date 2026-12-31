#!/usr/bin/env python3
"""scroll_ledger_ops.py — 中心卷軸帳本入口的補充操作（入口 skill＝session-scroll-update）。
擁有者：卡 260101-demo-0e386e。

  apply  一鍵套用：重排 → 回讀帳本＋卷軸 → 逐單位回報
         （可見∧已畫＝卷軸上要有標頭；不可見＝卷軸上不得有）；附本中心卷軸開關現值與帳本來源（rules）。
  rules  中心卷軸開關帳：
         經 scroll_pref 讀各中心 profile 的 scroll 段。規則來源由 hub-pref 帳本提供（來源 turn＋原話、生效日、說明）。
  seen   已閱：使用者明說這幾塊看過了 → 離開卷軸。必附 --q 原話；超過 SEEN_LIST_MAX 塊先列清單，核對後帶 --expect 塊數才送。
  adopt  採用：使用者授權照建議做 → 只記授權（原話進事件帳），塊留在卷軸上，不算已閱。
  ask    提問（? 塊）：同 `/session-reply ? {選擇器}`（SelAsk）；--q 帶原話，空＝請講白話補背景。塊留卷軸等答。
seen／ask 不另寫送出邏輯：一律呼叫 `scroll consume`（ShowHideOneWay：狀態只經 scroll_state，送出只經 consume）。"""
import contextlib
import io
import json
import tempfile

import scroll as sc
import scroll_state as _st
import session_views as sv

# 中心卷軸開關（ScrollSwitchLedger）：每個鍵均可逐中心設定；default＝未設時的內建值。
SWITCHES = {
    "chore_out": {"default": False, "desc": "機械雜事「要你做」寫入即擋、卷軸只藏不刪（ChoreOut）"},
    "tiers": {"default": False, "desc": "卷軸卡區先依主線層級再依分數排序；有查詢主題時優先用主題序（MainlineScroll）"},
    "stale_out": {"default": False, "desc": "將已了結且有更新輪次的過期單位隱藏（AutoStaleOut、NoticeSupersede）"},
    "other_hub_out": {"default": False, "desc": "隱藏來源是另一個中心 ACS 的單位（OtherHubOut）"},
    "dismiss_out": {"default": False, "desc": "同 uid／來源 uid 再進來時，沿用 /session-reply 已批註的隱藏狀態（UserDismiss）"},
    "query": {"default": None, "desc": "查詢主題、查詢報表與屬性異動重排（ScrollQuery）"},
    "focus": {"default": [], "desc": "無查詢主題時用名單篩子卡；中心自己的單位不受名單限制（FocusLaw）"},
    "home.live": {"default": False, "desc": "改用首頁檔 SCROLL-HOME.md（由 home-live 指令切換）"},
    "formgate": {"default": True, "desc": "中心卷軸入場格式閘（FormGate）"},
    "reply_ref": {"default": False, "desc": "把已貼路徑回覆的卷軸單位移出（ReplyRef）"},
}


def switch(hub, key):
    """讀布林型卷軸規則的設定值。"""
    return sv.scroll_pref(hub, key, SWITCHES.get(key, {}).get("default"))


def switch_rows(name, *, root=None):
    """讀一次 profile，列出有效設定值及是否明設，供 rules 與中心差異檢查共用。"""
    import hub_feed_live
    import scroll_formgate

    root = root if root is not None else sv.user_config_dir().parent
    profile = sv.hub_config(name, root=root)
    home_profile = hub_feed_live.profile(root, name) if name else {}
    fallback = {"formgate": scroll_formgate.ENABLED, "reply_ref": sc.REPLY_REF_ENABLED}
    missing = object()
    out = []
    for k, spec in SWITCHES.items():
        value = sv.scroll_pref(name, k, missing, profile=home_profile if k == "home.live" else profile)
        has = value is not missing
        if k == "home.live":
            value = value is True
        elif not has:
            value = fallback.get(k, spec["default"])
        out.append({"key": k, "value": value, "configured": has, "default": spec["default"], "scope": "per-hub", "desc": spec["desc"]})
    return out


def rules(name):
    """→ 逐開關：現值、預設、帳本來源（hub-pref 記錄 id／來源／生效日／說明）；值有設卻查無帳本記錄 → status=no_ledger_record。"""
    recs = {}
    for v in sv.hub_pref_state(name).values():
        k = str(v.get("key") or "")
        if k.startswith("scroll.") and v.get("status") in ("active", "promoted"):
            recs[k[len("scroll."):]] = v
    out = []
    for row in switch_rows(name):
        r = recs.get(row["key"])
        st = "ledger" if r else ("no_ledger_record" if row["configured"] else "default")
        if row["key"] == "home.live" and st == "no_ledger_record":
            st = "profile"   # home-live 經未送出文字檢查後直接寫 profile
        r = r or {}
        out.append(dict(row, status=st, source=r.get("source"), since=r.get("since") or (r.get("ts") or "")[:10] or None,
                        rule=r.get("rule"), pref_id=r.get("id")))
    bad = [x["key"] for x in out if x["status"] == "no_ledger_record"]
    return {"result": "ok" if not bad else "partial", "hub": name, "switches": out, "no_ledger_record": bad,
            "why": None if not bad else "這些開關有值但中心設定帳沒有來源記錄：用 hub-pref add --source {acs:turn 原話} --since 生效日 補記"}


def _md_heads(center_dir):
    import scroll_ledger as L
    return L._md_lines(center_dir)


def verify_all(center_dir):
    """回讀：每單位帳本狀態 vs 卷軸實況。→ (units, bad)"""
    import scroll_ledger as L
    import scroll_events as _ev
    heads = _md_heads(center_dir)
    view = _ev.view(center_dir)
    units, bad = [], []
    ents = sc.load(center_dir).get("entries") or []
    owner = L.line_owners(ents, heads)
    for e in ents:
        ln = L._line_of(e, heads)
        if ln is not None and owner.get(ln, e["uid"]) != e["uid"]:
            ln = None   # SharedHead：同一標頭也對得上別的單位（中心轉寫的 alias／中心版代表顯示原卡編號）→ 這行屬於畫著的那個
        vis, drawn = _st.visible(e), bool(e.get("rendered"))
        want_on = vis and drawn
        ok = (ln is not None) == want_on or (vis and not drawn and ln is None)
        row = {"uid": e["uid"], "state": _st.state_of(e), "why": e.get("state_why"), "on_scroll": ln is not None, "line": ln,
               "appeared": _ev.appeared(center_dir, e, view), "ok": ok}
        if not ok:
            row["problem"] = "帳本可見已畫但卷軸沒有標頭" if want_on else "帳本不可見但卷軸仍畫著"
            bad.append(row)
        units.append(row)
    return units, bad


def apply(center_dir, name):
    """一鍵套用：重排（你明說＝可寫中心卷軸）→ 回讀驗證 → 逐單位回報。"""
    import scroll_hub
    import os
    os.environ["HUB_RESTRUCTURE_SYNC"] = "1"   # 補件下面同步跑，重排不另起背景
    t0 = __import__("time").time()
    try:
        with sc.user_act():
            r = scroll_hub.hub(center_dir.name, apply=True, resort=True)
    finally:
        os.environ.pop("HUB_RESTRUCTURE_SYNC", None)
    units, bad = verify_all(center_dir)
    mode = r.get("mode")
    result = "deferred" if mode in ("deferred", "frozen") else ("ok" if not bad else "partial")
    summ = {}
    for u in units:
        summ[u["state"]] = summ.get(u["state"], 0) + 1
    try:   # 結構補件迴路（IdGate／FormGate 記下的缺口）→ 投遞中心開發端（只進信箱、同 item 只送一次）
        rs = __import__("hub_restructure").run(center_dir, apply=result == "ok")
    except Exception as err:  # noqa: BLE001 — 補件失敗不擋重排
        rs = {"result": "錯誤", "error": repr(err)[:200]}
    secs = round(__import__("time").time() - t0, 1)
    eta = __import__("scroll_ledger")._retry(center_dir) if result == "deferred" else None   # 被擋（你有草稿／編輯中）→ F2 重試＋預計生效秒數
    return {"result": result, "center": center_dir.name, "op": "apply", "redraw": mode, "why": r.get("why"), "secs": secs, "retry": eta,
            "summary": summ, "on_scroll": sum(1 for u in units if u["on_scroll"]), "mismatch": bad,
            "restructure": rs, "rules": rules(name)["switches"] if name else [], "units": units}


def _consume(center_dir, toks, apply_, q=None, seen_quote=None, expect=None):
    """呼叫 /session-reply 同一條 consume（程序內，擷取 JSON 輸出）。"""
    argv = ["consume", center_dir.name] + list(toks) + (["--apply"] if apply_ else [])
    if seen_quote:
        argv += ["--seen-quote=" + seen_quote]   # 用「=」：原話以減號開頭也不會被當成旗標
    if expect is not None:
        argv += ["--expect", str(expect)]
    with tempfile.TemporaryDirectory() as td:
        if q:
            with tempfile.NamedTemporaryFile("w", dir=td, suffix=".md", delete=False, encoding="utf-8") as fh:
                fh.write(q.strip() + "\n")
            argv += ["--chat-file", fh.name]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = sc.main(argv)
    try:
        out = json.loads(buf.getvalue() or "{}")
    except ValueError:
        out = {"raw": buf.getvalue()[-2000:]}
    return out, rc


import scroll_named_confirm as _nc  # noqa: E402
SEEN_LIST_MAX = _nc.NAMED_MAX   # 同一個上限； 一次已閱超過這個數 → 先列清單（A08：誤清 15 塊）
ACK_GONE = "ack 已拆成兩個：使用者授權照做＝adopt（塊留著）；使用者明說看過＝seen（塊離開），兩者都要 --q 原話"


def _pick(center_dir, sels):
    """選擇器 → (單位, 對不到的)；帳本已送出的不叫回。"""
    import hub_collect
    import scroll_ledger as L
    return L._match(sc.load(center_dir), hub_collect.parse_sel(sels), center_dir)[:2]


def seen(center_dir, sels, apply_, quote, expect=None):
    import hub_feed_live
    if hub := hub_feed_live.center_live(center_dir):
        import hub_feed
        return hub_feed.run(center_dir, hub, "task-replied", sels, apply_, quote="看過")
    base = {"center": center_dir.name, "op": "seen", "selectors": sels}
    if not (quote or "").strip():
        return dict(base, result="rejected", why="已閱要附使用者原話（--q）；只是授權照做請用 adopt")
    ents, miss = _pick(center_dir, sels)
    if miss or not ents:
        return dict(base, result="missing", unmatched=miss, why="選擇器對不到單位，整批不送；先跑 list 查")
    uids = [e["uid"] for e in ents]
    if apply_ and len(uids) > SEEN_LIST_MAX and not (expect == len(uids) and _nc.listed(sc.load(center_dir), uids, expect)):
        __import__("scroll_store").mutate(center_dir, lambda data: _nc.remember(data, uids))   # ListedFirst：列過才認 --expect
        return dict(base, result="confirm", n=len(uids), units=uids,
                    why="一次 %d 塊超過 %d：核對清單都是使用者說看過的，再帶 --expect %d（沒先列過清單就帶數字不算）" % (len(uids), SEEN_LIST_MAX, len(uids)))
    out, rc = _consume(center_dir, sels, apply_, seen_quote=quote.strip(), expect=len(uids))
    res = out.get("result")
    good = rc in (0, None) and res not in ("refused", "blocked", "busy", "partial", "error", "no_match", "拒絕", "deferred", "unchanged", "missing", "empty", "confirm")
    if not good:
        return dict(base, result=res or "rejected", n=len(uids), units=uids, consume=out)
    # 送出成功不等於每塊都離開（等答中的提問塊、待批會留著）→ 回讀帳本核對，不假報
    on = {e["uid"] for e in sc.load(center_dir).get("entries") or []} if apply_ else set(out.get("kept") or [])
    left = [u for u in uids if u in on]
    r = dict(base, result="partial" if left else ("ok" if apply_ else "dry-run"), n=len(uids) - len(left), units=[u for u in uids if u not in on],
             consume=out)
    if left:
        r.update(left=left, why="這些塊沒有離開卷軸（提問等答中、待批未回，或不收已閱）：照實告訴使用者，不要說已清掉")
    return r


def adopt(center_dir, sels, apply_, quote):
    base = {"center": center_dir.name, "op": "adopt", "selectors": sels}
    if not (quote or "").strip():
        return dict(base, result="rejected", why="採用要附使用者原話（--q）")
    ents, miss = _pick(center_dir, sels)
    if miss or not ents:
        return dict(base, result="missing", unmatched=miss, why="選擇器對不到單位；先跑 list 查")
    uids = [e["uid"] for e in ents]
    if apply_:
        import scroll_events as _ev
        import scroll_store as _store
        want = set(uids)

        def fn(data):
            hit = [e["uid"] for e in data.get("entries") or [] if e["uid"] in want]
            for u in hit:
                _ev.push(data, u, "adopt", actor="ai", quote=quote.strip()[:300])
            return hit
        uids = _store.mutate(center_dir, fn)
    return dict(base, result="ok" if apply_ else "dry-run", n=len(uids), units=uids,
                note="只記授權，塊仍在卷軸上；要開發端動手請另走 session-send／scroll forward")


def ask(center_dir, sels, apply_, q=None):
    toks = ["?%s" % s for s in sels]   # SelAsk：`?{acs}/{turn}/{item}`＝提問（scroll_ingest.SEL_PATH_RE）
    out, rc = _consume(center_dir, toks, apply_, q)
    res = out.get("result")
    good = rc in (0, None) and res not in ("refused", "blocked", "busy", "partial", "error", "no_match", "拒絕", "deferred")
    return {"result": ("ok" if apply_ else "dry-run") if good else (res or "rejected"), "center": center_dir.name, "op": "ask",
            "selectors": sels, "q": q, "consume": out}


def run(center_dir, name, op, sels, apply_, q=None, expect=None):
    if op == "states":
        import scroll_state_guide as _sg
        return {"result": "ok", "center": center_dir.name, "op": "states", "states": _sg.guide(),
                "ssot": ".claude/skills/sessions-contract/references/scroll-state-precedence.md"}
    if op == "rules":   # 附近似判斷門檻現值與調整紀錄（ParaTune）
        import hub_para
        return dict(rules(name), para=hub_para.report(center_dir))
    if op == "apply":
        if not apply_:
            units, bad = verify_all(center_dir)
            return {"result": "dry-run", "center": center_dir.name, "op": "apply", "mismatch": bad, "n": len(units),
                    "rules": rules(name)["switches"] if name else []}
        return apply(center_dir, name)
    if not sels:
        return {"result": "rejected", "why": "要指定單位（選擇器）；先跑 list 查 uid"}
    if op == "ack":
        return {"result": "rejected", "why": ACK_GONE}
    if op == "seen":
        return seen(center_dir, sels, apply_, q, expect)
    if op == "adopt":
        return adopt(center_dir, sels, apply_, q)
    return ask(center_dir, sels, apply_, q)
