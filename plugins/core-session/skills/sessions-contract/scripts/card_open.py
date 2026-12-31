#!/usr/bin/env python3
"""定義：依 CardTaskLaw 查卡、補缺與入帳。
規則：find 唯讀，open 預設乾跑。指定意圖時須有來源 ACS／輪號。
架構：task_init 寫項目，cards writer 寫卡。test=tests/test_card_open_delegate.py
流程：查歸屬 → 定 task → 入帳 → 掛卡 → 核對雙向連結。
"""
import argparse
import contextlib
import difflib
import fcntl
import functools
import hashlib
import json
import os
import re
import shlex
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__":
    sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import acs_create
import hub_route
import id_format as ids
import session_views as sv
import sv_cards_write as cw
import sv_pins
from sv_config import xpkg_path

for package in ("hub-ledger", "task-update"):
    sys.path.insert(0, str(xpkg_path(package, "scripts")))
import hub_ledger as H
import card_task_links as links
import task_init


def result(status, reason, candidates=(), **extra):
    return dict(result=status, reason=reason, candidates=list(candidates), **extra)


def scan(root):
    """不可用帳本的容錯讀法：壞檔若當空檔，會在別處重建一張。"""
    ledger, _ = H.ledger(root)
    paths = {h: Path(p) for h, p in sv.hub_cards_paths().items()}
    for e in ledger["hubs"]:
        p = H.cards_file(root, e)
        if not e.get("system") or p.exists():
            paths.setdefault(e["id"], p)
    if os.getenv("SESSION_CARDS"):
        p = Path(os.environ["SESSION_CARDS"])
        hub = sv.PP.hub_of_cards_path(p)
        if not hub or (hub in paths and p != paths[hub]):
            raise ValueError("SESSION_CARDS 與中心卡檔不符，請確認路徑")
        paths[hub] = p
    centers = {h.acs for h in sv.PP.hub_identities(root) if h.acs}
    managed = {h for h, _ in sv.PP.takeover_hubs(root)}
    rows, repos = [], {}
    for hub, path in paths.items():
        try:
            raw = path.read_text(encoding="utf-8")
            data = sv.yaml.load(raw, Loader=cw.CardLoader)
            if data is None and not re.search(r"(?m)^\s*[^\s#]", raw):
                data = {}
            for repo, cards in data.items():
                if str(repo).startswith("_"):
                    continue
                repos.setdefault(repo, set()).add(hub)
                for name, body in cards.items():
                    if str(name).startswith("_") and name != "_archived":
                        continue
                    if not isinstance(body, dict) or (name == "_archived" and
                                                      any(not isinstance(v, dict) for v in body.values())):
                        raise ValueError("卡格式錯誤")
            for repo, card, body, arch in H.iter_cards(data):
                ts, aa = H.card_refs(body)
                # 同 ID 可能跨 repo；逐卡套 PersonaPorts 規則，避免另一張的接管狀態串入。
                taken = None
                if not arch and hub in managed and not centers.intersection(map(bare, aa)):
                    if sv.PP.takeover_value(data.get("_takeover"), body):
                        taken = hub
                rows.append(dict(hub=hub, repo=repo, card=card, acs=aa, task=ts, taken_by=taken,
                                 archived=arch, missing=[k for k, v in (("task", ts), ("acs", aa)) if not v]))
        except Exception as exc:
            raise ValueError("卡檔讀取失敗：%s（%s）" % (path, type(exc).__name__)) from exc
    return paths, repos, rows


def bare(value):
    return sv.split_target(value or "")[1]


def similar(text, row):
    for name in [row["card"], *row["task"], *row["acs"]]:
        x, y = name.casefold(), text.casefold()
        if hub_route._name_in(x, y) or hub_route._name_in(y, x) or difflib.SequenceMatcher(None, x, y).ratio() >= .6:
            return True
    return False


def where(rows):
    return "、".join("%s/%s/%s" % (r["hub"], r["repo"], r["card"]) for r in rows)


