"""build_v6 的 work/build.json 產出（供 video-endcard-template outro_cues.py 算 outro t0，免手算）。
格式：{"slug","dur","scenes":[{"id","bg","t0","t1"}…],"outro":{"id","t0","t1"}|null,"outro_t0": 秒|null}
outro 幕＝bg=="outro" 或 id=="outro" 的第一列；都沒有則取最後一幕（story-style：幕表最後一列＝收尾卡起點）。"""
import hashlib
import json
from pathlib import Path


def find_outro(scenes):
    for s in scenes:
        if s.get("bg") == "outro" or s.get("id") == "outro":
            return s
    return scenes[-1] if scenes else None


def build_info(slug, dur, scenes):
    rows = [{"id": s["id"], "bg": s.get("bg"), "t0": s["t0"], "t1": s["t1"]} for s in scenes]
    o = find_outro(rows)
    return {"slug": slug, "dur": dur, "scenes": rows, "outro": o, "outro_t0": o["t0"] if o else None}


def write_build_json(vd, slug, dur, scenes):
    p = Path(vd) / "work" / "build.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(build_info(slug, dur, scenes), ensure_ascii=False, indent=1), encoding="utf-8")
    return p


def stale_engine_copies(kit, comp, names):
    """comp 內已存在、但與 kit 正本 sha1 不一致的引擎副本名（舊引擎帶舊規則，如 NameCard titleEnd；覆蓋前警告，新規則重驗一律重跑 build_v6）。"""
    h = lambda f: hashlib.sha1(Path(f).read_bytes()).hexdigest()
    return [n for n in names if (Path(comp) / n).is_file() and (Path(kit) / n).is_file() and h(Path(comp) / n) != h(Path(kit) / n)]
