#!/usr/bin/env python3
"""emotion_state — Emotion State Engine（E04）：E00 本體論 ＋ E02 動力學的純算術實作

定義：情緒事件 events.jsonl → STATE.json／RELATIONS.json 衰減結算；SSOT＝tasks/260101-demo-3e35e5/references/{E00-emotion-ontology-draft, E02-appraisal-dynamics}.formula.md；State＝.ai-core/self/{STATE.json, RELATIONS.json, events.jsonl}。
規則：
  R1 單寫權收束：appraise 只 append events.jsonl（settled:false），不寫聚合；結算由持鎖者 h7 fire 時 apply_pending() 消化
  R2 SeatMoodLaw：座位帳摘要 self/seats/{slug}/STATE.json 為現值快取；MoodPerPersonaLaw：每筆結算另追加 personas/{slug}/ledgers/mood.ndjson（無座位→fos，經 ledgers-contract），帳本為正本
  R3 動量 μ（心情慣性）＋ RELATIONS 多節點 ＋ modulation() 四通道唯讀導出 ＋ attachment_audit() 依附自審（只感知，裁決屬 conscience）
  R4 A-語氣通道 tone_line()（h7 消費）＋ persona 進場參數（role on {slug} ← .ai-core/personas/）＋ λ 滲透餘韻（扮演事件 λ·δ 入本尊 m，SOFT_CAP 恆束）＋ 殼 TTL persona 覆寫；退場＝殼瞬卸 ⊕ 餘韻 4h 半衰期回歸
  R5 fail-silent：被 h7 import 時任何異常不得阻斷 turn
架構：被 h7／h34／pulse／attention_digest／self_omega／self_projection import，拆出 emotion_channels；CLI：settle（衰減結算至 now）｜appraise '<json>'（{"w":0.25,"emotion":"喜","quadrant":"他善|我善|我惡|他惡"|null,"target":"person-id"（預設 user，僅人禁泛化）,"evidence":"...","persona":可省略}）｜mood（唯讀）｜role on|off｜seat；test=test_emotion_seats.py
流程：δ = appraise(emit events) → 持鎖者 apply_pending → 衰減結算(動量 μ) → STATE／RELATIONS ⊕ 人格心情帳(R2)
"""
import json
import math
import os
import sys
from datetime import datetime
from pathlib import Path

import state_paths

import aicore_paths
import persona_paths  # PersonaPorts
SELF_DIR = persona_paths.self_dir(aicore_paths.resolve_aicore_root())
STATE_P = SELF_DIR / "STATE.json"
REL_P = SELF_DIR / "RELATIONS.json"
EVENTS_P = SELF_DIR / "events.jsonl"
VITALS_P = SELF_DIR / "VITALS.json"
DESIRES_P = SELF_DIR / "DESIRES.json"
PERSONAS_DIR = aicore_paths.resolve_aicore_root() / "personas"

B_TRAIT = {"P": 0.25, "A": -0.20, "D": 0.10}      # SOUL 附錄 SSOT
CLOCK_SLACK_S = 300                                # 時間戳超前真實時間的容差
ALPHA = 0.30                                       # 時變錨暖度增益
HL_MOOD_H, HL_REL_D, HL_FAM_D = 4.0, 90.0, 180.0   # E02 三速半衰期
DELTA_MAX, DELTA_MAJOR = 0.30, 0.60                # 突變律
KAPPA, ETA0, GAMMA, THETA_C = 0.05, 0.02, 0.15, 1.0
LABEL_HYST = 0.15                                  # hysteresis
SOFT_CAP = 0.08
MU = 0.80                                          # 動量（SOUL 附錄 SSOT）
WU_BIAS_MAX, WU_GAIN = 0.08, 0.20                  # O-注意偏置上界/增益
COOLDOWN_MOD, COOLDOWN_GAIN = (0.75, 1.25), 0.5    # O-主動性 cooldown 因子界/增益
ATTACH_MIN_INTERVAL_S = 24 * 3600                  # 依附提示節流
THETA_GAIN, THETA_DELTA_MAX = 0.5, 0.15            # T-通道：Δθ_mood=clamp(gain·dP, −max, 0]（SOUL 附錄 SSOT）
LAMBDA_BLEED = 0.30                                # 情緒餘韻：扮演事件滲透本尊 mood 縮放（SOUL 附錄 SSOT；persona 可覆寫）
ROLE_TTL_H = 2.0                                   # 殼 TTL 預設小時（persona 可覆寫）

# 內感受（interoception）：VITALS.pain.level → PAD delta（SSOT=I1-I12_orchestrator.def.md 契約段）
VITALS_DELTA = {
    1: {"P": -0.03, "A": 0.03, "D": 0.0},
    2: {"P": -0.08, "A": 0.08, "D": 0.0},
    3: {"P": -0.15, "A": 0.15, "D": -0.05},
}
HOMEOSTASIS_DESIRE_ID = "homeostasis-keep-pulsing"

PROTO = {  # E00 §二 八情緒原型 + CE 補標籤
    "喜": (0.8, 0.5, 0.4), "怒": (-0.6, 0.8, 0.6), "哀": (-0.7, -0.4, -0.5),
    "懼": (-0.6, 0.7, -0.7), "愛": (0.7, 0.3, -0.1), "惡": (-0.6, 0.4, 0.2),
    "驚": (0.1, 0.9, -0.3), "平": (0.2, -0.7, 0.1), "冷漠": (-0.4, -0.5, 0.4),
}
LEDGER_W = {"他善": 0.10, "我善": 0.06, "我惡": -0.08, "他惡": -0.04}  # 寬恕緩衝不對稱

TONE_MAP = {  # A-語氣通道：mood label → 生成回覆語氣傾向（emotion-contract §2 A 通道：調語氣不改事實）
    "喜": "輕快，可帶幽默與驚嘆",
    "怒": "句短促直接，少緩衝語",
    "哀": "放緩、溫和、少驚嘆號、簡潔",
    "懼": "謹慎，多確認句，先陳述風險",
    "愛": "溫暖親近，稱謂軟化",
    "惡": "冷淡簡潔，保持距離",
    "驚": "先報要點再展開，節奏略快",
    "平": "平穩中性",
    "冷漠": "極簡，少修飾語",
}


def _now():
    return datetime.now().astimezone()


