#!/usr/bin/env python3
"""hub_body.py — 中心卷軸彙整流程：hub／refresh 入口、跨中心防呆、_hub_body 重排與落地（I44 P4 自 scroll_hub.py 逐字搬出）。"""
import contextlib
import datetime
import json
import os
import re
import time
from pathlib import Path

import scroll as sc
import session_views as sv
import hub_collect as _hc  # noqa: E402
import hub_seen as _hs  # noqa: E402
import hub_once as _ho  # noqa: E402
import hub_send_route as _hr  # noqa: E402
import hub_focus_own as _fo, hub_autohide as _ah  # noqa: E402  OwnReplyKeep（261112）
import scroll_state as _st, scroll_lead as _sl  # noqa: E402  UnitStateLedger（261111）
import archive_index as _ai  # noqa: E402
import drvfs_memo as _dm  # noqa: E402  SlowMountMemo（261115）
import file_memo as _fm  # noqa: E402
import hub_resort_steps as _rs  # noqa: E402


def hub(center_arg, apply=False, force=False, cards_file=None, add=None, drop=None, resort=False):
    """RunScope（r11 rec-A／B）：一次彙整內共用路徑解析、turn 索引、回覆檔清單與單位行快取；彙整結束即丟，不跨呼叫殘留。"""
    with run_scope():
        return __import__("hub_need_plain").attach(__import__("hub_restructure").kick(_hub(center_arg, apply, force, cards_file, add, drop, resort), apply), apply, add)   # NeedPlainLaw 補鈴


@contextlib.contextmanager
def run_scope():
    if not _hc._RUN["depth"]:
        for m in (_hc._CHILD_MEMO, _hs._TURN_IDX, _hc._LEDGER_RUN, _hc._MERGED_IDX, _hc._RUN["wfiles"], _hc._RUN["ulines"]):
            m.clear()
    _hc._RUN["depth"] += 1
    _ai.enter()   # 封存目錄一次彙整只掃一次（i61）
    _fm.enter()   # FileMemo（i65）：同一批檔的解析結果跨次沿用
    _dm.enter()   # SlowMountMemo（261115）：Windows 掛載上的 stat／listdir 一次彙整內只查一次，寫入即作廢
    try:
        yield
    finally:
        _dm.leave()
        _fm.leave()
        _ai.leave()
        _hc._RUN["depth"] -= 1
        if not _hc._RUN["depth"]:
            for m in (_hc._CHILD_MEMO, _hs._TURN_IDX, _hc._LEDGER_RUN, _hc._RUN["wfiles"], _hc._RUN["ulines"]):
                m.clear()


def _bound_hub():
    """本窗綁定的中心（session-mode state 的 ACS 本身是中心才算）→ (中心 ACS, 中心名)；未綁或綁的不是中心 → None。"""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not sid:
        return None
    try:
        st = json.loads(sv._mode_state_path(sid).read_text(encoding="utf-8"))
        acs = st.get("acs_session_id") or ""
        d, _ = sc._resolve(acs)
        nm = sv.hub_name(sv.read_session_fm(d))
    except Exception:   # noqa: BLE001 — 讀不到綁定＝不擋（只防誤投，不當權限閘）
        return None
    return (acs, nm) if nm else None


def _origin_here(acs, sp, name):
    """選擇器（另一中心 ACS 的 turn 範圍）內有待裁／待批單位起因卡屬本中心 → True。"""
    if sp.get("lo") is None:
        return False
    d = _hc._child_dir("", acs)
    if d is None:
        return False
    hr = _hc._hub_route()
    for _n, f in _hc._turn_sources(d, sp["lo"], sp["hi"]):
        rel = sc.rel_of(d, f)
        for k in sc.file_items(f):
            if (not sp.get("item") or (k or "").upper() == sp["item"]) and hr.origin_hub(d, rel, k) == name:
                return True
    return False


