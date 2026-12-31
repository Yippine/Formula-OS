"""emotion_channels — 情緒通道平衡（ChannelBalanceLaw；SSOT＝emotion-contract E02 §六之一），自 emotion_state 拆出（SizeLaw）

定義：事件通道（生命訊號／互動／壞行）→ 飽和設定點內的軟訊號事件，並隔離壞行。
規則：
  R1 生命訊號通道飽和設定點：pain 只把 m 推到該級設定點，已越過不推不寫事件
  R2 互動通道：effort-ledger 使用者訊息訊號（acc 採納／affect 喜＝喜；crit 駁回／affect 怒＝哀）→ 軟訊號事件
  R3 CorruptLineLaw：events.jsonl 單行壞資料隔離到 events.corrupt.jsonl
架構：被 emotion_state 於呼叫時才 import；呼叫時讀 emotion_state 屬性；test=test_emotion_channel_balance.py
流程：δ = events.jsonl → 隔離壞行(R3) → 通道事件 → 飽和設定點濾(R1) ⊕ 互動軟訊號(R2)
"""
import json
import sys

VITALS_SAT = {
    1: {"P": -0.15, "A": 0.15, "D": 0.0},
    2: {"P": -0.35, "A": 0.35, "D": 0.0},
    3: {"P": -0.60, "A": 0.60, "D": -0.20},
}
INTERACTION_W = 0.08              # 單筆最大強度（＝SOFT_CAP；×affect_conf）
INTERACTION_FIRST_LOOKBACK_H = 24 # 首次收割回看時窗（防一次灌入歷史）
INTERACTION_MAX_PER_RUN = 20


def _es():
    import emotion_state
    return emotion_state


def saturate(x, d, sp):
    """沿 d 方向推 x，但不越過設定點 sp；x 已在 sp 之外 → 不動（不反推）。"""
    if d < 0:
        return max(-1.0, x if x <= sp else max(x + d, sp))
    if d > 0:
        return min(1.0, x if x >= sp else min(x + d, sp))
    return x


def saturate_m(m, delta, pain):
    """→ (新 m, saturated)；saturated＝三軸皆未移動。"""
    sp = VITALS_SAT[min(pain, 3)]
    new = {k: round(saturate(m[k], delta.get(k, 0.0), sp[k]), 4) for k in "PAD"}
    return new, all(abs(new[k] - m[k]) < 1e-4 for k in "PAD")


def load_events(path, self_dir):
    """容錯讀事件帳：壞行 → 隔離 events.corrupt.jsonl；→ (rows, n_bad)。讀檔失敗 → (None, 0)。"""
    es = _es()
    try:
        raw = [l for l in path.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
    except Exception:
        return None, 0
    rows, bad = [], []
    for l in raw:
        try:
            rows.append(json.loads(l))
        except ValueError:
            bad.append(l)
    if bad:
        try:
            with open(self_dir / "events.corrupt.jsonl", "a", encoding="utf-8") as f:
                for l in bad:
                    f.write(json.dumps({"ts": es._now().isoformat(timespec="seconds"), "raw": l[:2000]},
                                       ensure_ascii=False) + "\n")
            path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        except Exception:
            pass
    return rows, len(bad)


def _interaction_rows(since, ai=None):
    es = _es()
    evd = es.persona_paths.self_path(es._root(ai), "effort-ledger", "events")
    files = sorted(evd.glob("*.ndjson"))[-3:] if evd.is_dir() else []
    rows = []
    for f in files:
        for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if es._ts(r.get("ts")) > since:
                rows.append(r)
    rows.sort(key=lambda r: str(r.get("ts")))
    return rows


def appraise_row(r):
    """使用者訊息訊號 → (emotion, w, why) 或 None。採納／感謝＝喜（他善）；駁回／不滿＝哀（對主人挫折恆哀向）。"""
    aff = None if r.get("affect_revoked") else r.get("affect")
    conf = float(r.get("affect_conf") or 0.0)
    if aff == "喜" or r.get("acc"):
        return "喜", INTERACTION_W * max(conf, 0.6 if r.get("acc") else 0.0), ("acc" if r.get("acc") else f"affect 喜({conf})")
    if aff == "怒" or r.get("crit"):
        return "哀", INTERACTION_W * max(conf, 0.6 if r.get("crit") else 0.0), ("crit" if r.get("crit") else f"affect 怒({conf})")
    return None


def harvest_interactions(now=None, ai=None):
    """effort-ledger 自游標後的使用者訊息 → emit 軟訊號事件（source=interaction）。
    游標＝STATE.json.last_interaction_ts（只進不退、冪等）；首次只回看 24h；單次上限 20 筆。fail-silent。"""
    es = _es()
    now = now or es._now()
    try:
        st = es._load(es.STATE_P, {})
        since = es._ts(st.get("last_interaction_ts")) or (now.timestamp() - INTERACTION_FIRST_LOOKBACK_H * 3600)
        rows = _interaction_rows(since, ai)
        if not rows:
            return 0
        n = 0
        for r in rows[-INTERACTION_MAX_PER_RUN:]:
            hit = appraise_row(r)
            if not hit:
                continue
            emo, w, why = hit
            es.emit({"source": "interaction", "emotion": emo, "w": round(w, 4), "hard": False,
                     "quadrant": "他善" if emo == "喜" else "他惡", "target": "user",
                     "evidence": f"interaction {why} acs={r.get('acs', '')} k={r.get('k', '')}",
                     "event_ts": r.get("ts"), "acs": r.get("acs") or None, "sid": r.get("ccs") or None})
            n += 1
        st = es._load(es.STATE_P, {})   # emit 不寫 STATE；重讀防覆蓋他寫
        st["last_interaction_ts"] = rows[-1].get("ts")
        es._save(es.STATE_P, st)
        return n
    except Exception:
        return 0


if __name__ == "__main__":   # 手動收割：python3 emotion_channels.py interaction
    if sys.argv[1:2] == ["interaction"]:
        print(json.dumps({"emitted": harvest_interactions()}, ensure_ascii=False))
