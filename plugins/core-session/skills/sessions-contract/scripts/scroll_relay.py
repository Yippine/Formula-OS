#!/usr/bin/env python3
"""scroll_relay.py — 送出後背景轉送（ReplyRelay）。擁有者：task 260101-demo-3d955a。

中心卷軸 /session-reply（CLI，WriteMoment reply）只做「計畫＋WAL＋剪塊＋中心 writer turn」：
  ① cut_first（consume 持 .scroll.lock）：每個子卡目標一筆待送紀錄（.scroll-outbox/relay/，fsync）→ 中心 WAL（只含中心區塊）
     → 送出單位標 sent → 剪塊 CAS 立即落地（scroll_store.cut_land reply 例外）；子卡單位記進 routed_pending（轉送前重排也不浮回）；
  ② after_reply（consume 結束、時機已落地）：補響鈴／重排紀錄 → 拉起單一背景 drainer；剪塊沒落地（你剛存檔）→ 在你最新版本上 GhostHeal；
  ③ drain（背景，.scroll-outbox.lock 非阻塞，單一 drainer）：子卡 writer turn＋清子卷軸＋callbacks → 響鈴 → 請求 report 時機重排 → prod 同步；
紀錄 {key＝rid/target/kind, status∈pending|done|dead, attempts, next_at, payload, result}。
冪等：收端寫 writer turn 前先找目標 turns 內帶同鍵標記（<!-- relay:{key}#{i} -->）的檔，有就沿用不重寫；callbacks 依 writer_turn 去重；
     子卷軸清除只清還在的單位；響鈴 10 分鐘去重。
失敗：退避重試（AICORE_SCROLL_RELAY_BACKOFF，預設 10,60,300 秒）用完 → dead：中心卷軸加一個「未送達」單位（原話全文＋重送指令），
     已送單位不回滾（optimistic UI 失敗回報）。觸發：consume、任一 report 請求（scroll_moment.request／fire）、relay CLI。"""
import argparse
import io
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import scroll_store as _store

BACKOFF = (10, 60, 300)
MAX_S = 900
DEFER = []   # 本程序已交背景的中心卷軸目錄（prod 補同步改由 drainer 做）
_ORDER = {"route": 0, "ring": 1, "relayout": 2, "prod": 3}


def backoff():
    raw = os.environ.get("AICORE_SCROLL_RELAY_BACKOFF")
    try:
        return tuple(float(x) for x in raw.split(",") if x.strip()) if raw else BACKOFF
    except ValueError:
        return BACKOFF


def proc_start():
    """本程序開跑時刻（/proc 起算；取不到用匯入時刻）——回傳 disk_ms 從「腳本開跑」算。"""
    try:
        tick = os.sysconf("SC_CLK_TCK")
        st = float(Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19]) / tick
        up = float(Path("/proc/uptime").read_text().split()[0])
        return time.time() - up + st
    except (OSError, ValueError, IndexError):
        return _T_IMPORT


_T_IMPORT = time.time()


def new_rid():
    return "%s-%d" % (datetime.datetime.now().strftime("%y%m%d-%H%M%S-%f"), os.getpid())


def _name(rec):
    return "%s~%02d-%s.json" % (rec["rid"], rec["n"], rec["kind"])


def put(tdir, rid, n, kind, target, payload):
    rec = {"rid": rid, "n": n, "kind": kind, "target": target, "key": "%s/%s/%s" % (rid, target, kind),
           "status": "pending", "attempts": 0, "next_at": 0, "created": time.time(), "payload": payload}
    _store.relay_save(tdir, _name(rec), rec)
    return rec


def load_all(tdir):
    out = []
    try:
        fs = sorted(_store.relay_dir(tdir).glob("*.json"))
    except OSError:
        return out
    for f in fs:
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return sorted(out, key=lambda r: (r["rid"], _ORDER.get(r["kind"], 9), r["n"]))


