"""離線領取帳本與背景派工。"""

import datetime as dt
import fcntl
import json
import os
import pwd
import re
import stat
import subprocess
import sys
import time
import uuid
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path

import offline_dispatch_eligibility as eligibility
import offline_dispatch_io as io
import offline_dispatch_worktree as worktrees
from offline_dispatch_io import PP, entity, instance, json_doc, number, objects, pace, tio, valid_slug

TERMINAL = {"completed", "failed", "interrupted", "cancelled"}
RUN_STATES = {"started", "failed", "completed", "cancelled"}
ACCOUNT_OVERRIDES = {"OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL", "CODEX_BASE_URL"}
LAUNCH_TIMEOUT = 180
DELEGATE_TIMEOUT = 900
# agy-delegate 的外層 timeout 比工作時限多 120 秒，另給 30 秒終止寬限。
RUN_HORIZON = LAUNCH_TIMEOUT + DELEGATE_TIMEOUT + 120 + 30


def boot_id():
    return Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()


def claim_home():
    return Path(pwd.getpwuid(os.geteuid()).pw_dir) / ".ai-core"


def check_manual_claim(path, iid):
    """呼叫端持有 TASKLIST 鎖。派工也持此鎖至登記完成，只讀原子快照，禁止反向取派工鎖。"""
    path = Path(path).resolve()
    root = path.parents[2]
    dispatch = Dispatch(root, claim_home(), root.parent, None, 0)
    runs = dispatch.ledger()["items"].get(f"{path}#{iid}", [])
    if runs and runs[-1]["state"] == "started":
        raise ValueError("離線派工已認領此項，等待外派結果")


def regular_file(path):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("外派收據或工作狀態不是一般檔案")
    return path


def read_final(job):
    try:
        raw = regular_file(job / "final").read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    match = re.fullmatch(r"rc=(-?\d+) status=(\w+)\n?", raw)
    if not match or match[2] not in TERMINAL or (int(match[1]) == 0) != (match[2] == "completed"):
        raise ValueError("外派 final 格式不明")
    return int(match[1]), match[2]


