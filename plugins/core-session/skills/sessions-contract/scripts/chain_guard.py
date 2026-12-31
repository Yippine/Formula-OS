#!/usr/bin/env python3
"""chain_guard.py — 背景鏈擁有權登記＋看守（ChainOwnerLaw，261125 使用者兩次警告：沒人顧的背景渲染鏈）

規則：任何影片生成／渲染／批次背景鏈都必須登記一個擁有者開發端窗（ccs）；擁有者窗消失 → 自動移交或喚起該 ACS 開發端接手並告警；
開發端的等待必須綁可檢查條件＋期限（WaitDeadlineLaw），逾時告警，不准無限期等不明的東西。

登記檔：$CHAIN_GUARD_DIR（預設 ~/.claude/state/chain-guard/）chains/{id}.json；告警帳 alerts.ndjson（同目錄）＋ ACS 目錄 chain-guard.ndjson。
  register  --acs A --label L --log 檔 [--pid P ...] [--owner CCS] [--stale 秒]   外部已啟動的鏈補登記（pid 省略＝本程序父程序）
  run       --acs A --label L --log 檔 [--owner CCS] -- 指令…                     新鏈入口：登記→執行→每 60 秒心跳＋查擁有者→結束標 ended
  heartbeat --id I [--note 文字]
  wait      --acs A --what 文字 --check 指令 --deadline (+30m|+2h|ISO) [--owner CCS]   開發端登記等待；check 回 0＝等到了
  adopt     (--id I | --acs A) [--owner CCS] [--monitor]                         接手：改擁有者為本窗（develop-enter 自動呼叫）
  attach    --id I [--ccs CCS]                                                   記本窗已掛 Monitor
  mine      [--ccs CCS]                                                          列本窗擁有的活鏈／等待（h3 Stop 閘用）
  follow    --id I [--grep 正則]                                                  標準監看指令（給 Monitor 用）：印鏈 log 新事件，鏈 ended／idle 即自行結束；log 不存在印 CHAIN_FOLLOW_WARN 並退盯 cwd/chain.log、無檔每 30 秒印 CHAIN_FOLLOW_ALIVE（i372）
  reap      [--apply]                                                            收掉盯著已結束／閒置鏈 log 的 Claude 監看（tail）程序
  verdict   "指令文字"                                                           h44 用：該監看指令盯的鏈 live｜dead｜unknown｜none
  check     [--apply] [--throttle 秒] [--live-ccs a,b]                            看守：pid 死→ended；佇列跑完（log 末筆＝收尾事件）或 log 靜默逾 stale 且程序樹只剩
                                                                                  shell／sleep→idle（不再要求監看、收掉既有監看）；idle 又有新事件→running＋喚起擁有者；
                                                                                  擁有者不在線→移交／喚起＋告警；等待逾期→告警
UntilLaw：鏈監看的終點＝鏈 ended｜idle；
  status=idle 的鏈對 monitor.py acs-idle、claim_watch、develop-enter 一律不算活鏈（它們只認 running／orphan／waiting）。
預設乾跑（check 不帶 --apply 不響鈴、不寫帳；告警只印出）；掛載：pulse 每小時、h13 SessionStart、h3 Stop（節流 120 秒）、run 包裝每 60 秒。
"""
import argparse
import datetime as dt
import fcntl
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # h44 也會以檔案路徑載入
from sv_state_paths import state_paths  # noqa: E402

ORPHAN_EVERY_S = 1800      # 同一條鏈的喚起／告警 30 分鐘內只一次
STALE_DEFAULT_S = 2700     # 心跳與 log 都 45 分鐘沒動 → 疑似卡住
TICK_S = int(os.environ.get("CHAIN_GUARD_TICK") or 60)   # 模擬用可縮短
MONITOR_FRESH_S = 1800     # Monitor 逾時 30 分（同 handoff-attach 記憶）；attach 紀錄超過即視為失效
# 收尾事件（log 末筆事件行）：非 ONE_ 前綴的 *_END／*_DONE／*_IDLE／*_EMPTY（FIX_RUN_END、QUEUE2_WATCH_END、HEAVY_…_END、BATCH2_DONE）或 CHAIN_PAUSE
END_RE_DEFAULT = r"^(?!ONE_)[A-Z][A-Z0-9_]*_(?:END|DONE|IDLE|EMPTY)\b|^CHAIN_PAUSE\b"
EVENT_RE = re.compile(r"^[A-Z][A-Z0-9_]{2,}\b")
# 行首時間戳（HH:MM[:SS]、可帶日期／小數秒／時區／方括號）；只給 follow 用。phase 的收尾判定刻意不剝：帶時間的 MIX_DONE 後面常還有渲染，剝了會中途誤判 drained
TS_RE = re.compile(r"^\[?(?:\d{4}-\d\d-\d\d[T ])?\d\d:\d\d(?::\d\d)?(?:[.,]\d+)?(?:Z|[+-]\d\d:?\d\d)?\]?\s+(?!(?:TRACE|DEBUG|INFO)\b)")
SHELLISH = {"bash", "sh", "dash", "sleep", "tail", "timeout", "inotifywait", "cat", "grep", "flock"}
LIVE_STATUS = ("running", "orphan")   # 需要監看的狀態；idle＝程序還在但沒事做（佇列跑完／閒置），不算
ACT = [None]               # 測試注入：act(kind, acs, msg) → 結果字串


