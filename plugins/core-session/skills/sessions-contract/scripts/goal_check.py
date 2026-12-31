"""goal_check.py — goal_ledger 子模組：執行目標的驗收判準（GoalCheckLaw；SSOT＝references/goal-ledger.formula.md 第六節）。

由 goal_ledger.main 延遲載入並分派；CLI 一律走 `goal_ledger.py {子命令}`，本檔不單獨執行。
  check-set {acs} --cmd 指令 [--dir pass|max|min] [--target X] [--file P]… [--no-lock P]… [--timeout 秒]
            [--res light｜auto｜class=…,mem=6G,vram=15G｜all,host=…,cpu=4] [--why …] --apply
  check-run {acs} [--queue 秒]                               唯讀：實跑一次，印 {state, value, rank, met, head, clean}
規則：
  R1 判準＝一條指令＋方向：pass 看離開碼（0＝過）；max／min 看輸出最後一個非空行，須為 `SCORE: 數字`，必附 --target
  R2 鎖定：判準引用的檔（指令內出現的路徑＋--file）記雜湊；改了 → state=changed，不跑、不計分
     指令直接執行「正要改的成果檔」→ 用 --no-lock 排除它（評分檔仍要鎖），否則一改成果就被判竄改
  R3 第一次誰都可設；已有判準後，本卡開發端不可改（自己改考題），由討論端或中心帶 --why 重設
  R4 在哪跑：本卡保留的施工 worktree（最後提交者）≻ repo 根；監督端與收工閘都實跑，不採信自報
     repo 根由帳本條目的 repo 決定，不看呼叫者 cwd（.ai-core 多為指向家目錄的連結，用它的上層會跑到家目錄）；找不到 git repo → broken
  R5 重活（起服務、瀏覽器、顯卡、影音）先取得資源閘租約才跑，排隊不算逾時；排太久 → state=queued＝還沒評分（goal_exec.py）
"""
import hashlib
import math
import os
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import goal_exec as gx  # noqa: E402
import goal_ledger as gl  # noqa: E402
import session_views as sv  # noqa: E402

CMDS = ("check-set", "check-run")
DIRS = ("pass", "max", "min")
TIMEOUT_DFLT, TIMEOUT_MAX = 90, 200   # 收工時同步實跑：預設要短於 Bash 工具的 120 秒；監看閘整體上限 300 秒（monitor.py GATE_TIMEOUT_S）
DIR_FILES_MAX = 500
SCORE_RE = re.compile(r"^\s*SCORE\s*[:：]\s*(-?\d+(?:\.\d+)?)\s*$")


def repo_root(loc, root):
    """R4：帳本條目的 repo → 專案目錄；退回 root（.ai-core）的上層；都不是 git repo 根 → RuntimeError。"""
    from sv_relay_own import _git
    base = sv.repos_dir()
    for d in ([Path(base) / str(loc["repo"])] if base and loc.get("repo") else []) + [Path(root).parent]:
        d = d.resolve()
        if d.is_dir() and _git(str(d), "rev-parse", "--show-toplevel") == str(d):
            return d
    raise RuntimeError("找不到 %s 的 git repo 目錄，判準沒有地方可跑" % loc["key"])


def workdir(loc, root):
    """R4 → 執行目錄。loc＝帳本定位；root＝repo 的 .ai-core。"""
    from sv_relay_own import _git, worktree_paths
    repo = repo_root(loc, root)
    wts = worktree_paths(loc["acs"], repo)
    return Path(max(wts, key=lambda p: int(_git(p, "show", "-s", "--format=%ct", "HEAD") or 0))) if wts else repo


def _digest(p):
    """檔 → 內容雜湊；目錄 → 底下檔名＋內容（略過快取與隱藏檔）；不存在 → None。"""
    if p.is_file():
        return hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    if not p.is_dir():
        return None
    fs = sorted(f for f in p.rglob("*") if f.is_file() and not any(
        x == "__pycache__" or x.startswith(".") for x in f.relative_to(p).parts))
    if len(fs) > DIR_FILES_MAX:
        raise ValueError("%s 檔案太多（%d），改指到實際評分的檔" % (p, len(fs)))
    h = hashlib.sha256()
    for f in fs:
        h.update(str(f.relative_to(p)).encode() + b"\0" + hashlib.sha256(f.read_bytes()).digest())
    return h.hexdigest()[:16]


