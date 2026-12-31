"""sv_goal.py — session_views 拆分模組：GoalFreshLaw（261124）＋GoalBudgetLaw（261130 推翻 RelayGoalLaw）＋
GoalAppendLaw／StandingGoalLaw 卡端接點（RELAY.json goal／goal_turn／goal_log／goal_budget）；中心帳本正本見 goal_ledger.py。

內部模組：經 sv_relay 置底匯入再由 session_views facade re-export。
"""
import json
import re
import sys
import uuid
from pathlib import Path


def goal_budget(st, cfg=None):
    """RELAY.json `goal_budget` → {estimate, granted, used, total, left}；estimate 缺 → relay.max_auto（L0＝5）。"""
    gb = dict((st or {}).get("goal_budget") or {})
    def _i(v, d=0):
        try:
            return int(v)
        except (TypeError, ValueError):
            return d
    est = gb.get("estimate")
    dflt = relay_cap(cfg if cfg is not None else load_config(None))
    est_v = dflt if est is None else _i(est, dflt)
    granted, used = _i(gb.get("granted")), _i(gb.get("used"))
    return {"estimate": est_v, "granted": granted, "used": used, "total": est_v + granted,
            "left": max(est_v + granted - used, 0), "estimated": est is not None,
            **({"basis": gb["basis"]} if "basis" in gb else {})}


def _gl():
    """goal_ledger（中心監看帳本）延遲載入；載入失敗 → None（卡端照常運作，hub_ledger: none）。"""
    try:
        import goal_ledger
        return goal_ledger
    except Exception:  # noqa: BLE001
        return None


def _gl_call(name, *a, **k):
    gl = _gl()
    if gl is None:
        return {"hub_ledger": "none"}
    try:
        return getattr(gl, name)(*a, **k)
    except Exception as e:  # noqa: BLE001 — 帳本失敗不擋卡端收尾
        return {"hub_ledger": "錯誤：%s" % e}


def _goal_estimator():
    try:
        import goal_estimate
        return goal_estimate
    except Exception:  # noqa: BLE001 — 估算模組是選用依賴
        return None


GOAL_BUDGET_RE = re.compile(r"^\s*\+\s*goal-budget\s*[:：]\s*(\d+)\s*(?:[（(].*)?$", re.I | re.M)


def goal_budget_line(src):
    """T1 草稿 `+ goal-budget: N`（新目標首次估次）→ N｜None。多行取最後一行。"""
    ms = GOAL_BUDGET_RE.findall(src or "")
    return int(ms[-1]) if ms else None


# GoalFreshLaw（261124 中心交辦 573）：goal 是接續鏈的主目標，必須跟著使用者最新交辦走。
# 不變式只有一條：goal 非空 ⇒ goal_turn ≥ 最新使用者 writer turn；否則開發端收工（develop-close）前必須在 T1 寫一行
#   + goal: {新目標}｜+ goal: 維持｜+ goal: 清空（達成）
# 腳本據此改 RELAY.json（goal／goal_turn／goal_log），沒寫就擋在寫 turn 之前（不會產生重複 turn）。
GOAL_LINE_RE = re.compile(r"^\s*\+\s*goal\s*[:：]\s*(.+?)\s*$", re.I | re.M)
GOAL_KEEP_RE = re.compile(r"^(維持|不變|keep|同上)(?:[（(：:\s].*)?$", re.I)
GOAL_CLEAR_RE = re.compile(r"^(清空|達成|已達成|clear|done)(?:[（(：:\s].*)?$", re.I)
GOAL_APPEND_RE = re.compile(r"^(?:追加|append|\+)\s*[:：]?\s*(.+)$", re.I)   # GoalAppendLaw（261130）：相關追加交辦併進執行目標
GOAL_LOG_MAX = 20


def goal_line(src):
    """T1 草稿的 + goal: 行 → ("set", 文字)｜("append", 子目標)｜("keep", None)｜("clear", 理由)｜None。多行取最後一行。
    「維持」只是 T1 動作語法（goal 不變），不是帳本狀態。"""
    ms = GOAL_LINE_RE.findall(src or "")
    if not ms:
        return None
    v = ms[-1].strip()
    if GOAL_KEEP_RE.match(v):
        return ("keep", None)
    if GOAL_CLEAR_RE.match(v):
        return ("clear", v)
    m = GOAL_APPEND_RE.match(v)
    if m and m.group(1).strip():
        return ("append", m.group(1).strip())
    return ("set", v)