def _dir(*, create=True):
    d = state_paths().chain_root()
    if create:
        (d / "chains").mkdir(parents=True, exist_ok=True)
    return d


def _now():
    return time.time()


def _iso(t=None):
    return dt.datetime.fromtimestamp(t or _now()).astimezone().isoformat(timespec="seconds")


def _me(arg=None):
    return arg or os.environ.get("CLAUDE_CODE_SESSION_ID") or ""


def _path(cid):
    return _dir() / "chains" / ("%s.json" % cid)


def load(cid):
    try:
        return json.loads(_path(cid).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


@contextmanager
def _lock(cid):
    with _path(cid).with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def _save(rec):
    """呼叫端須持有該鏈的鎖。"""
    p = _path(rec["id"])
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)
    return rec


def save(rec):
    with _lock(rec["id"]):
        return _save(rec)


def records(kind=None, *, strict=False):
    directory = (_dir(create=False) if strict else _dir()) / "chains"
    if strict:
        try:
            # glob 可能略過無權限的目錄，嚴格模式須區分它和確實不存在的登記簿。
            files = [f for f in directory.iterdir() if f.name.endswith(".json")]
        except FileNotFoundError:
            if directory.is_symlink():
                raise
            return []
    else:
        files = directory.glob("*.json")
    out = []
    for f in sorted(files):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            if strict:
                raise
            continue
        if strict and (not isinstance(r, dict) or r.get("kind") not in ("chain", "wait") or r.get("id") != f.stem):
            raise ValueError("鏈登記格式無效")
        if kind is None or r.get("kind") == kind:
            out.append(r)
    return out


def pid_alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, ValueError, TypeError):
        return False


def boot_ts():
    """本次開機時間（epoch 秒；/proc/stat btime，WSL 重開機＝新 btime）；讀不到 → 0（視為未重開）。環境變數 CHAIN_GUARD_BOOT_TS 供測試覆寫。"""
    v = os.environ.get("CHAIN_GUARD_BOOT_TS")
    if v:
        return float(v)
    try:
        for ln in Path("/proc/stat").read_text().splitlines():
            if ln.startswith("btime "):
                return float(ln.split()[1])
    except (OSError, ValueError):
        pass
    return 0.0


def started_ts(rec):
    try:
        return dt.datetime.fromisoformat(rec.get("started")).timestamp()
    except (TypeError, ValueError):
        return None


def alive(rec):
    """PowerLossLaw（261128）：登記早於本次開機＝鏈已隨重開機死亡，pid 即使被新程序重用也不算活（不信 pid 檔）。"""
    st = started_ts(rec)
    if st is not None and st < boot_ts() - 2:
        return False
    return any(pid_alive(p) for p in rec.get("pids") or [])


def live_ccs(sessions_dir=None):
    """在線窗 sessionId 集合：~/.claude/sessions/{pid}.json 且 pid 存活（同 sv_busy.live_from_sessions；agents --json 不可當 Live）。"""
    d = Path(sessions_dir) if sessions_dir else Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "sessions"
    out = set()
    for f in d.glob("*.json"):
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if j.get("sessionId") and pid_alive(j.get("pid")):
            out.add(j["sessionId"])
    return out


def ccs_eq(a, b):
    a, b = str(a or ""), str(b or "")
    return bool(a and b) and (a.startswith(b) or b.startswith(a))


def owner_live(owner, live):
    return any(ccs_eq(owner, x) for x in live)


def acs_dir(acs):
    try:
        sys.path.insert(0, str(HERE))
        import session_views as sv  # noqa: WPS433
        return Path(sv.acs_dir_of(acs)[0])
    except Exception:  # noqa: BLE001
        root = Path(os.environ.get("AICORE_ROOT") or Path.home() / ".ai-core")
        return root / "sessions" / acs


def develop_ccs(acs):
    try:
        d = acs_dir(acs)
        reader = getattr(sys.modules.get("sv_notify_state"), "read_card_seat_text", None)
        t = reader(d) if reader else (d / "SESSION.md").read_text(encoding="utf-8")
        m = re.search(r'^develop_ccs:\s*"?([0-9a-f-]*)"?\s*$', t, re.M)
        return m.group(1) if m else ""
    except OSError:
        return ""


def _parse_deadline(s, now=None):
    now = now or _now()
    m = re.fullmatch(r"\+(\d+)\s*([smhd])", s.strip())
    if m:
        return now + int(m.group(1)) * {"s": 1, "m": 60, "h": 3600, "d": 86400}[m.group(2)]
    d = dt.datetime.fromisoformat(s.strip())
    return (d if d.tzinfo else d.astimezone()).timestamp()


