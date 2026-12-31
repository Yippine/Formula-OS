#!/usr/bin/env python3
"""h3 StopGate（Stop；最終一致性＋Session GC；唯一可 exit 2 的 Stop hook）

定義：Stop → 掃未完成 agent、ChatRecord／卷軸／響鈴／交棒等收工自檢 → 有缺口 exit 2 強制繼續（聚合單次），否則 GC 後 exit 0。
規則：
  R1 Law 5：stop_hook_active=true → 只做 GC 與背景同步（record_ring_missed、clear_ring_intent、emit_budget_hint、bg_sync）後 exit 0；擋過一次，第二次必放行
  R2 未完成 agent（H3）：掃本窗 tasks/*/agents/*.md（cc_session_id 相符，或無欄且 task 屬本窗 ACS）；∃ in_progress → stdout JSON＋GC＋exit 2
  R3 對話出口閘：H3-REPLY-CONSUME（/session-reply 沒清卷軸）、H3-HUB-FORWARD（點名他中心的句子沒逐字送到）、H3-SRCPTR（指標行寫成中心／本卡輪號但有原始來源）、ledger_readback_gate、H3-NAMED-ASK（討論端直出提到等使用者決定卻只列名稱）→ 擋一次；中心討論端直出（HubDirectOutLaw）免 H3-SRCPTR，擋回說明改直出版
  R4 完整性閘：H3-SESSION-MODE（最新 turn 缺 ai 半步）、H3-INBOX（有未消費 INBOX.marker）→ 擋一次
  R5 響鈴閘：H3-RING（開發端新 ai turn 未響鈴）、H3-RINGINTENT（說喚醒詞無紀錄）、H3-RINGDEFAULT（送件他 ACS 無紀錄）→ 擋一次並給 notify-run 指令
  R6 背景交棒閘：H3-CHAIN（phase=active 背景鏈沒掛監看，ChainOwnerLaw）、H3-RELAY-STALL（子卡停滯急件未提醒）、H3-NEXT（開發端 ctx 超 θ 未交棒）、H3-AICORE（~/.ai-core 累積未提交）→ 擋一次
  R7 GC 與記錄（不阻擋）：清本窗與過期 StateFiles（TTL=60min）、他窗 session-mode 殘留（24h 節流）；ChatRecord、record_turn_model、kick_chain_guard（120 秒節流）、kick_relay_stall（300 秒節流）；fail-silent
架構：Stop；import aicore_paths、state_paths、fos_gate、stop_gate_scans、stop_chat_record、stop_relay_stall、stop_model_watch、stop_named_ask、stop_sync、session_budget、aicore_commit、sv_pointer；背景 chain_guard.py；test=test_h3_agent_scope.py,test_h3_chat_record.py,test_h3_discuss_successor.py,test_h3_hub_forward.py,test_h3_ledger_readback.py,test_h3_relay_inbox.py,test_h3_relay_stall.py,test_h3_model_watch.py,test_h3_named_ask.py,test_h3_ring_gate.py,test_ring_intent.py,test_reply_gate.py,test_turns_dir_and_roles.py,test_item25_multi_discuss.py,test_h7_h3_notification.py,test_d561_plugin_layout.py
流程：δ = chat_record ⊕ record_turn_model ⊕ gc_session_mode_states ⊕ kick 背景 → active：bg_sync exit 0｜reply_consume_gate → in_progress 掃描 → R3–R6 → 缺口 exit 2｜emit_budget_hint ⊕ bg_sync exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import os
import shlex
import subprocess
import sys
import re
from datetime import datetime, timezone
from pathlib import Path

import aicore_paths
import state_paths


from stop_gate_scans import (  # noqa: E402  搬移後重新匯出，測試與他處以 h3.X 取用不變
    ledger_readback_gate,
    TERMINAL_STATUSES,
    STATE_TTL_SECONDS,
    gc_state_files,
    _safe_rel,
    _frontmatter,
    _fm_list,
    bound_acs_tasks,
    scan_in_progress_agents,
    scan_dirty_inboxes,
    scan_orphan_session_mode_turn,
    _plain_end,
    _rung_max,
    scan_unrung_develop_turn,
    _mode_state_path,
    _session_mode_state,
    scan_hub_forward_gap,
    user_own_prompt,
)

from stop_chat_record import (  # noqa: E402  ChatRecordLaw 段（SizeLaw 拆檔）
    CHAT_T4_RE, CHAT_POINTER_RE, CHAT_MIN_CHARS, CHAT_STATUS_RE, CHAT_MARK, CHAT_MARK_RE,
    _turn_assistant_text, _tail_reply, _turn_reply_text, _chat_target, _chat_turn_target, _chat_route, chat_record, direct_out_of,
)
_DIRECT_OUT = [False]   # HubDirectOutLaw：本窗是否中心討論端直出（main 開頭設定；擋回說明與 H3-SRCPTR 依此切換）


def record_turn_model(session_id: str, cwd_path: Path, transcript_path: str):
    """Stop 時 session-mode 開啟 → 把最後 assistant model 寫入本輪 ai entry 的 ccs/role/model。
    本輪 ai entry＝本角色目錄中作者＝本窗（entry.ccs 前綴相符，user 半步即帶、ai 繼承）且 ai 非空之最大者，已有 model 不覆寫；
    ∵ 目錄共用，直接蓋最大者會蓋到他窗。無 ccs 舊 entry 僅在同目錄無他窗 ccs 時才補（且 created ≥ enabled_at）。
    tmp+rename，失敗靜默。"""
    try:
        import os
        import session_budget
        st = _session_mode_state(session_id, cwd_path)
        if not st:
            return
        model = session_budget.last_assistant_model(transcript_path)
        if not model:
            return
        role = st.get("role") or "develop"
        lp = aicore_paths.resolve_aicore_root() / "sessions" / st["acs_session_id"] / "SESSIONLIST.json"
        sl = json.loads(lp.read_text(encoding="utf-8"))
        acs_dir = lp.parent
        rel = aicore_paths.turns_dir(acs_dir, role, st.get("topic") or None).relative_to(acs_dir).as_posix()
        okdirs = {rel} | ({"turns"} if role == "develop" else set())
        best = None
        mine = aicore_paths.entries_of(
            sl.get("turns", []), session_id,
            lambda t: isinstance(t.get("ai"), str) and bool(t.get("ai")) and Path(t["ai"]).parent.as_posix() in okdirs)
        for t in mine:
            try:
                i = int(t.get("index", 0))
            except (TypeError, ValueError):
                continue
            if best is None or i >= best[0]:
                best = (i, t)
        if best is None:
            return
        if best[1].get("model"):
            return
        if not best[1].get("ccs"):
            # 舊 entry（無作者欄）：只標「本次 mode 啟用後才產生」者，防把本視窗身分蓋到前任開發端的舊 turn
            from datetime import datetime
            try:
                if datetime.fromisoformat(str(best[1].get("created"))) < datetime.fromisoformat(str(st.get("enabled_at"))):
                    return
            except (TypeError, ValueError):
                return
        best[1].update({"ccs": best[1].get("ccs") or aicore_paths.ccs8(session_id), "role": role, "model": model})
        tmp = lp.with_name(lp.name + f".tmp{os.getpid()}")
        tmp.write_text(json.dumps(sl, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, lp)
    except Exception:
        return


MODE_TTL_SECONDS = 2 * 60 * 60          # 與 h7 SESSION_MODE_TTL_SECONDS 同值（非 persistent 滑動 TTL）
MODE_GC_INTERVAL_SECONDS = 24 * 60 * 60  # session-mode 狀態檔 GC 節流：每 24h 最多掃一次
MODE_GC_STAMP = "gc-session-mode.json"   # 節流戳記（刻意不以 session-mode- 開頭，免被 glob 掃到）


def gc_session_mode_states(session_id: str, now=None):
    """清 .claude/state/session-mode-*.json 的他窗殘留（本窗交 h7 處理，保留一次性提示）。
    非 persistent：max(enabled_at, last_heartbeat) 逾 2h → 刪；persistent：本 ccs 不在其 ACS 登記或 ACS 非 active
    （含 ACS 已不在 sessions/）→ 刪。冪等、fail-silent、24h 節流。→ 刪除檔名清單"""
    removed = []
    try:
        sd = aicore_paths.resolve_state_dir()
        now = now or datetime.now(tz=timezone.utc)
        stamp = sd / MODE_GC_STAMP
        try:
            last = datetime.fromisoformat(json.loads(stamp.read_text(encoding="utf-8")).get("last_gc", ""))
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            if (now - last).total_seconds() < MODE_GC_INTERVAL_SECONDS:
                return removed
        except Exception:
            pass
        try:
            stamp.write_text(json.dumps({"last_gc": now.isoformat(timespec="seconds")}), encoding="utf-8")
        except Exception:
            pass
        sessions = aicore_paths.resolve_aicore_root() / "sessions"
        for f in sd.glob("session-mode-*.json"):
            try:
                sid = f.name[len("session-mode-"):-len(".json")]
                if not sid or sid == session_id:
                    continue
                st = json.loads(f.read_text(encoding="utf-8"))
                dead = False
                if st.get("persistent"):
                    md = sessions / str(st.get("acs_session_id") or "") / "SESSION.md"
                    if not st.get("acs_session_id") or not md.is_file():
                        dead = True
                    else:
                        dead = not aicore_paths.mode_registration_ok(
                            md.read_text(encoding="utf-8"), st.get("role") or "develop", sid)[0]
                else:
                    ts = []
                    for k in ("enabled_at", "last_heartbeat"):
                        try:
                            d = datetime.fromisoformat(str(st.get(k) or ""))
                            ts.append(d if d.tzinfo else d.replace(tzinfo=timezone.utc))
                        except ValueError:
                            continue
                    dead = (not ts) or (now - max(ts)).total_seconds() > MODE_TTL_SECONDS
                if dead:
                    f.unlink()
                    removed.append(f.name)
            except Exception:
                continue   # fail-silent per file
    except Exception:
        pass
    return removed


def emit_budget_hint(session_id: str, cwd_path: Path):
    """develop 角色 ∧ ctx 未過期 ∧ used≥θ(normal) → stdout systemMessage（不阻擋）。"""
    try:
        import session_budget
        st = _session_mode_state(session_id, cwd_path)
        if not st or (st.get("role") or "develop") != "develop":
            return
        ctx = session_budget.read_ctx(session_id)
        if not ctx:
            return
        theta = session_budget.threshold("develop", "normal", session_id)
        used = float(ctx.get("used_percentage", 0))
        if theta is not None and used >= theta:   # 豁免 off → None 不提示
            print(json.dumps({"systemMessage": f"⟪ctx {used:g}% ≥ θ{theta:g}⟫ 建議 /session-next"}, ensure_ascii=False))
    except Exception:
        return


def budget_over(session_id: str, cwd_path: Path):
    """session-mode 角色 ∧ ctx 未過期 ∧ used≥θ(role) → {role, acs, used, theta}；否則 None（豁免 off → None）。"""
    try:
        import session_budget
        st = _session_mode_state(session_id, cwd_path)
        if not st:
            return None
        role = st.get("role") or "develop"
        ctx = session_budget.read_ctx(session_id)
        theta = session_budget.threshold(role, "normal", session_id)
        if not ctx or theta is None:
            return None
        used = float(ctx.get("used_percentage", 0))
        if used < theta:
            return None
        return {"role": role, "acs": st.get("acs_session_id"), "used": used, "theta": theta}
    except Exception:
        return None


def retire_discuss_over(session_id: str, cwd_path: Path, over: dict):
    """BudgetRetireLaw：討論端超過 ctx 門檻 → 自動把自己的 agent 名稱標 O（不阻擋；每窗一次）。"""
    try:
        flag = _mode_state_path(session_id, cwd_path).with_name(f"retired-O-{session_id}.flag")
        if flag.exists():
            return
        sv = aicore_paths.sessions_script("session_views.py")
        r = subprocess.run([sys.executable, str(sv), "mark-retired", session_id, "--role", "discuss", "--apply"],
                           capture_output=True, text=True, timeout=60)
        if r.returncode == 0:
            flag.write_text(r.stdout.strip() or "{}", encoding="utf-8")
            tail = spawn_discuss_successor(session_id, cwd_path, over, r.stdout)
            print(json.dumps({"systemMessage": f"⟪ctx {over['used']:g}% ≥ θ{over['theta']:g}⟫ 討論端已自動標 O，{tail}"},
                             ensure_ascii=False))
    except Exception:
        return


def _mark_result(stdout: str) -> str:
    try:
        return str(json.loads((stdout or "").strip().splitlines()[-1]).get("result") or "")
    except (ValueError, IndexError, AttributeError):
        return ""


def spawn_discuss_successor(session_id: str, cwd_path: Path, over: dict, mark_stdout: str, popen=None) -> str:
    """DiscussSuccessorLaw：標 O 成功 → 背景跑 discuss-successor 立即開接手討論端（已有在線現任討論端則共存不開；
    判斷在 session_views.successor_gate）。不等 spawn 完成（Stop hook 不阻塞）；
    結果記 {acs}/.notify-audit.ndjson 與 state/discuss-successor-{sid}.log。→ systemMessage 後半句"""
    if not over.get("acs") or not _mark_result(mark_stdout).startswith("已標"):
        return "請另開討論端視窗接手"
    try:
        sv = aicore_paths.sessions_script("session_views.py")
        log = _mode_state_path(session_id, cwd_path).with_name(f"discuss-successor-{session_id}.log")
        cmd = [sys.executable, str(sv), "discuss-successor", str(over["acs"]), "--ccs", session_id, "--apply"]
        with open(log, "a", encoding="utf-8") as fh:
            (popen or subprocess.Popen)(cmd, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                        start_new_session=True, cwd=str(cwd_path))
        return "已在背景開接手討論端（已有在線現任討論端則不另開）"
    except Exception:
        return "接手討論端未能自動開啟，請另開討論端視窗接手"


def _reblock_t4(output: dict):
    """ReblockT4Law：擋回訊息恆附 T4 再停規格——前一輪已列過的指標不重印（SSOT＝session-schemas.md §二十 T4「hook 擋回後只列新寫的檔」）。"""
    output["remediation"] = output.get("remediation", "") + (
        "再次停止時把補做的結果用白話直接寫在對話，不列 scroll 指標、不叫使用者看卷軸（HubDirectOutLaw）。" if _DIRECT_OUT[0] else
        "再次停止時對話只列擋回後新寫的檔；擋回前已列過的指標不重印，沒有新檔就只寫「無新檔。」，不寫誤判說明。")


def _block(output: dict):
    """擋收工共用出口：附 T4 再停規格 → stdout JSON＋stderr 說明 → exit 2（第二次 Stop 必放行，Law 5）。"""
    _reblock_t4(output)
    print(json.dumps(output, ensure_ascii=False))
    print(output["reason"] + "；" + output["remediation"], file=sys.stderr)
    sys.exit(2)


def _rang_since(audit, me: str, since, to=None) -> bool:
    try:
        lines = Path(audit).read_text(encoding="utf-8").splitlines()[-200:]
    except OSError:
        return False
    for l in lines:
        try:
            r = json.loads(l)
            if r.get("by") == me and _rang(r) and datetime.fromisoformat(r["ts"]) >= since and (not to or r.get("to") == to):
                return True
        except Exception:
            continue
    return False


def _pushed_elsewhere(session_id: str, me: str, since) -> bool:
    """RingIntent 未點名 ACS 時：立旗後本窗送件入帳且已真響鈴 → 推播已落實（對象可能是用中心白話名點的他 ACS）。"""
    try:
        p = aicore_paths.resolve_state_dir() / f"ring-pending-{session_id}.json"
        items = json.loads(p.read_text(encoding="utf-8")).get("items") or []
    except Exception:
        return False
    return any(datetime.fromisoformat(it["ts"]) >= since and it.get("audit") and _rang_since(it["audit"], me, since)
               for it in items if it.get("ts"))


QUIET_SKIPS = {"home_no_gap", "progress", "empty_inbox"}  # 省掉的門鈴不能抵銷另一次明示喚醒或送件。


def scan_ring_intent(session_id: str, cwd_path: Path):
    """RingIntentLaw：h7 立了 ring-intent 旗（使用者說廣播／喚醒／call…）→ 驗 {acs}/.notify-audit.ndjson
    有本窗於立旗後對 to 端的 notify 決策／記鈴；有 → 清旗放行；無 → dict（擋一次）。fail-silent。"""
    try:
        flag = aicore_paths.resolve_state_dir() / f"ring-intent-{session_id}.json"
        if not flag.exists():
            return None
        f = json.loads(flag.read_text(encoding="utf-8"))
        since = datetime.fromisoformat(f["ts"])
        me = aicore_paths.ccs8(session_id)
        # 點名他 ACS（targets）→ 每個都須有本窗立旗後的 notify 紀錄（任一角色）；否則驗本 ACS 對端
        want = [(a, None) for a in f.get("targets") or []] or [(f["acs"], f["to"])]
        missing = []
        for acs, to in want:
            audit = aicore_paths.resolve_aicore_root() / "sessions" / acs / ".notify-audit.ndjson"
            try:
                lines = audit.read_text(encoding="utf-8").splitlines()[-200:]
            except OSError:
                lines = []
            hit = False
            for l in lines:
                try:
                    r = json.loads(l)
                    if (to is None or r.get("to") == to) and r.get("by") == me and r.get("skip_reason") not in QUIET_SKIPS and datetime.fromisoformat(r["ts"]) >= since:
                        hit = True
                        break
                except Exception:
                    continue
            if not hit:
                missing.append(acs)
        if missing and not f.get("targets") and _pushed_elsewhere(session_id, me, since):
            missing = []   # 未點名 ACS 而本輪已對他 ACS 送件並響鈴（推播對象可能是他中心）
        if not missing:
            flag.unlink()
            return None
        return dict(f, acs=missing[0], to=f["to"] if not f.get("targets") else "develop")
    except Exception:
        return None


def clear_ring_intent(session_id: str):
    for name in (f"ring-intent-{session_id}.json", f"ring-pending-{session_id}.json"):
        try:
            (aicore_paths.resolve_state_dir() / name).unlink()
        except Exception:
            pass


def _rang(r: dict) -> bool:
    """稽核行是否代表真的通知到：record＝已按鈴；腳本自完成的 decide（spawn／resume／略過＝前一鈴有效）亦算。
    decide 待送鈴只是算出要按、模型還沒 SendMessage；失敗＝沒通知到；home_no_gap／progress＝例行鈴省掉、沒叫過 → 都不算。"""
    if r.get("event") == "record":
        return True
    res = str(r.get("result") or "")
    return r.get("event") == "decide" and r.get("skip_reason") not in QUIET_SKIPS and bool(res) and res != "待送鈴" and "失敗" not in res and not res.startswith(("未 spawn", "錯誤"))


def scan_ring_ledger(session_id: str, detail: bool = False):
    """PushDefaultLaw：本窗送件入帳 state/ring-pending-{ccs}.json（session_views send／turn-write --kind writer 寫）
    → 每筆未標 held 者，其 audit（該 ACS .notify-audit.ndjson）須有本窗入帳後的真響鈴（_rang）；
    全有 → 刪帳放行；缺 → list（擋一次）。held＝AI 判定暫緩（只投遞）不擋。不看使用者用詞。fail-silent。
    入帳項帶 to → 只認對該端的響鈴（回報響討論端、送件響開發端，不互抵）。detail → [{acs,to,audit}]。"""
    try:
        p = aicore_paths.resolve_state_dir() / f"ring-pending-{session_id}.json"
        if not p.exists():
            return None
        items = json.loads(p.read_text(encoding="utf-8")).get("items") or []
        me = aicore_paths.ccs8(session_id)
        missing = []
        for it in items:
            if it.get("held"):
                continue
            since = datetime.fromisoformat(it["ts"])
            try:
                lines = Path(it["audit"]).read_text(encoding="utf-8").splitlines()[-200:]
            except OSError:
                lines = []
            hit = False
            for l in lines:
                try:
                    r = json.loads(l)
                    if (r.get("by") == me and _rang(r) and datetime.fromisoformat(r["ts"]) >= since
                            and (not it.get("to") or r.get("to") == it["to"])):
                        hit = True
                        break
                except Exception:
                    continue
            row = {"acs": it.get("acs"), "to": it.get("to") or "develop", "audit": it.get("audit")} if detail else it.get("acs")
            if not hit and row not in missing:
                missing.append(row)
        if not missing:
            p.unlink()
            return None
        return missing
    except Exception:
        return None


def _ring_cmds(rows: list) -> str:
    """待響帳 → 逐端 notify-run 指令（回報＝討論端、送件＝開發端）。"""
    by: dict = {}
    for r in rows:
        by.setdefault(r["to"], []).append(r["acs"])
    return "；".join(f"`python3 {_sv_cmd()} notify-run {','.join(v)} --to {k} --reason 送件回報補鈴`" for k, v in by.items())


def record_ring_missed(session_id: str, cwd_path: Path):
    """FourEndRing：第二次 Stop 必放行（Law 5）時帳內仍未響 → 留稽核＋旗，下一輪 h7 提示補響；不靜默清掉。fail-silent。"""
    try:
        rows = scan_ring_ledger(session_id, detail=True) or []
        pending = scan_unrung_develop_turn(session_id, cwd_path)
        if pending:
            acs = pending["session"]
            audit = aicore_paths.resolve_aicore_root() / "sessions" / acs / ".notify-audit.ndjson"
            rows.append({"acs": acs, "to": "discuss", "audit": str(audit), "routine_index": pending["index"]})
        if not rows:
            return
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        for r in rows:
            with open(r["audit"], "a", encoding="utf-8") as f:
                f.write(json.dumps({"ts": now, "to": r["to"], "event": "missed", "by": aicore_paths.ccs8(session_id)}) + "\n")
        (aicore_paths.resolve_state_dir() / f"ring-missed-{session_id}.json").write_text(
            json.dumps({"ts": now, "items": rows}, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


CHAT_PTR_RE = CHAT_POINTER_RE

def scan_wrong_pointers(transcript_path: str, cwd_path: Path, last_msg: str = "") -> list:
    """SrcPointerGate：本輪對話的裸指標行 `{acs} | {turn}`，若該 turn 檔推得出原始來源（hub plain 的 src、子卡回報、轉寫、直答）
    → [(錯的行, 正確指標)]；∵ 使用者要看原始 ACS，沒有對應才顯示中心指標。
    一般／hub／prod、開發端／討論端同一判準（SSOT＝sv_pointer.path_pointer）。fail-silent。"""
    text = _turn_assistant_text(transcript_path) if transcript_path else ""
    if last_msg and last_msg.strip() not in text:   # transcript 未寫入的最後回答（ReplyOnlyLaw 同因）
        text += "\n\n" + last_msg
    lines = [(l, m) for l in text.splitlines() if (m := CHAT_PTR_RE.fullmatch(l))]
    if not lines:
        return []
    try:
        sv = aicore_paths.sessions_script("session_views.py")
        if str(sv.parent) not in sys.path:
            sys.path.insert(0, str(sv.parent))
        import sv_pointer
    except Exception:
        return []
    out = []
    for l, m in lines:
        # 明寫輪次是 T4 退回值，三段式仍用舊卷軸原來源。
        value = m["value"] or ""
        if m["item"] or not value.isdecimal():
            continue
        acs = m["acs"]
        d = next((q / ".ai-core" / "sessions" / acs for q in [cwd_path, *cwd_path.parents]
                  if (q / ".ai-core" / "sessions" / acs).is_dir()), None)
        if d is None:
            continue
        try:
            n, _, _ = sv_pointer.resolve_chat_value(d.parent, acs, value)
        except Exception:  # noqa: BLE001 — 指標辨識失敗時放行
            continue
        if n is None:
            continue
        files = sorted(f for f in d.glob("turns/**/%03d-*.md" % n) if not f.name.endswith(".plain.md") and not f.name.endswith("-user.md")) \
            or sorted(d.glob("turns/**/%d-*.md" % n))
        for f in files:
            try:
                p = sv_pointer.path_pointer(str(f), d)
            except Exception:
                p = None
            if p and not p.startswith(acs + " "):
                out.append((l.strip(), p))
                break
    return out


REPLY_CMD_RE = re.compile(r"<command-name>/session-reply</command-name>|^\s*/session-reply\b")
REPLY_ARGS_RE = re.compile(r"<command-args>\s*(?P<a>\d{6}-(?:\d{6}-)?[a-z0-9-]+)")
REPLY_DONE_OPS = {"consume", "consume_fast"}


_REPLY_SKIP_CONT = ("Base directory for this skill", "Stop hook feedback")


def _last_user_prompt(transcript_path: str):
    """→ (文字, epoch 秒)：本輪起點的使用者輸入原文（保留 <command-name>，供 ReplyMustConsume 判斜線指令）。
    同 user_own_prompt 跳過 skill 正文／Stop 回饋接續（否則指令行永遠比對不到）；
    本輪起點是 isMeta（門鈴、系統注入）→ 空字串（不算 /session-reply 輪）。"""
    text, ts = "", 0.0
    try:
        with open(transcript_path, encoding="utf-8") as f:
            for line in f:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                c = (o.get("message") or {}).get("content")
                if o.get("type") != "user":
                    continue
                s = c if isinstance(c, str) else " ".join(b.get("text") or "" for b in c or [] if isinstance(b, dict) and b.get("type") == "text")
                if s.strip() and not s.lstrip().startswith(_REPLY_SKIP_CONT):
                    text = "" if o.get("isMeta") else s
                    try:
                        ts = datetime.fromisoformat(str(o.get("timestamp")).replace("Z", "+00:00")).timestamp()
                    except ValueError:
                        ts = 0.0
    except OSError:
        pass
    return text, ts


def scan_reply_unconsumed(transcript_path: str, cwd_path: Path, session_id: str = ""):
    """ReplyMustConsume：本輪是 /session-reply（後面有沒有字都算）卻沒有任何 consume 寫盤紀錄
    （SCROLL-writes.ndjson 的 consume／consume_fast，含 refused／deferred）→ 回 ACS id；否則 None。"""
    text, ts = _last_user_prompt(transcript_path) if transcript_path else ("", 0.0)
    if not REPLY_CMD_RE.search(aicore_paths.unpaste(text)):
        return None
    m = REPLY_ARGS_RE.search(text)
    acs = m.group("a") if m else None
    if acs is None:
        try:
            st = json.loads((state_paths.worktree_state(cwd_path) / ("session-mode-%s.json" % session_id)).read_text(encoding="utf-8"))
            acs = st.get("acs_session_id")
        except (OSError, ValueError):
            return None
    d = next((q / ".ai-core" / "sessions" / acs for q in [cwd_path, *cwd_path.parents] if (q / ".ai-core" / "sessions" / acs).is_dir()), None)
    if d is None:
        return None
    try:
        led = d
        if (d / "SCROLL.frozen.json").is_file():   # 帳本已交接中心 → 送出紀錄記在中心副本（scroll_home）
            scripts = str(aicore_paths.sessions_script("scroll_home.py").parent)
            if scripts not in sys.path:
                sys.path.insert(0, scripts)
            import scroll_home
            led = scroll_home.home(d)
        tail = (led / "SCROLL-writes.ndjson").read_text(encoding="utf-8").splitlines()[-400:]
    except (OSError, ImportError, AttributeError):
        tail = []
    for l in tail:
        try:
            o = json.loads(l)
            t = datetime.fromisoformat(o["ts"]).timestamp()
        except (ValueError, KeyError, TypeError):
            continue
        if t >= ts - 5 and (o.get("op") in REPLY_DONE_OPS or (o.get("event") == "moment" and o.get("op") == "reply")):
            return None
    return acs


def reply_consume_gate(data: dict, cwd_path: Path):
    """ReplyMustConsume：本輪 /session-reply 卻沒清卷軸 → 擋一次要求補跑（exit 2；第二次 Stop 必放行，Law 5）。"""
    try:
        acs = scan_reply_unconsumed(data.get("transcript_path") or "", cwd_path, data.get("session_id") or "")
    except Exception:
        acs = None
    if not acs:
        return
    output = {
        "type": "hook_feedback",
        "hook": "H3-REPLY-CONSUME",
        "reason": "H3 送出必清閘：本輪是 /session-reply，但 %s 卷軸沒有任何清卷軸（scroll consume）紀錄" % acs,
        "remediation": ("照 session-reply FastClear 跑 `session_views.py scroll consume %s --role {role} --brief --fast`"
                        "（後面夾帶的話＝附言，當 --chat-file 一起送，不是不送的理由；未改單位照 UnchangedKeep 留卷軸），"
                        "再回答其餘問題。" % acs),
    }
    _block(output)


def hub_forward_gate(data: dict, cwd_path: Path):
    """NamedHubForwardLaw：中心討論端本輪原話點名他中心的句子沒逐字送到該中心 → 擋一次（exit 2；第二次 Stop 必放行，Law 5）。"""
    try:
        text, ts = user_own_prompt(data.get("transcript_path") or "")   # 只看使用者本人原話（否則誤擋）
        gap = scan_hub_forward_gap(data.get("session_id") or "", cwd_path, text, ts)
    except Exception:
        gap = None
    if not gap:
        return
    lines = "；".join("%s 中心（%s）：「%s」" % (h, gap["acs"].get(h, "?"), "」「".join(ss)) for h, ss in gap["missing"].items())
    output = {
        "type": "hook_feedback",
        "hook": "H3-HUB-FORWARD",
        "reason": "H3 點名中心轉送閘：使用者這輪點名了其他中心，這些句子還沒逐字送到該中心 → " + lines,
        "remediation": ("對每個中心跑 `session_views.py send {該中心 ACS} --from-file {草稿} --apply`，草稿逐字貼上列原句"
                        "（不可改寫成「建議某中心……」、不可只寫在本中心回覆裡）；點名本中心的部分照常在本中心執行。"),
    }
    _block(output)


def src_pointer_gate(data: dict, cwd_path: Path):
    """SrcPointerGate：指標行寫成中心／本卡輪號但該檔有原始來源 → 擋回並給正確指標（exit 2；第二次 Stop 必放行，Law 5）。
    同為對話出口檢查的 HubForward 併在此呼叫點先跑。"""
    hub_forward_gate(data, cwd_path)
    ledger_readback_gate(data, _reblock_t4)   # i18 F13
    if _DIRECT_OUT[0]:
        return   # HubDirectOutLaw：直出不以指標為準，不擋指標寫法
    try:
        wrong = scan_wrong_pointers(data.get("transcript_path") or "", cwd_path, data.get("last_assistant_message") or "")
    except Exception:
        wrong = []
    if not wrong:
        return
    fix = "；".join("`%s` → `%s`" % (a, b.replace("\n", "`、`")) for a, b in wrong)
    output = {
        "type": "hook_feedback",
        "hook": "H3-SRCPTR",
        "reason": "H3 原始指標閘：對話指標行用了中心／本卡輪號，但內容有原始來源 ACS：" + fix,
        "remediation": ("重寫 T4，把上列指標換成箭頭右邊的原始來源指標（多筆逐行列）；"
                        "develop-close／plain-write／send 回傳的 pointer／pointers 已是正確值，照抄即可。"),
    }
    _block(output)


def handoff_gates(session_id: str, cwd_path: Path):
    """收工前最後兩閘：ctx 超門檻交棒（H3-NEXT）→ ~/.ai-core 累積未提交（H3-AICORE）；擋則 exit 2。"""
    # BudgetRetireLaw：超過 ctx 門檻 → 開發端擋收工要求 /session-next（標 N＋自 spawn 判斷），討論端自動標 O。
    # 只印建議提示不夠：背景開發端會略過。第二次 Stop 必放行（Law 5）。
    over = budget_over(session_id, cwd_path)
    if over and over["role"] == "discuss":
        retire_discuss_over(session_id, cwd_path, over)
    elif over and over["acs"] and over["role"] == "develop":   # solo 端不走交棒閘（無接力對端）
        output = {
            "type": "hook_feedback",
            "hook": "H3-NEXT",
            "reason": (f"H3 交棒閘：開發端 ctx {over['used']:g}% ≥ θ{over['theta']:g}，"
                       f"{over['acs']} 尚未交棒（session-mode 仍為 develop）"),
            "remediation": (f"執行 /session-next {over['acs']}（收尾 T1→commit→標 N→有未消費交辦則自 spawn 新開發端）；"
                            "確屬不需交棒可直接再次停止（第二次 Stop 必放行，Law 5）。"),
        }
        _block(output)
    try:   # AicoreCompanionLaw：開發端收工前 ~/.ai-core 累積未提交 → 擋一次要求分批提交
        import aicore_commit
        output = aicore_commit.stop_gate(_session_mode_state(session_id, cwd_path))
    except Exception:
        output = None
    if output:
        _block(output)


def _chain_guard_script():
    try:
        return aicore_paths.sessions_script("chain_guard.py")
    except Exception:
        return None


def kick_chain_guard():
    """ChainOwnerLaw：每次 Stop 背景跑 chain_guard check --apply（腳本內 120 秒節流；不等結果、fail-silent）。"""
    try:
        s = _chain_guard_script()
        if s and s.is_file():
            subprocess.Popen([sys.executable, str(s), "check", "--apply", "--throttle", "120"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except Exception:
        pass


def chain_monitor_gate(data: dict, session_id: str):
    """H3-CHAIN（ChainOwnerLaw）：本窗擁有仍在做事的背景鏈（chain_guard.phase=active）卻沒掛監看（transcript 無 Monitor／背景 Bash
    盯該鏈 log，也無 30 分內 attach 紀錄）→ 擋一次要求掛監看（exit 2；第二次 Stop 必放行，Law 5）。
    UntilLaw：鏈 log 末筆是收尾事件（FIX_RUN_END 等）、或靜默逾 stale 且只剩 sleep、或已結束 → 不要求，也不准重掛。"""
    if not session_id:
        return
    try:
        s = _chain_guard_script()
        if not (s and s.is_file()):
            return
        import importlib.util
        spec = importlib.util.spec_from_file_location("chain_guard", str(s))
        cg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cg)
        bad = cg.unwatched(session_id, data.get("transcript_path") or None)
    except Exception:
        return
    if not bad:
        return
    lines = "；".join("「%s」pid %s log %s" % (r.get("label"), ",".join(map(str, r.get("pids") or [])), r.get("log")) for r in bad)
    _block({
        "type": "hook_feedback",
        "hook": "H3-CHAIN",
        "reason": f"H3 背景鏈看守閘：本窗擁有 {len(bad)} 條仍在做事的背景鏈卻沒掛監看（{lines}）——使用者兩次警告：沒人看的背景程式禁開",
        "remediation": ("用 Monitor 掛 " + "、".join(f"`python3 {s} follow --id {r['id']}`" for r in bad) +
                        "（印每筆事件；鏈跑完／閒置／結束即自行結束，結束後不要重掛——鏈再有新事件 chain_guard 會喚起本卡開發端）；"
                        "本窗要收工交棒則先 /session-next（新開發端進場自動接手）。"
                        "鏈已不需要看守（例如即將自行結束）可直接再次停止（第二次 Stop 必放行，Law 5）。"),
    })


def _sv_cmd() -> str:
    """修正提示用的 session_views.py 絕對路徑（外部 repo 沒有 .claude/skills/…，相對路徑的提示指令跑不動）。"""
    try:
        return shlex.quote(str(aicore_paths.sessions_script("session_views.py")))
    except Exception:
        return "session_views.py"


from stop_model_watch import model_watch_gate  # noqa: E402  ModelWatchLaw
from stop_named_ask import named_ask_gate  # noqa: E402  NamedAskLaw
from stop_relay_stall import kick_relay_stall, relay_stall_gate, _claim_watch_mod  # noqa: E402,F401  RelayStallWatch
from stop_sync import tail_sync, scroll_sync, bg_sync, _scroll_trace  # noqa: E402,F401  BgSyncLaw

def main():
    try:
        raw = sys.stdin.read()
        data = json.loads(raw)
    except Exception:
        sys.exit(0)

    session_id = ""
    cwd = ""
    stop_hook_active = False

    try:
        session_id = data.get("session_id", "")
        cwd = data.get("cwd", "")
        stop_hook_active = data.get("stop_hook_active", False)
    except Exception:
        pass

    cwd_path = Path(cwd) if cwd else Path.cwd()

    _DIRECT_OUT[0] = direct_out_of(session_id, cwd_path)
    chat_record(session_id, cwd_path, data.get("transcript_path") or "", data.get("last_assistant_message") or "")   # ChatRecordLaw：先入檔，孤兒閘／卷軸同步才看得到
    record_turn_model(session_id, cwd_path, data.get("transcript_path") or "")
    gc_session_mode_states(session_id)   # 他窗 session-mode 殘留 GC（24h 節流、fail-silent）
    kick_chain_guard()   # ChainOwnerLaw：任何窗收工都順手看守無主背景鏈（120 秒節流）
    kick_relay_stall()   # RelayStallWatch：任何窗收工都順手掃子卡接續停滯（300 秒節流）

    # Law 5：stop_hook_active=true → 必須放行（exit 0），防無限循環
    if stop_hook_active:
        record_ring_missed(session_id, cwd_path)
        clear_ring_intent(session_id)   # Law 5：擋過一次即放行，旗不留到下輪
        gc_state_files(session_id, cwd_path)
        emit_budget_hint(session_id, cwd_path)
        bg_sync(session_id, cwd_path, data.get("transcript_path") or "")
        sys.exit(0)

    # ReplyMustConsume 最先判：排在孤兒／子代理／指標閘之後，唯一一次擋會被它們吃掉（第二次必放行）
    reply_consume_gate(data, cwd_path)
    model_watch_gate(data, session_id, _session_mode_state(session_id, cwd_path), _block)   # H3-MODEL：模型降級 → 擋一次

    # 掃描 in_progress agents
    try:
        in_progress_agents = scan_in_progress_agents(cwd_path, session_id)
    except Exception:
        # fail-silent：掃描失敗不阻斷停止
        gc_state_files(session_id, cwd_path)
        sys.exit(0)

    # GC 無論結果如何都執行
    gc_state_files(session_id, cwd_path)

    if not in_progress_agents:
        # 孤兒 turn Gate：session-mode 啟用中，最新 turn 缺 ai 半步 → 不得靜默放過
        try:
            orphan = scan_orphan_session_mode_turn(session_id, cwd_path)
        except Exception:
            orphan = None
        if orphan:
            output = {
                "type": "hook_feedback",
                "hook": "H3-SESSION-MODE",
                "reason": (
                    f"H3 釋出點自檢：session 模式中本輪 ai turn 未寫入，"
                    f"孤兒 turn {orphan['session']}/{orphan['user_path']}（index={orphan['index']}）"
                ),
                "remediation": (
                    f"conscience 行動軸裁決：以 `session_views.py turn-write {orphan['session']} --role {{develop|discuss}} "
                    f"--kind ai --from-file {{草稿}} --apply` 補 ai 半步（自動配對同號＋登記 SESSIONLIST，禁手寫檔名／手改清單），"
                    "或判定可延後則直接再次停止（第二次 Stop 必放行，Law 5）。"
                ),
            }
            _block(output)
        src_pointer_gate(data, cwd_path)   # SrcPointerGate
        # 開發端新 ai turn 未響鈴 → 擋收工（第二次 Stop 必放行，Law 5）
        try:
            unrung = scan_unrung_develop_turn(session_id, cwd_path)
        except Exception:
            unrung = None
        if unrung:
            acs = unrung["session"]
            more = scan_ring_ledger(session_id, detail=True)   # 第二次 Stop 必放行：同輪其他待響（callback／送件）要在這次一起要求，否則永遠輪不到
            output = {
                "type": "hook_feedback",
                "hook": "H3-RING",
                "reason": (
                    f"H3 收工響鈴閘：開發端 turn {unrung['index']:03d} 已寫入 {acs}，但討論端未收到門鈴"
                    f"（最後記鈴涵蓋至 {unrung['rung']:03d}、plain 至 {unrung['plain_end']:03d}）"
                ),
                "remediation": (
                    f"執行 `python3 {_sv_cmd()} notify-run {acs} --to discuss --routine` "
                    "→ result=待送鈴 則 SendMessage(send_to, message)（h20 自動登記；未登記才補跑 record_cmd）；"
                    "spawn 類由腳本完成。確屬不需通知（如純中途草稿）可直接再次停止（第二次 Stop 必放行，Law 5）。"
                    + (f"本窗另有送件／回報未響：{_ring_cmds(more)}，同樣照 result 處理。" if more else "")
                ),
            }
            _block(output)
        ri = scan_ring_intent(session_id, cwd_path)
        if ri:
            output = {
                "type": "hook_feedback",
                "hook": "H3-RINGINTENT",
                "reason": f"H3 喚醒意圖閘：使用者本輪說了「{ri.get('word')}」，但 {ri['acs']} 未見本窗對 {ri['to']} 端的響鈴紀錄",
                "remediation": (f"內容先 /session-send（若尚未送），再執行 `python3 {_sv_cmd()} "
                                f"notify-run {ri['acs']} --to {ri['to']} --reason 明示喚醒` → result=待送鈴 則 SendMessage(send_to, message)；"
                                "確屬誤判（用詞非要喚醒對端）可直接再次停止（第二次 Stop 必放行，Law 5）。"),
            }
            _block(output)
        pend = scan_ring_ledger(session_id, detail=True)
        if pend:
            output = {
                "type": "hook_feedback",
                "hook": "H3-RINGDEFAULT",
                "reason": f"H3 預設推播閘：本窗本輪送件到 {'、'.join(dict.fromkeys(r['acs'] for r in pend))} 但未見本窗響鈴紀錄（預設推播）",
                "remediation": (f"執行 {_ring_cmds(pend)} → 陣列中 result=待送鈴 者逐筆 SendMessage(send_to, message)；"
                                "AI 判定應暫緩（內容不完整／使用者說先別動）→ 回覆列「已投遞：」並提示原因，"
                                "直接再次停止（第二次 Stop 必放行，Law 5）。"),
            }
            _block(output)
        # C₅ 第一檢查點：釋出前檢綁定 session INBOX.marker（halt 候選，非強制阻斷）
        try:
            dirty_inboxes = scan_dirty_inboxes(session_id, cwd_path)
        except Exception:
            dirty_inboxes = []
        if dirty_inboxes:
            output = {
                "type": "hook_feedback",
                "hook": "H3-INBOX",
                "reason": (
                    f"H3 釋出點自檢：{len(dirty_inboxes)} 個綁定 AIC session 有未消費輸入"
                ),
                "dirty_inboxes": dirty_inboxes,
                "remediation": (
                    "conscience 行動軸裁決：執行 /session-check 消費，"
                    "或判定可延後則直接再次停止（第二次 Stop 必放行，Law 5）。"
                ),
            }
            _block(output)
        chain_monitor_gate(data, session_id)   # H3-CHAIN：本窗擁有活背景鏈卻沒掛監看 → 擋一次
        relay_stall_gate(session_id, _block)   # H3-RELAY-STALL：中心窗有未提醒的子卡接續停滯急件 → 擋一次
        named_ask_gate(data, _session_mode_state(session_id, cwd_path), _block)   # H3-NAMED-ASK：待決事項只列名稱 → 擋一次
        handoff_gates(session_id, cwd_path)   # H3-NEXT 交棒閘＋H3-AICORE（擋則 exit 2）
        # 所有 agent 均已完成且 inbox 乾淨，放行（附 ctx 預算提示，不阻擋）
        emit_budget_hint(session_id, cwd_path)
        bg_sync(session_id, cwd_path, data.get("transcript_path") or "")
        sys.exit(0)

    # 存在 in_progress → 強制繼續（exit 2）
    output = {
        "type": "hook_feedback",
        "hook": "H3",
        "reason": (
            f"H3 Stop Gate：偵測到 {len(in_progress_agents)} 個 agent(s) 狀態未完成"
        ),
        "in_progress_agents": in_progress_agents,
        "remediation": (
            "請為每個未完成 agent 執行 agent-update 標記 completed 或 failed。"
            "範例：/agent-update {agent} -t {task} --status completed"
        ),
        "note": (
            "H3 v1（單次聚合修復）：此次繼續後，若仍有未完成 agent，"
            "下次 Stop 將放行（stop_hook_active=true）。"
            "B1 邊界：批量修復不完整時請手動確認剩餘 agent 狀態。"
        ),
    }
    _block(output)  # 強制繼續工作


if __name__ == "__main__":
    main()
