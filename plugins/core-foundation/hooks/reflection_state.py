#!/usr/bin/env python3
"""reflection_state — salience 積分器（Reflection State）

定義：h7 每 fire 的 top-k 分數總和 accum ≥ θ → 觸發 reflection 段；Store＝.claude/state/reflection-accum.json {accum, fires, fires_since_consolidate, since, last_reflection_at, updated}。
規則：
  R1 積分＝h7 每 fire 的 top-k 分數總和，純機械零 token；θ≈30 ≅ 2-3 活躍日
  R2 reset 僅在 reflection 實際執行後（memory-create 洞見落檔）由消費端呼叫；只感知不裁決
  R3 與 memory_consolidate 量閾／久滯觸發並聯（consolidate 管整理，reflection 管洞見提煉）
  R4 fires_since_consolidate 與 salience accum 平行獨立，供 memory_consolidate deep tier due 判準第四項（≥ 30 fires）消費、deep 跑完後歸零
  R5 洞見規程 SSOT＝memory-create SKILL Reflection 洞見律（證據鏈＋insight tag＋depth_engine insight 播種）
  R6 fail-silent：被 hooks import 時任何異常不得阻斷
架構：被 h7_attention_inject／attention_digest／heartbeat_gate import 或讀檔；CLI：`status`（印 JSON）｜`add <amount>`（手動累積）｜`reset`（歸零，記 last_reflection_at）｜`--due`（due 印一行摘要 exit 0；not due exit 1，零寫入）；test=test_reflection_state.py
流程：δ = add(Σ top-k score) → accum ≥ θ → due → 消費端執行 reflection → reset
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from importlib.util import module_from_spec, spec_from_file_location

_paths_spec = spec_from_file_location("state_paths", Path(__file__).resolve().with_name("state_paths.py"))
state_paths = module_from_spec(_paths_spec)
_paths_spec.loader.exec_module(state_paths)

STATE_DIR = state_paths.hook_state(Path(__file__).resolve().parents[1])
STATE_P = STATE_DIR / "reflection-accum.json"

THETA = 30.0   # 觸發閾值：top-5 每 fire Σ≈1.5-3.5、每日≤6 fire → ≈2-3 活躍日觸發一次


def _now():
    return datetime.now().astimezone()


def _load():
    try:
        return json.loads(STATE_P.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(state):
    try:
        STATE_P.parent.mkdir(exist_ok=True)
        STATE_P.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def add(amount, now=None):
    """累積一次 fire 的 salience 總分；回傳累積後值。fail-silent。
    順手 +1 fires_since_consolidate（G8 turn-frequency 軸，i06）：
    此計數與 memory_consolidate.py 的 deep tier due 判準第四項共用，
    每次 h7 fire 呼叫本函式即計入一次「互動量」；deep tier 實際跑完後
    由 memory_consolidate 端 read-modify-write 歸零（跨檔重置，見該檔說明）。"""
    try:
        now = now or _now()
        state = _load()
        state["accum"] = round(state.get("accum", 0.0) + float(amount), 3)
        state["fires"] = state.get("fires", 0) + 1
        state["fires_since_consolidate"] = state.get("fires_since_consolidate", 0) + 1
        state.setdefault("since", now.isoformat(timespec="seconds"))
        state["updated"] = now.isoformat(timespec="seconds")
        _save(state)
        return state["accum"]
    except Exception:
        return 0.0


def due_line(now=None):
    """唯讀門檻檢查：due → 一行摘要（h7 注入 + ai-core-loop runbook 消費）；not due → None。"""
    try:
        state = _load()
        accum = state.get("accum", 0.0)
        if accum < THETA:
            return None
        last = state.get("last_reflection_at", "") or "從未執行"
        return (
            f"⟪reflection-due⟫ salience 積分 Σ={accum:.1f} ≥ θ={THETA:.0f}"
            f"（{state.get('fires', 0)} fires since {state.get('since', '?')}，上次 reflection {last}）"
            f"→ 建議本 turn 執行 reflection：回顧近期 memory/attention-trace → 提煉 1-3 條洞見"
            f"（本段最重要學習/被推翻的決策/教訓）→ /memory-create（依 Reflection 洞見律：證據鏈+insight tag+播種）"
            f"→ 完成後 python3 {Path(__file__).resolve()} reset"
        )
    except Exception:
        return None


def status():
    """唯讀狀態快照（給 runbook/loop 消費，恆 JSON，不動 state）。"""
    state = _load()
    accum = state.get("accum", 0.0)
    return {
        "accum": accum,
        "theta": THETA,
        "due": accum >= THETA,
        "fires": state.get("fires", 0),
        "fires_since_consolidate": state.get("fires_since_consolidate", 0),
        "since": state.get("since"),
        "last_reflection_at": state.get("last_reflection_at"),
        "updated": state.get("updated"),
    }


def reset(now=None):
    """reflection 完成後歸零；保留 last_reflection_at 供 due 摘要與審計。
    fires_since_consolidate 為獨立軸（G8 turn-frequency，對應 consolidate 非 reflection），
    此處刻意保留其既有值不歸零——只有 memory_consolidate deep tier 跑完才會歸零它。"""
    now = now or _now()
    prev = _load()
    _save({
        "accum": 0.0,
        "fires": 0,
        "fires_since_consolidate": prev.get("fires_since_consolidate", 0),
        "since": now.isoformat(timespec="seconds"),
        "last_reflection_at": now.isoformat(timespec="seconds"),
        "updated": now.isoformat(timespec="seconds"),
    })


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "--due":
        line = due_line()
        if line:
            print(line)
            sys.exit(0)
        state = _load()
        print(f"[reflection] not due（Σ={state.get('accum', 0.0)} < θ={THETA:.0f}）")
        sys.exit(1)
    if cmd == "add":
        print(json.dumps({"accum": add(sys.argv[2])}))
    elif cmd == "reset":
        reset()
        print("[reflection] 積分歸零（last_reflection_at 已記）")
    elif cmd == "status":
        print(json.dumps(status(), ensure_ascii=False))
    else:
        print(json.dumps(_load(), ensure_ascii=False))


if __name__ == "__main__":
    main()