def _refs(cmd, cwd):
    """指令裡出現、且真的存在於 cwd 之下的路徑（pytest 的 檔::測試 取檔）。"""
    try:
        toks = shlex.split(cmd)
    except ValueError as e:
        raise ValueError("指令解析失敗：%s" % e)
    out = []
    for t in toks:
        t = t.rstrip(";|&").split("::", 1)[0]
        t = t.split("=", 1)[1] if t.startswith("-") and "=" in t else t
        if t and not t.startswith("-") and not os.path.isabs(t) and os.path.normpath(t) not in (".", "..") and (cwd / t).exists():
            out.append(os.path.normpath(t))
    return out


def check_id(c):
    raw = repr([c.get(k) for k in ("cmd", "dir", "target")] + sorted((c.get("files") or {}).items()))
    return hashlib.sha256(raw.encode()).hexdigest()[:12]


def build(cmd, direction, target, files, no_lock, timeout, cwd, res=None):
    """驗參數＋鎖檔 → (判準, 不鎖的檔)。目標判準與項目驗收（item_check.py）共用。"""
    cmd = (cmd or "").strip()
    if not cmd:
        raise ValueError("--cmd 不可為空")
    if (direction == "pass") != (target is None):
        raise ValueError("max／min 必附 --target；pass 不收 --target")
    if not 0 < timeout <= TIMEOUT_MAX:
        raise ValueError("--timeout 要在 1–%d 秒；太久的測試改挑能代表成果的子集" % TIMEOUT_MAX)
    lock, refs, free = {}, _refs(cmd, cwd), set(map(os.path.normpath, no_lock))
    both = free & set(map(os.path.normpath, files))
    if both:
        raise ValueError("同一個檔不能又 --file 又 --no-lock：%s" % "、".join(sorted(both)))
    if free - set(refs):
        raise ValueError("--no-lock 只收指令引用到的檔：%s" % "、".join(sorted(free - set(refs))))
    for f in dict.fromkeys([*(x for x in refs if x not in free), *map(os.path.normpath, files)]):
        lock[f] = _digest(cwd / f)
        if lock[f] is None:
            raise ValueError("找不到要鎖的檔：%s（在 %s）" % (f, cwd))
    c = {"cmd": cmd, "dir": direction, "target": target, "files": lock, "timeout": timeout}
    if res and res.strip() != "auto":   # auto＝不申報，改回自動判定
        gx.parse_res(res)
        c["res"] = res.strip()   # 不進 check_id：改申報不使既有分數作廢
    return c, sorted(free)


def load_of(c, cwd):
    """給設定者看的一行：判成輕或重、依據、收工要多等多久。"""
    cut = []
    res, why = gx.classify(c, cwd, cut)
    note = "；掃描沒掃完（%s）" % "、".join(dict.fromkeys(cut)) if cut else ""
    if res is None:
        if cut:
            return "輕活，直接跑" + note + "，不確定是不是重活 → 用 --res 宣告"
        return "輕活，直接跑" + ("（%s）" % why if why else "；其實會起服務或吃顯卡 → 用 --res 宣告")
    return "重活，先排資源閘（%s；申報 %s）%s" % (why, "、".join("%s=%s" % kv for kv in res.items()),
                                      note + ("" if c.get("res") else "；不對就用 --res 宣告"))


