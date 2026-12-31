#!/usr/bin/env python3
"""prod_final.py — FinalSyncLaw（
SSOT＝../references/prod-mode.formula.md）。
CommitTimingLaw：唯一出口＝session_views.py prod-sync，只在 /session-next、/task-next、
開發機交接、使用者指定時呼叫；收工（h3 Stop）與程序結束不再 commit。
  · 範圍＝本卡＋同 repo 其他 prod 卡（mode: prod ∪ prod-share 列名）的 ACS 目錄、綁定 task／project 目錄＋prod-share.yaml
    → 合成「一個」commit（不再逐卡各一個）；響鈴帳／卷軸快照不進版控（NoiseUntrackLaw 261119）
  · 上一個同步 commit 還沒推出去（對端看不到）→ amend 進去，不另開新 commit
  · 沒有異動也沒有待推 commit → 什麼都不做（不 fetch、不 commit），收工輪再多也不會長 commit
  · 有待推 → 安全 pull（不 stash）→ push；被拒重拉重推一次
程式碼、非 prod 卡、歸屬不明的檔不代收（本窗改的由本窗 /git-commit，commit 後也會在這裡一起推上去）。
"""
import re
from pathlib import Path

SYNC_PREFIX = "update: sync session "


def _peers(ps, repo, me):
    sd = Path(repo) / ".ai-core" / "sessions"
    if not sd.is_dir():
        return []
    return sorted(d.name for d in sd.iterdir() if d.is_dir() and d.name != me
                  and ps.SESS_RE.match(".ai-core/sessions/%s/" % d.name) and ps._is_prod_acs(repo, d.name))


def _unpushed_sync_head(ps, repo):
    """HEAD 是尚未推出去的同步 commit（只動 _stage 會收的 .ai-core/sessions／tasks／projects 與 prod-share.yaml）→ True：可 amend。"""
    if not ps.remote_has(repo, ps.PROD):
        return False
    if ps._run(["git", "-C", str(repo), "merge-base", "--is-ancestor", "HEAD", "origin/%s" % ps.PROD],
               env=ps.GIT_ENV).returncode == 0:
        return False
    if not (ps.git(repo, "log", "-1", "--format=%s", check=False) or "").startswith(SYNC_PREFIX):
        return False
    files = (ps.git(repo, "show", "--name-only", "--format=", "HEAD", check=False) or "").split()
    return bool(files) and all(f in SHARED_FILES or re.match(r"^\.ai-core/(sessions|tasks|projects)/", f) for f in files)


SHARED_FILES = (".ai-core/config/prod-share.yaml",)   # prod 例外清單：進場自動加卡會改它，屬同步帳務（PeerScopeLaw）


def _field(acs_dir, key):
    try:
        m = re.search(r'(?m)^%s:[ \t]*"?([^"\n#]*)"?[ \t]*(#.*)?$' % key, (Path(acs_dir) / "SESSION.md").read_text(encoding="utf-8"))
        return (m.group(1).strip() if m else "") or None
    except OSError:
        return None


def _stage(ps, repo, acs_dir):
    """本卡＋他 prod 卡可收的路徑全部 add -f → (paths, left, note)。
    PeerScopeLaw：範圍＝本卡與同 repo 他 prod 卡（mode: prod ∪ prod-share 列名）的 ACS 目錄＋綁定 task／project 目錄＋prod-share.yaml；
    舊版只收他卡 ACS 目錄、不收 task／project 與 prod-share.yaml → 261119 phase2 卡 2 份 project references 與 prod-share 新增被留在工作區。"""
    repo = Path(repo).resolve()
    me = Path(acs_dir).resolve()
    own, foreign, pre, note = ps.classify_dirty(repo, acs_dir)
    peers = _peers(ps, repo, me.name)
    cards = [me] + [repo / ".ai-core" / "sessions" / a for a in peers]
    acs_pre = [c.relative_to(repo).as_posix() + "/" for c in cards]
    extra = set()
    for c in cards:
        t, pj = _field(c, "task"), _field(c, "project")
        if t:
            extra.add(".ai-core/tasks/%s/" % t)
        if pj:
            extra.add(".ai-core/projects/%s/" % pj)
    dirty = own + foreign
    take = [p for p in dirty if not any(p.startswith(x) for x in acs_pre)
            and (p in SHARED_FILES or any(p.startswith(x) for x in extra))]
    paths = [x.rstrip("/") for x in acs_pre] + take
    for p in paths:
        ps.git(repo, "add", "-f", "-A", "--", p)
    ps.drop_noise(repo, paths)   # NoiseUntrackLaw：響鈴帳／卷軸快照不進版控（已追蹤者此次一併停止追蹤）
    left = [p for p in dirty if not any(p.startswith(x) for x in acs_pre) and p not in take]
    return paths, left, note


