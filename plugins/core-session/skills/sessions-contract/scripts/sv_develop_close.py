"""develop-close 的寫入順序、結果欄位與逐段回報。"""
import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

import host_seat
import inbox_claims
from sv_autodecide import _callbacks, _check_develop_seat, _SeatRefused, turn_write
from sv_busy import _emit, cmd_budget
from sv_develop import _mark_mode_produced, _mark_user_digested, flush_requested, hub_digest_decide
from sv_intake import close_gates, item_sync_hook
from sv_modes import hub_kind, prod_cross, prod_settle
from sv_notify_run import _job_of_ccs, cmd_notify_run
from sv_notify_state import _max_idx, acs_dir_of, ccs8, read_session_fm
from sv_order import cmd_status_set
from sv_pointer import hub_digest_add, hub_digest_path
from sv_relay import TURN_LOCK_NAME, goal_apply, goal_budget_line, goal_line, t1_lint
from sv_reviewed import reviewed_close
from sv_turn_store import _card_lock


def cmd_develop_close(args):
    """develop-close 入口（StdoutJsonLaw，FOS issue 7）：各子步驟的提示一律改走 stderr，stdout 只印一個 JSON（參數或模板不符＝一行「錯誤：」＋rc 2，
    此時沒有寫 turn）。turn 已寫入後才出錯 → 仍印 JSON，result=partial 並寫明不可重跑，避免同一輪寫兩次。"""
    out = {"apply": bool(args.apply), "t4": []}
    try:
        with contextlib.redirect_stdout(sys.stderr):
            _develop_close(args, out)
    except _CloseRefused as e:
        print("錯誤：%s" % e)
        return 2
    except Exception as e:  # noqa: BLE001
        if not (args.apply and (out.get("turn") or out.get("digest"))):
            raise
        out.update(result="partial", error="%s: %s" % (type(e).__name__, e), note="turn 或摘要已寫入，不要重跑 develop-close；只補做缺的步驟")
    return _emit(out)


class _CloseRefused(RuntimeError):
    """寫 turn 前即拒絕（未落檔）。"""


def _close_skip(out, reason, *names):
    out.setdefault("steps", []).extend({"step": name, "status": "skipped", "reason": reason} for name in names)


@contextlib.contextmanager
def _close_step(out, name, reason="完成"):
    """階段理由使用固定文案，原有例外仍交給呼叫端處理。"""
    row = {"step": name, "status": "ok", "reason": reason}
    out.setdefault("steps", []).append(row)
    try:
        yield row
    except Exception:
        row.update(status="error", reason="階段執行失敗")
        raise


def _close_record(value):
    return value if isinstance(value, dict) else {}


