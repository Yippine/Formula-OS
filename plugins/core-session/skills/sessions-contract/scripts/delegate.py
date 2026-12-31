#!/usr/bin/env python3
"""定義：中心開發端委派。--repo 是卡檔分組，跨專案建檔另帶 --target-repo。
規則：只派 run 或舊項目。重試沿用來源 ACS／輪號、卡名與原始參數。
架構：TASKLIST 是項目正本，委派收據記錄送件進度。test=tests/test_delegate.py
流程：預覽 → --apply 補建與入帳 → 校驗 → 送件。
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import acs_create
import id_format
import session_views as sv
import sv_turn_store as store
import turn_atomize

SKILLS = Path(__file__).resolve().parents[2]
for skill in ("hub-ledger", "task-update"):
    sys.path.insert(0, str(SKILLS / skill / "scripts"))
import card_task_links as links
import task_init as ti
import tasklist_io as tl


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def check(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def init_task(root, task, title, now, ccs, new):
    folder = root / "tasks" / task
    md, path = folder / "TASK.md", folder / "TASKLIST.json"
    if new and not md.exists():
        folder.mkdir(parents=True, exist_ok=True)
        template = (SKILLS / "task-create/references/file-templates.md").read_text(encoding="utf-8")
        block = re.search(r"```markdown\n(.*?)```", template, re.S)
        check(block, "缺 TASK.md 範本")
        body = block[1]
        persona = sv.PP.current_persona(Path(sv.ai_core_dir()), sid=ccs or None)
        body = re.sub(r"(?m)^persona:.*$", "persona: " + persona, body)
        body = body.replace("{name}", task).replace("{today}", now[:10]).replace("{parent | null}", "null")
        body = body.replace('"{title}"', json.dumps(title, ensure_ascii=False)).replace("{Name}", title)
        sv._atomic_write(md, body)
    check(md.is_file(), "找不到作用中的 TASK.md")
    with tl.locked(path):
        if not path.exists():
            tl.write_atomic(path, dict(task_name=task, status="pending", current_index=0,
                                       total_count=0, created=now[:10], modified=now[:10], items=[]))
    return path


OPEN = ("pending", "in_progress", "created")   # 只認領確定還在做的；已結束、延後、等人的都不接，免得新交辦一開始就沒人做


def seed(path, source, titles, *, preview=False):
    def slots(data):
        check(isinstance(data, dict) and isinstance(data.get("items"), list)
              and data.get("task_name", path.parent.name) == path.parent.name, "TASKLIST 格式或歸屬錯誤")
        return list(ti.intake_slots(data, source, titles, "run", dispatch=True))

    def add(data):
        for key, title, item in slots(data):
            if item is not None:
                continue
            old = next((x for x in data["items"] if x.get("title") == title and x.get("id") is not None
                        and x.get("status") in OPEN and not sv.item_intake_sources(x)), None)
            if old:
                old.update(intent="run", intake_src=[key])
            else:
                tl.op_add(data, title, {"intent": "run", "intake_src": [key]})

    rows = slots(tl.load(path)[0])
    if not preview and any(item is None for _, _, item in rows):
        tl.update(path, add)
        rows = slots(tl.load(path)[0])
    check(preview or all(item is not None for _, _, item in rows), "TASKLIST 讀回缺項")
    return {key: item["id"] for key, _, item in rows if item is not None}


def refs(text, repo, card):
    body = ((sv.yaml.safe_load(text) or {}).get(repo) or {}).get(card)
    tasks, sessions = links.H.card_refs(body)
    check(len(sessions) <= 1, "卡上有多個 ACS")
    return body, [t.rsplit(":", 1)[-1] for t in tasks], sessions[0] if sessions else None


def check_owner(cards, repo, card, acs, task):
    """補鍵前防止把已歸屬別卡的 task／ACS 掛到本卡。"""
    paths = {Path(p).resolve() for p in sv.hub_cards_paths().values()} | {cards}
    for path in paths:
        for r, name, body, archived in links.H.iter_cards(sv.load_cards(path)):
            if archived or (path, r, name) == (cards, repo, card):
                continue
            tasks, sessions = links.H.card_refs(body)
            if (task and task in [t.rsplit(":", 1)[-1] for t in tasks]
                    or acs and acs in [sv.split_target(x)[1] for x in sessions]):
                raise RuntimeError(f"task 或 ACS 已掛在 {path.name} 的 {r}/{name}")


def bind(cards, repo, card, directory, task, waiver):
    acs = directory.name

    def patch(text):
        body, tasks, target = refs(text, repo, card)
        check(not target or sv.split_target(target)[1] == acs, "卡已綁其他 ACS")
        check(not tasks or task in tasks, "卡已綁其他 task")
        fields = {"ACS": [acs]}
        if task:
            fields["Task"] = [task]
        if body is None:
            return sv.add_card(text, repo, card, fields)
        if not target:
            text = sv.set_field(text, repo, card, "ACS", [acs])
        if task and not tasks:
            text = sv.set_field(text, repo, card, "Task", [task])
        return text

    sv.patch_file(cards, patch, True)
    with sv.session_lock(directory):
        mp, md, match = sv._fm_split(directory)
        fm = sv.read_session_fm(directory)
        check(not fm.get("task") or fm["task"] == task, "ACS 已綁其他 task")
        head = match.group()
        if task:
            head = re.sub(r"(?m)^task_waiver:.*\n", "", head)
            if not fm.get("task"):
                head = sv._fm_set_scalar(head, "task", task)
        elif not fm.get("task_waiver"):
            head = head[:-3] + "task_waiver: " + json.dumps(waiver, ensure_ascii=False) + "\n---"
        if head != match.group():
            sv._atomic_write(mp, head + md[match.end():])


def verify(cards, repo, card, directory, task):
    acs = directory.name
    _, tasks, target = refs(cards.read_text(encoding="utf-8"), repo, card)
    fm = sv.read_session_fm(directory)
    check(target and sv.split_target(target)[1] == acs and fm.get("session_id") == acs
          and fm.get("status") != "archived"
          and ((task in tasks and fm.get("task") == task) if task else
               (not tasks and not fm.get("task") and fm.get("task_waiver"))), "卡與 SESSION 雙向綁定讀回失敗")


def writer(state, save):
    """沿用 turn 取號鎖與寫前收據。若已發布，只補齊帳本與 INBOX。"""
    def record(entry, content):
        save(entry=entry, content_hash=digest(content))

    def write(directory, *args, **kwargs):
        entry = state.get("entry")
        if not entry or not (directory / entry["path"]).exists():
            return sv.turn_write(directory, *args, before_write=record, **kwargs)
        rel = entry["path"]
        path = directory / rel
        with store._card_lock(directory / sv.TURN_LOCK_NAME):
            check(digest(path.read_text(encoding="utf-8")) == state["content_hash"], "已佔用的 turn 內容不同")
            ledger = json.loads((directory / "SESSIONLIST.json").read_text(encoding="utf-8"))
            if not any(t.get("path") == rel for t in ledger["turns"]):
                ledger["turns"].append(entry)
                ledger["turns"].sort(key=lambda t: t["index"])
                store._write_turn_ledger(directory, ledger, sv._tw_now())
            if not any(row[-1] == rel for row in sv._inbox_rows(directory)):
                sv._tw_marker_register(directory / "INBOX.marker", entry["created"], entry["writer"], rel)
            store._write_turn_count(directory, ledger["turn_count"], sv._tw_now(), ensure=True)
        return dict(rel=rel, pointer=sv.path_pointer(path))
    return write


def _validate_request(a, message):
    check(a.intent == "run", "入帳意圖尚未允許派工")
    for name in (a.parent, a.target_repo):
        check(not name or re.fullmatch(r"[\w-][\w.-]*", name), "實體名稱不合法")
    check(re.fullmatch(r"[\w./:-]+", a.source) and message.strip(), "需來源 ID 與原話")
    check(all(x.strip() and "\n" not in x for x in [a.card, a.title, *a.item]), "卡名、標題與項目須單行非空")
    check(not a.no_task or (a.no_task.strip() and not a.item), "豁免須有理由且不帶項目")
    check(a.no_task or a.item, "需 task 的交辦至少帶一個 --item")
    check(re.fullmatch(r"[a-z0-9][a-z0-9-]*", a.writer), "writer 格式錯誤")


def _resolve_acs(a, cards, repo, state):
    _, tasks, target = refs(cards.read_text(encoding="utf-8"), repo, a.card)
    acs = state.get("acs") or a.acs or (sv.split_target(target)[1] if target else None)
    check(not target or sv.split_target(target)[1] == acs, "指定 ACS 與卡不符")
    for name in (acs, a.task, *tasks):
        check(not name or re.fullmatch(r"[\w-][\w.-]*", name), "實體名稱不合法")
    if state:
        root = Path(state["root"])
    elif a.target_repo or not acs:
        root = acs_create.target_root(a.target_repo)
    else:
        root = sv.acs_dir_of(target or acs)[3]
    return root, acs, tasks, target


def _resolve_task(a, state, root, acs, tasks):
    now = state.get("now") or sv._tw_now()
    fm = {}
    if acs and not state.get("reserved"):
        fm = sv.read_session_fm(root / "sessions" / acs)
        check(fm.get("status") != "archived" and fm.get("session_id") == acs, "ACS 已封存或 ID 不符")
        check(not a.parent or fm.get("parent") == a.parent, "ACS 不屬指定父卡")
    primary = links._main_task(root, tasks)
    task = state.get("task") or a.task or primary or fm.get("task")
    check(all(not t or t == task for t in (primary, fm.get("task"))), "主 task 不一致")
    slug = id_format.slug_of(acs or task) or a.slug
    if not acs:
        check(not id_format.slug_problem(slug), "新卡需合法 --slug")
    new = state.get("new", False)
    if not task and not a.no_task:
        task = id_format.free_id(slug, lambda t: any((root / "tasks" / sub / t).exists()
                                                    for sub in ("", "archived")), now)
        new = True
    check(not task or re.fullmatch(r"[\w-][\w.-]*", task), "task 名稱不合法")
    return now, task, slug, new


def _apply_delegation(a, cards, repo, segment, ccs, fingerprint, state, save):
    root, acs, tasks, target = _resolve_acs(a, cards, repo, state)
    now, task, slug, new = _resolve_task(a, state, root, acs, tasks)
    check_owner(cards, repo, a.card, acs, task)
    if task and a.item:
        listing = root / "tasks" / task / "TASKLIST.json"
        if listing.is_file():
            seed(listing, a.source, a.item, preview=True)
    save(request=fingerprint, root=str(root), now=now, task=task, new=new, acs=acs)
    if task:
        path = init_task(root, task, a.title, now, ccs, new)
    if not acs:
        out = acs_create.create(slug, a.title, task=task, no_task=None if task else a.no_task,
                                root=root, parent=a.parent, now=now, ccs=ccs, gate=True, apply=True,
                                on_reserved=lambda name, text: save(acs=name, reserved=text))
        acs = out["acs"]
        save(reserved=None)
    directory = root / "sessions" / acs
    if state.get("reserved"):
        parent = sv.acs_dir_of(a.parent)[0] if a.parent else None
        acs_create.finish_create(dict(acs=acs, path=str(directory)), state["reserved"], now, parent, ccs)
        save(reserved=None)
    if a.parent:
        children = sv.read_session_fm(sv.acs_dir_of(a.parent)[0]).get("children") or []
        check(acs in children and sv.read_session_fm(directory).get("parent") == a.parent, "父子卡讀回失敗")
    dest = f"{a.target_repo}:{acs}" if a.target_repo else (target or acs)
    check(sv.acs_dir_of(dest)[0].resolve() == directory.resolve(), "送件目標與建檔位置不符")
    bind(cards, repo, a.card, directory, task, a.no_task)
    if task:
        ti.drop_waiver(root / "tasks" / task, sv)
    items = seed(path, a.source, a.item) if task and a.item else {}
    if items:
        slots = [key.rsplit("/", 1)[-1] for key in items]
        if slots != [f"W{i}" for i in range(1, len(slots) + 1)]:
            segment = "<!-- delegate-items: " + ",".join(slots) + " -->\n" + segment
    verify(cards, repo, a.card, directory, task)
    row, = sv.send_multi([dest], [segment], writer=a.writer, role="develop", apply=True,
                         notify=not a.hold, hold=a.hold, write_fn=writer(state, save))
    row.update(task=task, items=items, card=a.card, source=a.source)
    if row["status"] != "錯誤":
        check(row["paths"] and state.get("entry"), "委派未取得送件收據")
        save(sent=row)
    return row


def delegate(a, message):
    _validate_request(a, message)
    cards, repo = sv.write_target(a, a.card, must_exist=False)
    cards = Path(cards).resolve()
    sv.repo_key_gate(repo)
    source = a.source
    segment = "\n".join("> " + line for line in message.splitlines())
    if a.item:
        segment += "\n\n<!-- delegate: " + source + " -->\n## 本卡負責\n" + "\n".join("- " + x for x in a.item)
    turn_atomize.gate([segment])
    if not a.apply:
        return dict(status="dry-run", cards=str(cards), card=a.card, source=source, items=a.item)
    folder = Path(sv.ai_core_dir()) / "state" / "delegations"
    folder.mkdir(parents=True, exist_ok=True)
    address = [str(cards), repo, a.card, source]
    legacy = folder / (digest(json.dumps(address)) + ".json")
    journal = folder / (digest(json.dumps([*address, a.item])) + ".json")
    request = {k: v for k, v in vars(a).items() if k not in ("from_file", "intent")}
    fingerprint = digest(json.dumps([request, message], sort_keys=True))
    ccs = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    with tl.locked(folder):
        if legacy.is_file():
            journal = legacy
        state = json.loads(journal.read_text(encoding="utf-8")) if journal.exists() else {}
        check(state.get("request", fingerprint) == fingerprint, "同來源交辦內容不同")

        def save(**fields):
            state.update(fields)
            sv._atomic_write(journal, json.dumps(state, ensure_ascii=False))

        if state.get("sent"):
            return state["sent"]
        return _apply_delegation(a, cards, repo, segment, ccs, fingerprint, state, save)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "repo", "card", "title", "writer", "from-file"):
        p.add_argument("--" + name, required=True)
    for name in ("cards-hub", "cards", "target-repo", "parent", "acs", "slug", "hold"):
        p.add_argument("--" + name)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--task")
    g.add_argument("--no-task")
    p.add_argument("--intent", choices=("run", "list", "decide"), default="run")
    p.add_argument("--item", action="append", default=[])
    p.add_argument("--apply", action="store_true")
    a = p.parse_args(argv)
    try:
        text = sys.stdin.read() if a.from_file == "-" else Path(a.from_file).read_text(encoding="utf-8")
        row = delegate(a, text)
    except (OSError, RuntimeError, ValueError, sv.CardsError, sv.yaml.YAMLError) as e:
        row = dict(status="錯誤", error=str(e))
    print(json.dumps(row, ensure_ascii=False))
    return int(row["status"] == "錯誤")


if __name__ == "__main__":
    sys.exit(main())
