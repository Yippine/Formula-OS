#!/usr/bin/env python3
"""monitor.py — 喚醒監看（monitor 實體）登記簿與喚醒程序。SSOT＝monitor-contract/SKILL.md。

模型自己呼叫 Monitor／Bash(run_in_background)；本腳本只負責登記與時間：
  create  NAME --every DUR|--at HH:MM[,..] --goal TEXT [--count N] [--link T ...]  → 回傳 launch 規格
  read    NAME                     單筆詳情
  update  NAME [--state active|paused|done] [--goal ..] [--every ..|--at ..] [--count N] [--until SPEC]
               [--task-id ID] [--rearm]   → on／off／改參數／登記 task id／到期重掛
  （create --gate CMD＝GateLaw：到點先跑，exit 0 才叫醒並附輸出；1＝沒事，靜默睡到下次；其他碼或逾時＝閘壞了，照樣叫醒）
  until   NAME                     立即判一次終止條件（UntilLaw：acs-idle:A,B｜cmd:SHELL；達成＝done）
  archive NAME|--all               停止並移入封存檔（archive≠delete）
  link    NAME TARGET... [--unlink]   目標：acs:ID task:ID chain:LABEL file:PATH
  sort    [--by next|name|created|fires] [--state S] [--all-windows] [--archived] [--acs ACS]
  inherit --acs ACS --role R       （進場用）同卡同角色他窗的啟用監看＋照抄的 create --takeover 指令；同卡他角色＝peers
  loop／sleep NAME                 （內部）Monitor／Bash 背景執行的喚醒程序
登記簿：~/.claude/state/monitor/{ccs}.json；封存：~/.claude/state/monitor/archived/{ccs}.json。
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import fcntl
import json
import os
import re
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import monitor_wake  # noqa: E402
from monitor_paths import CHAIN_DIR, STATE_DIR, _state_paths, _xpkg_dirs  # noqa: E402,F401
from monitor_seat import SaveAndExit, card_lock, die, die_saving, sign_changed  # noqa: E402
from monitor_ident import (_bare, _before_boot, alive, ccs8, norm_until,  # noqa: E402,F401  同包；原名轉出給 supervise／climb
                           proc_start, same_card, same_ccs, same_proc)
from monitor_time import (MIN_EVERY_S, iso, next_fire, parse_at,  # noqa: E402,F401  同包；原名轉出
                          parse_dur, set_time)
from monitor_wake import fmt  # noqa: E402

SELF = Path(__file__).resolve()
MONITOR_CAP_S = 1800          # Monitor 工具單次上限 30 分
LOOP_SPAN_S = int(os.environ.get("MONITOR_LOOP_SPAN_S", 1740))  # 29 分主動要求重掛，早於被殺
MONITOR_MAX_EVERY_S = 1500    # 間隔 ≤25 分走 Monitor（多次事件）；更長或指定時刻走 Bash 背景（無 30 分上限）
POLL_S = float(os.environ.get("MONITOR_POLL_S", 5))
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,39}$")
LINK_RE = re.compile(r"^(acs|task|chain|file|schedule):.+")
STATES = ("active", "paused", "done")
PID_GRACE_S = float(os.environ.get("MONITOR_PID_GRACE_S", 120))
HANDOFF_CHECK_S = float(os.environ.get("MONITOR_HANDOFF_CHECK_S", 60))
GATE_TIMEOUT_S = float(os.environ.get("MONITOR_GATE_TIMEOUT_S", 300))
SUPERVISE_NAMES = ("hub-supervise", "goal-supervise")   # SuperviseSeat：僅正式中心最新討論端可掛 hub-supervise
UNTIL_RE = re.compile(r"^(acs-idle|cmd):.+")


def emit(obj: dict) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=1))


def now() -> dt.datetime:
    return dt.datetime.now().astimezone()


def ccs_of(arg: str | None) -> str:
    c = arg or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if not c:
        die("無 CLAUDE_CODE_SESSION_ID，請加 --ccs")
    return c


class Reg:
    """檔案鎖下讀寫登記簿（archived=True 為封存檔）。區塊丟例外或 die → 整批不存（SaveAndExit 除外）；有變動的那幾筆蓋上寫入者。"""

    def __init__(self, ccs: str, archived: bool = False):
        d = STATE_DIR / "archived" if archived else STATE_DIR
        d.mkdir(parents=True, exist_ok=True)
        self.ccs = ccs
        self.path = d / f"{ccs}.json"
        self.lock = open(STATE_DIR / f".{ccs}.lock", "w")

    def __enter__(self) -> dict:
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX)
            self.data = json.loads(self.path.read_text()) if self.path.exists() else {}
            self.active = {k for k, e in self.data.items() if isinstance(e, dict) and e.get("state") == "active"}
            self.before = copy.deepcopy(self.data)
        except BaseException:
            self.lock.close()
            raise
        return self.data

    def __exit__(self, kind, *exc):
        try:
            if kind is None or issubclass(kind, SaveAndExit):
                for k in self.active:
                    e = self.data.get(k)
                    if e and e["state"] != "active":
                        _queue_end(e)
                if self.data != self.before:
                    sign_changed(self.data, self.before)
                    _write_reg(self.path, self.data)
        finally:
            self.lock.close()          # 關檔即放鎖

    def archive(self, names):
        """持同一窗鎖先存封存檔，再由 __exit__ 存移除後的現行登記。"""
        moved = []
        archived = load(self.ccs, archived=True)
        for n in names:
            if n not in self.data:
                continue
            e = dict(self.data[n])
            e.update(state_before_archive=e["state"], state="archived", archived=iso(now()))
            _queue_end(e)
            archived[f"{n}@{e['archived']}"] = e
            moved.append((n, e))
        if moved:
            sign_changed({n: e for n, e in moved}, {})
            path = STATE_DIR / "archived" / self.path.name
            path.parent.mkdir(parents=True, exist_ok=True)
            _write_reg(path, archived)
            for n, _ in moved:
                self.data.pop(n)
        return moved


def _write_reg(path, data):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    os.replace(tmp, path)


def _mirror_off():
    return os.environ.get("GOAL_LEDGER", "").lower() in ("off", "0", "none")


def _queue_end(e):
    if (e.get("owner") or {}).get("acs") and not _mirror_off() and not (e.get("ended_pending") or e.get("ended_mirrored")):
        e["ended_pending"] = uuid.uuid4().hex


def load(ccs: str, archived: bool = False) -> dict:
    p = (STATE_DIR / "archived" if archived else STATE_DIR) / f"{ccs}.json"
    return json.loads(p.read_text()) if p.exists() else {}


def hub_mirror(ccs: str, e: dict, status: str) -> str | None:
    """MonitorMirror：本窗登記簿仍是執行期正本，
    另鏡像一筆到所屬中心帳本 hub-monitor-{hub}.json 對應卡 monitors[]（goal_ledger.py monitor-mirror，原子寫）；
    無所屬卡／找不到中心／腳本不在 → "none"，送件失敗 → None。"""
    own = e.get("owner") or {}
    if not own.get("acs") or _mirror_off():
        return "none"
    root = Path(__file__).resolve().parents[3]          # 包根（KC＝.claude）
    cands = [d / "scripts" / "goal_ledger.py" for d in _xpkg_dirs("sessions-contract", root)]
    gl = next((c for c in cands if c.is_file()), None)
    if gl is None:
        return "none"
    import subprocess
    cmd = [sys.executable, str(gl), "monitor-mirror", "--acs", own["acs"], "--ccs", ccs, "--id", e["name"],
           "--role", own.get("role") or "", "--status", status, "--created", e.get("created") or "", "--goal", e.get("goal") or "",
           "--apply"] + (["--until", e["until"]] if e.get("until") else [])
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if p.returncode == 0:
            return str(json.loads(p.stdout)["hub_ledger"])
    except Exception:  # noqa: BLE001 — 鏡像失敗不擋監看
        pass
    return None


def reconcile_mirror(ccs: str, name: str | None = None, *, active=False, archived=False) -> str:
    """鎖外送中心。另用送件鎖排序同窗的鏡像，避免晚到的 ended 蓋過重新啟用。"""
    if _mirror_off() or not STATE_DIR.is_dir():
        return "none"
    try:
        with (STATE_DIR / f".{ccs}.mirror.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            return _send_mirrors(ccs, name, active, archived)
    except (OSError, ValueError):
        return "none"


def _send_mirrors(ccs, name, active, archived):
    result = "none"
    live = load(ccs)
    rows = load(ccs, archived=True) if archived else live
    for key, e in rows.items():
        if not isinstance(e, dict) or (name is not None and e.get("name") != name):
            continue
        token = e.get("ended_pending")
        if not token:
            continue
        current = live.get(e["name"]) or {}
        if archived and current and same_card((current.get("owner") or {}).get("acs"), (e.get("owner") or {}).get("acs")):
            continue   # 現行登記仍在，交給該筆的鏡像；封存可能尚未提交
        sent = hub_mirror(ccs, e, "ended")
        if sent is not None:
            result = sent
            with Reg(ccs, archived) as r:
                cur = r.get(key) or {}
                if cur.get("ended_pending") == token:
                    cur.pop("ended_pending")
                    cur["ended_mirrored"] = True
    if active and (e := load(ccs).get(name)) and e.get("state") == "active":
        result = hub_mirror(ccs, e, "active") or "none"
    return result


# ── UntilLaw：週期監看的終止條件 ──────────────────────────

def repos_dir() -> str:
    """多 repo 根：環境變數 AI_CORE_REPOS_DIR ≻ FOS 機敏 .env 同名鍵（personas/fos/secrets/.env ≻ 舊址 config/.env）；
    皆無 → ""（261130：只讀環境變數時，Claude 窗沒繼承該變數 → work 中心跨 repo 卡全報「查無卡目錄」）。"""
    v = os.environ.get("AI_CORE_REPOS_DIR", "")
    home = Path(os.environ.get("AICORE_ROOT") or Path.home() / ".ai-core")
    for env in ([] if v else [home / "personas" / "fos" / "secrets" / ".env", home / "config" / ".env"]):
        try:
            for line in env.read_text(encoding="utf-8").splitlines():
                if line.strip().startswith("AI_CORE_REPOS_DIR="):
                    v = line.split("=", 1)[1].strip().strip('"').strip("'")
        except OSError:
            continue
        if v:
            break
    return str(Path(v).expanduser()) if v else ""


def _acs_dir(acs: str) -> Path | None:
    repo, _, name = acs.rpartition(":")
    roots = []
    if repo:
        base = repos_dir()
        if base:
            roots.append(Path(base) / repo / ".ai-core")
    roots.append(Path(os.environ.get("AICORE_ROOT") or Path.home() / ".ai-core"))
    for r in roots:
        for d in (r / "sessions" / name, r / "sessions" / "archived" / name):
            if (d / "SESSION.md").is_file():
                return d
    return None


def _num(f: Path) -> int:
    m = re.match(r"(\d+)-", f.name)
    return int(m.group(1)) if m else -1


def _live_chain(acs: str) -> bool:
    name = acs.rpartition(":")[2]
    for f in CHAIN_DIR.glob("*.json") if CHAIN_DIR.is_dir() else []:
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if r.get("acs") == name and r.get("status") in ("running", "waiting") and not _before_boot(r.get("started")) \
                and any(alive(x) for x in r.get("pids") or []):
            return True
    return False


def acs_idle(acs: str) -> tuple[bool, str]:
    """卡已「球在使用者」：封存／結案，或最新交辦（writer／user 輪）之後已有開發端 ai 輪且無活背景鏈。"""
    d = _acs_dir(acs)
    if d is None:
        return True, f"{acs} 查無卡（視為結束）"
    meta = (d / "SESSION.md").read_text(encoding="utf-8")
    if d.parent.name == "archived" or re.search(r'^status:\s*"?(concluded|archived)', meta, re.M):
        return True, f"{acs} 已結案"
    t = d / "turns"
    files = [f for f in t.rglob("*.md") if not f.name.endswith(".plain" + ".md")] if t.is_dir() else []
    ask = max([_num(f) for f in files if re.search(r"-(writer[^/]*|user)\.md$", f.name)], default=-1)
    reply = max([_num(f) for f in files if f.name.endswith("-ai.md") and f.parent.name != "discuss"], default=-1)
    if reply < ask:
        return False, f"{acs} 交辦 {ask:03d} 開發端未回"
    if _live_chain(acs):
        return False, f"{acs} 背景鏈仍在跑"
    return True, f"{acs} 已回 {reply:03d}，待使用者"


def owner_of(ccs: str) -> dict | None:
    """本窗綁的卡與角色（session-mode 狀態檔）；無 → None。"""
    for f in _state_paths.monitor_mode_candidates(ccs):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            if d.get("acs_session_id"):
                return {"acs": d["acs_session_id"], "role": d.get("role") or ""}
        except (OSError, ValueError):
            continue
    return None


def sessions():
    if "session_views" not in sys.modules:
        pkg = next(d for d in _xpkg_dirs("sessions-contract", SELF.parents[3]) if (d / "scripts/session_views.py").is_file())
        sys.path.insert(0, str(pkg / "scripts"))
    import session_views
    return session_views


def center_dir(acs):
    """AICORE_ROOT 是監看專用覆寫，其他部署與 discuss-enter 同一個解析器。"""
    if os.environ.get("AICORE_ROOT"):
        d = _acs_dir(acs)
        if d is not None:
            return d
    d = Path(sessions().acs_dir_of(acs)[0])
    return d if (d / "SESSION.md").is_file() else _acs_dir(acs) or d


def supervisor_notice(own, *, handoff=False):
    try:
        sv = sessions()
        import sv_supervise
        d = center_dir(own["acs"])
        hub = sv.PP.hub_of_fm_root(sv.read_session_fm(d), d.parent.parent)
        return sv_supervise.request_supervisor(d, hub, handoff=handoff) if hub else {}
    except Exception as exc:  # 通知異常不能中斷新監督或讓舊窗繼續巡檢
        return {"hint": f"監督交接通知失敗，請重跑 discuss-enter {own['acs']}（{exc}）"}


def supervise_block(name: str, own: dict | None, ccs: str, hub: str | None = None) -> str:
    """監督限正式中心最新討論端；重進同窗不會重排 discuss_ccs，故以 discuss_last 為準。"""
    if name not in SUPERVISE_NAMES:
        return ""
    why = "SuperviseSeat：執行目標監督由正式中心最新討論端承接（hub-supervise）"
    if name == "goal-supervise" or not own or own.get("role") != "discuss" or not own.get("acs"):
        return why
    bound = owner_of(ccs)
    if bound and (bound["role"] != "discuss" or not same_card(bound["acs"], own["acs"])):
        return why + "，本窗綁定不符"
    try:
        d = center_dir(own["acs"])
        if d.parent.name != "sessions" or not (d / "SESSION.md").is_file():
            return why + "，查無現行中心卡"
        sv = sessions()
        fm = sv.read_session_fm(d)
        formal = sv.PP.hub_of_fm_root(fm, d.parent.parent)
        ids = fm.get("discuss_ccs") or []
        latest = fm.get("discuss_last") or (ids[-1] if ids else "")
    except Exception:  # noqa: BLE001 — 無法核實身分時不掛監督
        return why + "，無法核實中心身分"
    if not formal or (hub and formal != hub) or fm.get("status") in ("archived", "concluded"):
        return why
    return "" if same_ccs(latest, ccs) else why + "，本窗非最新討論端"


def superseded(owner: dict | None, ccs: str, name: str = "") -> str:
    """HandoffLaw：本窗已不是該卡的 develop／discuss 窗（被交棒或接手）→ 回原因；仍是或判不出 → ''。"""
    if name in SUPERVISE_NAMES:
        return supervise_block(name, owner, ccs)
    if not owner:
        return ""
    cur = current_seat(owner)
    if not cur or same_ccs(cur, ccs):
        return ""
    role = "開發端已交棒給" if owner["role"] == "develop" else "討論端已換成"
    return f"{owner['acs']} {role} {ccs8(cur)}"


def check_until(spec: str | None) -> tuple[bool, str]:
    return monitor_wake.check_until(spec, acs_idle)


def run_gate(cmd: str) -> tuple[bool, str]:
    """GateLaw → (要不要叫醒, 附帶輸出)。閘自己壞掉不可當成沒事。"""
    return monitor_wake.run_gate(cmd, GATE_TIMEOUT_S)


def launch_spec(ccs: str, e: dict) -> dict:
    base = f"python3 {SELF} %s {e['name']} --ccs {ccs}"
    desc = f"monitor:{e['name']}｜{e['goal'][:40]}"
    if e["kind"] == "every" and e["every_s"] <= MONITOR_MAX_EVERY_S:
        return {"tool": "Monitor", "command": base % "loop", "description": desc,
                "timeout_ms": MONITOR_CAP_S * 1000}
    return {"tool": "Bash", "run_in_background": True, "command": base % "sleep", "description": desc}


def when_text(e: dict) -> str:
    if e["kind"] == "every":
        s = e["every_s"]
        if s < 60:
            return f"每 {s}s"
        return f"每 {s // 3600}h{s % 3600 // 60}m" if s >= 3600 else f"每 {s // 60}m{s % 60}s" if s % 60 else f"每 {s // 60}m"
    return "於 " + "、".join(x[5:16].replace("T", " ") for x in e["at"])


def view(e: dict, t: dt.datetime) -> dict:
    return {"name": e["name"], "state": e["state"], "alive": same_proc(e.get("pid"), e.get("pid_start")), "when": when_text(e),
            "next": fmt(next_fire(e, t)) if e["state"] == "active" else "—", "fires": e["fires"],
            "count": e.get("count") or None, "until": e.get("until"), "goal": e["goal"], "links": e.get("links", []),
            "task_id": e.get("task_id"), "created": e["created"]}


def need(r: dict, name: str) -> dict:
    if name not in r:
        die(f"查無監看 {name}（/monitor-sort 看本窗清單）")
    return r[name]


# ── 卡級帳（OneSeatLaw／InheritLaw／PeerLaw）──

HANDED_KEEP_S = 6 * 3600        # 隨交棒自退（尚未被接手）的監看保留可繼承 6h
HANDED_MAX_S = 72 * 3600        # 超過 6h 但終止條件還沒到（例：交棒途中停電一整晚）→ 最多保留 72h
WAKE_GRACE_S = float(os.environ.get("MONITOR_WAKE_GRACE_S", 600))   # 叫醒後程序本來就退出，等模型處理完重掛的時間


def _orphaned(e: dict, until=None) -> bool:
    """舊窗迴圈先偵測到交棒而自退、還沒被新窗接手 → 仍可繼承（避免與進場競態而無聲遺失）。until＝替代 check_until 的判定（boot_rehang 限總時間）。"""
    if e.get("state") != "done" or e.get("handoff_to") or not e.get("handed_at"):
        return False
    age = (now() - dt.datetime.fromisoformat(e["handed_at"])).total_seconds()
    return age < HANDED_KEEP_S or (age < HANDED_MAX_S and bool(e.get("until")) and not (until or check_until)(e["until"])[0])


def card_rows(acs: str, skip_ccs: str = "", role: str | None = None, orphans: bool = False,
              pending_ends: bool = False) -> list[tuple[str, dict]]:
    """全部窗登記簿中 owner.acs＝acs 且 state=active（orphans＝含隨交棒自退待繼承者）→ [(ccs, e)]；role 指定只取同角色。"""
    out, born = [], {}
    for f in sorted(STATE_DIR.glob("*.json")):
        c = f.stem
        try:
            reg = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        for e in (reg.values() if isinstance(reg, dict) else ()):
            if not isinstance(e, dict) or "name" not in e:
                continue
            own = e.get("owner") or {}
            if not same_card(own.get("acs"), acs) or (role is not None and own.get("role") != role):
                continue
            k = (own.get("role"), e["name"])
            born[k] = max(born.get(k, ""), str(e.get("created") or ""))
            if c != skip_ccs and (e.get("state") == "active" or orphans or pending_ends):
                out.append((c, e))
    # 先排除同名重掛取代的舊筆，再判定待接手者的終止條件。
    return [(c, e) for c, e in out if e.get("state") == "active" or
            (pending_ends and (e.get("ended_pending") or (e.get("handoff_to") and not e.get("ended_mirrored")))) or
            (orphans and e.get("handed_at") and born[((e.get("owner") or {}).get("role"), e["name"])] <= e["handed_at"]
             and _orphaned(e))]


def live_row(e: dict) -> bool:
    """活＝啟用且程序在跑（或剛建 ≤120s、尚未登記 pid；超過仍無 pid＝窗沒掛起來，當死）。"""
    if e.get("state") != "active":
        return False
    if e.get("pid"):
        return same_proc(e["pid"], e.get("pid_start"))
    return (now() - dt.datetime.fromisoformat(e["created"])).total_seconds() < PID_GRACE_S


def covering(e: dict) -> bool:
    """真的有人在看：程序在跑，或剛叫醒模型、還在等它重掛（≤10 分）。"""
    if live_row(e):
        return True
    return e.get("state") == "active" and bool(e.get("last_fire")) and \
        (now() - dt.datetime.fromisoformat(e["last_fire"])).total_seconds() < WAKE_GRACE_S


def seat_taken(e: dict, ccs: str) -> str:
    """OneSeatLaw 重掛側：同卡同角色在別窗已有活監看（或比本筆新、剛叫醒過）→ 對方代號；否則 ''。只管監督類，其他監看照舊。"""
    own = e.get("owner") or {}
    if e["name"] not in SUPERVISE_NAMES or not own.get("acs"):
        return ""
    hit = [c for c, x in card_rows(own["acs"], skip_ccs=ccs, role=own.get("role"))
           if x["name"] == e["name"] and (live_row(x) or (x["created"] > e["created"] and covering(x)))]
    return ccs8(hit[0]) if hit else ""


def recreate_cmd(e: dict) -> str:
    floor, t0 = dt.datetime.fromisoformat(e.get("last_fire") or "0001-01-01T00:00:00+00:00"), now()
    wait = [x for x in e.get("at") or () if dt.datetime.fromisoformat(x) > floor]
    late = [x for x in wait if dt.datetime.fromisoformat(x) <= t0]      # 沒叫到就過點：只留最近一個，接手後補叫一次
    t = f"--every {e['every_s']}s" if e["kind"] == "every" else " ".join(f"--at {x}" for x in late[-1:] + wait[len(late):])
    q = lambda v: "'" + str(v).replace("'", "'\\''") + "'"
    extra = (f" --until {q(e['until'])}" if e.get("until") else "") + (f" --count {max(1, e['count'] - e.get('fires', 0))}" if e.get("count") else "")
    extra += f" --gate {q(e['gate'])}" if e.get("gate") else ""
    extra += "".join(f" --link {q(x)}" for x in e.get("links", []))
    return f"python3 {SELF} create {e['name']} {t} --goal {q(e['goal'])}{extra} --takeover"


def current_seat(own: dict) -> str:
    """討論端重進不會重排清單，與監督共用 discuss_last 優先順序。"""
    if own.get("role") not in ("develop", "discuss"):
        return ""
    try:
        d = center_dir(own["acs"])
        if d.parent.name != "sessions":
            return ""
        sv = sessions()
        fm = sv.read_session_fm(d)
        if fm.get("status") in ("archived", "concluded"):
            return ""
        ids = sv.target_ccs_list(fm, own["role"])
        if own["role"] == "discuss" and fm.get("discuss_last"):
            return str(fm["discuss_last"])
        return ids[-1] if ids else ""
    except Exception:  # 無法核對不接手，執行中的監看不因暫時讀不到就結束
        return ""


def is_current(own: dict, ccs: str, *, takeover=True) -> str:
    cur = current_seat(own)
    if not cur and not takeover:
        return ""
    return "" if same_ccs(cur, ccs) else f"本窗不是 {own['acs']} 現任{own['role']}窗（現任 {ccs8(cur)}），不可建立或接手監看"


def handoff_rows(rows: list[tuple[str, dict]], to: str, mirror: bool = True) -> list[str]:
    """舊窗那筆標已交接並結束（程序 ≤5s 讀登記簿自退）。"""
    done = []
    for c, e in rows:
        with Reg(c) as r:
            cur = r.get(e["name"])
            if not (cur and cur.get("owner") == e.get("owner") and cur.get("created") == e.get("created")
                    and cur.get("registration_id") == e.get("registration_id")):
                continue
            if cur.get("state") == "active" or _orphaned(cur):
                cur["state"] = "done"
                cur["done_why"] = f"已交接給 {ccs8(to)}"
                cur["handoff_to"] = to
                _queue_end(cur)
                done.append(f"{ccs8(c)}:{e['name']}")
            elif cur.get("state") == "done" and same_ccs(cur.get("handoff_to"), to):
                _queue_end(cur)
    for c, e in rows if mirror else ():
        reconcile_mirror(c, e["name"])
    return done


def cmd_inherit(a) -> None:
    ccs = ccs_of(a.ccs)
    bound = owner_of(ccs)
    matches = not bound or (bound["role"] == a.role and same_card(bound["acs"], a.acs))
    current = matches and not is_current({"acs": a.acs, "role": a.role}, ccs)
    candidates = {}
    for c, e in card_rows(a.acs, role=a.role, orphans=True):
        name = e["name"]
        if name in SUPERVISE_NAMES:
            if c == ccs or supervise_block(name, e.get("owner"), ccs):
                continue
        elif not current:
            continue
        # 同名只列最新一筆。本窗已接手但程序沒掛起來，寬限後下次進場補掛。
        rank = (e.get("created", ""), c == ccs)
        if name not in candidates or rank > candidates[name][0]:
            candidates[name] = (rank, c, e)
    mine = [(c, e) for _, c, e in candidates.values()
            if c != ccs or (e.get("takeover") and e["state"] == "active" and not live_row(e))]
    peers = [(c, e) for c, e in card_rows(a.acs, skip_ccs=ccs) if (e.get("owner") or {}).get("role") != a.role]
    emit({"result": "ok", "action": "inherit", "acs": a.acs, "role": a.role,
          "inherit": [{"from": ccs8(c), "name": e["name"], "goal": e["goal"], "until": e.get("until"),
                       "live": live_row(e), "recreate": recreate_cmd(e)} for c, e in mine],
          "peers": [{"ccs": ccs8(c), "role": e["owner"].get("role"), "name": e["name"], "goal": e["goal"],
                     "until": e.get("until")} for c, e in peers]})


# ── 六原子 ─────────────────────────────────────────────

def _check_create_args(a) -> None:
    """與窗身分無關的參數檢查；不合就結束。"""
    if not NAME_RE.match(a.name):
        die("名稱限英數與 _.-，≤40 字")
    if bool(a.every) == bool(a.at):
        die("--every 與 --at 擇一")
    bad = [x for x in a.link or [] if not LINK_RE.match(x)]
    if bad:
        die(f"link 目標格式錯誤：{bad}（acs:／task:／chain:／file:／schedule:）")
    if a.until and not UNTIL_RE.match(a.until):
        die("--until 格式：acs-idle:{acs}[,{acs}…]（各卡開發端都回了最新交辦且無活鏈＝結束）｜cmd:{判定指令}（exit 0＝結束）")
    if a.every and not (a.until or a.count):
        die("UntilLaw：週期監看必帶終止條件——--until acs-idle:{卡,…}｜cmd:{指令}（目標達成或剩餘皆待使用者＝停），"
            "或 --count N（最多叫醒 N 次）；沒有終點的巡查，使用者不在座時只會空轉")


def _seat_rows(a, own: dict, ccs: str) -> tuple[list, list]:
    """查同卡座位 →（同角色可接手的, 另一端的）；別窗已在看或目標重複 → 拒（die）。呼叫端須持卡鎖。"""
    if a.name not in SUPERVISE_NAMES:
        why = is_current(own, ccs, takeover=a.takeover)
        if why:
            die(f"InheritLaw：{why}")
    same = card_rows(own["acs"], skip_ccs=ccs, role=own["role"], orphans=bool(a.takeover), pending_ends=bool(a.takeover))
    if same and not a.takeover:
        live = [f"{ccs8(c)}:{x['name']}" for c, x in same if live_row(x)]
        if live:
            die(f"OneSeatLaw：{own['acs']} 的{own['role']}端在別的窗已有活監看 {'、'.join(live)}——每卡每角色只留一個；"
                "本窗是新接手的窗 → 加 --takeover 交接（舊窗那筆標已交接並自動結束）；不是 → 不要重掛")
    peers = [(c, x) for c, x in card_rows(own["acs"], skip_ccs=ccs) if (x.get("owner") or {}).get("role") != own["role"]]
    dup = [f"{ccs8(c)}:{x['name']}" for c, x in peers if a.until and norm_until(x.get("until")) == norm_until(a.until)
           and live_row(x)]
    if dup:
        die(f"PeerLaw：同卡另一端已用完全相同的終止條件在監看（{'、'.join(dup)}）——目標相同只留一個；"
            "目標不同（例：開發端等渲染、討論端盯開發端）才並存")
    return same, peers


def cmd_create(a) -> None:
    ccs = ccs_of(a.ccs)
    _check_create_args(a)
    own = owner_of(ccs)
    blocked = supervise_block(a.name, own, ccs)
    if blocked:
        die(blocked)
    if own and own["role"] == "develop" and a.until and a.until.startswith("acs-idle:") and \
            own["acs"].rpartition(":")[2] in [x.strip().rpartition(":")[2] for x in a.until[9:].split(",")]:
        die("SelfWatchLaw：開發端不得監看自己的卡（回報完成後就是等使用者，看自己不會有結果）；"
            "背景鏈走 chain_guard.py follow --id（鏈跑完／閒置自行結束），其餘收工")
    if a.takeover and not own:
        die("InheritLaw：無本窗綁定，不可 --takeover")
    handed, ended = [], []
    with card_lock(STATE_DIR, own["acs"] if own else None):   # 查別窗 → 登記 → 交接一氣呵成
        same, peers = _seat_rows(a, own, ccs) if own else ([], [])
        t0 = now()
        e = {"name": a.name, "goal": a.goal, "state": "active", "created": iso(t0), "registration_id": uuid.uuid4().hex, "fires": 0,
             "count": a.count, "until": a.until, "gate": a.gate, "owner": own, "task_id": None, "pid": None, "last_fire": None, "links": a.link or []}
        try:
            set_time(e, a.every, a.at, t0, past_ok=bool(a.takeover))
        except ValueError as err:
            die(str(err))
        if a.takeover and a.name not in SUPERVISE_NAMES:
            e["takeover"] = True
        with Reg(ccs) as r:
            old = r.get(a.name)
            if old and old["state"] == "active" and same_proc(old.get("pid"), old.get("pid_start")) and not a.replace:
                die(f"已有同名監看 {a.name} 在跑；換名、加 --replace，或用 /monitor-update")
            r[a.name] = e
        notice = supervisor_notice(own, handoff=True) if a.takeover and a.name == "hub-supervise" else {}
        if a.takeover and own:
            # 一般監看逐名交接。中心監督仍一併回收舊版同類監督。
            same = [(c, x) for c, x in same if x["name"] == a.name or (a.name in SUPERVISE_NAMES and x["name"] in SUPERVISE_NAMES)]
            handed = handoff_rows(same, ccs, mirror=False)   # 本窗那筆寫成功後才結束舊窗，失敗不斷線
            ended = same
    for c, x in ended:                 # 通知中心要跑外部指令，放卡鎖外，別讓同卡另一窗乾等
        reconcile_mirror(c, x["name"])
    emit({**notice, "result": "ok", "action": "create", "name": a.name, "when": when_text(e), "handed_over": handed,
          "hub_ledger": reconcile_mirror(ccs, a.name, active=True),
          "peers": [{"ccs": ccs8(c), "role": x["owner"].get("role"), "name": x["name"], "goal": x["goal"]} for c, x in peers],
          "next": fmt(next_fire(e, t0)), "launch": launch_spec(ccs, e),
          "then": f"python3 {SELF} update {a.name} --task-id {{工具回傳的 id}}"})


def cmd_read(a) -> None:
    ccs = ccs_of(a.ccs)
    e = load(ccs).get(a.name)
    arch = False
    if e is None:
        hits = [v for v in load(ccs, True).values() if v["name"] == a.name]
        e, arch = (max(hits, key=lambda v: v["archived"]) if hits else None), True
    if e is None:
        die(f"查無監看 {a.name}（含封存）")
    emit({"result": "ok", "archived": arch, **view(e, now()), "last_fire": e.get("last_fire")})


def _may_restart(a, e: dict, ccs: str) -> bool:
    """重掛／重新啟用前的檢查：已交接、已結束、換了窗、別窗在看 → 拒（die）；終止條件已達 → 收帳並回 False。"""
    if e.get("handoff_to"):
        die(f"InheritLaw：{a.name} 已交接給 {ccs8(e['handoff_to'])}，舊窗不再重掛")
    if a.rearm and e["state"] == "done":
        die(f"{a.name} 已結束（{e.get('done_why') or '次數／時點已滿'}），UntilLaw 不重掛；要再監看請明確 --state active")
    gone = superseded(e.get("owner"), ccs, e["name"])
    if gone:
        e.update(state="done", done_why=gone, handed_at=iso(now()))
        die_saving(f"HandoffLaw：{gone}，本窗監看隨交棒結束、不重掛（要續看由新窗自己 monitor-create）")
    taken = seat_taken(e, ccs)
    if taken:
        e.update(state="done", done_why=f"監督已在 {taken} 那窗", handoff_to=taken)
        die_saving(f"OneSeatLaw：{a.name} 已由 {taken} 那窗在看，本窗這份結束、不重掛")
    hit, why = check_until(e.get("until"))
    if hit:
        e.update(state="done", done_why=why)
        emit({"result": "done", "action": "update", "name": a.name, "state": "done", "why": why,
              "note": "UntilLaw：終止條件已達成，不重掛；向使用者通知一次即可"})
        return False
    return True


def cmd_update(a) -> None:
    ccs = ccs_of(a.ccs)
    out = None
    try:
        seat = a.rearm or a.state == "active" or a.every or a.at     # 會重掛的更新先拿卡鎖，與 create 互斥
        own = (load(ccs).get(a.name) or {}).get("owner") if seat else None
        with card_lock(STATE_DIR, (own or {}).get("acs")):
            out = _update(a, ccs)
    finally:
        status = reconcile_mirror(ccs, a.name, active=bool(out and a.state == "active" and out["changed"]))
    if out:
        if out.pop("changed"):
            out["hub_ledger"] = status
        emit(out)


def _update(a, ccs: str) -> dict | None:
    t0 = now()
    out: dict = {"result": "ok", "action": "update", "name": a.name}
    with Reg(ccs) as r:
        e = need(r, a.name)
        was = e["state"]
        if a.goal:
            e["goal"] = a.goal
        if a.count is not None:
            e["count"] = a.count
        if a.until is not None:
            if a.until and not UNTIL_RE.match(a.until):
                die("--until 格式：acs-idle:{acs,…}｜cmd:{指令}")
            e["until"] = a.until or None
        if a.state != "done" and (a.every or e["kind"] == "every") and not a.at and not (e.get("until") or e.get("count")):
            die("UntilLaw：週期監看不可沒有終止條件（--until 或 --count 至少留一個）")
        reschedule = a.name in SUPERVISE_NAMES and was == "active" and not a.state and (a.every or a.at)
        if (a.rearm or a.state == "active" or reschedule) and not _may_restart(a, e, ccs):
            return
        if a.every or a.at:
            if a.every and a.at:
                die("--every 與 --at 擇一")
            try:
                set_time(e, a.every, a.at, t0)
            except ValueError as err:
                die(str(err))
            e["pid"] = None          # 舊程序看到 pid 被換即退出
            out["restart"] = True
        if a.task_id:
            e["task_id"] = a.task_id
        if a.state:
            e["state"] = a.state
            if a.state == "done" and getattr(a, "done_why", None):
                e["done_why"] = a.done_why
            if a.state == "active" and was != "active":
                e["anchor"] = iso(t0)
                e["pid"] = None
                e.pop("ended_pending", None)
                e.pop("ended_mirrored", None)
        if e["state"] == "active" and (a.rearm or out.get("restart") or (a.state == "active" and was != "active")):
            if same_proc(e.get("pid"), e.get("pid_start")) and not out.get("restart") and not a.rearm:
                out["note"] = "程序仍在跑，免重掛"
            else:
                out["launch"] = launch_spec(ccs, e)
                out["then"] = f"python3 {SELF} update {a.name} --task-id {{新 id}}"
        if e["state"] != "active":
            out["stop_task_id"] = e.get("task_id")
            out["note"] = f"背景程序 ≤{int(POLL_S)} 秒內自行退出；要立刻收可對 stop_task_id 呼叫 TaskStop"
        out.update(state=e["state"], when=when_text(e),
                   next=fmt(next_fire(e, t0)) if e["state"] == "active" else "—")
    return dict(out, changed=bool(a.state and a.state != was))


def cmd_archive(a) -> None:
    ccs = ccs_of(a.ccs)
    reg = Reg(ccs)
    with reg as r:
        moved = reg.archive(list(r) if a.all else [a.name])
    reconcile_mirror(ccs, a.name, archived=True)
    if not moved:
        die(f"查無監看 {a.name}")
    emit({"result": "ok", "action": "archive", "archived": [n for n, _ in moved],
          "stop_task_ids": [e.get("task_id") for _, e in moved if e.get("task_id")],
          "note": f"背景程序 ≤{int(POLL_S)} 秒內自行退出；紀錄留在封存檔（/monitor-sort --archived）"})


def cmd_retire_window(a) -> None:
    ccs = ccs_of(a.ccs)
    names = []
    with Reg(ccs) as r:
        for name, e in r.items():
            if isinstance(e, dict) and e.get("state") == "active":
                e.update(state="done", done_why="討論端退場（DiscussRetireLaw）")
                names.append(name)
    reconcile_mirror(ccs)
    emit(names)


def cmd_link(a) -> None:
    ccs = ccs_of(a.ccs)
    bad = [x for x in a.targets if not LINK_RE.match(x)]
    if bad:
        die(f"link 目標格式錯誤：{bad}（acs:／task:／chain:／file:／schedule:）")
    with Reg(ccs) as r:
        e = need(r, a.name)
        links = e.setdefault("links", [])
        for x in a.targets:
            if a.unlink and x in links:
                links.remove(x)
            elif not a.unlink and x not in links:
                links.append(x)
        res = list(links)
    emit({"result": "ok", "action": "link", "name": a.name, "links": res,
          "note": "連結會印在每次 WAKE 行，喚醒後依連結找脈絡"})


def cmd_sort(a) -> None:
    t = now()
    ccs_list = ([p.stem for p in (STATE_DIR / ("archived" if a.archived else "")).glob("*.json")]
                if a.all_windows or a.acs else [ccs_of(a.ccs)])
    rows = []
    for c in ccs_list:
        for e in load(c, a.archived).values():
            if a.state and e["state"] != a.state:
                continue
            if a.acs and _bare((e.get("owner") or {}).get("acs")) != _bare(a.acs):
                continue
            v = view(e, t)
            v["owner"] = e.get("owner")
            v["ccs"] = ccs8(c)
            rows.append((e, v))
    far = dt.datetime.max.replace(tzinfo=dt.timezone.utc)
    key = {"next": lambda ev: ((next_fire(ev[0], t) if ev[0]["state"] == "active" else None) or far),
           "name": lambda ev: ev[0]["name"], "created": lambda ev: ev[0]["created"],
           "fires": lambda ev: -ev[0]["fires"]}[a.by]
    rows.sort(key=key)
    emit({"result": "ok", "action": "sort", "by": a.by, "count": len(rows), "monitors": [v for _, v in rows]})


# ── 喚醒程序（Monitor／Bash 背景執行）─────────────────────

def urgent_notice(e: dict) -> dict | None:
    return monitor_wake.urgent_notice(e, STATE_DIR)


def _run(a, span_s: float | None, one_shot: bool) -> None:
    """執行迴圈退出時，補送這筆監看的待送結束鏡像。"""
    ccs = ccs_of(a.ccs)
    _run_loop(a, span_s, one_shot)
    reconcile_mirror(ccs, a.name)


def _finish_running(ccs, name, pid, **fields):
    return monitor_wake.finish_running(name, pid, registry=Reg(ccs), **fields)


def _run_loop(a, span_s: float | None, one_shot: bool) -> bool:
    """→ True＝本程序把監看轉成 done（需鏡像）；False＝未啟動／已被暫停封存接手／REARM（狀態不變）。"""
    ccs = ccs_of(a.ccs)
    pid = os.getpid()
    with Reg(ccs) as r:
        e = r.get(a.name)
        if not e or e["state"] != "active":
            print(f"OFF {a.name}：不是啟用狀態，不啟動", flush=True)
            return False
        e["pid"], e["pid_start"] = pid, proc_start(pid)
    start = time.monotonic()
    seen = float("-inf") if a.name in SUPERVISE_NAMES else 0.0
    while True:
        e = load(ccs).get(a.name)
        if not e or e["state"] != "active" or e.get("pid") != pid:
            print(f"OFF {a.name}：已暫停／封存或被新程序接手，退出", flush=True)
            return False
        if time.monotonic() - seen >= HANDOFF_CHECK_S:
            first_check = seen == float("-inf")
            seen = time.monotonic()
            gone = superseded(e.get("owner"), ccs, e["name"])
            if e["name"] == "hub-supervise" and e.get("owner") and (gone or first_check):
                notice = supervisor_notice(e["owner"], handoff=not gone)
                if gone and notice:
                    print(notice["hint"], flush=True)
            if gone:
                if not _finish_running(ccs, a.name, pid, done_why=gone, handed_at=iso(now())):
                    continue
                print(f"OFF {a.name}：{gone}，本窗監看隨交棒結束，不重掛", flush=True)
                return True
        u = urgent_notice(e)
        if u:
            if not monitor_wake.wake_for_notice(a.name, pid, u, registry=Reg(ccs), read_notice=urgent_notice, now=now):
                continue
            if one_shot:
                print(f"REARM {a.name}：做完目標後 → python3 {SELF} update {a.name} --rearm 排下一次", flush=True)
                return False
            continue
        t = now()
        nf = next_fire(e, t)
        if nf is None:
            if not _finish_running(ccs, a.name, pid):
                continue
            print(f"DONE {a.name}：所有時點已觸發，自動結束", flush=True)
            return True
        wait = (nf - t).total_seconds()
        if span_s is not None:
            left = span_s - (time.monotonic() - start)
            if wait > left:
                if left <= 0:
                    print(f"REARM {a.name}：Monitor 即將到期 → python3 {SELF} update {a.name} --rearm", flush=True)
                    return False
                time.sleep(min(POLL_S, left))
                continue
        if wait > 0:
            time.sleep(min(POLL_S, wait))
            continue
        hit, why = check_until(e.get("until"))
        if hit:
            if not _finish_running(ccs, a.name, pid, done_why=why):
                continue
            print(f"DONE {a.name}：終止條件達成（{why}）→ 向使用者通知一次結果，不重掛", flush=True)
            return True
        wake, note = run_gate(e["gate"]) if e.get("gate") else (True, "")
        fired = monitor_wake.wake_on_schedule(a.name, pid, e, wake, note, registry=Reg(ccs),
                                              now=now, next_fire=next_fire, fmt=fmt)
        if fired is None:
            continue
        done, nxt = fired
        if a.name in SUPERVISE_NAMES and note.startswith(("SUPERVISE_", "CLIMB_")):
            import climb
            climb.acknowledge(note)
        if done or (one_shot and not nxt):
            if not done:
                _finish_running(ccs, a.name, pid)
            return True
        if one_shot:
            print(f"REARM {a.name}：做完目標後 → python3 {SELF} update {a.name} --rearm 排下一次", flush=True)
            return False


def cmd_until(a) -> None:
    ccs = ccs_of(a.ccs)
    with Reg(ccs) as r:
        e = need(r, a.name)
        hit, why = check_until(e.get("until"))
        if hit and e["state"] == "active":
            e["state"] = "done"
            e["done_why"] = why
        st = e["state"]
    if st == "done":
        reconcile_mirror(ccs, a.name)
    emit({"result": "ok", "name": a.name, "until": e.get("until"), "met": hit, "why": why, "state": st})


def cmd_loop(a) -> None:
    _run(a, LOOP_SPAN_S, one_shot=False)


def cmd_sleep(a) -> None:
    _run(a, None, one_shot=True)


def main() -> None:
    p = argparse.ArgumentParser(description="喚醒監看（monitor 實體）")
    sp = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, pos=True, opt_name=False):
        s = sp.add_parser(name)
        if pos:
            s.add_argument("name", nargs="?" if opt_name else None)
        s.add_argument("--ccs")
        s.set_defaults(fn=fn)
        return s

    s = add("create", cmd_create)
    s.add_argument("--every")
    s.add_argument("--at", action="append")
    s.add_argument("--goal", required=True)
    s.add_argument("--count", type=int, default=0)
    s.add_argument("--link", action="append")
    s.add_argument("--until")
    s.add_argument("--gate", help="到點先跑的判定指令：exit 0 叫醒並附輸出、1 靜默")
    s.add_argument("--replace", action="store_true")
    s.add_argument("--takeover", action="store_true")
    add("read", cmd_read)
    s = add("update", cmd_update)
    s.add_argument("--state", choices=STATES)   # done＝目標結束時由 goal_ledger 收監看
    s.add_argument("--goal")
    s.add_argument("--every")
    s.add_argument("--at", action="append")
    s.add_argument("--count", type=int)
    s.add_argument("--task-id")
    s.add_argument("--until")
    s.add_argument("--rearm", action="store_true")
    s.add_argument("--done-why", dest="done_why", help="--state done 時記結局原因（例：goal-achieved-unconfirmed）")
    s = add("archive", cmd_archive, opt_name=True)
    s.add_argument("--all", action="store_true")
    s = add("link", cmd_link)
    s.add_argument("targets", nargs="+")
    s.add_argument("--unlink", action="store_true")
    s = add("sort", cmd_sort, pos=False)
    s.add_argument("--by", choices=("next", "name", "created", "fires"), default="next")
    s.add_argument("--state", choices=STATES)
    s.add_argument("--all-windows", action="store_true")
    s.add_argument("--archived", action="store_true")
    s.add_argument("--acs")
    add("until", cmd_until)
    add("retire-window", cmd_retire_window, pos=False)
    s = add("inherit", cmd_inherit, pos=False)
    s.add_argument("--acs", required=True)
    s.add_argument("--role", required=True)
    add("loop", cmd_loop)
    add("sleep", cmd_sleep)
    a = p.parse_args()
    if a.cmd == "archive" and not a.all and not a.name:
        p.error("archive 需名稱或 --all")
    a.fn(a)


if __name__ == "__main__":
    main()
