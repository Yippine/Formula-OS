#!/usr/bin/env python3
"""goal_ledger.py — 中心監看帳本（GoalLedgerLaw／GoalBudgetLaw）。

帳本：優先使用 hub-cards 同目錄的 hub-monitor-{hub}.json，僅存 sessions 舊帳時沿用舊址；中心開發端維護。
執行目標（RELAY.json `goal`）之「狀態」唯一正本＝本帳 entries[{repo}:{acs}].state；hub cards 只顯示 Goal 欄文字。
額度計數（estimate／granted／used）卡端執行期存 RELAY.json `goal_budget`（無中心也能擋續開），每次變動鏡像進本帳。

schema（中心 30 分監督只讀此介面，鍵名凍結）：
  {"version":1,"hub":"personal","updated":ISO,
   "entries":{"{repo}:{acs}":{"acs","repo","goal","goal_turn","state","kind","budget":{"estimate","granted","used"},
              "history":[{"ts","from","to","by","why"}],"monitors":[{"id","ccs","role","until","created","status"}],"updated"}},
   "archived":[]}
  budget.basis 可記 open／rate／suggested（可為 null），綁定時另記 adopted／why（初估採用次數與理由）。

子命令（寫入預設乾跑，--apply 才寫；輸出單一 JSON）：
  list [--hub H] [--state S] [--json]     show {acs}
  set-state {acs} {state} --why … [--kind iterate|review] [--by X] --apply
  grant {acs} N --why … --apply           加開 N 次（budget-exhausted → running）
  confirm {acs} --apply                   使用者確認 OK → confirmed（已封存條目就地補記）＋清 hub cards Goal 欄
  prune [--hub H] --apply                 清孤兒：卡已結案／封存 → 以 closed-incomplete 封存；殘留在 entries 的已結束條目 → 移進 archived[]
  sync [--hub H] --apply                  從各卡 RELAY.json goal 回溯建立 entries
  standing list|add|rm [--hub H] [--acs A] --apply   常設型卡清單（StandingGoalLaw；缺＝發片卡預設）
  suggest {acs} --text 交辦             送件建議 goal: set｜append｜none（GoalMountLaw）
  bind｜estimate｜link｜sort｜archive      綁定、估算、連結、排序、封存（goal_atoms.py，用法見該檔檔頭）
  check-set｜check-run                    驗收判準：設定並鎖定、實跑打分（goal_check.py，用法見該檔檔頭）
  monitor-mirror --acs A --ccs C --id NAME --role R [--until U] [--created T] [--goal G] --status active|ended --apply
環境變數 GOAL_LEDGER=off → 一律視為找不到中心（hub_ledger: none；測試隔離用）。
"""
import argparse
import fcntl
import json
import os
import sys
from contextlib import ExitStack, nullcontext
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import goal_guard
from closeout_trial import goal_observe
import session_views as sv  # noqa: E402
from goal_ledger_location import (  # noqa: E402,F401
    LEDGER_FMT, _off, center_dir, ledger_path, locate, verify_write_location, write_lock_path,
)
from goal_ledger_records import (  # noqa: E402,F401 — 轉出既有帳本條目介面
    HISTORY_MAX, MONITORS_MAX, RESTORABLE, STATES, _blank, _now, _stamp_card, archive_entry, current,
    last_archived, record_goal_update, restore_entry, transition,
)
from goal_report import report_hub  # noqa: E402

VERSION = 1
CARD_KEY = "Goal"
# 卡住續開的狀態（relay_plan 拒絕）；budget-exhausted 另由次數判（一般卡用完即停）
BLOCK_STATES = ("awaiting-decision", "budget-exhausted", "closed-incomplete", "stopped")
# 轉入即從 RELAY.json 移除 goal（不再續開、不再催 GoalFresh）
DROP_RELAY_STATES = ("awaiting-decision", "closed-incomplete", "stopped")
CONFIRMABLE = ("achieved-unconfirmed", "awaiting-decision", "closed-incomplete", "stopped")
KINDS = ("iterate", "review")
SOURCES = ("standing", "goal", "iterate", "manual")   # iterate＝261224 前 -w iterate 綁的舊目標，照舊有效，不再新增
# StandingGoalLaw：帳本頂層 standing 缺 → 此預設
DEFAULT_STANDING = ("260101-demo-245d0a",)
GOAL_RE = __import__("re").compile(r"(?:^|[\s`])-w\s+(?:goal|rsi)(?![\w-])|(?<!非)達標式")
# GoalEndLaw（261130 使用者回饋）：轉入下列狀態 → 同輪結束該卡活監看
END_STATES = ("achieved-unconfirmed", "awaiting-decision", "closed-incomplete", "stopped", "confirmed", "superseded")
# GoalArchiveLaw：轉入即同輪移進 archived[]＋清 Goal 欄；
# awaiting-decision（球在使用者）、budget-exhausted（球在中心）尚未結束，留在 entries
ARCHIVE_STATES = ("achieved-unconfirmed", "closed-incomplete", "stopped", "confirmed", "superseded")


# ---------------------------------------------------------------- 定位：ACS → 中心／repo／卡／帳本路徑

def locate_entry(acs):
    """改既有條目用：先 locate；卡已不在卡檔（封存後移除）→ 掃各中心帳本的條目鍵（現行 ≻ 封存）。給了 repo 前綴就要相符；
    同名落在多處 → 拒絕，要求帶 repo 前綴。回傳的 card=None＝卡檔無此卡，不寫 Goal 欄。"""
    loc = locate(acs)
    repo, name = (None, Path(str(acs)).name) if not isinstance(acs, str) or "/" in acs else sv.split_target(acs)
    if _off() or (loc and repo in (None, loc["repo"])):
        return loc
    for part in ("entries", "archived"):
        hits = {}
        for h, cards_path in sv.hub_cards_paths().items():
            root = sv.PP.root_of_cards_path(cards_path)
            lp = ledger_path(h, root=root, cards_path=cards_path)
            if not lp or not Path(lp).is_file():
                continue
            d = load(lp)
            for e in (d["entries"].values() if part == "entries" else d["archived"]):
                if isinstance(e, dict) and e.get("acs") == name and repo in (None, e.get("repo")):
                    key = "%s:%s" % (e.get("repo"), name)
                    hits[(lp, key)] = {"hub": h, "repo": e.get("repo"), "card": None, "acs": name,
                                       "root": str(root), "cards_path": str(cards_path), "path": lp, "key": key}
        if len(hits) > 1:
            raise RuntimeError("%s 在帳本有多筆（%s）；請帶 repo 前綴" % (name, "、".join(k for _, k in hits)))
        if hits:
            return next(iter(hits.values()))
    if loc and not _same_repo(repo, loc):   # 帳本沒有這個前綴的條目：只有前綴是同一 repo 的目錄名才沿用卡檔定位
        raise RuntimeError("帳本沒有 %s:%s；卡檔裡同名的是 %s，無法確認是同一張卡。要改那張請寫 %s" % (repo, name, loc["key"], loc["key"]))
    return loc


