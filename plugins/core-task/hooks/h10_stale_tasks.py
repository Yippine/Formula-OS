#!/usr/bin/env python3
"""h10 StaleTasks（SessionStart：stale-task 浮出；SSOT＝attention-contract §四「對話開場 = O 相天然首掃」typed seam）

定義：SessionStart → 唯讀 index.json，浮出停滯 ≥14d 的 top-3 提醒。
規則：
  R1 只浮出 in_progress／active 且停滯 ≥14d 的 top-3；唯讀 index.json
  R2 per-entity snooze＋7d cooldown，期內不重複浮出
  R3 VITALS.json 存在時由 h13 check_pulse 負責，本 hook 讓位
  R4 fail-silent：異常 exit 0
架構：SessionStart；讀 index.json；讀寫 {.ai-core}/attention-snooze.json；唯讀 attention-trace.log、heartbeat.log；import aicore_paths、persona_paths；test=無（唯讀）
流程：δ = 讀 index.json → 篩停滯 → 濾 snooze → top-3 → exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import aicore_paths
import persona_paths

KC_ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR", ".")).resolve()
AI_CORE = aicore_paths.resolve_aicore_root()
INDEX = persona_paths.index_path(AI_CORE, "index.json")
STATE = AI_CORE / "attention-snooze.json"
TRACE = aicore_paths.resolve_state_dir() / "attention-trace.log"
HEARTBEAT_LOG = aicore_paths.resolve_state_dir() / "heartbeat.log"
STALE_DAYS = 14
COOLDOWN_DAYS = 7
TOP_K = 3
HEARTBEAT_SILENCE_HOURS = 48   # 距上次 loop_patrol/heartbeat_fire > 此值 → 提示巡檢可能停擺


def _heartbeat_silent(now_dt) -> str | None:
    """唯讀掃 attention-trace.log / heartbeat.log 最後一筆 loop_patrol / heartbeat_fire 事件；
    超過 HEARTBEAT_SILENCE_HOURS 未見 → 回傳提示行；查無/異常 → fail-silent 回 None（絕不阻斷）。"""
    # I1-I12：VITALS.json 存在後，靜默/提示已由 h13 check_pulse 統一負責（避免雙重訊息）
    if (persona_paths.self_path(AI_CORE, "VITALS.json")).exists():
        return None
    for path in (TRACE, HEARTBEAT_LOG):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except Exception:
            continue
        for line in reversed(lines):
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if obj.get("event") not in ("loop_patrol", "heartbeat_fire"):
                continue
            try:
                ts = datetime.fromisoformat(obj["ts"])
            except Exception:
                return None
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=now_dt.tzinfo)
            gap_h = (now_dt - ts).total_seconds() / 3600
            if gap_h > HEARTBEAT_SILENCE_HOURS:
                return f"⟪heartbeat-silent⟫ 距上次巡檢 {gap_h:.0f} 小時，超過 {HEARTBEAT_SILENCE_HOURS}h → 建議手動 /ai-core-loop 或檢查心跳排程"
            return None
    return None  # 從未有紀錄：草稿先不提示（避免新環境首次啟用就誤報）


def main() -> int:
    if os.environ.get("KC_TRANSIENT") == "1":
        return 0
    entries = json.loads(INDEX.read_text(encoding="utf-8")).get("entries", [])
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        state = {}
    snooze = state.get("snooze", {})
    surfaced = state.get("last_surfaced", {})
    today = date.today()

    def stale_days(e):
        try:
            return (today - date.fromisoformat(e.get("updated", ""))).days
        except ValueError:
            return 0

    cands = []
    for e in entries:
        if e.get("type") != "task" or e.get("status") not in ("in_progress", "active"):
            continue
        d = stale_days(e)
        if d < STALE_DAYS:
            continue
        sn = snooze.get(e["id"], "")
        if sn and sn >= today.isoformat():
            continue
        ls = surfaced.get(e["id"], "")
        if ls and date.fromisoformat(ls) + timedelta(days=COOLDOWN_DAYS) > today:
            continue
        cands.append((d, e))
    cands.sort(key=lambda t: -t[0])
    top = cands[:TOP_K]
    now_dt = datetime.now().astimezone()
    silence_msg = _heartbeat_silent(now_dt)
    if not top and not silence_msg:
        return 0

    parts = []
    if top:
        lines = [f"{e['id']}（{e.get('title', '')}）停滯 {d} 天" for d, e in top]
        parts.append(
            "⟪stale⟫ 停滯 task 浮出（提示層，裁決歸 conscience；不想再看某項可要求 snooze）：\n- "
            + "\n- ".join(lines)
        )
    if silence_msg:
        parts.append(silence_msg)
    print("\n\n".join(parts))
    for _, e in top:
        surfaced[e["id"]] = today.isoformat()
    state["snooze"], state["last_surfaced"] = snooze, surfaced
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
