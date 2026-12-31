#!/usr/bin/env python3
"""text_dominant_calib.py — TextDominant 門檻校準（i02 §4.4／P2；零 LLM、只讀圖片）。

輸入：標註 CSV（path,label[,note]；label ∈ text｜image），通常由一次性 haiku 看圖標註或使用者手標。
流程：image_entity.text_metrics 批次量 r（文字框面積比）／n（框數）→ 快取 → 網格搜尋 (r_text, r_image, n_text)
      → 目標＝誤判數×10＋灰區數（灰區＝交 AI 看圖的成本；誤判＝去向錯，權重高）→ 報告；--write 固化到
      images-contract/references/text-dominant.json（附樣本數、誤判率、灰區率、日期）。

用法：
  text_dominant_calib.py --labels L.csv [--cache M.json] [--write] [--err-weight 10]
  text_dominant_calib.py --labels L.csv --eval        # 只用現行門檻評估（不搜尋）
Exit：0 ok｜2 用法錯｜3 OCR venv 不在（無法量測）
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import image_entity as ie  # noqa: E402


def _opt(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default


def load_labels(p: Path) -> list[tuple[str, str]]:
    with open(p, encoding="utf-8") as fh:
        return [(r["path"], r["label"].strip()) for r in csv.DictReader(fh) if (r.get("label") or "").strip() in ("text", "image")]


def metrics(paths: list[str], cache: Path | None) -> dict:
    got = json.loads(cache.read_text(encoding="utf-8")) if cache and cache.is_file() else {}
    todo = [p for p in paths if p not in got]
    if todo:
        if not ie._ocr_python():
            print("OCR venv 不在（note-from-pdf/scripts/ocr_setup.sh）", file=sys.stderr)
            raise SystemExit(3)
        res = ie.text_metrics([Path(p) for p in todo], ie.td_cfg()["max_side"])
        got.update({p: res[str(Path(p))] for p in todo if str(Path(p)) in res})      # 量測結果的鍵是正規化路徑，換回原字串
        if cache:
            cache.write_text(json.dumps(got, ensure_ascii=False, indent=1), encoding="utf-8")
    return got


def evaluate(data, cfg):
    err, gray, rows = 0, 0, []
    for path, label, m in data:
        v, why = ie.td_verdict(m["r"], m["n"], cfg)
        if v == "uncertain":
            gray += 1
        elif v != label:
            err += 1
        rows.append((path, label, v, m["r"], m["n"], why))
    return err, gray, rows


def search(data, w):
    best = None
    for rt in [x / 100 for x in range(8, 91, 1)]:
        for ri in [x / 1000 for x in range(5, 81, 5)]:
            if ri >= rt:
                continue
            for nt in list(range(5, 81, 5)) + [10 ** 6]:
                cfg = {"r_text": rt, "r_image": ri, "n_text": nt}
                e, g, _ = evaluate(data, cfg)
                score = (e * w + g, abs(rt - 0.25) + abs(ri - 0.05) + abs(nt - 15) / 100)   # 同分取最接近起始值者
                if best is None or score < best[0]:
                    best = (score, cfg, e, g)
    return best


def main(argv) -> int:
    lp = _opt(argv, "--labels")
    if not lp:
        print(__doc__)
        return 2
    labels = load_labels(Path(lp))
    m = metrics([p for p, _ in labels], Path(_opt(argv, "--cache")) if _opt(argv, "--cache") else None)
    data = [(p, lab, m[p]) for p, lab in labels if p in m and "error" not in m[p]]
    cur = ie.td_cfg()
    e0, g0, _ = evaluate(data, cur)
    print(f"樣本 {len(data)}（text {sum(1 for d in data if d[1] == 'text')}／image {sum(1 for d in data if d[1] == 'image')}）")
    print(f"現行門檻 r_text={cur['r_text']} r_image={cur['r_image']} n_text={cur['n_text']} → 誤判 {e0}、灰區 {g0}")
    if "--eval" in argv:
        cfg = cur
    else:
        _, cfg, e, g = search(data, float(_opt(argv, "--err-weight", 10)))
        print(f"校準門檻 r_text={cfg['r_text']} r_image={cfg['r_image']} n_text={cfg['n_text']} → 誤判 {e}、灰區 {g}")
    e, g, rows = evaluate(data, {**cur, **cfg})
    for path, lab, v, r, n, why in rows:
        if v != lab:
            print(f"  {'灰區' if v == 'uncertain' else '誤判'}  標={lab} 判={v}  r={r:.3f} n={n}  {Path(path).name}")
    if "--write" in argv and "--eval" not in argv:
        out = {**ie.TD_DEFAULT, **cfg, "calibrated": True,
               "_meta": {"date": date.today().isoformat(), "samples": len(data), "errors": e, "gray": g,
                         "error_rate": round(e / max(1, len(data)), 3), "gray_rate": round(g / max(1, len(data)), 3),
                         "labels": "haiku 看圖標註（固定題：主要價值是文字還是畫面）", "rule": "r≤r_image→圖；n≥n_text→文；r≥r_text→文；其餘灰區"}}
        ie.TD_CFG.parent.mkdir(parents=True, exist_ok=True)
        ie.TD_CFG.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"已寫入 {ie.TD_CFG}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
