#!/usr/bin/env python3
"""
prod_share.py — prod-mode 機械段（SSOT＝../SKILL.md、../references/prod-mode.formula.md）
  status       唯讀：分支／模式／本機角色／例外清單解析／仍被追蹤的例外檔／退出進度
  mode         唯讀：{branch, mode, auto, host_role}（session_views／h7 用）
  host         唯讀查本機角色；--set dev|prod --apply 寫回 prod-share.yaml hosts
  add          --task/--session/--path 加一筆 share（去重）；--apply 才寫
  sync         prod 分支上把清單內「未追蹤但存在」的檔 git add -f；--apply 才做
  guard        squash-release 擋門：來源分支仍追蹤 ignore 例外檔 → exit 3
  filter-tree  COMMIT [--base main] → 印出濾掉 ignore 例外檔後的 tree（逐段過濾，防例外檔進 main 歷史）
  on           dev／main → 開 prod（零觸碰）→ sync → commit → push -u；--apply 才做
  off          依 git 實況判斷第 1／2 步：解除例外追蹤 → （你 squash＋push main）→ 回 dev、刪本機 prod；遠端 prod 需 --delete-remote
  adopt        唯讀：盤點目前被追蹤的 ignore 檔，依實體分組草擬 share（首次收編用）
  turn-sync    --acs-dir D --phase pre|post：pre＝只安全 pull（不 stash、不推；overlap 才暫時 commit 本卡、拉下後撤回）；
               post＝手動用：commit＋push 該 ACS，流程不呼叫（提交入口＝session_views.py prod-sync，CommitTimingLaw）
               pre／handoff 另安全 pull SESSION.md related_repos 的 prod（prod_related.py）
判定只看 git 實況（分支＋追蹤清單），不另存模式旗標（r03）。所有改動型子命令預設 dry-run。
"""
import argparse
import fnmatch
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

CONFIG_REL = ".ai-core/config/prod-share.yaml"
PROD = "prod"
GIT_ENV = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
# SecretHygiene 檔名規則（同 ~/.ai-core/.gitignore）：share 永遠帶不走
SECRET_GLOBS = ["**/.env", "**/*.local*", "**/* API Key.md", "**/* Token.md", "**/* Password.md",
                "**/* Account.md", "**/*recoverycode.md", "**/site_config.json"]
TEMPLATE = """# prod-share.yaml —— prod 模式例外清單（各分支都追蹤；只有 prod 分支會執行 git add -f）
# SSOT：.claude/skills/prod-mode/references/prod-mode.formula.md
hosts: {}            # 主機名稱 → dev｜prod（首次在該機進場時寫入）
share: []            # - task: {slug} [only: [references/]]｜- session: {acs}｜- path: {glob}；可加 reason、added
deny: []             # 永遠勝過 share；另疊加 SecretHygiene 檔名規則
"""


class ProdError(RuntimeError):
    pass


LOCK_RE = re.compile(r"Unable to create '[^']*\.lock'|index\.lock|\.lock': File exists|cannot lock ref", re.I)
LOCK_WAITS = (0.3, 0.6, 1, 1.5, 2, 3, 4, 5, 6, 8)   # 合計約 31 秒


def _run(cmd, **kw):
    """LockRetryLaw（261112 個人中心交辦）：git 撞 .git/index.lock／ref 鎖（他窗同時跑 git，常見於中心派送×子卡收尾）
    → 退避重試，不把鎖衝突當失敗丟給使用者；非鎖錯誤立即回傳。"""
    import time
    kw.setdefault("env", GIT_ENV)
    if kw.get("text"):   # 261127 正式機：hook stderr 非 UTF-8 時解碼崩潰 → 一律 utf-8＋replace，hook 訊息原樣回報
        kw.setdefault("encoding", "utf-8")
        kw.setdefault("errors", "replace")
    for w in LOCK_WAITS + (None,):
        p = subprocess.run(cmd, **kw)
        err = p.stderr if isinstance(p.stderr, str) else ""
        if p.returncode == 0 or w is None or not LOCK_RE.search(err or ""):
            return p
        time.sleep(w)
    return p


def git(repo, *args, check=True, env=None, inp=None):
    p = _run(["git", "-C", str(repo), *args], capture_output=True, text=True,
             env=env or GIT_ENV, input=inp, timeout=300)
    if check and p.returncode != 0:
        raise ProdError("git %s 失敗：%s" % (" ".join(args), (p.stderr or p.stdout).strip()[:400]))
    return p.stdout.strip() if p.returncode == 0 else None


def repo_root(path):
    r = git(path or ".", "rev-parse", "--show-toplevel", check=False)
    if not r:
        raise ProdError("不是 git repo：%s" % (path or os.getcwd()))
    return Path(r)


def branch(repo):
    return git(repo, "rev-parse", "--abbrev-ref", "HEAD", check=False)


def ref_ok(repo, ref):
    return git(repo, "rev-parse", "--verify", "-q", ref + "^{commit}", check=False) is not None


def tree_of(repo, ref):
    return git(repo, "rev-parse", ref + "^{tree}")


# ---------------------------------------------------------------- config

def load_yaml(path):
    import yaml
    try:
        d = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        return None
    if not isinstance(d, dict):
        raise ProdError("%s 不是 mapping" % path)
    d.setdefault("hosts", {})
    d.setdefault("share", [])
    d.setdefault("deny", [])
    d["hosts"] = d["hosts"] or {}
    d["share"] = d["share"] or []
    d["deny"] = d["deny"] or []
    return d


def save_yaml(path, d):
    import yaml
    head = TEMPLATE.split("hosts:")[0]
    body = yaml.safe_dump({"hosts": d.get("hosts") or {}, "share": d.get("share") or [], "deny": d.get("deny") or []},
                          allow_unicode=True, sort_keys=False, default_flow_style=False)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(head + body, encoding="utf-8")


def config(repo):
    return load_yaml(Path(repo) / CONFIG_REL)


