#!/usr/bin/env python3
"""pulse — 零 LLM 生命體徵計算器（本檔只實作）

定義：現況 → VITALS 欄位（silence_h／consolidate_debt／reflection_debt／gap_debt／task_backlog／pain／state／stopped_days／last_pulse_ts）→ .ai-core/self/VITALS.json。
規則：
  R1 零 LLM、零網路；路徑經 aicore_paths
  R2 VITALS.json 原子寫入（tmp＋rename）；append vitals-log.jsonl
  R3 heartbeat.log 追加 {"ts","event":"pulse","source","state","pain"}；復跳（上次 dead 或 silence>336h）追加 pulse_resume；pain 與上一筆 pain_signal 不同才追加 pain_signal；task_backlog 痛覺看 task_backlog_rise_7d，不看絕對量
  R4 子行程皆 fail-silent：emotion_state.py 支援 `vitals` 才呼叫（10s）；effort_ledger.py run --apply --if-due（每邏輯日首次，120s）；lessons_ladder.py run --apply --if-due（距上次 ≥ 6h，120s）
  R5 stdout 印一行 JSON（除非 --quiet）；恆 exit 0，例外印 stderr
架構：被 night_digest／h10／h13／catalog_build／effort_ledger／schedule／wake_setup 呼叫；CLI `pulse.py [--source scheduler|systemd|escape|manual] [--json] [--quiet]`；寫 VITALS.json、vitals-log.jsonl、heartbeat.log（經 hb_ledger）；test=test_heartbeat_r02.py
流程：δ = 計算 VITALS(R1) → 寫 VITALS／vitals-log(R2) → heartbeat.log(R3) → 子行程(R4) → stdout(R5)
"""
import argparse
import json
import os
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(HOOKS_DIR))
import aicore_paths  # noqa: E402
import persona_paths  # noqa: E402
import hb_ledger  # noqa: E402

AI_CORE = aicore_paths.resolve_aicore_root()
SELF_DIR = persona_paths.self_dir(AI_CORE)
STATE_DIR = aicore_paths.resolve_state_dir()
VITALS_PATH = SELF_DIR / "VITALS.json"
VITALS_LOG_PATH = SELF_DIR / "vitals-log.jsonl"
HEARTBEAT_LOG = STATE_DIR / "heartbeat.log"
REFLECTION_ACCUM_PATH = STATE_DIR / "reflection-accum.json"
EMOTION_STATE_SCRIPT = HOOKS_DIR / "emotion_state.py"

REFLECTION_THETA_DEFAULT = 30.0
SILENCE_DEAD_HOURS = 336.0     # 14 天
SILENCE_PAIN2_HOURS = 168.0    # 7 天
SILENCE_PAIN1_HOURS = 24.0
# r02（261019）：任務堆積改看 7 日增量——絕對量（52 筆 vs 門檻 3）恆痛 2 級＝無資訊量
BACKLOG_TREND_DAYS = 7
BACKLOG_RISE_PAIN2 = 10
BACKLOG_RISE_PAIN1 = 3


def _now():
    return datetime.now().astimezone()


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _read_jsonl(path: Path):
    rows = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    except Exception:
        pass
    return rows


def _last_event_ts(rows, events):
    best = None
    for r in rows:
        if r.get("event") not in events:
            continue
        ts_raw = r.get("ts")
        if not ts_raw:
            continue
        try:
            ts = datetime.fromisoformat(ts_raw)
        except Exception:
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if best is None or ts > best:
            best = ts
    return best


def compute_silence_h(now, heartbeat_rows, prev_vitals):
    """距上次 heartbeat_fire/pulse 最大 ts 的小時數；
    無紀錄 → 自 VITALS.last_pulse_ts；皆無 → None（pain 1）。"""
    ts = _last_event_ts(heartbeat_rows, ("heartbeat_fire", "pulse"))
    if ts is None and prev_vitals:
        raw = prev_vitals.get("last_pulse_ts")
        if raw:
            try:
                ts = datetime.fromisoformat(raw)
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=now.tzinfo)
            except Exception:
                ts = None
    if ts is None:
        return None
    return round((now - ts).total_seconds() / 3600.0, 2)


