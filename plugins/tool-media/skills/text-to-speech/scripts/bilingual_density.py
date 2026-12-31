#!/usr/bin/env python3
"""bilingual_density.py — BilingualDensityLaw（261210 先訂，之後與舊規格比對或合併）：同一句中英配音的有聲時長要對齊（中文略快 7%）。

只用 stdlib＋ffmpeg（量測／調速沿用 pace_fit 同一套）。
  python3 bilingual_density.py --en audio/voice-en --zh audio/voice-zh [--apply] [--method atempo|rubberband] [--role host]
      兩個 tts_segments 輸出目錄（各有 segments-timeline.json＋seg 檔）；逐句以 index 配對（缺 index 退回出現順序）。
基準與判準：以【英文】句有聲秒數為基準；同語義中文略快（ZhPaceFromEnLaw +7%）→ 目標 ratio＝zh/en＝1/1.07≈0.935，
  容忍帶＝目標 ±10%（RATIO_LO／RATIO_HI≈0.84–1.03）。
  任一語有聲 <1.5 s（MIN_SEC）的短句不判（量測雜訊大、反應句本來就長短不一）。
  出界句：目標＝中文有聲秒數＝英文 ÷ 1.07，建議 atempo 因子＝zh/(en÷1.07)；但因子與調完語速仍受 zh 範圍上下限約束
  （FACTOR_LIM、pace_fit RANGES ±SEG_TOL），衝突時以範圍為準 → 印 WARN DENSITY_CLAMPED（句序、需補／減秒數；建議改稿增減字），不硬調過界。
  --apply 只動中文目錄的出界句：原檔備份 pace-raw/、manifest（pace-applied.json）留痕，重跑一律從原檔算、不疊加（pace_fit 同規則）；
  之後同參數重跑 tts_segments.py --resume 重建時間軸／combined。注意：之後再跑 pace_fit --apply 會依單語範圍重判而還原本檔調速 → 順序＝pace_fit → bilingual_density。
輸出 density-report.json（寫在中文目錄）；有出界未處理 → exit 3（DENSITY_OUT_OF_RANGE），--apply 後 exit 0。時間軸若帶 voiced_sec 欄（合成／已量）就直接用，不呼叫 ffmpeg。
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pace_fit as P  # noqa: E402

ZH_FASTER = 0.07
TARGET = 1 / (1 + ZH_FASTER)
RATIO_LO, RATIO_HI = round(TARGET * 0.9, 3), round(TARGET * 1.1, 3)
MIN_SEC = 1.5
EPS = 1e-6


def judge(en_sec, zh_sec, units, rng, ratio=(RATIO_LO, RATIO_HI), min_sec=MIN_SEC):
    """單句判定。回傳 dict：ratio、status（skip|ok|fix|clamped）、factor（建議 atempo）、ratio_after、delta_sec（調後 zh−en，正＝中文仍太長）。
    factor 允許區間 [f_lo, f_hi]＝FACTOR_LIM ∩ 調完語速仍在「範圍±SEG_TOL」（zh 範圍為準，不為對齊犧牲語速）。"""
    if en_sec < min_sec or zh_sec < min_sec:
        return {"ratio": round(zh_sec / en_sec, 3) if en_sec else None, "status": "skip", "factor": 1.0}
    r = zh_sec / en_sec
    out = {"ratio": round(r, 3)}
    if ratio[0] <= r <= ratio[1]:
        return {**out, "status": "ok", "factor": 1.0, "ratio_after": round(r, 3), "delta_sec": round(zh_sec - en_sec * TARGET, 2)}
    rate = units / zh_sec                            # 原始有聲語速（音節／秒）
    lo, hi = rng[0] * (1 - P.SEG_TOL), rng[1] * (1 + P.SEG_TOL)
    f_lo, f_hi = max(P.FACTOR_LIM[0], lo / rate), min(P.FACTOR_LIM[1], hi / rate)
    if f_lo > f_hi + EPS:                            # 原始語速已無可調空間 → 不動
        f = 1.0
    else:
        f = min(max(zh_sec / (en_sec * TARGET), f_lo), f_hi)
    f = round(f, 4)
    ra = zh_sec / f / en_sec
    still = not (ratio[0] - 1e-3 <= ra <= ratio[1] + 1e-3)
    return {**out, "status": "clamped" if still else "fix", "factor": f, "ratio_after": round(ra, 3),
            "delta_sec": round(zh_sec / f - en_sec * TARGET, 2), "rate_after": round(rate * f, 2)}


def _load(d):
    d = Path(d)
    tl = json.loads((d / "segments-timeline.json").read_text(encoding="utf-8"))
    return d, [s for s in tl if s.get("kind") == "speech"]


def _voiced(d, s, raw=None, man=None):
    """帶 voiced_sec 欄就直接用（合成／已量）；否則量檔（中文傳 raw／man → 量原始未調速檔，重跑不疊加）。"""
    if s.get("voiced_sec") is not None:
        return float(s["voiced_sec"])
    f = P.raw_source(d, raw, s["file"], man, s.get("text")) if raw is not None else d / s["file"]
    return P.voiced_sec(f)[0]


def pair_segments(sp_en, sp_zh):
    """以 index 配對；任一邊缺 index 則依出現順序。"""
    if all(s.get("index") is not None for s in sp_en + sp_zh):
        ze = {s["index"]: s for s in sp_zh}
        return [(e, ze[e["index"]]) for e in sp_en if e["index"] in ze]
    return list(zip(sp_en, sp_zh))


def run(a):
    de, sp_en = _load(a.en)
    dz, sp_zh = _load(a.zh)
    pairs = pair_segments(sp_en, sp_zh)
    if len(sp_en) != len(sp_zh) or len(pairs) != len(sp_en):
        print(f"WARN DENSITY_PAIR_MISMATCH 英 {len(sp_en)} 句／中 {len(sp_zh)} 句／配對 {len(pairs)}：只判配到的", file=sys.stderr)
    rng = P.parse_range(a.range).get(a.role) or P.RANGES[("zh", P.role_class(a.role))]
    raw, man = dz / "pace-raw", P.load_manifest(dz)
    rows, clamped, todo = [], [], []
    for e, z in pairs:
        esec, zsec = _voiced(de, e), _voiced(dz, z, raw, man)
        j = judge(esec, zsec, P.SP.seg_units(z, "zh"), rng)
        row = {"index": z.get("index", e.get("index")), "en_sec": round(esec, 2), "zh_sec": round(zsec, 2), **j}
        rows.append(row)
        if j["status"] == "clamped":
            clamped.append(row)
        if j["status"] in ("fix", "clamped") and j["factor"] != 1.0:
            todo.append((z["file"], j["factor"], z.get("text")))
    for r in clamped:
        sign = "減" if r["delta_sec"] > 0 else "補"
        print(f"WARN DENSITY_CLAMPED seg {r['index']}：ratio {r['ratio']}→{r['ratio_after']}，受中文語速範圍限制；"
              f"中文需{sign} {abs(r['delta_sec']):.2f} s → 建議改稿{'刪' if sign == '減' else '加'}字（或調英文句）", file=sys.stderr)
    bad = [r for r in rows if r["status"] in ("fix", "clamped")]
    rep = {"ratio_band": [RATIO_LO, RATIO_HI], "min_sec": MIN_SEC, "zh_range": list(rng[:2]), "segs": rows,
           "n_out": len(bad), "n_clamped": len(clamped)}
    (dz / "density-report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in rep.items() if k != "segs"}, ensure_ascii=False))
    for r in bad:
        print(f"  seg {r['index']}: en {r['en_sec']}s zh {r['zh_sec']}s ratio {r['ratio']} → atempo {r['factor']} ({r['status']})")
    if a.apply and todo:
        for fn, f, text in todo:
            P._backup_and_stretch(dz, raw, fn, f, a.method, man, text)
        (dz / P.MANIFEST).write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
        print("DENSITY_APPLIED → 以同參數重跑 tts_segments.py --resume 重建時間軸／combined")
        return 0
    if todo:
        print(f"DENSITY_OUT_OF_RANGE {len(todo)} → 加 --apply 調中文段速")
        return 3
    print("DENSITY_OK" if not clamped else "DENSITY_OK（餘 clamped 句待改稿）")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--en", required=True); ap.add_argument("--zh", required=True)
    ap.add_argument("--role", default="host"); ap.add_argument("--range", help="覆寫中文範圍（音節／秒）：host=4.8-5.5")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--method", choices=["atempo", "rubberband"], default="atempo")
    sys.exit(run(ap.parse_args()))


if __name__ == "__main__":
    main()
