#!/usr/bin/env python3
"""resgate_windows：現場盤點每個 Claude Code 視窗的子代理、背景指令、監看、背景鏈，以及脫離視窗的程序與計時器，附記憶體／CPU。

事實來源＝程序表＋各登記檔，每次現算、不另存帳（存檔會漂移）；watch 每 windows_interval 秒算一次，摘要進取樣紀錄與 light.json 的 cc，明細 {sd}/windows.json。
歸屬：視窗行程的子孫 → 該窗；不是子孫但環境變數 CLAUDE_CODE_SESSION_ID 指到某窗 → 該窗的「脫離程序」（該窗已關＝無主）；其餘看 systemd 單位。
只讀 environ 的這一個變數，不輸出其他環境變數。只支援 Linux／WSL（其他平台回空）。"""
from __future__ import annotations

import contextlib
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from resgate_core import fmt_size  # noqa: E402
import state_paths  # noqa: E402  同屬 core-foundation

SID = b"CLAUDE_CODE_SESSION_ID="
HZ, PAGE = (os.sysconf("SC_CLK_TCK"), os.sysconf("SC_PAGE_SIZE")) if hasattr(os, "sysconf") else (100, 4096)
_PREV = {}   # watch 行程內上一輪的 {pid: (起始 tick, cpu tick)}＋時間


def _read(p, mode="r"):
    try:
        with open(p, mode, **({} if "b" in mode else {"encoding": "utf-8", "errors": "replace"})) as f:
            return f.read()
    except OSError:
        return b"" if "b" in mode else ""


def _json(p):
    try:
        return json.loads(_read(p))
    except ValueError:
        return {}


def scan(proc="/proc", uid=None):
    """→ {pid: {ppid, rss, cpu(tick), start(tick), cmd, sid, unit}}，只收本使用者的行程。"""
    uid = os.getuid() if uid is None else uid
    out = {}
    for d in Path(proc).iterdir():
        if not d.name.isdigit():
            continue
        try:
            if d.stat().st_uid != uid:
                continue
        except OSError:
            continue
        head, _, rest = _read(d / "stat").rpartition(")")
        f = rest.split()
        if len(f) < 22:
            continue
        cmd = _read(d / "cmdline", "rb").replace(b"\0", b" ").decode("utf-8", "replace").strip()
        sid = next((x[len(SID):].decode("ascii", "replace") for x in _read(d / "environ", "rb").split(b"\0") if x.startswith(SID)), "")
        unit = _read(d / "cgroup").strip().rsplit("/", 1)[-1]
        out[int(d.name)] = {"ppid": int(f[1]), "rss": int(f[21]) * PAGE, "cpu": int(f[11]) + int(f[12]), "start": int(f[19]),
                            "cmd": cmd or head.partition("(")[2], "sid": sid, "unit": unit if unit.endswith((".service", ".scope")) else ""}
    return out


def live_windows(procs, home):
    """~/.claude/sessions/{pid}.json 且行程仍是登記時那一個（起始 tick 相同，防 pid 重用）→ {pid: 登記}。"""
    out = {}
    for f in (Path(home) / "sessions").glob("*.json"):
        d = _json(f)
        p = procs.get(d.get("pid"))
        if p and d.get("sessionId") and str(d.get("procStart") or p["start"]) == str(p["start"]):
            out[d["pid"]] = d
    return out


def _owner(pid, procs, wins, memo):
    """沿父行程往上找最近的視窗 pid｜None。"""
    chain, cur = [], pid
    while cur in procs and cur not in memo:
        if cur in wins:
            memo[cur] = cur
            break
        chain.append(cur)
        cur = procs[cur]["ppid"]
        if cur in chain:
            break
    r = memo.get(cur)
    memo.update({p: r for p in chain})
    return r


def _cpu(procs, prev, dt):
    """→ {pid: 核數}；兩次掃描間的差，新行程以全部累計算。"""
    if not dt:
        return {}
    return {p: max(0, v["cpu"] - (prev[p][1] if p in prev and prev[p][0] == v["start"] else 0)) / HZ / dt for p, v in procs.items()}


