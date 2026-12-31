"""只在明示單一卡項且原鈴處理完畢後評估離線派工。"""
import hashlib
import json
import re
from pathlib import Path


def binding(targets, segments, items, request_id):
    if not request_id or len(targets) != 1 or len(segments) != 1 or len(items or ()) != 1:
        return None
    item, = items
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", item) and segments[0].strip() == f"{targets[0]} | {item}":
        return item
    return None


def prepare_binding(targets, segments, items, request_id, to, role):
    targets = list(dict.fromkeys(targets))
    if items and to == "develop" and role != "solo":
        return targets, binding(targets, segments, items, request_id)
    return targets, None


def request_digest(writer, role, to, segments, item):
    request = [writer, role, to, segments]
    if item:
        request.append(item)
    return hashlib.sha256(json.dumps(request).encode()).hexdigest()



def after_notify(rows, receipts, request_id, notify_args, notify_fn, *,
                 item, original, published, handoff):
    if not item or notify_fn or published != original or handoff:
        return
    row, = rows

    def skip(reason):
        row["offline_dispatch"] = dict(status="ineligible", reasons=[reason], delivered=False)

    if row.get("bell_status") != "已響鈴":
        skip("原鈴尚未確認送達")
        return  # 待送鈴須先回到呼叫端，不能等外派。
    notice = row.get("notify") or {}
    if notice.get("spawn_rc") in (0, 3) or notice.get("resume_rc") == 0 or notice.get("action") == "host_bell":
        skip("原鈴已喚醒收件端，交由原卡接手")
        return
    target = row["target_arg"]
    try:
        result = deliver(receipts[target], target, row, item, request_id, notify_args)
        if not result:
            return
        row["offline_dispatch"] = result
        if result.get("state") == "started" and result.get("worktree"):
            label = "可能仍在途" if result["status"] == "unconfirmed" or result.get("unconfirmed") else "已由 Codex 施工中"
            row["offline_note"] = f"{label}｜{result['worktree']}｜勿重做"
    except (Exception, SystemExit) as exc:
        # 原通知及其待補義務已先處理。
        skip(f"離線資格無法確認（{type(exc).__name__}）")


def _candidate(sv, directory, target, rel, notify_args):
    if any(getattr(notify_args, field, None) for field in ("force", "takeover", "live_ccs")):
        return "原鈴使用了明示的座位或喚醒覆寫"
    fm = sv.read_session_fm(directory, strict=True)
    live = sv.live_from_sessions()
    jobs = sv._agents_or_empty()
    plan = sv.notify_plan(
        target, to="develop", live=live, jobs=jobs, cfg=sv.load_config(getattr(notify_args, "config", None)),
        cards=getattr(notify_args, "cards", None), wake_reason="送件交辦")
    # 剛送過的原鈴可能讓純規劃讀到去重；仍須以下方的席位與信箱資料判定。
    offline_plan = plan["action"] in ("resume", "spawn") or (plan["action"] == "skip" and plan.get("dedup"))
    if plan.get("live"):
        return "原卡開發端已在線"
    if not offline_plan:
        return "原鈴後的通知狀態無法確認可離線派工"
    seats = sv.target_ccs_list(fm, "develop") + sv.target_ccs_list(fm, "discuss")
    if fm.get("solo_ccs"):
        seats.append(fm["solo_ccs"])
    if any(j.get("sessionId") and any(sv.ccs_match(j["sessionId"], seat) for seat in seats)
           and j.get("state") not in ("done", "blocked") for j in jobs):
        return "原卡仍有活動中的背景工作"
    if any(p["status"] != "offline" or p["host"] != "claude"
           for p in sv.seat_presence(seats, live, directory, legacy_match=True).values()):
        return "原卡有在線、宿主不符或狀態不明的座位"
    from sv_config import _shell_file

    shell = _shell_file(target, "develop", directory.parents[1])
    try:
        if any(p.name == shell.name or p.name.endswith("__" + shell.name) for p in shell.parent.iterdir()):
            return "原卡已保留開發端開窗票據"
    except FileNotFoundError:
        pass
    return _candidate_inbox(sv, directory, rel)


def _candidate_inbox(sv, directory, rel):
    turns = json.loads((directory / "SESSIONLIST.json").read_text(encoding="utf-8"))["turns"]
    if sum(t.get("path") == rel and bool(t.get("writer")) for t in turns) != 1:
        return "原交辦輪次無法唯一確認"
    if any(t.get("user") and not t.get("ai") for t in turns):
        return "原卡仍有未答的使用者回合"
    marker = directory / "INBOX.marker"
    if marker.is_symlink():
        return "原卡信箱索引路徑不明"
    marker_rows = marker.read_text(encoding="utf-8").splitlines()
    if any(len(line.split("\t")) != 3 for line in marker_rows) or len(sv._inbox_rows(directory)) != len(marker_rows):
        return "原卡信箱索引格式不明"
    latest, off = sv.inbox_state(directory, "develop")
    import inbox_claims

    doc = inbox_claims.load(directory, off)
    if not doc or rel in doc["items"] or latest != inbox_claims.index(rel):
        return "原交辦已被認領、已有更新交辦或認領帳不明"
    if inbox_claims.unread(directory, off, None, doc, merging=True) != [rel]:
        return "原交辦並非信箱唯一未讀項目"
    return None



def delivery_id(directory, request_id):
    return hashlib.sha256(json.dumps([str(directory.resolve()), request_id]).encode()).hexdigest()


def _write_intent(sv, directory, target, item, rel, notify_args, request_id, delivery):
    from sv_send import _save_send, _send_receipt_path

    with sv._card_lock(directory / sv.TURN_LOCK_NAME, timeout=1):
        path = _send_receipt_path(directory, request_id)
        receipt = json.loads(path.read_text(encoding="utf-8"))
        relative = Path(rel)
        if (not relative.parts or relative.parts[0] != "turns" or ".." in relative.parts
                or not re.fullmatch(r"[0-9]+-writer-[a-zA-Z0-9_-]+\.md", relative.name)):
            return "原交辦路徑格式不明"
        turn = directory / relative
        if turn.resolve() != directory.resolve() / relative or not turn.is_file():
            return "原交辦檔案無法確認"
        if turn.read_text(encoding="utf-8").strip() != f"{target} | {item}":
            return "原交辦檔案與卡項指標不符"
        reason = _candidate(sv, directory, target, rel, notify_args)
        if reason:
            return reason
        _save_send(path, dict(receipt, offline_intent=delivery))
        return None



def deliver(directory, target, row, item, request_id, notify_args):
    import offline_dispatch
    import session_views as sv

    segment, = row["segments"]
    delivery = delivery_id(directory, request_id)
    dispatch = offline_dispatch.current_dispatch()
    if (dispatch.root / "sessions" / directory.name).resolve() != directory.resolve():
        return offline_dispatch._claim_result("ineligible", "原卡與離線派工資料根不符")
    reason = _write_intent(sv, directory, target, item, segment["rel"], notify_args, request_id, delivery)
    if reason:
        return offline_dispatch._claim_result("ineligible", reason)
    # 原鈴已處理，卡片取號鎖也已釋放。
    return offline_dispatch.claim_item(dispatch, directory.name, item, delivery, target=target)
