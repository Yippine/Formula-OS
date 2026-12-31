#!/usr/bin/env python3
"""scroll_events.py — 卷軸單位事件帳（UnitEventLog）。
擁有者：卡 260101-demo-0e386e。

業界做法＝event sourcing／audit log：append-only 事件帳是真相，「出現幾次、最後何時出現、現在什麼狀態」都是從事件推導的 view。
取代 scroll_store 的 `landed_count` 計數（舊值第一次存檔時轉成 `seed` 事件，之後欄位移除）。

檔：`{卷軸名}-events.ndjson`（預設 SCROLL-events.ndjson），每列一事件：
  {ts, uid, ev, from?, to?, why?, op, via?, n?, of?, sim?, ...}
  ev ∈ add（新單位落帳）｜state（狀態轉移，來自 scroll_state.transition 的 trail）｜landed／unlanded（閱讀面落地／沒落地）｜
       sent（送出：回覆／已閱／雜湊命中…，why＝how）｜gone（移出正本，非送出）｜pin／unpin（你指定展開＝置頂／撤銷）｜
       seed（舊 landed_count 遷移）｜rollup（輪替摺疊）｜para_judge／para_verdict／para_tune（近似判斷記帳，hub_para）
  via＝bypass：存檔時發現 state 變了卻沒有經 transition 的 trail（旁路，稽核用；正常流程應為 0）。
  op＝觸發操作：with op("ledger:hide") 明示；未明示時取指令列（例 "scroll consume"）。

寫入時機（不另開寫盤點）：transition 把事件疊在單位的暫存鍵 `_ev`、note_landed／mark_sent 疊在 data 的 `_ev`，
scroll_store.save → scroll_state.settle → flush() 一次 append；乾跑（不存檔）不留帳。檔案寫入一律經 scroll_store（I44 單一寫入口）。
保留期／輪替（RetentionLaw）：檔案 > MAX_BYTES 或最舊事件 > KEEP_DAYS 天 → 較舊的一半摺成每單位一列 rollup（出現次數、首末出現、末狀態），
未結案的近似判斷與最後一次門檻調整原樣保留；推導 view 跨輪替不失真。"""
import contextlib
import json
import os
import sys
import time
from pathlib import Path

MAX_BYTES = 512 * 1024
KEEP_DAYS = 30
EV_KEY = "_ev"          # 暫存鍵（單位與 data 皆用；settle 時清掉，不落盤）
SNAP_KEY = "_ev0"       # 載入當下快照 {uid: [state, manual]}（旁路稽核、pin 差異、移出偵測）
ROLLUP_DAYS = 90        # 摺疊列（rollup）最後出現超過此天數 → 丟棄（單位早已離開卷軸）
_OP = []
_VIEW = {}
_AGED = set()


def path_of(acs_dir):
    import scroll_store as _store
    return _store.ledger_path(acs_dir, _store.JSON_NAME.replace(".json", "-events.ndjson"))


@contextlib.contextmanager
def op(name):
    """標記觸發操作（巢狀取最內層）。"""
    _OP.append(name)
    try:
        yield
    finally:
        _OP.pop()


def cur_op():
    if _OP:
        return _OP[-1]
    av = [Path(sys.argv[0]).stem] + [a for a in sys.argv[1:3] if not a.startswith("-")]
    return " ".join(av)[:60]


def _now():
    return int(time.time())


def rec(uid, ev, **kw):
    r = {"ts": _now(), "uid": uid, "ev": ev, "op": cur_op()}
    r.update({k: v for k, v in kw.items() if v is not None})
    return r


# ---------------------------------------------------------------- 收集（純記憶體）
def trail(e, frm, to, rule=None, why=None):
    """scroll_state.transition 唯一呼叫：狀態轉移事件疊在單位暫存鍵。"""
    e.setdefault(EV_KEY, []).append(rec(e.get("uid"), "state", **{"from": frm or "pending", "to": to, "why": rule, "reopen": why}))


def push(data, uid, ev, **kw):
    data.setdefault(EV_KEY, []).append(rec(uid, ev, **kw))


def landed(data, ids, ev="landed"):
    for i in sorted(ids or ()):
        push(data, i, ev)


def sent(data, gone, how=None, actor=None, quote=None):
    """mark_sent 呼叫：送出的單位離開正本前，把它們的 trail 與 sent 事件移到 data（how＝怎樣算已閱；actor／quote＝誰按的、你的原話，scroll_exit）。"""
    how = how or {}
    for e in gone:
        data.setdefault(EV_KEY, []).extend(e.pop(EV_KEY, None) or [])
        push(data, e.get("uid"), "sent", why=how.get(e.get("uid")) or "reply", actor=actor, quote=(quote or "")[:300] or None)


