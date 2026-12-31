#!/usr/bin/env python3
"""WriteQueue：卷軸延後的寫入不再靠人重跑。
編輯中／安靜期／寫前比對衝突 → 落 {NAME}-queue.json（answer 連答案全文）→ 背景補寫程序輪詢重跑到成功或明確失敗；
結果記 done[]，由 `scroll drain --report`（背景等待）或 h7 下一輪注入，在對話一行回報。
只有 CLI 入口會排隊（scroll.main → after_cli）；補寫程序直接呼叫函式，不會自我再排隊。
重開機後補寫程序不在 → h7 write_report 會重新拉起（佇列檔是正本）。"""
import contextlib
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import scroll as sc
import scroll_store as _store
import session_views as sv

HELD = ("deferred", "conflict")
MAX_ERRORS = 3
DONE_KEEP = 50
SLOW_OPS = {"hub", "hub-refresh", "hub-moment"}
EDIT_WHYS = ("editing", "quiet", "user_draft", "user_edited", "child_editing")   # 因你編輯／存檔而延後的排隊原因   # 整份重排較貴：還沒成功時放慢重試
SLOW_RETRY_S = 30


def _env_num(name, default):
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return float(default)


def poll_s():
    return _env_num("AICORE_SCROLL_DRAIN_POLL_S", 5)


def max_wait_s():
    return _env_num("AICORE_SCROLL_QUEUE_MAX_S", 7200)


def answer_wait_s():
    return _env_num("AICORE_SCROLL_ANSWER_WAIT_S", 60)


def _stem():
    return sc.WRITES_NAME[: -len("-writes.ndjson")]


def q_path(d):
    return Path(d) / ("%s-queue.json" % _stem())


@contextlib.contextmanager
def _q_lock(d):
    with _store.file_lock(Path(d) / (".%s-queue.lock" % _stem().lower())):
        yield


