"""保留待驗收的離線 worktree，並記錄 Git 看到的範圍差異。"""

import os
import re
import shutil
import stat
import subprocess
import sys
import time
import uuid
from pathlib import Path

import offline_dispatch_io as io

ACCEPTANCE_TIMEOUT = 120
ACCEPTANCE_MEMORY_MAX = 1024 * 1024 * 1024
ACCEPTANCE_ENV = {"PATH": "/usr/bin:/bin", "HOME": "/tmp", "TMPDIR": "/tmp", "PYTHONDONTWRITEBYTECODE": "1"}
GIT_SHA_RE = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?\Z")
SAFE_MODES = frozenset({"100644", "100755", "120000"})
MEMORY_PROBE = (
    "from pathlib import Path\n"
    "lines = Path('/proc/self/cgroup').read_text(encoding='ascii').splitlines()\n"
    "cg = [l.split(':', 2)[2] for l in lines if l.startswith('0::')]\n"
    "d = Path('/sys/fs/cgroup') / cg[0].lstrip('/')\n"
    "swap = d / 'memory.swap.max'\n"
    "print((d / 'memory.max').read_text(encoding='ascii').strip(), "
    "swap.read_text(encoding='ascii').strip() if swap.exists() else 'none')\n"
)


def check_tree_no_submodules(repo, revision):
    """以不會進入 submodule 的 ls-tree -r 檢查 revision 是否含 mode 160000。"""
    try:
        raw = io.git(repo, "--no-optional-locks", "ls-tree", "-r", "-z", revision)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("無法確認 Git revision 是否含 submodule（ls-tree 失敗）") from exc
    if not raw:
        return
    if not raw.endswith("\0"):
        raise ValueError("無法確認 Git revision 是否含 submodule（ls-tree 格式不明）")
    for row in raw[:-1].split("\0"):
        header, sep, path = row.partition("\t")
        parts = header.split(" ")
        if not sep or not path or len(parts) != 3 or not GIT_SHA_RE.fullmatch(parts[2]):
            raise ValueError("無法確認 Git revision 是否含 submodule（ls-tree 欄位不明）")
        mode, obj_type, _ = parts
        if mode == "160000" or obj_type == "commit":
            raise ValueError(f"Git revision 含 submodule（mode 160000：{path}）")
        if mode not in SAFE_MODES or obj_type != "blob":
            raise ValueError(f"無法確認 Git revision 項目類型（{mode} {obj_type}）")


def check_index_no_submodules(repo):
    """以不會進入 submodule 的 ls-files -s 檢查工作樹 index 是否含 mode 160000。"""
    try:
        raw = io.git(repo, "--no-optional-locks", "ls-files", "-s", "-z")
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("無法確認工作樹 index 是否含 submodule（ls-files 失敗）") from exc
    if not raw:
        return
    if not raw.endswith("\0"):
        raise ValueError("無法確認工作樹 index 是否含 submodule（ls-files 格式不明）")
    for row in raw[:-1].split("\0"):
        header, sep, path = row.partition("\t")
        parts = header.split(" ")
        if (not sep or not path or len(parts) != 3
                or not GIT_SHA_RE.fullmatch(parts[1]) or parts[2] not in {"0", "1", "2", "3"}):
            raise ValueError("無法確認工作樹 index 是否含 submodule（ls-files 欄位不明）")
        mode = parts[0]
        if mode == "160000":
            raise ValueError(f"工作樹 index 含 submodule（mode 160000：{path}）")
        if mode not in SAFE_MODES:
            raise ValueError(f"無法確認工作樹 index 項目類型（{mode}）")


def check_no_submodules(repo, revision=None, *, check_head=False):
    check_index_no_submodules(repo)
    targets = [revision] if revision else []
    if (check_head or not targets) and "HEAD" not in targets:
        targets.append("HEAD")
    for rev in targets:
        check_tree_no_submodules(repo, rev)