def located(repo, key, name, root=None):
    """實體真正放在哪個資料根。委派沒帶 --target-repo 時建在中心那邊、卡卻記在別的專案，不能只看卡的專案名；都沒有才當作在該專案。
    多個根同名時分不出是哪一份，先認正在查的 root：認錯頂多換號或請人確認，漏認會讓兩張卡共寫同一份。"""
    home = Path(sv.ai_core_dir())
    own, here = entity_root(repo, home), entity_root(getattr(project_dir(), "name", None), home)
    kind = "sessions" if key == "acs" else "tasks"
    return next((p for p in dict.fromkeys((own, root or own, here, home.resolve()))
                 if any((p / kind / sub / name).is_dir() for sub in ("", "archived"))), own)


def used(row, key, root):
    """這張卡在 root 占用的 ID：實體真的放在 root，或卡的專案就歸 root（實體被委派建到別處也算，否則同專案會有兩張卡用同一個 ID）。
    沒有自己 .ai-core 的專案共用使用者層，所以比的是資料根，不是專案名。"""
    home, pairs = Path(sv.ai_core_dir()), [sv.split_target(v) for v in row[key]]
    return {name for repo, name in pairs if root in (entity_root(repo or row["repo"], home), located(repo or row["repo"], key, name, root))}


def unlinked(a, rows):
    """查無卡時，還沒掛上任何卡的 task（先建成僅 task 的）：指名的，或標題、ID 相近的。委派要帶 --task 接手，才不會另建一份。"""
    root, text = entity_root(a.repo or getattr(project_dir(), "name", None), Path(sv.ai_core_dir())), a.text or a.card
    sessions, tasks = H.candidates(root)
    taken = set().union(*(used(r, "task", root) for r in rows))
    return [dict(task=t, title=fm.get("title"), acs=[s for s, x in sessions.items() if bare(x.get("task")) == t])
            for t, fm in tasks.items() if t not in taken and fm.get("status") != "completed"
            and (t == a.task or text and similar(text, dict(card=str(fm.get("title") or t), task=[t], acs=[])))]


def elsewhere(a, rows, scope):
    """--hub／--repo 範圍查無時看範圍外：同專案同名卡、同一份實體已掛的卡，都不能當成沒有。→ (同一張, 文字相近)"""
    repo, text = a.repo or getattr(project_dir(), "name", None), a.text or a.card
    root = entity_root(repo, Path(sv.ai_core_dir()))
    rest = [r for r in rows if r not in scope]
    same = [r for r in rest if a.card and (repo, a.card) == (r["repo"], r["card"])
            or any(getattr(a, k) and getattr(a, k) in used(r, k, root) for k in ("acs", "task"))]
    return same, [r for r in rest if r["repo"] == repo and text and similar(text, r)]


def find(a, rows):
    scope = [r for r in rows if (not a.repo or r["repo"] == a.repo) and (not a.hub or r["hub"] == a.hub)]
    for key in ("acs", "task", "card"):
        val = getattr(a, key)
        if not val:
            continue
        hits = [r for r in scope if (val == r[key] if key == "card" else val in map(bare, r[key]))]
        if hits:
            if len(hits) > 1:
                return result("ambiguous", "多張符合，請指定 --hub、--repo 或 ID", hits)
            r = hits[0]
            status = "archived" if r["archived"] else "partial" if r["missing"] else "hit"
            return result(status, "已封存，請先確認是否恢復" if r["archived"] else key, hits)
    same, close = elsewhere(a, rows, scope)
    if same:
        return result("ambiguous", "已在別張卡或別的中心（%s），請改用該 --hub／--repo" % where(same), same)
    text = a.text or a.card
    near = [r for r in scope if text and similar(text, r)] + close
    return result("none", "文字相近，請指定候選或帶 --new 另建" if near else "查無卡", near)


