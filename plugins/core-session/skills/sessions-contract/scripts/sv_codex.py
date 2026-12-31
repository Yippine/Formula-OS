"""Codex 單卡開發端：驗證本窗座位，以原引擎落帳，收尾可重試。"""
import contextlib
import hashlib
import json
import os
import re
import sys
from functools import partial
from pathlib import Path

import host_seat
import inbox_claims
import t1_head
from yaml import YAMLError
from sv_autodecide import _card_lock, _turn_write_core, _write_turn_count, _write_turn_ledger
from sv_busy import _emit
from sv_develop import DEVELOP_CLAIM_LOCK, _claim_fm, _develop_ai_max, _develop_unread, _enter_pack, _mode_state_doc
from sv_goal import goal_budget_line, goal_line
from sv_intake import close_gates
from sv_modes import hub_kind
from sv_notify_plan import consume_mark
from sv_notify_state import TURN_NAME_RE, card_handoff_path, ccs8, ccs_match, inbox_state, read_session_fm, target_ccs_list
from sv_pointer import path_pointer
from sv_relay import TURN_LOCK_NAME, _tw_global_max, _tw_now, pointer_lint

LOCAL_LOCK_TIMEOUT = 2
LOCAL_COMMANDS = ("develop-enter", "develop-close")


@contextlib.contextmanager
def _local_environment(project, card, sid):
    values = {"CODEX_SESSION_ID": sid, "CLAUDE_PROJECT_DIR": str(project), "CLAUDE_CODE_SESSION_ID": sid, "AI_CORE_ROOT": str(card.parent.parent),
              "SESSION_NO_AUTODECIDE": "1", "SESSION_ALLOW_REASK": None, "SESSION_CHAT_RECORD": None}
    previous = {key: os.environ.get(key) for key in values}
    try:
        for key, value in values.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def _local_support():
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))
    import fos_codex_local

    return fos_codex_local


def _local_sid(local, explicit=None):
    env_ids = {os.environ[key] for key in local.SID_VARS if os.environ.get(key)}
    sid = local.valid_sid(explicit or (next(iter(env_ids)) if len(env_ids) == 1 else None))
    if env_ids - {sid}:
        raise RuntimeError("--ccs 與本窗 Codex session ID 不符")
    return sid


def _local_project(local):
    project = local.project_from_cwd(Path.cwd())
    env_project = os.environ.get("FOS_CODEX_LOCAL_ROOT")
    if env_project and Path(env_project).resolve() != project:
        raise RuntimeError("本窗設定與工作樹不符")
    return project


def _installed_here():
    """只看設定檔在不在、不載入本機模組：沒安裝的專案與外掛佈局照舊走原本的進場與收尾。"""
    cwd = Path.cwd().resolve()
    for base in (cwd, *cwd.parents):
        manifest = base / ".codex" / "fos-local.json"
        if manifest.exists() or manifest.is_symlink():
            return True
        if (base / ".git").exists():
            break
    return False


def _uses_local_entry(args):
    installed_shell = os.environ.get("FOS_CODEX_LOCAL_ROOT")
    if getattr(args, "codex_local", False):
        return True
    if args.cmd in LOCAL_COMMANDS:
        return bool(installed_shell) or (host_seat.resolve()[0] == "codex" and _installed_here())
    if not installed_shell:
        return False
    local = _local_support()
    project = _local_project(local)
    installation = local.load_installation(project)
    return not ordinary_window(project, installation, _local_sid(local), local)


def ordinary_window(project, installation, sid, local):
    card = Path(installation["card"])
    if local.recorded_activation(project, card, sid):
        return False
    marker = local.load_object(local.marker_path(project, sid))
    if marker is not None and local.develop_enabled(project, card, sid):
        return False
    if local.load_object(local.mode_path(project, sid)) is not None:
        return False
    _safe_card_path(card, card / "SESSION.md")
    try:
        fm = read_session_fm(card)
    except FileNotFoundError:
        return True
    return not any(ccs_match(owner, sid) for owner in target_ccs_list(fm, "develop"))