# ---------------------------------------------------------------- ① 送出端（consume 內，持 .scroll.lock）
def cut_first(tdir, data, text, plan, chat, acs_dir, role, to_develop, t0, ccs=None, relay=False, outbox=None, rl=None, quote=None):
    """WAL（每子卡一筆＋中心 WAL）→ 標 sent → 剪塊。relay=False（直呼 consume）＝舊流程：WAL 一整包、子卡由 consume 同步轉回。
    → (outbox, fc0, rl)；rl＝{id, rows[], kids{}}｜None。"""
    import scroll_extract as _ex
    import scroll_reply
    wal_plan = plan
    if relay and rl is None:
        rl = _enqueue_routes(tdir, plan, acs_dir, role, ccs)
        if rl and rl["kids"]:
            wal_plan = dict(plan, blocks=rl["center_blocks"])   # 子卡原話已各有一筆待送紀錄 → 中心 WAL 只留中心區塊（recover 不再把子卡原話塞進中心）
            _pend_mark(data, rl)
    if outbox is None:
        outbox = _ex.extract(tdir, data, wal_plan, chat or "", acs_dir, role, to_develop, quote)
    fc0 = scroll_reply.fast_clear(tdir, data, text, plan)
    fc0["since_cmd_ms"] = int((time.time() - t0) * 1000)
    if fc0["landed"]:
        fc0["disk_ms"] = int((time.time() - proc_start()) * 1000)   # 腳本開跑 → SCROLL.md 真寫盤
    return outbox, fc0, rl


def early_ok(plan0, fast, expect=None, data=None):
    """EarlyCut 可先剪：回覆／靜默送出、無標頭錯位；--fast 另須無補回、無待批 y（與 consume fast_held 同口徑）。"""
    if plan0.get("result") not in ("reply", "silent") or plan0.get("broken") or __import__("scroll_named_confirm").need(plan0, expect, data):
        return False
    return not (fast and (plan0.get("restored") or plan0.get("pending_done")))


def fc_view(res, fc0, rl):
    res["fast_clear"] = {k: fc0[k] for k in ("landed", "cut", "ms", "since_cmd_ms", "disk_ms") if k in fc0}
    if rl is not None:
        res["relay"] = {"id": rl["id"], "targets": [r["acs"] for r in rl["rows"]]}


def _enqueue_routes(tdir, plan, acs_dir, role, ccs):
    import scroll_hub
    import session_views as sv
    rid = new_rid()
    if not any(e.get("hub") or scroll_hub.kid_acs(e) for e in plan["reply_entries"] + plan["ack_entries"] + list(plan.get("ask_entries") or [])):
        return {"id": rid, "rows": [], "kids": {}, "center_blocks": plan["blocks"]}
    center, kids = scroll_hub.split_plan(plan)
    hub = Path(acs_dir).name if sv.hub_kind(sv.read_session_fm(acs_dir)) else None
    try:
        for n, (acs, p) in enumerate(sorted(kids.items())):
            put(tdir, rid, n, "route", acs, {"plan": p, "ccs": ccs, "inbox": role == "discuss", "hub": hub})
    except (OSError, TypeError, ValueError) as e:   # 寫不出待送紀錄 → 退回同步轉送（不剪子卡原話）
        _store.write_log(tdir, "relay_error", "enqueue", why=repr(e)[-200:])
        for n in range(len(kids)):
            _store.relay_drop(tdir, "%s~%02d-route.json" % (rid, n))
        return None
    rows = [{"acs": a, "card": p["card"], "reply": [e["uid"] for e in p["reply_entries"]],
             "ack": [e["uid"] for e in p["ack_entries"]], "ask": [e["uid"] for e in p.get("ask_entries") or []],
             "turns": [], "relay": "pending"} for a, p in sorted(kids.items())]
    return {"id": rid, "rows": rows, "kids": kids, "center_blocks": center["blocks"]}


def _pend_mark(data, rl):
    """轉送完成前，子卡單位記進中心 routed_pending：期間任何重排都不把它們聚合回來，並順手補清子卷軸（hub_body._hub_gather）。"""
    meta = data.get("hub") or {}
    rp = meta.get("routed_pending") or {}
    for r in rl["rows"]:
        rp[r["acs"]] = sorted(set(rp.get(r["acs"]) or []) | set(r["reply"] + r["ack"]))
    meta["routed_pending"] = rp
    data["hub"] = meta