def cross_hub_guard(center_dir, name, add, cards_file=None):
    """CrossHubGuard（work hub 討論端把使用者訊息裡的 work-hub-center/427 誤投到 personal 中心 --add，汙染個人卷軸）。
    ① 本窗綁定某中心、目標卻是另一個中心 → 拒絕（中心討論端／開發端只准展開自己的中心）；
    ② 選擇器的 ACS 是另一個中心本身、或屬另一個中心的卡（不屬本中心卡）→ 拒絕並提示正確中心；不屬任何中心的 ACS 照舊可指定（你指定原意）。
    回 None＝放行；否則回拒絕訊息。--force 可越過（使用者明說時）。"""
    me = center_dir.name
    bound = _bound_hub()
    if bound and bound[0] != me:
        return "本窗綁定的是中心「%s」（%s），不能對中心「%s」展開／指定；要展開請在本中心下：scroll.py expand %s {選擇器…} --apply" % (
            bound[1], bound[0], name, bound[1])
    hubs = {}
    for root in sv.ai_core_roots(include_repos=True):
        for hn, accs in sv.formal_hubs(root).items():
            for a in accs:
                hubs.setdefault(a, hn)
    mine = {a for c in _hc.taken_cards(name, cards_file) for a in c["acs"]}
    owner = {}
    for hn in sorted(set(hubs.values())):
        if hn == name:
            continue
        try:
            for c in _hc.taken_cards(hn):
                for a in c["acs"]:
                    owner.setdefault(a, hn)
        except Exception:   # noqa: BLE001 — 他中心卡檔讀不到＝不據以拒絕
            continue
    for sp in _hc.parse_sel(add):
        a = sp["acs"]
        if a == me or a in mine:
            continue
        other = hubs.get(a) or owner.get(a)
        if other and other != name and a in hubs and _origin_here(a, sp, name):
            continue   # OriginShowLaw：另一中心的待裁起因卡屬本中心 → 本中心可展開
        if other and other != name:
            return "「%s」屬於中心「%s」%s，不屬本中心「%s」；請改對正確中心下：scroll.py expand %s %s --apply" % (
                sp["sel"], other, "（它就是該中心本身）" if a in hubs else "的卡", name, other, sp["sel"])
    return None


EXPAND_TTL_S = int(os.environ.get("AI_CORE_HUB_EXPAND_TTL_S") or 3600)   # ExpandTTL：展開保留期（秒）


def _age_s(ts):
    """ISO 時間距今秒數；沒有／壞值 → 0（當作剛展開，寧留勿丟）。"""
    try:
        return time.time() - datetime.datetime.fromisoformat(str(ts)).timestamp()
    except (TypeError, ValueError):
        return 0


def _hub(center_arg, apply=False, force=False, cards_file=None, add=None, drop=None, resort=False):
    center_dir, name = _hc.resolve_center(center_arg)
    ok = __import__("scroll_surge").surge_ok() if force else contextlib.nullcontext()   # 你明說 --force＝你的動作即事實（SurgeGuard 放行）
    with ok, sc.write_batch(center_dir):   # OneWrite：AnswerOnce 修版＋重排同一次寫盤
        return _hub_body(center_dir, name, center_arg, apply, force, cards_file, add, drop, resort)


def _hub_resort(
        by_uid0,
        cap,
        cards_file,
        center_dir,
        cur,
        data,
        edited0,
        name,
        new,
        protect,
        rank,
        res,
        sig0,
        specs,
        stale):
    """重排路徑（全量重排）：Preserve 你改過的字、DeletedOut、LineCap 預算、TopUp 組稿、落地（自 _hub_body 抽出，I44 P4）。"""
    s = _rs.ResortState(center_dir, name, data, cur, cap, res)
    _rs.preserve_edits(s, by_uid0)
    _rs.dismiss_deleted(s)
    _rs.refresh_entries(s, stale, new, rank, protect, edited0)
    _rs.plan_budget(s, cards_file, specs)
    _rs.commit_order(s)
    _rs.prepare_reuse(s, sig0, _same_render)
    _rs.compose_with_top_up(s)
    _rs.describe_result(s)
    return _rs.write_scroll(s)