def dispatch(args, prod_trail_flush):
    try:
        if _uses_local_entry(args):
            return run_local(args)
        if getattr(args, "consume", None):
            raise RuntimeError("--consume 只用於 Codex 本機收尾")
    except (OSError, RuntimeError, ValueError) as exc:
        print("錯誤：%s" % exc)
        return 2
    try:
        return args.fn(args)
    except RuntimeError as exc:
        print("錯誤：%s" % exc)
        return 1
    finally:
        prod_trail_flush()   # CommitTimingLaw：只清登記簿，留待 prod-sync 一併收。


def run_local(args):
    try:
        if args.cmd not in LOCAL_COMMANDS:
            raise RuntimeError("本機開發端只接受 develop-enter 與 develop-close")
        if any(getattr(args, flag, None) for flag in
               ("here", "force", "hub", "prod", "budget", "status", "force_notify", "flush", "flush_reason",
                "cards", "cards_hub", "config")):
            raise RuntimeError("本機開發端只接受單卡進場與本機收尾參數")
        local = _local_support()
        sid = _local_sid(local, args.ccs)
        project = _local_project(local)
        if os.environ.get("AI_CORE_HOOKS", "").strip().lower() in {"0", "off", "false"}:
            raise RuntimeError("FOS 守門已停用，本機開發端暫停")
        card = local.load_card(project)
        if args.acs != card.name:
            raise RuntimeError("本機開發端只接受安裝時選定的 ACS")
        local.require_develop(project, card, sid)
        mode_path = local.mode_path(project, sid)
        closing = args.cmd == "develop-close"
        # 收尾草稿可能來自 stdin，先驗座位並讀完，再進共用認領鎖重驗。
        lock = (_card_lock(card / DEVELOP_CLAIM_LOCK, timeout=LOCAL_LOCK_TIMEOUT)
                if args.apply else contextlib.nullcontext())
        # 認領及收尾皆先持認領鎖，再持一般 turn 寫入共用的取號鎖。
        enter_turn_lock = (_card_lock(card / TURN_LOCK_NAME, timeout=LOCAL_LOCK_TIMEOUT)
                           if args.apply and not closing else contextlib.nullcontext())
        with _local_environment(project, card, sid), contextlib.redirect_stdout(sys.stderr):
            if closing:
                fm, mode = verify_seat(project, card, sid, local, mode_path, operation=args.cmd)
                if not completed_close(mode):
                    require_claim(fm, mode, sid)
                src, digest = _draft(args, sid)
            with lock, enter_turn_lock:
                if args.apply:
                    local.require_develop(project, card, sid)
                fm, mode = verify_seat(project, card, sid, local, mode_path, operation=args.cmd)
                if closing:
                    if not completed_close(mode):
                        require_claim(fm, mode, sid)
                    out = close(args, project, card, sid, local, mode_path, mode, src, digest)
                else:
                    out = enter(args, project, card, sid, local, mode_path, mode)
        return _emit(out)
    except (OSError, RuntimeError, ValueError) as exc:
        print("錯誤：%s" % exc)
        return 2


def valid_mode(mode, card, sid):
    return (mode.get("codex_local") is True and mode.get("cc_session_id") == sid
            and mode.get("role") == "develop" and mode.get("acs_session_id") == card.name)


def eligible_card(card):
    _safe_card_path(card, card / "SESSION.md")
    try:
        fm = read_session_fm(card)
    except YAMLError as exc:
        raise RuntimeError("SESSION.md 的 frontmatter 格式無效") from exc
    if (not isinstance(fm, dict) or fm.get("status") != "active"
            or fm.get("mode") not in (None, "", "normal") or hub_kind(fm) or fm.get("solo_ccs") not in (None, "")):
        raise RuntimeError("請選一張作用中、一般開發模式的測試 ACS")
    return fm