def gone(data, removed, why="prune"):
    for e in removed:
        data.setdefault(EV_KEY, []).extend(e.pop(EV_KEY, None) or [])
        push(data, e.get("uid"), "gone", why=why)


def on_load(data):
    """scroll_store.load 呼叫：磁碟上的狀態快照（之後存檔時比對）。"""
    data[SNAP_KEY] = {e.get("uid"): [e.get("state"), pinned(e)] for e in data.get("entries") or [] if e.get("uid")}


def pinned(e):
    """你指定展開（中心自己單位 manual＝選擇器；子卡副本 hub.basis=manual，選擇器在 hub.manual）→ 選擇器｜None。"""
    hb = e.get("hub") or {}
    return e.get("manual") or (hb.get("manual") or "manual" if hb.get("basis") == "manual" else None)


# ---------------------------------------------------------------- 落帳（scroll_state.settle 呼叫）
def _entry_events(e, snap):
    evs = e.pop(EV_KEY, None) or []
    u = e.get("uid")
    old = (snap or {}).get(u)
    if old is None and snap is not None:
        evs.insert(0, rec(u, "add", to=e.get("state"), why=e.get("state_why")))
    elif old is not None:
        if old[0] and old[0] != e.get("state") and not any(x.get("ev") == "state" for x in evs):
            evs.append(rec(u, "state", via="bypass", why=e.get("state_why"), **{"from": old[0], "to": e.get("state")}))
        now = pinned(e)
        if bool(old[1]) != bool(now):
            evs.append(rec(u, "pin" if now else "unpin", why=now or old[1]))
    return evs


def collect(data, acs_dir=None):
    """→ 本次要落帳的事件（並清掉暫存鍵、遷移 landed_count）。"""
    snap = data.pop(SNAP_KEY, None)   # None＝這份 data 不是從 load 來（不判新增／移出）
    out = []
    for u, n in sorted((data.pop("landed_count", None) or {}).items()):   # 舊計數 → seed（legacy，只此一次）
        out.append(rec(u, "seed", n=int(n or 0), legacy=True))
    live = set()
    for e in data.get("entries") or []:
        live.add(e.get("uid"))
        out.extend(_entry_events(e, snap))
    pend = data.pop(EV_KEY, None) or []
    noted = {x.get("uid") for x in pend if x.get("ev") in ("sent", "gone")}
    out.extend(pend)
    for u in sorted(set(snap or ()) - live - noted):
        out.append(rec(u, "gone", via="diff"))
    if acs_dir is not None and _is_hub(acs_dir):   # ParaTune（hub_para）：近似判斷、展開／略過回饋、到量調門檻
        import hub_para
        out.extend(hub_para.feedback(acs_dir, out))
    return out


def _is_hub(acs_dir):
    import hub_para
    if hub_para.key(acs_dir) in hub_para.PENDING:
        return True
    try:
        import scroll_flush
        return scroll_flush.hub_cap(acs_dir) is not None
    except Exception:  # noqa: BLE001
        return False


def flush(data, acs_dir):
    """settle 尾端：事件 append 進事件帳（經 scroll_store），必要時輪替。任何失敗不擋存檔（暫存鍵一律清掉，不落盤）。→ 筆數"""
    try:
        evs = collect(data, acs_dir)
        if not evs or acs_dir is None:
            return 0
        import scroll_store as _store
        p = path_of(acs_dir)
        _store.append_lines(p, (json.dumps(x, ensure_ascii=False) + "\n" for x in evs))
        _VIEW.pop(str(p), None)
        if str(p) not in _AGED or os.path.getsize(p) > MAX_BYTES:   # 過期檢查每程序每檔一次；超量隨時
            _AGED.add(str(p))
            rotate(acs_dir)
        return len(evs)
    except Exception:  # noqa: BLE001 — 事件帳失敗不擋正本存檔
        return 0
    finally:
        strip(data)


def strip(data):
    for k in (EV_KEY, SNAP_KEY):
        data.pop(k, None)
    for e in data.get("entries") or []:
        e.pop(EV_KEY, None)


