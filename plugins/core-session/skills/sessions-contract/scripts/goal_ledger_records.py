"""goal_ledger_records（goal_ledger.py 的輔助模組）：中心目標帳本的條目資料。

定義：目標條目、狀態轉移、封存與共用欄位更新。
規則：行為沿用 goal_ledger.py 原規則；鎖由呼叫端持有。
架構：goal_ledger.py import 本檔；test=tests/test_goal_ledger.py。
流程：δ = 帳本資料 → 條目更新或封存 → 回傳給寫入端。
"""
from datetime import datetime

STATES = ("running", "awaiting-decision", "budget-exhausted", "closed-incomplete", "achieved-unconfirmed",
          "confirmed", "stopped", "superseded")
HISTORY_MAX = 50
RESTORABLE = ("achieved-unconfirmed", "closed-incomplete", "stopped")
MONITORS_MAX = 30
ENDED_SHORT = ("closed-incomplete", "stopped")


def _now(now=None):
    return now or datetime.now().astimezone().isoformat(timespec="seconds")


def _stamp_card(data, loc):
    """CardNameStamp：條目 card＝hub cards 卡名（每次寫入同步，卡改名也跟上）。"""
    e = (data.get("entries") or {}).get(loc["key"]) if loc else None
    if e is not None and loc.get("card") and e.get("card") != loc["card"]:
        e["card"] = loc["card"]
        return True
    return False


def _blank(loc, goal=None, goal_turn=None):
    return {"acs": loc["acs"], "repo": loc["repo"], "card": loc.get("card"), "goal": goal, "goal_turn": goal_turn, "state": None, "kind": None,
            "source": "manual", "goal_log": [],
            "budget": {"estimate": None, "granted": 0, "used": 0}, "history": [], "monitors": [], "updated": None}


def transition(e, to, by, why, now=None):
    """轉態＋記 history；同態不記。→ True＝有轉態。"""
    if to not in STATES:
        raise ValueError("未知狀態 %s（允許：%s）" % (to, "｜".join(STATES)))
    frm = e.get("state")
    if frm == to:
        return False
    e["state"] = to
    e.setdefault("history", []).append({"ts": _now(now), "from": frm, "to": to, "by": by, "why": why})
    e["history"] = e["history"][-HISTORY_MAX:]
    e["updated"] = _now(now)
    return True


def ended_short(e):
    """這筆目標是否以未達成收掉：最後一次收掉之後沒有再續做（running）。只看 state 不夠：
    使用者確認、被新目標取代都會把同一條目改成 confirmed／superseded，但結局沒變。"""
    trail = [x.get("to") for x in e.get("history") or () if isinstance(x, dict)] + [e.get("state")]
    for state in reversed(trail):
        if state in ENDED_SHORT:
            return True
        if state == "running":
            return False
    return False


def last_archived(data, key):
    """archived[] 中該卡最後一筆的索引；無 → None。key＝{repo}:{acs}。"""
    for i in range(len(data["archived"]) - 1, -1, -1):
        a = data["archived"][i]
        if isinstance(a, dict) and "%s:%s" % (a.get("repo"), a.get("acs")) == key:
            return i
    return None


def current(data, key):
    """現行條目 ≻ 最近封存條目（結束即封存後，續開擋板與討論端退場仍要看得到結局）；監看鏡像補建的無狀態空條目不遮蔽封存。"""
    e = data["entries"].get(key)
    if e and e.get("state"):
        return e
    i = last_archived(data, key)
    return data["archived"][i] if i is not None else e


def archive_entry(data, key, now=None):
    """entries[key] → archived[]（保留狀態與歷史；Archive≠Delete）。"""
    e = data["entries"].pop(key)
    data["archived"].append(dict(e, archived=_now(now)))
    return data["archived"][-1]


def restore_entry(data, key):
    """最近封存且可復原（RESTORABLE）→ 移回 entries；否則 None。已有現行條目（有狀態）不動。"""
    i = last_archived(data, key)
    if (data["entries"].get(key) or {}).get("state") or i is None or data["archived"][i].get("state") not in RESTORABLE:
        return None
    e = data["archived"].pop(i)
    e.pop("archived", None)
    late = (data["entries"].get(key) or {}).get("monitors") or []   # 封存後才掛的監看（鏡像補建的空條目）要併回
    ids = {(m.get("id"), m.get("ccs")) for m in late}
    e["monitors"] = ([m for m in e.get("monitors") or [] if (m.get("id"), m.get("ccs")) not in ids] + late)[-MONITORS_MAX:]
    data["entries"][key] = e
    return e


def record_goal_update(e, op, budget, goal_version, now, *, clear_report):
    """更新各種帳本同步操作共用的額度、版本與時間欄位。"""
    if clear_report:
        e.pop("budget_report", None)
    if budget:
        e["budget"] = dict(e["budget"], **{k: v for k, v in budget.items() if k in ("estimate", "granted", "used", "basis")})
    if goal_version and (op != "clear" or not e.get("goal_version")):
        e["goal_version"] = goal_version
    e["updated"] = _now(now)