def completed_close(mode):
    pending = mode.get("local_close") if mode else None
    return isinstance(pending, dict) and pending.get("completed") is True and mode.get("produced") is True


def verify_seat(project, card, sid, local, mode_path, *, operation=None, read_paths=()):
    with _local_environment(project, card, sid):
        fm = eligible_card(card)
    owner = fm.get("develop_ccs")
    mode = local.load_object(mode_path)
    if mode is not None and not valid_mode(mode, card, sid):
        raise RuntimeError("本窗無法確認持有 ACS 開發座位，請使用者核對現有持有者")
    if not ccs_match(owner, sid) and operation == "inspect" and read_paths and completed_close(mode):
        receipt, incomplete = read_delivery(project, card, sid, mode["local_close"], local)
        if receipt and not incomplete:
            # 只接受收據原檔及同卡帳本的實體路徑或工作樹掛載路徑。
            mount = project / ".ai-core/sessions" / card.name
            paths = (Path(receipt["path"]), _safe_card_path(card, card / "SESSIONLIST.json"))
            allowed = {alias: path for path in paths for alias in (path, mount / path.relative_to(card))}
            if all(path in allowed and path.resolve() == allowed[path] for path in read_paths):
                return fm, mode
    if card_handoff_path(mode_path.parent, sid).exists():
        raise RuntimeError("本窗已交棒，不能再認領或收尾")
    if ccs_match(owner, sid) or mode is None and owner in (None, "", []):
        return fm, mode
    if operation == "develop-close" and completed_close(mode):
        return fm, mode
    if (operation in ("develop-enter", "inspect") and mode is None
            and isinstance(owner, str) and local.SID_RE.fullmatch(owner)):
        previous = local.load_object(local.mode_path(project, owner))
        if previous and valid_mode(previous, card, owner) and completed_close(previous):
            receipt, incomplete = read_delivery(project, card, owner, previous["local_close"], local)
            if receipt and not incomplete:
                return fm, mode
    raise RuntimeError("本窗無法確認持有 ACS 開發座位，請使用者核對現有持有者")


def has_claim(fm, mode, sid):
    return (ccs_match(fm.get("develop_ccs"), sid) and mode is not None
            and type(mode.get("local_upto")) is int and mode["local_upto"] >= 0)


def require_claim(fm, mode, sid):
    if not has_claim(fm, mode, sid):
        raise RuntimeError("本窗尚未持有開發座位，請先 develop-enter --apply")


def _read_assignment(card, rel):
    # unread 已依 marker 和 TURN_NAME_RE 篩選，亦可能是對端的 ai turn。
    data = _safe_card_path(card, card / rel).read_bytes()
    if not data.decode("utf-8").strip():
        raise RuntimeError("交辦檔為空，未收件")
    return hashlib.sha256(data).hexdigest()


def _save_receipts(local, mode_path, mode):
    local.write_object(mode_path, mode)
    if local.load_object(mode_path) != mode:
        raise RuntimeError("本機收件或交付收據讀回不符")


def _verify_received(card, mode, requested):
    receipts = mode.get("receipts", {})
    if not isinstance(receipts, dict):
        raise RuntimeError("收件收據格式不符")
    for rel in requested:
        receipt = receipts.get(rel)
        if (not isinstance(receipt, dict) or receipt.get("state") != "已收未交"
                or receipt.get("sha256") != _read_assignment(card, rel)):
            raise RuntimeError("收件收據與交辦不符，請核對原件及本窗進場記錄")


