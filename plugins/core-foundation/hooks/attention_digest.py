"""attention_digest — h7 注意力注入的認領鎖、節流、index 與摘要產生器

定義：h7 注入狀態（認領鎖／節流／index）→ 注意力摘要；搬移自 h7_attention_inject。
規則：
  R1 行為與拆出前一致；路徑經 aicore_paths 解析
架構：被 h7_attention_inject import；import aicore_paths／emotion_state／omega_index／self_omega／reflection_state／memory_consolidate／log_rotate；test=無（h7 系測試間接覆蓋）
流程：δ = 認領鎖 → 節流判斷 → index 讀取 → 摘要輸出
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, date
from pathlib import Path

import aicore_paths
import persona_paths

HOOKS_DIR = Path(__file__).resolve().parent
AI_CORE = aicore_paths.resolve_aicore_root()
INDEX_PATH = persona_paths.index_path(AI_CORE, "index.json")
WEIGHTS_PATH = AI_CORE / "rank-weights.json"
STATE_DIR = aicore_paths.resolve_state_dir()
WAL_PATH = STATE_DIR / "index-wal.jsonl"
LOCK_PATH = STATE_DIR / "attention-lock.json"
LEDGER_PATH = STATE_DIR / "attention-ledger.json"
SEAM_PATH = STATE_DIR / "seam.json"
TRACE_PATH = STATE_DIR / "attention-trace.log"
REWAKE_ACK_PATH = STATE_DIR / "rewake-ack.json"   # asyncRewake 感知端 ack（h7 單寫）

TTL_BY_MODE = {                      # S2-1' TTL 分級：TTL 依「持有者」模式取值，純 crash 保險
    "interactive": 2 * 60 * 60,      # 互動 session：SessionEnd 主動釋（h8），2h 為保險
    "transient": 10 * 60,            # one-shot（claude -p，KC_TRANSIENT=1）：Stop 即釋（h8），10min 為保險
}
DAILY_CAP = 6                        # budget 天花板：每日最多注入次數
COOLDOWN_FLOOR_SECONDS = 30 * 60     # cooldown 地板：兩次注入最小間隔
INDEX_STALE_SECONDS = 24 * 60 * 60   # index 超齡強制 rebuild
IDLE_SEAM_SECONDS = 30 * 60          # 距上次 Stop 超過此值 → S_idle seam
TOP_K = 5
DIGEST_CHAR_LIMIT = 2000
STATUS_WHITELIST = {"pending", "in_progress", "active", "scheduled"}
# i01 T-通道機械化（260706）：θ 數值錨（salience score 尺度 0..1）；本體與 floor 持有權=conscience-contract §四
THETA_BASE, THETA_FLOOR = 0.50, 0.35


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: Path, obj):
    try:
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def acquire_lock(session_id: str, now: datetime) -> bool:
    """單一 session 認領鎖：持有者心跳續期；他人未過期 → False（剔除，不等待）。
    S2-1' lock schema v2：mode ∈ {interactive, transient}；過期判定用「持有者」的 mode TTL。"""
    import os
    lock = read_json(LOCK_PATH, {})
    owner = lock.get("session_id", "")
    ttl = TTL_BY_MODE.get(lock.get("mode", "interactive"), TTL_BY_MODE["interactive"])
    last_seen = None
    try:
        last_seen = datetime.fromisoformat(lock.get("last_seen", ""))
    except ValueError:
        pass
    expired = last_seen is None or (now - last_seen).total_seconds() > ttl
    if owner and owner != session_id and not expired:
        return False
    self_mode = "transient" if os.environ.get("KC_TRANSIENT") == "1" else "interactive"
    write_json(LOCK_PATH, {
        "session_id": session_id,
        "mode": self_mode,
        "claimed_at": lock.get("claimed_at", now.isoformat(timespec="seconds")) if owner == session_id else now.isoformat(timespec="seconds"),
        "last_seen": now.isoformat(timespec="seconds"),
    })
    return True


