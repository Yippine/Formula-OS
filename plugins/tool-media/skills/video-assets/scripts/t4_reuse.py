#!/usr/bin/env python3
"""T4 本人照一片一用（OnePhotoOneFilmLaw，261107 r4 QG7 S-6）：同一張本人修圖照（帳上 identifiable_person＋self_authorized 影像）
不得同時出現在兩部片（r4：同一張照片 同時當造型短片畫面與心靈片簽名，心靈頻道語氣跑掉）。

比對＝感知雜湊（16×16 dHash，256 bit；裁切／縮放／轉檔後仍為同一張，r4 實測距離 0），距離 ≤ --max-dist（預設 24）視為同一張。
刻意回扣：該列加 "reuse_intent": "說明"（例：系列梗回扣）即放行，報告列 info。
用法：t4_reuse.py <video-dir> [--root <影片根，預設 video-dir 上一層>] [--max-dist 24] [--json]
exit：0 無衝突／1 有未聲明的跨片共用／2 用法錯誤。qg2.py 以 LG14 掛載。
"""
import argparse, json, pathlib, sys

PERSON_FLAGS = {"identifiable_person", "self_authorized"}
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}


def dhash(path, n=16):
    from PIL import Image
    import numpy as np
    im = Image.open(path).convert("L").resize((n + 1, n))
    a = np.asarray(im, dtype=int)
    return (a[:, 1:] > a[:, :-1]).flatten()


def person_rows(video_dir):
    vd = pathlib.Path(video_dir)
    p = vd / "assets.ledger.json"
    if not p.exists():
        return []
    try:
        rows = json.loads(p.read_text(encoding="utf-8")).get("rows", [])
    except ValueError:
        return []
    out = []
    for r in rows:
        f = vd / r.get("path", "")
        if PERSON_FLAGS <= set(r.get("flags") or []) and f.suffix.lower() in IMG_EXT and f.is_file():
            out.append((r, f))
    return out


def find_reuse(video_dir, root=None, max_dist=24):
    """→ [{row, path, other_film, other_path, dist, intent}]；只比對本片 × 其他片（同片內多次使用不算）。"""
    vd = pathlib.Path(video_dir).resolve()
    root = pathlib.Path(root).resolve() if root else vd.parent
    mine = [(r, f, dhash(f)) for r, f in person_rows(vd)]
    if not mine:
        return []
    hits = []
    for od in sorted(p for p in root.iterdir() if p.is_dir() and p.resolve() != vd and (p / "assets.ledger.json").exists()):
        for orow, of in person_rows(od):
            try:
                oh = dhash(of)
            except Exception:
                continue
            for r, f, h in mine:
                d = int((h != oh).sum())
                if d <= max_dist:
                    hits.append({"row": r.get("id"), "path": r.get("path"), "other_film": od.name, "other_path": orow.get("path"),
                                 "dist": d, "intent": r.get("reuse_intent") or orow.get("reuse_intent")})
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video_dir"); ap.add_argument("--root"); ap.add_argument("--max-dist", type=int, default=24)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if not pathlib.Path(a.video_dir).is_dir():
        print("ERROR: 找不到 %s" % a.video_dir, file=sys.stderr); return 2
    hits = find_reuse(a.video_dir, a.root, a.max_dist)
    bad = [h for h in hits if not h["intent"]]
    print(json.dumps({"law": "OnePhotoOneFilmLaw", "pass": not bad, "hits": hits}, ensure_ascii=False, indent=1 if a.json else None))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
