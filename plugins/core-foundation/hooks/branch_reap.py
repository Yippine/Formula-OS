#!/usr/bin/env python3
"""branch_reap — 施工分支收尾器（BranchReapLaw）

定義：本地分支 b × git 事實 → {live 不動, merged 刪, orphan 併回後刪, ungated 不併不刪, archive 打 tag 後刪, hold 不動}；無主也能收、冪等；刪 ⇒ 內容已確認留得住（git 查詢失敗＝不知道 → 不動、列 stuck）。
規則：
  R1 一般回收看 git 事實；保護比對目標本身／main／master／dev／prod／staging／目前分支／遠端有同名或 upstream 者；prod 模式 repo 整個略過
  R1b 例外：帳本有主且已交回（status=reap／released）＋本地已含遠端對應提交 → 遠端同名不保護、照常判；遠端分支不刪；遠端領先本地仍保護
  R2 live（綁定工作目錄有行程 cwd、有未提交改動、或最後活動 < --idle-hours）→ 不動，dirty 久未動只列 stuck；dirty 且閒置 ≥ 24h、無行程、無 hold → 提交 wip 快照後照常判（wip＝拋棄類 → archive）
  R3 merged＝`git cherry {target} {b}` 無「+」→ 刪工作目錄＋分支；target 被 squash／rebase 改寫致 cherry 失準時找等價基點，併入後樹相同＝merged；以上只是判定，刪之前再過 safe_to_drop：不是祖先、併入後樹也不同（合併提交裡的手改、空白差異、只憑作者＋時間＋標題認出的分身）→ 先打 archive 標籤；新增行覆蓋率 ≥ 90%＝superseded（archive 標記、不進提示）
  R4 orphan（有未併提交、已閒置）→ cherry-pick -x 回 target（主工作目錄在 target、無進行中操作、觸及檔乾淨、merge-tree 無衝突、標題非 tmp／wip／fixup／pending review）；成功照 merged 收；上限 30 筆、整串一次、失敗 abort 全退
  R4b ungated（MergeGateLaw）：FOS 正本 repo 的分支，併入前呼叫 h45 evaluate（同一個函式，不另寫判定）；沒測試紀錄、高風險沒審查 PASS、
     有還沒解除的退件（_rejected）、或載不到 h45 → 不併，留著並通知擁有卡（每個 tip 一次）；明確退件依 R5b，其他沒過關但已被新版取代者依 R5。
  R5 archive（衝突／拋棄提交／待審）→ 打 tag archive/{b}（沒打成或沒指向原提交 → 不刪；同名舊標籤指向別的提交 → 舊的改名留存）→ 刪分支＋工作目錄；衝突以 target 現況為準
  R5b 帳本登記自建且建立者仍是擁有者，並有本版明確退件／放棄 → 不等閒置，包含 --no-integrate；先打 archive/{b}，再收乾淨且無人使用的工作目錄與該版分支。未提交／忽略檔（__pycache__、.pytest_cache、無授權紀錄的 .claude/state 除外）、進行中操作、目錄不符或鎖住就保留。
  R6 hold 恆不動，來源序：①worktree 帳本 status=keep（`--hold B --acs X` 寫帳＋git worktree lock）②git worktree lock③帳本有主且 status=reap／released 則照常判④相容 `git config branch.{b}.reaphold`⑤未封存 task 交接包（tasks/*/references/handoff_*.formula.md）提到分支名或工作目錄名
  R7 無 dev 的 repo 改比對 main／master，一般回收只收內容已在者，明確退件／放棄依 R5b；--apply 收尾同步帳本（worktree_ledger.sync）
架構：觸發＝h13 SessionStart 背景跑 --apply（30 分鐘節流；--all 掃 ~/Projects/* ＋ AI_CORE_REPOS_DIR/*，每 6 小時）、git-commit 收尾（--apply --idle-hours 0.5 --no-integrate）、手動；被 archive_tags／h13_startup_check／h19_preauth_gate 引用；用法 branch_reap.py [--repo DIR] [--target dev] [--idle-hours 2] [--apply] [--no-integrate] [--quiet]；輸出 JSON，--apply 另寫{aicore}/.branch-reap/{repo}.json；test=test_branch_reap.py
流程：δ = ∀ 本地分支 → 保護(R1) → hold(R6)／live(R2) → merged(R3) → orphan 併回(R4) → archive(R5) → 同步帳本(R7) → JSON
"""
import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PROTECT = {"main", "master", "dev", "prod", "staging"}
STALE_DIRTY_H = 24.0      # dirty 閒置逾此 → wip 快照後照常判
MAX_INTEGRATE = 30        # 未併提交多於此＝疑歷史改寫，不自動併回
REJECTED = "最近一次 Opus 審查是退件，修好並重審通過前不併"
GIT_OPERATIONS = ("CHERRY_PICK_HEAD", "MERGE_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply",
                  "sequencer", "BISECT_START", "index.lock")
SPAN_BACK, SPAN_MAX = 30, 3000   # 對審查紀錄時往前多看幾筆祖先；區段數上限（超過＝無法確認 → 不併）
SUPERSEDE_COV = 0.9       # 逐提交新增行在 target 的覆蓋率 ≥ 此＝已被新版取代
DROP_TITLE = re.compile(r"^(?:(?:tmp|wip|drop)\b|(?:fixup|squash|amend)!)|pending user review|tmp-del", re.I)


def git(repo, *args, check=False, input=None):
    r = subprocess.run(["git", "--no-optional-locks", "-C", str(repo), *args], input=input, capture_output=True, text=True, errors="replace")   # Big5 檔的 diff 也要讀得下去；不刷新 index：免自己把閒置時數歸零
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r


