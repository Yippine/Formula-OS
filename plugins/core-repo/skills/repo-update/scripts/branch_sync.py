#!/usr/bin/env python3
"""
branch_sync.py — repos-contract BranchSyncLaw 的機械實作（repo-update Step 5.5）。
用法: python3 branch_sync.py <slug> [--apply] [--prune br1,br2,...] [--force br1,br2,...]
  無旗標   : dry-run，只 Detect＋Diff，印 JSON 計畫，不動任何遠端
  --apply  : changed → gh repo sync；added → gh api POST git/refs；sync_policy=auto 時，安全的 gone 自動刪、安全的 diverged 自動 force；
             本機 clone origin 不等於 url 則改指 url（CloneOriginLaw），寫入排除 refspec 後 fetch --prune；寫 .cache/sync-state.json＋branches.txt；config auto_star=true 則為上游按讚
  --prune  : 刪使用者在 PruneGate 勾選的分支（必在本次 gone 清單內、非 default_branch）
  --force  : 強推使用者在 gate 勾選的 diverged 分支（必在本次 diverged 清單內、非 default_branch）
有效分支（BotBranchLaw）：名稱不符自動化工具樣式，且（fork 模式有完整本機 clone 時）未完全併入預設分支；長期分支（version-*／release/*／develop…）不套併入判準。
安全底線：預設分支永不刪／強推；auto 只處理 tip＝上次同步記錄者；無記錄者主動比對（NoRecordCompare）：乾淨→列表問、有自己的 commit／比對不了→標紅；
         上游已刪 > 50% → HOLD（exit 3，不刪任何東西，附 diagnosis 追查原因供 gate 判斷）。
"""
import json, os, re, subprocess, sys
from pathlib import Path

BOT = re.compile(r"^(mergify/|dependabot/|renovate/|release-please--|revert-\d+-|pot_|l10n_|gh-readonly-queue/|pre-commit-ci|snyk-|backport-\d+-to-|whitesource/|imgbot/|all-contributors/)")
LONG_LIVED = re.compile(r"^(main|master|develop|dev|next|stable|staging|version-|release/|releases/|hotfix/|v\d|\d+\.\d+)")  # 長期分支：即使已併入預設分支仍保留
BOT_REFSPECS = ["mergify/*", "dependabot/*", "renovate/*", "release-please--*", "revert-*", "pot_*", "l10n_*",
                "gh-readonly-queue/*", "pre-commit-ci*", "snyk-*", "backport-*", "whitesource/*", "imgbot/*", "all-contributors/*"]

def root():
    p = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())
    while p != p.parent and not (p / ".ai-core").is_dir():
        p = p.parent
    return p

def fm(text, key):
    m = re.search(rf"^{key}:\s*[\"']?([^\"'#\n]*?)[\"']?\s*(#.*)?$", text, re.M)
    return m.group(1).strip() if m else ""

def run(cmd, timeout=300):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)

def gh_slug(url):
    m = re.search(r"github\.com[/:]([^/]+/[^/.]+?)(?:\.git)?/?$", url or "")
    return m.group(1) if m else ""

def heads(url):
    r = run(["git", "ls-remote", "--heads", url])
    if r.returncode: raise RuntimeError(f"ls-remote failed: {url}")
    return {l.split("\trefs/heads/")[1]: l.split("\t")[0] for l in r.stdout.splitlines() if "\trefs/heads/" in l}

def auto_star(base):
    cfg = next((q for q in (base.parents[1] / "personas/fos/ledgers/repos.json", base.parents[1] / "config/repos.json") if q.is_file()), base.parents[1] / "personas/fos/ledgers/repos.json")  # ConfigRelocateLaw P4；缺檔＝false（plugin 安裝者不受影響）
    try: return bool(json.loads(cfg.read_text()).get("auto_star", False))
    except Exception: return False

def star(slug):
    """AutoStarLaw：先查已按讚（204）才不重按；回 already|starred|failed。"""
    if run(["gh", "api", f"user/starred/{slug}"]).returncode == 0: return "already"
    return "starred" if run(["gh", "api", "-X", "PUT", f"user/starred/{slug}"]).returncode == 0 else "failed"