# ---------------------------------------------------------------- 寫入口

def register(acs, label, log, owner, pids, stale=STALE_DEFAULT_S, progress=None, cid=None, kind="chain", end_mark=None,
             *, wait_for=None):
    if not owner:
        raise SystemExit("ChainOwnerLaw：沒有擁有者開發端窗（--owner 或 $CLAUDE_CODE_SESSION_ID）不得開背景鏈")
    if not acs:
        raise SystemExit("ChainOwnerLaw：背景鏈須綁 ACS（--acs）")
    cid = cid or "%s-%s" % (time.strftime("%y%m%d%H%M%S"), uuid.uuid4().hex[:6])
    rec = {"id": cid, "kind": kind, "acs": acs, "label": label, "owner": owner, "pids": [int(p) for p in pids],
           "log": str(Path(log).resolve()) if log else None, "cwd": os.getcwd(), "progress": progress, "stale_s": int(stale),
           "started": _iso(), "heartbeat": _now(), "status": "running", "monitor": None, "alerts": {}}
    if end_mark:
        re.compile(end_mark)
        rec["end_mark"] = end_mark
    if wait_for:
        check, deadline = wait_for
        rec.update(check=check, deadline=deadline, deadline_iso=_iso(deadline))
    return save(rec)


def heartbeat(cid, note=None):
    with _lock(cid):
        r = load(cid)
        if r:
            r["heartbeat"] = _now()
            if note:
                r["note"] = note
            _save(r)
        return r


def wait(acs, what, check, deadline, owner):
    if not (what and check and deadline):
        raise SystemExit("WaitDeadlineLaw：等待須同時給 --what（等什麼）、--check（可檢查條件，回 0＝等到）、--deadline（期限）")
    return register(acs, what, None, owner, [], kind="wait", wait_for=(check, _parse_deadline(deadline)))


def _adopt(r, owner, monitor=False, now=None):
    prev = r.get("owner")
    keep = r.get("status") in ("waiting", "idle")   # idle 鏈只轉擁有權，不復活成 running（不要求監看）
    r.update(owner=owner, status=r.get("status") if keep or r.get("kind") != "chain" else "running")
    r.setdefault("history", []).append({"ts": _iso(now), "from": prev, "to": owner, "why": "adopt"})
    if monitor and r.get("status") != "idle":
        r["monitor"] = {"ccs": owner, "t": _now()}


def adopt(owner, cid=None, acs=None, monitor=False):
    got = []
    ids = [cid] if cid else [r["id"] for r in records() if acs and r.get("acs") == acs]
    for chain_id in ids:
        with _lock(chain_id):
            r = load(chain_id)
            if not r or r.get("status") not in ("running", "orphan", "waiting", "idle"):
                continue
            if not cid and r.get("acs") != acs:
                continue
            if r.get("kind") == "chain" and not alive(r):
                continue
            _adopt(r, owner, monitor)
            got.append(_save(r))
    return got


def attach(cid, ccs):
    with _lock(cid):
        r = load(cid)
        if r:
            r["monitor"] = {"ccs": ccs, "t": _now()}
            _save(r)
        return r


def mine(ccs):
    return [r for r in records() if ccs_eq(r.get("owner"), ccs) and r.get("status") in ("running", "orphan", "waiting")
            and (r.get("kind") != "chain" or alive(r))]


def _last_event(log, *, strict=False):
    """log 末段最後一筆事件行（大寫事件字開頭）；讀不到 → ''。"""
    try:
        with open(log, "rb") as fh:
            fh.seek(0, 2)
            fh.seek(max(0, fh.tell() - 65536))
            lines = fh.read().decode("utf-8", "replace").splitlines()
    except (OSError, TypeError):
        if strict:
            raise
        return ""
    for ln in reversed(lines):
        ln = ln.strip()
        if EVENT_RE.match(ln):
            return ln
    return ""


