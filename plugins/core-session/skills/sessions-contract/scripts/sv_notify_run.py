"""sv_notify_run.py — session_views 拆分模組：ends-dedupe／wake-guard／tail-sync／BusyHandoffLaw／notify-run（逐字搬自 session_views.py 原第 3899–4410 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import argparse
import contextlib
import io
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

import sv_turn_guard as tg


def _job_of_ccs(ccs, *, step=None):
    try:
        return next((a["id"] for a in agents_json() if a.get("sessionId") == ccs), None)
    except Exception:  # noqa — agents 不可用 → 略過（同 skill「找不到略過」）
        if step is not None:
            step.update(status="error", reason="查詢本窗 job 失敗")
        return None


def _registered_ends(data, repo, card, cwd):
    """卡 → ACS SESSION.md 現任端：{develop: {develop_ccs}, discuss: {discuss_last}}（讀不到 → 空）。"""
    out = {"develop": set(), "discuss": set()}
    body = (data.get(repo) or {}).get(card) if isinstance(data.get(repo), dict) else None
    for acs in card_field_values(body, "ACS") if body else []:
        for d in ([Path(cwd) / ".ai-core" / "sessions" / acs] if cwd else []) + [acs_root(acs) / "sessions" / acs]:
            try:
                fm = read_session_fm(d)
            except Exception:  # noqa: BLE001 — 讀不到換下一個候選
                continue
            if fm:
                out["develop"].update(target_ccs_list(fm, "develop"))
                if fm.get("discuss_last"):
                    out["discuss"].add(str(fm["discuss_last"]))
                break
    return out


def plan_ends_dedupe(rows, live, data=None):
    """ResumeLaw 一次性清理：同卡同角色多視窗 → 保留 working 者＋ACS 登記之現任端
    （develop_ccs／discuss_last；皆無則保留最新一個），其餘未標 N／O 者退役（開發端 N、討論端 O）。
    done／blocked 即使行程仍在（idle）也退役——它們不是現任端，不會再被響鈴選中。→ [(job_id, 舊名, 新 status, 原因)]"""
    groups = {}
    for r in rows:
        if r["parsed"] and r.get("card") and r.get("role") in RETIRE_CODE:
            groups.setdefault((r.get("repo"), r["card"], r["role"]), []).append(r)
    plan = []
    for (repo, card, role), rs in sorted(groups.items(), key=lambda kv: str(kv[0])):
        act = [r for r in rs if not _retired(r["a"])]
        if len(act) < 2:
            continue
        reg = _registered_ends(data or {}, repo, card, act[0]["a"].get("cwd"))[role]
        keep = {id(r) for r in act if r["a"].get("state") == "working" or r["a"].get("status") == "busy"
                or any(ccs_match(r["a"].get("sessionId", ""), c) for c in reg)}
        if not keep:
            keep = {id(max(act, key=lambda r: int(r["a"].get("startedAt") or 0)))}
        for r in act:
            if id(r) in keep:
                continue
            plan.append((r["a"]["id"], r["a"].get("name"), status_add_code(r["status"], RETIRE_CODE[role]),
                         "%s/%s %s 重複（保留 %s）" % (repo, card, role,
                                                   ",".join(x["a"]["id"] for x in act if id(x) in keep))))
    return plan


def cmd_ends_dedupe(args):
    cfg, data, ranks, rows = _registry(args)
    plan = plan_ends_dedupe(rows, set(live_from_sessions()), data)
    rc = 0
    for jid, old, st, why in plan:
        print("%s %s：%r → status %s（%s）" % ("退役" if args.apply else "計畫", jid, old, st, why))
        if args.apply:
            sid = next(r["a"].get("sessionId") for r in rows if r["a"]["id"] == jid)
            why = tg.recheck(sid, jid, agents_json)
            if why:
                print("略過 %s：%s" % (jid, why))
                continue
            rc = max(rc, cmd_status_set(argparse.Namespace(config=args.config, cards=args.cards, job_id=jid,
                                                           status=st, apply=True)))
    print("共 %d 筆%s" % (len(plan), "" if args.apply else "（dry-run；加 --apply 執行）"))
    return rc


EXIT_CODES = "NAC"   # 261024 ExitLaw：開發端標其一 → 退出 agent views（討論端不退）
CODE_MEANING = {"N": "已 /session-next 交棒", "O": "已超出上下文門檻（Old）", "A": "ACS 已封存"}


def pct_tag(status, used, theta, near=0.8):
    """CtxTagLaw（特例模式不再恆標）：used≥near·θ（θ＝預設門檻，特例模式同）且無 N／A／C 才標；其餘移除。
    只在本窗 h3 收工（tail-sync）時更新，不隨他窗改名／排序批次刷新。→ 新 status（None＝空）"""
    atoms = [a for a in (status.split(" | ") if status else []) if not PCT.match(a)]
    terminal = any(status_has(" | ".join(atoms), c) for c in EXIT_CODES)
    show = used is not None and theta is not None and used >= near * theta and not terminal
    return " | ".join(atoms + (["%d%%" % min(100, round(used))] if show else [])) or None


def wake_guard(ccs, jobs, flag_dir):
    """WakeLaw：本窗名稱含 N／O／A 而被門鈴喚醒 → 首次 refuse（h7 背景開接班端，NoUserWindowLaw 261203）；其後 ignore（不回、不做）。→ dict"""
    j = next((a for a in jobs if ccs_match(a.get("sessionId", ""), ccs)), None)
    if not j or not _retired(j):
        return {"action": "pass"}
    st = job_status(j) or ""
    code = next(c for c in RETIRED_CODES if status_has(st, c))
    flag = Path(flag_dir) / ("wake-refuse-%s.json" % ccs)
    try:
        seen = json.loads(flag.read_text(encoding="utf-8")).get("name") == j["name"]   # 名稱變過（重進場再退場）→ 重新計
    except (OSError, ValueError, AttributeError):
        seen = False
    if seen:
        return {"action": "ignore", "code": code, "job": j["id"]}
    flag.parent.mkdir(parents=True, exist_ok=True)
    flag.write_text(json.dumps({"ts": time.time(), "code": code, "name": j["name"]}, ensure_ascii=False), encoding="utf-8")
    return {"action": "refuse", "code": code, "job": j["id"], "name": j["name"],
            "reply": "本端「%s」已標 %s（%s），不再受理；接班端由 h7 背景開（NoUserWindowLaw）"
                     % (j["name"], code, CODE_MEANING[code])}


def exit_mark_path(ccs):
    return claude_dir() / "state" / ("exit-mark-%s.json" % ccs)


def exit_marked(ccs, status):
    """ExitProvenanceLaw：N／A／C 由機械流程（session-next／git-commit／session-archive 經 mark-code）標上
    才算可自動退出；使用者手標（尚未真正 /session-next）不退。→ bool"""
    try:
        code = json.loads(exit_mark_path(ccs).read_text(encoding="utf-8")).get("code")
    except (OSError, ValueError, AttributeError):
        return False
    return bool(code) and status_has(status or "", code)


def mark_code(ccs, code, jobs, status_set, record=True):
    """MarkLaw：self 之 job 名稱併入 code（已含則略過）；code∈N／A／C 且 status_set 實寫 → 留 exit-mark（機械標記證明）。
    → {result, job?, status?}"""
    j = next((a for a in jobs if ccs_match(a.get("sessionId", ""), ccs)), None)
    if not j or not name_parse(j.get("name")):
        return {"result": "查無 job 或名稱未登記，略過"}
    if record and code in EXIT_CODES:
        try:
            exit_mark_path(j.get("sessionId") or ccs).parent.mkdir(parents=True, exist_ok=True)
            exit_mark_path(j.get("sessionId") or ccs).write_text(json.dumps({"ts": time.time(), "code": code}), encoding="utf-8")
        except OSError:
            pass
    cur = job_status(j)
    if status_has(cur or "", code):
        return {"result": "已標，略過", "job": j["id"]}
    st = status_add_code(cur, code)
    rc = status_set(j["id"], st)
    return {"result": "已標" if rc in (0, None) else "標記失敗 rc=%s" % rc, "job": j["id"], "status": st}


def mark_retired(ccs, role, jobs, status_set):
    """BudgetRetireLaw（討論端超過 ctx 門檻自動標 O）：self 之 job 名稱併入 N／O（已標則略過）。
    status_set(job_id, status) → rc。→ {result, job?, status?}"""
    j = next((a for a in jobs if ccs_match(a.get("sessionId", ""), ccs)), None)
    if not j or not name_parse(j.get("name")):
        return {"result": "查無 job 或名稱未登記，略過"}
    if _retired(j):
        return {"result": "已標，略過", "job": j["id"]}
    st = status_add_code(job_status(j), RETIRE_CODE[role])
    rc = status_set(j["id"], st)
    return {"result": "已標" if rc in (0, None) else "標記失敗 rc=%s" % rc, "job": j["id"], "status": st}


def cmd_mark_retired(args):
    if args.role not in RETIRE_CODE:
        print("錯誤：--role 須為 develop｜discuss")
        return 2
    def st(job, status):
        if not args.apply:
            return 0
        with contextlib.redirect_stdout(sys.stderr):
            return cmd_status_set(argparse.Namespace(config=args.config, cards=args.cards, job_id=job, status=status,
                                                     apply=True))
    return _emit(dict(mark_retired(args.ccs, args.role, _agents_or_empty(), st), apply=bool(args.apply)))


def _status_setter(args):
    def st(job, status):
        if not args.apply:
            return 0
        with contextlib.redirect_stdout(sys.stderr):
            return cmd_status_set(argparse.Namespace(config=args.config, cards=args.cards, job_id=job, status=status,
                                                     apply=True))
    return st


def cmd_mark_code(args):
    return _emit(dict(mark_code(args.ccs, args.code, _agents_or_empty(), _status_setter(args), record=bool(args.apply)),
                      apply=bool(args.apply)))


def cmd_acs_mark(args):
    """ArchiveMarkLaw：ACS 全部登記端（develop／discuss／claude_session_ids）併入 code（封存＝A）；開發端隨即 retire（ExitLaw 守門）。"""
    acs_dir = acs_dir_of(args.acs)[0]
    fm = read_session_fm(acs_dir)
    ids = {str(x) for x in (fm.get("claude_session_ids") or []) + (fm.get("discuss_ccs") or []) + [fm.get("develop_ccs")] if x}
    jobs = _agents_or_empty()
    st = _status_setter(args)
    out = []
    for c in sorted(ids):
        r = mark_code(c, args.code, jobs, st, record=bool(args.apply))
        if r.get("job"):
            out.append(r)
    if args.apply and args.code in EXIT_CODES:
        for r in out:
            sid = next(j.get("sessionId") for j in jobs if j["id"] == r["job"])
            out_r = io.StringIO()
            with contextlib.redirect_stdout(out_r):
                rc = cmd_retire(argparse.Namespace(config=args.config, cards=args.cards, job_id=r["job"], expect_ccs=sid, apply=True))
            r["retire"] = "已退場" if rc == 0 else out_r.getvalue().strip().splitlines()[-1:]
    return _emit({"acs": args.acs, "code": args.code, "marked": out, "apply": bool(args.apply)})


def cmd_wake_guard(args):
    return _emit(wake_guard(args.ccs, _agents_or_empty(), claude_dir() / "state"))


def cmd_tail_sync(args):
    """每輪收工（h3 Stop）：CtxTagLaw 更新名稱末 NN%＋ExitLaw（開發端 N／A／C → 延遲 retire 退出 agent views）。"""
    # CommitTimingLaw（使用者第二次提出）：收工（h3 Stop）不再 commit／push；prod 卡只在
    # /session-next、/task-next、開發機交接、使用者指定時經 `prod-sync` 一次提交（取代 FinalSyncLaw 每輪收工提交）
    cfg, data, ranks, rows = _registry(args)
    r = next((x for x in rows if ccs_match(x["a"].get("sessionId", ""), args.ccs)), None)
    if r and not r["parsed"]:   # 261024：新窗首輪收工即補名（working 中 CC 會覆寫名稱，最早只能在首次 Stop）
        msgs = heal_and_pin(cfg, data, ranks, dict(r["a"], state="idle"), args.config, args.cards, args.apply)
        return _emit({"result": "名稱未登記 → heal", "heal": msgs, "apply": bool(args.apply)})
    if not r:
        return _emit({"result": "查無 job，略過"})
    ml = model_letter_of(cfg, getattr(args, "model", None))
    if ml and ml != r["parsed"][1]:   # ModelSwitchLaw：中途 /model 換模型 → 收工時換名稱模型字母
        no, _, card, st0 = r["parsed"]
        nm = rebuild_name(no, ml, card, st0)
        if args.apply:
            with contextlib.redirect_stdout(io.StringIO()):
                rename_job(r["a"]["id"], nm, True)
        r = dict(r, a=dict(r["a"], name=nm), parsed=(no, ml, card, st0))
    role = r["role"] or "develop"
    used = ctx_used(r["a"]["sessionId"], cfg)
    new = pct_tag(r["status"], used, theta_of(cfg, role), float(cfg.get("ctx_tag_near", 0.8)))
    out = {"job": r["a"]["id"], "status": r["status"], "new_status": new, "used": used}
    if new != (r["status"] or None) and args.apply:
        out["rename_rc"] = _status_setter(args)(r["a"]["id"], new or "")
    if any(status_has(new or "", c) for c in EXIT_CODES) and not exit_marked(r["a"]["sessionId"], new):
        out["exit"] = "N／A／C 為手標（非機械流程標記）→ 不自動退出"
    elif role == "develop" and r["a"].get("kind", "background") == "background" and retire_check(cfg, dict(r, status=new))[0]:
        out["exit"] = "排程 %ss 後 retire" % args.exit_delay
        if args.apply:
            subprocess.Popen(["sh", "-c", 'sleep %d; "%s" "%s" retire %s --apply --expect-ccs %s' % (args.exit_delay, sys.executable,
                              os.path.join(os.path.dirname(os.path.abspath(__file__)), "session_views.py"),
                              shlex.quote(r["a"]["id"]), shlex.quote(r["a"]["sessionId"]))], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return _emit(dict(out, apply=bool(args.apply)))


def _agents_or_empty():
    try:
        return agents_json()
    except Exception:  # noqa — agents 不可用 → 退回舊行為（離線即 spawn）
        return []


# ---------------------------------------------------------------- BusyHandoffLaw
# 事故：雙中心卡響鈴判舊開發端「滿」→ 舊窗正在做 337 仍開新窗＋舊窗標 N；N 只是改名不是停手，兩窗同改 scroll_hub.py、各自 commit／發布。
# 三擋：①舊開發端 working → 不開新窗，交辦只留信箱（舊窗收工時 H3-NEXT 逼 /session-next，下一代照讀）；
# ②舊窗 idle 才交棒，響過但未完成的交辦仍可接手；③h35 擋非 develop_ccs 窗改檔／commit／發布。
def job_by_ccs(jobs, ccs):
    return next((j for j in jobs or () if ccs and j.get("sessionId") and ccs_match(j["sessionId"], ccs)), None)


def busy_develop_dups(jobs, cfg=None):
    """同卡 working 開發端 ≥2 → {卡名: [job id…]}（中心派送前自查；>1＝先停已交棒者）。"""
    cfg = cfg if (cfg or {}).get("model_letter") else load_config(None)
    by = {}
    for j in jobs or ():
        p = name_parse(j.get("name"))
        if not p or j.get("state") != "working" or letter_to_role(p[1], cfg) != "develop":
            continue
        by.setdefault(p[2], []).append(j.get("id"))
    return {c: ids for c, ids in by.items() if len(ids) > 1}


def handoff_mark_path(ccs, project=None):
    return _state_dir(project) / ("handoff-%s.json" % ccs)


def old_develop_handoff(acs_dir, acs, prev, apply=False, jobs=None, project=None, status_set=None):
    """新開發端進場、舊 develop_ccs≠本窗（BusyHandoffLaw）：舊窗一律留交棒標記（h35 擋其改檔／commit／發布）；
    舊窗 working → 不略過：標 N＋明列「仍在忙，已被 h35 擋寫入，做完當輪即停」；idle → 標 N 並 retire。→ dict"""
    out = {"ccs": ccs8(prev)}
    if apply:
        out["handoff_mark"] = handoff_mark(prev, acs, acs_dir, "superseded", project)
    jobs = (_agents_or_empty() if apply else []) if jobs is None else jobs
    j = next((a for a in jobs if a.get("sessionId") == prev), None)
    if not j:
        out["state"] = "offline"
        return out
    out.update(job=j.get("id"), state=j.get("state"))
    st = status_add_code(job_status(j), "N") if name_parse(j.get("name")) else None
    if apply and st and status_set is None:
        def status_set(job, s):
            with contextlib.redirect_stdout(io.StringIO()):
                return cmd_status_set(argparse.Namespace(config=None, cards=None, job_id=job, status=s, apply=True))
    if apply and st:
        status_set(j["id"], st)
        out["status"] = st
    if j.get("state") == "working" or j.get("status") == "busy":
        out["action"] = "舊窗仍在忙：已標 N 並由 h35 擋其改檔／commit／發布，未完成項只能寫 relay；做完當輪即停"
    elif apply and st:
        out["action"] = "舊窗閒置：已標 N" + (machine_retire_develop(j["id"], st, None, None, prev) or "")
    return out


def handoff_mark(ccs, acs, acs_dir, why, project=None):
    """交棒／被接手之舊開發端留標記（h35 讀）：mode 檔刪後仍認得「本窗曾是此卡開發端、現已不是」。"""
    p = handoff_mark_path(ccs, project)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write(p, json.dumps({"ccs": ccs, "acs": acs, "acs_dir": str(acs_dir), "why": why, "ts": time.time()},
                                    ensure_ascii=False))
    except OSError:
        pass
    return str(p)


RESUME_FAIL = {5: "resume 失敗（身分或回合未確認，未記鈴）", 4: "resume 失敗（本人正開著這個窗，未停窗），未記鈴"}   # sv_busy resume 的回傳碼；字首「resume 失敗」是各呼叫端判沒響到的依據，不可改


def bell_status(out):
    """保留舊 result 文案，另列出口狀態。排隊成功不代表收件。"""
    result = str(out.get("result", ""))
    if result == "待送鈴":
        return "待送鈴"
    if result.startswith("已響鈴") or out.get("resume_rc") == 0 or out.get("spawn_rc") in (0, 3):
        return "已響鈴"
    if (out.get("action") == "host_bell" or result.startswith(("錯誤", "未 spawn", "未送鈴"))
            or "失敗" in result):
        return "響鈴失敗"
    return "只投遞"


def notify_run(plan, spawn=None, status_set=None, record=None, job_of=_job_of_ccs, resume=None):
    """261015 sentinel 缺口 session-notify:manual-doorbell-sequence×4：plan→spawn→status-set O→record 收進單一入口。
    send 仍須模型 SendMessage（模型工具），回傳 record_cmd 供送鈴後執行；其餘 action 腳本內全做完。"""
    a = plan["action"]
    out = dict(plan)
    try:
        if a in ("host_bell", "no_bell"):   # HostBellLaw（i62）
            result = sv_host_bell.run_host_bell(plan, out, record)
            if result["action"] == a and not observation_blocked(result):
                _seat_takeover(plan)
            return result
        result = _notify_run(plan, out, a, spawn, status_set, record, job_of, resume)
        if a in ("send", "relay_next") or result.get("resume_rc") == 0 or result.get("spawn_rc") in (0, 3):
            _seat_takeover(plan)
        return result
    finally:   # i12 D048.1②：每次決策（含略過、待送鈴、spawn 失敗）都留稽核行
        out.setdefault("bell_status", bell_status(out))
        notify_audit(plan.get("acs"), plan.get("to"), "decide", action=a, result=out.get("result"),
                     bell_status=out["bell_status"],
                     target=plan.get("target_ccs"), inbox_max=plan.get("inbox_max"), offset=plan.get("offset"),
                     skip_reason=plan.get("skip_reason"), dedup=plan.get("dedup") or None, full=plan.get("full") or None)


def _seat_takeover(plan):
    """TakeoverLaw：本機接手 → {to}_host 改回本機（之後的通知不再判跨機；新端進場 prod-mark 亦同值）。"""
    tk = plan.get("takeover")
    if tk and plan.get("action") != "skip":
        try:
            tk["seated"] = seat_host(Path(tk["acs_dir"]), plan["to"], tk["to"])
        except (OSError, AttributeError, KeyError) as e:
            tk["seated"] = "錯誤：%s" % e


def _notify_run(plan, out, a, spawn, status_set, record, job_of, resume=None):
    if a == "skip":
        out["result"] = "略過" + tg.suffix(plan)
        return out
    if a == "queue_busy":   # BusyHandoffLaw ①：只投遞；記鈴防重響（舊窗收工 H3-NEXT 交棒）
        record(plan["acs"], plan["to"], plan["inbox_max"])
        out["result"] = "排隊（舊開發端忙碌，不開新窗）"
        return out
    if a == "cross_host":   # 記鈴＝已交由 T1 末行通知使用者（防 h3 RingGate 誤擋）
        record(plan["acs"], plan["to"], plan["inbox_max"])
        out["result"] = "跨機：不響鈴（%s）" % plan["cross"]["host"]
        return out
    if a in ("resume", "resume_next"):
        rc = resume(plan)
        out["resume_rc"] = rc
        if rc != 0:
            out["result"] = RESUME_FAIL.get(rc, "resume 失敗（rc=%s），未記鈴" % rc)
            return out
        record(plan["acs"], plan["to"], plan["inbox_max"])
        out["result"] = a
        return out
    ref = ("%s:%s" % (plan["repo"], plan["acs"])) if plan.get("repo") else plan["acs"]
    if a in ("send", "relay_next"):
        out["record_cmd"] = ("python3 ${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py notify-record "
                             "%s --to %s --inbox-max %d" % (shlex.quote(ref), plan["to"], plan["inbox_max"])
                             + (" --target %s" % shlex.quote(plan["target_ccs"]) if plan.get("target_ccs") else ""))
        out["result"] = "待送鈴"
        return out
    if not plan.get("card"):
        out["result"] = "未 spawn：%s" % plan.get("note", "查無卡名")
        return out
    if plan.get("consume_upto"):   # BusyHandoffLaw ②：預推不認領，新窗仍收未完成件
        try:
            ad = acs_dir_of(("%s:%s" % (plan["repo"], plan["acs"])) if plan.get("repo") else plan["acs"])[0]
            out["consume"] = consume_mark(ad, apply=True, upto=plan["consume_upto"])
        except (RuntimeError, OSError) as e:
            out["consume"] = {"error": str(e)}
    rc = spawn(plan)
    out["spawn_rc"] = rc
    if rc not in (0, 3):  # 3＝已開新端但名稱不一致，仍算已送達
        out["result"] = "spawn 失敗（rc=%s），未記鈴" % rc
        return out
    res = "spawn"
    retired = [r["job"] for r in plan.get("retire_old") or () if status_set(r["job"], r["status"]) in (0, None)]
    if retired:
        res = "spawn+退役舊端 %s" % ",".join(retired)
    if a == "spawn_retire_old":
        job = job_of(plan["status_set_old"]["ccs"])
        if job:
            code = plan["status_set_old"].get("status") or RETIRE_CODE.get(plan.get("to"), "O")
            res = tg.marked(status_set(job, code), code)
        else:
            res = "spawn（舊端 job 查無，略過 O）"
    record(plan["acs"], plan["to"], plan["inbox_max"])
    out["result"] = res
    return out


def machine_retire_develop(job_id, status, cfg_path=None, cards=None, expected=None):
    """ExitProvenanceLaw 補：腳本自己把舊開發端標 N（resume 另開副本／spawn 接手退役）＝機械標記
    → 留 exit-mark 並立即 retire（舊端不會再有 Stop，tail-sync 永遠等不到）；working 中、或 RetireLaw 守門不過 → 只標不退。→ 訊息"""
    if not status_has(status or "", "N"):
        return ""
    jobs = _agents_or_empty()
    j = next((a for a in jobs if a.get("id") == job_id), None)
    if not j:
        return ""
    why = tg.stop_guard(expected or j.get("sessionId"), jobs, job=job_id)
    if why and why != tg.BUSY:
        return "；舊端未退出（%s）" % why
    if why:
        return "；舊端 %s 仍在忙（h35 已擋其改檔／commit／發布，做完當輪即停）" % job_id
    try:
        exit_mark_path(j["sessionId"]).parent.mkdir(parents=True, exist_ok=True)
        exit_mark_path(j["sessionId"]).write_text(json.dumps({"ts": time.time(), "code": "N"}), encoding="utf-8")
    except (OSError, KeyError):
        pass
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cmd_retire(argparse.Namespace(config=cfg_path, cards=cards, job_id=job_id, expect_ccs=j["sessionId"], apply=True))
    return "；舊端 %s %s" % (job_id, "已退出 agent views" if rc == 0 else "未退出（%s）" % buf.getvalue().strip().splitlines()[-1:])


def _job_state(job_id):
    try:
        return json.loads(job_state_path(job_id).read_text(encoding="utf-8")) or {}
    except (OSError, ValueError, TypeError):
        return {}


def own_new_jobs(jobs, before, prompt=None, name=None, resume_sid=None):
    """OwnNewJobLaw（261102 work hub 交辦）：前後清單差集只算「候選」；同秒他 ACS 的 spawn／resume
    也會出現在差集（261030 14:45:40 排程錯峰 resume 把工作中心新開討論端 42e516b4 誤認副本、改名 P37｜排程錯峰，
    之後回報工作中心的門鈴名稱就算成排程錯峰窗）。只認本次啟動者：state.json resumeSessionId＝被接續 id（副本）
    ∨ intent＝本次 prompt ∨ 名稱＝本次指定名；三者皆無據 → 不認（寧可不改名，不可改到他窗）。"""
    out = []
    for a in jobs or ():
        if a.get("id") in before or (resume_sid and a.get("sessionId") == resume_sid):
            continue
        st = _job_state(a["id"])
        if resume_sid and st.get("resumeSessionId") and ccs_match(st["resumeSessionId"], resume_sid):
            out.append(a)
        elif prompt and (st.get("intent") or "").strip() == str(prompt).strip():
            out.append(a)
        elif name and (a.get("name") == name or st.get("name") == name):
            out.append(a)
    return out


def resume_finalize(p, before, cfg_path=None, cards=None):
    """resume 後驗身分：同 ID → 補色；CC 另開副本（新 ID）→ 副本承接舊名＋上色＋依序歸位，舊端標退役碼（開發 N／討論 O）"""
    try:
        cfg = load_config(cfg_path)
        data = cards_data(argparse.Namespace(cards=cards))   # I19：聚合讀全部中心檔
        ranks = card_rank(data)
        jobs = agents_json()
        # 自清單還原者同 ID 不算副本；他 ACS 同時開的窗不算副本（OwnNewJobLaw）
        new = own_new_jobs(jobs, before, prompt=p.get("prompt"), resume_sid=p["resume_sid"])
        same = next((a for a in jobs if a.get("sessionId") == p["resume_sid"]), None)
        if not new:
            return "resume 同 ID：" + "；".join(heal_job(cfg, data, ranks, same) if same else ["查無舊 job"])
        msgs = ["resume 另開副本 %s" % ",".join(a["id"] for a in new)]
        for a in new:
            msgs += heal_job(cfg, data, ranks, a, name=p.get("resume_name"))
        if same and p.get("resume_name") and not tg.recheck(p["resume_sid"], p.get("resume_job", same["id"]), agents_json):
            st = status_add_code(job_status(same), RETIRE_CODE[p["resume_role"]])
            with contextlib.redirect_stdout(io.StringIO()):
                cmd_status_set(argparse.Namespace(config=cfg_path, cards=cards, job_id=same["id"], status=st, apply=True))
            msgs.append("舊端 %s 標 %s%s" % (same["id"], st, machine_retire_develop(same["id"], st, cfg_path, cards, p["resume_sid"])))
        with contextlib.redirect_stdout(io.StringIO()):
            cmd_order_insert(argparse.Namespace(config=cfg_path, cards=cards, apply=True), [a["id"] for a in new])
        return "；".join(msgs)
    except Exception as e:  # noqa
        return "resume_finalize 降級：%s" % e


@contextlib.contextmanager
def notify_lock(acs_dir):
    """item25 清單 5：同 ACS notify-run 互斥（{acs_dir}/.notify.lock 非阻塞 flock，持到 record 完成）。
    取不到 → yield False（呼叫端回 skip）。與「state 後寫」不衝突：鎖是互斥，不是記帳。"""
    import fcntl
    try:
        fd = os.open(str(Path(acs_dir) / ".notify.lock"), os.O_RDWR | os.O_CREAT, 0o644)
    except OSError:
        yield True   # ACS 目錄不可寫／不存在 → 不擋（後續 plan 自會報錯）
        return
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True
    finally:
        os.close(fd)


def cmd_notify_run(args):
    targets = _csv(args.acs)
    if len(targets) > 1:   # MultiAcsLaw：逗號分隔多 ACS → 逐一響鈴、各自去重／鎖，stdout＝單一 JSON 陣列
        return _emit_list(notify_run_multi(args, targets))
    return _cmd_notify_run_one(args)


def _notify_one(args, acs):
    """單一 ACS 的 notify-run（含鎖、heal、pin、recheck），回傳其 JSON dict（stdout 吞下解析）。"""
    ns = argparse.Namespace(**dict(vars(args), acs=acs))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = _cmd_notify_run_one(ns)
    raw = buf.getvalue().strip()
    try:
        out = json.loads(raw.splitlines()[-1])
    except (ValueError, IndexError):
        out = {"acs": acs, "result": "錯誤：%s" % (raw[-300:] or "notify-run rc=%s" % rc)}
    out.setdefault("acs", acs)
    out["target_arg"] = acs
    return out


def _would_spawn(args, acs):
    """多 ACS 開窗上限預判：只規劃不執行；規劃失敗視為不開窗（交 notify-run 本身報錯）。"""
    try:
        live, _ = _live_arg(args)
        pl = notify_plan(acs, args.to, args.from_role, live, args.force, card=args.card, cards=args.cards,
                         jobs=_agents_or_empty(), takeover=getattr(args, "takeover", False),
                         routine=getattr(args, "routine", False), wake_reason=getattr(args, "reason", None))
        return pl.get("action") in ("spawn", "spawn_retire_old")
    except (ValueError, RuntimeError):
        return False


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_config import (  # noqa: E402
    model_letter_of,
    PCT, agents_json, card_field_values, card_rank, claude_dir, letter_to_role, load_config, name_parse,
    status_has,
)
from sv_cards_write import (  # noqa: E402
    _atomic_write,
)
from sv_modes import (  # noqa: E402
    job_state_path, rebuild_name, rename_job, seat_host,
)
from sv_identity import (  # noqa: E402
    _registry, cards_data, heal_and_pin, heal_job,
)
from sv_order import (  # noqa: E402
    cmd_order_insert, cmd_status_set,
)
from sv_pins import (  # noqa: E402
    cmd_retire, retire_check,
)
from sv_notify_state import (  # noqa: E402
    _state_dir, acs_dir_of, acs_root, ccs8, ccs_match, ctx_used, notify_audit, read_session_fm,
    target_ccs_list, theta_of,
)
from sv_notify_plan import (  # noqa: E402
    RETIRED_CODES, RETIRE_CODE, _retired, consume_mark, job_status, notify_plan, observation_blocked, status_add_code,
)
import sv_host_bell  # noqa: E402
from sv_busy import (  # noqa: E402
    _cmd_notify_run_one, _csv, _emit, _emit_list, _live_arg, live_from_sessions, notify_run_multi,
)
