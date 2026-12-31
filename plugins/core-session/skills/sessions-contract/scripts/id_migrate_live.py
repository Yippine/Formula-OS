#!/usr/bin/env python3
"""id_migrate_live — 活卡逐卡跳過的活卡偵測（自 id_migrate.py 拆出，SizeLaw 261116）。

活卡＝執行中（或 busy_only 時僅忙碌中）視窗綁定的 ACS、10 分鐘內有寫入的 ACS／task、
活卡卷軸帳本引用的 ACS（HubRefLaw）、與活 ACS 同卡／同 SESSION 的 task。id_migrate 以 from-import 保持相容。
"""
import datetime as dt
import json
import re
import shutil
import subprocess
from pathlib import Path

import scroll_home

# ───────────────────────── 活卡逐卡跳過 ─────────────────────────
CCS_RE = re.compile(r"^(develop_ccs|discuss_ccs):\s*(.*)$", re.M)


def running_sessions(busy_only=False):
    """執行中 Claude 視窗的 sessionId 集合；busy_only＝只算忙碌中（閒置窗不算活，IdleAutoLaw）；查不到回 None。"""
    try:
        exe = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude")   # systemd PATH 不含 ~/.local/bin
        r = subprocess.run([exe, "agents", "--json"], capture_output=True, text=True, timeout=60)
        d = json.loads(r.stdout or "null")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    rows = d if isinstance(d, list) else (d or {}).get("agents", []) if isinstance(d, dict) else []
    return {x.get("sessionId") for x in rows if isinstance(x, dict) and x.get("sessionId")
            and (not busy_only or x.get("status") != "idle")}


def _recent(path, now, depth=2):
    """目錄本身＋depth 層內任一項 mtime 在 im.QUIET_SECONDS 內 → True。"""
    stack = [(Path(path), 0)]
    while stack:
        p, d = stack.pop()
        try:
            if now - p.stat().st_mtime < im.QUIET_SECONDS:
                return True
            if d < depth and p.is_dir():
                stack.extend((c, d + 1) for c in p.iterdir() if c.name not in im.SKIP_DIRS)
        except OSError:
            continue
    return False


def detect_live(plan, sids=None, now=None, busy_only=False):
    """回 {"acs": {id: 原因}, "tasks": {name: 原因}}；sids＝None 時自動查 claude agents。"""
    now = now or dt.datetime.now().timestamp()
    if sids is None:
        sids = running_sessions(busy_only)
        if sids is None:
            raise SystemExit("查不到執行中視窗（claude agents --json 失敗）；改用 --no-skip-live 走全域靜止閘")
    ai = Path(plan["ai_core"])
    live_acs, live_tasks = {}, {}
    states = [Path(plan["kc_root"]) / ".claude" / "state"] + [Path(e) / ".claude" / "state" for e in plan.get("extra_repos", [])]
    for st in states:
        for sid in sids:
            f = st / ("session-mode-%s.json" % sid)
            if f.is_file():
                try:
                    a = json.loads(im.read_text(f) or "{}").get("acs_session_id")
                except ValueError:
                    a = None
                if a:
                    live_acs.setdefault(a, "執行中視窗 %s 綁定" % sid[:8])
    for a in im.list_acs(ai):
        fm = im.frontmatter(im.read_text(Path(a["path"]) / "SESSION.md"))
        hit = [sid for _, v in CCS_RE.findall(fm) for sid in sids if sid in v]
        if hit:
            live_acs.setdefault(a["name"], "執行中視窗 %s 為其端點" % hit[0][:8])
        elif a["where"] == "active" and _recent(a["path"], now):
            live_acs.setdefault(a["name"], "10 分鐘內有寫入")
    # HubRefLaw：活卡卷軸帳本（SCROLL*）不做內容替換 → 它引用的卡也不能改名，否則帳本 uid 指向不存在的目錄
    for f in (ai / "sessions").glob("*/" + scroll_home.FROZEN):   # 帳本已交接中心：副本以 ACS 名定位，改名會斷線 → 先退出接管再改
        center = (scroll_home.marker(f.parent) or {}).get("center")
        live_acs.setdefault(f.parent.name, "卷軸帳本已交接中心 %s" % center)
        if center:   # 中心改名一樣會讓凍結標記失聯
            live_acs.setdefault(str(center).rsplit(":", 1)[-1], "代管 %s 的卷軸帳本" % f.parent.name)
    for a in list(live_acs):
        sj = scroll_home.home(ai / "sessions" / a) / "SCROLL.json"
        if not sj.is_file():
            continue
        try:
            ents = json.loads(im.read_text(sj) or "{}").get("entries", [])
        except ValueError:
            ents = []
        for e in ents:
            ref = str(e.get("uid", "")).split("/")[0] if isinstance(e, dict) else ""
            if ref and ref != a:
                live_acs.setdefault(ref, "活卡 %s 的卷軸帳本引用" % a)
    for a in list(live_acs):
        p = ai / "sessions" / a
        t = im.session_task(p) if p.is_dir() else None
        if t:
            live_tasks.setdefault(t, "活 ACS %s 的 task" % a)
    for c in im.load_cards(ai):
        if any(a in live_acs for a in c["acs"]):
            for t in c["tasks"]:
                live_tasks.setdefault(t, "與活 ACS 同卡（%s）" % c["id"])
    for t in im.list_tasks(ai):
        if t["where"] == "active" and _recent(t["path"], now):
            live_tasks.setdefault(t["name"], "10 分鐘內有寫入")
    return {"acs": live_acs, "tasks": live_tasks}


def hold_path():
    return im.CACHE / "hold.json"


def load_hold():
    """HoldLaw（261130 中心交辦）：{old id: 原因}；列入者 apply／auto 一律延後（發片卡等渲染空檔、中心卡等中心定時點）。"""
    try:
        d = json.loads(hold_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {str(k): str(v) for k, v in (d.get("hold", d) if isinstance(d, dict) else {}).items()}


def save_hold(h):
    hold_path().parent.mkdir(parents=True, exist_ok=True)
    hold_path().write_text(json.dumps({"hold": h}, ensure_ascii=False, indent=1), encoding="utf-8")


def split_live(plan, live, hold=None):
    """plan → (本輪可改 plan, deferred 清單)；活卡自身的目錄不改；hold（None＝讀 hold.json）列入者同樣延後。"""
    hold = load_hold() if hold is None else hold
    eff = dict(plan)
    deferred = []
    for kind, key in (("acs", "acs"), ("tasks", "tasks")):
        keep = []
        for e in plan[kind]:
            why = live[key].get(e["old"]) or (("hold：" + hold[e["old"]]) if e["old"] in hold else None)
            if why:
                deferred.append({"kind": kind, "old": e["old"], "new": e["new"], "path": e["path"], "why": why})
            else:
                keep.append(e)
        eff[kind] = keep
    eff["card_slug_renames"] = sum(1 for e in eff["tasks"] if e.get("reason") == "card-slug")
    return eff, deferred


def live_dirs(plan, live):
    ai = Path(plan["ai_core"])
    out = []
    for a in im.list_acs(ai):
        if a["name"] in live["acs"]:
            out.append(a["path"])
    for t in im.list_tasks(ai):
        if t["name"] in live["tasks"]:
            out.append(t["path"])
    return out


import id_migrate as im  # noqa: E402  放檔尾：id_migrate 以 __main__ 執行時避免循環匯入時序問題
