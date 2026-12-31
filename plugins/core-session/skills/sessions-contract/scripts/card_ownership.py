"""依 repo:acs 查詢卡擁有權。

定義：回傳卡座位、交棒與各資源登記的唯讀快照。
規則：以指定 repo 查卡；跨 repo 舊資料缺歸屬證據時列為 unscoped。保留缺欄、null、查無及錯誤。
架構：SESSION.md、視窗狀態、鏈／監看、中心帳、RELAY 與 worktree 帳各保留自己的來源與狀態。
流程：定位卡及資料根 → 讀各來源 → 依卡鍵過濾 → 回傳結果供呼叫端判定。
"""

import json
import os
import re
from pathlib import Path

import yaml

import session_views as sv
from sv_state_paths import state_paths


def _object(data):
    if not isinstance(data, dict):
        raise ValueError("預期物件格式")
    return data


def _json_object(text):
    return _object(json.loads(text))


def _scan(paths, directory, pattern, select):
    """掃單一登記來源，保留命中、未能確認 repo 的舊紀錄及讀取錯誤。"""
    records, unscoped, errors = [], [], []
    try:
        files = sorted(p for p in directory.iterdir() if p.match(pattern))
    except FileNotFoundError:
        files = []
    except OSError as exc:
        return paths.OwnershipRead("error", directory, error=exc)
    for path in files:
        found = paths.read_ownership_file(path, _json_object)
        if found.status == "error":
            errors.append(found)
        if found.status != "ok":
            continue
        for scope, value in select(path, found.value):
            if scope == "match":
                records.append(value)
            elif scope == "unscoped":
                unscoped.append(value)
    if errors or unscoped:
        status = "partial" if records else ("error" if errors else "unscoped")
    else:
        status = "ok" if records else "not_found"
    return paths.OwnershipRead(status, directory, {"records": records, "unscoped": unscoped, "errors": errors})


def _scope(ref, key, bare_proven=False):
    if ref == key:
        return "match"
    if ref == key.partition(":")[2]:
        return "match" if bare_proven else "unscoped"
    return None


def _source_path(value):
    if isinstance(value, str) and Path(value).is_absolute():
        try:
            return Path(value).resolve()
        except (OSError, RuntimeError, ValueError):
            pass
    return None


def _inside_repo(cwd, project):
    actual = _source_path(cwd)
    if actual is None or not actual.is_relative_to(project):
        return False
    for directory in (actual, *actual.parents):
        if directory == project:
            return True
        if (directory / ".git").exists():
            break
    return False


def _windows(paths, state, key, live_card, card):
    card_paths = {live_card.resolve(), card.resolve()}

    def mode(path, value):
        yield _scope(value.get("acs_session_id"), key, True), dict(value, ccs=path.stem[len("session-mode-"):])

    def handoff(path, value):
        hint = value.get("acs_dir")
        if not hint or _source_path(hint) in card_paths:
            yield _scope(value.get("acs"), key, True), dict(value, ccs=path.stem[len("handoff-"):])

    return (_scan(paths, state, "session-mode-*.json", mode), _scan(paths, state, "handoff-*.json", handoff))


def _runtime(paths, key, project, windows, handoffs, chain_dir, monitor_dir):
    bound = {row["ccs"] for source in (windows, handoffs) for row in (source.value or {}).get("records", [])}
    project = project.resolve()

    def chain(_, value):
        yield _scope(value.get("acs"), key, _inside_repo(value.get("cwd"), project)), value

    def monitor(path, value):
        for row in value.values():
            if isinstance(row, dict) and isinstance(row.get("owner"), dict):
                yield _scope(row["owner"].get("acs"), key, path.stem in bound), dict(row, ccs=path.stem)

    chains = _scan(paths, chain_dir, "*.json", chain)
    monitors = {state: _scan(paths, directory, "*.json", monitor)
                for state, directory in (("active", monitor_dir), ("archived", monitor_dir / "archived"))}
    return chains, monitors


def _hub_entry(text, key):
    ledger = _json_object(text)
    entries = _object(ledger.get("entries", {}))
    archived = ledger.get("archived", [])
    if not isinstance(archived, list):
        raise ValueError("中心帳本 archived 格式錯誤")
    active = _object(entries[key]) if key in entries else None
    prior = [row for row in archived if isinstance(row, dict) and "%s:%s" % (row.get("repo"), row.get("acs")) == key]
    return {"entry": active, "archived": prior} if active is not None or prior else None


