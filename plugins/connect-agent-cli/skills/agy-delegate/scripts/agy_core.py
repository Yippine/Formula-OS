#!/usr/bin/env python3
"""agy-delegate 純函式層（無副作用、可單元測試）。SSOT＝references/agy-delegate.formula.md。

  provider 解析：load_provider／build_argv／account_env／resolve_model（Codex 專屬部分在 codex_driver.py）
  忽略規則比對：secret_ignore.py（Rules）
  防護 L1／L2：scan_sensitive／build_settings／bwrap_available／bwrap_wrap／repo_denied
  job 檔：atomic_write／write_final／new_job_id／make_job_dir
  結果正規化：parse_usage／usage_gate／normalize_result／classify_error／exit_code
借鑒（只借設計，程式自寫）：job 結束四態＋resumable＋統一 result.json＋錯誤碼分類＋結束碼 0/1/2 學 t3code（MIT）；
argv 陣列呼叫、`</dev/null`、OAuth 行判 auth_required 學 antigravity-for-claude-code／antigravity-plugin（MIT）。
"""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from dev_scan import Rules as DevRules
from dev_scan import gitignore_secret_globs as dev_secret_globs, scan_sensitive as scan_dev
from secret_ignore import (Rules, ScanCapExceeded, ScanRefused, SYSTEM_DIRS, VaultLinks,
                           gitignore_secret_globs, under as _under)  # noqa: F401

from secret_scan import (CODE_EXT, DIGEST_RE, ENV_GLOBS, GIT_CRED_RE, HOME_SECRETS, HOME_TOOL_DIRS,
                         KEY_GLOBS, MEDIA_DIRS, PRUNE_DIRS, PRUNE_SOFT, SAFE_SUFFIX, SCAN_CAP,
                         SECRET_DIRS, SECRET_NAME_GLOBS, SENSITIVE_GLOBS, SandboxArgLimit, SandboxVisibility, _bind_order, _builtin_vault,
                         _count_walk, _discover_vaults, collapse_sandbox_masks, _mask_indexed_files, _named_sensitive, _queue_home_mounts,
                         _scan_extras, _walk_one, append_sandbox_masks, digest_key, git_config_has_cred, home_secret_paths,
                         home_tool_paths, is_env_name, is_key_name, is_sensitive,
                         is_tool_package_sensitive, sandbox_mask_files, scan_sensitive as _scan_sensitive, vault_scan)  # noqa: F401

HERE = Path(__file__).resolve()
PROVIDER_DIR = HERE.parents[1] / "references" / "providers"
STATUSES = ("completed", "interrupted", "cancelled", "failed")
NEEDS_USER = {"usage_limit", "auth_required", "repo_denied", "usage_gate", "conversation_mismatch", "worktree_required",
              "scan_cap", "scan_refused", "symlink_escape", "no_account", "sandbox_required", "cli_missing"}

# ---------- provider ----------

def load_provider(name="agy", root=PROVIDER_DIR):
    return json.loads((Path(root) / ("%s.json" % name)).read_text(encoding="utf-8"))


def split_effort(prov, model):
    """模型名尾碼就是強度的家（agy）：'gemini-4-neon-high' → ('gemini-4-neon', 'high')；沒尾碼或不適用 → (model, None)。"""
    models = prov.get("models") or {}
    if model and models.get("effort_as_suffix"):
        base, _, tail = model.rpartition("-")
        if base and tail in models.get("efforts", []):
            return base, tail
    return model, None