def compute_consolidate_reflection_debt():
    state = _read_json(REFLECTION_ACCUM_PATH)
    if not state:
        return 0.0, 0.0
    fires_since = float(state.get("fires_since_consolidate", 0) or 0)
    accum = float(state.get("accum", 0.0) or 0.0)
    theta = float(state.get("theta", REFLECTION_THETA_DEFAULT) or REFLECTION_THETA_DEFAULT)
    consolidate_debt = round(fires_since / 30.0, 2)
    reflection_debt = round(accum / theta, 2) if theta else 0.0
    return consolidate_debt, reflection_debt


def compute_gap_debt():
    try:
        import gap_ledger
        rows = gap_ledger.get_unlabeled(limit=999)
        return len(rows)
    except Exception:
        return 0


def _task_status(task_md: Path):
    try:
        text = task_md.read_text(encoding="utf-8")
    except Exception:
        return None
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    front = text[3:end] if end != -1 else text[3:200]
    for line in front.splitlines():
        line = line.strip()
        if line.startswith("status:"):
            return line.split(":", 1)[1].strip().strip('"').strip("'")
    return None


def compute_task_backlog():
    tasks_dir = AI_CORE / "tasks"
    if not tasks_dir.is_dir():
        return 0
    count = 0
    for task_md in tasks_dir.glob("*/TASK.md"):
        # 排除 archived/ 子路徑（glob 一層即不含 archived/{date}/{name}/TASK.md，
        # 但 tasks/archived/... 本身仍可能被 glob("*/TASK.md") 命中其一層 archived/TASK.md
        # 實務上 archived/ 下無直接 TASK.md，此處保守以路徑字串再擋一次）
        if "archived" in task_md.parts:
            continue
        status = _task_status(task_md)
        if status in ("pending", "in_progress"):
            count += 1
    return count


def compute_backlog_rise(now, task_backlog):
    """task_backlog 相對 BACKLOG_TREND_DAYS 前的增量；歷史不足 → None（不痛）。"""
    cutoff = now.timestamp() - BACKLOG_TREND_DAYS * 86400
    base = None
    for r in _read_jsonl(VITALS_LOG_PATH):
        try:
            ts = datetime.fromisoformat(r["ts"]).timestamp()
        except Exception:
            continue
        if ts <= cutoff and isinstance(r.get("task_backlog"), int):
            base = r["task_backlog"]  # 取窗口前最後一筆
    return None if base is None else task_backlog - base


def compute_pain(silence_h, consolidate_debt, reflection_debt, gap_debt, backlog_rise, state):
    reasons = []
    level = 0
    if state == "dead":
        level = 3
        reasons.append("state=dead")
    debts = {
        "consolidate_debt": consolidate_debt,
        "reflection_debt": reflection_debt,
    }
    rise = backlog_rise or 0
    any_debt_ge1 = any(v >= 1 for v in debts.values()) or gap_debt >= 1 or rise >= BACKLOG_RISE_PAIN1
    any_debt_ge3 = any(v >= 3 for v in debts.values()) or gap_debt >= 3 or rise >= BACKLOG_RISE_PAIN2
    if level < 3:
        if silence_h is None:
            level = max(level, 1)
            reasons.append("silence_unknown")
        else:
            if silence_h > SILENCE_PAIN2_HOURS or any_debt_ge3:
                level = max(level, 2)
                if silence_h > SILENCE_PAIN2_HOURS:
                    reasons.append("silence>7d")
                if any_debt_ge3:
                    for k, v in debts.items():
                        if v >= 3:
                            reasons.append(f"{k}>=3")
                    if gap_debt >= 3:
                        reasons.append("gap_debt>=3")
                    if rise >= BACKLOG_RISE_PAIN2:
                        reasons.append(f"task_backlog+{rise}/{BACKLOG_TREND_DAYS}d")
            elif silence_h > SILENCE_PAIN1_HOURS or any_debt_ge1:
                level = max(level, 1)
                if silence_h > SILENCE_PAIN1_HOURS:
                    reasons.append("silence>24h")
                if any_debt_ge1:
                    for k, v in debts.items():
                        if v >= 1:
                            reasons.append(f"{k}>=1")
                    if gap_debt >= 1:
                        reasons.append("gap_debt>=1")
                    if rise >= BACKLOG_RISE_PAIN1:
                        reasons.append(f"task_backlog+{rise}/{BACKLOG_TREND_DAYS}d")
    return {"level": level, "reasons": reasons}


