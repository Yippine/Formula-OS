#!/usr/bin/env python3
"""FugIterLaw 彙整（references/first-user-gate.md §4）：掃全部製作目錄 first-gate.md（version ≥ 2），
列出「使用者常改的建議格」與「預演用量偏差」，達門檻者標為定型／校準候選（只報告，不改檔）。

usage: fug_stats.py [--type <genre slug>] [--min-n 5] [--agree 0.6] [--drift 0.3] [--root <videos 根>] [--json]
       fug_stats.py --plan <genre slug> --dur S --scenes N [--asset-rich]   → 依 types.yaml previz_scale 算 FUG D 區建議用量（previz_plan）
exit: 0 ok（含 0 筆）｜2 用法錯誤
"""
import argparse, collections, json, pathlib, sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "videos-contract/scripts"))
import video_paths  # noqa: E402


def front(p):
    t = p.read_text(encoding="utf-8")
    if not t.startswith("---"):
        return {}
    try:
        return yaml.safe_load(t.split("---", 2)[1]) or {}
    except yaml.YAMLError:
        return {}


def gates(root):
    seen = set()
    for p in sorted(root.glob("**/resources/*/first-gate.md")):
        r = p.resolve()
        if r not in seen:
            seen.add(r)
            yield p


def direction(sug, cho):
    if str(sug) == str(cho):
        return "same"
    try:
        a, b = float(str(sug).rstrip("s")), float(str(cho).rstrip("s"))
        return "up" if b > a else "down" if b < a else "same"
    except ValueError:
        return "=%s" % cho  # 類別值：改成同一個值才算一致


def previz_plan(genre, dur, scenes, asset_rich=False):
    """PrevizScaleLaw 起始比例表 → {v1, v2_s, v3_s}（規則見 types.yaml previz_scale 註解）。"""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from fa_common import load_registry
    sc = load_registry().get("previz_scale") or {}
    k = sc.get(genre) or sc["default"]
    v1 = k["v1_base"] + (-(-scenes // k["v1_per"]) if k["v1_per"] else 0) - int(bool(asset_rich))
    v1 = max(1, min(k["v1_max"], v1))
    cond = str(k["v2"])
    v2 = dur if cond == "on" or (cond.startswith("dur>") and dur > float(cond[4:])) else 0
    v3 = 0 if not k["v3_ratio"] else round(max(k["v3_min"], min(k["v3_max"], k["v3_ratio"] * dur)), 1)
    return {"v1": v1, "v2_s": v2, "v3_s": v3}


def collect(root, only_type=None):
    """→ ({type: [front]}, 略過份數)；只收 version ≥ 2 且已過閘者。"""
    films, skipped = collections.defaultdict(list), 0
    for p in gates(root):
        f = front(p)
        if f.get("gate") != "first-user-gate" or int(f.get("version") or 1) < 2 or f.get("status") != "passed":
            skipped += 1
            continue
        if not only_type or f.get("type") == only_type:
            f["_path"] = str(p)
            films[f.get("type") or "?"].append(f)
    return films, skipped


def override_report(fs, min_n, agree):
    n, cells = len(fs), collections.defaultdict(list)
    for o in (o for f in fs for o in (f.get("overrides") or [])):
        d = direction(o.get("suggested"), o.get("chosen"))
        if d != "same":  # 記了但沒真的改，不算
            cells[o.get("cell")].append(d)
    rep = {}
    for c, dirs in sorted(cells.items()):
        top, k = collections.Counter(dirs).most_common(1)[0]
        rep[c] = {"changed": len(dirs), "of": n, "top": top, "agree": round(k / n, 2), "candidate": n >= min_n and k / n >= agree}
    return rep


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def drift_report(fs, min_n, drift):
    rep = {}
    for layer in ("v1", "v2_s", "v3_s"):
        pairs = [((f.get("previz_plan") or {}).get(layer), (f.get("previz_actual") or {}).get(layer)) for f in fs]
        pairs = [(p_, q) for p_, q in pairs if _num(p_) and _num(q) and p_ > 0]
        if pairs:
            d = sum((q - p_) / p_ for p_, q in pairs) / len(pairs)
            rep[layer] = {"n": len(pairs), "mean_drift": round(d, 2), "candidate": len(pairs) >= min_n and abs(d) >= drift}
    return rep


def print_report(out):
    print("FUG 迭代彙整：%s（略過 v1／未過閘 %d 份）" % (out["root"], out["skipped_v1_or_pending"]))
    if not out["types"]:
        print("尚無 version 2 已過閘的 first-gate.md；照起始值使用。")
    for t, r in out["types"].items():
        print("\n[%s] %d 片" % (t, r["films"]))
        for c, x in r["overrides"].items():
            print("  %-4s 改 %d/%d 次，最常見 %s（一致 %.0f%%）%s" % (c, x["changed"], x["of"], x["top"], x["agree"] * 100, "  ← 定型候選" * x["candidate"]))
        for l, x in r["previz_drift"].items():
            print("  previz %-5s n=%d 平均偏差 %+.0f%%%s" % (l, x["n"], x["mean_drift"] * 100, "  ← 校準候選（改 types.yaml previz_scale）" * x["candidate"]))
        if r["previz_rejected"]:
            print("  被否決層：%s" % "、".join("%s×%d" % kv for kv in r["previz_rejected"].items()))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", metavar="GENRE"); ap.add_argument("--dur", type=float); ap.add_argument("--scenes", type=int)
    ap.add_argument("--asset-rich", action="store_true")
    ap.add_argument("--type"); ap.add_argument("--min-n", type=int, default=5)
    ap.add_argument("--agree", type=float, default=0.6); ap.add_argument("--drift", type=float, default=0.3)
    ap.add_argument("--root"); ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.plan:
        if a.dur is None or a.scenes is None:
            ap.error("--plan 需 --dur 與 --scenes")
        print(json.dumps(previz_plan(a.plan, a.dur, a.scenes, a.asset_rich), ensure_ascii=False)); return 0
    root = pathlib.Path(a.root).expanduser() if a.root else video_paths.videos_root()
    films, skipped = collect(root, a.type)
    out = {"root": str(root), "skipped_v1_or_pending": skipped, "types": {}}
    for t, fs in sorted(films.items()):
        rej = collections.Counter(x for f in fs for x in ((f.get("previz_actual") or {}).get("rejected") or []))
        out["types"][t] = {"films": len(fs), "overrides": override_report(fs, a.min_n, a.agree),
                           "previz_drift": drift_report(fs, a.min_n, a.drift), "previz_rejected": dict(rej)}
    print(json.dumps(out, ensure_ascii=False, indent=1)) if a.json else print_report(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