def _registered(home, sid):
    """登記面：子代理／背景指令（job state 的 fan）、監看（monitor 登記簿）。"""
    fan = Counter(x.get("kind") for x in _json(Path(home) / "jobs" / sid[:8] / "state.json").get("fan") or [])
    name = f"{sid}.json"
    primary = state_paths.monitor_root() / name
    legacy = state_paths.monitor_root(config_dir=home) / name
    books = _json(primary) if primary == legacy else {**_json(legacy), **_json(primary)}
    mons = [k for k, v in books.items()
            if isinstance(v, dict) and v.get("state") == "active"]
    return fan["agent"], fan["shell"], mons


def _chains(home):
    out = {}
    base = state_paths.chain_root(home) / "chains"
    for f in base.glob("*.json"):
        d = _json(f)
        out.setdefault(str(d.get("owner_ccs") or d.get("owner") or "")[:8], []).append((d.get("label") or f.stem, d.get("pids") or []))
    return out


def _short(cmd):
    """只留程式名＋腳本檔名（或 -m 模組）：參數可能帶金鑰，不進 windows.json 也不印出。"""
    a = cmd.split()
    if not a:
        return ""
    name = os.path.basename(a[0])
    if "=" in name or "@" in name:
        return "（未命名）"
    for i, x in enumerate(a[1:8], 1):
        if x == "-m" and i + 1 < len(a) and name.startswith("python"):   # 其他程式的 -m 可能是訊息或密碼
            return f"{name} -m {a[i + 1]}"[:80]
        if re.fullmatch(r"[^=@:?&]+\.(py|sh|js|mjs|cjs|ts)", x):
            return f"{name} {os.path.basename(x)}"[:80]
    return name[:80]


def build(procs, wins, cpu, home, tickets=()):
    """純組裝（測試入口）→ {windows[], detached[], totals}。detached＝不在任何視窗之下、但由視窗開出或屬於使用者服務者，按擁有者＋單位合併。"""
    memo, by, det = {}, {}, {}
    sids = {d["sessionId"]: d for d in wins.values()}
    for pid in procs:
        o = _owner(pid, procs, wins, memo)
        if o:
            by.setdefault(o, []).append(pid)
            continue
        p = procs[pid]
        if p["sid"] or (p["unit"].endswith(".service") and not p["unit"].startswith(("user@", "init"))):
            det.setdefault((p["sid"], p["unit"]), []).append(pid)
    held = {t.get("child_pid") for t in tickets if t.get("status") == "running"} | {t.get("pid") for t in tickets if t.get("status") == "running"}
    chains, rows = _chains(home), []

    def usage(pids):
        return {"procs": len(pids), "rss": sum(procs[p]["rss"] for p in pids), "cpu": round(sum(cpu.get(p, 0) for p in pids), 1)}

    def busiest(pids):
        c = sorted(pids, key=lambda p: (-cpu.get(p, 0), -procs[p]["rss"]))
        return [_short(procs[p]["cmd"]) for p in c[:2]]

    for w, pids in by.items():
        d, sid = wins[w], wins[w]["sessionId"]
        agents, shells, mons = _registered(home, sid)
        rows.append({"id": sid[:8], "name": d.get("name") or d.get("kind") or "", "status": d.get("status"), "pid": w, **usage(pids),
                     "main_rss": procs[w]["rss"], "agents": agents, "shells": shells, "monitors": mons,
                     "chains": [n for n, ps in chains.get(sid[:8], []) if any(x in procs for x in ps)],
                     "gated": bool(held & set(pids)), "busiest": busiest([p for p in pids if p != w])})
    out = []
    for (sid, unit), pids in det.items():
        own = sids.get(sid)
        out.append({"owner": sid[:8], "owner_name": own.get("name") if own else ("視窗已關" if sid else "系統服務"), "unit": unit,
                    **usage(pids), "gated": bool(held & set(pids)) or unit.startswith("resgate-"), "busiest": busiest(pids)})
    k = lambda r: (-r["cpu"], -r["rss"])  # noqa: E731
    return {"windows": sorted(rows, key=k), "detached": sorted(out, key=k)}