def _children():
    kids = {}
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            st = (d / "stat").read_text()
            comm = st[st.index("(") + 1:st.rindex(")")]
            ppid = int(st[st.rindex(")") + 2:].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        kids.setdefault(ppid, []).append((int(d.name), comm))
    return kids


def tree_busy(pids, kids=None):
    """鏈的程序樹裡有 shell／sleep 以外的程序（渲染、ffmpeg、python 工作）＝還在做事；登記的 pid 本身不算。"""
    kids = _children() if kids is None else kids
    own = {int(p) for p in pids or []}
    seen, todo = set(), list(own)
    while todo:
        p = todo.pop()
        for c, comm in kids.get(p, []):
            if c in seen:
                continue
            seen.add(c)
            if comm not in SHELLISH and c not in own:
                return True
            todo.append(c)
    return False


def phase(r, now=None, kids=None, *, strict=False):
    """鏈的工作相位：ended（程序全死）｜drained（log 末筆＝收尾事件）｜quiet（log 靜默逾 stale 且程序樹只剩 shell／sleep）｜active。
    drained／quiet ⇒ 監看已無對象（UntilLaw 終點）。"""
    now = now or _now()
    if not alive(r):
        return "ended"
    log = r.get("log")
    if not log:
        return "active"
    ev = _last_event(log, strict=strict) if strict else _last_event(log)
    if ev and re.search(r.get("end_mark") or END_RE_DEFAULT, ev):
        return "drained"
    try:
        mt = Path(log).stat().st_mtime
    except OSError:
        if strict:
            raise
        mt = 0
    if now - mt > float(r.get("stale_s") or STALE_DEFAULT_S) and not tree_busy(r.get("pids"), kids):
        return "quiet"
    return "active"


def _real(p):
    try:
        return os.path.realpath(p)
    except (TypeError, ValueError):
        return ""


def _proc_args(pid):
    try:
        return [a.decode("utf-8", "replace") for a in Path("/proc/%d/cmdline" % pid).read_bytes().split(b"\0") if a]
    except OSError:
        return []


def _claude_tool_proc(pid, depth=12):
    """祖先鏈含 Claude 工具殼（~/.claude/shell-snapshots/）＝Monitor／背景 Bash 開的，不是使用者自己終端的 tail。"""
    for _ in range(depth):
        if pid <= 1:
            return False
        if any("shell-snapshots" in a for a in _proc_args(pid)):
            return True
        try:
            st = Path("/proc/%d/stat" % pid).read_text()
            pid = int(st[st.rindex(")") + 2:].split()[1])
        except (OSError, ValueError, IndexError):
            return False
    return False


def tail_targets(args, cwd=None):
    """tail／chain_guard follow 指令列 → (盯的 log realpath 集合, 鏈 id 集合)。"""
    logs, ids = set(), set()
    if not args:
        return logs, ids
    if Path(args[0]).name == "tail":
        skip = False
        for a in args[1:]:
            if skip:
                skip = False
                continue
            if a in ("-n", "-c", "--pid", "-s", "--sleep-interval", "--max-unchanged-stats"):
                skip = True
                continue
            if not a.startswith("-"):
                logs.add(_real(a if os.path.isabs(a) or not cwd else os.path.join(cwd, a)))
    elif "follow" in args and any(Path(a).name == "chain_guard.py" for a in args):
        for i, a in enumerate(args):
            if a == "--id" and i + 1 < len(args):
                ids.add(args[i + 1])
    return logs, ids


_PH_ZH = {"ended": "已結束", "drained": "佇列已跑完", "quiet": "閒置（log 靜默、只剩 sleep）"}


def watch_verdict(logs=(), ids=(), now=None, *, strict=False):
    """盯的對象 → ('live', '')（有鏈仍在做事）｜('dead', 原因)（全是已結束／閒置的登記鏈）｜('unknown', '')（非登記鏈 log）。"""
    rows = records("chain", strict=True) if strict else records("chain")
    hit = [r for r in rows if r["id"] in ids or (r.get("log") and _real(r["log"]) in logs)]
    if not hit:
        return "unknown", ""
    kids = _children()
    options = {"strict": True} if strict else {}
    ph = [(r, phase(r, now, kids, **options) if r.get("status") in LIVE_STATUS + ("idle",) else "ended") for r in hit]
    if any(p == "active" for _, p in ph):
        return "live", ""
    shown = [(r, p) for r, p in ph if r.get("status") in LIVE_STATUS + ("idle",)] or ph[-1:]
    return "dead", "；".join("「%s」%s" % (r.get("label"), _PH_ZH.get(p, p)) for r, p in shown[:4])


def command_verdict(cmd, cwd=None, *, strict=False):
    """h44 用：Monitor／背景 Bash 指令文字 → watch_verdict；指令沒盯 log → ('none', '')。"""
    logs, ids = set(), set()
    for seg in re.split(r"[|;&\n]+", cmd or ""):
        try:
            toks = shlex.split(seg)
        except ValueError:
            toks = seg.split()
        while toks and (("=" in toks[0] and not toks[0].startswith("-")) or Path(toks[0]).name in
                        ("exec", "stdbuf", "nohup", "python3", "python", "timeout") or toks[0].startswith("-o")):
            toks = toks[1:]
        lg, ci = tail_targets(toks, cwd or os.getcwd())
        logs |= {x for x in lg if x}
        ids |= ci
    if not (logs or ids):
        # h44 已判定須查鏈。即使原解析器未取到目標，也要區分登記簿可讀與無法讀取。
        if strict:
            records("chain", strict=True)
        return "none", ""
    return watch_verdict(logs, ids, strict=True) if strict else watch_verdict(logs, ids)


def reap_monitors(apply=False, now=None):
    """UntilLaw 自動收：Claude 工具殼開的 tail -f／-F（Monitor／背景 Bash）盯的全是已結束／閒置登記鏈的 log → 結束它（Monitor 隨之收掉）。
    只動 Claude 開的監看，不碰使用者終端的 tail、不碰盯非登記 log 者。→ [{pid, logs, why, killed}]"""
    out = []
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        pid = int(d.name)
        args = _proc_args(pid)
        if not args or Path(args[0]).name != "tail" or not any(re.match(r"^-[a-zA-Z]*[fF]|^--follow", a) for a in args[1:]):
            continue
        try:
            cwd = os.readlink("/proc/%d/cwd" % pid)
        except OSError:
            cwd = None
        logs, _ = tail_targets(args, cwd)
        v, why = watch_verdict(logs, (), now)
        if v != "dead" or not _claude_tool_proc(pid):
            continue
        row = {"pid": pid, "logs": sorted(logs), "why": why, "killed": False}
        if apply:
            try:
                os.kill(pid, 15)
                row["killed"] = True
            except OSError:
                pass
        out.append(row)
    return out


def follow(cid, grep=None, poll=20, hb=30, sleep=None, out=None):
    """標準鏈監看（Monitor 的 command）：印 log 新事件行（預設大寫事件字開頭，行首可帶時間戳；--grep 自訂），鏈 ended／idle 即印 CHAIN_FOLLOW_END 並結束。
    i372：log 不存在不靜默——印 CHAIN_FOLLOW_WARN，改盯登記 cwd 的 chain.log；兩者皆無則每 hb 秒印 CHAIN_FOLLOW_ALIVE 心跳。"""
    sleep = sleep or time.sleep
    out = out or (lambda ln: print(ln, flush=True))
    r = load(cid)
    if not r or not r.get("log"):
        out("CHAIN_FOLLOW_END 查無鏈或鏈無 log：%s" % cid)
        return 1
    pat = re.compile(grep) if grep else EVENT_RE
    log = Path(r["log"])
    alt = Path(r["cwd"]) / "chain.log" if r.get("cwd") else None
    if not log.exists():
        out("CHAIN_FOLLOW_WARN log 不存在：%s" % log)
    cur = log if log.exists() else None
    pos = log.stat().st_size if log.exists() else 0
    last_chk, last_hb = 0.0, _now()
    while True:
        want = log if log.exists() else (alt if alt and alt.exists() else None)
        if want != cur:
            cur, pos = want, 0    # 新出現的 log：整份都是新事件
            if cur and cur != log:
                out("CHAIN_FOLLOW_WARN 改盯 %s" % cur)
        if cur:
            try:
                with open(cur, "rb") as fh:
                    if fh.seek(0, 2) < pos:
                        pos = 0
                    fh.seek(pos)
                    chunk = fh.read()
                    pos = fh.tell()
                for ln in chunk.decode("utf-8", "replace").splitlines():
                    if pat.search(ln) or pat.search(TS_RE.sub("", ln, count=1)):
                        out(ln)
            except OSError:
                pass
        elif _now() - last_hb >= hb:
            last_hb = _now()
            out("CHAIN_FOLLOW_ALIVE %s 仍無 log（%s）" % (_iso(), log))
        if _now() - last_chk >= poll:
            last_chk = _now()
            c2 = load(cid) or r
            ph = phase(c2) if c2.get("status") in LIVE_STATUS + ("idle",) else "ended"
            if ph != "active":
                out("CHAIN_FOLLOW_END 「%s」%s，監看自行結束（UntilLaw；鏈若再有新事件 chain_guard 會喚起擁有者）"
                    % (c2.get("label"), _PH_ZH.get(ph, ph)))
                return 0
        sleep(2)


def follow_cmd(r):
    return "python3 %s follow --id %s" % (shlex.quote(str(Path(__file__).resolve())), r["id"])


def monitor_needles(r):
    """Stop 閘判「本窗有掛監看」的比對字：鏈 id、pid、log 完整路徑、log 的「上層目錄/檔名」。"""
    out = [r["id"]] + [str(p) for p in r.get("pids") or []]
    if r.get("log"):
        lp = Path(r["log"])
        out += [str(lp), "%s/%s" % (lp.parent.name, lp.name)]
    return out


def monitor_in_transcript(r, transcript_path, tail_bytes=3_000_000):
    """transcript 尾段有 Monitor 或 run_in_background 的 Bash，其輸入含本鏈比對字 → True（真的掛過監看）。"""
    try:
        with open(transcript_path, "rb") as fh:
            fh.seek(0, 2)
            fh.seek(max(0, fh.tell() - tail_bytes))
            lines = fh.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return False
    needles = monitor_needles(r)
    for ln in lines:
        if '"tool_use"' not in ln or ('"Monitor"' not in ln and '"run_in_background":true' not in ln.replace(" ", "")):
            continue
        if any(n and n in ln for n in needles):
            return True
    return False


def unwatched(ccs, transcript_path=None, now=None):
    """本窗擁有、仍活著、卻沒有掛監看證據的鏈（h3 H3-CHAIN 用）。attach 30 分內或 transcript 有 Monitor 即算有。"""
    now = now or _now()
    out = []
    for r in mine(ccs):
        if r.get("kind") != "chain" or phase(r, now) != "active":   # UntilLaw：佇列跑完／閒置的鏈不要求監看
            continue
        m = r.get("monitor") or {}
        if ccs_eq(m.get("ccs"), ccs) and now - float(m.get("t") or 0) < MONITOR_FRESH_S:
            continue
        if transcript_path and monitor_in_transcript(r, transcript_path):
            attach(r["id"], ccs)
            continue
        out.append(r)
    return out


# ---------------------------------------------------------------- 看守

def _alert(r, kind, msg, apply, now, act=None):
    """告警：同鏈同類 30 分鐘一次；apply → 寫 alerts.ndjson＋ACS chain-guard.ndjson＋通知個人中心開發端（center_notice）。"""
    last = float((r.get("alerts") or {}).get(kind) or 0)
    if now - last < ORPHAN_EVERY_S:
        return None
    row = {"ts": _iso(now), "kind": kind, "id": r["id"], "acs": r.get("acs"), "label": r.get("label"), "msg": msg}
    if not apply and os.environ.get("CHAIN_GUARD_DRY"):   # 模擬軌跡：乾跑告警只記登記目錄 dry-alerts.ndjson
        with open(_dir() / "dry-alerts.ndjson", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    if apply:
        r.setdefault("alerts", {})[kind] = now
        _save(r)
        line = json.dumps(row, ensure_ascii=False) + "\n"
        for p in (_dir() / "alerts.ndjson", acs_dir(r["acs"]) / "chain-guard.ndjson"):
            try:
                with open(p, "a", encoding="utf-8") as fh:
                    fh.write(line)
            except OSError:
                pass
        row["center"] = (act or ACT[0] or _center_alarm)("alarm", r["acs"], msg)
    return row


def _center_alarm(kind, acs, msg):
    try:
        sys.path.insert(0, str(HERE))
        import center_notice
        return center_notice.notice("chain-guard|%s" % acs, msg, "chain-guard")["result"]
    except Exception as e:  # noqa: BLE001
        return "中心告警失敗：%r" % e


def _wake(acs, apply, act=None):
    """喚起 ACS 開發端：既有 session-notify 流程（notify-run --to develop：在線則響鈴、離線則 resume／spawn）。乾跑只跑 notify-plan（唯讀）。"""
    if act or ACT[0]:
        return (act or ACT[0])("wake", acs, "接手背景鏈")
    sv = str(HERE / "session_views.py")
    target_args = [acs, "--to", "develop", "--reason", "接手背景鏈"]
    if not apply:
        p = subprocess.run([sys.executable, sv, "notify-plan", *target_args], capture_output=True, text=True, timeout=60)
        try:
            j = json.loads(p.stdout.strip().splitlines()[-1])
            return "dry-run：notify-plan action=%s target=%s" % (j.get("action"), str(j.get("target_ccs") or "")[:8])
        except (ValueError, IndexError):
            return "dry-run：notify-plan 失敗 %s" % (p.stderr or p.stdout)[:160]
    pre = ["systemd-run", "--user", "--scope", "--collect", "-q"] if os.environ.get("INVOCATION_ID") and shutil.which("systemd-run") and (
        os.environ.get("DBUS_SESSION_BUS_ADDRESS") or os.environ.get("XDG_RUNTIME_DIR")) else []   # 在 systemd 服務裡（心跳）：服務一結束會收掉同 cgroup 的背景程式 → 放進獨立 scope；連不到使用者匯流排時 systemd-run 必失敗 → 照舊直接背景跑
    subprocess.Popen(pre + [sys.executable, sv, "notify-run", *target_args], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return "notify-run 已送出（背景）"


def check_one(r, live, apply, now, act=None):
    apply = apply and not os.environ.get("CHAIN_GUARD_DRY")   # CHAIN_GUARD_DRY=1：全程乾跑（模擬開發端消失用）
    if not apply:
        return _check_one(r, live, False, now, act)
    with _lock(r["id"]):
        cur = load(r["id"])
        return _check_one(cur, live, True, now, act) if cur else None


def _check_one(r, live, apply, now, act):
    res = {"id": r["id"], "acs": r.get("acs"), "label": r.get("label"), "owner": str(r.get("owner"))[:8]}
    if r.get("kind") == "wait":
        if r.get("status") not in ("running", "waiting"):
            return None
        if not r.get("check"):   # 殘缺等待紀錄（無條件可查）：結案為 invalid，不讓整輪 check 崩潰
            r.update(status="invalid", ended=_iso(now))
            apply and _save(r)
            res["state"] = "wait_invalid"
            return res
        ok = subprocess.run(r["check"], shell=True, capture_output=True, timeout=30).returncode == 0
        if ok:
            r.update(status="done", ended=_iso(now))
            apply and _save(r)
            res["state"] = "wait_done"
        elif now > float(r["deadline"]):
            res["state"] = "wait_overdue"
            res["alert"] = _alert(r, "wait_overdue", "等待逾期：%s 的開發端 %s 在等「%s」，期限 %s 已過，條件仍未成立（%s）"
                                  % (r["acs"], res["owner"], r["label"], r.get("deadline_iso"), r["check"]), apply, now, act)
        else:
            res["state"] = "waiting"
        return res
    if r.get("status") not in ("running", "orphan", "idle"):
        return None
    ph = phase(r, now)
    if ph == "ended":
        r.update(status="ended", ended=_iso(now))
        apply and _save(r)
        res["state"] = "ended"
        return res
    if ph in ("drained", "quiet"):
        res.update(state="idle", phase=ph)
        if ph == "quiet" and r.get("log") and Path(r["log"]).exists():
            res["stale_min"] = int((now - Path(r["log"]).stat().st_mtime) / 60)
        if r.get("status") != "idle":   # running→idle：不再要求監看、既有監看由 reap_monitors 收；靜默無收尾事件＝告警一次
            r.update(status="idle", idle_since=_iso(now), idle_phase=ph)
            if apply:
                _save(r)
            if ph == "quiet":
                res["stale_alert"] = _alert(r, "stale", "背景鏈「%s」(%s) log 已 %d 分鐘沒動、程序只剩 sleep，判閒置（不再要求監看）；若應在渲染請查"
                                            % (r["label"], r["acs"], res.get("stale_min", 0)), apply, now, act)
        return res
    if r.get("status") == "idle":   # idle→active：有新事件，恢復 running 並喚起該卡開發端重掛監看
        r.update(status="running", resumed=_iso(now))
        r.pop("idle_phase", None)
        if apply:
            _save(r)
        res["resumed"] = _alert(r, "resume", "背景鏈「%s」(%s) 閒置後又有新事件（%s），請掛 Monitor：%s"
                                % (r["label"], r["acs"], _last_event(r.get("log"))[:60], follow_cmd(r)), apply, now, act)
        if res["resumed"]:
            res["wake"] = _wake(r["acs"], apply, act)
    res["state"] = "running"
    online = owner_live(r.get("owner"), live)
    dev = develop_ccs(r["acs"])
    if dev and owner_live(dev, live) and not ccs_eq(dev, r.get("owner")):
        if apply:
            _adopt(r, dev, now=now)
            _save(r)
        res.update(state="handed_over", to=dev[:8])
        why = "已換代" if online else "已離線"
        res["alert"] = _alert(r, "handover", "背景鏈「%s」(%s) 擁有者 %s %s，移交給在線開發端 %s，須掛監看"
                              % (r["label"], r["acs"], res["owner"], why, dev[:8]), apply, now, act)
    elif not online:
        res["state"] = "orphan"
        if apply:
            r["status"] = "orphan"
            _save(r)
        a = _alert(r, "orphan", "無人看管的背景鏈：「%s」(%s，pid %s) 擁有者 %s 不在線，已喚起該卡開發端接手"
                   % (r["label"], r["acs"], ",".join(map(str, r["pids"])), res["owner"]), apply, now, act)
        res["alert"] = a
        if a:   # 同一條鏈 30 分鐘只喚一次（與告警同節流）
            res["wake"] = _wake(r["acs"], apply, act)
            if not apply and os.environ.get("CHAIN_GUARD_DRY"):
                with open(_dir() / "dry-alerts.ndjson", "a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"ts": _iso(now), "kind": "wake", "id": r["id"], "acs": r["acs"],
                                         "result": res["wake"]}, ensure_ascii=False) + "\n")
    last = max(float(r.get("heartbeat") or 0), Path(r["log"]).stat().st_mtime if r.get("log") and Path(r["log"]).exists() else 0)
    if now - last > float(r.get("stale_s") or STALE_DEFAULT_S):
        res["stale_min"] = int((now - last) / 60)
        res["stale_alert"] = _alert(r, "stale", "背景鏈「%s」(%s) 心跳與 log 已 %d 分鐘沒動，疑似卡住或閒置"
                                    % (r["label"], r["acs"], res["stale_min"]), apply, now, act)
    return res


def check(apply=False, live=None, now=None, act=None, throttle=0):
    now = now or _now()
    stamp = _dir() / "check.stamp"
    if throttle:
        try:
            if now - stamp.stat().st_mtime < throttle:
                return {"throttled": True}
        except OSError:
            pass
        stamp.touch()
    live = live_ccs() if live is None else set(live)
    out = [x for x in (check_one(r, live, apply, now, act) for r in records()) if x]
    res = {"apply": apply, "checked": len(out), "items": out}
    try:   # UntilLaw：盯已結束／閒置鏈的 Claude 監看一律收掉（乾跑只列）
        reaped = reap_monitors(apply and not os.environ.get("CHAIN_GUARD_DRY"), now)
        if reaped:
            res["reaped"] = reaped
    except Exception as e:  # noqa: BLE001
        res["reap_error"] = repr(e)[:160]
    return res


def _tee(stream, log):
    """子程序 stdout+stderr 逐行 tee：寫到本程序 stdout，並 append 進 log（i372：登記的 log 必須真的有內容）。"""
    with open(log, "a", encoding="utf-8", errors="replace") as fh:
        for raw in iter(stream.readline, b""):
            line = raw.decode("utf-8", "replace")
            fh.write(line); fh.flush()
            sys.stdout.write(line); sys.stdout.flush()


def run_wrapped(acs, label, log, owner, cmd, stale, end_mark=None):
    """新鏈入口：登記本包裝程序 pid → 子程序跑指令（有 --log 則輸出 tee 進 log）→ 每 TICK_S 心跳＋本鏈看守（擁有者消失 60 秒內就會被發現）→ 結束標 ended。"""
    tee = None
    if log:
        Path(log).parent.mkdir(parents=True, exist_ok=True)
        Path(log).touch()
        child = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        import threading
        tee = threading.Thread(target=_tee, args=(child.stdout, log), daemon=True)
        tee.start()
    else:
        child = subprocess.Popen(cmd)
    r = register(acs, label, log, owner, [os.getpid(), child.pid], stale, end_mark=end_mark)
    print(r["id"], flush=True)
    while child.poll() is None:
        try:
            child.wait(timeout=TICK_S)
        except subprocess.TimeoutExpired:
            pass
        heartbeat(r["id"])
        try:
            cur = load(r["id"])
            if cur:
                check_one(cur, live_ccs(), True, _now())
                reap_monitors(not os.environ.get("CHAIN_GUARD_DRY"))
        except Exception:  # noqa: BLE001  看守失敗不影響鏈
            pass
    if tee:
        tee.join(timeout=10)
    with _lock(r["id"]):
        cur = load(r["id"]) or r
        cur.update(status="ended", ended=_iso(), rc=child.returncode)
        _save(cur)
    return child.returncode


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("register")
    p.add_argument("--acs", required=True); p.add_argument("--label", required=True); p.add_argument("--log")
    p.add_argument("--pid", type=int, action="append"); p.add_argument("--owner"); p.add_argument("--progress")
    p.add_argument("--stale", type=int, default=STALE_DEFAULT_S); p.add_argument("--end-mark", help="收尾事件正則（預設 END_RE_DEFAULT）")
    p = sub.add_parser("run")
    p.add_argument("--acs", required=True); p.add_argument("--label", required=True); p.add_argument("--log")
    p.add_argument("--owner"); p.add_argument("--stale", type=int, default=STALE_DEFAULT_S); p.add_argument("--end-mark")
    p.add_argument("rest", nargs=argparse.REMAINDER)
    p = sub.add_parser("heartbeat"); p.add_argument("--id", required=True); p.add_argument("--note")
    p = sub.add_parser("wait")
    p.add_argument("--acs", required=True); p.add_argument("--what"); p.add_argument("--check"); p.add_argument("--deadline")
    p.add_argument("--owner")
    p = sub.add_parser("adopt"); p.add_argument("--id"); p.add_argument("--acs"); p.add_argument("--owner")
    p.add_argument("--monitor", action="store_true")
    p = sub.add_parser("attach"); p.add_argument("--id", required=True); p.add_argument("--ccs")
    p = sub.add_parser("mine"); p.add_argument("--ccs")
    p = sub.add_parser("follow"); p.add_argument("--id", required=True); p.add_argument("--grep")
    p = sub.add_parser("reap"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("verdict"); p.add_argument("command", help="Monitor／背景 Bash 指令文字")
    p = sub.add_parser("check"); p.add_argument("--apply", action="store_true"); p.add_argument("--throttle", type=int, default=0)
    p.add_argument("--live-ccs", help="測試用：覆寫在線窗清單（逗號分隔）")
    a = ap.parse_args(argv)
    if a.cmd == "register":
        r = register(a.acs, a.label, a.log, _me(a.owner), a.pid or [os.getppid()], a.stale, a.progress, end_mark=a.end_mark)
        out = r
    elif a.cmd == "run":
        cmd = a.rest[1:] if a.rest[:1] == ["--"] else a.rest
        if not cmd:
            raise SystemExit("run 需要 -- 指令")
        return run_wrapped(a.acs, a.label, a.log, _me(a.owner), cmd, a.stale, a.end_mark)
    elif a.cmd == "heartbeat":
        out = heartbeat(a.id, a.note)
    elif a.cmd == "wait":
        out = wait(a.acs, a.what, a.check, a.deadline, _me(a.owner))
    elif a.cmd == "adopt":
        if not (a.id or a.acs):
            raise SystemExit("adopt 需 --id 或 --acs")
        out = adopt(_me(a.owner), a.id, a.acs, a.monitor)
    elif a.cmd == "attach":
        out = attach(a.id, _me(a.ccs))
    elif a.cmd == "mine":
        out = mine(_me(a.ccs))
    elif a.cmd == "follow":
        return follow(a.id, a.grep)
    elif a.cmd == "reap":
        out = reap_monitors(a.apply)
    elif a.cmd == "verdict":
        v, why = command_verdict(a.command)
        out = {"verdict": v, "why": why}
    else:
        live = [x for x in a.live_ccs.split(",") if x] if a.live_ccs is not None else None
        out = check(a.apply, live, throttle=a.throttle)
    print(json.dumps(out, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    import host_seat
    host_seat.adopt()
    sys.exit(main())
