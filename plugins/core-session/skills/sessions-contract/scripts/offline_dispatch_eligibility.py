"""定義：離線派工的資格判定與計畫。
規則：只領可執行且通過資格檢查的項目；入帳意圖缺欄的舊項沿用原檢查。
架構：規劃與 worker 領件前共用資格判定。test=tests/test_offline_dispatch.py
流程：讀取卡與項目 → 判斷資格 → 取單一候選。
"""

import datetime as dt
import importlib
import json
import math
import os
import re
import subprocess
import time
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

import offline_dispatch_io as io
import offline_dispatch_worktree as worktrees
from offline_dispatch_io import AP, PP, DATA_ERROR, entity, json_doc, number, objects, pace, reorder, tio, valid_id, valid_slug

REL_FILE = re.compile(r"[\w.-]+(?:/[\w.-]+)*\Z")
RISK = re.compile(
    r"hooks?|[\w.-]+-contract|settings?|accounts?|secrets?|credentials?|\.env\b|"
    r"auth\.json|\.(?:gitmodules|gitattributes|ssh)\b|\.github/workflows|"
    r"(?:private|api)[-_ ]?keys?|\.(?:pem|key|p12|pfx)\b|"
    r"token|password|passwd|密碼|acme_key_|機密|密庫|憑證|金鑰|帳號|帳戶|設定檔|裁決權限|掛鉤", re.I
)
DECISION = re.compile(r"待[裁批]|提案中|退回|撤回|撤銷|作廢|\b(?:review|proposed|returned|pending|partial|reject(?:ed)?|void)\b", re.I)
TAIPEI = ZoneInfo("Asia/Taipei")
WINDOWS = {
    "seven_day": ("used", "resets_at", pace.WEEK),
    "five_hour": ("five_hour", "five_hour_resets_at", 5 * 3600),
}


def quota_mode(path, now):
    rows = objects(json_doc(path), "items")
    entries = {}
    for row in rows:
        key = row["id"]
        if (not isinstance(key, str) or (key != "mode" and not re.fullmatch(r"pause:[^:\s]+(?::[^:\s]+)?", key))
                or key in entries or not number(row["until"])):
            raise ValueError("停卡帳本有不明或重複的條目")
        entries[key] = row
    mode = entries.get("mode", {})
    if mode.get("until", 0) > now and "only_account" in mode and not valid_slug(mode["only_account"]):
        raise ValueError("停卡帳本限定的帳號不明")
    if mode.get("until", 0) <= now:
        mode = {}
    validate_caps(mode)
    return mode, {key[6:] for key, row in entries.items() if key.startswith("pause:") and row["until"] > now}


def validate_caps(mode):
    caps, reserve = mode.get("caps", {}), mode.get("reserve", {})
    if (not isinstance(caps, dict) or not isinstance(reserve, dict)
            or not number(mode.get("daily", 0), high=100)
            or any(not number(v, high=1) for v in reserve.values())
            or math.fsum(reserve.values()) >= 1):
        raise ValueError("額度上限或預留比例不明")
    if "codex" in caps:
        cap = caps["codex"]
        if not isinstance(cap, dict) or not number(cap.get("at"), high=100) or not number(cap.get("until")):
            raise ValueError("Codex 上限不明")


def latest_human(cards):
    latest = 0.0
    for card in cards:
        index = card.with_name("SESSIONLIST.json")
        if index.is_symlink():
            raise ValueError("真人活動索引不可為連結")
        try:
            turns = objects(json_doc(index), "turns")
        except DATA_ERROR:
            latest = max(latest, index.stat().st_mtime)
            continue
        for turn in turns:
            if not turn.get("user") and turn.get("writer") != "main":
                continue
            try:
                value = dt.datetime.fromisoformat(turn.get("updated") or turn["created"])
                if value.utcoffset() is None:
                    value = value.replace(tzinfo=TAIPEI)
                latest = max(latest, value.timestamp())
            except (ValueError, TypeError, KeyError, OverflowError, OSError):
                latest = max(latest, index.stat().st_mtime)
    return latest or None


def card_index(root):
    """以 SESSION.md 的 task 綁定卡，保留共用 TASKLIST 的歧義。"""
    sessions = PP.hub_cards_dir(root)
    cards, task_cards = {}, defaultdict(list)
    for directory in sorted(sessions.iterdir()):
        if directory.name.startswith(".") or directory.name == "archived" or not directory.is_dir():
            continue
        card = entity(root, "sessions", directory.name, "SESSION.md")
        if directory.is_symlink() or card.is_symlink():
            raise ValueError("卡路徑不可為連結")
        try:
            body = card.read_text(encoding="utf-8")
        except FileNotFoundError:
            # sessions 底下另有卷軸、索引等非卡目錄。
            if card.with_name("SESSIONLIST.json").exists():
                raise
            continue
        status = PP.fm_scalar(body, "status")
        task = PP.fm_scalar(body, "task")
        problems = []
        if status in (None, "", "null", "~"):
            problems.append("SESSION.md 缺 status")
        if not valid_slug(task) or task == "null":
            problems.append("SESSION.md 的 task 缺漏或不明")
        cards[directory.name] = (card, status, body, problems)
        if valid_slug(task) and task != "null":
            task_cards[task].append(directory.name)
    return cards, task_cards


