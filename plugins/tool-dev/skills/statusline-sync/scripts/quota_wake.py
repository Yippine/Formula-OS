#!/usr/bin/env python3
"""quota_wake — 額度重置時由系統排程叫醒中心；平常判斷不用模型（QuotaWakeLaw）
定義：額度用完時靠模型重掛的監看會一起停；本檔由 systemd 定時器每 2 分鐘跑一次 tick，記住每個窗的重置時間，到點叫醒中心。
規則：
  R1 重置時間取快照：同一窗新舊值交錯時，最晚才第一次出現的那個為準；按重置券等改變下一次 tick 就跟著改
  R2 重置前記下需求：Claude 用量 ≥ FULL_AT｜照速度會用完｜管法 burn 或 even 到重置時仍有效｜有停住的卡在這時到期
     Codex、agy 每週或 5 小時用量 ≥ FULL_AT、週上限到重置時放寬；三家按本機日曆日，午夜放寬上限或有停卡在午夜附近到期也叫；這些需求記到重置
  R3 過重置時間 GRACE 秒才叫，每個重置只叫一次；電腦睡過頭醒來補叫，逾 GIVE_UP 不補
     新的一輪在舊重置時間之前就出現＝按過券，舊的作廢；兩窗在 NEAR 秒內到期併成一次；Claude 每週已滿還沒重置時，只有 Claude 的 5 小時重置不叫（按了每週券但還沒有任何新回應時也看不出來）
  R4 額度事件經 center_notice 叫所有正式中心的討論端（內容進中心收件、離線會開窗）；逐中心記錄送達，下次 tick 只補送未送達的原文
     停卡到期與每日上限只在送達後記進 held；沒記到（送不出、程式中斷、讀不到用量）或補叫沒醒的，由 quota_guard 的監看回報到 ack
  R5 算叫醒＝中心某個窗的對話檔裡讀到這則通知、之後又有真的模型回應（忙別的事、額度用完的錯誤訊息都不算）
     CONFIRM 秒後還沒有 → 用 event_wake 的門鈴補叫（只有這步用一次小模型），最多 RINGS 次，仍沒醒記 failed
     送失敗或投遞丟例外的那一輪照樣做 R5 確認；Claude 額度滿時的停卡只短暫登記 held、每輪重核，恢復後照送（按券也算）
  R6 停住的卡到期、又不靠近重置 → 過 GRACE 秒一樣叫中心（不直接叫各卡：同時叫醒多張會搶額度與機器），每筆到期只叫一次；
     已登記處理的不叫；Claude 額度正滿時不叫，等重置那次一起；前一則還沒確認完就等它，不蓋掉
  R8 每日上限（quota_guard R7）到了就由定時器直接通知中心，不靠任何視窗的監看；同一個事件代號只送一次，已 ack 不送，送失敗下次再送；沒叫醒照 R5 補叫
  R7 電腦重開過（開機代號變了）→ 開機 SETTLE 秒後查一次有沒有斷掉、還沒到期的監看（monitor-contract boot_rehang），有才叫中心，
     同一次開機只查一次；保留 DOWNS 秒內每次關機的時刻，連續重開時前一次斷掉的仍認得；額度正滿時先不查，等重置後再叫；送達、重送、補叫都走 R4、R5
架構：CLI tick（定時器用）｜status（唯讀）｜drill --in 分 [--to 卡]（演練：真叫一次；--to＝只投遞不按鈴，驗補叫叫得醒閒置窗，不碰中心）；讀 quota_status／quota_guard；
      狀態＝{設定目錄}/state/quota-wake.json；純判斷 step() 在 quota_wake_step.py，test=tests/test_quota_wake.py
流程：δ = 查重開機(R7) → 讀快照＋管法 → step：更新目標(R1)＋要不要叫(R2)＋到期清單(R3、R6) → 送(R4) → 確認(R5)
"""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quota_guard as G  # noqa: E402
import quota_pace as P  # noqa: E402
import quota_status as Q  # noqa: E402
from quota_wake_step import (  # noqa: E402,F401 — 常數與函式沿用原本的名字給呼叫端與測試
    CONFIRM, FULL_AT, GIVE_UP, GRACE, HOLD, KEEP_LOG, NAMES, NEAR, PAUSED, RINGS, SAME, VERB,
    compose, ends, hold, log, rkey, step)

