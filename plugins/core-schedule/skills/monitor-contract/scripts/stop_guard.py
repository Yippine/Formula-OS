#!/usr/bin/env python3
"""停窗前的保護查核與快照（SuperviseStopLaw Protect／Snapshot；由 supervise.py --stop 呼叫，不自行派送、不殺程序）。

規則：查不到證據＝視為命中保護，不當成沒事；查的範圍有缺口就寫進證據；快照寫完讀回一致才算數。
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import climb as C
import monitor as M

RECENT_MIN = 30
LIVE_CHAIN = ("running", "waiting", "orphan")   # orphan＝擁有者不在線但鏈還在跑
TASK_ID = re.compile(r"<task-id>([\w-]+)</task-id>")


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], capture_output=True, text=True, timeout=30, check=True).stdout


def _status(root: Path) -> list[tuple[str, str]]:
    """→ [(狀態碼, 路徑)]；未追蹤的逐檔列（只列目錄的話，改舊檔不會動到目錄時間）。"""
    parts, out = iter(_git(root, "status", "--porcelain", "-z", "--untracked-files=all").split("\0")), []
    for x in parts:
        if x:
            out.append((x[:2], x[3:]))
            if x[0] in "RC" or x[1] in "RC":
                next(parts, None)          # 改名的原檔名
    return out


def _mtime(p: Path) -> float:
    """最後改動時間；被刪的檔以所在目錄代替；內層 repo（git 只列到目錄）往內查它自己的改動。"""
    if p.is_dir() and not p.is_symlink() and (p / ".git").exists():
        return max([p.stat().st_mtime] + [_mtime(p / x) for _, x in _status(p)])
    while not os.path.lexists(p):
        p = p.parent
    return p.lstat().st_mtime


def git_state(root: Path | None) -> dict | None:
    """單一工作目錄 → {path, head, status, age_min}；讀不到 → None；還沒有 commit → head 空字串。"""
    if root is None:
        return None
    try:
        rows = _status(root)
        times = [_mtime(root / x) for _, x in rows]
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    try:
        head = _git(root, "rev-parse", "HEAD").strip()
    except (OSError, subprocess.SubprocessError):
        head = ""
    return {"path": str(root), "head": head, "status": [f"{c} {x}" for c, x in rows], "age_min": _age(max(times)) if times else None}


def _card_trees(root: Path, acs: str) -> tuple[list[Path] | None, str]:
    """本卡在 worktree 帳本登記的工作目錄 → (路徑, 查核範圍說明)；帳本讀不出來 → (None, 原因)。"""
    only = "只查了主目錄"
    pkg = next((d / "scripts" for d in M._xpkg_dirs("worktree-ledger", M.SELF.parents[3]) if (d / "scripts/worktree_ledger.py").is_file()), None)
    if pkg is None:
        return [], f"沒裝 worktree 帳本，{only}"
    try:
        if str(pkg) not in sys.path:
            sys.path.append(str(pkg))
        import worktree_ledger as L
        res = L.S.read(L.ctx(root, os.environ.get("AICORE_ROOT")), L.TYPE)   # 不用 L.load：它把讀取失敗當成空帳本
        wts = L.worktrees(root)
        if res.get("path") and not isinstance(res.get("items"), list) or not wts:
            return None, "worktree 帳本或清單讀不出來"
        items = res.get("items") or []
        mine, owned = {}, set()
        for it in items:
            hit = [w["path"] for w in wts if w["branch"] == it["id"] or w["path"] == it.get("worktree") or w["branch"] and w["branch"] == it.get("branch")]
            hit = hit or [x for x in [it.get("worktree")] if x and Path(x).is_dir()]
            owned |= set(hit) if it.get("owner_acs") else set()
            if M.same_card(it.get("owner_acs"), acs):
                mine.update(dict.fromkeys(hit))
    except Exception as e:  # noqa: BLE001  跨包讀取，任何失敗都是查不到證據
        return None, f"worktree 帳本讀不出來（{type(e).__name__}）"
    stray = sum(1 for w in wts if not w["main"] and w["path"] not in owned)
    note = f"含本卡 worktree {len(mine)} 個" if mine else f"worktree 帳本沒有本卡的登記，{only}"
    return [Path(x) for x in mine if Path(x) != root], note + (f"；另有 {stray} 個 worktree 查不到歸屬、未查" if stray else "")


def card_git(root: Path | None, acs: str) -> dict | None:
    """主目錄＋本卡 worktree → git_state 加 {trees, scope}；任一處讀不到 → trees=None。主目錄讀不到 → None。"""
    main = git_state(root)
    if main is None or not main["head"]:       # 沒有 HEAD 就寫不出能復原的快照
        return None
    paths, scope = _card_trees(root, acs)
    trees = None if paths is None else [git_state(p) for p in paths]
    if trees and None in trees:
        trees, scope = None, "本卡 worktree 讀不到 git 狀態"
    return dict(main, trees=trees, scope=scope)


def _uncommitted(git: dict | None) -> tuple[bool, str]:
    if git is None:
        return True, "找不到 repo 或讀不到 git 狀態"
    if git["trees"] is None:
        return True, git["scope"]
    dirty = [g for g in (git, *git["trees"]) if g["status"]]
    if not dirty:
        return False, f"工作樹乾淨（{git['scope']}）"
    age = min(g["age_min"] for g in dirty)
    return age < RECENT_MIN, f"{sum(len(g['status']) for g in dirty)} 檔未提交，最後改動 {round(age)} 分前（{git['scope']}）"


def _age(ts: float) -> float:
    return (dt.datetime.now().timestamp() - ts) / 60


def _notified(r: dict) -> set[str]:
    """這列是程式送達的背景工作結束通知 → 結束的 task-id；引用到同樣字樣的一般輸出不算。"""
    att = r.get("attachment") or {}
    text = (r.get("content") if r.get("operation") == "enqueue" else att.get("prompt") if att.get("type") == "queued_command"
            else (r.get("message") or {}).get("content") if (r.get("origin") or {}).get("kind") == "task-notification" else "")
    text = text if isinstance(text, str) else json.dumps(text, ensure_ascii=False)
    return set(TASK_ID.findall(text)) if "<task-notification>" in text else set()


def read_talk(f: Path) -> dict:
    """整份對話檔 → {user: 使用者最後動作 epoch｜None, agents: {還沒收到結束通知的背景子代理: 啟動 epoch}, ok}。
    真人判定沿用 sessions-contract sv_talk；沒有任何來源標記的文字當成本人。讀不懂的列之後若有 RECENT_MIN 前的列，表示它更舊、不影響判斷。"""
    M.sessions()  # 共用跨包定位
    import sv_talk as T
    talk, acts, agents, bad, seen = T._Talk(), [], {}, False, False
    cutoff = dt.datetime.now().timestamp() - RECENT_MIN * 60
    with open(f, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            if not ln.strip():
                continue
            try:
                r = json.loads(ln)
                at = T._epoch(r) if r.get("timestamp") else None
                events = T._events(r, talk.asked)
                for ev in events:
                    talk.feed(*ev)
                    if ev[0] == "system" and ev[2].startswith(T.ESC):
                        acts.append(ev[1])
                if r.get("type") == "user" and not events and not (r.get("isSidechain") or r.get("isCompactSummary")) \
                        and T._text((r.get("message") or {}).get("content") or "").strip():
                    acts.append(T._epoch(r))
                res = r.get("toolUseResult")
                if isinstance(res, dict):
                    aid = res.get("resumedAgentId") or (res.get("agentId") if res.get("isAsync") else None)
                    if aid:
                        agents[aid] = at or 0
                for x in _notified(r):
                    agents.pop(x, None)
            except (ValueError, KeyError, TypeError, AttributeError):
                bad = True
                continue
            if at is not None:
                seen, bad = True, bad and at >= cutoff
    acts += [talk.human] if talk.human else []
    acts += [t for t, _ in talk.queued]    # 排隊還沒送達的話
    return {"user": max(acts, default=None), "agents": agents, "ok": seen and not bad}


def _talk_rows(ccs: str) -> list[tuple[str, bool, str]]:
    """對話檔能證明的兩項：user（使用者 30 分內有沒有動作）、subagent（回合結束後背景子代理還在不在跑）。"""
    f = C.transcript(ccs)
    if not f:
        return [(k, True, "找不到該窗對話檔") for k in ("user", "subagent")]
    try:
        t = read_talk(f)
        subs = [x for x in (f.with_suffix("") / "subagents").rglob("*.jsonl") if C._recent(x)]
        from sv_turn_guard import _session
        born = float(_session(ccs).get("startedAt") or 0) / 1000
    except (ImportError, StopIteration, OSError, ValueError, TypeError) as e:
        return [(k, True, f"對話檔讀不出來（{type(e).__name__}）") for k in ("user", "subagent")]
    if not t["ok"]:
        return [(k, True, "對話檔有讀不懂的內容") for k in ("user", "subagent")]
    age = None if t["user"] is None else _age(t["user"])
    left = [a for a, at in t["agents"].items() if at >= born]    # 本程序啟動前開的子代理已隨舊程序結束
    return [("user", age is not None and age < RECENT_MIN, "整份對話沒有使用者發言" if age is None else f"使用者 {round(age)} 分前發言"),
            ("subagent", bool(left or subs), f"{len(left)} 個背景子代理還沒回報結束" if left
             else f"子代理 {C.ACTIVE_MIN:g} 分內還有動作" if subs else "沒有執行中的子代理")]


def _chain(acs: str) -> tuple[bool, str]:
    """背景鏈登記。chain_guard 每次執行都把上層目錄和 chains/ 一起建好 → 兩者皆無＝從沒用過；只缺 chains/（或指定的位置不存在）＝登記遺失。"""
    d = M.CHAIN_DIR
    try:
        files = sorted(x for x in d.iterdir() if x.suffix == ".json")
    except FileNotFoundError:
        if os.path.lexists(d) or os.path.lexists(d.parent) or os.environ.get("CHAIN_GUARD_DIR"):
            return True, f"背景鏈登記目錄不見了：{d}"
        return False, "這台沒開過背景鏈（從未建立登記目錄）"
    except OSError as e:
        return True, f"背景鏈登記目錄讀不出來（{type(e).__name__}）"
    for f in files:
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
            if not (r["acs"] and r["status"]):
                raise ValueError
            if not M.same_card(r["acs"], acs) or r["status"] not in LIVE_CHAIN:
                continue
            if r.get("kind") == "wait":            # 等待登記沒有 pid，看期限
                live = float(r["deadline"]) > dt.datetime.now().timestamp()
            else:                                  # 沒記 pid＝無從證明已結束
                live = not M._before_boot(r.get("started")) and (not r.get("pids") or any(M.alive(x) for x in r["pids"]))
        except FileNotFoundError:
            continue
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return True, f"背景鏈登記檔讀不出來：{f.name}"
        if live:
            return True, f"背景鏈仍在跑：{r.get('label') or f.stem}"
    return False, "沒有活背景鏈"


def _handoff(acs_dir: Path | None, ccs: str) -> tuple[bool, str]:
    if acs_dir is None:
        return True, "查無卡目錄"
    if not ccs:
        return True, "卡上沒有現任開發端"
    f = acs_dir / "RELAY.json"
    try:
        pending = json.loads(f.read_text(encoding="utf-8")).get("pending") if os.path.lexists(f) else None
    except (OSError, ValueError, AttributeError):
        return True, "RELAY.json 讀不出來"
    return bool(pending), "續開交棒進行中" if pending else "沒有進行中的交棒"


def protect(acs: str, acs_dir: Path | None, ccs: str, git: dict | None) -> list[dict]:
    """逐項 {check, hit, evidence}；任一 hit → 不停窗。渲染與 TTS 都登記成背景鏈，歸 chain。"""
    guard = C.turn_guard(ccs)
    rows = [("turn", bool(guard), guard or "沒有進行中的回合（或已逾回合上限）"),
            ("uncommitted", *_uncommitted(git)),
            ("chain", *_chain(acs)),
            *_talk_rows(ccs),
            ("handoff", *_handoff(acs_dir, ccs))]
    return [{"check": c, "hit": h, "evidence": e} for c, h, e in rows]


def snapshot(hub: str, acs: str, git: dict, last_turn: int, monitors: list[dict], entry: dict) -> Path:
    p = M.STATE_DIR / "supervise" / f"{hub}-stop-{acs}.json"
    data = {"ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "hub": hub, "acs": acs, "head": git["head"],
            "git_status": git["status"], "worktrees": git["trees"], "last_turn": last_turn, "monitors": monitors, "entry": entry}
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(p)
    if json.loads(p.read_text(encoding="utf-8")) != data:
        raise OSError(f"快照讀回不一致：{p}")
    return p