def own_commits(fork, upstream, base_ref, sha):
    """NoRecordCompare：fork tip 相對上游 base_ref 多出的 commit 中，fork 擁有者寫的有幾個 → (clean|own|unverifiable, n)。
    ahead 本身不足為證（squash 合併後被刪的分支一律 ahead>0），只認作者／提交者＝fork 擁有者。"""
    owner, up_owner = fork.split("/")[0], gh_slug(upstream).split("/")[0]
    jq = (f'[.status, .total_commits, (.commits|length), ([.commits[] | select(.author.login=={json.dumps(owner)} '
          f'or .committer.login=={json.dumps(owner)})] | length)] | @tsv')
    r = run(["gh", "api", f"repos/{fork}/compare/{up_owner}:{base_ref}...{sha}", "--jq", jq])
    if r.returncode: return "unverifiable", None
    status, total, listed, mine = (r.stdout.strip().split("\t") + ["", "", "", ""])[:4]
    if int(mine or 0): return "own", int(mine)
    if int(total or 0) > int(listed or 0): return "unverifiable", None  # compare 只列前 250 個 commit
    return "clean", 0

def classify(state, b, sha, fork, upstream, base_ref):
    """gate 分級：recorded（tip＝上次同步記錄，auto 可自動處理）| clean（無記錄但比對乾淨→列表問）| red（記錄後變動／有自己的 commit／比對不了）。"""
    if state.get(b) == sha: return {"check": "recorded", "gate": "auto"}
    if b in state: return {"check": "changed-since-sync", "gate": "red"}
    v, n = own_commits(fork, upstream, base_ref, sha)
    return {"check": {"clean": "compared-clean", "own": "own-commits", "unverifiable": "unverifiable"}[v],
            "gate": "ask" if v == "clean" else "red", **({"own_commits": n} if n else {})}

def diagnose(fork, upstream, default, up, fk, deleted, state):
    """MassDeleteHold：上游已刪 > 50% 時追查原因（改名／重寫／查詢出錯／正常大整理），不刪，報告給使用者裁決。"""
    up_slug = gh_slug(upstream)
    d = {"upstream_heads": len(up), "fork_heads": len(fk), "upstream_deleted": len(deleted), "sample": deleted[:10]}
    r = run(["gh", "api", f"repos/{up_slug}", "--jq", "[.full_name,.default_branch,.archived,.pushed_at]|@tsv"])
    if r.returncode or not up:
        d["cause"] = "query-error"; d["evidence"] = "上游 repo 查詢失敗或回傳 0 條分支"; return d
    full, dflt, arch, pushed = (r.stdout.strip().split("\t") + ["", "", "", ""])[:4]
    d.update(upstream_full_name=full, upstream_default=dflt, archived=arch == "true", pushed_at=pushed)
    if state.get(default) and up.get(dflt):
        c = run(["gh", "api", f"repos/{up_slug}/compare/{state[default]}...{up[dflt]}", "--jq", ".status"])
        d["default_vs_last_sync"] = c.stdout.strip() if c.returncode == 0 else "unknown"  # diverged／behind＝歷史被重寫
    mer = 0
    for b in deleted[:10]:
        c = run(["gh", "api", f"repos/{up_slug}/compare/{dflt}...{fk[b]}", "--jq", ".status"])
        mer += c.returncode == 0 and c.stdout.strip() in ("behind", "identical")
    d["sample_merged"] = f"{mer}/{min(len(deleted), 10)}"
    d["cause"] = ("renamed" if full.lower() != up_slug.lower() else
                  "history-rewritten" if d.get("default_vs_last_sync") in ("diverged", "behind") else
                  "default-branch-changed" if dflt != default else
                  "archived" if d["archived"] else
                  "mass-cleanup" if mer * 2 >= min(len(deleted), 10) else "unknown")
    return d

def prefetch_upstream(code, upstream):
    """fork 模式：把上游有效分支物件抓進隱藏 ref（refs/sync-upstream/*），供 Merged 判準；必要時先 unshallow。"""
    if not (code / ".git").exists(): return False
    if run(["git", "-C", str(code), "rev-parse", "--is-shallow-repository"]).stdout.strip() == "true":
        run(["git", "-C", str(code), "fetch", "--unshallow", "-q", "origin"], timeout=3600)
    spec = ["+refs/heads/*:refs/sync-upstream/*"] + [f"^refs/heads/{p}" for p in BOT_REFSPECS]
    return run(["git", "-C", str(code), "fetch", "-q", "--no-tags", "--prune", upstream] + spec, timeout=3600).returncode == 0

