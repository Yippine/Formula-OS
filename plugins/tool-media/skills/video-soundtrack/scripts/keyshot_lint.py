#!/usr/bin/env python3
"""keyshot_lint.py — KeyShotSfxLaw（261114 i33）：講稿／鏡頭寫到「聽得到的狀態變化」，cue-sheet 就必須有對應音效。

使用者回饋。
做法：掃口白時間軸（text-to-speech segments-timeline.json）與可選的鏡頭卡／幕表文字，命中關鍵詞的段落，
在 [段首 −1.5 s, 段尾 +1.5 s] 內須有 kind 屬於對應家族的 cue；缺 → 列出並建議 cue（frame＝段首，kind＝建議值）。
純標準庫，可單獨跑或由 qg6.py（A12）呼叫。

用法：keyshot_lint.py --video-dir DIR [--timeline audio/voice/segments-timeline.json] [--cue comp/cue-sheet.json] [--fps 30]
      [--scenes design/shots.json]   # 可選：[{t0,t1,text}]，鏡頭卡裡沒有口白的動作（例：燈突然熄滅）
退出碼：0 全有；1 有缺（stdout 末行 KEYSHOT_MISSING n）。
"""
import argparse
import json
import re
import sys
from pathlib import Path

# 關鍵詞 → (建議 kind, 可接受的 kind 家族)
KEYSHOTS = [
    (r"停電|斷電|跳電|熄燈|燈(全)?(滅|熄|暗了|黑了)|電(突然)?沒了|一片漆黑|blackout|power (?:goes |went )?out|power di(?:es|ed)|lights? (?:go|went) out",
     "powerdown", {"powerdown", "blackout", "power_off", "outage", "impact", "hit", "switch", "click"}),
    (r"來電|復電|燈(又)?亮|開燈|電來了|lights? (?:come|came) (?:back )?on|power (?:comes )?back",
     "powerup", {"powerup", "power_on", "lights_on", "switch", "click"}),
    (r"(燈|燈管|燈泡)(在)?閃|忽明忽暗|閃爍|flicker", "flicker", {"flicker", "powerdown", "powerup"}),
    (r"打雷|雷聲|閃電|雷(劈|響)|thunder|lightning", "impact", {"impact", "hit", "boom", "thud", "drop"}),
    (r"敲門|knock", "hit", {"hit", "thud", "impact", "click"}),
    (r"(關|甩|摔)(上)?門|門(被)?(關|甩)上|slams? the door", "impact", {"impact", "hit", "thud", "boom"}),
    (r"(手機|電話)(響|震動|叮)|通知(聲|跳出)|訊息(進來|跳出)|phone (?:rings|buzzes)", "pop", {"pop", "click", "tick", "chime", "bell"}),
    (r"(玻璃|杯子|盤子)(碎|破)|摔(碎|破)|shatter", "impact", {"impact", "hit", "boom"}),
    (r"拍桌|撞(到|上)|摔倒|crash", "hit", {"hit", "impact", "thud", "boom"}),
    (r"快門|拍照|咔嚓|snap a photo", "shutter", {"shutter", "click"}),
    (r"鐘聲|敲鐘|頌缽|bell rings", "bell", {"bell", "chime", "gong", "bowl"}),
]
WINDOW_S = 1.5


def load(p, default):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def lint(timeline, cues, fps, scenes=None):
    items = [{"t0": t["cum_start_sec"], "t1": t["cum_start_sec"] + t.get("duration_sec", 0), "text": t["text"] + " " + (t.get("gloss") or ""), "src": f"seg {t['index']}"}
             for t in timeline if t.get("kind") == "speech"]
    items += [{"t0": float(s.get("t0", s.get("start", 0))), "t1": float(s.get("t1", s.get("end", 0))),
               "text": str(s.get("text") or s.get("action") or s.get("desc") or ""), "src": "scene"} for s in (scenes or [])]
    cue_t = [(c["frame"] / fps, str(c.get("kind", "")).lower()) for c in cues]
    missing, ok = [], []
    for it in items:
        for pat, kind, fam in KEYSHOTS:
            m = re.search(pat, it["text"], re.I)
            if not m:
                continue
            hit = [k for t, k in cue_t if it["t0"] - WINDOW_S <= t <= it["t1"] + WINDOW_S and k in fam]
            row = {"src": it["src"], "t0": round(it["t0"], 2), "word": m.group(0), "text": it["text"][:40], "need": kind}
            if hit:
                ok.append(dict(row, cue=hit[0]))
            else:
                missing.append(dict(row, suggest={"frame": int(round(it["t0"] * fps)), "kind": kind, "intensity": 0.8,
                                                  "scene": it["src"]}))
    return {"pass": not missing, "missing": missing, "covered": ok}


def auto_cues(events, vd, fps):
    """A12 預防：口白寫到停電／燈閃／打雷等（keyshot_lint）而 cue-sheet 缺對應 cue → 混音時自動補（comp/cue-sheet.json 會被 meta.py 每次重產，
    故補在記憶體、不改該檔；補入的 cue 進 mix log 的 sfx_events，QG6 A12 以落地事件判）。"""
    tp = Path(vd) / "audio" / "voice" / "segments-timeline.json"
    if not tp.exists(): return events
    tl = load(tp, [])
    tl = tl["segments"] if isinstance(tl, dict) else tl
    miss = lint(tl, events, fps)["missing"]
    add = [dict(m["suggest"], auto="keyshot") for m in miss]
    for m in miss:
        print(f"自動補 cue（KeyShotSfxLaw）@{m['t0']}s「{m['word']}」→ {m['suggest']['kind']}", file=sys.stderr)
    return list(events) + add


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video-dir", default=".")
    ap.add_argument("--timeline"); ap.add_argument("--cue"); ap.add_argument("--scenes"); ap.add_argument("--fps", type=int, default=30)
    a = ap.parse_args(argv)
    vd = Path(a.video_dir)
    tl = load(a.timeline or vd / "audio" / "voice" / "segments-timeline.json", [])
    cues = load(a.cue or vd / "comp" / "cue-sheet.json", [])
    if isinstance(cues, dict):
        cues = cues.get("cues") or cues.get("events") or []
    sc = load(a.scenes, []) if a.scenes else []
    r = lint(tl, cues, a.fps, sc)
    for m in r["missing"]:
        print(f"缺音效 {m['src']} @{m['t0']}s「{m['word']}」→ 建議 cue {json.dumps(m['suggest'], ensure_ascii=False)}")
    print(f"KEYSHOT_MISSING {len(r['missing'])}" if r["missing"] else f"KEYSHOT_OK {len(r['covered'])} 處關鍵鏡頭有音效")
    return 0 if r["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
