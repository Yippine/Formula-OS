"""CardMinDwellLaw 引擎自動修補（261126）：build_v6 規劃卡片後，停留 < minDwell 的 card／big／word 依序嘗試
①延長 until（不超過幕尾、不撞同位置下一張卡）②at 往前挪（不早於幕首與原片語前 1.5 s、不撞前一張卡）③延續進下一幕（同 bg、無衝突）。
每個補救先驗「新增時段」不與同幕／下一幕的卡、大字框、標題矩形交疊（261126 V12 根因），會疊就縮限或放棄；仍不行再清 zh 重算停留；全部無法 → 留給 K8 FAIL（回傳 left）。純資料層，與 flash_gate.card_dwell_short 同式（min_dwell 由 flash_gate 提供）。"""
import re

DWELL_TYPES = ("card", "big", "word")
EARLY_MAX = 1.5   # at 最多往前挪（秒）
MARGIN = 0.15     # 實際停留 ≥ need + MARGIN（避開 K8 0.05 容差邊緣）
CARD_W, CARD_H = 760, 320


def _text(w):
    return re.sub(r"<[^>]+>", "", " ".join(str(w.get(k) or "") for k in ("kick", "en", "zh", "text"))).strip()


def _rect(w):
    p = w.get("pos") or {}
    if w.get("w") == "big":
        return (0, w.get("y") or p.get("y") or 380, 1920, CARD_H)
    return (p.get("x", w.get("x", 760)), p.get("y", w.get("y", 380)), CARD_W, CARD_H)


def _hit(a, b):
    ra, rb = _rect(a), _rect(b)
    return ra[0] < rb[0] + rb[2] and rb[0] < ra[0] + ra[2] and ra[1] < rb[1] + rb[3] and rb[1] < ra[1] + ra[3]


def _rect2(c):
    """其他元素的矩形估算（互疊檢查用）：title／big 全寬，其餘有 pos 才估；無座標者回 None（略過）。"""
    p = c.get("pos") if isinstance(c.get("pos"), dict) else {}
    if c.get("w") == "title":
        return (0, c.get("y") or p.get("y") or 330, 1920, 220)
    if c.get("w") == "big":
        return (0, c.get("y") or p.get("y") or 380, 1920, CARD_H)
    if "x" not in p and "x" not in c:
        return None
    return (p.get("x", c.get("x", 760)), p.get("y", c.get("y", 380)), p.get("w", c.get("cw", CARD_W)), p.get("h", c.get("ch", CARD_H)))


def _rx(ra, rb):
    return ra[0] < rb[0] + rb[2] and rb[0] < ra[0] + ra[2] and ra[1] < rb[1] + rb[3] and rb[1] < ra[1] + ra[3]


def _windows(scenes, w):
    """與 w 矩形相交的其他元素 → [(c0, c1)] 出現時段（無 t0／t1 者取所在幕）。"""
    rw = _rect(w); out = []
    for s in scenes:
        for c in s.get("el") or []:
            if c is w:
                continue
            rc = _rect2(c)
            if rc is None or not _rx(rw, rc):
                continue
            out.append((c["t0"] if c.get("t0") is not None else s["t0"], c["t1"] if c.get("t1") is not None else s["t1"]))
    return out


def _clamp_hi(wins, a, b):
    """向後延長：[a, b] 內第一個衝突起點（衝突已涵蓋 a 則回 a）→ 可延至的上限。"""
    hi = b
    for c0, c1 in wins:
        if c1 > a + 1e-6 and c0 < hi - 1e-6:
            hi = max(a, min(hi, c0))
    return hi


def _clamp_lo(wins, a, b):
    """往前挪：[a, b] 內最後一個衝突終點 → 可挪到的下限。"""
    lo = a
    for c0, c1 in wins:
        if c0 < b - 1e-6 and c1 > lo + 1e-6:
            lo = min(b, max(lo, c1))
    return lo


def fix_card_dwell(scenes, min_dwell):
    """就地修改 scenes；回傳 (fixed, left, notes)。min_dwell(text)->秒。"""
    items = []   # (scene_idx, widget)
    for si, s in enumerate(scenes):
        for w in s.get("el") or []:
            if w.get("w") in DWELL_TYPES and w.get("t0") is not None:
                items.append((si, w))
    need = lambda w: (w["dwell"] if w.get("dwell") is not None else min_dwell(_text(w)))
    end_of = lambda si, w: w["t1"] if w.get("t1") is not None else scenes[si]["t1"]
    short = lambda si, w: end_of(si, w) - w["t0"] < need(w) - 0.05
    todo = sorted([(si, w) for si, w in items if short(si, w)], key=lambda x: x[1]["t0"])
    fixed, notes = 0, []
    for si, w in todo:
        s, n = scenes[si], need(w) + MARGIN
        orig = w["t0"]
        others = [(sj, c) for sj, c in items if c is not w and _hit(w, c)]
        nxt = min([c["t0"] for _, c in others if c["t0"] > orig + 1e-6] or [1e9])
        prev = max([(c["t1"] if c.get("t1") is not None else c["t0"] + need(c)) for _, c in others if c["t0"] < orig - 1e-6 and (c["t1"] if c.get("t1") is not None else c["t0"] + need(c)) > 0] or [0.0])
        wins = _windows(scenes, w)
        oend = end_of(si, w)
        lim = _clamp_hi(wins, oend, min(s["t1"], nxt))
        if lim - orig >= n - MARGIN + 0.05 - 1e-9 and lim - orig >= need(w) + 0.05:   # ① 延長 until
            w["t1"] = round(min(lim, orig + n), 3); fixed += 1; notes.append("until %.1f" % orig); continue
        lo = max(s["t0"], orig - EARLY_MAX, prev)
        lo = _clamp_lo(wins, lo, orig) if lo < orig else lo
        t0n = max(lo, lim - n)
        if lim - t0n >= need(w) + 0.05:   # ② at 往前挪
            w["t0"] = round(t0n, 3); w["t1"] = round(min(lim, t0n + n), 3); fixed += 1; notes.append("at %.1f→%.1f" % (orig, t0n)); continue
        if si + 1 < len(scenes) and scenes[si + 1].get("bg") == s.get("bg"):   # ③ 延續進下一幕（同類版面、無衝突）
            lim2 = _clamp_hi(wins, oend, min(scenes[si + 1]["t1"], nxt))
            t0n = max(lo, min(orig, lim2 - n))
            if lim2 - t0n >= need(w) + 0.05:
                w["t0"] = round(t0n, 3); w["t1"] = round(min(lim2, t0n + n), 3); fixed += 1; notes.append("span %.1f" % orig); continue
        if w.get("zh") and w.get("dwell") is None:   # ④ 不得延長／前挪（會疊）→ 清 zh（字幕已帶中文）縮短所需停留
            zh0 = w["zh"]; w["zh"] = ""
            if not short(si, w):
                fixed += 1; notes.append("dropzh %.1f" % orig); continue
            n2 = need(w) + MARGIN
            if lim - orig >= need(w) + 0.05:
                w["t1"] = round(min(lim, orig + n2), 3); fixed += 1; notes.append("dropzh+until %.1f" % orig); continue
            w["zh"] = zh0
    left = [(si, w) for si, w in items if short(si, w)]
    return fixed, len(left), notes
