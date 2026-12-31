#!/usr/bin/env python3
"""supervise.py — 執行目標監督（SuperviseLaw＋ClimbLaw；SSOT＝monitor-contract/SKILL.md、references/climb-law.formula.md）。

定義：讀中心目標帳本（hub-monitor-{hub}.json）中 state∈{running, budget-exhausted} 的條目 → 每卡算訊號 → 判 ok｜hint｜warn
      （連續 warn 達門檻另標 stop-candidate，只標記不執行）＋建議動作；全域另掃監看登記簿的重複／過期監看。
SuperviseSeat：僅正式中心最新討論端掛 hub-supervise，涵蓋該中心全部有效目標卡。
用法：
  supervise.py --hub H [--card A] [--json|--events]  看現況（唯讀，不計數）；--tick＝計一次巡檢
  supervise.py --hub H --gate       monitor.py --gate 用：計一次巡檢，有狀況才印事件＋exit 0；沒事 exit 1（不叫醒模型）
  supervise.py --hub H --reap-stale [--apply]  結束確定過期的監看（只限程序已死逾寬限／終止條件已達）；無 --apply＝預覽
  supervise.py --hub H --idle --seat discuss  終止判定：沒有要監督的卡（無 running／到期／失效）→ exit 0（monitor until cmd: 用）
  supervise.py --hub H --enter --acs A --ccs C 進場用：要不要掛 30 分監督＋照抄的 monitor.py create 指令（discuss-enter 與 h7 呼叫）
  supervise.py --hub H --stop CARD             停窗：開關關 → 拒（exit 3）；保護命中 → 附證據拒（exit 4）；都過 → 寫快照＋輸出停窗計畫，不殺程序
  supervise.py --hub H --stop-switch off|on [--quote 原話 --source turn] --apply  停窗開關（FOS 人格帳本）
降級：帳本檔不存在 → ledger: none（不擋、不報錯）。帳本由 sessions-contract goal_ledger.py 寫，本檔只讀。
"""
from __future__ import annotations

import argparse
import subprocess
import datetime as dt
import json
import os
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import climb as C  # noqa: E402  同包：爬山判定
import monitor as M  # noqa: E402  同包：登記簿、活性、終止條件
import model_watch as W  # noqa: E402  同包：模型降級
import stop_guard as G  # noqa: E402  同包：停窗保護

SELF = Path(__file__).resolve()
MON = SELF.with_name("monitor.py")
NAME = "hub-supervise"
EVERY = "30m"
ACTIVE = ("running", "budget-exhausted")
HINT_AGE_MIN = float(os.environ.get("SUPERVISE_HINT_AGE_MIN", 15))
WARN_AGE_MIN = float(os.environ.get("SUPERVISE_WARN_AGE_MIN", 30))
STOP_N = int(os.environ.get("SUPERVISE_STOP_N", 3))          # 第 N 次連續 warn → stop-candidate（前 2 次只警告，261130 使用者回饋）
STALE_AGE_H = float(os.environ.get("SUPERVISE_STALE_AGE_H", 24))
DECIDE_RE = re.compile(r"待裁|等使用者|等你|待你|待使用者|回 ?OK|請裁")
LEDGER_CLI = "python3 {sessions-contract}/scripts/goal_ledger.py"  # 提示字串；{sessions-contract}＝該 skill 目錄，跨包不寫死路徑


def aicore() -> Path:
    return Path(os.environ.get("AICORE_ROOT") or M.sessions().ai_core_dir())


def ledger_path(hub: str, override: str | None) -> Path | None:
    override = override or os.environ.get("SUPERVISE_LEDGER")
    if override:
        path = Path(override)
        return path if path.is_file() else None
    pp = M.sessions().PP
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd()) / ".ai-core"
    for root in (aicore(), project):
        cards = pp.hub_cards_path(root, hub)
        path = pp.hub_monitor_path(root, hub, cards_path=cards)
        if path.is_file():
            return path
        if cards.is_file():
            return None
    return None


def load_ledger(hub: str, override: str | None = None) -> dict | None:
    p = ledger_path(hub, override)
    if p is None:
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def active_entries(led: dict | None) -> dict:
    return {k: e for k, e in ((led or {}).get("entries") or {}).items() if isinstance(e, dict) and e.get("state") in ACTIVE}


def live_sessions() -> set[str]:
    """在線窗＝~/.claude/sessions/{pid}.json 且 pid 存活（互動＋背景皆有；claude agents 只列背景 job，不作活性依據）。"""
    d = Path(os.environ.get("SUPERVISE_SESSIONS_DIR") or Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "sessions")
    out = set()
    for f in d.glob("*.json") if d.is_dir() else ():
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
            if M.same_proc(j.get("pid"), j.get("procStart")) and j.get("sessionId"):
                out.add(j["sessionId"])
        except (OSError, ValueError, TypeError):
            continue
    return out