SETTLE, DOWNS = 300, 86400                          # 開機後先讓視窗自己接回來，再判斷誰斷了
STATE = Q.snapshot_path().with_name("quota-wake.json")


def boot_id() -> str:
    """這次開機的代號；讀不到（非 Linux）→ ''，不做重開機檢查。"""
    with contextlib.suppress(OSError):
        return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    return ""


def boot_check(st: dict, snap: dict, now: float, bid: str, up: float, find) -> None:
    """R7：find([近期每次關機前最後一次檢查的時刻])→(斷掉幾個, 說明)；有斷掉的就排進到期清單，由 step 送。"""
    b = st.get("boot") or {}
    if not bid or bid == b.get("id") or not b:      # 沒重開過，或第一次跑還沒有前一次開機可比
        if bid:
            st["boot"] = {**b, "id": bid, "seen": now}
        return
    if up < SETTLE or any(e["state"] in ("ok", "stale") and e["full"] for e in (Q.evaluate(k, snap, now, G.MAX_AGE) for k in Q.WINDOWS)):
        return
    downs = [d for d in [*(b.get("downs") or []), b["seen"]] if now - d <= DOWNS] or [b["seen"]]
    try:
        n, text = find(downs)
    except Exception as e:  # noqa: BLE001 — 查不到要留紀錄、下次再查，不可擋住額度叫醒
        if ((st.get("log") or [{}])[-1]).get("kind") != "boot_error":
            log(st, now, "boot_error", detail=repr(e)[:200])
        return
    st["boot"] = {"id": bid, "seen": now, "downs": downs}
    log(st, now, "boot", lost=n)
    st["due"] = [d for d in st.get("due") or [] if d["window"] != "boot"]      # 上一次重開還沒送成的清單：這次重查已涵蓋，不送兩份
    if n:
        st["due"].append({"window": "boot", "at": now, "why": [f"{n} 個監看要重掛"], "text": text})


def lost_monitors(downs):
    p = str(xpkg("monitor-contract/scripts/boot_rehang.py").parent)
    if p not in sys.path:
        sys.path.insert(0, p)
    import boot_rehang
    rows = boot_rehang.lost(downs)
    return len(rows), boot_rehang.text(rows)


def message(act: dict, *, rehang=True) -> str:
    boot = "".join("\n\n" + d["text"] for d in act["items"] if d["window"] == "boot")
    if boot and all(d["window"] == "boot" for d in act["items"]):
        return act["msg"] + boot
    if all(d["window"] == "drill" for d in act["items"]):
        return act["msg"] + "\n這是演練：確認系統排程叫得醒這個窗，不用做任何事。"
    keys = [rkey(c, u) for d in act["items"] for c, u in pause_entries(d).items()]
    ack = f"通知完才登記：python3 {Path(G.__file__).resolve()} ack " + " ".join(keys) if keys else ""
    if keys and all(d["window"] == "resume" for d in act["items"]):
        return act["msg"] + (f"\n請做兩件事：\n1. 看用量與管法（python3 {Path(G.__file__).resolve()} status），照管法排順序，用 session-send 通知這些卡的開發端從停下的地方續做；不必同時叫醒全部\n"
                             f"2. {ack}")
    tasks = [f"看現在的用量與管法：python3 {Path(G.__file__).resolve()} status"]
    if rehang:
        tasks.append("額度用完期間監看可能已斷：請中心討論端確認 quota-watch、hub-supervise 還在，不在就重掛")
    tasks.append("照管法續做停住的卡、叫醒閒置而目標還沒達成的卡")
    todo = "\n".join(f"{i}. {task}" for i, task in enumerate(tasks, 1))
    return f"{act['msg']}\n請依序處理：\n{todo}" + (f"\n{ack}" if ack else "") + boot


def pause_entries(d):
    return {c: d["at"] for c in d["cards"]} if d["window"] == "resume" else d.get("pauses", {})


def quota_notice(act):
    return any(d["window"] not in ("drill", "boot") for d in act["items"])


