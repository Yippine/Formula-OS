#!/usr/bin/env python3
"""climb.py — 執行目標爬山判定（ClimbLaw；SSOT＝monitor-contract/references/climb-law.formula.md）。supervise.py 匯入使用。

狀態檔：STATE_DIR/supervise/climb/{repo}__{acs}.json（每卡一份；監督換窗不歸零、截止時間不延長）。
規則：
  R1 只有巡檢 tick 計數，兩次間隔 ≥ TICK_MIN 分；查詢一律唯讀
  R2 簽章＝目標輪（使用者最新交辦）＋最近一次加開或由停轉 running 的時間；目標輪變了或時間變新＝使用者或中心介入 → 全部重置（含截止時間）；
     一般卡追加或換題、中心卡自行加開（紀錄帶 auto）都不算
  R3 分數（完成項數、commit 數）任一超過歷來最好＝進展 → 停滯、重啟、橫移歸零
     有驗收判準（goal_check.py）→ 以它的分數為主：max／min 型只有分數變好才算進展，完成項與提交只抵一次橫移；
     pass 型（沒有坡度）與已達標者（只剩收尾）仍看完成項與提交。評分檔被改、判準跑不起來 → 不計進展並示警；
     變差且未達標 → 要求退回最佳提交，回到最佳前只報一次，之後照計停滯（pass 型的修復提交仍算進展）；
     同一判準只報一次達標、同一提交只報一次變差 → 時好時壞不會一直叫、也不會一直歸零。
     整輪判準時間超過 CHECK_BUDGET_S → 該卡留到下輪先量
  R6 沒有分數可看的進展（只有完成項與提交）每累積 DIRECTION_N 次 → 叫監督端核一次方向：有在動不等於朝目標動
     判準是重活而排不到資源閘（queued）→ 還沒評分：不計停滯、不記進展也不記退步，下輪再量；連 LATE_N 輪排不到示警一次
  R4 等背景工作／子代理／用量上限、算不出分數 → 本次不計停滯
  R7 停電或監督斷掉的空窗不燒時效：距上次巡檢 > GAP_MIN 分，且截止時間落在空窗裡或之後 → 截止時間順延空窗長度（每輪總量 ≤ CARRY_MAX_H）。
     空窗開始前就快到期的照常到期；已判到期／失效的不復活
  R8 登記停住（額度臨時帳本）的卡：停住期間每次巡檢把截止時間往後推同樣長度（不占 CARRY_MAX_H），期間不判到期；停住前的監督斷線不算停住，照 R7
  R5 停滯 2 次＝提醒換做法；3 次＝重啟（交棒，新窗從最佳已提交狀態起跑、禁重走已失敗做法）；
     連 2 次重啟仍無進展＝爬山失效；過截止＝到期。失效／到期最多報 REPORT_MAX 次，之後該卡不再喚醒
"""
from __future__ import annotations

import contextlib
import fcntl
import uuid
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import monitor as M

TICK_MIN = float(os.environ.get("SUPERVISE_TICK_MIN", 20))
DEADLINE_H = float(os.environ.get("SUPERVISE_DEADLINE_H", 8))
ACTIVE_MIN = float(os.environ.get("SUPERVISE_ACTIVE_MIN", 10))
NUDGE_N, RESTART_N, RESTART_MAX, LATERAL_MAX, REPORT_MAX = 2, 3, 2, 3, 2
DIRECTION_N = 3
LATE_N = 3
CLOSED = ("failed", "expired")
DISPOSITION_EVENTS = ("direction", "failed")
GAP_MIN = float(os.environ.get("SUPERVISE_GAP_MIN", 90))         # 超過這麼久沒人巡檢＝空窗（停電、監督斷掉），不算進時效
TICK_EVERY_MIN = 30
CARRY_MAX_H = float(os.environ.get("SUPERVISE_CARRY_MAX_H", 24))   # 一輪爬山順延總量上限 → 截止時間必會到
CHECK_QUEUE_S = 15   # 重活判準每輪最多排隊幾秒：排不到就留到下輪，不占住監看閘
CHECK_BUDGET_S, T0 = 270, time.monotonic()   # 監看閘 300 秒會砍掉整支：一輪內來不及跑的判準不開跑
API_ERR_RE = re.compile(r'"isApiErrorMessage"\s*:\s*true')


def state_file(key: str) -> Path:
    return M.STATE_DIR / "supervise" / "climb" / (re.sub(r"[^\w.-]+", "__", key) + ".json")


