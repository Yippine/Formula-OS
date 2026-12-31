#!/usr/bin/env python3
"""depth_engine — 全實體認知足跡 depth[o] 的單一動力學源（Depth Engine，M01'）

定義：實體 access 事件流 → depth[entity]；Store＝.ai-core/self/DEPTH.json {entity_id: {depth, floor, n_consol, last_access, access_count, updated}}。
規則：
  R1 depth 動力學＝κ 增益（過 spacing 閥）＋ 180d 半衰期衰減 ＋ floor＝h(n_consol) 永不歸零
  R2 spacing 閥：now − last_access > τ 才算一次強化
  R3 emotion fam := depth["user"]（view，emotion-contract §1）
  R4 單寫權收束（S2-1'）：report／revive 只 append access-log.jsonl，不直寫 DEPTH；聚合結算由持鎖者 h7 消化（emit／apply 拆分）；insight 為持鎖消費直寫
  R5 fail-silent：被 hooks import 時任何異常不得阻斷
架構：被 h7／h9／h5／memory_consolidate／recall_engine／emotion_state import；讀寫 DEPTH.json、access-log.jsonl；CLI：settle（全實體衰減結算，冪等）｜reinforce '<json list>'（h7 消化 access-log 用）｜report '<json list>'（H5 自報，source=self-report）｜get <id>｜revive <id> [source]（S6 復活，archived:true）｜insight <id> '<sources>'（洞見播種：level=max(來源 level)+1、depth seed=max(來源 depth)）；test=無（無專屬測試檔）
流程：δ = access 事件 → spacing 閥(R2) → κ 增益 ⊕ 衰減 → max(depth, floor) → 寫 DEPTH.json
"""
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import aicore_paths
import persona_paths
SELF_DIR = persona_paths.self_path(aicore_paths.resolve_aicore_root(), )
DEPTH_P = SELF_DIR / "DEPTH.json"
ACCESS_LOG_P = aicore_paths.resolve_state_dir() / "access-log.jsonl"

KAPPA = 0.05                      # 單次有效強化增益（與情感層 fam 同源）
HL_DEPTH_D = 180.0                # 半衰期 180d（衰向 floor 非零）
TAU_SPACING_S = 30 * 60           # spacing 閥：30min 內重複 access 不加深
FLOOR_PER_CONSOL = 0.05           # floor = min(0.6, 0.05·n_consol)
FLOOR_CAP = 0.6
INIT_DEPTH = 0.05                 # S1 誕生初始強度（首次被觸及）


def _now():
    return datetime.now().astimezone()