def route(a, hit, paths, repos, repo):
    hub = hit["hub"] if hit else a.hub
    choices = set(paths) - {H.SYSTEM_HUB}
    owners = repos.get(repo, set()) & choices
    if not hub and len(owners) == 1:
        hub = next(iter(owners))
    if not hub and a.acs:
        hub = hub_route.file_hub(a.acs)[0]
    if not hub:
        decision = hub_route.judge_text(a.title)
        if decision["confidence"] in hub_route.FILE_CONF:
            hub = decision["hub"]
    if hub not in paths or (not hit and hub == H.SYSTEM_HUB and not a.hub):
        return None, sorted(choices)
    sv_pins.repo_key_gate(repo)
    args = argparse.Namespace(repo=repo, cards_hub=hub)
    path, key = sv_pins.write_target(args, a.card, must_exist=bool(hit))
    if Path(path) != paths[hub] or key != repo:
        raise ValueError("寫入目標與查卡結果不符")
    return hub, path


def component(name):
    if not name or name in (".", "..") or re.search(r"[/\\:\r\n]", name):
        raise ValueError("無效的 repo 或 ID")
    return name


@functools.cache   # 每張卡都會問一次；main 開頭清掉
def project_dir():
    """本窗所在專案；在施工 worktree 裡換回主工作目錄，免得把 worktree 名當成專案。"""
    project = sv._project_root()
    return (sv._main_checkout(project) or project) if project else None


def entity_root(repo, home):
    """專案有自己的 .ai-core 就建在那裡，沒有才用使用者層（結果列在輸出的 root）。一律回實際路徑：.ai-core 可能是指向使用者層的捷徑，同一處換個寫法不能當成兩處。"""
    project, base = project_dir(), sv.repos_dir()
    for p in (project if project and project.name == repo else None, base and repo and base / repo):
        if p and (p / ".ai-core").is_dir():
            return (p / ".ai-core").resolve()
    return Path(home).resolve()


def pick_slug(a, base):
    slug = a.slug or ids.slug_of(base)
    if a.slug and ids.slug_problem(a.slug):
        raise ValueError(ids.slug_problem(a.slug))
    if not slug or ids.slug_problem(slug):
        slug = re.sub("[^a-z0-9]+", "-", a.title.lower()).strip("-")[:40].rstrip("-")
        if not slug or ids.slug_problem(slug):
            slug = "task-" + hashlib.sha256(a.title.encode()).hexdigest()[:10]
    return slug


def linked_task(a, sessions, task, acs, ts):
    """核對既有 ACS 的 SESSION.task → 該用的 task。"""
    if component(acs) not in sessions:
        raise ValueError("ACS 查無或已封存，請確認 --repo／--acs")
    linked = bare(sessions[acs].get("task"))
    if linked and linked != task and linked not in map(bare, ts):
        if task:
            raise ValueError("SESSION.task 與指定 task 衝突")
        task = linked
    return task


def resolve(a, hit, rows, root, now):
    """斷在登卡前：沿用未掛卡、同名同 slug 的 task，再由 SESSION.task 找回 ACS。"""
    ts, aa = (hit["task"], hit["acs"]) if hit else ([], [])
    task = links._main_task(root, ts) if ts else a.task
    acs = bare(aa[0]) if aa else a.acs
    if a.task and a.task in map(bare, ts):
        task = a.task
    if len(aa) > 1 or (a.acs and a.acs != acs) or (a.task and task != a.task):
        raise ValueError("指定 ID 與卡上主 task／ACS 衝突，請確認")
    sessions, tasks = H.candidates(root)
    if acs:
        task = linked_task(a, sessions, task, acs, ts)
    slug, new = pick_slug(a, task or acs), None
    others = [(r, used(r, "task", root), used(r, "acs", root)) for r in rows if r != hit]
    taken = set().union(*(t for _, t, _ in others))

    def free(kind, busy):   # 卡上占用的（實體可能在別的根）與這個根裡已有的都跳過
        return ids.free_id(slug, lambda x: x in busy or any((root / kind / sub / x).exists() for sub in ("", "archived")), now)

    if not task:
        matches = [t for t, fm in tasks.items() if t not in taken and fm.get("title") == a.title
                   and re.fullmatch(re.escape(slug) + r"(?:-\d+)?", ids.slug_of(t))]
        if len(matches) > 1:
            raise ValueError("同名 task 多筆，請指定 --task")
        task = matches[0] if matches else free("tasks", taken)
    component(task)
    if task not in tasks and (a.task or ts or (acs and sessions[acs].get("task"))):
        raise ValueError("task 查無或已封存，請確認 --repo／--task")
    if not acs and a.level == "card":
        matches = [x for x, fm in sessions.items() if bare(fm.get("task")) == task]
        if len(matches) > 1:
            raise ValueError("同 task 有多個 ACS，請指定 --acs")
        acs = next(iter(matches), None)
        if not acs:
            new = free("sessions", set().union(*(x for _, _, x in others)))
    if acs and a.parent and bare(sessions[acs].get("parent")) != bare(a.parent):   # ACS 不論從卡上、--acs 或 task 反查來，都在定案後核對
        raise ValueError("ACS %s 已存在，父卡與 --parent 不同；請改用 session-create 的父子步驟" % acs)
    clash = [r for r, t, x in others if task in t or acs in x]
    if clash:
        raise ValueError("實體已掛他卡（%s），請確認中心與 ID" % where(clash))
    return task, acs, new