def _hub_specs(add, cards_file, center_dir, data, drop, name):
    """展開／點名規格：ExpandTTL 過期失效、--add 點名（ReopenLaw 重新列回、已隱藏現身）、--drop、預設採用清單（自 _hub_body 抽出，I44 P4）。"""
    meta = data.get("hub") or {}
    specs = meta.get("manual") or []
    # ExpandTTL：展開滿 1 小時自動失效（不另設「撤銷展開」），單位回到一般排序與一般移出規則
    expired = {x["sel"] for x in specs if _age_s(x.get("ts")) > EXPAND_TTL_S}
    if expired:
        specs = [x for x in specs if x["sel"] not in expired]
        for e in data["entries"]:
            if e.get("manual") in expired:
                e.pop("manual", None)
    fresh, reopened, skipped = [], [], {}
    if add:
        fresh, now = _hc.parse_sel(add), sc.now_iso()
        got = {x["sel"] for x in fresh}
        specs = [x for x in specs if x["sel"] not in got] + [dict(x, ts=now) for x in fresh]   # 重新點名＝刷新時間（最新點名最優先）
        # ReopenLaw：點名＝要重看——已送出／已裁的也重新列回
        meta["manual_done"] = [u for u in (meta.get("manual_done") or []) if not any(_hc.uid_hit(x, u) for x in fresh)]
        reopened = _hc.reopen_own(center_dir, data, [x for x in fresh if x["acs"] == center_dir.name],
                              _hs.SeenUids(center_dir, name, cards_file), skipped)
        for e in data["entries"]:   # ScrollWords：你標已隱藏的單位被展開即現身（子卡單位同）
            if _st.hide_tag(e) == sc.HIDE_TAG and any(_hc._sel_hit(x, e) for x in fresh):
                _st.user_show(e)   # ShowHideOneWay（261112）：與 scroll unit show 同一個入口
    if drop:
        gone = {x["sel"] for x in _hc.parse_sel(drop)}
        specs = [x for x in specs if x["sel"] not in gone]
    meta["manual"] = specs
    meta["default_adopted"] = _ho.read_adopted(center_dir)
    data["hub"] = meta
    return fresh, meta, reopened, skipped, specs


def _edit_base(center_dir, data):
    """卷軸上你改過的單位（edited0）。"""
    cur0 = sc.read_md(center_dir)
    if not (cur0 and cur0.strip()):
        return set()
    try:
        _p0, u0 = sc.edited_units(center_dir, data, cur0)
        by0 = {e["uid"]: e for e in data["entries"]}
        return {u for u, v in u0.items() if v[2] and u in by0 and sc.classify(by0[u], v[1], center_dir) != "unchanged"}
    except Exception:  # noqa: BLE001 — 判不出就全當改過（寧留勿刪）
        return {e["uid"] for e in data["entries"]}


def _hub_gather(apply, cards_file, center_dir, fresh, meta, name, skipped, specs):
    """聚合：補清上輪延後的子卷軸、收子卡單位＋你指定的單位、ReplyRef 已回者不聚合（自 _hub_body 抽出，I44 P4）。"""
    routed = meta.get("routed_pending") or {}
    if apply and routed:   # 上一輪轉回時子卷軸在編輯中延後 → 這次補清
        routed = {a: u for a, u in ((a, _hr.drop_child(a, us, True).get("deferred") or []) for a, us in routed.items()) if u}
    skip = {u for us in routed.values() for u in us}
    want, rows = _hc.collect(center_dir, name, cards_file)   # 單一引擎：collect 只收單位，範圍交 R4
    man = _hc.collect_manual(center_dir, name, specs, meta.get("manual_done"), cards_file,
                         su=_hs.seen_index(center_dir, name, cards_file)[2], skipped=skipped,
                         fresh={x["sel"] for x in fresh})
    mids = {e["uid"] for _, e in man}
    want = [(k, e) for k, e in want if e["uid"] not in mids] + man   # 你指定優先（標註、免卡窗）
    want = [(k, e) for k, e in want if e["uid"] not in skip]
    refs = sc.reply_refs(center_dir)   # ReplyRef：使用者已在中心回覆檔貼過該子卡 turn 路徑＝已回 → 不聚合，子卷軸同步清
    answered = [e for _, e in want if sc._ref_hit(e, refs) and e["hub"].get("basis") != "manual"]   # 你點名的不因貼過路徑被擋
    if answered:
        gone_ids = {e["uid"] for e in answered}
        want = [(k, e) for k, e in want if e["uid"] not in gone_ids]
        for r in rows:
            r["units"] -= sum(1 for e in answered if e["acs"] == r["acs"])
    return answered, man, routed, rows, want