def goal_status(acs_dir, ledger=False):
    """→ {goal, goal_turn, anchor, stale, hint, budget}（ledger=True 另帶中心帳本 state／kind／hub_ledger）。
    stale＝goal 非空且最新使用者 writer turn 晚於 goal 最後確認的 turn（舊 RELAY.json 無 goal_turn 視為未確認）。"""
    st = relay_load(acs_dir)
    g = relay_goal_override(st)
    lu = last_user_writer(acs_dir)
    try:
        gt = int(st.get("goal_turn")) if st.get("goal_turn") is not None else None
    except (TypeError, ValueError):
        gt = None
    stale = bool(g) and (gt is None or lu > gt)
    out = {"goal": g or None, "goal_turn": gt, "anchor": lu, "stale": stale}
    if g:
        b = goal_budget(st)
        out["budget"] = {k: b[k] for k in ("estimate", "granted", "used", "left")}
    if ledger:
        gl = _gl()
        loc, e = gl.entry_of(acs_dir) if gl else (None, None)
        out["hub_ledger"] = loc["path"] if loc else "none"
        if e:
            out.update(state=e.get("state"), kind=e.get("kind"))
            if not g and e.get("goal"):
                out["ledger_goal"] = e.get("goal")
    if stale:
        out["hint"] = ("使用者在 turn %03d 有新交辦，晚於 goal 最後確認點（%s）：收工前在 T1 寫一行「+ goal: 新目標」"
                       "或「+ goal: 維持」或「+ goal: 清空（達成）」" % (lu, "%03d" % gt if gt is not None else "從未確認"))
    if ledger and g and gl:
        error = gl.binding_error(acs_dir)
        if error:
            out["hint"] = "；".join(x for x in (out.get("hint"), error) if x)
    return out


def goal_apply(acs_dir, op, now=None, budget=None, ledger=True, source=None, receipt=None, estimate_task=None, budget_why=None):
    """依 goal_line（＋goal_budget_line）改 RELAY.json → {result: set｜kept｜cleared｜noop, goal, old, budget?, hint?}；
    ledger=True 同步中心帳本（set→running、clear→achieved-unconfirmed 不刪）與 hub cards Goal 欄（GoalLedgerLaw）。"""
    with relay_lock(acs_dir):
        st = relay_load(acs_dir)
        if receipt and receipt["relay"] != (st.get("goal"), st.get("goal_turn")):
            return {"result": "refused", "why": "GoalCheckGate：驗收期間目標變動，請重試", "goal": st.get("goal")}
        return _goal_apply(acs_dir, op, now, budget, ledger, source, st, (receipt or {}).get("expected"), estimate_task, budget_why)


def _budget_update(acs_dir, st, kind, old, budget, ledger):
    """清空只收起目標。未確認前重設沿用舊帳，含舊版清空時只留在封存條目的額度。"""
    gb = dict(st.get("goal_budget") or {})
    if kind == "clear":
        return gb, False
    hub = relay_hub(acs_dir)
    if ledger and kind == "set" and not old and not gb:
        _, prev = _gl().entry_of(acs_dir)
        if prev and prev.get("state") == "achieved-unconfirmed":
            gb = dict(prev.get("budget") or {})
            if hub and hub_kind(read_session_fm(acs_dir)) == "temp":
                hub = st["goal_hub"] = False
    if kind == "set" and not old and (hub or not gb or _gl_call("hub_developer", acs_dir) is True):   # 換題（有舊目標）不重置
        st["goal_hub"] = hub
        return {"estimate": budget, "granted": 0, "used": 0}, False
    if budget is not None:
        first = gb.get("estimate") is None and not gb.get("granted") and not gb.get("used")
        if hub or first or _gl_call("hub_developer", acs_dir) is True:
            gb["estimate"] = budget
        elif budget != gb.get("estimate"):
            return gb, True
    return gb, False


