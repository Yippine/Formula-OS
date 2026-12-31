"""sv_develop.py — session_views 拆分模組：develop-enter／ExclusiveGate／DiscussDigestLaw（逐字搬自 session_views.py 原第 6641–7224 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import contextlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import sv_turn_guard as tg

import host_seat
import inbox_claims
from session_locks import DEVELOP_CLAIM_LOCK, session_lock


# ---------------------------------------------------------------- develop-enter / develop-close（261016 C1）
MODE_TTL_S = 2 * 3600


def _mode_state_path(ccs, project=None):
    """A2（261016 item25）：固定 repo 根（CLAUDE_PROJECT_DIR ≻ git toplevel），不用 cwd。"""
    return _state_dir(project) / ("session-mode-%s.json" % ccs)


def _state_alive(old, sid, stamp):
    """StateGuard 判活：persistent → 其 ACS 仍 active 且本窗仍登記；否則滑動 TTL（max(enabled_at,last_heartbeat)）。"""
    from datetime import datetime
    if old.get("persistent"):
        try:
            d = acs_root(old["acs_session_id"]) / "sessions" / old["acs_session_id"]
            fm = read_session_fm(d)
        except Exception:  # noqa — 讀不到＝已失效
            return False
        if str(fm.get("status") or "active") != "active":
            return False
        r = old.get("role") or "develop"
        if r == "solo":
            return ccs_match(fm.get("solo_ccs"), sid)
        key = "develop_ccs" if r == "develop" else "discuss_ccs"
        return any(ccs_match(x, sid) for x in target_ccs_list(fm, "develop" if key == "develop_ccs" else "discuss"))
    try:
        last = max(datetime.fromisoformat(old.get("enabled_at")),
                   datetime.fromisoformat(old.get("last_heartbeat") or old.get("enabled_at")))
        return (datetime.fromisoformat(stamp) - last).total_seconds() <= MODE_TTL_S
    except (TypeError, ValueError):
        return False


def _mode_state_doc(ccs, acs, role, topic, stamp, hub=False):
    """persistent（C 案 D065.1）：經 /session-develop、/session-discuss 進場者永不逾時，以登記為準（h7 每輪核對）。"""
    doc = {"cc_session_id": ccs, "acs_session_id": acs, "role": role, "topic": topic, "enabled_at": stamp,
           "last_synced_turn": None, "last_heartbeat": stamp, "persistent": True, "hub_entry": bool(hub)}
    host = host_seat.host_info(ccs)   # Codex／agy 窗記下行程，供 ExclusiveGate 判在線；Claude 窗不加欄
    if host:
        doc["host"] = host
    return doc


def _claim_fm(acs_dir, ccs, apply):
    """Claim：develop_ccs←ccs；claude_session_ids 去重 append。只動 frontmatter。→ changed"""
    mp = Path(acs_dir) / "SESSION.md"
    md = mp.read_text(encoding="utf-8")
    m = re.match(r"^---\n.*?\n---", md, re.S)
    if not m:
        raise RuntimeError("SESSION.md 無 frontmatter")
    fm = m.group(0)
    q = '"%s"' % ccs
    fm2 = re.sub(r"(?m)^develop_ccs:.*$", lambda _: "develop_ccs: %s" % q, fm, count=1)
    if fm2 == fm and "develop_ccs:" not in fm:
        fm2 = fm[:-3] + "develop_ccs: %s\n---" % q
    fm2, _ = _fm_list_edit(fm2, "claude_session_ids", add=ccs, match=str.__eq__)
    if apply and fm2 != fm:
        _atomic_write(mp, fm2 + md[m.end():])
    return fm2 != fm


def _enter_pack(acs_dir):
    """ReadLaw（i16③）：進場回報最新交接包路徑＋最上段 Now；存在則免回讀舊 turns。"""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import state_pack as sp
        p = sp.pack_path(acs_dir)
        if p is None:
            return {"path": None, "exists": False}
        return {"path": str(p), "exists": p.is_file(), "latest_now": sp.latest_now(p.read_text(encoding="utf-8")) if p.is_file() else ""}
    except Exception as e:
        return {"path": None, "exists": False, "error": str(e)}


def _set_exempt(ccs, budget):
    """--budget off|N|clear → session_budget.py --set-exempt（只對本窗有效）。"""
    p = locate_budget()
    if not p or not ccs:
        return {"error": "找不到 session_budget.py 或缺 ccs"}
    r = subprocess.run([sys.executable, str(p), ccs, "--set-exempt", str(budget)], capture_output=True, text=True, timeout=30)
    try:
        return json.loads(r.stdout)
    except Exception:
        return {"error": (r.stderr or r.stdout).strip()}


def _develop_ai_max(acs_dir):
    d = Path(acs_dir)
    tdir = d / "turns" / "develop" if _is_split(d) else d / "turns"
    return _max_idx([p.name for p in tdir.glob("*-ai.md")]) if tdir.is_dir() else 0


def _relay_reader_enter(acs_dir, out):
    rh = __import__("relay_role_gate").reader_hint(acs_dir, out["unread"])
    if rh:
        out["relay_reader"], out["_rr_next"] = rh, rh + "；"


def _develop_unread(acs_dir, off):
    return inbox_claims.unread(Path(acs_dir), off or 0, None, None)


def _develop_peer_unknown(acs_dir, fm, ccs, live):
    from sv_host_bell import seat_presence

    peers = [sid for sid in target_ccs_list(fm, "develop") if not ccs_match(sid, ccs)]
    if not peers:
        return False
    presence = seat_presence(peers, live_from_sessions() if live is None else live, acs_dir, legacy_match=True)
    return any(o["status"] == "unknown" for o in presence.values())


def _takeover_check(acs_dir, ccs, out, live, jobs, force):
    """認領前看舊開發端 → (舊 ccs, 工作清單, 擋下原因)；原因空字串＝可認領。"""
    fm = read_session_fm(acs_dir)
    prev = str(fm.get("develop_ccs") or "")
    if _develop_peer_unknown(acs_dir, fm, ccs, live):
        out["old_develop_warning"] = "舊座位在線狀態未知"
    if not prev or ccs_match(prev, ccs) or force:
        return prev, jobs, ""
    seen = live_from_sessions() if live is None else live
    jobs = tg.snapshot() if jobs is None else jobs
    why = tg.observe(prev, {"jobs": jobs, "live": seen}, directory=acs_dir)
    return prev, jobs, out.get("old_develop_warning") or why


def _claim_develop(acs_dir, ccs, out, live, jobs, force, ticket, apply):
    # shell_entry 已核對票據與完整 ccs，失效票據在呼叫前已返回。
    prev, jobs, held = _takeover_check(acs_dir, ccs, out, live, jobs, force or ticket)
    if held:
        if out["shell"]:
            out["shell"]["_rollback"] = True
        out.update(result="TurnGuard", note=held, claimed=False)
    else:
        out["claimed"] = _claim_fm(acs_dir, ccs, apply)
    return prev, jobs


def develop_enter(acs_dir, acs, ccs, apply=False, force=False, project=None, now=None, budget=None, hub=False, prod=False,
                  live=None, no_consume=False, jobs=None, shell_switch=None, here=False):
    """session-develop Step 1–5 機械段：Claim → ModeOn（StateGuard）→ 列未消費交辦 → consume-mark。
    讀交辦內容仍由模型逐檔 Read（unread 依序）；mark 先行＝列出即視為本窗承接（同 ConsumeMark 只進不退）。"""
    if not ccs:
        raise RuntimeError("CCID 空（$CLAUDE_CODE_SESSION_ID 未設），拒絕綁定（防誤綁他窗）")
    stamp = _tw_now(now)
    out = {"acs": acs, "ccs": ccs, "apply": bool(apply)}
    sp = _mode_state_path(ccs, project)
    try:
        old = json.loads(sp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = None
    if old and old.get("acs_session_id") not in (None, acs) and not force:
        if _state_alive(old, ccs, stamp):
            out.update(result="StateGuard", note="本窗 session-mode 綁 %s 且仍有效；確認後加 --force" % old["acs_session_id"])
            return out
    gate = exclusive_gate(acs_dir, ccs, "relay", force, live, False)   # r22 ExclusiveGate：solo 在線 → 問一次／--force 接手
    if gate.get("result"):
        out.update(gate)
        return out
    out["exclusive"] = gate
    pr = _enter_prod(acs_dir, acs, "develop", prod, apply)   # 先 pull 再列 unread（看得到對端機的新 turn）
    if pr and pr.get("result") == "ProdBranchGuard":
        out.update(result="ProdBranchGuard", note=pr["note"])
        return out
    out["prod"] = pr
    lock = session_lock(acs_dir, apply or (Path(acs_dir) / inbox_claims.NAME).exists())
    with lock, shell_entry(acs, "develop", ccs, apply, ticket=shell_switch,
                                      entry_args=shell_entry_flags(hub=hub, prod=prod, here=here, force=force, budget=budget)) as claim:
        out["shell"] = claim
        if claim and claim["action"] == "switch":
            return dict(out, result="ShellSwitch", **{k: claim[k] for k in ("next", "note") if k in claim})
        if apply:
            gate = _exclusive_locked(acs_dir, ccs, "relay", force, live, True)
            if gate.get("result"):
                if claim:
                    claim["_rollback"] = True
                return dict(out, **gate)
            out["exclusive"] = gate
        prev, jobs = _claim_develop(acs_dir, ccs, out, live, jobs, force, shell_switch, apply)
        if out.get("result"):
            return out
        _enter_inbox(Path(acs_dir), acs, ccs, sp, stamp, hub, apply, no_consume, out)
    if apply:
        try:
            handoff_mark_path(ccs, project).unlink()   # 本窗重新認領 → 解除自己的交棒標記
        except OSError:
            pass
    if prev and not ccs_match(prev, ccs):
        out["old_develop"] = old_develop_handoff(acs_dir, acs, prev, apply, jobs, project)
    if hub:
        dups = busy_develop_dups(_agents_or_empty() if jobs is None else jobs)
        out["busy_develop_dups"] = dups   # 中心自查：同卡 >1 個在忙開發端 → 先停已交棒者再派送
    out["mode"] = str(sp)
    out["hub"] = _enter_hub(acs_dir, hub, apply, now)
    __import__("callback_batch").collect_unread(acs_dir, out)
    out["pack"] = _enter_pack(acs_dir)
    _relay_reader_enter(acs_dir, out)   # 送件形狀·讀取端：收件含參考段 → next 首句提示 R＝未驗證參考
    _goal_enter(acs_dir, out)   # GoalFreshLaw：進場即看到 goal 是否落後使用者最新交辦
    _chain_enter(acs, ccs, apply, out)   # ChainOwnerLaw（261125）：本卡活背景鏈改由本窗擁有，next 首句要求掛監看
    _worktree_enter(acs, out)   # WorktreeLedgerLaw（261127）：本卡保留 worktree（接手路徑）＋本 repo 可收項
    monitor_enter(acs, ccs, "develop", out)   # InheritLaw（261130）：同卡同角色舊窗監看 → 照抄指令交接
    from sv_supervise import model_enter   # ModelWatchLaw：上一窗降級 → 先複查
    model_enter(acs, ccs, out)
    if budget is not None:
        out["budget_exempt"] = _set_exempt(ccs, budget)
    first = ("先 Read 交接包 %s（最上段 Now＋本體），再" % out["pack"]["path"]) if out["pack"].get("exists") else ""
    out["next"] = out.pop("_chain_next", "") + out.pop("_wt_next", "") + first + out.pop("_rr_next", "") + ("逐檔 Read unread（依序）→ 執行" if out["unread"] else
                           ("無未消費交辦 → 依交接包 Next 執行" if first else "無未消費交辦 → session-read 最近 develop turns 建脈絡"))
    intake_enter(acs_dir, out, apply=apply)   # IntakeLaw（261130）：tasklist.open[]＋交辦先登記 TASKLIST
    reviewed_enter(acs_dir, out, apply=apply)   # SeenDraftLaw（261220）：使用者看過的 md 稿立基底，改了收工自動標差異
    out["result"] = "ok"
    return out

def _enter_inbox(d, acs, ccs, sp, stamp, hub, apply, no_consume, out):
    result = inbox_claims.consume(d, apply, ccs, preview=no_consume, entering=True)
    off = result["offset_before"]
    out["unread"] = result["unread"]
    out["consume"] = {"skipped": True, "offset": off, **inbox_claims.notice(result)} if no_consume else result
    if apply:
        sp.parent.mkdir(parents=True, exist_ok=True)
        doc = _mode_state_doc(ccs, acs, "develop", None, stamp, hub)
        doc.update(enter_offset=off, enter_ai_max=_develop_ai_max(d))
        _atomic_write(sp, json.dumps(doc, ensure_ascii=False))


def _worktree_enter(acs, out, repo=None):
    """WorktreeLedgerLaw（261127 worktree-ledger）：本 repo 帳本中 owner＝本 ACS 的保留 worktree → out["worktrees"]＋next 提示接手路徑；
    可收項（非 keep 且內容已在 dev）只列數；revivable＝本 ACS 被回收器收掉的 archive 標籤＋落差判定（復活優先，261127 交辦 011）。唯讀（不寫帳）；fail-silent：帳本缺／包未裝不擋進場。"""
    try:
        from sv_config import xpkg_path
        sc = xpkg_path("worktree-ledger", "scripts/worktree_ledger.py")
        if sc is None:
            return
        r = subprocess.run([sys.executable, str(sc), "enter", "--acs", acs, "--repo",
                            repo or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd(), "--json"],
                           capture_output=True, text=True, timeout=30)
        v = json.loads(r.stdout or "{}")
        if not isinstance(v, dict) or not (v.get("mine") or v.get("mine_released") or v.get("reapable") or v.get("revivable")):
            return
        out["worktrees"] = {k: v.get(k) for k in ("ledger", "mine", "mine_released", "reapable", "ownerless", "revivable")}
        hint = "；".join(x for x in (v.get("next_revive"), v.get("next")) if x)
        if hint:
            out["_wt_next"] = hint + "；再 "
    except Exception as e:  # noqa: BLE001
        out["worktrees_error"] = repr(e)[:200]


def monitor_enter(acs, ccs, role, out, next_key="_chain_next"):
    """InheritLaw／PeerLaw：同卡同角色他窗的啟用監看
    → out["monitors"]{inherit[recreate＝照抄的 create --takeover，新窗重掛後舊窗那筆自動標已交接並結束], peers[同卡他角色]}；
    next 首句要求同輪重掛。唯讀；fail-silent：monitor 包未裝不擋進場。"""
    try:
        from sv_config import xpkg_path
        sc = xpkg_path("monitor-contract", "scripts/monitor.py")
        if sc is None:
            return
        r = subprocess.run([sys.executable, str(sc), "inherit", "--acs", acs, "--role", role, "--ccs", ccs],
                           capture_output=True, text=True, timeout=30)
        v = json.loads(r.stdout or "{}")
        if not (v.get("inherit") or v.get("peers")):
            return
        out["monitors"] = {"inherit": v.get("inherit") or [], "peers": v.get("peers") or []}
        if v.get("inherit"):
            out[next_key] = out.get(next_key, "") + (
                "舊窗有 %d 個本卡%s端監看待交接：同輪照 monitors.inherit[].recreate 重掛（舊窗那筆自動結束）%s"
                % (len(v["inherit"]), "開發" if role == "develop" else "討論", "，再 " if next_key == "_chain_next" else ""))
    except Exception as e:  # noqa: BLE001
        out["monitors_error"] = repr(e)[:200]


def _chain_enter(acs, ccs, apply, out):
    """ChainOwnerLaw（261125 使用者二次警告）：進場即接手本卡所有活背景鏈（chain_guard adopt）→ out["chains"]；
    next 首句要求同輪 Monitor 掛 `chain_guard.py follow --id`（鏈 ended／idle 自行結束＝UntilLaw）；佇列已跑完／閒置的鏈只轉擁有權、
    不要求監看。fail-silent：看守失敗不擋進場。"""
    try:
        import chain_guard as cg
        mine = [r for r in cg.records() if r.get("acs") == acs and r.get("status") in ("running", "orphan", "waiting", "idle")
                and (r.get("kind") != "chain" or cg.alive(r))]
        if apply and mine:
            cg.adopt(ccs, acs=acs)   # idle 鏈也轉擁有權（再有新事件時喚的是本窗），但不列入要監看
        live = [r for r in mine if r.get("kind") != "chain" or cg.phase(r) == "active"]
        if not live:
            return
        out["chains"] = [{"id": r["id"], "kind": r.get("kind"), "label": r.get("label"), "log": r.get("log"),
                          "pids": r.get("pids"), "prev_owner": str(r.get("owner"))[:8]} for r in live]
        cmds = "、".join("`%s`" % cg.follow_cmd(r) for r in live if r.get("kind") == "chain")
        out["_chain_next"] = ("本卡有 %d 條仍在做事的背景鏈已轉由本窗擁有：同輪用 Monitor 掛 %s（鏈跑完／閒置會自行結束，結束後不重掛）"
                              "並在 progress 寫一行進度，再 " % (len(live), cmds)) if cmds else ""
    except Exception as e:  # noqa: BLE001
        out["chains_error"] = repr(e)[:200]


# ---------------------------------------------------------------- ExclusiveGate／solo-enter（r22 §3、§6 328；261025 D303.1=y）
def _fm_owners(acs_dir):
    """SESSION.md 登記 → {relay: [develop_ccs＋discuss_ccs], solo: [solo_ccs]}（去重、略空值）。"""
    fm = read_session_fm(acs_dir)
    relay = target_ccs_list(fm, "develop") + target_ccs_list(fm, "discuss")
    solo = [str(fm["solo_ccs"])] if fm.get("solo_ccs") else []
    return {"relay": list(dict.fromkeys(relay)), "solo": solo}


def exclusive_gate(acs_dir, ccs, mode, force=False, live=None, apply=False):
    """ACS 同時只有一種擁有方式（接力 develop／discuss｜solo）。新進場一方 mode∈{solo, relay}：
    對方登記中且在線 ∧ ¬force → {result: ExclusiveGate, ask}（模型問使用者一次，y 後帶 --force 重跑）；
    force 或對方離線 → 清掉對方登記（只動 frontmatter）；被清的一方由 h7 在其下一輪偵測易主自動關 mode＝做完當輪才停。
    → {} 無對方｜{result: ExclusiveGate,…}｜{cleared: [ccs8], closed_live: [ccs8]}"""
    with session_lock(acs_dir, apply):
        return _exclusive_locked(acs_dir, ccs, mode, force, live, apply)


def _exclusive_locked(acs_dir, ccs, mode, force, live, apply):
    own = _fm_owners(acs_dir)
    other = own["relay"] if mode == "solo" else own["solo"]
    other = [c for c in other if not ccs_match(c, ccs)]
    if not other:
        return {}
    from sv_host_bell import seat_presence
    presence = seat_presence(other, live_from_sessions() if live is None else live, acs_dir, legacy_match=True)
    if not force and any(o["status"] == "unknown" for o in presence.values()):
        return {"result": "ExclusiveGate", "presence": presence,
                "ask": "無法確認對方座位的在線狀態，保留原登記。確認對方已關後加 --force。"}
    online = [sid for sid, observation in presence.items() if observation["status"] == "online"]
    if online and not force:
        who = "開發端／討論端" if mode == "solo" else "solo 端"
        return {"result": "ExclusiveGate", "online": [ccs8(c) for c in online],
                "ask": ("此 ACS 目前由 %s（%s）使用中。ACS 同時只能一種擁有方式：要改由本窗接手嗎？"
                        "接手會登記本窗並關掉對方的 session 模式（對方做完當前這一輪才停）。y → 同指令加 --force"
                        % (who, "、".join(ccs8(c) for c in online)))}
    if apply:
        mp, md, m = _fm_split(acs_dir)
        fm2 = m.group(0)
        if mode == "solo":
            if re.search(r"(?m)^develop_ccs:", fm2):
                fm2 = _fm_set_scalar(fm2, "develop_ccs", None)
            for c in own["relay"]:
                fm2, _ = _fm_list_edit(fm2, "discuss_ccs", remove=c)
            if re.search(r"(?m)^discuss_last:", fm2):
                fm2 = _fm_set_scalar(fm2, "discuss_last", None)
        else:
            fm2 = _fm_set_scalar(fm2, "solo_ccs", None)
        if fm2 != m.group(0):
            _atomic_write(mp, fm2 + md[m.end():])
    return {"cleared": [ccs8(c) for c in other], "closed_live": [ccs8(c) for c in online]}


def cmd_solo_enter(args):
    """solo 端進場轉呼 solo.py（r22 §3；入口仍是 session_views.py solo-enter）。"""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import solo
    return solo.main(args.rest)


def cmd_scroll(args):
    """卷軸子命令轉呼 scroll.py（r22 §1；單一入口仍是 session_views.py）。"""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import scroll
    return scroll.main(args.rest)


def _main_checkout(cur):
    """cur 在 git worktree 內 → 主工作目錄；否則 None。"""
    r = subprocess.run(["git", "-C", str(cur), "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True)
    g = Path(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
    return g.parent if g and g.name == ".git" else None


def cwd_place(cur, root):
    """工作目錄 cur 相對 ACS 根 root 的位置 → repo（本 repo 或其 worktree 內）｜castle（Repo 中心端）｜home（只靠家目錄的 .ai-core 對上，
    實際不在任何 repo）｜None（對不上）。"""
    cur, rr, c, home = Path(cur), Path(root).resolve(), castle_dir(), Path.home().resolve()
    seen = None
    main = _main_checkout(cur)
    for d in (cur, *cur.parents, *((main,) if main else ())):   # 子目錄（如 repo/.claude）往上找 repo 根；worktree 看主工作目錄
        if (d / ".ai-core").exists() and (d / ".ai-core").resolve() == rr:
            if d.resolve() != home:
                return "repo"
            seen = seen or "home"
        if c and d.resolve() == c.resolve():
            seen = "castle"
    return seen


def strict_repo():
    """config cwd_guard.strict_repo（FOS issue 5，預設 false）：true → 中心端與家目錄都不算數，本窗必須在本卡 repo。"""
    try:
        return bool((load_config(None).get("cwd_guard") or {}).get("strict_repo"))
    except Exception:  # noqa: BLE001
        return False


def _has_repo(want, root):
    """want 是真的專案目錄（非家目錄）且 .ai-core＝ACS 根。"""
    return want.resolve() != Path.home().resolve() and (want / ".ai-core").exists() \
        and (want / ".ai-core").resolve() == Path(root).resolve()


def cwd_guard(arg, here=False, cwd=None):
    """CwdGuard：本窗工作目錄須是此 ACS 的 Repo（.ai-core 實體＝ACS 根）或 Repo 中心端；
    否則每次 Bash 都被退回錯誤 repo、腳本推錯 repo／ACS 根 → 不進場，請使用者在正確路徑重開；--here＝使用者明定就在此開。
    只靠家目錄對上者預設放行並於 cwd_warnings 提示；strict_repo 時一併擋。→ None｜dict"""
    if here:
        return None
    _, repo, acs, root = acs_dir_of(arg)
    cur = Path(cwd or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    try:
        place = cwd_place(cur, root)
        if place == "repo" or (place and not strict_repo()):
            return None
        want = spawn_cwd(repo, root)
        if place == "home" and not _has_repo(want, root):   # 沒有任何 repo 掛這個 ACS 根 → 無處可重開，不擋
            return None
    except OSError:
        return None
    return {"acs": acs, "result": "CwdGuard", "cwd": str(cur), "expect": str(want),
            "message": "本窗開在 %s，不是此 ACS 的 Repo（應為 %s）：每次指令都會被退回錯誤 repo。請在正確路徑重開本端；"
                       "若使用者明定就要在此路徑開，改加 --here" % (cur, want)}


def cwd_warnings(arg, cwd=None):
    """進場時的目錄提醒（FOS issue 5）→ [白話一句]：AI_CORE_REPOS_DIR 未設／本窗只靠家目錄對上 ACS 根。"""
    out = []
    try:
        _, repo, _, root = acs_dir_of(arg)
        if not repos_dir():
            out.append("AI_CORE_REPOS_DIR 未設定：找不到同層的其他 repo，開窗位置可能判斷錯誤。請寫進 ~/.ai-core/config/.env")
        cur = Path(cwd or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
        if cwd_place(cur, root) == "home":
            want = spawn_cwd(repo, root)
            if _has_repo(want, root):
                out.append("本窗開在 %s，不在任何 repo 內，專案的 hook 與技能不會載入；建議改在 %s 開" % (cur, want))
    except Exception:  # noqa: BLE001 — 提醒失敗不擋進場
        pass
    return out


def enter_cwd_note(args, ccs, out):
    """進場成功後（develop／discuss／solo 共用）：目錄提醒寫 out["cwd_warn"]；--here 記進本窗 mode 檔，之後接續不會被當成開錯目錄。"""
    if out.get("result") != "ok":
        return out
    here = getattr(args, "here", False)
    warn = [] if here else cwd_warnings(args.acs)
    if warn:
        out["cwd_warn"] = warn
    if here and args.apply:
        sp = _mode_state_path(ccs)
        try:
            doc = json.loads(sp.read_text(encoding="utf-8"))
            _atomic_write(sp, json.dumps(dict(doc, here=True), ensure_ascii=False))
        except (OSError, ValueError):
            pass
    return out


def resume_cwd_ok(j, repo, root):
    """接續前檢查（FOS issue 5）：job 的 cwd 在本卡 repo 或中心端（strict_repo 時只認 repo）→ True。
    使用者曾以 --here 指定、沒記 cwd、或本機沒有對應 repo 可改開者一律 True（維持接續）。"""
    try:
        if not j.get("cwd") or _job_mode_state(j).get("here"):
            return True
        place = cwd_place(j["cwd"], root)
        if place == "repo" or (place == "castle" and not strict_repo()):
            return True
        return not _has_repo(spawn_cwd(repo, root), root)
    except Exception:  # noqa: BLE001
        return True


def _hub_scroll_refresh(acs_dir, out, apply):
    """HubEnterRefresh（261029 D105.1；261225 i49 不等寫完）：中心 ACS（正式中心）兩端進場成功 → 彙整中心卷軸排進背景佇列，進場立刻回來
    （個人中心一次重排要數十秒）；補寫程序照舊合併、重試。不能開背景程序（AICORE_SCROLL_NO_SPAWN）→ 就地彙整。
    失敗只記 hub_scroll.error，不擋進場。"""
    if not apply or out.get("result") != "ok" or not hub_name(read_session_fm(acs_dir)):
        return out
    try:
        name = Path(acs_dir).name
        if os.environ.get("AICORE_SCROLL_NO_SPAWN"):
            import scroll_hub
            out["hub_scroll"] = scroll_hub.refresh(name, apply=True).get("hubs")
        else:
            import scroll_queue
            out["hub_scroll"] = {"queued": scroll_queue.enqueue(Path(acs_dir), name, "hub-refresh", {}, "enter", renew=True)}
    except Exception as e:  # noqa: BLE001
        out["hub_scroll"] = {"error": repr(e)[-200:]}
    return out


def _mark_mode_produced(ccs, acs, project=None, *, step=None):
    """261115 交辦 564：develop-close 入帳（digested）不寫 turn，但已處理交辦 → 本窗 mode 狀態記 produced，
    next-guard 視同有產出、不把已讀位置退回進場前（防下一代重派、重複開卡）。"""
    sp = _mode_state_path(ccs, project)
    try:
        st = json.loads(sp.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        if step is not None:
            if isinstance(e, FileNotFoundError):
                step.update(status="skipped", reason="本窗無 mode 狀態檔")
            else:
                step.update(status="error", reason="讀取 mode 狀態檔失敗")
        return
    if st.get("acs_session_id") != acs or st.get("role") != "develop" or st.get("produced"):
        if step is not None:
            step.update(status="skipped", reason="本窗已標記產出或未以開發端綁定此 ACS")
        return
    st["produced"] = True
    _atomic_write(sp, json.dumps(st, ensure_ascii=False))


def next_guard(acs_dir, acs, ccs, apply=False, project=None, now=None):
    """261102 NextClaimLaw：/session-next 不必先 /session-develop。
    本窗未以 develop 綁此 ACS → 認領但不讀信箱（no_consume）→ claimed；
    已綁且進場後開發端沒有新 ai turn → 已讀位置退回進場前 → rolled_back（誤按 /session-develop 再 /session-next 時交辦不被吞）；
    已綁且有產出（新 ai turn，或 develop-close 入帳 digested，261115 交辦 564）→ ok（照常收尾）。"""
    if not ccs:
        raise RuntimeError("CCID 空（$CLAUDE_CODE_SESSION_ID 未設），拒絕綁定（防誤綁他窗）")
    sp = _mode_state_path(ccs, project)
    try:
        st = json.loads(sp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = None
    if not st or st.get("acs_session_id") != acs or st.get("role") != "develop":
        r = develop_enter(acs_dir, acs, ccs, apply=apply, project=project, now=now, no_consume=True)
        if r.get("result") != "ok":
            return r
        return {"acs": acs, "result": "claimed", "apply": bool(apply), "unread_left": r["unread"], **inbox_claims.notice(r["consume"])}
    with session_lock(acs_dir, apply or (Path(acs_dir) / inbox_claims.NAME).exists()):
        try:
            st = json.loads(sp.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            st = {}
        if st.get("acs_session_id") != acs or st.get("role") != "develop":
            return dict(acs=acs, result="ok", apply=bool(apply))
        return inbox_claims.rollback(Path(acs_dir), acs, ccs, st, apply, _develop_ai_max(acs_dir))


def cmd_next_guard(args):
    try:
        acs_dir, _, acs, _ = acs_dir_of(args.acs)
        return _emit(next_guard(acs_dir, acs, args.ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", ""), apply=args.apply))
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2


def cmd_develop_enter(args):
    try:
        acs_dir, _, acs, _ = acs_dir_of(args.acs)
        g = cwd_guard(args.acs, getattr(args, "here", False))
        if g:
            return _emit(g)
        if args.apply:   # IdentityHeal：任何啟動途徑進場都自補名＋色（stderr，不污染 JSON）
            for line in heal_ccs(args.ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", ""), args.config if hasattr(args, "config") else None):
                print(line, file=sys.stderr)
        ccs = args.ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
        res = develop_enter(acs_dir, acs, ccs, apply=args.apply, force=args.force, budget=args.budget, hub=args.hub,
                            prod=getattr(args, "prod", False), shell_switch=getattr(args, "shell_switch", None), here=getattr(args, "here", False))
        return _emit(_hub_scroll_refresh(acs_dir, enter_cwd_note(args, ccs, res), args.apply))
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2


FLUSH_REASONS = ("user-asked", "apology", "session-next")


def flush_requested(args):
    """r05 D5 強制回須寫理由：--flush 必帶 --flush-reason ∈ FLUSH_REASONS（使用者明說要立即回｜認錯致歉｜session-next 終輪），
    否則 RuntimeError（原「模型自覺該回就 --flush」只靠 memory 約束，057／405 即犯）。→ bool"""
    if not getattr(args, "flush", False):
        return False
    if getattr(args, "flush_reason", None) not in FLUSH_REASONS:
        raise RuntimeError("--flush 須帶 --flush-reason {%s}（r05 D5：無待裁的肯定／轉述／已派出不得強制回）" % "|".join(FLUSH_REASONS))
    return True


def hub_digest_decide(acs_dir, src, ccs=None, flush=False, *, step=None):
    """HubDigestLawdevelop-close 機械判定 → None（照常寫 T1）｜{"count": 併入後筆數}（改入摘要帳）。
    入帳條件全成立：中心 ACS（formal／temp）∧ 非 --flush（須帶理由）∧ 草稿無可動作項（reply_actionable，含 DissentRule）
    （HubDigestLaw 入帳不看筆數 261106：不再看門檻，無動作項不論幾筆恆入帳；下一則有動作項的 T1 只附一行）。
    r05 D5（261029）：拿掉「本窗有未答 user 半步（開發端直接提問）→ 一定寫 T1」例外（057／405 型肯定文成因）；
    入帳輪改把該 user 半步標 ai_skipped=digested（h3 孤兒閘視同已答）。"""
    if flush:
        reason = "--flush 指定寫 T1"
    elif not hub_kind(read_session_fm(acs_dir)):
        reason = "非中心 ACS"
    elif reply_actionable(src):
        reason = "草稿有可動作項"
    elif has_result(src):
        reason = "草稿已有結果"
    else:
        return {"count": len(hub_digest_load(acs_dir)) + 1}
    if step is not None:
        step.update(status="skipped", reason=reason)
    return None


# ResultLaw（261106 交辦 238，
# 不給看的是重述你提過的需求、只說已委派誰、累積幾筆；推翻 HubDigestLaw「無待裁即入摘要帳」）：
# 有結果的輪次照常寫 turn 上卷軸；只剩「已派／已轉交」與重述需求的輪次才入摘要帳（純內部留檔，任何使用者可見處都不出現）。
RESULT_SKIP_RE = re.compile(r"^\s*(?:⟨[^⟩]*⟩|進度：|\+\s*verdict\b|⊢\s*你\s*[:：]\s*無\s*$|>|#|$)")
RESULT_DISPATCH_RE = re.compile(r"已派|已轉交|已委派|已交辦|已轉(?:給|回|交)|已轉(?!換|成|為|好|正|出)[^\n，,。；]{0,24}?(?:卡|端|中心)|已交(?!付|貨|件|出|易)[^\n，,。；]{0,24}?(?:卡|端|中心)|已請.{0,24}?(?:卡|端|中心)|併入.{0,16}?(?:卡|派)|會在.{0,10}回報|做完.{0,10}回報|已收到|收到回報|進度正常|已照做|照辦|沒有新(?:結果|進展)")


RESULT_NOISE_RE = re.compile(r"(?:測試|tests?)\s*\d+\s*(?:個|項)?\s*(?:全)?(?:過|通過|passed|PASS)|\bcommit(?:ted)?\b|\b[0-9a-f]{7,40}\b|不用動作|無需動作|[［\[]中心[］\]]")


def has_result(src):
    """草稿有沒有「結果」：任一實質行（T1 的 Q／S 行取「→」之後）不是派工／轉交句 → True。只剩派工、引用（>）與標頭 → False。"""
    for l in (src or "").split("\n"):
        if RESULT_SKIP_RE.match(l):
            continue
        s = l.split("→", 1)[1] if "→" in l else l
        s = re.sub(r"^\s*(?:[QSDT]\d*\s+|[-*]\s+|\d+[.、]\s*)", "", s).strip()
        s = RESULT_NOISE_RE.sub("", s).strip(" ，,；;。、")
        if len(s) < 6 or RESULT_DISPATCH_RE.search(s):
            continue
        return True
    return False


# ---------------------------------------------------------------- DiscussDigestLaw
# 中心討論端 /session-reply 直答也進摘要帳：使用者回饋。
# 專用入口 discuss-reply（turn-write 其餘呼叫者不受影響）：中心 ACS ∧ 非 --flush ∧ 無 ask（卷軸 ？提問待答）∧ 草稿無可動作項
# ∧ 入帳後未達門檻 → 不寫 turn、不產 plain，草稿入 HUB-DIGEST.ndjson，本窗 user 半步標 ai_skipped=digested（h3 視同已答）；
# 否則照常 turn-write（達門檻／--flush 時連同摘要帳一併帶出後清帳）。
DISCUSS_ACTION_RE = re.compile(r"要你決定|待批|待裁|D\{turn\}|D\d+\.\d+\s*[:：]|推翻")
DISCUSS_TODO_RE = re.compile(r"^\s*(?:📌\s*)?要你做\s*[:：]\s*(.*)$")
DISCUSS_ASK_LINE_RE = re.compile(r"[？?]\s*$")


def discuss_actionable(content):
    """討論端直答是否含使用者可動作項（保守：寧可回也不誤吞）：⊢ 可動作行（t1_actionable）｜要你決定／待批／待裁／D 編號
    ｜「要你做：」去掉不用動作後仍有字｜非引用行以問號收尾（AI 反問使用者）｜DissentRule（答覆是不對／有保留，r05 D1）。"""
    if reply_actionable(content):
        return True
    for l in (content or "").split("\n"):
        s = l.strip()
        if not s or s.startswith(">"):
            continue
        m = DISCUSS_TODO_RE.match(s)
        if m:
            if NO_ACTION_FILLER_RE.sub("", m.group(1)).strip() not in ("", "無", "沒有"):
                return True
            continue
        if DISCUSS_ACTION_RE.search(s) or DISCUSS_ASK_LINE_RE.search(s):
            return True
    return False


def discuss_digest_decide(acs_dir, src, ask=False, flush=False):
    """→ None（照常寫 turn）｜{"count": 併入後筆數}（改入摘要帳）。HubDigestLaw 入帳不看筆數（261106）：不看門檻，無動作項恆入帳。"""
    if flush or ask or not hub_kind(read_session_fm(acs_dir)) or discuss_actionable(src) or has_result(src):
        return None
    return {"count": len(hub_digest_load(acs_dir)) + 1}


def _mark_user_digested(acs_dir, ccs=None, topic=None, role="discuss", *,
                        text="", closing=False, report=None, locked=False, step=None):
    """入帳輪：本窗未答 user 半步標 ai_skipped=digested（PairLaw／h3 視同已答）→ user index｜None。
    role=develop：r05 D5 開發端直接提問但無可動作項亦入帳，同樣標記。"""
    acs_dir = Path(acs_dir)
    with contextlib.nullcontext() if locked else _card_lock(acs_dir / TURN_LOCK_NAME):
        if role == "develop":
            (report if report is not None else {}).update(inbox_claims.finish(acs_dir, ccs, text=text, closing=closing))
        lp = acs_dir / "SESSIONLIST.json"
        try:
            sl = json.loads(lp.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            if step is not None:
                if isinstance(e, FileNotFoundError):
                    step.update(status="skipped", reason="無 SESSIONLIST")
                else:
                    step.update(status="error", reason="讀取 SESSIONLIST 失敗")
            return None
        u = _tw_open_user(acs_dir, sl.get("turns") or [], _tw_dir(acs_dir, role, "ai", topic), ccs8(ccs) or None)
        if u is None:
            if step is not None:
                step.update(status="skipped", reason="無未答 user 半步")
            return None
        u["ai_skipped"] = "digested"
        sl["generated_at"] = _tw_now()
        _atomic_write(lp, json.dumps(sl, ensure_ascii=False, indent=2) + "\n")
        return int(u["index"])


def _consume_first(acs_dir):
    """ConsumeFirstLaw（work.L18）：使用者下過 /session-reply 卻還沒 consume → 擋直答的結果 dict；無待消費 → None（入口強制，不靠 skill 文字）。"""
    pend = __import__("scroll_plan").reply_pending(acs_dir)
    if pend is None:
        return None
    return {"result": "consume_first", "turn": None, "user_turn": str(pend),
            "next": "python3 session_views.py scroll consume %s --role discuss --brief --fast --chat-file %s" % (acs_dir.name, pend),
            "note": "使用者本輪下了 /session-reply 但尚未送出卷軸：先跑 next 欄的 consume，再回答他附的那句話"}


def discuss_reply(acs_dir, src, ccs=None, model=None, topic=None, ask=False, flush=False, apply=False, keep=False,
                  distinct=False):
    """/session-reply Step 4 直答唯一入口（DiscussDigestLaw）→ dict(result=digested｜written｜skipped｜dry-run, …)。"""
    import item_pointer

    acs_dir = Path(acs_dir)
    if not (acs_dir / "SESSION.md").is_file():
        raise RuntimeError("找不到 ACS：%s" % acs_dir)
    if not (src or "").strip():
        raise RuntimeError("內容為空，拒絕落檔")
    sid = ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if topic is None:
        topic = _own_mode_state(acs_dir, sid).get("topic") or None
    pend = _consume_first(acs_dir) if apply else None
    if pend is not None:
        return dict(pend, t4=[])
    dg = discuss_digest_decide(acs_dir, src, ask, flush)
    if dg is not None:
        out = {"result": "digested" if apply else "dry-run", "turn": None, "t4": [],
               "digest": {"path": str(hub_digest_path(acs_dir)), "count": dg["count"]}}
        if apply:
            out["digest"]["count"] = hub_digest_add(acs_dir, src, "discuss-reply", ccs=ccs8(sid) or None, model=model)
            out["user_index"] = _mark_user_digested(acs_dir, sid, topic)
        return out
    entries = hub_digest_load(acs_dir) if hub_kind(read_session_fm(acs_dir)) else []
    plain_hub_pareto_check(src, acs_dir)   # HubPlainParetoLaw：中心直答也上卷軸，同套
    __import__("todo_content").plain_check(src)   # TodoContentGate：直答的要你做塊同套
    _idup().gate(src, acs_dir, distinct=distinct)   # ItemDupGate（I44 P0）：中心直答
    content = hub_digest_merge(src, entries, acs_dir)
    tw = turn_write(acs_dir, "discuss", "ai", content, ccs=sid or None, model=model, apply=apply, topic=topic,
                    keep=keep or bool(entries), distinct=distinct)   # 帶出摘要帳＝必有實質內容，不受 DiscussFlowOnly 略過
    if tw.get("result") == "skipped":
        return {"result": "skipped", "turn": None, "t4": [], "reason": tw.get("reason"), "user_index": tw.get("user_index")}
    out = {"result": "written" if apply else "dry-run", "turn": {k: tw.get(k) for k in ("path", "index", "rel", "paired", "pointer")},
           **__import__("drive_link").carry(tw)}
    item_pointer.answer_pointer(acs_dir, tw, out, apply)
    if entries:
        out["digest_flushed"] = len(entries)
        if apply:
            out["digest_left"] = hub_digest_drop(acs_dir, len(entries))
    out["t4"] = item_pointer.close_lines(acs_dir, tw["index"], apply=apply)
    return out


def cmd_discuss_reply(args):
    acs_dir, _, _, _ = acs_dir_of(args.acs)
    src = sys.stdin.read() if args.from_file == "-" else Path(args.from_file).read_text(encoding="utf-8")
    ask = bool((args.ask or "").strip()) and (args.ask or "").strip() not in ("0", "[]")
    try:
        return _emit(discuss_reply(acs_dir, src, args.ccs, args.model, args.topic, ask, flush_requested(args), args.apply, args.keep,
                                   args.distinct))
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2


def _goal_enter(acs_dir, out):
    """進場 goal 區塊（GoalBudgetLaw／GoalLedgerLaw）：goal＋budget{estimate,granted,used,left}＋中心帳本 state。"""
    gs = goal_status(acs_dir, ledger=True)
    if gs.get("goal") or gs.get("state"):
        out["goal"] = gs
    try:
        from sv_center_handoff import center_handoff
        center_handoff(Path(acs_dir), out)
    except Exception as exc:  # 唯讀彙整失敗不擋進場
        out["center_handoff_error"] = str(exc)[:200]


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_config import load_config, shell_entry, shell_entry_flags  # noqa: E402
from sv_cards_write import (  # noqa: E402
    _atomic_write,
)
from sv_modes import (  # noqa: E402
    _enter_hub, _enter_prod, hub_kind, prod_handoff_line,
)
from sv_identity import (  # noqa: E402
    _job_mode_state, heal_ccs, hub_name,
)
from sv_notify_state import (  # noqa: E402
    TURN_NAME_RE, _is_split, _max_idx, _state_dir, acs_dir_of, acs_root, castle_dir, ccs8, ccs_match,
    inbox_state, read_session_fm, repos_dir, spawn_cwd, target_ccs_list,
)
from sv_notify_plan import consume_mark  # noqa: E402
from sv_notify_run import (  # noqa: E402
    _agents_or_empty, busy_develop_dups, handoff_mark_path, old_develop_handoff,
)
from sv_busy import (  # noqa: E402
    _emit, live_from_sessions, locate_budget,
)
from sv_relay import (  # noqa: E402
    TURN_LOCK_NAME, _own_mode_state, _tw_dir, _tw_now, _tw_open_user, goal_status, t1_lint,
)
from sv_pointer import (  # noqa: E402
    NO_ACTION_FILLER_RE, hub_digest_add, hub_digest_drop, hub_digest_load, hub_digest_merge, hub_digest_path,
    reply_actionable,
)
from sv_autodecide import (  # noqa: E402
    turn_write,
)
from sv_turn_store import _card_lock  # noqa: E402  須在 sv_autodecide 之後，否則循環匯入
from sv_discuss import (  # noqa: E402
    _fm_list_edit, _fm_set_scalar, _fm_split,
)
from sv_plain import (  # noqa: E402
    _idup, plain_hub_pareto_check,
)
from sv_intake import (  # noqa: E402
    intake_enter, item_sync_hook,
)
from sv_reviewed import reviewed_enter  # noqa: E402