def enter(args, project, card, sid, local, mode_path, mode):
    _safe_card_path(card, card / "INBOX.marker")
    _, off = inbox_state(card, "develop")
    _safe_card_path(card, card / inbox_claims.NAME)
    consume = {"skipped": True, "offset": off}
    unread = _local_unread(card, off, sid, locked=args.apply, repair=args.apply, report=consume)
    out = {"acs": card.name, "ccs": sid, "apply": bool(args.apply), "resumed": mode is not None,
           "exclusive": {}, "prod": None, "hub": None, "claimed": _claim_fm(card, sid, False),
           "mode": str(mode_path), "unread": unread, "consume": consume,
           "pack": _enter_pack(card), "result": "ok", "next": "讀交接包及本輪 unread，完成後以 develop-close 寫入 T1"}
    out["receipts"] = (mode or {}).get("receipts", {})
    if mode and mode.get("local_close"):
        out["next"] = "本窗已開始收尾，使用原稿重試相同的 develop-close"
        return out
    for rel in unread:
        path = card / rel
        if not path.resolve().is_relative_to(card) or not path.is_file() or path.is_symlink():
            raise RuntimeError("交辦索引包含不在卡內的檔案或失效的路徑")
    if args.apply:
        if mode is None:
            # 呼叫端已在共用認領鎖及取號鎖內核對原座位及收據。
            _claim_fm(card, sid, True)
            mode = _mode_state_doc(sid, card.name, "develop", None, _tw_now())
            mode.update(codex_local=True, enter_ai_max=_develop_ai_max(card))
        receipts = mode.setdefault("receipts", {})
        if not isinstance(receipts, dict):
            raise RuntimeError("收件收據格式不符")
        out["receipts"] = receipts
        mode["host"] = host_seat.host_info(sid, local_codex=True)
        mode.update(enter_offset=off or 0, local_upto=0, local_unread=[])
        # 每件讀完才擴大可交付前綴。下一件中斷時，前件的收件時間仍可讀回。
        for rel in unread:
            if rel in receipts:
                _verify_received(card, mode, [rel])
            else:
                receipts[rel] = dict(state="已收未交", sha256=_read_assignment(card, rel), received_at=_tw_now())
            mode["local_unread"].append(rel)
            mode["local_upto"] = int(TURN_NAME_RE.match(Path(rel).name)["a"])
            _save_receipts(local, mode_path, mode)
        if not unread:
            _save_receipts(local, mode_path, mode)
    return out


def _safe_card_path(card, path):
    if not path.is_relative_to(card) or path.resolve() != path:
        raise RuntimeError("卡片帳本路徑不可使用符號連結或跨出所選卡片")
    return path


def _draft(args, sid):
    if not args.model or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}", args.model):
        raise RuntimeError("請用 --model 傳入實際的 Codex 模型")
    src = sys.stdin.read() if args.from_file == "-" else Path(args.from_file).read_text(encoding="utf-8")
    src = t1_head.fill(src, ccs8(sid), args.model)
    header = "⟨develop|%s|%s⟩" % (t1_head.short_model(args.model), ccs8(sid))
    if not src.lstrip().startswith(header):
        raise RuntimeError("T1 檔頭須對應本窗模型與八碼座位 ID")
    if goal_line(src) or goal_budget_line(src) is not None:
        raise RuntimeError("請選一項可在測試卡內結案、無須更新中心目標的交辦")
    digest = hashlib.sha256((args.model + "\n" + src).encode("utf-8")).hexdigest()
    return src, digest


def _planned_turn(card, pending):
    rel = pending.get("rel")
    match = re.fullmatch(r"turns/(?:develop/)?([0-9]{3,})-ai\.md", rel) if isinstance(rel, str) else None
    if not match or int(match[1]) <= 0:
        raise RuntimeError("預定 T1 路徑格式錯誤，請先核對本機交付記錄")
    return _safe_card_path(card, card / rel), int(match[1])


def _matches_delivery(entry, sid, pending):
    receipt = entry.get("codex_close") or {}
    if not isinstance(receipt, dict):
        raise RuntimeError("SESSIONLIST 的本機交付記錄格式錯誤")
    return receipt.get("session_id") == sid and receipt.get("draft_sha256") == pending["draft_sha256"]


def _verify_delivery_entry(path, index, entry, sid, pending):
    if (entry.get("ai") != pending["rel"] or entry.get("role") != "develop" or int(entry.get("index", 0)) != index
            or not _matches_delivery(entry, sid, pending) or not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != entry["codex_close"].get("t1_sha256")):
        raise RuntimeError("T1 與本機交付記錄不一致，請先核對")