def add(repo, worktree, revision, card):
    check_no_submodules(repo, revision)
    # Git 在建立時一併上鎖，回收器不會看到尚未受保護的 worktree。
    io.git(repo, "worktree", "add", "--detach", "--lock", "--reason", f"acs:{card}", str(worktree), revision)


def keep(repo, worktree, card, root):
    ledger = io.sibling("worktree-ledger", "worktree_ledger")
    try:
        ledger.keep(repo, str(worktree), card, purpose="離線派工，待開發端驗收", root=root, source="auto")
        entry = ledger.load(repo, root).get(ledger.wt_key(worktree), {})
    except ledger.C.LedgerError as exc:
        raise ValueError("離線 worktree 帳本登記失敗") from exc
    locked = any(wt["path"] == str(worktree) and wt["locked"] == f"acs:{card}" for wt in ledger.worktrees(repo))
    if entry.get("status") != "keep" or entry.get("owner_acs") != card or entry.get("worktree") != str(worktree) or not locked:
        raise ValueError("無法確認離線 worktree 的帳本保留與原生鎖")


def remove_unlaunched(repo, worktree, root):
    # 只用於本次建立且尚未啟動 Codex 的獨立目錄。兩個 --force 允許移除上鎖的 worktree。
    io.git(repo, "worktree", "remove", "--force", "--force", str(worktree))
    ledger = io.sibling("worktree-ledger", "worktree_ledger")
    ledger.archive(repo, [ledger.wt_key(worktree)], root=root, why="離線派工未啟動")


def changed_paths(worktree, revision=None):
    # 在主機執行 git status 前先以不進入 submodule 的指令排除 160000 項目。
    check_no_submodules(worktree, revision, check_head=True)
    # v1 -z 不加引號，改名／複製的來源會在下一個 NUL 欄位。
    raw = io.git(worktree, "--no-optional-locks", "status", "--porcelain=v1", "-z",
                 "--untracked-files=all", "--ignored=matching", "--ignore-submodules=none")
    if not raw:
        return set()
    if not raw.endswith("\0"):
        raise ValueError("Git status 格式不明")
    fields = iter(raw[:-1].split("\0"))
    paths = set()
    for entry in fields:
        if len(entry) < 4 or entry[2] != " ":
            raise ValueError("Git status 格式不明")
        paths.add(entry[3:])
        if "R" in entry[:2] or "C" in entry[:2]:
            source = next(fields, "")
            if not source:
                raise ValueError("Git status 缺改名或複製來源")
            paths.add(source)
    return paths


def record_scope(run):
    if "offline_paths" not in run and "acceptance_argv" not in run:
        return  # 舊紀錄沒有派工時的範圍快照。
    try:
        worktree = Path(run["worktree"])
        if "git_link" in run and git_link(worktree) != run["git_link"]:
            raise ValueError("worktree 的 Git 管理目錄指標已改變")
        if "offline_paths" in run:
            run["out_of_scope"] = sorted(changed_paths(worktree, revision=run.get("revision")) - set(run["offline_paths"]))
            if run.get("revision"):
                check_checkout(worktree, run["revision"], run["offline_paths"])
        else:
            check_no_submodules(worktree, run.get("revision"), check_head=True)
    except ValueError as exc:
        run["scope_check"] = str(exc) or "worktree 的 Git HEAD、路徑或變更無法確認"
    except (OSError, subprocess.SubprocessError):
        run["scope_check"] = "worktree 的 Git HEAD、路徑或變更無法確認"


def git_link(worktree):
    path = worktree / ".git"
    info = path.lstat()
    if worktree.resolve(strict=True) != worktree or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 4096:
        raise ValueError("worktree 的 Git 管理目錄指標不是一般檔案")
    pointer = path.read_text(encoding="utf-8")
    if not pointer.startswith("gitdir: /") or pointer.count("\n") != 1 or not pointer.endswith("\n"):
        raise ValueError("worktree 的 Git 管理目錄指標格式不明")
    return pointer


