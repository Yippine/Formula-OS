"""定義：找出尚未入帳且未被父 task 涵蓋的實體。
規則：只有唯一歸屬可新增或附掛。同名、資料不明時列原因；封存與合併只提案。
架構：沿用 PersonaPorts 找卡檔，由 cards writer 寫入。test=tests/test_hub_ledger.py
流程：索引所有中心卡、ACS、task → 規劃 → apply 重查 → 逐卡檔寫入。
"""
import fcntl
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import hub_ledger as H
from sv_cards_write import CardLoader

PP, yaml, cw = H.PP, H.yaml, H.cw
DATA_ERRORS = (OSError, ValueError, TypeError, yaml.YAMLError)


def bare(ref):
    return ref.rsplit(":", 1)[-1]


def mapping(text):
    data = yaml.load(text, Loader=CardLoader)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError("資料須為 mapping")
    return data


def card_index(root, plan):
    try:
        ledger, _ = H.ledger(root)
        active, archived = ledger["hubs"], ledger["archived"]
        if not all(isinstance(rows, list) and all(isinstance(e, dict) and isinstance(e.get("id"), str)
                                                  for e in rows) for rows in (active, archived)):
            raise ValueError("中心索引格式不明")
    except (*DATA_ERRORS, H.LedgerError):
        plan["skipped"].append(dict(id="hub-ledger.yaml", reason="中心索引無法讀取或格式不明"))
        plan["blocked"] = True
        return [], {}, set()
    retired = {e["id"] for e in archived}
    files = {}
    center_ids = {bare(e["acs"]) for e in [*active, *archived] if isinstance(e.get("acs"), str)}
    for path in PP.hub_cards_files(root):
        files[path] = PP.hub_of_cards_path(path)
    for e in [*active, *archived]:
        path = H.cards_file(root, e)
        if not e.get("system") or path.exists():
            files[path] = e["id"]

    rows, routes, system_routes = [], defaultdict(set), {}
    for path, hub in sorted(files.items()):
        try:
            if not path.resolve().is_relative_to(root.resolve()) or not PP.hub_of_cards_path(path):
                raise ValueError("不是此資料根的卡檔")
            data = mapping(path.read_text(encoding="utf-8"))
            for repo, cards in data.items():
                if str(repo).startswith("_"):
                    continue
                validate_cards(repo, cards)
                if hub == H.SYSTEM_HUB:
                    system_routes[repo] = {(str(path), repo)}
                elif hub not in retired:
                    routes[repo].add((str(path), repo))
            for repo, card, body, closed in H.iter_cards(data):
                tasks, sessions = H.card_refs(body)
                if not all(re.fullmatch(r"[\w.-]+(?::[\w.-]+)?", ref) for ref in tasks + sessions):
                    raise ValueError("Task／ACS 欄格式不明")
                rows.append((str(path), repo, card, closed or hub in retired, tasks, sessions))
        except DATA_ERRORS:
            plan["skipped"].append(dict(id=path.name, reason="卡檔無法讀取或格式不明"))
            plan["blocked"] = True
    for repo, targets in system_routes.items():
        routes.setdefault(repo, targets)
    return rows, routes, center_ids


def validate_cards(repo, cards):
    if not isinstance(repo, str) or not isinstance(cards, dict):
        raise ValueError("專案區格式不明")
    groups = [cards]
    if "_archived" in cards:
        archived = cards["_archived"]
        if not isinstance(archived, dict):
            raise ValueError("封存區格式不明")
        groups.append(archived)
    for group in groups:
        for name, body in group.items():
            if not str(name).startswith("_") and (not isinstance(name, str) or not isinstance(body, dict)):
                raise ValueError("卡資料格式不明")


def entity_index(root, folder, filename, id_key, plan, failed=None):
    entities = {}
    for path in sorted((root / folder).glob("*/" + filename)):
        name = path.parent.name
        if name.startswith((".", "_")) or name == "archived":
            continue
        fm = {}
        try:
            head = re.match(r"\A---\n(.*?)\n---(?:\n|$)", path.read_text(encoding="utf-8"), re.S)
            fm = mapping(head[1]) if head else {}
            if not fm or fm.get(id_key, name) != name or not isinstance(fm.get("status"), str):
                raise ValueError("實體主檔格式不明")
            entities[name] = fm
        except DATA_ERRORS:
            plan["skipped"].append(dict(id=name, reason=f"{filename} 無法讀取或格式不明"))
            if failed is not None:
                failed[name] = fm
                alias = fm.get(id_key)
                if isinstance(alias, str) and alias != name:
                    failed[alias] = fm
    return entities


def covered_parent(task, tasks, filed):
    seen = {task}
    parent = tasks[task].get("parent")
    while parent:
        if not isinstance(parent, str) or ":" in parent or parent in seen:
            raise ValueError("父 task 不明或成環")
        if parent in filed:
            return True
        if parent not in tasks:
            raise ValueError("父 task 資料無法讀取")
        seen.add(parent)
        parent = tasks[parent].get("parent")
    return False


