"""sv_notify_plan.py — session_views 拆分模組：NotifyLaw 規劃／broadcast／consume-mark（逐字搬自 session_views.py 原第 3474–3898 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import argparse
import json
import os
import shlex
import time
from pathlib import Path

import host_seat
import inbox_claims
import sv_turn_guard as tg


def observation_blocked(plan):
    presence = plan.get("presence")
    return plan.get("action") == "no_bell" and presence is not None and (
        not presence or any(o["status"] == "unknown" for o in presence.values()))


RESUMABLE_STATES = ("done", "blocked")
RETIRE_CODE = {"develop": "N", "discuss": "O"}


def status_add_code(status, code):
    """MarkOrderLaw：標記＝新狀態取代舊碼串、置於末位（NN% 之前）；使用者文字 atom 保留原序。
    「SO」合寫只用於同時成立（由使用者／status-set 直接給），機械標記一律走取代。已含 code → 原樣。"""
    atoms = status.split(" | ") if status else []
    if any(CODE_RUN.match(a) and code in code_letters(a) for a in atoms):
        return " | ".join(atoms)
    pct = [a for a in atoms if PCT.match(a)]
    keep = [a for a in atoms if not CODE_RUN.match(a) and not PCT.match(a)]
    return " | ".join(keep + [code] + pct)


_CARD_CTX = {}


def job_status(j):
    """名稱 → 狀態（依卡檔切分；卡名本身含「 | 」的 A | B 卡不會把後半段誤當狀態）。查無卡 → 原始解析。"""
    p = name_parse(j.get("name"))
    if not p:
        return None
    try:
        if "ranks" not in _CARD_CTX:
            data = cards_data(argparse.Namespace(cards=None))
            _CARD_CTX.update(data=data, ranks=card_rank(data))
        return locate_card(p, j.get("cwd"), _CARD_CTX["ranks"], _CARD_CTX["data"])[2]
    except Exception:  # noqa — 卡檔不可用 → 退回原始解析
        return p[3]


RETIRED_CODES = "NOA"   # 261024 WakeLaw：N／O／A 任一碼串含之即退場（不限首 atom）


def _retired(job):
    st = job_status(job)
    return st is not None and any(status_has(st, c) for c in RETIRED_CODES)


VIEWS_CLEAN_LOG = Path.home() / ".ai-core" / "sessions" / "views-clean.ndjson"


def views_clean_job(sid):
    """ViewsCleanRestoreLaw（261030 使用者：討論端是一段序列，能沿用就沿用）：被 session-views-clean 移出清單的端
    → 依退出紀錄還原成可 resume 的 job（同 sessionId 叫回，不開新端）；查無紀錄 → None"""
    try:
        lines = VIEWS_CLEAN_LOG.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("sessionId") and ccs_match(r["sessionId"], sid):
            return {"id": r.get("id"), "sessionId": r["sessionId"], "cwd": r.get("cwd"), "name": r.get("name"),
                    "state": "done", "kind": "background", "restored": True}
    return None


def offline_ends(order, live_set, jobs, cfg, theta, now=None, role="develop", cwd_ok=None):
    """ResumeLaw（同卡多開發端／討論端）：離線三態——
    可接續＝背景 job state∈{done,blocked}、名稱未標 N／O、cwd 在本卡 repo（cwd_ok，FOS issue 5：開錯目錄的端不接續，改開新窗）、最後已知 ctx＜θ（快照缺＝未知，視為可接續；接續後收尾 budget 自會 session-next）；
    已滿（開發／討論皆同，261024 WakeLaw：超門檻端不得再喚醒）／查無 job（互動窗已關）→ spawn 並退役；next 恆 None（舊欄相容）。→ {resume, next: (ccs, job, used)|None, retire: [(ccs, job)]}"""
    by = {}
    for j in jobs or ():
        if j.get("sessionId") and j.get("kind", "background") == "background":
            by[j["sessionId"]] = j
    resume, nxt, retire = None, None, []   # nxt：舊 resume_next 已撤（261024），恆 None
    for c in order:
        if c in live_set:
            continue
        j = by.get(c) or next((v for k, v in by.items() if ccs_match(k, c)), None)
        if not j and role == "discuss":   # ViewsCleanRestoreLaw：被清出清單的討論端仍叫回原端（開發端照舊開新端）
            j = views_clean_job(c)
        if not j or _retired(j):
            continue
        used = ctx_used(j["sessionId"], cfg, now, stale_ok=True)
        ok = j.get("state") in RESUMABLE_STATES and (cwd_ok is None or cwd_ok(j))
        if resume is None and ok and (theta is None or used is None or used < theta):
            resume = (c, j, used)
        else:   # 261024 WakeLaw：已滿（含開發端）不再喚回跑 /session-next → spawn 新端＋退役
            retire.append((c, j))
    return {"resume": resume, "next": nxt if not resume else None, "retire": retire}


def notify_decide(role, target, live, full, dedup, resumable=False, next_ok=False):
    """純決策表。target=ccs 清單；live=在線子集；→ (action, target_live_ccs|None)
    action ∈ skip｜send｜resume｜spawn｜spawn_retire_old｜relay_next
    261019 舊制（已推翻）：develop 在線且滿 → relay_next（請舊端 /session-next，收尾後自開新端）；
    discuss 永不自動關 → 維持 spawn_retire_old。
    261019 ResumeLaw：全離線但有可接續舊端 → resume（claude --bg --resume 同 ID 喚回），不再一律 spawn；
    開發端離線且滿 → resume_next（喚回舊端跑 /session-next，＝離線版 relay_next）。"""
    if dedup:
        return "skip"
    if not live:
        return "resume" if resumable else ("resume_next" if next_ok else "spawn")
    if full:   # 261024 WakeLaw：超門檻端不得再喚醒（取代舊 relay_next 做法）→ 開新端＋舊端 N（開發）／O（討論）
        return "spawn_retire_old"
    return "send"


def notify_order(acs_dir, fm, to):
    """選目標優先序（261016 item25）→ ccs 完整 id 清單（去重）。develop：develop_ccs。
    discuss：①最近一筆帶 ccs 的 writer entry（＝最近交辦者，開發端剛消費）②discuss_last（最近進場者）③discuss_ccs 由新到舊。
    只取已登記於 discuss_ccs 者（mode-off 退出者不再當目標）。"""
    targets = target_ccs_list(fm, to)
    if to != "discuss":
        return list(reversed(targets))
    pref = []
    try:
        sl = json.loads((Path(acs_dir) / "SESSIONLIST.json").read_text(encoding="utf-8"))
        # r33 I5：writer-relay 是開發端自寫的接續交辦（ccs＝開發端），不得蓋掉「最近交辦者」
        ws = [t for t in sl.get("turns", []) if "writer" in t and t.get("ccs") and t.get("writer") != RELAY_WRITER]
        if ws:
            pref.append(str(max(ws, key=lambda t: int(t.get("index", 0) or 0))["ccs"]))
    except (OSError, ValueError, TypeError):
        pass
    if fm.get("discuss_last"):
        pref.append(str(fm["discuss_last"]))
    out = []
    for p in pref:
        out += [c for c in targets if ccs_match(c, p)]
    out += list(reversed(targets))
    return list(dict.fromkeys(out))


def _bound_elsewhere(ccs, acs, acs_dir):
    """RebindPrune（r15 P10）：該端 session-mode 檔綁的是另一張卡 → True；查無 mode 檔 → False（不猜）。"""
    for d in _mode_docs(ccs, acs_dir):
        a = d.get("acs_session_id")
        if a:
            return split_target(str(a))[1] != split_target(acs)[1]
    return False


def superseded_discuss(order, live, retired, fm):
    """SupersededSkip（r15 P10）：有標 O 仍在線的討論端時，其他端（在線或離線）進場順序早於它 → 視為使用者已離開的舊窗（集合），
    不送鈴、不叫回；比它晚進場的接替端照常。進場順序＝discuss_last 最新，其餘依 discuss_ccs 由後往前
    （不用 transcript mtime：鈴聲／背景輸出也會改 mtime，261106 實測 work 中心誤判）。"""
    recent = list(reversed(target_ccs_list(fm, "discuss")))
    last = fm.get("discuss_last")
    if last:
        recent = [c for c in recent if ccs_match(c, last)] + [c for c in recent if not ccs_match(c, last)]
    pos = {c: i for i, c in enumerate(recent)}
    far = len(recent)
    live_ret = [c for c in order if c in live and any(ccs_match(r, c) for r in retired)]
    if not live_ret:
        return set()
    best = min(pos.get(c, far) for c in live_ret)
    return {c for c in order if c not in live_ret and pos.get(c, far) > best}


def notify_plan(arg, to=None, from_role=None, live=(), force=False, now=None, ai_core=None, cfg=None, card=None, cards=None,
                jobs=None, exclude=(), takeover=False, allow_unknown=None, routine=False, wake_reason=None):
    to = to or reverse_role(from_role) or "develop"
    if to not in ("develop", "discuss"):
        raise ValueError("--to 須為 develop｜discuss")
    acs_dir, repo, acs, root = acs_dir_of(arg, ai_core)
    if not (acs_dir / "SESSION.md").is_file():
        raise RuntimeError("查無 ACS：%s" % acs_dir)
    cfg = cfg or load_config(None)
    now = time.time() if now is None else now
    fm = read_session_fm(acs_dir)
    ref0 = ("%s:%s" % (repo, acs)) if repo else acs
    take = prod_takeover(acs_dir, to, takeover)   # TakeoverLaw：使用者明示本機接手 → 跳過跨機，照本機流程
    cross = None if take else prod_cross(acs_dir, to, ref0)
    if cross:   # 261021 prod P1/P3：對端在另一台 → 不在本機響鈴／開窗，交由 T1 末行請使用者到對端進場
        inbox_max, off = inbox_state(acs_dir, to)
        return {"acs": acs, "repo": repo, "to": to, "action": "cross_host", "inbox_max": inbox_max, "offset": off,
                "target_ccs": None, "cross": cross, "message": cross["line"]}
    reason = {}
    if routine and to == "discuss" and not (force or takeover):
        import routine_bell
        inbox_max, off = inbox_state(acs_dir, to)
        reason = routine_bell.decide(acs_dir, inbox_max)
        if "skip_reason" in reason:
            return dict(acs=acs, repo=repo, to=to, inbox_max=inbox_max, offset=off, action="skip", **reason)
    targets = target_ccs_list(fm, to)
    order = notify_order(acs_dir, fm, to)
    if exclude:   # r33 I3 DiscussSuccessor：剛自標 O 的本端不當送鈴／叫回／退役對象（apply 前名稱或尚未刷新）
        order = [c for c in order if not any(ccs_match(c, x) for x in exclude)]
    pruned = [c for c in order if _bound_elsewhere(c, acs, acs_dir)] if to == "discuss" else []
    if pruned:   # RebindPrune（r15 P10）：discuss_ccs 中已改綁他卡的舊端不是本卡討論端
        order = [c for c in order if c not in pruned]
    override = (takeover or force) if allow_unknown is None else allow_unknown
    presence, seats, order, live_set, sup, delivery = notify_presence(acs_dir, repo, acs, to, order, live, jobs, fm, override)
    if delivery is not None:
        return delivery
    live_t = [c for c in order if c in live_set]   # 首選者離線 → 退次一位在線者；全離線才 spawn
    tgt = live_t[0] if live_t else (order[0] if order else None)
    # FullDiscussGate 送端：討論端目標取最後已知 ctx（stale_ok）——ctx 只增不減，閒置滿額窗快照逾時不刷新，
    # 舊作法逾時＝None＝當未滿照送，滿額討論端因此持續收 /text-to-template plain；開發端照舊（逾時＝未知，交 H3-NEXT 收尾）
    used = ctx_used(tgt, cfg, now, stale_ok=(to == "discuss")) if (tgt and live_t) else None
    theta = theta_for(cfg, to, tgt)   # ExemptLaw：對端特例模式（budget off／N）以其門檻為準
    full = bool(live_t and used is not None and theta is not None and used >= theta)
    if not reason:
        inbox_max, off = inbox_state(acs_dir, to)
    st = read_notify_state(acs, to)
    # 本卡例行鈴已有具體理由，中心推算的免白話終點不能蓋掉它。真鈴仍按目標去重。
    dedup, needless = notify_dedup(st, now, inbox_max, None if reason else off, tgt, force, to, fm)
    # 討論端交棒可開新窗，接續舊窗仍須先確認其離線。
    resume_order = [c for c in order if not exclude or presence[c]["status"] == "offline"]
    off_ends = (offline_ends(resume_order, live_set, jobs, cfg, theta, now, to, lambda j: resume_cwd_ok(j, repo, root)) if not live_t
                else {"resume": None, "next": None, "retire": []})
    action = notify_decide(to, targets, live_t, full, dedup, bool(off_ends["resume"]), bool(off_ends["next"]))
    old_j = job_by_ccs(jobs, tgt) if (to == "develop" and action == "spawn_retire_old") else None
    if tg.queue_busy(old_j, force, takeover):   # BusyHandoffLaw ①：舊開發端在忙 → 不開新窗＋不標 N，交辦只留信箱
        action = "queue_busy"
    out = {"acs": acs, "repo": repo, "to": to, "target_ccs": tgt, "live": bool(live_t), "full": full,
           "used": used, "theta": theta, "dedup": dedup, "inbox_max": inbox_max, "offset": off,
           "action": action, "presence": presence, **reason}
    if take:
        out["takeover"] = dict(take, acs_dir=str(acs_dir))
    if to == "develop" and jobs:
        dups = busy_develop_dups(jobs, cfg)
        if dups:
            out["busy_develop_dups"] = dups
    if action == "queue_busy":
        out["message"] = ("排隊：開發端 %s 已滿但仍在忙，不開新窗、不響鈴；交辦留信箱，舊窗收工時 H3-NEXT 交棒、下一代照讀"
                          % ccs8(tgt))
    if action == "spawn_retire_old" and to == "develop" and st and st.get("target") and ccs_match(st["target"], tgt):
        out["consume_upto"] = int(st.get("inbox_max", 0))   # BusyHandoffLaw ②：只預推，未認領件仍留給接手窗
    if pruned or sup:
        out.update(pruned=[ccs8(c) for c in pruned], superseded=[ccs8(c) for c in sorted(sup)])
    skipped = empty_wake_skip(acs_dir, out, explicit=bool(force or takeover or exclude or wake_reason))
    if skipped:
        return skipped
    ref = ("%s:%s" % (repo, acs)) if repo else acs
    if action in ("resume", "resume_next"):
        c, j, u = off_ends["resume" if action == "resume" else "next"]
        out.update(target_ccs=c, resume_job=j["id"], resume_used=u,
                   prompt=role_entry(to, ref, acs_dir) if action == "resume" else "/session-next %s" % ref,
                   cwd=j.get("cwd") or str(spawn_cwd(repo, root)))
        # IdentityHeal（261021）：帶名＋角色模型；缺 -n／--model 時 CC 若另開副本＝自動命名＋預設 opus＋無色
        nm = ["-n", j["name"]] if name_parse(j.get("name")) else []
        out.update(resume_sid=j["sessionId"], resume_name=j.get("name") if nm else None, resume_role=to)
        flags = resume_flags(cfg, to, j, acs, nm, out)   # SameIdResumeLaw
        out["resume_cmd"] = shlex.join(["claude", "--bg", "--resume", j["sessionId"], *flags, out["prompt"]])
    elif action in ("send", "relay_next"):
        out["send_to"] = tgt
        out["message"] = (BELL_NEXT if action == "relay_next" else bell_text(to, st, tgt)) % ref
        out["notify_when_idle"] = False  # 261012 turn 079：不做自動督導，維持響鈴當下檢查
        out = host_bell(out, seats.get(tgt), acs_dir)
    elif action in ("spawn", "spawn_retire_old"):
        plan_spawn(out, acs_dir, to, ref, card, cards, root, repo, jobs, off_ends, tgt)
    elif action == "skip":
        out.update(skip_message(needless, off, inbox_max, st))
    return out


def notify_record(acs, to, inbox_max, retried=False, now=None, target=None, alt=False):   # alt：BellAltLaw 替代句（見 sv_busy.bell_text）
    d = {"ts": time.time() if now is None else now, "inbox_max": int(inbox_max), "retried": bool(retried), **({"alt": True} if alt else {})}
    if target:
        d["target"] = str(target)   # item25：Dedup 鍵含目標 ccs
    write_notify_state(acs, to, d)
    notify_audit(acs, to, "record", inbox_max=int(inbox_max), target=d.get("target"), retried=bool(retried) or None)
    return d


def notify_verify(arg, to=None, live=(), now=None, ai_core=None, write=True):
    to = to or "develop"
    acs_dir, repo, acs, root = acs_dir_of(arg, ai_core)
    st = read_notify_state(acs, to)
    if not st:
        return {"acs": acs, "to": to, "action": "none", "reason": "無 notify state（未響鈴或已逾期清除）"}
    inbox_max, off = inbox_state(acs_dir, to)
    prev = int(st.get("inbox_max", 0))
    fm = read_session_fm(acs_dir)
    targets = target_ccs_list(fm, to)
    last_target = st.get("target")
    observed = list(dict.fromkeys([*targets, last_target])) if last_target and last_target != "no-bell" else targets
    presence = seat_presence(observed, live, acs_dir)
    if host_seat.sandboxed():   # 沙盒內無對象時也無法開窗
        return {"acs": acs, "to": to, "action": "none", "reason": "本窗在沙盒裡，看不到對方在不在",
                "presence": presence}
    seats = {sid: o["seat"] for sid, o in presence.items() if o["status"] == "online" and "seat" in o}
    live_t = [c for c in targets if presence[c]["status"] == "online"]
    out = {"acs": acs, "repo": repo, "to": to, "inbox_max": prev, "offset": off,
           "live": bool(live_t), "target_ccs": (last_target if last_target in live_t or not live_t else None) or (live_t or targets or [None])[-1],
           "presence": presence}
    ref = ("%s:%s" % (repo, acs)) if repo else acs
    if off is not None and off >= prev and not (to == "develop" and inbox_claims.pending(acs_dir, through=prev)):
        out.update(action="done", reason="已消費")
        return out
    if st.get("retried"):
        out.update(action="none", reason="已重試過一次（retry<=1/鈴）")
        return out
    unknown = next((o for o in presence.values() if o["status"] == "unknown"), None)
    if unknown and not live_t:
        out.update(action="none", reason=unknown["reason"])
        return out
    if any(c in seats for c in live_t):   # HostBellLaw：Codex／agy 窗在線 → 不替它開 Claude 新窗
        out.update(action="none", reason="對方窗在線（%s），等它讀信箱" % "、".join(s["name"] for s in seats.values()))
        return out
    out["prompt"] = role_entry(to, ref, acs_dir)
    if live_t:
        out.update(action="spawn_retire_old", reason="在線但未消費",
                   status_set_old={"ccs": out["target_ccs"], "status": RETIRE_CODE[to]})
    else:
        out.update(action="spawn", reason="離線")
    if write:
        st["retried"] = True
        write_notify_state(acs, to, st)
    return out


def spawn_cap(cfg):
    """D004.3：spawn.max_parallel → int（>0）或 None（0／null／缺＝不設限）。"""
    v = (cfg.get("spawn") or {}).get("max_parallel", 2)
    try:
        v = int(v) if v is not None else 0
    except (TypeError, ValueError):
        v = 2
    return v if v > 0 else None


def broadcast_rows(plans, cap, spawn=(), explicit=False):
    """D004.2（261019 007 modify）：受影響 ACS 全列（不論有無既有視窗），預設動作——在線＝廣播（寫入＋叫醒）、離線＝推送（只落檔）；
    使用者勾 spawn 者改「開新視窗」，超過 cap 者退回推送並註明。explicit（原話「請全部推播／直接廣播」）→ gate=skip：不問、
    對話不列清單，清單只落中心 turn 檔（Terraform -auto-approve 仍印結果、PIM 仍留稽核：免確認≠免紀錄）。"""
    rows, used = [], 0
    want = set(spawn)
    for pl in plans:
        r = {"acs": pl["acs"], "live": bool(pl.get("live")), "action": "廣播" if pl.get("live") else "推送"}
        if pl.get("error"):
            r.update(action="略過", note=pl["error"])
        elif not r["live"] and pl["acs"] in want:
            if cap is None or used < cap:
                r["action"] = "開新視窗"; used += 1
            else:
                r["note"] = "已達同時開窗上限 %d，改推送" % cap
        elif pl.get("unknown") and not r["live"]:
            r["note"] = pl["unknown"]
        rows.append(r)
    return {"gate": "skip" if explicit else "user", "max_parallel": cap, "spawned": used, "rows": rows,
            "show_in_chat": not explicit}


def broadcast_plan(targets, to="develop", live=(), spawn=(), explicit=False, cfg=None):
    cfg = cfg or load_config(None)
    plans = []
    for t in targets:
        try:
            pl = notify_plan(t, to, None, live, force=True, cfg=cfg, allow_unknown=False)
            plans.append({"acs": t, "live": pl.get("live", False),
                          "unknown": pl.get("why") if observation_blocked(pl) else None})
        except (ValueError, RuntimeError) as e:
            plans.append({"acs": t, "error": str(e)})
    return broadcast_rows(plans, spawn_cap(cfg), spawn, explicit)


def cmd_broadcast_plan(args):
    out = broadcast_plan(_csv(args.targets), args.to, _live_arg(args)[0], _csv(args.spawn or ""), args.explicit)
    return _emit(out)


def consume_mark(acs_dir, apply=True, upto=None, *, ccs=None, delivered=None):
    """upto 單獨使用只預推；本機 Codex 另傳已交付清單。"""
    from sv_turn_store import _card_lock
    from sv_relay import TURN_LOCK_NAME
    from contextlib import nullcontext
    d = Path(acs_dir)
    sid = ccs or host_seat.resolve()[1]
    if upto is None and sid and not (d / TURN_LOCK_NAME).exists() and (d / "SESSION.md").exists():
        owner = read_session_fm(d).get("develop_ccs")
        if owner and not ccs_match(owner, sid):
            raise RuntimeError("現任開發端為 %s，本窗不可認領" % owner)
    lock = _card_lock(d / TURN_LOCK_NAME, timeout=2 if delivered is not None else None)
    with lock if apply or (d / inbox_claims.NAME).exists() else nullcontext():
        if delivered is not None and apply:
            return inbox_claims.finish(d, sid, local=delivered, upto=upto)
        return inbox_claims.consume(d, apply, sid, upto)


def cmd_consume_mark(args):
    try:
        acs_dir, _, acs, _ = acs_dir_of(args.acs)
        r = consume_mark(acs_dir, apply=args.apply)
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2
    r["message"] = "offset %s → %s（inbox_max %s）%s" % (r["offset_before"], r["offset"], r["inbox_max"],
          "" if not r["changed"] else ("，已寫入" if r["applied"] else "（dry-run；加 --apply 寫入）"))
    print(json.dumps(r, ensure_ascii=False))
    return 0


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_config import (  # noqa: E402
    CODE_RUN, PCT, card_rank, claude_dir, code_letters, load_config, locate_card, name_parse,
    status_has,
)
from sv_cards_write import (  # noqa: E402
    _atomic_write,
)
from sv_modes import (  # noqa: E402
    job_state_path, prod_cross, prod_takeover, role_entry,
)
from sv_identity import (  # noqa: E402
    cards_data, cards_path, hub_cards_read_paths, resume_flags,
)
from sv_notify_state import (  # noqa: E402
    BELL, BELL_NEXT, NOTIFY_DEDUP_SECONDS, acs_dir_of, ccs8, ccs_match, ctx_used, find_card_by_acs,
    empty_wake_skip, inbox_state, notify_audit, notify_dedup, skip_message, read_notify_state, read_session_fm, reverse_role, spawn_cwd, split_target,
    target_ccs_list, theta_for, write_notify_state,
)
from sv_notify_run import (  # noqa: E402
    busy_develop_dups, job_by_ccs,
)
from sv_busy import (  # noqa: E402
    _csv, _emit, _live_arg, bell_text,
)
from sv_relay import (  # noqa: E402
    RELAY_WRITER,
)
from sv_develop import (  # noqa: E402
    resume_cwd_ok,
)
from sv_host_bell import (  # noqa: E402
    _mode_docs, clear_stale_registry, delivery_only, host_bell, notify_presence, plan_spawn, sandbox_plan,
    seat_presence,
)
