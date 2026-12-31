"""薄殼進場認領與票據重試。狀態儲存與開窗預設由 sv_config 提供。"""
from contextlib import contextmanager, nullcontext
from pathlib import Path
import shlex

SHELL_SWITCH_STOP = "本次換窗已失效，請停止，原窗仍有效"


def _matches_shell_ticket(d, ccs, ticket):
    return any(record.get("ticket") == ticket and record.get("ccs") == ccs
               for record in (V.shell_pending(d) or {}, d.get("completed_switch") or {}))


def _shell_ticket_next(d, acs, role, ccs, ticket, entry_args):
    pending = V.shell_pending(d) or {}
    if pending.get("ticket") == ticket and not pending.get("ccs"):
        script = Path(__file__).with_name("session_views.py").resolve()
        return {"next": shlex.join(["python3", str(script), role + "-enter", d.get("acs") or acs, *entry_args,
                                    "--ccs", ccs, "--shell-switch", ticket, "--apply"])}
    return {"note": SHELL_SWITCH_STOP}


def shell_entry_flags(topic=None, *, hub=False, prod=False, chat=False, here=False, force=False, budget=None):
    flags = (("--hub", hub), ("--prod", prod), ("--chat", chat), ("--here", here), ("--force", force))
    return ([topic] if topic else []) + [flag for flag, enabled in flags if enabled] + (["--budget", str(budget)] if budget is not None else [])


@contextmanager
def shell_entry(acs, role, ccs, apply=False, root=None, *, ticket=None, entry_args=(), lane=None, acs_dir=None):
    """與角色認領一起完成換窗。登記失敗時保留原綁定。"""
    lock = V.shell_lock(acs, role, root) if apply else nullcontext()
    with lock:
        d = V._shell_load(acs, role, root) or {}
        pending = d.get("pending_switch")
        completed = d.get("completed_switch")
        if pending and not V.shell_pending(d):
            d.pop("pending_switch")
            if apply:
                V._shell_save(acs, role, d, root)
            pending = None
        if ticket and not _matches_shell_ticket(d, ccs, ticket):
            yield {"action": "switch", **_shell_ticket_next(d, acs, role, ccs, ticket, entry_args)}
            return
        act = _shell_enter_binding(d, role, ccs, lane)
        if lane is not None and d.get("bound") and act in ("claim", "keep"):
            if _claim_discuss_lane(d, ccs, lane, acs_dir):
                act = "claim"
        claim = {"action": act, "model": d.get("model")} if act else None
        if act == "switch":
            claim["next"] = V.shell_cli("show", acs, role, "--ccs", ccs)
        yield claim
        if claim and claim.pop("_rollback", False):
            return
        if apply and (act in ("claim", "drop") or (pending and not d.get("pending_switch")) or completed != d.get("completed_switch")):
            V._shell_save(acs, role, d, root)


def _accept_shell_switch(d, pending, ccs, lane):
    desired = pending["binding"]
    if d.get("bound") and desired.get("provider") == d.get("provider") and desired.get("account") == d.get("account"):
        desired.update({k: d.get(k) for k in ("conversation", "turns", "last_job")})
    if not d.get("owner"):
        V.shell_remember(d, pending.get("previous"), "claude")
    V.shell_retire_owners(d)
    d.pop("pending_switch")
    d.update(desired, owner=ccs if desired["bound"] else None, successor=ccs)
    d["completed_switch"] = {"ticket": pending.get("ticket"), "ccs": ccs, "lane": lane}
    return "claim"


def _shell_enter_binding(d, role, ccs, lane):
    if not ccs:
        return None
    act = V.shell_window(d, ccs)
    if act:
        if act == "keep" and d.pop("released", False):
            return "claim"
        return act
    pending = d.get("pending_switch")
    if pending and V.ccs_match(pending.get("ccs"), ccs):
        return _accept_shell_switch(d, pending, ccs, lane)
    if pending and not V.ccs_match(pending.get("previous"), ccs):
        V.shell_cancel_switch(d)
    _forget_displaced_ticket(d, ccs, lane)
    if not d.get("bound"):
        return None
    if d.get("owner"):
        if role == "discuss":
            d.setdefault("discuss_seats", []).append(d["owner"])
        else:
            released = d.get("released")
            V.shell_retire_owners(d)
            if not released:
                d.update(bound=False, owner=None, successor=ccs, unbound_reason="新座位非續開交棒（%s）" % V.ccs8(ccs))
                return "drop"
    d["owner"] = ccs
    return "claim"


def _forget_displaced_ticket(d, ccs, lane):
    record = d.get("completed_switch")
    if not record or record["ccs"] == ccs or record.get("lane") != lane:
        return
    d.pop("completed_switch")
    if not d.get("bound"):
        V.shell_remember(d, record["ccs"], "claude")
        d["successor"] = ccs


def _load_discuss_lanes(d, lanes, acs_dir, ccs):
    if acs_dir is None:
        return
    from sv_relay import _own_mode_state

    for sid in [d.get("owner"), *d.get("discuss_seats", [])]:
        if sid and sid != ccs and sid not in lanes:
            mode = _own_mode_state(acs_dir, sid)
            if mode.get("role") == "discuss":
                lanes[sid] = [mode.get("topic"), bool(mode.get("chat"))]


def _claim_discuss_lane(d, ccs, lane, acs_dir):
    lanes = d.setdefault("discuss_lanes", {})
    if lanes.get(ccs) == lane:
        return False
    _load_discuss_lanes(d, lanes, acs_dir, ccs)
    others = [sid for sid, previous in lanes.items() if previous == lane and sid != ccs]
    if others:
        if d.get("owner") in others:
            d["owner"] = ccs
        d["discuss_seats"] = [sid for sid in d.get("discuss_seats", []) if sid not in others and sid != d.get("owner")]
        if (d.get("completed_switch") or {}).get("ccs") in others:
            d.pop("completed_switch")
    for sid in others:
        lanes.pop(sid)
        V.shell_remember(d, sid, d["provider"])
    lanes[ccs] = lane
    return True


def shell_claim(acs, role, ccs, apply=False, root=None):
    with shell_entry(acs, role, ccs, apply, root) as claim:
        return claim


import sv_config as V  # noqa: E402