def _load():
    try:
        return json.loads(DEPTH_P.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(d):
    try:
        SELF_DIR.mkdir(exist_ok=True)
        DEPTH_P.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def _decay(entry, now):
    """衰減——豁免窗期間（revive 後 7 天）跳過此實體，維持復活強度。"""
    try:
        exempt_str = entry.get("revive_exempt_until", "")
        if exempt_str:
            exempt_until = datetime.fromisoformat(exempt_str)
            if now < exempt_until:
                # 豁免窗內：只更新 updated，不衰減
                entry["updated"] = now.isoformat(timespec="seconds")
                return entry
    except (ValueError, TypeError):
        pass
    try:
        last = datetime.fromisoformat(entry.get("updated", ""))
        dt = max(0.0, (now - last).total_seconds())
    except ValueError:
        dt = 0.0
    f = math.exp(-math.log(2) * dt / (HL_DEPTH_D * 86400))
    floor = entry.get("floor", 0.0)
    entry["depth"] = round(floor + (entry.get("depth", 0.0) - floor) * f, 4)
    entry["updated"] = now.isoformat(timespec="seconds")
    return entry


def settle():
    now = _now()
    store = _load()
    for entry in store.values():
        _decay(entry, now)
    _save(store)
    return store


def _reinforce_one(store, eid, ts, now, source="access"):
    e = store.get(eid) or {"depth": 0.0, "floor": 0.0, "n_consol": 0,
                           "last_access": "", "access_count": 0,
                           "updated": now.isoformat(timespec="seconds")}
    _decay(e, now)
    if e["depth"] == 0.0 and e["access_count"] == 0:
        e["depth"] = INIT_DEPTH                       # S1 誕生初始強度
    # spacing 閥：跨間隔的再訪才加深（同鏈讀取只更新 last_access 不增益）
    spaced = True
    try:
        last = datetime.fromisoformat(e.get("last_access", ""))
        spaced = (datetime.fromisoformat(ts) - last).total_seconds() > TAU_SPACING_S
    except ValueError:
        pass
    if spaced:
        e["depth"] = round(min(1.0, e["depth"] + KAPPA * (1 - e["depth"])), 4)
        e["access_count"] = e.get("access_count", 0) + 1
    e["last_access"] = ts
    e["last_source"] = source
    store[eid] = e
    return spaced


def reinforce(events, source="access"):
    """events = [{"id": "...", "ts": iso}, ...]；回傳 (applied, gated)"""
    now = _now()
    store = _load()
    applied = gated = 0
    for ev in events:
        eid = ev.get("id", "")
        if not eid:
            continue
        if _reinforce_one(store, eid, ev.get("ts", now.isoformat(timespec="seconds")), now,
                          source=ev.get("source", source)):
            applied += 1
        else:
            gated += 1
    _save(store)
    return applied, gated


def consolidate(eid):
    """里程碑沉澱：n_consol++ → floor 抬升（M03' 消費；emotion 層 user 里程碑同步呼叫）"""
    now = _now()
    store = _load()
    e = store.get(eid) or {"depth": INIT_DEPTH, "floor": 0.0, "n_consol": 0,
                           "last_access": "", "access_count": 0,
                           "updated": now.isoformat(timespec="seconds")}
    e["n_consol"] = e.get("n_consol", 0) + 1
    e["floor"] = round(min(FLOOR_CAP, FLOOR_PER_CONSOL * e["n_consol"]), 4)
    store[eid] = _decay(e, now)
    _save(store)
    return e


def get(eid, default=0.0):
    e = _load().get(eid)
    return e.get("depth", default) if e else default


def seed_insight(eid, source_ids):
    """P1-#5 洞見播種（i09 260705）：reflection 洞見落檔後建立反思樹層級。
    level = max(來源 level)+1（觀察=0；洞見可再被反思）；
    depth seed = max(來源 depth)（至少 INIT_DEPTH），之後走正常增益/衰減動力學。"""
    now = _now()
    store = _load()
    max_level = 0
    max_depth = INIT_DEPTH
    sources = [s for s in (source_ids or []) if s]
    for sid in sources:
        se = store.get(sid) or {}
        max_level = max(max_level, se.get("level", 0))
        max_depth = max(max_depth, se.get("depth", 0.0))
    e = store.get(eid) or {"depth": 0.0, "floor": 0.0, "n_consol": 0,
                           "last_access": "", "access_count": 0,
                           "updated": now.isoformat(timespec="seconds")}
    e["depth"] = round(max(e.get("depth", 0.0), max_depth), 4)
    e["level"] = max_level + 1
    e["insight_sources"] = sources
    e["last_source"] = "reflection"
    e["last_access"] = now.isoformat(timespec="seconds")
    e["updated"] = now.isoformat(timespec="seconds")
    store[eid] = e
    _save(store)
    return e


REVIVE_EXEMPT_DAYS = 7                # revive 後豁免衰減窗（天）


def revive(eid, source="read"):
    """S6 復活路徑：封存實體被喚起 → depth 回 floor（floor=0 時回 INIT_DEPTH）。
    source 抽象介面："read"（預設）| "cue"（具身位置觸發）| "semantic"（語意相似喚起）。
    副作用：
      - 標記 revived_at（ISO 時間戳）
      - 豁免窗 7 天：revive 後 _decay 跳過此實體（revive_exempt_until 欄；見 _decay 豁免邏輯）
    """
    from datetime import timedelta
    now = _now()
    store = _load()
    e = store.get(eid) or {"depth": 0.0, "floor": 0.0, "n_consol": 0,
                           "last_access": "", "access_count": 0,
                           "updated": now.isoformat(timespec="seconds")}
    floor = e.get("floor", 0.0)
    # 回 floor；floor=0 時回 INIT_DEPTH（避免歸零後毫無存在感）
    target = floor if floor > 0 else INIT_DEPTH
    e["depth"] = round(target, 4)
    e["revived_at"] = now.isoformat(timespec="seconds")
    e["last_source"] = source
    # 豁免窗：revive 後 REVIVE_EXEMPT_DAYS 天內 _decay 跳過
    exempt_until = now + timedelta(days=REVIVE_EXEMPT_DAYS)
    e["revive_exempt_until"] = exempt_until.isoformat(timespec="seconds")
    e["updated"] = now.isoformat(timespec="seconds")
    store[eid] = e
    _save(store)
    return e


def emit_access(entries):
    """S2-1' 貢獻端：append access-log（無鎖並發，任何 session 可呼叫），不直寫 DEPTH。
    聚合結算由持鎖者 h7 消化（archived:true 走 revive 分流，其餘 reinforce）。"""
    try:
        ACCESS_LOG_P.parent.mkdir(exist_ok=True)
        with open(ACCESS_LOG_P, "a", encoding="utf-8") as f:
            for e in entries:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        return len(entries)
    except Exception:
        return 0


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "settle"
    if cmd == "settle":
        print(json.dumps({"entities": len(settle())}))
    elif cmd == "reinforce":
        a, g = reinforce(json.loads(sys.argv[2]))
        print(json.dumps({"applied": a, "spacing_gated": g}))
    elif cmd == "report":  # H5 自報通道（S2-1'：emit-only，h7 持鎖消化）
        now = _now().isoformat(timespec="seconds")
        ids = json.loads(sys.argv[2])
        n = emit_access([{"id": i, "ts": now, "source": "self-report"} for i in ids])
        print(json.dumps({"emitted": n, "source": "self-report"}))
    elif cmd == "consolidate":
        print(json.dumps(consolidate(sys.argv[2]), ensure_ascii=False))
    elif cmd == "get":
        print(get(sys.argv[2]))
    elif cmd == "revive":  # S2-1'：emit-only（archived:true → h7 revive 分流）
        src = sys.argv[3] if len(sys.argv) > 3 else "read"
        now = _now().isoformat(timespec="seconds")
        n = emit_access([{"id": sys.argv[2], "ts": now, "archived": True, "source": src}])
        print(json.dumps({"emitted": n, "id": sys.argv[2], "source": src}))
    elif cmd == "insight":  # P1-#5 洞見播種（持鎖消費直寫同 consolidate）
        sources = json.loads(sys.argv[3]) if len(sys.argv) > 3 else []
        print(json.dumps(seed_insight(sys.argv[2], sources), ensure_ascii=False))


if __name__ == "__main__":
    main()