def _develop_close(args, out):
    """session-develop Step 7–11：結果依執行順序加入 out["steps"]，保留原有結果欄位。
    notify.result=待送鈴 → 模型 SendMessage(notify.send_to, notify.message) 後執行 notify.record_cmd。
    HubDigestLaw：中心 ACS 草稿無可動作項時入摘要帳，budget／status-set 照跑。"""
    import item_pointer

    ccs = args.ccs or host_seat.resolve()[1]
    force = getattr(args, "force", False)
    if force:
        out["force"] = True
    try:
        with _close_step(out, "PrepareT1", "已讀草稿並處理檔頭"):
            acs_dir, _, acs, _ = acs_dir_of(args.acs)
            _check_develop_seat(acs_dir, ccs, force)
            src = sys.stdin.read() if args.from_file == "-" else Path(args.from_file).read_text(encoding="utf-8")
            src = __import__("t1_head").fill(src, ccs, args.model)
        with _close_step(out, "HubAskGate", "通過") as step:
            __import__("hub_ask_gate").guard(acs_dir, src, out, getattr(args, "cards", None))
            if "ask_gate" not in out:
                step.update(status="skipped", reason="非中心 ACS")
        receipt = {}
        gg = close_gates(acs_dir, src, receipt=receipt, step=lambda name: _close_step(out, name, "通過"))
        if gg:
            raise RuntimeError(gg)
        with _close_step(out, "HubDigest") as step:
            dg = hub_digest_decide(acs_dir, src, ccs, flush_requested(args), step=step)
            if dg is not None:
                bad = t1_lint(src)
                if bad:   # 入帳也守 T1 模板（日後併入 T1 才不會壞版）
                    raise RuntimeError("T1 模板不符，拒絕入帳：%s" % "；".join(bad))
                if args.apply:
                    with _card_lock(acs_dir / TURN_LOCK_NAME):
                        _check_develop_seat(acs_dir, ccs, force)
                        dg["count"] = hub_digest_add(acs_dir, src, "develop-close", ccs=ccs8(ccs) or None, model=args.model)
                        with _close_step(out, "MarkUserDigested", "已標記 user 半步") as mark_step:
                            ui = _mark_user_digested(acs_dir, ccs, None, "develop", text=src, closing=True,
                                                     report=out, locked=True, step=mark_step)
                step["reason"] = "已併入摘要帳" if args.apply else "已預覽摘要帳"
                if type(dg["count"]) is int:
                    step["reason"] += "第 %d 筆" % dg["count"]
        if dg is not None:
            _close_skip(out, "走摘要入帳分支", "CrossNotify", "WriteT1", "T1FieldGaps", "FosLedgerSync",
                        "SeenDraft", "ItemSync", "Notify", "T4Round", "T4", "ProdSettle")
            if args.apply:
                if ui is not None:
                    out["user_index"] = ui
                _auto_report(args.acs, acs_dir, src, None, None, out, args.status)
                with _close_step(out, "MarkModeProduced", "已標記本窗產出") as step:
                    _mark_mode_produced(ccs, acs, step=step)
                _goal_out(acs_dir, src, out, receipt)
            out.update(turn=None, notify=None, digest={"path": str(hub_digest_path(acs_dir)), "count": dg["count"]})
            if not args.apply:
                _close_skip(out, "乾跑", "MarkUserDigested", "AutoReport", "MarkModeProduced", "GoalApply",
                            "Budget", "AutoNext", "StatusSet", "AutoPublish")
                out["result"] = "dry-run（將併入摘要帳第 %d 筆：不寫 turn、不響鈴）" % dg["count"]
                return
            _close_tail(args, ccs, out)
            _auto_publish(out)
            out["result"] = "digested"
            return
        _close_skip(out, "走 T1 分支", "MarkUserDigested", "MarkModeProduced")
        with _close_step(out, "CrossNotify", "已補跨機進場提示") as step:
            _, repo_, _, _ = acs_dir_of(args.acs)
            cross = prod_cross(acs_dir, "discuss", ("%s:%s" % (repo_, acs)) if repo_ else acs, step=step)
            if cross and "/session-prod-discuss" not in src:
                src = src.rstrip("\n") + "\n" + cross["line"] + "\n"
            elif step["status"] == "ok":
                step.update(status="skipped", reason="草稿已有進場提示" if cross else "無跨機進場提示")
        with _close_step(out, "WriteT1", "已寫 T1" if args.apply else "已預覽 T1") as step:
            tw = turn_write(acs_dir, "develop", "ai", src, ccs=ccs or None, model=args.model, apply=args.apply,
                            preview=not args.apply, closing=True, force=force)
            out["turn"] = {k: tw.get(k) for k in ("path", "index", "paired", "pointer", "mode_renewed", "digest_flushed", "pointer_warn")
                           if k in tw or k != "pointer_warn"}
            out.update(inbox_claims.notice(tw))
            out["turn"].update(__import__("drive_link").carry(tw))
            if tw.get("autodecide_error"):
                step.update(status="error", reason="T1 已寫入，自決落帳失敗")
    except _SeatRefused as e:
        raise _CloseRefused(e.message(args.acs)) from e
    except RuntimeError as e:
        raise _CloseRefused(str(e)) from e
    with _close_step(out, "T4Round", "已產生輪次指標"):
        out["t4"] = [item_pointer.round_line(acs_dir.name, tw["index"])]
    _field_gaps(acs_dir, src, tw["index"], out, args.apply)
    _fos_ledger(acs_dir, acs, src, tw["index"], args.apply, out)
    with _close_step(out, "SeenDraft", "已檢查看過的稿") as step:
        reviewed_close(acs_dir, out, args.apply, step=step)
    with _close_step(out, "ItemSync", "已同步工作項" if args.apply else "已預覽工作項同步") as step:
        draft = None if args.apply else (Path(tw["path"]).resolve(), tw["draft"])
        item_sync_hook(acs_dir, out, args.apply, "develop-close", draft=draft, cards_file=getattr(args, "cards", None))
        sync = _close_record(out.get("items_sync"))
        if out.get("items_sync_error") or sync.get("errors"):
            step.update(status="error", reason="同步工作項失敗")
        elif not sync:
            step.update(status="skipped", reason="無工作項需同步")
    if not args.apply:
        with _close_step(out, "T4", "已預覽指標") as step:
            out["t4"] = item_pointer.close_lines(acs_dir, tw["index"], apply=False, step=step)
        _close_skip(out, "乾跑", "Notify", "AutoReport", "GoalApply", "Budget", "AutoNext", "StatusSet", "ProdSettle", "AutoPublish")
        out["result"] = "dry-run（turn 預定 %03d；notify／budget／status-set 未執行）" % tw["index"]
        return
    _close_notify(args, out)
    _auto_report(args.acs, acs_dir, src, tw["index"], tw.get("rel"), out, args.status)
    _goal_out(acs_dir, src, out, receipt)
    _close_tail(args, ccs, out)
    with _close_step(out, "T4", "已更新指標") as step:
        out["t4"] = item_pointer.close_lines(acs_dir, tw["index"], apply=True, step=step)
    with _close_step(out, "ProdSettle", "已結算") as step:
        out["prod_settle"] = prod_settle(acs_dir)
        result = _close_record(out["prod_settle"]).get("result")
        if result in (None, "noop", "skip"):
            step.update(status="skipped", reason="無需 prod 結算")
        elif result != "ok":
            step.update(status="error", reason="prod 結算失敗")
    _auto_publish(out)
    out["result"] = "ok"