def card_routes(roots):
    """共用資料根的卡，須從 hub-cards 唯一確認 Git 專案。"""
    import yaml

    routes = defaultdict(list)
    for root in roots:
        for path in dict.fromkeys([*PP.hub_cards_files(root), PP.system_hub_cards_path(root)]):
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                continue
            except yaml.YAMLError as exc:
                raise ValueError("中心卡檔無法解析") from exc
            if not isinstance(data, dict):
                raise ValueError("中心卡檔格式不明")
            for repo, cards in data.items():
                if str(repo).startswith("_"):
                    continue
                if not isinstance(cards, dict):
                    raise ValueError("中心卡檔的專案欄格式不明")
                for title, body in cards.items():
                    if str(title).startswith("_"):
                        continue
                    for ref in PP._card_acs(body):
                        prefix, _, acs = ref.rpartition(":")
                        routes[acs].append((prefix or repo, str(title)))
    return routes


def dependency_ids(item):
    deps = item.get("depends_on", [])
    deps = [deps] if valid_id(deps) else deps
    if not isinstance(deps, list) or not all(valid_id(dep) for dep in deps):
        return None
    return [str(dep) for dep in deps]


def dependency_reason(item, by_id, today):
    if reorder.is_blocked({k: item[k] for k in reorder.BLOCK_KEYS if k != "depends_on" and k in item}, today):
        return "有阻塞欄位或尚未到期"
    deps = dependency_ids(item)
    if deps is None:
        return "依賴格式不明"
    if any(len(by_id[dep]) != 1 or by_id[dep][0].get("status") not in ("completed", "done") for dep in deps):
        return "依賴未完成或無法唯一確認"
    return None


def decision_phases(card):
    """裁決正本由既有 phase_ledger 解析，TASKLIST 的 phase 可能尚未同步。"""
    if os.environ.get("DECISION_LEDGER_EXCLUSIONS"):
        raise ValueError("裁決來源有外部排除設定")
    module = importlib.import_module("phase_ledger")
    docs = AP.all_turn_dirs(card.parent)
    index = card.with_name("SESSIONLIST.json")
    if index.is_symlink() or any(d.is_symlink() for d in docs):
        raise ValueError("裁決來源不可為連結")
    turns = module.DL._turn_files(card.parent)
    files = {f for _, _, f in turns}
    for turn in objects(json_doc(index), "turns"):
        for rel in (turn.get("ai"), turn.get("user"), turn["path"] if turn.get("writer") else None):
            if rel is not None and (Path(rel).is_absolute() or card.parent / rel not in files):
                raise ValueError("裁決來源的 turn 缺漏或不明")
    if any(f.parent not in docs or f.is_symlink() or not f.is_file() for f in files):
        raise ValueError("裁決來源路徑不明")
    decision_ids = set()
    for turn_number, kind, path in turns:
        # 裁決解析器會替換壞字元，先確認原始紀錄可完整解碼。
        lines = path.read_text(encoding="utf-8").splitlines()
        if kind != "ai":
            continue
        sequence = 0
        for i, line in enumerate(lines):
            if not module.DL.PEND_RE.match(line):
                continue
            proposal = module.DL.parse_pending(line, turn_number, sequence + 1, module.DL.bullets(lines, i))
            if proposal:
                sequence += 1
                did = module.DL._canon(proposal["id"])
                if did in decision_ids:
                    raise ValueError("裁決編號重複")
                decision_ids.add(did)
    return module.phases(card.parent)


def intake_sources(card):
    sv = importlib.import_module("session_views")
    directory = card.parent
    inbox = directory / "INBOX.marker"
    if inbox.is_symlink() or not inbox.is_file():
        raise ValueError("交辦索引缺漏或不明")
    docs = AP.all_turn_dirs(directory)
    if any(d.is_symlink() for d in docs):
        raise ValueError("交辦來源不可為連結")
    rels = set()
    for _, _, writer, rel in sv._inbox_rows(directory):
        if not sv.is_user_writer(writer):
            continue
        path = directory / rel
        if (rel != path.relative_to(directory).as_posix() or path.parent not in docs
                or path.is_symlink() or not path.is_file()):
            raise ValueError("交辦來源路徑缺漏或不明")
        if sv._quote_paragraphs(path.read_text(encoding="utf-8")):
            rels.add(rel)
    sources = defaultdict(list)
    for row in sv.round_asks(directory, rels)["files"]:
        for src in row["intake_src"]:
            sources[src].append(row["path"])
    return sources