def _fm(acs_dir: Path, key: str) -> str:
    try:
        reader = getattr(M.sessions(), "read_card_seat_text", None)
    except (ImportError, StopIteration):
        reader = None  # 顯式帳本下，sessions-contract 缺裝仍可巡檢。
    text = reader(acs_dir) if reader else (acs_dir / "SESSION.md").read_text(encoding="utf-8")
    m = re.search(rf'^{key}:[ \t]*"?([^"\n]*)"?[ \t]*$', text, re.M)
    return m.group(1).strip() if m else ""


def last_develop(acs_dir: Path) -> tuple[int, float | None, list[str]]:
    """最後一則開發端 ai 輪 → (輪號, 距今分鐘, ⊢ 行)。"""
    t = acs_dir / "turns"
    files = [f for f in t.rglob("*-ai.md") if not f.name.endswith(".plain.md") and f.parent.name != "discuss"] if t.is_dir() else []
    if not files:
        return -1, None, []
    f = max(files, key=M._num)
    age = (dt.datetime.now().timestamp() - f.stat().st_mtime) / 60
    marks = [ln.strip() for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip().startswith("⊢")]
    return M._num(f), age, marks


def monitor_rows() -> list[tuple[str, dict]]:
    out = []
    for f in sorted(M.STATE_DIR.glob("*.json")) if M.STATE_DIR.is_dir() else ():
        try:
            reg = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        out += [(f.stem, e) for e in (reg.values() if isinstance(reg, dict) else ()) if isinstance(e, dict) and "name" in e]
    return out


def stale_why(e: dict) -> str:
    """確定過期（可 reap）→ 原因；否則 ''。只認：啟用但程序已死（或逾寬限仍無 pid）、終止條件已達。"""
    if e.get("state") != "active":
        return ""
    if not M.live_row(e):
        last = max(dt.datetime.fromisoformat(x) for x in (e.get("last_fire"), e.get("created")) if x)
        idle = (M.now() - last).total_seconds()
        if idle < max(2 * (e.get("every_s") or 0), 3600):   # WAKE／REARM 後程序本來就退出、等模型重掛 → 不算死
            return ""
        return "程序已死" if e.get("pid") else "逾寬限仍未掛起"
    if e.get("until"):
        hit, why = M.check_until(e["until"])
        if hit:
            return f"終止條件已達（{why[:80]}）"
    return ""


def scan_monitors(hub_acs: str | None) -> dict:
    """全域監看衛生：dup＝同卡同角色跨窗 >1 個活監看；stale＝確定過期；old＝建立逾 STALE_AGE_H 仍活（只提示）；
    discuss_sup＝中心卡討論端舊制的 acs-idle 盯他卡監看（已由 hub-supervise 取代：無截止時間、不看進展）。"""
    rows = [(c, e) for c, e in monitor_rows() if e.get("state") == "active"]
    seat: dict[tuple, list] = {}
    res = {"dup": [], "stale": [], "old": [], "discuss_sup": []}
    for c, e in rows:
        own = e.get("owner") or {}
        tag = {"ccs": M.ccs8(c), "name": e["name"], "acs": own.get("acs"), "role": own.get("role")}
        why = stale_why(e)
        if why:
            res["stale"].append(dict(tag, why=why))
            continue
        if M.live_row(e):                    # 程序已退出、還在等重掛的不算重複
            seat.setdefault((M._bare(own.get("acs")), own.get("role")), []).append(tag)
        if (M.now() - dt.datetime.fromisoformat(e["created"])).total_seconds() > STALE_AGE_H * 3600:
            res["old"].append(tag)
        if hub_acs and own.get("role") == "discuss" and M.same_card(own.get("acs"), hub_acs) and str(e.get("until") or "").startswith("acs-idle:"):
            res["discuss_sup"].append(tag)
    res["dup"] = [{"acs": k[0], "role": k[1], "rows": v} for k, v in seat.items() if k[0] and len(v) > 1]
    return res


def repo_root(repo: str | None) -> Path | None:
    """帳本 repo 名 → 本機 repo 根（AI_CORE_REPOS_DIR／~/Projects）；找不到 → None。"""
    for base in (M.repos_dir(), str(Path.home() / "Projects")):
        if base and repo and (Path(base) / repo / ".git").exists():
            return Path(base) / repo
    return None


def dirty_idle(repo: str | None, idle_min: float) -> int:
    """DirtyIdle：repo 有未提交改動且最後改動已逾 idle_min 分 → 檔數；否則 0（該收尾卻沒收）。"""
    g = G.git_state(repo_root(repo))
    return len(g["status"]) if g and g["status"] and g["age_min"] >= idle_min else 0


def quota_pause(acs: str) -> tuple[float, str]:
    """QuotaGuardLaw：額度臨時帳本登記停住的卡 → (到期時間, 何時登記)；沒停或已到期 → (0, "")。帳本由 statusline-sync/scripts/quota_guard.py 寫。"""
    try:
        rows = json.loads((aicore() / "personas/fos/ledgers/quota-mode.json").read_text(encoding="utf-8"))["items"]
        until, since = max(((float(i["until"]), str(i.get("since") or "")) for i in rows
                            if i["id"].startswith("pause:") and M.same_card(i["id"][6:], acs)), default=(0, ""))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return 0, ""
    return (until, since) if until > dt.datetime.now().timestamp() else (0, "")


