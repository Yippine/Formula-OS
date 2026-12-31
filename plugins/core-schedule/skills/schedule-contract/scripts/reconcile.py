#!/usr/bin/env python3
"""reconcile.py — schedule 補跑對帳器：被叫醒時比對「登記簿應該跑」與「實際跑過的證據」。

每次叫醒：單一實例鎖 → 逐筆算 due（該跑沒跑且還在補試時間範圍內）→ 全機鎖空閒且格子沒人佔 → 補一支 → 記帳。
一次只補一支，其餘留給下一個叫醒來源（hook／每小時 pulse／Windows 喚醒登入）。
預設 dry-run；--apply 才執行。帳本以 slug＋應觸發時刻去重，同一次漏跑只補一次，失敗也不重試。
"""
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

try:
    import fcntl
except ImportError:  # 非 POSIX：無 flock，靠帳本去重；單一實例鎖略過
    fcntl = None

import cron_expr
import stagger_check as sc

TOLERANCE = timedelta(seconds=60)   # OS 觸發與時鐘的合理誤差
GRACE = timedelta(minutes=5)        # 剛到點先讓 OS 自己跑
RECORDED_SKIPS = {"window", "not_idempotent", "no_evidence", "sudo_needed", "env_unavailable", "unsupported", "slot_busy", "blocked", "lock_busy"}
MIN_TIMEOUT, MAX_TIMEOUT = 120, 3600


def llm_lock_path():
    """全機鎖：與 aicore-sleep.sh 同一把（同環境變數覆寫）。"""
    return Path(os.environ.get("AICORE_LLM_LOCK", "/tmp/aicore-llm.lock"))


def state_dir():
    """機器狀態放使用者層、不進任何 repo；XDG_STATE_HOME 可覆寫。"""
    # 目錄名沿用 ai-core-schedule-os：已註冊的 Windows「AI Core Reconcile」工作寫死此路徑，改名須管理員重註冊（i10 後置項）
    root = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    return root / "ai-core-schedule-os"


def ledger_path():
    return state_dir() / "reconcile.jsonl"


def read_rows(path=None, tail_bytes=2_000_000):
    p = path or ledger_path()
    if not p.exists():
        return []
    with p.open("rb") as fh:
        fh.seek(max(0, p.stat().st_size - tail_bytes))
        lines = fh.read().decode("utf-8", "replace").splitlines()
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def append_row(row, path=None):
    p = path or ledger_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _aware(ts, now):
    if not ts:
        return None
    try:
        t = datetime.fromisoformat(str(ts))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=now.tzinfo)


def window_of(e):
    txt = e.get("catch_up_window") or sc.DEFAULT_WINDOW.get(e.get("weight"), "4h")
    return timedelta(minutes=sc.minutes(txt) or 240)


def _floor_slot(t):
    return t.replace(minute=t.minute - t.minute % sc.SLOT_MIN, second=0, microsecond=0)


def _occupied_until(e, start):
    return _floor_slot(start) + timedelta(minutes=sc.slots(e) * sc.SLOT_MIN)


def _timetable_conflict(e, o, now, until):
    """o 的固定時刻與 e 的補跑相撞：現在正被 o 佔著，或 e 要佔的格內 o 即將啟動。"""
    c = cron_expr.parse(o["cron"])
    p, n = cron_expr.prev_fire(c, now), cron_expr.next_fire(c, now)
    return bool((p and now < _occupied_until(o, p) and not sc.exempt(o, e)) or (n and n < until and not sc.exempt(e, o)))


def _in_timetable(o):
    return o.get("status") == "active" and o.get("cron") and not o.get("wake_source") and "_error" not in o


def slot_busy(e, now, entries, rows):
    """補跑也守格子：回佔用者 slug（含前一次叫醒補跑的那支）；否則 None。"""
    until = _occupied_until(e, now)
    for o in entries:
        if o.get("slug") != e.get("slug") and _in_timetable(o) and _timetable_conflict(e, o, now, until):
            return o["slug"]
    by_slug = {o.get("slug"): o for o in entries}
    for r in rows:
        o, t = by_slug.get(r.get("slug")), _aware(r.get("ts"), now)
        if r.get("event") == "reconcile_fire" and o and o is not e and t and t <= now < _occupied_until(o, t) and not sc.exempt(o, e):
            return o["slug"]
    return None


