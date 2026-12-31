"""hub_resort_steps.py — I48 將 hub_body._hub_resort 的全量重排依執行順序拆成各階段。"""
import scroll as sc
import hub_collect as _hc
import hub_layout as _hl
import hub_seen as _hs
import hub_once as _ho
import hub_autohide as _ah
import scroll_state as _st
import scroll_rank as _rk  # I46 排序帳本


class ResortState:
    """一次重排的共用狀態。cur 保留讀檔基準，order 在重編後與 data["entries"] 共用。"""

    def __init__(self, center_dir, name, data, cur, cap, res):
        self.center_dir, self.name, self.data = center_dir, name, data
        self.cur, self.cap, self.res = cur, cap, res


def preserve_edits(s, by_uid0):
    center_dir, data, cur = s.center_dir, s.data, s.cur
    preface, units = sc.edited_units(center_dir, data, cur)
    if preface.strip() and all(_hl.OLD_ZONE_RE.match(l.strip()) for l in preface.splitlines() if l.strip()):
        preface = ""   # 舊版區首殘行（「🔴 等你 y（…」被擠到首單位前）不是你的總回覆
    # Preserve 只認你真的動過的字（回覆／已閱／清空）；只差在舊版機器註記（📇 狀態行、區首）＝未改 → 依新版面重產
    keep = {u: (v[0], v[1]) for u, v in units.items()   # 延後／隱藏／已送出的塊：你的動作已收下（「@」原話存在 snooze），Preserve 不再把它畫回
            if v[2] and _st.state_of(by_uid0[u]) not in _st.USER_GONE and __import__("scroll_surge").user_text(by_uid0[u], v[1], center_dir)}   # PasteStays
    s.preface, s.units, s.keep = preface, units, keep


def dismiss_deleted(s):
    center_dir, data, cur = s.center_dir, s.data, s.cur
    units, keep, res = s.units, s.keep, s.res
    # DeletedOut（送出後真空期你整塊砍掉的 item block，中心重排又依正本畫回來＝「改動被還原」）：
    # 重排同 prune_apply／consume——整塊（標頭＋本文）被刪的已渲染單位標 dismissed、不畫回，下次 /session-reply 當已閱清掉；
    # 例外照 deleted_by_user（待批、寫盤沒落地的 unlanded）＋ stale_exempt（證實存回舊 buffer 時，只放過你舊畫面上沒有的單位）
    # DeleteSticks：舊判準「現檔帶殘標頭且 md_conflict 未掛」整批不套刪除，你刪的塊被重排畫回三次
    if cur and cur.strip():
        rend0 = [e for e in data["entries"] if e.get("rendered") or _st.is_deleted(e)]
        gh0 = []
        sc.parse(cur, [e for e in rend0 if e.get("rendered")], gh0, ledger_dir=center_dir)
        cut0 = {e["uid"] for e in sc.deleted_by_user(rend0, set(units), sc.stale_exempt(data, gh0, center_dir), center_dir)} - set(keep)
        for e in data["entries"]:
            if e["uid"] in cut0:
                _st.dismiss(e, center_dir)
        res["dismissed"] = sorted(cut0)


def refresh_entries(s, stale, new, rank, protect, edited0):
    center_dir, data, name = s.center_dir, s.data, s.name
    keep, res = s.keep, s.res
    gone = {e["uid"] for e in stale if e["uid"] not in keep}
    data["entries"] = _st.drop_entries(data, gone) + [e for _, e in new]   # P4：移出的等答停放
    for e in data["entries"]:
        e["_rank"] = rank.get(e["uid"], (0, 0))
        e.pop("_zone", None)   # ZoneReset：上一輪的區塊標記不得帶進本輪第一次排版——否則上輪顯示的舊 turn 排在卡內最前，
        #                        budget 的「各卡最新 turn」取到舊 turn，真正最新的 turn 永遠輪不到
    sc.attach_alias(data["entries"], center_dir)   # SrcUid：被 hub 版取代的子卡原文移出後，hub 版才換得到來源 uid
    res["housekeep_hidden"] = len(_ah.housekeep(data, center_dir, name, set(keep) | set(protect), set(keep) | set(edited0)))   # 單一判定 show()＋IdGate
    _sq = __import__("scroll_query")
    _sq.mark_superseded(data, center_dir, _sq.named_uids(data, center_dir))   # StaleMark：點名的舊輪標「已被第 N 輪取代」
    s.gone = gone