def _load(d):
    try:
        q = json.loads(q_path(d).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        q = {}
    return {"items": q.get("items") or [], "done": q.get("done") or []}


def _save(d, q):
    q["done"] = q["done"][-DONE_KEEP:]
    _store.write_sidecar(q_path(d), json.dumps(q, ensure_ascii=False, indent=1) + "\n")


def held_why(op, res):
    """結果是否代表「這次沒寫進去、要再試」→ 原因；已寫入／無事可做 → None。"""
    if not isinstance(res, dict):
        return None
    if res.get("result") in HELD:
        return res.get("why") or res["result"]
    if res.get("mode") == "deferred":
        return res.get("why") or "deferred"
    if res.get("child_pending"):
        return "child_editing"
    for k in ("flush", "prune"):
        v = res.get(k)
        if isinstance(v, dict) and v.get("mode") in HELD:
            return v.get("why") or v["mode"]
    for v in (res.get("hubs") or {}).values():
        if isinstance(v, dict) and (v.get("mode") == "deferred" or v.get("child_pending")):
            return v.get("why") or "deferred"
    return None


def _item_id(op, ref, args):
    return hashlib.sha1(json.dumps([op, ref, args], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:10]


def enqueue(d, ref, op, args, why, due=0, renew=False):
    """同一寫入（op＋對象＋參數）只排一筆，防重複補寫同一份答案。due＝最早執行時間（epoch；i18 F2 帳本指令延後重試）。
    renew＝已有一筆時當成新請求（中心進場 i49）：重新起算等待上限與錯誤次數、立刻可跑；正在跑的那筆跑完再跑一次。"""
    iid = _item_id(op, ref, args)
    with _q_lock(d):
        q = _load(d)
        it = next((i for i in q["items"] if i["id"] == iid), None)
        if it is None:
            q["items"].append({"id": iid, "op": op, "ref": ref, "args": args, "why": why, "cwd": os.getcwd(),
                               "enq": time.time(), "ts": sc.now_iso(), "errors": 0, "next_at": due or 0})
            _save(d, q)
        elif renew:
            it.update(enq=time.time(), errors=0, next_at=due or 0, requests=int(it.get("requests") or 0) + 1)
            _save(d, q)
        elif due and float(it.get("next_at") or 0) > due:
            it["next_at"] = due
            _save(d, q)
    sc.write_log(d, "queued", op, why=why, ids=[iid])
    spawn(d, ref)
    return iid


def enqueue_moment(d, why, ids=None):
    """WriteMoment report 請求（scroll_moment.request）：每個中心只排一筆 hub-moment；連發合併——每來一筆把觸發時間推到
    「現在＋安靜窗」，但不晚於第一筆＋上限（防一直有回報就永遠不寫）。"""
    import scroll_moment
    iid = _item_id("hub-moment", Path(d).name, {})
    now = time.time()
    with _q_lock(d):
        q = _load(d)
        it = next((i for i in q["items"] if i["id"] == iid), None)
        if it is None:
            it = {"id": iid, "op": "hub-moment", "ref": Path(d).name, "args": {}, "why": why, "cwd": os.getcwd(),
                  "enq": now, "ts": sc.now_iso(), "errors": 0, "requests": 0, "ids": []}
            q["items"].append(it)
        it["requests"] = int(it.get("requests") or 0) + 1
        it["ids"] = sorted(set(it.get("ids") or []) | set(ids or []))[-200:]
        due = min(it["enq"] + scroll_moment.max_s(), now + scroll_moment.quiet_s())
        # NoPushBack：沒帶新單位的請求（refresh／ask_link／ledger…）
        # 不把已排定的觸發往後推——23:55 實測 refresh 每 6–10 秒一筆，把 20 秒安靜窗一再歸零，新單位要等滿上限才落地
        it["next_at"] = due if (why in scroll_moment.PUSH_WHY or not it.get("next_at")) else min(it["next_at"], due)
        _save(d, q)
    sc.write_log(d, "queued", "hub-moment", why=why, ids=[iid])
    spawn(d, Path(d).name)
    return iid


def _drain_lock_path(d):
    return Path(d) / (".%s-drain.lock" % _stem().lower())


def drainer_alive(d):
    fd = os.open(str(_drain_lock_path(d)), os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except OSError:
        return True
    finally:
        os.close(fd)


def spawn(d, ref):
    """拉起背景補寫程序（脫離呼叫端，視窗關了照跑）；已有一支在跑就不重複。"""
    if os.environ.get("AICORE_SCROLL_NO_SPAWN") or drainer_alive(d):
        return False
    cmd = [sys.executable, str(Path(__file__).resolve().parent / "session_views.py"), "scroll", "drain", ref,
           "--name", _stem()]
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    return True


def _hub_dir(name):
    import scroll_hub
    return scroll_hub.resolve_center(name)[0]


def _queue_dir(op, ref):
    if op in ("hub", "hub-moment"):
        return _hub_dir(ref)
    return sc._resolve(ref)[0]


def run_op(op, ref, a):
    """補寫程序與 CLI 共用的執行表（一律 apply）。"""
    import scroll_hub
    if op == "hub":
        return scroll_hub.hub(ref, True, a.get("force", False), a.get("cards"), a.get("add"), a.get("drop"),
                              resort=a.get("resort", False))
    if op == "hub-refresh":
        return scroll_hub.refresh(ref, True, merge=False)   # 補寫只此一支，不可被併掉（併掉會當成已做完）
    if op == "hub-moment":   # WriteMoment report：安靜窗過了 → 一次重排落地
        import scroll_moment
        return scroll_moment.fire(_hub_dir(ref), "report", "drain")
    d = sc._resolve(ref)[0]
    if op == "answer":
        return sc.answer(d, a["uid"], a["text"], True, a.get("role", "discuss"), a.get("ccs"))
    if op == "sync":
        return sc.sync(d, True, a.get("force", False))
    if op == "render":
        return sc.render(d, True, a.get("force", False))
    if op == "resplit":
        return sc.resplit(d, True)
    if op == "rebuild":
        return sc.rebuild(d, True, a.get("only"), a.get("discard"))
    if op == "ask-clear":
        return sc.ask_clear(d, a["uids"], True)
    raise RuntimeError("佇列不認得的動作：%s" % op)


def _label(item):
    a = item.get("args") or {}
    return "%s %s" % (item["op"], a.get("uid") or " ".join(a.get("uids") or []) or "")


def _changed_nothing(item, res, before, d):
    """無實質寫入（例如內容已由編輯器接尾）不算補寫，不必報。"""
    if item["op"] == "answer":
        return False
    if item["op"] in SLOW_OPS:
        hubs = res.get("hubs") or {"": res}
        return not any((v.get("new") or 0) > 0 or v.get("removed_stale") for v in hubs.values() if isinstance(v, dict))
    return before == sc.read_md(d)


def _settle(item, status, note, res=None, d=None):
    if status == "failed" and item.get("op") == "answer" and d is not None:   # AskGuard R4：答案沒接回 → 主動推播
        __import__("scroll_ask").answer_lost_alarm(d, item, note)
    return {"id": item["id"], "op": item["op"], "label": _label(item).strip(), "status": status, "note": note,
            "turn": (res or {}).get("turn"), "ts": sc.now_iso(), "waited_s": round(time.time() - item["enq"]),
            "reported": status == "noop" or (status == "ok" and item.get("why") == "enter")}   # 進場彙整（i49）順利寫完不必回報


def _answer_lost(item, d, reason):
    """答案寫不回卷軸（塊已不在／等太久）→ 答案本身仍入 ai turn，絕不遺失。"""
    a = item["args"]
    tw = sv.turn_write(d, a.get("role", "discuss"), "ai", "## 回答 %s\n\n%s\n" % (a["uid"], a["text"].strip()),
                       ccs=a.get("ccs"), apply=True, link_gate=False)
    return "%s；答案已存 %s" % (reason, sc.rel_of(d, d / tw["rel"]))


def attempt(d, item):
    """跑一筆 → (done 記錄或 None＝還要再試)。"""
    now = time.time()
    if item.get("next_at", 0) > now:
        return None
    timed_out = now - item["enq"] > max_wait_s()
    if timed_out:
        reason = "等 %d 分鐘仍在編輯，未寫入卷軸" % (max_wait_s() / 60)
        if item["op"] == "answer":
            reason = _answer_lost(item, d, reason)
        else:
            reason += "；內容留在正本，下次同步再接"
        return _settle(item, "failed", reason, d=d)
    if item["op"] not in SLOW_OPS and sc.hold(d, sc.load(d)):   # 還在編輯就不必開鎖試
        return None
    before = sc.read_md(d)
    a = item.get("args") or {}
    explicit = item["op"] in ("answer", "ask-clear", "rebuild", "hub")   # hub＝有人下過 scroll hub／expand（背景只排 hub-refresh）
    sc.REPLY_ONLY_HIT[0] = False
    try:
        if item.get("cwd") and os.path.isdir(item["cwd"]):
            os.chdir(item["cwd"])
        with (sc.user_act() if explicit else sc.background()):   # ReplyOnly：你明說過的動作延後補寫仍算你觸發；其餘＝背景
            res = run_op(item["op"], item["ref"], item["args"])
    except Exception as e:  # noqa: BLE001
        item["errors"] = item.get("errors", 0) + 1
        sc.write_log(d, "drain_error", item["op"], why=repr(e)[-200:], ids=[item["id"]])
        if item["errors"] >= MAX_ERRORS:
            reason = "重試 %d 次都出錯：%s" % (MAX_ERRORS, repr(e)[-120:])
            if item["op"] == "answer":
                reason = _answer_lost(item, d, reason)
            return _settle(item, "failed", reason, d=d)
        return None
    why = held_why(item["op"], res)
    _maybe_starve(d, item, why, now)
    if why and sc.REPLY_ONLY_HIT[0]:   # ReplyOnly：背景只寫正本＝已完成，不重試空轉
        return _settle(item, "noop", "ReplyOnly：已更新正本，下次 /session-reply 一次重排", res)
    if why:
        item["why"] = why
        item["next_at"] = _retry_at(d, item["op"], why)
        return None
    if item["op"] == "answer" and res.get("result") != "ok":
        return _settle(item, "failed", _answer_lost(item, d, res.get("note") or res.get("result")), res, d=d)
    errs = [v["error"] for v in (res.get("hubs") or {}).values() if isinstance(v, dict) and v.get("error")]
    if errs:
        return _settle(item, "failed", errs[0], res)
    return _settle(item, "noop" if _changed_nothing(item, res, before, d) else "ok", None, res)


STARVE_S = 180   # StarveAlarm（52 展開延後到 21:05 才落地，使用者連問 4 次）：你下的指令延後超過 3 分鐘 → 主動回報


def _maybe_starve(d, item, why, now):
    """你下的指令（hub／rebuild）這次又沒寫進去、且排隊逾 STARVE_S、還沒報過 → 報一次。"""
    if why and item["op"] in ("hub", "rebuild") and not item.get("starved") and now - item["enq"] > STARVE_S:
        item["starved"] = starve_alarm(d, item, why, now)


def starve_alarm(d, item, why, now=None):
    """你下的帳本／重排指令延後逾 STARVE_S → 寫一則交辦給本中心討論端並響鈴（一筆只報一次）；失敗只記帳不擋。→ 報出時間字串。"""
    now = now or time.time()
    mins = int((now - item["enq"]) // 60)
    msg = ("⚠️ 卷軸寫入延後 %d 分鐘：你 %s 下的「%s」帳本已改好，但卷軸畫面一直沒寫進去（原因：%s——你正在改卷軸或剛存檔，"
           "機器不蓋你的字）。出口：在卷軸按一次存檔、停手 3 秒即落地；或執行 /session-scroll-update %s 立即重排（你改過未送的字照保留）。"
           % (mins, item.get("ts", "")[11:16], item.get("why") or item["op"], why, Path(d).name))
    sc.write_log(d, "starved", item["op"], why=why, ids=[item["id"]], mins=mins)
    try:
        import sv_autodecide as sa
        sa.send_multi([Path(d).name], [msg], writer="scroll-queue", role="develop", to="discuss", apply=True)
    except Exception as e:  # noqa: BLE001
        sc.write_log(d, "starve_alarm_error", item["op"], why=repr(e)[-200:], ids=[item["id"]])
    return sc.now_iso()


def _retry_at(d, op, why):
    """沒寫進去的下次重試時刻：整份重排較貴放慢 SLOW_RETRY_S；回報時機被你存檔擋下（quiet／editing）→ 安靜窗一結束就重試
    （QuietRetry，2338 延後後固定等 30 秒，白話到達 → 上卷軸 83 秒）。"""
    if op == "hub-moment" and why in ("quiet", "editing"):
        return __import__("scroll_moment").quiet_until(d)
    return time.time() + (SLOW_RETRY_S if op in SLOW_OPS else 0)


def _pass(d):
    with _q_lock(d):
        items = _load(d)["items"]
    settled = {}
    state = {}
    asked_n = {it["id"]: it.get("requests") for it in items}
    for it in items:
        rec = attempt(d, it)
        if rec:
            settled[it["id"]] = rec
        else:
            state[it["id"]] = it
    with _q_lock(d):
        q = _load(d)
        keep = []
        for it in q["items"]:   # 跑的同時可能有新排入：只動這輪處理過的
            if it["id"] in settled:
                if it.get("op") in ("hub-moment", "hub-refresh") and (it.get("requests") or 0) > (asked_n.get(it["id"]) or 0):
                    keep.append(dict(it, requests=0, enq=time.time()))   # 觸發期間又有回報 → 重新起算一個時機（不丟）
                continue
            mine = state.get(it["id"], it)
            if it.get("op") == "hub-moment" and mine is not it:   # 連發合併：跑的同時又有回報 → 保留磁碟上較新的請求數與觸發時間
                mine = dict(it, why=mine.get("why"), errors=mine.get("errors", 0),
                            next_at=max(it.get("next_at") or 0, mine.get("next_at") or 0))
            elif it.get("op") == "hub-refresh" and (it.get("requests") or 0) > (asked_n.get(it["id"]) or 0):
                mine = it   # 跑的同時又進場：用重新起算後的那筆
            keep.append(mine)
        q["items"] = keep
        q["done"] += list(settled.values())
        if settled or state:
            _save(d, q)
        left = len(keep)
    for r in settled.values():
        sc.write_log(d, "drained" if r["status"] != "failed" else "drain_failed", r["op"], why=r["note"], ids=[r["id"]])
    return left


def _claim_watch(d):
    if os.environ.get("AICORE_CLAIM_WATCH") == "0":
        return None
    try:
        if sc.hub_cap(d) is None:
            return None
        name = __import__("scroll_hub").resolve_center(Path(d).name)[1]
        cw = __import__("claim_watch")
        cw.DRY[0] = False   # 佇列補寫＝背景正式執行（--apply 語意）
        return cw.scan(Path(d), name)
    except Exception:  # noqa: BLE001 — 監看失敗不擋補寫
        return None


def drain(ref, timeout=None):
    """補寫到佇列清空。已有別支在跑 → 只等它做完（--report 背景等待用）。"""
    d = None
    for op in ("sync", "hub"):
        try:
            d = _queue_dir(op, ref)
            break
        except Exception:  # noqa: BLE001
            continue
    if d is None:
        raise RuntimeError("查無卷軸：%s" % ref)
    start = time.time()
    ver0, again, left = code_stamp(), False, 1
    fd = os.open(str(_drain_lock_path(d)), os.O_RDWR | os.O_CREAT, 0o644)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            owner = True
        except OSError:
            owner = False
        _claim_watch(d)   # ClaimTimeout／AbsenceAlarm（i18 F10／F11）：中心卷軸補寫時順帶掃名下卡
        while Path(d).is_dir():
            if owner:
                left = _pass(d)
            else:
                with _q_lock(d):
                    left = len(_load(d)["items"])
                if left and not drainer_alive(d):   # 原補寫程序掛了：接手
                    fcntl.flock(fd, fcntl.LOCK_EX)
                    owner = True
                    continue
            if not left or (timeout and time.time() - start > timeout):
                break
            if code_stamp() != ver0:   # CodeSkew：卷軸程式更新了 → 這支（舊程式）收手，下次排隊由新程式重新拉起
                again = True
                break
            time.sleep(poll_s())
    finally:
        os.close(fd)
    if not left and Path(d).is_dir():   # LastLook（i51）：判定清空到放鎖之間排入的請求，看到鎖還在就沒拉起新的一支 → 放鎖後再看一次
        with _q_lock(d):
            again = bool(_load(d)["items"])
    if again:
        spawn(d, ref)
    return d


def code_stamp():
    """卷軸程式（本目錄 scroll*.py／session_views.py）的 mtime 指紋：常駐補寫程序據此發現程式已更新。"""
    here = Path(__file__).resolve().parent
    out = []
    for n in ("scroll.py", "scroll_hub.py", "scroll_queue.py", "session_views.py",   # I44：拆出的卷軸模組一併納入
              "scroll_store.py", "fsio.py", "scroll_facade.py", "scroll_model.py", "scroll_flush.py", "scroll_ingest.py",
              "scroll_refs.py", "scroll_parse.py", "scroll_plan.py", "scroll_reply.py", "hub_collect.py", "hub_layout.py",
              "hub_seen.py", "hub_once.py", "hub_body.py", "hub_send_route.py", "item_dup.py",
              "scroll_moment.py", "scroll_state.py", "scroll_snooze.py", "scroll_plan_parts.py", "scroll_plan_fmt.py", "scroll_model_alias.py"):
        try:
            out.append((n, (here / n).stat().st_mtime_ns))
        except OSError:
            pass
    return tuple(out)


def report(d, ref=None, mark=True):
    """未回報結果 → 對話可直接用的一行；有待寫且補寫程序不在 → 重新拉起。"""
    with _q_lock(d):
        q = _load(d)
        fresh = [r for r in q["done"] if not r.get("reported")]
        if mark and fresh:
            for r in fresh:
                r["reported"] = True
            _save(d, q)
        items = q["items"]
    if items and ref:
        spawn(d, ref)
    ok = [r for r in fresh if r["status"] == "ok"]
    bad = [r for r in fresh if r["status"] == "failed"]
    parts = []
    if ok:
        names = "、".join(r["label"] for r in ok[:3]) + ("……" if len(ok) > 3 else "")
        parts.append("已延後→已補寫 %d 筆（%s）" % (len(ok), names))
    parts += ["未寫入：%s（%s）" % (r["label"], r["note"]) for r in bad]
    if items:   # EditingTruth（261121 個人中心急件）：只有真的因你編輯／存檔擋下的才說「你編輯中」，其餘是排隊重排
        mine = [it for it in items if (it.get("why") or "") in EDIT_WHYS]
        if mine:
            parts.append("仍在等 %d 筆（你編輯中，停手後自動寫入）" % len(mine))
        if len(items) > len(mine):
            parts.append("排隊重排 %d 筆（數秒內自動寫入）" % (len(items) - len(mine)))
    return {"result": "ok", "pending": len(items), "written": [r["label"] for r in ok],
            "failed": [{"label": r["label"], "note": r["note"]} for r in bad],
            "line": ("卷軸：" + "；".join(parts)) if parts else None}


def after_cli(op, ref, res, args, d=None):
    """CLI 一次呼叫的收尾：這次沒寫進去 → 排隊並在回傳帶 queued／next（模型照 next 背景等待，結束後一行回報）。"""
    if isinstance(res, dict) and res.get("route_pending") and op == "consume":
        import scroll_hub
        center = sc.Path(d).name if d else ref
        try:
            scroll_hub.resolve_center(center)
            enqueue(d, center, "hub-refresh", {}, "child_editing")
            res["queued"] = {"why": "child_editing", "note": "子卷軸編輯中，已排隊自動清除"}
        except Exception:  # noqa: BLE001
            pass
        return res
    why = held_why(op, res)
    if not why or op == "consume":
        return res
    if sc.REPLY_ONLY_HIT[0]:   # ReplyOnly：中心卷軸背景寫盤擋下＝正本已更新，不排隊
        live = d is not None and sc._store._home.moved(d)
        res["reply_only"] = "已更新正本；你看的是首頁檔，舊卷軸不再更新" if live else "已更新正本；中心卷軸下次 /session-reply 一次重排"
        return res
    d = d or _queue_dir(op, ref)
    iid = enqueue(d, ref, op, args, why)
    res["queued"] = {"id": iid, "why": why, "note": "你正在編輯卷軸：已排隊，停手後自動寫入，不必重跑"}
    res["next"] = "背景等結果：session_views.py scroll drain %s --report（結束後在對話一行回報 line）" % ref
    if op == "answer":
        res["result"] = "queued"
    return res


def answer_wait(d, ref, uid, text, role, ccs, wait_s=None):
    """answer：先就地等一下（多數情況一分鐘內就寫得進去），仍不行才排隊。"""
    unchecked = __import__("drive_link").gate(text)   # DriveLinkGate：在動卷軸前擋；之後的補寫不再查（答案不可遺失）
    wait_s = answer_wait_s() if wait_s is None else wait_s
    end = time.time() + wait_s
    sc.REPLY_ONLY_HIT[0] = False   # 只看這次作答：同程序前一個動作留下的旗標會讓 after_cli 誤判「正本已更新」而不排隊，答覆就掉了
    while True:
        r = sc.answer(d, uid, text, True, role, ccs)
        if r.get("result") not in HELD or time.time() >= end:
            break
        time.sleep(min(2, max(0.05, end - time.time())))
    if unchecked:
        r["link_unchecked"] = unchecked
    return after_cli("answer", ref, r, {"uid": uid, "text": text, "role": role, "ccs": ccs}, d)
