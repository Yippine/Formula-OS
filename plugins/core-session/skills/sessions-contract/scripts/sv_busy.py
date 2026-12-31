"""sv_busy.py — session_views 拆分模組：notify-run 多目標／live／send 定址／notify 子命令／budget／state-pack（逐字搬自 session_views.py 原第 4411–4804 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import argparse
import contextlib
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

import sv_turn_guard as tg

import host_seat


def notify_run_multi(args, targets, one=None, would_spawn=None, cap="cfg"):
    """MultiAcsLaw：targets 逐一 notify-run（各自 Dedup／.notify.lock／稽核）；新開窗數 ≤ spawn.max_parallel，
    超出者不響（只投遞）並註明——resume（同 ID 喚回）不計入。→ list[dict]，順序同 targets、去重保序。"""
    one = one or (lambda a: _notify_one(args, a))
    would_spawn = would_spawn or (lambda a: _would_spawn(args, a))
    if cap == "cfg":
        cap = spawn_cap(load_config(getattr(args, "config", None)))
    outs, used = [], 0
    for t in dict.fromkeys(targets):
        if cap is not None and used >= cap and would_spawn(t):
            out = {"acs": split_target(t)[1], "target_arg": t, "action": "hold", "bell_status": "只投遞",
                   "result": "已投遞：本次已開 %d 個新視窗達上限 spawn.max_parallel=%d，未響鈴" % (used, cap)}
            try:
                from sv_notify_state import inbox_state, notify_audit, reverse_role
                directory = acs_dir_of(t)[0]
                to = getattr(args, "to", None) or reverse_role(getattr(args, "from_role", None)) or "develop"
                index, _ = inbox_state(directory, to)
                if getattr(args, "request_id", None):
                    notify_audit(t, to, "hold", action="hold", result=out["result"],
                                 bell_status=out["bell_status"], inbox_max=index)
                _notify_t4(directory, out, index)
            except Exception:  # noqa: BLE001 — 達上限仍可回傳投遞結果
                pass
            outs.append(out)
            continue
        o = one(t)
        if str(o.get("result", "")).startswith("spawn") and not str(o.get("result", "")).startswith("spawn 失敗"):
            used += 1
        outs.append(o)
    return outs


def _emit_list(items):
    print(json.dumps(items, ensure_ascii=False))
    return 0 if not any(str(i.get("result", "")).startswith("錯誤") for i in items) else 1


def _cmd_notify_run_one(args):
    try:
        acs_dir = acs_dir_of(args.acs)[0]
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2
    with notify_lock(acs_dir) as got:
        if not got:
            return _emit({"acs": args.acs, "action": "skip", "bell_status": "只投遞", "result": "略過：另一個 notify-run 進行中（.notify.lock）"})
        return _cmd_notify_run_locked(args, acs_dir)


def successor_gate(plan):
    """DiscussSuccessorLaw（r33 I3）：討論端超門檻自標 O 後的接手判斷 → None＝照 plan 開新端／叫回；否則不動之理由。
    已有在線現任討論端（plan＝send）→ 共存不開也不響（新內容由它下次門鈴接手）；跨機 → 不在本機開。"""
    a = plan.get("action")
    if a in ("send", "relay_next", "host_bell") or (a == "no_bell" and plan.get("live")):
        return "共存：已有在線現任討論端 %s，不另開" % ccs8(plan.get("target_ccs") or "")
    if observation_blocked(plan):
        return "已投遞：%s" % plan["why"]
    if a == "cross_host":
        return "跨機：對端不在本機，不開"
    if a == "skip":
        return "略過：%s" % plan.get("message", "")
    return None


def _bell_plan(args, live):
    """→ (plan, 接手閘理由｜None)。第一次規劃與重新規劃共用，條件才不會漏帶。"""
    succ = getattr(args, "successor", None)
    if succ:   # 自己（剛標 O）不算在線現任
        live = _LiveIDs((c for c in live if not ccs_match(c, succ)), live)
    plan = notify_plan(args.acs, args.to, args.from_role, live, args.force, card=args.card, cards=args.cards,
                       jobs=_agents_or_empty(), exclude=(succ,) if succ else (), takeover=getattr(args, "takeover", False),
                       routine=getattr(args, "routine", False), wake_reason=getattr(args, "reason", None))
    return plan, successor_gate(plan) if succ else None


def _cmd_notify_run_locked(args, acs_dir=None):
    succ = getattr(args, "successor", None)
    try:
        live, names = _live_arg(args)
        plan, gate = _bell_plan(args, live)
    except (ValueError, RuntimeError) as e:
        print("錯誤：%s" % e)
        return 2
    if succ:
        if gate or not getattr(args, "apply", False):
            if getattr(args, "apply", False) and not observation_blocked(plan):
                _kick_discuss_retire(args.acs)
            return _emit(dict(plan, successor=ccs8(succ), result=gate or "dry-run：將 %s（加 --apply 執行）" % plan["action"]))
    if plan.get("send_to") in names:
        ccs = plan["send_to"]
        plan["send_to_ccs"], plan["send_to"] = ccs, fresh_name(ccs, names[ccs])

    explicit = args.force or getattr(args, "takeover", False)

    def spawn(p):
        from sv_modes import role_entry
        ns = argparse.Namespace(config=args.config, cards=args.cards, cwd=p["cwd"], card=p["card"], role=p["to"],
                                model=None, status=None, prompt=None,
                                acs=("%s:%s" % (p["repo"], p["acs"])) if p.get("repo") else p["acs"],
                                no=None, no_order=False, verbose=False, run=True)
        if explicit and ns.role == "develop":
            ns.prompt = role_entry(ns.role, ns.acs) + " --force"
        return cmd_spawn(ns)

    def status_set(job, st, expected):
        rc = cmd_status_set(argparse.Namespace(config=args.config, cards=args.cards, job_id=job, status=st, apply=True))
        if rc in (0, None):   # 舊開發端被腳本標 N → 立即退出（ExitProvenanceLaw 補）
            msg = machine_retire_develop(job, st, args.config, args.cards, expected)
            if msg:
                print(msg)
        return rc

    def resume(p):
        from sv_watch import look  # noqa: WPS433
        if look(p["resume_sid"])[0] == "watched":   # WatchedKeepLaw：判離線之後本人又打開了 → 停窗會把人踢出去
            return 4
        from sv_notify_plan import views_clean_job
        sid, job = p["resume_sid"], p["resume_job"]
        cmd = shlex.split(p["resume_cmd"])[1:]
        if (cmd[:3] != ["--bg", "--resume", sid] or not job or not tg.SID.fullmatch(sid or "")
                or (p.get("target_ccs") and p["target_ccs"] != sid)):
            return 5
        if explicit and p.get("to") == "develop" and p.get("action") == "resume":
            if not p.get("prompt") or cmd[-1] != p["prompt"]:
                return 5
            cmd[-1] += " --force"
            p["prompt"] = cmd[-1]
        ags = _agents_or_empty()
        if not any(a.get("id") == job or a.get("sessionId") == sid for a in ags):
            # 已清出的討論端沒有 job 可停。只允許同一退出紀錄且重查清單成功。
            rec = views_clean_job(sid) if p.get("to") == "discuss" else None
            if not rec or rec["sessionId"] != sid or rec["id"] != job:
                return 5
            fresh = tg.snapshot()
            if not tg.absent(sid, job, fresh):
                return 5
            ags = fresh
            restored = True
        else:
            restored = False
            if tg.stop_guard(sid, ags, job=job):
                return 5
        before = {a["id"] for a in ags}
        pid = next((a.get("pid") for a in ags if a.get("id") == p["resume_job"]), None)
        if not restored:
            run_claude(["stop", job])   # done／blocked 的 idle 程序仍算「執行中」→ CC 會另開副本；先 stop 使 resume 沿用同 ID
        # C1（261024）：CC 2.1.309 --help：session 仍在跑時 --resume 會另開副本 → stop 後等 pid 消失（上限 15s）再叫回；
        # 實測：等 pid 消失＋不帶旗標 → 同 ID 喚回（沿用 --model／--name）；帶 --model → 另開副本
        for _ in range(30 if pid else 0):
            try:
                os.kill(int(pid), 0)
            except (OSError, ValueError):
                break
            time.sleep(0.5)
        if not restored and tg.stop_guard(sid, _agents_or_empty(), job=job):
            return 5
        if look(sid)[0] == "watched":
            return 4
        clear_stale_registry(p["resume_sid"])   # StaleRegistryLaw：失效登記會讓 CC 另開副本
        rc, out, err = run_claude(cmd, cwd=p.get("cwd"))
        if rc != 0:
            print("resume 失敗：%s" % (err.strip() or out.strip())[:300])
            return rc
        time.sleep(1)
        print(resume_finalize(p, before, args.config, args.cards))
        return rc

    def run(p):
        if p["action"] in ("resume", "resume_next", "spawn", "spawn_retire_old"):
            from sv_notify_state import empty_wake_skip
            try:
                d = acs_dir or acs_dir_of(args.acs)[0]
                p = empty_wake_skip(d, p, explicit=bool(explicit or succ or getattr(args, "reason", None))) or p
            except (OSError, RuntimeError):
                pass   # 查不到卡時保留原計畫，沿用執行守門
        sid = p.get("target_ccs")
        if not explicit and p.get("to") == "develop" and sid and p["action"] in ("spawn", "spawn_retire_old"):
            presence = (p.get("presence") or {}).get(sid, {})
            why = tg.UNKNOWN if presence.get("status") == "unknown" else tg.observe(sid)
            if why:
                p = dict(p, action="skip", skip_reason=why, turn_guard=why)

        def checked_status(job, st):
            expected = next((r.get("ccs") for r in p.get("retire_old", ()) if r["job"] == job), sid)
            if expected and tg.guard(expected, _agents_or_empty(), job=job):
                return 2
            return status_set(job, st, expected)

        return notify_run(p, spawn, checked_status,
                          lambda acs, to, im: notify_record(acs, to, im, target=p.get("send_to_ccs") or p.get("target_ccs")),
                          resume=resume)

    # C1（261016）：stdout 只留單一 JSON；spawn／status-set／record 的過程輸出一律導 stderr，避免呼叫端誤判失敗而重複 spawn
    with contextlib.redirect_stdout(sys.stderr):
        out = run(plan)
        if out.get("resume_rc") == 4:   # 窗其實在線：重新規劃一次改走送鈴（背景呼叫端不會自己重跑）
            out = _replan_live(args, out, run)
        if not observation_blocked(out) and out.get("resume_rc") != 5 and not out.get("turn_guard"):
            try:   # IdentityHeal 掃尾（261021）：每次響鈴順手補齊閒置端的名＋色（working 者待下次）
                cfg0 = load_config(args.config)
                d0 = cards_data(args)
                for j in _agents_or_empty():
                    for line in heal_job(cfg0, d0, card_rank(d0), j):
                        print(line)
            except Exception as e:  # noqa
                print("heal 掃尾降級：%s" % e)
            if out.get("action") != "skip":  # PinFollow＋Pinned 區定序 r03（261019）：ACS 剛更新 → 同卡釘選跟隨＋Pinned 區依更新時間（手動拖過則不動）
                cmd_pin(argparse.Namespace(config=args.config, cards=args.cards, apply=True))
            if out.get("result") == "待送鈴":   # 送鈴前即時重判（C1）：輸出前（heal／pin 改名之後）以 sessionId 即時重判
                out = _recheck_send(args, out, lambda p: run(p))
            if out.get("result") == "待送鈴":   # SameNameLaw（D696.1）：同名撞號 → uds 位址
                out = disambiguate_send(out)
    if succ and getattr(args, "apply", False) and not observation_blocked(out):
        _kick_discuss_retire(args.acs)
    if out.get("inbox_max"):
        try:
            directory = acs_dir or acs_dir_of(args.acs)[0]
            _notify_t4(directory, out, out["inbox_max"])
        except Exception:  # noqa: BLE001 — 指標不影響響鈴
            pass
    return _emit(out)


def _notify_t4(directory, out, index):
    import item_pointer

    out["t4"] = item_pointer.notify_lines(directory, index) if index else []


def _kick_discuss_retire(acs):
    import sv_discuss_retire
    sv_discuss_retire.kick(acs)


def cmd_discuss_successor(args):
    """r33 I3：h3 BudgetRetire 標 O 後呼叫——successor_gate 判共存，否則 spawn／叫回接手討論端（預設 dry-run）。"""
    ns = argparse.Namespace(config=args.config, cards=args.cards, acs=args.acs, to="discuss", from_role=None,
                            live_ccs=args.live_ccs, card=args.card, force=True, successor=args.ccs, apply=args.apply)
    return _cmd_notify_run_one(ns)


def _replan_live(args, out, run):
    try:
        plan, gate = _bell_plan(args, _fresh_live(args)[0])
    except (ValueError, RuntimeError):
        return out
    return dict(plan, successor=ccs8(args.successor), result=gate) if gate else run(plan)


def _recheck_handled(args, plan):
    """傳送前再讀一次；無法確認消費時不取消原計畫。略過不得留下可執行的送鈴欄位。"""
    from sv_notify_state import handled_since
    try:
        d = acs_dir_of(args.acs)[0]
        latest, offset = inbox_state(d, plan["to"])
        if getattr(args, "routine", False) and plan["to"] == "discuss" and latest == plan["inbox_max"]:
            import routine_bell
            decision = routine_bell.decide(d, latest)
            if "skip_reason" not in decision:
                return None
        elif handled_since(d, plan, latest, offset):
            decision = {"skip_reason": "already_handled", "message": "略過：對端已處理，不響鈴"}
        else:
            return None
        keep = {k: plan[k] for k in ("acs", "repo", "to", "target_ccs", "inbox_max", "presence") if k in plan}
        return dict(keep, action="skip", offset=offset, **decision)
    except Exception:  # noqa: BLE001
        return None


def _recheck_send(args, out, run=None):
    """send 計畫輸出前重判：仍在線且未退場 → send_to 換即時名；否則依既有離線規則重新規劃（resume／spawn），run 給定則執行。"""
    jobs = _agents_or_empty()
    live, names = _fresh_live(args)
    if not (args.force or getattr(args, "takeover", False) or getattr(args, "successor", None)):
        skipped = _recheck_handled(args, out)
        if skipped:
            return run(skipped) if run else skipped
    chk = send_recheck(out, jobs, names)
    if chk["ok"]:
        if names is not None and chk.get("name"):
            out["send_to_ccs"] = out.get("send_to_ccs") or out.get("target_ccs")
            out["send_to"] = chk["name"]
        return out
    old = {"send_to": out.get("send_to"), "ccs": out.get("send_to_ccs") or out.get("target_ccs"), "why": chk["why"]}
    gone = old["ccs"]
    try:
        remaining = _LiveIDs((c for c in live if not ccs_match(c, gone)), live)
        plan = notify_plan(args.acs, args.to, args.from_role, remaining, args.force,
                           card=args.card, cards=args.cards, jobs=jobs, takeover=getattr(args, "takeover", False),
                           routine=getattr(args, "routine", False), wake_reason=getattr(args, "reason", None))
    except (ValueError, RuntimeError) as e:
        from sv_notify_state import notify_audit
        result = "未送鈴：%s；重新規劃失敗（%s）" % (chk["why"], e)
        if getattr(args, "request_id", None):
            notify_audit(args.acs, args.to, "decide", action="recheck", result=result,
                         target=gone, inbox_max=out.get("inbox_max"), bell_status="響鈴失敗")
        return dict(out, result=result, recheck=old, bell_status="響鈴失敗")
    if plan.get("action") in ("send", "relay_next") and names is not None and plan.get("send_to") in names:
        plan["send_to_ccs"], plan["send_to"] = plan["send_to"], names[plan["send_to"]]
    new = run(plan) if run else plan
    new["recheck"] = old
    return new


def _csv(v):
    return [x for x in (v or "").split(",") if x]


def _emit(d):
    print(json.dumps(d, ensure_ascii=False))
    return 0


class _LiveSessions(dict):
    def __init__(self):
        super().__init__()
        self.offline = set()
        self.unknown = set()
        self.registry_visible = False


class _LiveIDs(list):
    def __init__(self, ids, observation):
        super().__init__(ids)
        self.offline = getattr(observation, "offline", ())
        self.unknown = getattr(observation, "unknown", ())
        self.registry_visible = getattr(observation, "registry_visible", None)


def live_from_sessions(sessions_dir=None):
    """沿用 Claude session 登記。保留 PID 確定消失及無法查驗的個別 session ID。"""
    d = Path(sessions_dir) if sessions_dir else Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "sessions"
    out = _LiveSessions()
    try:
        files = list(d.iterdir())
    except FileNotFoundError:
        # 登記目錄尚未建立，等同可觀測的空清單。
        files = ()
    except OSError:
        out.unknown.add(None)
        return out
    for f in files:
        if f.suffix != ".json":
            continue
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        except OSError:
            continue
        except ValueError:
            continue
        sid = j.get("sessionId") if isinstance(j, dict) else None
        if not isinstance(sid, str) or not sid:
            continue
        status = host_seat.pid_presence(j.get("pid"))
        if status == "online":
            out[sid] = j.get("name") or sid[:8]
        elif status == "offline":
            out.offline.add(sid)
        else:
            out.unknown.add(sid)
    out.registry_visible = True
    return out


def live_peers(sessions_dir=None):
    """~/.claude/sessions/{pid}.json 且 pid 存活 → [{sid, name, sock}]；sock＝messagingSocketPath（缺則 cc-socks/{pid}.sock 存在者）。"""
    d = Path(sessions_dir) if sessions_dir else Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "sessions"
    out = []
    for f in d.glob("*.json"):
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
            os.kill(int(j["pid"]), 0)
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if not j.get("sessionId"):
            continue
        sock = j.get("messagingSocketPath")
        if not sock:
            c = Path("/run/user/%d/cc-socks/%s.sock" % (os.getuid(), j["pid"]))
            sock = str(c) if c.exists() else None
        out.append({"sid": j["sessionId"], "name": j.get("name"), "sock": sock})
    return out


def send_address(ccs, name, peers=None, jobs=None):
    """SameNameLaw（D696.1，261105）：SendMessage 以名稱定址；同名在線窗 ≥2（如兩個「P27 | S | 示範卡」）→ 名稱撞號，
    改回該 sessionId 的 socket 位址 `uds:{messagingSocketPath}`（SendMessage／h20 皆收；回覆端 from 即此格式）。
    名稱唯一或查無 socket → 維持原名。名稱來源＝pid 檔現名 ∪ agents 現名（以 sessionId 去重）。→ (to, dup 數)"""
    if not ccs or not name:
        return name, 0
    peers = live_peers() if peers is None else peers
    names = {p["sid"]: p.get("name") for p in peers}
    for a in jobs or ():
        if a.get("sessionId") in names and a.get("name"):
            names[a["sessionId"]] = a["name"]
    dup = sum(1 for n in names.values() if n == name)
    if dup < 2:
        return name, dup
    me = next((p for p in peers if ccs_match(p["sid"], ccs)), None)
    return (("uds:%s" % me["sock"]) if me and me.get("sock") else name), dup


def disambiguate_send(out, peers=None, jobs=None):
    """notify 輸出定稿（待送鈴）：send_to 同名撞號 → uds 位址；原名留 send_to_name。"""
    if not isinstance(out, dict) or out.get("result") not in (None, "待送鈴") or not out.get("send_to"):
        return out
    ccs = out.get("send_to_ccs") or out.get("target_ccs")
    to, dup = send_address(ccs, out["send_to"], peers, _agents_or_empty() if jobs is None else jobs)
    if to != out["send_to"]:
        out["send_to_name"], out["send_to"], out["send_to_dup"] = out["send_to"], to, dup
    return out


def _live_arg(args):
    if args.live_ccs:
        return _csv(args.live_ccs), {}
    m = live_from_sessions()
    return _LiveIDs(m, m), m


def cmd_notify_flag(args):
    try:
        return _emit(notify_flag(args.notify, args.no_notify, args.ring, args.no_ring, args.role))
    except ValueError as e:
        print("錯誤：%s" % e)
        return 2


def fresh_name(ccs, fallback=None):
    """以 session id 為 key 取「此刻」的顯示名（使用者隨時改 agent view 名稱／狀態，名稱只當定址用不當 key）：
    claude agents --json --all ≻ ~/.claude/sessions pid 檔 ≻ fallback。"""
    try:
        for a in agents_json():
            if a.get("sessionId") == ccs and a.get("name"):
                return a["name"]
    except Exception:  # noqa — agents 不可用退 pid 檔
        pass
    return live_from_sessions().get(ccs) or fallback


def send_recheck(plan, jobs, live_names=None):
    """送鈴前即時重判（261024 C1；sessions-contract SKILL.md）：plan 產出到送鈴之間窗口會改名／被標退場（heal 掃尾、他窗 status-set）。
    以 sessionId 為鍵用 agents 即時清單重判：已標 N／O／A → 不送；live_names（{sid: name}，None＝呼叫端明示 --live-ccs 不查）
    不含該 sid → 已離線不送；否則取即時名。→ {ok, name?, why?}"""
    ccs = plan.get("send_to_ccs") or plan.get("target_ccs")
    if not ccs:
        return {"ok": True, "name": plan.get("send_to")}
    j = next((a for a in jobs or () if a.get("sessionId") and ccs_match(a["sessionId"], ccs)), None)
    if j and _retired(j):
        st = job_status(j) or ""
        return {"ok": False, "why": "對象 %s 已標 %s（%s）" % (ccs8(ccs), next(c for c in RETIRED_CODES if status_has(st, c)),
                                                       j.get("name"))}
    if live_names is None:
        return {"ok": True, "name": plan.get("send_to")}
    sid = next((k for k in live_names if ccs_match(k, ccs)), None)
    if sid is None:
        if isinstance(live_names, _LiveSessions):
            status, reason = host_seat.presence(ccs, None, live_names)
            if status == "unknown":
                return {"ok": False, "why": "對象 %s 狀態未知（%s）" % (ccs8(ccs), reason)}
        return {"ok": False, "why": "對象 %s 已離線" % ccs8(ccs)}
    return {"ok": True, "name": (j or {}).get("name") or live_names.get(sid) or plan.get("send_to")}


def _fresh_live(args):
    """→ (live 清單, {sid: name}｜None)：--live-ccs 明示則不查 pid 檔（names=None）"""
    if getattr(args, "live_ccs", None):
        return _csv(args.live_ccs), None
    m = live_from_sessions()
    return _LiveIDs(m, m), m


def cmd_notify_name(args):
    n = fresh_name(args.ccs)
    if not n:
        print("查無在線 session：%s" % args.ccs)
        return 2
    print(n)
    return 0


def cmd_notify_plan(args):
    try:
        live, names = _live_arg(args)
        out = notify_plan(args.acs, args.to, args.from_role, live, args.force, card=args.card, cards=args.cards,
                          jobs=_agents_or_empty(), takeover=getattr(args, "takeover", False),
                          wake_reason=getattr(args, "reason", None))
        if out.get("send_to") in names:  # key＝session id；名稱臨送前即時取
            ccs = out["send_to"]
            out["send_to_ccs"], out["send_to"] = ccs, fresh_name(ccs, names[ccs])
        if out.get("action") in ("send", "relay_next"):   # 送鈴前即時重判（C1）：純規劃不執行 resume／spawn
            out = _recheck_send(args, out)
            if out.get("action") in ("send", "relay_next"):   # SameNameLaw（D696.1）
                out = disambiguate_send(out)
        return _emit(out)
    except (ValueError, RuntimeError) as e:
        print("錯誤：%s" % e)
        return 2


def cmd_notify_record(args):
    acs_dir, repo, acs, root = acs_dir_of(args.acs)
    im = args.inbox_max if args.inbox_max is not None else inbox_state(acs_dir, args.to)[0]
    return _emit(__import__("callback_batch").record_sent(acs_dir, acs, args.to, im, target=args.target))


def cmd_notify_verify(args):
    try:
        return _emit(notify_verify(args.acs, args.to, _live_arg(args)[0], write=not args.dry_run))
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2


# ---------------------------------------------------------------- budget（locate session_budget.py）

def locate_budget(env=None, home=None):
    """env SESSION_BUDGET_PY ≻ XpkgLocateLaw hooks/session_budget.py（core-foundation；同根 KC → FOS 工作樹 → 快取最高版）。
    i68 R1：移除 {repo}/.claude/hooks 與全域快取字典序掃描（舊複製件／舊版本）；home 參數保留相容、不再使用。"""
    env = os.environ if env is None else env
    if env.get("SESSION_BUDGET_PY") and Path(env["SESSION_BUDGET_PY"]).is_file():
        return Path(env["SESSION_BUDGET_PY"])
    return xpkg_path("session_budget.py", kind="hooks")


def cmd_budget(args):
    p = locate_budget()
    if not p:
        print(json.dumps({"used": None, "theta": None, "over": False, "stale": True,
                          "error": "找不到 session_budget.py（需 core-foundation 或 KC .claude/hooks）"}))
        return 0
    cmd = [sys.executable, str(p), args.session_id, "--role", args.role, "--complexity", args.complexity]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    sys.stdout.write(r.stdout)
    sys.stderr.write(r.stderr)
    return r.returncode


# ---------------------------------------------------------------- state-pack（261019 i16 第一階段）

def _project_root():
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return Path(env)
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return Path(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else Path.cwd()


def state_pack(acs_dir, now_spec=None, band="relay", ccs=None, apply=False):
    """交接包產生（SSOT＝state_pack.py 檔頭）。回傳 dict(path, written, latest_now)；未綁 task → path=None。"""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import state_pack as sp
    acs_dir = Path(acs_dir)
    prog = task_progress(acs_dir)
    repos = list(dict.fromkeys([_project_root().resolve(), acs_dir.parents[1].resolve()]))
    sid = ccs or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    with sp.pack_lock(acs_dir):
        path, text = sp.build(acs_dir, (prog or {}).get("line"), repos, Path(__file__).resolve().parents[2],
                              now_spec=now_spec, band=band, ccs8=ccs8(sid))
        if path is None:
            return {"path": None, "written": False, "result": "未綁 task，不產包"}
        if apply:
            require_acs_dir(acs_dir)
            moved = sp.write_pack(path, text)   # NowKeepLaw：第 4 段以後先搬歷史檔再落檔
    return {"path": str(path), "written": bool(apply), "moved_to_history": moved if apply else None, "latest_now": sp.latest_now(text), "result": "ok"}


def cmd_state_pack(args):
    try:
        acs_dir, _, _, _ = acs_dir_of(args.acs)
        return _emit(state_pack(acs_dir, now_spec=args.now, band=args.band, ccs=args.ccs, apply=args.apply))
    except RuntimeError as e:
        print("錯誤：%s" % e)
        return 2


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）

# BellAltLaw：收件窗信箱對「同一句且前一則仍未讀」判重複丟棄 → 同一目標連續兩鈴
# 交替「請／再請」，前後兩鈴必不同句；隔一鈴同句時中間那鈴仍未讀照樣喚醒，不漏。記鈴存 alt（h20 依句首「再」判）供下一鈴翻面。
def bell_text(to, st, tgt):
    flip = bool(st and not st.get("alt") and (not st.get("target") or not tgt or ccs_match(st.get("target"), tgt)))
    return ("再" if flip else "") + BELL[to]


# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_config import (  # noqa: E402
    agents_json, card_rank, load_config, run_claude, status_has, xpkg_path,
)
from sv_identity import (  # noqa: E402
    cards_data, heal_job,
)
from sv_order import (  # noqa: E402
    cmd_status_set,
)
from sv_pins import (  # noqa: E402
    cmd_pin, cmd_spawn,
)
from sv_notify_state import (  # noqa: E402
    BELL, acs_dir_of, ccs8, ccs_match, inbox_state, notify_flag, require_acs_dir, split_target,
)
from sv_host_bell import clear_stale_registry  # noqa: E402
from sv_notify_plan import (  # noqa: E402
    RETIRED_CODES, _retired, job_status, notify_plan, notify_record, notify_verify, observation_blocked,
    spawn_cap,
)
from sv_notify_run import (  # noqa: E402
    _agents_or_empty, _notify_one, _would_spawn, machine_retire_develop, notify_lock, notify_run,
    resume_finalize,
)
from sv_relay import (  # noqa: E402
    task_progress,
)