def route_plan(acs_dir, plan, apply, ccs, role, rl):
    """consume 的回覆路由段：有待送紀錄 → 中心計畫＋對照行（背景轉送中）；否則照舊同步 route。→ (中心計畫, routed, 對照行, 延後清)"""
    import scroll_hub
    import session_views as sv
    if not any(e.get("hub") or scroll_hub.kid_acs(e) for e in plan["reply_entries"] + plan["ack_entries"] + list(plan.get("ask_entries") or [])):
        return plan, [], [], {}
    plan_c, kids = scroll_hub.split_plan(plan)
    if rl is None or not rl["kids"]:
        hub = acs_dir.name if sv.hub_kind(sv.read_session_fm(acs_dir)) else None
        return (plan_c,) + tuple(scroll_hub.route(kids, apply, ccs, inbox=(role == "discuss"), hub=hub))
    return plan_c, rl["rows"], pending_lines(rl), {}


def ack_view(e, acs):
    """子卡已閱的對照行單位：子卡 raw／回報副本記成子卡編號；中心轉寫單位（i28 S9）記中心自己的 uid（sent_units 才認得同一個單位）。"""
    import scroll_hub
    if not e.get("hub") and scroll_hub.transcribed_acs(e):
        return dict(e)
    return dict(e, hub=None, acs=acs)


def pending_lines(rl):
    import scroll as sc
    out = []
    for r in rl["rows"]:
        p = rl["kids"][r["acs"]]
        ask = "＋提問 %d 個（請子卡回答）" % len(r["ask"]) if r["ask"] else ""
        what = ("回覆 %d 個單位%s → 背景轉送中（送出編號 %s）" % (len(r["reply"]), ask, rl["id"]) if r["reply"]
                else "提問 %d 個（請子卡回答）→ 背景轉送中（送出編號 %s）" % (len(r["ask"]), rl["id"]) if r["ask"]
                else "已閱 %d 個單位（靜默同意，不另寫 turn）" % len(r["ack"]))
        out.append("轉回子卡 %s（%s）：%s" % (r["card"], r["acs"], what))
        if p["ack_entries"]:   # AckUidLaw：子卡已閱逐單位記編號（與同步 route 同一行格式）
            out.append("已閱、無意見（靜默同意，子卡 %s）：%s" % (
                r["card"], sc._fmt_ack([ack_view(e, r["acs"]) for e in p["ack_entries"]])))
    return out


def landed_cut(data, fc0, rl):
    """剪塊已真寫盤且走背景轉送 → consume 不再組全文重寫（重排交 report 時機）；機器版本由落地點自記（WrittenBy）。→ 是否略過重寫。"""
    if rl is None or not fc0 or not fc0.get("landed"):
        return False
    data.pop("md_conflict", None)
    _store.note_landed(data, fc0["text"])
    return True


# ---------------------------------------------------------------- ② consume 結束後（CLI，時機已結束、鎖已放）
def after_reply(res, acs_dir, no_notify=False, ring=True):
    """補響鈴／重排紀錄並拉起背景 drainer；沒有待送紀錄 → 照舊當場響鈴。"""
    import scroll_reply
    rl = res.get("relay")
    if not rl:
        return scroll_reply.ring_after(res, Path(acs_dir).name, no_notify) if ring else res
    import scroll_model as _m
    tdir = _m.target_dir(Path(acs_dir))
    fc = res.get("fast_clear") or {}
    if not fc.get("landed"):
        _heal(tdir, res)
    _disk(res, tdir)
    rid = rl["id"]
    if ring and (res.get("forwarded") or any(r.get("reply") or r.get("ask") for r in res.get("routed") or [])):
        put(tdir, rid, 0, "ring", Path(acs_dir).name, {"forwarded": bool(res.get("forwarded")), "no_notify": bool(no_notify)})
    put(tdir, rid, 0, "relayout", tdir.name, {})
    DEFER.append(str(tdir))
    rl["spawned"] = spawn(tdir)
    rl["next"] = "背景等結果：session_views.py scroll relay %s --wait 900 --report --id %s（完成後 notify[] 待送鈴逐筆 SendMessage，一行回報 line）" % (
        tdir.name, rid)
    return res


