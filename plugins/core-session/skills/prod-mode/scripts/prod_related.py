#!/usr/bin/env python3
"""prod_related.py — RelatedReposLaw（SSOT＝../references/prod-mode.formula.md）
一張 prod 卡可能同時改多個 repo（例：新平台＋舊系統兩個 repo）。
SESSION.md 前言 related_repos: [名稱｜絕對路徑] → 進場（turn-sync pre）與交棒（handoff）時逐一安全 pull 各 repo 的 prod。
名稱先找本 repo 的同層目錄（兩台機器路徑不同也成立），再找 AI_CORE_REPOS_DIR；只拉不 commit／push 他 repo，失敗不擋本卡。
AutoFill：每次進場自動偵測（卡片／task／近期 turn 提到的同層 repo 名，且該 repo 有 prod 分支）→ 只追加新名稱（append，不覆寫、
不刪既有）；related_repos_removed 列過的名稱不再加回。Unlink（261114）：某 repo 退出 prod → prod_share off 掃 referrers 提醒，
同意後 unlink 自各卡移除並記入 related_repos_removed。StashLeft（261114）：switch --stash 留下的標名 stash 每次進場都列出提醒。
NotOnProd：關聯 repo 不在 prod → 不切、不拉，回傳 decide（分支、未提交異動、建議步驟），由開發端寫成 ⊢ 待裁；
有異動 → decide 逐檔歸屬到卡片（路徑在誰的 ACS／task 目錄、誰的近期 turn 提到它），判做完忘了 commit／做到一半／不明，
建議分開寫（commit｜等該卡收工或 stash｜請使用者釐清）。使用者同意後 `switch --repo {路徑} [--stash]`：乾淨直接切；
有異動且沒說暫存 → 不切、回傳同一份分析；--stash → 收進標名 stash 再切並回傳還原指令。
"""
import argparse
import contextlib
import fcntl
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

FIELD_RE = re.compile(r"(?m)^related_repos:[ \t]*(.*)$((?:\n[ \t]+-.*)*)")
TURN_SCAN = 40


def _head(acs_dir):
    try:
        return (Path(acs_dir) / "SESSION.md").read_text(encoding="utf-8").split("\n---", 1)[0]
    except OSError:
        return None


REMOVED_RE = re.compile(r"(?m)^related_repos_removed:[ \t]*(.*)$((?:\n[ \t]+-.*)*)")


def related_repos(acs_dir, rx=None):
    """SESSION.md 前言 related_repos（或 rx 指定欄）→ [str]（缺欄／解析失敗 → []）。"""
    m = (rx or FIELD_RE).search(_head(acs_dir) or "")
    if not m:
        return []
    import yaml
    try:
        v = yaml.safe_load(m.group(1) + m.group(2))
    except Exception:  # noqa: BLE001
        return []
    if isinstance(v, str):
        v = [v]
    return [str(x).strip() for x in (v or []) if str(x).strip()]


def resolve(repo, name):
    p = Path(os.path.expanduser(name))
    cands = [p] if p.is_absolute() else [Path(repo).resolve().parent / name]
    if not p.is_absolute() and os.environ.get("AI_CORE_REPOS_DIR"):
        cands.append(Path(os.environ["AI_CORE_REPOS_DIR"]) / name)
    return next((c for c in cands if (c / ".git").exists()), None)