def quota_paused(acs: str) -> float:
    return quota_pause(acs)[0]


def ledger_cmd(key: str, state: str) -> str:
    return f"{LEDGER_CLI} set-state {key} {state} --why '中心監督' --apply"


def _turn_signals(key: str, acs: str, e: dict, live: set[str], sig: dict, w: list, h: list, act: list, cache=None) -> None:
    """卡目錄訊號：開發端在線、末輪距今、自我無作為（末輪 ⊢ 全是待裁）。"""
    d = M._acs_dir(key) or M._acs_dir(acs)
    if d is None:
        w.append("查無卡目錄")
        act.append(f"中心核對帳本條目（卡已改名／封存？）→ {ledger_cmd(key, 'closed-incomplete')}")
        return
    ccs = _fm(d, "develop_ccs")
    if ccs.lower() in ("null", "~", "''"):
        ccs = ""
    running = e.get("state") == "running"
    sig["develop_ccs"], sig["_ccs"] = M.ccs8(ccs), ccs
    sig["_activity"] = C.activity(acs, ccs, cache, d)
    sig["active"] = sig["_activity"]["active"]
    if sig["_activity"].get("guard"):
        return
    sig["develop_alive"] = bool(ccs) and any(M.same_ccs(s, ccs) for s in live)
    n, age, marks = last_develop(d)
    sig.update(last_turn=n, last_age_min=None if age is None else round(age))
    if running and not sig["develop_alive"]:
        w.append("目標 running 但開發端不在線")
        sig["offline"] = not sig["active"] and (age is None or age >= C.ACTIVE_MIN)   # 剛收尾交棒、新窗還沒登記 → 先不算
        act.append(f"叫回 {acs} 開發端接續目標輪 {e.get('goal_turn')}（session-notify／session-send 響鈴；離線就開新窗）")
    if (age or 0) >= WARN_AGE_MIN and sig.get("active"):   # 長輪施工中：沒寫新輪不等於沒做事
        h.append(f"開發端 {round(age)} 分無新輪，但對話仍在動")
    elif (age or 0) >= WARN_AGE_MIN:
        w.append(f"開發端 {round(age)} 分無新輪")
        act.append(f"推播 {acs} 開發端：「目標未完成且 {round(age)} 分無進度，回報現況或交棒」")
    elif (age or 0) >= HINT_AGE_MIN:
        h.append(f"開發端 {round(age)} 分無新輪")
    nd = dirty_idle(e.get("repo"), WARN_AGE_MIN) if (age or 0) >= WARN_AGE_MIN else 0
    if nd:
        sig["dirty_idle"] = nd
        w.append(f"{e.get('repo')} 有 {nd} 檔未提交且 {round(age)} 分無動作（該收尾卻沒收；共用 repo 歸屬由中心核對）")
        act.append(f"推播 {acs} 開發端：「有未提交改動卻沒動作，請 /session-next {acs} 收尾交棒」")
    if running and marks and all(DECIDE_RE.search(m) for m in marks):
        w.append(f"自我無作為：最新輪 {n:03d} 只剩 ⊢ 待裁、目標未清")
        act.append(f"推播 {acs} 開發端：「有 rec 就照 rec 做（IterateLaw），只有不可逆／原話互斥才待裁」；"
                   f"確實需使用者 → {ledger_cmd(key, 'awaiting-decision')}")


def _budget_signals(key: str, e: dict, sig: dict, w: list, h: list, act: list) -> None:
    """RELAY 額度：estimate＋granted−used。"""
    b = e.get("budget") or {}
    if b.get("estimate") is not None:
        left = int(b.get("estimate") or 0) + int(b.get("granted") or 0) - int(b.get("used") or 0)
        sig["relay_left"] = left
        if left <= 0 and e.get("state") == "running":
            h.append("續開次數已用完，一般卡最後一窗未達標即通報中心開發端，中心卡依 SelfExtendLaw")
        elif left == 1:
            h.append("RELAY 額度剩 1")
    if e.get("state") == "budget-exhausted":
        report = e.get("budget_report") or {}
        if report and report.get("result") != "reported":
            sig["retry_report"] = f"session_views.py relay-mark {key} --items-file /dev/null --apply"
        h.append("續開次數已用完，由中心開發端決定是否追加，不必問使用者")
        act.append(f"請中心開發端裁決並執行加額度（goal_ledger.py grant {e.get('acs') or key.rpartition(':')[2]} N --why … --apply），決定不加開再執行 {ledger_cmd(key, 'closed-incomplete')}")


def _monitor_signals(acs: str, mon: dict, w: list, h: list, act: list) -> None:
    """本卡監看：同卡同角色跨窗重複（warn）、確定過期（hint）。"""
    for x in mon["dup"]:
        if M.same_card(x["acs"], acs):
            w.append(f"{x['role']}端重複監看 {len(x['rows'])} 個")
            act.append("同卡同角色只留現任窗一個：" + "、".join(f"{r['ccs']}:{r['name']}" for r in x["rows"]) + "（請舊窗執行 monitor.py update {監看名稱} --state paused）")
    st = [x for x in mon["stale"] if M.same_card(x["acs"], acs)]
    if st:
        h.append(f"過期監看 {len(st)} 個")
        act.append(f"python3 {SELF} --hub {{hub}} --reap-stale --apply")


