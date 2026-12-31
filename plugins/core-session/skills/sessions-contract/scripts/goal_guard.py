"""目標寫入前核對現任座位與驗收快照。"""
from contextlib import contextmanager
import os
from pathlib import Path


@contextmanager
def editable(directory, apply):
    import session_views as sv
    with sv.relay_lock(directory, apply):
        if apply and sv.relay_load(directory).get("pending"):
            raise RuntimeError("請先重試未完成的續開")
        yield


def current_seat(directory, role, ccs=None, *, latest=False):
    import session_views as sv
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not sid or (ccs and sid != ccs):
        return False
    try:
        bound = sv._bound_acs(sid)
        if not bound or Path(sv.acs_dir_of(bound)[0]).resolve() != Path(directory).resolve():
            return False
        fm = sv.read_session_fm(directory)
        if fm.get("status") in ("archived", "concluded"):
            return False
        ids = sv.target_ccs_list(fm, role)
        return sid in ids and (not latest or sid == (fm.get("discuss_last") or ids[-1]))
    except (OSError, ValueError, RuntimeError):
        return False


def supervisor(loc, ccs=None):
    from goal_ledger import center_dir
    center = center_dir(loc)
    return bool(center and current_seat(center, "discuss", ccs, latest=True))


def can_reset(directory, loc, ccs):
    import goal_ledger as gl
    if current_seat(directory, "develop"):
        return False
    return current_seat(directory, "discuss", ccs) or supervisor(loc, ccs) or gl.hub_developer(directory)


def can_transition(directory, loc, state, archive):
    import goal_ledger as gl
    if gl.hub_developer(directory, loc):
        return True
    return not archive and state in ("stopped", "awaiting-decision", "closed-incomplete") and supervisor(loc)


def snapshot(data, loc):
    e = data["entries"].get(loc["key"]) or {}
    return (loc["path"], loc["key"], e.get("goal"), e.get("goal_turn"), e.get("check"), e.get("state"), data.get("standing"))


def validate(directory, loc):
    """實跑期間不持中心鎖，落帳時再比對。"""
    import goal_ledger as gl
    import goal_check
    data = gl.load(loc["path"])
    try:
        error = goal_check.achieve_gate(directory, loc, data)
    except Exception as exc:
        raise RuntimeError("GoalCheckGate：驗收執行錯誤，保留目標（%s）" % exc) from exc
    if error:
        raise RuntimeError(error)
    return snapshot(data, loc)


def preflight(directory, receipt):
    import goal_ledger as gl
    loc = gl.locate_entry(directory)
    st = gl.sv.relay_load(directory)
    expected = validate(directory, loc) if loc else ()
    if receipt is not None:
        receipt.update(expected=expected, relay=(st.get("goal"), st.get("goal_turn")))


def expected_snapshot(directory, loc, op, apply, expected):
    """收工已預檢，僅直接清空的入口需要在此實跑。"""
    if expected is not None and bool(expected) != bool(loc):
        raise RuntimeError("GoalCheckGate：驗收期間所屬中心變動，請重試")
    if loc and apply and op == "clear" and expected is None:
        return validate(directory, loc)
    return expected


def verify(data, loc, expected):
    if expected is not None and snapshot(data, loc) != expected:
        raise RuntimeError("GoalCheckGate：驗收期間目標或判準變動，請重試")


def _delegated(parent, child, hub):
    """臨時中心僅管同中心的 children*，父子雙向登記且沿途仍有效。"""
    from goal_ledger import locate, sv
    seen = set()
    while child != parent and child not in seen:
        seen.add(child)
        fm = sv.read_session_fm(child)
        if not fm.get("parent") or fm.get("status") in ("archived", "concluded"):
            return False
        d = Path(sv.acs_dir_of(fm["parent"])[0])
        children = sv.read_session_fm(d).get("children")
        if (locate(d) or {}).get("hub") != hub or not isinstance(children, list) or child.name not in children:
            return False
        child = d
    return child == parent and bool(seen)


def hub_developer(acs_dir, loc):
    """限目標所屬正式中心，或同中心有效委派的臨時中心現任開發端。"""
    from goal_ledger import center_dir, sv
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
    src = sv._bound_acs(sid)
    if not src or not loc:
        return False
    try:
        d = Path(sv.acs_dir_of(src)[0])
        fm = sv.read_session_fm(d)
        center = center_dir(loc)
        if not center or not current_seat(d, "develop"):
            return False
        return d.resolve() == center.resolve() or (acs_dir is not None and sv.hub_kind(fm) == "temp" and _delegated(d, Path(acs_dir), loc["hub"]))
    except (OSError, ValueError, RuntimeError):
        return False