def _estimate_basis(acs_dir, gb, task, bind, why, ignored):
    estimator = _goal_estimator()
    data = estimator.safe_calculate(acs_dir, task=task) if estimator else {}
    hint = estimator.hint(data) if estimator else ""
    basis = {k: data.get(k) for k in ("open", "rate", "suggested")}
    if bind and ignored:
        existing = gb.get("basis") or basis
        gb["basis"] = {"adopted": goal_budget({"goal_budget": gb})["estimate"], "why": "沿用既有續開估值", **existing}
    elif bind:
        n = gb["estimate"]
        if not why:
            if n == data.get("suggested"):
                why = "採用歷史估算" + hint
            elif hint:
                why = f"綁定時指定 {n} 次" + hint
            else:
                why = f"人工初估 {n} 次（{data.get('why') or '無法載入續開估算模組'}）"
        gb["basis"] = dict(basis, adopted=n, why=why.strip())
    elif estimator:
        gb.setdefault("basis", basis)
    return hint


def _goal_apply(acs_dir, op, now, budget, ledger, source, st, expected, estimate_task=None, budget_why=None):
    from datetime import datetime
    if st.get("pending"):
        return {"result": "refused", "why": "請先重試未完成的續開"}
    old = relay_goal_override(st) or None
    if not op and budget is not None and old:
        op = ("keep", None)   # 只改估計：+ goal-budget: N 單獨一行
    if not op:
        return {"result": "noop"}
    kind, val = op
    if ledger and old and kind in ("set", "append") and _gl_call("ended_relay_goal", acs_dir, st) is True:
        old = None
    lu = last_user_writer(acs_dir)
    ts = now or datetime.now().astimezone().isoformat(timespec="seconds")
    if kind == "keep" and not old:
        return {"result": "noop", "goal": None, "old": None}
    if kind == "append":   # GoalAppendLaw：相關追加 → goal 文字＝舊＋「；」＋子目標（無舊 goal＝新設），額度不重置
        if old:
            val = "%s；%s" % (old, val) if val not in old.split("；") else old
        else:
            kind = "set"
    if kind == "set" and val == old:
        kind = "keep"
    if ledger and kind == "set" and not old:
        error = _gl_call("binding_error", acs_dir)
        if error:
            return {"result": "refused", "why": str(error), "hub_ledger": "none"}
    gb, ignored = _budget_update(acs_dir, st, kind, old, budget, ledger)
    estimate_hint = ""
    if kind == "set" and not old:
        estimate_hint = _estimate_basis(acs_dir, gb, estimate_task, source == "goal" and budget is not None,
                                        budget_why, ignored)
    old_version = st.get("goal_version")
    if kind == "clear":
        for k in ("goal", "goal_turn", "goal_version"):
            st.pop(k, None)
    else:
        if kind in ("set", "append"):
            st["goal"] = val
            if val != old:
                st["goal_version"] = uuid.uuid4().hex
        st["goal_turn"] = lu
        st["goal_budget"] = dict({"estimate": None, "granted": 0, "used": 0}, **gb)
    log = list(st.get("goal_log") or [])
    log.append({"ts": ts, "turn": lu, "op": kind, "goal": val if kind != "keep" else None, "old": old if kind != "keep" else None})
    st["goal_log"] = log[-GOAL_LOG_MAX:]
    standing = kind == "clear" and _gl_call("is_standing", acs_dir) is True
    if standing:   # StandingGoalLaw：常設型執行目標不因單次交辦完成而清，只記子目標完成
        st["goal"], st["goal_turn"] = old, lu
        if old_version:
            st["goal_version"] = old_version
        st["goal_budget"] = dict({"estimate": None, "granted": 0, "used": 0}, **gb)
        st["goal_log"][-1]["op"] = "sub-done"
    if kind != "clear":
        _atomic_write(Path(acs_dir) / RELAY_FILE, json.dumps(st, ensure_ascii=False, indent=1) + "\n")
    out = {"result": {"set": "set", "append": "appended", "keep": "kept", "clear": "cleared"}[kind], "goal": st.get("goal"),
           "old": old}
    if standing:
        out.update(result="sub-done", hint="常設型執行目標（standing）：本次交辦完成只記子目標，目標本體續行")
        kind = "keep"
    if kind != "clear":
        b = goal_budget(st)
        out["budget"] = {k: b[k] for k in ("estimate", "granted", "used", "left")}
        if ignored:
            out["hint"] = "已有執行目標額度，保留原估與已用次數，只有中心開發端可調整"
        elif kind == "set" and not old and budget is None and not b["estimated"] and not b["used"] and not b["granted"]:
            out["hint"] = ("新執行目標未給額度：用預設 %d 次（relay.max_auto）；可在首次續開前用 T1 初估「+ goal-budget: N」"
                           % b["estimate"]) + estimate_hint
    if ledger:
        out = _sync_goal(acs_dir, st, kind, gb, old, lu, val, now, source, out, expected,
                         old_version if kind == "clear" else st.get("goal_version"))
    if out["result"] in ("cleared", "sub-done"):
        _atomic_write(Path(acs_dir) / RELAY_FILE, json.dumps(st, ensure_ascii=False, indent=1) + "\n")
    return out