def _wl():
    """worktree-ledger 帳本模組（同包 skills/worktree-ledger/scripts）；找不到／載入失敗 → None（回收器照舊規則跑）。"""
    d = Path(__file__).resolve().parents[1] / "skills" / "worktree-ledger" / "scripts"
    try:
        sys.path.insert(0, str(d))
        import worktree_ledger
        return worktree_ledger
    except Exception:
        return None


def locks(repo):
    """{工作目錄: lock 理由（無理由＝""）}：git worktree lock＝原生租約，鎖著即 held。"""
    out, cur = {}, None
    for line in git(repo, "worktree", "list", "--porcelain", check=True).stdout.splitlines():
        if line.startswith("worktree "):
            cur = line[9:]
        elif cur and (line == "locked" or line.startswith("locked ")):
            out[cur] = line[7:].strip()
    return out


def worktrees(repo):
    """({branch: path}, 主工作目錄, [(detached path, HEAD sha)])；第一筆＝主工作目錄。"""
    out, cur, main, head, detached = {}, None, None, None, []
    for line in git(repo, "worktree", "list", "--porcelain", check=True).stdout.splitlines():
        if line.startswith("worktree "):
            cur = line[9:]
            main = main or cur
        elif line.startswith("HEAD "):
            head = line[5:]
        elif line.startswith("branch refs/heads/") and cur:
            out[line[18:]] = cur
        elif line == "detached" and cur and cur != main:
            detached.append((cur, head))
    return out, main, detached


def live_cwds():
    cwds = set()
    for p in Path("/proc").glob("[0-9]*"):
        try:
            cwds.add(os.readlink(p / "cwd"))
        except OSError:
            pass
    return cwds


def last_activity(repo, b, wt):
    ts = [int(git(repo, "log", "-1", "--format=%ct", f"refs/heads/{b}", check=True).stdout.strip() or 0)]
    if wt:
        gd = git(wt, "rev-parse", "--absolute-git-dir").stdout.strip()
        for f in ("index", "HEAD", "logs/HEAD"):
            try:
                ts.append(int(os.path.getmtime(os.path.join(gd, f))))
            except OSError:
                pass
    return max(ts)


def unmerged(repo, target, b):
    return [l[2:].split(" ", 1) for l in git(repo, "cherry", "-v", target, b, check=True).stdout.splitlines() if l.startswith("+ ")]


def equiv_base(repo, target, b):
    """target 被 squash／rebase 改寫後 merge-base 失準：b 第一親代祖先中「樹＝target 歷史某提交樹」最近者＝等價基點。"""
    trees = set(git(repo, "log", "--format=%T", "-n", "20000", target).stdout.split())
    for line in git(repo, "log", "--first-parent", "--format=%H %T", "-n", "5000", b).stdout.splitlines():
        h, t = line.split()
        if t in trees:
            return h
    return None


def coverage(repo, target, sha):
    """提交新增行（>3 字）出現在 target 同檔的比例；沒有可比的新增行（純刪除、只有短行）→ 0.0：無從證明已被取代。"""
    cur, tot, hit, cache = None, 0, 0, {}
    for l in git(repo, "show", "--format=", "-U0", sha).stdout.splitlines():
        if l.startswith("+++ "):
            cur = None if l == "+++ /dev/null" else l[6:]
            if cur and cur not in cache:
                cache[cur] = {x.strip() for x in git(repo, "show", f"{target}:{cur}").stdout.splitlines()}
        elif l.startswith("+") and cur and len(l.strip()) > 3:
            tot += 1
            hit += l[1:].strip() in cache[cur]
    return hit / tot if tot else 0.0


def landed(repo, target, todo):
    """每筆未併提交在 target 都有「同作者＋同作者時間＋同標題」的分身＝已 cherry-pick 進去（手修衝突後 patch-id 變了也認得；
    261127 發片卡兩支分支因此被 h19 擋成待批、回收器誤封存）。"""
    if not todo:
        return True
    fmt = "%an%x00%at%x00%s"
    twins = set(git(repo, "log", "--no-merges", "-n", "5000", "--format=" + fmt, target, check=True).stdout.splitlines())
    return all(git(repo, "log", "-1", "--format=" + fmt, sha, check=True).stdout.strip() in twins for sha, _ in todo)


def analyze(repo, target, b):
    """→ (todo[(sha, title)], base|None, merged_why|None)。先 patch-id，失準（歷史改寫）再走等價基點；最後認 cherry-pick 分身。"""
    todo = unmerged(repo, target, b)
    if not todo:
        return [], None, "內容已在 " + target
    if landed(repo, target, todo):
        return [], None, f"內容已在 {target}（每筆提交都已 cherry-pick 進 {target}）"
    base = equiv_base(repo, target, b)
    if not base or base == git(repo, "merge-base", target, b).stdout.strip():
        return todo, None, None
    todo2 = [l.split(" ", 1) for l in git(repo, "log", "--reverse", "--no-merges", "--format=%H %s", f"{base}..{b}", f"^{target}", check=True).stdout.splitlines()]
    if not todo2:
        return [], base, f"內容已在 {target}（{target} 改寫後樹等價）"
    if landed(repo, target, todo2):
        return [], base, f"內容已在 {target}（每筆提交都已 cherry-pick 進 {target}）"
    out = git(repo, "merge-tree", "--write-tree", f"--merge-base={base}", target, b)
    if out.returncode == 0 and out.stdout.split()[:1] == [git(repo, "rev-parse", f"{target}^{{tree}}").stdout.strip()]:
        return [], base, f"內容已在 {target}（{target} 改寫後等價比對：併入無差異）"
    return todo2, base, None


