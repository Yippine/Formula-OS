#!/usr/bin/env python3
"""PaceGate — 故事片語速閘（audit_all 內）。

教學片的語速本來就在 CompleteGate C4；故事片不跑 Complete（LESSON_ONLY），語速因此漏檢。
本閘（audit_all 只對 genre=story 的片跑；教學片已有 C4）獨立跑同一把尺（complete_gate.pace：speech-stats 有聲＋字幕含停頓，PACE 範圍 SSOT 不變）。
用法：pace_gate.py VDIR   exit 0 過｜1 不過
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from xpkg_scripts import use_scripts  # noqa: E402

use_scripts("videos-contract", "cfg_gate.py")
import complete_gate as G  # noqa: E402
import cfg_gate as C  # noqa: E402


def stale_clauses(vd, sub) -> str | None:
    """StaleClausesLaw：字幕 clauses 比 combined.wav 舊＝配音重建後沒重跑 clause_cues，含停頓會用舊時間算而誤判。"""
    comb = Path(vd) / "audio" / "voice" / "combined.wav"
    if not sub or not comb.is_file():
        return None
    old = [p for p in sub[:1] if p.stat().st_mtime + 1 < comb.stat().st_mtime]
    if not old:
        return None
    return "%s 比 audio/voice/combined.wav 舊（配音已重建）→ 先重跑 clause_cues 重建字幕時間再跑 PaceGate" % old[0].name


def run(vd, voiced_only_if_stale=False) -> dict:
    """voiced_only_if_stale＝字幕比配音舊時不報錯，只判有聲語速、略過含停頓（pace_fit 複驗用；正式稽核維持擋）。"""
    vd = Path(vd)
    sub = sorted((vd / "subs").glob("*.clauses.json")) if (vd / "subs").is_dir() else []
    stale = stale_clauses(vd, sub)
    if stale and voiced_only_if_stale:
        sub = []
    elif stale:
        return {"ok": False, "lang": C.film_lang(vd) or "en", "rates": {}, "issues": [stale], "stale": True}
    cues = G.load_cues(sub[0] if sub else None)
    lang = C.film_lang(vd) or "en"
    return G.pace(vd / "audio" / "voice" / "speech-stats.json", cues, lang)


def main(argv=None) -> int:
    a = list(argv if argv is not None else sys.argv[1:])
    if not a:
        print(__doc__)
        return 2
    try:
        r = run(a[0])
    except Exception as e:  # noqa: BLE001 — 閘出錯＝不過
        print("PaceGate 不過：閘出錯 %s: %s" % (type(e).__name__, e))
        return 1
    if r["ok"]:
        print("✔ PaceGate：語速在範圍 %s" % r["rates"])
        return 0
    print("PaceGate 不過：" + "；".join(r["issues"]))
    return 1


if __name__ == "__main__":
    sys.exit(main())