def offline_paths(item):
    paths = item.get("offline_paths")
    if isinstance(paths, list) and paths and all(
        isinstance(p, str) and REL_FILE.fullmatch(p) and not {".", "..", ".git"}.intersection(p.split("/"))
        for p in paths
    ):
        return set(paths)
    return None


def scope_reason(item, card, title):
    if RISK.search(json.dumps([card, title, item], ensure_ascii=False)):
        return "涉及高風險範圍"
    if item.get("risk") not in (None, "low") or item.get("high_risk") not in (None, False):
        return "風險欄位未確認為低風險"
    if offline_paths(item) is None:
        return "缺可確認的 offline_paths（repo 相對檔案）"
    return None


# 只有已呈現在提示或由既有守門明確執行的欄位能走離線派工。
OFFLINE_FIELDS = frozenset("""
    id title description plain content offline_paths offline_ok status phase src intake_src
    acceptance_argv quota_budget_pp risk high_risk provisional verdict claim kind work_mode note intent
""".split()) | frozenset(reorder.BLOCK_KEYS) | {"depends_on"}


def item_reasons(item, by_id, today):
    reasons = []
    if item.get("intent", "run") != "run":
        reasons.append("入帳意圖尚未允許派工")
    if item.get("claim") is not None:
        reasons.append("已有工具認領此項")
    if item.keys() - OFFLINE_FIELDS:
        reasons.append("卡項含未納入外派提示或守門的欄位")
    if item.get("offline_ok") is not True:
        reasons.append("未明示 offline_ok=true")
    if item.get("status") not in ("pending", "in_progress"):
        reasons.append("status 非 pending 或 in_progress")
    if not valid_id(item.get("id")) or len(by_id[str(item.get("id"))]) != 1:
        reasons.append("item id 缺漏或重複")
    phase = item.get("phase")
    if item.get("work_mode") not in (None, "iterate"):
        reasons.append("work_mode 非可自決的 iterate")
    if (phase != "approved" or item.get("provisional")
            or item.get("kind") not in (None, "review", "iterate")
            or DECISION.search(str(item.get("verdict") or ""))
            or re.search(r"待[裁批]|退回|\b(?:proposed|returned)\b", str(item.get("title") or ""), re.I)):
        reasons.append("有未裁決、退回或無法確認的階段")
    dep = dependency_reason(item, by_id, today)
    if dep:
        reasons.append(dep)
    if not valid_acceptance(item.get("acceptance_argv")):
        reasons.append("缺可確認的 acceptance_argv")
    if not valid_budget(item.get("quota_budget_pp")):
        reasons.append("缺可確認的 quota_budget_pp")
    return reasons


def valid_budget(budget):
    return (isinstance(budget, dict) and "seven_day" in budget and budget.keys() <= WINDOWS.keys()
            and all(number(pp, high=100) and pp > 0 for pp in budget.values()))


def valid_acceptance(argv):
    return (isinstance(argv, list) and bool(argv)
            and all(isinstance(arg, str) and "\0" not in arg for arg in argv) and bool(argv[0].strip()))


def quota_windows(got, now, weekly_only_plan=None):
    windows = WINDOWS
    if (weekly_only_plan and got.get("plan") == weekly_only_plan
            and all(key in got and got[key] is None for key in WINDOWS["five_hour"][:2])):
        windows = {"seven_day": WINDOWS["seven_day"]}
    if (got.get("error") or not number(got.get("ts"), max(0, now - pace.TTL), now)
            or now - got["ts"] >= pace.TTL
            or any(not number(got.get(used), high=100)
                   or not number(got.get(reset), now, got["ts"] + span + 60)
                   or got[reset] <= now for used, reset, span in windows.values())):
        raise ValueError("讀不到有效的 Codex 週額度或 5 小時額度")
    return windows


def quota_reason(plan, mult, got, mode, now, *, budget=None, reserved=(), weekly_only_plan=None):
    if not isinstance(plan, dict) or not number(plan.get("usd"), low=1) or (
            "pace_as_usd" in plan and not number(plan["pace_as_usd"], low=1)):
        return "讀不到 Codex 方案或節奏設定"
    try:
        windows = quota_windows(got, now, weekly_only_plan)
    except ValueError as exc:
        return str(exc)
    # judge 會依 mode 計算上限與預留，沒有有效上限時沿用線性節奏。
    result = pace.judge("codex", plan, mult, got, now, mode)
    if result["note"] or result["state"] == "unknown" or not number(result.get("mult")) or result["mult"] <= 0:
        return "Codex 方案或額度倍率不明"
    if result.get("capped") or any(got[used] >= 100 - pace.MARGIN for used, _, _ in windows.values()):
        return "Codex 額度已到上限或保留線"
    if got["used"] >= result["target"] or result["gap"] >= 0:
        return "Codex 用量未低於節奏"
    if budget is not None:
        if not valid_budget(budget) or budget.keys() != windows.keys():
            return "quota_budget_pp 與 Codex 額度窗口不符"
        if any(hold.keys() != windows.keys() or any(hold[name]["resets_at"] != got[reset]
               for name, (_, reset, _) in windows.items()) for hold in reserved):
            return "Codex 在途預留與目前額度窗口不符"
        cap = pace.cap_of("codex", got["resets_at"], result["mult"], mode, now)
        reserve = mode.get("daily", 0) * result["mult"] * math.fsum(mode.get("reserve", {}).values())
        weekly_limit = (cap[0] if cap else result["target"]) - reserve
        for name, (used, _, _) in windows.items():
            limit = weekly_limit if name == "seven_day" else 100
            if math.fsum([got[used], budget[name], *(hold[name]["pp"] for hold in reserved)]) >= limit - pace.MARGIN:
                return f"Codex {name} 額度不足以預留本件預算"
    return None


