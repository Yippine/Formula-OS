#!/usr/bin/env python3
"""livefx LAG 閘（QG5-J）：成片相鄰幀光流 p90，非切點處「驟停」(dip) 與「暴衝」(spike) 計數。
用法：livefx_jank.py <video_dir> [--mp4 PATH]   （切點取 comp/motion-log.json transitions；寫 qa/jank.json）
判準（261025 v2→v3 實證）：dips ≤3 ∧ spikes = 0 → pass；v2 被使用者評「像網路 LAG」時為 dips 7／spikes 8。
dip 可能是舞步本身定點（hit）→ 須對原片同時點目視；spike 幾乎必為時間重映射跳幀／倒退。
"""
import sys, json, argparse
from pathlib import Path
import cv2, numpy as np

ap = argparse.ArgumentParser(); ap.add_argument("video_dir"); ap.add_argument("--mp4"); a = ap.parse_args()
vd = Path(a.video_dir).resolve()
man = json.loads((vd / "render.manifest.json").read_text()) if (vd / "render.manifest.json").exists() else {}
mp4 = Path(a.mp4) if a.mp4 else vd / man.get("out", f"out/{vd.name}.mp4")
ml = vd / "comp/motion-log.json"
fps = (man.get("spec") or {}).get("fps", 30)
cuts = {int(round(t["t"] * fps)) for t in (json.loads(ml.read_text()).get("transitions", []) if ml.exists() else [])}
cap = cv2.VideoCapture(str(mp4)); prev = None; m = []
while True:
    ok, f = cap.read()
    if not ok: break
    g = cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (270, 480))
    m.append(0.0 if prev is None else float(np.percentile(np.linalg.norm(cv2.calcOpticalFlowFarneback(prev, g, None, .5, 3, 15, 3, 5, 1.2, 0), axis=2), 90)))
    prev = g
dips, spikes = [], []
for i in range(2, len(m) - 1):
    if any(c in cuts for c in (i - 1, i, i + 1)): continue
    nb, mx = min(m[i - 1], m[i + 1]), max(m[i - 1], m[i + 1])
    if nb > 1.0 and m[i] < .45 * nb: dips.append(i)
    if m[i] > 2.2 * mx and m[i] > 2: spikes.append(i)
rep = {"mp4": str(mp4), "frames": len(m), "cuts_excluded": sorted(cuts), "dips": dips, "spikes": spikes,
       "pass": len(dips) <= 3 and not spikes}
(vd / "qa").mkdir(exist_ok=True); (vd / "qa/jank.json").write_text(json.dumps(rep, indent=1))
print(json.dumps({k: rep[k] for k in ("frames", "dips", "spikes", "pass")}))
sys.exit(0 if rep["pass"] else 1)
