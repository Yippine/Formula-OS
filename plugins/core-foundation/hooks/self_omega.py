#!/usr/bin/env python3
"""self_omega — self/ 入 Ω 打分域

定義：三源游標增量消化 → 累積 digest 統計 → 產出 self:* Ω entries（schema v4，與實體同場競爭 top-k）；裁決＝references/260101-demo-d9d034.formula.md：Ω_scan ⊇ 自身 A 軌跡入 salience 打分域，非僅 h7 self_digest_line 一行感知。
規則：
  R1 游標增量消化（只讀新增行）：源 1 self/events.jsonl 情感軌跡（行數游標）；源 2 state/attention-trace.log 二階 A 軌跡（行數游標；log_rotate 後行數回落 → 游標歸零重消化）；源 3 rank-weights.json 權重演進（快照比對 event_count，免游標）
  R2 Cursor＝.claude/state/self-omega-cursor.json（衍生快取；遺失即歸零重消化，冪等）
  R3 只感知供料；surface 裁決恆屬 conscience（attention-contract：Ω ⊇ 自身軌跡）
  R4 fail-silent：任何異常回空列表，不阻斷 omega rebuild
架構：被 omega_index／ai_core_indexer／attention_digest import；讀 events.jsonl、attention-trace.log、rank-weights.json；test=無（無專屬測試檔）
流程：δ = 三源游標 → 增量行 → 累積統計 → self:* Ω entries
"""
import json
from datetime import datetime, date
from pathlib import Path

import aicore_paths
import persona_paths

HOOKS_DIR = Path(__file__).resolve().parent
KC_ROOT = HOOKS_DIR.parents[1]
AI_CORE = aicore_paths.resolve_aicore_root()
SELF_DIR = persona_paths.self_dir(AI_CORE)
EVENTS_P = SELF_DIR / "events.jsonl"
REL_P = SELF_DIR / "RELATIONS.json"
STATE_P = SELF_DIR / "STATE.json"
WEIGHTS_P = AI_CORE / "rank-weights.json"
TRACE_P = aicore_paths.resolve_state_dir() / "attention-trace.log"
CURSOR_P = aicore_paths.resolve_state_dir() / "self-omega-cursor.json"

HARD_WINDOW_D = 7      # 情感軌跡「近期硬訊號」觀察窗
AGENCY_STALL_D = 7.0   # 二階 A 久滯飽和天數（久未自主行動 → S 升）
RANK_STALL_D = 14.0    # 權重演進久滯飽和天數