def owner_account(root):
    """本窗方案或模型帳本限定的帳號；沒限定 → None。"""
    store = io.sibling("ledgers-contract", "ledger_store")
    values = store.read(store.Ctx(root, "ray", "mech:offline_dispatch"), "ai-plans").get("values") or {}
    book = io.sibling("ai-core-contract", "model_choice").resolved(root=root)
    return values.get("only_account") or book.get("_external_account")


def codex_plan(root):
    store = io.sibling("ledgers-contract", "ledger_store")
    doc = store.read(store.Ctx(root, "ray", "mech:offline_dispatch"), "ai-plans")
    mult = json_doc(pace.MULT).get("codex", {})
    return doc.get("values", {}).get("codex"), mult


def cached_usage(now):
    try:
        cache = json_doc(pace.CACHE)
    except FileNotFoundError as exc:
        raise ValueError("週額度快照缺檔") from exc
    except ValueError as exc:
        raise ValueError("額度快照格式錯誤") from exc
    except OSError as exc:
        raise ValueError("額度快照無法讀取") from exc
    if "codex" not in cache:
        if any(key.startswith("codex:") for key in cache):
            raise ValueError("週額度快照使用登入範圍鍵，乾跑無法核對帳號")
        raise ValueError("快照缺 Codex 週額度紀錄")
    data = cache["codex"]
    if not isinstance(data, dict) or not number(data.get("ts"), high=now):
        raise ValueError("Codex 快照項目或時間戳格式錯誤")
    if now - data["ts"] >= pace.TTL:
        raise ValueError("額度快照已過期")
    if data.get("error"):
        raise ValueError("週額度快照記載查詢失敗")
    if not number(data.get("used"), high=100) or not number(data.get("resets_at"), high=data["ts"] + pace.WEEK + 60):
        raise ValueError("週額度用量或重置時間缺漏或格式錯誤")
    if data["resets_at"] <= now:
        raise ValueError("快照的週額度已重置")
    return data


def _reverse_lines(stream):
    """分塊倒讀，跨區塊的大行要完整解析。"""
    end = stream.seek(0, os.SEEK_END)
    if not end:
        raise ValueError("空白對話檔")
    parts = []
    while end:
        size = min(end, 65536)
        end -= size
        stream.seek(end)
        block = stream.read(size)
        if len(block) != size:
            raise ValueError("對話檔讀取不完整")
        lines = block.split(b"\n")
        if len(lines) == 1:
            parts.append(block)
            continue
        if lines[-1] or parts:
            yield lines[-1] + b"".join(reversed(parts))
        yield from reversed(lines[1:-1])
        parts = [lines[0]]
    yield b"".join(reversed(parts))


def _claude_input(row):
    """真人輸入只會落在 user、queued_command 附件與佇列列；其他類型隨版本增加，一律不算。"""
    kind = row["type"]
    src = row
    if kind == "attachment":
        src = row["attachment"]
        if src["type"] != "queued_command":
            return False
    elif kind == "queue-operation":
        if row["operation"] in ("dequeue", "remove", "popAll"):
            return False
        if row["operation"] != "enqueue":
            return True
        if "content" not in row:  # 無內文的入列；真人文字之後仍會落在 user／queued_command 列
            return False
    elif kind != "user":
        return False
    if any(obj.get(key) is True for obj in (row, src)
           for key in ("isMeta", "isSidechain", "isCompactSummary")):
        return False
    origin = src.get("origin", row.get("origin"))
    if isinstance(origin, dict):
        origin = origin.get("kind")
    if origin in ("task-notification", "peer", "cross-session", "hook"):
        return False
    if origin is not None:
        return True
    if kind == "queue-operation":
        # 佇列尚未附上 origin，沿用 sv_talk 辨認的通知封套。
        return not row["content"].lstrip().startswith(("<task-notification>", "<cross-session-message ",
                                                       "<agent-message ", "[Cross-session delivery notice]"))
    if kind == "user":
        content = row["message"]["content"]
        if isinstance(content, list) and content and all(b["type"] == "tool_result" for b in content):
            return False
    return True