def merged(code, default_sha, shas, default):
    """回傳 tip 已是上游預設分支祖先的分支（需完整 clone 且有該物件）。"""
    if not (code / ".git").exists() or run(["git", "-C", str(code), "rev-parse", "--is-shallow-repository"]).stdout.strip() == "true":
        return set()
    out = set()
    for b, sha in shas.items():
        if b != default and not LONG_LIVED.match(b) and run(["git", "-C", str(code), "merge-base", "--is-ancestor", sha, default_sha]).returncode == 0:
            out.add(b)
    return out

def exclude_refspecs(code):
    have = run(["git", "-C", str(code), "config", "--get-all", "remote.origin.fetch"]).stdout.split()
    for p in BOT_REFSPECS:
        spec = f"^refs/heads/{p}"
        if spec not in have: run(["git", "-C", str(code), "config", "--add", "remote.origin.fetch", spec])
    # 已存在的機器人 tracking ref：負向 refspec 不會被 prune 清掉，直接刪本機 ref（可重抓無損）
    refs = run(["git", "-C", str(code), "for-each-ref", "--format=%(refname:lstrip=3)", "refs/remotes/origin/"]).stdout.split()
    for b in refs:
        if BOT.match(b): run(["git", "-C", str(code), "update-ref", "-d", f"refs/remotes/origin/{b}"])

def pick(argv, flag):
    return [x for x in argv[argv.index(flag) + 1].split(",") if x] if flag in argv else []

