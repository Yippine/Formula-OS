"""持 relay_lock 續開。RELAY.pending 留到交棒、登記與 INBOX 都完成。"""
import json
import uuid

import goal_report
import sv_relay as relay


def save(directory, state):
    relay._atomic_write(directory / relay.RELAY_FILE, json.dumps(state, ensure_ascii=False, indent=1) + "\n")


def completed(directory, st, rid):
    for row in st.get("history", []):
        if row.get("id") == rid:
            return dict(result="marked", operation_id=rid, gen=row["gen"], rel=row["rel"],
                        path=str(directory / row["rel"]), index=row["turn"], replay=True)


def begin(directory, plan, items, sid, content, now, operation_id):
    st = relay.relay_load(directory)
    op = {"id": operation_id or uuid.uuid4().hex, "out": plan, "items": items, "sid": sid, "content": content,
          "created": relay._tw_now(now), "goal": relay.relay_goal_override(st)}
    if op["goal"]:
        import goal_ledger as gl
        loc = gl.locate(directory)
        if not loc and (plan.get("extend") or not gl._off()):
            raise RuntimeError(gl.REBIND)
        op["key"] = loc and loc["key"]
        op["before"] = plan["budget"]
        op["budget"] = relay.goal_used(st, plan["budget"], plan.get("extend"))
        if loc:
            check_entry(gl.load(loc["path"]), op)
    st["pending"] = op
    save(directory, st)
    return resume(directory, st)


def check_entry(data, op):
    e = data["entries"].get(op["key"]) or {}
    allowed = ("running", "budget-exhausted") if op["out"].get("extend") else ("running",)
    if e.get("goal") != op["goal"] or e.get("state") not in allowed:
        raise RuntimeError("目標或狀態不符，請先核對中心帳本")
    b = e["budget"]
    want = op["budget"] if e.get("relay_id") == op["id"] else op["before"]
    if any(int(b.get(k) or 0) != want[k] for k in ("used", "granted")) or b.get("estimate") not in (None, op["before"]["estimate"]):
        raise RuntimeError("續開額度不符，請先核對中心帳本")
    return e


def mirror(directory, op):
    import goal_ledger as gl
    loc = gl.locate(directory)
    if not loc or loc["key"] != op["key"]:
        raise RuntimeError(gl.REBIND)
    ext = op["out"].get("extend")
    with gl._Locked(loc["path"], True, loc) as ledger:
        e = check_entry(ledger.data, op)
        if e.get("relay_id") != op["id"]:
            if ext:
                if not relay.relay_hub(directory):
                    raise RuntimeError("只有中心卡能自行加開")
                e["history"].append({"from": e["state"], "to": "running", "ts": op["created"], "by": gl._by(),
                                     "why": "加開 +1：開發端自決：" + ext["why"], "auto": True, "id": op["id"]})
                e["history"] = e["history"][-gl.HISTORY_MAX:]
                e.pop("budget_report", None)
                e["state"] = "running"
            budget = dict(e["budget"], **op["budget"])
            e.update(relay_id=op["id"], updated=op["created"], budget=dict(budget, estimate=op["before"]["estimate"]))
            ledger.dirty = True
    return {"hub_ledger": loc["path"], "state": e["state"]}


def reserve(directory, st, row):
    """turn 取號鎖內先落卡端計數，才允許發布該號交棒件。"""
    op = st["pending"]
    plan, g = op["out"], op["out"]["next_gen"]
    if not op.get("reserved"):
        hist = [] if not plan["gen"] else list(st["history"])
        hist.append({"gen": g, "id": op["id"], "ts": row["created"], "ccs": relay.ccs8(op["sid"]),
                     "heads": plan["heads"], "done": plan["done"], "items": len(op["items"]), "inbox": plan["inbox"]})
        if plan.get("extend"):
            hist[-1]["self"] = plan["extend"]["why"]
        st.update(anchor=plan["anchor"], gen=g, cap=plan["cap"], history=hist[-relay.RELAY_HISTORY_MAX:])
        if op["goal"]:
            st["goal_budget"] = op["budget"]
    st["history"][-1].update(turn=row["index"], rel=row["path"])
    op["reserved"] = row
    save(directory, st)


def resume(directory, st):
    op = st["pending"]
    out, sid = dict(op["out"]), op["sid"]
    if op.get("key"):
        out["hub"] = mirror(directory, op)
        if out.get("extend"):
            out["grant"] = dict(out["hub"], result="ok")
    rel = goal_report._recover(directory, op.get("reserved"), op["id"])
    if not rel:
        relay.turn_write(directory, "discuss", "writer", op["content"] + "續開編號：" + op["id"] + "\n",
                         writer=relay.RELAY_WRITER, ccs=sid or None, inbox=True, apply=True, now=op["created"],
                         pair=False, before_write=lambda row, _: reserve(directory, st, row))
    row = op["reserved"]
    out["shell"] = relay.shell_release(directory.name, "develop", sid, apply=True)
    st.pop("pending")
    save(directory, st)
    return dict(out, result="marked", gen=st["gen"], operation_id=op["id"], path=str(directory / row["path"]),
                index=row["index"], rel=row["path"])