NONSTOP_RE = re.compile(r"查無卡目錄|開發端不在線|重複監看")


def card_ended(key: str, acs: str) -> bool:
    """卡已封存／結案 → 不再監督（帳本殘留由 goal_ledger prune 清）。找不到目錄不算結束：照舊警告「查無卡目錄」。"""
    d = M._acs_dir(key) or M._acs_dir(acs)
    if d is not None:
        return d.parent.name == "archived" or _fm(d, "status").strip("'") in ("archived", "concluded")
    repo = key.rpartition(":")[0]
    roots = ([Path(M.repos_dir()) / repo / ".ai-core"] if repo and M.repos_dir() else []) + [aicore()]
    return any(any((r / "sessions" / "archived").glob(f"*/{acs}/SESSION.md")) for r in roots)


def scope(hub: str, ledger: str | None = None, card: str | None = None) -> dict:
    """中心涵蓋所有有效目標卡，封存／結案除外；--card 僅供單卡查詢。"""
    ents = {k: e for k, e in active_entries(load_ledger(hub, ledger)).items() if not card_ended(k, e.get("acs") or k.rpartition(":")[2])}
    if card:
        return {k: e for k, e in ents.items() if M.same_card(k, card)}
    return ents


def judge(key: str, e: dict, live: set[str], mon: dict, cache=None) -> dict:
    """單卡訊號 → verdict＋reasons＋actions（推播開發端的話／中心改帳本指令）。"""
    acs = e.get("acs") or key.rpartition(":")[2]
    sig: dict = {"key": key, "acs": acs, "state": e.get("state"), "goal": (e.get("goal") or "")[:60]}
    w, h, act = [], [], []
    until = quota_paused(key)
    if until:                    # 停住是照規則來的，不是停滯：不催、不計爬山
        t = dt.datetime.fromtimestamp(until).strftime("%m/%d %H:%M")
        return {**sig, "quota_paused": t, "verdict": "ok", "stoppable": False, "reasons": [f"暫停中，到 {t} 為止"], "actions": []}
    _turn_signals(key, acs, e, live, sig, w, h, act, cache)
    _budget_signals(key, e, sig, w, h, act)
    _monitor_signals(acs, mon, w, h, act)
    sig["verdict"] = "warn" if w else "hint" if h else "ok"
    sig["stoppable"] = sig.get("develop_alive") is not False and any(not NONSTOP_RE.search(x) for x in w)
    # ↑ 設計表 S5 重複監看／S6 不在線／查無卡目錄 → 不列停窗；開發端不在線＝沒有窗可停，其他訊號也不累積
    sig["reasons"], sig["actions"] = w + h, act
    return sig


def climb_card(c: dict, e: dict, do_tick: bool, hub="") -> None:
    """併入爬山狀態；停得了的 warn 連續達 STOP_N → stop-candidate（只標記，見 references/supervise-stop-threshold.formula.md）。
    叫醒看 warn_streak／off_streak，停窗看 stop_streak：不在線的卡沒有窗可停，但一定要叫得醒人。"""
    ccs, warn = c.pop("_ccs", ""), c["verdict"] == "warn"
    if do_tick and c.get("quota_paused"):
        C.hold(c["key"], e, quota_pause(c["key"])[1])
    climbing = e.get("state") == "running" and not c.get("quota_paused")      # 額度用盡＝等中心裁，不計爬山
    observed = c.pop("_activity", None)
    if climbing and observed is None:
        observed = C.activity(c["acs"], ccs)
    guard = (observed or {}).get("guard")
    if guard:
        c.update(verdict="ok", stoppable=False, reasons=[guard], actions=[])
        climbing = False
    writes = []
    if do_tick and climbing:
        st = C.tick(c["key"], e, c["acs"], ccs, warn, warn and c.get("stoppable", True),
                    bool(c.get("offline")), observed, persist=lambda key, value: writes.append(value))
    else:
        st = C.current(c["key"], e)
    c["climb"] = {k: st.get(k) for k in ("status", "stall", "restarts", "lateral", "best", "deadline", "note", "event")}
    c.update({k: st.get(k, 0) for k in ("warn_streak", "stop_streak", "off_streak")})
    c["ticked"] = do_tick and climbing and not st.get("skipped")
    if guard:
        c["climb"].update(event=None, note=guard)
    c["stop_candidate"] = climbing and c["stop_streak"] >= STOP_N
    c["climb_line"] = C.line(st, c["acs"], ledger_cmd(c["key"], "stopped"), c["key"]) if climbing else ""
    if c["ticked"] and st.get("pending"):
        c["pending"] = st["pending"]
        return
    if c["ticked"] and ccs:
        c["climb_line"] = "\n".join(x for x in (model_line(c, ccs), c["climb_line"]) if x)

    if writes:
        C.stage(c["key"], writes[0], due_lines(hub, c), hub=hub, acs=c["acs"])
        if writes[0].get("pending"):
            c["pending"] = writes[0]["pending"]


