"""sv_pins.py — session_views 拆分模組：pin 子命令／spawn／retire／cards 子命令（逐字搬自 session_views.py 原第 2627–2992 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import argparse
import contextlib
import io
import difflib
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

import sv_turn_guard as tg

import yaml


def _unpin_off_role(rows, roles, names, apply):
    """order.pin_roles（FOS issue 4）：已釘選但角色不在名單者取消釘選 → job id 清單。"""
    ids = plan_role_unpins(rows, set(read_pins()), roles)
    for i in ids:
        print("unpin %s %s（角色不在 order.pin_roles）" % (i, names.get(i)))
    if ids and apply:
        write_pins_remove(ids)
    return ids


def cmd_pin(args):
    """把 pinned 內卡＋同卡已被手動釘選（PinFollow）的 job 補進 CC Pinned 區，再依 r03 規則定 Pinned 區序
    （預設 ACS 更新時間新者在上；使用者拖過則只掛新端進同卡組）。spawn／notify 自動呼叫；既有 session 一鍵補。釘選只增不減，唯 order.pin_roles 有設時取消名單外角色。"""
    if getattr(args, "revert", False):
        return pin_edit_revert(args)
    if getattr(args, "add", None) or getattr(args, "remove", None):
        return pin_edit(args)
    try:
        cfg, data, ranks, rows = _registry(args)
        o = cfg.get("order", {})
        names = {r["a"]["id"]: r["a"].get("name") for r in rows}
        ledger = read_pin_ledger()
        pinned_all = hub_pinned_all()
        unpinned, drop = plan_unpins(rows, ledger, set(read_pins()), pinned_all)
        for c in drop:
            print("unpin-card %s（手動取消釘選 → 退出 hubs/{中心}.json pinned）" % c)
        if drop and args.apply:
            hub_unpin_cards(drop)
            pinned_all = [c for c in pinned_all if c not in drop]
        roles = pin_roles(cfg)
        todo = plan_pins(rows, pinned_all, set(read_pins()), skip=unpinned, roles=roles)
        off_role = _unpin_off_role(rows, roles, names, args.apply)
        for i in todo:
            print("pin %s %s" % (i, names.get(i)))
        if todo and args.apply:
            write_pins_add(todo)
            miss = [i for i in todo if i not in read_pins()]
            print("pin：降級（讀回缺 %s，請 ctrl+T 手動）" % ",".join(miss) if miss
                  else "pin：已寫入 jobs/pins.json 並讀回一致（畫面請目視確認）")
        pins = set(read_pins()) | (set() if args.apply else set(todo))
        positions = job_positions(rows)
        if getattr(args, "auto_order", False):
            ledger["manual"] = False
            ledger["pos"] = {}
        manual = False   # PinGroupLaw（261020）：不再偵測手排；組位置本身即使用者手排結果
        plan = plan_pin_order(rows, positions, pins, role_order=o.get("role_order", ROLE_ORDER))
        for a, old, new in plan:
            print("pin-order %s %s %d -> %d" % (a["id"], a.get("name"), old, new))
        if not args.apply:
            print("（dry-run；加 --apply 執行）" if any((todo, plan, drop, off_role)) else "pin：無需調整")
            return 0
        for a, old, new in plan:
            _atomic_write(str(job_order_path(a["id"])), str(new), 0o644)
            positions[a["id"]] = (new, positions[a["id"]][1])
        pin_ledger_path().parent.mkdir(parents=True, exist_ok=True)
        _atomic_write(str(pin_ledger_path()), json.dumps(
            {"manual": manual, "pos": {i: positions[i][0] for i in pins if i in positions},
             "unpinned": [i for i in unpinned if i not in pins]}, indent=2), 0o644)
        if not any((todo, plan, drop, off_role)):
            print("pin：無需調整")
        apply_state_order(cfg, rows, True)   # StateOrderLaw：進場補名／派工後，非釘選新窗同輪依卡號歸位
    except Exception as e:  # noqa — 靜默降級
        print("pin：降級（%s），請 ctrl+T 手動" % e)
    return 0


NO_REPO_ASK = ("停：找不到可開窗的 Repo（cwd=%s 為家目錄；已依序查 ①Repo 中心端 AI_CORE_CASTLE_DIR／FOS_SSOT_ROOT "
               "②卡片檔各 repo ③Repo 存放地 AI_CORE_REPOS_DIR ④~/Projects，皆無 .ai-core 指向此 ACS 根）。委派的事先不執行，"
               "請使用者擇一：給 Repo 路徑（--cwd）｜為此新建 Repo｜指定一個 Repo 當中心端並寫入 ~/.ai-core/config/.env 的 AI_CORE_CASTLE_DIR")


def card_no(data, ranks, card, cwd=None, acs=None):
    """卡名次解析（261021 交辦 219：卡檔 repo key 可與目錄名不同，如 MyRepo-Personal vs MyRepo）：
    ①--acs 反查含該 ACS 的卡（repo key 以卡檔為準）②basename(cwd) ③掃全部 repo，卡名唯一才採用"""
    if acs:
        repo, c = find_card_by_acs(data, split_target(acs)[1])
        if c and ranks.get(repo, {}).get(c) and (c == card or not card):
            return ranks[repo][c]
    base = os.path.basename((cwd or "").rstrip("/"))
    same = [r[card] for k, r in ranks.items() if repo_base(k) == base and card in r]   # I19：同 repo 多中心檔（repo@中心）
    if len(same) == 1:
        return same[0]
    hits = [r[card] for r in ranks.values() if card in r]
    return hits[0] if len(hits) == 1 else None


def project_dirs():
    """候選專案目錄：①Repo 中心端 Castle ②卡片檔各 repo key 於 Repo 存放地者
    ③Repo 存放地 AI_CORE_REPOS_DIR/* ④~/Projects/*（WSL 原生）；呼叫端只做比對用、不另加權"""
    out = [c for c in (castle_dir(),) if c]
    rd = repos_dir()
    if rd:
        try:
            out += [rd / repo_base(k) for k in cards_data(argparse.Namespace(cards=None))
                    if not str(k).startswith("_") and (rd / repo_base(k)).is_dir()]
        except Exception:  # noqa — 卡檔缺／壞 → 跳過此層
            pass
    for base in filter(None, (rd, Path.home() / "Projects")):
        try:
            out += sorted(d for d in Path(base).iterdir() if d.is_dir())
        except OSError:
            pass
    return list(dict.fromkeys(out))


def trusted_cwd(cwd):
    """cwd≠家目錄 → 原樣；＝家目錄 → 第一個 .ai-core 實體路徑＝~/.ai-core 的專案目錄；皆無 → None"""
    home = Path.home().resolve()
    if Path(cwd).expanduser().resolve() != home:
        return Path(cwd)
    want = (home / ".ai-core").resolve()
    for d in project_dirs():
        try:
            if (d / ".ai-core").exists() and (d / ".ai-core").resolve() == want:
                return d
        except OSError:
            continue
    return None


def register_spawn(sub):
    p = sub.add_parser("spawn")
    p.add_argument("--cwd", required=True)
    p.add_argument("--card", required=True)
    p.add_argument("--role", required=True, choices=["develop", "discuss"])
    p.add_argument("--model")
    p.add_argument("--effort")
    p.add_argument("--status")
    p.add_argument("--prompt")
    p.add_argument("--acs")
    p.add_argument("--no", help="覆寫名次")
    p.add_argument("--no-order", action="store_true", help="spawn 後不自動 order 歸位")
    p.add_argument("--verbose", action="store_true", help="展開指令、上色、pin、order 重排細節（預設只印一行結果）")
    p.add_argument("--run", action="store_true")
    p.set_defaults(fn=cmd_spawn)


def _launch_job_id(launch):
    ids = set(re.findall(r"(?m)^\s*backgrounded\s*·\s*([0-9a-f]{8})\s*·", launch))
    return ids.pop() if len(ids) == 1 else None


def _find_spawned_jobs(before, prompt, name, *, identify=False, job_id=None):
    if not identify:
        time.sleep(1)
        return own_new_jobs(agents_json(), before, prompt=prompt, name=name)
    if not job_id:
        return []
    for _ in range(5):
        time.sleep(1)
        jobs = [a for a in agents_json() if a["id"] == job_id]
        new = own_new_jobs(jobs, before, prompt=prompt, name=name)
        if len(new) == 1 and re.fullmatch(job_id + r"(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", new[0].get("sessionId") or ""):
            return new
    return []


def _decorate_spawned_jobs(cfg, args, new, ids):
    detail = io.StringIO()  # 261013：細節（上色／pin／order 重排）收進 detail，預設只印一行結果；--verbose 才展開
    with contextlib.redirect_stdout(detail):
        color, cerr = want_color(cfg, args.role, args.status)
        if cerr:
            print(cerr)
        if color:
            for a in new:
                print(color_adapter(a["id"], color, a.get("sessionId"), a.get("state")))
        if not getattr(args, "no_order", False):  # 新開者依 order 歸位，不留在最下面；釘選卡一併入 Pinned 區
            cmd_pin(argparse.Namespace(config=args.config, cards=args.cards, apply=True))
            ns = argparse.Namespace(config=args.config, cards=args.cards, apply=True)
            if cfg.get("order", {}).get("respect_manual", True):  # 預設只定位新端，不翻動使用者拖過的順序
                cmd_order_insert(ns, ids)
            else:
                cmd_order(ns)
    return [l for l in detail.getvalue().splitlines() if l.strip()]


def cmd_spawn(args):
    cfg = load_config(args.config)
    data = cards_data(args)
    ranks = card_rank(data)
    cwd = trusted_cwd(args.cwd) or castle_dir()   # 261021 交辦 219：家目錄非互動 spawn 會被「Workspace not trusted」擋 → 改選同 .ai-core 的專案目錄
    if not cwd:
        print(NO_REPO_ASK % args.cwd)
        return 2
    args.cwd = str(cwd)
    no = args.no or card_no(data, ranks, args.card, args.cwd, args.acs)
    if not no:
        print("查無卡名次：%s（卡檔 repo key：%s；可用 --no 覆寫）" % (args.card, "、".join(ranks) or "-"))
        return 2
    binding = getattr(args, "switch_binding", None)
    try:
        cmd, name = build_spawn_cmd(cfg, args.card, args.role, no, args.model, args.status, args.prompt, args.acs,
                                    effort=getattr(args, "effort", None), switch_binding=binding)
    except (ValueError, KeyError) as e:
        print("spawn 參數錯誤：%s" % e)
        return 2
    if not args.run or getattr(args, "verbose", False):
        print("cwd: %s" % args.cwd)
        print(shlex.join(cmd))
    if not args.run:
        print("（dry-run；加 --run 執行）")
        return 0
    before = {a["id"] for a in agents_json()}
    rc, out, err = run_claude(cmd[1:], cwd=args.cwd)
    if binding is not None:
        args.spawned_job_id = _launch_job_id(out + "\n" + err)
    if rc != 0:
        print("spawn 失敗：%s" % (err.strip() or out.strip())[:300])
        return 1
    new = _find_spawned_jobs(before, cmd[-1], name, identify=binding is not None,
                             job_id=getattr(args, "spawned_job_id", None))
    if binding is not None:
        args.spawned_ccs = new[0]["sessionId"] if new else None
    ids = [a["id"] for a in new]
    got = next((a.get("name") for a in new), None)
    lines = _decorate_spawned_jobs(cfg, args, new, ids)
    if getattr(args, "verbose", False):
        print("\n".join(lines))
    moved = sum(1 for l in lines if l.startswith("order ") and "->" in l)
    ok = bool(ids) and (binding is not None or got == name)
    print("spawn %s：id=%s 名稱=%r（%s）；排序調整 %d 筆%s" % (
        "成功" if ok else ("未偵測到新端" if not ids else "名稱不一致"), ",".join(ids) or "-", got,
        "一致" if got == name else "預期 %r" % name, moved, "" if getattr(args, "verbose", False) else "（--verbose 看細節）"))
    return 0 if ok else 3


def git_uncommitted(cwd):
    """回傳 (ok, 說明)。RetireLaw（261012 turn 052 使用者裁決）：只要求「無未 commit 內容」，不要求 push。
    rm 只會連帶刪「獨立 worktree」；主工作目錄不受 rm 影響（多視窗共用，殘留異動不屬本 job），一律允許。"""
    def git(*a):
        return subprocess.run(["git", "-C", cwd, *a], capture_output=True, text=True)
    gd, cd = git("rev-parse", "--absolute-git-dir"), git("rev-parse", "--path-format=absolute", "--git-common-dir")
    if gd.returncode != 0 or cd.returncode != 0:
        return False, "非 git 目錄或 git 失敗，視為不允許"
    if gd.stdout.strip() == cd.stdout.strip():
        return True, ""  # 主工作目錄
    r = git("status", "--porcelain")
    if r.returncode != 0:
        return False, "獨立 worktree git status 失敗，視為不允許"
    if r.stdout.strip():
        return False, "獨立 worktree 有未 commit 內容"
    return True, ""


def worktree_of(job_id):
    p = job_state_path(job_id)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    for k, v in d.items():
        if "worktree" in k.lower() and v:
            return v
    return None


def retire_check(cfg, row, uncommitted=git_uncommitted, worktree=worktree_of):
    """RetireLaw → (允許?, 原因)；worktree 與 cwd 皆須無未 commit 內容（push 不要求）"""
    if not row or not row["parsed"]:
        return False, "名稱未登記"
    if row["role"] != "develop":
        return False, "非 develop（discuss 一律拒絕）"
    if not any(status_has(row["status"] or "", c) for c in EXIT_CODES):
        return False, "status 不含 N／A／C（尚未 next／封存／commit）"
    for path in filter(None, (row["a"].get("cwd") or "", worktree(row["a"]["id"]))):
        ok, why = uncommitted(path)
        if not ok:
            return False, why
    return True, ""


def cmd_retire(args):
    cfg, data, ranks, rows = _registry(args)
    r = next((x for x in rows if x["a"].get("id") == args.job_id), None)
    ok, why = retire_check(cfg, r)
    if not ok:
        print("拒絕 retire：%s" % why)
        return 2
    from sv_watch import keep_why  # noqa: WPS433
    why = keep_why(r["a"].get("sessionId"), r["a"].get("name"), reopen_min=0)   # WatchedKeepLaw；交棒即退場，不看打開多久
    if why:
        print("拒絕 retire：%s" % why)
        return 2
    print("將執行：claude stop %s ; claude rm %s" % (args.job_id, args.job_id))
    if not args.apply:
        print("（dry-run；加 --apply 執行）")
        return 0
    sid = getattr(args, "expect_ccs", None) or r["a"].get("sessionId")
    for sub in ("stop", "rm"):
        why = tg.stop_recheck(sid, args.job_id, agents_json, explicit=getattr(args, "user_stop", False))
        if why or sid != r["a"].get("sessionId"):
            print("拒絕 retire：%s" % (why or "排程後 session ID 已變"))
            return 2
        rc, out, err = run_claude([sub, args.job_id])
        if rc != 0:
            print("%s 失敗：%s" % (sub, (err or out).strip()[:200]))
            return 1
    print("已退場")
    return 0


def write_target(args, card=None, must_exist=True):
    """寫卡定檔（I19）：--cards／SESSION_CARDS ≻ --hub ≻ repo 寫成 repo@中心 ≻ 依「repo＋卡」所在中心檔（卡名跨檔同 repo 不重）
    ≻ 新卡：repo 只在一個中心檔 → 該檔；不在任何檔 → 預設中心；多檔皆有 → 拒絕（請 --hub）。→ (路徑, 檔內真 repo 鍵)"""
    repo = args.repo
    if getattr(args, "cards", None) or os.environ.get("SESSION_CARDS"):
        return cards_path(args), repo
    hub = _arg_hub(args)
    if HUB_KEY_SEP in repo:   # 兩者都給時以 --cards-hub 為準，但 repo 鍵一律去掉 @中心
        repo, at = repo.split(HUB_KEY_SEP, 1)
        hub = hub or at
    if hub:
        return cards_path(args, hub), repo
    paths = hub_cards_paths()
    if len(paths) <= 1:
        return cards_path(args), repo
    hits_repo, hits_card = [], []
    for h, p in paths.items():
        d = load_cards(p)
        if isinstance(d.get(repo), dict):
            hits_repo.append(p)
            if card in d[repo]:
                hits_card.append(p)
    if len(hits_card) == 1:
        return hits_card[0], repo
    if len(hits_card) > 1:
        raise CardsError("%s/%s 同時存在於多個中心卡檔，請以 --hub 指定" % (repo, card))
    if must_exist and card is not None and hits_repo:
        raise CardsError("查無卡 %s/%s（各中心卡檔皆無）" % (repo, card))
    if len(hits_repo) == 1:
        return hits_repo[0], repo
    auto, why = _auto_file_hub(args)   # AutoFileLaw（261106 D224.4）：新卡依 hub_route 判準自動歸中心卡檔
    if auto in paths:
        return paths[auto], repo
    if not hits_repo:
        return cards_path(args, DEFAULT_HUB), repo
    raise CardsError("repo %s 在多個中心卡檔（%s），hub_route 判不出（%s），新卡請以 --cards-hub 指定中心"
                     % (repo, "、".join(h for h, p in paths.items() if p in hits_repo), why or "未帶 --field ACS"))


def _auto_file_hub(args):
    """新卡 --field ACS 值 → hub_route.file_hub（high／medium 才定）→ (中心名｜None, 理由)；無 ACS → (None, None)。"""
    acs = next((v for k, v in (getattr(args, "field", None) or []) if k == "ACS"), None)
    if not acs:
        return None, None
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import hub_route
        hub, r = hub_route.file_hub(split_target(acs)[1])
        return hub, r.get("reason")
    except Exception as e:  # noqa: BLE001 — 判不出歸屬不擋建卡
        return None, "判斷失敗：%s" % e


def _cards_write(args, fn, card=None, must_exist=True):
    try:
        path, args.repo = write_target(args, card, must_exist)
        old, new = patch_file(path, fn, args.apply)
    except CardsError as e:
        print("拒絕：%s" % e)
        return 2
    diff = list(difflib.unified_diff(old.split("\n"), new.split("\n"), "before", "after", lineterm="", n=1))
    print("\n".join(diff) if diff else "（無變更）")
    if not args.apply:
        print("（dry-run；加 --apply 寫入）")
    return 0


def repo_key_gate(repo):
    """RepoKeyLaw（261106 entity-takeover 001）：卡檔第一層恆為 Repo 名；檔名 hub-cards-{中心}.yaml 已代表中心，
    中心名（personal／work／任一既有中心）或 _ 開頭當 repo 鍵＝誤建頂層（四部自媒體短影片事故）→ 拒絕。"""
    reserved = set(hub_cards_paths()) | set(HUB_LETTERS) | {DEFAULT_HUB}
    if repo.startswith("_") or repo in reserved:
        raise CardsError("「%s」不是 Repo 名：卡檔第一層必須是 Repo（例 My-Repo），檔名已代表中心，"
                         "要指定中心請用 --cards-hub %s（置於 cards 之前）" % (repo, repo.lstrip("_") or DEFAULT_HUB))


def cmd_cards_add(args):
    try:
        repo_key_gate(args.repo)
    except CardsError as e:
        print("拒絕：%s" % e)
        return 2
    fields = {}
    for k, v in args.field or []:
        fields.setdefault(k, []).append(v)
    return _cards_write(args, lambda t: add_card(t, args.repo, args.card, fields), args.card, must_exist=False)


def _gated(args):
    try:
        repo_key_gate(args.repo)
    except CardsError as e:
        print("拒絕：%s" % e)
        return False
    return True


def cmd_cards_add_doc(args):
    if not _gated(args):
        return 2
    rc = 0
    for path in args.path:
        rc = _cards_write(args, lambda t, p=path: add_doc(t, args.repo, args.card, p, args.label), args.card) or rc
    return rc


def cmd_cards_set(args):
    if not _gated(args):
        return 2
    return _cards_write(args, lambda t: set_field(t, args.repo, args.card, args.key, args.values, args.append, args.fill), args.card)


def cmd_cards_archive(args):
    if not _gated(args):
        return 2
    return _cards_write(args, lambda t: archive_card(t, args.repo, args.card), args.card)


def cmd_cards_normalize(args):
    """全部中心卡檔（或 --hub 指定）跑 normalize_cards；寫前比 mtime（patch_file）。"""
    paths = [cards_path(args, args.hub)] if args.hub else list(hub_cards_paths().values()) or [cards_path(args)]
    for path in paths:
        try:
            old, new = patch_file(path, normalize_cards, args.apply)
            a, b = yaml.safe_load(old) or {}, yaml.safe_load(new) or {}
        except (CardsError, yaml.YAMLError) as e:
            print("拒絕：%s：%s" % (path, e))
            return 2
        moved = sum(1 for r, cards in a.items() if isinstance(cards, dict) for c, v in cards.items()
                    if isinstance(v, dict) and list(v) != list(b[r][c]))
        rel = sum(1 for r, cards in a.items() if isinstance(cards, dict) for c, v in cards.items()
                  if isinstance(v, dict) and v.get("Scroll") != b[r][c].get("Scroll"))
        print("%s：重排 %d 卡、Scroll 改相對 %d 行%s" % (path, moved, rel, "" if args.apply else "（dry-run；加 --apply 寫入）"))
    return 0


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_config import (  # noqa: E402
    HUB_LETTERS, agents_json, card_rank, load_cards, load_config, run_claude, status_has,
)
from sv_cards_write import (  # noqa: E402
    CardsError, _atomic_write, add_card, add_doc, archive_card, normalize_cards, patch_file, set_field,
)
from sv_modes import (  # noqa: E402
    build_spawn_cmd, color_adapter, job_state_path, want_color,
)
from sv_identity import (  # noqa: E402
    DEFAULT_HUB, HUB_KEY_SEP, _arg_hub, _registry, cards_data, cards_path, hub_cards_paths, hub_pinned_all,
    hub_unpin_cards, repo_base,
)
from sv_order import (  # noqa: E402
    ROLE_ORDER, apply_state_order, cmd_order, cmd_order_insert, job_order_path, job_positions, pin_edit, pin_edit_revert,
    pin_ledger_path, plan_pin_order, plan_pins, plan_role_unpins, plan_unpins, pin_roles, read_pin_ledger, read_pins,
    write_pins_add, write_pins_remove,
)
from sv_notify_state import (  # noqa: E402
    castle_dir, find_card_by_acs, repos_dir, split_target,
)
from sv_notify_run import (  # noqa: E402
    EXIT_CODES, own_new_jobs,
)
