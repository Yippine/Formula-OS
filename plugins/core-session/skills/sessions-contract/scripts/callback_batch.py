"""例行 callback 先進 INBOX，只有已響鈴且未讀的回報可以合併通知。"""
import contextlib
import fcntl
import json
import os
import re
from pathlib import Path
from time import time

import session_views as sv

RETRY_LIMIT = 3
STATE_NAME = ".callback-batch.json"
MARKER_RE = re.compile(r"(?m)^<!-- callback-source: (.+) -->\s*\Z")
EXCEPTION_RE = re.compile(r"待裁|待批|要你決定|阻塞|卡住|失敗|\b(?:blocked|blocking|failed|failure)\b", re.I)
QUIET_STATUS_RE = re.compile(r"(?:沒有|無)\s*(?:待裁|阻塞|失敗)|(?<![\d.])0\s*(?:項\s*)?失敗")


def stamp(source, work_id):
    return "<!-- callback-source: %s -->" % json.dumps(
        {"source": source, "work_id": work_id}, ensure_ascii=False
    ).replace("--", "\\u002d\\u002d")


def _report_marker(path):
    try:
        match = MARKER_RE.search(path.read_text(encoding="utf-8"))
        if match:
            marker = json.loads(match.group(1))
            if isinstance(marker["source"], str):
                return marker
    except Exception:  # noqa: BLE001
        pass   # 仍留在 unread，中心可逐筆收件
    return {}


def report_source(path):
    return _report_marker(Path(path)).get("source")


def groups(hub_dir, reports):
    """輸出每個工作一列，保留每份個別回報及來源（含同一工作重送的版本）。"""
    works = {}
    for rel in dict.fromkeys(reports):
        path = Path(hub_dir) / rel
        if not re.fullmatch(r"\d+-writer-callback-.+\.md", path.name) or path.name.endswith(".plain.md"):
            continue
        marker = _report_marker(path)
        if isinstance(marker.get("work_id"), str):
            works.setdefault(marker["work_id"], []).append({"report": str(rel), "source": marker["source"]})
    return [{"work_id": work_id, "sources": sources} for work_id, sources in works.items()]


@contextlib.contextmanager
def _lock(hub_dir):
    sv.require_acs_dir(hub_dir)
    with (hub_dir / ".callback-batch.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def _load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def _report_index(rel):
    return int(sv.TURN_NAME_RE.match(Path(rel).name).group("a"))


CLOCK_SKEW = 5   # WSL 校時會把時鐘往回拉不到 1 秒；容忍小幅倒退，免得剛送的鈴被當成沒送


def _recent(entry, now):
    return -CLOCK_SKEW <= now - entry["ts"] < sv.NOTIFY_DEDUP_SECONDS


def _unread_ring(hub_dir, last, now):
    if not last or not _recent(last, now):
        return False
    try:
        text = (hub_dir / ".session-check-offset").read_text(encoding="utf-8")
    except FileNotFoundError:
        text = (hub_dir / ".session-go-offset").read_text(encoding="utf-8")
    offset = int(text)
    rel = last["report"]
    if not 0 <= offset < _report_index(rel) or not (hub_dir / rel).is_file():
        return False
    with (hub_dir / "INBOX.marker").open(encoding="utf-8") as inbox:
        return any(writer.startswith("callback-") and path.rstrip("\n") == rel
                   for _, writer, path in (line.split("\t", 2) for line in inbox if line.count("\t") == 2))


def _save(path, state):
    sv._atomic_write(path, json.dumps(state, ensure_ascii=False) + "\n")


def _save_plan(path, state, rel, result):
    if result.get("inbox_max", 0) < _report_index(rel):
        return
    entry = {"report": rel, "ts": time()}
    status = result.get("result")
    if status in ("resume", "resume_next") or str(status).startswith("已響鈴（") or result.get("spawn_rc") in (0, 3):
        state["last"] = entry
    elif status == "待送鈴":
        sender = os.environ.get("CLAUDE_CODE_SESSION_ID")
        target = result.get("send_to_ccs") or result.get("target_ccs")
        if not sender or not target:
            return
        pending = {by: old for by, old in state.get("pending", {}).items() if _recent(old, entry["ts"])}
        pending[sender] = dict(entry, target=target)
        state["pending"] = pending
    else:
        return
    _save(path, state)


def record_sent(hub_dir, acs, to, inbox_max, target=None, alt=False):
    """成功的 SendMessage 或其人工記鈴備援；一般通知記帳沿原路走。"""
    result = sv.notify_record(acs, to, inbox_max, target=target, alt=alt)
    sender = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if to == "develop" and sender and target:
        _confirm_send(hub_dir, inbox_max, target, sender, result["ts"])
    return result


def _confirm_send(hub_dir, inbox_max, target, sender, sent_at):
    """以成功送鈴紀錄確認同一送件窗、目標窗及 INBOX 範圍的待送鈴。"""
    try:
        path = hub_dir / STATE_NAME
        if not path.is_file():
            return
        with _lock(hub_dir):
            state = _load(path) or {}
            pending = state.get("pending", {})
            entry = pending.get(sender)
            if entry and _recent(entry, sent_at) and sv.ccs_match(entry["target"], target):
                if inbox_max >= _report_index(entry["report"]) and sent_at >= state.get("last", {}).get("ts", 0) - CLOCK_SKEW:
                    state["last"] = {"report": entry["report"], "ts": sent_at}
                    del pending[sender]
                    _save(path, state)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError):
        pass   # 缺乏確認時下一筆照流程響鈴。