def _close_notify(args, out):
    with _close_step(out, "Notify", "已處理通知") as step:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cmd_notify_run(argparse.Namespace(config=args.config, cards=args.cards, acs=args.acs, to="discuss",
                                                  from_role="develop", live_ccs="", card=None, force=args.force_notify, routine=True))
        try:
            out["notify"] = json.loads(buf.getvalue().strip().splitlines()[-1])
        except (ValueError, IndexError):
            out["notify"] = {"result": "notify-run 輸出無法解析", "raw": buf.getvalue()[-300:]}
            step.update(status="error", reason="notify-run 輸出無法解析")
            return
        rows = out["notify"] if isinstance(out["notify"], list) else [out["notify"]]
        reports = [_notify_report(r) for r in rows]
        errors = [reason for status, reason in reports if status == "error"]
        if rc not in (0, None):
            errors.append("notify-run 回傳錯誤")
        if errors:
            step.update(status="error", reason="；".join(errors))
        elif len(reports) == 1:
            step["status"], step["reason"] = reports[0]
        elif reports and all(status == "skipped" for status, _ in reports):
            step.update(status="skipped", reason="本批通知無需響鈴")


def _notify_report(row):
    if not isinstance(row, dict):
        return "error", "通知結果格式無效"
    consume, takeover = row.get("consume"), row.get("takeover")
    if any(value is not None and not isinstance(value, dict) for value in (consume, takeover)):
        return "error", "通知附加結果格式無效"
    bell, result = row.get("bell_status"), row.get("result")
    seated = _close_record(takeover).get("seated")
    if bell == "響鈴失敗" or (isinstance(result, str) and result.startswith("錯誤")):
        return "error", "響鈴失敗"
    if _close_record(consume).get("error"):
        return "error", "記錄已讀失敗"
    if isinstance(seated, str) and seated.startswith("錯誤"):
        return "error", "通知接手登記失敗"
    if bell == "只投遞" or (isinstance(result, str) and result.startswith("略過")):
        return "skipped", "無需響鈴"
    if result == "待送鈴":
        return "ok", "待送鈴"
    return "ok", "已處理通知"