def source_routes(root, task, acs_cards, failed_sessions=()):
    path = root / "tasks" / task / "TASKLIST.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return set()
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("TASKLIST 格式不明")
    routes = set()
    for item in data["items"]:
        if not isinstance(item, dict):
            raise ValueError("TASKLIST item 格式不明")
        for key in H.sv.item_intake_sources(item):
            parts = key.rsplit("/", 2)
            if len(parts) == 3:
                owner, _, acs = parts[0].rpartition(":")
                if acs in failed_sessions:
                    raise ValueError("交辦來源的 SESSION.md 無法讀取或格式不明")
                for path, repo, _, closed, _, refs in acs_cards.get(acs, ()):
                    if not closed and (parts[0] in refs or owner == repo):
                        routes.add((path, repo))
    return routes


def destination(root, task, fm, session, routes, acs_cards, failed_sessions):
    explicit = {meta["repo"] for meta in (fm, session) if isinstance(meta.get("repo"), str) and meta["repo"]}
    if len(explicit) > 1:
        raise ValueError("task 與 ACS 的專案歸屬不同")
    sources = source_routes(root, task, acs_cards, failed_sessions) if task else set()
    if explicit:
        choices = routes[next(iter(explicit))]
        if sources & choices:
            choices = sources & choices
    elif sources:
        choices = sources
    elif root.name == ".ai-core" and root.parent.resolve() != Path.home().resolve():
        choices = routes[root.parent.name]
    else:
        choices = set()
    allowed = set().union(*routes.values())
    choices = choices & allowed
    if len(choices) != 1:
        raise ValueError("專案或中心歸屬不唯一")
    return next(iter(choices))


def attach(plan, task, session_id, fm, hits):
    if len(hits) != 1:
        raise ValueError("ACS 掛在多張卡")
    path, repo, card, closed, tasks, sessions = hits[0]
    if closed or len(sessions) != 1 or sessions[0] != session_id:
        raise ValueError("ACS 已封存或跨專案指向不明")
    if fm.get("repo") and fm["repo"] != repo:
        raise ValueError("task 與 ACS 卡的專案歸屬不同")
    if tasks:
        plan["proposals"].append(dict(action="merge", file=path, repo=repo, card=card, task=task,
                                      reason="ACS 卡已有其他 task"))
        return
    plan["attach"].append(dict(file=path, repo=repo, card=card, fields={"Task": [task]}))


def add(plan, root, task, fm, acs, session, routes, acs_cards, failed_sessions=()):
    path, repo = destination(root, task, fm, session, routes, acs_cards, failed_sessions)
    title = session.get("title") or fm.get("title")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("缺卡名")
    card = re.sub(r"[\r\n:#]+", " ", title).strip()
    if not card or card.startswith("_"):
        raise ValueError("卡名格式不明")
    fields = {}
    if task:
        fields["Task"] = [task]
    if acs:
        fields["ACS"] = [acs]
    plan["add"].append(dict(file=path, repo=repo, card=card, fields=fields))


def plan_tasks(root, plan, tasks, sessions, task_cards, acs_cards, routes, centers, failed_sessions):
    uncertain_tasks, uncertain_slugs = set(), set()
    for acs, fm in failed_sessions.items():
        ref = fm.get("task")
        if isinstance(ref, str) and ref:
            uncertain_tasks.add(bare(ref))
        uncertain_slugs.add(H.id_slug(acs))
        for row in acs_cards.get(acs, ()):
            uncertain_tasks.update(map(bare, row[4]))

    linked = defaultdict(list)
    for acs, fm in sessions.items():
        ref = fm.get("task")
        if isinstance(ref, str) and ref:
            linked[bare(ref)].append((acs, fm))
    for task, fm in tasks.items():
        if task in task_cards or "card_waiver" in fm or fm.get("status") == "archived":
            continue
        try:
            if covered_parent(task, tasks, task_cards):
                continue
            if task in uncertain_tasks or H.id_slug(task) in uncertain_slugs:
                raise ValueError("相關 SESSION.md 無法讀取或格式不明，無法確認歸屬")
            matches = linked[task]
            if len(matches) > 1:
                raise ValueError("有多個 ACS 指向此 task")
            acs, session = matches[0] if matches else (None, {})
            if acs in centers or session.get("status") == "archived" or session.get("task", task) != task:
                raise ValueError("ACS 是中心、已封存或跨專案指向不明")
            if acs in acs_cards:
                attach(plan, task, acs, fm, acs_cards[acs])
            else:
                add(plan, root, task, fm, acs, session, routes, acs_cards, failed_sessions)
        except DATA_ERRORS as exc:
            reason = str(exc) if type(exc) is ValueError and not isinstance(exc, json.JSONDecodeError) else "資料讀取失敗"
            plan["skipped"].append(dict(id=task, reason=reason))


def plan_bare_sessions(root, plan, tasks, sessions, acs_cards, routes, centers):
    for acs, fm in sessions.items():
        if acs in centers or acs in acs_cards or fm.get("status") == "archived":
            continue
        if ref := fm.get("task"):
            if not isinstance(ref, str) or bare(ref) not in tasks:
                plan["skipped"].append(dict(id=acs, reason="ACS 指向的 task 無法讀取"))
            continue  # 有 task 的 ACS 由 task 流程判定。
        try:
            add(plan, root, None, {}, acs, fm, routes, acs_cards)
        except ValueError as exc:
            plan["skipped"].append(dict(id=acs, reason=str(exc)))