def _sync_goal(acs_dir, st, kind, gb, old, lu, val, now, source, out, expected, goal_version):
    src_b = gb if kind == "clear" else st.get("goal_budget") or {}
    lb = dict({k: src_b.get(k) for k in ("estimate", "granted", "used")}, estimate=goal_budget({"goal_budget": src_b})["estimate"])
    if "basis" in src_b:
        lb["basis"] = src_b["basis"]
    if kind == "clear" or expected is not None:
        try:
            r = _gl().on_goal(acs_dir, kind, old, lu, lb, why=val if kind == "clear" else None,
                              now=now, source=source, expected=expected, goal_version=goal_version)
        except Exception as exc:
            return {"result": "refused", "why": str(exc), "goal": old}
    else:
        r = _gl_call("on_goal", acs_dir, kind, st.get("goal") or old, lu, lb, now=now, source=source,
                     goal_version=goal_version)
    out["hub_ledger"] = r.get("hub_ledger")
    if r.get("monitors_ended"):
        out["monitors_ended"] = r["monitors_ended"]
    if r.get("supervise_notice"):
        out["supervise_notice"] = r["supervise_notice"]
    if r.get("hint"):
        out["hint"] = "；".join(x for x in (out.get("hint"), r["hint"]) if x)
    if r.get("state"):
        out["state"] = r["state"]
    return out


def _achieve_gate(acs_dir, receipt=None):
    """T1 落檔前預檢，實際轉態仍核對當下判準。"""
    try:
        import goal_guard
        goal_guard.preflight(acs_dir, receipt)
    except RuntimeError as e:
        return str(e)
    except Exception as e:
        return "GoalCheckGate：驗收執行錯誤（%s）" % e


def goal_gate(acs_dir, src, receipt=None):
    """develop-close 寫 turn 前：stale 且草稿無 + goal: 行 → 錯誤訊息；否則 None。"""
    op = goal_line(src)
    if op:
        return _achieve_gate(acs_dir, receipt) if op[0] == "clear" else None
    gs = goal_status(acs_dir)
    return ("GoalFreshGate：" + gs["hint"]) if gs["stale"] else None


def goal_plan(acs_dir, st, cfg, lu, ledger=True, cap=None):
    """relay_plan 用 → (goal, budget|None, 帳本卡住狀態|None)。中心帳本正本：awaiting-decision／closed-incomplete／stopped
    且使用者未再介入（最新使用者 writer ≤ state_turn）→ 卡住；budget-exhausted 只由次數判（一般卡用完即停）。"""
    goal = relay_goal_override(st)
    gb = goal_budget(st, cfg) if goal else None
    block = None
    if ledger:
        gl = _gl()
        try:
            _, e = gl.entry_of(acs_dir) if gl else (None, None)
        except Exception:  # noqa: BLE001
            e = None
        if e and e.get("state") in gl.BLOCK_STATES and e.get("state") != "budget-exhausted":
            stt = e.get("state_turn")
            if stt is None or lu <= int(stt):
                block = e.get("state")
    return goal, gb, block, (gb["total"] if gb else cap)


def goal_out(gb):
    return {"budget": {k: v for k, v in gb.items() if k in ("estimate", "granted", "used", "left", "basis")}} if gb else {}


def goal_reason(goal, gb, block, cap=1):
    """goal-state ≻ budget-exhausted ≻ off（cap≤0）；皆非 → None（交回 relay_plan 判 cap／no_progress）。"""
    if cap is not None and cap <= 0 and not goal:
        return "off"
    if block:
        return "goal-state"
    if goal and gb["used"] >= gb["total"]:
        return "budget-exhausted"
    return None