def center(root, acs):
    fm = H._fm(root / "sessions" / acs / "SESSION.md") or {}
    return any(str(fm.get(k) or "").lower() not in ("", "false", "null") for k in ("hub", "hub_temp"))


def create_acs(root, new, title, task, now, apply, parent=None):
    """先在同檔案系統備齊整包，再一次登記；中途失敗不留半份 SESSION。"""
    kw = dict(acs_id=new, task=task, now=now, parent=parent, ccs=os.getenv("CLAUDE_CODE_SESSION_ID"))
    preview = acs_create.create(None, title, root=root, gate=apply, **kw)
    if apply:
        sessions = root / "sessions"
        sessions.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=sessions) as tmp:
            staged = acs_create.create(None, title, root=tmp, apply=True, link=False, **kw)
            Path(preview["path"]).mkdir()   # 先佔號：rename 會蓋掉別人剛佔、還空著的目錄
            try:
                Path(staged["path"]).rename(preview["path"])
            except OSError:
                with contextlib.suppress(OSError):
                    Path(preview["path"]).rmdir()
                raise
    return preview["acs"]


def ensure_acs(root, acs, new, a, task, now):
    """沒有就建；子卡定案後才寫父卡，上次停在寫父卡之前的，重跑會補上。"""
    acs = acs or create_acs(root, new, a.title, task, now, a.apply, a.parent)
    if a.apply and a.parent:
        acs_create.link_child(sv.acs_dir_of(a.parent)[0], acs, now)
    return acs


def patch_card(text, repo, card, hit, task, acs):
    """只展開目標的行內 mapping；共編期間欄值已變就停，避免蓋過新綁定。"""
    lines = text.split("\n")
    loc = cw.find_repo(lines, repo)
    if not hit:
        fields = {"Task": [task], "ACS": [acs]}
        if not loc and text.strip() == "{}":
            lines = []
        return cw.add_card("\n".join(lines), repo, card, fields)
    body = sv.yaml.safe_load(text)[repo][card]
    if H.card_refs(body) != (hit["task"], hit["acs"]):
        raise ValueError("卡已變動，請重查")
    text = cw.expand_card(text, repo, card)
    for k, v in (("Task", task), ("ACS", acs)):
        if not hit[k.lower()]:
            text = cw.set_field(text, repo, card, k, [v])
    return text


def actionable(a, found):
    if found["result"] == "none":
        return a.new or not found["candidates"]
    return found["result"] in ("hit", "partial")


def unused(a, hit):
    """明確給了卻不會掛上的對象 → 說明｜None。默默丟掉還回 ok，之後會多出一張孤兒。"""
    if hit:
        return "指定的卡名與 ID 所在的卡（%s）不同，請確認" % hit["card"] if a.named and a.named != hit["card"] else None
    drop = [flag for flag, v in (("--acs", a.acs), ("--parent", a.parent), ("--card", a.named), ("--hub", a.hub)) if v] if a.level == "task" else []
    return "只建 task 不會掛 %s，請改用 --level card" % "、".join(drop) if drop else None