def _auto_publish(out):
    """AutoPublishLaw（D40.1）：develop-close 最後一步自動發布 FOS；結果寫 out["auto_publish"]（published／carried／skipped／failed／escalate）。
    非開發機 → result=skipped；無未發布 FOS commit → result=none（只一次輕量 git 查詢）；任何例外吞掉，收尾照常完成。明細 scripts/auto_publish.py。"""
    with _close_step(out, "AutoPublish") as step:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import auto_publish
            with contextlib.redirect_stdout(sys.stderr):
                out["auto_publish"] = auto_publish.run()
        except Exception as e:  # noqa: BLE001
            out["auto_publish"] = {"result": "error", "failed": "%s: %s" % (type(e).__name__, e)}
        r = _close_record(out["auto_publish"])
        result = r.get("result")
        last = r.get("last")
        if result in ("error", "failed", "escalate"):
            step.update(status="error", reason="自動發布失敗")
        elif _close_record(last).get("result") in ("error", "failed", "escalate"):
            step.update(status="error", reason="上次背景發布失敗")
        elif not r or (last is not None and not isinstance(last, dict)):
            step.update(status="error", reason="發布結果格式無效")
        elif result == "running":
            step.update(status="skipped", reason="背景發布已在執行")
        elif result == "none":
            step.update(status="skipped", reason="無待發布變更")
        elif result == "skipped":
            step.update(status="skipped", reason="本次無需自動發布")
        elif result == "started":
            step["reason"] = "已啟動背景發布"


def _field_gaps(acs_dir, src, index, out, written=True):
    """T1FieldGaps：SESSION.md `plain_by: hub` 的非中心 ACS → 缺口非空才寫 out["field_gaps"]。"""
    with _close_step(out, "T1FieldGaps", "已列出 T1 欄位缺口") as step:
        try:
            fm = read_session_fm(acs_dir)
            if fm.get("plain_by") != "hub" or hub_kind(fm):
                step.update(status="skipped", reason="僅檢查由中心轉白話的非中心 ACS")
                return
            import t1_fields
            found = t1_fields.gaps(src.replace("{turn}", "%03d" % index))
            if found:
                out["field_gaps"] = {"gaps": found, "next": t1_fields.next_hint(found, written)}
            else:
                step["reason"] = "無 T1 欄位缺口"
        except Exception:  # noqa: BLE001 — 提示失敗不可影響收尾
            step.update(status="error", reason="檢查 T1 欄位缺口失敗")


def _goal_out(acs_dir, src, out, receipt):
    """GoalFreshLaw：T1 的 + goal: 行落 RELAY.json（set／kept／cleared）；錯誤不擋收尾但輸出看得到。"""
    with _close_step(out, "GoalApply") as step:
        try:
            r = goal_apply(acs_dir, goal_line(src), budget=goal_budget_line(src), receipt=receipt)
            result = r.get("result")
            if result != "noop":
                out["goal"] = r
            ledger = r.get("hub_ledger")
            if result == "noop":
                step.update(status="skipped", reason="無目標更新")
            elif result == "refused" or (isinstance(ledger, str) and ledger.startswith("錯誤")):
                step.update(status="error", reason="套用目標更新失敗")
        except Exception as e:  # noqa: BLE001
            out["goal"] = {"result": "錯誤：%s" % e}
            step.update(status="error", reason="套用目標更新失敗")


def _fos_ledger(acs_dir, acs, src, index, apply, out):
    """FosLedgerSync（i75 261105）：在 FOS 開發機把經同意的 #arch／#value 待裁登版本帳。"""
    with _close_step(out, "FosLedgerSync") as step:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import fos_ledger_sync
            r = fos_ledger_sync.sync(acs_dir, acs, src, index, apply=apply)
            if r.get("result") in ("planned", "added"):
                out["version_ledger"] = r
                step["reason"] = "已登版本帳" if apply else "已預覽版本帳"
            else:
                step.update(status="skipped", reason="無待登版本帳項目")
        except Exception as e:  # noqa: BLE001
            out["version_ledger"] = {"result": "錯誤：%s" % e}
            step.update(status="error", reason="同步版本帳失敗")