def compute_state(silence_h, consolidate_debt, reflection_debt, pain_level_precheck):
    if silence_h is not None and silence_h > SILENCE_DEAD_HOURS and (
        consolidate_debt >= 1 or reflection_debt >= 1
    ):
        return "dead"
    # pain>=1 但非 dead → weak；其餘 alive（pain 由 compute_pain 之後決定，這裡先估算是否 weak）
    if pain_level_precheck >= 1:
        return "weak"
    return "alive"


def compute_stopped_days(now, prev_vitals):
    if not prev_vitals:
        return None
    raw = prev_vitals.get("last_pulse_ts")
    if not raw:
        return None
    try:
        prev_ts = datetime.fromisoformat(raw)
        if prev_ts.tzinfo is None:
            prev_ts = prev_ts.replace(tzinfo=now.tzinfo)
    except Exception:
        return None
    days = (now - prev_ts).total_seconds() / 86400.0
    days_i = int(days)
    return days_i if days_i >= 1 else None


def call_emotion_vitals(vitals: dict):
    """若 emotion_state.py 支援 `vitals` 子命令則呼叫之（fail-silent，timeout 10s）。"""
    try:
        if not EMOTION_STATE_SCRIPT.exists():
            return
        text = EMOTION_STATE_SCRIPT.read_text(encoding="utf-8")
        if '"vitals"' not in text and "'vitals'" not in text:
            return
        subprocess.run(
            [sys.executable, str(EMOTION_STATE_SCRIPT), "vitals", json.dumps(vitals, ensure_ascii=False)],
            capture_output=True, timeout=10,
        )
    except Exception:
        pass


CARD_RANK_SCRIPT = aicore_paths.sessions_script("card_rank.py")


def call_card_rank_check():
    """ReRankSignal（261019）：背景算「卡序是否該重排」寫 ~/.claude/state/card-rank/dirty.json；
    只算不寫卡、不提醒（露出交 h7 於中心 ACS 使用者發話時）。fail-silent，timeout 30s。"""
    try:
        if CARD_RANK_SCRIPT.exists():
            subprocess.run([sys.executable, str(CARD_RANK_SCRIPT), "--check"], capture_output=True, timeout=30)
    except Exception:
        pass


CLAIM_WATCH_SCRIPT = aicore_paths.sessions_script("claim_watch.py")


def call_claim_watch():
    """ClaimTimeout／AbsenceAlarm（i18 F10／F11）每小時兜底：認領逾時重派、缺席通知個人中心開發端。fail-silent，timeout 120s。"""
    try:
        if CLAIM_WATCH_SCRIPT.exists():
            subprocess.run([sys.executable, str(CLAIM_WATCH_SCRIPT), "--apply"], capture_output=True, timeout=120)
    except Exception:
        pass


EFFORT_LEDGER_SCRIPT = aicore_paths.sessions_script("effort_ledger.py")