def main(argv):
    if len(argv) < 2: print(json.dumps({"result": "usage"})); return 2
    slug, apply = argv[1], "--apply" in argv
    prune, force = pick(argv, "--prune"), pick(argv, "--force")
    base = root() / ".ai-core" / "repos" / slug
    md = (base / "REPO.md").read_text(encoding="utf-8")
    url, upstream = fm(md, "url"), fm(md, "upstream")
    scope, policy = fm(md, "sync_scope") or "default", fm(md, "sync_policy") or "ask"
    default = fm(md, "default_branch") or "main"
    out = {"slug": slug, "apply": apply, "url": url, "upstream": upstream, "sync_scope": scope, "sync_policy": policy}
    fork = gh_slug(url)
    if not upstream and fork:  # Detect：只回報，回寫 REPO.md 由 repo-update Write 負責
        r = run(["gh", "api", f"repos/{fork}", "--jq", "[.fork,.parent.html_url,.permissions.push]|@tsv"])
        if r.returncode == 0:
            f, parent, push = (r.stdout.strip().split("\t") + ["", "", ""])[:3]
            if f == "true" and push == "true": out["detected_upstream"] = upstream = parent
    code = base / ".cache" / "code"
    is_fork = bool(upstream and fork)
    if not upstream and scope != "all":
        out["mode"] = "fetch-only"
    else:
        up, fk = heads(upstream or url), heads(url)
        state_p = base / ".cache" / "sync-state.json"
        state = json.loads(state_p.read_text()) if state_p.exists() else {}
        if scope == "all":
            bots = {b for b in up if BOT.match(b) and b != default}
            done = merged(code, up.get(default, ""), {b: up[b] for b in up if b not in bots}, default) if is_fork and (not apply or prefetch_upstream(code, upstream)) else set()
            names = (set(up) - bots - done) | {default}
        else:
            bots, done, names = set(), set(), {default}
        changed = sorted(b for b in names if b in fk and fk[b] != up[b])
        added = sorted(b for b in names if b not in fk)
        gone = sorted(b for b in fk if b not in names and b != default) if (scope == "all" and is_fork) else []
        safe = lambda b: state.get(b) == fk.get(b)
        deleted = [g for g in gone if g not in bots and g not in done]
        if is_fork and fk and len(deleted) > len(fk) / 2:
            out.update(result="HOLD", reason="upstream-deleted>50%", gone_count=len(gone),
                       diagnosis=diagnose(fork, upstream, default, up, fk, deleted, state))
            print(json.dumps(out, ensure_ascii=False)); return 3
        out.update(mode="branch-sync" if is_fork else "local-all", upstream_count=len(up), valid_count=len(names),
                   excluded_bot=len(bots), excluded_merged=len(done), fork_count=len(fk) if is_fork else None,
                   changed=changed if is_fork else [], added=added if is_fork else [],
                   gone=[{"branch": b, "sha": fk[b], "reason": "bot" if BOT.match(b) else ("merged" if b in done else "upstream-deleted"),
                          **classify(state, b, fk[b], fork, upstream, default)} for b in gone])
        if apply and is_fork:
            synced, diverged, made, failed = [], [], [], []
            for b in changed:
                (synced if run(["gh", "repo", "sync", fork, "-b", b]).returncode == 0 else diverged).append(b)
            for b in added:
                for _ in range(2):  # 大量建立時 GitHub 偶發暫時性失敗（261018 claw-code 156 條中 10 條），重試一次
                    r = run(["gh", "api", "-X", "POST", f"repos/{fork}/git/refs", "-f", f"ref=refs/heads/{b}", "-f", f"sha={up[b]}"])
                    if r.returncode == 0: break
                (made if r.returncode == 0 else failed).append(b)
            out.update(synced=synced, created=made, create_failed=failed,
                       diverged=[{"branch": b, "sha": fk[b], **classify(state, b, fk[b], fork, upstream, b)} for b in diverged])
            if policy == "auto":  # 一次性 gate 已授權：只處理 tip＝上次同步記錄者（無使用者 commit）；無記錄者即使比對乾淨也仍問
                force += [d["branch"] for d in out["diverged"] if d["gate"] == "auto" and d["branch"] != default]
                prune += [g["branch"] for g in out["gone"] if g["gate"] == "auto"]
        gone_set, div_set = set(gone), set([d["branch"] for d in out["diverged"]] if "diverged" in out else changed) | set(out.get("synced", []))   # 本輪已快轉者重複強制無害，不中斷整輪
        bad = [b for b in prune if b not in gone_set or b == default] + [b for b in force if b not in div_set or b == default]
        if bad: out["result"] = "ABORT"; out["reason"] = f"not-in-gate-list:{bad}"; print(json.dumps(out, ensure_ascii=False)); return 3
        if force:
            out["forced"] = {b: run(["gh", "repo", "sync", fork, "-b", b, "--force"]).returncode == 0 for b in sorted(set(force))}
        if prune:
            out["pruned"] = {b: run(["gh", "api", "-X", "DELETE", f"repos/{fork}/git/refs/heads/{b}"]).returncode == 0 for b in sorted(set(prune))}
        if is_fork and (apply or prune or force):
            fk = heads(url)
            state_p.parent.mkdir(parents=True, exist_ok=True)
            state_p.write_text(json.dumps({b: up[b] for b in up if fk.get(b) == up[b]}, indent=0))
            (base / ".cache" / "branches.txt").write_text("\n".join(sorted(fk)) + "\n")
        left = lambda items, done_: [x for x in items if x["branch"] not in (done_ or {})]
        out["pending_gate"] = {k: {"ask": [x["branch"] for x in left(items, out.get(dk)) if x["gate"] != "red"],
                                   "red": [x["branch"] for x in left(items, out.get(dk)) if x["gate"] == "red"]}
                               for k, items, dk in (("prune", out["gone"], "pruned"), ("force", out.get("diverged", []), "forced"))}
        if apply and is_fork and auto_star(base):
            out["starred"] = star(gh_slug(upstream))
    if (apply or prune or force) and (code / ".git").exists():
        origin = run(["git", "-C", str(code), "remote", "get-url", "origin"]).stdout.strip()
        if url and gh_slug(origin).lower() != gh_slug(url).lower():  # CloneOriginLaw：本機 clone 的 origin 恆＝REPO.md url（fork 模式即 fork）
            run(["git", "-C", str(code), "remote", "set-url", "origin", url]); out["origin_fixed"] = {"from": origin, "to": url}
        if scope == "all":
            exclude_refspecs(code)
            if run(["git", "-C", str(code), "rev-parse", "--is-shallow-repository"]).stdout.strip() == "true":
                run(["git", "-C", str(code), "fetch", "--unshallow", "-q", "origin"], timeout=3600)
            run(["git", "-C", str(code), "config", "--replace-all", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*", r"^\+refs/heads/\*"])
        r = run(["git", "-C", str(code), "fetch", "--prune", "-q", "origin"], timeout=3600)
        out["local_fetch"] = "OK" if r.returncode == 0 else "WARN"
        if scope == "all":
            out["local_branches"] = len(run(["git", "-C", str(code), "for-each-ref", "refs/remotes/origin/"]).stdout.splitlines())
    out["result"] = "ok"
    print(json.dumps(out, ensure_ascii=False)); return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