def machine_lock_busy():
    """探測全機鎖（不持有：aicore-sleep.sh 這類 LLM 腳本自己會拿同一把，持有會讓它跳過）。"""
    if not fcntl:
        return False
    p = llm_lock_path()
    try:
        with p.open("a") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fh, fcntl.LOCK_UN)
    except BlockingIOError:
        return True
    except OSError:
        return False
    return False


class Env:
    """對帳器的外部依賴，測試可替換。"""

    def __init__(self, rows, ledger_fn, os_last_fn, runnable_fn):
        self.rows, self.ledger_fn, self.os_last_fn, self.runnable_fn = rows, ledger_fn, os_last_fn, runnable_fn

    def last(self, e, now, need_after=None):
        """上次真的跑過：帳本 regex ≻ 對帳器自己的補跑紀錄 ≻ OS 實況（前兩者不足才查，省 OS 呼叫）。"""
        cands = [_aware(self.ledger_fn(e), now)]
        cands += [_aware(r.get("ts"), now) for r in self.rows
                  if r.get("event") == "reconcile_fire" and r.get("slug") == e.get("slug") and r.get("status") == "ok"]
        best = max((c for c in cands if c), default=None)
        if best and (need_after is None or best >= need_after - TOLERANCE):
            return best
        osl = self.os_last_fn(e)
        return max(x for x in (best, osl) if x) if (best or osl) else None


def _prev_due(e, now, env):
    """回 (應觸發時刻, 上次證據)；相對間隔以「上次＋間隔」為應觸發時刻。"""
    if e.get("cron"):
        prev = cron_expr.prev_fire(cron_expr.parse(e["cron"]), now)
        return prev, env.last(e, now, prev)
    last = env.last(e, now)
    return (last + timedelta(minutes=sc.minutes(e["every"]) or 0) if last else None), last


def _blocked(e, now, env, by_slug):
    for b in e.get("blocked_by") or []:
        o = by_slug.get(b)
        if not o or not o.get("cron"):
            continue
        p = cron_expr.prev_fire(cron_expr.parse(o["cron"]), now)
        last = env.last(o, now, p)
        if not last or last < p - TOLERANCE:
            return b
    return None


def _decide(e, now, env, by_slug, force=False):
    """單筆判定：回 dict（action＝fire｜skip｜ok｜na，reason，prev_fire，key）。"""
    slug = e["slug"]
    base = {"slug": slug, "action": "na", "reason": None, "prev_fire": None, "key": None}
    if e.get("status") != "active" or e.get("wake_source") or not (e.get("cron") or e.get("every")):
        return {**base, "reason": "event_or_paused"}
    if not (e.get("trigger") or {}).get("catch_up"):
        return {**base, "reason": "catch_up_false"}
    prev, last = _prev_due(e, now, env)
    if prev is None:
        return {**base, "action": "skip", "reason": "no_evidence", "key": f"{slug}|{now.date()}"}
    base.update(prev_fire=prev.isoformat(), key=f"{slug}|{prev.isoformat()}")
    if force:
        return {**base, "action": "fire", "reason": "forced"}
    if prev > now or (last and last >= prev - TOLERANCE):
        return {**base, "action": "ok", "reason": "ran"}
    if now - prev < GRACE:
        return {**base, "action": "ok", "reason": "grace"}
    if any(r.get("event") == "reconcile_fire" and r.get("key") == base["key"] for r in env.rows):
        return {**base, "action": "ok", "reason": "already_tried"}
    if last is None:
        return {**base, "action": "skip", "reason": "no_evidence"}
    if now - prev > window_of(e):
        return {**base, "action": "skip", "reason": "window"}
    if e.get("idempotent") is not True:
        return {**base, "action": "skip", "reason": "not_idempotent"}
    if _blocked(e, now, env, by_slug):
        return {**base, "action": "skip", "reason": "blocked"}
    ok, why = env.runnable_fn(e)
    if not ok:
        return {**base, "action": "skip", "reason": why}
    return {**base, "action": "fire", "reason": "missed"}