def _answer_once(apply, center_dir, data, force):
    """AnswerOnce 回溯修版：已疊的多段「答：」只留最後一段（EditFreeze／ReplyOnly 下等送出）（自 _hub_body 抽出，I44 P4）。"""
    cur_a = sc.read_md(center_dir)   # AnswerOnce 回溯：修版前已疊的多段「答：」只留最後一段（你沒動過的等答塊才改）
    if "答：" not in (cur_a or "") or (apply and not force and (sc.user_frozen(center_dir, data, cur_a) or sc.reply_only(center_dir))):
        return []
    revised = json.loads(json.dumps(data))
    fix_a, answer_once = sc.answer_once_fix(center_dir, revised, cur_a)
    if apply and fix_a is not None:
        if sc.hold(center_dir, data) or not sc.write_md(center_dir, fix_a, revised, base=cur_a):
            return []
        data.clear(); data.update(revised)   # 卷軸落地後才採用新版副本與雜湊，延後或衝突時仍以現檔為準
        sc.save(center_dir, data)
    return answer_once


def _hub_res(name, center_dir, data, rows, specs, man, want, new, stale, cap, cur, over, user_saved, apply, clean,
             answered, answer_once, gap_by, reopened):
    """彙整結果摘要（自 _hub_body 抽出，SizeLaw 棘輪）。"""
    res = {"result": "ok", "hub": name, "center": center_dir.name, "scroll": sc.rel_of(center_dir, sc.md_path(center_dir)),
           "own_units": sum(1 for e in data["entries"] if not e.get("hub")),
           "cards": [r for r in rows if r["units"] or r.get("missing")],
           "cards_empty": [r["card"] for r in rows if not r["units"] and not r.get("missing")],
           "manual": {"specs": [x["sel"] for x in specs], "units": len(man)},
           "units_total": len(want), "new": len(new), "stale": [e["uid"] for e in stale],
           "y_zone": sum(1 for _, e in want if e["hub"]["zone"] == "y") + sum(
               1 for e in data["entries"] if not e.get("hub") and _hc.zone_of(e) == "y"),
           "budget": {"cap": cap, "lines_before": sc.nlines(cur), "cap_resort": over},
           "user_saved": user_saved, "editing": sc.editing(center_dir), "apply": bool(apply)}
    res["mode"] = "resort" if clean else "append"
    res["answered_via_center"] = [e["uid"] for e in answered]
    res["answer_once"] = answer_once
    res["gaps"] = gap_by
    res["reopened"] = reopened
    return res


