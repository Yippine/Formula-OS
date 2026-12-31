#!/usr/bin/env python3
"""AtomCheck — 發片系列帳主題原子性檢查（唯讀；AtomLaw，SSOT＝video-audit/references/pool-gate.formula.md）。

一個原子主題＝約 3 分鐘可把它在池子裡的內容完整講完：口播 ≈ 780 字（650–950，@ 260 字/分）。
池側量法（零 LLM）：主題 notes 的要點（##–#### 小節，無小節取條列；pool_gate.points）按「該 note 被幾個主題共用」均分
  → P＝本主題分到的要點數；S＝分到的池字數。每要點口播約 65–195 字 → 一部原子片容得下 4–12 點。
判定：P > 16 → 過大（拆）；P < 3 且 S < 600 → 過小（併）；12 < P ≤ 16 或 3 ≤ P < 4 → 邊界（警告）；無 notes → 無池（不判）。
用法：video_slate_atom.py [--slate Y] [--json] [--only big|small|warn]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from video_paths import _xpkg_dirs  # noqa: E402

# video-audit 屬 tool-media 包，外掛安裝後不同層（XpkgLocateLaw）
sys.path[:0] = [str(d / "scripts") for d in _xpkg_dirs("video-audit", HERE.parents[2]) if (d / "scripts").is_dir()][:1]
import pool_gate as pg  # noqa: E402

TH = {"big": 16, "warn_hi": 12, "ok_lo": 4, "small": 3, "small_size": 600}


def default_slate() -> Path:
    return Path.home().joinpath(*pg.SLATE_PARTS)


def judge(p: float, s: float) -> str:
    if p > TH["big"]:
        return "big"
    if p < TH["small"] and s < TH["small_size"]:
        return "small"
    if p > TH["warn_hi"] or p < TH["ok_lo"]:
        return "warn"
    return "ok"


def run(slate: Path) -> list:
    import yaml_fast
    its = (yaml_fast.safe_load(slate.read_text(encoding="utf-8")) or {}).get("items") or []
    topics = [t for t in its if t.get("section") == "topics" and not t.get("merged_into") and t.get("kind") != "dropped"]
    share = Counter(n for t in topics for n in set(t.get("notes") or []))
    root = slate.parents[3].parent   # ~/.ai-core/personas/ray/ledgers → ~
    cache, out = {}, []
    for t in topics:
        notes = t.get("notes") or []
        if not notes:
            out.append({"id": t["id"], "title": t.get("title"), "verdict": "no-pool"})
            continue
        P = S = 0.0
        for n in notes:
            q = root / n
            if n not in cache:
                txt = q.read_text(encoding="utf-8", errors="replace") if q.is_file() else ""
                cache[n] = (len(pg.points(txt)), pg.size(txt))
            P += cache[n][0] / share[n]
            S += cache[n][1] / share[n]
        out.append({"id": t["id"], "title": t.get("title"), "channel": t.get("channel"), "notes": len(notes),
                    "points": round(P, 1), "size": round(S), "verdict": judge(P, S)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--slate", type=Path, default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--only", choices=["big", "small", "warn"])
    a = ap.parse_args(argv)
    rows = run(a.slate or default_slate())
    c = Counter(r["verdict"] for r in rows)
    sel = [r for r in rows if r["verdict"] == a.only] if a.only else [r for r in rows if r["verdict"] in ("big", "small")]
    if a.json:
        print(json.dumps({"summary": c, "rows": sel}, ensure_ascii=False, indent=1))
    else:
        print("AtomCheck " + "，".join(f"{k} {v}" for k, v in sorted(c.items())))
        for r in sel:
            print(f'  {r["verdict"]:5} {r["id"]:28} P={r.get("points")} S={r.get("size")} {r.get("title")}')
    return 0


if __name__ == "__main__":
    sys.exit(main())