def notify_batch(hub_dir, rel, notify, out):
    path = hub_dir / STATE_NAME
    with _lock(hub_dir):
        state = _load(path) or {}
        if _unread_ring(hub_dir, state.get("last"), time()):
            return {"result": "例行回報已併批"}
        result = notify()
        try:
            _save_plan(path, state, rel, result)
        except Exception as exc:  # noqa: BLE001
            out["batch_error"] = str(exc)   # 鈴已處理，記錄失敗不重響。
        return result


def source_path_in(acs_dir, path):
    base = acs_dir.parents[2] if str(path).startswith(".ai-core/") else acs_dir
    return base / path


def prev_t1(a_dir, t1_index):
    """最近一則較早的開發端 T1；沒有則為 0。"""
    d = Path(a_dir) / "turns"
    tdir = d / "develop" if sv._is_split(a_dir) else d
    idx = [int(m.group("a")) for p in (tdir.glob("*-ai.md") if tdir.is_dir() else [])
           for m in [sv.TURN_NAME_RE.match(p.name)] if m]
    return max([i for i in idx if i < t1_index] or [0])


def load_task_items(a_dir, locate, out):
    """工作清單不可用時，保留已綁項的登記，讓其他回報照常往下。"""
    try:
        path = locate(a_dir)
        if not path:
            return []
        items = json.loads(path.read_text(encoding="utf-8")).get("items") or []
        if not isinstance(items, list):
            raise ValueError("items 不是陣列")
        return [item for item in items if isinstance(item, dict)]
    except Exception as exc:  # noqa: BLE001
        out.append({"result": "錯誤：無法讀取 TASKLIST.json，已綁工作項保留待回報（%s）" % exc})
        return []


def report_payload(content, source_path, report_status, digest, batch=True):
    return {"content": content, "digest": digest, "batch": batch,
            "source_path": str(source_path) if source_path else None, "report_status": report_status}


def prepare_report(a_dir, s_dir, cb, body, digest, batch, notify, source_path, report_status):
    """判定即時、摘要或合批路徑，並附上子卡來源。"""
    if not sv.hub_kind(sv.read_session_fm(s_dir)):
        return body, False, None, [], False
    child_report = not sv.hub_kind(sv.read_session_fm(a_dir))
    actionable = sv.t1_actionable(body)
    wake_refs = (sv.undecided_refs([a_dir, s_dir], body)
                 if not actionable and (digest or (child_report and batch)) else [])
    urgent = actionable or wake_refs or str(report_status).strip().lower() in ("blocked", "failed")
    work_id = None
    import internal_bell
    # 正式委派的結案與跨庫回報仍照原約定。只把明確的內部例行知會併入中心摘要。
    content = body.partition("\n")[2] if body.startswith("⟨callback|") else body
    info = (child_report and batch and a_dir.parent == s_dir.parent and not urgent_status(body, report_status)
            and internal_bell.information_only(content))
    to_digest = (digest or info) and not urgent
    if child_report and batch and notify and not urgent and not to_digest and not urgent_status(body, report_status):
        task = sv._task_of(a_dir)
        work_id = str(a_dir.parents[1].resolve() / "tasks" / task) if task else str(a_dir.resolve())
    if child_report:
        source = source_path or source_path_in(a_dir, cb["writer_turn"])
        body = body.rstrip() + "\n\n" + stamp(str(source), work_id) + "\n"
    return body, child_report, work_id, wake_refs, to_digest


def urgent_status(body, status):
    return EXCEPTION_RE.search(QUIET_STATUS_RE.sub("", body + "\n" + (status or "")))


