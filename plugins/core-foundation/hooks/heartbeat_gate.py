#!/usr/bin/env python3
"""heartbeat_gate — 心跳短路閘（零 token 判斷：該不該叫醒 claude -p 跑 /ai-core-loop）

定義：6 條判準 × 現況 → exit 0（該跑）｜exit 1（短路）；stdout JSON {"decision": "run"|"skip", "mode": "dream"|"patrol", "reasons": [...]}。
規則：
  R1 判準（任一為真即該跑）：①WAL 非空（.claude/state/index-wal.jsonl 大小 > 0）②memory_consolidate.py --due exit 0③index.json 超齡 > INDEX_STALE_HOURS（沿用 h7 的 24h 常數）④距上次 loop_patrol（attention-trace.log 最後 event==loop_patrol 的 ts，或 fallback heartbeat.log 最後 ts）> HEARTBEAT_MAX_GAP_HOURS（預設 6h，防巡檢停擺）
  R2 判準⑤reflection_due：讀 .claude/state/reflection-accum.json（accum ≥ theta 即 due，不 subprocess）；判準⑥plugin_observe_due：呼叫 plugin_observe.py --due（tier==3 且 observe_started_at 已設的候選存在即 due）
  R3 ⑤⑥ 讀檔異常 → fail-silent 跳過該判準（不計入 reasons、不 fail-open）；其餘任一步讀檔異常 → fail-open（視為該跑，寧可多跑不可漏跑）
  R4 mode：reasons 含 consolidate_due／reflection_due／plugin_observe_due → dream（深度鞏固＋反思提煉）；否則 patrol（Tier D 巡檢）；exit code 為唯一「該不該跑」契約，mode 只供 ai-core-heartbeat.ps1 選 prompt
  R5 副作用：無論短路與否都 append 一行 JSONL 到 .claude/state/heartbeat.log（獨立於 attention-ledger，避免污染 budget 判準）
架構：外部排程呼叫；讀 index-wal.jsonl、index.json、attention-trace.log、reflection-accum.json；呼叫 memory_consolidate／plugin_observe；寫 heartbeat.log（hb_ledger）；test=test_heartbeat_r02.py
流程：δ = 6 判準(R1,R2) → reasons → mode(R4) → 寫 heartbeat.log(R5) → exit 0｜1
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import aicore_paths
import persona_paths

HOOKS_DIR = Path(__file__).resolve().parent
KC_ROOT = HOOKS_DIR.parents[1]
STATE_DIR = aicore_paths.resolve_state_dir()
WAL_PATH = STATE_DIR / "index-wal.jsonl"
INDEX_PATH = persona_paths.index_path(aicore_paths.resolve_aicore_root(), "index.json")
TRACE_PATH = STATE_DIR / "attention-trace.log"
HEARTBEAT_LOG = STATE_DIR / "heartbeat.log"
CONSOLIDATE_SCRIPT = HOOKS_DIR / "memory_consolidate.py"
PLUGIN_OBSERVE_SCRIPT = HOOKS_DIR / "plugin_observe.py"
REFLECTION_STATE_PATH = STATE_DIR / "reflection-accum.json"
MOOD_LOG_PATH = persona_paths.self_path(Path.home() / ".ai-core", "mood-log.jsonl")

INDEX_STALE_HOURS = 24            # 複用 h7 INDEX_STALE_SECONDS 門檻（勿各自調整，會判準分岔）
HEARTBEAT_MAX_GAP_HOURS = 6       # 存活底線：即使全無 due 訊號，超過此值也強制跑一輪
MOOD_STALE_DAYS = 3               # B11：心情短語兜底，超過此天數強制本輪納入 dream/mood emit

VITALS_PATH = persona_paths.self_path(aicore_paths.resolve_aicore_root(), "VITALS.json")
SLEEP_DAY_ANCHOR = (6, 35)          # D017.1：睡眠日界＝06:35（同 night_digest.ANCHOR_HHMM），每睡眠日至多一次有效睡眠


def _now():
    return datetime.now().astimezone()


def wal_nonempty() -> bool:
    return WAL_PATH.exists() and WAL_PATH.stat().st_size > 0


def consolidate_due() -> bool:
    try:
        r = subprocess.run(
            [sys.executable, str(CONSOLIDATE_SCRIPT), "--due"],
            capture_output=True, timeout=20,
        )
        return r.returncode == 0
    except Exception:
        return True  # fail-open


def index_stale(now) -> bool:
    try:
        idx = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
        gen = datetime.fromisoformat(idx.get("generated", ""))
        return (now - gen).total_seconds() > INDEX_STALE_HOURS * 3600
    except Exception:
        return True  # fail-open


def _last_event_ts(path, events):
    """讀 path 最後一筆 event in events 的 ts；查無/異常 → None。"""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
        for line in reversed(lines):
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if obj.get("event") in events:
                return datetime.fromisoformat(obj["ts"])
    except Exception:
        pass
    return None


def last_loop_patrol_ts(now):
    """『上次巡檢完成』訊號 = max(attention-trace.log 最後 loop_patrol,
    heartbeat.log 最後 heartbeat_fire/heartbeat_run_start)。
    兩來源獨立各取一次再取最大值（而非依序 first-match return），
    因為 attention-trace.log 的 loop_patrol 事件可能長期沒有手動 /ai-core-loop
    觸發而停滯在很舊的 ts（例：260703），若照舊 first-match 邏輯會誤判整個心跳系統
    也跟著停擺 44 天；heartbeat.log 的 heartbeat_fire 才是「心跳系統本身是否還活著」
    的真實訊號（外部排程 wrapper 每輪都會 append，不依賴人手動跑 /ai-core-loop）。"""
    candidates = [
        _last_event_ts(TRACE_PATH, ("loop_patrol",)),
        _last_event_ts(HEARTBEAT_LOG, ("heartbeat_fire", "heartbeat_run_start")),
    ]
    candidates = [c for c in candidates if c is not None]
    if not candidates:
        return None  # 從未跑過 → 視為超期，觸發跑一輪
    return max(candidates)


def gap_exceeded(now) -> bool:
    ts = last_loop_patrol_ts(now)
    if ts is None:
        return True
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=now.tzinfo)
    return (now - ts).total_seconds() > HEARTBEAT_MAX_GAP_HOURS * 3600


def reflection_due() -> bool:
    """G5：唯讀 reflection-accum.json，accum >= theta 即 due。
    fail-silent（非 fail-open）：讀檔／解析異常 → 視為「無法判斷」，跳過此判準（回傳 False），
    不比照其餘判準的 fail-open 慣例，因為「該不該反思」與「有沒有資料判斷」是不同問題。"""
    try:
        state = json.loads(REFLECTION_STATE_PATH.read_text(encoding="utf-8"))
        accum = float(state.get("accum", 0.0))
        theta = float(state.get("theta", 30.0))
        return accum >= theta
    except Exception:
        return False


def plugin_observe_due() -> bool:
    """i32：Tier3→Tier2 觀察期候選存在即 due。fail-silent（非 fail-open），
    比照 reflection_due 慣例——「有無候選可觀察」與「該不該跑」是不同問題。"""
    try:
        r = subprocess.run(
            [sys.executable, str(PLUGIN_OBSERVE_SCRIPT), "--due"],
            capture_output=True, timeout=20,
        )
        return r.returncode == 0
    except Exception:
        return False


def mood_stale(now) -> bool:
    """B11：mood-log.jsonl 最後一行 ts 距今 >= MOOD_STALE_DAYS → True。
    檔不存在／空／壞掉 → 視為 stale（fail-open，寧可多補一句心情）。"""
    try:
        lines = MOOD_LOG_PATH.read_text(encoding="utf-8").splitlines()
        for line in reversed(lines):
            try:
                obj = json.loads(line)
            except Exception:
                continue
            ts = datetime.fromisoformat(obj["ts"])
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=now.tzinfo)
            return (now - ts).total_seconds() >= MOOD_STALE_DAYS * 86400
        return True  # 檔存在但無合法行
    except Exception:
        return True  # fail-open


def sleep_due(now) -> tuple:
    """I7：睡眠是否該跑，讀 VITALS.json 四門檻之一。回傳 (due: bool, reasons: list)。
    VITALS 缺失/壞掉 → fail-open（視為 due，寧可多睡一次確認）。"""
    reasons = []
    try:
        v = json.loads(VITALS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return True, ["vitals_unreadable"]
    try:
        if float(v.get("consolidate_debt", 0) or 0) >= 1:
            reasons.append("consolidate_debt>=1")
        if float(v.get("reflection_debt", 0) or 0) >= 1:
            reasons.append("reflection_debt>=1")
        if int(v.get("gap_debt", 0) or 0) >= 3:
            reasons.append("gap_debt>=3")
    except Exception:
        pass
    if mood_stale(now):
        reasons.append("mood_stale")
    return (len(reasons) > 0), reasons


def _last_effective_sleep_ts():
    """最後一次「有產出」的 sleep_fire ts。緊接 fire_no_trace 的那次不算（261019 r02：
    自鎖空轉 8 秒卻佔掉 24h 名額，10/18 01:59 實例）。"""
    try:
        import hb_ledger
        rows = hb_ledger.read_rows(HEARTBEAT_LOG)
    except Exception:
        return None
    no_trace_after = False
    for obj in reversed(rows):
        ev = obj.get("event")
        if ev == "fire_no_trace":
            no_trace_after = True
        elif ev == "sleep_fire":
            if no_trace_after:
                no_trace_after = False
                continue
            if obj.get("claude_exit") not in (None, 0):
                # 261102：失敗（如 10/31–11/02 三秒 exit 1）不佔當日名額，下一觸發點可再試
                continue
            try:
                return datetime.fromisoformat(obj["ts"])
            except Exception:
                return None
    return None


def sleep_day(dt):
    """D017.1：睡眠日＝以 06:35 為日界的日期（06:35 前算前一天）。"""
    h, m = SLEEP_DAY_ANCHOR
    return (dt - timedelta(hours=h, minutes=m)).date()


def sleep_cap_hit(now) -> bool:
    """本睡眠日已有有效 sleep_fire → True，短路。D017.1 前為滾動 24h：白天補睡會把隔天 06:35 擋掉並逐日漂移。"""
    ts = _last_effective_sleep_ts()
    if ts is None:
        return False
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=now.tzinfo)
    return sleep_day(ts.astimezone(now.tzinfo)) == sleep_day(now)


def decide_mode(reasons: list) -> str:
    if (
        "consolidate_due" in reasons
        or "reflection_due" in reasons
        or "mood_stale" in reasons
        or "plugin_observe_due" in reasons
    ):
        return "dream"
    return "patrol"


def append_ledger(now, decision: str, mode: str, reasons: list):
    line = json.dumps({
        "ts": now.isoformat(timespec="seconds"),
        "event": "heartbeat_gate",
        "decision": decision,          # "run" | "skip"
        "mode": mode,                  # "dream" | "patrol"
        "reasons": reasons,
    }, ensure_ascii=False)
    try:
        import hb_ledger
        hb_ledger.append(json.loads(line))
    except Exception:
        pass


def main() -> int:
    now = _now()
    reasons = []
    if wal_nonempty():
        reasons.append("wal_nonempty")
    if consolidate_due():
        reasons.append("consolidate_due")
    if index_stale(now):
        reasons.append("index_stale")
    if gap_exceeded(now):
        reasons.append("gap_exceeded")
    if reflection_due():
        reasons.append("reflection_due")
    if mood_stale(now):
        reasons.append("mood_stale")
    if plugin_observe_due():
        reasons.append("plugin_observe_due")

    decision = "run" if reasons else "skip"
    mode = decide_mode(reasons)
    append_ledger(now, decision, mode, reasons)
    print(json.dumps({"decision": decision, "mode": mode, "reasons": reasons}, ensure_ascii=False))
    return 0 if reasons else 1


def sleep_check_main() -> int:
    """I7：`--sleep-check` 模式，供 aicore-sleep.sh --check 呼叫。
    印一行 JSON {"due","reasons","cap_hit"}；exit 0=due，1=not due。"""
    now = _now()
    due, reasons = sleep_due(now)
    cap_hit = sleep_cap_hit(now)
    print(json.dumps({"due": due, "reasons": reasons, "cap_hit": cap_hit}, ensure_ascii=False))
    return 0 if (due and not cap_hit) else 1


if __name__ == "__main__":
    try:
        if "--sleep-check" in sys.argv:
            sys.exit(sleep_check_main())
        sys.exit(main())
    except Exception:
        sys.exit(0)  # fail-open：任何未預期例外，寧可跑一輪