def warnings(a, hit, repo, repos, task, reused):
    """照做了，但和你說的可能有出入的地方。"""
    out, here = [], getattr(project_dir(), "name", None)
    if a.repo and repo not in repos and not (sv.repos_dir() and (sv.repos_dir() / repo).is_dir()):
        out.append("卡檔與磁碟都沒有專案 %s，請確認 --repo 沒打錯" % repo)
    if hit and not a.repo and repo != here:
        out.append("命中的是專案 %s 的卡，不是目前專案 %s" % (repo, here))
    if hit and a.new:
        out.append("已有同一張卡，沒有另建")
    if reused and not hit and not a.task:
        out.append("沿用還沒掛卡的同名 task %s；不是同一件事請改 --slug 重開" % task)
    return out


def execute(a, home, found, index, argv):
    paths, repos, rows = index
    if not actionable(a, found):
        return found
    hit = found["candidates"][0] if found["result"] != "none" else None
    why = unused(a, hit)
    if why:
        raise ValueError(why)
    level = "card" if hit else a.level   # 已有卡：只補 task 不掛回去會變成孤兒，一律照完整卡補
    repo = hit["repo"] if hit else a.repo or getattr(project_dir(), "name", None)
    if not repo or (level == "card" and not hit and not a.repo and repo not in repos):   # 推斷來的名字卡檔沒有＝可能猜錯
        return result("ambiguous", "專案不明（推斷為 %s），請指定 --repo" % repo, found["candidates"], hubs=sorted(paths))
    component(repo)
    hub = None
    if level == "card":
        hub, path = route(a, hit, paths, repos, repo)
        if not hub:
            return result("ambiguous", "歸屬不明，請指定 --hub", found["candidates"], hubs=path)
    if hub and not hit:
        if a.card.startswith("_"):
            raise ValueError("卡名不可用 _ 開頭")
    root, now = entity_root(repo, home), sv._tw_now()
    for key in ("acs", "task") if hit else ():
        if hit[key]:
            owner, name = sv.split_target(hit[key][0])
            root = located(owner or repo, key, name)
            break
    if hit and hit["acs"] and not hit["task"] and center(root, bare(hit["acs"][0])):
        raise ValueError("這是中心自己的卡，不建 task")
    a.level = level
    task, acs, new = resolve(a, hit, rows, root, now)
    card = hit["card"] if hit else a.card
    directory = root / "tasks" / task
    listing = directory / "TASKLIST.json"
    out = result("ok" if a.apply else "plan", found["reason"], found["candidates"],
                 hub=hub, repo=repo, root=str(root), card=card if hub else None, task=task, acs=acs, steps=[])
    notes = warnings(a, hit, repo, repos, task, listing.exists())
    if notes:
        out["warning"] = "；".join(notes)
    steps = out["steps"]
    step = "task"
    try:
        if not listing.exists() or not (directory / "TASK.md").exists():
            steps.append(step)
            if a.apply:
                task_init.init_task(directory, a.title, now, sv, waiver=not hub)
        step = "items"
        titles = a.item or ([a.title] if not a.task and (not hit or not hit["task"]) else [])
        out["items"] = task_init.pending_items(listing, titles, a.apply, intent=a.intent, source=a.source)
        if out["items"]:
            steps.append(step)
        elif a.item:
            out["warning"] = "；".join([*filter(None, [out.get("warning")]), "待辦都已有同名的（可能已結束），沒有另加；是新的事請換標題"])
        if not hub:
            return out
        step = "acs"
        if not acs:
            steps.append(step)
        acs = out["acs"] = ensure_acs(root, acs, new, a, task, now)
        step = "card"
        if not hit or hit["missing"]:
            steps.append(step)
            cw.patch_file(path, lambda text: patch_card(text, repo, card, hit, task, acs), a.apply)
        step = "link_fix"
        steps.append(step)
        if a.apply:
            task_init.drop_waiver(directory, sv)
            task_init.drop_waiver(root / "sessions" / acs, sv, "SESSION.md", "task_waiver")
            report = links.link_fix(home, True, acs, scope=(hub, repo, card, root))
            linked = H._fm(root / "sessions" / acs / "SESSION.md").get("task")
            expected = hit["task"] if hit and hit["task"] else [task]
            if report["skipped"] or bare(linked) not in map(bare, expected):
                raise ValueError("雙向掛接需人工確認")
        return out
    except Exception as exc:
        if not a.apply:
            raise
        out.update(result="incomplete", reason=str(exc), missing=[step],
                   retry=shlex.join(["python3", str(Path(__file__).resolve()), *argv]))
        if not (directory / "TASK.md").is_file():
            out["task"] = None
        return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    for cmd in ("find", "open"):
        p = commands.add_parser(cmd, allow_abbrev=False)
        for name in ("acs", "task", "card", "repo", "hub"):
            p.add_argument("--" + name)
        if cmd == "find":
            p.add_argument("--text")
        else:
            p.add_argument("--level", choices=("card", "task"), required=True)
            p.add_argument("--title", required=True)
            p.add_argument("--slug")
            p.add_argument("--parent")
            p.add_argument("--intent", choices=("run", "list", "decide"))
            p.add_argument("--source", help="入帳來源 ACS/輪號")
            p.add_argument("--item", action="append", default=[])
            p.add_argument("--new", action="store_true")
            p.add_argument("--apply", action="store_true")
    a = parser.parse_args(argv)
    project_dir.cache_clear()
    try:
        home = Path(sv.ai_core_dir())
        for key in ("acs", "task"):
            if getattr(a, key):
                repo, value = sv.split_target(getattr(a, key))
                if repo and a.repo and repo != a.repo:
                    raise ValueError("repo 前綴不一致")
                a.repo = repo or a.repo
                setattr(a, key, component(value))
        if a.cmd == "open":
            if bool(a.intent) != bool(a.source) or (a.source and not re.fullmatch(r"[\w.:-]+/[\w.-]+", a.source)):
                raise ValueError("--intent 與 --source ACS/輪號須一起提供")
            a.text = a.title = a.title.strip()
            a.named, a.card = a.card, a.card or a.title
            if any(not v.strip() or "\n" in v or "\r" in v for v in (a.title, a.card, *a.item)):
                raise ValueError("標題、卡名與 item 須為非空單行")
            try:
                cw.secret_gate(a.title, a.card, a.item, a.slug or "")
            except Exception as exc:
                raise ValueError("%s；若不是機敏值，請換個說法" % exc) from exc
            if a.parent and not (sv.acs_dir_of(a.parent)[0] / "SESSION.md").is_file():
                raise ValueError("父卡查無")
        index = scan(home)
        if a.hub and a.hub not in index[0]:
            raise ValueError("中心 %s 查無，現有：%s" % (a.hub, "、".join(sorted(index[0]))))
        out = find(a, index[2])
        loose = unlinked(a, index[2]) if a.cmd == "find" and out["result"] == "none" else []
        if loose:
            out.update(unlinked=loose, reason=out["reason"] + "；有還沒掛卡的 task，是同一件事就帶 --task 接手")
        if a.cmd == "open" and actionable(a, out):
            if a.apply:
                home.mkdir(parents=True, exist_ok=True)
                with (home / ".card-open.lock").open("a") as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX)
                    index = scan(home)
                    out = execute(a, home, find(a, index[2]), index, argv)
            else:
                out = execute(a, home, out, index, argv)
    except Exception as exc:
        out = result("error", str(exc) + "；請檢查後重試")
    print(json.dumps(out, ensure_ascii=False))
    return 2 if out["result"] in ("incomplete", "error") else 0


if __name__ == "__main__":
    sys.exit(main())