def _codex_input(row):
    """同一則輸入可分別記在 response_item 和事件中，回傳各自的紀錄種類。"""
    kind = row["type"]
    if kind in ("session_meta", "turn_context", "compacted", "world_state", "token_usage_record"):
        return None
    payload = row["payload"]
    subtype = payload["type"]
    if kind == "event_msg":
        if subtype == "user_message":
            return subtype, payload.get("turn_id")
        if subtype == "item_completed" and payload["item"]["type"] == "UserMessage":
            return "UserMessage", payload.get("turn_id")
        if subtype in ("item_completed", "task_started", "task_complete", "token_count",
                       "thread_settings_applied", "agent_message", "agent_reasoning",
                       "agent_reasoning_raw_content", "turn_aborted", "context_compacted"):
            return None
    if kind == "response_item":
        if subtype in ("reasoning", "function_call", "function_call_output", "custom_tool_call",
                       "custom_tool_call_output", "web_search_call", "additional_tools",
                       "configuration_update", "local_shell_call", "image_generation_call"):
            return None
        if subtype == "message":
            if payload["role"] in ("developer", "system", "assistant", "tool"):
                return None
            if payload["role"] == "user":
                meta = payload.get("internal_chat_message_metadata_passthrough") or {}
                kinds = meta.get("content_item_kinds")
                if (isinstance(kinds, list) and kinds and len(kinds) == len(payload["content"])
                        and all(k in ("agents_md.instructions", "environments.environment_context") for k in kinds)):
                    return None
                return "message", meta.get("turn_id")
    raise ValueError("未知的 Codex 紀錄")


def _native_input(path, codex, since):
    with path.open("rb") as stream:
        header = json.loads(stream.readline()) if codex else {}
        is_exec = codex and header["type"] == "session_meta" and header["payload"].get("source") == "exec"
        seen = set()
        prompt_turn = None
        for line in _reverse_lines(stream):
            row = json.loads(line)
            # 索引與統計列多半沒有 timestamp，不能用來截斷掃描。
            if not codex and row["type"] not in ("user", "attachment", "queue-operation"):
                continue
            stamp = dt.datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
            if stamp.utcoffset() is None:
                raise ValueError("缺時區")
            recent = stamp.timestamp() >= since
            if not recent and not seen:
                break
            if not codex:
                if _claude_input(row):
                    return True
                continue
            entry = _codex_input(row)
            if entry:
                # exec 只豁免首則。回溯舊 prompt，僅合併同一 turn 的不同紀錄。
                channel, turn = entry
                if not is_exec or channel in seen:
                    return True
                if seen and (not isinstance(turn, str) or not turn or turn != prompt_turn):
                    return True
                seen.add(channel)
                prompt_turn = turn
        return False


def recent_native_activity(since):
    """mtime 只用於初篩。回傳有近期真人輸入或無法判讀的檔名。"""
    delegate = io.sibling("agy-delegate", "agy_delegate")
    core = delegate.C
    provider = core.load_provider("codex")
    codex_homes = {core.account_home(provider, core.SELF)}
    if os.environ.get("CODEX_HOME"):
        codex_homes.add(Path(os.environ["CODEX_HOME"]).expanduser())
    accounts = core.accounts_root(provider)
    try:
        codex_homes.update(path for path in accounts.iterdir() if path.is_dir())
    except FileNotFoundError:
        pass
    claude_projects = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    sources = [(claude_projects, "")]
    sources.extend((home / "sessions", "rollout-") for home in codex_homes)
    sources.extend((home / "archived_sessions", "rollout-") for home in codex_homes)

    def missing_root_only(error):
        if not isinstance(error, FileNotFoundError) or Path(error.filename) != directory:
            raise error

    for directory, prefix in sources:
        for current, _, files in os.walk(directory, onerror=missing_root_only):
            for name in files:
                if not name.startswith(prefix) or not name.endswith(".jsonl"):
                    continue
                path = Path(current) / name
                try:
                    if path.stat().st_mtime >= since and _native_input(path, bool(prefix), since):
                        return name
                except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
                    return name
    return None


def activity(dispatch, card_data, now, report):
    records = list(card_data.values())
    for root in dispatch.roots():
        if root == dispatch.root.resolve():
            continue
        other, _ = card_index(root)
        records.extend(other.values())
    inputs = [card for card, status, _, problems in records
              if (status == "active" and not problems) or card.with_name("SESSIONLIST.json").is_file()]
    last = latest_human(inputs)
    if last is None or not 0 < last <= now:
        report.append("最近真人輸入時間讀不到或不合理")
    elif now - last <= dispatch.idle_seconds:
        report.append("使用者最近仍有真人輸入")
    elif name := recent_native_activity(now - dispatch.idle_seconds):
        report.append(f"本機對話紀錄有近期真人輸入或無法判讀，無法確認使用者離線（{name}）")


