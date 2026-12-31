#!/usr/bin/env python3
"""rank_nudge — rank-weights 無梯度 nudge 執行器（Rank Nudge；公式 SSOT＝entity-recommend SKILL Step 5，本檔只執行）

定義：w_k ← clamp[bounds]( EMA_ema(w_k + alpha·signal·f_k(e)) + prior_pull·(prior_k − w_k) ) → renorm Σw=1；signal＝{accept:+1, ignore:−0.02, dismiss:−0.5, reject:−1}；參數全讀自 rank-weights.json。
規則：
  R1 採納信號＝結構性判定（行為 ≻ LLM 自報）：h7 每 fire 寫 pending {ts, top_ids}（record_pending）；注入後被存取（DEPTH last_access > 注入 ts ∨ access-log 未消化事件）→ accept
  R2 機會窗關閉（trigger=new_fire 新注入取代 ∨ session_end）仍未存取 → ignore（防 U／I／S 塌縮）；trigger=stop 只結 accept 留 pending；reject 只給 --feedback
  R3 單一 pending，新 fire 取代前先結算
  R4 恆禁通道：情緒不入此迴路（emotion-contract）
  R5 fail-silent：被 hooks import 時任何異常不得阻斷
架構：被 h7_attention_inject／h8_seam_state import；State＝.claude/state/recommend-pending.json；Trace＝attention-trace.log append event=rank_nudge；CLI：`<accept|dismiss|reject> <entity-id>`（顯式 --feedback）｜`settle <new_fire|stop|session_end>`｜`status`；test=無（無專屬測試檔）
流程：δ = record_pending(fire) → settle(trigger) → 結構性判 accept／ignore(R1,R2) → nudge 公式 → renorm → 寫 rank-weights.json
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import aicore_paths
import persona_paths

HOOKS_DIR = Path(__file__).resolve().parent
KC_ROOT = HOOKS_DIR.parents[1]
AI_CORE = aicore_paths.resolve_aicore_root()
WEIGHTS_P = AI_CORE / "rank-weights.json"
INDEX_P = persona_paths.index_path(AI_CORE, "index.json")
DEPTH_P = persona_paths.self_path(AI_CORE, "DEPTH.json")
STATE_DIR = aicore_paths.resolve_state_dir()
PENDING_P = STATE_DIR / "recommend-pending.json"
ACCESS_LOG_P = STATE_DIR / "access-log.jsonl"
TRACE_P = STATE_DIR / "attention-trace.log"

FEATURE_KEYS = ("U", "I", "S", "B")   # FA 無 index 特徵（turn 內自評維）→ 僅受 prior_pull 回拉


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write_json(path: Path, obj):
    try:
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _now():
    return datetime.now().astimezone()


def _trace(event: dict):
    try:
        import log_rotate
        log_rotate.rotate(TRACE_P)
        with open(TRACE_P, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _features(eid: str):
    for e in _read_json(INDEX_P, {}).get("entries", []):
        if e.get("id") == eid:
            return e.get("features", {})
    return None


def nudge(signal_name: str, eid: str):
    """單筆 nudge；實體不在 index（無特徵）→ None 不計事件。回傳 (new_weights, event_count)。"""
    cfg = _read_json(WEIGHTS_P, {})
    weights = cfg.get("weights", {})
    prior = cfg.get("prior", {})
    signal = cfg.get("signals", {}).get(signal_name)
    if signal is None or not weights:
        return None
    feats = _features(eid)
    if feats is None:
        return None
    alpha = cfg.get("alpha", 0.05)
    ema = cfg.get("ema", 0.95)
    pull = cfg.get("prior_pull", 0.001)
    lo, hi = cfg.get("bounds", [0.05, 0.60])
    new = {}
    for k, w in weights.items():
        f_k = feats.get(k, 0.0) if k in FEATURE_KEYS else 0.0
        proposed = w + alpha * signal * f_k
        v = ema * w + (1 - ema) * proposed + pull * (prior.get(k, w) - w)
        new[k] = min(hi, max(lo, v))
    total = sum(new.values()) or 1.0
    new = {k: round(v / total, 6) for k, v in new.items()}
    cfg["weights"] = new
    cfg["event_count"] = cfg.get("event_count", 0) + 1
    cfg["updated"] = _now().date().isoformat()
    _write_json(WEIGHTS_P, cfg)
    _trace({"ts": _now().isoformat(timespec="seconds"), "event": "rank_nudge",
            "signal": signal_name, "id": eid, "event_count": cfg["event_count"]})
    return new, cfg["event_count"]


def record_pending(ts: str, top_ids: list):
    """h7 每 fire 呼叫：寫入本輪推薦的待結算窗（單一 pending，新 fire 前先 settle）。"""
    _write_json(PENDING_P, {"ts": ts, "top_ids": top_ids, "settled": []})


def _accessed_since(ts_str: str) -> set:
    """注入後被實際存取的實體 id：DEPTH last_access > ts ∪ access-log 未消化事件 > ts。"""
    hit = set()
    try:
        ts = datetime.fromisoformat(ts_str)
    except ValueError:
        return hit
    for eid, e in _read_json(DEPTH_P, {}).items():
        try:
            la = datetime.fromisoformat(e.get("last_access", ""))
            if la.tzinfo is None:
                la = la.replace(tzinfo=ts.tzinfo)
            if la > ts:
                hit.add(eid)
        except ValueError:
            continue
    try:
        for line in ACCESS_LOG_P.read_text(encoding="utf-8").splitlines():
            try:  # 行級容錯：併發 append 撕裂殘行不得吞掉整個分支（/mnt/c 9P 已知風險）
                ev = json.loads(line)
                if datetime.fromisoformat(ev.get("ts", "")) > ts:
                    hit.add(ev.get("id", ""))
            except (ValueError, json.JSONDecodeError):
                continue
    except Exception:
        pass
    return hit


def settle(trigger: str):
    """結構性結算：accept=注入後被存取；dismiss=機會窗關（new_fire/session_end）仍未存取。
    trigger=stop 只結 accept、保留 pending。回傳 {accepts, dismisses}。fail-silent。"""
    try:
        pending = _read_json(PENDING_P, {})
        top_ids = pending.get("top_ids", [])
        if not top_ids:
            return {"accepts": 0, "dismisses": 0}
        settled = set(pending.get("settled", []))
        accessed = _accessed_since(pending.get("ts", ""))
        accepts = dismisses = 0
        for eid in top_ids:
            if eid in settled:
                continue
            if eid in accessed:
                if nudge("accept", eid):
                    accepts += 1
                settled.add(eid)
            elif trigger in ("new_fire", "session_end"):
                if nudge("ignore", eid):
                    dismisses += 1
                settled.add(eid)
        if trigger in ("new_fire", "session_end") or len(settled) == len(top_ids):
            try:
                PENDING_P.unlink()
            except Exception:
                pass
        else:
            pending["settled"] = sorted(settled)
            _write_json(PENDING_P, pending)
        return {"accepts": accepts, "dismisses": dismisses}
    except Exception:
        return {"accepts": 0, "dismisses": 0}


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd in ("accept", "dismiss", "reject"):
        result = nudge(cmd, sys.argv[2])
        if result is None:
            print(json.dumps({"skipped": True, "reason": "entity 不在 index（無特徵）或 signal 無效"}))
        else:
            new, count = result
            print(json.dumps({"weights": new, "event_count": count}, ensure_ascii=False))
    elif cmd == "settle":
        trigger = sys.argv[2] if len(sys.argv) > 2 else "stop"
        print(json.dumps(settle(trigger)))
    else:
        print(json.dumps({"pending": _read_json(PENDING_P, {}),
                          "weights": _read_json(WEIGHTS_P, {}).get("weights", {}),
                          "event_count": _read_json(WEIGHTS_P, {}).get("event_count", 0)},
                         ensure_ascii=False))


if __name__ == "__main__":
    main()