def set_check(acs, cmd, direction="pass", target=None, files=(), timeout=TIMEOUT_DFLT, why=None, apply=False, ccs=None, no_lock=(), res=None):
    acs_dir, _, _, root = sv.acs_dir_of(acs)
    loc = gl.locate(acs_dir)
    if not loc:
        raise RuntimeError("找不到 %s 所屬中心（hub_ledger: none）" % acs)
    cwd = workdir(loc, root)
    c, free = build(cmd, direction, target, files, no_lock, timeout, cwd, res)
    cmd, lock = c["cmd"], c["files"]
    if free:
        c["no_lock"] = free   # 監督端看得到哪個檔沒鎖
    with gl._Locked(loc["path"], apply, loc) as L:
        e = L.data["entries"].get(loc["key"])
        if not (e and e.get("state")):
            raise RuntimeError("%s 沒有進行中的執行目標（先 bind）" % loc["key"])
        old = e.get("check")
        if (res or "").strip() != "auto" and old and old.get("cmd") == cmd and old.get("res"):
            c.setdefault("res", old["res"])   # 同一條指令沒帶 --res＝沿用申報
        if old and check_id(old) == check_id(c) and old.get("timeout") == timeout and c.get("res") == old.get("res"):
            return {"result": "kept", "check": old}
        if old and apply and not gl.goal_guard.can_reset(acs_dir, loc, ccs):
            return {"result": "refused", "why": "判準已鎖定，開發端不可自己改；由本卡討論端、所屬正式中心最新討論端或中心開發端核過理由後重設"}
        if old and not why:
            raise ValueError("重設判準必附 --why")
        c.update(by=gl._by(), ts=gl._now())
        e.pop("check_exempt", None)
        e["check"], e["updated"] = c, gl._now()
        e.setdefault("history", []).append({
            "ts": gl._now(), "from": e["state"], "to": e["state"], "by": gl._by(),
            "why": "判準%s：%s%s" % ("重設" if old else "設定", cmd[:120], ("｜不鎖：%s" % "、".join(free) if free else "") + ("｜" + why if why else ""))})
        e["history"] = e["history"][-gl.HISTORY_MAX:]
        L.dirty = True
    load = load_of(c, cwd)
    wait = 0
    if load.startswith("重活"):   # 收工同步實跑：排隊＋評分＋收尾都算在 Bash 逾時裡
        wait = math.ceil(timeout + gx.queue_s() + gx.TERM_GRACE_S + gx.KILL_WAIT_S)
    elif timeout > TIMEOUT_DFLT:
        wait = timeout + 60
    hints = (["已鎖：%s；其中若有正要改的成果檔，改用 --no-lock 排除" % "、".join(lock)] if lock else
             ["沒有鎖到任何檔，評分程式不受保護；有的話用 --file 補上"]) + (
        ["收工標達成時會同步實跑，develop-close 的 Bash timeout 要設到 %d 秒以上" % wait] if wait else [])
    return {"result": "ok" if apply else "dry-run", "check": c, "cwd": str(cwd), "load": load, "hint": "；".join(hints) or None}


def _exec(cmd, cwd, timeout):
    """不經資源閘直接跑 → (離開碼｜None＝逾時, 輸出)。"""
    return gx.execute(cmd, cwd, timeout)[:2]


def run(c, cwd, queue=None):
    """實跑判準 → {state: ok｜changed｜broken｜queued（還沒評分）, id, value, rank（越大越好）, met, head, clean, why}。"""
    from sv_relay_own import _git
    cwd = Path(cwd)
    out = {"id": check_id(c), "state": "ok", "value": None, "rank": None, "met": False, "cwd": str(cwd),
           "head": (_git(str(cwd), "rev-parse", "HEAD") or "")[:12],
           "clean": _git(str(cwd), "status", "--porcelain", "--untracked-files=no") == ""}
    bad = [f for f, h in (c.get("files") or {}).items() if _digest(cwd / f) != h]
    if bad:
        return dict(out, state="changed", why="評分檔被改：%s" % "、".join(sorted(bad)))
    rc, txt, unscored = gx.execute(c["cmd"], cwd, c.get("timeout") or TIMEOUT_DFLT, gx.classify(c, cwd)[0], queue, "goal-check:" + out["id"])
    if unscored:
        return dict(out, state="queued", why=unscored)
    if rc is None:
        return dict(out, state="broken", why="逾時 %s 秒" % c.get("timeout"))
    if c["dir"] == "pass":
        if rc in (126, 127):
            return dict(out, state="broken", why="指令跑不起來（離開碼 %d）" % rc)
        v = int(rc == 0)
        return dict(out, value=v, rank=v, met=bool(v), tail=txt[-300:] if rc else "")
    m = SCORE_RE.fullmatch(txt.rstrip().rsplit("\n", 1)[-1])
    if rc or not m:
        return dict(out, state="broken", why="離開碼 %d、%s" % (rc, "有分數但指令失敗" if m else "最後一個非空行須為 SCORE: 數字"),
                    tail=txt[-300:])
    v, sgn = float(m.group(1)), 1 if c["dir"] == "max" else -1
    return dict(out, value=v, rank=v * sgn, met=v * sgn >= c["target"] * sgn)


def _run_at(c, loc, root, queue=None):
    """定位＋實跑；找不到目錄、鎖定目錄讀不了 → broken（附原因），不當成過。"""
    try:
        return run(c, workdir(loc, root), queue)
    except (OSError, RuntimeError, ValueError) as e:
        return {"id": check_id(c), "state": "broken", "value": None, "rank": None, "met": False, "cwd": None, "head": "", "clean": False,
                "why": str(e)}


