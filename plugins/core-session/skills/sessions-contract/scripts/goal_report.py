"""額度用盡通報。送件前在中心帳本留收據，重試補登已發布的 turn，確認已讀或響鈴才結案。"""
import json
from pathlib import Path

import session_views as sv
import sv_turn_store as store


def _recover(directory, entry, rid):
    """程序可能在 turn 原子發布與 SESSIONLIST、INBOX 登記之間中斷。"""
    if not entry:
        return None
    rel = entry["path"]
    path = directory / rel
    with store._card_lock(directory / sv.TURN_LOCK_NAME):
        if not path.exists():
            return None
        if rid not in path.read_text(encoding="utf-8"):
            raise RuntimeError("通報預留位置已被其他 turn 使用")
        lp = directory / "SESSIONLIST.json"
        ledger = json.loads(lp.read_text(encoding="utf-8")) if lp.exists() else {"turns": []}
        if not any(t.get("path") == rel for t in ledger["turns"]):
            ledger["turns"].append(entry)
            ledger["turns"].sort(key=lambda t: t["index"])
            store._write_turn_ledger(directory, ledger, sv._tw_now())
        if not any(row[-1] == rel for row in sv._inbox_rows(directory)):
            sv._tw_marker_register(directory / "INBOX.marker", entry["created"], entry["writer"], rel)
        store._write_turn_count(directory, ledger["turn_count"], sv._tw_now(), ensure=True)
    return rel


def _delivered(directory, turn, target):
    """跨機、排隊也會寫去重狀態，只有帶目標窗的 notify-record 可作為人工送鈴確認。"""
    index = Path(turn).name.split("-", 1)[0]
    if not index.isdigit():
        return False
    if (sv.inbox_state(directory, "develop")[1] or 0) >= int(index):
        return True
    ring = sv.read_notify_state(directory.name, "develop") or {}
    return (target not in (None, "", "no-bell") and target == ring.get("target")
            and int(ring.get("inbox_max") or 0) >= int(index))


def _notify(directory, out, now):
    import callbacks
    try:
        sv.ring_ledger_add(directory.name, out["turn"], to="develop", now=now)
        notice = out["notify"] = callbacks._notify(directory.name, None, "develop")
        result = str(notice.get("result") or "")
        if result in ("已推播", "resume", "resume_next", "spawn") or result.startswith(("spawn+", "spawn（", "已響鈴")):
            out["result"] = "reported"
        elif result == "待送鈴":
            out["await_target"] = notice.get("send_to") or notice.get("target_ccs")
        elif not result or sv._send_status(notice) == "錯誤" or "無法解析" in result:
            out["result"] = "notify-failed"
    except Exception as exc:  # 交給下一次 relay-mark 重試
        out.update(result="notify-failed", notify={"result": "notify 失敗：%s" % exc})


def report_hub(loc, entry, acs_dir, apply=True, notify=True, now=None, why=""):
    import goal_ledger as gl
    directory = gl.center_dir(loc)
    if not directory:
        return {"result": "pending", "hint": gl.REBIND}
    hub_acs = directory.name
    if not apply:
        return {"result": "dry-run", "to": hub_acs}
    prev = entry["budget_report"]
    rid = prev["id"]
    b = entry.get("budget") or {}
    body = ("⟨goal-budget|%s⟩ 最後一窗結束，目標未達成，停止續開。\n卡：%s／%s｜目標：%s\n原因：%s\n次數：核定或初估 %s＋追加 %s，已用 %s\n"
            "由中心開發端決定是否追加，不必問使用者。追加（一般卡同步推播續做）：`goal_ledger.py grant %s N --why … --apply`；"
            "不追加：`goal_ledger.py set-state %s closed-incomplete --why … --apply`。\n") % (
        loc["acs"], loc["repo"], loc["card"], entry.get("goal"), why or "額度用完", b.get("estimate"), b.get("granted"), b.get("used"),
        loc["key"], loc["key"])

    def reserve(row, content):
        gl.save_report(loc, rid, to=hub_acs, turn=None, reserved=row)

    turn = None
    if prev.get("to") == hub_acs:
        turn = prev.get("turn") or _recover(directory, prev.get("reserved"), rid)
    if not turn:
        body += "通報編號：%s\n" % rid
        tw = sv.turn_write(directory, "develop", "writer", body, writer="callback-goal-%s" % loc["acs"],
                           apply=True, now=now, before_write=reserve)
        turn = tw["rel"]
    out = {"result": "pending", "to": hub_acs, "turn": turn}
    gl.save_report(loc, rid, **out)
    if _delivered(directory, turn, prev.get("await_target")):
        out["result"] = "reported"
    elif notify:
        _notify(directory, out, now)
    return out