def _heal(tdir, res):
    """剪塊沒落地（剪的那一刻你又存檔）→ 送出帳已記好，在你最新的版本上即時剪已送殘塊（不等下一個 report 時機）。"""
    import scroll_reply
    if _store.editing(tdir):
        return
    try:
        with _store.scroll_lock(tdir, True):
            ids = scroll_reply.ghost_heal(tdir, _store.load(tdir), why="reply_heal")
        if ids:
            res.setdefault("fast_clear", {})["healed"] = ids
            res["fast_clear"]["landed"] = True
    except Exception as e:  # noqa: BLE001 — 補剪失敗不擋送出（GhostSweep 之後補）
        res.setdefault("fast_clear", {})["heal_error"] = repr(e)[-200:]


def _disk(res, tdir):
    """fast_clear.landed／disk_ms 只認真寫盤（scroll_store.LANDS），不再報只疊進記憶體的時間。"""
    k = _store._bkey(tdir)
    hits = [t for key, t, op in _store.LANDS if key == k]
    fc = res.setdefault("fast_clear", {})
    fc["landed"] = bool(hits)
    if hits:
        fc["disk_ms"] = int((hits[0] - proc_start()) * 1000)


def spawn(tdir):
    if os.environ.get("AICORE_SCROLL_NO_SPAWN"):
        return False
    if _alive(tdir):
        return False
    cmd = [sys.executable, str(Path(__file__).resolve().parent / "session_views.py"), "scroll", "relay", Path(tdir).name,
           "--name", _store.JSON_NAME[:-5]]
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return True


def _alive(tdir):
    with _store.relay_lock(tdir) as got:
        return not got


def kick(tdir):
    """有待送紀錄而 drainer 不在 → 拉起（consume／report 請求順手呼叫；轉送中斷後的補送觸發點）。"""
    try:
        if any(_store.relay_dir(tdir).glob("*.json")) and any(r["status"] == "pending" for r in load_all(tdir)):
            return spawn(tdir)
    except OSError:
        pass
    return False


def trail_flush():
    """scroll CLI 收尾：本程序已交背景 → prod 補同步也交 drainer（討論端回合不再被 /mnt/c git 卡住）；否則照舊當場推。"""
    import session_views as sv
    import sv_modes
    if DEFER and sv_modes._PROD_TRAIL.acs:
        items, sv_modes._PROD_TRAIL.acs = dict(sv_modes._PROD_TRAIL.acs), {}
        tdir = Path(DEFER[-1])
        DEFER.clear()
        put(tdir, new_rid(), 0, "prod", tdir.name, {"trail": items})
        spawn(tdir)
        return []
    DEFER.clear()
    return sv.prod_trail_flush()


# ---------------------------------------------------------------- ③ 背景 drainer
def _runnable(r, recs, now):
    if r["status"] != "pending" or (r.get("next_at") or 0) > now:
        return False
    routes = [x for x in recs if x["rid"] == r["rid"] and x["kind"] == "route"]
    if r["kind"] == "ring":   # 響鈴要等同次送出的子卡都轉完（或放棄）
        return all(x["status"] != "pending" for x in routes)
    if r["kind"] in ("relayout", "prod"):
        return all(x["status"] != "pending" or x["attempts"] for x in routes)
    return True


def drain(tdir, max_s=None):
    """單一 drainer：搶不到鎖就退出；放鎖後再看一次（放鎖前別窗剛放的紀錄不漏）。→ 本次處理的紀錄。"""
    tdir = Path(tdir)
    end = time.time() + (max_s if max_s is not None else float(os.environ.get("AICORE_SCROLL_RELAY_MAX_S", MAX_S)))
    out = []
    while True:
        with _store.relay_lock(tdir) as got:
            if not got:
                return out
            _prune(tdir)
            while True:
                recs, now = load_all(tdir), time.time()
                due = [r for r in recs if _runnable(r, recs, now)]
                if not due:
                    wait = [r.get("next_at") or 0 for r in recs if r["status"] == "pending"]
                    if not wait or now > end:
                        break
                    time.sleep(min(5.0, max(0.05, min(wait) - now)))
                    continue
                for r in due:
                    out.append(run_one(tdir, r))
        if time.time() > end or not any(r["status"] == "pending" for r in load_all(tdir)):
            return out


