"""lyric-mv 資料匯出與三閘。
usage:
  lyric.py export <video_dir> [--lyrics audio/lyrics.json] [--audio audio/audio.json]
      → comp/data/lyrics.js（window.LYRICS）＋comp/data/audio.js（window.AUDIO）；comp 以 <script src="data/*.js"> 載入（決定性、離線）
  lyric.py gates <video_dir> [--truth ref_lyrics.json] [--truth-audio ref_audio.json] [--tol-cut 3]
      → qa/lyric-gates.json（需先 meta.py）：
        lyric-sync-2f        每字高亮起點（motion-log.lyrics.marks）vs 答案：中位數 ≤2 幀、P95 ≤4 幀；無答案＝vs 本片 lyrics.json（不得超前人聲）
        cut-on-strong-beat-90 幕起點＋轉場點落 downbeat（≤tol 幀）≥90%（第一幕 t=0 不計）
        carrier-unique       每幕歌詞承載方式（L.mark 的 carrier）不重複、有歌詞的幕都有登記
        style-bible          TREATMENT.md 存在且逐幕提到 scene id
exit 1 if any gate fails."""
import argparse, difflib, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from fa_common import load_json, dump_json

ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["export", "gates"]); ap.add_argument("video_dir")
ap.add_argument("--lyrics", default="audio/lyrics.json"); ap.add_argument("--audio", default="audio/audio.json")
ap.add_argument("--truth"); ap.add_argument("--truth-audio"); ap.add_argument("--tol-cut", type=float, default=3)
a = ap.parse_args()
vd = pathlib.Path(a.video_dir).resolve()
norm = lambda w: re.sub(r"[^a-z0-9']", "", w.lower())

if a.cmd == "export":
    d = vd / "comp/data"; d.mkdir(parents=True, exist_ok=True)
    ly = load_json(vd / a.lyrics); au = load_json(vd / a.audio)
    if not ly or not au:
        sys.exit("missing %s or %s (run video-soundtrack stems.py → lyrics_align.py → beats.py --stems --audio-json)" % (a.lyrics, a.audio))
    ly = {k: ly[k] for k in ("lines", "method", "fps") if k in ly}  # 不帶 qa／答案欄
    (d / "lyrics.js").write_text("window.LYRICS = " + json.dumps(ly, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    (d / "audio.js").write_text("window.AUDIO = " + json.dumps(au, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    print(json.dumps({"ok": True, "lyrics_words": sum(len(l["words"]) for l in ly["lines"]), "downbeats": len(au.get("downbeats", [])),
                      "files": [str(d / "lyrics.js"), str(d / "audio.js")]}, ensure_ascii=False))
    sys.exit(0)

import numpy as np
ml = load_json(vd / "comp/motion-log.json"); fps = ml["fps"]
lyr = ml.get("lyrics") or {}
G = {}
# ---- lyric-sync-2f
marks = lyr.get("marks", [])
seen = {}
for m in marks:  # a word may be marked by several scenes; keep the earliest onset per (li,wi)
    k = (m["li"], m["wi"]); seen[k] = min(seen.get(k, (1e9, m))[0], m["t"]), m
mk = sorted(((v[0], v[1]) for v in seen.values()), key=lambda x: (x[1]["li"], x[1]["wi"]))
own = load_json(vd / a.lyrics, {})
ownw = {(l["i"], wi): w for l in own.get("lines", []) for wi, w in enumerate(l["words"])}
ahead = [round(t - ownw[(m["li"], m["wi"])]["start"], 3) for t, m in mk if (m["li"], m["wi"]) in ownw and t < ownw[(m["li"], m["wi"])]["start"] - 0.5 / fps]
sync = {"marked_words": len(mk), "of_words": len(ownw), "ahead_of_voice": len(ahead)}
if a.truth:
    tr = load_json(pathlib.Path(a.truth))
    tw = [(norm(w["w"]), w["start"]) for l in tr["lines"] for w in l["words"]]
    # our words in sung order → sequence-match by content (never by time)
    flat = [(norm(w["w"]), (l["i"], wi)) for l in own["lines"] for wi, w in enumerate(l["words"])]
    sm = difflib.SequenceMatcher(a=[x[0] for x in flat], b=[x[0] for x in tw], autojunk=False)
    tmap = {}
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            tmap[flat[blk.a + k][1]] = tw[blk.b + k][1]
    err = np.array([(t - tmap[(m["li"], m["wi"])]) * fps for t, m in mk if (m["li"], m["wi"]) in tmap])
    if len(err):
        af = np.abs(err)
        sync.update(vs="truth", matched=int(len(err)), median_frames=round(float(np.median(af)), 2), p95_frames=round(float(np.percentile(af, 95)), 2),
                    mean_signed_frames=round(float(err.mean()), 2), within_2f=round(float((af <= 2).mean()), 3))
        sync["pass"] = bool(sync["median_frames"] <= 2 and sync["p95_frames"] <= 4 and not ahead)
    else:
        sync["pass"] = False
else:
    sync.update(vs="own lyrics.json", pass_=None)
    sync["pass"] = bool(mk) and not ahead
G["lyric-sync-2f"] = sync
# ---- cut-on-strong-beat-90
au = load_json(vd / a.audio, {})
def cut_ratio(downs):
    downs = np.array(downs or [0.0])
    cuts = sorted({round(s["t0"], 3) for s in ml["scenes"] if s["t0"] > 0.05} | {round(t["t"], 3) for t in ml["transitions"]})
    rows = [(c, round(float(np.min(np.abs(downs - c)) * fps), 2)) for c in cuts]
    ok = [r for r in rows if r[1] <= a.tol_cut]
    return {"cuts": len(rows), "on_downbeat": len(ok), "ratio": round(len(ok) / max(len(rows), 1), 3), "off": [r for r in rows if r[1] > a.tol_cut]}
cut = cut_ratio(au.get("downbeats") or au.get("downbeats_s"))
cut["pass"] = cut["ratio"] >= 0.9
if a.truth_audio:
    cut["vs_truth_audio"] = cut_ratio(load_json(pathlib.Path(a.truth_audio)).get("downbeats"))
G["cut-on-strong-beat-90"] = cut
# ---- carrier-unique
car = lyr.get("carriers", [])
by = {}
for c in car:
    by.setdefault(c["scene"], set()).add(c["carrier"])
allc = [c for s in by.values() for c in s]
dup = sorted({c for c in allc if allc.count(c) > 1})
lyric_scenes = {m["scene"] for m in marks}
G["carrier-unique"] = {"scenes": len(by), "carriers": {k: sorted(v) for k, v in by.items()}, "duplicates": dup,
                       "missing": sorted(lyric_scenes - set(by)), "pass": bool(by) and not dup and not (lyric_scenes - set(by))}
# ---- style-bible
tm = vd / "TREATMENT.md"
miss = [s["id"] for s in ml["scenes"] if not tm.exists() or s["id"] not in tm.read_text(encoding="utf-8")]
G["style-bible"] = {"exists": tm.exists(), "scenes_missing": miss, "pass": tm.exists() and not miss}
rep = {"gate": "lyric-mv", "pass": all(g["pass"] for g in G.values()), "fps": fps, "gates": G}
dump_json(vd / "qa/lyric-gates.json", rep)
print(json.dumps({"pass": rep["pass"], **{k: v["pass"] for k, v in G.items()},
                  "sync": {k: sync.get(k) for k in ("median_frames", "p95_frames", "ahead_of_voice")}, "cut_ratio": cut["ratio"]}, ensure_ascii=False))
sys.exit(0 if rep["pass"] else 1)