def call_effort_ledger():
    """EffortLedger（261028 精力帳本）：每邏輯日（凌晨 4:00 切日）首次 pulse 才落帳——jsonl→帳本、估每週容量寫
    ~/.claude/state/card-rank/{中心}/measured-capacity.json、更新 ~/.ai-core/self/effort-ledger/DASHBOARD.md（帳本同目錄）；
    --if-due 由帳本 state.json last_run 判斷，已跑過即秒退。fail-silent，timeout 120s。"""
    try:
        if EFFORT_LEDGER_SCRIPT.exists():
            subprocess.run([sys.executable, str(EFFORT_LEDGER_SCRIPT), "run", "--apply", "--if-due", "--quiet"],
                           capture_output=True, timeout=120)
    except Exception:
        pass


CHAIN_GUARD_SCRIPT = aicore_paths.sessions_script("chain_guard.py")


def call_chain_guard():
    """ChainOwnerLaw（261125）每小時兜底：背景鏈擁有者窗消失 → 移交／喚起開發端＋告警；心跳停滯、等待逾期告警。fail-silent，timeout 120s。"""
    try:
        if CHAIN_GUARD_SCRIPT.exists():
            subprocess.run([sys.executable, str(CHAIN_GUARD_SCRIPT), "check", "--apply"], capture_output=True, timeout=120)
    except Exception:
        pass


SESSION_VIEWS_SCRIPT = aicore_paths.sessions_script("session_views.py")


def call_discuss_retire():
    """DiscussRetireLaw 每小時補掃：進場那一刻關不掉的舊討論窗（剛打過字、輸出還沒帶走、關窗失敗）條件符合後再關；
    現任窗與有話沒帶走的窗不動，每次關窗記在該卡 discuss-retire.ndjson（卡、窗、原因）。失敗印 stderr（進 systemd 日誌）、不中斷，timeout 120s。"""
    try:
        if SESSION_VIEWS_SCRIPT.exists():
            r = subprocess.run([sys.executable, str(SESSION_VIEWS_SCRIPT), "discuss-retire", "--all", "--apply"], capture_output=True, text=True, timeout=120)
            if r.returncode:
                print("discuss-retire 補掃失敗：" + (r.stdout or r.stderr)[-300:], file=sys.stderr)
    except Exception:
        traceback.print_exc(file=sys.stderr)


def call_graph_incremental():
    """GraphPulse（261111 G0-D2）：每次 pulse（systemd 每小時）附跑 graph-rebuild --incremental 全樹快篩，
    補 h11 只掛 Write／Edit 的盲區（Bash／腳本寫入）；~/.ai-core 在 ext4 全樹 stat 約 0.5 s。
    rebuild 自帶 pidlock，撞到 SessionStart 兜底即讓路。fail-silent，timeout 300s。"""
    try:
        script = aicore_paths.require_skill_path("graph-rebuild", "scripts/rebuild.py")
        if script is None:
            return
        root = aicore_paths.resolve_aicore_root().parent
        subprocess.run([sys.executable, str(script), "--root", str(root), "--incremental"],
                       capture_output=True, timeout=300)
    except Exception:
        pass


def call_lessons_ladder():
    """LadderAuto：規則帳升級梯自動執行——同情境第 3 案寫本人格規則帳、
    規則被 ≥3 ACS 引用開升級工單（iterate＝AI 消化／review＝package 原生才給使用者審）。
    掛心跳而非 dream／develop-close：唯一不依賴有人開窗、零 LLM、已有 fail-silent 子程序慣例的週期點。
    --if-due 距上次實跑 <6h 即秒退。fail-silent，timeout 120s。"""
    try:
        script = aicore_paths.require_skill_path("lessons-ledger", "scripts/lessons_ladder.py")
        if script is None:
            return
        subprocess.run([sys.executable, str(script), "run", "--apply", "--if-due", "--quiet"],
                       capture_output=True, timeout=120)
    except Exception:
        pass