def track(st, key, now, mark, detail, *, to=None, discuss=False, keys=()):
    """同輪可能有多家到上限或另有重置，逐件保留收件人與待確認的事件鍵。"""
    if discuss:
        with contextlib.suppress(ValueError, AttributeError, IndexError):
            receipt = json.loads(detail.splitlines()[-1])
            to = receipt.get("to") or to
            mark = receipt.get("mark") or mark
    check = {"key": key, "t": now, "rings": 0, "next": now + CONFIRM, "mark": mark, "to": to,
             "discuss": discuss, "keys": keys}
    if st.get("check"):
        st.setdefault("waiting", []).append(check)
    else:
        st["check"] = check


def sent(st: dict, act: dict, now: float, detail: str) -> None:
    st["due"] = [d for d in st["due"] if d not in act["items"]]
    for d in act["items"]:
        st.setdefault("told", {}).update({rkey(c, u): u for c, u in pause_entries(d).items()})
    mark = act["msg"].splitlines()[0] if act["items"][0]["window"] == "resume" else act["msg"].split("（")[0]
    keys = [rkey(c, u) for d in act["items"] for c, u in pause_entries(d).items()]
    hold(st, keys, now + HOLD)
    track(st, act["key"], now, mark, detail, to=act["items"][0].get("to"), discuss=quota_notice(act), keys=keys)
    log(st, now, "sent", key=act["key"], detail=detail[:200])


def release(st: dict, keys) -> None:
    """補叫沒醒：交還 quota_guard 的監看回報到 ack。"""
    for k in keys:
        (st.get("held") or {}).pop(k, None)