def _prune(tdir, keep_s=86400):
    for r in load_all(tdir):
        if r["status"] == "done" and time.time() - (r.get("done_at") or 0) > keep_s:   # dead 留著等你重送
            _store.relay_drop(tdir, _name(r))


def run_one(tdir, rec):
    try:
        res = RUN[rec["kind"]](tdir, rec)
        ok = res.pop("ok", True)
    except Exception as e:  # noqa: BLE001 — 任何一步失敗都只記在這筆，退避重試
        res, ok = {"error": repr(e)[-300:]}, False
    if ok:
        rec.update(status="done", result=res, done_at=time.time())
    else:
        rec["attempts"] = int(rec.get("attempts") or 0) + 1
        rec.setdefault("errors", []).append(res.get("error") or "失敗")
        bo = backoff()
        if rec["attempts"] > len(bo):
            rec.update(status="dead", result=res, done_at=time.time())
            rec["dead_unit"] = dead_letter(tdir, rec)
        else:
            rec["next_at"] = time.time() + bo[rec["attempts"] - 1]
    _store.relay_save(tdir, _name(rec), rec)
    _store.write_log(tdir, "relay", rec["kind"], why=rec["status"], ids=[rec["key"]], attempts=rec.get("attempts") or None)
    return rec


def marker(key, i):
    return "<!-- relay:%s#%d -->" % (key, i)


def find_marked(d, mk, since):
    for p in sorted(Path(d).joinpath("turns").rglob("*-writer-main*.md")):
        try:
            if p.stat().st_mtime >= since - 5 and mk in p.read_text(encoding="utf-8"):
                return p
        except OSError:
            continue
    return None


def route_one(acs, p, apply, ccs=None, inbox=True, hub=None, key=None, since=0):
    """一張子卡：寫 writer turn（有回覆／提問才寫）＋callbacks＋清子卷軸。key＝冪等鍵（背景轉送；同鍵標記已在目標 turns → 沿用不重寫）。
    → (row, 中心對照行[], 延後清的 uid[])。同步 route（hub_send_route）與背景 drainer 共用。"""
    import scroll as sc
    import session_views as sv
    import hub_collect as _hc
    import hub_send_route as _hr
    uids = [e["uid"] for e in p["reply_entries"] + p["ack_entries"]]
    row = {"acs": acs, "card": p["card"], "reply": [e["uid"] for e in p["reply_entries"]],
           "ack": [e["uid"] for e in p["ack_entries"]], "turns": []}
    d = _hc._child_dir("", acs)
    if d is None:
        row["result"] = "missing"
        return row, [], []
    if p["reply_entries"] or p.get("ask_entries"):
        contents = sc.compose_turns(p)
        contents[0] = contents[0].replace("（使用者以 /session-reply 回覆卷軸", "（使用者在中心卷軸以 /session-reply 回覆本卡單位", 1)
        if apply:
            for i, c in enumerate(contents):
                old = find_marked(d, marker(key, i), since) if key else None
                if old is not None:   # 冪等收端：上次已寫到這裡才中斷 → 沿用
                    wpath = old
                    row["turns"].append(sc.rel_of(d, old))
                    row.setdefault("reused", []).append(i)
                else:
                    tw = sv.turn_write(d, "discuss", "writer", c.rstrip("\n") + ("\n\n%s\n" % marker(key, i) if key else "\n"),
                                       writer="main", ccs=ccs, inbox=inbox, apply=True, pair=False)
                    wpath = d / tw["rel"]
                    row["turns"].append(sc.rel_of(d, wpath))
                    if inbox:   # PushDefaultLaw：轉回子卡也入帳，h3 收工驗真響鈴（work hub 261030 漏鈴）
                        sv.ring_ledger_add(acs, tw["rel"])
                if hub:   # callbacks 依 writer_turn 去重
                    # 傳實體路徑（舊：d / repo 根相對 → .ai-core/sessions/X/.ai-core/sessions/X/... 路徑疊兩次，回報對不到 writer turn）
                    row.setdefault("callbacks", []).append(sc.callback_register(d, hub, wpath))
        else:
            row["preview"] = contents
    dr = _hr.drop_child(acs, uids, apply)
    row["child_scroll"] = dr
    row["ask"] = [e["uid"] for e in p.get("ask_entries") or []]
    tw_txt = "、".join("`%s`" % t for t in row["turns"]) or "（乾跑）"
    what = ("回覆 %d 個單位%s → %s" % (len(row["reply"]), "＋提問 %d 個（請子卡回答）" % len(row["ask"]) if row["ask"] else "",
                                   tw_txt) if row["reply"]
            else "提問 %d 個（請子卡回答）→ %s" % (len(row["ask"]), tw_txt) if row["ask"]
            else "已閱 %d 個單位（靜默同意，不另寫 turn）" % len(row["ack"]))
    lines = ["轉回子卡 %s（%s）：%s" % (p["card"], acs, what)]
    if p["ack_entries"]:   # AckUidLaw：子卡已閱逐單位記編號，sent_units 才認得，下次彙整不再載回
        lines.append("已閱、無意見（靜默同意，子卡 %s）：%s" % (
            p["card"], sc._fmt_ack([ack_view(e, acs) for e in p["ack_entries"]])))
    return row, lines, dr.get("deferred") or []