def resolve_model(prov, model, mode, effort=None):
    """auto → 依 mode 取 provider 預設；其餘須符合 allowed_prefixes。→ (model, err)
    effort 給了：尾碼制（agy）→ 併進模型名；auto 的預設強度讓位，明寫的尾碼與 effort 不同＝報錯
    （agy 1.6.3 自己也拒收，261223 實測）；非尾碼制（codex）→ 只驗值，由 argv 另帶。"""
    models = prov.get("models") or {}
    auto = not model or model == "auto"
    if auto:
        model = (models.get("auto") or {}).get(mode)
    if effort and effort not in (models.get("efforts") or []):
        return None, "effort %s 不在允許清單 %s" % (effort, models.get("efforts"))
    if models.get("effort_as_suffix"):
        base, tail = split_effort(prov, model)
        if effort and tail and tail != effort and not auto:
            return None, "模型 %s 的尾碼已是 %s，與 --effort %s 衝突 → 只留一個" % (model, tail, effort)
        tail = effort or tail
        if any(p.endswith("-") and base.startswith(p) for p in models.get("allowed_prefixes") or []):   # 型號與強度之間多一段（-max、-max-high）
            return None, "模型 %s 的強度尾碼不在允許清單 %s" % (model, models.get("efforts"))
        if not tail and any((base + "-") == p for p in models.get("allowed_prefixes") or []):
            return None, "模型 %s 沒寫強度 → 加 --effort 或用完整名（例 %s-high）" % (model, base)
        limit = (models.get("effort_limits") or {}).get(base)
        if limit and tail and tail not in limit:
            return None, "模型 %s 沒有 %s，只有 %s" % (base, tail, limit)
        model = "%s-%s" % (base, tail) if tail else base
    if auto or any(model.startswith(p) for p in models.get("allowed_prefixes") or []):
        return model, None
    return None, "model %s 不在允許清單 %s" % (model, models.get("allowed_prefixes"))


def build_argv(prov, bin_path, prompt, model=None, mode="plan", settings_path=None, add_dirs=(), conversation=None,
               json_schema=None):
    """argv 陣列（不拼 shell 字串）。"""
    argv = [bin_path] + [a.replace("{prompt}", prompt) if a == "{prompt}" else a for a in prov["print_args"]]
    if model:
        argv += [prov["model_flag"], model]
    if mode:
        argv += [prov["mode_flag"], prov["modes"][mode]]
    if settings_path:
        argv += [prov["settings_flag"], str(settings_path)]
    for d in add_dirs:
        argv += [prov["add_dir_flag"], str(d)]
    if conversation:
        argv += [prov["conversation_flag"], conversation]
    if json_schema:
        argv += [prov.get("json_schema_flag", "--json-schema"), str(json_schema)]
    return argv


_ROUTE_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def parse_route_line(ln):
    """一行路由表 → (前綴, 帳號) 或 None；帳號＝最後一欄（前綴可含空白、可加引號、可為中文），
    # 開頭整行註解、「 #」之後為行尾註解。語意同 account-route-setup/scripts/acct-route。"""
    ln = ln.strip()
    if not ln or ln.startswith("#"):
        return None
    ln = re.sub(r"\s+#.*$", "", ln)
    m = re.match(r"^(.+?)\s+(\S+)$", ln)
    if not m:
        return None
    pre, acct = m.group(1).strip(), m.group(2)
    if len(pre) >= 2 and pre[0] == pre[-1] and pre[0] in "\"'":
        pre = pre[1:-1]
    return pre, acct


def route_account(prov, cwd, files=None):
    """AccountDirLaw：帳號只看目錄，不設預設帳號。讀第一個存在的路由表（`<目錄前綴> <帳號>`，帳號＝最後一欄，
    # 註解、~ 展開），最長（最深）前綴符合 realpath(cwd) 者勝、同長取先出現者；前綴為 / 或家目錄本身＝過寬，略過；
    都不符合 → None（呼叫端必須拒跑）。路由表與 acct-route、~/.local/bin/gh、~/.bashrc cc／agy 共用
    （SSOT＝~/.account-routes；語意 SSOT＝account-route-setup/scripts/acct-route）。"""
    cwd = os.path.realpath(str(cwd)).rstrip("/")
    home = os.path.expanduser("~").rstrip("/")
    home_real = os.path.realpath(home).rstrip("/")
    for f in files or prov.get("account_routes") or ["~/.account-routes"]:
        p = Path(os.path.expanduser(f))
        if not p.is_file():
            continue
        best, best_len = None, -1
        for ln in p.read_text(encoding="utf-8").splitlines():
            parsed = parse_route_line(ln)
            if not parsed:
                continue
            pre, acct = parsed
            raw = os.path.expanduser(pre).rstrip("/")
            real = os.path.realpath(os.path.expanduser(pre)).rstrip("/")
            if not raw or not real or raw == home or real == home_real:
                continue   # 過寬：全機預設帳號
            n = -1
            if (cwd + "/").startswith(real + "/"):
                n = len(real)
            if (cwd + "/").startswith(raw + "/") and len(raw) > n:
                n = len(raw)
            if n > best_len and _ROUTE_NAME_RE.match(acct):
                best, best_len = acct, n
        return best
    return None