def load(key: str) -> dict:
    return _load_file(state_file(key))


def _load_file(path: Path) -> dict:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save(key: str, st: dict) -> None:
    f = state_file(key)
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, f)


@contextlib.contextmanager
def locked(key):
    path = state_file(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a") as fd:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield


def stage(key, st, lines, *, hub="", acs=""):
    """計數與事件同檔發布。終止事件待輸出成功才計一次回報。"""
    if lines:
        rid = uuid.uuid4().hex
        st["pending"] = {"id": rid, "lines": lines}
        if hub and st["event"] in DISPOSITION_EVENTS:
            st.setdefault("goal_events", {})[rid] = {
                "id": rid, "hub": hub, "key": key, "acs": acs, "event": st["event"],
                "at": M.iso(M.now()), "lines": lines,
            }
            st["pending"]["requires_disposition"] = True
        if st["event"] in CLOSED:
            st["reports"] -= 1
    save(key, st)


def unhandled(hub, card=None):
    """依事件原屬中心查詢，包括已離開巡檢範圍的卡。"""
    rows = [row for f in state_file("").parent.glob("*.json")
            for row in _load_file(f).get("goal_events", {}).values()
            if row["hub"] == hub and "disposition" not in row
            and (not card or card in (row["key"], row["acs"]))]
    return sorted(rows, key=lambda row: (row["at"], row["id"]))


def dispose(hub, key, rid, why, by, apply):
    """同一事件的首次處置留存，重試回傳原回執。"""
    with locked(key) if apply else contextlib.nullcontext():
        st = load(key)
        row = st.get("goal_events", {}).get(rid)
        if not row or (row["hub"], row["key"]) != (hub, key):
            return {"result": "refused", "why": "查無該中心、卡與編號的監督事件"}
        if "disposition" not in row:
            row["disposition"] = {"why": why, "by": by, "at": M.iso(M.now())}
            if apply:
                save(key, st)
        return {"result": "ok" if apply else "dry-run", "event": row}


def acknowledge(note):
    for key, rid in re.findall(r"^SUPERVISE_ID (\S+) ([a-f0-9]{32})$", note, re.M):
        with locked(key):
            st = load(key)
            if (st.get("pending") or {}).get("id") != rid:
                continue
            if st.get("event") in CLOSED:
                st["reports"] += 1
            del st["pending"]
            save(key, st)


def signature(e: dict) -> str:
    ts = [str(h.get("ts") or "") for h in e.get("history") or []
          if not h.get("auto") and (str(h.get("why") or "").startswith("加開") or (h.get("to") == "running" and h.get("from") not in (None, "running")))]
    return json.dumps([e.get("goal_turn"), max(ts, default="")], ensure_ascii=False)


def same_run(st: dict, e: dict) -> bool:
    """狀態檔仍屬同一輪爬山：目標輪相同，且沒有比記錄更新的介入時間。"""
    try:
        (turn, at), (turn2, at2) = json.loads(st["sig"]), json.loads(signature(e))
        return turn == turn2 and at2 <= at
    except (KeyError, TypeError, ValueError):
        return False


def fresh(e: dict, t: dt.datetime) -> dict:
    return {"sig": signature(e), "started": M.iso(t), "deadline": M.iso(t + dt.timedelta(hours=DEADLINE_H)), "last_tick": None,
            "best": None, "stall": 0, "restarts": 0, "lateral": 0, "marks": 0, "warn_streak": 0, "stop_streak": 0, "off_streak": 0,
            "seen": None, "carried_min": 0, "status": "climbing",
            "reports": 0, "event": None}


def carry(st: dict, t: dt.datetime) -> dict:
    """R7：把沒人巡檢的空窗補回截止時間（純函式；落檔由 tick 做，落檔時 seen 一併更新，同一段空窗不會補兩次）。"""
    seen = max((dt.datetime.fromisoformat(x) for x in (st.get("seen"), st.get("last_tick")) if x), default=None)
    if st.get("status") in CLOSED or not seen:
        return st
    end = dt.datetime.fromisoformat(st["deadline"])
    gap = (t - seen).total_seconds() / 60
    if gap <= GAP_MIN or end <= seen + dt.timedelta(minutes=GAP_MIN):
        return st
    done = st.get("carried_min") or 0
    add = min(gap - TICK_EVERY_MIN, CARRY_MAX_H * 60 - done)
    return dict(st, deadline=M.iso(end + dt.timedelta(minutes=add)), carried_min=round(done + add)) if add > 0 else st


def hold(key: str, e: dict, since: str = "") -> None:
    """R8：停住的卡巡檢一次 → 截止時間順延「距上次看到」的長度並落檔；停住前就過期或已收工者不動。
    since＝何時登記停住：上次看到到停住之間是監督斷線，照 R7 補（有上限），不當成停住。"""
    st, t = load(key), M.now()
    seen = max((dt.datetime.fromisoformat(x) for x in (st.get("seen"), st.get("last_tick")) if x), default=None)
    if not seen or not same_run(st, e) or st.get("status") in CLOSED:
        return
    try:
        start = min(dt.datetime.fromisoformat(since), t)
    except (TypeError, ValueError):   # 舊紀錄沒寫何時停住 → 從上次看到算起
        start = seen
    if start > seen:
        st, seen = carry(st, start), start
    end = dt.datetime.fromisoformat(st["deadline"])
    if t > seen and end > seen:
        save(key, dict(st, deadline=M.iso(end + (t - seen)), seen=M.iso(t)))


def current(key: str, e: dict) -> dict:
    """現行狀態（唯讀，已補空窗）；簽章不符或尚未建立 → 全新一份（未落檔）。"""
    st, t = load(key), M.now()
    if same_run(st, e):
        return carry(st, t)
    new = fresh(e, t)
    if st.get("goal_events"):
        new["goal_events"] = st["goal_events"]
    return new


def closed(key: str, e: dict, held: bool = False) -> str:
    """held＝登記停住中 → 不判到期（R8）。監督可對這張卡收工 → 原因；否則 ''。執行中的到期或失效須先回報一次。"""
    st = current(key, e)
    if st.get("pending"):
        return ""
    if st["status"] == "failed" and st["reports"]:
        return "爬山失效，已回報"
    if not held and (st["status"] == "expired" and st["reports"] or
                     e.get("state") != "running" and M.now() >= dt.datetime.fromisoformat(st["deadline"])):
        return f"監督到期（{st['deadline'][5:16]}）、目標未完成，回報使用者；使用者有新交辦即重新起算"
    return ""


def transcript(ccs: str) -> Path | None:
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    hits = list(base.glob(f"*/{ccs}*.jsonl")) if len(ccs or "") >= 8 and base.is_dir() else []
    return max(hits, key=lambda p: p.stat().st_mtime) if hits else None


def _recent(p: Path) -> bool:
    try:
        return dt.datetime.now().timestamp() - p.stat().st_mtime < ACTIVE_MIN * 60
    except OSError:
        return False


def turn_guard(ccs, cache=None, directory=None):
    try:
        M.sessions()  # 共用跨包定位
        from sv_turn_guard import observe
        return observe(ccs, cache, directory=directory)
    except (ImportError, StopIteration):
        return "回合狀態未知"


def activity(acs: str, ccs: str, cache=None, directory=None) -> dict:
    """→ {active: 開發端近 10 分有動作, busy: 不計停滯的原因｜''}。"""
    reason = turn_guard(ccs, cache, directory)
    if reason:
        return {"active": False, "busy": reason, "guard": reason}
    f = transcript(ccs)
    busy = "背景工作仍在跑" if M._live_chain(acs) else ""
    if f and not busy:
        if any(_recent(x) for x in (f.with_suffix("") / "subagents").rglob("*.jsonl")):
            busy = "子代理執行中"
        else:
            with open(f, "rb") as fh:
                fh.seek(max(0, f.stat().st_size - 20000))
                tail = [x for x in fh.read().decode("utf-8", "ignore").splitlines() if '"assistant"' in x]
            if tail and API_ERR_RE.search(tail[-1]):
                busy = "用量上限或服務錯誤"
    return {"active": bool(f) and _recent(f), "busy": busy}


def score(key: str, since: str) -> dict | None:
    """goal_progress.py（sessions-contract）→ {done, commits, marks, failed}；算不出 → None。"""
    root = Path(__file__).resolve().parents[3]
    gp = next((p for d in M._xpkg_dirs("sessions-contract", root) if (p := d / "scripts" / "goal_progress.py").is_file()), None)
    if gp is None:
        return None
    try:
        p = subprocess.run([sys.executable, str(gp), key, "--since", since], capture_output=True, text=True, timeout=90)
        d = json.loads(p.stdout)
        return d if d.get("result") == "ok" else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def run_check(key: str, limit: float = 200) -> dict:
    """監督端實跑驗收判準（goal_ledger.py check-run）；呼叫失敗 → broken。"""
    root = Path(__file__).resolve().parents[3]
    gl = next((p for d in M._xpkg_dirs("sessions-contract", root) if (p := d / "scripts" / "goal_ledger.py").is_file()), None)
    try:
        p = subprocess.run([sys.executable, str(gl), "check-run", key, "--queue", str(CHECK_QUEUE_S)], capture_output=True, text=True,
                           timeout=limit + CHECK_QUEUE_S + 30)
        d = json.loads(p.stdout)
        return d if d.get("state") else {"state": "broken", "why": d.get("why") or "沒有結果"}
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return {"state": "broken", "why": f"判準呼叫失敗：{type(e).__name__}"}


def _by_check(st: dict, ck: dict, aux_up: bool, now_: dict) -> tuple[dict, str]:
    """驗收判準併入狀態 → (狀態, progress｜lateral｜alert｜skip｜none)。alert＝這次只示警、不計停滯。"""
    if ck["state"] in ("waiting", "queued", "none"):
        return st, "skip"
    if ck["state"] != "ok":
        tag, seen = f"{ck['state']}:{ck.get('why')}", st.get("check_bad")
        st = dict(st, check_bad=tag, note=ck.get("why"))
        return (st, "skip") if seen == tag else (dict(st, event="tampered" if ck["state"] == "changed" else "check_broken"), "alert")
    new = {k: ck.get(k) for k in ("id", "value", "rank", "head", "clean")}
    st, b = dict(st, check_bad=None, check_now=ck.get("value")), st.get("check") or {}
    if b.get("id") != ck["id"]:                       # 第一次量到，或判準重設 → 重新取起點
        st, b = dict(st, check=new, check_worse=None, worse_head=None, met=False), new
    up, told = ck["rank"] > b["rank"], st.get("met_id") == ck["id"] or st.get("met")
    if up or (ck["rank"] == b["rank"] and ck.get("clean")):
        st = dict(st, check=new)                      # 同分取較新的提交當退回點；變差時最佳紀錄不動
    if ck["rank"] >= b["rank"]:
        st["check_worse"] = None
    st["met"] = bool(ck["met"])
    if ck["met"] and not told:
        return dict(st, event="met", met_id=ck["id"], note="判準達標", stall=0, restarts=0, lateral=0), "alert"
    if up:
        return st, "progress"
    if ck["rank"] < b["rank"] and not ck["met"]:
        head = ck["head"] or "?"
        if ck.get("clean") and not st.get("check_worse") and st.get("worse_head") != head:
            return dict(st, check_worse=head, worse_head=head, event="regress", note="判準變差"), "alert"
        return st, "progress" if ck.get("binary") and aux_up else "none"   # pass 型沒有坡度，修復看提交
    if not aux_up:
        return st, "none"
    if ck.get("binary") or ck["met"]:
        return st, "progress"
    st = dict(st, best={k: max(now_[k], st["best"][k]) for k in now_})
    return (dict(st, lateral=st["lateral"] + 1), "lateral") if st["lateral"] < LATERAL_MAX else (st, "none")


def step(st: dict, sc: dict | None, act: dict) -> dict:
    """純函式：一次巡檢 → 更新後狀態（event＝本次事件字串｜None）。"""
    st = dict(st, event=None)
    if st["status"] in CLOSED:
        if st["reports"] < REPORT_MAX:
            st.update(reports=st["reports"] + 1, event=st["status"])
        return st
    if act.get("expired"):
        st.update(status="expired", reports=1, event="expired")
        return st
    if sc is None:
        return dict(st, note="算不出進展分數，本次不計")
    now_, best = {k: int(sc.get(k) or 0) for k in ("done", "commits")}, st.get("best")
    ck = sc.get("check")
    if ck and ck["state"] == "queued":   # 分數基準都不動：這輪的提交與完成項留到量得到那輪一起算
        st["queued"] = st.get("queued", 0) + 1
        if st["queued"] % LATE_N == 0:
            return dict(st, event="queued", note=f"連 {st['queued']} 輪排不到資源閘，還沒評分")
        return dict(st, note="判準排隊中還沒評分，不計停滯")
    if ck and ck["state"] != "waiting":
        st["queued"] = 0
    if best is None:
        st = dict(st, best=now_, marks=sc.get("marks") or 0, note="起點")
        return _by_check(st, ck, False, now_)[0] if ck else st
    up = any(now_[k] > best[k] for k in now_)
    if ck:
        st, how = _by_check(st, ck, up, now_)
        if how in ("alert", "skip"):
            return st
        if how == "lateral":
            return dict(st, note="完成項或提交增加，判準分數還沒動")
        up, best = how == "progress", st["best"]
    if up:
        st = dict(st, best={k: max(now_[k], best[k]) for k in now_}, marks=sc.get("marks") or 0,
                  stall=0, restarts=0, lateral=0, note="有進展")
        st["unseen"] = 0 if (ck and not ck.get("binary")) or st.get("met") else st.get("unseen", 0) + 1
        return dict(st, unseen=0, dir_n=st.get("dir_n", 0) + 1, event="direction") if st["unseen"] >= DIRECTION_N else st
    if act.get("busy"):
        return dict(st, note=act["busy"] + "，不計停滯")
    if (sc.get("marks") or 0) > st["marks"] and st["lateral"] < LATERAL_MAX:
        return dict(st, marks=sc["marks"], lateral=st["lateral"] + 1, note="橫移（有新證據）")
    st.update(stall=st["stall"] + 1, note="無進展")
    if st["stall"] >= RESTART_N:
        if st["restarts"] >= RESTART_MAX:
            st.update(status="failed", reports=1, event="failed")
        else:
            st.update(restarts=st["restarts"] + 1, stall=0, event="restart")
    elif st["stall"] == NUDGE_N:
        st["event"] = "nudge" if act.get("active") else "wake"
    return st


def _late(key: str, st: dict, persist=save) -> dict:
    """這輪沒時間量 → 不計次；連 LATE_N 輪都量不到就示警一次，免得一直靜默略過。"""
    st = dict(st, late=st.get("late", 0) + 1, event=None, seen=M.iso(M.now()))
    if st["late"] % LATE_N == 0:
        st.update(event="check_broken", note=f"連 {st['late']} 輪沒時間量，請縮短判準")
        persist(key, st)
        return st
    persist(key, st)
    return dict(st, skipped=True)


def tick(key: str, e: dict, acs: str, ccs: str, warn: bool, stop: bool = False, off: bool = False, observed=None, persist=save) -> dict:
    """巡檢計數一次（R1 間隔內 → 原樣回、event 清空不落檔）。三個連續次數各數各的：warn＝有警告、stop＝停窗才有用的警告、off＝開發端不在線。"""
    st, t = current(key, e), M.now()
    if st.get("pending"):
        return st
    due = st["status"] not in CLOSED and t >= dt.datetime.fromisoformat(st["deadline"])
    if not due and st["last_tick"] and 0 <= (t - dt.datetime.fromisoformat(st["last_tick"])).total_seconds() < TICK_MIN * 60:   # 負值＝時鐘倒退，照常計
        return dict(st, event=None, skipped=True)
    act = dict(observed or activity(acs, ccs), expired=t >= dt.datetime.fromisoformat(st["deadline"]))
    if act.get("guard"):
        return dict(st, note=act["guard"], skipped=True, event=None)
    counting = st["status"] not in CLOSED and not act["expired"]
    limit = float((e.get("check") or {}).get("timeout") or 0)
    late = lambda: counting and e.get("check") and not act["busy"] and time.monotonic() - T0 + limit + CHECK_QUEUE_S > CHECK_BUDGET_S   # noqa: E731
    if late():
        return _late(key, st, persist)     # last_tick 不動＝最舊，下輪排最前面
    sc = score(key, st["started"]) if counting else None
    if sc and late():           # 算進展分數本身也花時間，跑判準前再看一次
        return _late(key, st, persist)
    if sc and e.get("check"):   # 背景工作在跑時不搶資源，等它跑完再量
        sc["check"] = {"state": "waiting"} if act["busy"] else dict(run_check(key, limit or 200), binary=e["check"].get("dir") == "pass")
    st = step(st, sc, act)
    st.update(late=0, last_tick=M.iso(t), seen=M.iso(t),
              **{f"{k}_streak": st.get(f"{k}_streak", 0) + 1 if on else 0 for k, on in (("warn", warn), ("stop", stop), ("off", off))})
    if sc:
        st["failed"] = sc.get("failed") or []
    persist(key, st)
    return st


def line(st: dict, acs: str, ledger_stop: str, key: str | None = None) -> str:
    """事件 → 給監督者照做的一行。"""
    b, ev = st.get("best") or {}, st.get("event")
    at = f"完成 {b.get('done', 0)} 項、提交 {b.get('commits', 0)} 筆"
    ck = st.get("check") or {}
    if ck:
        at += f"、判準 {st.get('check_now')}（最好 {ck.get('value')}）"
    back = f"提交 {ck['head']}" if ck.get("head") and ck.get("clean") else "最後一次提交"
    tried = "；".join(st.get("failed") or []) or "尚無紀錄"
    check = f"goal_ledger.py check-set {key or acs} --cmd …"
    resource = " --res light" if ev == "queued" else ""
    reset = f"{check}{resource} --why … --apply（保留其餘判準參數）"
    if ev == "tampered":
        return (f"CLIMB_TAMPERED {acs}｜{st.get('note')}，不計進展｜→ 看改動是放寬考題還是正當更新："
                f"放寬就要求還原；正當就由你重設 {reset}")
    if ev == "queued":
        return (f"CLIMB_QUEUED {acs}｜{st.get('note')}｜→ 看 resgate.py status 誰占著閘；不是判準壞掉，也不是開發端的錯，不用推播；"
                f"判準其實只讀檔才由你重設 {reset}")
    if ev == "check_broken":
        return (f"CLIMB_CHECK_BROKEN {acs}｜驗收判準跑不出結果：{st.get('note')}｜→ 推播開發端先修好執行環境；"
                f"判準本身寫錯才由你重設 {reset}")
    if ev == "regress":
        return (f"CLIMB_REGRESS {acs}｜分數變差（{at}）｜→ 推播開發端：「比最好的版本差，先查原因；修不回來就退回{back}，"
                "換做法、一次只改一小段」（只提醒，不自動退回）")
    if ev == "met":
        return f"CLIMB_MET {acs}｜驗收判準已達標（{at}）｜→ 推播開發端：剩餘項目做完就在 T1 寫「+ goal: 清空（達成）」"
    if ev == "direction":
        return (f"CLIMB_DIRECTION {acs}｜第 {st.get('dir_n', 1)} 次核方向，有在推進（{at}）但沒有分數可證明朝目標｜→ 對照目標原文看最近的提交與 T1："
                f"方向對 → 不用出聲，能用指令判定就補 {check} --why … --apply；做偏或只是反覆改同一處 → 推播開發端指出偏在哪、該回到哪一項，開頭標「方向指正 k」（k＝turns/ 裡已有的指正次數＋1，換窗也數得到）；"
                f"已有 2 次指正仍偏 → {ledger_stop}")
    if ev == "wake":
        return f"CLIMB_WAKE {acs}｜連 {NUDGE_N} 次巡檢沒進展（{at}）且開發端沒動作｜→ 喚醒開發端接續目標"
    if ev == "nudge":
        return (f"CLIMB_NUDGE {acs}｜連 {NUDGE_N} 次巡檢沒進展（{at}）但仍在忙｜→ 推播開發端：「列出試過什麼、為何不行、"
                "下一步換哪種做法，寫進 T1 一行 + climb: 排除 …｜換做法 …」")
    if ev == "restart":
        return (f"CLIMB_RESTART {acs}｜第 {st['restarts']} 次重啟（{at}）｜→ 推播開發端 /session-next，新窗從{back}起跑、"
                f"換一種做法；已失敗、不要重走：{tried}")
    if ev == "failed":
        name = f"recheck-{acs}"
        if not M.NAME_RE.fullmatch(name):
            name = "recheck-" + uuid.uuid5(uuid.NAMESPACE_URL, acs).hex
        return (f"CLIMB_FAILED {acs}｜重啟 {RESTART_MAX} 次仍無進展（{at}）｜→ 先核證據（測試有沒有被改鬆、成果是否屬實），"
                f"成立就 {ledger_stop}，推播開發端停手並提交收尾、不再續開；目標停轉後這個監督會自己結束，所以另掛一次性監看 monitor.py create {name} --every 15m --count 1 --goal '看 {acs} 開發端停了沒' 複查，屆時仍在跑就請中心退役該窗；回報使用者並停止喚醒；試過：{tried}")
    if ev == "expired":
        return f"CLIMB_EXPIRED {acs}｜監督到期、目標未完成（{at}）｜→ 回報使用者現況，停止監督；使用者有新交辦即重新起算"
    return ""