def _run_route(tdir, rec):
    pl = rec["payload"]
    row, _lines, pend = route_one(rec["target"], pl["plan"], True, pl.get("ccs"), pl.get("inbox", True), pl.get("hub"),
                                  key=rec["key"], since=rec["created"])
    if row.get("result") == "missing":
        return {"ok": False, "error": "子卡目錄找不到：%s" % rec["target"], "row": row}
    if pend:   # 子卷軸編輯中延後清：中心下次 hub 補清（routed_pending 已在送出時記好）＋排一次 hub-refresh
        import scroll_queue as sq
        sq.enqueue(Path(tdir), Path(tdir).name, "hub-refresh", {}, "child_editing")
    return {"row": row}


def _run_ring(tdir, rec):
    import scroll_reply
    pl = rec["payload"]
    routed = [x["result"]["row"] for x in load_all(tdir)
              if x["rid"] == rec["rid"] and x["kind"] == "route" and x["status"] == "done"]
    res = scroll_reply.ring_after({"routed": routed, "forwarded": pl.get("forwarded"), "acs": rec["target"], "apply": True},
                                  rec["target"], pl.get("no_notify"))
    return {"notify": res.get("notify") or []}


def _run_relayout(tdir, rec):
    """重排併入 report 時機（安靜窗合併）；前景／不起背景程序（測試、沙箱）→ 就地觸發。"""
    import scroll_moment
    with _store.background():
        how = scroll_moment.request(tdir, "reply", [rec["rid"]])
    out = {"moment": how}
    if how == "fg":
        r = scroll_moment.settle_fg(tdir) or {}
        out["relayout"] = {k: v for k, v in r.items() if k in ("mode", "why", "new", "units_total")}
    return out


def _run_prod(tdir, rec):
    import session_views as sv
    import sv_modes
    sv_modes._PROD_TRAIL.acs.update(rec["payload"].get("trail") or {})
    rows = sv.prod_trail_flush(stream=io.StringIO())
    bad = [r for r in rows if r.get("result") not in ("ok", "noop", "skip", "dirty")]
    return {"ok": not bad, "rows": rows, "error": "；".join("%s %s" % (r.get("acs"), r.get("result")) for r in bad) or None}


RUN = {"route": _run_route, "ring": _run_ring, "relayout": _run_relayout, "prod": _run_prod}