def prod_auto(repo):
    """session.json prod.auto（預設 true）：~/.ai-core 為底、repo 的 .ai-core 覆寫；只影響一般版進場是否問／套 prod。"""
    val = True
    for root in (Path.home() / ".ai-core", Path(repo) / ".ai-core"):
        for name in ("session.json", "session.local.json"):
            try:
                d = json.loads(next((q for q in (root / "personas" / "fos" / ("secrets" if name.endswith(".local.json") else "ledgers") / name, root / "config" / name) if q.is_file()), root / "config" / name).read_text(encoding="utf-8"))  # ConfigRelocateLaw P4
                if isinstance(d.get("prod"), dict) and "auto" in d["prod"]:
                    val = bool(d["prod"]["auto"])
            except (OSError, ValueError):
                continue
    return val


def host_role(repo, override=None):
    """HostResolve：--host ＞ prod-share.yaml hosts[hostname] ＞ None（由 skill 問使用者一次後 host --set 寫回）。"""
    if override in ("dev", "prod"):
        return override, "flag"
    cfg = config(repo) or {}
    r = (cfg.get("hosts") or {}).get(socket.gethostname())
    return (r, "hosts") if r in ("dev", "prod") else (None, "unknown")


# ---------------------------------------------------------------- resolve

def _match(rel, pats):
    for p in pats:
        p = p.rstrip("/")
        if fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(rel, p + "/*") or rel == p:
            return True
        if p.startswith("**/") and (fnmatch.fnmatch(rel, p[3:]) or fnmatch.fnmatch(os.path.basename(rel), p[3:])):
            return True
    return False


def _files_under(repo, rel):
    p = Path(repo) / rel
    if p.is_file():
        return [rel]
    out = []
    for d, _, fs in os.walk(p):
        for f in fs:
            out.append((Path(d) / f).relative_to(repo).as_posix())
    return out


def _entity_dirs(repo, e):
    ai = Path(repo) / ".ai-core"
    if "task" in e:
        s = e["task"]
        c = [ai / "tasks" / s] + sorted((ai / "tasks" / "archived").glob("*/%s" % s))
    elif "session" in e:
        s = e["session"]
        c = [ai / "sessions" / s, ai / "sessions" / "archived" / s]
    elif "path" in e:
        return sorted({p.relative_to(repo).as_posix() for p in Path(repo).glob(e["path"].rstrip("/"))})
    else:
        return []
    return [p.relative_to(repo).as_posix() for p in c if p.exists()]


def resolve(repo, cfg=None):
    """Resolve(share)=⋃ entity→現存檔 ∖ deny ∖ SecretHygiene；未命中實體 → missing（warn 不報錯，可能已刪）。"""
    cfg = cfg if cfg is not None else (config(repo) or {"share": [], "deny": []})
    deny = list(cfg.get("deny") or []) + SECRET_GLOBS
    files, missing, denied = [], [], []
    for e in cfg.get("share") or []:
        if not isinstance(e, dict):
            continue
        roots = _entity_dirs(repo, e)
        if not roots:
            missing.append(e)
            continue
        only = e.get("only")
        for r in roots:
            subs = [r + "/" + o.rstrip("/") for o in only] if (only and Path(repo, r).is_dir()) else [r]
            for s in subs:
                if not Path(repo, s).exists():
                    continue
                for f in _files_under(repo, s):
                    (denied if _match(f, deny) else files).append(f)
    return {"files": sorted(set(files)), "missing": missing, "denied": sorted(set(denied))}


def _check_ignored(repo, paths):
    if not paths:
        return set()
    p = _run(["git", "-C", str(repo), "check-ignore", "--no-index", "--stdin", "-z"], input="\0".join(paths) + "\0",
                       capture_output=True, text=True, env=GIT_ENV, timeout=300)   # -z：中文檔名不被 quotePath 轉義
    return {l for l in p.stdout.split("\0") if l}


def _tree_paths(repo, ref):
    out = git(repo, "ls-tree", "-r", "--name-only", "-z", ref, check=False)
    return [x for x in (out or "").split("\0") if x]


def tracked_exceptions(repo, ref="HEAD", base="main"):
    """仍被追蹤的例外檔＝ref 樹中被 .gitignore 命中、且 base（main）樹沒有的檔（main 本來就追蹤的不算）。"""
    paths = _tree_paths(repo, ref) if ref != "INDEX" else (git(repo, "ls-files", "-z") or "").split("\0")
    paths = [p for p in paths if p]
    base_set = set(_tree_paths(repo, base)) if ref_ok(repo, base) else set()
    return sorted(p for p in _check_ignored(repo, [p for p in paths if p not in base_set]))


def filter_tree(repo, commit, base="main"):
    """逐段過濾（I1 E2）：暫存 index read-tree → rm --cached -f 例外檔 → write-tree；無例外檔則原樹（IndexOnlyFilterLaw：舊段≠HEAD／工作區屬常態，-f 只動暫存 index）。"""
    drop = tracked_exceptions(repo, commit, base)
    if not drop:
        return tree_of(repo, commit), 0
    fd, idx = tempfile.mkstemp(prefix="prodshare-idx-")
    os.close(fd)
    os.unlink(idx)
    env = {**GIT_ENV, "GIT_INDEX_FILE": idx}
    try:
        git(repo, "read-tree", commit, env=env)
        git(repo, "rm", "--cached", "-f", "-q", "--ignore-unmatch", "--pathspec-from-file=-", "--pathspec-file-nul",
            env=env, inp="\0".join(drop))
        return git(repo, "write-tree", env=env), len(drop)
    finally:
        if os.path.exists(idx):
            os.unlink(idx)


# ---------------------------------------------------------------- state

def remote_has(repo, b):
    return ref_ok(repo, "origin/" + b)


def status(repo, host=None):
    b = branch(repo)
    cfg = config(repo)
    role, src = host_role(repo, host)
    out = {"repo": str(repo), "branch": b, "mode": "prod" if b == PROD else "dev", "auto": prod_auto(repo),
           "host": socket.gethostname(), "host_role": role, "host_source": src,
           "config": str(Path(repo) / CONFIG_REL), "config_exists": cfg is not None,
           "local_prod": ref_ok(repo, PROD), "origin_prod": remote_has(repo, PROD)}
    if cfg is not None:
        r = resolve(repo, cfg)
        out["share_files"] = len(r["files"])
        out["share_missing"] = r["missing"]
        out["share_denied"] = r["denied"]
    if b == PROD:
        base = "origin/main" if remote_has(repo, "main") else "main"
        tr = tracked_exceptions(repo, "INDEX", base)
        out["tracked_exceptions"] = len(tr)
        out["tracked_sample"] = tr[:10]
        out["exit_phase"] = exit_phase(repo, tr)
    return out