def _manual_rank(order, specs):
    mrank = {x["sel"]: x.get("ts") or "" for x in specs}
    for e in order:   # ManualOwn（261106）：你指定點名中心自己的 turn（expand {中心}/427）→ 標 _man 供 budget T1（子卡單位走 hub.basis）
        e.pop("_man", None)
        if not e.get("hub"):
            hit = [x for x in specs if _hc._sel_hit(x, e)]
            if hit:
                e["_man"] = max(hit, key=lambda x: x.get("ts") or "")["sel"]
    return mrank


def plan_budget(s, cards_file, specs):
    center_dir, data, name, cap = s.center_dir, s.data, s.name, s.cap
    preface, keep, units, cur = s.preface, s.keep, s.units, s.cur
    lay_args = __import__("hub_expand_fast").lay_args(data, center_dir, name, cards_file)   # PrioMemo：順手留目錄分數快照給快路徑
    order = _hl._layout(data["entries"], *lay_args, cap=(cap, 0, name))
    # LineCap：預算＝上限 − 固定區（總回覆、版首目錄、底區）；必留＝你改過未送／等答／待批
    fixed = sc.nlines(preface.strip("\n")) + 2 + sc.nlines(order[0].get("hub_lead") or "") + 2 if order else 0
    fixed += (sc.nlines(order[-1].get("hub_trail") or "") + 3) if order else 0
    mrank = _manual_rank(order, specs)
    must, avail = set(keep) | set(_ah.must_keep(data, center_dir)), cap - fixed - 1 - _ho.append_reserve(cap)
    _on_scroll = set(units) if cur and cur.strip() else {e["uid"] for e in order if e.get("rendered") and _st.visible(e)}
    bud = _ho.budget(order, center_dir, avail, keep, must, mrank)
    s.lay_args, s.order = lay_args, order
    s.must, s.avail, s.mrank, s.bud = must, avail, mrank, bud


def commit_order(s):
    data, center_dir, cur = s.data, s.center_dir, s.cur
    preface, units, keep = s.preface, s.units, s.keep
    order = _hl._layout(s.order, *s.lay_args, cap=(s.cap, 0, s.name))
    for e in order:   # 重排＝seq 依新版面重編（consumed_seq 不動，恆小於新 seq）
        e.pop("_rank", None)
        data["seq"] = int(data.get("seq") or 0) + 1
        e["seq"] = data["seq"]
    _rk.commit(order)   # I46 RankLedger：版面序只由重排寫進 rank，之後送出重寫／prune／flush 重產照 rank
    data["entries"] = order
    sc.log_edits(center_dir, data, cur or "", (preface, {u: v for u, v in units.items() if u in keep}))
    s.order = order


def prepare_reuse(s, sig0, _same_render):
    order, center_dir, keep, units = s.order, s.center_dir, s.keep, s.units
    by_uid = {e["uid"]: e for e in order}
    __import__("hub_src_refresh").refresh_src_sha(order, center_dir, set(keep))   # SrcRefresh：來源 plain 改過（補圖／補路徑）或雲端連結作廢→ 不沿用現文、重畫
    reuse0 = {u: (v[0], v[1]) for u, v in units.items()
              if u not in keep and not v[2] and u in sig0 and u in by_uid and sig0[u] == _ho._sig(by_uid[u])
              and _hs.digest_strip(v[1]) == v[1] and not _hs._stale_head(v[0], by_uid[u], center_dir)
              and _same_render(v[1], by_uid[u], center_dir)}   # NoDigestLine／SrcHead：舊字樣、舊標頭要重畫；MissingOut：舊佔位塊不沿用現文；DisplayRefresh：顯示層規則改了（A11 雙標籤）→ 重畫
    s.by_uid, s.reuse0 = by_uid, reuse0