def check_checkout(worktree, revision, paths):
    if worktree.resolve(strict=True) != worktree or io.git(worktree, "rev-parse", "--verify", "HEAD^{commit}") != revision:
        raise ValueError("離線 worktree 或固定 Git HEAD 不符")
    check_no_submodules(worktree, revision)
    for path in paths:
        target = worktree / path
        if target.resolve(strict=True) != target:
            raise ValueError("離線 worktree 核可路徑包含連結")
        info = target.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("離線 worktree 核可路徑不是獨立的一般檔案")


def acceptance_masks(worktree, job, meta):
    if meta.get("guard") != "L2-bwrap" or meta.get("sandbox_masks_skipped"):
        raise ValueError("無法確認驗收沙盒的完整遮罩")
    settings_path = job / "settings.json"
    if not stat.S_ISREG(settings_path.lstat().st_mode):
        raise ValueError("外派沙盒設定不是一般檔案")
    settings = io.json_doc(settings_path)
    deny = settings["permissions"]["deny"]
    extra = meta.get("sandbox_masks", [])
    if not isinstance(deny, list) or not isinstance(extra, list) or any(not isinstance(rule, str) for rule in deny):
        raise ValueError("外派沙盒遮罩格式不明")
    paths = [Path(rule[5:-1]) for rule in deny if rule.startswith("file(") and rule.endswith(")")]
    paths.extend(Path(path) for path in extra)
    if any(not path.is_absolute() for path in paths):
        raise ValueError("外派沙盒遮罩含相對路徑")
    masked_dirs = []
    for path in sorted({p.resolve() for p in paths}, key=lambda p: (len(p.parts), p)):
        if not path.is_relative_to(worktree) or any(path.is_relative_to(d) for d in masked_dirs):
            continue
        target = str(Path("/work") / path.relative_to(worktree))
        if path.is_dir():
            if path == worktree:
                raise ValueError("驗收 worktree 整體遭遮罩")
            yield "--tmpfs", target
            masked_dirs.append(path)
        elif path.is_file():
            yield "--ro-bind", "/dev/null", target


def sandbox_env():
    env = dict(ACCEPTANCE_ENV)
    for key in ("XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS"):
        if os.environ.get(key):
            env[key] = os.environ[key]
    return env


def memory_limit_tools(limit):
    if type(limit) is not int or limit <= 0:
        raise ValueError("驗收記憶體上限設定無效")
    systemd_run = shutil.which("systemd-run")
    systemctl = shutil.which("systemctl")
    if not systemd_run or not systemctl:
        raise ValueError("主機沒有可用的驗收記憶體上限機制（找不到 systemd-run 或 systemctl）")
    return systemd_run, systemctl