def card_check(dispatch, cards, card, stopped, routes):
    reasons, title = [], ""
    if not card:
        return ["所屬卡缺漏或共用 TASKLIST，無法唯一確認"], title
    path, status, body, problems = cards[card]
    reasons.extend(problems)
    if status != "active":
        reasons.append("卡非 active")
    entries = routes.get(card, [])
    title = PP.fm_scalar(body, "title") or ""
    if len(entries) == 1:
        repo, name = entries[0]
        title += " " + name
        if repo != dispatch.repo_name:
            reasons.append("卡屬於其他專案")
        if " | " in name:
            reasons.append("卡有前置阻塞")
    elif entries or path.parents[2].resolve() != (dispatch.repo / ".ai-core").resolve():
        reasons.append("卡的 Git 專案無法唯一確認")
    # 無 repo 前綴是全域停卡；前綴不明時同名亦採停卡。
    if any(key.rsplit(":", 1)[-1] in {card, *(name for _, name in entries)} for key in stopped):
        reasons.append("卡已暫停")
    if not reasons:
        owner_reason = working_card_reason(path)
        if owner_reason:
            reasons.append(owner_reason)
    return reasons, title


def working_card_reason(card):
    import yaml

    try:
        sv = importlib.import_module("session_views")
        fm = sv.read_session_fm(card.parent)
        seats = sv.target_ccs_list(fm, "develop")
        if fm.get("solo_ccs"):
            seats.append(fm["solo_ccs"])
        if not all(valid_slug(sid) for sid in seats):
            raise ValueError("座位格式不明")
        if seats:
            statuses = sv.seat_presence(seats, sv.live_from_sessions(), card.parent, legacy_match=True)
            if any(statuses[sid]["status"] == "online" for sid in seats):
                return "卡已有開發端或 solo 端在線"
            if any(statuses[sid]["status"] != "offline" for sid in seats):
                return "無法確認卡的開發端或 solo 端是否在線"
    except (ImportError, yaml.YAMLError, *DATA_ERROR):
        return "卡的開發端或 solo 端資料讀不到或格式不明"
    return None


def check_scope(dispatch, revision, paths):
    tree = io.git(dispatch.repo, "ls-tree", "-z", revision, "--", *paths)
    ordinary = {row.split("\t", 1)[1] for row in tree.split("\0")
                if row.startswith(("100644 blob ", "100755 blob "))}
    if set(paths) != ordinary:
        raise ValueError("編輯路徑包含非一般檔案或無法確認")


def plan_inputs(dispatch, now, issues):
    mode, stopped = {}, set()
    try:
        mode, stopped = quota_mode(dispatch.pause, now)
    except DATA_ERROR:
        issues.append(f"停卡帳本讀不到或格式不明（{dispatch.pause}）")
    try:
        cards, task_cards = card_index(dispatch.root)
    except DATA_ERROR:
        cards, task_cards = {}, {}
        issues.append(f"卡資料讀不到或格式不明（{PP.hub_cards_dir(dispatch.root)}）")
    try:
        activity(dispatch, cards, now, issues)
    except DATA_ERROR:
        issues.append("真人輸入紀錄讀不到或格式不明")
    try:
        routes = card_routes(dispatch.roots())
    except DATA_ERROR:
        routes = {}
        issues.append("中心卡檔讀不到或格式不明")
    return mode, stopped, cards, task_cards, routes


def task_files(root, issues):
    tasks = entity(root, "tasks", ".", "TASKLIST.json").parent
    try:
        return [entity(root, "tasks", child.name, "TASKLIST.json") for child in sorted(tasks.iterdir())
                if valid_slug(child.name) and child.name != "archived" and child.is_dir()]
    except OSError:
        issues.append(f"TASKLIST 目錄讀不到（{tasks}）")
        return []


def claim_reason(runs):
    if runs:
        run = runs[-1]
        state = run["state"]
        if "delivery" in run:
            return "指定交辦已有領取紀錄"
        if run.get("out_of_scope") or run.get("scope_check"):
            why = run.get("scope_check")
            return f"外派範圍待開發端檢查（{why}）" if why else "外派範圍待開發端檢查"
        acc = run.get("acceptance", {})
        if acc.get("status") in {"failed", "timeout", "unavailable"}:
            why = acc.get("reason")
            return f"外派驗收未通過，等開發端檢查（{why}）" if why else "外派驗收未通過，等開發端檢查"
        if state == "completed":
            return "已派工完成，等開發端驗收"
        if state == "cancelled":
            return "外派已取消"
        if state == "started":
            return "已領取，等待外派結果"
    if len(runs) >= 2:
        return "已用完一次重試"
    return None


def decision_held_or_incomplete(row):
    return row["held"] or bool(set(row["subs"].values()) - {"已核可"})