def run_for(acs, queue=None):
    """→ 判準結果；沒有進行中目標或沒設判準 → {state: none}。"""
    acs_dir, _, _, root = sv.acs_dir_of(acs)
    loc, e = gl.entry_of(acs_dir)
    c = (e or {}).get("check")
    if not c or e.get("archived"):
        return {"state": "none"}
    return dict(_run_at(c, loc, root, queue), **({"no_lock": c["no_lock"]} if c.get("no_lock") else {}))


def achieve_gate(acs_dir, loc=None, data=None):
    """標「達成」前實跑判準：沒過 → 錯誤訊息；沒設判準或過了 → None。"""
    if data is None:
        loc, e = gl.entry_of(acs_dir)
    else:
        e = data["entries"].get(loc["key"])
    c = (e or {}).get("check")
    if c is None or e.get("archived") or gl.is_standing(acs_dir, data):   # 常設型清空只記子目標
        return None
    r = _run_at(c, loc, sv.acs_dir_of(loc["key"])[3])
    if r["state"] == "ok" and r["met"] is True:
        return None
    if r["state"] == "queued":
        return ("GoalCheckGate：驗收判準還沒評分，暫時不能標達成（%s）。不是沒過，不必改成果；等機器空一點再收工，"
                "或設 GOAL_CHECK_QUEUE_S=秒數 等久一點（Bash timeout 要跟著加長）%s。判準：%s"
                % (r["why"], "" if c.get("res") else "；其實只讀檔、不吃資源 → 請討論端用 check-set --res light --why 重設", c["cmd"]))
    if r["state"] != "ok":
        return "GoalCheckGate：驗收執行錯誤（%s）%s" % (r["state"], r.get("why", ""))
    got = r.get("why") or ("沒過" if c["dir"] == "pass" else "現值 %s、目標 %s" % (r["value"], c["target"]))
    return ("GoalCheckGate：驗收判準未達（%s），不可標達成。判準：%s｜在 %s 實跑。繼續做就改寫「+ goal: 維持」；"
            "判準本身不對 → 請討論端 check-set 重設" % (got, c["cmd"], r["cwd"] or "（無）"))


def set_exemption(acs, reason, apply=False):
    """記錄這個目標不能評分的理由。已有評分指令時仍依原判準。"""
    reason = reason.strip()
    if not reason:
        raise ValueError("--unscorable 必附非空理由")
    acs_dir = sv.acs_dir_of(acs)[0]
    loc = gl.locate(acs_dir)
    if not loc:
        raise RuntimeError("找不到 %s 所屬中心（hub_ledger: none）" % acs)
    with gl._Locked(loc["path"], apply, loc) as L:
        e = L.data["entries"].get(loc["key"])
        if not (e and e.get("state")):
            raise RuntimeError("%s 沒有進行中的執行目標（先 bind）" % loc["key"])
        if e.get("check"):
            raise ValueError("已有評分指令，請依既有判準評分")
        if e.get("check_exempt") != reason:
            e.update(check_exempt=reason, updated=gl._now())
            L.dirty = True
    return {"result": "ok" if apply else "dry-run", "check_exempt": reason}


def add_parsers(sub):
    p = sub.add_parser("check-set"); p.add_argument("acs")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--cmd", dest="check_cmd")
    mode.add_argument("--unscorable", metavar="理由", help="無法用指令評分時記錄理由")
    p.add_argument("--dir", choices=DIRS, default="pass"); p.add_argument("--target", type=float)
    p.add_argument("--file", action="append", default=[]); p.add_argument("--no-lock", action="append", default=[])
    p.add_argument("--timeout", type=int, default=TIMEOUT_DFLT)
    p.add_argument("--res", help="light＝只讀檔不排隊；auto＝改回自動判定；或 class=…,mem=6G,vram=15G｜all,host=…,cpu=4")
    p.add_argument("--why"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("check-run"); p.add_argument("acs"); p.add_argument("--queue", type=float, help="重活最多排隊幾秒")


def cli(a):
    if a.cmd == "check-run":
        return dict(run_for(a.acs, a.queue), result="ok")
    if a.unscorable is not None:
        return set_exemption(a.acs, a.unscorable, a.apply)
    return set_check(a.acs, a.check_cmd, a.dir, a.target, a.file, a.timeout, a.why, a.apply,
                     os.environ.get("CLAUDE_CODE_SESSION_ID"), a.no_lock, a.res)
