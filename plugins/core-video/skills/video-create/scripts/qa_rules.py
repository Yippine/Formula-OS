"""qa.py 的純判定規則（可單元測試）：停格登記來源聯集、轉場時段判定（工具回饋 261107 #3／#6）。"""

def registered_holds(ml, sc, man):
    """停格登記三來源聯集 → ([(t0, t1)], 是否有任何登記來源)。scenes[].hold=true 以 dur_plan_s 累加推時段。"""
    hs = [(h["t0"], h["t1"]) for h in (ml.get("holds") or [])]
    hs += [(h["t0"], h["t1"]) for h in (sc.get("holds") or []) + (man.get("holds") or []) if "t0" in h and "t1" in h]
    t = 0.0
    for s in sc.get("scenes") or []:
        d = float(s.get("dur_plan_s") or 0)
        if s.get("hold"):
            hs.append((float(s.get("t0", t)), float(s.get("t1", t + d))))
        t += d
    known = bool(ml.get("holds") is not None and ml.get("scenes")) or bool(sc.get("holds") or man.get("holds")) \
        or any(s.get("hold") for s in sc.get("scenes") or [])
    return hs, known


def in_transition(t, trs, pad=0.15):
    """t 落在已登記轉場（含 dip 暗幀）時段內 → True。transition(t, dur) 以 t 為起點；未給 dur 視為 0.5 s。"""
    return any(float(tr["t"]) - pad <= t <= float(tr["t"]) + float(tr.get("dur") or 0.5) + pad for tr in trs)


def drop_check(fr, diff, energy, voiced, fps=8, win=3.0):
    """E4 drop 畫面律（261107 r4 QG7 S-4）：口白片 energy.json 每個 E4 段起 win 秒，算平均亮度與動量在全片逐秒分布的百分位。
    fr＝(N,h,w) 灰階幀（fps 張／秒），diff＝相鄰幀平均差。無口白或無 E4 → []。回 [{t0,t1,luma,luma_pct,motion,motion_pct}]。"""
    import numpy as np
    secs = [s for s in (energy or {}).get("sections", []) if s.get("energy") == "E4"]
    if not voiced or not secs or len(fr) < fps * 2:
        return []
    luma = fr.reshape(len(fr), -1).mean(axis=1)
    n = len(luma) // fps
    lps = np.array([luma[k * fps:(k + 1) * fps].mean() for k in range(n)])
    mps = np.array([diff[k * fps:(k + 1) * fps].mean() for k in range(min(n, len(diff) // fps))])
    out = []
    for s in secs:
        a, b = int(float(s["t0"]) * fps), int(min(float(s["t0"]) + win, float(s.get("t1", s["t0"] + win))) * fps)
        if b - a < 2:
            continue
        L, M = float(luma[a:b].mean()), float(diff[a:max(a + 1, min(b, len(diff)))].mean())
        out.append({"t0": float(s["t0"]), "t1": round(b / fps, 3), "luma": round(L, 2), "luma_pct": round(float((lps < L).mean()), 3),
                    "motion": round(M, 3), "motion_pct": round(float((mps < M).mean()), 3)})
    return out
