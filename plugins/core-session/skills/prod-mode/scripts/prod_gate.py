#!/usr/bin/env python3
"""prod_gate.py — prod 模式進出閘（自 prod_share.py 拆出，SizeLaw；SSOT＝../references/prod-mode.formula.md）
LinearLaw：ensure_linear 補 pull.rebase=true／merge.ff=only。
GateCheckLaw（261114）：linear_check 在進／出 prod 與壓縮合併時跑一次——merge commit＋未還原 stash 列出，只提醒不擋。
UnlinkGateLaw（261114）：off 提醒哪些卡的 related_repos 還列著本 repo，--unlink-related 移除。
CLI：prod_gate.py --repo R linear-check [--src S] [--base main]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prod_share as ps  # noqa: E402
from prod_share import PROD, branch, git, host_role, ref_ok  # noqa: E402,F401


def ensure_linear(repo):
    """LinearLaw：repo 本地設 pull.rebase=true（手動 git pull 遇分岔改成重放）＋merge.ff=only（非快轉的 git merge 直接被拒，
    逼先 rebase）；兩台機器進場即自動生效、冪等。squash-release --single 以 -c merge.ff=true 單次放行（壓縮不產生 merge commit）。"""
    fixed = []
    for k, v in (("pull.rebase", "true"), ("merge.ff", "only")):
        if git(repo, "config", "--get", k, check=False) != v:
            git(repo, "config", "--local", k, v, check=False)
            fixed.append("%s=%s" % (k, v))
    return fixed


def linear_check(repo, src=None, base="main", extra=()):
    """GateCheckLaw：
    只在進／出 prod 與壓縮合併時跑一次（已在 prod 再進場不跑）→ ① git 兩項設定缺就補 ② base..src 有 merge commit 就列出
    ③ 本 repo＋extra（關聯 repo）列出 stash 與完整雜湊，提示按雜湊還原。只提醒不擋。"""
    repo = Path(repo)
    src = src or branch(repo) or "HEAD"
    fixed = ensure_linear(repo)
    merges = []
    if ref_ok(repo, base) and ref_ok(repo, src):
        merges = [l for l in (git(repo, "log", "--merges", "--format=%h %s", "%s..%s" % (base, src), check=False) or "").splitlines() if l]
    stashes = []
    for r in [repo] + [Path(x) for x in extra]:
        for l in (git(r, "stash", "list", "--format=%gd: %gs [%H]", check=False) or "").splitlines():
            if l.strip():
                stashes.append("%s：%s" % (r.name, l.strip()))
    lines = ["線性檢查：%s 相對 %s %s" % (src, base, "沒有 merge commit" if not merges else
                                            "有 %d 個 merge commit（%s）：壓縮合併會壓平，之後同步一律 rebase" % (len(merges), "；".join(merges[:3])))]
    if fixed:
        lines.append("已補 git 設定：%s（非快轉合併會被擋、pull 改重放）" % "、".join(fixed))
    if stashes:
        lines.append(f"stash 檢查：有 {len(stashes)} 筆暫存。需還原時，請在對應 repo 與分支執行 "
                     f"`git stash apply <完整雜湊>`，確認後再清理該筆。"
                     f"前五筆：{'；'.join(stashes[:5])}。"
                     "完整清單可用 `git stash list --format='%gd: %gs [%H]'` 查詢。")
    else:
        lines.append("stash 檢查：沒有 stash")
    return {"result": "ok" if not (merges or stashes) else "warn", "fixed": fixed, "merges": merges, "stashes": stashes, "lines": lines}


def _related_of(repo):
    """本 repo 未封存卡 related_repos 指到的 repo 路徑（去重）。"""
    rm = ps._related_mod()
    out, seen = [], {Path(repo).resolve()}
    for sm in sorted((Path(repo) / ".ai-core" / "sessions").glob("*/SESSION.md")):
        for e in rm.related_repos(sm.parent):
            rp = rm.resolve(repo, e)
            if rp and rp.resolve() not in seen:
                seen.add(rp.resolve())
                out.append(rp)
    return out


def cmd_off(repo, apply, host=None, delete_remote=False, push=True, unlink_related=False):
    """UnlinkGateLaw（261114 使用者：退出 prod 時一開始的 user gate 要提醒哪些卡的 related_repos 還列著本 repo、要不要移除）：
    開發機端每次 off（預覽／第 1、2 步）都掃同層與 AI_CORE_REPOS_DIR 的未封存卡；列著本 repo → lines 置頂提醒＋回傳 referrers；
    --unlink-related --apply → 自那些卡移除本 repo 並記入 related_repos_removed（之後自動偵測不再加回）。"""
    b0 = branch(repo)
    out = ps._cmd_off(repo, apply, host, delete_remote, push)
    if out.get("result") == "noop":
        return out
    try:
        chk = linear_check(repo, b0 if b0 == PROD else None, extra=_related_of(repo))
        out["check"] = chk
        out["lines"] = chk["lines"] + out["lines"]
    except Exception:  # noqa: BLE001 — 檢查失敗不擋退出
        pass
    if host_role(repo, host)[0] == "prod":
        return out
    try:
        rm = ps._related_mod()
        refs = rm.referrers(repo)
    except Exception:  # noqa: BLE001 — 掃描失敗不擋退出
        return out
    if not refs:
        return out
    names = "、".join(r["acs"] for r in refs)
    if unlink_related and apply:
        done = [r["acs"] for r in refs if rm.unlink(r["dir"], r["entry"])]
        out["unlinked"] = done
        out["lines"] = ["已自 %d 張卡的 related_repos 移除本 repo（%s）；之後自動偵測不會再加回" % (len(done), "、".join(done))] + out["lines"]
    else:
        out["referrers"] = [{k: str(v) for k, v in r.items()} for r in refs]
        out["lines"] = ["⚖️ 這 %d 張卡的 related_repos 還列著本 repo（%s）：本 repo 退出 prod 後它們進場會一直提醒「關聯 repo 不在 prod」。"
                        "建議移除——回「移除」即以 off --unlink-related --apply 執行；仍要保留就回「保留」" % (len(refs), names)] + out["lines"]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="prod 模式進出閘")
    ap.add_argument("--repo", default=".")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("linear-check"); p.add_argument("--src"); p.add_argument("--base", default="main")
    a = ap.parse_args(argv)
    out = linear_check(ps.repo_root(a.repo), a.src, a.base)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