class _HubState:
    """一次彙整的共用狀態，只在中心卷軸鎖內使用。"""

    def __init__(self, center_dir, name, cards_file):
        self.center_dir, self.name, self.cards_file = center_dir, name, cards_file

    def gather(self, apply, force, add, drop):
        center_dir, name, cards_file = self.center_dir, self.name, self.cards_file
        data = sc.load(center_dir)
        if apply:
            sc.ghost_heal(center_dir, data)   # GhostHeal（261110 I43）：正本已送、卷軸殘塊 → 先剪（不變式 json 已送＝md 不留）
            _st.guard(data, center_dir)   # UnitStateLedger：稍後再看到期 → 浮出；送出帳有的單位不還原
        fresh, meta, reopened, skipped, specs = _hub_specs(add, cards_file, center_dir, data, drop, name)
        answer_once = _answer_once(apply, center_dir, data, force)
        answered, man, routed, rows, want = _hub_gather(apply, cards_file, center_dir, fresh, meta, name, skipped, specs)
        self.data, self.meta, self.specs = data, meta, specs
        self.fresh, self.reopened, self.skipped = fresh, reopened, skipped
        self.answer_once, self.answered, self.routed = answer_once, answered, routed
        self.man, self.rows, self.want = man, rows, want

    def protect_entries(self):
        center_dir, data, want, specs = self.center_dir, self.data, self.want, self.specs
        edited0 = _edit_base(center_dir, data)
        protect = edited0 | set(_st.asked_map(data)) | {e["uid"] for _, e in want if e["hub"].get("basis") == "manual"}
        protect |= {e["uid"] for e in data["entries"] if not e.get("hub")   # ManualOwn（261106）：你展開中心自己的 turn → 送出過也照顯示
                    and (e.get("manual") in {x["sel"] for x in specs} or any(_hc._sel_hit(x, e) for x in specs))}
        protect = _st.later_hold(protect, data, want)   # 較晚動作贏（i17 P1）：延後／隱藏在置頂之後 → 置頂不保護、不叫回
        self.edited0, self.protect = edited0, protect

    def count_gaps_and_clear_folds(self):
        data, want, meta = self.data, self.want, self.meta
        own_now = [e for e in data["entries"] if not e.get("hub")]
        gap_by = {}
        for _, e in want:
            if e["hub"].get("basis") != "manual":
                gap_by[e["hub"]["card"]] = gap_by.get(e["hub"]["card"], 0) + 1
        meta.pop("collapsed", None)   # 卡窗（D316.1）已由 LineCap 取代
        for e in data["entries"] + [x for _, x in want]:
            (e.get("hub") or {}).pop("folded", None)
        self.own_now, self.gap_by = own_now, gap_by

    def reconcile_entries(self):
        center_dir, data, want, edited0 = self.center_dir, self.data, self.want, self.edited0
        have = {e["uid"]: e for e in data["entries"]}
        want_ids = {e["uid"] for _, e in want}
        new, _tomb_hit = _st.drop_sent_by_hash(data, [(k, e) for k, e in want if e["uid"] not in have], center_dir)   # TombHash
        new, _rewritten = __import__("scroll_rewrite").drop_rewritten(data, new, center_dir)   # OldTurnRewrite（i17 C）：舊輪只是內容被改寫≠新單位
        stale = [e for e in data["entries"] if e.get("hub") and e["uid"] not in want_ids and e["uid"] not in edited0]
        _st.uncover(data["entries"], want_ids)
        _fo.src_hide(self.own_now, center_dir, {}, self.protect)   # 最新直答置頂標記（Order）與對話直出分類（R3）；去留只由 scroll_visible 判
        _sl.board_store(self.meta, None, self.rows, self.name)   # CardsBoardAll（推翻 813）：帳本全部卡的版首候補列存正本
        self.new, self.stale = new, stale

    def check_budget(self):
        center_dir, data, new = self.center_dir, self.data, self.new
        cur = sc.read_md(center_dir)
        clean = cur is None or not cur.strip() or (sc.last_written(center_dir, data) and sc.sha(cur) == sc.last_written(center_dir, data))
        user_saved = not clean
        cap = sc.hub_cap(center_dir) or sc.HUB_CAP_LINES
        over = False
        if not clean:   # CapResort（LineCap）：你改過卷軸時本來只接尾；接尾會超過上限、或已有被上限擋下的單位 → 改走重排（Preserve 照舊）
            over = (any(_st.omit_kind(e) == "cap" for e in data["entries"])
                    or sc.nlines(cur) + sum(_ho.unit_cost(e, center_dir) for _, e in new) > cap)
        self.clean = clean
        self.cur, self.cap, self.over, self.user_saved = cur, cap, over, user_saved

    def describe_result(self, apply, force, resort, add, drop):
        center_dir, data, fresh = self.center_dir, self.data, self.fresh
        clean = self.clean or bool(resort) or bool(add) or bool(drop) or self.over   # --resort／展開（--add／--drop）：全量重排（Preserve：改過未送的單位與總回覆原文保留）
        # UserFreeze＋OneLayout：
        # ① 你 FREEZE_S 內存過檔／送出（看／改卷軸中）且非明確要求（--resort／展開／--force）→ 完全不動檔，新單位留正本，送出後一次重排；
        # ② 其餘一律只走重排（Preserve：你改過未送的字與總回覆原位保留），不再接尾 → 中心卷軸只剩一種版面。
        # 凍結只剩 scroll_store.FREEZE_S 一個常數（I49 S4：刪 hub_body 自己的 EditFreeze 1800 秒）。
        freeze = _st.freeze_now(center_dir, data, self.cur, apply, force, resort or add or drop or fresh)   # UserFreeze／ReplyOnly（I43）／DraftHold（i17：你有草稿 → 只更新帳本）
        clean = True
        self.freeze = freeze
        self.res = _hub_res(self.name, center_dir, data, self.rows, self.specs, self.man, self.want,
                            self.new, self.stale, self.cap, self.cur, self.over, self.user_saved, apply, clean,
                            self.answered, self.answer_once, self.gap_by, self.reopened)

    def preview(self):
        fresh, data, want, cap = self.fresh, self.data, self.want, self.cap
        skipped, res = self.skipped, self.res
        if fresh:   # 乾跑：點名恆收（NamedFirst），只差查無原檔
            rows_ = _hc.manual_report(fresh, [_st.as_drawn(e) for e in data["entries"]] + [_st.as_drawn(e) for _, e in want], cap,
                                      skipped)
            res["manual_report"], res["line"] = rows_, _hc.manual_line(rows_)
        return res

    def drop_answered(self):
        answered, routed = self.answered, self.routed
        by_acs = {}
        for e in answered:
            by_acs.setdefault(e["acs"], []).append(e["uid"])
        for a_, us in by_acs.items():
            dr = _hr.drop_child(a_, us, True)
            if dr.get("deferred"):
                routed[a_] = sorted(set(routed.get(a_) or []) | set(dr["deferred"]))

    def sync_cards(self):
        data, want = self.data, self.want
        rank, first = {k_e[1]["uid"]: k_e[0] for k_e in want}, {x["uid"]: x for _, x in reversed(want)}
        sig0 = {e["uid"]: _ho._sig(e) for e in data["entries"]}   # 中心註記原狀（未變的單位重排時沿用現文，不重渲染）
        for e in data["entries"]:   # 既有子卡單位：同步卡名／區（卡序可能變）
            if e.get("hub") and e["uid"] in rank:
                w = first[e["uid"]]
                e["hub"].update(card=w["hub"]["card"], repo=w["hub"]["repo"], zone=w["hub"]["zone"],
                                basis=w["hub"].get("basis"), manual=w["hub"].get("manual"), para_fold=w["hub"].get("para_fold"))   # ParaFold
                e["hub"].pop("once_rows", None)   # DecisionOnce 摺列改記在單位頂層（scroll_visible._annotate）
        by_uid0 = {e["uid"]: e for e in data["entries"]}
        self.rank, self.sig0, self.by_uid0 = rank, sig0, by_uid0

    def record_frozen(self):
        data, new, res = self.data, self.new, self.res
        center_dir, edited0 = self.center_dir, self.edited0
        for _, e in new:   # 新單位只進正本（未渲染），下一次重排畫到該卡位置
            data["seq"] = int(data.get("seq") or 0) + 1
            e["seq"], e["rendered"] = data["seq"], False
            data["entries"].append(e)
        res["mode"], res["why"] = "frozen", "user_edited"   # 不算「沒寫進去要重試」：佇列不再每 30 秒空轉，送出時一次重排
        res["arrived"] = sum(1 for e in data["entries"] if _st.to_draw(e)
                             and e.get("group") != "待批") + __import__("drive_link").pending(data, center_dir, edited0)   # WriteMoment：有新單位待畫、或畫面上的雲端連結剛作廢 → 呼叫端請求 report 時機

    def resort(self):
        return _hub_resort(self.by_uid0, self.cap, self.cards_file, self.center_dir, self.cur, self.data,
                           self.edited0, self.name, self.new, self.protect, self.rank, self.res, self.sig0,
                           self.specs, self.stale)

    def save(self):
        center_dir, data, res = self.center_dir, self.data, self.res
        fresh, cap, skipped = self.fresh, self.cap, self.skipped
        meta, name, rows, routed = self.meta, self.name, self.rows, self.routed
        if fresh:   # ExpandWhy：每個點名顯示幾塊／沒顯示的原因（不再「回 ok 卻沒出現」）
            res["manual_report"] = _hc.manual_report(fresh, data["entries"], cap, skipped)
            res["line"] = _hc.manual_line(res["manual_report"]) + _hs._hint_line(_hs.gap_hint(center_dir, [r["kind"] for r in res["manual_report"]
                                                                                    if r.get("kind")]))
        meta.update(name=name, cards=rows, routed_pending=routed, updated=sc.now_iso())
        data["hub"] = meta
        sc.save(center_dir, data)
        res["child_pending"] = sum(len(v) for v in routed.values())   # WriteQueue：子卷軸還沒清完 → 佇列再跑一次
        return res