def summary(d):
    """進取樣紀錄與燈號說明的摘要。top＝CPU 前兩名＋記憶體第一名（不重複）。"""
    allr = [dict(r, tag=r["name"] or r["id"]) for r in d["windows"]] + \
           [dict(r, tag=(r["unit"] or "背景程序") + "（" + str(r["owner_name"]) + "）") for r in d["detached"]]
    pick = sorted(allr, key=lambda r: -r["cpu"])[:2] + sorted(allr, key=lambda r: -r["rss"])[:1]
    top = list(dict.fromkeys(f"{r['tag']} {r['cpu']} 核 {fmt_size(r['rss'])}" for r in pick))
    return {"windows": len(d["windows"]), "agents": sum(r["agents"] for r in d["windows"]), "shells": sum(r["shells"] for r in d["windows"]),
            "monitors": sum(len(r["monitors"]) for r in d["windows"]), "detached": sum(r["procs"] for r in d["detached"]),
            "rss": sum(r["rss"] for r in allr), "cpu": round(sum(r["cpu"] for r in allr), 1), "top": top}


def _tickets(sd):
    return [_json(f) for f in (Path(sd) / "tickets").glob("*.json")]


def _claude_home():
    return state_paths.account_config()


def windows_round(sd):
    """watch 用：與上一輪的差算 CPU；寫 windows.json → 摘要。"""
    if not Path("/proc/self/stat").exists():
        return None
    procs, t = scan(), time.monotonic()
    cpu = _cpu(procs, _PREV.get("p") or {}, t - _PREV["t"] if _PREV else 0)
    _PREV.update(p={k: (v["start"], v["cpu"]) for k, v in procs.items()}, t=t)
    d = build(procs, live_windows(procs, _claude_home()), cpu, _claude_home(), _tickets(sd))
    d.update(ts=round(time.time(), 1), summary=summary(d))
    tmp = Path(sd) / "windows.tmp"
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, Path(sd) / "windows.json")
    return d["summary"]


def timers():
    with contextlib.suppress(OSError, subprocess.SubprocessError, ValueError):
        r = subprocess.run(["systemctl", "--user", "list-timers", "--output=json", "--no-pager"], capture_output=True, text=True, timeout=5)
        return [{"unit": x.get("unit"), "next": (x.get("next") or 0) / 1e6} for x in json.loads(r.stdout)]
    return []


def inventory(sd, gap=1.0):
    """CLI 用：隔 gap 秒取兩次算 CPU。"""
    if not Path("/proc/self/stat").exists():
        return {"windows": [], "detached": [], "timers": [], "summary": None}
    a, t = scan(), time.monotonic()
    time.sleep(gap)
    b = scan()
    cpu = _cpu(b, {k: (v["start"], v["cpu"]) for k, v in a.items()}, time.monotonic() - t)
    d = build(b, live_windows(b, _claude_home()), cpu, _claude_home(), _tickets(sd))
    d.update(timers=timers(), summary=summary(d))
    return d


def print_windows(d):
    s = d["summary"]
    if not s:
        return print("此平台不支援視窗盤點")
    print(f"視窗 {s['windows']} 個｜子代理 {s['agents']}｜背景指令 {s['shells']}｜監看 {s['monitors']}｜合計 {fmt_size(s['rss'])}、{s['cpu']} 核")
    for r in d["windows"]:
        print(f"  {r['id']} {r['name']}｜{r['status'] or '?'}｜{r['cpu']} 核 {fmt_size(r['rss'])}（本體 {fmt_size(r['main_rss'])}、{r['procs']} 個程序）"
              f"｜子代理 {r['agents']} 背景指令 {r['shells']} 監看 {len(r['monitors'])} 背景鏈 {len(r['chains'])}{'｜已排隊' if r['gated'] else ''}")
        if r["cpu"] >= 1 and r["busiest"]:
            print(f"      最忙：{r['busiest'][0]}")
    print(f"脫離視窗的程序與服務 {len(d['detached'])} 組")
    for r in d["detached"]:
        print(f"  {r['unit'] or '（無單位）'}｜{r['owner_name']} {r['owner']}｜{r['cpu']} 核 {fmt_size(r['rss'])}（{r['procs']} 個程序）"
              f"{'｜已排隊' if r['gated'] else ''}｜{(r['busiest'] or [''])[0][:80]}")
    print("計時器 " + ("、".join(f"{t['unit']} {time.strftime('%m/%d %H:%M', time.localtime(t['next']))}" for t in d["timers"]) or "無"))
