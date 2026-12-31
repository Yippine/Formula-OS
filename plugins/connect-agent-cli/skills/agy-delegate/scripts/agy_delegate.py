#!/usr/bin/env python3
"""agy-delegate：把子任務委派給 Antigravity CLI（agy，Gemini 4）或 Codex CLI，結果落 job 檔。SSOT＝references/agy-delegate.formula.md。

  agy_delegate.py [run] [--provider agy|codex] [--account N] [--model M|auto] [--effort E] [--mode plan|edit] [--bg] [--small] [--task T] [--hub HUB]
                  [--conversation ID] [--json-schema FILE] [--timeout S] [--cwd DIR] "子任務"
  agy_delegate.py status [JOB]       列最近 job 或單一 job 狀態
  agy_delegate.py result JOB         印 result.json
  agy_delegate.py cancel JOB         中止（final=cancelled）
  agy_delegate.py setup [--provider codex]  版本、各帳號登入／usage、models、bwrap、資料收集提醒
結束碼：0 成功｜1 失敗｜2 需回頭問使用者（額度、登入、拒派 repo、續聊不一致、edit 非 worktree、掃描上限、L1 edit symlink 越界）。
job 檔：{jobs}/ext-delegate/{yyMMdd-hhmmss}-{slug}/ meta.json prompt.md settings.json out.json err.log result.json final（全保留不刪）。
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agy_core as C  # noqa: E402
import codex_driver as X  # noqa: E402

HERE = Path(__file__).resolve()
BWRAP_HINT = ("裝法（不用管理員權限，Ubuntu／Debian）：在空目錄 apt-get download bubblewrap → dpkg -x bubblewrap_*.deb x → "
              "install -Dm755 x/usr/bin/bwrap ~/.local/bin/bwrap；裝好仍顯示不可用＝系統限制非特權 user namespace，才需要管理員放行")
POLICY = ("【委派規則，必須遵守】你是被 Claude 委派的一次性子代理。禁止 git commit／git push、禁止呼叫 claude、"
          "禁止讀取或輸出 .env／credentials／secret／金鑰類檔案內容。只做下面的任務；完成後先條列要點，"
          "再列出你讀過與改動過的檔案路徑。判斷不確定處明講，不要猜。\n\n")


# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _load_hook(name):
    path = next((p for p in _xpkg_dirs(f"{name}.py", HERE.parents[3], kind="hooks") if p.is_file()), None)
    if path is None:
        raise ImportError(f"找不到 hooks/{name}.py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def jobs_root():
    return Path(os.path.realpath(os.environ.get("AGY_DELEGATE_JOBS") or os.path.expanduser("~/.ai-core/jobs"))) / "ext-delegate"   # 連結鏈在沙盒裡會斷 → 一律用實體路徑


def aicore_root():
    return Path(os.environ.get("AI_CORE_ROOT") or os.path.expanduser("~/.ai-core"))


def secret_extras(root):
    """persona_paths.secret_env_path()＋config/*.local.json；讀不到 hooks 模組 → 已知兩處候選。"""
    try:
        persona_paths = _load_hook("persona_paths")
        return [persona_paths.secret_env_path(root)] + list(persona_paths.secret_local_glob(root))
    except Exception:
        return [root / "personas" / "fos" / "secrets" / ".env", root / "config" / ".env"]


def agy_bin(prov):
    if prov["driver"] == "codex":
        return X.find_bin(prov)
    return shutil.which(prov["bin"]) or os.path.expanduser("~/.local/bin/agy")


def cli_env(prov, account, *, prepare=True):
    env = C.account_env(prov, account, prepare=prepare)
    return X.with_node(env, agy_bin(prov) or "") if prov["driver"] == "codex" else env


def run_quick(prov, account, args, timeout=60):
    try:
        p = subprocess.run([agy_bin(prov) or prov["bin"]] + list(args), env=cli_env(prov, account), stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except Exception as e:  # noqa: BLE001
        return -1, str(e)


def find_job_by_session(sid):
    for d in sorted(jobs_root().glob("*"), reverse=True):
        r = d / "result.json"
        if r.is_file():
            try:
                res = json.loads(r.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(res, dict) and (res.get("session_id") == sid or d.name == sid):
                return d, res
    return None, None


def finish_early(job_dir, prov, meta, code, msg):
    """未啟動 agy 就結束（拒派／閘門）：仍寫 result.json＋final。"""
    res = {"driver": prov["driver"], "account": meta["account"], "session_id": None, "status": "failed", "resumable": False,
           "text": "", "usage": {}, "error_code": code, "error": msg, "denied_actions": [], "finished_reason": None,
           "agy_rc": None, "job_id": meta["job_id"], "model": meta.get("model"), "mode": meta.get("mode")}
    C.atomic_write(job_dir / "result.json", res)
    rc = C.exit_code(res)
    C.write_final(job_dir, rc, res["status"])
    return emit(job_dir, res, rc)


def emit(job_dir, res, rc):
    out = {"job_id": job_dir.name, "job_dir": str(job_dir), "exit": rc,
           **{k: res.get(k) for k in ("status", "error_code", "error", "account", "model", "session_id", "resumable", "denied_actions",
                                      "structured")}}
    out["text"] = (res.get("text") or "")[:3000]
    if len(res.get("text") or "") > 3000:
        out["text_truncated"] = "全文見 %s/result.json" % job_dir
    if res.get("usage_warning"):
        out["usage_warning"] = res["usage_warning"]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return rc


def matches_window(prov, cwd, account, expected):
    """重新核對 pick 的帳號，避免換目錄或 --account 改派別人。"""
    try:
        for d in _xpkg_dirs("ledgers-contract", HERE.parents[3]):
            if (d / "scripts/ledger_account.py").is_file():
                sys.path.insert(0, str(d / "scripts"))
                import ledger_account
                return (account == expected and ledger_account.applies({"only_account": expected})
                        and C.scoped_route(prov, cwd, expected))
    except Exception:
        return False
    return False


def window_hub(sid=None):
    try:
        root = Path(os.environ.get("AICORE_ROOT") or _load_hook("aicore_paths").resolve_aicore_root())
        return _load_hook("persona_paths").window_hub(root, sid)
    except (ImportError, AttributeError):
        return None


def cmd_run(a):
    prov = C.load_provider(a.provider)
    cwd = Path(a.cwd or os.getcwd()).resolve()
    account = a.account or C.pick_account(prov, cwd)
    if a.require_account is not None and not matches_window(prov, cwd, account, a.require_account):
        print("外家派工帳號與 Claude 視窗、工作目錄或登入不符，拒絕執行。", file=sys.stderr)
        return 2
    task = " ".join(a.prompt)
    job_dir = C.make_job_dir(jobs_root(), task[:60])
    model, merr = C.resolve_model(prov, a.model, a.mode, a.effort)
    if a.account and not re.fullmatch(r"[\w-]+", a.account):
        merr = merr or "帳號名只收英數、底線、連字號：%r" % a.account
    meta = {"job_id": job_dir.name, "driver": prov["driver"], "account": account, "model": model, "effort": a.effort or C.split_effort(prov, model)[1], "mode": a.mode,
            "cwd": str(cwd), "bg": a.bg, "task": a.task, "timeout_s": a.timeout or prov["default_timeout_s"], "conversation": a.conversation,
            "json_schema": None, "created": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    meta["hub"] = a.hub or window_hub()
    C.atomic_write(job_dir / "meta.json", meta)
    C.atomic_write(job_dir / "prompt.md", task)
    if not task.strip():
        return finish_early(job_dir, prov, meta, "bad_args", "缺子任務文字")
    if merr:
        return finish_early(job_dir, prov, meta, "bad_model", merr)
    if C.repo_denied(cwd):
        return finish_early(job_dir, prov, meta, "repo_denied", "repo 根有 .agy-delegate-deny → 整 repo 拒派")
    if a.mode == "edit" and not C.is_linked_worktree(cwd):
        return finish_early(job_dir, prov, meta, "worktree_required", "--mode edit 只允許在 git worktree（非主 checkout）內")
    if not account:
        return finish_early(job_dir, prov, meta, "no_account",
                            "目錄 %s 不在任何帳號目錄（~/.account-routes）；不設預設帳號 → 拒跑。"
                            "請在帳號目錄內執行，或明指 --account" % cwd)
    b = agy_bin(prov)
    if not b or not os.access(b, os.X_OK):
        return finish_early(job_dir, prov, meta, "cli_missing",
                            "這台找不到 %s 執行檔（找過 PATH、~/.local/bin、nvm）→ 沒有開跑；先安裝，或把它所在目錄加進 PATH" % prov["bin"])
    if a.json_schema:
        try:
            schema = json.loads(Path(a.json_schema).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            return finish_early(job_dir, prov, meta, "bad_args", "--json-schema 讀不到或非 JSON：%s" % e)
        C.atomic_write(job_dir / "schema.json", schema)
        meta["json_schema"] = str(job_dir / "schema.json")
    if a.conversation:
        _, prev = find_job_by_session(a.conversation)
        if not prev or prev.get("driver") != prov["driver"] or prev.get("account") != account or not prev.get("session_id"):
            return finish_early(job_dir, prov, meta, "conversation_mismatch",
                                "續聊需 driver＋account＋session_id 三者一致（找不到或帳號不同）")
        meta["conversation"] = prev["session_id"]
    if not account_home_ok(prov, account):
        return finish_early(job_dir, prov, meta, "auth_required", login_hint(prov, account))
    l2 = C.bwrap_available()
    if prov.get("require_bwrap") and not l2:
        return finish_early(job_dir, prov, meta, "sandbox_required",
                            "%s 沒有逐檔禁讀旗標，機敏檔只能靠 bwrap 遮罩；本機 bwrap 不可用 → 拒派。%s" % (prov["driver"], BWRAP_HINT))
    if prov.get("usage_args"):
        early = agy_quota_gate(prov, account, a, job_dir, meta)
        if early is not None:
            return early
    if message := center_cap(prov, account, b, meta):
        return finish_early(job_dir, prov, meta, "usage_gate", message)
    try:
        meta["ai_core"] = aicore_readable(a.mode, l2, a.ai_core)
    except ValueError as e:
        return finish_early(job_dir, prov, meta, "bad_args", str(e))
    sandbox_masks = []
    deny, code, msg = guard_scan(prov, account, a.mode, cwd, l2, meta["ai_core"], sandbox_masks=sandbox_masks,
                                 job_dir=job_dir, meta=meta)
    if code:
        return finish_early(job_dir, prov, meta, code, msg)
    C.atomic_write(job_dir / "settings.json", C.build_settings(deny, allow_terminal=l2))
    if sandbox_masks:
        meta["sandbox_masks"] = sandbox_masks
    meta.update({"deny_count": len(deny), "guard": "L2-bwrap" if l2 else "L1-no-terminal"})
    C.atomic_write(job_dir / "meta.json", meta)
    if a.bg:
        return spawn_bg(job_dir, meta)
    return worker(job_dir)


def center_cap(prov, account, binary, meta):
    name = prov["driver"]
    other = name == "agy" and not meta["model"].startswith("gemini-")
    for d in _xpkg_dirs("statusline-sync", HERE.parents[3]):
        if (script := d / "scripts/quota_pace.py").is_file():
            sys.path.insert(0, str(script.parent))
            try:
                import quota_pace as P
                now = time.time()

                def measure():
                    got = P.external(name, now, command=(binary, cli_env(prov, account, prepare=False)))
                    if not other or got.get("error"):
                        return got
                    return got.get("other") or {"error": "agy 沒有回 Claude、GPT 那一組"}

                row = P.delegation_cap(name, meta["hub"], account, now, measure)
            except (ImportError, AttributeError, OSError, ValueError, TypeError, KeyError):
                return None
            if row.get("capped"):
                return f"本次中心 {meta['hub'] or '未指定'} 的 {name}{'（Claude、GPT 組）' if other else ''} 額度已用 {row['used']:g}%，上限 {row['cap']:g}%"
            break
    return None


def agy_quota_gate(prov, account, a, job_dir, meta):
    """agy 登入與額度閘；不放行 → 結束碼，放行 → None。Codex 沒有查額度指令，不走這裡。"""
    urc, utext = run_quick(prov, account, prov["usage_args"])
    if C.classify_error(prov, utext) == "auth_required":
        return finish_early(job_dir, prov, meta, "auth_required", login_hint(prov, account))
    group = C.usage_group(prov, meta.get("model"))
    rows = C.parse_usage(utext)
    ok, pct, reset = C.usage_gate(rows, group, prov["usage_gate"]["min_pct"])
    warn = C.usage_group_missing(rows, group)
    if warn:
        meta["usage_warning"] = warn
    meta["usage_pct"], meta["usage_reset"] = pct, reset
    if not ok and (not a.small or (pct or 0) <= 0):
        return finish_early(job_dir, prov, meta, "usage_gate",
                            "帳號 %s 的 %s 額度剩 %s%%（<%d%%），重置 %s；小任務加 --small，或換 --account（不自動輪替）"
                            % ("本人" if account == C.SELF else account, group, pct, prov["usage_gate"]["min_pct"], reset))
    return None


def aicore_readable(mode, l2, subs):
    """這次委派讀得到的 ~/.ai-core 路徑：edit＝不給；plan 有 bwrap＝只給 --ai-core 點名的；沒有 bwrap＝整個（藏不住，只能逐檔擋）。"""
    if mode == "edit":
        if subs:
            raise ValueError("--ai-core 只能用在 --mode plan（edit 不給讀 ~/.ai-core）")
        return []
    return C.aicore_paths(aicore_root(), subs or []) if l2 else [str(aicore_root())]


def guard_scan(prov, account, mode, cwd, l2, ai_core=(), scan=None, sandbox_masks=None, job_dir=None, meta=None):
    """先完成 dev 基準，再獨立收集 L2 的逐檔遮罩。"""
    ai = aicore_root()
    repo = C.repo_root(cwd)
    roots = [repo or cwd] + list(ai_core)
    own = C.account_home(prov, account)
    home_extra = C.home_secret_paths(own, root=C.accounts_root(prov))
    extra = secret_extras(ai) + C.git_config_paths(cwd)
    hidden = [os.path.realpath(ai)] + C.outer_hidden() if l2 else ()
    links, vaults = [], []
    try:
        globs, fixed = C.dev_secret_globs(ai)
        deny = C.scan_dev(roots, extra=extra + home_extra + [ai / f for f in fixed], globs=globs, links=links, hidden=hidden, ai=ai,
                          repos=[repo] if repo else (), vaults=vaults)
    except C.ScanRefused as e:
        return None, e.code, "%s → 拒派（未掃到的檔不放行）；縮小 cwd、把 --ai-core 改成更小的子目錄" % e
    if any(C._under(os.path.realpath(p), vaults) for p in [cwd] + roots):
        return None, "scan_refused", "工作目錄 %s 在 ~/.ai-core 的密庫裡（忽略規則或密庫連結涵蓋）→ 拒派；換到別的目錄派工" % cwd
    if mode == "edit" and not l2 and links:
        return None, "symlink_escape", ("L1（無 bwrap）edit 模式下 worktree 內 symlink 指向外部、寫入擋不住：%s → 拒派；"
                                        "改 plan 模式或先裝好 bwrap（L2）" % "、".join("%s→%s" % x for x in links[:3]))
    if l2:
        try:
            masks = extra_sandbox_masks(prov, account, mode, cwd, ai, ai_core, repo, roots,
                                        extra, home_extra, own, scan, job_dir)
            if sandbox_masks is not None:
                sandbox_masks.extend(masks)
        except Exception as e:
            if meta is not None:
                meta["sandbox_masks_skipped"] = type(e).__name__
        return sorted(set(deny) | set(vaults)), None, None
    return deny, None, None


def extra_sandbox_masks(prov, account, mode, cwd, ai, ai_core, repo, roots, extra, home_extra, own, scan, job_dir):
    """補查只交出實體檔案，目錄命中換成其下可見的逐檔遮罩。"""
    mount_meta = {"cwd": str(cwd), "mode": mode, "account": account, "ai_core": ai_core}
    writable, mine = l2_writable(prov, mount_meta)
    executable = agy_bin(prov)
    readable = l2_readable(prov, job_dir, mount_meta, executable=executable)
    sandbox = C.SandboxVisibility(str(Path.home()), C.outer_hidden([ai]), readable, writable)
    available = [os.path.realpath(p) for p in C.home_tool_paths(Path.home()) + (mine or [own])]
    project = os.path.realpath(repo or cwd)

    def home_skip(target):
        return C._under(project, [target]) or any(C._under(target, [p]) or C._under(p, [target]) for p in available)

    globs, fixed = C.gitignore_secret_globs(ai)
    vaults, parents = [], []
    path_filter = None
    if prov["driver"] == "codex":
        path_filter = partial(X.drop_own, account_home=own, login_file=prov["login_file"], bin_path=executable,
                              globs=C.dev_secret_globs(ai)[0])
    candidates = C.scan_sensitive(roots, extra=extra + [ai / f for f in fixed], globs=globs, sandbox=sandbox, ai=ai,
                                  repos=[repo] if repo else (), projects=() if repo else [cwd], vaults=vaults, scan=scan,
                                  claude_parents=parents, home_extra=home_extra, home_skip=home_skip,
                                  home_executables=[executable] if executable else (), path_filter=path_filter)
    preserved = [os.path.realpath(p) for p in mine]
    if executable:
        preserved.append(os.path.realpath(executable))
    if prov["driver"] == "codex":
        preserved.append(os.path.realpath(own / prov["login_file"]))
    return C.sandbox_mask_files(candidates, vaults, parents, project, sandbox, preserved, path_filter=path_filter)


def login_hint(prov, account):
    if account == C.SELF:
        return "本人未登入：在終端機執行 %s" % prov.get("self_login", prov["bin"])
    return "帳號 %s 未登入：執行 %s-%s 登入" % (account, prov["bin"], account)


def account_list(prov):
    """→ (帳號名單, 目前目錄的帳號或 None)；單人機＝只有本人。"""
    root, here = C.accounts_root(prov), C.pick_account(prov, os.getcwd())
    accts = sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    return ([C.SELF] if here == C.SELF else accts), here


def here_text(here):
    return "本人登入（單人機，沒有多人路由表）" if here == C.SELF else here or "（無：目前目錄不在任何帳號目錄，派工會拒跑）"


def account_home_ok(prov, account):
    h = C.account_home(prov, account)
    return (h / prov["login_file"]).is_file() if prov.get("login_file") else h.is_dir()


def build_job_argv(prov, job_dir, meta):
    task = (job_dir / "prompt.md").read_text(encoding="utf-8")
    # AGY_DELEGATE_CANARY=1：只供防護 canary 實測（不靠模型自律、驗權限引擎本身），一般委派不得設
    policy = "" if os.environ.get("AGY_DELEGATE_CANARY") == "1" else POLICY
    full = policy + task
    # edit 模式不加 ~/.ai-core 也不加 job 目錄（accept-edits 下 add-dir 可寫；只准改 worktree，防改 meta／偽造 final）
    if prov["driver"] == "codex":
        C.atomic_write(job_dir / "prompt.full.md", full)   # 由 worker 餵 stdin，不進 argv、也不必讓模型讀 job 目錄
        argv = X.build_argv(prov, agy_bin(prov), meta, C.account_home(prov, meta["account"]))
        return l2_wrap(prov, job_dir, meta, argv)
    add = list(meta.get("ai_core") or [])
    if len(full) > prov.get("prompt_file_threshold", 16000):
        pf = long_prompt_path(job_dir, meta, create=True)
        C.atomic_write(pf, full)
        full = policy + "完整任務太長，已存於 %s：先用讀檔工具讀完該檔再照做。" % pf
        if meta["mode"] == "plan":
            add.append(job_dir)
    if meta.get("guard") == "L2-bwrap":  # worktree 的共用 .git 在 cwd 外：agy 工作區要含它 git 才能用（bwrap 唯讀掛，寫不進）
        common = git_common_dir(meta["cwd"])
        if common and not C._under(os.path.realpath(common), [os.path.realpath(meta["cwd"])]):
            add.append(common)
    argv = C.build_argv(prov, agy_bin(prov), full, model=meta["model"], mode=meta["mode"],
                        settings_path=job_dir / "settings.json", add_dirs=add, conversation=meta.get("conversation"),
                        json_schema=meta.get("json_schema"))
    return l2_wrap(prov, job_dir, meta, argv) if meta.get("guard") == "L2-bwrap" else argv


def l2_wrap(prov, job_dir, meta, argv):
    deny = [x[len("file("):-1] for x in json.loads((job_dir / "settings.json").read_text())["permissions"]["deny"]
            if x.startswith("file(")]
    # job_dir 不給寫（防偽造 final）；plan 模式 cwd 也唯讀；家目錄只掛回下列白名單
    own = C.account_home(prov, meta["account"])
    writable, mine = l2_writable(prov, meta)
    if mine:   # 單人機：agy 自己的資料目錄要讀寫，不能遮；工具讀檔仍由 settings.json 的 deny 擋
        deny = [d for d in deny if not C._under(os.path.realpath(d), [os.path.realpath(m) for m in mine])]
    if prov["driver"] == "codex":   # 本帳號登入檔 CLI 自己要讀寫，不能遮；改由 X.build_argv 的 permission profile 禁讀
        deny = X.drop_own(deny, own, prov["login_file"], agy_bin(prov), C.dev_secret_globs(aicore_root())[0])
        deny += codex_skill_dirs(meta["cwd"])
    base = C.bwrap_wrap(argv, deny, writable=writable, readable=l2_readable(prov, job_dir, meta), hide=[aicore_root()])
    try:
        masks = meta.get("sandbox_masks")
        if masks:
            base = C.append_sandbox_masks(base, masks, env=cli_env(prov, meta["account"], prepare=False))
    except C.SandboxArgLimit:
        meta["sandbox_masks_skipped"] = "argv_limit"
    except Exception as e:
        meta["sandbox_masks_skipped"] = type(e).__name__
    return C.collapse_sandbox_masks(base)


def codex_skill_dirs(cwd):
    """cwd 到 repo 根之間的 .agents/skills：Codex 啟動時每支技能各開一個沙盒讀檔，數百支會塞爆機器。
    蓋成空目錄；派工要用技能時照 AGENTS.md 直接讀 .claude/skills/{名}/SKILL.md。"""
    here, root = os.path.realpath(cwd), os.path.realpath(C.repo_root(cwd) or cwd)
    out = []
    while True:
        d = os.path.join(here, ".agents", "skills")
        if os.path.isdir(d) and not os.path.islink(d):
            out.append(d)
        if here == root or here == os.path.dirname(here):
            return out
        here = os.path.dirname(here)


def l2_writable(prov, meta):
    account = meta["account"]
    mine = C.self_rw(prov) if account == C.SELF else []
    writable = ([meta["cwd"]] if meta["mode"] == "edit" else []) + (mine or [C.account_home(prov, account)])
    return writable, mine


def git_common_dir(cwd):
    try:
        return subprocess.run(["git", "-C", cwd, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                              capture_output=True, text=True, timeout=10).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def l2_readable(prov, job_dir, meta, *, executable=None):
    """L2 唯讀白名單：repo（含 worktree 的共用 .git）、job 目錄（settings／長 prompt）、agy 執行檔；plan 另加 --ai-core 點名的路徑。"""
    cwd = meta["cwd"]
    root = C.repo_root(cwd) or cwd
    out = [root] + ([str(job_dir)] if job_dir is not None else [])
    common = git_common_dir(cwd)
    if common:
        out.append(common)
    b = executable or agy_bin(prov)
    if b:
        out += [os.path.dirname(b), os.path.dirname(os.path.realpath(b))]
        if prov["driver"] == "codex":
            out += X.package_dirs(b)
    return out + list(meta.get("ai_core") or [])


def long_prompt_path(job_dir, meta, create=False):
    """plan → job 目錄；edit → worktree 根的 git exclude 檔（跑完由 worker 刪除，不進 diff）。"""
    if meta["mode"] != "edit":
        return job_dir / "prompt.full.md"
    name = ".agy-delegate-prompt.%s.md" % job_dir.name
    if create:
        C.git_exclude_add(meta["cwd"], "/.agy-delegate-prompt.*.md")
    return Path(C.repo_root(meta["cwd"]) or meta["cwd"]) / name


def worker(job_dir):
    """前景或背景共用；任何結束路徑都寫 result.json＋final。"""
    job_dir = Path(job_dir)
    meta = json.loads((job_dir / "meta.json").read_text(encoding="utf-8"))
    prov = C.load_provider(meta.get("driver") or "agy")
    state = {"child": None, "term": False}

    def on_term(signum, frame):  # noqa: ARG001
        state["term"] = True
        if state["child"] and state["child"].poll() is None:
            try:
                os.killpg(state["child"].pid, signal.SIGTERM)
            except OSError:
                pass

    signal.signal(signal.SIGTERM, on_term)
    signal.signal(signal.SIGINT, on_term)
    rc, timed_out, spawn_err = None, False, None
    res = None
    meta.update({"worker_pid": os.getpid(), "worker_start": C.proc_start(os.getpid())})
    C.atomic_write(job_dir / "meta.json", meta)
    try:
        skipped = meta.get("sandbox_masks_skipped")
        argv = build_job_argv(prov, job_dir, meta)
        if meta.get("sandbox_masks_skipped") != skipped:
            C.atomic_write(job_dir / "meta.json", meta)
        with open(job_dir / "out.json", "w", encoding="utf-8") as fo, open(job_dir / "err.log", "w", encoding="utf-8") as fe:
            os.chmod(job_dir / "out.json", 0o600)
            fi = open(job_dir / "prompt.full.md", encoding="utf-8") if prov.get("stdin") == "prompt" else subprocess.DEVNULL
            try:
                p = subprocess.Popen(argv, env=cli_env(prov, meta["account"]), stdin=fi,
                                     stdout=fo, stderr=fe, cwd=meta["cwd"], start_new_session=True)
            except OSError as e:
                spawn_err = e
                p = None
            if p:
                state["child"] = p
                meta.update({"child_pid": p.pid, "child_start": C.proc_start(p.pid)})
                C.atomic_write(job_dir / "meta.json", meta)
                try:
                    rc = p.wait(timeout=meta["timeout_s"])
                except subprocess.TimeoutExpired:
                    timed_out = True
                    try:
                        os.killpg(p.pid, signal.SIGTERM)
                    except OSError:
                        pass
                    rc = p.wait()
        cancelled = state["term"] and (job_dir / "cancel_requested").exists()
        # 收到終止訊號且非取消、非真的跑滿時限 → 外力中止（不誤記成 timeout）
        terminated = state["term"] and not cancelled and not timed_out
        stdout = (job_dir / "out.json").read_text(encoding="utf-8")
        if prov["driver"] == "codex":
            stdout = json.dumps(X.envelope(stdout, bool(meta.get("json_schema"))), ensure_ascii=False)
        res = C.normalize_result(prov, account=meta["account"], rc=rc, stdout=stdout,
                                 stderr=(job_dir / "err.log").read_text(encoding="utf-8"), timed_out=timed_out,
                                 cancelled=cancelled, terminated=terminated, spawn_error=spawn_err, meta=meta)
    except Exception as e:  # noqa: BLE001
        res = {"driver": prov["driver"], "account": meta.get("account"), "session_id": None, "status": "failed",
               "resumable": False, "text": "", "usage": {}, "error_code": "internal_error", "error": repr(e),
               "denied_actions": [], "finished_reason": None, "agy_rc": rc, "job_id": job_dir.name}
    finally:
        if meta["mode"] == "edit":
            long_prompt_path(job_dir, meta).unlink(missing_ok=True)
        if res is None:
            res = {"status": "failed", "error_code": "internal_error", "job_id": job_dir.name}
        try:
            C.atomic_write(job_dir / "result.json", res)
        finally:
            C.write_final(job_dir, C.exit_code(res), res["status"])
            fit_stop(meta, res)
    return emit(job_dir, res, C.exit_code(res))


def fit_stop(meta, res):
    """ModelFitLedger 補 stop（O5）：h31 放行時記 pre（fam=ext:{model}），這裡記實際型號＋token；
    ph 無從得知（pre 雜湊整條指令）→ model_fit_ledger 以（ccs, ext）先進先出對上。失敗不影響 job。"""
    if os.environ.get("AGY_DELEGATE_NO_LEDGER") == "1":
        return
    try:
        g = _load_hook("h31_agent_model_gate")
        u = res.get("usage") or {}
        g.record({"ev": "stop", "ccs": os.environ.get("CLAUDE_CODE_SESSION_ID"), "fam": "ext:%s" % (res.get("model") or meta.get("model") or "?"),
                  "ext": True, "job": meta.get("job_id"), "status": res.get("status"), "tokens": u.get("total_tokens"),
                  "tools": None, "ph": None})
    except Exception:  # noqa: BLE001
        pass


def spawn_bg(job_dir, meta):
    """setsid nohup timeout 背景；完成以 final 檔出現為訊號（Monitor／task-notification 喚醒主窗）。"""
    cmd = ["setsid", "nohup", "timeout", "-k", "30", str(int(meta["timeout_s"]) + 120),
           sys.executable, str(HERE), "_worker", str(job_dir)]
    with open(job_dir / "worker.log", "w") as wl:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=wl, stderr=subprocess.STDOUT, start_new_session=True)
    # worker_pid 由 worker 自己寫（setsid 會 fork，p.pid 是啟動器）
    print(json.dumps({"job_id": job_dir.name, "job_dir": str(job_dir), "status": "running", "launcher_pid": p.pid,
                      "wait": "until [ -f %s/final ]; do sleep 5; done" % job_dir,
                      "collect": "%s %s result %s" % (sys.executable, HERE, job_dir.name)}, ensure_ascii=False, indent=2))
    return 0


def job_path(ref):
    p = Path(ref)
    return p if p.is_absolute() else jobs_root() / ref


def alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


def job_pids(d, meta):
    """meta 裡確為本 job 的行程 → [(key, pid)]；pid 須活著、啟動時間相符、cmdline 含 job 目錄（防 meta 被改後誤殺他人）。"""
    out = []
    for key in ("worker_pid", "child_pid"):
        pid = meta.get(key)
        if pid and alive(pid) and C.pid_is_job(pid, meta.get(key.replace("_pid", "_start")), (str(d), HERE.name)):
            out.append((key, int(pid)))
    return out


def job_state(d):
    fin = C.read_final(d)
    if fin:
        return fin["status"], fin["rc"]
    try:
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "unknown", None
    pid = meta.get("worker_pid") or meta.get("child_pid")
    if pid and not job_pids(d, meta):
        C.atomic_write(d / "result.json", {"driver": meta.get("driver"), "account": meta.get("account"), "session_id": None,
                                           "status": "failed", "resumable": False, "text": "", "usage": {},
                                           "error_code": "worker_lost", "error": "worker 已不在且未寫 final",
                                           "job_id": d.name})
        C.write_final(d, 1, "failed")
        return "failed", 1
    return "running", None


def cmd_status(a):
    dirs = [job_path(a.job)] if a.job else sorted(jobs_root().glob("*"), reverse=True)[: a.limit]
    rows = [{"job_id": d.name, "state": job_state(d)[0]} for d in dirs if d.is_dir()]
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    return 0


def cmd_result(a):
    d = job_path(a.job)
    st, rc = job_state(d)
    if st == "running":
        print(json.dumps({"job_id": d.name, "status": "running"}, ensure_ascii=False))
        return 1
    print((d / "result.json").read_text(encoding="utf-8"))
    return rc or 0


def cmd_cancel(a):
    d = job_path(a.job)
    if C.read_final(d):
        print(json.dumps({"job_id": d.name, "note": "已結束", **C.read_final(d)}, ensure_ascii=False))
        return 0
    C.atomic_write(d / "cancel_requested", "1\n")
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    for key, pid in job_pids(d, meta):
        try:  # worker 收 SIGTERM 自己收 child 並記 cancelled；child（start_new_session）才是行程組長
            (os.kill if key == "worker_pid" else os.killpg)(pid, signal.SIGTERM)
        except OSError:
            pass
    for _ in range(20):
        if C.read_final(d):
            break
        time.sleep(0.5)
    if not C.read_final(d):
        C.atomic_write(d / "result.json", {"driver": meta.get("driver"), "account": meta.get("account"), "session_id": None,
                                           "status": "cancelled", "resumable": False, "text": "", "usage": {},
                                           "error_code": "cancelled", "error": None, "job_id": d.name})
        C.write_final(d, 1, "cancelled")
    print(json.dumps({"job_id": d.name, **C.read_final(d)}, ensure_ascii=False))
    return 0


def codex_setup(prov):
    """Codex 沒有查額度與列型號的指令：只報版本、登入檔、bwrap、可用強度。"""
    accts, here = account_list(prov)
    probe = here or (accts[0] if accts else None)
    _, ver = run_quick(prov, probe, prov["version_args"], timeout=20) if probe else (1, "")
    print(json.dumps({"codex": agy_bin(prov), "version": ver.strip().splitlines()[0] if ver.strip() else None,
                      "bwrap_L2": C.bwrap_available(),
                      "accounts": {n: {"logged_in": account_home_ok(prov, n)} for n in accts},
                      "account_here": here_text(here),
                      "efforts": prov["models"]["efforts"], "models": "型號用全名（gpt-*），沒給就用帳號設定的預設",
                      "guard": "bwrap 可用：沙盒＋機敏檔遮罩" if C.bwrap_available() else "bwrap 不可用就拒派（Codex 沒有逐檔禁讀旗標）。" + BWRAP_HINT}, ensure_ascii=False, indent=2))
    return 0


def cmd_setup(a):
    prov = C.load_provider(a.provider)
    if prov["driver"] == "codex":
        return codex_setup(prov)
    accts, here = account_list(prov)
    probe = here or (accts[0] if accts else None)   # setup 只是體檢（版本／模型清單），不耗派工額度
    rc, ver = run_quick(prov, probe, prov["version_args"], timeout=20) if probe else (1, "")
    out = {"agy": agy_bin(prov), "version": ver.strip().splitlines()[0] if ver.strip() else None,
           "bwrap_L2": C.bwrap_available(), "accounts": {}}
    for n in accts:
        _, u = run_quick(prov, n, prov["usage_args"], timeout=30)
        rows = C.parse_usage(u)
        if C.classify_error(prov, u) == "auth_required" or not rows:
            out["accounts"][n] = {"logged_in": False, "hint": login_hint(prov, n)}
        else:
            ok, pct, reset = C.usage_gate(rows, prov["usage_gate"]["row_prefix"], prov["usage_gate"]["min_pct"])
            out["accounts"][n] = {"logged_in": True, "gemini_min_pct": pct, "reset": reset, "gate_ok": ok,
                                    "other_min_pct": {g: C.usage_gate(rows, g)[1] for g in (prov["usage_gate"].get("by_model") or {}).values()}}
    out["account_here"] = here_text(here)
    _, m = run_quick(prov, probe, prov["models_args"], timeout=60) if probe else (1, "")
    pre = tuple(prov["models"]["allowed_prefixes"])
    out["models"] = [ln.split("\t")[0] for ln in m.splitlines() if ln.startswith(pre)]
    out["guard"] = "L2：bwrap 可用，終端開放＋機敏檔遮罩" if out["bwrap_L2"] else \
        "L1：bwrap 不可用 → 委派時全禁終端。" + BWRAP_HINT
    out["telemetry"] = ("資料收集偏好存在帳號端，程式讀不回；每個帳號第一次登入時，在同意畫面取消勾選"
                        "「collect and use my Interactions data」再按 Done（i09：設定層級關閉，非合約保證）。")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def main(argv):
    if argv and argv[0] == "_worker":
        return worker(argv[1])
    sub = argv[0] if argv and argv[0] in ("run", "status", "result", "cancel", "setup") else "run"
    rest = argv[1:] if argv and argv[0] == sub else argv
    ap = argparse.ArgumentParser(prog="agy-delegate " + sub)
    if sub == "run":
        ap.add_argument("--provider", choices=("agy", "codex"), default="agy")
        ap.add_argument("--account")
        ap.add_argument("--require-account", help="核對限定帳號窗與目錄路由，不覆寫實際帳號")
        ap.add_argument("--model", default="auto")
        ap.add_argument("--effort", help="推理強度；agy：low|medium|high|xhigh（併進模型名），codex：low…max|ultra（依模型）")
        ap.add_argument("--mode", choices=("plan", "edit"), default="plan")
        ap.add_argument("--bg", action="store_true")
        ap.add_argument("--small", action="store_true", help="宣告小任務：額度 <10%% 仍可派（=0 仍拒）")
        ap.add_argument("--task", help="綁定的 FOS task 名（記入 meta，供回溯）")
        ap.add_argument("--hub", help="本次派工的中心")
        ap.add_argument("--conversation")
        ap.add_argument("--json-schema", help="結構化輸出 schema 檔（agy --json-schema；結果在 result.json structured）")
        ap.add_argument("--timeout", type=int)
        ap.add_argument("--cwd")
        ap.add_argument("--ai-core", action="append", metavar="子路徑", help="plan 模式要給讀的 ~/.ai-core 子路徑，可重複（例 tasks/{卡}）；預設不給")
        ap.add_argument("prompt", nargs="*")
        return cmd_run(ap.parse_args(rest))
    if sub == "status":
        ap.add_argument("job", nargs="?")
        ap.add_argument("--limit", type=int, default=10)
        return cmd_status(ap.parse_args(rest))
    if sub in ("result", "cancel"):
        ap.add_argument("job")
        return (cmd_result if sub == "result" else cmd_cancel)(ap.parse_args(rest))
    ap.add_argument("--provider", choices=("agy", "codex"), default="agy")
    return cmd_setup(ap.parse_args(rest))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