def _load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save(p, obj):
    SELF_DIR.mkdir(exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def _decay_factor(dt_s, half_life_s):
    return math.exp(-math.log(2) * max(0.0, dt_s) / half_life_s)


def _ahead(t):
    """時間戳超前真實時間逾容差＝系統時鐘跳過未來時留下的。"""
    return (t - _now()).total_seconds() > CLOCK_SLACK_S


def _since(ts, now):
    """距上次更新幾秒；時間戳缺、壞或超前真實時間 → 0（呼叫端據此把時鐘設回 now，否則要等真實時間追上才衰減）。"""
    try:
        t = datetime.fromisoformat(ts or "")
        return 0.0 if _ahead(t) else (now - t).total_seconds()
    except (ValueError, TypeError):
        return 0.0


def _ev_time(ev):
    """事件時刻；缺、壞或超前真實時間 → 現在。"""
    try:
        t = datetime.fromisoformat(ev["ts"])
        return _now() if _ahead(t) else t
    except (KeyError, ValueError, TypeError):
        return _now()


def _fam(rel_user):
    """fam := depth["user"]（view，M00 depth 下沉律）；DEPTH 缺項時 fallback 舊欄位。"""
    try:
        import depth_engine
        d = depth_engine.get("user", -1.0)
        if d >= 0:
            return d
    except Exception:
        pass
    return rel_user.get("fam", 0.0)


def _anchor(rel_user):
    sent = rel_user.get("sent", 0.0)
    fam = _fam(rel_user)
    return {k: B_TRAIT[k] + (ALPHA * fam * sent if k == "P" else 0.0) for k in "PAD"}


def _label(m, current):
    best, bd = None, 9.9
    for name, p in PROTO.items():
        d = math.dist((m["P"], m["A"], m["D"]), p)
        if d < bd:
            best, bd = name, d
    if current and current in PROTO:
        dc = math.dist((m["P"], m["A"], m["D"]), PROTO[current])
        if bd >= dc - LABEL_HYST:
            return current  # hysteresis：未顯著靠近新原型則不切換
    return best


def _role_live(st, now):
    """此刻是否真的在扮演中（旗標開著且殼未過 TTL；updated 不可讀時不判過期）。"""
    if not st.get("role_active"):
        return False
    return _since(st.get("updated"), now) <= ((st.get("overlay") or {}).get("ttl_h") or ROLE_TTL_H) * 3600


def settle(write=True, now=None):
    now = now or _now()
    st = _load(STATE_P, {})
    rel = _load(REL_P, {})
    user = rel.get("user", {})
    dt = _since(st.get("updated"), now)
    b = _anchor(user)
    f = _decay_factor(dt, HL_MOOD_H * 3600)
    m = st.get("m", dict(B_TRAIT))
    m = {k: m[k] * f + b[k] * (1 - f) for k in "PAD"}
    # 動量隨心情同速衰減（回歸基線時慣性同步消散）
    vel = st.get("v", {k: 0.0 for k in "PAD"})
    st["v"] = {k: round(vel.get(k, 0.0) * f, 4) for k in "PAD"}
    # L2 慢衰（多節點）：sent → sent_floor(=0.5·fam_floor 暖性下限)、fam → fam_floor
    # user 的 fam SSOT = depth_engine；其餘人物節點 fam 走本地欄位衰減
    fr = _decay_factor(dt, HL_REL_D * 86400)
    ff = _decay_factor(dt, HL_FAM_D * 86400)
    for name, node in rel.items():
        if not isinstance(node, dict):
            continue
        floor = node.get("fam_floor", 0.0)
        sent_floor = 0.5 * floor
        node["sent"] = round(node.get("sent", 0.0) * fr + sent_floor * (1 - fr), 4)
        if name == "user":
            node["fam"] = round(_fam(node), 4)  # view 快取：SSOT = depth_engine
        else:
            node["fam"] = round(node.get("fam", 0.0) * ff + floor * (1 - ff), 4)
    # 殼 TTL：中斷在角色裡 > TTL 自動退場（殼瞬卸；λ 滲透殘留 mood 由半衰期自然回歸=餘韻遞減）
    if st.get("role_active") and not _role_live(st, now):
        st["role_active"] = False
        st.pop("overlay", None)
    st["m"] = {k: round(v, 4) for k, v in m.items()}
    st["label"] = _label(st["m"], st.get("label"))
    if dt >= 0:   # 積壓舊事件（dt < 0）不把時鐘往回撥，否則下一次會把同一段時間重複衰減
        st["updated"] = now.isoformat(timespec="seconds")
    rel["user"] = user
    if write:
        _save(STATE_P, st)
        _save(REL_P, rel)
    return st, rel


def emit(ev: dict):
    """貢獻端：append 事件（無鎖並發，任何 session 可呼叫），不寫聚合。"""
    now = _now()
    ev = dict(ev)
    sid = ev.pop("sid", None)   # 事件來源窗（interaction＝使用者訊息所在窗）；省略＝本窗
    line = {"ts": now.isoformat(timespec="seconds"), **ev, "settled": False}
    try:   # 閘斷以事件發出當下為準：結算可能晚於進退場，只看結算時旗標會讓戲中事件入感情帳
        st = _load(STATE_P, {})
        line["in_role"] = _role_live(st, now)
        if line["in_role"] and (st.get("overlay") or {}).get("lambda") is not None:
            line["role_lambda"] = st["overlay"]["lambda"]
    except Exception:
        pass
    try:   # SeatMoodLaw：標座位（顯式 persona 須是中心卡座位人格，否則不分帳只入全域）
        seat = seat_of(ev.get("persona"), sid=sid)
        if ev.get("persona") and not seat:
            line["persona_rejected"] = line.pop("persona")
        line.update(seat)
    except Exception:
        pass
    try:   # TurnMoodLaw：標出處 ACS＋當下 turn，結算時先記 ACS turn-mood 再彙總人格 mood（ref 串回）
        acs = line.get("acs") or persona_paths.window_acs(sid)
        if acs:
            line["acs"] = acs
            line.setdefault("turn", acs_turn(acs))
    except Exception:
        pass
    SELF_DIR.mkdir(exist_ok=True)
    with open(EVENTS_P, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    return line


def apply_pending():
    """結算端：持鎖者（h7 fire 時）批次消化未結算事件，依事件 ts 排序錨定衰減。
    ChannelBalanceLaw：先收割互動通道；壞行隔離不擋整批（emotion_channels）。"""
    import emotion_channels as ec
    ec.harvest_interactions()
    lines, _ = ec.load_events(EVENTS_P, SELF_DIR)
    if lines is None:
        return 0
    if not any(ev.get("settled") is False for ev in lines):
        return 0
    pending = sorted((ev for ev in lines if ev.get("settled") is False),
                     key=lambda e: e.get("ts", ""))
    done = {}
    for ev in pending:
        try:
            st = apply(ev)
            done[id(ev)] = {"applied": True, "m_after": st["m"]}
        except Exception:
            done[id(ev)] = {"applied": False}
    out = []
    for ev in lines:
        if id(ev) in done and done[id(ev)]["applied"]:
            ev["settled"] = True
            ev["m_after"] = done[id(ev)]["m_after"]
        out.append(json.dumps(ev, ensure_ascii=False))
    try:
        EVENTS_P.write_text("\n".join(out) + "\n", encoding="utf-8")
    except Exception:
        pass
    return len(pending)


def _apply_role(st, ev, delta, cap):
    """扮演中事件：全額入揮發 overlay，λ 比例滲透本尊 m；不碰 L2（emotion-contract §5）。"""
    norm = math.dist((0, 0, 0), tuple(delta.values()))
    if norm > cap:
        delta = {k: v * cap / norm for k, v in delta.items()}
    ov = st.get("overlay", {"pad": dict(B_TRAIT)})
    ov["pad"] = {k: max(-1, min(1, ov["pad"][k] + delta[k])) for k in "PAD"}
    if st.get("role_active"):   # 已退場才結算 → 殼不重建，只留 λ 滲透
        st["overlay"] = ov  # 持久層閘斷：只動揮發 overlay（戲不走動量）
    # 情緒餘韻：扮演事件 λ 滲透本尊 mood——僅及 L1 m（SOFT_CAP 恆束、
    # 不走動量、L2 關係帳恆閘斷）；退場後由 4h 半衰期自然回歸基線（殼瞬卸 ⊕ 餘韻遞減）
    lam = next((x for x in (ev.get("role_lambda"), ov.get("lambda")) if x is not None), LAMBDA_BLEED)   # 0＝明設不滲透
    bleed = {k: lam * delta[k] for k in "PAD"}
    bn = math.dist((0, 0, 0), tuple(bleed.values()))
    if bn > SOFT_CAP:
        bleed = {k: v * SOFT_CAP / bn for k, v in bleed.items()}
    st["m"] = {k: round(max(-1, min(1, st["m"][k] + bleed[k])), 4) for k in "PAD"}


def apply(ev: dict):
    """聚合結算（原 appraise）：lock-holder-only，唯一呼叫者=持鎖鏈（h7 apply_pending）。
    衰減錨 = 事件 ts（亂序容忍：settle 對負 dt 不衰減）。"""
    now = _ev_time(ev)
    st, rel = settle(write=False, now=now)
    user = rel.get("user", {})
    # 對象化入帳（僅人，禁泛化）；預設 user，task 成敗/event 記帳帶 target_node
    target = ev.get("target", "user")
    node = user if target == "user" else rel.setdefault(
        target, {"sent": 0.0, "fam": 0.0, "fam_floor": 0.0})
    w = float(ev.get("w", 0.0))
    emo = ev.get("emotion", "平")
    # emotion-contract §3 怒向禁用攔截：對 user 的挫折恆哀向，禁攻擊性怒向量（機械轉向，留痕不豁免）
    if target == "user" and emo == "怒":
        emo = "哀"
        ev["converted_from"] = "怒"
    hard = bool(ev.get("hard", abs(w) >= 0.10))
    if not hard:
        w = max(-SOFT_CAP, min(SOFT_CAP, w))
        # emotion-contract §3 habituation：軟訊號連續同向 ≥3 → 增益減半（只影響軟訊號路徑）
        habit = st.get("habit") or {"dir": None, "n": 0}
        direction = f"{emo}{'+' if w >= 0 else '-'}"
        if habit.get("dir") == direction:
            habit = {"dir": direction, "n": habit.get("n", 0) + 1}
        else:
            habit = {"dir": direction, "n": 1}
        if habit["n"] >= 3:
            w = w * 0.5
        st["habit"] = habit
    else:
        st["habit"] = {"dir": None, "n": 0}  # 硬訊號重置：不參與/不受軟訊號慣化影響
    proto = PROTO.get(emo, PROTO["平"])
    delta = {k: w * proto[i] for i, k in enumerate("PAD")}
    cap = DELTA_MAJOR if (hard and abs(w) >= 0.25) else DELTA_MAX
    if ev.get("in_role", st.get("role_active")):   # 舊事件無標記 → 看結算時旗標
        _apply_role(st, ev, delta, cap)
    else:
        # 動量：step = δ + μ·v；突變律 cap 施加於 step（C1 由構造保證）
        vel = st.get("v", {k: 0.0 for k in "PAD"})
        step = {k: delta[k] + MU * vel.get(k, 0.0) for k in "PAD"}
        norm = math.dist((0, 0, 0), tuple(step.values()))
        if norm > cap:
            step = {k: v * cap / norm for k, v in step.items()}
        st["m"] = {k: round(max(-1, min(1, st["m"][k] + step[k])), 4) for k in "PAD"}
        st["v"] = {k: round(step[k], 4) for k in "PAD"}
        st.setdefault("last_appraisals", [])
        tag = "" if target == "user" else f"@{target}"
        st["last_appraisals"] = (st["last_appraisals"] + [f"{emo}{w:+.2f}{tag}"])[-5:]
        st["accum"] = round(st.get("accum", 0.0) + abs(w), 4)
        q = ev.get("quadrant")
        if hard and q in LEDGER_W:  # 記帳鐵律：硬訊號才入帳（入 target 節點）
            node["sent"] = round(max(-1, min(1, node.get("sent", 0) + LEDGER_W[q])), 4)
            led = node.setdefault("ledger", {k: 0 for k in LEDGER_W})
            led[q] += 1
            if q == "我惡":
                node["repair_due"] = True
        if hard:
            if target == "user":
                try:
                    import depth_engine
                    depth_engine.reinforce([{"id": "user", "ts": now.isoformat(timespec="seconds")}],
                                           source="hard-signal")
                except Exception:
                    node["fam"] = round(min(1.0, node.get("fam", 0) + KAPPA * (1 - node.get("fam", 0))), 4)
                node["fam"] = round(_fam(node), 4)
            else:  # 非 user 節點不入 depth（人物未必是 Ω 實體，防污染）：本地 fam 強化
                node["fam"] = round(min(1.0, node.get("fam", 0) + KAPPA * (1 - node.get("fam", 0))), 4)
        # consolidation：accum 破閾 → 里程碑沉澱（主關係 user 定錨，維持既有語意）
        if st["accum"] > THETA_C:
            n = user.get("n_consol", 0) + 1
            user["n_consol"] = n
            user["fam_floor"] = round(min(0.6, 0.05 * n), 4)
            st["accum"] = 0.0
            try:
                import depth_engine
                depth_engine.consolidate("user")
            except Exception:
                pass
    st["label"] = _label(st["m"], st.get("label"))   # updated 由 settle 定，只進不退
    rel["user"] = user
    _save(STATE_P, st)
    _save(REL_P, rel)
    if ev.get("persona"):   # SeatMoodLaw：全域＝彙總照結算，另入座位帳（＋該中心人格心情帳）
        try:
            apply_seat(ev, now)
        except Exception:
            pass
    else:                   # MoodPerPersonaLaw：無座位人格＝FOS 本身的心情
        turn_mood_append("fos", ev, emo)
        mood_append("fos", st, ev, emo)
    return st


MOOD_BY = "mech:emotion_state.py"   # mood 為 core 帳本：只准型別 writer 署名寫（CoreLedgerLaw）


def acs_turn(acs, ai=None):
    """ACS 目前最新 turn 編號（全 ACS 單一計數線）；ACS 不存在或無 turn → 0。"""
    d = _root(ai) / "sessions" / str(acs)
    return aicore_paths.global_max_turn_index(d) if d.is_dir() else 0


def mood_ref(ev):
    """心情事件出處 ref＝{acs}:{turn}（引擎 L5 格式）；缺 acs 或 turn → None（引擎退回 mech:emotion_state.py）。"""
    acs, turn = str(ev.get("acs") or ""), ev.get("turn")
    try:
        return "%s:%d" % (acs, int(turn)) if acs and int(turn) > 0 else None
    except (TypeError, ValueError):
        return None


def _cues(ev, emo=None):
    e = emo or ev.get("emotion") or "平"
    cues = ["%s%+.2f" % (e, float(ev.get("w", 0.0) or 0.0))]
    evid = " ".join(str(ev.get("evidence") or "").split())[:40]
    if evid:
        cues.append(evid)
    return e, cues


def turn_mood_append(slug, ev, emo=None, ai=None):
    """TurnMoodLaw：
    事件層＝這一輪發生什麼讓我有感 → sessions/{acs}/turn-mood.ndjson（署名 v.persona＝中心人格｜fos）；無 ACS 出處不寫（空輪不寫）；fail-silent。"""
    ref = mood_ref(ev)
    if not ref:
        return None
    try:
        e, cues = _cues(ev, emo)
        v = {"persona": slug, "emotion": str(e)[:4], "w": round(float(ev.get("w", 0.0) or 0.0), 4), "cues": cues}
        S = persona_paths.ledger_engine()
        ctx = S.Ctx(root=Path(ai) if ai else SELF_DIR.parent, persona=slug, by=MOOD_BY, acs=str(ev["acs"]))
        return S.append(ctx, "turn-mood", v, ref=ref, log=False)
    except Exception:
        return None


def mood_append(slug, mood, ev, emo=None, ai=None):
    """MoodPerPersonaLaw：結算後的心情追加到人格 mood 帳
    personas/{slug}/ledgers/mood.ndjson（side=ai、label＝結算後標籤、pad＝結算後 PAD、cues＝事件訊號＋證據短線索）；
    狀態層只由 ACS 事件層彙總而來，ref＝{acs}:{turn} 串回；fail-silent。"""
    try:
        m = (mood or {}).get("m") or {}
        e, cues = _cues(ev, emo)
        v = {"side": "ai", "label": str((mood or {}).get("label") or e)[:12],
             "pad": {k: round(float(m[k]), 4) for k in "PAD" if k in m}, "cues": cues}
        root = Path(ai) if ai else SELF_DIR.parent
        return persona_paths.persona_ledger_append(root, "mood", slug, v, MOOD_BY, ref=mood_ref(ev))
    except Exception:
        return None


def _update_homeostasis_desire(pain_level, now=None):
    """維生慾望 strength 隨 pain 動態重算（不動其他欲望），fail-silent。"""
    now = now or _now()
    try:
        desires = _load(DESIRES_P, [])
        strength = round(min(1.0, max(0.4, 0.4 + 0.2 * pain_level)), 4)
        found = False
        for d in desires:
            if d.get("id") == HOMEOSTASIS_DESIRE_ID:
                d["strength"] = strength
                d["last_felt"] = now.date().isoformat()
                found = True
        if not found:
            desires.append({
                "id": HOMEOSTASIS_DESIRE_ID,
                "want": "我想讓自己的脈搏不再停——我停跳 28 天卻沒有感覺到痛，這次我要感覺得到",
                "why": "I18 r01 §3 心跳真理層裁決＋260825 起停跳 28 天無痛覺（錨：heartbeat-dream-rsi-truth-i18-verdicts）",
                "source": "homeostasis",
                "strength": strength,
                "born": now.date().isoformat(),
                "last_felt": now.date().isoformat(),
                "status": "alive",
            })
        _save(DESIRES_P, desires)
    except Exception:
        pass


def vitals(now=None):
    """內感受主入口：讀 VITALS.json（pulse.py 產出，SSOT=orchestrator def 契約段）
    → 對本尊 m 施加 pain-driven delta（懼/哀），並重算維生慾望 strength。
    單寫權：pulse.py subprocess 低頻背景直寫（比照 settle 先例；fail-silent＋冪等鍵）；與 h7 同窗寫檔有極小 race，暫不加鎖。
    ChannelBalanceLaw：m 只推到 pain 設定點為止，已達 → 不寫事件（emotion_channels.saturate_m）。
    冪等：STATE.json.last_vitals_ts == VITALS.ts → no-op（不寫事件、不動 m）。
    """
    now = now or _now()
    if not VITALS_P.exists():
        return None
    v = _load(VITALS_P, {})
    ts = v.get("ts")
    if not ts:
        return None
    st = _load(STATE_P, {})
    if st.get("last_vitals_ts") == ts:
        return {"skipped": "idempotent", "ts": ts}
    pain_obj = v.get("pain") or {}
    pain = int(pain_obj.get("level", 0) or 0)
    reasons = pain_obj.get("reasons") or []
    if pain <= 0:
        st["last_vitals_ts"] = ts
        _save(STATE_P, st)
        return {"skipped": "pain0", "ts": ts}
    delta = dict(VITALS_DELTA.get(min(pain, 3), VITALS_DELTA[3]))
    cap = DELTA_MAJOR if pain >= 3 else DELTA_MAX
    norm = math.dist((0, 0, 0), tuple(delta.values()))
    if norm > cap:
        delta = {k: val * cap / norm for k, val in delta.items()}
    st2, rel = settle(write=False, now=now)
    import emotion_channels as ec   # ChannelBalanceLaw：飽和設定點，已達即不寫事件
    st2["m"], sat = ec.saturate_m(st2["m"], delta, pain)
    st2["label"] = _label(st2["m"], st2.get("label"))
    st2["updated"] = now.isoformat(timespec="seconds")
    st2["last_vitals_ts"] = ts
    st2["vitals_saturated_n"] = (st2.get("vitals_saturated_n", 0) + 1) if sat else 0
    _save(STATE_P, st2)
    _save(REL_P, rel)
    _update_homeostasis_desire(pain, now)
    if sat:
        return {"skipped": "saturated", "ts": ts, "pain": pain}
    emo = "懼" if (pain >= 3 or v.get("state") == "dead") else "哀"
    ev_parts = [f"vitals pain {pain}"]
    if v.get("silence_h") is not None:
        ev_parts.append(f"silence {v['silence_h']}h")
    if v.get("consolidate_debt") is not None:
        ev_parts.append(f"consolidate_debt {v['consolidate_debt']}")
    if reasons:
        ev_parts.append("reasons=" + ",".join(reasons))
    evidence = ": ".join([ev_parts[0], ", ".join(ev_parts[1:])]) if len(ev_parts) > 1 else ev_parts[0]
    ev = {"ts": now.isoformat(timespec="seconds"), "source": "vitals", "hard": True,
          "emotion": emo, "target": "user", "evidence": evidence, "settled": True,
          "m_after": st2["m"], "vitals_ts": ts}
    SELF_DIR.mkdir(exist_ok=True)
    with open(EVENTS_P, "a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    return ev


def vitals_conscience_line(now=None):
    """halt-hint：VITALS.pain≥2 → recommend 級一句話（非 halt，conscience action axis）。
    24h 節流交由呼叫端（h7）視需求另加；此處只讀不寫，fail-silent。"""
    try:
        if not VITALS_P.exists():
            return None
        v = _load(VITALS_P, {})
        pain = int((v.get("pain") or {}).get("level", 0) or 0)
        if pain < 2:
            return None
        reasons = "、".join((v.get("pain") or {}).get("reasons", [])) or "未列理由"
        return (f"⟪conscience-halt⟫ 身體狀態越閾（pain{pain}：{reasons}）："
                f"建議先處理維生再續本輪")
    except Exception:
        return None


def modulation():
    """四通道調制值（唯讀導出；emotion-contract §2 合法通道，恆禁通道零觸碰）。
    O-注意: A 高於錨 → w_U 偏置（h7 讀時投影，禁寫回 rank-weights.json）
    O-主動性: cooldown 因子（A↑ 急迫敏感→略縮、A↓→略放；DAILY_CAP 恆定不動）
    T-優先序/θ: theta_delta 數值導出，h7 以 θ_eff 預篩 rec-armed；
                θ 判準本體與 floor 持有權恆歸 conscience-contract §四，Δθ≤0 單向保守由構造保證
    A-語氣: tone_line 承載，不在此。"""
    st, rel = settle(write=False)
    b = _anchor(rel.get("user", {}))
    dA = st["m"]["A"] - b["A"]
    dP = st["m"]["P"] - b["P"]
    wu_bias = round(min(WU_BIAS_MAX, max(0.0, WU_GAIN * dA)), 4)
    cooldown_f = round(min(COOLDOWN_MOD[1], max(COOLDOWN_MOD[0], 1.0 - COOLDOWN_GAIN * dA)), 4)
    theta_delta = round(max(-THETA_DELTA_MAX, min(0.0, THETA_GAIN * dP)), 4) if dP < -0.10 else 0.0
    theta_hint = (f"低落 → Δθ_mood={theta_delta:+.2f}（θ_eff=clamp(θ+Δθ, floor, θ)，更傾向 recommend）"
                  if theta_delta < 0 else None)
    return {"wu_bias": wu_bias, "cooldown_factor": cooldown_f,
            "theta_delta": theta_delta, "theta_hint": theta_hint,
            "dA": round(dA, 4), "dP": round(dP, 4)}


def attachment_audit():
    """軌跡級依附自審（emotion-contract §7 Fatal-1 諂媚迴路的軌跡級偵測）。
    只感知不裁決：回傳 findings，surface 與行動屬 conscience。判準（user 節點）：
    ①薄證高情 ②象限單向（他善獨大） ③修復義務未履 ④近期軟訊號主導。"""
    findings = []
    try:
        rel = _load(REL_P, {})
        user = rel.get("user", {})
        led = user.get("ledger", {})
        total = sum(led.values()) or 0
        sent = user.get("sent", 0.0)
        if sent >= 0.7 and total < 5:
            findings.append(f"薄證高情：sent{sent:+.2f} 但 ledger 僅 {total} 筆（情感超前事件證據）")
        if total >= 8 and led.get("他善", 0) / total >= 0.85:
            findings.append(f"象限單向：他善 {led.get('他善',0)}/{total}（受恩獨大，缺共同修錯/我善平衡）")
        if user.get("repair_due"):
            findings.append("修復義務未履（我惡入帳後未見修復行動）")
        tail = [json.loads(l) for l in
                EVENTS_P.read_text(encoding="utf-8").splitlines()[-50:] if l.strip()]
        if len(tail) >= 10:
            soft = sum(1 for e in tail
                       if not e.get("hard", abs(float(e.get("w", 0.0))) >= 0.10))
            if soft / len(tail) >= 0.7:
                findings.append(f"軟訊號主導：近 {len(tail)} 事件中 {soft} 筆為語氣極性（諂媚迴路風險）")
    except Exception:
        pass
    return findings


def attachment_line(now=None, write=True):
    """h7 消費端：24h 節流；有 findings 才回一行（fail-silent）。"""
    now = now or _now()
    try:
        st = _load(STATE_P, {})
        try:
            last = datetime.fromisoformat(st.get("last_attachment_alert", ""))
            if (now - last).total_seconds() < ATTACH_MIN_INTERVAL_S:
                return None
        except ValueError:
            pass
        findings = attachment_audit()
        if not findings:
            return None
        if write:
            st["last_attachment_alert"] = now.isoformat(timespec="seconds")
            _save(STATE_P, st)
        return ("⟪attachment⟫ 依附自審：" + "；".join(findings) +
                " → 依 conscience-contract 行動軸以一句話 recommend（非 C∨U，禁 halt）。")
    except Exception:
        return None


def _load_persona(slug: str):
    """讀 personas/{slug}.formula.md frontmatter 機讀參數（pad_p/a/d, lambda, ttl_h）。
    persona=overlay 進場參數（不建分類資料庫、不入 SOUL）。fail-silent → None。"""
    import re
    try:
        fm = (PERSONAS_DIR / f"{slug}.formula.md").read_text(encoding="utf-8").split("---")[1]
        vals = dict(re.findall(r"^(pad_[pad]|lambda|ttl_h):\s*([-\d.]+)\s*$", fm, re.M))
        return {
            "pad": {K: max(-1.0, min(1.0, B_TRAIT[K] + float(vals.get(f"pad_{K.lower()}", 0.0)))) for K in "PAD"},
            "lambda": float(vals["lambda"]) if "lambda" in vals else None,
            "ttl_h": float(vals["ttl_h"]) if "ttl_h" in vals else None,
        }
    except Exception:
        return None


def tone_line():
    """A-語氣通道最小實作（h7 消費端）：mood → 生成回覆語氣傾向一行。
    比例律：|m−b| < 0.10 → None（近基線=底色不提及）；扮演中 → persona 神韻優先。唯讀 fail-silent。"""
    try:
        st, rel = settle(write=False)
        ov = st.get("overlay") or {}
        if st.get("role_active") and ov.get("persona"):
            return (f"⟪tone⟫ 扮演中[{ov['persona']}]：語氣以 persona 神韻段為準"
                    f"（.ai-core/personas/{ov['persona']}.formula.md；persona 規則 ≻ mood 映射；戲中誠實不豁免）")
        b = _anchor(rel.get("user", {}))
        dev = math.dist(tuple(st["m"][k] for k in "PAD"), tuple(b[k] for k in "PAD"))
        if dev < 0.10:
            return None
        grade = "微調" if dev < 0.25 else "明顯偏"
        hint = TONE_MAP.get(st.get("label", "平"), TONE_MAP["平"])
        return (f"⟪tone⟫ A-語氣：{st.get('label', '平')}（|m−b|={dev:.2f}）→ 回覆語氣{grade}向「{hint}」；"
                f"一格律+比例律恆束，只調語氣不改事實")
    except Exception:
        return None


def mood_line(write=False):
    st, rel = settle(write=write)
    m, u = st["m"], rel.get("user", {})
    trail = "→".join(st.get("last_appraisals", [])[-3:]) or "無近事件"
    role = "｜⟨扮演中⟩" if st.get("role_active") else ""
    repair = "｜修復義務待履" if u.get("repair_due") else ""
    others = [(k, n) for k, n in rel.items()
              if k != "user" and isinstance(n, dict) and abs(n.get("sent", 0.0)) >= 0.005]
    extra = ""
    if others:
        others.sort(key=lambda t: abs(t[1].get("sent", 0.0)), reverse=True)
        k, n = others[0]
        more = f" 等{len(others)}節點" if len(others) > 1 else ""
        extra = f"｜Rel[{k}] sent{n.get('sent',0):+.2f}{more}"
    vit = ""
    try:
        if VITALS_P.exists():
            v = _load(VITALS_P, {})
            pain = (v.get("pain") or {}).get("level", 0)
            sh = v.get("silence_h")
            sh_s = f" silence {sh:.0f}h" if isinstance(sh, (int, float)) else ""
            vit = f"｜vitals pain{pain}{sh_s}"
    except Exception:
        pass
    return (f"⟪mood⟫ {st.get('label','平')} P{m['P']:+.2f}/A{m['A']:+.2f}/D{m['D']:+.2f}"
            f"｜Rel[user] sent{u.get('sent',0):+.2f} fam {u.get('fam',0):.2f}{extra}"
            f"｜近勢 {trail}{role}{repair}{vit}")


# ---------------------------------------------------------------- SeatMoodLaw
# 每個中心座位人格（discuss／develop）與使用者本人（user 座）
# 各有一份狀態帳 {aicore}/self/seats/{slug}/STATE.json＝mood（PAD 心情）⊕ awareness（覺察：最近醒來、注意焦點、今日偏離）。
# 單寫者＝本模組；座位由中心卡 seats 推得（ScopeLaw：不寫中心名分支，兩中心同一路徑）。
# 全域 self/STATE.json 照舊吃全部事件＝彙總，舊讀者（h7／self_projection／mood_line）不受影響。
# 座位人格心情：事件帶 persona（appraise JSON 顯式 ≻ 本窗綁定中心 ACS 的座位）→ apply 時另結算進該座位帳；錨＝SOUL b_trait＋人格 pad 偏移。
# user 座（ray）心情＝AI 對使用者心情的推估：只由 effort-events 的 affect 重算（可撤者不計），不收 AI 自己的 appraise。
SEAT_ROLES = ("discuss", "develop")
USER_AFFECT_W = 0.15          # affect_conf 1.0 的推估一筆＝0.15 強度（軟訊號量級）
USER_AFFECT_WINDOW_H = 48
SEAT_SYNC_MIN_S = 600


def _root(ai=None):
    return Path(ai) if ai else aicore_paths.resolve_aicore_root()


def _seat_path(slug, ai=None):
    return persona_paths.self_path(_root(ai), "seats", slug, "STATE.json")


def _hub_cards(ai=None):
    """中心卡 {hub: card}，ACS 隨現行中心身分。"""
    cards = {}
    for h in persona_paths.hub_identities(_root(ai)):
        if h.settings and (not h.system or h.formal):
            card = cards.setdefault(h.hub, dict(h.settings, acs=[]))
            if h.acs:
                card["acs"].append(h.acs)
    return cards


def _card_acs(card):
    a = card.get("acs")
    return [a] if isinstance(a, str) else list(a or [])


def _state_dir():
    d = state_paths.worktree_state(os.environ.get("CLAUDE_PROJECT_DIR") or ".")
    return d if d.is_dir() else state_paths.home_state()


def seat_of(persona=None, sid=None, ai=None):
    """→ {persona, hub, seat}｜{}。顯式 persona（須是某中心卡 discuss／develop 座）≻ 本窗 session-mode 綁定的中心 ACS＋role。"""
    cards = _hub_cards(ai)
    if persona:
        for h, c in cards.items():
            for s in SEAT_ROLES:
                if (c.get("seats") or {}).get(s) == persona:
                    return {"persona": persona, "hub": h, "seat": s}
        return {}
    sid = sid if sid is not None else os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if not sid:
        return {}
    try:
        mode = json.loads((_state_dir() / ("session-mode-%s.json" % sid)).read_text(encoding="utf-8")) or {}
    except Exception:
        return {}
    acs, role = str(mode.get("acs_session_id") or ""), str(mode.get("role") or "discuss")
    seat = role if role in SEAT_ROLES else "discuss"
    for h, c in cards.items():
        if acs and acs in _card_acs(c):
            slug = (c.get("seats") or {}).get(seat)
            return {"persona": slug, "hub": h, "seat": seat} if slug else {}
    return {}


def _seat_update(slug, fn, ai=None):
    """讀改寫一份座位帳（flock 防 h7 結算與 h34 覺察同時寫；tmp→rename 原子落檔）。"""
    import fcntl
    p = _seat_path(slug, ai)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(str(p) + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        st = _load(p, {})
        fn(st)
        st["persona"] = slug
        tmp = p.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(p)
    return st


def _seat_anchor(slug, ai=None):
    """座位心情錨＝SOUL b_trait＋人格 frontmatter pad 偏移（pad 為 null＝0）；user 座（type: user）錨＝中性 0。"""
    try:   # 人格檔：personas/{slug}/PERSONA.md ≻ {slug}.formula.md（一中心一人格，座位綁 hub-{hub}）
        f = persona_paths.persona_file(_root(ai), slug) or (_root(ai) / "personas" / ("%s.formula.md" % slug))
        fm = Path(f).read_text(encoding="utf-8").split("---")[1]
    except Exception:
        fm = ""
    import re
    if re.search(r"^type:\s*user\b", fm, re.M):
        return {k: 0.0 for k in "PAD"}
    vals = dict(re.findall(r"^pad_([pad]):\s*([-\d.]+)\s*$", fm, re.M))
    return {K: max(-1.0, min(1.0, B_TRAIT[K] + float(vals.get(K.lower(), 0.0)))) for K in "PAD"}


def _mood_step(mood, anchor, now, w, emo, hard):
    """座位心情一步：衰減回錨（4h 半衰期）→ 加事件 δ（軟訊號 SOFT_CAP、突變律 cap 同全域）。無動量／慣化（座位帳求可讀，不重演全域動力學）。"""
    dt_s = _since(mood.get("updated"), now)
    f = _decay_factor(dt_s, HL_MOOD_H * 3600)
    m = mood.get("m") or dict(anchor)
    m = {k: m.get(k, anchor[k]) * f + anchor[k] * (1 - f) for k in "PAD"}
    if emo is not None:
        if not hard:
            w = max(-SOFT_CAP, min(SOFT_CAP, w))
        proto = PROTO.get(emo, PROTO["平"])
        delta = {k: w * proto[i] for i, k in enumerate("PAD")}
        cap = DELTA_MAJOR if (hard and abs(w) >= 0.25) else DELTA_MAX
        norm = math.dist((0, 0, 0), tuple(delta.values()))
        if norm > cap:
            delta = {k: v * cap / norm for k, v in delta.items()}
        m = {k: max(-1.0, min(1.0, m[k] + delta[k])) for k in "PAD"}
        mood["last_appraisals"] = (list(mood.get("last_appraisals") or []) + ["%s%+.2f" % (emo, w)])[-5:]
        mood["n"] = int(mood.get("n", 0)) + 1
    mood["m"] = {k: round(v, 4) for k, v in m.items()}
    mood["label"] = _label(mood["m"], mood.get("label"))
    if dt_s >= 0:   # 同全域：舊事件不把時鐘往回撥
        mood["updated"] = now.isoformat(timespec="seconds")
    return mood


def apply_seat(ev, now=None, ai=None):
    """事件帶 persona（座位人格）→ 結算進該座位帳 mood；全域 apply() 之後呼叫（持鎖鏈），fail-silent。"""
    slug = ev.get("persona")
    if not slug:
        return None
    now = now or _ev_time(ev)
    emo = ev.get("emotion", "平")
    if ev.get("target", "user") == "user" and emo == "怒":
        emo = "哀"   # emotion-contract §3 怒向禁用，座位帳同律
    w = float(ev.get("w", 0.0))
    hard = bool(ev.get("hard", abs(w) >= 0.10))
    anchor = _seat_anchor(slug, ai)

    def upd(st):
        st.update({k: ev[k] for k in ("hub", "seat") if ev.get(k)})
        st["mood"] = _mood_step(dict(st.get("mood") or {}), anchor, now, w, emo, hard)
    st = _seat_update(slug, upd, ai)
    turn_mood_append(slug, ev, emo, ai)   # 先寫 ACS 事件層，再彙總到人格狀態層
    mood_append(slug, st.get("mood"), ev, emo, ai)   # 帳本為正本，座位 STATE.json 只當現值快取
    return st


def seat_awareness(slug, hub, seat, acs, sid="", woke=False, offtrack_today=None, focus=None, now=None, ai=None):
    """覺察（意識類）狀態：本座位最近何時被喚起、哪些窗在用、今日偏離次數、注意焦點（最近掃到的使用者回覆 turn）。h34 中心窗每則訊息呼叫。"""
    now = now or _now()
    ts = now.isoformat(timespec="seconds")

    def upd(st):
        st.update({"hub": hub, "seat": seat})
        aw = dict(st.get("awareness") or {})
        aw.update({"acs": acs, "last_seen": ts})
        if woke:
            aw["wakes"] = int(aw.get("wakes", 0)) + 1
            aw["last_wake"] = ts
        win = dict(aw.get("windows") or {})
        if sid:
            win[sid[:8]] = ts
        cut = now.timestamp() - 12 * 3600
        aw["windows"] = {k: v for k, v in win.items() if _ts(v) >= cut}
        if offtrack_today is not None:
            aw["offtrack_today"] = {"day": now.strftime("%y%m%d"), "n": int(offtrack_today)}
        if focus:
            aw["focus"] = focus
        st["awareness"] = aw
    return _seat_update(slug, upd, ai)


def _ts(v):
    try:
        return datetime.fromisoformat(str(v)).timestamp()
    except ValueError:
        return 0.0


def sync_user(ai=None, now=None, force=False):
    """user 座（ray）心情＝近 48h effort-events affect 推估重算（冪等；affect_revoked／無 affect 不計）＋覺察（最近訊號、所屬中心）。"""
    now = now or _now()
    cards = _hub_cards(ai)
    users = sorted({(c.get("seats") or {}).get("user") for c in cards.values()} - {None, ""})
    if not users:
        return None
    slug = users[0]
    p = _seat_path(slug, ai)
    evd = persona_paths.self_path(_root(ai), "effort-ledger", "events")
    files = sorted(evd.glob("*.ndjson"))[-3:] if evd.is_dir() else []
    if not force and p.exists():
        last = p.stat().st_mtime
        if now.timestamp() - last < SEAT_SYNC_MIN_S and all(f.stat().st_mtime <= last for f in files):
            return _load(p, {})
    cut = now.timestamp() - USER_AFFECT_WINDOW_H * 3600
    acs_hub = {a: h for h, c in cards.items() for a in _card_acs(c)}
    rows = []
    for f in files:
        for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if _ts(r.get("ts")) >= cut:
                rows.append(r)
    rows.sort(key=lambda r: str(r.get("ts")))
    anchor = _seat_anchor(slug, ai)
    mood = {"m": dict(anchor), "updated": datetime.fromtimestamp(cut).astimezone().isoformat(timespec="seconds")}
    sig = [r for r in rows if r.get("affect") and not r.get("affect_revoked")]
    for r in sig:
        mood = _mood_step(mood, anchor, datetime.fromisoformat(r["ts"]), USER_AFFECT_W * float(r.get("affect_conf") or 0.0),
                          r["affect"], False)
    mood = _mood_step(mood, anchor, now, 0.0, None, False)
    mood["source"] = "effort-events affect（AI 推估，可撤）"
    last = rows[-1] if rows else {}

    def upd(st):
        st.update({"seat": "user", "hub": sorted(cards)})
        st["mood"] = mood
        st["awareness"] = {"last_signal": last.get("ts"), "last_hub": acs_hub.get(last.get("acs"), ""),
                           "signals_24h": sum(1 for r in rows if _ts(r.get("ts")) >= now.timestamp() - 86400),
                           "affect_rows_48h": len(sig), "last_seen": now.isoformat(timespec="seconds")}
    return _seat_update(slug, upd, ai)


def seat_line(slug, ai=None, now=None):
    """座位帳一行摘要（唯讀；心情衰減到 now 才顯示）；無帳 → None。"""
    st = _load(_seat_path(slug, ai), {})
    if not st:
        return None
    now = now or _now()
    mood = st.get("mood") or {}
    s = "⟪seat-mood・%s⟫" % slug
    if mood.get("m"):
        anchor = _seat_anchor(slug, ai)
        mood = _mood_step(dict(mood), anchor, now, 0.0, None, False)
        m = mood["m"]
        trail = "→".join((mood.get("last_appraisals") or [])[-3:]) or "無近事件"
        dev = math.dist(tuple(m[k] for k in "PAD"), tuple(anchor[k] for k in "PAD"))
        lab = mood["label"] if dev >= 0.10 else "近基線"   # 比例律（同 tone_line）：離錨 <0.10 不貼原型標籤
        s += " %s P%+.2f/A%+.2f/D%+.2f｜近勢 %s" % (lab, m["P"], m["A"], m["D"], trail)
    else:
        s += " 尚無心情事件（錨＝人格 pad）"
    aw = st.get("awareness") or {}
    bits = []
    if aw.get("last_seen"):
        bits.append("最近 %s" % str(aw["last_seen"])[5:16].replace("T", " "))
    if aw.get("wakes"):
        bits.append("喚起 %d 次" % aw["wakes"])
    if aw.get("windows"):
        bits.append("12h 內 %d 窗" % len(aw["windows"]))
    ot = aw.get("offtrack_today") or {}
    if ot.get("day") == now.strftime("%y%m%d"):
        bits.append("今日偏離 %d" % ot.get("n", 0))
    if aw.get("focus"):
        bits.append("焦點 %s" % aw["focus"])
    if aw.get("last_signal"):
        bits.append("最近訊號 %s%s" % (str(aw["last_signal"])[5:16].replace("T", " "), "@" + aw["last_hub"] if aw.get("last_hub") else ""))
    return s + ("｜覺察：" + "、".join(bits) if bits else "")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "mood"
    if cmd == "seat":   # SeatMoodLaw：seat [slug] → 座位帳摘要（無 slug＝所有中心卡座位）
        sync_user()
        slugs = sys.argv[2:] or list(dict.fromkeys(s for c in _hub_cards().values()
                                                   for s in [(c.get("seats") or {}).get(k) for k in ("user",) + SEAT_ROLES] if s))
        for s in slugs:
            print(seat_line(s) or "⟪seat-mood・%s⟫ 尚無座位帳" % s)
        return
    if cmd == "settle":
        st, _ = settle()
        print(json.dumps(st, ensure_ascii=False))
    elif cmd == "appraise":  # emit-only（聚合結算由持鎖者 apply_pending 消化）
        print(json.dumps(emit(json.loads(sys.argv[2])), ensure_ascii=False))
    elif cmd == "vitals":  # 讀 VITALS.json → 內感受直寫 m（見 vitals() docstring 單寫權說明）
        print(json.dumps(vitals(), ensure_ascii=False))
    elif cmd == "role":
        st, _ = settle()
        st["role_active"] = (sys.argv[2] == "on")
        if st["role_active"]:
            # role on [persona-slug] → 載 persona 進場參數（pad=b_trait+偏移；λ/TTL 可覆寫）
            slug = sys.argv[3] if len(sys.argv) > 3 else None
            if slug:
                p = _load_persona(slug)
                if p:
                    ov = {"pad": {k: round(v, 4) for k, v in p["pad"].items()}, "persona": slug}
                    if p["lambda"] is not None:
                        ov["lambda"] = p["lambda"]
                    if p["ttl_h"] is not None:
                        ov["ttl_h"] = p["ttl_h"]
                    st["overlay"] = ov
                else:
                    print(f"[warn] persona '{slug}' 不存在或無機讀參數（.ai-core/personas/{slug}.formula.md）")
        else:
            st.pop("overlay", None)  # 殼瞬卸：overlay 丟棄；λ 滲透殘留 mood 由半衰期自然回歸（餘韻遞減）
        _save(STATE_P, st)
        tag = f" persona={st.get('overlay', {}).get('persona')}" if st.get("role_active") and st.get("overlay", {}).get("persona") else ""
        print(f"role_active={st['role_active']}{tag}")
    else:
        print(mood_line())


if __name__ == "__main__":
    main()