def plan(entries, now, env, only=None, force=False, lock_busy=False):
    """回決定清單；最多一筆 action=fire（sla hard 先、較舊先），其餘 due 者標 next_wake 或 slot_busy／lock_busy。"""
    live = [e for e in entries if "_error" not in e]
    by_slug = {e.get("slug"): e for e in live}
    out = [_decide(e, now, env, by_slug, force=force and e["slug"] == only) for e in live if not only or e["slug"] == only]
    due = sorted((d for d in out if d["action"] == "fire"),
                 key=lambda d: (by_slug[d["slug"]].get("sla") != "hard", d["prev_fire"]))
    fired = False
    for d in due:
        if lock_busy:
            d.update(action="skip", reason="lock_busy")
        elif fired:
            d.update(action="skip", reason="next_wake")
        elif d["reason"] != "forced":
            who = slot_busy(by_slug[d["slug"]], now, live, env.rows)
            if who:
                d.update(action="skip", reason="slot_busy", by=who)
                continue
            fired = True
        else:
            fired = True
    return out


def _recordable(d, rows):
    if d["action"] != "skip" or d["reason"] not in RECORDED_SKIPS:
        return False
    return not any(r.get("event") == "reconcile_skip" and r.get("key") == d["key"] and r.get("reason") == d["reason"] for r in rows)


def _timeout_of(e):
    return int(min(MAX_TIMEOUT, max(MIN_TIMEOUT, 2 * 60 * (sc.minutes(e.get("p95")) or 1))))


def _instance_lock():
    """回持鎖檔案物件；已有人在對帳 → None。"""
    p = state_dir() / "reconcile.lock"
    p.parent.mkdir(parents=True, exist_ok=True)
    fh = p.open("a")
    if fcntl:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fh.close()
            return None
    return fh


def run(entries, now, env, runner, source="manual", apply=False, only=None, force=False, quiet=False):
    """回決定清單。apply＝False 完全不寫帳本、不執行。"""
    lock = _instance_lock() if apply else True
    if lock is None:
        if not quiet:
            print("reconcile：另一個叫醒來源正在對帳，本次結束")
        return []
    decisions = plan(entries, now, env, only=only, force=force, lock_busy=machine_lock_busy())
    by_slug = {e.get("slug"): e for e in entries if "_error" not in e}
    for d in decisions:
        if apply and _recordable(d, env.rows):
            append_row({"ts": now.isoformat(), "event": "reconcile_skip", "source": source, **{k: d.get(k) for k in ("slug", "reason", "prev_fire", "key", "by") if d.get(k)}})
        if apply and d["action"] == "fire":
            res = runner(by_slug[d["slug"]], _timeout_of(by_slug[d["slug"]]))
            d["result"] = res
            append_row({"ts": datetime.now(now.tzinfo).isoformat(timespec="seconds"), "event": "reconcile_fire", "source": source, "slug": d["slug"],
                        "prev_fire": d["prev_fire"], "key": d["key"], "status": res.get("status"), "detail": res.get("detail"), **({"forced": True} if d["reason"] == "forced" else {})})
    if not quiet:
        print_report(decisions, now, source, apply)
    return decisions


def print_report(decisions, now, source, apply):
    print(f"reconcile[{'apply' if apply else 'dry-run'}] {now.isoformat(timespec='seconds')} source={source}（帳本 {ledger_path()}）")
    for d in sorted(decisions, key=lambda x: (x["action"] != "fire", x["action"] != "skip", x["slug"])):
        extra = f" 佔用者={d['by']}" if d.get("by") else ""
        res = f" → {d['result'].get('status')}：{d['result'].get('detail')}" if d.get("result") else ""
        print(f"  [{d['action']}] {d['slug']:32} {d.get('reason') or '-':16} 應觸發={d.get('prev_fire') or '-'}{extra}{res}")
    n = sum(d["action"] == "fire" for d in decisions)
    print(("本次補跑 1 支" if n else "本次無需補跑") + ("" if apply else "（dry-run：未執行、未記帳；加 --apply 才執行）"))


def main_env(rows, ledger_fn, os_adapters):
    return Env(rows, ledger_fn, os_adapters.last_success, os_adapters.runnable)