class Dispatch:
    def __init__(self, root, home, repo, worktrees, idle_minutes, repo_name=None):
        self.root, self.home, self.repo = root, home, repo
        self.repo_name = repo_name or repo.name
        self.worktrees, self.idle_seconds = worktrees, idle_minutes * 60
        book = instance(claim_home(), "offline-dispatch")
        self.book = book.parent.resolve() / book.name
        self.pause = instance(home, "quota-mode")
        self.repos = os.environ.get("AI_CORE_REPOS_DIR")

    def roots(self):
        roots = [self.root, self.home]
        if self.repos:
            roots.extend(p / ".ai-core" for p in Path(self.repos).expanduser().iterdir()
                         if p.is_dir() and (p / ".ai-core").exists())
        return list(dict.fromkeys(p.resolve() for p in roots))

    @contextmanager
    def locked(self, timeout=30):
        # 固定在帳本旁，手動與 timer 即使使用不同 TMPDIR 也會鎖到同一個 inode。
        self.book.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(self.book.with_suffix(".lock"), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o022:
                raise ValueError("離線領取鎖擁有者或權限不明")
            deadline = time.monotonic() + timeout
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("離線領取鎖逾時")
                    time.sleep(0.05)
            yield
        finally:
            os.close(fd)

    def ledger(self):
        if self.book.is_symlink():
            raise ValueError("離線帳本不可為連結")
        for root in (self.home, self.root):
            legacy = instance(root, "offline-dispatch")
            if legacy.resolve() != self.book and (legacy.exists() or legacy.is_symlink()):
                raise ValueError("找到另一份離線領取帳本，無法排除重派")
        try:
            info = regular_file(self.book).stat()
            if info.st_uid != os.geteuid() or info.st_mode & 0o022:
                raise ValueError("離線領取帳本擁有者或權限不明")
            doc = json_doc(self.book)
        except FileNotFoundError:
            return {"version": 1, "items": {}}
        if doc.get("version") != 1 or not isinstance(doc.get("items"), dict):
            raise ValueError("離線帳本格式不明")
        if not isinstance(doc.get("codex_accounts", {}), dict):
            raise ValueError("離線專用帳號登記格式不明")
        active = set()
        for key, runs in doc["items"].items():
            if not isinstance(runs, list) or not 1 <= len(runs) <= 2:
                raise ValueError("離線帳本嘗試次數不明")
            for run in runs:
                if (not isinstance(run, dict) or run.get("state") not in RUN_STATES
                        or not isinstance(run.get("boot"), str) or not isinstance(run.get("worktree"), str)
                        or not Path(run["worktree"]).is_absolute() or not isinstance(key, str)):
                    raise ValueError("離線帳本狀態不明")
                if "delivery" in run and (not valid_slug(run.get("card"))
                                          or not isinstance(run["delivery"], str)
                                          or not re.fullmatch(r"[a-f0-9]{64}", run["delivery"])):
                    raise ValueError("指定投遞的領取紀錄不明")
                if "reservation" in run:
                    self.validate_reservation(run)
                if "acceptance_argv" in run and not eligibility.valid_acceptance(run["acceptance_argv"]):
                    raise ValueError("離線帳本驗收指令不明")
            if len(runs) == 2 and runs[0]["state"] != "failed":
                raise ValueError("離線帳本重試狀態不明")
            if runs[-1]["state"] == "started":
                account_home = runs[-1].get("reservation", {}).get("account_home")
                if account_home in active:
                    raise ValueError("同一 Codex 帳號有多筆進行中")
                active.add(account_home)
        return doc

    @staticmethod
    def validate_reservation(run):
        hold = run["reservation"]
        windows = hold["windows"]
        if (not valid_slug(hold["account"]) or not Path(hold["account_home"]).is_absolute()
                or not Path(hold["jobs_root"]).is_absolute() or not number(hold["sampled_at"])
                or not eligibility.valid_budget({name: window["pp"] for name, window in windows.items()})
                or any(not number(window["resets_at"], hold["sampled_at"],
                                  hold["sampled_at"] + eligibility.WINDOWS[name][2] + 60)
                       or window["resets_at"] <= hold["sampled_at"] for name, window in windows.items())):
            raise ValueError("離線帳本的 Codex 預留資料不明")

    def exclusive_account(self, doc, account, command, now):
        """操作者須以期限保證此遠端帳號只供離線派工，包含其他主機或登入目錄。"""
        account_home = str(Path(command[1]["CODEX_HOME"]).resolve(strict=True))
        jobs_root = io.sibling("agy-delegate", "agy_delegate").jobs_root().resolve(strict=True)
        entry = doc.get("codex_accounts", {}).get(account_home)
        if (not valid_slug(account) or not isinstance(entry, dict) or entry.get("account") != account
                or entry.get("jobs_root") != str(jobs_root) or not number(entry.get("exclusive_until"))
                or entry["exclusive_until"] <= now + RUN_HORIZON or not jobs_root.is_dir() or not Path(account_home).is_dir()
                or ("weekly_only_plan" in entry and not valid_slug(entry["weekly_only_plan"]))):
            raise ValueError("無法確認 Codex 帳號專供離線派工或帳號／工作目錄不符")
        return account_home, jobs_root, entry

    @staticmethod
    def reservations(doc, account, account_home):
        reserved = []
        for runs in doc["items"].values():
            run = runs[-1]
            if run["state"] != "started":
                continue
            hold = run.get("reservation")
            if hold is None:
                raise ValueError("有未結束的舊領取紀錄，無法確認 Codex 帳號與預留")
            if hold["account"] == account or hold["account_home"] == account_home:
                if hold["account"] != account or hold["account_home"] != account_home:
                    raise ValueError("在途 Codex 帳號或登入目錄不符")
                reserved.append(hold["windows"])
        return reserved

    def check_external_jobs(self, jobs, account):
        delegate = io.sibling("agy-delegate", "agy_delegate")
        for job in jobs.iterdir():
            if job.is_symlink():
                raise ValueError("外派工作目錄包含不明連結")
            if not job.is_dir():
                continue
            meta = json_doc(regular_file(job / "meta.json"))
            if meta["driver"] == "agy":
                continue
            if meta["driver"] != "codex" or not isinstance(meta["account"], str) or not meta["account"]:
                raise ValueError("外派 Codex 工作帳號不明")
            if meta["account"] == account and (read_final(job) is None or delegate.job_pids(job, meta)):
                raise ValueError("有無法排除的 Codex 在途工作")

    def save(self, doc):
        tio.write_atomic(self.book, doc)
        fd = os.open(self.book.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def refresh(self, doc, *, apply=False):
        from offline_dispatch_refresh import refresh

        return refresh(self, doc, apply=apply)

    def plan(self, doc, now, *, apply=False, ledger_issue=None, target=None):
        return eligibility.plan(self, doc, now, apply=apply, ledger_issue=ledger_issue, target=target)

    def account(self):
        delegate = io.sibling("agy-delegate", "agy_delegate")
        provider = delegate.C.load_provider("codex")
        # 新 worktree 在使用者狀態目錄，不繼承原專案的帳號路由。
        account = delegate.C.pick_account(provider, self.repo)
        executable = delegate.agy_bin(provider)
        if not account or not executable or not os.access(executable, os.X_OK):
            raise ValueError("外派 Codex 帳號或執行檔不明")
        if not valid_slug(account) or account == delegate.C.SELF:
            raise ValueError("離線派工須有具名 Codex 外派帳號")
        # 限定帳號的方案或模型帳本：實際花額度的外家帳號也須同名，查用量前就拒派
        scope = eligibility.owner_account(self.home)
        if scope and not delegate.C.scoped_route(provider, self.repo, scope):
            raise ValueError("外派 Codex 帳號與限定帳號不符")
        env = delegate.cli_env(provider, account, prepare=False)
        if ACCOUNT_OVERRIDES & env.keys():
            raise ValueError("Codex 環境可覆寫外派帳號或服務端")
        if Path(env["CODEX_HOME"]).resolve() != delegate.C.account_home(provider, account).resolve():
            raise ValueError("Codex 登入目錄與外派帳號不符")
        return account, (executable, env)

    def live_quota(self, doc):
        account, command = self.account()
        started = time.time()
        account_home, jobs, entry = self.exclusive_account(doc, account, command, started)
        reserved = self.reservations(doc, account, account_home)
        self.check_external_jobs(jobs, account)
        plan, mult = eligibility.codex_plan(self.home)
        got = {**pace.ask_codex(command=command), "ts": started}
        now = time.time()
        if (got.get("account", account) != account
                or self.exclusive_account(doc, account, command, now)[:2] != (account_home, jobs)):
            raise ValueError("額度查詢時 Codex 登入或工作目錄改變")
        binding = {"account_home": account_home, "jobs_root": str(jobs), "weekly_only_plan": entry.get("weekly_only_plan"),
                   "exclusive_until": entry["exclusive_until"]}
        self.check_quota_horizon(got, binding, now)
        return account, (plan, mult, got), binding, reserved

    @staticmethod
    def check_quota_horizon(got, binding, now):
        windows = eligibility.quota_windows(got, now, binding["weekly_only_plan"])
        if min(binding["exclusive_until"], *(got[reset] for _, reset, _ in windows.values())) <= now + RUN_HORIZON:
            raise ValueError("Codex 專用期限或額度窗口不足以涵蓋派工時限")

    def recheck(self, task, card, item, quota, *, doc=None, account=None, binding=None):
        if doc is not None:
            current_account, current, current_binding, reserved = self.live_quota(doc)
            if (account != current_account or binding != current_binding or current[2].get("plan") != quota[2].get("plan")
                    or any(current[2].get(reset) != quota[2].get(reset) for _, reset, _ in eligibility.WINDOWS.values())
                    or any(number(quota[2].get(used)) and number(current[2].get(used))
                           and current[2][used] < quota[2][used] for used, _, _ in eligibility.WINDOWS.values())):
                raise ValueError("派工前 Codex 帳號、方案、用量或重置時間已改變")
        else:
            current, reserved = quota, []
        # checkout 可能耗時。派出前再查最近真人輸入、卡狀態及原項目。
        alerts = []
        cards, owners = eligibility.card_index(self.root)
        now = time.time()
        eligibility.activity(self, cards, now, alerts)
        mode, stopped = eligibility.quota_mode(self.pause, now)
        if account and "only_account" in mode and (mode["only_account"] != account or not pace.mode_applies(mode)):
            raise ValueError("停卡帳本限定的帳號與派工不符")
        routes = eligibility.card_routes(self.roots())
        path = entity(self.root, "tasks", task, "TASKLIST.json")
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError("TASKLIST 路徑不可為連結")
        lookup = defaultdict(list)
        for row in objects(tio.load(path)[0], "items"):
            lookup[str(row.get("id"))].append(row)
        card_why, title = eligibility.card_check(self, cards, card if owners.get(task) == [card] else "", stopped, routes)
        if (alerts or card_why or lookup[str(item["id"])] != [item]
                or eligibility.item_reasons(item, lookup, dt.datetime.fromtimestamp(now, tio.TZ).date())
                or eligibility.scope_reason(item, card, f"{task} {title}")):
            raise ValueError("派工前卡片、項目、依賴或真人活動已改變")
        reasons = eligibility.source_reasons(item, lookup, eligibility.card_evidence(cards[card][0]))
        if reasons:
            raise ValueError("派工前資格不符｜" + "、".join(reasons))
        plan, mult, got = current
        proof = binding["weekly_only_plan"] if binding else None
        now = time.time()
        if now - quota[2]["ts"] >= pace.TTL:
            raise ValueError("派工前初次 Codex 額度查詢已過期")
        reason = eligibility.quota_reason(plan, mult, got, mode, now, budget=item["quota_budget_pp"],
                                          reserved=reserved, weekly_only_plan=proof)
        if reason:
            raise ValueError(f"派工前額度不足或不明｜{reason}")
        if binding:
            self.check_quota_horizon(got, binding, now)
        if reserved:
            raise ValueError("同一 Codex 帳號已有一件離線工作尚未結束")
        return got

    def launch(self, doc, pick, *, delivery=None, notice_target=None):
        key, task, _, item, *_ = pick
        path = entity(self.root, "tasks", task, "TASKLIST.json")
        with tio.locked(path):
            if key != f"{path.resolve()}#{item['id']}" or eligibility.claim_reason(doc["items"].get(key, [])):
                raise ValueError("領取鍵或重試狀態已改變")
            self.launch_locked(doc, pick, delivery=delivery, notice_target=notice_target)

    def launch_locked(self, doc, pick, *, delivery=None, notice_target=None):
        key, task, card, item, revision, account, quota = pick
        quota, binding = quota
        self.worktrees.mkdir(mode=0o700, parents=True, exist_ok=True)
        worktree = self.worktrees / uuid.uuid4().hex
        delegate = io.sibling("agy-delegate", "agy_delegate")
        if not delegate.C.bwrap_available():
            raise ValueError("外派 Codex 的 bwrap 沙盒不可用")
        argv, env = self.delegate_command(delegate, task, account, worktree)
        worktrees.add(self.repo, worktree, revision, card)
        receipt_path = worktree.with_suffix(".receipt.json")
        receipt_created = claimed = launch_attempted = False
        try:
            worktrees.keep(self.repo, worktree, card, self.root)
            git_link = worktrees.git_link(worktree)
            worktrees.check_checkout(worktree, revision, item["offline_paths"])
            worktrees.check_acceptance_sandbox(worktree)
            got = self.recheck(task, card, item, quota, doc=doc, account=account, binding=binding)
            prompt = self.prompt(card, item)
            with receipt_path.open("xb") as receipt:
                receipt_created = True
                run = {"state": "started", "boot": boot_id(), "worktree": str(worktree),
                       "offline_paths": list(item["offline_paths"]), "revision": revision, "git_link": git_link,
                       "acceptance_argv": list(item["acceptance_argv"]),
                       "reservation": {"account": account, "account_home": binding["account_home"], "jobs_root": binding["jobs_root"],
                                       "sampled_at": got["ts"],
                                       "windows": {name: {"pp": pp, "resets_at": got[eligibility.WINDOWS[name][1]]}
                                                   for name, pp in item["quota_budget_pp"].items()}}}
                if delivery is not None:
                    run.update(delivery=delivery, card=card, root=str(self.root.resolve()))
                    if notice_target is not None:
                        run["notice_target"] = notice_target
                doc["items"].setdefault(key, []).append(run)
                claimed = True
                self.save(doc)
                print(f"已登記領取 {card}#{item['id']}，worktree {worktree}", flush=True)
                launch_attempted = True
                try:
                    process = subprocess.Popen([*argv, "--", prompt], cwd=self.repo, env=env, stdout=receipt,
                                               stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except OSError:
                    launch_attempted = False  # exec 已知沒有啟動。
                    raise
                wait_for_launcher(process)
                os.fsync(receipt.fileno())
        except BaseException as exc:
            if not launch_attempted:
                try:
                    self.cleanup_unlaunched(doc, key, worktree, claimed, receipt_path if receipt_created else None)
                except Exception as cleanup_error:
                    raise ValueError(f"派工未啟動，清理未完成（{worktree}，{type(cleanup_error).__name__}）") from exc
            raise
        self.refresh(doc, apply=True)
        self.save(doc)
        if run["state"] == "failed":
            print(f"外派已失敗（第 {len(doc['items'][key])} 次嘗試）")
        elif run["state"] == "started" and "job" not in run:
            print("外派收據尚未確認，保留領取與預算")

    def cleanup_unlaunched(self, doc, key, worktree, claimed, receipt_path):
        try:
            worktrees.remove_unlaunched(self.repo, worktree, self.root)
        finally:
            if receipt_path is not None:
                receipt_path.unlink(missing_ok=True)
            if claimed:
                doc["items"][key].pop()
                if not doc["items"][key]:
                    del doc["items"][key]
                self.save(doc)

    @staticmethod
    def prompt(card, item):
        return (
            f"離線派工 {card}#{item['id']}。只修改 offline_paths 內的檔案。"
            "只留下 worktree 裡的檔案變更和驗證結果，交開發端驗收。"
            "禁止 commit、push、合併、寫 AI Core、接觸機敏檔和更改本次範圍。\n"
            + json.dumps({k: item[k] for k in ("title", "description", "plain", "content", "note", "offline_paths") if k in item},
                         ensure_ascii=False)
        )

    def delegate_command(self, delegate, task, account, worktree):
        argv = [sys.executable, str(Path(delegate.__file__)), "--provider", "codex", "--mode", "edit",
                "--bg", "--task", task, "--cwd", str(worktree), "--timeout", str(DELEGATE_TIMEOUT)]
        if account != delegate.C.SELF:
            argv += ["--account", account]
        env = {k: v for k, v in os.environ.items() if k != "AGY_DELEGATE_CANARY" and not k.startswith("GIT_")}
        env["AI_CORE_ROOT"] = str(self.root)
        return argv, env

    def mark(self, card, iid, off, paths):
        cards, owners = eligibility.card_index(self.root)
        if card not in cards:
            raise ValueError("找不到指定的 ACS 卡")
        task = PP.fm_scalar(cards[card][2], "task")
        if owners.get(task) != [card]:
            raise ValueError("卡與 TASKLIST 的對應不唯一")
        path = entity(self.root, "tasks", task, "TASKLIST.json")
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError("TASKLIST 路徑不可為連結")

        def change(doc):
            items = objects(doc, "items")
            if sum(str(row.get("id")) == iid for row in items) != 1:
                raise ValueError("item id 缺漏或重複")
            pairs = {"offline_ok": not off}
            if paths:
                pairs["offline_paths"] = paths
            tio.op_set(doc, iid, pairs)

        tio.update(path, change)
        print(f"{card}#{iid} offline_ok={str(not off).lower()}")


def wait_for_launcher(process):
    try:
        process.wait(timeout=LAUNCH_TIMEOUT)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
        raise