def held(ctx, b, wt, discard=False):
    """→ hold 來源字串｜None：帳本 keep ≻ worktree lock ≻（帳本有主且交回 → None）≻ 相容 reaphold ≻ 交接包提及。"""
    wl, lk = ctx.get("wl"), ctx.get("locks", {}).get(wt) if wt else None
    if wl:
        h, why = wl.hold_of(ctx.get("ledger") or {}, b, wt, lk)
        if h is not None:
            return why
    elif lk is not None:
        return "worktree lock（%s）" % (lk or "無理由")
    h = git(ctx["repo"], "config", "--get", f"branch.{b}.reaphold").stdout.strip()
    if h:
        return f"明示保留（{h}）"
    if discard:
        return None
    keys = {b} | ({Path(wt).name} if wt else set())
    for name, text in ctx["packs"]:
        if any(_mentions(text, k) for k in keys):
            return f"交接包登記（{name}）"
    return None


def _mentions(text, key):
    """整詞比對（前後不接英數／斜線／點／連字號）；只認 ≥ 8 字且含 - 或 / 的名字，免 `clean` 之類短名誤中一般文字。"""
    if len(key) < 8 or not re.search(r"[-/]", key):
        return False
    return re.search(r"(?<![\w/.-])" + re.escape(key) + r"(?![\w/.-])", text) is not None


def handoff_packs():
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import aicore_paths
        root = aicore_paths.resolve_aicore_root()
    except Exception:
        root = Path.home() / ".ai-core"
    out = []
    for p in (root / "tasks").glob("*/references/handoff[_-]*.formula.md"):   # 含 handoff-history_*：舊現況段搬走後，段內點名的施工分支照樣保留
        try:
            out.append((p.parent.parent.name, p.read_text(encoding="utf-8", errors="ignore")))
        except OSError:
            pass
    return out


def snapshot(wt):
    """dirty 久未動 → 在該工作目錄提交 wip 快照（pre-commit 照跑，被擋即不快照）。"""
    if git(wt, "add", "-A").returncode:
        return False
    return git(wt, "commit", "-qm", "wip: branch-reap snapshot of uncommitted changes (idle >= 24h)").returncode == 0


def preserve(repo, tag, sha):
    """刪之前把提交留在 archive 標籤 → 標籤確實指向 sha 才 True。同名舊標籤指向別的提交 → 舊的先改名 {tag}-{sha8}，不覆蓋掉。"""
    def at(t):
        return git(repo, "rev-parse", "--verify", "-q", f"refs/tags/{t}^{{commit}}").stdout.strip()
    old = at(tag)
    if not sha or old == sha:
        return bool(sha)
    if old and at(f"{tag}-{old[:8]}") != old and git(repo, "tag", f"{tag}-{old[:8]}", old).returncode:
        return False
    return git(repo, "tag", "-f", tag, sha).returncode == 0 and at(tag) == sha


def contained(repo, target, ref):
    """ref 的內容真的都在 target：是祖先，或併入後樹完全相同。`git cherry` 不夠：它略過合併提交、忽略空白差異。查詢失敗 → False。"""
    if git(repo, "merge-base", "--is-ancestor", ref, target).returncode == 0:
        return True
    out, tree = git(repo, "merge-tree", "--write-tree", target, ref), git(repo, "rev-parse", "--verify", "-q", f"{target}^{{tree}}").stdout.strip()
    return out.returncode == 0 and bool(tree) and out.stdout.split()[:1] == [tree]