def _atomic_write_json(path: Path, obj: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _emit_pain_signal_if_changed(now, pain, heartbeat_rows):
    """同狀態合併：pain 等級或理由集合與上一筆 pain_signal 相同 → 不再寫（帳本曾 645 筆同一理由）。
    升降皆記，含 prev_level；level 0 也記一次（「痛消了」本身是訊號）。"""
    last = None
    for r in reversed(heartbeat_rows):
        if r.get("event") == "pain_signal":
            last = r
            break
    sig = (pain["level"], sorted(pain["reasons"]))
    if last is not None and (last.get("level"), sorted(last.get("reasons") or [])) == sig:
        return
    if last is None and pain["level"] == 0:
        return
    hb_ledger.append({
        "ts": now.isoformat(timespec="seconds"),
        "event": "pain_signal",
        "level": pain["level"],
        "reasons": pain["reasons"],
        "prev_level": (last or {}).get("level"),
    })


def _append_jsonl(path: Path, obj: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def run(source: str) -> dict:
    now = _now()
    prev_vitals = _read_json(VITALS_PATH)
    heartbeat_rows = hb_ledger.read_rows(HEARTBEAT_LOG)

    silence_h = compute_silence_h(now, heartbeat_rows, prev_vitals)
    consolidate_debt, reflection_debt = compute_consolidate_reflection_debt()
    gap_debt = compute_gap_debt()
    task_backlog = compute_task_backlog()
    backlog_rise = compute_backlog_rise(now, task_backlog)

    # 先估 pain=0 情境下的 state（weak 判準只需 pain>=1，故用暫時 pain 估算)
    pre_pain = compute_pain(silence_h, consolidate_debt, reflection_debt, gap_debt, backlog_rise, "alive")
    state = compute_state(silence_h, consolidate_debt, reflection_debt, pre_pain["level"])
    pain = compute_pain(silence_h, consolidate_debt, reflection_debt, gap_debt, backlog_rise, state)

    stopped_days = compute_stopped_days(now, prev_vitals)

    prev_state = (prev_vitals or {}).get("state")
    prev_silence = (prev_vitals or {}).get("silence_h")
    is_resume = (prev_state == "dead") or (
        isinstance(prev_silence, (int, float)) and prev_silence > SILENCE_DEAD_HOURS
    )

    vitals = {
        "ts": now.isoformat(timespec="seconds"),
        "source": source,
        "silence_h": silence_h,
        "consolidate_debt": consolidate_debt,
        "reflection_debt": reflection_debt,
        "gap_debt": gap_debt,
        "task_backlog": task_backlog,
        "task_backlog_rise_7d": backlog_rise,
        "pain": pain,
        "state": state,
        "stopped_days": stopped_days,
        "last_pulse_ts": now.isoformat(timespec="seconds"),
    }

    try:
        _atomic_write_json(VITALS_PATH, vitals)
    except Exception:
        traceback.print_exc(file=sys.stderr)

    try:
        _append_jsonl(VITALS_LOG_PATH, vitals)
    except Exception:
        traceback.print_exc(file=sys.stderr)

    try:
        hb_ledger.append({
            "ts": now.isoformat(timespec="seconds"),
            "event": "pulse",
            "source": source,
            "state": state,
            "pain": pain,
        })
        if stopped_days is not None and is_resume:
            hb_ledger.append({
                "ts": now.isoformat(timespec="seconds"),
                "event": "pulse_resume",
                "stopped_days": stopped_days,
            })
        _emit_pain_signal_if_changed(now, pain, heartbeat_rows)
    except Exception:
        traceback.print_exc(file=sys.stderr)

    call_emotion_vitals(vitals)
    call_effort_ledger()      # 先落帳更新實測容量，再算排卡訊號
    call_card_rank_check()
    call_claim_watch()
    call_chain_guard()
    call_discuss_retire()
    call_graph_incremental()
    call_lessons_ladder()

    return vitals


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["scheduler", "systemd", "escape", "manual"], default="manual")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    try:
        vitals = run(args.source)
    except Exception:
        traceback.print_exc(file=sys.stderr)
        sys.exit(0)

    if not args.quiet:
        print(json.dumps(vitals, ensure_ascii=False))
    sys.exit(0)


if __name__ == "__main__":
    main()