def model_line(c: dict, ccs: str) -> str:
    """ModelWatchLaw 第二道：開發窗降級／被拒答 → 每個事件對監督端報一次。只換當輪或子代理的由收工閘處理，不叫醒監督端。"""
    r = W.check(c["acs"], ccs, "supervise")
    new = [e for e in r["new"] if e["kind"] != "transient"]
    if not new:
        return ""
    act = (f"核對後 {ledger_cmd(c['key'], 'awaiting-decision')}，如實告訴使用者" if r["stop"] else
           "確認開發端已交棒換新窗；卡住交不了就另開新開發端；告訴使用者卡在哪一步" if r["refused"] >= W.STUCK_N and all(e["kind"] == "refused" for e in new) else
           "告訴使用者卡在哪一步；回看起因" if all(e["kind"] == "refused" for e in new) else "確認開發端已交棒；還沒就推播它 /session-next")
    return f"CLIMB_DEGRADED {c['acs']}｜{W.advise(c['acs'], new, r['streak'], r['refused'], 'supervise')}｜→ {act}"


def inspect(hub: str, ledger: str | None = None, hub_acs: str | None = None, card: str | None = None, do_tick: bool = False) -> dict:
    led = load_ledger(hub, ledger)
    mon = scan_monitors(hub_acs)
    if led is None:
        return {"hub": hub, "card": card, "ledger": "none", "cards": [], "monitors": mon}
    live, ents = live_sessions(), scope(hub, ledger, card)
    cache = {}
    cards = [judge(k, e, live, mon, cache) for k, e in sorted(ents.items())]
    for c in sorted(cards, key=lambda c: C.load(c["key"]).get("last_tick") or ""):   # 最久沒量的先量（一輪判準時間有上限）
        c["actions"] = [a.replace("{hub}", hub) for a in c["actions"]]
        if do_tick:
            with C.locked(c["key"]):
                climb_card(c, ents[c["key"]], True, hub)
        else:
            climb_card(c, ents[c["key"]], False, hub)
    return {"hub": hub, "card": card, "ledger": "ok", "ledger_file": ledger, "running": len(cards), "cards": cards, "monitors": mon}


def card_events(hub: str, c: dict) -> list[str]:
    out = [c["climb_line"]] if c.get("climb_line") else []
    if c["verdict"] != "ok":
        sc = stop_hint(hub, c) if c.get("stop_candidate") else ""
        out.append(f"SUPERVISE_{c['verdict'].upper()} {c['acs']}｜{'；'.join(c['reasons'])}{sc}｜→ {' ／ '.join(c['actions']) or '無'}")
    return out


def due_lines(hub, c):
    n, off = c["warn_streak"], c.get("off_streak", 0)
    due = off % 2 == 1 if off else n >= 2 and n % 2 == 0
    warn = c["verdict"] == "warn" and due and c["climb"]["status"] not in C.CLOSED
    return card_events(hub, c) if c["ticked"] and (c.get("climb_line") or warn) else []


def receipt(c):
    return f"SUPERVISE_ID {c['key']} {c['pending']['id']}"


def pending_lines(hub, c):
    out = [receipt(c), *c["pending"]["lines"]]
    if c["pending"].get("requires_disposition"):
        cmd = shlex.join(["python3", str(SELF), "--hub", hub, "--dispose", c["key"], c["pending"]["id"]])
        out.append(f"→ 核對並處置後記回執：{cmd} --why '實際處置與理由' --apply")
    return out


def wake_events(r: dict) -> list[str]:
    """GateLaw：值得叫醒模型的事件——爬山事件；開發端不在線第 1 次起每隔一次；其他 warn 連 2 次起每隔一次；其餘靜默（一般提示留給下次一併看）。
    額度用盡的卡不計次，僅通報尚未確認時提醒補送；爬山已失效／到期的卡報完就安靜，不因一般警告再叫。"""
    out = []
    for c in r["cards"]:
        if c.get("retry_report"):
            out.append(f"SUPERVISE_HINT {c['acs']} 額度通報尚未確認送達 → {c['retry_report']}")
        if c.get("pending"):
            out.extend(pending_lines(r["hub"], c))
        else:
            out.extend(due_lines(r["hub"], c))
    return out + ([host_line()] if out and not r.get("card") else [])