def final_sync(ps, repo, acs_dir):
    """→ {result: noop|ok|dirty|pull_failed|push_failed|skip, committed, amended, pushed, left, left_count}"""
    if ps.branch(repo) != ps.PROD:
        return {"result": "skip", "note": "不在 prod 分支"}
    op = ps._git_op_in_progress(repo)
    if op:
        return {"result": "pull_failed", "reason": "%s_in_progress" % op, "note": "repo 有未完成的 %s，未動" % op}
    paths, left, note = _stage(ps, repo, acs_dir)
    out = {"committed": None, "amended": False, "pushed": False, "left": left[:ps.FOREIGN_SHOW],
           "left_count": len(left), "scope_note": note}
    if ps.git(repo, "diff", "--cached", "--name-only", "--", *paths, check=False):
        amend = _unpushed_sync_head(ps, repo)
        msg = "%s%s (final)" % (SYNC_PREFIX, Path(acs_dir).resolve().name)
        ps.commit_scoped(repo, paths, ["--amend", "--no-edit"] if amend else ["-m", msg])
        out["committed"], out["amended"] = ps.git(repo, "rev-parse", "--short", "HEAD"), amend
    has_origin = ps.remote_has(repo, ps.PROD)
    ahead = has_origin and ps.git(repo, "rev-list", "--count", "origin/%s..HEAD" % ps.PROD, check=False) not in (None, "0")
    if not out["committed"] and not ahead:
        out["result"] = "noop"
        return out
    if has_origin:
        pr = ps.safe_pull(repo)
        if pr["result"] != "ok":
            out.update({k: v for k, v in pr.items() if k != "result"}, result="pull_failed")
            return out
        r = ps._push(repo)
        if r.returncode != 0:
            ps.safe_pull(repo)
            r = ps._push(repo)
        out["pushed"] = r.returncode == 0
        if r.returncode != 0:
            out.update(result="push_failed", note=(r.stderr or "").strip()[:300])
            return out
    out["result"] = "dirty" if left else "ok"
    return out


# PushLastLaw：
# 推送後同輪的 T1／回報中心／SESSIONLIST 又改本卡狀態檔 → 推完即髒。prod-sync 推成功留記號（.git 內，不進版控），
# develop-close 寫完 T1、回報、響鈴後若見記號 → 再收一次（settle）並推，本輪結束時工作區乾淨，不用中心再推。
def _settle_marker(ps, repo, acs_dir):
    gd = Path(ps.git(repo, "rev-parse", "--absolute-git-dir"))
    return gd / "prod-settle" / Path(acs_dir).resolve().name


def mark_pushed(ps, repo, acs_dir):
    m = _settle_marker(ps, repo, acs_dir)
    m.parent.mkdir(parents=True, exist_ok=True)
    m.write_text("pushed\n", encoding="utf-8")


def settle(ps, repo, acs_dir):
    """有推送記號 → 消記號＋final_sync（只收本卡與他 prod 卡狀態檔）→ 結果｜None（本輪沒推過）。"""
    m = _settle_marker(ps, repo, acs_dir)
    if not m.exists():
        return None
    m.unlink()
    return final_sync(ps, repo, acs_dir)