def decision_unsettled(row):
    """別項的裁決是否仍未結：不做、作廢、已做完都是結案。"""
    if row["phase"] in ("rejected", "void"):
        return False
    if row.get("missing_subs"):
        return True
    subs = set(row["subs"].values())
    subs_open = bool(subs - {"已核可", "不做", "作廢", "已做完"})
    # 母項沒有明確裁決時，phase 是子項合成的；保留標記也只在這時有效（裁決寫入後標記仍留著）
    if row["verdict"] in (None, "pending", "unlabeled", "censored"):
        if row["held"] and not (subs and subs <= {"不做", "作廢"}):
            return True
        if subs:
            return subs_open
    return row["phase"] in ("proposed", "returned", "partial") or subs_open


def card_evidence(card):
    try:
        uid_of = importlib.import_module("item_sync").uid_of
        phases = decision_phases(card)
        decisions = defaultdict(list)
        for row in phases:
            decisions[uid_of(card.parent.name, row["id"], row["turn"])].append(row)
        open_sources = {src for src, rows in decisions.items() if any(map(decision_unsettled, rows))}
    except (ImportError, *DATA_ERROR):
        decisions, open_sources = None, set()
    try:
        sources = intake_sources(card)
    except (ImportError, *DATA_ERROR):
        sources = None
    return decisions, open_sources, sources


def transitive_dependencies(item, by_id):
    seen, pending = set(), [item]
    while pending:
        deps = dependency_ids(pending.pop())
        if deps is None:
            return None
        for dep in deps:
            if dep in seen:
                continue
            matches = by_id.get(dep, [])
            if len(matches) != 1 or not valid_id(matches[0].get("id")):
                return None
            seen.add(dep)
            pending.append(matches[0])
    return seen


def open_decisions_block(item, by_id, decisions, open_sources):
    paths = offline_paths(item)
    deps = transitive_dependencies(item, by_id)
    if paths is None or deps is None:
        return True
    bound = defaultdict(list)
    for items in by_id.values():
        for row in items:
            src = row.get("src")
            if isinstance(src, str) and src in open_sources:
                bound[src].append(row)
    for src in open_sources:
        matches = bound[src]
        if len(decisions[src]) != 1 or len(matches) != 1 or src == item.get("src"):
            return True
        other = matches[0]
        other_id = other.get("id")
        if not valid_id(other_id) or len(by_id[str(other_id)]) != 1 or str(other_id) in deps:
            return True
        other_paths = offline_paths(other)
        if other_paths is None or any(
            p == q or p.startswith(q + "/") or q.startswith(p + "/")
            for p in paths for q in other_paths
        ):
            return True
    return False


def source_reasons(item, by_id, evidence):
    decisions, open_sources, sources = evidence
    reasons = []
    src = item.get("src")
    if not isinstance(src, str) or not src:
        reasons.append("缺裁決 src")
    elif decisions is None:
        reasons.append("裁決來源讀不到或格式不明")
    else:
        matches = decisions.get(src, [])
        if len(matches) != 1 or sum(row.get("src") == src for items in by_id.values() for row in items) != 1:
            reasons.append("裁決 src 無法唯一綁定")
        elif matches[0]["phase"] != "approved" or decision_held_or_incomplete(matches[0]):
            reasons.append(f"最新裁決未完整核可（{matches[0]['phase_zh']}）")
    if open_sources and open_decisions_block(item, by_id, decisions, open_sources):
        reasons.append("卡有未裁決或退回項目")

    pointers = item.get("intake_src")
    if not isinstance(pointers, list) or not pointers or not all(isinstance(key, str) and key for key in pointers):
        reasons.append("缺可確認的 intake_src")
    elif sources is None:
        reasons.append("交辦來源讀不到或格式不明")
    elif any(len(sources.get(key, [])) != 1 for key in pointers):
        reasons.append("intake_src 無法唯一追到使用者原話")
    return reasons


def task_rows(path, items, card, cards, card_why, title, claims, active, today):
    task = path.parent.name
    by_id = defaultdict(list)
    for item in items:
        by_id[str(item.get("id"))].append(item)
    evidence = None
    for item in items:
        iid = item.get("id")
        ref = f"{card or task}#{iid if valid_id(iid) else '?'}"
        reasons = item_reasons(item, by_id, today) + card_why
        scope = scope_reason(item, card, f"{task} {title}")
        if scope:
            reasons.append(scope)
        key = f"{path.resolve()}#{iid}"
        claim = claim_reason(claims.get(key, []))
        if claim:
            reasons.append(claim)
        if active:
            reasons.append("已有一件離線工作尚未結束")
        if not reasons:
            if evidence is None:
                evidence = card_evidence(cards[card][0])
            reasons.extend(source_reasons(item, by_id, evidence))
        yield ref, reasons, (key, task, card, item)