def prune_names(plan, cards):
    occupied = Counter((repo.casefold(), name.strip().casefold()) for _, repo, name, *_ in cards)

    def key(row):
        return row["repo"].casefold(), row["card"].strip().casefold()

    pending = Counter(key(row) for row in plan["add"])
    additions, attachments = plan["add"], plan["attach"]
    plan["add"], plan["attach"] = [], []
    for kind, rows in (("add", additions), ("attach", attachments)):
        for row in rows:
            allowed = occupied[key(row)] + pending[key(row)] == 1
            if allowed:
                plan[kind].append(row)
                continue
            ident = next(iter(row["fields"].values()))[0]
            plan["skipped"].append(dict(id=ident, reason=f"卡名重複：{row['repo']}/{row['card']}"))
            if occupied[key(row)]:
                plan["proposals"].append(dict(action="merge", **row, reason="有同名卡，需確認是否同一交辦"))


def propose_duplicates(root, plan, references):
    system = str(PP.system_hub_cards_path(root))
    archive_proposals = set()
    for field, index in references:
        for name, rows in index.items():
            active = {(path, repo, card) for path, repo, card, closed, *_ in rows if not closed}
            if len(active) < 2:
                continue
            plan["proposals"].append(dict(action="merge", field=field, id=name, cards=sorted(active),
                                          reason="多張卡引用同一 ID，需確認是否同一實體"))
            if any(path != system for path, _, _ in active):
                archive_proposals.update(row for row in active if row[0] == system)
    for path, repo, card in sorted(archive_proposals):
        plan["proposals"].append(dict(action="archive", file=path, repo=repo, card=card,
                                      reason="系統卡與使用者中心卡的實體 ID 重疊"))


def sweep_plan(root):
    root = Path(root).resolve()
    plan = dict(add=[], attach=[], proposals=[], skipped=[], blocked=False)
    cards, routes, centers = card_index(root, plan)
    tasks = entity_index(root, "tasks", "TASK.md", "task_name", plan)
    failed_sessions = {}
    sessions = entity_index(root, "sessions", "SESSION.md", "session_id", plan, failed_sessions)
    task_cards, acs_cards = defaultdict(list), defaultdict(list)
    for row in cards:
        for refs, index in ((row[4], task_cards), (row[5], acs_cards)):
            for ref in refs:
                index[bare(ref)].append(row)
    propose_duplicates(root, plan, (("Task", task_cards), ("ACS", acs_cards)))
    if not plan["blocked"]:
        plan_tasks(root, plan, tasks, sessions, task_cards, acs_cards, routes, centers, failed_sessions)
        plan_bare_sessions(root, plan, tasks, sessions, acs_cards, routes, centers)
        prune_names(plan, cards)
    return plan


def write_rows(text, adds, attaches):
    for row in adds:
        text = cw.add_card(text, row["repo"], row["card"], row["fields"])
    for row in attaches:
        repo, card = row["repo"], row["card"]
        text = cw.expand_card(text, repo, card)
        text = cw.set_field(text, repo, card, "Task", row["fields"]["Task"], append=True)
    return text


def sweep_apply(root, plan):
    files = sorted({row["file"] for row in plan["add"] + plan["attach"]})
    if not files:
        return []
    written = []
    with (Path(root) / ".card-open.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for path in files:
            def patch(text):
                current = sweep_plan(root)
                pending = {kind: [row for row in plan[kind] if row["file"] == path]
                           for kind in ("add", "attach")}
                valid = {kind: [row for row in rows if row in current[kind]] for kind, rows in pending.items()}
                changed[:] = [row for kind in pending for row in pending[kind] if row not in valid[kind]]
                return write_rows(text, valid["add"], valid["attach"])

            changed = []
            try:
                old, new = cw.patch_file(path, patch, True)
            except (*DATA_ERRORS, cw.CardsError):
                plan["skipped"].append(dict(id=Path(path).name, reason="卡檔已變動、無法讀寫或版面無法修補"))
                continue
            for row in changed:
                ident = next(iter(row["fields"].values()))[0]
                plan["skipped"].append(dict(id=ident, reason="套用前重查的入帳結果有變動"))
            if old != new:
                written.append(path)
    return written


def cli(root, apply, as_json):
    plan = sweep_plan(root)
    if apply:
        plan["written"] = sweep_apply(root, plan)
    if as_json:
        print(json.dumps(plan, ensure_ascii=False, indent=1))
    else:
        for key, label in (("add", "新增"), ("attach", "附掛"), ("proposals", "提案"), ("skipped", "略過")):
            for row in plan[key]:
                print(label, json.dumps(row, ensure_ascii=False))
        print("已寫入 " + "、".join(plan["written"]) if plan.get("written") else
              ("無寫入" if apply else "乾跑（加 --apply 寫入）"))
    return int(plan["blocked"])