def goal_used(st, budget, extend):
    """只計算收據要寫的絕對值，鏡像與發布由 sv_relay_commit 處理。"""
    gb = dict(st.get("goal_budget") or {})
    gb.update(used=budget["used"] + 1, granted=budget["granted"] + int(bool(extend)))
    gb.setdefault("estimate", None)
    return gb


def cmd_relay_goal(args):
    """GoalFreshLaw：查／改 ACS 主目標（無 --set／--keep／--clear＝查）；改動須 --apply。"""
    try:
        acs_dir = acs_dir_of(args.acs)[0]
        require_acs_dir(acs_dir)
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2
    if getattr(args, "grant", None):   # GoalBudgetLaw：中心開發端加開 N 次（正本 goal_ledger.grant，記帳）
        gl = _gl()
        if gl is None:
            print("錯誤：goal_ledger 載入失敗")
            return 2
        try:
            return _emit(gl.grant(args.acs, args.grant, args.why or "中心加開", apply=args.apply)) or 0
        except (RuntimeError, ValueError) as e:
            print("錯誤：%s" % e)
            return 2
    op = ("set", args.set.strip()) if args.set else ("keep", None) if args.keep else ("clear", "clear") if args.clear else None
    if op is None or not args.apply:
        return _emit(dict(goal_status(acs_dir, ledger=True), result="status" if op is None else "dry-run", op=op and op[0])) or 0
    import goal_guard
    if not goal_guard.current_seat(acs_dir, "develop") and _gl_call("hub_developer", acs_dir) is not True:
        _emit({"result": "refused", "why": "只有本卡或所屬中心開發端可改執行目標"})
        return 2
    result = goal_apply(acs_dir, op, budget=args.budget)
    _emit(dict(result, status=goal_status(acs_dir, ledger=True)))
    return 2 if result["result"] == "refused" else 0


def add_relay_goal_parser(sub):
    p = sub.add_parser("relay-goal", help="GoalFreshLaw／GoalBudgetLaw：查／改執行目標 goal（--set｜--keep｜--clear｜--grant N；預設查）")
    p.add_argument("acs"); g = p.add_mutually_exclusive_group()
    g.add_argument("--set"); g.add_argument("--keep", action="store_true"); g.add_argument("--clear", action="store_true")
    g.add_argument("--grant", type=int, help="中心開發端加開 N 次續開額度（同 goal_ledger.py grant）")
    p.add_argument("--budget", type=int, help="新目標初估，中心開發端可搭配 --keep 覆寫"); p.add_argument("--why")
    p.add_argument("--apply", action="store_true"); p.set_defaults(fn=cmd_relay_goal)


GOAL_SUGGEST_KEY = "+ 執行目標建議："
GOAL_SUGGEST_LINE = GOAL_SUGGEST_KEY + "%s（%s；收件開發端判相關性定案：相關寫 `+ goal: 追加 …`，不相關不動）"


def goal_suggest_mark(src, acs_dir, segs, row):
    """GoalMountLaw 送件端（261130 028 後置①）：中心（正式／臨時）送子卡 → 末段附 goal_ledger.suggest 建議 set｜append｜none、row.goal_suggest；
    非中心來源／自送／已附建議／載入失敗 → segs 原樣（不擋送件）。"""
    if not src or split_target(src)[1] == acs_dir.name or any(GOAL_SUGGEST_KEY in x for x in segs):
        return segs
    try:
        if not hub_kind(read_session_fm(acs_dir_of(src)[0])) or _gl() is None:
            return segs
        gs = _gl().suggest(acs_dir, "\n".join(segs))
    except Exception:  # noqa: BLE001
        return segs
    row["goal_suggest"] = gs["goal"]
    return segs[:-1] + [segs[-1].rstrip("\n") + "\n" + GOAL_SUGGEST_LINE % (gs["goal"], gs["why"]) + "\n"]


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
from sv_config import load_config  # noqa: E402
from sv_cards_write import _atomic_write  # noqa: E402
from sv_notify_state import acs_dir_of, read_session_fm, require_acs_dir, split_target  # noqa: E402
from sv_modes import hub_kind  # noqa: E402
from sv_busy import _emit  # noqa: E402
from sv_relay import (  # noqa: E402
    RELAY_FILE, last_user_writer, relay_cap, relay_goal_override, relay_hub, relay_load, relay_lock,
)