# ---------------------------------------------------------------- 讀
def read(acs_dir):
    try:
        lines = path_of(acs_dir).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def _fold(rows):
    """事件 → 每單位 view {appeared, first, last, state, sent, pins}。"""
    units = {}
    for r in rows:
        u = r.get("uid")
        if not u:
            continue
        v = units.setdefault(u, {"appeared": 0, "first": None, "last": None, "st": None, "sent": None, "pins": 0})
        ev = r.get("ev")
        if ev == "rollup":
            v["appeared"] += int(r.get("n") or 0)
            v["first"] = v["first"] or r.get("first")
            v["last"] = r.get("last") or v["last"]
            v["st"] = r.get("state") or v["st"]
            v["pins"] += int(r.get("pins") or 0)
        elif ev == "seed":
            v["appeared"] += int(r.get("n") or 0)
        elif ev == "landed":
            v["appeared"] += 1
            v["first"] = v["first"] or r["ts"]
            v["last"] = r["ts"]
        elif ev in ("state", "add") and r.get("to"):
            v["st"] = r["to"]
        elif ev == "sent":
            v["st"], v["sent"] = "sent", r["ts"]
        elif ev == "pin":
            v["pins"] += 1
    return units


def view(acs_dir):
    """推導 view（依檔案大小＋mtime 快取）→ {uid: {...}}。"""
    p = path_of(acs_dir)
    try:
        st = p.stat()
        key = (st.st_size, st.st_mtime_ns)
    except OSError:
        return {}
    hit = _VIEW.get(str(p))
    if hit and hit[0] == key:
        return hit[1]
    v = _fold(read(acs_dir))
    _VIEW[str(p)] = (key, v)
    return v


def appeared(acs_dir, e, v=None):
    v = view(acs_dir) if v is None else v
    return max([(v.get(x) or {}).get("appeared", 0) for x in (e.get("uid"), e.get("alias")) if x] or [0])


def last_seen(acs_dir, e, v=None):
    v = view(acs_dir) if v is None else v
    ts = [(v.get(x) or {}).get("last") for x in (e.get("uid"), e.get("alias")) if x]
    ts = [t for t in ts if t]
    return max(ts) if ts else None


def history(acs_dir, uids):
    want = set(uids)
    return [r for r in read(acs_dir) if r.get("uid") in want]


# ---------------------------------------------------------------- 保留期／輪替
def _keep_raw(r, last_tune_ts, open_judge):
    ev = r.get("ev")
    if ev == "para_tune":
        return r["ts"] >= last_tune_ts
    if ev == "para_judge":
        return r.get("uid") in open_judge
    if ev == "para_verdict":
        return r["ts"] >= last_tune_ts
    return False


def _rollup(old):
    """較舊事件 → 每單位一列 rollup＋必須原樣保留的近似判斷帳。"""
    tunes = [r["ts"] for r in old if r.get("ev") == "para_tune"]
    last_tune = max(tunes) if tunes else 0
    verdict = {r.get("uid") for r in old if r.get("ev") == "para_verdict"}
    open_judge = {r.get("uid") for r in old if r.get("ev") == "para_judge"} - verdict
    keep = [r for r in old if _keep_raw(r, last_tune, open_judge)]
    roll = []
    for u, v in sorted(_fold([r for r in old if not r.get("ev", "").startswith("para_")]).items()):
        roll.append({"ts": v["last"] or _now(), "uid": u, "ev": "rollup", "n": v["appeared"], "first": v["first"],
                     "last": v["last"], "state": v["st"], "pins": v["pins"] or None, "op": "rotate"})
    return [{k: x for k, x in r.items() if x is not None} for r in roll] + keep


def rotate(acs_dir, now=None, force=False):
    """超過 MAX_BYTES 或最舊事件超過 KEEP_DAYS 天 → 舊的一半（與過期者）摺成 rollup。→ True＝有輪替。"""
    p = path_of(acs_dir)
    try:
        size = p.stat().st_size
    except OSError:
        return False
    rows = read(acs_dir)
    if not rows:
        return False
    cut_ts = (now or time.time()) - KEEP_DAYS * 86400
    raw = [r for r in rows if r.get("ev") != "rollup"]
    expired = [r for r in raw if r.get("ts", 0) < cut_ts]
    if not force and size <= MAX_BYTES and not expired:
        return False
    half = max(len(expired), len(raw) // 2) if (force or size > MAX_BYTES) else len(expired)
    old = [r for r in rows if r.get("ev") == "rollup" and (r.get("last") or r.get("ts", 0)) >= cut_ts - (ROLLUP_DAYS - KEEP_DAYS) * 86400]
    old += raw[:half]
    new = _rollup(old) + raw[half:]
    import scroll_store as _store
    _store.write_sidecar(p, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in new))
    _VIEW.pop(str(p), None)
    return True