def dead_letter(tdir, rec):
    """轉送放棄 → 中心卷軸加「未送達」單位（原話全文＋重送指令）；已送單位不回滾。→ 單位 uid 清單。"""
    import scroll_ingest
    import scroll_model as _m
    pl = rec["payload"]
    if rec["kind"] != "route":
        return []
    body = "\n\n".join(b.strip() for b in (pl.get("plan") or {}).get("blocks") or [] if b and b.strip()) or "（只有已閱，沒有回覆原文）"
    errs = "；".join(str(x)[:160] for x in (rec.get("errors") or [])[-2:])
    text = ("## 一句話\n\n未送達：你在中心卷軸回給 %s（%s）的內容，背景轉送 %d 次都失敗（%s）。卷軸已清的塊不會回來，原話在下面，"
            "也留在中心 writer turn 與送出暫存。\n\n重送：`python3 %s scroll relay %s "
            "--retry %s`（或照原話手動 session-send）。\n\n## 原話\n\n%s\n") % (
        (pl.get("plan") or {}).get("card") or rec["target"], rec["target"], rec["attempts"], errs or "原因不明",
        Path(__file__).resolve().parent / "session_views.py", Path(tdir).name, rec["key"], body)
    f = _store.relay_note(tdir, "relay-dead-%s-%s" % (rec["rid"], rec["target"][:40]), text)
    r = scroll_ingest.append(tdir, [{"group": "已回報", "path": _m.rel_of(tdir, f)}], apply=True, force=True)
    import scroll_moment
    with _store.background():
        if scroll_moment.request(tdir, "relay_dead", r.get("units")) == "fg":
            scroll_moment.settle_fg(tdir)
    return r.get("units") or []


def retry(tdir, key):
    """dead（或卡住的 pending）紀錄改回 pending、次數歸零 → 背景重送。key＝完整鍵或送出編號。"""
    hit = []
    for r in load_all(tdir):
        if r["status"] != "done" and (r["key"] == key or r["rid"] == key):
            r.update(status="pending", attempts=0, next_at=0, retried=time.time())
            _store.relay_save(tdir, _name(r), r)
            hit.append(r["key"])
    return hit


def report(tdir, rid=None, mark=True):
    """完成／放棄的紀錄 → 對話可用的一行＋notify[]（待送鈴由模型逐筆 SendMessage）。"""
    recs = load_all(tdir)
    fresh = [r for r in recs if r["status"] in ("done", "dead") and not r.get("reported") and (not rid or r["rid"] == rid)]
    pend = [r for r in recs if r["status"] == "pending" and (not rid or r["rid"] == rid)]
    routed = [r["result"]["row"] for r in fresh if r["kind"] == "route" and r["status"] == "done"]
    notify = [n for r in fresh if r["kind"] == "ring" for n in (r.get("result") or {}).get("notify") or []]
    dead = [{"key": r["key"], "target": r["target"], "errors": r.get("errors"), "unit": r.get("dead_unit")} for r in fresh if r["status"] == "dead"]
    if mark:
        for r in fresh:
            r["reported"] = True
            _store.relay_save(tdir, _name(r), r)
    parts = ["已轉回 %s" % "、".join("%s（%s）" % (x["card"], "、".join(x["turns"]) or "已閱") for x in routed)] if routed else []
    parts += ["未送達 %s（已在卷軸加未送達單位）" % d["target"] for d in dead]
    if pend:
        parts.append("仍在送 %d 筆" % len(pend))
    return {"result": "ok", "pending": len(pend), "routed": routed, "notify": notify, "dead": dead,
            "line": ("背景轉送：" + "；".join(parts)) if parts else None}


def add_parser(sub, common):
    p = sub.add_parser("relay", parents=[common], help="ReplyRelay（261113 i10）：中心送出後的背景轉送（預設 drain；--report／--retry／--wait）")
    p.add_argument("acs"); p.add_argument("--report", action="store_true"); p.add_argument("--id")
    p.add_argument("--retry"); p.add_argument("--wait", type=float, default=0); p.add_argument("--list", action="store_true")


def cli(a):
    import session_views as sv
    import scroll as sc
    tdir = sc.target_dir(sc._resolve(a.acs)[0])
    if a.list:
        return sv._emit({"result": "ok", "records": [{k: r.get(k) for k in ("key", "status", "attempts", "errors")} for r in load_all(tdir)]})
    if a.retry:
        hit = retry(tdir, a.retry)
        if not hit:
            return sv._emit({"result": "missing", "why": "查無可重送的紀錄：%s" % a.retry})
    end = time.time() + (a.wait or 0)
    while True:
        drain(tdir)
        pend = [r for r in load_all(tdir) if r["status"] == "pending" and (not a.id or r["rid"] == a.id)]
        if not pend or time.time() >= end:
            break
        time.sleep(0.5)
    return sv._emit(report(tdir, a.id) if (a.report or a.retry) else {"result": "ok", "pending": len(pend)})
