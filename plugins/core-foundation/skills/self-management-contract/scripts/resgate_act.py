#!/usr/bin/env python3
"""resgate_act：紅黃燈行動（ComfyUI /free、終止工作、頁快取釋放、警報通知檔）。只用標準庫。

261122 使用者當機（生圖吃滿顯存＋Windows 記憶體不足 → 強制重開）後新增：凍結的行程仍佔顯存與記憶體，
對顯存爆滿無效 → 推翻原「watch 不殺行程」，改為 /free → 持續紅燈才終止最低優先 run 工作（SSOT＝references/resgate.formula.md §四）。
"""
from __future__ import annotations

import contextlib
import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from resgate_core import _now  # noqa: E402


# ───────────────────────── 警報通知檔 ─────────────────────────
def alert(sd, action, **kw):
    """每次凍結／解凍／終止／釋放寫一筆 {sd}/alerts.ndjson（超過 512KB 截尾保留 1000 筆）。→ 紀錄 dict。"""
    rec = dict(ts=round(_now(), 1), action=action, **kw)
    p = Path(sd) / "alerts.ndjson"
    with contextlib.suppress(OSError):
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if p.stat().st_size > 512 << 10:
            lines = p.read_text(encoding="utf-8").splitlines()[-1000:]
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return rec


def recent_alerts(sd, n=5, within=86400):
    p = Path(sd) / "alerts.ndjson"
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()[-200:]
    except OSError:
        return []
    rows = []
    for x in lines:  # 壞行只跳過該行，否則一行壞掉就像沒有任何警報
        try:
            r = json.loads(x)
        except ValueError:
            continue
        if isinstance(r, dict):
            rows.append(r)
    now = _now()
    return [r for r in rows if now - r.get("ts", 0) <= within][-n:]


# ───────────────────────── ComfyUI 常駐 server：佇列空才卸模型 ─────────────────────────
def _http(url, data=None, timeout=2.0):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Content-Type": "application/json"}, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310（只連本機 server）
        body = r.read()
    return json.loads(body) if body.strip() else {}


def comfy_free(url="http://127.0.0.1:8300", timeout=2.0):
    """→ 'freed'｜'busy'（佇列有工作，不卸）｜'unreachable'（server 未開）。"""
    url = url.rstrip("/")
    try:
        q = _http(url + "/queue", timeout=timeout)
    except (OSError, urllib.error.URLError, ValueError):
        return "unreachable"
    if q.get("queue_running") or q.get("queue_pending"):
        return "busy"
    try:
        _http(url + "/free", {"unload_models": True, "free_memory": True}, timeout=timeout)
    except (OSError, urllib.error.URLError, ValueError):
        return "unreachable"
    return "freed"


# ───────────────────────── 終止 run 工作（行程群組） ─────────────────────────
def kill_ticket(t, sig):
    """對 run 工作的行程群組送訊號。被凍結者先解凍（SIGSTOP／cgroup.freeze 中的行程收不到 SIGTERM）。→ bool。"""
    pg = t.get("pgid")
    if not pg or not hasattr(os, "killpg"):
        return False
    cg = t.get("cgroup")
    if cg:
        with contextlib.suppress(OSError):
            Path(f"/sys/fs/cgroup{cg}/cgroup.freeze").write_text("0")
    with contextlib.suppress(OSError):
        os.killpg(pg, signal.SIGCONT)
    try:
        os.killpg(pg, sig)
        return True
    except OSError:
        return False


# ───────────────────────── 頁快取釋放（背景子行程，不卡 watch） ─────────────────────────
def spawn_evict(sd):
    """背景跑 resgate_evict.py（掃 $HOME 近期大檔 posix_fadvise DONTNEED），結果寫 {sd}/evict.last.json。→ bool。"""
    script = Path(__file__).resolve().parent / "resgate_evict.py"
    try:
        subprocess.Popen([sys.executable, str(script), "--out", str(Path(sd) / "evict.last.json")],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        return True
    except OSError:
        return False


def comfy_free_throttled(sd, url, gap=30.0, fn=None):
    """跨行程節流（acquire／wait 也會呼叫）：gap 秒內只打一次。→ 結果｜None（節流中）。"""
    p = Path(sd) / "comfy_free.last"
    try:
        last = float(p.read_text().strip() or 0)
    except (OSError, ValueError):
        last = 0.0
    now = time.time()
    if now - last < gap:
        return None
    with contextlib.suppress(OSError):
        p.write_text(str(now))
    return (fn or comfy_free)(url)