SELF = "@self"   # 單人機：直接用本人登入（帳號名只收英數、_、-，不會撞名）


def single_user(prov):
    """單人機（261226）：路由表不存在或沒有任何非註解行，且帳號根目錄底下沒有帳號目錄 → 用本人登入，不必設帳號。
    有路由行（含寫壞的）、有帳號目錄、讀不到或連結斷掉 → 當多人機，照舊依目錄選帳號、查無就拒跑。"""
    try:
        for f in prov.get("account_routes") or ["~/.account-routes"]:
            p = os.path.expanduser(f)
            if os.path.lexists(p) and any(ln.strip() and not ln.lstrip().startswith("#")
                                          for ln in Path(p).read_text(encoding="utf-8").splitlines()):
                return False
        root = accounts_root(prov)
        return not os.path.lexists(root) or not any(c.is_dir() or c.is_symlink() for c in root.iterdir())
    except (OSError, ValueError):
        return False


def pick_account(prov, cwd):
    """依目錄選帳號；查無時單人機 → SELF，多人機 → None（呼叫端必須拒跑）。"""
    return route_account(prov, cwd) or (SELF if single_user(prov) else None)


def scoped_route(prov, cwd, account):
    """共用機的限定派工與用量查詢只接受獨立、同名、已路由的帳號。"""
    if not account or route_account(prov, cwd) != account:
        return False
    if any(os.environ.get(k) not in (None, "", account) for k in ("ACCT", "CODEX_ACCOUNT", "AGY_ACCOUNT")):
        return False
    home = account_home(prov, account)
    if not home.is_dir() or home.is_symlink() or home.parent.is_symlink():
        return False
    if prov.get("login_file"):
        login = home / prov["login_file"]
        return login.is_file() and not login.is_symlink()
    return True


def accounts_root(prov):
    return Path(os.path.expanduser(prov.get("accounts_root", "~/.agy-accounts")))


def self_rw(prov):
    """單人機沙盒可寫範圍：只有該工具自己的資料目錄，不是整個家目錄。"""
    return [os.path.expanduser(p) for p in prov.get("self_rw") or []]


def account_home(prov, account):
    if account == SELF:
        return Path(os.path.expanduser(prov.get("self_home", "~")))
    return accounts_root(prov) / account


# 派出去的工具會繼承父行程環境；帶著 Claude 的對話編號會讓它自認是本窗（261223 實測 agy、Codex 都會繼承）
PARENT_SEAT_VARS = ("CLAUDE_CODE_SESSION_ID", "CLAUDECODE", "CODEX_SESSION_ID", "CODEX_THREAD_ID", "ANTIGRAVITY_CONVERSATION_ID",
                    "ANTIGRAVITY_ROOT_CONVERSATION_ID")


def account_env(prov, account, base=None, prepare=True):
    """沿 ~/.bashrc `_agy_run`：HOME=~/.agy-accounts/N、去 DBUS_SESSION_BUS_ADDRESS、XDG_RUNTIME_DIR=$H/rt；去掉父窗對話編號。
    provider 有 account_env_var（codex）→ 只設該變數指向帳號目錄，HOME 不動。"""
    env = dict(os.environ if base is None else base)
    for k in PARENT_SEAT_VARS:
        env.pop(k, None)
    h = account_home(prov, account)
    if prov.get("account_env_var"):
        env[prov["account_env_var"]] = str(h)
        return env
    if account == SELF:   # 本人登入：HOME、D-Bus 都照本人環境
        return env
    if prepare:
        (h / "rt").mkdir(parents=True, exist_ok=True)
        os.chmod(h, 0o700)
        os.chmod(h / "rt", 0o700)
        real = Path(os.path.expanduser("~"))
        src, dst = real / ".gitconfig", h / ".gitconfig"
        if src.exists() and not (dst.exists() or dst.is_symlink()):
            try:
                dst.symlink_to(src)
            except OSError:
                pass
        # .ssh 不再連進 agy HOME（agy 不得 push；連結＝把私鑰放進可讀範圍）；舊版留下的連結移除
        ssh = h / ".ssh"
        if ssh.is_symlink():
            try:
                ssh.unlink()
            except OSError:
                pass
    env.pop("DBUS_SESSION_BUS_ADDRESS", None)
    env["XDG_RUNTIME_DIR"] = str(h / "rt")
    env["HOME"] = str(h)
    return env