def _insert_delivery(turns, expected, index):
    same = [entry for entry in turns if int(entry.get("index", 0)) == index]
    if not same and not expected.get("user"):
        position = next((i for i, entry in enumerate(turns) if int(entry.get("index", 0)) > index), len(turns))
        turns.insert(position, expected)
    elif (len(same) == 1 and expected.get("user") and same[0].get("user") == expected["user"]
          and same[0].get("ccs") in (None, "", expected.get("ccs"))
          and not any(same[0].get(key) for key in ("ai", "ai_skipped", "writer", "path"))):
        same[0].update({key: expected[key] for key in ("ai", "role", "model", "codex_close", "ccs", "ai_host", "ai_ccs") if key in expected})
    else:
        raise RuntimeError("預定 T1 輪號或配對已變更，請先核對 SESSIONLIST")


def _repair_delivery(card, ledger, entry, index, missing_ledger, repair):
    count = int(read_session_fm(card).get("turn_count") or 0)
    missing_count = count < max(index, int(ledger.get("turn_count") or 0))
    if missing_ledger:
        if not all(isinstance(entry.get(key), str) and entry[key] for key in ("model", "ccs")):
            raise RuntimeError("預定 T1 缺少模型或座位記錄，請先核對")
        _insert_delivery(ledger["turns"], entry, index)
        if repair:
            _write_turn_ledger(card, ledger, _tw_now())
    if repair and (missing_count or missing_ledger):
        current = _tw_global_max(card, ledger["turns"])
        if count < current:
            _write_turn_count(card, current, _tw_now(), ensure=True)
    return missing_ledger or missing_count


def read_delivery(project, card, sid, pending, local, *, repair=False):
    path, index = _planned_turn(card, pending)
    ledger = local.load_object(card / "SESSIONLIST.json", {})
    turns = ledger.setdefault("turns", [])
    if not isinstance(turns, list) or any(not isinstance(entry, dict) for entry in turns):
        raise RuntimeError("SESSIONLIST 的輪次記錄格式錯誤")
    rows = [entry for entry in turns if _matches_delivery(entry, sid, pending)
            or pending["rel"] in (entry.get("ai"), entry.get("path"), entry.get("user"))]
    expected = pending.get("entry")
    if expected is not None and not isinstance(expected, dict):
        raise RuntimeError("預定 T1 的本機交付記錄格式錯誤")
    if not rows and not path.exists() and not pending.get("completed"):
        return None, False
    if len(rows) > 1 or not rows and (expected is None or pending.get("completed")):
        raise RuntimeError("無法核對 T1 的本機交付記錄，請先核對 SESSIONLIST")
    entry = rows[0] if rows else expected
    _verify_delivery_entry(path, index, entry, sid, pending)
    if expected is not None and (entry.get("user") != expected.get("user")
                                 or entry["codex_close"] != expected.get("codex_close")):
        raise RuntimeError("SESSIONLIST 與預定的本機交付記錄不一致，請先核對")
    incomplete = (int(read_session_fm(card).get("turn_count") or 0) < index if pending.get("completed")
                  else _repair_delivery(card, ledger, entry, index, not rows, repair))
    delivery = {"path": str(path), "index": index, "paired": bool(entry.get("user")),
                "pointer": delivery_pointer(project, card, pending["rel"])}
    return delivery, incomplete


def delivery_pointer(project, card, rel):
    return path_pointer(project / ".ai-core" / "sessions" / card.name / rel, acs_dir=card)