def woke(files, mark: str):
    """→ 讀到 mark 之後又有真的模型回應的那個對話檔名｜None。排隊中（queue-operation）還沒讀到，不算。"""
    for f in files:
        read = False
        with contextlib.suppress(OSError), open(f, encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                if not (mark in ln if not read else '"assistant"' in ln):
                    continue
                try:
                    d = json.loads(ln)
                except ValueError:                  # 正在寫的最後一行
                    continue
                if not read:
                    read = d.get("type") in ("user", "attachment")
                elif d.get("type") == "assistant" and not d.get("isApiErrorMessage") and (d.get("message") or {}).get("model") != "<synthetic>":
                    return Path(f).stem
    return None


def confirm(st: dict, now: float, files, ring) -> None:
    """files(to, since)＝對象各窗在 since 之後動過的對話檔；ring(to)→(ok, 說明)。"""
    c = st.get("check")
    if not c or now < c["next"]:
        return
    keys = c.get("keys") or [c["key"]]
    acked = G.load(G.STATE).get("acked") or {}
    who = "ack" if all(k in acked for k in keys) else woke(files(c.get("to"), c["t"]), c["mark"])
    if who:
        log(st, now, "confirmed", key=c["key"], rings=c["rings"], by=who[:8])
    elif c["rings"] >= RINGS:
        log(st, now, "failed", key=c["key"], rings=c["rings"])
        release(st, keys)
    else:
        ok, detail = ring(c.get("to"))
        c.update(rings=c["rings"] + 1, next=now + CONFIRM)
        log(st, now, "ring", key=c["key"], ok=ok, detail=str(detail)[:200])
        return
    st.pop("check")


# ---------------------------------------------------------------- 對外動作
def xpkg(rel: str) -> Path:
    name, _, tail = rel.partition("/")
    for d in G._xpkg_dirs(name, G.SELF.parents[3]):
        if (d / tail).exists():
            return d / tail
    raise ImportError(f"XPKG_MISSING: skills/{rel}（包未安裝或過舊 → /formula-os-deploy）")


def scoped(argv: list) -> list:
    """中心離線時會開新窗；留在定時器服務的 cgroup 內，服務一結束新窗就被收掉 → 放進獨立 scope。"""
    pre = ["systemd-run", "--user", "--scope", "--collect", "-q"]
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        if shutil.which(pre[0]) and subprocess.run(pre + ["true"], capture_output=True, timeout=10).returncode == 0:
            return pre + argv
    return argv


def call(argv: list, timeout: int = 420):
    env = {**os.environ, "PATH": f"{Path.home() / '.local/bin'}:{os.environ.get('PATH', '')}"}   # systemd 服務的 PATH 找不到 claude
    try:
        p = subprocess.run(scoped(argv), capture_output=True, text=True, timeout=timeout, cwd=str(Path.home()), env=env)
        # 成功的中心收據含收件人與確認標記，截掉 JSON 開頭會讓補鈴找錯中心。
        if p.returncode == 0 and "--source" in argv and "quota-wake" in argv:
            return True, p.stdout.strip()
        return p.returncode == 0, (p.stdout.strip() or p.stderr.strip())[-600:]
    except (OSError, subprocess.SubprocessError) as e:
        return False, repr(e)


def center_notice(key, msg, center=None, source="quota-wake"):
    argv = [sys.executable, str(xpkg("sessions-contract/scripts/center_notice.py")), "--key", key,
            "--source", source, "--msg", msg]
    if center:
        argv += ["--center", center]
    return call(argv)


def send(act: dict):
    to = act["items"][0].get("to")
    if to:
        return call([sys.executable, "-c", DELIVER, str(xpkg("event-sync/scripts/event_wake.py").parent), to, str(G.SELF.parents[4]), message(act)])
    return center_notice(act["key"], message(act), source="quota-system")


def target(to):
    """→ (代號, 目錄)；沒指定＝個人中心"""
    p = str(xpkg("sessions-contract/scripts/claim_watch.py").parent)
    if p not in sys.path:
        sys.path.insert(0, p)
    import claim_watch
    import session_views
    ref = to or claim_watch._personal_center()
    if not ref:
        raise LookupError("沒有個人中心")
    return ref, Path(session_views.acs_dir_of(ref)[0])


def files(to, since: float, discuss=False) -> list:
    head = (target(to)[1] / "SESSION.md").read_text(encoding="utf-8").split("\n---", 1)[0]
    fields = r"(discuss_ccs|discuss_last):" if discuss else r"(discuss_ccs|develop_ccs|discuss_last|claude_session_ids):"
    rows = [ln for ln in head.splitlines() if re.match(fields, ln)]
    out = []
    for c in sorted(set(re.findall(r"[0-9a-f]{8}-[0-9a-f-]{27}", "\n".join(rows)))):
        for f in (STATE.parents[1] / "projects").glob(f"*/{c}.jsonl"):
            with contextlib.suppress(OSError):
                if f.stat().st_mtime >= since:
                    out.append(f)
    return out


DELIVER = """import sys
sys.path[:0] = [sys.argv[1]]
import event_wake as e
ok, why = e.deliver(sys.argv[2], "develop", sys.argv[4], e._sv_path(), sys.argv[3])
print(why)
sys.exit(0 if ok else 1)
"""
RING = """import sys
sys.path[:0] = [sys.argv[1]]
import event_wake as e
ok, why = e.ring(sys.argv[2], sys.argv[4], e._sv_path(), sys.argv[3])
print(why)
sys.exit(0 if ok else 1)
"""


def ring(to, role="develop"):
    return call([sys.executable, "-c", RING, str(xpkg("event-sync/scripts/event_wake.py").parent), target(to)[0], str(G.SELF.parents[4]), role])


def save(st: dict) -> None:
    tmp = STATE.with_name(f".{STATE.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, STATE)


def centers():
    p = str(xpkg("sessions-contract/scripts/claim_watch.py").parent)
    if p not in sys.path:
        sys.path.insert(0, p)
    import session_views as sv
    return list(dict.fromkeys(c for refs in (sv.formal_hubs() or {}).values() for c in refs))


def queue_wake(st, act):
    st.setdefault("deliveries", {}).setdefault(act["key"], {
        "kind": "wake", "msg": message(act), "items": act["items"],
        "pauses": {rkey(c, u): u for d in act["items"] for c, u in pause_entries(d).items()},
    })
    # 後續由投遞佇列保存原文，step 可以繼續受理其他到期事件。
    st["due"] = [d for d in st["due"] if d not in act["items"]]


def recheck_wake(st, key, event, now, acked, stops, full):
    """重核合併通知的每個項目，保留有效部分及既有的逐中心收據。"""
    _, window, at, *_ = key.split("|")
    items = event.get("items")
    if items is None:  # 舊佇列只存原文，無法安全移除原文中個別停卡
        if now - int(at) > GIVE_UP:
            return "expired"
        active = {rkey(c, u) for c, u in stops.items()} - set(acked)
        if event["pauses"].keys() - active:
            return "cancelled"
        kept = [{"window": window}]
    else:
        kept, expired = [], []
        for item in items:
            if now - item["at"] > GIVE_UP:
                expired.append(item)
                continue
            pauses = {c: u for c, u in pause_entries(item).items()
                      if stops.get(c) == u and rkey(c, u) not in acked}
            if item["window"] == "resume":
                if pauses:
                    kept.append({**item, "cards": list(pauses), "why": ["、".join(pauses)]})
            else:
                why = [s for s in item["why"] if not s.startswith(PAUSED)]
                if pauses:
                    why.append(PAUSED + "、".join(pauses))
                if why:
                    updated = {**item, "why": why}
                    if pauses:
                        updated["pauses"] = pauses
                    else:
                        updated.pop("pauses", None)
                    kept.append(updated)
        if not kept:
            return "expired" if expired else "cancelled"
        for item in expired:
            log(st, now, "expired", key=key, window=item["window"], at=int(item["at"]))
        if kept != items:
            act = compose({"win": {}}, kept, now)
            if act is None:
                return "deferred"
            event.update(items=kept, msg=message(act),
                         pauses={rkey(c, u): u for d in kept for c, u in pause_entries(d).items()})
    windows = {d["window"] for d in kept}
    if "resume" in windows and any(full.values()):
        hold(st, event["pauses"], now + CONFIRM)
        return "deferred"
    if "five_hour" in windows and full.get("seven_day"):
        return "deferred"
    return None


def delivery_targets(event, refs, now):
    # 保留已送收據；中心暫時消失又回來時仍認得這筆投遞。
    recipients = event.setdefault("centers", {})
    for center in refs:
        recipients.setdefault(center, False)
    items = event.get("items") or []
    quota_items = [item for item in items if item["window"] != "boot"]
    if len(quota_items) == len(items):
        return refs, None, event["msg"]
    owner = event.get("boot_center")
    if owner is None:
        # 舊的合併通知若已送出，沿用已有收據的中心。
        owner = next((c for c, done in recipients.items() if done), refs[0])
    elif owner not in refs and not recipients.get(owner):
        # 純額度通知的收據不能當成重掛已交辦。
        owner = next((c for c in refs if not recipients[c]), owner)
    event["boot_center"] = owner
    if not quota_items:
        return [owner] if owner in refs else [], owner, event["msg"]
    act = compose({"win": {}}, quota_items, now)
    return (refs, owner, message(act, rehang=False)) if act is not None else None


def deliver_event(st, queue, key, event, now, refs, keys, deliver):
    targets = delivery_targets(event, refs, now)
    save(st)
    if targets is None:
        return False, False
    centers_to_send, owner, other_msg = targets
    recipients = event["centers"]
    kind = event["kind"]
    label, error = ("cap", "cap_failed") if kind == "cap" else ("sent", "send_failed")
    success, failed = False, False
    for center in centers_to_send:
        if recipients[center]:
            continue
        msg = event["msg"] if center == owner else other_msg
        try:
            ok, detail = center_notice(key, msg, center) if deliver is None else deliver(key, msg)
        except Exception as e:  # noqa: BLE001 — 一個中心出錯，繼續送其餘中心
            ok, detail = False, repr(e)
        detail = str(detail)
        if ok:
            recipients[center] = True
            track(st, key, now, f"[quota:{key}]", detail, to=center or None, discuss=True, keys=keys)
            success = True
        else:
            failed = True
        log(st, now, label if ok else error, key=key, center=center, detail=detail[:200])
        if kind == "wake":
            print(("已送出：" if ok else "送失敗，下次再送：") + detail)
        save(st)
    if all(recipients[c] for c in centers_to_send) and (owner is None or recipients[owner]):
        if kind == "cap":
            st["caps_sent"] = [*(st.get("caps_sent") or []), key][-30:]
        else:
            st.setdefault("told", {}).update(event["pauses"])
        hold(st, keys, now + HOLD)
        del queue[key]
        save(st)
    return success, failed


def deliver_queued(st, now, kind, acked, *, stops=None, full=None, active_caps=(), deliver=None):
    """逐一送出同類待辦；每個成功收據立即和進度一起存檔。"""
    queue = st.get("deliveries") or {}
    success, failed = False, False
    refs, discovery_error = None, None
    for key, event in list(queue.items()):
        if event["kind"] != kind:
            continue
        disposition = None
        if kind == "cap" and now >= int(key.split(":")[3]):
            disposition = "expired"
        elif key in acked:
            disposition = "cancelled"
        elif kind == "wake":
            disposition = recheck_wake(st, key, event, now, acked, stops, full)
        if disposition or (kind == "cap" and key not in active_caps):
            if disposition in ("expired", "cancelled"):
                log(st, now, disposition, key=key)
                del queue[key]
            save(st)
            continue
        if refs is None:
            try:
                refs = [""] if deliver is not None else centers()
            except Exception as e:  # noqa: BLE001 — 讀不到定義時保留既有收件名單
                refs, discovery_error = [], e
        keys = [key] if kind == "cap" else list(event["pauses"])
        if not refs:
            detail = repr(discovery_error or LookupError("沒有正式中心"))
            log(st, now, "cap_failed" if kind == "cap" else "send_failed", key=key, detail=detail[:200])
            if kind == "wake":
                print(f"送失敗，下次再送：{detail}")
            save(st)
            failed = True
            continue
        sent_ok, send_failed = deliver_event(st, queue, key, event, now, refs, keys, deliver)
        success |= sent_ok
        failed |= send_failed
    return success, failed


def advance(st, snap, now, rows, acked, paused):
    # 已交給投遞佇列的停卡由佇列補送，避免 step 用新快照再組一次同一筆。
    reserved = {k for e in (st.get("deliveries") or {}).values() if e["kind"] == "wake" for k in e["pauses"]}
    return step(st, snap, G.rules(now), paused, now, rows, acked=set(acked) | reserved)


def tick(now: float, rows=()) -> int:
    snap = G.load(Q.snapshot_path())
    st = G.load(STATE)
    boot_check(st, snap, now, boot_id(), time.clock_gettime(time.CLOCK_BOOTTIME) if hasattr(time, "CLOCK_BOOTTIME") else SETTLE, lost_monitors)
    acked, paused = G.load(G.STATE).get("acked") or {}, G.paused()
    st, act = advance(st, snap, now, rows, acked, paused)
    if act and quota_notice(act) and not act["items"][0].get("to"):
        queue_wake(st, act)
        act = None
    save(st)
    full = {k: e["state"] in ("ok", "stale") and e["full"]
            for k in Q.WINDOWS for e in [Q.evaluate(k, snap, now, G.MAX_AGE)]}
    success, failed = deliver_queued(st, now, "wake", acked, stops=ends(paused), full=full)
    if act:
        try:
            ok, detail = send(act)
        except Exception as e:  # noqa: BLE001 — 投遞丟例外也算送失敗，不可擋住下面別件的確認
            ok, detail = False, repr(e)
        if ok:
            sent(st, act, now, detail)
        else:
            log(st, now, "send_failed", key=act["key"], detail=detail[:200])
        print(("已送出：" if ok else "送失敗，下次再送：") + detail)
        save(st)
        success |= ok
        failed |= not ok
    if success and not failed:
        return 0
    try:
        if (st.get("check") or {}).get("discuss"):
            confirm(st, now, lambda to, since: files(to, since, discuss=True), lambda to: ring(to, "discuss"))
        else:
            confirm(st, now, files, ring)
    except Exception as e:  # noqa: BLE001 — 查對象失敗也要計次結案，否則這筆會一直卡住後面的補叫
        log(st, now, "confirm_error", detail=repr(e)[:200])
        c = st["check"]
        c.update(rings=c["rings"] + 1, next=now + CONFIRM)
        if c["rings"] > RINGS:
            release(st, c.get("keys") or [c["key"]])
            st.pop("check")
    if not st.get("check") and st.get("waiting"):
        st["check"] = st["waiting"].pop(0)
    save(st)
    return int(failed)


def notify_caps(now: float, deliver=None, rows=None) -> None:
    rules = G.rules(now)
    rows = (G.usage3(now)[0] if rows is None else rows) if rules else []
    ev = G.cap_events(rows) if rules else []
    active = {e["key"] for e in ev}
    observed = {row["provider"] for row in G.groups(rows) if row["state"] != "unknown"}
    st = G.load(STATE)
    done = st.get("caps_sent") or []
    acked = G.load(G.STATE).get("acked") or {}
    # 保留作廢的事件鍵到原截止時間，避免用量浮動讓同一則停工通知重新入列。
    cancelled = {k: until for k, until in (st.get("caps_cancelled") or {}).items() if now < until}
    queue = st.setdefault("deliveries", {})
    obsolete = set()
    for key, event in list(queue.items()):
        if event["kind"] != "cap" or key in active or key in acked:
            continue
        _, provider, _, deadline, *_ = key.split(":")
        until = int(deadline)
        if now < until and (not rules or provider in observed):
            obsolete.add(key)
            cancelled[key] = until
            del queue[key]
            log(st, now, "cancelled", key=key)
    if obsolete:
        checks = [c for c in [st.pop("check", None), *(st.get("waiting") or [])] if c and c["key"] not in obsolete]
        if checks:
            st["check"] = checks.pop(0)
        st["waiting"] = checks
    if cancelled or "caps_cancelled" in st:
        st["caps_cancelled"] = cancelled
    for e in ev:
        key = e["key"]
        if key in done or key in acked or key in cancelled or now >= int(key.split(":")[3]):
            continue
        msg = f"{e['text']}\n處理完登記：python3 {Path(G.__file__).resolve()} ack {key}"
        queue.setdefault(key, {"kind": "cap", "msg": msg})
    st.setdefault("caps_sent", [])
    save(st)
    deliver_queued(st, now, "cap", acked, active_caps=active, deliver=deliver)


def status(now: float) -> None:
    st = G.load(STATE)
    for k, w in (st.get("win") or {}).items():
        reasons = list(w["need"].values())
        if w.get("pauses"):
            reasons.append(PAUSED + "、".join(w["pauses"]))
        what = "已處理" if w["done"] else (f"到點會叫醒{w.get('to') or '中心'}：" + "；".join(reasons) if reasons else "目前不用叫")
        print(f"{NAMES[k]} {G.clock(w['at'])} 重置｜{what}")
    for r in (st.get("log") or [])[-8:]:
        print(G.clock(r["t"]), json.dumps({k: v for k, v in r.items() if k != "t"}, ensure_ascii=False))
    if not st:
        print("還沒跑過")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="額度重置時叫醒中心（QuotaWakeLaw）")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("tick", help="定時器用：判一次，到點就叫")
    sp.add_parser("status", help="下次重置時間、會不會叫、最近紀錄（唯讀）")
    d = sp.add_parser("drill", help="演練：幾分鐘後由定時器真的叫一次")
    d.add_argument("--in", dest="mins", type=float, default=1)
    d.add_argument("--to", help="改叫這張卡的開發端（只投遞，靠補叫的門鈴叫醒），不碰中心")
    a, now = ap.parse_args(argv), time.time()
    if a.cmd == "status":
        status(now)
        return 0
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with open(STATE.with_name(".quota-wake.lock"), "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        if a.cmd == "tick":
            with ThreadPoolExecutor(max_workers=1) as pool:
                usage = pool.submit(G.usage3, now)
                try:
                    rows, why = usage.result(timeout=1)
                except TimeoutError:                # 快取失效：先叫已到期的窗，查完再登記新目標
                    code = tick(now)
                    rows, why = usage.result()
                    st, _ = advance(G.load(STATE), G.load(Q.snapshot_path()), now, rows,
                                    G.load(G.STATE).get("acked") or {}, G.paused())
                    save(st)
                else:
                    code = tick(now, rows)
            G.sample(now, (rows, why))
            if why:
                print("三家用量讀不到：" + why)
            notify_caps(now, rows=rows)
            return code
        st = G.load(STATE)
        st.setdefault("win", {})["drill"] = {"at": now + a.mins * 60, "need": {"drill": "測試系統排程"}, "done": False, "to": a.to}
        save(st)
        print(f"已排演練：{G.clock(now + a.mins * 60)} 之後的下一次 tick 會叫醒{a.to or '中心'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