def _visible_reuse(s):
    reuse0, by_uid, order, keep = s.reuse0, s.by_uid, s.order, s.keep
    reuse = {u: v for u, v in reuse0.items() if _st.visible(by_uid[u])}
    for e in order:   # 註記有變（區首／底區／卡名／區）或新單位 → 依正本重新渲染；其餘沿用現文（只移位）
        if e["uid"] not in keep and e["uid"] not in reuse:
            e["rendered"] = False
    return reuse


def _move_lead(order, lay, reuse):
    if lay[0]["uid"] != order[0]["uid"]:   # LeadOnShown：TopUp 改了省略 → 版面第一個畫出的單位換人，目錄跟著它走（不掛在不畫的單位上）
        k = next((i for i, e in enumerate(order) if e["uid"] == lay[0]["uid"]), None)
        if k:
            for e in order:
                if e.pop("hub_lead", None):
                    e["rendered"] = False
                    reuse.pop(e["uid"], None)
            order.insert(0, order.pop(k))


def _compose_with_lead(s, reuse, tot):
    center_dir, order, preface, keep = s.center_dir, s.order, s.preface, s.keep
    cap, lay_args, name = s.cap, s.lay_args, s.name
    for _i in range(4):   # 目錄的省略數以成品為準：成品被機械閘再省略或行數變了 → 重算目錄再組（行數不隨數字變）
        text = sc.compose(center_dir, order, preface, dict(reuse, **keep), protect=set(keep),
                          limit=cap - _ho.append_reserve(cap))
        lay = _hl._layout([dict(e) for e in order], *lay_args, cap=(cap, sc.nlines(text), name), stats=tot)
        if not order or not lay:
            break
        _move_lead(order, lay, reuse)
        if lay[0].get("hub_lead") == order[0].get("hub_lead"):
            break
        order[0]["hub_lead"] = lay[0]["hub_lead"]
        order[0]["rendered"] = False
        reuse.pop(order[0]["uid"], None)
    return text


def compose_with_top_up(s):
    order, center_dir, cap, keep = s.order, s.center_dir, s.cap, s.keep
    avail, must, mrank, bud = s.avail, s.must, s.mrank, s.bud
    text, tot, reuse = "", {}, {}
    for _pass in range(3):   # TopUp：預算以估算行數分配，成品還有餘裕 → 放寬預算再分一次（超過由 compose 機械閘收尾）
        reuse = _visible_reuse(s)
        text = _compose_with_lead(s, reuse, tot)
        slack = cap - _ho.append_reserve(cap) - sc.nlines(text)   # TopUp 也守接尾保留額
        if _pass == 2 or slack < 30 or not any(_st.omit_kind(e) == "budget" for e in order):
            break
        avail += slack - 10
        bud = _ho.budget(order, center_dir, avail, keep, must, mrank)
    s.text, s.tot, s.reuse, s.bud = text, tot, reuse, bud


def describe_result(s):
    order, keep, reuse, res = s.order, s.keep, s.reuse, s.res
    text, bud, tot = s.text, s.bud, s.tot
    for e in order:
        e.pop("_g", None), e.pop("_tier", None)
        e.pop("_man", None), e.pop("_edited", None)
    res["rerendered"] = sum(1 for e in order if e["uid"] not in keep and e["uid"] not in reuse and _st.visible(e))
    res["budget"].update(lines=sc.nlines(text), used=bud["used"], omitted=tot, forced=bud.get("forced") or [])


def write_scroll(s):
    center_dir, text, data, cur, res = s.center_dir, s.text, s.data, s.cur, s.res
    order, keep, preface, gone = s.order, s.keep, s.preface, s.gone
    if not sc.write_md(center_dir, text, data, base=cur):
        res["mode"], res["why"] = "deferred", "conflict"   # 讀檔後使用者又存檔：整輪重排作廢（正本不存），下一次彙整再排
        return True, (res)
    data["seen_upto"] = max([e["seq"] for e in order if e["uid"] in keep] or [0])
    data["edited"] = bool(keep) or bool(preface.strip())
    res["removed_stale"] = len(gone)
    res["preserved"] = sorted(keep)
    res["flush"] = {"mode": "rebuilt", "seqs": len(order)}
    return False, None