def exit_phase(repo, tracked=None):
    """r03：1＝仍有例外檔被追蹤；1.5＝已解除但 main 尚未收到；2＝tree(main)=tree(prod)。"""
    if tracked is None:
        tracked = tracked_exceptions(repo, "INDEX", "origin/main" if remote_has(repo, "main") else "main")
    if tracked:
        return 1
    return 2 if tree_of(repo, "main") == tree_of(repo, "HEAD") else 1.5


def clean_tracked(repo):
    return not git(repo, "status", "--porcelain", "--untracked-files=no", check=False)


def safe_switch(repo, target, to_ref, apply):
    """E5 零觸碰切換：branch -f target to_ref → symbolic-ref HEAD → reset -q；工作樹一個檔都不動。"""
    steps = ["git branch -f %s %s" % (target, to_ref) if branch(repo) != target else "(已在 %s)" % target,
             "git symbolic-ref HEAD refs/heads/%s" % target, "git reset -q"]
    if apply:
        if branch(repo) != target:
            git(repo, "branch", "-f", target, to_ref)
        git(repo, "symbolic-ref", "HEAD", "refs/heads/" + target)
        git(repo, "reset", "-q")
        if not clean_tracked(repo):
            raise ProdError("零觸碰切到 %s 後仍有差異（未動任何檔，請檢查）：\n%s"
                            % (target, git(repo, "status", "--short", "--untracked-files=no")))
    return steps


# ---------------------------------------------------------------- commands

def cmd_sync(repo, apply):
    if branch(repo) != PROD:
        return {"result": "skip", "note": "不在 prod 分支：清單只在 prod 執行"}
    r = resolve(repo)
    tracked = set((git(repo, "ls-files", "-z") or "").split("\0"))
    todo = [f for f in r["files"] if f not in tracked and not NOISE_RE.match(f)]
    if apply and todo:
        git(repo, "add", "-f", "--pathspec-from-file=-", "--pathspec-file-nul", inp="\0".join(todo))
    return {"result": "ok" if apply else "dry-run", "added": len(todo), "sample": todo[:10],
            "missing": r["missing"], "denied": r["denied"]}


def cmd_add(repo, kind, value, reason, only, apply):
    p = Path(repo) / CONFIG_REL
    cfg = load_yaml(p) or {"hosts": {}, "share": [], "deny": []}
    if any(isinstance(e, dict) and e.get(kind) == value for e in cfg["share"]):
        return {"result": "noop", "note": "已在清單"}
    import datetime as dt
    e = {kind: value}
    if only:
        e["only"] = only
    if reason:
        e["reason"] = reason
    e["added"] = dt.date.today().isoformat()
    cfg["share"].append(e)
    if apply:
        save_yaml(p, cfg)
    return {"result": "ok" if apply else "dry-run", "entry": e, "config": str(p)}


def cmd_host_set(repo, role, apply):
    p = Path(repo) / CONFIG_REL
    cfg = load_yaml(p) or {"hosts": {}, "share": [], "deny": []}
    cfg["hosts"][socket.gethostname()] = role
    if apply:
        save_yaml(p, cfg)
    return {"result": "ok" if apply else "dry-run", "host": socket.gethostname(), "role": role, "config": str(p)}


def cmd_on(repo, apply, push=True):
    b = branch(repo)
    lines = []
    if b == PROD:
        return {"result": "noop", "lines": ["已在 prod 分支（prod 模式中）"]}
    out = _cmd_on(repo, apply, push)
    chk = linear_check(repo, b)
    out["check"] = chk
    out["lines"] = chk["lines"] + out["lines"]
    return out


def _cmd_on(repo, apply, push=True):
    b = branch(repo)
    lines = []
    if remote_has(repo, "main"):
        git(repo, "fetch", "-q", "origin", check=False)
    if ref_ok(repo, PROD) or remote_has(repo, PROD):
        return {"result": "blocked", "lines": ["上一輪 prod 尚未退出（本機或遠端仍有 prod 分支）",
                                                "下一步：git switch prod 後 /prod-mode off，或確認後手動刪除舊 prod"]}
    if b not in ("dev", "main"):
        return {"result": "blocked", "lines": ["目前在 %s：請先回 dev 再開 prod" % b]}
    if not clean_tracked(repo):
        return {"result": "blocked", "lines": ["工作區有未提交改動：先 /git-commit"]}
    if b == "dev" and tree_of(repo, "dev") != tree_of(repo, "main"):
        n = git(repo, "rev-list", "--count", "main..dev")
        return {"result": "need_release", "lines": ["dev 還有 %s 筆沒進 main" % n,
                                                     "下一步：你跑 /squash-release ＋ git push origin main，再重跑 /prod-mode on"]}
    if remote_has(repo, "main") and git(repo, "rev-parse", "main") != git(repo, "rev-parse", "origin/main"):
        return {"result": "need_push", "lines": ["main 與 origin/main 不一致", "下一步：你 git push origin main，再重跑 /prod-mode on"]}
    lines.append("prod 進入：從 main 開 prod（零觸碰，不動工作區）")
    steps = safe_switch(repo, PROD, "main", False)
    cfgp = Path(repo) / CONFIG_REL
    created = not cfgp.is_file()
    if apply:
        ensure_linear(repo)
        git(repo, "branch", PROD, "main")
        git(repo, "symbolic-ref", "HEAD", "refs/heads/" + PROD)
        git(repo, "reset", "-q")
        if created:
            save_yaml(cfgp, {"hosts": {socket.gethostname(): "dev"}, "share": [], "deny": []})
            git(repo, "add", CONFIG_REL)
        s = cmd_sync(repo, True)
        if created or s["added"]:
            c = _run(["git", "-C", str(repo), "commit", "-q", "-m",
                      "update: enter prod mode and share %d exception files" % s["added"]],
                     capture_output=True, text=True, timeout=300)
            if c.returncode != 0:   # 261127：commit 被 pre-commit（gitleaks）擋 → 停，不 push
                return {"result": "commit_failed", "lines": lines + [
                    "commit 失敗（未 push，遠端 prod 未動）：", (c.stderr or c.stdout or "").strip()[:2000],
                    "下一步：修正 hook 指出的問題（如補 .gitleaksignore 指紋）後 git commit，再 git push -u origin prod"]}
        if push and git(repo, "remote", check=False):
            git(repo, "push", "-q", "-u", "origin", PROD)
        lines.append("已開 prod、帶上例外檔 %d 個%s" % (s["added"], "、已推上 origin/prod" if push else ""))
    else:
        s = cmd_sync_preview(repo)
        lines.append("（預覽）將執行：git branch prod main；%s；例外檔 %d 個 git add -f；commit；push -u origin prod"
                     % ("；".join(steps[1:]), s))
    lines.append("下一步：到正式機 git fetch && git switch prod，再 /session-prod-develop {acs}")
    return {"result": "ok" if apply else "dry-run", "lines": lines, "config_created": created}


