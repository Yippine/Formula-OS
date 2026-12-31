#!/usr/bin/env python3
"""archive 標籤的復活與到期清除（worktree-ledger 子模組；261127 卡 kc-branch-convergence 交辦 011）。

來源:  branch_reap 收掉「有未併提交」的分支／工作目錄時打 archive/{b}（detached＝archive/wt-{名}），帳本該項轉 status=archived
       保留 owner_acs ＝「這個標籤原本屬於哪張卡」。
復活:  開發端進場（develop-enter → worktree_ledger enter）列 revivable＝本 ACS 的封存標籤＋落差判定：
         merged   內容已在 dev → 不必復活（等到期清）
         revive   能乾淨疊到最新 dev 上 → `revive {b} --acs A --apply`（開 worktree、rebase 到 dev、wip 快照還原成未提交改動、帳本 keep、刪標籤）
         stale    跟最新 dev 衝突＝版本落差太大 → 不復活，從最新 dev 重開；標籤留著等到期清
清除:  /squash-release、/squash-release-all 與 stash 檢查同步跑 `expire`：最後提交與封存時間都超過 N 天（預設 30）、
       或內容已全在 dev 者列為可清；帳本 keep 中的同名項不動；`--apply` 才 git tag -d＋帳本移出。

  python3 archive_tags.py list    [--repo R] [--acs A] [--target dev] [--json]
  python3 archive_tags.py revive  B --acs A [--repo R] [--target dev] [--path P] [--apply]
  python3 archive_tags.py expire  [--repo R] [--days 30] [--target dev] [--apply]
退出碼：0｜2 參數｜3 標籤不存在｜4 衝突（stale，未復活）
"""
import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import worktree_ledger as W  # noqa: E402

WIP_SUBJECT = "wip: branch-reap snapshot"
EXPIRE_DAYS = 30


def git(repo, *a):
    return W.git(repo, *a)


def _ts(iso):
    try:
        return dt.datetime.fromisoformat(iso).timestamp() if iso else 0
    except (TypeError, ValueError):
        return 0


def tags(repo):
    """→ [{tag, key, sha, ct}]；key＝帳本鍵（archive/wt-x → wt:x）。"""
    out = []
    fmt = "%(refname:short)\t%(objectname)\t%(*committerdate:unix)%(committerdate:unix)"
    for line in git(repo, "for-each-ref", "--format=" + fmt, "refs/tags/archive/").stdout.splitlines():
        t, sha, ct = (line.split("\t") + ["", ""])[:3]
        name = t[len("archive/"):]
        out.append({"tag": t, "key": "wt:" + name[3:] if name.startswith("wt-") else name, "sha": sha, "ct": int(ct or 0)})
    return out


def _reap():
    """branch_reap（同包 hooks/）：借它的 analyze（patch-id 失準時走等價基點，扛得住 squash-release 改寫 dev）；載入失敗 → None。"""
    d = Path(__file__).resolve().parents[3] / "hooks"
    try:
        sys.path.insert(0, str(d))
        import branch_reap
        return branch_reap
    except Exception:
        return None


def drift(repo, tag, target="dev"):
    """標籤對最新 target 的落差：ahead＝真正未併提交數｜behind＝target 新增提交數｜base＝等價基點｜verdict merged／revive／stale。"""
    R = _reap()
    if R:
        todo, base, merged_why = R.analyze(repo, target, tag)
    else:
        todo, base, merged_why = [l for l in git(repo, "cherry", target, tag).stdout.splitlines() if l.startswith("+")], None, None
        merged_why = None if todo else "內容已在 " + target
    behind = int(git(repo, "rev-list", "--count", "%s..%s" % (base or tag, target)).stdout.strip() or 0)
    if merged_why:
        return {"ahead": 0, "behind": behind, "verdict": "merged", "why": merged_why + "，不必復活"}
    clash = git(repo, "merge-tree", "--write-tree", "--name-only", *(["--merge-base=" + base] if base else []), target, tag)
    row = {"ahead": len(todo), "behind": behind, "base": base}
    if clash.returncode == 1:
        files = [l for l in clash.stdout.split("\n\n")[0].splitlines()[1:] if l]
        return {**row, "verdict": "stale", "conflicts": files[:10],
                "why": "跟最新 %s 衝突（%d 檔）＝版本落差太大 → 從最新 %s 重開，標籤留到到期清" % (target, len(files), target)}
    return {**row, "verdict": "revive", "why": "%d 筆提交可乾淨疊到最新 %s 上" % (len(todo), target)}


def listing(repo, acs=None, target="dev", items=None):
    items = W.load(repo) if items is None else items
    rows = []
    for t in tags(repo):
        it = items.get(t["key"]) or {}
        owner = it.get("owner_acs") if it.get("status") == "archived" else None
        if acs and owner != acs:
            continue
        rows.append({**t, "owner_acs": owner, "purpose": it.get("purpose"), "archived_at": it.get("archived_at"),
                     "idle_d": round((time.time() - t["ct"]) / 86400, 1) if t["ct"] else None, **drift(repo, t["tag"], target)})
    return rows