def verify_memory_limit(limit=None):
    limit = ACCEPTANCE_MEMORY_MAX if limit is None else limit
    systemd_run, _ = memory_limit_tools(limit)
    unit = f"fos-acc-probe-{uuid.uuid4().hex[:12]}"
    argv = [systemd_run, "--user", "--scope", "--quiet", "--unit", unit,
            "-p", f"MemoryMax={limit}", "-p", "MemorySwapMax=0", "-p", "OOMPolicy=kill",
            sys.executable, "-c", MEMORY_PROBE]
    try:
        res = subprocess.run(argv, shell=False, env=sandbox_env(), stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("主機沒有可用的驗收記憶體上限機制（systemd-run 檢查失敗）") from exc
    parts = (res.stdout or "").strip().split()
    if res.returncode != 0 or len(parts) != 2 or parts[0] != str(limit) or parts[1] not in ("0", "none"):
        raise ValueError("主機沒有可用的驗收記憶體上限機制（cgroup v2 memory.max 未生效）")


def acceptance_sandbox(worktree, *, unit=None, memory_max=None):
    limit = ACCEPTANCE_MEMORY_MAX if memory_max is None else memory_max
    systemd_run, _ = memory_limit_tools(limit)
    executable = shutil.which("bwrap")
    if not executable:
        raise ValueError("找不到驗收所需的 bwrap")
    unit = unit or f"fos-acc-{uuid.uuid4().hex[:12]}"
    sandbox = [systemd_run, "--user", "--scope", "--quiet", "--unit", unit,
               "-p", f"MemoryMax={limit}", "-p", "MemorySwapMax=0", "-p", "OOMPolicy=kill",
               executable, "--unshare-all", "--die-with-parent", "--new-session", "--cap-drop", "ALL",
               "--clearenv"]
    for key, value in ACCEPTANCE_ENV.items():
        sandbox.extend(("--setenv", key, value))
    sandbox.extend(("--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
                    "--ro-bind", str(worktree), "/work", "--ro-bind", "/dev/null", "/work/.git", "--chdir", "/work"))
    for path in ("/usr", "/bin", "/lib", "/lib64"):
        if Path(path).is_dir():
            sandbox.extend(("--ro-bind", path, path))
    return sandbox


def scope_oom_killed(unit):
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return None
    scope = f"{unit}.scope"
    deadline = time.monotonic() + 2.0
    info = {}
    while True:
        try:
            res = subprocess.run([systemctl, "--user", "show", scope, "-p", "Result,ActiveState"],
                                 shell=False, env=sandbox_env(), stdin=subprocess.DEVNULL,
                                 capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            return None
        if res.returncode != 0:
            return None
        info = dict(line.split("=", 1) for line in res.stdout.splitlines() if "=" in line)
        if info.get("ActiveState") in {"inactive", "failed"}:
            break
        if time.monotonic() >= deadline:
            break
        time.sleep(0.02)
    if info.get("ActiveState") == "failed":
        try:
            subprocess.run([systemctl, "--user", "reset-failed", scope], shell=False, env=sandbox_env(),
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass
    return info.get("Result") == "oom-kill"


def stop_scope(unit):
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return
    scope = f"{unit}.scope"
    for action in ("stop", "reset-failed"):
        try:
            subprocess.run([systemctl, "--user", action, scope], shell=False, env=sandbox_env(),
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass


def run_sandbox(sandbox, argv, timeout):
    return subprocess.run([*sandbox, "--", *argv], shell=False, env=sandbox_env(), stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout).returncode


def check_acceptance_sandbox(worktree):
    verify_memory_limit()
    unit = f"fos-acc-chk-{uuid.uuid4().hex[:12]}"
    if run_sandbox(acceptance_sandbox(worktree, unit=unit), ["/usr/bin/true"], 10):
        raise ValueError("驗收的無網路 worktree 沙盒無法啟動")


def run_acceptance(worktree, job, meta, argv):
    unit = f"fos-acc-{uuid.uuid4().hex[:12]}"
    limit = ACCEPTANCE_MEMORY_MAX
    try:
        verify_memory_limit(limit)
        sandbox = acceptance_sandbox(worktree, unit=unit, memory_max=limit)
        for mask in acceptance_masks(worktree, job, meta):
            sandbox.extend(mask)
        rc = run_sandbox(sandbox, argv, ACCEPTANCE_TIMEOUT)
    except subprocess.TimeoutExpired:
        stop_scope(unit)
        return {"status": "timeout", "rc": None}
    except io.DATA_ERROR as exc:
        reason = str(exc) if type(exc) is ValueError and str(exc) else "驗收沙盒或記憶體上限機制不可用"
        return {"status": "unavailable", "rc": None, "reason": reason}
    if rc == 0:
        return {"status": "passed", "rc": 0}
    oom = scope_oom_killed(unit)
    if oom is True:
        limit_mib = max(1, limit // (1024 * 1024))
        return {"status": "failed", "rc": rc, "reason": f"驗收指令超過記憶體上限（{limit_mib} MiB，oom-kill）"}
    if oom is None:
        return {"status": "failed", "rc": rc, "reason": "無法確認驗收是否超過記憶體上限"}
    return {"status": "failed", "rc": rc}