def cmd_sync_preview(repo):
    return len(resolve(repo)["files"])


def _cmd_off(repo, apply, host=None, delete_remote=False, push=True):
    b = branch(repo)
    role, _ = host_role(repo, host)
    has_origin = bool(git(repo, "remote", check=False))
    if has_origin:
        git(repo, "fetch", "-q", "--prune", "origin", check=False)
    if role == "prod":   # 正式機端：不 pull（E4：拉到解除追蹤 commit 會刪本機檔），只 fetch＋零觸碰切 main
        if b != PROD:
            return {"result": "noop", "lines": ["正式機不在 prod 分支，無需退出"]}
        to = "origin/main" if remote_has(repo, "main") else "main"
        ft, n = filter_tree(repo, "HEAD", to)
        if ft != tree_of(repo, to):
            return {"result": "wait", "lines": ["prod 退出（正式機）：main 還沒收到這台的最新內容",
                                                "下一步：開發機完成 /prod-mode off 第 1/2 步並 squash＋push main 後再來"]}
        lines = ["prod 退出（正式機）：零觸碰切回 main，本機例外檔 %d 個保留為未追蹤" % n]
        safe_switch(repo, "main", to, apply)
        if apply:
            git(repo, "branch", "-D", PROD, check=False)
        lines.append("下一步：無（正式機已在 main）" if apply else "（預覽）加 --apply 執行")
        return {"result": "ok" if apply else "dry-run", "lines": lines}
    if b != PROD:
        if remote_has(repo, PROD) and not ref_ok(repo, PROD):
            if apply and delete_remote:
                git(repo, "push", "-q", "origin", "--delete", PROD)
                return {"result": "ok", "lines": ["prod 退出 第 2/2 步：遠端 prod 已刪", "下一步：無（已回 dev）"]}
            return {"result": "ask_delete_remote", "lines": ["prod 退出 第 2/2 步：只剩遠端 prod 未刪",
                                                             "下一步：確認後 /prod-mode off --delete-remote"]}
        return {"result": "noop", "lines": ["不在 prod 模式（目前 %s）" % b]}
    base = "origin/main" if remote_has(repo, "main") else "main"
    tracked = tracked_exceptions(repo, "INDEX", base)
    phase = exit_phase(repo, tracked)
    if phase == 1:
        lines = ["prod 退出 第 1/2 步：解除例外追蹤並推上 prod（本機檔保留）"]
        if not clean_tracked(repo):
            return {"result": "blocked", "lines": lines + ["工作區有未提交改動：先 /git-commit 再重跑"]}
        if apply:
            if has_origin and remote_has(repo, PROD):
                git(repo, "pull", "-q", "--rebase", "origin", PROD)
                tracked = tracked_exceptions(repo, "INDEX", base)
            git(repo, "rm", "-r", "--cached", "-q", "--pathspec-from-file=-", "--pathspec-file-nul", inp="\0".join(tracked))
            git(repo, "commit", "-q", "-m", "update: exit prod mode untrack %d shared exception files" % len(tracked))
            if push and has_origin:
                git(repo, "push", "-q", "origin", PROD)
            lines.append("已解除 %d 個例外檔追蹤%s" % (len(tracked), "並推上 origin/prod" if push and has_origin else ""))
        else:
            lines.append("（預覽）將解除 %d 個：%s…；加 --apply 執行" % (len(tracked), "、".join(tracked[:5])))
        lines.append("下一步：你跑 /squash-release（來源自動＝prod）＋ git push origin main，再重跑 /prod-mode off")
        return {"result": "ok" if apply else "dry-run", "phase": 1, "untracked": len(tracked), "lines": lines}
    if phase == 1.5:
        return {"result": "wait", "phase": 1.5, "lines": [
            "prod 退出 第 1/2 步已完成：例外檔都已解除追蹤，但 main 還沒收到 prod 的內容（不動任何東西）",
            "下一步：你跑 /squash-release ＋ git push origin main，再重跑 /prod-mode off"]}
    if has_origin and remote_has(repo, "main") and git(repo, "rev-parse", "main") != git(repo, "rev-parse", "origin/main"):
        return {"result": "wait", "phase": 1.5, "lines": ["prod 退出 第 1/2 步已完成：main 已壓縮但還沒推上去",
                                                          "下一步：你 git push origin main，再重跑 /prod-mode off"]}
    lines = ["prod 退出 第 2/2 步：回到 dev 並刪除 prod"]
    steps = safe_switch(repo, "dev", "main", apply)
    if apply:
        git(repo, "branch", "-D", PROD)
        lines.append("已切到 dev（＝main）、刪本機 prod")
        if delete_remote and remote_has(repo, PROD):
            git(repo, "push", "-q", "origin", "--delete", PROD)
            lines.append("已刪遠端 prod")
            lines.append("下一步：無（已回 dev）")
        elif remote_has(repo, PROD):
            lines.append("下一步：確認正式機也已退出後 /prod-mode off --delete-remote 刪遠端 prod")
        else:
            lines.append("下一步：無（已回 dev）")
    else:
        lines.append("（預覽）%s；git branch -D prod%s；加 --apply 執行"
                     % ("；".join(steps), "；（--delete-remote 才刪遠端）" if remote_has(repo, PROD) else ""))
    return {"result": "ok" if apply else "dry-run", "phase": 2, "lines": lines}