def _git(rp, *a):
    r = subprocess.run(["git", "-C", str(rp), *a], capture_output=True, text=True, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    return r.stdout.strip() if r.returncode == 0 else None


def _has_prod(rp, prod="prod"):
    return bool(_git(rp, "rev-parse", "--verify", "-q", "refs/heads/%s" % prod)
                or _git(rp, "rev-parse", "--verify", "-q", "refs/remotes/origin/%s" % prod))


def _corpus(acs_dir):
    acs = Path(acs_dir)
    files = [acs / "SESSION.md"]
    m = re.search(r'(?m)^task:\s*"?([^"\n#]+)', _head(acs) or "")
    if m:
        files.append(acs.parents[1] / "tasks" / m.group(1).strip() / "TASK.md")
    turns = sorted((acs / "turns").glob("**/*.md"), key=lambda p: p.stat().st_mtime)[-TURN_SCAN:] if (acs / "turns").is_dir() else []
    out = []
    for f in files + turns:
        try:
            out.append(f.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            pass
    return "\n".join(out)


def detect(repo, acs_dir, prod="prod"):
    """卡片／task／近期 turn 逐字提到的同層 repo 名（完整詞）且該 repo 有 prod 分支 → [名稱]（排序）。"""
    me = Path(repo).resolve()
    text = _corpus(acs_dir)
    out = []
    for d in sorted(me.parent.iterdir()) if me.parent.is_dir() else []:
        if d.resolve() == me or not (d / ".git").exists():
            continue
        if re.search(r"(?<![A-Za-z0-9_.-])%s(?![A-Za-z0-9_-])" % re.escape(d.name), text) and _has_prod(d, prod):
            out.append(d.name)
    return out


@contextlib.contextmanager
def _session_lock(acs_dir):
    """與 sessions-contract session_locks.session_lock 同兩把鎖、同順序（開發座位 → 取號）；讀改寫整段都要在鎖內。"""
    with contextlib.ExitStack() as stack:
        for name in (".develop-claim.lock", ".turn-index.lock"):
            f = stack.enter_context(open(Path(acs_dir) / name, "a"))
            fcntl.flock(f, fcntl.LOCK_EX)
        yield


def _set_field(acs_dir, rx, key, names):
    """前言欄 key 改寫成單行 JSON list（缺欄 → 插在前言末）；原子寫，呼叫端持 _session_lock。"""
    p = Path(acs_dir) / "SESSION.md"
    t = p.read_text(encoding="utf-8")
    end = t.index("\n---", 3)
    head, rest = t[:end], t[end:]
    line = "%s: %s" % (key, json.dumps(names, ensure_ascii=False))
    m = rx.search(head)
    head = head[:m.start()] + line + head[m.end():] if m else head + "\n" + line
    tmp = p.with_name(".SESSION.md.related.tmp")
    tmp.write_text(head + rest, encoding="utf-8")
    os.replace(tmp, p)


def _same(a, b):
    return a.strip().rstrip("/").split("/")[-1] == b.strip().rstrip("/").split("/")[-1]


def autofill(repo, acs_dir, prod="prod"):
    """偵測到的新名稱追加進 related_repos（append：既有不覆寫不刪；related_repos_removed 列過的不加回）→ [新增名稱]｜[]。"""
    if _head(acs_dir) is None:
        return []
    found = detect(repo, acs_dir, prod)   # 要掃檔與跑 git，留在鎖外
    if not found:
        return []
    with _session_lock(acs_dir):
        have = related_repos(acs_dir)
        gone = related_repos(acs_dir, REMOVED_RE)
        new = [n for n in found
               if not any(_same(n, h) for h in have) and not any(_same(n, g) for g in gone)]
        if new:
            _set_field(acs_dir, FIELD_RE, "related_repos", have + new)
    return new


def unlink(acs_dir, entry):
    """自 related_repos 移除 entry（名稱或路徑，以末段名比對）並記入 related_repos_removed → True｜False（本來就沒有）。"""
    with _session_lock(acs_dir):
        have = related_repos(acs_dir)
        keep = [h for h in have if not _same(h, entry)]
        if len(keep) == len(have):
            return False
        _set_field(acs_dir, FIELD_RE, "related_repos", keep)
        gone = related_repos(acs_dir, REMOVED_RE)
        if not any(_same(entry, g) for g in gone):
            _set_field(acs_dir, REMOVED_RE, "related_repos_removed", gone + [entry.rstrip("/").split("/")[-1]])
        return True


def _roots(repo):
    me = Path(repo).resolve()
    dirs = [d for d in sorted(me.parent.iterdir()) if (d / ".ai-core" / "sessions").is_dir()] if me.parent.is_dir() else []
    if os.environ.get("AI_CORE_REPOS_DIR"):
        rd = Path(os.environ["AI_CORE_REPOS_DIR"])
        dirs += [d for d in sorted(rd.iterdir()) if (d / ".ai-core" / "sessions").is_dir()] if rd.is_dir() else []
    out, seen = [], set()
    for d in dirs:
        r = d.resolve()
        if r not in seen:
            seen.add(r)
            out.append(r)
    return out


def referrers(repo):
    """未封存 ACS（同層＋AI_CORE_REPOS_DIR 各 repo）中 related_repos 列著本 repo 者 → [{acs, dir, entry}]。"""
    me = Path(repo).resolve()
    out = []
    for root in _roots(repo):
        for sm in sorted((root / ".ai-core" / "sessions").glob("*/SESSION.md")):
            head = _head(sm.parent) or ""
            if _fm(head, "status") in ("archived", "concluded"):
                continue
            for e in related_repos(sm.parent):
                rp = resolve(root, e)
                if (rp and rp.resolve() == me) or (not rp and _same(e, me.name)):
                    out.append({"acs": sm.parent.name, "dir": sm.parent, "entry": e})
                    break
    return out


STASH_TAG = "prod-switch "


def _switch_stashes(rp):
    """列出切 prod 留下的 stash，包含舊版標名。"""
    rows = _git(rp, "stash", "list", "--format=%H%x09%gd%x09%gs") or ""
    for row in rows.splitlines():
        oid, ref, subject = row.split("\t", 2)
        label = subject.partition(": ")[2]
        if label.startswith(STASH_TAG):
            yield oid, f"{ref}: {subject}", label


def _stash_apply(rp, oid):
    return f"git -C {shlex.quote(str(rp.resolve()))} stash apply {oid}"


def _dirty(rp):
    r = subprocess.run(["git", "-C", str(rp), "status", "--porcelain=v1", "--untracked-files=all"], capture_output=True, text=True,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})   # 不 strip：首行 " M" 的前導空白屬狀態欄
    return [l[3:].split(" -> ")[-1].strip('"') for l in r.stdout.splitlines() if len(l) > 3] if r.returncode == 0 else []


MECH_RE = re.compile(r"^\.ai-core/(self|config|personas|plugins/[^/]+/references)/|(^|/)(SCROLL\.(json|md)|CALLBACKS\.json|INBOX\.marker"
                     r"|SESSIONLIST\.(md|json)|notifications\.ndjson|\.notify-audit[^/]*|[^/]*\.ndjson)$")


ACTIVE_H = 24          # 卡片最後動作距今幾小時內且仍有開發端登記＝做到一半
MENTION_TURNS = 30     # 每張卡掃最近幾個 turn 找檔名


def _fm(md, key):
    m = re.search(r'(?m)^%s:\s*"?([^"\n#]*)"?' % key, md)
    return m.group(1).strip() if m else ""


def _cards(roots):
    """未封存 ACS → [{id, dir, status, task, develop, last_h, turns_text}]（多 repo 去重）。"""
    import time
    seen, out = set(), []
    for root in roots:
        for sm in sorted((Path(root) / ".ai-core" / "sessions").glob("*/SESSION.md")):
            d = sm.parent
            if d.name in seen:
                continue
            seen.add(d.name)
            try:
                md = sm.read_text(encoding="utf-8", errors="ignore").split("\n---", 1)[0]
            except OSError:
                continue
            turns = sorted((d / "turns").glob("**/*.md"), key=lambda p: p.stat().st_mtime) if (d / "turns").is_dir() else []
            last = max([sm.stat().st_mtime] + [t.stat().st_mtime for t in turns[-1:]])
            out.append({"id": d.name, "dir": d, "status": _fm(md, "status") or "active", "task": _fm(md, "task"),
                        "develop": _fm(md, "develop_ccs"), "last_h": round((time.time() - last) / 3600, 1),
                        "_turns": turns[-MENTION_TURNS:]})
    return out


def _task_status(roots, task):
    for root in roots:
        try:
            return _fm((Path(root) / ".ai-core" / "tasks" / task / "TASK.md").read_text(encoding="utf-8", errors="ignore"), "status")
        except OSError:
            continue
    return ""


def _owner(f, rp, cards):
    """單一異動檔 → (卡片, 依據)｜(None, None)：先看路徑本身在誰的 ACS／task 目錄，再看誰的近期 turn 逐字提到它。"""
    m = re.match(r"\.ai-core/sessions/([^/]+)/", f)
    if m:
        c = next((c for c in cards if c["id"] == m.group(1)), None)
        return (c, "檔案就在這張卡的目錄") if c else (None, None)
    m = re.match(r"\.ai-core/tasks/([^/]+)/", f)
    if m:
        bound = [c for c in cards if c["task"] == m.group(1)]
        if len(bound) == 1:
            return bound[0], "檔案在這張卡綁定的 task 目錄"
    keys = {"%s/%s" % (rp.name, f)} | ({f} if "/" in f else set())   # 根目錄裸檔名（CLAUDE.md 等）太常見，只認帶 repo 名
    hits = []
    for c in cards:
        for t in reversed(c["_turns"]):
            try:
                txt = t.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if any(k in txt for k in keys):
                hits.append((t.stat().st_mtime, c, "這張卡的 turn %s 提到這個檔" % t.name.split("-")[0]))
                break
    if hits:
        _, c, why = max(hits, key=lambda h: h[0])
        return c, why
    return None, None


def _state(c, roots):
    """卡片狀態 → (類別, 白話)：wip＝做到一半｜done＝做完忘了 commit｜idle＝閒置（多半也是忘了 commit）。"""
    ts = _task_status(roots, c["task"]) if c["task"] else ""
    if c["status"] in ("concluded", "archived") or ts in ("completed", "archived"):
        return "done", "卡片已結束（%s）" % (c["status"] if c["status"] != "active" else "task " + ts)
    if c["develop"] and c["last_h"] <= ACTIVE_H:
        return "wip", "卡片還在進行，開發端最後動作 %s 小時前" % c["last_h"]
    return "idle", "卡片仍開著但 %s 小時沒動作、目前沒有開發端在做" % c["last_h"]


def analyze(rp, extra_roots=()):
    """未提交異動逐檔歸屬 → {groups:[{card, kind, why, files}], unknown:[...]}。"""
    rp = Path(rp)
    roots = [rp] + [Path(r) for r in extra_roots if Path(r).resolve() != rp.resolve()]
    cards = _cards(roots)
    groups, unknown, mech = {}, [], []
    for f in _dirty(rp):
        if MECH_RE.search(f):
            mech.append(f)
            continue
        c, why = _owner(f, rp, cards)
        if not c:
            unknown.append(f)
            continue
        g = groups.setdefault(c["id"], {"card": c["id"], "files": [], "basis": why})
        g["files"].append(f)
        g["kind"], g["why"] = _state(c, roots)
    return {"groups": sorted(groups.values(), key=lambda g: g["card"]), "unknown": unknown, "mechanical": mech}


def _advice(rp, an, prod):
    steps = []
    wip = [g["card"] for g in an["groups"] if g["kind"] == "wip"]
    done = [g["card"] for g in an["groups"] if g["kind"] in ("done", "idle")]
    if wip:
        steps.append("%s 還在做，現在不建議切 %s：等它收工 /git-commit 後再切（不建議 stash——切走後容易忘了還原）"
                     % ("、".join(wip), prod))
    if done:
        steps.append("%s 看起來是做完忘了 commit：建議在 %s /git-commit（必要時 push）" % ("、".join(done), rp.name))
    if an["mechanical"]:
        steps.append("%d 個是 AI Core 機制自動寫的狀態／帳本檔（例：%s），不是哪張卡的半成品，建議一併 commit"
                     % (len(an["mechanical"]), "、".join(an["mechanical"][:3])))
    if an["unknown"]:
        steps.append("另有 %d 個檔找不到是哪張卡改的（%s）：請你確認要留（/git-commit）還是丟掉"
                     % (len(an["unknown"]), "、".join(an["unknown"][:5])))
    steps.append("處理完工作區乾淨後回「切 prod」" if not wip else "那張卡收工、其餘處理完後回「切 prod」")
    return "；".join(steps)


def decide(rp, b, prod="prod", extra_roots=()):
    """不在 prod 的待裁素材（背景／現況／建議）；有異動 → 逐檔歸屬到卡片並判斷做完忘了 commit／做到一半／不明。"""
    dirty = _dirty(rp)
    out = {"branch": b, "dirty_count": len(dirty), "dirty": dirty[:10], "has_prod": _has_prod(rp, prod),
           "background": "這張 prod 卡的關聯 repo %s 不在 %s 分支，進場沒有幫它 pull" % (rp.name, prod)}
    if not dirty:
        out.update(now="目前在 %s 分支，工作區乾淨" % b,
                   rec="建議切到 %s（回覆「切 prod」即執行 prod_related.py switch，之後進場會自動一併 pull）" % prod)
        return out
    an = analyze(rp, extra_roots)
    parts = ["%s（%s；%s）%d 檔：%s" % (g["card"], g["why"], g["basis"], len(g["files"]), "、".join(g["files"][:3]))
             for g in an["groups"]]
    if an["mechanical"]:
        parts.append("機制狀態檔 %d 檔：%s" % (len(an["mechanical"]), "、".join(an["mechanical"][:3])))
    if an["unknown"]:
        parts.append("不明 %d 檔：%s" % (len(an["unknown"]), "、".join(an["unknown"][:3])))
    out.update(analysis=an, now="目前在 %s 分支，有 %d 個未提交異動——%s" % (b, len(dirty), "；".join(parts)),
               rec=_advice(rp, an, prod))
    return out


def _one(rp, safe_pull, branch, remote_has, prod, extra_roots=()):
    if not rp:
        return {"result": "skip", "note": "找不到 repo（同層目錄與 AI_CORE_REPOS_DIR 都沒有）"}
    left = list(_switch_stashes(rp))
    out = _one_core(rp, safe_pull, branch, remote_has, prod, extra_roots)
    if left:
        out["stash_left"] = [display for _, display, _ in left]
        commands = "；".join(f"{display} → `{_stash_apply(rp, oid)}`" for oid, display, _ in left)
        out["stash_note"] = (f"{rp.name} 還有 {len(left)} 筆切 prod 時留下的暫存。"
                             f"如還沒還原，請回到對應原分支，執行該筆指令並確認結果。{commands}")
    return out


def _one_core(rp, safe_pull, branch, remote_has, prod, extra_roots=()):
    b = branch(rp)
    if b != prod:
        return {"result": "not_on_prod", "note": "不在 %s 分支（%s）：未切、未拉，開發端寫成 ⊢ 待裁" % (prod, b),
                "decide": decide(rp, b, prod, extra_roots)}
    if not remote_has(rp, prod):
        return {"result": "skip", "note": "遠端沒有 %s" % prod}
    try:
        return safe_pull(rp)
    except Exception as e:  # noqa: BLE001 — 他 repo 失敗不擋本卡
        return {"result": "pull_failed", "note": str(e)[:300]}


def pull_related(repo, acs_dir, safe_pull, branch, remote_has, prod="prod"):
    """→ {"related": [...], "related_filled": [...]}；無關聯 repo → {}（呼叫端 out.update 即可）。"""
    out = {}
    try:
        filled = autofill(repo, acs_dir, prod)
    except Exception:  # noqa: BLE001 — 偵測失敗不擋進場
        filled = []
    if filled:
        out["related_filled"] = filled
    me = Path(repo).resolve()
    rows = []
    for name in related_repos(acs_dir):
        rp = resolve(repo, name)
        if rp and rp.resolve() == me:
            continue
        rows.append({"repo": name, **_one(rp, safe_pull, branch, remote_has, prod, (repo,))})
    if rows:
        out["related"] = rows
    return out


def switch(rp, prod="prod", stash=False, extra_roots=()):
    """使用者同意後切 prod。有未提交異動：預設不切，回傳逐檔歸屬分析（analysis＋rec）；
    stash=True（使用者回「先暫存再切」）→ 先收進一筆標名 stash（含未追蹤檔）再切，回傳還原指令。
    本機無 prod 而遠端有 → 建追蹤分支。"""
    rp = Path(rp)
    if not (_git(rp, "rev-parse", "--verify", "-q", "refs/heads/%s" % prod)
            or _git(rp, "rev-parse", "--verify", "-q", "refs/remotes/origin/%s" % prod)):
        return {"result": "refused", "reason": "no_prod", "note": "本機與遠端都沒有 %s 分支" % prod}
    dirty = _dirty(rp)
    src = _git(rp, "branch", "--show-current") or "HEAD"
    stashed = None
    if dirty and not stash:
        d = decide(rp, src, prod, extra_roots)
        return {"result": "refused", "reason": "dirty", "dirty_count": len(dirty), "dirty": dirty[:20],
                "analysis": d.get("analysis"), "now": d["now"], "rec": d["rec"],
                "note": "有未提交異動，未切換；已逐檔分析歸屬，照 rec 先 /git-commit 再切（使用者明說要暫存才用 --stash）"}
    if dirty:
        import time
        label = f"{STASH_TAG}{time.strftime('%y%m%d-%H%M%S')} from {src} [{uuid4().hex}]"
        r = subprocess.run(["git", "-C", str(rp), "stash", "push", "-u", "-m", label], capture_output=True, text=True)
        if r.returncode != 0 or _dirty(rp):
            return {"result": "failed", "reason": "stash", "note": (r.stderr or "").strip()[:300]}
        oid = next((oid for oid, _, name in _switch_stashes(rp) if name == label), None)
        if not oid:
            return {"result": "failed", "reason": "stash", "note": f"找不到本次 stash（{label}），未切換分支"}
        stashed = {"label": label, "files": dirty[:20], "count": len(dirty),
                   "restore": f"git -C {shlex.quote(str(rp.resolve()))} switch {shlex.quote(src)} && {_stash_apply(rp, oid)}"}
    if _git(rp, "rev-parse", "--verify", "-q", "refs/heads/%s" % prod):
        r = subprocess.run(["git", "-C", str(rp), "switch", prod], capture_output=True, text=True)
    else:
        r = subprocess.run(["git", "-C", str(rp), "switch", "-c", prod, "--track", "origin/%s" % prod], capture_output=True, text=True)
    out = {"result": "ok" if r.returncode == 0 else "failed", "branch": _git(rp, "branch", "--show-current"),
           "note": (r.stderr or "").strip()[:300]}
    if stashed:
        out["stashed"] = stashed
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="RelatedReposLaw：detect｜switch")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("detect"); p.add_argument("--acs-dir", required=True)
    p = sub.add_parser("switch"); p.add_argument("--repo", required=True)
    p.add_argument("--stash", action="store_true", help="僅使用者明說要暫存時：異動收進標名 stash 再切（之後每次進場提醒還原）")
    p.add_argument("--from-repo", default=None, help="本卡所在 repo（一併掃它的卡片做歸屬）")
    p = sub.add_parser("referrers"); p.add_argument("--repo", required=True)
    p = sub.add_parser("unlink"); p.add_argument("--acs-dir", required=True); p.add_argument("--name", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "referrers":
        out = {"referrers": [{k: str(v) for k, v in r.items()} for r in referrers(a.repo)]}
    elif a.cmd == "unlink":
        out = {"result": "ok" if unlink(Path(a.acs_dir), a.name) else "noop"}
    elif a.cmd == "detect":
        acs = Path(a.acs_dir).resolve()
        out = {"related_repos": related_repos(acs), "detected": detect(acs.parents[2], acs)}
    else:
        out = switch(a.repo, stash=a.stash, extra_roots=(a.from_repo,) if a.from_repo else ())
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out.get("result", "ok") == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