def _same_repo(repo, loc):
    """前綴＝repo 目錄名時，它的 .ai-core 與卡檔那張卡的是否同一個。不走 acs_dir_of(前綴)：它找不到卡會退回全域找，同名卡會被誤認。"""
    root = _repo_root_of(loc["key"])
    if not (repo and root):
        return False
    bases = [b for b in (sv.repos_dir(), Path.home() / "Projects") if b]   # 沒設 repo 根的機器 → 退回慣用位置
    return any(d.is_dir() and d.resolve() == Path(root).resolve() for d in (Path(b) / repo / ".ai-core" for b in bases))


def load(path):
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(d, dict):
            d.setdefault("entries", {}); d.setdefault("archived", [])
            return d
        raise ValueError("中心帳本格式錯誤")
    except FileNotFoundError:
        pass
    return {"version": VERSION, "hub": Path(path).stem[len("hub-monitor-"):], "updated": None, "entries": {}, "archived": []}


class _Locked:
    """flock＋讀；__exit__ 時若 dirty 則原子寫（fsio._atomic_write）。apply=False 不鎖不寫。"""

    def __init__(self, path, apply, loc=None, *, hub=None):
        self.path, self.apply, self.loc = str(path), apply, loc
        self.hub = hub
        self.locks = ExitStack()

    def _lock(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
        self.locks.callback(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX)

    def __enter__(self):
        try:
            if self.apply:
                lock = write_lock_path(self.path, self.loc, self.hub).resolve()
                self._lock(lock)
                verify_write_location(self.path, self.loc, self.hub)
                target_lock = Path(self.path + ".lock").resolve()
                if target_lock != lock:
                    self._lock(target_lock)
                Path(self.path).parent.mkdir(parents=True, exist_ok=True)
            self.data = load(self.path)
        except BaseException:
            self.locks.close()
            raise
        self.dirty = False
        return self

    def __exit__(self, et, *_):
        try:
            if self.apply and self.dirty and et is None:
                _stamp_card(self.data, self.loc)
                self.data["version"] = VERSION
                self.data["updated"] = _now()
                sv._atomic_write(self.path, json.dumps(self.data, ensure_ascii=False, indent=1) + "\n")
        finally:
            self.locks.close()


def _end_monitor(mid, ccs, why):
    """monitor.py update {id} --ccs {ccs} --state done --done-why {why}（既有結束路徑；跨包走 XpkgStub）。"""
    import subprocess
    root = Path(__file__).resolve().parents[3]
    cands = [d / "scripts" / "monitor.py" for d in _xpkg_dirs("monitor-contract", root)]
    mp = next((c for c in cands if c.is_file()), None)
    if mp is None:
        return "skip：找不到 monitor.py"
    env = dict(os.environ, GOAL_LEDGER="off")   # 帳本已由呼叫端標 ended，免回鏡像（防鎖重入）
    p = subprocess.run([sys.executable, str(mp), "update", mid, "--ccs", ccs, "--state", "done", "--done-why", why],
                       capture_output=True, text=True, timeout=60, env=env)
    return "ok" if p.returncode == 0 else "錯誤：%s" % (p.stdout or p.stderr)[-200:]


def end_monitors(e, state, apply=True):
    """離開 running → 收回本卡 active 監看；hub-supervise 由全中心目標決定終止；→ 待收清單。須在帳本鎖內呼叫標記，
    實際 monitor.py 結束由 finish_monitors 於鎖外執行。"""
    if state not in END_STATES:
        return []
    todo = [m for m in e.get("monitors") or [] if m.get("status") == "active" and m["id"] != "hub-supervise"]
    if apply:
        for m in todo:
            m.update(status="ended", ended_why="goal-%s" % state)
    return [(m["id"], m["ccs"], "goal-%s" % state) for m in todo]


def finish_monitors(todo, apply=True):
    results = []
    for i, c, w in todo:
        try:
            result = _end_monitor(i, c, w) if apply else "dry-run"
        except Exception as exc:
            result = "錯誤：%s" % exc
        results.append({"id": i, "ccs": c[:8], "result": result})
    return results


# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _by(by=None):
    return by or (sv.ccs8(os.environ.get("CLAUDE_CODE_SESSION_ID", "")) or "script")


def residual_goal(st, entry):
    """中心已終止的同一筆卡端目標。舊資料用目標文字與終止輪比對。"""
    e = entry or {}
    goal = sv.relay_goal_override(st)
    if not goal or goal != e.get("goal") or e.get("state") not in END_STATES:
        return False
    version = st.get("goal_version")
    if version or e.get("goal_version"):
        return bool(version) and version == e.get("goal_version")
    try:
        return int(st.get("goal_turn") or 0) <= int(e["state_turn"])
    except (KeyError, TypeError, ValueError):
        # 舊版 clear／confirm 可能沒記 state_turn，只能辨識相同的目標確認輪。
        return st.get("goal_turn") == e.get("goal_turn")


def drop_relay_goal(st, *, confirmed=False):
    for k in ("goal", "goal_turn", "goal_version"):
        st.pop(k, None)
    if confirmed:
        for k in ("goal_budget", "goal_hub"):
            st.pop(k, None)


def ended_relay_goal(acs_dir, st):
    return residual_goal(st, entry_of(acs_dir)[1])


# ---------------------------------------------------------------- hub cards Goal 欄（顯示用；寫入器＝sv_cards_write）

def card_goal(loc, text, apply=True):
    """text 非空 → 設 Goal 欄；None → 移除 Goal 欄。失敗不擋（回錯誤字串）。"""
    if not loc or not loc.get("card") or not apply:
        return None
    try:
        if text:
            fn = lambda t: sv.set_field(t, loc["repo"], loc["card"], CARD_KEY, [text])  # noqa: E731
        else:
            import card_merge
            fn = lambda t: card_merge.drop_field(t, loc["repo"], loc["card"], CARD_KEY)  # noqa: E731
        sv.patch_file(loc["cards_path"], fn, True)
        return "ok"
    except Exception as e:  # noqa: BLE001
        return "錯誤：%s" % e


# ---------------------------------------------------------------- sv_relay 掛勾（卡端 goal 變動 → 中心帳本）

def _set_entry(L, todo, loc, e, acs_dir, goal, goal_turn, source, by, now):
    ents = L.data["entries"]
    if e and e.get("goal") and e.get("goal") != goal:
        old = dict(e)
        if e.get("state") != "confirmed":   # 已確認者照原樣封存；就地改寫會讓舊目標的結局消失
            transition(old, "superseded", by, "新目標取代：%s" % goal, now)
        todo.extend(end_monitors(old, "superseded", L.apply))
        L.data["archived"].append(dict(old, archived=_now(now)))
        e = None
    if not e:
        e = ents[loc["key"]] = _blank(loc)
    e.update(goal=goal, goal_turn=goal_turn)
    if is_standing(acs_dir, L.data):
        e["source"] = "standing"
    elif source:
        e["source"] = source
    _glog(e, "set", goal, by, now)
    return e


def on_goal(acs_dir, op, goal, goal_turn, budget, why=None, apply=True, now=None, by=None, source=None, expected=None,
            *, goal_version=None):
    """op∈set｜append｜keep｜clear｜used → 帳本同步；→ {hub_ledger: path｜none, state?, card?}。"""
    loc = locate_entry(acs_dir) if op == "clear" else locate(acs_dir)
    expected = goal_guard.expected_snapshot(acs_dir, loc, op, apply, expected)
    if not loc:
        if apply and op == "clear" and goal and not _off():
            raise RuntimeError(REBIND)
        return {"hub_ledger": "none", "hint": REBIND}
    by = _by(by)
    out = {"hub_ledger": loc["path"]}
    todo = []
    with _Locked(loc["path"], apply, loc) as L:
        goal_guard.verify(L.data, loc, expected)
        ents = L.data["entries"]
        e = ents.get(loc["key"])
        exhausted = (e or {}).get("state") == "budget-exhausted" and not sv.relay_hub(acs_dir)
        waiting = exhausted and not sv.goal_budget({"goal_budget": budget})["left"]
        report = (e or {}).get("budget_report")
        if op == "set":
            prev = current(L.data, loc["key"]) or {}
            if prev.get("state") == "achieved-unconfirmed" and prev.get("budget_report") and not sv.relay_hub(acs_dir):
                waiting = not sv.goal_budget({"goal_budget": budget})["left"]
                report = prev["budget_report"]
            e = _set_entry(L, todo, loc, e, acs_dir, goal, goal_turn, source, by, now)
            if waiting:   # 換題仍沿用同一筆已耗盡的額度與通報
                e["budget_report"] = report
            transition(e, "budget-exhausted" if waiting else "running", by, why or "+ goal: 設定", now)
            out["card"] = card_goal(loc, goal, apply)
        elif op == "append" and e:
            e.update(goal=goal, goal_turn=goal_turn)
            _glog(e, "append", goal, by, now)
            if not waiting:
                transition(e, "running", by, why or "+ goal: 追加", now)
            out["card"] = card_goal(loc, goal, apply)
        elif op == "clear":
            if not (e and e.get("state")) and (not goal or last_archived(L.data, loc["key"]) is not None):
                return dict(out, state=(current(L.data, loc["key"]) or {}).get("state"))   # 已封存或本來就無目標：冪等
            if not e:
                e = ents[loc["key"]] = _blank(loc, goal, goal_turn)
            transition(e, "achieved-unconfirmed", by, why or "+ goal: 清空（達成）", now)
            e["state_turn"] = goal_turn
            todo = end_monitors(e, "achieved-unconfirmed", apply)
        elif not (e and e.get("state")):   # append／keep／used 但帳本無條目，或只有監看補建的空條目 → 補建（回溯）
            e = ents[loc["key"]] = dict(_blank(loc, goal, goal_turn), monitors=(e or {}).get("monitors") or [])
            transition(e, "running", by, "回溯：帳本無條目", now)
        elif op == "keep":
            e["goal_turn"] = goal_turn
            if exhausted and not waiting:
                transition(e, "running", by, why or "中心重新核定續開次數", now)
            elif e.get("state") == "awaiting-decision":
                transition(e, "running", by, why or "+ goal: 維持（使用者回覆後續做）", now)
        record_goal_update(e, op, budget, goal_version, now, clear_report=exhausted and not waiting)
        L.dirty = True
        out["state"] = e["state"]
        if e["state"] in ARCHIVE_STATES:   # GoalArchiveLaw：達成同輪封存
            archive_entry(L.data, loc["key"], now)
            out["archived"] = True
    goal_observe(loc, op, e, apply)
    if out.get("archived"):
        out["card"] = card_goal(loc, None, apply)
    if todo:
        out["monitors_ended"] = finish_monitors(todo, apply)
    return _supervise_after_goal(loc, out, op, apply)


def _supervise_after_goal(loc, out, op, apply):
    if apply and op in ("set", "append", "keep") and out["state"] == "running":
        try:
            import sv_supervise
            center = center_dir(loc)
            if center:
                out.update(sv_supervise.request_supervisor(center, loc["hub"]))
            else:
                out["hint"] = REBIND
        except Exception as exc:  # 提示失敗不能蓋掉已寫入的目標
            out["hint"] = "請重試 /session-hub-discuss %s 掛 hub-supervise（%s）" % (loc["hub"], exc)
    return out


def standing_of(data):
    return list(data.get("standing") if isinstance(data.get("standing"), list) else DEFAULT_STANDING)


def is_standing(acs_dir, data=None):
    """StandingGoalLaw：本卡 ACS 在中心帳本 standing 清單（缺鍵＝DEFAULT_STANDING）→ True。"""
    loc = locate(acs_dir)
    if not loc:
        return Path(str(acs_dir)).name in DEFAULT_STANDING
    lst = standing_of(data or load(loc["path"]))
    return loc["acs"] in lst or loc["key"] in lst


def _glog(e, op, text, by, now=None):
    e.setdefault("goal_log", []).append({"ts": _now(now), "op": op, "goal": text, "by": by})
    e["goal_log"] = e["goal_log"][-HISTORY_MAX:]


def suggest(acs, text):
    """GoalMountLaw 送件建議（中心送件／委派時附上；收件開發端判相關性做最後決定）→ {goal: set｜append｜none, why}。"""
    acs_dir = sv.acs_dir_of(acs)[0] if isinstance(acs, str) else acs
    cur = sv.relay_goal_override(sv.relay_load(acs_dir))
    std = is_standing(acs_dir)
    if std:
        return {"goal": "append" if cur else "set", "source": "standing", "why": "常設型卡：交辦一律掛進執行目標"}
    if GOAL_RE.search(text or ""):
        return {"goal": "append" if cur else "set", "source": "goal", "why": "使用者委派目標式／演進式任務（-w goal｜rsi）＝做到達標為止"}
    return {"goal": "none", "source": None, "why": "非常設、非目標式（-w goal｜rsi）：由收件開發端判相關→追加，不相關→維持"}


def entry_of(acs_dir):
    """→ (loc, entry)；無中心 → (None, None)。entry＝現行條目，無則最近封存條目（帶 archived 時間）。"""
    loc = locate(acs_dir)
    if not loc:
        return None, None
    return loc, current(load(loc["path"]), loc["key"])


def save_report(loc, rid, **fields):
    """只更新同一次耗盡的送件收據，不覆蓋並行加開或新目標。"""
    with _Locked(loc["path"], True, loc) as L:
        e = L.data["entries"].get(loc["key"]) or {}
        report = e.get("budget_report") or {}
        if e.get("state") != "budget-exhausted" or report.get("id") != rid:
            raise RuntimeError("額度已變更，停止通報")
        report.update(fields)
        if report.get("turn"):
            report.pop("reserved", None)
        L.dirty = True


def on_exhausted(acs_dir, goal, budget, apply=True, now=None, notify=True, why=""):
    """relay_mark 持卡鎖呼叫。額度用完即轉態，送達才算通報成功，不持中心帳本鎖送件。"""
    loc = locate(acs_dir)
    if not loc:
        return {"hub_ledger": "none", "hint": REBIND}
    with _Locked(loc["path"], apply, loc) as L:
        e = L.data["entries"].get(loc["key"]) or L.data["entries"].setdefault(loc["key"], _blank(loc, goal))
        prev = (e.get("budget_report") or {}) if e.get("state") == "budget-exhausted" else {}
        if prev.get("id") and prev.get("result") == "reported":
            return {"hub_ledger": loc["path"], "state": "budget-exhausted"}
        rid = prev.get("id") or uuid4().hex
        e["budget_report"] = dict(prev, id=rid, result="pending")
        e["budget"] = dict(e.get("budget") or {}, **budget)
        e["goal"] = goal
        transition(e, "budget-exhausted", _by(), "次數 %s 用完、目標未清：%s" % (
            (budget.get("estimate") or 0) + (budget.get("granted") or 0), why), now)
        L.dirty = True
        snap = dict(e)
    out = {"hub_ledger": loc["path"], "state": "budget-exhausted"}
    report = out["report"] = report_hub(loc, snap, acs_dir, apply, notify, now, why)
    if report.get("hint"):
        out["hint"] = report["hint"]
    if apply and (report.get("result") == "reported" or report.get("turn")):
        save_report(loc, rid, await_target=report.get("await_target"),
                    **{k: report[k] for k in ("result", "to", "turn") if k in report})
    return out


# ---------------------------------------------------------------- 中心開發端 CLI 動作

def _card_dir(acs, loc):
    """卡目錄（沒帶 repo 前綴 → 用條目鍵找）：作用中 ≻ archived/{acs} ≻ archived/{日期}/{acs}；都沒有 → 作用中路徑（不存在，_relay_edit 不寫）。"""
    try:
        d = Path(sv.acs_dir_of(acs if ":" in str(acs) or "/" in str(acs) else loc["key"])[0])
    except RuntimeError:   # 沒設 repo 根 → 退回只用卡名
        d = Path(sv.acs_dir_of(loc["acs"])[0])
    if d.is_dir():
        return d
    return next((x for x in sorted(d.parent.glob("archived/*/%s" % d.name)) if x.is_dir()), d)


def _relay_edit(acs_dir, fn, apply):
    """持 relay_lock 改 RELAY.json；呼叫端不得正持有帳本鎖（鎖序見 sv_relay.relay_lock）。"""
    with sv.relay_lock(acs_dir, apply):
        st = sv.relay_load(acs_dir)
        fn(st)
        if apply and Path(acs_dir).is_dir():   # 卡目錄已不在 → 不憑空重建
            sv._atomic_write(Path(acs_dir) / sv.RELAY_FILE, json.dumps(st, ensure_ascii=False, indent=1) + "\n")
    return st


def _clear_goal(acs_dir, loc, apply, *, previous=None, confirmed=False, clear_card=True):
    """首次結束清卡端；重跑只清同一筆殘留，遇到新目標時保留兩邊。"""
    def clear(st):
        if previous is None or not sv.relay_goal_override(st) or residual_goal(st, previous):
            drop_relay_goal(st, confirmed=confirmed)

    goal = sv.relay_goal_override(_relay_edit(acs_dir, clear, apply)) if acs_dir is not None else ""
    out = {"card": card_goal(loc, None, apply and not goal)} if clear_card else {}
    if goal:
        out["relay_goal_preserved"] = goal
    return out


def set_state(acs, state, why, kind=None, by=None, apply=False, now=None, source=None, *, archive=False):
    if state == "confirmed":
        raise ValueError("confirmed 請用 confirm（會封存並清 hub cards）")
    if kind and kind not in KINDS:
        raise ValueError("--kind 只收 iterate｜review")
    loc = locate_entry(acs)
    if not loc:
        raise RuntimeError("找不到 %s 所屬中心（hub_ledger: none）" % acs)
    if not loc.get("card") and state not in ARCHIVE_STATES:
        raise RuntimeError("%s 已不在中心卡檔（封存？），只能改成已結束的狀態；要續做先把卡加回卡檔" % loc["key"])
    acs_dir = _card_dir(acs, loc)
    if apply and not goal_guard.can_transition(acs_dir, loc, state, archive):
        raise RuntimeError("只有中心開發端可轉態，監督轉態另允許所屬正式中心最新討論端")
    with goal_guard.editable(acs_dir, apply):
        return _change_state(acs_dir, loc, state, why, kind, by, apply, now, source)


def _change_state(acs_dir, loc, state, why, kind, by, apply, now, source):
    expected = None
    if apply and state == "achieved-unconfirmed":
        prior = current(load(loc["path"]), loc["key"]) or {}
        if not (prior.get("archived") and prior.get("state") == state):
            expected = goal_guard.validate(acs_dir, loc)
    with _Locked(loc["path"], apply, loc) as L:
        goal_guard.verify(L.data, loc, expected)
        e = L.data["entries"].get(loc["key"])
        if not (e and e.get("state")):
            if state == "running":
                e = restore_entry(L.data, loc["key"]) or e   # 已結束的目標改判續做 → 由封存復原
            elif state in ARCHIVE_STATES:
                prev = current(L.data, loc["key"]) or {}
                if prev.get("state") == state:
                    e = prev   # 中心已封存，重跑可補卡端
        if not e or not (e.get("state") or state == "running"):   # 封存後監看補建的空條目不是目標，封存它會蓋住原本的結局
            raise RuntimeError("帳本無 %s 現行條目（未設目標先 sync；已封存者只能 set-state running 復原）" % loc["key"])
        frm = e.get("state")
        repeat = frm == state and state in DROP_RELAY_STATES + ARCHIVE_STATES
        previous = dict(e) if repeat else None
        if kind:
            e["kind"] = kind
        if source:
            e["source"] = source
        transition(e, state, _by(by), why, now)
        # 同態且卡端仍有 goal 時沿用原結束輪比對殘留；清理完成後可重新判定。
        if not repeat or not sv.relay_goal_override(sv.relay_load(acs_dir)):
            e["state_turn"] = sv.last_user_writer(acs_dir)
        todo = end_monitors(e, state, apply)
        L.dirty = True
        goal = e.get("goal")
        snap = dict(e)
        if state in ARCHIVE_STATES and L.data["entries"].get(loc["key"]) is e:
            archive_entry(L.data, loc["key"], now)
    if frm != state and state in ARCHIVE_STATES:
        goal_observe(loc, state, snap, apply)

    def fx(st):
        if state == "running" and goal and not st.get("goal"):
            st["goal"], st["goal_turn"] = goal, sv.last_user_writer(acs_dir)
            if snap.get("goal_version"):
                st["goal_version"] = snap["goal_version"]
            st["goal_budget"] = dict(snap["budget"])   # 復原連同已用額度，不能藉清空再復原歸零
    out = {"result": "ok" if apply else "dry-run", "key": loc["key"], "from": frm, "to": state, "entry": snap}
    if state in DROP_RELAY_STATES + ARCHIVE_STATES:
        out.update(_clear_goal(acs_dir, loc, apply, previous=previous, clear_card=state in ARCHIVE_STATES))
    else:
        _relay_edit(acs_dir, fx, apply)
        if frm in ARCHIVE_STATES:
            out["card"] = card_goal(loc, goal, apply)
    if state in ARCHIVE_STATES or frm in ARCHIVE_STATES:
        out["archived"] = state in ARCHIVE_STATES
    if todo or state in END_STATES:
        out["monitors_ended"] = finish_monitors(todo, apply)
        if state not in ("achieved-unconfirmed", "awaiting-decision"):   # 等本人確認時討論端要留著
            out["discuss_retire"] = "討論端可退場：session_views.py discuss-retire %s --apply（GoalEndLaw）" % loc["acs"]
    if kind == "iterate" and state == "running":
        out["next"] = "迭代式：推播開發端繼續（session-send %s …），人審留到優化完" % loc["acs"]
    return out


REBIND = "找不到負責中心，請先在所屬中心卡檔補綁 ACS 並確認正式中心，再重試"


def binding_error(acs_dir):
    if not sv.relay_hub(acs_dir) and not center_dir(locate(acs_dir)):
        return REBIND


def hub_developer(acs_dir, loc=None):
    return goal_guard.hub_developer(acs_dir, loc or locate(acs_dir))


def grant(acs, n, why, by=None, apply=False, now=None, auto=False):
    """中心加開後推播停下的一般卡。auto 只限中心卡自行續開，不重置爬山。"""
    if int(n) <= 0:
        raise ValueError("N 必須 > 0")
    acs_dir = acs if isinstance(acs, Path) else sv.acs_dir_of(acs)[0]   # 給卡目錄就不用卡名找，別 repo 有同名卡也不會加錯
    hub = sv.relay_hub(acs_dir)
    if (auto and not hub) or (apply and not auto and not hub_developer(acs_dir)):
        raise RuntimeError("只有中心開發端可追加續開次數")
    with goal_guard.editable(acs_dir, apply):
        return _grant(acs_dir, acs, n, why, by, apply, now, auto, hub)


def _grant(acs_dir, acs, n, why, by, apply, now, auto, hub):
    loc = locate(acs_dir)
    b, back = {}, None
    if loc:   # 不加開結案後改變主意 → 加開即復原目標
        cur = current(load(loc["path"]), loc["key"]) or {}
        back = cur.get("goal") if cur.get("archived") and cur.get("state") in ("closed-incomplete", "stopped") else None
        if not back and not sv.relay_goal_override(sv.relay_load(acs_dir)) and (cur.get("archived") or not cur.get("goal")):
            raise RuntimeError("%s 沒有進行中的執行目標可加開（最近狀態：%s）；要續做先設新目標" % (acs, cur.get("state") or "無"))
    def fx(st):
        if back and not st.get("goal"):
            st["goal"], st["goal_turn"] = back, sv.last_user_writer(acs_dir)
            if cur.get("goal_version"):
                st["goal_version"] = cur["goal_version"]
            st.setdefault("goal_budget", dict(cur["budget"]))
        gb = st.setdefault("goal_budget", {"estimate": None, "granted": 0, "used": 0})
        gb["granted"] = int(gb.get("granted") or 0) + int(n)
        b.update(sv.goal_budget(st))   # 原估空值在此換成預設值；RELAY.json 仍留空值（＝未估）
    st = _relay_edit(acs_dir, fx, apply)
    out = {"result": "ok" if apply else "dry-run", "budget": {k: b[k] for k in ("estimate", "granted", "used", "left")},
           "hub_ledger": loc["path"] if loc else "none"}
    if loc:
        with _Locked(loc["path"], apply, loc) as L:
            e = ((restore_entry(L.data, loc["key"]) if back else None) or L.data["entries"].get(loc["key"])
                 or L.data["entries"].setdefault(loc["key"], _blank(loc, st.get("goal"))))
            e["budget"] = dict(e.get("budget") or {}, **{k: v for k, v in b.items() if k in ("estimate", "granted", "used", "basis")})
            e.pop("budget_report", None)
            if e.get("state") in ("budget-exhausted", "closed-incomplete", "stopped", None):
                transition(e, "running", _by(by), "加開 +%d：%s" % (int(n), why), now)
            else:
                e.setdefault("history", []).append({"ts": _now(now), "from": e["state"], "to": e["state"], "by": _by(by),
                                                    "why": "加開 +%d：%s" % (int(n), why)})
                e["history"] = e["history"][-HISTORY_MAX:]
            if auto:
                e["history"][-1]["auto"] = True
            L.dirty = True
            out["state"] = e["state"]
        if back:
            out["card"] = card_goal(loc, back, apply)
    # 加開前已用完（加開後剩餘量至多 N）或剛復原的卡才需要新交辦。
    if apply and not hub and st.get("goal") and b["left"] and (back or b["left"] <= int(n)):
        target = loc["key"] if loc else str(acs)
        msg = "中心開發端追加續開 %d 次（%s）。請接續上一窗未完成項，持續迭代到達標或次數用完。目標：%s" % (int(n), why, st["goal"])
        try:
            out["wake"] = sv.send_multi([target], [msg], to="develop", apply=True, now=now)[0]
        except Exception as exc:  # 已記帳，補送交辦即可
            out["wake"] = {"status": "錯誤", "error": str(exc)}
        if out["wake"].get("status") == "錯誤":
            out["hint"] = "已加開，請用 session-send 補送續做交辦，不要重跑 grant"
    return out


def confirm(acs, by=None, force=False, apply=False, now=None):
    loc = locate_entry(acs)
    if not loc:
        raise RuntimeError("找不到 %s 所屬中心（hub_ledger: none）" % acs)
    acs_dir = _card_dir(acs, loc)
    with goal_guard.editable(acs_dir, apply):
        return _confirm(acs_dir, loc, by, force, apply, now)


def _confirm(acs_dir, loc, by, force, apply, now):
    with _Locked(loc["path"], apply, loc) as L:
        e = current(L.data, loc["key"])
        if not e:
            raise RuntimeError("帳本無 %s 條目" % loc["key"])
        was_archived = L.data["entries"].get(loc["key"]) is not e
        if e.get("state") not in (*CONFIRMABLE, "confirmed") and not force:
            raise RuntimeError("狀態 %s 不可確認（允許：%s；--force 越過）" % (e.get("state"), "｜".join(CONFIRMABLE)))
        changed = transition(e, "confirmed", _by(by), "使用者確認 OK", now)
        if changed:
            e["state_turn"] = sv.last_user_writer(acs_dir)
        todo = end_monitors(e, "confirmed", apply)
        if not was_archived:   # 已封存者就地補記確認
            archive_entry(L.data, loc["key"], now)
        L.dirty = True
        snap = dict(e)
    cleanup = _clear_goal(acs_dir, loc, apply, previous=None if changed else snap, confirmed=True)
    return {"result": "ok" if apply else "dry-run", "archived": snap, **cleanup,
            "monitors_ended": finish_monitors(todo, apply)}


def _acs_closed(root, name):
    """root＝repo 的 .ai-core → 該 ACS 已結案原因；仍進行中｜本機沒有這個 repo（不能當成已刪）→ ''。"""
    s = Path(root) / "sessions"
    if not s.is_dir():
        return ""
    if (s / "archived" / name).is_dir() or any(s.glob("archived/*/%s" % name)):
        return "對話已封存"
    f = s / name / "SESSION.md"
    if not f.is_file():
        return "查無對話目錄"
    try:
        st = str(sv.read_session_fm(s / name).get("status") or "").strip("\"' ")
    except Exception:  # noqa: BLE001 — 讀不出來不當已結案
        return ""
    return "對話已結案（%s）" % st if st in ("concluded", "archived") else ""


def _repo_root_of(key):
    """帳本 key {repo}:{acs} → 該 repo 的 .ai-core（判不出 → None）。"""
    try:
        return sv.acs_dir_of(key)[3]
    except Exception:  # noqa: BLE001
        return None


def _prune_card_dir(root, name):
    if not root:
        return None
    s = Path(root) / "sessions"
    return next((x for x in (s / name, s / "archived" / name, *sorted(s.glob("archived/*/%s" % name))) if x.is_dir()), None)


def _close_card(root, name, e):
    """記結案輪，卡重開後使用者回覆才解得開續開擋板。"""
    d = _prune_card_dir(root, name)
    if d is not None:
        e["state_turn"] = sv.last_user_writer(d)


def _prune_entry(lp, hub, key, name, apply, now):
    root = _repo_root_of(key)
    d = _prune_card_dir(root, name)
    loc = locate(name)
    with sv.relay_lock(d, apply) if d is not None else nullcontext():
        with _Locked(lp, apply, hub=hub) as L:
            e = L.data["entries"].get(key)
            if e is None:
                return
            state = e.get("state")
            why = _acs_closed(root, name) if root else ""
            previous, mon = None, []
            if state in ARCHIVE_STATES:
                kind, row, previous = "moved", {"key": key, "state": state}, dict(e)
            elif why:
                kind, row = "closed", {"key": key, "from": state, "why": why}
                if state:
                    transition(e, "closed-incomplete", _by(), "prune：%s" % why, now)
                _close_card(root, name, e)
                mon = end_monitors(e, "closed-incomplete", apply)
            else:
                return ("uncarded", key, [], None) if not loc else None
            archive_entry(L.data, key, now)
            L.dirty = True
        try:
            relay = d if d is not None and (d / sv.RELAY_FILE).is_file() else None
            cleanup = _clear_goal(relay, loc if loc and loc["key"] == key else None, apply, previous=previous)
            bad = cleanup.pop("card")
            row.update(cleanup)
        except Exception as exc:  # noqa: BLE001
            bad = repr(exc)
        return kind, row, mon, bad if bad != "ok" else None


def prune(hub=None, apply=False, now=None):
    """清掃殘留目標（261223；goal-ledger.formula.md）：① 卡已結案／封存而目標仍在帳上 → closed-incomplete 封存（set-state 找不到卡，處理不了這種）；
    ② 舊制留在 entries 的已結束條目 → 移進 archived[]（狀態不改、不收監看：可能是使用者留著的）。卡還在但不在中心卡檔 → 只列 uncarded 不動。
    逐卡處理：一張出錯 → 該條目還原、列進 errors，其餘照做（result=partial）。"""
    rows = {"closed": [], "moved": [], "uncarded": []}
    ended, errors = [], []
    for h in ([hub] if hub else list(sv.hub_cards_paths())):
        lp = ledger_path(h)
        if not lp or not Path(lp).is_file():
            continue
        if apply and not hub_developer(None, {"path": lp, "hub": h}):
            errors.append({"key": h, "why": "只有正式中心開發端可清掃"})
            continue
        for key, entry in load(lp)["entries"].items():
            try:
                name = entry.get("acs") or key.split(":", 1)[-1]
                result = _prune_entry(lp, h, key, name, apply, now)
                if result is not None:
                    kind, row, mon, bad = result
                    rows[kind].append(row)
                    ended.extend(mon)
                    if bad:
                        errors.append({"key": key, "why": "條目已封存，卡端沒清乾淨：%s" % bad})
            except Exception as exc:  # noqa: BLE001
                errors.append({"key": key, "why": repr(exc)[:200]})
    return {"result": ("partial" if errors else "ok") if apply else "dry-run", **rows,
            "errors": errors, "monitors_ended": finish_monitors(ended, apply)}


def goal_ended(acs_dir):
    """討論端退場用 → (狀態字, 結束時間 ISO)｜None（running／無條目／無中心／使用者已確認）。
    結束時間給呼叫端比對：結束之後才開的討論端不是為那個目標開的，不該被收。"""
    try:
        _, e = entry_of(acs_dir)
    except Exception:  # noqa: BLE001
        return None
    if not e or e.get("state") not in END_STATES or e["state"] == "confirmed":
        return None
    hist = e.get("history") or [{}]
    return e["state"], hist[-1].get("ts") or e.get("archived")


def sync(hub=None, apply=False, now=None):
    """回溯：各中心卡檔之每卡 ACS 若 RELAY.json 有 goal 而帳本無條目 → 建 running 條目＋Goal 欄。"""
    data = sv.cards_data()
    made, seen, named = [], 0, []
    for rk, cards in data.items():
        if str(rk).startswith("_") or not isinstance(cards, dict):
            continue
        h = sv.card_hub(data, rk)
        if hub and h != hub:
            continue
        for card, body in cards.items():
            if str(card).startswith("_") or not isinstance(body, dict):
                continue
            for acs in sv.card_field_values(body, "ACS"):
                try:
                    acs_dir = sv.acs_dir_of(sv.split_status(str(acs))[0])[0]
                except Exception:  # noqa: BLE001
                    continue
                with sv.relay_lock(acs_dir, apply):
                    st = sv.relay_load(acs_dir)
                    g = sv.relay_goal_override(st)
                    if not g:
                        continue
                    seen += 1
                    loc = locate(acs_dir)
                    if not loc:
                        continue
                    with _Locked(loc["path"], apply, loc) as L:
                        entry = current(L.data, loc["key"])
                        active = (L.data["entries"].get(loc["key"]) or {}).get("state")
                        if active and _stamp_card(L.data, loc):
                            named.append(loc["key"]); L.dirty = True
                    if residual_goal(st, entry):
                        if apply and not st.get("pending"):
                            if entry["state"] in ARCHIVE_STATES:
                                card_goal(loc, None, True)
                            _relay_edit(acs_dir, lambda row: drop_relay_goal(row, confirmed=entry["state"] == "confirmed"), True)
                        continue
                    if active or st.get("pending"):
                        continue
                    made.append(loc["key"])
                    on_goal(acs_dir, "set", g, st.get("goal_turn"), sv.goal_budget(st), why="sync 回溯既有 goal",
                            apply=apply, now=now, by="sync", goal_version=st.get("goal_version"))
    for h in ([hub] if hub else list(sv.hub_cards_paths())):   # 帳本內其餘條目（goal 已清者）也回填卡名
        lp = ledger_path(h)
        if not lp or not Path(lp).is_file():
            continue
        for key, e in list(load(lp)["entries"].items()):
            if e.get("card") or key in named:
                continue
            loc = locate(e.get("acs") or key.split(":", 1)[-1])
            if loc and loc["key"] == key:
                with _Locked(lp, apply, loc, hub=h) as L:
                    if _stamp_card(L.data, loc):
                        named.append(key); L.dirty = True
    return {"result": "ok" if apply else "dry-run", "goals": seen, "created": made, "named": named}


def monitor_mirror(acs, ccs, mid, role, status, until=None, created=None, goal=None, apply=False, now=None):
    """MonitorMirror：一般開發端／討論端掛監看 → 中心帳本對應卡 monitors[]（同 id＋ccs 覆寫）。"""
    loc = locate(acs)
    if not loc:
        return {"hub_ledger": "none"}
    with _Locked(loc["path"], apply, loc) as L:
        e = L.data["entries"].get(loc["key"])
        if e is None and status == "ended":   # 目標封存後才收到的監看結束 → 記在封存條目，不補建空條目
            e = current(L.data, loc["key"])
            if e is None:
                return {"hub_ledger": loc["path"], "key": loc["key"], "status": status, "apply": bool(apply)}
        if e is None:
            e = L.data["entries"][loc["key"]] = _blank(loc)
        ms = [m for m in e.get("monitors") or [] if not (m.get("id") == mid and m.get("ccs") == ccs)]
        old = next((m for m in e.get("monitors") or [] if m.get("id") == mid and m.get("ccs") == ccs), {})
        row = {"id": mid, "ccs": ccs, "role": role, "until": until, "goal": goal,
               "created": created or old.get("created") or _now(now), "status": status}
        if status == old.get("status") == "ended" and old.get("ended_why"):
            row["ended_why"] = old["ended_why"]
        if row != old:
            e["monitors"] = (ms + [row])[-MONITORS_MAX:]
            e["updated"] = _now(now)
            L.dirty = True
    return {"hub_ledger": loc["path"], "key": loc["key"], "status": status, "apply": bool(apply)}


# ---------------------------------------------------------------- CLI

def standing_edit(hub, acs, add=True, apply=False):
    p = ledger_path(hub)
    if not p:
        raise RuntimeError("查無中心 %s" % hub)
    with _Locked(p, apply, hub=hub) as L:
        lst = standing_of(L.data)
        if add and acs not in lst:
            lst.append(acs)
        elif not add and acs in lst:
            lst.remove(acs)
        L.data["standing"] = lst
        L.dirty = True
    return {"result": "ok" if apply else "dry-run", "hub": hub, "standing": lst}


def _rows(hub=None, state=None):
    hubs = [hub] if hub else list(sv.hub_cards_paths())
    out = []
    for h in hubs:
        p = ledger_path(h)
        if not p:
            continue
        for k, e in load(p)["entries"].items():
            if state and e.get("state") != state:
                continue
            out.append(dict(e, key=k, hub=h))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.add_argument("--hub"); p.add_argument("--state", choices=STATES)
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("show"); p.add_argument("acs")
    p = sub.add_parser("set-state"); p.add_argument("acs"); p.add_argument("state", choices=STATES)
    p.add_argument("--why", required=True); p.add_argument("--kind", choices=KINDS); p.add_argument("--by")
    p.add_argument("--source", choices=SOURCES)
    p.add_argument("--apply", action="store_true")
    p = sub.add_parser("grant"); p.add_argument("acs"); p.add_argument("n", type=int); p.add_argument("--why", required=True)
    p.add_argument("--by"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("confirm"); p.add_argument("acs"); p.add_argument("--by"); p.add_argument("--force", action="store_true")
    p.add_argument("--apply", action="store_true")
    p = sub.add_parser("prune"); p.add_argument("--hub"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("sync"); p.add_argument("--hub"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("standing"); p.add_argument("op", choices=("list", "add", "rm")); p.add_argument("--hub", default="personal")
    p.add_argument("--acs"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("suggest"); p.add_argument("acs"); p.add_argument("--text", default="")
    p = sub.add_parser("monitor-mirror")
    for k in ("--acs", "--ccs", "--id", "--role"):
        p.add_argument(k, required=k != "--role", default="")
    p.add_argument("--status", choices=("active", "ended"), required=True)
    p.add_argument("--until"); p.add_argument("--created"); p.add_argument("--goal"); p.add_argument("--apply", action="store_true")
    import goal_atoms   # 延遲載入：goal_atoms 反向匯入本檔
    import goal_check
    goal_atoms.add_parsers(sub)
    goal_check.add_parsers(sub)
    a = ap.parse_args(argv)
    try:
        if a.cmd in goal_atoms.CMDS:
            out = goal_atoms.run(a)
        elif a.cmd in goal_check.CMDS:
            out = goal_check.cli(a)
        elif a.cmd == "list":
            r = _rows(a.hub and sv.canon_hub(a.hub), a.state)
            out = {"result": "ok", "count": len(r), "entries": r}
            if not a.json:
                out = {"result": "ok", "count": len(r),
                       "entries": ["%s｜%s｜%s｜%s" % (x["hub"], x["key"], x.get("state"), x.get("goal")) for x in r]}
        elif a.cmd == "show":
            loc, e = entry_of(sv.acs_dir_of(a.acs)[0])
            out = {"result": "ok" if e else "none", "hub_ledger": loc["path"] if loc else "none", "entry": e}
        elif a.cmd == "set-state":
            out = set_state(a.acs, a.state, a.why, a.kind, a.by, a.apply, source=a.source)
        elif a.cmd == "grant":
            out = grant(a.acs, a.n, a.why, a.by, a.apply)
        elif a.cmd == "confirm":
            out = confirm(a.acs, a.by, a.force, a.apply)
        elif a.cmd == "prune":
            out = prune(a.hub and sv.canon_hub(a.hub), a.apply)
        elif a.cmd == "standing":
            hub = sv.canon_hub(a.hub)
            out = ({"result": "ok", "hub": hub, "standing": standing_of(load(ledger_path(hub) or "/nonexistent"))}
                   if a.op == "list" else standing_edit(hub, a.acs, a.op == "add", a.apply))
        elif a.cmd == "suggest":
            out = dict(suggest(a.acs, a.text), result="ok")
        elif a.cmd == "sync":
            out = sync(a.hub and sv.canon_hub(a.hub), a.apply)
        else:
            out = monitor_mirror(a.acs, a.ccs, a.id, a.role, a.status, a.until, a.created, a.goal, a.apply)
    except (RuntimeError, ValueError, KeyError) as e:
        print(json.dumps({"result": "錯誤", "why": str(e)}, ensure_ascii=False))
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 2 if a.cmd == "bind" and out.get("result") == "refused" else 0


if __name__ == "__main__":
    import host_seat
    host_seat.adopt()
    sys.exit(main())
