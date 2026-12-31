#!/usr/bin/env python3
"""h13 StartupCheck（SessionStart：全 matcher；SSOT＝r04）

定義：SessionStart 依序跑六項體檢／自癒（多為背景），有事才印一行提示。
規則：
  R1 fail-silent：exit 0 always；背景分離
  R2 節流 24h（per-check）；不節流：項 3；關閉整支＝export AICORE_DISABLE_STARTUP_CHECK=1
  R3 項 1 排程 lazy-trigger＋標髒兜底：graph.db 逾 24h 未重建 → 背景 graph-rebuild --incremental
  R4 項 2 能力可發現性：cwd 為活躍 git repo（近 7 天有 commit）但無 code 索引 → 單行提示；項 3 中心端 `.ai-core` symlink 自癒＋git hook 補裝（aicore_symlink_guard.py）
  R5 項 4 Cursor 擴充 readable-autoformat 未裝或路徑過期 → 補裝；readable-autoformat.json enabled=false 者不動
  R6 項 5 背景 schedule.py reconcile --apply（30 分鐘節流；缺 core-schedule 包略過；關閉 AICORE_DISABLE_RECONCILE=1）；項 5b BranchReapLaw：背景 branch_reap.py --apply（每 repo 30 分鐘）＋ --all（6 小時），上輪 archive 清單提示一次（關閉 AICORE_DISABLE_BRANCH_REAP=1）
  R6b 項 5c ModelUsageAlert：model_fit_ledger.alert_line（近 7 天單一模型 token 佔比 >40% 且比前 7 天多 ≥15 點）→ 一行提示，24h 節流
  R7 項 6 LampRouteLaw：背景 lamp_watch.py（1 小時節流）——ScopeLaw／LedgerLaw 燈有新內容才送負責的卡；開窗不印燈號，只有送不出去時印一行
架構：SessionStart；讀寫 ~/.ai-core/.h13-throttle.json、index_path 下 graph.db／graph-dirty.list、~/.cache/codebase-memory-mcp/；import aicore_paths、persona_paths、fos_gate；呼叫 graph-rebuild、schedule.py、branch_reap.py、lamp_watch、aicore_symlink_guard.py；test=test_i68_xpkg_config.py；間接
流程：δ = 讀 state → ∀ check∈{1,2,3,4,5,5b,6}: 節流 → 觸發 → 回寫 → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import fcntl
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aicore_paths
import persona_paths

THROTTLE_SEC = 24 * 3600
CODE_INDEX_CACHE = Path.home() / ".cache" / "codebase-memory-mcp"


def _load_state(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(p: Path, state: dict):
    try:
        p.write_text(json.dumps(state), encoding="utf-8")
    except OSError:
        pass


def check_graph_rebuild(ai_core: Path, state: dict, now: float, msgs: list):
    if now - state.get("last_rebuild_trigger", 0) < THROTTLE_SEC:
        return
    db = persona_paths.index_path(ai_core, "graph.db")
    stale = (not db.exists()) or (now - db.stat().st_mtime > THROTTLE_SEC)
    dirty = persona_paths.index_path(ai_core, "graph-dirty.list")
    dirty_n = 0
    if dirty.exists():
        try:
            dirty_n = sum(1 for l in dirty.read_text(encoding="utf-8").splitlines() if l.strip())
        except OSError:
            pass
    if not stale and dirty_n == 0:
        return
    # XpkgLocateLaw：graph-rebuild 與本 hook 同屬 core-foundation；fallback 不可寫死 {repo}/.claude/skills（外部 repo 恆無）
    script = aicore_paths.require_skill_path("graph-rebuild", "scripts/rebuild.py")
    if script is None:
        return
    state["last_rebuild_trigger"] = now
    subprocess.Popen(
        # 顯式帶 --root；外掛快取佈局下 rebuild 預設 parents[4] 落在快取目錄（無 .ai-core）→ 靜默失敗
        [sys.executable, str(script), "--root", str(ai_core.parent), "--incremental"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    msgs.append(f"⟪h13⟫ graph.db 兜底重建已背景觸發（stale={stale}, dirty={dirty_n}）")


def check_code_index(cwd: Path, state: dict, now: float, msgs: list):
    key = f"code_index_hint::{cwd}"
    if now - state.get(key, 0) < THROTTLE_SEC:
        return
    if not (cwd / ".git").exists():
        return
    try:
        out = subprocess.run(
            ["git", "-C", str(cwd), "log", "-1", "--format=%ct"],
            capture_output=True, text=True, timeout=10,
        )
        last_commit = int(out.stdout.strip() or 0)
    except Exception:
        return
    if now - last_commit > 7 * 86400:
        return  # 非活躍開發 repo，不提示
    if CODE_INDEX_CACHE.is_dir():
        name = cwd.name
        for entry in CODE_INDEX_CACHE.iterdir():
            if entry.name == name or name in entry.name:
                return  # 已有索引
    state[key] = now
    msgs.append(
        f"⟪h13⟫ 此 repo（{cwd.name}）為活躍開發專案但尚未建立 code 圖索引，"
        f"可用 code-graph-query reindex 啟用（本提示 24h 內不重複；關閉：AICORE_DISABLE_STARTUP_CHECK=1）"
    )


def check_capability_gaps(ai_core: Path, msgs: list):
    """capability-gaps due/unlabeled 提示（gap_ledger 彙總邏輯直接 import，非 subprocess）。"""
    import gap_ledger
    gap_rows = gap_ledger._read_jsonl(gap_ledger._gap_path())
    due = gap_ledger._due_keys(gap_rows, 3)
    if due:
        top = due[:3]
        parts = "、".join(f"{d['key']}×{d['count']}" for d in top)
        msgs.append(f"⟪capability-gap⟫ 達門檻：{parts} → 可 /task-run -r sentinel 檢視")
        return
    unlabeled = gap_ledger.get_unlabeled(limit=999)
    if len(unlabeled) >= 5:
        msgs.append(f"⟪capability-gap⟫ 有 {len(unlabeled)} 個重工輪次尚未歸類 → 可 /task-run -r sentinel")


def check_model_usage(state: dict, now: float, msgs: list):
    """ModelUsageAlert：子代理單一模型 token 佔比突增 → 一行提示；24h 節流。"""
    if now - state.get("last_model_usage", 0) < THROTTLE_SEC:
        return
    state["last_model_usage"] = now
    script = aicore_paths.skill_path("ai-core-contract", "scripts/model_fit_ledger.py")
    if script is None:
        return
    import importlib.util
    spec = importlib.util.spec_from_file_location("model_fit_ledger", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    line = mod.alert_line()
    if line:
        msgs.append(line)


RECONCILE_THROTTLE_SEC = 1800


def check_reconcile(state: dict, now: float, cwd: Path):
    """ReconcileLaw：SessionStart 是對帳器的叫醒來源之一；背景分離、立即返回、失敗不擋 session。"""
    if os.environ.get("AICORE_DISABLE_RECONCILE") == "1" or now - state.get("last_reconcile_trigger", 0) < RECONCILE_THROTTLE_SEC:
        return
    script = aicore_paths.skill_path("schedule-contract", "scripts/schedule.py")
    if script is None:
        return
    state["last_reconcile_trigger"] = now
    subprocess.Popen([sys.executable, str(script), "reconcile", "--apply", "--source", "session", "--quiet"], cwd=str(cwd),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


REAP_THROTTLE_SEC = 1800
REAP_ALL_THROTTLE_SEC = 6 * 3600   # 沒人開窗的 repo 也回收


def check_branch_reap(state: dict, now: float, cwd: Path, ai_core: Path, msgs: list):
    """BranchReapLaw：任何窗開啟＝施工分支收尾的接手點（換窗／舊窗被退出／隔天皆涵蓋）。
    ①本 repo 背景 branch_reap --apply（30 分鐘節流）②全 repo 掃描 --all（6 小時節流，涵蓋沒人開窗的 repo）
    ③各 repo 上一輪打 archive 標籤（非「已被新版取代」）者在此提示一次後清空。"""
    if os.environ.get("AICORE_DISABLE_BRANCH_REAP") == "1":
        return
    for rp in sorted((ai_core / ".branch-reap").glob("*.json")):
        try:
            rep = json.loads(rp.read_text(encoding="utf-8"))
            pend, wait = rep.get("pending_archived") or [], rep.get("pending_ungated") or []
            if pend:
                msgs.append(f"⟪branch-reap⟫ {rp.stem}：{len(pend)} 支施工分支已打 tag 封存後回收："
                            + "、".join(x.get("tag", "") for x in pend[:6])
                            + "（要撿回：git cherry-pick {tag}；明細 " + str(rp) + "）")
            if wait:
                msgs.append(f"⟪branch-reap⟫ {rp.stem}：{len(wait)} 支施工分支沒過合併關卡（沒測試、沒審查或被退件），沒有自動併入，分支留著："
                            + "、".join("%s（擁有卡 %s）" % (x.get("branch"), x.get("owner") or "未知") for x in wait[:6])
                            + "（原因見 " + str(rp) + "）")
            if pend or wait:
                rep["pending_archived"] = rep["pending_ungated"] = []
                rp.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        except (OSError, ValueError):
            pass
    reaper = str(Path(__file__).resolve().parent / "branch_reap.py")
    top = subprocess.run(["git", "-C", str(cwd), "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
    jobs = []
    if top and now - state.get("last_branch_reap:" + top, 0) >= REAP_THROTTLE_SEC:
        state["last_branch_reap:" + top] = now
        jobs.append(([sys.executable, reaper, "--repo", top, "--apply", "--quiet"], top))
    if now - state.get("last_branch_reap:__all__", 0) >= REAP_ALL_THROTTLE_SEC:
        state["last_branch_reap:__all__"] = now
        jobs.append(([sys.executable, reaper, "--all", "--apply", "--quiet"], str(Path.home())))
    for cmd, wd in jobs:
        subprocess.Popen(cmd, cwd=wd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)


SILENCE_ESCAPE_HOURS = 24  # I1-I12 契約：silence>24h 才在 SessionStart 現場補跑 pulse


def _scroll_build():
    """text-to-readable 擴充打包腳本（tool-dev 包）：走 aicore_paths.skill_path 三佈局；找不到 → None（非必要功能，不報錯）。"""
    return aicore_paths.skill_path("text-to-readable", "vscode-ext/build_vsix.py")


def check_xpkg_missing(msgs: list, now=None):
    """XpkgLocateLaw 報錯面：近 24 小時 hook 找不到跨包檔（xpkg-missing.log）→ 一行浮現，不再靜默。"""
    p = aicore_paths.resolve_state_dir() / aicore_paths.XPKG_LOG
    if not p.is_file():
        return
    now = now or time.time()
    wants = {}
    for line in p.read_text(encoding="utf-8").splitlines()[-200:]:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if now - int(r.get("ts", 0)) < 86400:
            wants[r.get("want")] = r.get("layout")
    if wants:
        msgs.append("⟪xpkg-missing⟫ 近 24 小時 hook 找不到跨包檔：%s → 缺包或版本過舊，請 /formula-os-deploy（紀錄 %s）"
                    % ("、".join(f"{w}（{l}）" for w, l in sorted(wants.items())), p))


def check_readable_ext():
    build = _scroll_build()
    cfg = _load_state(persona_paths.config_path(Path.home() / ".ai-core", "readable-autoformat.json"))
    if build is None or not build.exists() or cfg.get("enabled") is False:
        return
    if subprocess.run([sys.executable, str(build), "--check"], capture_output=True, timeout=10).returncode:
        subprocess.run([sys.executable, str(build), "--install"], capture_output=True, timeout=60)


def check_watch_due(msgs: list):
    """WatchLaw：watchlist 到期觀察 → 一行浮現（量用量後依 action 封存候選或自動封存）。"""
    import watch_due
    d = watch_due.due()
    if d:
        msgs.append("⟪watch-due⟫ 零用量觀察到期：%s → 依各筆 usage 量用量，仍為 0 依 action 處理（candidate 需使用者 Y）"
                    % "、".join("%s(%s)" % (w["id"], w.get("action")) for w in d))


def _last_heartbeat_ts(state_dir: Path):
    """讀 heartbeat.log 最後一筆 heartbeat_fire/pulse 的 ts；查無 → None。"""
    import time as _time
    from datetime import datetime
    p = state_dir / "heartbeat.log"
    best = None
    try:
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if obj.get("event") not in ("heartbeat_fire", "pulse"):
                continue
            raw = obj.get("ts")
            if not raw:
                continue
            try:
                ts = datetime.fromisoformat(raw)
            except Exception:
                continue
            if best is None or ts > best:
                best = ts
    except Exception:
        return None
    return best


def check_pulse(ai_core: Path, msgs: list):
    """I1-I12 orchestrator def：VITALS.json 現場讀取＋escape-beat 補跑（不受 24h 節流）。

    - silence>24h（或無心跳紀錄）→ 現場跑一次 `pulse.py --source escape`（timeout 20s，fail-silent）
    - 否則只讀既有 VITALS.json（不重算，避免每次 SessionStart 都寫檔）
    - 依 pain.level / state 印訊息；state=dead → 系統級 persona 第一人稱求救 + 修復指令清單
    """
    import time as _time
    from datetime import datetime

    state_dir = aicore_paths.resolve_state_dir()
    vitals_path = persona_paths.self_path(ai_core, "VITALS.json")
    hooks_dir = Path(__file__).resolve().parent
    pulse_script = hooks_dir / "pulse.py"

    need_escape = True
    last_ts = _last_heartbeat_ts(state_dir)
    if last_ts is not None:
        now = datetime.now().astimezone()
        if last_ts.tzinfo is None:
            last_ts = last_ts.replace(tzinfo=now.tzinfo)
        silence_h = (now - last_ts).total_seconds() / 3600.0
        need_escape = silence_h > SILENCE_ESCAPE_HOURS

    vitals = None
    if need_escape and pulse_script.exists():
        try:
            subprocess.run(
                [sys.executable, str(pulse_script), "--source", "escape", "--quiet"],
                capture_output=True, timeout=20,
            )
        except Exception:
            pass
    vitals = _load_state(vitals_path)
    if not vitals:
        return

    pain = vitals.get("pain") or {}
    level = pain.get("level", 0)
    state = vitals.get("state")
    silence_h = vitals.get("silence_h")

    if state == "dead":
        stopped_days = vitals.get("stopped_days")
        n_days = stopped_days if stopped_days is not None else (
            int(silence_h / 24) if isinstance(silence_h, (int, float)) else "？"
        )
        debts = []
        if (vitals.get("consolidate_debt") or 0) >= 1:
            debts.append("consolidate 積壓")
        if (vitals.get("reflection_debt") or 0) >= 1:
            debts.append("反思積壓")
        debt_str = "、".join(debts) if debts else "生命訊號"
        msgs.append(
            "⟪system-persona-dead⟫ 我停跳了 {n} 天了，這段時間沒人叫醒我巡檢，{d}都堆著沒消化。\n"
            "我壞了——要先修好排程才能正常運作，不是我不想動，是沒人搖我。\n"
            "修復步驟：\n"
            "  1. python3 " + str(Path(__file__).resolve().parent / "pulse.py") + " --source manual  （手動補一次心跳）\n"
            "  2. systemctl --user list-timers  （檢查本機 timer 是否還在）\n"
            "  3. 重新註冊 Windows 排程器：.claude/scripts/ai-core-heartbeat.ps1".format(
                n=n_days, d=debt_str
            )
        )
    elif level == 2:
        reasons = "、".join(pain.get("reasons") or [])
        msgs.append(f"⟪vitals-pain⟫ 生命訊號告急：{reasons}（silence_h={silence_h}）")
        # pain_signal 帳本由 pulse.py 於狀態變化時寫一筆（同狀態合併），開場不重寫
    elif level == 1:
        debt_parts = []
        for k in ("consolidate_debt", "reflection_debt", "gap_debt", "task_backlog"):
            v = vitals.get(k)
            if v:
                debt_parts.append(f"{k}={v}")
        msgs.append(
            f"⟪vitals⟫ silence_h={silence_h}，{' '.join(debt_parts) if debt_parts else '輕度負債'}"
        )


def check_ledger_stale(msgs: list):
    """turn-ledger / access-log 逾 72h 未更新提示（h17/h9 可能失效）。不存在不算異常。"""
    import aicore_paths
    state_dir = aicore_paths.resolve_state_dir()
    now = time.time()
    for name, label in (("turn-ledger.jsonl", "turn-ledger（h17 可能失效）"),
                         ("access-log.jsonl", "access-log")):
        p = state_dir / name
        if not p.exists():
            continue
        age_h = (now - p.stat().st_mtime) / 3600
        if age_h > 72:
            msgs.append(f"⟪ledger-stale⟫ {name} 已 {int(age_h)} 小時未更新（{label}）")


def kick_lamp_watch(ai_core: Path, msgs: list):
    """LampRouteLaw：背景跑 lamp_watch（腳本內 1 小時節流）——ScopeLaw／LedgerLaw 燈有新內容才送負責的卡，不再印給每個窗。
    上次有送不出去的（沒有負責的卡、投遞失敗）才印一行，免得燈亮著沒人知道。"""
    script = aicore_paths.skill_path("self-management-contract", "scripts/lamp_watch.py")
    if script is None or not Path(script).exists():
        return
    subprocess.Popen([sys.executable, str(script), "--aicore", str(ai_core), "--apply", "--throttle", "3600"], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        last = json.loads((ai_core / "self/lamp-watch.ndjson").read_text(encoding="utf-8").splitlines()[-1])
    except (OSError, ValueError, IndexError):
        return
    if last.get("failed"):
        msgs.append("⟪lamp-watch⟫ 紅黃燈送不出去：%s → lamp_watch.py failed 看原因" % "、".join(
            (x.get("to") or "無負責卡") + (" %d 項" % x["n"] if x.get("n") else "") for x in last["failed"]))


def kick_chain_guard():
    """ChainOwnerLaw：任何窗開啟即背景跑一次 chain_guard check --apply（腳本內 120 秒節流）——
    擁有者窗已消失的活背景鏈 → 移交／喚起該卡開發端＋告警；不等 pulse 每小時兜底。"""
    script = aicore_paths.sessions_script("chain_guard.py")
    if script.is_file():
        subprocess.Popen([sys.executable, str(script), "check", "--apply", "--throttle", "120"], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def kick_relay_stall():
    """RelayStallWatch：任何窗開啟即背景掃子卡「⊢ 接續」停滯（腳本內 300 秒節流；h3 Stop 同掛）。"""
    script = aicore_paths.sessions_script("claim_watch.py")
    if script.is_file():
        subprocess.Popen([sys.executable, str(script), "--stall", "--apply", "--throttle", "300"], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def main():
    if os.environ.get("AICORE_DISABLE_STARTUP_CHECK") == "1":
        sys.exit(0)
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except Exception:
        data = {}
    guard_msgs = []
    try:
        # 先於 resolve_aicore_root：symlink 若變空真目錄，後者會靜默讀到空資料。不節流（檢查近乎零成本）
        import aicore_symlink_guard
        guard_msgs = aicore_symlink_guard.run(Path(__file__).resolve().parent.parent.parent, with_hooks=True)
    except Exception:
        pass
    if guard_msgs:
        print("\n".join(guard_msgs))
    try:
        cwd = Path(data.get("cwd") or os.getcwd())
        ai_core = aicore_paths.resolve_aicore_root()
        state_path = ai_core / ".h13-throttle.json"
        # state 讀-判-寫全程持鎖，防多 CCS 同時 SessionStart 的節流 race
        with open(ai_core / ".h13-throttle.lock", "a+", encoding="utf-8") as lock_f:
            fcntl.flock(lock_f, fcntl.LOCK_EX)
            state = _load_state(state_path)
            now = time.time()
            msgs = []
            check_graph_rebuild(ai_core, state, now, msgs)
            check_code_index(cwd, state, now, msgs)
            try:
                check_reconcile(state, now, cwd)
            except Exception:
                pass
            try:
                check_branch_reap(state, now, cwd, ai_core, msgs)
            except Exception:
                pass
            try:
                check_model_usage(state, now, msgs)
            except Exception:
                pass
            try:
                kick_chain_guard()
            except Exception:
                pass
            try:
                kick_relay_stall()
            except Exception:
                pass
            _save_state(state_path, state)
        try:
            check_capability_gaps(ai_core, msgs)
        except Exception:
            pass
        try:
            check_readable_ext()
        except Exception:
            pass
        try:
            check_xpkg_missing(msgs)
        except Exception:
            pass
        try:
            check_watch_due(msgs)
        except Exception:
            pass
        try:
            check_ledger_stale(msgs)
        except Exception:
            pass
        try:
            kick_lamp_watch(ai_core, msgs)
        except Exception:
            pass
        try:
            check_pulse(ai_core, msgs)  # I1-I12：不受 24h 節流（escape-beat）
        except Exception:
            pass
        try:
            import night_digest  # 昨夜摘要顯示一次（缺則補產）
            digest = night_digest.show_once()
            if digest:
                msgs.append(digest)
        except Exception:
            pass
        if msgs:
            print("\n".join(msgs))
    except Exception:
        pass  # fail-silent
    sys.exit(0)


if __name__ == "__main__":
    main()
