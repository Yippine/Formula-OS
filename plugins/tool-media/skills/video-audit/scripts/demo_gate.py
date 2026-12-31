#!/usr/bin/env python3
"""DemoGate — room-kit 展示片（有 design/room.json、無講稿）專用閘：Integrity／Tech／Bilingual。

SSOT：video-audit/SKILL.md Step 4.5 DemoProfileLaw（261122）
  Integrity  comp/data/spec.js 字幕非空、時序遞增不重疊、落在片長內；mix.wav／成片有音軌且與影片時長差 ≤ 0.5 s；字幕覆蓋配音（片尾空白 ≤ 3 s）
  Tech       成片 1920x1080、時長與 manifest 差 ≤ 0.5 s、響度 −14 LUFS ±1（同 qa.py A1）、true peak ≤ −1.5 dBTP（同 qa.py A2）
  Bilingual  每條字幕中英皆有、中文不以標點開頭（同 bilingual_gate L1）
用法：demo_gate.py VDIR [--only integrity,tech,bilingual]；exit 1＝任一不過；缺輸入＝不過（展示片輸入是自己產的，缺＝壞）。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

for _p in Path(__file__).resolve().parents:
    if (_p / "video-create" / "assets" / "v6-kit" / "namecard_canon.py").is_file():
        sys.path.insert(0, str(_p / "video-create" / "assets" / "v6-kit")); break
try:
    import namecard_canon as NC  # noqa: E402  名稱卡字樣正本（NameCardCanon；在 core-video 包，缺則略過核對）
except ImportError:
    NC = None

LUFS_TARGET, LUFS_TOL, TP_MAX = -14.0, 1.0, -1.5
DUR_TOL, TAIL_MAX = 0.5, 3.0
PUNCT_START = "，。、；：！？）」』》,.;:!?)]}"


def load_spec(vd: Path) -> dict:
    t = (vd / "comp" / "data" / "spec.js").read_text(encoding="utf-8")
    return json.loads(re.search(r"=\s*(\{.*\})\s*;?\s*$", t, re.S).group(1))


def probe(mp4: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,duration", "-of", "json", str(mp4)], capture_output=True, text=True)
    st = json.loads(r.stdout or "{}").get("streams", [])
    v = next((s for s in st if s["codec_type"] == "video"), {})
    a = next((s for s in st if s["codec_type"] == "audio"), {})
    return {"w": v.get("width"), "h": v.get("height"), "vdur": float(v.get("duration", 0) or 0), "adur": float(a["duration"]) if a else None}


def loudness(mp4: Path) -> tuple[float, float] | None:
    el = subprocess.run(["ffmpeg", "-nostats", "-i", str(mp4), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r"I:\s+(-?[\d.]+) LUFS[\s\S]*?Peak:\s+(-?[\d.]+) dBFS", el.split("Summary:")[-1])
    return (float(m.group(1)), float(m.group(2))) if m else None


def sub_errors(subs: list[dict], dur: float) -> list[str]:
    """純函式：字幕時序檢查。"""
    if not subs:
        return ["字幕為空"]
    errs, prev = [], 0.0
    for i, s in enumerate(subs):
        t0, t1 = float(s["t0"]), float(s["t1"])
        if not t0 < t1:
            errs.append(f"字幕 {i} 起訖顛倒")
        if t0 < prev - 0.01:
            errs.append(f"字幕 {i} 與前一條重疊／亂序")
        if t1 > dur + 0.1:
            errs.append(f"字幕 {i} 超出片長")
        prev = t1
    if dur - prev > TAIL_MAX:
        errs.append(f"字幕在 {prev:.1f}s 結束，片尾 {dur - prev:.1f}s 無字幕（配音可能未覆蓋）")
    return errs[:5]


def bilingual_errors(subs: list[dict]) -> list[str]:
    errs = []
    for i, s in enumerate(subs):
        zh, en = str(s.get("zh", "")).strip(), str(s.get("en", "")).strip()
        if not zh or not en:
            errs.append(f"字幕 {i} 缺中或英")
        elif zh[0] in PUNCT_START:
            errs.append(f"字幕 {i} 中文以標點開頭")
    return errs[:5]


def mp4_of(vd: Path) -> Path | None:
    c = sorted((vd / "out").glob("*.mp4"), key=lambda p: p.stat().st_mtime) if (vd / "out").is_dir() else []
    return c[-1] if c else None


def run(vd: Path, only=("integrity", "tech", "bilingual")) -> dict:
    res, mp4 = {}, mp4_of(vd)
    try:
        spec = load_spec(vd)
    except Exception as e:
        return {k.capitalize(): {"ok": False, "msg": f"讀不到 comp/data/spec.js：{type(e).__name__}"} for k in only}
    subs, dur = spec.get("subs") or [], float(spec.get("dur", 0))
    tl = vd / "comp" / "data" / "timeline.js"   # DemoSpecLaw（261125）：v6／v7 樣片字幕與片長在 timeline.js（room-kit 在 spec.js）
    if not subs and tl.is_file():
        t = json.loads(re.search(r"=\s*(\{.*\})\s*;?\s*$", tl.read_text(encoding="utf-8"), re.S).group(1))
        subs, dur = t.get("subs") or [], float(t.get("dur", dur) or dur)
    pr = probe(mp4) if mp4 else None
    if "integrity" in only:
        errs = sub_errors(subs, dur)
        if not any((vd / "audio" / x).is_file() for x in ("mix.wav", "mix/mix.wav")):
            errs.append("缺 audio/mix.wav")
        if pr is None:
            errs.append("缺成片 mp4")
        elif pr["adur"] is None:
            errs.append("成片無音軌")
        elif abs(pr["adur"] - pr["vdur"]) > DUR_TOL:
            errs.append(f"音軌 {pr['adur']:.1f}s 與影片 {pr['vdur']:.1f}s 差 > {DUR_TOL}s")
        if NC and not spec.get("nameOverride"):   # NameCardCanon：名稱卡字樣須等於歷來字樣
            card = {n["who"]: [n.get("b", ""), n.get("s", "")] for n in spec.get("names") or [] if n.get("b")}
            errs += NC.card_errors(card)
            errs += [f"舊式名稱卡 {n.get('who')}「{n.get('text')}」無法核對字樣（改用 namecard）" for n in spec.get("names") or [] if not n.get("b")]
        res["Integrity"] = {"ok": not errs, "msg": "；".join(errs)}
    if "tech" in only:
        errs = []
        if pr is None:
            errs.append("缺成片 mp4")
        else:
            if (pr["w"], pr["h"]) != (1920, 1080):
                errs.append(f"解析度 {pr['w']}x{pr['h']} ≠ 1920x1080")
            man = vd / "render.manifest.json"
            mj = json.loads(man.read_text(encoding="utf-8")) if man.is_file() else {}
            md = float(mj.get("dur") or (mj.get("spec") or {}).get("dur_s") or dur)   # v6 render.py manifest：spec.dur_s
            if abs(pr["vdur"] - md) > DUR_TOL:
                errs.append(f"時長 {pr['vdur']:.1f}s 與 manifest {md:.1f}s 差 > {DUR_TOL}s")
            lo = loudness(mp4)
            if lo is None:
                errs.append("量不到響度")
            else:
                if abs(lo[0] - LUFS_TARGET) > LUFS_TOL:
                    errs.append(f"響度 {lo[0]:.1f} LUFS（目標 {LUFS_TARGET:.0f}±{LUFS_TOL:.0f}）")
                if lo[1] > TP_MAX:
                    errs.append(f"true peak {lo[1]:.1f} dBTP > {TP_MAX}")
        res["Tech"] = {"ok": not errs, "msg": "；".join(errs)}
    if "bilingual" in only:
        errs = bilingual_errors(subs)
        res["Bilingual"] = {"ok": not errs, "msg": "；".join(errs)}
    return res


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dir"); ap.add_argument("--only", default="integrity,tech,bilingual")
    a = ap.parse_args(argv)
    res = run(Path(a.dir).resolve(), tuple(a.only.split(",")))
    for k, v in res.items():
        print(("✅ " if v["ok"] else "❌ FAIL ") + k + (f"：{v['msg']}" if v["msg"] else ""))
    return 0 if all(v["ok"] for v in res.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