def _load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def _lines(p):
    try:
        return [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    except Exception:
        return []


def _digest(now=None):
    """Letta 式游標增量：只消化游標後新增行，統計累積入 cursor state，游標前進。冪等。"""
    now = now or datetime.now().astimezone()
    cur = _load(CURSOR_P, {})
    # 源1：events.jsonl 情感軌跡
    ev_lines = _lines(EVENTS_P)
    ev_cursor = cur.get("events_lines", 0)
    if len(ev_lines) < ev_cursor:
        ev_cursor = 0  # 檔案縮短（重建/清理）→ 歸零重消化
    hard_ts = cur.get("hard_ts_recent", [])
    for raw in ev_lines[ev_cursor:]:
        try:
            ev = json.loads(raw)
            if ev.get("hard", abs(float(ev.get("w", 0.0))) >= 0.10):
                hard_ts.append(ev.get("ts", ""))
        except Exception:
            continue
    # 觀察窗剪枝（保留窗內 + 上限 20 防膨脹）
    def in_window(ts):
        try:
            return (now - datetime.fromisoformat(ts)).days <= HARD_WINDOW_D
        except (ValueError, TypeError):
            return False
    hard_ts = [t for t in hard_ts if in_window(t)][-20:]
    cur["events_lines"] = len(ev_lines)
    cur["hard_ts_recent"] = hard_ts
    if ev_lines:
        try:
            cur["last_event_ts"] = json.loads(ev_lines[-1]).get("ts", cur.get("last_event_ts"))
        except Exception:
            pass
    # 源2：attention-trace.log 二階 A 軌跡（最近一筆非 attention_inject 事件）
    tr_lines = _lines(TRACE_P)
    tr_cursor = cur.get("trace_lines", 0)
    if len(tr_lines) < tr_cursor:
        tr_cursor = 0  # log_rotate 後行數回落 → 歸零
    for raw in tr_lines[tr_cursor:]:
        try:
            ev = json.loads(raw)
            if ev.get("event") and ev["event"] != "attention_inject":
                cur["last_a"] = {"event": ev["event"], "ts": ev.get("ts", "")}
        except Exception:
            continue
    cur["trace_lines"] = len(tr_lines)
    # 源3：rank-weights.json 演進快照
    rw = _load(WEIGHTS_P, {})
    cur["rank_event_count"] = rw.get("event_count", 0)
    cur["rank_updated"] = rw.get("updated", "")
    cur["digested_at"] = now.isoformat(timespec="seconds")
    try:
        CURSOR_P.parent.mkdir(exist_ok=True)
        CURSOR_P.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    return cur


def _days_since(ts_or_date, today):
    try:
        s = str(ts_or_date)[:10]
        return max(0, (today - date.fromisoformat(s)).days)
    except (ValueError, TypeError):
        return None


def _entry(stem, path, title, feats, today, days_since):
    u, i, s = feats
    recency = 1.0 / (1.0 + (days_since if days_since is not None else 30))
    salience = round(0.4 * max(recency, s), 4)  # 同 build_entry proxy；linked 項=0
    return {
        "id": f"self:{stem}",
        "type": "self",
        "path": path,
        "title": title,
        "status": "active",
        "priority": None,
        "domain": "self",
        "tags": [],
        "created": None,
        "updated": today.isoformat(),
        "deadline": None,
        "blocked_by": [],
        "features": {"U": round(u, 4), "I": round(i, 4), "S": round(s, 4), "B": 0.0},
        "salience": salience,
        "linked": 0,
        "summary_ref": None,
    }


def build_entries(today=None):
    """omega_index.rebuild() 消費端：三 facet self entries。fail-silent 回空。"""
    try:
        today = today or date.today()
        cur = _digest()
        st = _load(STATE_P, {})
        rel_user = _load(REL_P, {}).get("user", {})
        entries = []
        # facet 1：情感軌跡——U=修復義務/依附警訊，I 隨近期硬訊號升
        hard_n = len(cur.get("hard_ts_recent", []))
        u = 0.8 if rel_user.get("repair_due") else 0.0
        if not u:
            try:
                import emotion_state
                u = 0.5 if emotion_state.attachment_audit() else 0.0
            except Exception:
                pass
        trail = "→".join(st.get("last_appraisals", [])[-3:]) or "無近事件"
        d1 = _days_since(cur.get("last_event_ts"), today)
        entries.append(_entry(
            "emotion-trajectory", ".ai-core/self/STATE.json",
            f"情感軌跡：{st.get('label', '平')}｜近勢 {trail}｜硬訊號近{HARD_WINDOW_D}d {hard_n} 筆",
            (u, 0.4 + 0.2 * min(1.0, hard_n / 3.0), 0.0), today, d1))
        # facet 2：二階 A 軌跡——自主行動久滯 → S 升（該想起自轉了）
        la = cur.get("last_a") or {}
        d2 = _days_since(la.get("ts"), today)
        s2 = min(1.0, (d2 if d2 is not None else AGENCY_STALL_D) / AGENCY_STALL_D) * 0.7
        entries.append(_entry(
            "agency-trace", ".claude/state/attention-trace.log",
            f"二階 A 軌跡：最近自主行動 {la.get('event', '無')}@{str(la.get('ts', '?'))[:16]}",
            (0.0, 0.35, s2), today, d2))
        # facet 3：權重演進——rank-weights 久未回流 → S 升
        d3 = _days_since(cur.get("rank_updated"), today)
        s3 = min(1.0, (d3 if d3 is not None else RANK_STALL_D) / RANK_STALL_D) * 0.5
        entries.append(_entry(
            "rank-weights", ".ai-core/rank-weights.json",
            f"權重演進：event_count={cur.get('rank_event_count', 0)}｜updated {cur.get('rank_updated', '?')}",
            (0.0, 0.3, s3), today, d3))
        return entries
    except Exception:
        return []


if __name__ == "__main__":
    for e in build_entries():
        print(json.dumps(e, ensure_ascii=False))