def safe_to_drop(repo, target, ref, tag):
    """刪 ref 前的唯一關卡（回收器三條刪除路徑與 h19 共用）→ (可刪, 打了的標籤|None)：內容在 target 就直接刪，否則先留 archive 標籤。"""
    if contained(repo, target, ref):
        return True, None
    ok = preserve(repo, tag, git(repo, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}").stdout.strip())
    return ok, tag if ok else None


def reap_merged(ctx, b, wt, why, row, kind="reaped"):
    """判定已併（或剛併回）的分支 → (類別, row)。"""
    repo, tag = ctx["repo"], None
    if ctx["apply"]:
        ok, tag = safe_to_drop(repo, ctx["target"], f"refs/heads/{b}", f"archive/{b}")
        if not ok:
            return "stuck", {**row, "why": why + "；封存標籤打不成，沒刪"}
    done = drop_branch(repo, b, wt, ctx["apply"])
    return (kind if done or kind == "integrated" else "stuck"), {**row, "why": why, **({"tag": tag} if tag else {})}


def drop_branch(repo, b, wt, apply):
    if not apply:
        return True
    if wt and os.path.isdir(wt):
        if git(repo, "worktree", "remove", wt).returncode:
            return False
    elif wt:
        git(repo, "worktree", "prune")
    return git(repo, "branch", "-D", b).returncode == 0


def try_integrate(repo, main_wt, target, b, commits, base=None):
    """orphan 未併提交逐一 cherry-pick -x 回 target（只在主工作目錄、全部守門通過時）。失敗即 abort 不留半套。"""
    if git(main_wt, "branch", "--show-current").stdout.strip() != target:
        return "主工作目錄不在 target"
    gd = Path(git(main_wt, "rev-parse", "--absolute-git-dir").stdout.strip())
    if any((gd / x).exists() for x in GIT_OPERATIONS):
        return "主工作目錄有進行中的 git 操作"
    if any(DROP_TITLE.search(t) for _, t in commits):
        return "含拋棄／待審提交"
    if len(commits) > MAX_INTEGRATE:
        return f"未併提交 {len(commits)} 筆（>{MAX_INTEGRATE}，疑歷史改寫），不自動併"
    if git(repo, "merge-tree", "--write-tree", *([f"--merge-base={base}"] if base else []), target, b).returncode:
        return "與最新版衝突"
    files = set()
    for sha, _ in commits:
        files |= set(git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", sha, check=True).stdout.split())
    if files and git(main_wt, "status", "--porcelain", "--", *sorted(files), check=True).stdout.strip():
        return "觸及檔在主目錄有他窗未提交改動"
    if git(main_wt, "cherry-pick", "-x", *[sha for sha, _ in commits]).returncode:   # 整串一次：abort 退回整串前
        git(main_wt, "cherry-pick", "--abort")
        return "cherry-pick 失敗"
    return None


def _h45(repo):
    """h45 模組：先用同目錄的，外掛安裝副本旁邊沒有 → 用該 repo 自己的；都沒有 → None。"""
    for d in (Path(__file__).resolve().parent, Path(repo) / ".claude" / "hooks"):
        f = d / "h45_merge_gate.py"
        if f.is_file():
            spec = importlib.util.spec_from_file_location("h45_merge_gate", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    return None


def _reviewed_spans(gate, repo, b, target, commits, base):
    """分支上每個可能被整段審過的區段 → {patch_id: [含哪些未併提交]}。審查當時的分岔點現在不一定還是 merge-base（target 壓縮改寫、
    前幾筆已先併進去、分支併過 target），所以起點取：每筆提交的所有親代、現在的 merge-base、等價基點、更早 SPAN_BACK 筆祖先。"""
    ref, todo = "refs/heads/" + b, set(commits)
    mb = gate.merge_base(target, ref, repo)
    log = git(repo, "rev-list", "--topo-order", "--reverse", "--parents", ref, *(["^" + (base or mb)] if base or mb else [])).stdout
    rows = [l.split() for l in log.splitlines()]
    first = next((i for i, x in enumerate(rows) if x[0] in todo), len(rows))
    rows = rows[first:]
    back = git(repo, "rev-list", "--first-parent", "-n", str(SPAN_BACK), rows[0][0] + "^").stdout.split() if rows else []
    starts = list(dict.fromkeys([p for x in rows for p in x[1:]] + back + [x for x in (mb, base) if x]))
    if len(rows) * len(starts) > SPAN_MAX:
        raise RuntimeError("提交太多（%d 筆），對不完審查紀錄" % len(rows))
    seen, spans = {}, {}
    for sha, *parents in rows:   # seen[c]＝c 含哪些未併提交（親代先於子代）
        seen[sha] = ({sha} & todo).union(*(seen.get(p, set()) for p in parents))
    for c in seen:
        spans.setdefault(gate.commit_pid(c, repo), []).append({c} & todo)
        for p in starts:
            part = seen[c] - seen.get(p, set())
            if part:
                spans.setdefault(gate.patch_id(p, c, repo), []).append(part)
    return spans


def _rejected(gate, repo, b, target, commits, base=None):
    """有沒有還沒解除的退件：退件區段要被「更晚、涵蓋同樣提交」的 PASS 蓋過才算解除；只審其中一段的 PASS 不算。
    提交改寫過、對不上區段的退件，靠紀錄裡的分支名認：當成整支被退。分支名只用來從嚴——對不上區段的 PASS 審的不是現在的內容，不算數。
    認不出：退件紀錄沒有分支名、或退件後分支改名，且提交又改寫過（高風險檔仍會因缺 PASS 被 h45 擋）。"""
    revs = [(k, v) for k, v in gate.load_records(repo)["reviews"].items() if isinstance(v, dict)]
    if not any(v.get("verdict") == "FAIL" for _, v in revs):
        return False
    spans, hits = _reviewed_spans(gate, repo, b, target, commits, base), []
    for k, v in revs:
        parts = spans.get(k) or ([set(commits)] if v.get("branch") == b and v.get("verdict") == "FAIL" else [])
        hits += [(str(v.get("at") or ""), v.get("verdict"), part) for part in parts if part]
    return any(verdict == "FAIL" and not any(w == "PASS" and t > at and part <= got for t, w, got in hits) for at, verdict, part in hits)


def gate_block(repo, target, b, todo, main_wt=None, base=None):
    """併入前的合併關卡 → 不可併的原因（第一行）｜None。非 FOS 正本 repo 不管；關卡載不到或出錯＝無法確認 → 不併。
    repo 可能是停在舊分支的工作目錄，實際併入的是 main_wt：任一個帶正本標記就算正本。"""
    if not any((Path(d) / ".claude/skills/formula-os-release/SKILL.md").is_file() for d in (repo, main_wt) if d):
        return None
    try:
        gate = _h45(repo)
        if gate is None:
            return "找不到合併關卡 h45，無法確認它測過、審過沒有"
        top, commits = str(repo), [sha for sha, _ in todo]
        if not any(gate.touches_gate(gate._commit_files(c, top)) for c in commits):
            return None
        if _rejected(gate, top, b, target, commits, base):
            return REJECTED
        why = gate.evaluate(top, gate.rev_parse("refs/heads/" + b, top), target, commits=commits, ref_label=b)
    except Exception as e:  # noqa: BLE001
        return "合併關卡出錯，無法確認它測過、審過沒有：%s" % repr(e)[:160]
    return why.splitlines()[0] if why else None


def reviewed_versions(repo):
    """同一分支、同一完整 tip 的最新明確審查。舊記錄仍供合併關卡使用。"""
    gate = _h45(repo)
    latest = {}
    if gate is not None:
        for r in gate.load_records(repo)["reviews"].values():
            if not isinstance(r, dict) or not r.get("branch") or not r.get("tip") or r.get("verdict") not in ("FAIL", "PASS"):
                continue
            key = r["branch"], r["tip"]
            # 同秒有不同結論時保留分支，等明確的新版紀錄。
            latest[key] = max(latest.get(key, ("", False)), (r.get("at") or "", r["verdict"] == "PASS"))
    return {k for k, (_, passed) in latest.items() if not passed}


def notify_owner(row, target):
    """通知擁有卡：寫進該卡收件（不響鈴，免得背景程式替人開窗；開窗時 h13 另會提示）→ 是否送達。"""
    sv = Path(__file__).resolve().parents[1] / "skills" / "sessions-contract" / "scripts" / "session_views.py"
    if not (row.get("owner") and sv.is_file()):
        return False
    text = ("（分支回收器自動產生，非使用者原話）施工分支 %s 沒有自動併進 %s：%s\n"
            "要併請補齊測試與審查。本 ACS 自建且已決定放棄的分支，請用 worktree_ledger.py abandon {分支} --acs {ACS} 登記，交由 branch_reap.py 封存。\n"
            % (row["branch"], target, row["why"]))
    with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as f:
        f.write(text)
    try:
        r = subprocess.run([sys.executable, str(sv), "send", row["owner"], "--role", "develop", "--from-file", f.name,
                            "--writer", "callback-branch-reap", "--no-notify", "--apply"], capture_output=True, text=True, timeout=120,
                           env={**os.environ, "RELAY_ROLE_GATE": "machine"})   # 腳本送件：不標明會被當成討論端自述擋掉
        return r.returncode == 0 and '"錯誤"' not in r.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False
    finally:
        os.unlink(f.name)


def _in_use(wt, cwds):
    return bool(wt) and any(c == wt or c.startswith(wt + "/") for c in cwds)


def _dirty(wt):
    return bool(wt) and os.path.isdir(wt) and bool(git(wt, "status", "--porcelain", check=True).stdout.strip())


def _runtime_cache(wt, entry):
    """可隨工作目錄丟棄的忽略項：任一層的 __pycache__／.pytest_cache（含其下檔案），以及沒有授權紀錄的 .claude/state。
    entry＝`git status --porcelain -z` 的一項（-z 不加引號）。"""
    if not entry.startswith("!! "):
        return False
    path = entry[3:]
    parts = path.rstrip("/").split("/")
    dirs = parts if path.endswith("/") else parts[:-1]
    if "__pycache__" in dirs or ".pytest_cache" in dirs:
        return True
    return path == ".claude/state/" and not any(
        os.path.lexists(os.path.join(wt, path, x)) for x in ("preauth.yaml", "pending-auth.jsonl"))


def archive_discard(ctx, b, wt, row, item, tip, why):
    """只收帳本證明是自建且已確認版本的分支；未提交／忽略的檔案原地保留（執行期快取除外）。"""
    repo, tag = ctx["main_wt"], f"archive/{b}"
    ref, tag_ref = f"refs/heads/{b}", f"refs/tags/{tag}"
    if any(git(repo, "symbolic-ref", "-q", name).returncode != 1 for name in (ref, tag_ref)):
        return "stuck", {**row, "why": "分支或封存標籤為符號參照，或無法確認參照類型"}
    registered = item.get("worktree")
    if (wt and wt != registered) or (not wt and registered and os.path.lexists(registered)):
        return "stuck", {**row, "why": "現用工作目錄與帳本登記不符"}
    if _in_use(wt, ctx["cwds"]):
        return "kept", {**row, "why": "工作目錄使用中，稍後再封存"}
    if wt and os.path.isdir(wt):
        gd = Path(git(wt, "rev-parse", "--absolute-git-dir", check=True).stdout.strip())
        if any((gd / x).exists() for x in GIT_OPERATIONS):
            return "stuck", {**row, "why": "工作目錄有進行中的 Git 操作，原地保留"}
        files = git(wt, "status", "--porcelain", "-z", "--untracked-files=all", "--ignored=matching",
                    "--ignore-submodules=none", check=True).stdout.split("\0")
        if any(entry and not _runtime_cache(wt, entry) for entry in files):
            return "stuck", {**row, "why": "工作目錄有未提交或忽略的檔案，原地保留"}
        tracked = git(wt, "ls-files", "-v", "-z", check=True).stdout.split("\0")
        if any(entry[:1] == "S" or entry[:1].islower() for entry in tracked):
            return "stuck", {**row, "why": "索引略過部分追蹤檔的變更檢查，工作目錄原地保留"}
    if not ctx["apply"]:
        return "archived", {**row, "why": why, "tag": tag}
    if not preserve(repo, tag, tip):
        return "stuck", {**row, "why": why + "；封存標籤打不成，沒刪"}
    tagged = {**row, "tag": tag}
    if git(repo, "rev-parse", "--verify", ref, check=True).stdout.strip() != tip:
        return "stuck", {**tagged, "why": "分支版本已變更，保留現有分支與工作目錄"}
    if wt and git(repo, "worktree", "remove", wt).returncode:
        return "stuck", {**tagged, "why": "已封存；Git 保留了工作目錄"}
    if b in worktrees(repo)[0]:
        return "stuck", {**tagged, "why": "已封存；分支仍有工作目錄"}
    # 原子比對封存標籤與分支的版本，保留回收期間才更新的提交。
    tag_oid = git(repo, "rev-parse", "--verify", tag_ref, check=True).stdout.strip()
    if (git(repo, "rev-parse", "--verify", f"{tag_oid}^{{commit}}", check=True).stdout.strip() != tip
            or git(repo, "update-ref", "--no-deref", "--stdin",
                   input=f"verify {tag_ref} {tag_oid}\ndelete {ref} {tip}\n").returncode):
        return "stuck", {**tagged, "why": "已封存；標籤或分支狀態有變，保留分支"}
    return "archived", {**tagged, "why": why}


def judge_branch(ctx, b, wt):
    """單支分支 → (類別, row)；有副作用（--apply 時刪／併／打 tag）。"""
    repo, target, apply, integrate = ctx["repo"], ctx["target"], ctx["apply"], ctx["integrate"]
    idle_h = max(0.0, (ctx["now"] - last_activity(repo, b, wt)) / 3600)   # WSL 對時會讓時鐘倒退約 1 秒：負值當 0
    row = {"branch": b, "worktree": wt, "idle_h": round(idle_h, 1)}
    wl, item = ctx["wl"], ctx["ledger"].get(b) or {}
    status = item.get("status")
    marked = wl and status in wl.DISCARD_STATUSES
    tip = (git(repo, "rev-parse", "--verify", f"refs/heads/{b}", check=True).stdout.strip()
           if marked or ctx["rejected_versions"] else None)
    rejected = (b, tip) in ctx["rejected_versions"]
    owned = wl and wl.owns_construction(item, b)
    discard = owned and (marked or (rejected and status in ("reap", "released")))
    hold = held(ctx, b, wt, discard=discard)
    if hold:
        return "held", {**row, "why": hold + "：暫停中、之後會再啟動，恆不動"}
    if marked and (not owned or item.get("discard_tip") != tip):
        return "stuck", {**row, "why": "帳本的退件／放棄標記與建立者或分支版本不符"}
    if discard:
        return archive_discard(ctx, b, wt, row, item, tip, wl.DISCARD_STATUSES[status] if marked else "審查退件")
    if rejected:
        return "ungated", {**row, "why": REJECTED, "tip": tip, "owner": item.get("owner_acs")}
    if not wt and idle_h < ctx["idle_hours"]:   # 工作目錄已收、只剩分支＝沒人在用：內容已在 target 就不等閒置時數
        todo, base, merged_why = analyze(repo, target, b)
        if merged_why:
            return reap_merged(ctx, b, wt, merged_why + "（工作目錄已收）", row)
    if _in_use(wt, ctx["cwds"]) or idle_h < ctx["idle_hours"]:
        return "kept", {**row, "why": "使用中" if _in_use(wt, ctx["cwds"]) else "近期活動"}
    if _dirty(wt):
        if not (apply and integrate and idle_h >= STALE_DIRTY_H and snapshot(wt)):
            return "stuck", {**row, "why": "工作目錄有未提交改動" + ("（閒置逾 24h，SessionStart 回收時會快照）" if idle_h >= STALE_DIRTY_H else "")}
        row["snapshot"] = True
    todo, base, merged_why = analyze(repo, target, b)
    if merged_why:
        return reap_merged(ctx, b, wt, merged_why, row)
    if not integrate:
        return "kept", {**row, "why": "有未併提交，留給 SessionStart 回收"}
    sup = base is not None and all(coverage(repo, target, sha) >= SUPERSEDE_COV for sha, _ in todo)
    # 會走到 try_integrate 的一律先問關卡（拋棄標題在 try_integrate 必退回，不必問）；沒過關而已被取代 → 只封存、不併
    blocked = None if any(DROP_TITLE.search(t) for _, t in todo) else gate_block(repo, target, b, todo, ctx["main_wt"], base)
    if blocked and (not sup or blocked == REJECTED):
        tip = git(repo, "rev-parse", "refs/heads/" + b).stdout.strip()
        return "ungated", {**row, "why": blocked, "tip": tip, "owner": ((ctx.get("ledger") or {}).get(b) or {}).get("owner_acs")}
    why = blocked or (try_integrate(repo, ctx["main_wt"], target, b, todo, base) if apply else "dry-run")
    commits = [t for _, t in todo]
    if why is None:
        return reap_merged(ctx, b, wt, "已併回 " + target, {**row, "commits": commits}, "integrated")
    if apply and not preserve(repo, f"archive/{b}", git(repo, "rev-parse", "--verify", "-q", f"refs/heads/{b}").stdout.strip()):
        return "stuck", {**row, "why": why + "；封存標籤打不成，沒刪"}
    if not drop_branch(repo, b, wt, apply):
        return "stuck", {**row, "why": why + "；已打封存標籤，但分支或工作目錄刪不掉", "tag": f"archive/{b}"}
    return "archived", {**row, "why": ("已被新版取代（squash 後內容覆蓋 ≥ 90%）；" if sup else "") + why,
                        "tag": f"archive/{b}", "commits": commits[:20], "n_commits": len(commits), "superseded": sup}


def judge_detached(ctx, wt, sha):
    """手動 Staging 目錄常為 detached HEAD，無分支可判 → 以 HEAD 判；未併提交打 archive/wt-{目錄名}。"""
    repo, target, apply = ctx["repo"], ctx["target"], ctx["apply"]
    try:
        gd = Path(git(wt, "rev-parse", "--absolute-git-dir").stdout.strip())
        last = max(int(git(repo, "log", "-1", "--format=%ct", sha).stdout.strip() or 0), int(os.path.getmtime(gd / "index")))
        idle_h = max(0.0, (ctx["now"] - last) / 3600)
    except (OSError, ValueError):
        idle_h = 999.0
    row = {"branch": None, "worktree": wt, "head": sha[:8], "idle_h": round(idle_h, 1)}
    wl, lk = ctx.get("wl"), ctx.get("locks", {}).get(wt)
    if wl and any(it.get("worktree") == wt and wl.owns_construction(it, b) for b, it in ctx["ledger"].items()):
        return "held", {**row, "why": "帳本登記的施工工作目錄暫時處於 detached HEAD，原地保留"}
    h, why = wl.hold_of(ctx.get("ledger") or {}, None, wt, lk) if wl else ((True, "worktree lock") if lk is not None else (None, None))
    if h:
        return "held", {**row, "why": why + "：暫停中、之後會再啟動，恆不動"}
    if h is None and any(_mentions(t, Path(wt).name) for _, t in ctx["packs"]):
        return "held", {**row, "why": "交接包登記：暫停中、之後會再啟動，恆不動"}
    if _in_use(wt, ctx["cwds"]) or idle_h < ctx["idle_hours"]:
        return "kept", {**row, "why": "使用中或近期活動"}
    if _dirty(wt):
        if not (apply and ctx["integrate"] and idle_h >= STALE_DIRTY_H and snapshot(wt)):
            return "stuck", {**row, "why": "工作目錄有未提交改動（不代刪）"}
        sha, row["snapshot"] = git(wt, "rev-parse", "HEAD").stdout.strip(), True
    todo, tag = unmerged(repo, target, sha), f"archive/wt-{Path(wt).name}"
    if todo and not ctx["integrate"]:
        return "kept", {**row, "why": "有未併提交，留給 SessionStart 回收"}
    if apply and not (preserve(repo, tag, sha) if todo else safe_to_drop(repo, target, sha, tag)[0]):
        return "stuck", {**row, "why": "未併提交的封存標籤打不成，沒刪"}
    ok = (not apply) or git(repo, "worktree", "remove", wt).returncode == 0
    if todo and not ok:
        return "stuck", {**row, "why": "已打封存標籤，但工作目錄刪不掉", "tag": tag}
    if todo:
        return "archived", {**row, "why": "detached 工作目錄，未併提交已打 tag", "tag": tag, "commits": [t for _, t in todo]}
    return ("reaped" if ok else "stuck"), {**row, "why": "detached 工作目錄，內容已在 " + target}


def _protected(repo, main_wt, target, ledger=None, wl=None):
    """→ 保護集（含比對目標本身：自己跟自己比必是「已併」）。遠端同名／有 upstream＝曾刻意推送，不自動回收；例外 R1b：帳本有主且已交回（hold_of=False）
    且本地分支已含全部遠端對應提交（遠端 ref 皆為本地祖先）→ 照常判（遠端分支本身不動）。"""
    cur = git(main_wt or repo, "branch", "--show-current").stdout.strip()
    rows = [l.split() for l in git(repo, "for-each-ref", "--format=%(refname:lstrip=2) %(upstream)", "refs/heads/", check=True).stdout.splitlines()]
    pushed = {}   # 本地分支 → 遠端對應 ref（upstream ＋ 任一遠端同名）
    for r in rows:
        if len(r) > 1:
            pushed.setdefault(r[0], set()).add(r[1])
    for r in git(repo, "for-each-ref", "--format=%(refname)", "refs/remotes/", check=True).stdout.splitlines():
        parts = r.split("/", 3)
        if len(parts) == 4 and not r.endswith("/HEAD"):
            pushed.setdefault(parts[3], set()).add(r)
    keep = PROTECT | {cur, target}
    for b, refs in pushed.items():
        if b in keep:
            continue
        released = bool(wl) and wl.hold_of(ledger or {}, b, None, None)[0] is False
        if not (released and all(git(repo, "merge-base", "--is-ancestor", ref, f"refs/heads/{b}").returncode == 0 for ref in refs)):
            keep.add(b)
    return keep


def reap(repo, target="dev", idle_hours=2.0, apply=False, integrate=True, packs=None):
    repo = Path(git(repo, "rev-parse", "--show-toplevel").stdout.strip() or repo)
    if git(repo, "rev-parse", "--verify", "-q", f"refs/heads/{target}").returncode:
        alt = next((m for m in ("main", "master") if target == "dev"
                    and not git(repo, "rev-parse", "--verify", "-q", f"refs/heads/{m}").returncode), None)
        if not alt:
            return {"result": "skip", "repo": str(repo), "reason": f"無 {target} 分支"}
        target, integrate = alt, False   # 無 dev 時停用一般自動併回及封存；明確退件／放棄仍依 R5b
    if target == "dev" and not git(repo, "rev-parse", "--verify", "-q", "refs/heads/prod").returncode:
        return {"result": "skip", "repo": str(repo), "reason": "prod 模式 repo（staging 等為刻意長期分支，不自動回收）"}
    wts, main_wt, detached = worktrees(repo)
    wl = _wl()
    try:
        ledger = wl.load(repo) if wl else {}
    except Exception:
        wl, ledger = None, {}
    try:
        rejected_versions = reviewed_versions(repo)
    except Exception:
        rejected_versions = set()
    ctx = {"repo": repo, "target": target, "apply": apply, "integrate": integrate, "idle_hours": idle_hours,
           "main_wt": main_wt, "cwds": live_cwds(), "now": time.time(), "packs": handoff_packs() if packs is None else packs,
           "wl": wl, "ledger": ledger, "locks": locks(repo), "rejected_versions": rejected_versions}
    rep = {"result": "ok", "repo": str(repo), "target": target, "apply": apply,
           "reaped": [], "integrated": [], "ungated": [], "archived": [], "held": [], "kept": [], "stuck": []}
    keep = _protected(repo, main_wt, target, ledger, wl)
    for b in git(repo, "for-each-ref", "--format=%(refname:lstrip=2)", "refs/heads/", check=True).stdout.splitlines():
        if b in keep or (wts.get(b) and wts.get(b) == main_wt):
            continue
        try:
            kind, row = judge_branch(ctx, b, wts.get(b))
        except Exception as e:  # noqa: BLE001  一支分支出錯不可讓其他分支與報告都停擺
            kind, row = "stuck", {"branch": b, "worktree": wts.get(b), "why": "判定出錯，沒動它：%s" % repr(e)[:160]}
        rep[kind].append(row)
    for wt, sha in detached:
        try:
            kind, row = judge_detached(ctx, wt, sha)
        except Exception as e:  # noqa: BLE001
            kind, row = "stuck", {"branch": None, "worktree": wt, "why": "判定出錯，沒動它：%s" % repr(e)[:160]}
        rep[kind].append(row)
    if apply:
        git(repo, "worktree", "prune")
    if wl:   # 帳本同步：已回收者移出、未登記 worktree 補登、reaphold 遷入（dry-run 只列計畫）
        gone = [x["branch"] or wl.wt_key(x["worktree"]) for k in ("reaped", "integrated", "archived") for x in rep[k]]
        try:
            rep["ledger"] = wl.sync(repo, apply=apply, dropped=gone if apply else ())
        except Exception as e:  # noqa: BLE001
            rep["ledger"] = {"error": repr(e)[:200]}
    return rep


def _report_path(repo):
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import aicore_paths
        d = aicore_paths.resolve_aicore_root() / ".branch-reap"
    except Exception:
        d = Path.home() / ".ai-core" / ".branch-reap"
    d.mkdir(parents=True, exist_ok=True)
    return d / (Path(repo).name + ".json")


def repo_roots():
    """~/Projects ＋ AI_CORE_REPOS_DIR（env ≻ AI Core config .env 同名鍵）。只讀該鍵，不印。"""
    v = os.environ.get("AI_CORE_REPOS_DIR")
    if not v:
        for env in (Path.home() / ".ai-core" / "personas" / "fos" / "secrets" / ".env", Path.home() / ".ai-core" / "config" / ".env"):
            try:
                for line in env.read_text(encoding="utf-8").splitlines():
                    if line.strip().startswith("AI_CORE_REPOS_DIR="):
                        v = line.split("=", 1)[1].strip().strip('"').strip("'")
            except OSError:
                pass
            if v:
                break
    return [r for r in (Path.home() / "Projects", Path(v).expanduser() if v else None) if r and r.is_dir()]


def all_repos():
    """各根下一層、.git 為目錄者（worktree 的 .git 檔不算獨立 repo）；以 git-common-dir 實體去重。"""
    seen, out = set(), []
    for root in repo_roots():
        for d in sorted(root.iterdir()):
            if (d / ".git").is_dir() and (k := str((d / ".git").resolve())) not in seen:
                seen.add(k)
                out.append(d)
    return out


def run_one(repo, a):
    if git(repo, "rev-parse", "--git-dir").returncode:
        return {"result": "skip", "reason": "非 git repo"}
    lock = Path(git(repo, "rev-parse", "--git-common-dir").stdout.strip())
    lock = (lock if lock.is_absolute() else Path(repo) / lock).resolve() / "branch-reap.lock"
    import fcntl
    with open(lock, "a+") as lf:
        try:
            fcntl.flock(lf, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return {"result": "busy", "repo": str(repo)}
        try:
            rep = reap(repo, a.target, a.idle_hours, a.apply, not a.no_integrate)
        except RuntimeError as e:   # 工作目錄／分支清單讀不到＝不知道誰被保留 → 整個 repo 不動
            return {"result": "錯誤", "repo": str(repo), "reason": str(e)[:200]}
    if a.apply and rep.get("result") == "ok":
        rep["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        p = _report_path(rep["repo"])
        try:
            old = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            old = {}
        # 未讀 archive 累積到有人在 SessionStart 讀走為止（h13 讀後清 pending_archived）；已被新版取代者不提示
        rep["pending_archived"] = old.get("pending_archived", []) + [x for x in rep["archived"] if not x.get("superseded")]
        told, pend = old.get("ungated_told") or {}, old.get("pending_ungated") or []
        archived = {x["branch"] for x in rep["archived"] if x["branch"]}
        pend = [x for x in pend if x["branch"] not in archived]
        told = {b: t for b, t in told.items() if b not in archived}
        if not a.no_integrate:   # 被合併關卡擋下的：同一個 tip 只送一次、只提示一次；送不到（卡已封存、逾時）不重試，h13 提示照樣看得到
            new = [x for x in rep["ungated"] if told.get(x["branch"]) != x["tip"]]
            for x in new:
                x["told_owner"] = notify_owner(x, rep["target"])
            pend = [x for x in pend if x["branch"] not in {n["branch"] for n in new}] + new
            told = {k: t for k, t in told.items() if git(repo, "rev-parse", "refs/heads/" + k).stdout.strip() == t}   # 暫時變成使用中也不忘記
            told.update((x["branch"], x["tip"]) for x in rep["ungated"])
        rep["pending_ungated"], rep["ungated_told"] = pend, told
        p.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--all", action="store_true", help="掃 ~/Projects/* ＋ AI_CORE_REPOS_DIR/*")
    ap.add_argument("--target", default="dev")
    ap.add_argument("--idle-hours", type=float, default=2.0)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--no-integrate", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--hold", metavar="BRANCH", help="明示保留：暫停中、之後會再啟動的 ACS 施工分支")
    ap.add_argument("--acs", default="", help="--hold 的擁有 ACS")
    ap.add_argument("--release", metavar="BRANCH", help="解除明示保留")
    a = ap.parse_args()
    if a.hold or a.release:
        b, wl = a.hold or a.release, _wl()
        if wl:   # 帳本為第一來源（261127）：--hold＝keep＋worktree lock；--release＝released＋解鎖
            try:
                out = wl.keep(a.repo, b, a.acs or "hold") if a.hold else wl.set_status(a.repo, b, "released")
                print(json.dumps({"result": "ok", "branch": b, "ledger": out}, ensure_ascii=False))
                return
            except Exception as e:  # noqa: BLE001
                print("worktree 帳本寫入失敗，退回 git config：%r" % e, file=sys.stderr)
        args = ("config", f"branch.{b}.reaphold", a.acs or "hold") if a.hold else ("config", "--unset", f"branch.{b}.reaphold")
        r = git(a.repo, *args)
        print(json.dumps({"result": "ok" if r.returncode in (0, 5) else "錯誤", "branch": b,
                          "hold": a.acs or "hold" if a.hold else None}, ensure_ascii=False))
        return
    if a.all:
        reps = [run_one(d, a) for d in all_repos()]
        rep = {"result": "ok", "repos": [r for r in reps if r.get("result") != "ok" or any(r.get(k) for k in ("reaped", "integrated", "ungated", "archived", "stuck"))]}
    else:
        rep = run_one(a.repo, a)
    if not a.quiet:
        print(json.dumps(rep, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