def clear_retry(cb):
    for key in ("report_retry", "report_retry_attempts", "report_retry_error"):
        cb.pop(key, None)


def record_failure(cb, payload, error, retrying):
    attempts = cb.get("report_retry_attempts", 0) + int(retrying)
    cb.update(report_retry=payload, report_retry_attempts=attempts, report_retry_error=error)
    if attempts >= RETRY_LIMIT:
        cb["status"] = "failed"
        return "（已達重試上限；原文保留，請按回報 ID 補送）"
    return ""


@contextlib.contextmanager
def report_errors(out, cb, remember):
    """逐筆回報失敗，讓同一輪的其他 callback 照常投遞。"""
    try:
        yield
    except Exception as exc:  # noqa: BLE001
        error = str(exc)
        try:
            detail = remember(error) or ""
        except Exception as persist_exc:  # noqa: BLE001
            detail = "（重試登記失敗：%s）" % persist_exc
        out.append({"from_acs": cb["from_acs"], "id": cb["id"], "result": "錯誤：%s%s" % (error, detail)})


def write_report(s_dir, writer, body, apply, now, child_report, cb, retry, save):
    """寫入失敗時保留子卡原文，供下輪重試。"""
    try:
        return sv.turn_write(s_dir, "develop", "writer", body, writer=writer, apply=apply, now=now)
    except (RuntimeError, OSError, ValueError):
        if child_report and apply:
            cb["report_retry"] = retry
            save()
        raise


def _wake_role(s_dir):
    """HubIntakeRoute（261112）：中心 ACS 收回報叫開發端，一般 ACS 叫討論端。"""
    return "develop" if sv.hub_kind(sv.read_session_fm(s_dir)) else "discuss"


def notify_report(out, s_dir, src, rel, work_id, live, now, send):
    to = out["to"] = _wake_role(s_dir)

    def ring():
        # h3 驗本窗實際送鈴，由負責整批通知的送件窗入帳。
        sv.ring_ledger_add(src, rel, to=to, now=now)
        try:
            return send(src, live, to)
        except Exception as e:  # noqa: BLE001 — 響鈴失敗不回滾已落檔之回報
            return {"result": "notify 失敗：%s" % e}

    if work_id:
        try:
            out["notify"] = notify_batch(s_dir, rel, ring, out)
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError) as e:
            out["batch_error"] = str(e)
            out["notify"] = ring()
    else:
        out["notify"] = ring()


def collect_unread(acs_dir, out):
    if out["hub"].get("kind"):
        reports = groups(acs_dir, out["unread"])
        if reports:
            out["callback_batch"] = reports


def report_summary(reports):
    fields = ("from_acs", "result", "report_turn", "pointer", "redirected_from", "digest", "batch_error")
    notify_fields = ("result", "send_to", "message", "record_cmd")
    return [{k: r.get(k) for k in fields}
            | {k: r[k] for k in ("id",) if k in r}
            | {"notify": {k: (r.get("notify") or {}).get(k) for k in notify_fields}}
            for r in reports]


def digest_report(s_dir, s_acs, a, src, orig, cb, body, cid, apply, now, save):
    # HubDigestLaw：中心收到無待裁回報 → 入摘要帳，不寫 turn、不響鈴
    n = (sv.hub_digest_add(s_dir, body, "callback", now=now, cid=cid, acs=a) if apply
         else len(sv.hub_digest_load(s_dir)) + 1)
    dpath = ".ai-core/sessions/%s/%s" % (s_acs, sv.HUB_DIGEST_NAME)
    out = {"acs": a, "from_acs": src, "apply": bool(apply), "digest": {"path": dpath, "count": n}}
    if orig:
        out["redirected_from"] = orig
    # HubDigestLaw 入帳不看筆數：不論累積幾筆都不寫 turn、不響鈴（推翻舊「達門檻合成一則回報」）
    if not apply:
        out["result"] = "dry-run（將併入 %s 第 %d 筆；不寫 turn、不響鈴）" % (dpath, n)
        return out
    cb.update(status="done", report_turn="digest:%s#%d" % (dpath, n), fired=sv._tw_now(now))
    clear_retry(cb)
    save()
    out.update(result="digested", callback=cb, report_turn=cb["report_turn"], notify=None)
    return out


def report_body(a, cid, cb, content):
    head = "⟨callback|%s|%s⟩ ← 結案回報 %s%s" % (a, cid, cb.get("writer_turn"),
                                             "（item %s）" % cb["item"] if cb.get("item") else "")
    return content if content.lstrip().startswith("⟨") else head + "\n" + content