def host_line() -> str:
    """中心事件附一行額度與硬體現況：只轉述 statusline-sync 與 self-management-contract 的輸出，不自己量；一般卡不附。"""
    root = SELF.parents[3]

    def ask(skill: str, script: str, keep) -> str:
        sc = next((p for d in M._xpkg_dirs(skill, root) if (p := d / "scripts" / script).is_file()), None)
        try:
            out = subprocess.run([sys.executable, str(sc), "status"], capture_output=True, text=True, timeout=5) if sc else None
            return "；".join(keep([x.strip() for x in out.stdout.splitlines()])) if out and out.returncode == 0 else ""
        except (OSError, subprocess.SubprocessError):
            return ""

    quota = ask("statusline-sync", "quota_guard.py", lambda ls: [x for x in ls if x.startswith("5 小時") or x.startswith("停住")])
    host = ask("self-management-contract", "resgate.py", lambda ls: [x for x in ls if x.startswith(("燈號", "Windows 可用"))]
               + [f"重活 執行中 {sum(x.startswith('running') for x in ls)}、排隊 {sum(x.startswith('waiting') for x in ls)}"])
    return f"SUPERVISE_HOST 額度：{quota or '無資料'}｜硬體：{host or '無資料'}"


def events(r: dict) -> list[str]:
    if r["ledger"] == "none" or not r["cards"]:
        return [f"SUPERVISE_IDLE_END {r['hub']}：帳本{'不存在' if r['ledger'] == 'none' else '無要監督的 running 條目'}，監督結束"]
    out = []
    for c in r["cards"]:
        if c.get("pending"):
            out.extend(pending_lines(r["hub"], c))
        else:
            out.extend(card_events(r["hub"], c))
    m = r["monitors"]
    for x in m["discuss_sup"]:
        out.append(f"SUPERVISE_HINT 中心討論端仍掛舊制監看 {x['ccs']}:{x['name']}（已由 hub-supervise 取代）→ 該窗 monitor.py archive {x['name']}")
    if m["stale"]:
        out.append(f"SUPERVISE_HINT 過期監看 {len(m['stale'])} 個 → python3 {SELF} --hub {r['hub']} --reap-stale --apply")
    return out or [f"SUPERVISE_OK {r['hub']}：{len(r['cards'])} 卡皆正常"]


def stop_hint(hub: str, c: dict) -> str:
    on, why = stop_enabled()
    if on:
        return f"｜STOP_CANDIDATE（第 {c['stop_streak']} 次 warn）→ 走停窗：python3 {SELF} --hub {hub} --stop {c['acs']}（停窗＝最後警告＋要求該窗交棒，由新開發端窗續做同卡；卡不停、不殺程序）"
    return f"｜stop-candidate（連 {c['stop_streak']} 次 warn；停窗開關已關：{why}，只回報中心）"


def reap(apply: bool) -> dict:
    """只收確定過期者（stale_why 非空）：標 state=done＋done_why（程序若還在 ≤5s 讀登記簿自退；死程序直接收帳）。"""
    hits = []
    for c, e in monitor_rows():
        why = stale_why(e)
        if not why:
            continue
        hits.append({"ccs": M.ccs8(c), "name": e["name"], "why": why})
        if apply:
            with M.Reg(c) as r:
                cur = r.get(e["name"])
                if cur and cur.get("state") == "active":
                    cur.update(state="done", done_why=f"supervise reap：{why}")
    return {"result": "ok", "action": "reap", "apply": apply, "reaped" if apply else "would_reap": hits}


def q(v: str) -> str:
    return "'" + str(v).replace("'", "'\\''") + "'"


def register_cmd(hub: str, acs: str) -> str:
    base = f"python3 {SELF} --hub {hub} --hub-acs {acs}"
    goal = ("監督中心各卡執行目標（每 30 分，有狀況才叫醒）：照上方 CLIMB_／SUPERVISE_ 事件行的「→」逐項做；"
            f"要看全貌跑 {base} --events（唯讀）；STOP_CANDIDATE 照該行停窗計畫做")
    return (f"python3 {MON} create {NAME} --every {EVERY} --goal {q(goal)} --gate {q(base + ' --gate')} "
            f"--until {q(f'cmd:{base} --idle --seat discuss')} --link acs:{acs}")


def pending(hub: str, ledger: str | None = None) -> dict:
    """還要監督的卡：running／額度用盡，且未到期、未因爬山失效收工。"""
    return {k: e for k, e in scope(hub, ledger).items() if not C.closed(k, e, bool(quota_paused(k)))}


def enter(hub: str, acs: str, ccs: str, ledger: str | None = None, card: str | None = None) -> dict:
    """討論端進場：有要監督的 → 要掛；本窗真的在看 → 免；同卡舊討論端留有一筆（活或死）→ 走 monitors.inherit（--takeover，順手結束舊筆）；
    否則回照抄指令。本窗那筆已死（重開機後同一窗續開）→ 照樣回指令。"""
    if card or M.supervise_block(NAME, {"acs": acs, "role": "discuss"}, ccs, hub):
        return {"need": False}
    n = len(pending(hub, ledger))
    if not n:
        return {"need": False, "running": 0}
    mine = [(c, e) for c, e in M.card_rows(acs, role="discuss", orphans=True) if e["name"] == NAME]
    if any(c == ccs and e.get("pid") and M.live_row(e) for c, e in mine):
        return {"need": False, "running": n, "have": "本窗已掛"}
    if any(c != ccs for c, _ in mine):
        return {"need": True, "running": n, "via": "inherit"}
    return {"need": True, "running": n, "register": register_cmd(hub, acs)}