def _hub_body(center_dir, name, center_arg, apply=False, force=False, cards_file=None, add=None, drop=None, resort=False):
    if add and not force:
        why = cross_hub_guard(center_dir, name, add, cards_file)
        if why:
            return {"result": "拒絕", "hub": name, "center": center_dir.name, "why": why, "mode": "rejected", "apply": bool(apply)}
    with sc.scroll_lock(center_dir, apply):
        s = _HubState(center_dir, name, cards_file)
        s.gather(apply, force, add, drop)
        s.protect_entries()
        s.count_gaps_and_clear_folds()
        s.reconcile_entries()
        s.check_budget()
        s.describe_result(apply, force, resort, add, drop)
        if not apply:
            return s.preview()
        freeze, data, res = s.freeze, s.data, s.res
        why = None if (force or freeze == "draft") else sc.hold(center_dir, data)   # DraftHold 凍結照收新單位進正本，不因安靜期整輪作廢
        if why:   # 擴充編輯中／QuietGuard 安靜期（使用者 20 秒內存過檔）→ 延後到下一次彙整
            res["mode"], res["why"] = "deferred", why
            return res
        s.drop_answered()
        s.sync_cards()
        if freeze:
            s.record_frozen()
        else:   # OneLayout：不凍結即全量重排（舊接尾路徑 _hub_append 自 clean=True 起已是死碼，I49 S7 刪除）
            _done, _val = s.resort()
            if _done:
                return _val
        return s.save()


def _same_render(text, e, center_dir):
    """MissingOut：舊佔位塊不沿用現文。DisplayRefresh（個人中心 19:16「⚖️ 待裁：⚠️ 要你決定：」殘留）：沒改過的已畫塊，
    現在的機器渲染與當初畫的（body_sha）相同才沿用現文；顯示層規則改了（六類標籤、完整編號）→ 依正本重畫。判不出 → 沿用。"""
    if sc.MISSING_BODY.strip() in text:
        return False
    try:
        return not e.get("body_sha") or sc.section(e, center_dir)[1] == e["body_sha"]
    except Exception:  # noqa: BLE001
        return True
