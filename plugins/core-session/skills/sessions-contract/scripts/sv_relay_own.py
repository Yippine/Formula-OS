"""sv_relay_own.py — 續開判定「本鏈有沒有進展」的 commit 來源（OwnCommitLaw；自 sv_relay.relay_plan 拆出）。

規則：
  R1 看的 repo＝本窗專案根＋ACS 所在 repo＋worktree 帳本中本 ACS 保留（keep）的施工 worktree（成果常先留在施工分支，只看主 repo 會誤判沒進展）
  R2 只認「上一代標記後新增、且被本代 T1 點名或 --commit 申報」的 commit；他窗 commit 不算
  R3 上一代沒記過的路徑（施工分支剛開）沒有比對起點 → 改認：被點名、在該 HEAD 歷史內、提交時間晚於上一代標記
"""
import json
import os
import subprocess
import sys
from datetime import datetime


def worktree_paths(acs, repo):
    """本 ACS 在 repo 的保留 worktree 路徑；帳本缺、包未裝、逾時 → []。"""
    try:
        from sv_config import xpkg_path
        sc = xpkg_path("worktree-ledger", "scripts/worktree_ledger.py")
        if sc is None:
            return []
        r = subprocess.run([sys.executable, str(sc), "enter", "--acs", acs, "--repo", str(repo), "--json"],
                           capture_output=True, text=True, timeout=30)
        return [m["path"] for m in json.loads(r.stdout or "{}").get("mine") or [] if m.get("path") and os.path.isdir(m["path"])]
    except (OSError, ValueError, KeyError, AttributeError, subprocess.SubprocessError):
        return []


def _git(repo, *args):
    try:
        p = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def late_claimed(repo, head, claimed, since):
    """R3：claimed 中屬於 head 歷史、提交時間晚於 since（ISO）者 → 完整雜湊清單。"""
    try:
        t0 = datetime.fromisoformat(str(since)).timestamp()
    except ValueError:
        return []
    out = []
    for s in sorted(claimed):
        v = (_git(repo, "show", "-s", "--format=%H %ct", s + "^{commit}") or "").split()
        if len(v) == 2 and int(v[1]) > t0 and _git(repo, "merge-base", "--is-ancestor", v[0], head) is not None:
            out.append(v[0])
    return out


def own_commits(last, heads, claimed, range_of):
    """→ 本鏈自上一代標記以來的 commit（去重、保序）。range_of(repo, old, new) → 雜湊清單。"""
    lh, own = last.get("heads") or {}, []
    for k, new in heads.items():
        if k not in lh:
            own += late_claimed(k, new, claimed, last.get("ts"))
        elif new != lh[k]:
            own += [c for c in range_of(k, lh[k], new) or () if any(c.startswith(t) or t.startswith(c) for t in claimed)]
    return list(dict.fromkeys(own))
