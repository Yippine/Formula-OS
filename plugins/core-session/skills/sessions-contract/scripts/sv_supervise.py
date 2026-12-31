#!/usr/bin/env python3
"""sv_supervise.py — 執行目標監督的進場接點（SuperviseSeat；正本＝monitor-contract supervise.py＋references/climb-law.formula.md）。

用法：sv_supervise.py {[repo:]acs} --ccs C  → supervise.py --enter 的 JSON（need／register／via）；免掛或無目標 → {"need": false}
規則：
  R1 只有正式中心最新討論端掛 hub-supervise，涵蓋該中心全部有效目標卡
  R2 一般卡、臨時中心、包未裝、帳本缺 → 靜默（不擋進場）
呼叫者：sv_develop.develop_enter（model_enter）、sv_discuss.discuss_enter、hooks/h7_turn_hints.supervise_tail（目標在進場後才設、或監督意外結束時補提示）
"""
import argparse
import fcntl
import json
import os
import subprocess
import sys
from pathlib import Path

from sv_state_paths import state_paths

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _running(root, center, latest):
    """create 的寬限期不等於程序已啟動。"""
    from sv_config import xpkg_path
    if not latest:
        return False
    try:
        row = json.loads((root / f"{latest}.json").read_text())["hub-supervise"]
        own = row.get("owner") or {}
        path = xpkg_path("monitor-contract", "scripts/monitor_ident.py")
        if not path:
            return False
        if str(path.parent) not in sys.path:
            sys.path.insert(0, str(path.parent))
        import monitor_ident as ident
        return (row.get("state") == "active" and own.get("role") == "discuss" and ident.same_card(own.get("acs"), center)
                and ident.same_proc(row.get("pid"), row.get("pid_start")))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def request_supervisor(directory, hub, *, handoff=False, retry=False):
    """一中心一筆待接手通知。重試重讀最新討論窗，直到該窗登記的程序真的在跑。"""
    import session_views as sv
    directory = Path(directory)
    center = directory.name
    root = state_paths().monitor_root()
    path = root / "supervise-pending" / (center + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if retry and not path.is_file():
            return {"result": "無待接手通知"}
        fm = sv.read_session_fm(directory)
        if sv.PP.hub_of_fm_root(fm, directory.parent.parent) != hub or fm.get("status") in ("archived", "concluded"):
            return {"hint": "請補綁正式中心 %s" % hub}
        latest = fm.get("discuss_last") or (fm.get("discuss_ccs") or [None])[-1]
        online = latest and any(sv.ccs_match(c, latest) for c in sv.live_from_sessions())
        if (handoff or online) and _running(root, center, latest):
            path.unlink(missing_ok=True)
            return {}
        msg = "請正式中心最新討論端重跑 /session-hub-discuss %s，依進場指示接手 hub-supervise 並啟動程序" % hub
        try:
            row = json.loads(path.read_text())
        except (OSError, ValueError):
            row = {}
        row.update(hub=hub, acs=center, send_to=latest, message=msg, result="pending",
                   retry=f"python3 {Path(__file__).resolve()} {center} --retry")
        sv._atomic_write(path, json.dumps(row, ensure_ascii=False))
        if latest and not handoff and not row.get("turn"):
            tw = sv.turn_write(directory, "discuss", "writer", msg, writer="callback-supervise", inbox=False, apply=True)
            row["turn"] = tw["rel"]
            sv._atomic_write(path, json.dumps(row, ensure_ascii=False))
        if online and not handoff:
            sv.ring_ledger_add(center, row["turn"], to="discuss")
            index = int(Path(row["turn"]).name.split("-", 1)[0])
            row["record_cmd"] = (f"python3 {Path(sv.__file__).resolve()} notify-record {center} --to discuss "
                                 f"--inbox-max {index} --target {latest}")
            msg += f"。請送鈴 SendMessage(to={latest!r}, message={row['message']!r})，成功後執行 {row['record_cmd']}"
        return {"hint": msg + "。未接手可重試 " + row["retry"], "supervise_notice": row}


def scope_args(acs_dir, acs):
    """→ supervise.py 的範圍參數；不該監督 → None。"""
    import session_views as sv
    fm = sv.read_session_fm(acs_dir)
    if sv.hub_kind(fm) == "formal":
        return ["--hub", sv.hub_name(fm) or "personal"]
    return None


def query(acs_dir, acs, ccs):
    from sv_config import xpkg_path
    scope = scope_args(acs_dir, acs)
    sc = scope and xpkg_path("monitor-contract", "scripts/supervise.py")
    if not sc:
        return {"need": False}
    r = subprocess.run([sys.executable, str(sc), *scope, "--enter", "--acs", acs, "--ccs", ccs],
                       capture_output=True, text=True, timeout=30)
    return json.loads(r.stdout or "{}")


def supervise_enter(acs_dir, acs, ccs, out, next_key="monitor_next"):
    """討論端進場：要掛 → out["supervise"]＋next 句；已掛或由 monitors.inherit 接手 → 只留 out["supervise"]。"""
    try:
        v = query(acs_dir, acs, ccs)
        if not v.get("need") and not v.get("running"):
            return
        out["supervise"] = v
        if v.get("register"):
            out[next_key] = "；".join(x for x in (out.get(next_key), "本卡是執行目標的監督端（%d 張卡進行中）：同輪照 supervise.register "
                                      "掛 30 分監督（monitor-create Step 2–4；平常靜默，有狀況才叫醒）" % v["running"]) if x)
    except Exception as e:  # noqa: BLE001 — 監督掛不上不擋進場
        out["supervise_error"] = repr(e)[:200]


def model_enter(acs, ccs, out, next_key="_chain_next"):
    """ModelWatchLaw：開發端進場，上一窗曾降級 → out["model_watch"]＋next 首句要求先複查；沒事或包未裝 → 靜默。"""
    try:
        from sv_config import xpkg_path
        sc = xpkg_path("monitor-contract", "scripts/model_watch.py")
        if not sc:
            return
        r = subprocess.run([sys.executable, str(sc), "enter", "--acs", acs, "--ccs", ccs], capture_output=True, text=True, timeout=30)
        v = json.loads(r.stdout or "{}")
        if v:
            out["model_watch"] = v
            out[next_key] = out.get(next_key, "") + v["next"] + "，再 "
    except Exception as e:  # noqa: BLE001 — 查不到不擋進場
        out["model_watch_error"] = repr(e)[:200]


def main(argv=None):
    import session_views as sv
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("acs")
    ap.add_argument("--retry", action="store_true", help="重查正式中心最新討論窗，補送待接手通知")
    ap.add_argument("--ccs", default=os.environ.get("CLAUDE_CODE_SESSION_ID", ""))
    a = ap.parse_args(argv)
    try:
        acs_dir, _, acs, _ = sv.acs_dir_of(a.acs, os.environ.get("AICORE_ROOT") if a.retry else None)
        if a.retry:
            scope = scope_args(acs_dir, acs)
            if not scope:
                raise RuntimeError("非正式中心")
            out, rc = request_supervisor(acs_dir, scope[-1], retry=True), 0
        else:
            out, rc = query(Path(acs_dir), acs, a.ccs), 0
    except Exception as e:  # noqa: BLE001
        out, rc = {"need": False, "error": repr(e)[:200]}, 2
    print(json.dumps(out, ensure_ascii=False))
    return rc


if __name__ == "__main__":
    sys.exit(main())
