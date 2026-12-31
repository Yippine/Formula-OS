#!/usr/bin/env python3
"""prod_scope.py — prod-sync 收檔範圍（自 prod_share.py 拆出，SizeLaw）。
PeerScopeLaw（261119）：prod 卡＝mode: prod ∪ prod-share.yaml 列名；NoiseUntrackLaw（261119）：響鈴帳／卷軸快照不進版控。
SSOT＝../references/prod-mode.formula.md。"""
import re
from pathlib import Path


git = config = None   # 由 prod_share 載入時 bind（prod_share 可能經 spec_from_file_location 以別名載入，不可反向 import）
secret_globs = []


def bind(git_fn, config_fn, secret=()):
    global git, config, secret_globs
    git, config, secret_globs = git_fn, config_fn, list(secret)


def _share_sessions(repo):
    try:
        return {e.get("session") for e in (config(repo) or {}).get("share") or [] if isinstance(e, dict) and e.get("session")}
    except Exception:  # noqa: BLE001 — 清單壞掉不擋同步，只退回 mode: prod 判定
        return set()


def _is_prod_acs(repo, acs):
    """prod 卡＝SESSION.md mode: prod ∪ prod-share.yaml share 清單列名的卡（PeerScopeLaw 261119：phase2 規劃卡在清單內
    但 SESSION 未標 mode: prod → 舊判定漏收，帳本留在工作區擋換正式機）。"""
    if acs in _share_sessions(repo):
        return True
    try:
        t = (Path(repo) / ".ai-core" / "sessions" / acs / "SESSION.md").read_text(encoding="utf-8")
    except OSError:
        return False
    return bool(re.search(r"(?m)^mode:\s*prod\s*$", t.split("\n---", 1)[0]))


# NoiseUntrackLaw：.ai-core/sessions/ 本來就在 .gitignore，髒的來源是 prod 同步
# 以 `git add -f` 整個卡片目錄強收，把機器自動改寫的本機帳一起收進來（Demo-Platform 14 天 572 筆同步 commit 的主體）。
# 跨機要知道的（照收）：turns／plain／references、SESSION.md、SESSIONLIST.json、INBOX.marker、CALLBACKS.json、.session-check-offset。
# 本機雜訊（不收、已追蹤者停止追蹤）：響鈴帳 .notify-*、各種 *.lock、卷軸整組（SCROLL*、.SCROLL*、.scroll-snapshots/）
# ——卷軸是每台機器自己的閱讀畫面，可由 turns 重建（scroll render／rebuild），你的回覆另成 writer turn 跨機同步。
# DenyApplyLaw：h7 系統通知帳 notifications.ndjson 也是本機雜訊（去重編號被 gitleaks 誤判擋 commit）。
NOISE_RE = re.compile(r"^\.ai-core/sessions/[^/]+/(\.scroll-snapshots/.*|\.notify-[^/]*|[^/]*\.lock|\.?SCROLL[^/]*|notifications\.ndjson|\.session-check-offset|\.inbox-claims\.json(?:\.bad-.*)?)$")
NOISE_GLOBS = ("**/.scroll-snapshots/**", "**/.notify-*", "**/*.lock", "**/SCROLL*", "**/.SCROLL*", "**/notifications.ndjson", "**/.session-check-offset", "**/.inbox-claims.json", "**/.inbox-claims.json.bad-*")


def _deny_globs(repo):
    """DenyApplyLaw：prod-share.yaml deny ∪ SecretHygiene 檔名規則——不只 on 時，每次 prod-sync／handoff 收檔也套用。"""
    try:
        d = list((config(repo) or {}).get("deny") or [])
    except Exception:  # noqa: BLE001 — 清單壞掉不擋同步，只套機敏規則
        d = []
    return [g for g in d if isinstance(g, str)] + secret_globs


def _deny_hit(rel, pats):
    import fnmatch, os
    for p in pats:
        p = p.rstrip("/")
        if fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(rel, p + "/*") or rel == p:
            return True
        if p.startswith("**/") and (fnmatch.fnmatch(rel, p[3:]) or fnmatch.fnmatch(os.path.basename(rel), p[3:])):
            return True
    return False


def add_scoped(repo, paths):
    for p in paths:
        git(repo, "add", "-f", "-A", "--", p)
    return drop_noise(repo, paths)


def commit_scoped(repo, paths, opts):
    """只提交 paths 範圍。index 沒有範圍外的暫存 → 直接提交 index（雜訊檔的 staged 刪除才進得去；
    commit --only 會從工作區把剛移出 index 的檔加回來）；有範圍外暫存（你手動 add 的）→ 退回 --only 並排除雜訊檔。"""
    staged = (git(repo, "diff", "--cached", "--name-only", "-z", check=False) or "").split("\0")
    pre = [p.rstrip("/") for p in paths]
    outside = [f for f in staged if f and not any(f == p or f.startswith(p + "/") for p in pre)]
    if not outside:
        return git(repo, "commit", "-q", *opts)
    ex = [":(exclude,glob)%s/%s" % (p, g) for p in pre for g in NOISE_GLOBS] + [":(exclude,glob)%s" % g for g in _deny_globs(repo)]
    return git(repo, "commit", "-q", *opts, "--only", "--", *pre, *ex)


def drop_noise(repo, paths):
    """add -f 之後：把 paths 底下的雜訊檔移出 index（已追蹤者＝staged 刪除＝停止追蹤，檔案留在磁碟）→ 移出的清單。"""
    idx = (git(repo, "ls-files", "-z", "--", *paths, check=False) or "").split("\0") if paths else []
    deny = _deny_globs(repo)
    noise = [f for f in idx if f and (NOISE_RE.match(f) or _deny_hit(f, deny))]
    for i in range(0, len(noise), 200):
        git(repo, "rm", "-q", "--cached", "--ignore-unmatch", "--", *noise[i:i + 200])
    return noise