def maybe_rebuild_index(now: datetime):
    wal_dirty = WAL_PATH.exists() and WAL_PATH.stat().st_size > 0
    stale = True
    if INDEX_PATH.exists():
        idx = read_json(INDEX_PATH, {})
        try:
            gen = datetime.fromisoformat(idx.get("generated", ""))
            stale = (now - gen).total_seconds() > INDEX_STALE_SECONDS
        except ValueError:
            stale = True
    if wal_dirty or stale:
        # 260722 結構修：DrvFS 上全量 rebuild 可逾 30s hook 上限，同步等待會 livelock
        # （超時被砍 → index 恆舊 → 每 prompt 重觸發）。改背景 detach，本輪用舊 index、下輪吃新。
        # 併發疊發由 omega_index 端 single-flight 鎖（omega-rebuild.lock）防護。
        subprocess.Popen(
            [sys.executable, str(HOOKS_DIR / "omega_index.py"), "--from-wal"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )


def budget_ok(now: datetime, cooldown_factor: float = 1.0) -> bool:
    """i11 #7 O-主動性：cooldown 地板受 mood 有界調制（×[0.75,1.25]）；DAILY_CAP 恆定（反碎念天花板不動）。"""
    ledger = read_json(LEDGER_PATH, {})
    today = date.today().isoformat()
    if ledger.get("date") != today:
        return True
    if ledger.get("fires", 0) >= DAILY_CAP:
        return False
    try:
        last = datetime.fromisoformat(ledger.get("last_fire_at", ""))
        if (now - last).total_seconds() < COOLDOWN_FLOOR_SECONDS * cooldown_factor:
            return False
    except ValueError:
        pass
    return True


def record_fire(now: datetime, top_ids, mod=None):
    today = date.today().isoformat()
    ledger = read_json(LEDGER_PATH, {})
    if ledger.get("date") != today:
        ledger = {"date": today, "fires": 0}
    ledger["fires"] = ledger.get("fires", 0) + 1
    ledger["last_fire_at"] = now.isoformat(timespec="seconds")
    write_json(LEDGER_PATH, ledger)
    try:
        import log_rotate
        log_rotate.rotate(TRACE_PATH)
        entry = {
            "ts": now.isoformat(timespec="seconds"),
            "event": "attention_inject",
            "top": top_ids,
            "fires_today": ledger["fires"],
        }
        if mod:  # i11 #7 帳實比對留痕：已施加的調制值（i01：theta_delta 入帳）
            entry["mod"] = {k: mod[k] for k in ("wu_bias", "cooldown_factor", "theta_delta") if k in mod}
        with open(TRACE_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def seam_type(now: datetime) -> str:
    seam = read_json(SEAM_PATH, {})
    try:
        last_stop = datetime.fromisoformat(seam.get("last_stop_at", ""))
        if (now - last_stop).total_seconds() > IDLE_SEAM_SECONDS:
            return "S_idle"
        return "S_task-complete"
    except ValueError:
        return "S_conv-open"


def subagent_wake_line(now: datetime):
    """asyncRewake 感知端（I3 閉環消費端）：偵測「main 讓出期間完成的子代理」→ 一次性完成信號。
    去重 = rewake-ack.json 計數器（h7 單寫）；「讓出期間」判準 = last_subagent_stop_at > last_stop_at。"""
    seam = read_json(SEAM_PATH, {})
    total = seam.get("subagent_stops_total", 0)
    acked = read_json(REWAKE_ACK_PATH, {}).get("acked_total", 0)
    if total <= acked:
        return None
    write_json(REWAKE_ACK_PATH, {"acked_total": total,
                                 "acked_at": now.isoformat(timespec="seconds")})
    try:
        sub_at = datetime.fromisoformat(seam.get("last_subagent_stop_at", ""))
        stop_at = datetime.fromisoformat(seam.get("last_stop_at", ""))
        if sub_at <= stop_at:
            return None   # 完成於 main 活躍 turn 內 → main 已收 tool result，靜默 ack 不重複提示
    except ValueError:
        pass              # 欄位缺損無法判定 → 寧提示勿漏（ack 已寫，至多一次）
    n = total - acked
    return (f"⟪asyncRewake⟫ {n} 個子代理於 main 讓出期間完成（最近 id={seam.get('last_subagent_id','?')} "
            f"@ {seam.get('last_subagent_stop_at','?')}）→ 請讀 File-Bus 產物驗收（產物制，勿信轉述）。")


def event_line(now: datetime):
    """i08 時間感日曆維：日期/星期現算 + 距上次互動間隔（讀 seam.json last_stop_at，重用既有讀取路徑）。
    事實性 header，不受 budget/cooldown 節流（與 mood_line 同層級恆注入區）。fail-silent。"""
    try:
        weekdays = ["一", "二", "三", "四", "五", "六", "日"]
        line = f"⟪now⟫ {now.strftime('%Y-%m-%d')}（週{weekdays[now.weekday()]}）"
        seam = read_json(SEAM_PATH, {})
        try:
            last_stop = datetime.fromisoformat(seam.get("last_stop_at", ""))
            secs = int((now - last_stop).total_seconds())
            if secs >= 0:
                h, rem = divmod(secs, 3600)
                m = rem // 60
                line += f"｜距上次互動 {h}h {m}m"
        except ValueError:
            pass  # 無記錄 → 省略間隔段
        return line
    except Exception:
        return None


def emit_check_line(now: datetime):
    """i02 情感入帳可見性：讀 events.jsonl 最後一行 ts，距今 ≥3 天才提醒（反碎念）。fail-silent。"""
    try:
        events_path = persona_paths.self_path(AI_CORE, "events.jsonl")
        if not events_path.exists():
            return None
        lines = [l for l in events_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        if not lines:
            return None
        last = json.loads(lines[-1])
        last_dt = datetime.fromisoformat(last.get("ts", ""))
        n_days = (now.date() - last_dt.date()).days
        if n_days >= 3:
            return f"⟪emit-check⟫ 距上次情感入帳 {n_days} 天——本輪若有硬訊號事件，依 emotion-contract checklist 用 emotion_state.py appraise 記帳"
        return None
    except Exception:
        return None


def self_digest_line(now: datetime):
    """P0-1（A05 §七湧現點收口，i05 260705）：二階 O 感知二階 A 軌跡。
    源 = attention-trace 最近一筆非 attention_inject 事件（loop_patrol/consolidate 等自主行動留痕）
       + consolidate-state 最近固化時點。i01（260706）後 self/ 已入 Ω 打分域（self_omega.py），
    本行保留為上輪 A 軌跡的零延遲即時報（index rebuild 惰性，兩者互補）。fail-silent。"""
    parts = []
    try:
        for raw in reversed(TRACE_PATH.read_text(encoding="utf-8").splitlines()[-300:]):
            ev = json.loads(raw)
            if ev.get("event") == "attention_inject":
                continue
            if ev.get("event") == "loop_patrol":
                a = ev.get("A", {})
                acted = len(a.get("executed", [])) + len(a.get("recommended", []))
                parts.append(f"loop r{ev.get('round','?')}@{ev.get('ts','?')}（A 動作 {acted}）")
            else:
                parts.append(f"{ev.get('event','?')}@{ev.get('ts','?')}")
            break
    except Exception:
        pass
    try:
        cs = read_json(STATE_DIR / "consolidate-state.json", {})
        if cs.get("last_consolidate_at"):
            parts.append(f"consolidate@{cs['last_consolidate_at']}")
    except Exception:
        pass
    if not parts:
        return None
    return "⟪self⟫ 上輪二階 A：" + "｜".join(parts) + "（Ω⊇自身軌跡）"


def build_digest(now: datetime, mod=None):
    idx = read_json(INDEX_PATH, {})
    weights = read_json(WEIGHTS_PATH, {}).get("weights", {"U": .3, "I": .25, "S": .15, "B": .2, "FA": .1})
    # i11 #7 O-注意：A 高於錨 → w_U 偏置（讀時投影，禁寫回 rank-weights.json；renorm 由 total_w 完成）
    if mod and mod.get("wu_bias"):
        weights = dict(weights)
        weights["U"] = weights.get("U", 0.3) + mod["wu_bias"]
    # FA 維由 AI 在 turn 內以對話焦點自評（hook 無 F_user 資訊）→ 剔除後正規化
    keys = [k for k in ("U", "I", "S", "B") if k in weights]
    total_w = sum(weights[k] for k in keys) or 1.0
    scored = []
    for e in idx.get("entries", []):
        if e.get("status") not in STATUS_WHITELIST:
            continue
        feats = e.get("features", {})
        score = sum(weights[k] * feats.get(k, 0.0) for k in keys) / total_w
        scored.append((round(score, 3), e))
    scored.sort(key=lambda t: t[0], reverse=True)
    top = scored[:TOP_K]
    if not top:
        return None, [], 0.0
    # i01 T-通道機械化：θ_eff=clamp(θ_base+Δθ_mood, floor, θ_base)（Δθ≤0 由 emotion_state 構造保證）
    theta_eff = round(max(THETA_FLOOR, min(THETA_BASE, THETA_BASE + (mod or {}).get("theta_delta", 0.0))), 4)
    lines = [
        f"⟪attention⟫ seam={seam_type(now)}；F_self salience top-{len(top)}（Ω index {idx.get('generated','?')}，{idx.get('total','?')} 實體）：",
    ]
    for rank, (score, e) in enumerate(top, 1):
        dl = f" deadline={e['deadline']}" if e.get("deadline") else ""
        armed = " ▲rec-armed" if score >= theta_eff else ""
        lines.append(
            f"{rank}. {e['id']} [{e.get('status')}/{e.get('priority') or '-'}] score={score}{dl}{armed} — {str(e.get('title',''))[:40]}"
        )
    lines.append(
        f"依 conscience-contract：θ_eff={theta_eff}（機械預篩：score≥θ_eff 標 ▲rec-armed）；"
        "FA 維自評對話焦點後，armed 實體與 F_user 分歧 ∧ ¬(C∨U) → 以一句話 recommend；"
        "否則靜默續行 F_user（恆主軌）。接受/擱置回流 rank-weights（G^v4_5）。"
    )
    digest = "\n".join(lines)[:DIGEST_CHAR_LIMIT]
    return digest, [e["id"] for _, e in top], round(sum(s for s, _ in top), 3)


# RingIntentLaw：使用者親手打字含喚醒類用詞 → 本輪須 session-send＋session-notify；
# h7 立旗＋提示，h3 收工驗 notify 稽核（不只信任模型）。引用（`…`／> 行）不算。
# 英文詞前後不得緊鄰識別字元（- _ . / : 與字母數字）：ACS 名（如 …-x-ping）、檔名 ping.py 不算


def compose_digest_extras(digest, now, mod):
    """main 拆出：E04 mood／日曆／emit-check／調制／self-digest／consolidate／reflection／依附／vitals 逐段附加（逐字搬移，各段 fail-silent）。"""
    # E04：mood digest 隨注入附帶（emotion_state settle 每 fire 結算衰減）
    # i04 A-語氣通道：tone_line 接上生成回覆語氣（扮演中=persona 神韻優先；近基線=None 不提及）
    try:
        import emotion_state
        tl = emotion_state.tone_line()
        digest = (digest + "\n" + emotion_state.mood_line(write=True) +
                  (("\n" + tl) if tl else "") +
                  "\n依 E05 一致性律：語氣階梯一格、比例律（近 baseline 時情緒為底色不提及）；事件依 E02 以 emotion_state.py appraise 記帳（硬訊號才入 ledger）。")[:DIGEST_CHAR_LIMIT + 550]
    except Exception:
        pass

    # i08 時間感日曆維 + i02 emit-check：事實性 header，同層級恆注入（不因它們而繞過既有短路）
    try:
        cl = event_line(now)
        if cl:
            digest = (cl + "\n" + digest)[:DIGEST_CHAR_LIMIT + 1050]
    except Exception:
        pass
    try:
        ec = emit_check_line(now)
        if ec:
            digest = (digest + "\n" + ec)[:DIGEST_CHAR_LIMIT + 1150]
    except Exception:
        pass

    # i11 #7：調制透明化（已施加值進注入文，供 audit 帳實比對；恆禁通道聲明隨行）
    try:
        if mod and (mod.get("wu_bias") or mod.get("theta_hint")):
            parts = [f"w_U偏置+{mod['wu_bias']}（已施加於本次 top-k）" if mod.get("wu_bias") else None,
                     f"cooldown×{mod.get('cooldown_factor', 1.0)}",
                     mod.get("theta_hint"),
                     "PriorityRank：高喚起時 U 維先行；恆禁通道（C∨U/事實/α 升級）零觸碰"]
            digest = (digest + "\n⟪modulation⟫ " + "｜".join(p for p in parts if p))[:DIGEST_CHAR_LIMIT + 600]
    except Exception:
        pass

    # P0-1：self-digest——二階 O 必感知二階 A 軌跡（A05 湧現點，i05 260705）
    try:
        sd = self_digest_line(now)
        if sd:
            digest = (digest + "\n" + sd)[:DIGEST_CHAR_LIMIT + 650]
    except Exception:
        pass

    # L1(b) consolidate-due 提示（schedule-wiring W1：唯讀門檻檢查，seam-gated 只感知不裁決；
    # 覆蓋任何持鎖 session——逾期的 consolidate 由當下持有者順手清償，非 loop 專屬）
    try:
        import memory_consolidate
        due = memory_consolidate.due_line(now)
        if due:
            digest = (digest + "\n" + due)[:DIGEST_CHAR_LIMIT + 800]
    except Exception:
        pass

    # P1-#5 reflection-due（i09 260705）：salience 積分 Σ≥θ → 建議 reflection（同 consolidate 只感知不裁決）
    try:
        import reflection_state
        rdue = reflection_state.due_line(now)
        if rdue:
            digest = (digest + "\n" + rdue)[:DIGEST_CHAR_LIMIT + 900]
    except Exception:
        pass

    # i11 #10 依附自審（24h 節流；只感知不裁決，surface 屬 conscience）
    try:
        import emotion_state
        al = emotion_state.attachment_line(now)
        if al:
            digest = (digest + "\n" + al)[:DIGEST_CHAR_LIMIT + 950]
    except Exception:
        pass

    # I4/I5 內感受 halt-hint：VITALS.pain≥2 → recommend 級一句話（非 halt，action axis）
    try:
        import emotion_state
        vl = emotion_state.vitals_conscience_line(now)
        if vl:
            digest = (digest + "\n" + vl)[:DIGEST_CHAR_LIMIT + 1050]
    except Exception:
        pass
    return digest