def _centers(paths, roots, key, hub):
    found = {}
    for root in roots:
        hubs = {hub} if hub else {sv.PP.SYSTEM_HUB, *(sv.PP.hub_of_cards_path(p) for p in sv.PP.hub_cards_files(root))}
        if hub is None:
            hubs.update(p.stem.removeprefix("hub-monitor-") for p in (root / "sessions").glob("hub-monitor-*.json"))
        for name in sorted(hubs):
            path = sv.PP.hub_monitor_path(root, name)
            entry = paths.read_ownership_file(path, lambda text: _hub_entry(text, key))
            if entry.status == "ok" and entry.value is None:
                entry = entry._replace(status="not_found")
            found.setdefault(name, []).append(entry)
    return {name: _center_result(entries) for name, entries in found.items()}


def _center_result(entries):
    relevant = [entry for entry in entries if entry.status != "not_found"]
    if len(relevant) <= 1:
        return (relevant or entries)[0]
    status = "ambiguous" if all(entry.status == "ok" for entry in relevant) else "partial"
    return relevant[0]._replace(status=status, value=relevant, error=None)


def _worktrees(text, acs):
    entries = _object(yaml.safe_load(text)).get("items", [])
    if not isinstance(entries, list):
        raise ValueError("worktree 帳本 items 格式錯誤")
    return [row for row in entries if isinstance(row, dict) and row.get("owner_acs") == acs]


def read_card_ownership(key, *, ai_core=None, repos_root=None, state_dir=None, hub_root=None, hub=None,
                        chain_dir=None, monitor_dir=None, worktree_root=None):
    """給定 repo:acs，讀各獨立來源。ai_core 可明示該 repo 的卡根。

    state_dir 為該專案的視窗狀態目錄。中心帳預設查卡根與既有使用者層，可用 hub_root 指定單一根。
    chain_dir 指向 chains/。未安裝鏈、監看或 worktree 套件仍可讀既存登記檔。
    """
    repo, _, acs = key.partition(":")
    if not all(part and part not in (".", "..") and not re.search(r"[/\\:\x00]", part) for part in (repo, acs)):
        raise ValueError("需指定 repo:acs")
    paths = sv._ownership_paths()
    if paths is None or not hasattr(paths, "read_card_seat"):
        raise ImportError("XPKG_MISSING: core-foundation 的卡擁有權讀取口")
    if hub is not None and not sv.PP.HUB_NAME_RE.fullmatch(hub):
        raise ValueError("中心 ID 格式無效")
    home = Path.home()
    base = Path(repos_root or os.environ.get("AI_CORE_REPOS_DIR") or home / "Projects").expanduser()
    root = Path(ai_core).expanduser() if ai_core else base / repo / ".ai-core"
    project = base / repo if not ai_core else root.parent
    live_card = root / "sessions" / acs
    parse = lambda text: _object(sv.parse_session_fm(text, strict=True))
    seat = paths.read_card_seat(live_card, parse, parse_errors=(yaml.YAMLError,))
    if seat.status == "not_found":
        archived = paths.read_card_seat(live_card.parent / "archived" / acs, parse, parse_errors=(yaml.YAMLError,))
        if archived.status != "not_found":
            seat = archived
    card = seat.path.parent
    runtime = state_paths()
    state = Path(state_dir) if state_dir is not None else runtime.worktree_state(project)
    windows, handoff = _windows(paths, state, key, live_card, card)
    chains = Path(chain_dir) if chain_dir is not None else runtime.chain_root() / "chains"
    monitors = Path(monitor_dir) if monitor_dir else runtime.monitor_root(empty_override=True)
    chains, monitors = _runtime(paths, key, project, windows, handoff, chains, monitors)
    relay = paths.read_ownership_file(card / sv.RELAY_FILE, _json_object)
    wt_root = Path(worktree_root or os.environ.get("AI_CORE_ROOT") or (root if root.is_dir() else home / ".ai-core")).expanduser()
    wt_repo = re.sub(r"[^\w.-]", "_", repo)
    worktrees = paths.read_ownership_file(sv.PP.persona_ledgers_dir(wt_root, "fos") / f"worktree.{wt_repo}.yaml",
                                         lambda text: _worktrees(text, acs), parse_errors=(yaml.YAMLError,))
    if worktrees.status == "ok" and not worktrees.value:
        worktrees = worktrees._replace(status="not_found")
    center_roots = [Path(hub_root).expanduser()] if hub_root else [root, *(d.parent for d in sv.cards_dirs())]
    center = _centers(paths, dict.fromkeys(p.resolve() for p in center_roots), key, hub)
    return {"key": key, "card": card, "session": seat, "develop_ccs": seat.field("develop_ccs"),
            "discuss_ccs": seat.field("discuss_ccs"), "discuss_last": seat.field("discuss_last"),
            "solo_ccs": seat.field("solo_ccs"), "mode": seat.field("mode"), "windows": windows, "handoff": handoff,
            "chains": chains, "monitors": monitors, "center": center,
            "relay": relay, "relay_goal": relay.field("goal"), "worktrees": worktrees}