def revive(repo, ref, acs, target="dev", path=None, apply=False):
    """封存標籤 → 新 worktree（分支名同原分支；detached 者 revive/{名}）→ rebase 到最新 target → wip 快照還原 → 帳本 keep → 刪標籤。"""
    if not acs:
        raise W.C.LedgerError(2, "revive 需 --acs")
    key = ref[len("archive/"):] if ref.startswith("archive/") else ref
    key = "wt:" + key[3:] if key.startswith("wt-") else key
    tag = W.tag_of(key)
    if not W.tag_exists(repo, tag):
        raise W.C.LedgerError(3, "無標籤 %s" % tag)
    d = drift(repo, tag, target)
    branch = "revive/" + key[3:] if key.startswith("wt:") else key
    main = W.main_worktree(repo)
    path = str(Path(path) if path else main / ".claude" / "worktrees" / branch.replace("/", "-"))
    plan = {"tag": tag, "branch": branch, "path": path, **d}
    if d["verdict"] != "revive" or not apply:
        return plan
    if W.branch_exists(repo, branch) or Path(path).exists():
        raise W.C.LedgerError(4, "分支 %s 或目錄 %s 已存在" % (branch, path))
    r = git(repo, "worktree", "add", "-q", "-b", branch, path, tag)
    if r.returncode:
        raise W.C.LedgerError(4, "worktree add 失敗：" + r.stderr.strip()[:200])
    if git(path, "rebase", "-q", *(["--onto", target, d["base"]] if d.get("base") else [target])).returncode:
        git(path, "rebase", "--abort")
        git(repo, "worktree", "remove", "--force", path)
        git(repo, "branch", "-D", branch)
        return {**plan, "verdict": "stale", "why": "rebase 到 %s 衝突，已還原；從最新 %s 重開" % (target, target)}
    if git(path, "log", "-1", "--format=%s").stdout.startswith(WIP_SUBJECT):
        git(path, "reset", "-q", "HEAD~1")   # 回收器的 wip 快照 → 還原成未提交改動，跟收掉前一樣
        plan["wip_restored"] = True
    if key in W.load(repo):
        W.archive(repo, [key], why="revived→%s" % branch)   # 舊封存項移出（CHANGELOG 留底），下行重新登記 keep
    W.keep(repo, branch, acs, purpose="自 %s 復活" % tag, source="manual")
    git(repo, "tag", "-d", tag)
    return {**plan, "revived": True}


def expire(repo, days=EXPIRE_DAYS, target="dev", apply=False):
    """到期清除：最後提交與封存時間皆 ≥ days 天、或內容已在 target → 可清；帳本 keep 中的同名項不動。"""
    target = next((t for t in (target, "main", "master") if git(repo, "rev-parse", "--verify", "-q", "refs/heads/" + t).returncode == 0), None)
    if not target:   # 無比對基準 → 不判「內容已在」，免誤刪
        return {"repo": W.repo_key(repo), "days": days, "apply": apply, "due": [], "kept": [t["tag"] for t in tags(repo)], "skip": "無 dev／main"}
    items, now = W.load(repo), time.time()
    due, kept = [], []
    for t in tags(repo):
        it = items.get(t["key"]) or {}
        if it.get("status") == "keep":
            kept.append(t["tag"])
            continue
        at = _ts(it.get("archived_at"))
        age = (now - max(t["ct"], at)) / 86400
        R = _reap()
        merged = bool(R) and R.contained(repo, target, t["tag"])   # 查不出來＝不知道 → 等天數到
        if merged or age >= days:
            due.append({"tag": t["tag"], "key": t["key"], "idle_d": round(age, 1), "owner_acs": it.get("owner_acs"),
                        "why": "內容已在 %s" % target if merged else "%d 天沒動" % age})
        else:
            kept.append(t["tag"])
    if apply and due:
        for x in due:
            git(repo, "tag", "-d", x["tag"])
        W.archive(repo, [x["key"] for x in due if items.get(x["key"], {}).get("status") == "archived"], why="archive 標籤到期清除")
    return {"repo": W.repo_key(repo), "days": days, "apply": apply, "due": due, "kept": kept}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["list", "revive", "expire"])
    ap.add_argument("ref", nargs="?")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--acs")
    ap.add_argument("--target", default="dev")
    ap.add_argument("--path")
    ap.add_argument("--days", type=float, default=EXPIRE_DAYS)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "list":
            out = listing(a.repo, a.acs, a.target)
        elif a.cmd == "revive":
            if not a.ref:
                ap.error("revive 需指定分支或標籤")
            out = revive(a.repo, a.ref, a.acs, a.target, a.path, a.apply)
        else:
            out = expire(a.repo, a.days, a.target, a.apply)
    except W.C.LedgerError as e:
        print(json.dumps({"ok": False, "code": e.code, "error": e.msg}, ensure_ascii=False))
        return e.code if e.code in (2, 3, 4) else 4
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return 4 if a.cmd == "revive" and a.apply and not out.get("revived") and out.get("verdict") == "stale" else 0


if __name__ == "__main__":
    sys.exit(main())