def idle(hub: str, ledger: str | None, card: str | None, seat: str | None) -> tuple[bool, str]:
    """卡端與開發端監督直接退場；正式中心討論端等所有有效目標結束。"""
    if card or not seat:
        return True, f"SUPERVISE_IDLE_END {hub}：執行目標監督由正式中心最新討論端承接（hub-supervise），若未開請開啟中心討論端"
    ents = scope(hub, ledger)
    left = {k: e for k, e in ents.items() if not C.closed(k, e, bool(quota_paused(k)))}
    if left:
        return False, f"{hub}：{len(left)} 卡仍 running"
    why = "；".join(f"{k.rpartition(':')[2]} {C.closed(k, e, bool(quota_paused(k)))}" for k, e in ents.items())
    return True, f"SUPERVISE_IDLE_END {hub}：{why or '帳本無 running 條目'}"


STOP_KEY = "supervise_stop"   # 停窗開關鍵：缺＝on（預設允許中心開發端停窗），"off"／false＝關


def stop_cfg() -> Path:
    """StopSwitchLaw（261130 使用者回饋）：
    開關存 FOS 人格帳本 personas/fos/ledgers/session.json 的 supervise_stop；人格帳本目錄不在才回舊址 config/session.json。"""
    if os.environ.get("SUPERVISE_STOP_CFG"):
        return Path(os.environ["SUPERVISE_STOP_CFG"])
    new = aicore() / "personas" / "fos" / "ledgers" / "session.json"
    old = aicore() / "config" / "session.json"
    return old if (old.exists() and not new.parent.is_dir()) else new


def _cfg() -> dict:
    try:
        d = json.loads(stop_cfg().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def stop_enabled() -> tuple[bool, str]:
    """→ (允許停窗, 依據)。環境變數 SUPERVISE_STOP（臨時覆寫）≻ 帳本 supervise_stop ≻ 預設 on。"""
    env = os.environ.get("SUPERVISE_STOP", "").strip().lower()
    if env:
        return env not in OFF_VALUES, f"環境變數 SUPERVISE_STOP={env}"
    v = _cfg().get(STOP_KEY)
    if v is None:
        return True, "預設允許（帳本未設 supervise_stop）"
    on = str(v).strip().lower() not in OFF_VALUES
    return on, f"{stop_cfg()} supervise_stop={v}"


OFF_VALUES = ("off", "false", "0", "no", "none")


def stop_switch(val: str, quote: str | None, source: str | None, apply: bool) -> dict:
    """使用者一句話關／開（例「停窗關掉」）→ AI 寫帳本 supervise_stop＋原話出處（留紀錄，程式只讀開關值）。"""
    d = _cfg()
    log = (d.get("supervise_stop_log") or [])[-19:]
    log.append({"value": val, "quote": quote, "source": source,
                "at": dt.datetime.now().astimezone().isoformat(timespec="seconds")})
    d[STOP_KEY] = val
    d["supervise_stop_log"] = log
    if apply:
        stop_cfg().parent.mkdir(parents=True, exist_ok=True)
        tmp = stop_cfg().with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, stop_cfg())
    return {"result": "ok" if apply else "dry-run", "cfg": str(stop_cfg()), STOP_KEY: val}


def stop(hub: str, card: str, ledger: str | None = None) -> tuple[dict, int]:
    """停窗：開關關 → 拒（exit 3）；查無目標卡或保護命中 → 附證據拒（exit 4）；都過 → 寫快照並輸出停窗計畫，永不直接殺程序。"""
    on, why = stop_enabled()
    if not on:
        return {"result": "refused", "why": f"停窗開關已關（{why}）；本階段只提示／警告",
                "design": "monitor-contract/references/supervise-stop-threshold.formula.md"}, 3
    key, e = next(iter(scope(hub, ledger, card).items()), (None, None))
    if not e:
        return {"result": "refused", "why": f"中心 {hub} 沒有 {card} 的有效執行目標"}, 4
    acs = e.get("acs") or key.rpartition(":")[2]
    d = M._acs_dir(key) or M._acs_dir(acs)
    git = G.card_git(repo_root(e.get("repo")), acs)
    out = {"card": card, "hub": hub, "executed": False, "switch": why, "protect": G.protect(acs, d, _fm(d, "develop_ccs") if d else "", git)}
    if any(x["hit"] for x in out["protect"]):
        return dict(out, result="protected", why="誤停保護命中，維持警告、不停窗"), 4
    mons = [dict(m, ccs=c) for c, m in monitor_rows() if m.get("state") == "active" and M.same_card((m.get("owner") or {}).get("acs"), acs)]
    snap = G.snapshot(hub, acs, git, last_develop(d)[0], mons, e)
    return dict(out, result="plan", snapshot=str(snap), restore=ledger_cmd(key, "running"),
                plan=[f"SendMessage／session-send {card} 開發端：最後警告＋要求 session-next 交棒（新開發端窗續做同卡，卡不停）",
                      "15 分內未交棒 → 回報中心由使用者決定（不 kill）"]), 0