# ---------- 防護 L1 ----------

def scan_sensitive(roots, extra=(), prune=PRUNE_DIRS, cap=SCAN_CAP, globs=(), links=None, hidden=(), ai=None, repos=(),
                   vaults=None, scan=None, claude_parents=None, projects=(), home_extra=(), home_skip=None, home_mounts=(),
                   home_executables=(), *, sandbox=None, path_filter=None):
    return _scan_sensitive(roots, extra, prune, cap, globs, links, hidden, ai, repos, vaults, scan, claude_parents,
                           projects, home_extra, home_skip, home_mounts, home_executables, scan_factory=vault_scan,
                           sandbox=sandbox, path_filter=path_filter)


scan_sensitive.__doc__ = _scan_sensitive.__doc__


def build_settings(deny_files, allow_terminal=False):
    """agy --settings JSON。萬用字元 deny 無效（i13 實測）→ 逐檔 read_file(abs)＋file(abs)；mcp(*) 全禁；
    終端：bwrap 可用 → 開放但禁 git commit/push；否則 command(*) 全禁。"""
    deny = []
    for p in deny_files:
        deny += ["read_file(%s)" % p, "file(%s)" % p]
    deny.append("mcp(*)")
    perms = {"deny": deny}
    if allow_terminal:  # headless 無法跳確認 → 須明確 allow；deny 優先（真機 canary 驗證 git commit／push 仍擋）
        deny += ["command(git commit*)", "command(git push*)", "command(claude*)"]
        perms["allow"] = ["command(*)"]
    else:
        deny.append("command(*)")
    return {"permissions": perms}