def _related_mod():
    import importlib.util
    spec = importlib.util.spec_from_file_location("prod_related", Path(__file__).with_name("prod_related.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _gate():
    import importlib.util
    spec = importlib.util.spec_from_file_location("prod_gate", Path(__file__).with_name("prod_gate.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def ensure_linear(repo):
    return _gate().ensure_linear(repo)


def linear_check(repo, src=None, base="main", extra=()):
    return _gate().linear_check(repo, src, base, extra)


def cmd_off(repo, apply, host=None, delete_remote=False, push=True, unlink_related=False):
    return _gate().cmd_off(repo, apply, host, delete_remote, push, unlink_related)


def cmd_adopt(repo):
    base = "origin/main" if remote_has(repo, "main") else "main"
    tr = tracked_exceptions(repo, "INDEX", base)
    groups = {}
    for f in tr:
        parts = f.split("/")
        if f.startswith(".ai-core/tasks/archived/") and len(parts) > 4:
            k = ("task", parts[4])
        elif f.startswith(".ai-core/tasks/") and len(parts) > 3:
            k = ("task", parts[2])
        elif f.startswith(".ai-core/sessions/archived/") and len(parts) > 4:
            k = ("session", parts[3])
        elif f.startswith(".ai-core/sessions/") and len(parts) > 3:
            k = ("session", parts[2])
        else:
            k = ("path", "/".join(parts[:-1]) + "/" if len(parts) > 1 else f)
        groups.setdefault(k, []).append(f)
    draft = [{kk: v, "files": len(fs)} for (kk, v), fs in sorted(groups.items(), key=lambda x: -len(x[1]))]
    return {"result": "dry-run", "branch": branch(repo), "tracked_exceptions": len(tr), "groups": len(draft), "draft_share": draft}


# ---------------------------------------------------------------- EnterCommitLaw
# 使用者回饋（未批 --autostash）。
# 推翻 TurnNo 的「取號前 pull --rebase --autostash」：autostash 中斷會留下半套 rebase＋暫存（甲廠卡 turn 021 實況），
# 改為 本卡異動 commit → 安全 pull（不 stash、不碰別卡檔）→ push；別卡／歸屬不明的未提交檔一律不收、只列出。
FOREIGN_SHOW = 10


def _git_op_in_progress(repo):
    """未完成的 rebase／merge／cherry-pick → 名稱；無 → None。"""
    for name, rel in (("rebase", "rebase-merge"), ("rebase", "rebase-apply"), ("merge", "MERGE_HEAD"),
                      ("cherry-pick", "CHERRY_PICK_HEAD")):
        gp = git(repo, "rev-parse", "--git-path", rel, check=False)
        if gp and (Path(repo) / gp if not os.path.isabs(gp) else Path(gp)).exists():
            return name
    return None


def _dirty(repo):
    """git status（不含 ignored）→ [(XY, path)]；改名取新路徑。"""
    out = _run(["git", "-C", str(repo), "status", "--porcelain=v1", "-z", "--untracked-files=all"],
                         capture_output=True, text=True, env=GIT_ENV, timeout=120).stdout
    parts, rows, i = out.split("\0"), [], 0
    while i < len(parts):
        e = parts[i]
        if len(e) > 3:
            rows.append((e[:2], e[3:]))
            if e[0] in "RC":
                i += 1   # -z 下改名來源路徑另佔一欄
        i += 1
    return rows


def _session_task(acs_dir):
    try:
        import re
        md = (Path(acs_dir) / "SESSION.md").read_text(encoding="utf-8")
        m = re.search(r'(?m)^task:\s*"?([^"\n#]*)"?\s*(#.*)?$', md)
        return (m.group(1).strip() if m else "") or None
    except OSError:
        return None


def own_scope(repo, acs_dir):
    """本卡可歸屬的路徑前綴：本 ACS 目錄 ＋ 綁定 task 目錄（僅當沒有其他未封存 ACS 綁同一 task）。
    → (prefixes, note)；task 被多卡共用 → 不收 task 目錄（歸屬不明），note 說明。"""
    repo = Path(repo).resolve()
    acs = Path(acs_dir).resolve()
    pre = [acs.relative_to(repo).as_posix() + "/"]
    task = _session_task(acs)
    if not task:
        return pre, None
    others = []
    for sm in (repo / ".ai-core" / "sessions").glob("*/SESSION.md"):
        if sm.parent.resolve() != acs and _session_task(sm.parent) == task:
            others.append(sm.parent.name)
    if others:
        return pre, "task %s 另有 %d 張卡綁定（%s）：task 目錄歸屬不明，不收" % (task, len(others), "、".join(sorted(others)[:3]))
    return pre + [".ai-core/tasks/%s/" % task], None


def classify_dirty(repo, acs_dir):
    pre, note = own_scope(repo, acs_dir)
    own, foreign = [], []
    for xy, path in _dirty(repo):
        (own if any(path.startswith(p) for p in pre) else foreign).append(path)
    return own, foreign, pre, note


def commit_own(repo, acs_dir, msg):
    """只 commit 本卡檔（commit --only，不碰 index 裡別卡已暫存的內容）→ 新 commit sha｜None。"""
    own, foreign, pre, note = classify_dirty(repo, acs_dir)
    acs_rel = pre[0].rstrip("/")
    git(repo, "add", "-f", "-A", "--", acs_rel)          # ACS 目錄同 post：prod 上可能被 ignore，需 -f
    rest = [p for p in own if not p.startswith(pre[0])]
    if rest:
        git(repo, "add", "-f", "-A", "--", *rest)         # task 目錄：只收 status 列出的確切檔（-f 不擴及其他 ignored 檔）
    paths = [acs_rel] + rest
    drop_noise(repo, paths)
    if not git(repo, "diff", "--cached", "--name-only", "--", *paths, check=False):
        return None, own, foreign, note
    commit_scoped(repo, paths, ["-m", msg])
    return git(repo, "rev-parse", "--short", "HEAD"), own, foreign, note


CARD_MERGE_RE = re.compile(r"^\.ai-core/sessions/[^/]+/(SESSION\.md|.*\.ndjson|.*\.jsonl)$")
LIST_KEYS = ("claude_session_ids",)


def _blob(repo, ref, path):
    r = _run(["git", "-C", str(repo), "show", "%s:%s" % (ref, path)], capture_output=True, text=True, env=GIT_ENV)
    return r.stdout if r.returncode == 0 else None


sys.path.insert(0, str(Path(__file__).resolve().parent)); from prod_cardmerge import _fm_split, _fm_fields, _list_union, _merge_session_md, _merge_lines  # noqa: E402,F401


def _resolve_card(repo, path, base_ref, ours_ref, theirs_ref):
    """本卡狀態檔衝突的機械合併 → 合併後全文｜None（不認得或無法安全合併）。"""
    base, ours, theirs = (_blob(repo, r, path) for r in (base_ref, ours_ref, theirs_ref))
    if ours is None or theirs is None:
        return None
    if path.endswith("SESSION.md"):
        return _merge_session_md(base, ours, theirs)
    return _merge_lines(base, ours, theirs)


def _merge_tree(repo, ours, theirs, base=None):
    """merge-tree，衝突只落在本卡狀態檔（SESSION.md／*.ndjson）→ 逐檔機械合併後回 tree｜None。
    CardMergeLaw（261113 正式機 227：認領寫進 SESSION.md 與遠端同檔撞，重放失敗要人工暫存解衝突）。"""
    cmd = ["git", "-C", str(repo), "merge-tree", "--write-tree", "--name-only", "--no-messages"]
    if base:
        cmd += ["--merge-base", base]
    r = _run(cmd + [ours, theirs], capture_output=True, text=True, env=GIT_ENV)
    lines = r.stdout.splitlines()
    if r.returncode == 0:
        return lines[0]
    if r.returncode != 1 or not lines:
        return None
    paths = [l for l in lines[1:] if l]
    if not paths or not all(CARD_MERGE_RE.match(p) for p in paths):
        return None
    mb = base or git(repo, "merge-base", ours, theirs, check=False)
    fd, idx = tempfile.mkstemp(prefix="ps-idx-")
    os.close(fd)
    env = {**GIT_ENV, "GIT_INDEX_FILE": idx}
    try:
        _run(["git", "-C", str(repo), "read-tree", lines[0]], env=env, check=True, capture_output=True)
        for pth in paths:
            merged = _resolve_card(repo, pth, mb, ours, theirs)
            if merged is None:
                return None
            oid = git(repo, "hash-object", "-w", "--stdin", inp=merged)
            _run(["git", "-C", str(repo), "update-index", "--cacheinfo", "100644,%s,%s" % (oid, pth)], env=env, check=True,
                 capture_output=True)
        return _run(["git", "-C", str(repo), "write-tree"], env=env, capture_output=True, text=True, check=True).stdout.strip()
    finally:
        os.unlink(idx)


def _replay(repo, up):
    """記憶體內 rebase：本地 commit（up..HEAD）逐一以 merge-tree 重放到 up 上 → 新 HEAD sha｜(None, 原因)。
    不碰工作區與 index；LinearLaw（261114 使用者：歷史只能一條線，不要先分岔再 merge 回來）→ 恆線性重放，
    本地若有舊 merge commit 只重放其非 merge 的 commit（同 git rebase 預設），絕不產生 merge commit。
    衝突只在本卡狀態檔 → CardMergeLaw 機械合併（前言欄位級／紀錄行聯集），其餘衝突照舊退回。"""
    env = dict(GIT_ENV)
    base = git(repo, "rev-parse", up)
    for c in (git(repo, "rev-list", "--reverse", "--no-merges", "%s..HEAD" % up, check=False) or "").split():
        tree = _merge_tree(repo, c, base, base=c + "^")
        if not tree:
            return None, "conflict"
        fmt = git(repo, "log", "-1", "--format=%an%x00%ae%x00%aI%x00%B", c).split("\0", 3)
        cenv = {**env, "GIT_AUTHOR_NAME": fmt[0], "GIT_AUTHOR_EMAIL": fmt[1], "GIT_AUTHOR_DATE": fmt[2]}
        base = git(repo, "commit-tree", tree, "-p", base, "-m", fmt[3].strip() or "sync", env=cenv)
    return base, None


def safe_pull(repo, remote="origin", br=PROD):
    """不 stash 的 pull（EnterCommitLaw）：fetch → 已含遠端＝noop｜否則本地 commit 記憶體內重放到遠端之上
    → read-tree -m -u 兩樹切換（同 checkout：別卡已暫存／未暫存／未追蹤檔原樣保留）→ 移動分支。
    別卡未提交檔與遠端改到同一檔／本地 commit 與遠端衝突 → 什麼都不動、回報原因，不留半套 rebase。"""
    op = _git_op_in_progress(repo)
    if op:
        return {"result": "pull_failed", "reason": "%s_in_progress" % op,
                "note": "repo 有未完成的 %s（可能是舊的 autostash 中斷留下）：不動它，請人工處理後再進場" % op}
    ensure_linear(repo)
    r = _run(["git", "-C", str(repo), "fetch", "-q", remote, br], capture_output=True, text=True, env=GIT_ENV, timeout=300)
    if r.returncode != 0:
        return {"result": "pull_failed", "reason": "fetch", "note": (r.stderr or "").strip()[:300]}
    up = "%s/%s" % (remote, br)
    if _run(["git", "-C", str(repo), "merge-base", "--is-ancestor", up, "HEAD"], env=GIT_ENV).returncode == 0:
        return {"result": "ok", "how": "up_to_date"}
    old = git(repo, "rev-parse", "HEAD")
    ahead = int(git(repo, "rev-list", "--count", "%s..HEAD" % up, check=False) or 0)
    new, why = _replay(repo, up)
    if not new:
        return {"result": "pull_failed", "reason": why, "how": "replay",
                "note": "本卡 commit 與遠端改到同一段，已退回原狀（本卡 commit 仍在本機），請人工合併"}
    r = _run(["git", "-C", str(repo), "read-tree", "-m", "-u", old, new], capture_output=True, text=True, env=GIT_ENV, timeout=300)
    if r.returncode != 0:
        return {"result": "pull_failed", "reason": "overlap", "how": "replay",
                "note": "別卡未提交檔與遠端改到同一檔，未動任何檔：" + (r.stderr or "").strip()[:260]}
    git(repo, "update-ref", "-m", "turn-sync: pull %s (replay %d)" % (up, ahead), "HEAD", new, old)
    return {"result": "ok", "how": "ff" if ahead == 0 else "replay"}


def _attach_related(out, repo, acs_dir):
    """RelatedReposLaw（261113）：關聯 repo 安全 pull，結果掛 out["related"]；實作在 prod_related.py。"""
    m = _related_mod()
    out.update(m.pull_related(repo, acs_dir, safe_pull=safe_pull, branch=branch, remote_has=remote_has, prod=PROD))


def _push(repo):
    r = _run(["git", "-C", str(repo), "push", "-q", "origin", PROD], capture_output=True, text=True, env=GIT_ENV, timeout=300)
    return r


def _pre_sync(repo, acs_dir, apply, msg, has_origin):
    """PullFirstLaw（修 EnterCommitLaw）：進場／取號前只拉不推、不 commit；
    只有本卡未提交檔與遠端改到同一檔（overlap）才暫時 commit 本卡、重拉後立即撤回，不留 commit。"""
    own, foreign, _, note = classify_dirty(repo, acs_dir)
    out = {"own": len(own), "foreign": foreign[:FOREIGN_SHOW], "foreign_count": len(foreign), "scope_note": note,
           "committed": None, "pushed": False}
    if not apply:
        out["result"] = "dry-run" if has_origin else "skip"
        return out
    op = _git_op_in_progress(repo)
    if op:
        out.update(result="pull_failed", reason="%s_in_progress" % op,
                   note="repo 有未完成的 %s（可能是舊的 autostash 中斷留下）：不 commit、不 pull，請人工處理" % op)
        return out
    out["result"] = "ok"
    _attach_related(out, repo, acs_dir)
    if not has_origin:
        return out
    pr = safe_pull(repo)
    if pr["result"] != "ok" and pr.get("reason") == "overlap" and own:
        # CommitTimingLaw（261116 實測 3710cbd）：撞同檔仍要拉最新但不留 commit——暫時 commit→pull→立即 soft 撤回
        tmp_msg = "tmp: pre-sync %s" % Path(acs_dir).name
        sha = commit_own(repo, acs_dir, tmp_msg)[0]
        pr = safe_pull(repo)
        out["committed"] = _undo_tmp_commit(repo, tmp_msg) if sha else None
    out.update({k: v for k, v in pr.items() if k != "result"})
    if pr["result"] != "ok":
        out["result"] = "pull_failed"
    return out


def _undo_tmp_commit(repo, tmp_msg):
    """HEAD＝暫時 commit → soft 撤回＋只取消暫存本卡檔（他卡已暫存不動）→ None；HEAD 不是 → 回 sha（下次 prod-sync 併推）。"""
    if (git(repo, "log", "-1", "--format=%s", check=False) or "") != tmp_msg:
        return git(repo, "rev-parse", "--short", "HEAD")
    files = (git(repo, "show", "--name-only", "--format=", "HEAD", check=False) or "").split()
    git(repo, "reset", "-q", "--soft", "HEAD~1")
    _ = git(repo, "reset", "-q", "HEAD", "--", *files) if files else None
    return None


def cmd_turn_sync(repo, acs_dir, phase, apply, msg=None):
    if branch(repo) != PROD:
        return {"result": "skip", "note": "不在 prod 分支"}
    has_origin = remote_has(repo, PROD)
    if phase == "pre":
        return _pre_sync(repo, acs_dir, apply, msg, has_origin)
    rel = Path(acs_dir).resolve().relative_to(Path(repo).resolve()).as_posix()
    if not apply:
        return {"result": "dry-run", "path": rel}
    add_scoped(repo, [rel])
    if not git(repo, "diff", "--cached", "--name-only", "--", rel, check=False):
        return {"result": "noop", "path": rel}
    commit_scoped(repo, [rel], ["-m", msg or "update: sync session %s" % Path(acs_dir).name])
    if not has_origin:
        return {"result": "ok", "pushed": False, "path": rel}
    r = _push(repo)
    if r.returncode != 0:   # 被拒 → 安全重拉（不 autostash）一次再推（P2）
        safe_pull(repo)
        r = _push(repo)
    return {"result": "ok" if r.returncode == 0 else "push_failed", "pushed": r.returncode == 0, "path": rel,
            "note": (r.stderr or "").strip()[:300]}


SESS_RE = re.compile(r"^\.ai-core/sessions/([0-9]{6}-(?:[0-9]{6}-)?[a-z0-9-]+)/")


sys.path.insert(0, str(Path(__file__).resolve().parent)) if str(Path(__file__).resolve().parent) not in sys.path else None
import prod_scope as _scope  # noqa: E402  PeerScope／NoiseUntrack（261119，SizeLaw 拆出）
_scope.bind(git, config, SECRET_GLOBS)
from prod_scope import _share_sessions, _is_prod_acs, NOISE_RE, add_scoped, commit_scoped, drop_noise  # noqa: E402,F401


def cmd_handoff(repo, acs_dir, apply, msg=None):
    """HandoffCleanLaw：交棒給對端機前
    → 本卡 Own（同 pre）＋其他 prod 模式 ACS 目錄的狀態檔（純 session 資料，逐卡 commit --only）一併 commit
    → 安全 pull → push 到 origin 無落後；剩下的未提交檔（程式碼／非 prod 卡／歸屬不明）不代收，列 left 給呼叫端
    → result: clean（無異動且已推齊）｜dirty（仍有 left）｜pull_failed｜push_failed｜skip（不在 prod）。"""
    if branch(repo) != PROD:
        return {"result": "skip", "note": "不在 prod 分支"}
    own, foreign, pre, note = classify_dirty(repo, acs_dir)
    # 其他 prod 卡：SESSION.md mode: prod ∪ prod-share 列名（ACS 目錄在 prod 上可能被 ignore，status 看不到新檔，不能只靠 _dirty）
    me = Path(acs_dir).resolve().name
    sd = Path(repo) / ".ai-core" / "sessions"
    peers = sorted(d.name for d in (sd.iterdir() if sd.is_dir() else []) if d.is_dir() and d.name != me
                   and SESS_RE.match(".ai-core/sessions/%s/" % d.name) and _is_prod_acs(repo, d.name))
    left = [p for p in foreign if not any(p.startswith(".ai-core/sessions/%s/" % a) for a in peers)]
    out = {"own": len(own), "peers": peers, "left": left[:FOREIGN_SHOW], "left_count": len(left), "scope_note": note}
    if not apply:
        out["result"] = "dry-run"
        return out
    op = _git_op_in_progress(repo)
    if op:
        out.update(result="pull_failed", reason="%s_in_progress" % op, note="repo 有未完成的 %s：不 commit、不 pull，請人工處理" % op)
        return out
    committed = []
    sha = commit_own(repo, acs_dir, msg or "update: sync session %s (handoff)" % Path(acs_dir).name)[0]
    if sha:
        committed.append(sha)
    synced = []
    for acs in peers:
        rel = ".ai-core/sessions/%s" % acs
        git(repo, "add", "-f", "-A", "--", rel)
        drop_noise(repo, [rel])
        if git(repo, "diff", "--cached", "--name-only", "--", rel, check=False):
            synced.append(acs)
            commit_scoped(repo, [rel], ["-m", "update: sync session %s (handoff)" % acs])
            committed.append(git(repo, "rev-parse", "--short", "HEAD"))
    out["committed"], out["peers_synced"] = committed, synced
    out["pushed"] = False
    _attach_related(out, repo, acs_dir)
    if remote_has(repo, PROD):
        pr = safe_pull(repo)
        if pr["result"] != "ok":
            out.update({k: v for k, v in pr.items() if k != "result"}, result="pull_failed")
            return out
        if git(repo, "rev-list", "--count", "origin/%s..HEAD" % PROD, check=False) not in (None, "0"):
            r = _push(repo)
            if r.returncode != 0:
                safe_pull(repo)
                r = _push(repo)
            out["pushed"] = r.returncode == 0
            if r.returncode != 0:
                out.update(result="push_failed", note=(r.stderr or "").strip()[:300])
                return out
    out["result"] = "dirty" if left else "clean"
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=None)
    ap.add_argument("--host", choices=["dev", "prod"], default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("mode")
    p = sub.add_parser("host"); p.add_argument("--set", choices=["dev", "prod"]); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("add")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--task"); g.add_argument("--session"); g.add_argument("--path")
    p.add_argument("--only", nargs="*"); p.add_argument("--reason"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("sync"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("guard"); p.add_argument("--src", default="HEAD"); p.add_argument("--base", default="main")
    p = sub.add_parser("filter-tree"); p.add_argument("commit"); p.add_argument("--base", default="main")
    p = sub.add_parser("on"); p.add_argument("--apply", action="store_true"); p.add_argument("--no-push", action="store_true")
    p = sub.add_parser("off"); p.add_argument("--apply", action="store_true"); p.add_argument("--delete-remote", action="store_true")
    p.add_argument("--unlink-related", action="store_true", help="自其他卡的 related_repos 移除本 repo（UnlinkGateLaw）")
    p.add_argument("--no-push", action="store_true"); p.add_argument("--host", dest="host_sub", choices=["dev", "prod"])
    sub.add_parser("adopt")
    p = sub.add_parser("turn-sync"); p.add_argument("--acs-dir", required=True); p.add_argument("--phase", choices=["pre", "post"], required=True)
    p.add_argument("--message"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("handoff", help="HandoffCleanLaw：交棒前 commit 本卡＋其他 prod 卡狀態檔→pull→push，列剩餘未提交檔")
    p.add_argument("--acs-dir", required=True); p.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    try:
        repo = repo_root(a.repo or (a.acs_dir if a.cmd in ("turn-sync", "handoff") else None))
        if a.cmd == "status":
            out = status(repo, a.host)
        elif a.cmd == "mode":
            b = branch(repo)
            role, src = host_role(repo, a.host)
            out = {"branch": b, "mode": "prod" if b == PROD else "dev", "auto": prod_auto(repo), "host_role": role,
                   "host_source": src, "host": socket.gethostname()}
        elif a.cmd == "host":
            out = cmd_host_set(repo, a.set, a.apply) if a.set else dict(zip(("role", "source"), host_role(repo, a.host)),
                                                                        host=socket.gethostname())
        elif a.cmd == "add":
            kind, val = next((k, v) for k, v in (("task", a.task), ("session", a.session), ("path", a.path)) if v)
            out = cmd_add(repo, kind, val, a.reason, a.only, a.apply)
        elif a.cmd == "sync":
            out = cmd_sync(repo, a.apply)
        elif a.cmd == "guard":
            tr = tracked_exceptions(repo, a.src, a.base)
            if tr:
                print(json.dumps({"result": "blocked", "tracked_exceptions": len(tr), "sample": tr[:10],
                                  "note": "例外檔仍被追蹤（prod 模式中），先 /prod-mode off 解除追蹤再壓縮合併"}, ensure_ascii=False))
                return 3
            out = {"result": "ok"}
        elif a.cmd == "filter-tree":
            t, n = filter_tree(repo, a.commit, a.base)
            print(t)
            print("filtered %d" % n, file=sys.stderr)
            return 0
        elif a.cmd == "on":
            out = cmd_on(repo, a.apply, push=not a.no_push)
        elif a.cmd == "off":
            out = cmd_off(repo, a.apply, a.host_sub or a.host, a.delete_remote, push=not a.no_push,
                          unlink_related=getattr(a, "unlink_related", False))
        elif a.cmd == "adopt":
            out = cmd_adopt(repo)
        elif a.cmd == "handoff":
            out = cmd_handoff(repo, a.acs_dir, a.apply)
        else:
            out = cmd_turn_sync(repo, a.acs_dir, a.phase, a.apply, a.message)
    except ProdError as e:
        print(json.dumps({"result": "error", "note": str(e)}, ensure_ascii=False))
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