def _prepare_delivery(card, sid, local, mode_path, mode, pending, entry, content):
    if not ccs_match(eligible_card(card).get("develop_ccs"), sid):
        raise RuntimeError("落帳前已失去 ACS 開發座位持有權")
    _safe_card_path(card, card / entry["ai"])
    entry["ai_host" if entry.get("user") else "host"] = "codex"
    entry["codex_close"] = {"session_id": sid, "draft_sha256": pending["draft_sha256"],
                            "t1_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest()}
    # 舊版進場沒有 receipts，舊版已預定的 T1 也沒有 received。
    previous = pending.get("entry")
    use_receipts = "receipts" in mode if previous is None else "received" in previous["codex_close"]
    if pending.get("consume") and use_receipts:
        _verify_received(card, mode, pending["consume"])
        entry["codex_close"]["received"] = {rel: mode["receipts"][rel]["sha256"] for rel in pending["consume"]}
    pending.update(rel=entry["ai"], entry=entry)
    mode["local_close"] = pending
    local.write_object(mode_path, mode)


def _local_unread(card, off, sid, locked=False, repair=False, retry=(), report=None):
    if not (card / inbox_claims.NAME).exists() and not (repair and off):
        return _develop_unread(card, off)
    with contextlib.nullcontext() if locked else _card_lock(card / TURN_LOCK_NAME, timeout=LOCAL_LOCK_TIMEOUT):
        doc = inbox_claims.load(card, off, repair, report)
        if doc:
            for rel in retry:
                item = doc["items"].get(rel, {})
                if ccs_match(item.get("ccs"), sid, item.get("host"), "codex"):
                    doc["items"].pop(rel)
        return inbox_claims.unread(card, off, sid, doc, host="codex")


def _consume_upto(card, mode, requested, locked=False):
    offset = mode.get("enter_offset", 0)
    if not requested:
        return offset
    entered = mode.get("local_unread")
    if not isinstance(entered, list):
        raise RuntimeError("請先續跑 develop-enter --apply 取得本窗交辦清單")
    current = _local_unread(card, offset, mode["cc_session_id"], locked,
                            retry=requested if mode.get("local_close") else ())
    if entered[:len(requested)] != requested or current[:len(requested)] != requested:
        raise RuntimeError("--consume 須依 unread 順序指定從第一筆開始的連續交辦")
    # 新交付在落帳前核對原件。續跑已發布的 T1 由 close 核對落帳時的收據。
    if not mode.get("local_close") and "receipts" in mode:
        _verify_received(card, mode, requested)
    upto = int(TURN_NAME_RE.match(Path(requested[-1]).name)["a"])
    if len(current) > len(requested) and int(TURN_NAME_RE.match(Path(current[len(requested)]).name)["a"]) == upto:
        raise RuntimeError("--consume 須指定偏移範圍內的同輪交辦，避免略過未交付項目")
    return upto


def close(args, project, card, sid, local, mode_path, mode, src, digest):
    for rel in (inbox_claims.NAME, "SESSIONLIST.json", "INBOX.marker", ".session-check-offset", "turns", "turns/develop", TURN_LOCK_NAME):
        _safe_card_path(card, card / rel)
    pending = mode.get("local_close")
    requested = args.consume or []
    if pending is not None and (not isinstance(pending, dict) or pending.get("draft_sha256") != digest):
        raise RuntimeError("這個 session 已開始收尾，請使用同一份原稿與模型")

    if pending:
        recorded = pending.get("entry", {}).get("codex_close", {}).get("received")
        if recorded is not None:
            receipts = mode.get("receipts", {})
            if (not isinstance(receipts, dict) or not isinstance(recorded, dict)
                    or set(recorded) != set(pending.get("consume", []))):
                raise RuntimeError("交付清單與收件收據不符")
            for rel, sha in recorded.items():
                receipt = receipts.get(rel)
                if (not isinstance(receipt, dict) or receipt.get("sha256") != sha
                        or not completed_close(mode) and receipt.get("state") != "已收未交"
                        or completed_close(mode) and (receipt.get("state") != "已交付"
                                                      or receipt.get("delivery") != pending["rel"])):
                    raise RuntimeError("交付記錄與逐件收據不符")
        if not completed_close(mode) and "consume" not in pending:
            # 舊版預定的上限只代表看見哪些交辦，未記錄實際交付範圍。
            pending.update(upto=mode.get("enter_offset", 0), consume=[])
        if requested and requested != pending.get("consume"):
            raise RuntimeError("這個 session 已開始收尾，請使用同一批 --consume 交辦")
        if not completed_close(mode) and pending.get("consume"):
            if _consume_upto(card, mode, pending["consume"]) != pending["upto"]:
                raise RuntimeError("預定偏移與交付清單不符")
        lock = (_card_lock(card / TURN_LOCK_NAME, timeout=LOCAL_LOCK_TIMEOUT)
                if args.apply and not completed_close(mode) else contextlib.nullcontext())
        with lock:
            repair = args.apply and not completed_close(mode)
            if repair and not ccs_match(eligible_card(card).get("develop_ccs"), sid):
                raise RuntimeError("落帳前已失去 ACS 開發座位持有權")
            delivery, incomplete = read_delivery(project, card, sid, pending, local, repair=repair)
        if completed_close(mode) and (not delivery or incomplete):
            raise RuntimeError("T1 與本機交付記錄不一致，請先核對")
        if delivery:
            notice = {}
            if args.apply and not pending.get("completed"):
                notice = finish(card, mode_path, mode, local)
            result = "dry-run" if not args.apply and (incomplete or not pending.get("completed")) else "already-closed"
            return {"acs": card.name, "result": result, "apply": args.apply, "turn": delivery,
                    "receipts": mode.get("receipts", {}), **notice}

    upto = pending["upto"] if pending else _consume_upto(card, mode, requested)
    problem = close_gates(card, src, bounds=(mode.get("enter_offset", 0), mode["local_upto"]))
    if problem:
        raise RuntimeError(problem)
    if not args.apply:
        plan = _turn_write_core(card, "develop", "ai", src, ccs=sid, model=args.model)
        _safe_card_path(card, Path(plan["path"]))
        warnings = pointer_lint(src)
        if warnings:
            plan["pointer_warn"] = warnings
        plan["pointer"] = delivery_pointer(project, card, plan["rel"])
        return {"acs": card.name, "result": "dry-run", "apply": False, "turn": plan}
    if pending is None:
        pending = {"draft_sha256": digest, "upto": upto, "consume": requested}
    with _card_lock(card / TURN_LOCK_NAME, timeout=LOCAL_LOCK_TIMEOUT):
        _turn_write_core(card, "develop", "ai", src, ccs=sid, model=args.model, apply=True,
                         before_write=partial(_prepare_delivery, card, sid, local, mode_path, mode, pending), lock_held=True)
        delivery, incomplete = read_delivery(project, card, sid, pending, local)
        if not delivery or incomplete:
            raise RuntimeError("T1 未能讀回，請核對交付與帳本")
    mode = local.load_object(mode_path)
    notice = finish(card, mode_path, mode, local)
    return {"acs": card.name, "result": "ok", "apply": True, "turn": delivery, "receipts": mode["receipts"], **notice}


def finish(card, mode_path, mode, local):
    pending = mode["local_close"]
    requested = pending.get("consume", [])
    receipts = mode.setdefault("receipts", {})
    with _card_lock(card / TURN_LOCK_NAME, timeout=LOCAL_LOCK_TIMEOUT):
        if pending["upto"] != _consume_upto(card, mode, requested, locked=True):
            raise RuntimeError("預定偏移與交付清單不符")
    # consume_mark 自行取號鎖，完成逐件交付並只向前推進偏移。
    notice = consume_mark(card, upto=pending["upto"], ccs=mode["cc_session_id"], delivered=requested)
    for rel in pending.get("entry", {}).get("codex_close", {}).get("received", {}):
        receipts[rel].update(state="已交付", delivery=pending["rel"])
    pending["completed"] = True
    mode["produced"] = True
    _save_receipts(local, mode_path, mode)
    return notice or {}
