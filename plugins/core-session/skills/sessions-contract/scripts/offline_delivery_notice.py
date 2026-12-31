"""以離線領取帳本追蹤原卡回報，送件收據負責補送。"""
import json
from pathlib import Path


def find_delivery(doc, delivery):
    return next((run for runs in doc["items"].values() for run in runs
                 if run.get("delivery") == delivery), None)


def result_for(run, status, *reasons):
    return dict(status=status, reasons=list(reasons), state=run["state"], worktree=run["worktree"],
                delivered=run["state"] == "completed" and bool(run.get("notified")),
                unconfirmed=bool(run.get("unconfirmed")))


def _message(run):
    if run.get("out_of_scope") or run.get("scope_check"):
        result = "施工範圍無法確認或超出允許範圍，請人工查核。"
    elif run.get("acceptance") and run["acceptance"]["status"] != "passed":
        result = "驗收未通過或曾中斷，請人工查核。"
    elif run.get("worker_lost"):
        result = "外派行程已中斷，請檢查產物後接手。"
    elif run["state"] == "completed":
        result = "外派成功，產物待原卡驗收。"
    else:
        result = "外派失敗或中斷，請檢查產物後接手。"
    return f"Codex 離線派工回報｜{result}\nworktree：{run['worktree']}"


def _recorded(sv, directory, target, request_id):
    from sv_send import _send_receipt_path

    try:
        doc = json.loads(_send_receipt_path(directory, request_id).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return False
    segments = doc["segments"]
    segment = segments.get("1") if len(segments) == 1 else None
    if not segment or not segment.get("written"):
        return False
    index = segment["entry"]["index"]
    if doc.get("rang"):
        return True
    try:
        with sv.notify_audit_path(target).open(encoding="utf-8") as audit:
            for line in audit:
                event = json.loads(line)
                if event.get("to") != "develop" or event.get("inbox_max") != index:
                    continue
                if event.get("bell_status") == "已響鈴":
                    return True
                if event.get("event") == "record" and event.get("target") not in (None, "", "no-bell"):
                    return True
    except FileNotFoundError:
        pass
    return False


def publish(dispatch, doc, run):
    """呼叫端持有離線帳本鎖。使用固定送件 ID，可恢復已寫未響的通知。"""
    import session_views as sv
    from sv_send import send_multi

    if run.get("notified"):
        return None
    target = run.get("notice_target") or run["card"]
    directory = Path(run["root"]) / "sessions" / run["card"]
    if sv.acs_dir_of(target)[0].resolve() != directory.resolve():
        raise ValueError("離線回報目標與原卡不符")
    request_id = f"offline-terminal-{run['delivery']}"
    notice = None
    if not _recorded(sv, directory, target, request_id):
        row, = send_multi([target], [_message(run)], writer="callback-offline",
                          role="develop", to="develop", apply=True, request_id=request_id)
        notice = row.get("notify")
        if row.get("bell_status") != "已響鈴":
            return notice
    run["notified"] = True
    try:
        dispatch.save(doc)
    except BaseException:
        run.pop("notified", None)
        raise
    return notice


def report_pending(dispatch, doc):
    for runs in doc["items"].values():
        for run in runs:
            if run.get("root") != str(dispatch.root.resolve()) or not run.get("delivery"):
                continue
            if run["state"] == "started":
                continue
            try:
                notice = publish(dispatch, doc, run)
                if notice and notice.get("result") == "待送鈴":
                    print(json.dumps(dict(target_arg=run.get("notice_target") or run["card"],
                                          delivery=run["delivery"], notify=notice), ensure_ascii=False))
            except (Exception, SystemExit) as exc:
                # 既有送件收據與外派結案紀錄留給下一次補送。
                print(json.dumps(dict(target_arg=run.get("notice_target") or run["card"],
                                      delivery=run["delivery"], result="結案回報待補送",
                                      error=type(exc).__name__), ensure_ascii=False))