def candidate_rows(dispatch, files, cards, task_cards, stopped, routes, claims, now, *, apply):
    listed_cards, rows = set(), []
    active = not apply and any(runs[-1]["state"] == "started" for runs in claims.values())
    today = dt.datetime.fromtimestamp(now, tio.TZ).date()
    for path in files:
        task = path.parent.name
        try:
            if path.is_symlink() or path.parent.is_symlink():
                raise ValueError("TASKLIST 路徑不可為連結")
            items = objects(tio.load(path)[0], "items")
        except DATA_ERROR:
            rows.append((f"{task}#?", ["TASKLIST 讀不到或格式不明"], None))
            continue
        owners = task_cards.get(task, [])
        card = owners[0] if len(owners) == 1 else ""
        card_why, title = card_check(dispatch, cards, card, stopped, routes)
        if items and card:
            listed_cards.add(card)
        rows.extend(task_rows(path, items, card, cards, card_why, title, claims, active, today))
    rows.extend((card, list(problems), None) for card, (_, _, _, problems) in cards.items()
                if problems and card not in listed_cards)
    return rows


def plan_quota(dispatch, doc, now, mode, issues, apply):
    try:
        if apply:
            account, quota, binding, reserved = dispatch.live_quota(doc)
            now = time.time()
            mode_account = mode.get("only_account")
            if mode_account and (mode_account != account or not pace.mode_applies(mode)):
                raise ValueError("停卡帳本限定的帳號與派工不符")
        else:
            account, binding, reserved = None, None, []
            usage = cached_usage(now)
            delegate = io.sibling("agy-delegate", "agy_delegate")
            if not delegate.C.single_user(delegate.C.load_provider("codex")):
                raise ValueError("快照無帳號，無法辨識多帳號用量")
            if "only_account" in mode:
                raise ValueError("快照無法核對停卡帳本限定的帳號")
            quota = (*codex_plan(dispatch.home), usage)
        reason = quota_reason(*quota, mode, now, weekly_only_plan=binding["weekly_only_plan"] if binding else None)
        if reason:
            issues.append(reason)
        else:
            return account, quota, binding, reserved, now
    except ValueError as exc:
        issues.append(f"Codex 額度資料無法確認（{exc}）" if type(exc) is ValueError else "Codex 額度資料無法確認")
    except (ImportError, SystemExit, subprocess.SubprocessError, *DATA_ERROR):
        issues.append("Codex 額度資料讀不到或無法確認帳號")
    return None, None, None, [], now


def pick_candidate(dispatch, rows, issues, account, quota, binding, reserved, mode, now):
    pick, revision = None, None
    for _, reasons, payload in rows:
        reasons += issues
        if reasons:
            continue
        key, task, card, item = payload
        reason = quota_reason(*quota, mode, now, budget=item["quota_budget_pp"], reserved=reserved,
                              weekly_only_plan=binding["weekly_only_plan"] if binding else None)
        if reason or reserved:
            reasons.append(reason or "同一 Codex 帳號已有一件離線工作尚未結束")
            continue
        try:
            revision = revision or io.git(dispatch.repo, "rev-parse", "--verify", "HEAD^{commit}")
        except (ValueError, OSError, subprocess.SubprocessError):
            reasons.append("編輯路徑在 Git HEAD 中無法確認為一般檔案")
            continue
        try:
            worktrees.check_no_submodules(dispatch.repo, revision)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            reasons.append(str(exc) if type(exc) is ValueError else "無法確認 Git revision 或工作樹 index 是否含 submodule")
            continue
        try:
            check_scope(dispatch, revision, item["offline_paths"])
        except (ValueError, OSError, subprocess.SubprocessError):
            reasons.append("編輯路徑在 Git HEAD 中無法確認為一般檔案")
            continue
        if pick is None:
            pick = (key, task, card, item, revision, account, (quota, binding) if binding else quota)
        else:
            reasons.append("本次最多領一件")
    return pick



def plan(dispatch, doc, now, *, apply=False, ledger_issue=None, target=None):
    issues = [ledger_issue] if ledger_issue else []
    mode, stopped, cards, task_cards, routes = plan_inputs(dispatch, now, issues)
    files = task_files(dispatch.root, issues)
    rows = candidate_rows(dispatch, files, cards, task_cards, stopped, routes, doc["items"], now, apply=apply)
    if target is not None:
        rows = [row for row in rows if row[0] == target and row[2] is not None and row[2][2]]
        for _, reasons, (_, _, _, item) in rows:
            if item.get("risk") != "low":
                reasons.append("指定領取須明示低風險（risk=low）")
    if not rows and not issues:
        issues.append("沒有 TASKLIST 項目")
    account, quota, binding, reserved = None, None, None, []
    if not apply or (not issues and any(not why for _, why, _ in rows)):
        account, quota, binding, reserved, now = plan_quota(dispatch, doc, now, mode, issues, apply)
    return issues, rows, pick_candidate(dispatch, rows, issues, account, quota, binding, reserved, mode, now)