def repo_root(cwd):
    try:
        out = subprocess.run(["git", "-C", str(cwd), "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=10)
        return Path(out.stdout.strip()) if out.returncode == 0 and out.stdout.strip() else None
    except Exception:
        return None


def repo_denied(cwd):
    """repo 根（非 git 時 cwd 往上到 $HOME 為止）有 .agy-delegate-deny → 整 repo 拒派。"""
    top = repo_root(cwd)
    roots = [top] if top else _up_to_home(cwd)
    try:  # worktree 內：標記檔沒進 git 時只在主 checkout 根 → 一併查 --git-common-dir 的上層
        out = subprocess.run(["git", "-C", str(cwd), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                             capture_output=True, text=True, timeout=10)
        if out.returncode == 0 and out.stdout.strip():
            roots.append(Path(out.stdout.strip()).parent)
    except Exception:
        pass
    return any((r / ".agy-delegate-deny").exists() for r in roots)


def _up_to_home(cwd, home=None):
    """cwd 起往上的各層，到 $HOME（含）為止；cwd 不在 $HOME 下 → 到 / 為止。"""
    cur, home = Path(cwd).resolve(), Path(home or os.path.expanduser("~")).resolve()
    out = [cur]
    while out[-1] != home and out[-1].parent != out[-1]:
        out.append(out[-1].parent)
    return out


def is_linked_worktree(cwd):
    """git worktree（非主 checkout）：--git-dir ≠ --git-common-dir。"""
    try:
        out = subprocess.run(["git", "-C", str(cwd), "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir"],
                             capture_output=True, text=True, timeout=10)
        if out.returncode != 0:
            return False
        lines = out.stdout.split()
        return len(lines) == 2 and lines[0] != lines[1]
    except Exception:
        return False

def aicore_paths(ai, subs):
    """--ai-core 點名的子路徑 → ~/.ai-core 底下的實體路徑；不存在、跑出根目錄、密庫類（含密庫連結背後的實體）、判不出來 → ValueError。"""
    base, out = os.path.realpath(ai), []
    if not subs:
        return out
    try:
        globs = dev_secret_globs(ai)[0]
        with DevRules(ai) as rules:
            dirs, files = rules.vault_targets(PRUNE_DIRS, SCAN_CAP)
            for s in subs:
                raw = os.path.normpath(os.path.join(base, os.path.expanduser(s)))
                p = os.path.realpath(raw)
                rel = os.path.relpath(p, base)
                if not _under(p, [base]):
                    raise ValueError("--ai-core %s 不在 %s 底下" % (s, base))
                if not os.path.exists(p):
                    raise ValueError("--ai-core %s 不存在" % s)
                if ((SECRET_DIRS | {".git"}) & set(rel.lower().split(os.sep)) or rules.hits([raw, p]) or _under(p, dirs)
                        or p in files or (os.path.isfile(p) and is_sensitive(os.path.basename(p), globs))):
                    raise ValueError("--ai-core %s 是密庫、機敏檔或 .git，不外派" % s)
                out.append(p)
    except ScanRefused as e:
        raise ValueError("--ai-core 無法確認是不是密庫：%s → 拒派" % e) from e
    return out


def git_config_paths(cwd):
    """worktree／主 checkout 共用的 .git/config（remote URL 可能帶 token）；非 git → []。"""
    try:
        out = subprocess.run(["git", "-C", str(cwd), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                             capture_output=True, text=True, timeout=10)
        p = Path(out.stdout.strip()) / "config"
        return [p] if out.returncode == 0 and out.stdout.strip() and git_config_has_cred(p) else []
    except Exception:
        return []


def git_exclude_add(cwd, pattern):
    """把 pattern 加進 repo 的 info/exclude（已有則不動）；失敗不擋。"""
    try:
        out = subprocess.run(["git", "-C", str(cwd), "rev-parse", "--path-format=absolute", "--git-path", "info/exclude"],
                             capture_output=True, text=True, timeout=10)
        f = Path(out.stdout.strip())
        if out.returncode != 0 or not out.stdout.strip():
            return False
        cur = f.read_text(encoding="utf-8") if f.is_file() else ""
        if pattern not in cur.splitlines():
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(cur + ("" if not cur or cur.endswith("\n") else "\n") + pattern + "\n", encoding="utf-8")
        return True
    except Exception:
        return False


def proc_start(pid):
    """/proc/{pid}/stat 第 22 欄（開機後啟動 tick）；讀不到 → None。"""
    try:
        raw = Path("/proc/%d/stat" % int(pid)).read_text()
        return int(raw[raw.rindex(")") + 2:].split()[19])
    except (OSError, ValueError, IndexError):
        return None


def pid_is_job(pid, start, markers):
    """pid 確為本 job 的行程：啟動時間須相符且 cmdline 含任一 marker（沒記啟動時間只認第一個 marker＝job 目錄）；/proc 讀不到 → False（不送訊號）。"""
    try:
        cmd = Path("/proc/%d/cmdline" % int(pid)).read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
    except (OSError, ValueError):
        return False
    if start is not None and proc_start(pid) != start:
        return False
    return any(m and m in cmd for m in (markers if start is not None else markers[:1]))

# ---------- 防護 L2 ----------

def bwrap_available():
    b = shutil.which("bwrap")
    if not b:
        return False
    try:
        return subprocess.run([b, "--ro-bind", "/", "/", "true"], capture_output=True, timeout=10).returncode == 0
    except Exception:
        return False


OUTER_DATA = ("/mnt", "/media", "/run/media")   # 家目錄外的使用者資料（Windows 磁碟、外接碟）


def outer_hidden(extra=()):
    """沙盒裡換成空的家目錄外目錄（實體路徑）：Windows／外接碟，加上 extra（實體不在家目錄的 ~/.ai-core）。"""
    home = os.path.realpath(os.path.expanduser("~"))
    ps = {os.path.realpath(p) for p in list(OUTER_DATA) + [str(x) for x in extra] if os.path.isdir(p)}
    return sorted(p for p in ps if p != os.sep and not _under(p, [home]) and not _under(home, [p]))


def bwrap_wrap(argv, deny_files, writable=(), readable=(), home=None, hide=()):
    """bwrap 包 agy（L2）：白名單沙盒。
    全機唯讀 → 真實家目錄與家目錄外的使用者資料（outer_hidden）換成空 tmpfs（他 repo 的 .env、瀏覽器、雲端憑證全看不到）→ 只掛回 readable（唯讀）與
    writable（可寫）→ 範圍內的機敏檔以 /dev/null 遮罩、deny_files 裡的目錄整個換空；--unshare-pid 防讀其他行程 /proc/*/environ。"""
    home = os.path.abspath(os.path.expanduser(home or "~"))
    w = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
         "--unshare-pid", "--die-with-parent", "--setenv", "GIT_CONFIG_GLOBAL", "/dev/null", "--tmpfs", home]
    hidden = outer_hidden(hide)
    for p in hidden:
        w += ["--tmpfs", p]
    alias = os.path.join(home, ".ai-core")
    if os.path.islink(alias) and _under(os.path.realpath(alias), [home] + hidden):
        # 只重建連結，共用實體路徑的白名單與遮罩。job 路徑也可能經過這個連結。
        w += ["--symlink", os.path.realpath(alias), alias]
        readable = [os.path.realpath(p) if _under(str(p), [alias]) else p for p in readable]
    dns = os.path.realpath("/etc/resolv.conf")   # WSL 的實體在 /mnt/wsl，不掛回就沒有網路
    ro = _bind_order(list(readable) + [os.path.join(home, d) for d in HOME_TOOL_DIRS] + ([dns] if _under(dns, hidden) else []))
    rw = _bind_order(writable)
    for p in _bind_order(ro + rw):
        w += ["--bind" if p in rw else "--ro-bind", p, p]
    roots = [os.path.realpath(x) for x in ro + rw]
    def visible(rp):
        return not _under(rp, [os.path.realpath(home)] + hidden) or _under(rp, roots)

    masked, vaults = set(), []
    for p in sorted({os.path.realpath(d) for d in deny_files if os.path.isdir(d) and not os.path.islink(d)}):
        # 整段密庫（guard_scan 給的實體目錄）→ 一個空目錄蓋掉；逐檔遮會讓啟動參數過長
        if not _under(p, vaults) and (visible(p) or any(_under(r, [p]) for r in roots)):
            vaults.append(p)
            w += ["--tmpfs", p]
    for p in deny_files:  # 以實體路徑遮（經 symlink 的別名指向同一實體）；未掛回的家目錄路徑本來就看不到 → 略過
        rp = os.path.realpath(p)
        if rp in masked or _under(rp, vaults) or not os.path.isfile(rp):
            continue
        if visible(rp):
            masked.add(rp)
            w += ["--ro-bind", "/dev/null", rp]
    return w + ["--"] + list(argv)

# ---------- job 檔 ----------

def slugify(text, n=32):
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return (s[:n].strip("-") or "task")


def new_job_id(slug, now=None):
    now = now or dt.datetime.now()
    return "%s-%s" % (now.strftime("%y%m%d-%H%M%S"), slugify(slug))


def make_job_dir(root, slug, now=None):
    """取號＝建資料夾本身（mkdir 原子）；同秒撞名依序加 -2、-3…，不先查再建。"""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    base = new_job_id(slug, now)
    n = 1
    while True:
        d = root / (base if n == 1 else "%s-%d" % (base, n))
        try:
            d.mkdir(mode=0o700)
            return d
        except FileExistsError:
            n += 1


def atomic_write(path, data, mode=0o600):
    """同目錄 tmp → fsync → os.replace（讀端不會看到半檔）。"""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".%s." % path.name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            if isinstance(data, str):
                f.write(data)
            else:
                # 檔名的原始位元組透過 JSON 的 Unicode 跳脫保留，供沙盒還原掛載路徑。
                encoded = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8", "backslashreplace")
                f.write(encoded.decode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_final(job_dir, rc, status):
    """final 只寫一次（已存在則不覆蓋）；內容 `rc=N status=S`。"""
    p = Path(job_dir) / "final"
    if p.exists():
        return False
    atomic_write(p, "rc=%d status=%s\n" % (rc, status))
    return True


def read_final(job_dir):
    p = Path(job_dir) / "final"
    if not p.exists():
        return None
    m = re.match(r"rc=(-?\d+) status=(\w+)", p.read_text(encoding="utf-8"))
    return {"rc": int(m.group(1)), "status": m.group(2)} if m else {"rc": 1, "status": "failed"}

# ---------- usage ----------

USAGE_RE = re.compile(r"^(?P<group>[^\t\n]+)\t(?P<window>[^\t\n]+)\t(?P<pct>\d+)%(?:\t(?P<reset>[^\t\n]*))?", re.M)   # 額度全滿時重置欄是空的


def parse_usage(text):
    return [{"group": m["group"].strip(), "window": m["window"].strip(), "pct": int(m["pct"]), "reset": (m["reset"] or "").strip() or None}
            for m in USAGE_RE.finditer(text or "")]


def usage_group(prov, model):
    """這個型號吃 agy 哪一組額度（Gemini 與 Claude 分開算）→ 額度表的組名開頭。"""
    g = prov["usage_gate"]
    return next((v for k, v in (g.get("by_model") or {}).items() if str(model or "").startswith(k)), g["row_prefix"])


def usage_group_missing(rows, prefix):
    """讀得到額度表、卻沒有這一組（對方改了組名）→ 警告文字；整份讀不到或有找到 → None。"""
    if not rows or any(r["group"].startswith(prefix) for r in rows):
        return None
    return "額度表裡找不到「%s」這一組（現有：%s），這次沒檢查額度就放行 → 核對 providers/agy.json 的 usage_gate" % (
        prefix, "、".join(sorted({r["group"] for r in rows})))


def usage_gate(rows, prefix="Gemini Models", min_pct=10):
    """→ (ok, 最低 pct, 重置時間)；讀不到 rows → ok（不擋）。"""
    rel = [r for r in rows if r["group"].startswith(prefix)]
    if not rel:
        return True, None, None
    low = min(rel, key=lambda r: r["pct"])
    return low["pct"] >= min_pct, low["pct"], low["reset"]

# ---------- 結果正規化 ----------

def classify_error(prov, text):
    low = (text or "").lower()
    for code, pats in (prov.get("error_patterns") or {}).items():
        if any(p in low for p in pats):
            return code
    return None


def parse_output(stdout):
    """agy JSON 信封；stdout 可能夾雜非 JSON 行 → 取最後一個可解析的 JSON 物件。"""
    s = (stdout or "").strip()
    if not s:
        return None
    try:
        return json.loads(s)
    except ValueError:
        pass
    for i in range(len(s) - 1, -1, -1):
        if s[i] == "{":
            try:
                return json.loads(s[i:])
            except ValueError:
                continue
    return None


TERM_NOTICE = "不是逾時，是被外力中止（收到終止訊號）"


def normalize_result(prov, *, account, rc, stdout, stderr, timed_out=False, cancelled=False, terminated=False,
                     spawn_error=None, meta=None):
    env = parse_output(stdout) or {}
    text = env.get("response") or env.get("result") or ""
    if not text and env.get("structured_output") is not None:
        text = json.dumps(env["structured_output"], ensure_ascii=False)
    sid = env.get("conversation_id") or env.get("session_id")
    blob = "\n".join(str(x) for x in (env.get("error") or "", stderr or "", "" if env else stdout or ""))
    if spawn_error:
        status, code = "failed", "spawn_failed"
    elif cancelled:
        status, code = "cancelled", "cancelled"
    elif timed_out:
        status, code = "interrupted", "timeout"
    elif terminated:
        status, code = "interrupted", "terminated"
    elif rc == 0 and str(env.get("status", "")) in prov.get("success_status", []) and (text or env.get("structured_output") is not None):
        status, code = "completed", None
    else:
        code = "spawn_failed" if not env and (stderr or "").startswith("bwrap: ") else classify_error(prov, blob) or ("empty_output" if rc == 0 and not text else "agy_failed")
        status = "interrupted" if code == "usage_limit" else "failed"
    tail = blob.strip()[-2000:]
    err = str(spawn_error) if spawn_error else (tail if code else None)
    if code == "terminated":
        err = TERM_NOTICE + ("；可用 --conversation 接續。" if sid else "。") + ("\n" + tail if tail else "")
    res = {
        "driver": prov.get("driver", "agy"), "account": account, "session_id": sid, "status": status,
        "resumable": bool(sid) and status in ("completed", "interrupted"), "text": text,
        "usage": env.get("usage") or {}, "error_code": code, "error": err,
        "denied_actions": env.get("denied_actions") or [], "finished_reason": env.get("finished_reason"),
        "agy_rc": rc, "structured": env.get("structured_output"),
    }
    if meta:
        res.update({k: meta.get(k) for k in ("job_id", "model", "mode", "usage_warning") if k in meta})
    return res


def exit_code(result):
    if result["status"] == "completed":
        return 0
    return 2 if result.get("error_code") in NEEDS_USER else 1
