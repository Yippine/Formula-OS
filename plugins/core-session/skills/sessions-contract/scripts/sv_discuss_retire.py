#!/usr/bin/env python3
"""sv_discuss_retire — DiscussRetireLaw：滿額（O）或已被接手的討論端自動退場（SSOT＝sessions-contract RetireLaw 討論端分支）。

同卡同線舊窗已交接或核對可退，blocked 也要移出清單。狀態 O 免等核對，現任仍有監看則保留。
預設只列計畫。--apply 重查後備份對話，記錄可供 views_clean --restore 的資料，成功才停監看、退登記。
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from sv_state_paths import state_paths

from sv_talk import _open_words, routine, scan  # noqa: F401
from sv_turn_guard import running, stop_guard
from sv_watch import _same_process, keep_why, look

IDLE_MIN = float(os.environ.get("DISCUSS_RETIRE_IDLE_MIN", 10))


def _monitor_dir():
    return state_paths().monitor_root()


def stop_monitors(ccs, apply):
    p = _monitor_dir() / ("%s.json" % ccs)
    try:
        reg = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return ["監看登記讀取失敗"]
    if not isinstance(reg, dict):
        return ["監看登記格式不明"]
    names = [k for k, e in reg.items() if isinstance(e, dict) and e.get("state") == "active"]
    if not apply or not (names or any(isinstance(e, dict) and e.get("ended_pending") for e in reg.values())):
        return names
    from sv_config import xpkg_path
    monitor = xpkg_path("monitor-contract", "scripts/monitor.py")
    if not monitor:
        return ["找不到 monitor.py"]
    try:
        proc = subprocess.run([sys.executable, str(monitor), "retire-window", "--ccs", ccs],
                              capture_output=True, text=True, check=True, timeout=90)
        return json.loads(proc.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return ["監看退場失敗"]


_YOU = r"(?:你|您|使用者|本人)"
# 只用來挑出重點行；能不能關看 _hold（非 O 窗的非例行輸出要先帶走）
ASK_RE = re.compile(r"⊢\s*(?:你|待)|[要請等待由煩需問跟]%s|%s(?:要|得|需要|來|看|按|選|先|只要|決定|自己|可以(?:做|決定|選|裁|看))|待裁|\bD\d+\.\d+|要不要|請|麻煩|回一聲|[？?]" % (_YOU, _YOU))
NO_ASK_RE = re.compile(r"(?:沒有?|無|不用|不必|不需要?|免)(?:急著|什麼|任何|其他|新的|再)*(?:要|需要|需|等)?(?:%s|待裁)" % _YOU)


def asks_in(text):
    """窗的輸出 → 要本人做事或決定的行；「要你做的：」這種標題連同底下到空行為止的項目一起收。"""
    out, under = [], False
    for ln in (x.strip() for x in text.splitlines()):
        hit = any(ASK_RE.search(c) and not NO_ASK_RE.search(c) for c in re.split(r"[，。；]", ln) if c)
        under = bool(ln) and (under or hit and ln.rstrip("*").endswith(("：", ":")))
        if hit or under:
            out.append(ln[:300])
    return out


def _delivered(row, projects):
    """帶走的內容有沒有到本人眼前＝接手的窗在記帳之後真的說過話（人工核對過的直接算）。"""
    if not row.get("to"):
        return True
    target = scan(row["to"], projects)
    said = target["ok"] and target["replied"]
    return bool(said) and said >= dt.datetime.fromisoformat(row["ts"]).timestamp()


def _seat_card(seat):
    """開窗指令 → 討論端的卡；不是討論端或認不出 → None。"""
    if not seat or not seat[0].endswith(("discuss", "chat")):
        return None
    if "hub" not in seat[0]:
        return seat[1] or None
    try:
        from sv_discuss import default_hub_acs  # noqa: WPS433
        return default_hub_acs(seat[1])
    except Exception:  # noqa: BLE001
        return seat[1] or None


def _lane(seat):
    """同一條討論線才算接手：聊天窗、各 topic 各自一條。"""
    return bool(seat and seat[0].endswith("chat")), seat[2] if seat else None


def _marked_o(job):
    from sv_config import name_parse, status_has  # noqa: WPS433
    p = name_parse(job.get("name") or "")
    return bool(p and p[3] and status_has(p[3], "O"))


def _log(acs_dir, row=None):
    """無 row → 讀回全部；有 row → 附加（held 與該窗上一筆同理由則不重記）。"""
    p = Path(acs_dir) / "discuss-retire.ndjson"
    try:
        rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        rows = []
    last = next((r for r in reversed(rows) if row and r.get("ccs") == row["ccs"]), {})
    if row and not (row["action"] == "held" and (last.get("action"), last.get("why")) == ("held", row["why"])):
        with p.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(dict(ts=dt.datetime.now().astimezone().isoformat(timespec="seconds"), **row), ensure_ascii=False) + "\n")
    return rows


def live_ccs(sessions_dir=None):
    """在線窗＝~/.claude/sessions/{pid}.json 且 pid 存活（互動＋背景皆有）→ {sessionId: 開窗 epoch 秒｜None}。"""
    d = Path(sessions_dir or Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "sessions")
    out = {}
    for f in d.glob("*.json"):
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
            if not _same_process(j):
                continue
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if j.get("sessionId"):
            t = j.get("startedAt")
            out[j["sessionId"]] = t / 1000 if isinstance(t, (int, float)) else None
    return out


def _fm_list(text, key):
    m = re.search(r"(?m)^%s:\s*\[(.*)\]\s*$" % key, text)
    return re.findall(r'"([^"]+)"', m.group(1)) if m else []


def _fm_scalar(text, key):
    m = re.search(r'(?m)^%s:[ \t]*"?([^"\n]*)"?\s*$' % key, text)
    v = m.group(1).strip() if m else ""
    return "" if v in ("", "null", "None") else v


def _goal_ended(acs_dir):
    try:
        import goal_ledger
        return goal_ledger.goal_ended(acs_dir)
    except Exception:  # noqa: BLE001
        return None


def _opened_after(started, ended_at):
    """現任窗在目標結束之後才開 → True；時間不明 → True（不收比誤收安全）。"""
    try:
        return started is None or started > dt.datetime.fromisoformat(ended_at).timestamp()
    except (TypeError, ValueError):
        return True


def _wait_reason(c, j, cur, full, gend, live):
    """這個窗暫時不能收的原因；空字串＝可收。"""
    if j and (not j.get("id") or j.get("kind", "background") != "background"):
        return "無法確認背景工作"
    if (c == cur or not cur) and stop_monitors(c, False):
        return "現任仍有監看"
    if c == cur and not full and gend in ("achieved-unconfirmed", "awaiting-decision"):
        return "目標還等本人確認"
    if c not in live and j.get("pid") and Path("/proc/%s" % j["pid"]).exists():
        return "程序仍在，無法確認是否有人開著"
    return "本窗" if c == os.environ.get("CLAUDE_CODE_SESSION_ID") else ""


def plan(acs_dir, jobs, now=None, projects=None, idle_min=IDLE_MIN, only=None, live=None, goal_state=False, acs=None):
    """→ [{ccs, why, hold, asks, last, upto, stop_job…}]（含清單殘留的離線窗）。
    GoalEndLaw（261130 使用者回饋）：中心帳本本卡執行目標已離開 running
    （goal_state 非 None；False＝自查帳本）→ 現任也可退，但目標結束後才開的窗不退。"""
    gend, ended_at = goal_state, None
    if goal_state is False:
        gend, ended_at = _goal_ended(acs_dir) or (None, None)
    now = now or dt.datetime.now().timestamp()
    meta = (Path(acs_dir) / "SESSION.md").read_text(encoding="utf-8")
    cur = _fm_scalar(meta, "discuss_last")
    regs = _fm_list(meta, "discuss_ccs")
    byid = {j.get("sessionId"): j for j in jobs if j.get("sessionId")}
    live = live_ccs() if live is None else live
    ids = set(live) | set(byid)

    def resolve_id(key):
        hits = [x for x in ids if key and x.startswith(key)]
        return hits[0] if len(hits) == 1 else key

    cur = resolve_id(cur)
    regs = [resolve_id(c) for c in regs]
    from sv_discuss import _bound_elsewhere
    acs = acs or Path(acs_dir).name
    lane = _lane(scan(cur, projects)["seat"]) if cur else None
    if goal_state is False and _opened_after(live.get(cur) if isinstance(live, dict) else None, ended_at):
        gend = None
    lost = [c for c, j in byid.items() if c not in regs and (_marked_o(j) or _blocked(j))]
    carries = [r for r in _log(acs_dir) if r.get("action") == "carry"]
    out = []
    for c in dict.fromkeys(regs + lost):
        j = byid.get(c) or {}
        full = _marked_o(j)
        if (only and not c.startswith(only)) or (c not in live and not j):
            continue
        if not full and (cur not in live or (c == cur and not gend)):
            continue
        t = scan(c, projects)
        if _bound_elsewhere(c, acs, acs_dir) or not _ours(t["seat"], acs, lane, c in regs, c == cur or full):
            continue
        why = ("名稱已標 O（滿額）" if full else "執行目標已結束（goal-%s）" % gend if c == cur
               else "已有較新討論端 %s 接手" % cur[:8])
        done = max((r["upto"] for r in carries if r["ccs"] == c and _delivered(r, projects)), default=0)
        wait = _wait_reason(c, j, cur, full, gend, live)
        if j and not wait:
            wait = stop_guard(c, jobs, job=j["id"])
        out.append(_row(c, t, j, why, [o for o in t["outs"] if o[0] > done], now, idle_min, wait, done, c in live))
    return out


def _ours(seat, acs, lane, registered, current):
    """這扇窗還是本卡這條討論線的 → True；已換綁別張卡、轉成開發端或屬於別條線 → False。"""
    if (seat or not registered) and _seat_card(seat) != acs:
        return False
    return current or _lane(seat) == lane


def _row(ccs, t, job, why, outs, now, idle_min, wait, done, online):
    idle, hold = _hold(t, outs, job, now, idle_min, done)
    hold = keep_why(ccs, job.get("name"), now) or hold or wait
    return {"ccs": ccs, "name": job.get("name"), "why": why, "idle": idle, "hold": hold, "asks": [a for _, x in outs for a in asks_in(x)],
            "outs": len(outs), "last": outs[-1][1] if outs else "", "said": t["said"],
            "last_human_min": None if t["human"] is None else round((now - t["human"]) / 60, 1),
            "upto": max((ts for ts, _ in outs), default=None), "stop_job": bool(online and not hold and job.get("id")),
            "rm_job": bool(not hold and job.get("id") and (not online or _marked_o(job) or _blocked(job))),
            "online": online, "transcript": t["path"], "cwd": job.get("cwd"), "job": job.get("id")}


def _blocked(job):
    return job.get("state") == "blocked" or job.get("status") == "waiting"


def _hold(t, left, job, now, idle_min, done):
    """→ (本人是否閒置, 不能關的理由｜"")。"""
    idle = t["human"] is None or (now - t["human"]) >= idle_min * 60
    if not t["ok"]:
        return idle, "讀不到或讀不懂對話檔"
    if not idle:
        return idle, "本人 %g 分內打過字" % idle_min
    if running(job):
        return idle, "正在寫"
    if t["tool"]:
        return idle, "有工具還沒跑完或在等本人核可"
    if not _marked_o(job):
        if _blocked(job) and not done:
            return idle, "停在等本人回應"
        if left:
            return idle, "本人最後打字後的輸出還沒帶到新窗"
    return idle, _dirty(job)


def _dirty(job):
    """工作目錄是獨立 worktree 且有未 commit 內容 → 說明；否則 ""。"""
    if not job.get("id"):
        return ""
    from sv_pins import git_uncommitted, worktree_of  # noqa: WPS433
    bad = (git_uncommitted(p) for p in filter(None, (job.get("cwd"), worktree_of(job["id"]))))
    return next((why for ok, why in bad if not ok), "")


@contextmanager
def recoverable(job, path):
    """先驗副本與還原索引。原檔被刪時補回，若被改寫則保留副本供核對。"""
    import sv_notify_plan as notify
    log = notify.VIEWS_CLEAN_LOG
    path = Path(path)
    original = path.read_bytes()
    if not original or path.stem != job["sessionId"]:
        raise ValueError("對話檔不符")
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", suffix=".bak", delete=False) as f:
        backup = Path(f.name)
        f.write(original)
        f.flush()
        os.fsync(f.fileno())
    try:
        if backup.read_bytes() != original:
            raise ValueError("對話備份核對失敗")
        record = {k: job.get(k) for k in ("id", "sessionId", "cwd", "name")}
        record.update(ts=dt.datetime.now().astimezone().isoformat(), result="prepared", transcript=str(path), backup=str(backup))
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        restored = notify.views_clean_job(job["sessionId"])
        if not restored or any(restored.get(k) != record[k] for k in ("id", "sessionId", "name", "cwd")):
            raise ValueError("讀不回還原紀錄")
        if path.read_bytes() != original:
            raise ValueError("對話檔已更新")
        yield
    finally:
        if not path.exists():
            os.link(backup, path)
        if not path.read_bytes().startswith(original):
            raise ValueError("對話檔已變動，備份保留於 %s" % backup)
        backup.unlink()


def _verified(r, recheck):
    current = recheck(r)
    if not current or current["hold"] or current["name"] != r["name"] or current["transcript"] != r["transcript"]:
        raise ValueError((current or {}).get("hold") or "移出前視窗狀態已變")
    return current


def _close(r, invoke, recheck, kw):
    import sv_notify_plan as notify
    sid = r["ccs"]
    job = dict(id=r["job"], sessionId=sid, name=r["name"], cwd=r["cwd"])
    with recoverable(job, r["transcript"]):
        why = keep_why(sid, r["name"], kw.get("now"))
        if why:
            raise ValueError(why)
        if r["stop_job"]:
            _verified(r, recheck)
            rc, out, err = invoke(["stop", r["job"]])
            r["stopped"] = rc == 0
            if rc:
                raise ValueError((err or out).strip()[:200])
        if not r["rm_job"]:
            return
        current = _verified(r, recheck)
        if kw.get("live") is None and current["online"]:
            raise ValueError("程序仍在")
        r["stale_registry"] = notify.clear_stale_registry(sid)
        rc, out, err = invoke(["rm", r["job"]])
        r["removed"] = rc == 0
        if rc:
            raise ValueError("rm 失敗：" + (err or out).strip()[:200])


def run(acs, acs_dir, apply=False, jobs=None, run_claude=None, mode_off=None, refresh=None, **kw):
    """refresh＝重抓窗清單（關每扇窗前用）；只給 jobs 則沿用該份。"""
    if jobs is None:
        from sv_config import agents_json  # noqa: WPS433
        refresh = refresh or agents_json
        try:
            jobs = refresh()
        except Exception as e:  # noqa: BLE001 — 看不到窗清單就關不了窗；先退登記會讓窗再也找不回來
            return {"acs": acs, "apply": bool(apply), "retired": [], "result": "錯誤", "note": str(e)[:200]}
    def recheck(row):
        again = plan(acs_dir, refresh() if refresh else jobs, acs=acs, **dict(kw, only=row["ccs"]))
        return next((x for x in again if x["ccs"] == row["ccs"] and x["job"] == row["job"]), None)

    rows = plan(acs_dir, jobs, acs=acs, **kw)
    for i, r in enumerate(rows):
        r["monitors"] = stop_monitors(r["ccs"], False)
        if not apply:
            continue
        if not r["hold"]:   # 前面的窗可能關了很久：動手前重查這一扇
            gone = "關窗前已不符合條件"
            try:
                match = recheck(r)
            except Exception as x:  # noqa: BLE001 — 看不清現況就不關
                match, gone = None, "關窗前重查失敗：%s" % str(x)[:200]
            rows[i] = r = dict(match or dict(r, hold=gone, stop_job=False, rm_job=False), monitors=r["monitors"])
        watch = look(r["ccs"])[0]
        if r["stop_job"] or r["rm_job"]:
            if run_claude is None:
                from sv_config import run_claude
            try:
                _close(r, run_claude, recheck, kw)
            except Exception as x:  # 重查、備份、stop 或 rm 失敗都保留登記
                r["hold"] = "關窗失敗：%s" % str(x)[:300]
        if not r["hold"]:
            stop_monitors(r["ccs"], True)
            if mode_off is None:
                from sv_discuss import mode_off  # noqa: WPS433
            r["mode_off"] = mode_off(r["ccs"], acs, apply=True).get("discuss_removed")
        _log(acs_dir, {"acs": acs, "ccs": r["ccs"], "name": r["name"], "action": "held" if r["hold"] else "closed" if r.get("stopped") or r.get("removed") else "unregistered", "why": r["hold"] or r["why"], "watch": watch,
                       **({"asks": r["asks"][-20:]} if r["asks"] and not r["hold"] and _marked_o(r) else {})})
    return {"acs": acs, "apply": bool(apply), "retired": rows, "result": "ok"}


LAST_MAX, SAID_LEN = 3000, 1000


def reviewed(acs_dir, ccs, upto, source):
    """舊窗到 upto 為止的輸出已有人核對過 → 視同帶走。"""
    _log(acs_dir, {"ccs": ccs, "action": "carry", "why": "已核對：%s" % source, "upto": float(upto)})


def carry(acs_dir, ccs, out, jobs, **kw):
    """新討論端進場：同卡舊窗在本人最後打字後的輸出帶進進場 JSON，並記帳（之後舊窗才可關）。"""
    import sv_notify_plan as notify
    # 清單已移出的舊討論端（views-clean）也要讀得到，否則它最後問本人的話帶不到新窗
    listed = {j.get("sessionId") for j in jobs}
    regs = _fm_list((Path(acs_dir) / "SESSION.md").read_text(encoding="utf-8"), "discuss_ccs")
    gone = [notify.views_clean_job(c) for c in regs if c not in listed and c != ccs]
    jobs = list(jobs) + [j for j in gone if j and j["sessionId"] not in listed]
    old = [r for r in plan(acs_dir, jobs, goal_state=None, **kw) if r["outs"] and r["ccs"] != ccs]
    if not old:
        return
    out["old_windows"] = []
    for r in old:
        w = {"ccs": r["ccs"], "said": [x[:SAID_LEN] for x in r["said"]], "asks": r["asks"][-20:], "last": r["last"][-LAST_MAX:]}
        cut = [t for n, t in ((r["outs"] - 1, "另有 %d 則較早的輸出只挑出 asks"), (len(r["asks"]) - 20, "asks 另有 %d 行沒列"),
                              (len(r["last"]) - LAST_MAX, "last 開頭略去 %d 字"),
                              (sum(len(x) > SAID_LEN for x in r["said"]), "said 有 %d 則只留開頭")) if n > 0 for t in (t % n,)]
        if cut:
            w["omitted"] = "；".join(cut) + "。原文：~/.claude/projects/*/%s.jsonl" % r["ccs"]
        out["old_windows"].append(w)
    out["next"] = "；".join(filter(None, ("舊討論端在使用者最後一次打字後還說過這些（old_windows：said＝使用者最後幾則原話、last＝最後一則全文、asks＝挑出的待辦行，可能沒挑全）："
                                         "先核對 said 有沒有都得到答覆、哪些已處理，沒處理的用白話告訴使用者，未標 O 的舊窗會等你對使用者說過話才關", out.get("next"))))
    for r in old:
        _log(acs_dir, {"ccs": r["ccs"], "action": "carry", "why": "帶到 %s" % ccs[:8], "to": ccs, "upto": r["upto"], "asks": r["asks"], "last": r["last"]})


def sweep(apply=False, jobs=None, live=None, projects=None, resolve=None, **kw):
    """掃描在線窗及清單殘留的 O／blocked 討論端，每卡一次。"""
    if resolve is None:
        from sv_notify_state import acs_dir_of  # noqa: WPS433
        resolve = lambda a: acs_dir_of(a)[0::2]  # noqa: E731
    if jobs is None:
        from sv_config import agents_json  # noqa: WPS433
        jobs = agents_json()
        kw.setdefault("refresh", agents_json)
    cards = []
    ids = set(live_ccs() if live is None else live)
    ids.update(j["sessionId"] for j in jobs if j.get("sessionId") and (_marked_o(j) or _blocked(j)))
    for a in sorted({c for c in (_seat_card(scan(x, projects)["seat"]) for x in ids) if c}):
        try:
            d, acs = resolve(a)
            res = run(acs, d, apply=apply, jobs=jobs, live=live, projects=projects, goal_state=None, **kw)
            cards += [res] if res["retired"] else []
        except Exception as e:  # noqa: BLE001 — 一張卡出錯不擋其他卡
            cards.append({"acs": a, "result": "錯誤", "note": str(e)[:200]})
    return {"apply": bool(apply), "cards": cards, "result": "ok"}


def cmd_discuss_retire(args):
    if args.all:
        try:
            res = sweep(apply=args.apply, idle_min=args.idle_min)
        except Exception as e:  # noqa: BLE001
            res = {"cards": [], "result": "錯誤", "note": str(e)}
    elif args.acs:
        from sv_notify_state import acs_dir_of  # noqa: WPS433
        acs_dir, _, acs, _ = acs_dir_of(args.acs)
        if args.reviewed:
            if not (args.ccs and args.upto):
                print(json.dumps({"result": "錯誤", "note": "--reviewed 要同時給 --ccs 與 --upto（乾跑列的 upto）"}, ensure_ascii=False))
                return 2
            from sv_config import agents_json
            ids = set(live_ccs()) | {j["sessionId"] for j in agents_json() if j.get("sessionId")}
            hit = [c for c in ids if c.startswith(args.ccs)]
            if args.apply and len(hit) == 1:
                reviewed(acs_dir, hit[0], args.upto, args.reviewed)
            print(json.dumps({"result": "ok" if len(hit) == 1 else "錯誤", "ccs": hit, "apply": args.apply}, ensure_ascii=False))
            return 0 if len(hit) == 1 else 2
        res = run(acs, acs_dir, apply=args.apply, only=args.ccs, idle_min=args.idle_min)
    else:
        res = {"result": "錯誤", "note": "請給 ACS 名稱或 --all"}
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res["result"] == "ok" else 2


def register(sub):
    p = sub.add_parser("discuss-retire", help="DiscussRetireLaw：舊討論端停監看、關窗、退登記；不能關的列原因 hold（預設 dry-run）")
    p.add_argument("acs", nargs="?")
    p.add_argument("--all", action="store_true", help="掃在線窗與離線 O／blocked 窗所屬的卡")
    p.add_argument("--ccs", help="只處理此 ccs（前綴）")
    p.add_argument("--reviewed", metavar="來源", help="這扇舊窗的輸出已核對過（配 --ccs、--upto）；只記帳不關窗")
    p.add_argument("--upto", type=float, help="核對到哪裡＝乾跑列的 upto")
    p.add_argument("--idle-min", type=float, default=IDLE_MIN)
    p.add_argument("--apply", action="store_true")
    p.set_defaults(fn=cmd_discuss_retire)


def kick(acs, cwd=None):
    """背景掃一次（discuss-enter／discuss-successor 收尾呼叫；不阻塞；結果記 discuss-retire.ndjson）。"""
    import sys
    try:
        subprocess.Popen([sys.executable, str(Path(__file__).resolve().parent / "session_views.py"), "discuss-retire", acs, "--apply"],
                         cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError:
        pass
