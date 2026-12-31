"""monitor_wake（monitor.py 的輔助模組）：監看喚醒判定與送出。

定義：判定監看該不該叫醒或結束，並在登記簿鎖內記錄每次通知或排程觸發。
規則：行為沿用 monitor.py 原規則。
架構：monitor.py import 本檔；test=../tests/test_monitor.py。
流程：δ = 監看登記 → 終止與閘門判定 → 喚醒送出。
"""
from __future__ import annotations

import datetime as dt
import json
import os

from monitor_time import iso


def fmt(t: dt.datetime | None) -> str:
    return t.strftime("%m/%d %H:%M:%S") if t else "—"


def check_until(spec: str | None, acs_idle) -> tuple[bool, str]:
    if not spec:
        return False, ""
    kind, _, arg = spec.partition(":")
    if kind == "acs-idle":
        res = [acs_idle(x.strip()) for x in arg.split(",") if x.strip()]
        busy = [w for ok, w in res if not ok]
        return (not busy), "；".join(busy or [w for _, w in res])
    if kind == "cmd":
        import subprocess
        try:
            p = subprocess.run(arg, shell=True, capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired:
            return False, "判定指令逾時"
        return p.returncode == 0, (p.stdout.strip().splitlines() or [f"exit {p.returncode}"])[-1][:200]
    return False, f"不認得的 until：{spec}"


def run_gate(cmd: str, timeout) -> tuple[bool, str]:
    """GateLaw → (要不要叫醒, 附帶輸出)。閘自己壞掉不可當成沒事。"""
    import subprocess
    try:
        with subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                              start_new_session=True, env=dict(os.environ, MONITOR_GATE_RECEIVER="1")) as p:
            try:
                stdout, stderr = p.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                import signal
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                p.communicate()
                raise
    except subprocess.TimeoutExpired:
        return True, "GATE_ERROR 判定指令逾時"
    if p.returncode == 1 and "Traceback" not in stderr:
        return False, ""
    return True, stdout.strip() if p.returncode == 0 else f"GATE_ERROR exit {p.returncode}：{(stderr or stdout).strip()[-300:]}"


def urgent_notice(e: dict, state_dir) -> dict | None:
    """常駐程式送給中心的緊急通知（sessions-contract center_notice.py 寫 notice/{中心 ACS}.json）：只叫醒該中心的 hub-supervise，每則一次。"""
    acs = str((e.get("owner") or {}).get("acs") or "").rpartition(":")[2]
    if e.get("name") != "hub-supervise" or not acs:
        return None
    try:
        path = state_dir / "notice" / f"{acs}.json"
        d = json.loads(path.read_text(encoding="utf-8"))
        t = float(d["t"])
        if d.get("source") in ("resgate", "claim-watch", "monitor"):
            if str(d.get("msg")).strip().rstrip("。") in (
                    "已恢復", "恢復正常", "已恢復正常", "缺席解除", "異常解除", "異常已解除", "缺席已解除"):
                return None
            try:
                if path.with_suffix(".cleared").read_text(encoding="utf-8") == json.dumps([d["source"], d.get("key"), d["t"]]):
                    return None
            except OSError:
                pass
        return d if t > float(e.get("last_notice") or 0) and t > dt.datetime.fromisoformat(e["created"]).timestamp() else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def finish_running(name, pid, *, registry, **fields) -> bool:
    with registry as r:
        e = r.get(name)
        if not e or e.get("pid") != pid or e["state"] != "active":
            return False
        e.update(state="done", **fields)
        return True


def wake_for_notice(name, pid, u, *, registry, read_notice, now) -> bool:
    """鎖內重讀通知，只有同一執行程序仍可領取時才輸出。"""
    with registry as r:
        cur = r.get(name)
        if not cur or cur["state"] != "active" or cur.get("pid") != pid or read_notice(cur) != u:
            return False
        cur["last_notice"] = u["t"]
    ring = f"｜叫醒開發端：SendMessage(to={u['send_to']!r}, message={u.get('message')!r})" if u.get("send_to") else ""
    print(f"WAKE {name} {now():%H:%M:%S}｜緊急通知（監控程式自動產生）：{u.get('msg')}｜收件 {u.get('path')}{ring}", flush=True)
    return True


def wake_on_schedule(name, pid, e, wake, note, *, registry, now, next_fire, fmt) -> tuple[bool, dt.datetime | None] | None:
    """記錄到點結果，喚醒時回傳 (done, next_fire)。"""
    with registry as r:
        cur = r.get(name) or {"state": "archived"}
        if not wake and cur.get("pid") == pid and cur["state"] == "active":
            cur["last_fire"], cur["quiet"] = iso(now()), cur.get("quiet", 0) + 1
            return None
        if cur.get("pid") != pid or cur["state"] != "active":
            return None
        cur["fires"] += 1
        cur["last_fire"] = iso(now())
        n = cur["fires"]
        done = bool(cur.get("count")) and n >= cur["count"]
        if done:
            cur["state"] = "done"
        nxt = None if done else next_fire(cur, now() + dt.timedelta(seconds=1))
        links = cur.get("links", [])
    tail = "｜次數已滿，自動結束" if done else (f"｜下次 {fmt(nxt)}" if nxt else "｜最後一個時點")
    lk = f"｜連結：{' '.join(links)}" if links else ""
    print(f"WAKE {name} #{n} {now():%H:%M:%S}｜目標：{e['goal']}{lk}{tail}" + (f"\n{note}" if note else ""), flush=True)
    return done, nxt
