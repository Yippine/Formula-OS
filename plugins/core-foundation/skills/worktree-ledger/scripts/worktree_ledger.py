#!/usr/bin/env python3
"""worktree-ledger：AI 自建 worktree／分支帳本（型別 worktree，一 repo 一本）。寫入一律經 ledger_store（L8 SingleWrite）。

原則:  git 是事實來源；帳本只記意圖／所有權（owner_acs、purpose、status、ccs、since、note）。已併／閒置／dirty／lock
       每次讀帳現場算（facts），不入帳免漂移。keep 另上 git 原生租約 `git worktree lock --reason acs:{acs}`。
實例:  personas/fos/ledgers/worktree.{repo}.yaml（{repo}＝主工作目錄資料夾名；--by mech:worktree_ledger）

  show                         本 repo 帳（意圖＋現場事實）
  list                         有帳本的 repo
  keep    B --acs A [--purpose P] [--note N] [--ccs C]   登記保留（＋worktree lock）
  release B [--note N]         擁有者交回回收器（status=released、解自家 lock）
  reap    B                    標回「照常判」（status=reap、解自家 lock）
  reject  B --acs A [--note N]  標記本 ACS 自建分支的退件版本
  abandon B --acs A [--note N]  標記本 ACS 自建分支的放棄版本
  register (B | --worktree P) [--acs A] [--purpose P] [--ccs C] [--status keep|reap]   建立時登記
  update  B [--acs A] [--purpose P] [--note N]
  archive B                    移出帳本（CHANGELOG 留 old_full，可 undo）
  link    B --ref ACS:NNN      指回交辦 turn／交接包
  sort    [--by status|owner|idle]
  sync    [--apply]            遷入 git config reaphold、補登未登記 worktree（owner 未知）、清已不存在項
  enter   --acs A              開發端進場視圖：本 ACS 保留項（接手路徑）＋可收項
  close   --acs A [--keep B]… [--purpose P]   收尾：本 ACS 項中 --keep 者 keep，其餘 released
共通:  [--repo DIR] [--root AICORE] [--target dev] [--json]
退出碼：0｜2 參數｜3 不存在｜4 被擋
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TYPE = "worktree"
BY = "mech:worktree_ledger"
DISCARD_STATUSES = {"rejected": "審查退件", "abandoned": "已放棄"}
STATUSES = ("keep", "reap", "released", *DISCARD_STATUSES, "archived")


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


def _store():
    for d in _xpkg_dirs("ledgers-contract", HERE.parents[2]):
        if (d / "scripts" / "ledger_store.py").exists():
            sys.path.insert(0, str(d / "scripts"))
            import ledger_store
            return ledger_store
    raise ImportError("XPKG_MISSING: skills/ledgers-contract（core-foundation 未安裝或過舊 → /formula-os-deploy）")


S = _store()
C = S.C


# ── git 事實（現場算，不入帳）─────────────────────────────────────────────────────────────

def git(repo, *args):
    return subprocess.run(["git", "--no-optional-locks", "-C", str(repo), *args], capture_output=True, text=True)


def main_worktree(repo):
    for line in git(repo, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            return Path(line[9:])
    top = git(repo, "rev-parse", "--show-toplevel").stdout.strip()
    return Path(top or repo).resolve()


def repo_key(repo):
    """帳本鍵＝主工作目錄資料夾名（worktree 內呼叫也歸主 repo）。"""
    return re.sub(r"[^\w.-]", "_", main_worktree(repo).name) or "repo"


def worktrees(repo):
    """[{path, branch|None, head, locked: reason|None（未鎖）, main}]；第一筆＝主工作目錄。"""
    out, cur = [], None
    for line in git(repo, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            cur = {"path": line[9:], "branch": None, "head": None, "locked": None, "main": not out}
            out.append(cur)
        elif cur is None:
            continue
        elif line.startswith("HEAD "):
            cur["head"] = line[5:]
        elif line.startswith("branch refs/heads/"):
            cur["branch"] = line[18:]
        elif line == "locked" or line.startswith("locked "):
            cur["locked"] = line[7:].strip() if line.startswith("locked ") else ""
    return out


def wt_key(path):
    return "wt:" + Path(path).name


def key_of(wt):
    return wt["branch"] or wt_key(wt["path"])


def branch_exists(repo, b):
    return git(repo, "rev-parse", "--verify", "-q", "refs/heads/" + b).returncode == 0


def tag_of(k):
    """帳本鍵 → 回收器打的 archive 標籤名（分支 archive/{b}；detached wt:{名} → archive/wt-{名}）。"""
    return "archive/" + ("wt-" + k[3:] if k.startswith("wt:") else k)


def tag_exists(repo, tag):
    return bool(tag) and git(repo, "rev-parse", "--verify", "-q", "refs/tags/" + tag).returncode == 0


def facts(repo, it, wts, target="dev"):
    """帳本條目 → 現場 git 事實。"""
    b = it.get("branch") or (None if it["id"].startswith("wt:") else it["id"])
    wt = next((w for w in wts if (b and w["branch"] == b) or (it.get("worktree") and w["path"] == it.get("worktree"))), None)
    path = (wt or {}).get("path") or it.get("worktree")
    f = {"branch_exists": bool(b) and branch_exists(repo, b), "worktree_exists": bool(path) and os.path.isdir(path or ""),
         "path": path, "locked": (wt or {}).get("locked")}
    if f["branch_exists"] and git(repo, "rev-parse", "--verify", "-q", "refs/heads/" + target).returncode == 0:
        f["merged"] = not any(l.startswith("+") for l in git(repo, "cherry", target, b).stdout.splitlines())
        ts = int(git(repo, "log", "-1", "--format=%ct", b).stdout.strip() or 0)
        f["idle_h"] = round((time.time() - ts) / 3600, 1) if ts else None
    if f["worktree_exists"]:
        f["dirty"] = bool(git(path, "status", "--porcelain").stdout.strip())
    return f


# ── 帳本讀寫（經 ledger_store）──────────────────────────────────────────────────────────

def aicore_root(repo, root=None):
    """帳本所在 AI Core：--root ≻ AI_CORE_ROOT ≻ 該 repo 的 .ai-core ≻ 引擎預設（~/.ai-core）。"""
    if root or os.environ.get("AI_CORE_ROOT"):
        return root or os.environ["AI_CORE_ROOT"]
    own = main_worktree(repo) / ".ai-core"
    return str(own.resolve()) if own.is_dir() else None


def ctx(repo, root=None):
    return S.Ctx(aicore_root(repo, root), "fos", BY, repo=repo_key(repo))


def load(repo, root=None):
    """→ {id: item}；帳本未建 → {}。"""
    try:
        res = S.read(ctx(repo, root), TYPE)
    except C.LedgerError:
        return {}
    return {it["id"]: it for it in res.get("items") or [] if isinstance(it, dict) and it.get("id")}


def ledger_path(repo, root=None):
    c = ctx(repo, root)
    t, _, _ = S.load(c, TYPE)
    return S.resolve(c, t)["path"]


def mutate(repo, fn, log, root=None):
    """fn(items: {id: item}) 就地改 → 有變才寫（一次 CHANGELOG）。→ 寫入結果｜None（無變動）。"""
    box = {}

    def apply(doc, t):
        items = {it["id"]: it for it in doc.get("items") or []}
        before = json.dumps(items, sort_keys=True, ensure_ascii=False)
        fn(items)
        if json.dumps(items, sort_keys=True, ensure_ascii=False) == before:
            raise C.LedgerError(0, "nochange")
        now = C.now_iso()
        for it in items.values():
            it.setdefault("since", now)
            it["updated"] = now if it.get("_touched") else it.get("updated", now)
            it.pop("_touched", None)
        doc["items"] = list(items.values())
        box["n"] = len(items)
        return {}

    try:
        return S.mutate_state(ctx(repo, root), TYPE, apply, log=log)
    except C.LedgerError as e:
        if e.code == 0:
            return None
        raise


def _touch(items, k, **kv):
    it = dict(items.get(k) or {"id": k})
    it.update({x: v for x, v in kv.items() if v is not None})
    it = {x: v for x, v in it.items() if v != ""} | {"id": k}
    it["_touched"] = True
    items[k] = it
    return it


def _lock(repo, path, acs):
    if not path or not os.path.isdir(path):
        return None
    cur = next((w["locked"] for w in worktrees(repo) if w["path"] == path), None)
    want = "acs:%s" % acs
    if cur == want:
        return want
    if cur is not None and cur.startswith("acs:"):
        git(repo, "worktree", "unlock", path)
    elif cur is not None:
        return cur            # 他人／人工鎖：不覆寫
    git(repo, "worktree", "lock", "--reason", want, path)
    return want


def _unlock(repo, path, acs=None):
    cur = next((w["locked"] for w in worktrees(repo) if w["path"] == path), None) if path else None
    if cur is not None and (cur == f"acs:{acs}" if acs else cur.startswith("acs:")):
        git(repo, "worktree", "unlock", path)


def _resolve_key(repo, ref):
    """分支名 → 本身；工作目錄路徑 → 其分支（detached → wt:{名}）。"""
    p = Path(ref).expanduser()
    if p.is_dir():
        rp = str(p.resolve())
        for w in worktrees(repo):
            if str(Path(w["path"]).resolve()) == rp:
                return key_of(w), w
    for w in worktrees(repo):
        if w["branch"] == ref or wt_key(w["path"]) == ref:
            return ref, w
    return ref, None


def ccs8(sid):
    """8 碼視窗代號：Codex 編號開頭是時間戳、一分鐘內開的窗會相同 → 取末 8；其餘取前 8（與 sessions-contract sv_notify_state.ccs8 同義，本包不跨包 import）。"""
    s = str(sid or "")
    return s[-8:] if len(s) == 36 and s[14] == "7" else s[:8]


def keep(repo, ref, acs, purpose=None, note=None, ccs=None, root=None, source="manual", *, registering=False):
    if not acs:
        raise C.LedgerError(2, "keep 需 --acs（擁有 ACS）")
    k, w = _resolve_key(repo, ref)
    path = (w or {}).get("path")
    res = mutate(repo, lambda it: _touch(it, k, branch=(w or {}).get("branch") or (None if k.startswith("wt:") else k),
                                         worktree=path, owner_acs=acs, status="keep", purpose=purpose, note=note,
                                         ccs=ccs or ccs8(os.environ.get("CLAUDE_CODE_SESSION_ID")) or None,
                                         source=source if k not in it else None,
                                         creator_acs=_creator(it.get(k), acs, source) if registering else None),
                 {"op": "set", "item": k}, root)
    lk = _lock(repo, path, acs)
    if not k.startswith("wt:"):
        git(repo, "config", "--unset", "branch.%s.reaphold" % k)   # 帳本為第一來源；舊明示保留遷入後移除
    return {"id": k, "status": "keep", "lock": lk, "written": bool(res)}


def set_status(repo, ref, status, note=None, root=None):
    k, w = _resolve_key(repo, ref)
    items = load(repo, root)
    if k not in items:
        raise C.LedgerError(3, "帳本無 %s（先 register／keep）" % k)
    mutate(repo, lambda it: _touch(it, k, status=status, note=note), {"op": "set", "item": k}, root)
    _unlock(repo, (w or {}).get("path") or items[k].get("worktree"))
    if not k.startswith("wt:"):
        git(repo, "config", "--unset", "branch.%s.reaphold" % k)
    return {"id": k, "status": status}


def register(repo, ref, acs=None, purpose=None, ccs=None, status="reap", root=None, source="manual"):
    if status == "keep":
        return keep(repo, ref, acs, purpose, None, ccs, root, source, registering=True)
    k, w = _resolve_key(repo, ref)
    mutate(repo, lambda it: _touch(it, k, branch=(w or {}).get("branch") or (None if k.startswith("wt:") else k),
                                   worktree=(w or {}).get("path"), owner_acs=acs, purpose=purpose, status=status,
                                   ccs=ccs or ccs8(os.environ.get("CLAUDE_CODE_SESSION_ID")) or None,
                                   source=source if k not in it else None,
                                   creator_acs=_creator(it.get(k), acs, source)),
           {"op": "set", "item": k}, root)
    return {"id": k, "status": status}


def _creator(item, acs, source):
    # register 由自建者執行。舊帳限原本手動登記的擁有者可補登建立者。
    if source == "manual" and acs and (not item or (
        item.get("source") == "manual" and item.get("owner_acs") == acs and not item.get("creator_acs")
    )):
        return acs
    return None


def owns_construction(item, branch):
    return (item.get("source") == "manual" and item.get("branch") == branch
            and bool(item.get("creator_acs")) and item["creator_acs"] == item.get("owner_acs"))


def discard(repo, ref, acs, status, note=None, root=None):
    b, w = _resolve_key(repo, ref)
    tip = git(repo, "rev-parse", "--verify", "-q", f"refs/heads/{b}^{{commit}}").stdout.strip()
    path = (w or {}).get("path")
    if not tip or (w or {}).get("main"):
        raise C.LedgerError(4, "需指定存在的施工分支")

    def mark(items):
        item = items.get(b) or {}
        if not acs or not owns_construction(item, b) or item["owner_acs"] != acs:
            raise C.LedgerError(4, "只能標記帳本內本 ACS 自建的施工分支")
        if path and item.get("worktree") != path:
            raise C.LedgerError(4, "現用工作目錄與帳本登記不符")
        _touch(items, b, status=status, discard_tip=tip, note=note)

    mutate(repo, mark, {"op": "set", "item": b}, root)
    _unlock(repo, path, acs)
    return {"id": b, "status": status, "discard_tip": tip}


def update(repo, target, root=None, **kv):
    k, _ = _resolve_key(repo, target)
    if k not in load(repo, root):
        raise C.LedgerError(3, "帳本無 %s" % k)
    if kv.get("owner_acs") and load(repo, root)[k].get("status") == "keep":
        _lock(repo, load(repo, root)[k].get("worktree"), kv["owner_acs"])
    mutate(repo, lambda it: _touch(it, k, **kv), {"op": "set", "item": k}, root)
    return {"id": k, "updated": sorted(x for x, v in kv.items() if v is not None)}


def archive(repo, keys, root=None, why="archive"):
    """移出帳本（CHANGELOG old_full 留底；Archive≠Delete：可 ledger_store undo）。"""
    keys = [k for k in keys if k]

    def fn(items):
        for k in keys:
            items.pop(k, None)
    return mutate(repo, fn, {"op": "set", "item": ",".join(keys)[:200], "note": why}, root)


# ── 回收器整合（branch_reap import）─────────────────────────────────────────────────────

def hold_of(items, b, wt_path, lock):
    """→ (held: bool|None, why)。True＝保留｜False＝帳本明示交回（照常判，跳過啟發式）｜None＝帳本外／owner 未知（照現行規則）。"""
    it = (items.get(b) if b else None) or (items.get(wt_key(wt_path)) if wt_path else None)
    if it and it.get("status") == "keep":
        return True, "帳本保留（%s%s）" % (it.get("owner_acs") or "owner 未知", "：" + it["purpose"] if it.get("purpose") else "")
    if lock is not None:
        return True, "worktree lock（%s）" % (lock or "無理由")
    if it and it.get("owner_acs") and it.get("status") in ("reap", "released"):
        return False, None
    return None, None


def sync(repo, apply=False, dropped=(), root=None):
    """回收器每輪收尾：①遷入 git config reaphold → keep ②補登未登記 worktree（owner 未知、reap）③清 dropped／已不存在項。"""
    items = load(repo, root)
    wts = worktrees(repo)
    plan = {"migrate": {}, "register": [], "drop": []}
    for line in git(repo, "config", "--get-regexp", r"^branch\..*\.reaphold$").stdout.splitlines():
        kk, _, acs = line.partition(" ")
        b = kk[len("branch."):-len(".reaphold")]
        if b and (items.get(b) or {}).get("status") != "keep" and branch_exists(repo, b):
            plan["migrate"][b] = acs.strip() if acs.strip() != "hold" else ""
    for w in wts:
        if not w["main"] and key_of(w) not in items and key_of(w) not in plan["migrate"]:
            plan["register"].append(w)
    plan["archive"] = []
    for k, it in items.items():
        b = it.get("branch") or (None if k.startswith("wt:") else k)
        gone = not (b and branch_exists(repo, b)) and not (it.get("worktree") and os.path.isdir(it["worktree"]))
        if it.get("status") == "archived":   # 已封存項：標籤還在就留帳（供復活／到期清除），標籤清掉才移出
            if not tag_exists(repo, it.get("tag")):
                plan["drop"].append(k)
        elif (k in dropped or gone) and tag_exists(repo, tag_of(k)):
            plan["archive"].append(k)        # 回收器剛打 archive 標籤：保留擁有 ACS，轉 archived
        elif k in dropped or gone:
            plan["drop"].append(k)
    summary = {"migrate": sorted(plan["migrate"]), "register": [key_of(w) for w in plan["register"]],
               "archive": sorted(plan["archive"]), "drop": sorted(plan["drop"])}
    if not apply or not any(summary.values()):
        return summary
    byb = {w["branch"]: w for w in wts if w["branch"]}

    def fn(it):
        for b, acs in plan["migrate"].items():
            _touch(it, b, branch=b, worktree=(byb.get(b) or {}).get("path"), owner_acs=acs, status="keep", source="migrated",
                   purpose=(it.get(b) or {}).get("purpose") or "自 git config reaphold 遷入")
        for w in plan["register"]:
            _touch(it, key_of(w), branch=w["branch"], worktree=w["path"], status="keep" if (w["locked"] or "").startswith("acs:") else "reap",
                   owner_acs=(w["locked"] or "")[4:] if (w["locked"] or "").startswith("acs:") else None,
                   source="auto", note="回收器補登（建立者未登記）")
        for k in plan["archive"]:
            _touch(it, k, status="archived", tag=tag_of(k), archived_at=C.now_iso(), worktree="")
        for k in plan["drop"]:
            it.pop(k, None)
    mutate(repo, fn, {"op": "set", "item": "sync", "note": json.dumps(summary, ensure_ascii=False)[:500]}, root)
    for b, acs in plan["migrate"].items():
        if acs:
            _lock(repo, (byb.get(b) or {}).get("path"), acs)
        git(repo, "config", "--unset", "branch.%s.reaphold" % b)
    return summary


# ── 進場／收尾視圖 ─────────────────────────────────────────────────────────────────────

def view(repo, target="dev", root=None):
    items, wts = load(repo, root), worktrees(repo)
    return [dict(it, facts=facts(repo, it, wts, target)) for it in items.values()]


def enter(repo, acs, target="dev", root=None):
    """開發端進場：mine＝本 ACS 保留項（接手路徑）；released／reap＝本 ACS 已交回但未收；reapable＝帳本中非 keep、內容已在 target。"""
    rows = view(repo, target, root)
    mine = [r for r in rows if r.get("owner_acs") == acs and r.get("status") == "keep"]
    mine_rest = [r for r in rows if r.get("owner_acs") == acs and r.get("status") != "keep"]
    reapable = [r for r in rows if r.get("status") != "keep" and r["facts"].get("merged")]
    brief = lambda r: {"id": r["id"], "path": r["facts"].get("path"), "purpose": r.get("purpose"), "status": r.get("status"),  # noqa: E731
                       "dirty": r["facts"].get("dirty"), "idle_h": r["facts"].get("idle_h"), "merged": r["facts"].get("merged")}
    out = {"repo": repo_key(repo), "ledger": str(ledger_path(repo, root)), "mine": [brief(r) for r in mine],
           "mine_released": [brief(r) for r in mine_rest], "reapable": [brief(r) for r in reapable],
           "ownerless": sum(1 for r in rows if not r.get("owner_acs")), "revivable": _revivable(repo, acs, target)}
    if out["revivable"]:   # 復活優先（261127 交辦 011）：本卡被收掉的施工先看能不能撿回，不重頭開
        out["next_revive"] = "本卡有 %d 個被收掉的施工：%s" % (len(out["revivable"]), "；".join(
            "%s → %s" % (r["tag"], "archive_tags.py revive %s --acs %s --apply" % (r["tag"], acs) if r["verdict"] == "revive"
                         else r["why"]) for r in out["revivable"]))
    if mine:
        out["next"] = ("本卡保留 worktree %d 個：%s → 續用就 EnterWorktree path 接手；不再用 → worktree_ledger.py release {分支}"
                       % (len(mine), "、".join("%s（%s）" % (r["id"], r["facts"].get("path") or "無工作目錄") for r in mine)))
    return out


def _revivable(repo, acs, target):
    """本 ACS 的 archive 標籤＋落差判定（archive_tags.listing）；載入失敗 → []（進場不因此卡住）。"""
    if not acs or not any(it.get("status") == "archived" and it.get("owner_acs") == acs for it in load(repo).values()):
        return []
    try:
        import archive_tags
        return [{k: r.get(k) for k in ("tag", "verdict", "why", "ahead", "behind", "purpose")} for r in archive_tags.listing(repo, acs, target)]
    except Exception as e:  # noqa: BLE001
        return [{"error": repr(e)[:200]}]


def close(repo, acs, keep_refs=(), purpose=None, root=None):
    """收尾：本 ACS 擁有項中 keep_refs → keep（未登記者新登記），其餘 keep／reap → released（交回收器）。"""
    if not acs:
        raise C.LedgerError(2, "close 需 --acs")
    kept, released = [], []
    keys = {_resolve_key(repo, r)[0] for r in keep_refs}
    for r in keep_refs:
        kept.append(keep(repo, r, acs, purpose, root=root)["id"])
    for k, it in load(repo, root).items():
        if it.get("owner_acs") == acs and k not in keys and it.get("status") in ("keep", "reap"):
            set_status(repo, k, "released", note="收尾交回", root=root)
            released.append(k)
    return {"acs": acs, "kept": kept, "released": released}


def list_repos(root=None):
    c = S.Ctx(aicore_root(".", root), "fos", BY)
    d = S.PP.persona_ledgers_dir(c.root, "fos")
    return sorted(p.name[len(TYPE) + 1:-len(".yaml")] for p in d.glob(TYPE + ".*.yaml")) if d.is_dir() else []


SORT = {"status": lambda r: (STATUSES.index(r.get("status")) if r.get("status") in STATUSES else 9, r["id"]),
        "owner": lambda r: (r.get("owner_acs") or "~", r["id"]),
        "idle": lambda r: -(r["facts"].get("idle_h") or 0)}


def render(rows):
    out = ["| id | status | owner_acs | purpose | 工作目錄 | 已併 | dirty | 閒置 h | lock |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        f = r["facts"]
        out.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["id"], r.get("status"), r.get("owner_acs") or "（未知）", (r.get("purpose") or "").replace("|", "／"),
            f.get("path") if f.get("worktree_exists") else "—", {True: "✓", False: "✗"}.get(f.get("merged"), "—"),
            {True: "✓", False: ""}.get(f.get("dirty"), "—"), f.get("idle_h") if f.get("idle_h") is not None else "—",
            f.get("locked") if f.get("locked") is not None else ""))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["show", "list", "keep", "release", "reap", "reject", "abandon", "register", "update", "archive", "link",
                                    "sort", "sync", "enter", "close"])
    ap.add_argument("ref", nargs="?")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--root")
    ap.add_argument("--target", default="dev")
    ap.add_argument("--acs")
    ap.add_argument("--purpose")
    ap.add_argument("--note")
    ap.add_argument("--ccs")
    ap.add_argument("--worktree")
    ap.add_argument("--status", choices=("keep", "reap", "released", "archived"), default="reap")
    ap.add_argument("--keep", action="append", default=[])
    ap.add_argument("--ref", dest="link_ref")
    ap.add_argument("--by", default="status", choices=sorted(SORT))
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    repo, root = a.repo, a.root
    need = a.cmd in ("keep", "release", "reap", "reject", "abandon", "update", "archive", "link") or (a.cmd == "register" and not a.worktree)
    if need and not a.ref:
        ap.error("%s 需指定分支或工作目錄" % a.cmd)
    try:
        if a.cmd == "list":
            out = list_repos(root)
        elif a.cmd in ("show", "sort"):
            rows = sorted(view(repo, a.target, root), key=SORT[a.by])
            if not a.json:
                print("# worktree 帳本：%s（%s）\n\n%s" % (repo_key(repo), ledger_path(repo, root), render(rows)))
                return 0
            out = rows
        elif a.cmd == "keep":
            out = keep(repo, a.ref, a.acs, a.purpose, a.note, a.ccs, root)
        elif a.cmd in ("release", "reap"):
            out = set_status(repo, a.ref, "released" if a.cmd == "release" else "reap", a.note, root)
        elif a.cmd in ("reject", "abandon"):
            out = discard(repo, a.ref, a.acs, "rejected" if a.cmd == "reject" else "abandoned", a.note, root)
        elif a.cmd == "register":
            out = register(repo, a.worktree or a.ref, a.acs, a.purpose, a.ccs, a.status, root)
        elif a.cmd == "update":
            out = update(repo, a.ref, root, owner_acs=a.acs, purpose=a.purpose, note=a.note)
        elif a.cmd == "link":
            if not a.link_ref:
                ap.error("link 需 --ref ACS:NNN")
            out = update(repo, a.ref, root, ref=a.link_ref)
        elif a.cmd == "archive":
            k, _ = _resolve_key(repo, a.ref)
            if k not in load(repo, root):
                raise C.LedgerError(3, "帳本無 %s" % k)
            archive(repo, [k], root)
            out = {"id": k, "archived": True}
        elif a.cmd == "sync":
            out = sync(repo, a.apply, root=root)
        elif a.cmd == "enter":
            out = enter(repo, a.acs or "", a.target, root)
        else:
            out = close(repo, a.acs, a.keep, a.purpose, root)
    except C.LedgerError as e:
        print(json.dumps({"ok": False, "code": e.code, "error": e.msg}, ensure_ascii=False))
        return e.code if e.code in (2, 3, 4, 5) else 4
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