def _auto_report(acs, acs_dir, src, index, rel, out, status=None):
    """AutoReportLaw：已回應的交辦／被中心接管 → 機械回報並喚醒中心開發端。
    index=None（入帳輪未寫 turn）→ 以現有最大編號＋1 判定已回應。"""
    with _close_step(out, "AutoReport", "已處理交辦回報") as step:
        try:
            if index is None:
                index = _max_idx([p.name for p in Path(acs_dir).glob("turns/**/*.md")]) + 1
            r_rel = ".ai-core/sessions/%s/%s" % (Path(acs_dir).name, rel) if rel else None
            with contextlib.redirect_stdout(sys.stderr):
                reps = _callbacks().auto_report(acs, src, index, r_rel, apply=True, report_status=status)
            out["callbacks"] = __import__("callback_batch").report_summary(reps)
        except Exception as e:  # noqa: BLE001 — 回報失敗不擋 T1 收尾
            out["callbacks"] = [{"result": "錯誤：%s" % e}]
            step.update(status="error", reason="回報交辦失敗")
            return
        if not out["callbacks"]:
            step.update(status="skipped", reason="無交辦需回報")
        elif isinstance(reps, (list, tuple)) and any(_callback_failed(r) for r in reps):
            step.update(status="error", reason="交辦回報或通知失敗")


def _callback_failed(row):
    row = _close_record(row)
    result = row.get("result")
    notification = _close_record(row.get("notify"))
    notify = notification.get("result")
    return (bool(row.get("batch_error"))
            or (isinstance(result, str) and result.startswith("錯誤"))
            or notification.get("bell_status") == "響鈴失敗"
            or (isinstance(notify, str) and notify.startswith(("錯誤", "notify 失敗", "notify-run 輸出無法解析"))))


def _close_tail(args, ccs, out):
    """develop-close 收尾共用段：budget（auto_next）→ status-set。"""
    if not ccs:
        _close_skip(out, "無 CCID", "Budget", "AutoNext", "StatusSet")
        return
    with _close_step(out, "Budget", "已讀取額度") as step:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cmd_budget(argparse.Namespace(session_id=ccs, role="develop", complexity=args.complexity))
        try:
            out["budget"] = json.loads(buf.getvalue().strip().splitlines()[-1])
        except (ValueError, IndexError):
            out["budget"] = {"stale": True, "raw": buf.getvalue()[-200:]}
            step.update(status="error", reason="budget 輸出無法解析")
        b = out["budget"]
        out["auto_next"] = bool(b.get("over")) and not b.get("stale")
        if step["status"] == "ok" and (b.get("error") or rc not in (0, None)):
            step.update(status="error", reason="取得額度失敗")
        elif b.get("stale") and step["status"] == "ok":
            step.update(status="skipped", reason="額度資料過期或無法取得")
    with _close_step(out, "AutoNext", "額度超過門檻") as step:
        if not out["auto_next"]:
            step.update(status="skipped", reason="額度資料不可用" if b.get("stale") else "額度未超過門檻")
    if args.status:
        with _close_step(out, "StatusSet", "已設定狀態") as step:
            job = _job_of_ccs(ccs, step=step)
            if job:
                with contextlib.redirect_stdout(sys.stderr):
                    out["status_set"] = {"job": job, "rc": cmd_status_set(argparse.Namespace(
                        config=args.config, cards=args.cards, job_id=job, status=args.status, apply=True))}
                rc = out["status_set"]["rc"]
                if rc not in (0, None):
                    step.update(status="error", reason="設定狀態失敗")
            else:
                out["status_set"] = {"job": None, "note": "查無本窗 job，略過"}
                if step["status"] == "ok":
                    step.update(status="skipped", reason=out["status_set"]["note"])
    else:
        _close_skip(out, "未指定 --status", "StatusSet")
