#!/usr/bin/env python3
"""aicore_commit — ~/.ai-core 資料 repo 伴隨提交器

定義：~/.ai-core 工作樹 dirty 檔 → 依區域分組、每組一個英文 title commit；預設 dry-run，--apply 才提交。
規則：
  R1 分組序：.gitignore → memory → notes → personas → self → config/schedule/plugins → projects → videos 非 resources → videos/*/resources/{slug} 逐片；其餘頂層目錄各自一組
  R2 分支=main → 拒；有他人預先暫存 → 拒
  R3 --fresh-min 內仍在寫的檔所屬組（影片則整個 slug）延後，留給該窗
  R4 每組走一般 git commit（禁 --no-verify），失敗即停並回報
  R5 分支不是 machine/{機器} → 照常提交但輸出 warn（MachineBranchLaw R1，SSOT＝ai-core-contract/references/machine-branch-law.formula.md）
架構：被 h3_stop_gate 呼叫（--count 只印 {dirty, stale}）；用法 aicore_commit.py [--root DIR] [--fresh-min 10] [--apply] [--count]；輸出 JSON {result, branch, warn?, commits[], deferred[], remaining}；test=test_aicore_commit.py
流程：δ = 掃 dirty → 分組(R1) → 守門(R2) → 分支警告(R5) → 延後新檔(R3) → 逐組 commit(R4) → JSON
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

MACHINE_RE = re.compile(r"^machine/[^/]+$")
TRAILER = "Co-Authored-By: {model} <noreply@anthropic.com>"
ORDER = ["memory", "notes", "personas", "self", "config", "projects"]
MERGE = {"schedule": "config", "plugins": "config"}
TITLES = {
    ".gitignore": "chore: update ai-core gitignore rules",
    "memory": "update: memory entries",
    "notes": "update: notes across domains",
    "personas": "update: persona ledgers and templates",
    "self": "update: self digest, dreams and runtime ledgers",
    "config": "update: config, schedule and plugin manifests",
    "projects": "update: project resources and reports",
}


def root_dir(arg):
    return Path(arg or os.environ.get("AICORE_HOME") or (Path.home() / ".ai-core")).resolve()


def git(root, *args, check=False):
    return subprocess.run(["git", "-c", "core.quotepath=off", "-C", str(root), *args],
                          capture_output=True, text=True, check=check)


def dirty(root):
    out = git(root, "status", "--porcelain", "-uall", "-z").stdout
    items, parts, i = [], out.split("\0"), 0
    while i < len(parts):
        p = parts[i]
        if not p:
            i += 1
            continue
        code, path = p[:2], p[3:]
        items.append((code, path))
        if code[0] in "RC":
            i += 1  # skip rename source
        i += 1
    return items


def group_key(path):
    seg = path.split("/")
    top = seg[0]
    if len(seg) == 1:
        return top
    top = MERGE.get(top, top)
    if top == "videos" and len(seg) >= 4 and seg[2] == "resources":
        return f"videos/{seg[1]}/resources/{seg[3]}"
    if top == "videos":
        return f"videos/{seg[1]}" if len(seg) > 2 else "videos"
    return top


def title_of(key):
    if key in TITLES:
        return TITLES[key]
    if "/resources/" in key:
        return f"update: video resources for {key.rsplit('/', 1)[1]}"
    if key.startswith("videos/"):
        return f"update: {key.split('/')[1]} video entity files and ledgers"
    return f"update: {key} entries"


def is_fresh(root, path, fresh_min):
    try:
        return time.time() - (root / path).stat().st_mtime < fresh_min * 60
    except OSError:
        return False  # 刪除檔不算在寫


def plan(root, fresh_min):
    groups = {}
    for code, path in dirty(root):
        groups.setdefault(group_key(path), []).append((code, path))
    rank = {k: i for i, k in enumerate([".gitignore"] + ORDER)}
    keys = sorted(groups, key=lambda k: (rank.get(k, 50), k))
    out, deferred = [], []
    for k in keys:
        files = [p for _, p in groups[k]]
        fresh = [p for p in files if is_fresh(root, p, fresh_min)]
        if fresh and "/resources/" in k:
            deferred.append({"group": k, "files": len(files), "why": f"{len(fresh)} 檔 {fresh_min} 分鐘內仍在寫（他窗進行中）"})
            continue
        keep = [p for p in files if p not in fresh]
        if fresh:
            deferred.append({"group": k, "files": len(fresh), "why": "仍在寫，留給該窗", "sample": fresh[:3]})
        if keep:
            out.append({"group": k, "title": title_of(k), "files": keep})
    return out, deferred


def symlink_ancestor(root, path):
    """回傳 path 父目錄鏈中最近（最淺）的 symlink 相對路徑；無則 None（261127）"""
    parts = path.split("/")
    for i in range(1, len(parts)):
        sub = "/".join(parts[:i])
        if (root / sub).is_symlink():
            return sub
    return None


def commit_group(root, g, model):
    paths = g["files"]
    # 父目錄被換成 symlink：index 舊檔路徑對 git add 報 "beyond a symbolic link"。
    # 視為刪除（rm --cached），並把 symlink 本身併入同組提交（261127）
    beyond, links = [], []
    for p in paths:
        lk = symlink_ancestor(root, p)
        if lk:
            beyond.append(p)
            if lk not in links:
                links.append(lk)
    if beyond:
        for i in range(0, len(beyond), 500):
            git(root, "rm", "--cached", "-q", "--ignore-unmatch", "--", *beyond[i:i + 500])
        paths = [p for p in paths if p not in set(beyond)] + [l for l in links if l not in paths]
    # 本機 .gitignore 忽略的路徑（例 tasks/ 只在本機 ignore）：已追蹤者 check-ignore 不回報、照常提交；
    # 未追蹤且被忽略者剔除，否則 git add 整批失敗並留下半套暫存擋住之後每一輪（261123）
    ign = set()
    for i in range(0, len(paths), 500):
        ign |= set(git(root, "check-ignore", "--", *paths[i:i + 500]).stdout.split("\n")) - {""}
    paths = [p for p in paths if p not in ign]
    if not paths:
        return True, "ignored"
    # 已追蹤檔走 add -u：位在 ignore 目錄下的已追蹤檔用 add -A 會照樣暫存卻回 rc=1（"paths are ignored"）
    tracked = set()
    for i in range(0, len(paths), 500):
        tracked |= set(git(root, "ls-files", "--", *paths[i:i + 500]).stdout.split("\n")) - {""}
    batches = [("-u", [p for p in paths if p in tracked]), ("-A", [p for p in paths if p not in tracked])]
    for flag, ps in batches:
        for i in range(0, len(ps), 500):
            r = git(root, "add", flag, "--", *ps[i:i + 500])
            if r.returncode:
                git(root, "reset", "-q")   # 失敗不留殘留暫存（否則下一輪被 refused 擋死）
                return False, r.stderr.strip()[-400:]
    if not git(root, "diff", "--cached", "--quiet").returncode:
        return True, "empty"
    body = f"- {len(paths)} files under {g['group']}"
    r = git(root, "commit", "-q", "-m", g["title"], "-m", body, "-m", TRAILER.format(model=model))
    if r.returncode:
        git(root, "reset", "-q")
        return False, (r.stdout + r.stderr).strip()[-800:]
    return True, git(root, "rev-parse", "--short", "HEAD").stdout.strip()


GATE_MIN = int(os.environ.get("AICORE_DIRTY_GATE", "100"))


def stop_gate(mode_state, stale_min=30):
    """h3 H3-AICORE：開發端收工前，~/.ai-core 超過 GATE_MIN 個「stale_min 分鐘未再動」的未提交檔 → 回 feedback dict（擋一次）。"""
    if not mode_state or (mode_state.get("role") or "develop") != "develop":
        return None
    root = root_dir(None)
    acs = mode_state.get("acs_session_id") or ""
    if not (root / ".git").exists() or not acs or not (root / "sessions" / acs.split(":")[-1]).is_dir():
        return None   # 只對綁在本 ~/.ai-core 真實 ACS 的開發端生效（測試假 ACS 不受真實 repo 狀態影響）
    try:   # 與 --apply 同一分組邏輯：仍在寫的影片 slug 整組不算，避免擋了也提交不掉
        groups, _ = plan(root, stale_min)
    except Exception:
        return None
    stale = sum(len(g["files"]) for g in groups)
    if stale < GATE_MIN:
        return None
    return {
        "type": "hook_feedback",
        "hook": "H3-AICORE",
        "reason": f"H3 資料庫提交閘：~/.ai-core 有 {stale} 個超過 {stale_min} 分鐘未提交的檔（門檻 {GATE_MIN}，261122 交辦 569）",
        "remediation": (f"執行 `python3 {Path(__file__).resolve()} --apply` 依區域分批提交（仍在寫的檔自動延後）；"
                        "result=hook-fail 照輸出回報；確屬不該由本窗提交可直接再次停止（第二次 Stop 必放行，Law 5）。"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root")
    ap.add_argument("--fresh-min", type=float, default=10)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--model", default=os.environ.get("CLAUDE_MODEL_DISPLAY", "Claude"))
    a = ap.parse_args()
    root = root_dir(a.root)
    if not (root / ".git").exists():
        print(json.dumps({"result": "skip", "why": f"{root} 不是 git repo"}, ensure_ascii=False))
        return 0
    items = dirty(root)
    if a.count:
        stale = sum(1 for _, p in items if not is_fresh(root, p, a.fresh_min))
        print(json.dumps({"dirty": len(items), "stale": stale, "root": str(root)}))
        return 0
    branch = git(root, "branch", "--show-current").stdout.strip()
    res = {"root": str(root), "branch": branch, "commits": [], "deferred": []}
    if branch == "main":
        res.update(result="refused", why="~/.ai-core 在 main，禁止直接提交")
        print(json.dumps(res, ensure_ascii=False)); return 1
    if not MACHINE_RE.match(branch):
        res["warn"] = (f"~/.ai-core 在 {branch or '（detached）'}，不是 machine/{{機器}} 分支；各機只寫自己那條"
                       f"（MachineBranchLaw R1／R2：git branch -m {branch or '…'} machine/{{機器}} 後首推）")
    if git(root, "diff", "--cached", "--name-only").stdout.strip():
        res.update(result="refused", why="已有他人預先暫存的檔，先由該窗提交或 git restore --staged")
        print(json.dumps(res, ensure_ascii=False)); return 1
    groups, res["deferred"] = plan(root, a.fresh_min)
    if not a.apply:
        res.update(result="dry-run", plan=[{"group": g["group"], "title": g["title"], "files": len(g["files"])} for g in groups])
        print(json.dumps(res, ensure_ascii=False, indent=1)); return 0
    res["result"] = "ok"
    for g in groups:
        ok, info = commit_group(root, g, a.model)
        if not ok:
            # 單組失敗不拖垮整批：記入 errors／deferred，其餘組照常提交（261127）
            res["result"] = "hook-fail"
            res.setdefault("errors", []).append({"group": g["group"], "output": info})
            res["failed"] = res["errors"][0]
            res["deferred"].append({"group": g["group"], "files": len(g["files"]), "why": "提交失敗：" + info[-120:]})
            continue
        if info != "empty":
            res["commits"].append({"sha": info, "title": g["title"], "files": len(g["files"])})
    res["remaining"] = len(dirty(root))
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["result"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