def require_supervisor(hub, hub_acs):
    sid = M.ccs_of(None)
    own = M.owner_of(sid)
    blocked = M.supervise_block(NAME, own, sid, hub)
    if blocked or (hub_acs and not M.same_card(own["acs"], hub_acs)):
        M.die(blocked or "SuperviseSeat：中心 ACS 不符")
    return sid


def dispose_event(a):
    key, rid = a.dispose
    why = (a.why or "").strip()
    if not why or not re.fullmatch(r"[a-f0-9]{32}", rid):
        M.die("--dispose 需有效的事件編號與 --why 處置理由")
    sid = require_supervisor(a.hub, a.hub_acs) if a.apply else None
    out = C.dispose(a.hub, key, rid, why, sid, a.apply)
    M.emit(out)
    return 2 if out["result"] == "refused" else 0


def main() -> int:
    p = argparse.ArgumentParser(description="執行目標監督（SuperviseLaw／ClimbLaw）")
    p.add_argument("--hub", required=True)
    p.add_argument("--ledger")
    p.add_argument("--hub-acs", help="中心 ACS（查中心討論端殘留監督監看）")
    p.add_argument("--card", help="唯讀查詢指定卡")
    p.add_argument("--seat", choices=["discuss"], help="--idle：由討論端掛的監督（缺＝舊制開發端掛的）")
    p.add_argument("--tick", action="store_true", help="這次計入巡檢次數（預設唯讀）")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--gate", action="store_true")
    g.add_argument("--json", action="store_true")
    g.add_argument("--events", action="store_true")
    g.add_argument("--idle", action="store_true")
    g.add_argument("--reap-stale", action="store_true")
    g.add_argument("--enter", action="store_true")
    g.add_argument("--unhandled", action="store_true", help="查詢未記處置回執的方向指正／失效停手事件")
    g.add_argument("--dispose", nargs=2, metavar=("KEY", "ID"), help="按 SUPERVISE_ID 記處置回執")
    g.add_argument("--stop", metavar="CARD")
    g.add_argument("--stop-switch", choices=["on", "off"], help="停窗開關（寫 FOS 人格帳本 session.json supervise_stop；預設 on）")
    p.add_argument("--quote", help="使用者原話（--stop-switch 留紀錄）")
    p.add_argument("--why", help="--dispose 實際處置與理由")
    p.add_argument("--source", help="使用者原話所在 turn 檔（repo 根相對，留紀錄）")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--acs")
    p.add_argument("--ccs")
    a = p.parse_args()
    if a.unhandled:
        M.emit({"hub": a.hub, "events": C.unhandled(a.hub, a.card)})
        return 0
    if a.dispose:
        return dispose_event(a)
    if a.idle:
        done, why = idle(a.hub, a.ledger, a.card, a.seat)
        print(why)
        return 0 if done else 1
    if a.reap_stale:
        M.emit(reap(a.apply))
        return 0
    if a.enter:
        if not (a.acs and a.ccs):
            M.die("--enter 需 --acs 與 --ccs")
        M.emit(enter(a.hub, a.acs, a.ccs, a.ledger, a.card))
        return 0
    if a.stop_switch:
        M.emit(stop_switch(a.stop_switch, a.quote, a.source, a.apply))
        return 0
    if a.stop:
        out, rc = stop(a.hub, a.stop, a.ledger)
        M.emit(out)
        return rc
    if a.card and (a.tick or a.gate):
        M.die("--card 僅供唯讀查詢，巡檢由正式中心最新討論端承接")
    if a.tick or a.gate:
        require_supervisor(a.hub, a.hub_acs)
        if a.ledger or os.environ.get("SUPERVISE_LEDGER"):
            path = ledger_path(a.hub, a.ledger)
            expected = M.sessions().PP.hub_monitor_path(aicore(), a.hub)
            if not path or path.resolve() != expected.resolve():
                M.die("SuperviseSeat：巡檢帳本與中心不符")
    r = inspect(a.hub, a.ledger, a.hub_acs, a.card, a.tick or a.gate)
    if a.gate:
        ev = wake_events(r)
        print("\n".join(ev), flush=True)
        if not os.environ.get("MONITOR_GATE_RECEIVER"):
            C.acknowledge("\n".join(ev))
        return 0 if ev else 1
    if a.events:
        print("\n".join(events(r)), flush=True)
    elif a.json:
        M.emit(r)
    else:
        for c in r["cards"]:
            print(f"{c['verdict']:<5} {c['acs']}｜{'；'.join(c['reasons']) or '—'}" + ("｜stop-candidate" if c.get("stop_candidate") else ""))
        print(f"ledger: {r['ledger']}｜監看 dup {len(r['monitors']['dup'])}／stale {len(r['monitors']['stale'])}")
    if a.tick:
        receipts = [receipt(c) for c in r["cards"] if c.get("pending")]
        if not (a.events or a.json):
            print("\n".join(wake_events(r)), flush=True)
        sys.stdout.flush()
        C.acknowledge("\n".join(receipts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
