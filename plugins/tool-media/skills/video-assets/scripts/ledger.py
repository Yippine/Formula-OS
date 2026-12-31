#!/usr/bin/env python3
"""assets.ledger.json 讀寫（LedgerRow，arch §7 / i01 §2.2）。

檔案：<video-dir>/assets.ledger.json，頂層 {"version":1,"rows":[...]}。
video-soundtrack 亦會 append BGM／SFX 列：本模組讀寫時保留未知欄位與未知頂層鍵，
append 採 flock＋原子換檔，sha256 去重（命中則不新增，回既有列）。

用法：
  ledger.py add  <video-dir> <file> --origin user|take|make|gen --license-id ID [--kind image] [--source S]
                 [--source-url U] [--creator C] [--license-url U] [--attribution-text T] [--flags a,b]
                 [--tier L0..L4] [--provider P] [--consent T] [--used-in x,y] [--degraded-from F --degrade-reason R]
                 [--derived-from ID] [--id ID] [--allow LIST]
                 [--gen-model M [--gen-seed N] [--gen-engine E] [--gen-log PATH]]   origin=gen 必帶 --gen-model（QG2 LG6／揭露表 AI 成分讀 gen.model）
  ledger.py derive <video-dir> <src-file> <out-file...> [--flags a,b]   衍生檔（裁切／調色／深度分層／拆層）繼承來源列授權＋gen＋derived_from；
                 kind 依輸出副檔名重判（mp4→jpg 幀＝image）；同路徑舊 sha（重生）先移除再入帳
  ledger.py list <video-dir> [--json]
  ledger.py credits <video-dir> [--out out/credits.txt]   只列成片實際用到者（used_in∨comp 引用∨其衍生來源），同一署名只列一次
"""
import argparse, contextlib, datetime as dt, fcntl, hashlib, json, os, pathlib, sys, tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from license_class import classify, effective  # noqa: E402

LEDGER = "assets.ledger.json"
FIELDS = ["id", "path", "sha256", "kind", "origin", "source", "source_url", "creator", "license_id",
          "license_url", "attribution_text", "flags", "tier", "degraded_from", "degrade_reason",
          "provider", "consent", "fetched_at", "used_in"]
ORIGINS = {"make", "take", "gen", "user"}
TIERS = {"L0", "L1", "L2", "L3", "L4"}
ATTR_LICENSE_PREFIX = ("cc-by",)  # 含 cc-by-sa


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ledger_path(video_dir):
    return pathlib.Path(video_dir) / LEDGER


def load(video_dir):
    p = ledger_path(video_dir)
    if not p.exists():
        return {"version": 1, "rows": []}
    d = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(d, list):  # 容錯：裸陣列
        d = {"version": 1, "rows": d}
    d.setdefault("version", 1)
    d.setdefault("rows", [])
    return d


def _atomic_write(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=".ledger.", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, p)


@contextlib.contextmanager
def locked(video_dir):
    p = ledger_path(video_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(str(p) + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def rel_path(video_dir, file):
    vd = pathlib.Path(video_dir).resolve()
    f = pathlib.Path(file).resolve()
    try:
        return f.relative_to(vd).as_posix()
    except ValueError:
        return str(f)  # 在影片目錄之外：存絕對路徑（qg2 會警示）


def next_id(rows, prefix="a"):
    used = {r.get("id") for r in rows}
    n = 1
    while f"{prefix}{n}" in used:
        n += 1
    return f"{prefix}{n}"


def add_row(video_dir, file, **kw):
    """新增一列；回 (row, created)。sha256 已存在 → 回既有列且 created=False。"""
    f = pathlib.Path(file)
    if not f.is_file():
        raise FileNotFoundError(f)
    if kw.get("origin") not in ORIGINS:
        raise ValueError(f"origin 須為 {sorted(ORIGINS)}")
    if not kw.get("license_id"):
        raise ValueError("license_id 必填（不明請填 UNKNOWN）")
    if kw.get("tier") and kw["tier"] not in TIERS:
        raise ValueError(f"tier 須為 {sorted(TIERS)}")
    sha = sha256_file(f)
    with locked(video_dir):
        d = load(video_dir)
        for r in d["rows"]:
            if r.get("sha256") == sha:
                return r, False
        flags = list(kw.get("flags") or [])
        lid = kw["license_id"]
        cls, _ = classify(lid)
        if cls != "X" and "commercial_ok" not in flags:
            flags.append("commercial_ok")
        if lid.lower().startswith(ATTR_LICENSE_PREFIX) and "attribution_required" not in flags:
            flags.append("attribution_required")
        if lid.lower().startswith("cc-by-sa") and "share_alike" not in flags:
            flags.append("share_alike")
        row = {
            "id": kw.get("id") or next_id(d["rows"]),
            "path": rel_path(video_dir, f),
            "sha256": sha,
            "kind": kw.get("kind") or "image",
            "origin": kw["origin"],
            "source": kw.get("source"),
            "source_url": kw.get("source_url"),
            "creator": kw.get("creator"),
            "license_id": lid,
            "license_url": kw.get("license_url"),
            "attribution_text": kw.get("attribution_text"),
            "flags": flags,
            "tier": kw.get("tier") or {"user": "L0", "make": "L4", "gen": "L3", "take": "L2"}[kw["origin"]],
            "degraded_from": kw.get("degraded_from"),
            "degrade_reason": kw.get("degrade_reason"),
            "provider": kw.get("provider") or {"user": "user", "make": "make", "gen": "local-gen", "take": None}[kw["origin"]],
            "consent": kw.get("consent"),
            "fetched_at": kw.get("fetched_at") or dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "used_in": kw.get("used_in"),
        }
        for k in ("derived_from", "processing", "gen"):
            if kw.get(k) is not None:
                row[k] = kw[k]
        row["class"] = cls  # 衍生欄，方便肉眼檢視；判定一律以 license_class 重算
        d["rows"].append(row)
        _atomic_write(ledger_path(video_dir), d)
        return row, True


IMAGE_EXT = {"png", "jpg", "jpeg", "webp", "gif", "bmp", "avif", "svg", "tif", "tiff"}
VIDEO_EXT = {"mp4", "webm", "mov", "mkv", "avi", "m4v"}
AUDIO_EXT = {"mp3", "wav", "ogg", "m4a", "aac", "flac", "opus"}


def kind_for(path, base_kind=None):
    """衍生檔 kind：依輸出副檔名重判；音訊沿用來源的 bgm／sfx／voice 細類。"""
    ext = pathlib.Path(str(path)).suffix.lower().lstrip(".")
    if ext in IMAGE_EXT:
        return "image"
    if ext in VIDEO_EXT:
        return "video"
    if ext in AUDIO_EXT:
        return base_kind if base_kind in ("bgm", "sfx", "voice", "audio") else "audio"
    return base_kind


DERIVE_KEYS = ("license_id", "kind", "source", "source_url", "creator", "license_url", "attribution_text", "tier", "provider", "consent")


def derive(video_dir, src, outs, flags=()):
    """衍生檔入帳：繼承 src 列（以路徑或 sha 找）的授權欄位，derived_from=src.id，used_in=[comp]；回 [(row, created)]。"""
    rows = load(video_dir)["rows"]
    srel, ssha = rel_path(video_dir, src), sha256_file(src)
    base = next((r for r in rows if r.get("path") == srel or r.get("sha256") == ssha), None)
    if base is None:
        raise LookupError(f"來源未入帳：{srel}（先 ledger.py add）")
    res = []
    for o in outs:
        orel, osha = rel_path(video_dir, o), sha256_file(o)
        with locked(video_dir):                      # 重生的衍生檔：同路徑不同 sha 的舊列移除，避免帳上殘留過期 sha
            d = load(video_dir)
            keep = [r for r in d["rows"] if not (r.get("path") == orel and r.get("sha256") != osha)]
            if len(keep) != len(d["rows"]):
                d["rows"] = keep; _atomic_write(ledger_path(video_dir), d)
        kw = {k: base.get(k) for k in DERIVE_KEYS}
        kw["kind"] = kind_for(o, base.get("kind"))
        if base.get("gen") is not None:
            kw["gen"] = base["gen"]
        kw.update(origin=base.get("origin") or "take", derived_from=base.get("id"), used_in=["comp"],
                  flags=list(dict.fromkeys([f for f in (base.get("flags") or []) if f != "rejected"] + list(flags))))
        res.append(add_row(video_dir, o, **kw))
    return res


def _used_ids(rows, video_dir=None):
    """成片實際用到的列：used_in 有值 ∨ 路徑／檔名出現在 comp/index.html；再沿 derived_from 補上來源列。
    帳上全無使用資訊且無 comp（舊片）→ 全列（向後相容）。"""
    comp = ""
    if video_dir and (pathlib.Path(video_dir) / "comp/index.html").exists():
        comp = (pathlib.Path(video_dir) / "comp/index.html").read_text(encoding="utf-8", errors="ignore")
    def hit(r):
        p = r.get("path") or ""
        return bool(r.get("used_in")) or (comp and p and (p.split("comp/", 1)[-1] in comp or pathlib.Path(p).name in comp))
    used = {r.get("id") for r in rows if hit(r)}
    if not used and not comp:
        return {r.get("id") for r in rows}
    byid = {r.get("id"): r for r in rows}
    stack = list(used)
    while stack:
        src = (byid.get(stack.pop()) or {}).get("derived_from")
        for s1 in ([src] if isinstance(src, str) else (src or [])):
            if s1 and s1 not in used:
                used.add(s1); stack.append(s1)
    return used


def credits_text(rows, video_dir=None):
    """發布用署名清單（SSOT；video-soundtrack mix.py 亦呼叫本函式）：依 畫面／配樂／音效 分段，同一署名只列一次。"""
    used = _used_ids(rows, video_dir)
    sec = {"畫面素材": [], "配樂": [], "音效": []}
    for r in rows:
        if r.get("id") not in used or "rejected" in (r.get("flags") or []):
            continue
        lid = (r.get("license_id") or "")
        if not ("attribution_required" in (r.get("flags") or []) or lid.lower().startswith("cc-by")):
            continue
        txt = r.get("attribution_text") or " ".join(
            x for x in [f"\"{r.get('title') or pathlib.Path(r.get('path') or r.get('id')).name}\"",
                        f"by {r['creator']}" if r.get("creator") else "", f"({lid})"] if x)
        if r.get("source_url") and r["source_url"] not in txt:
            txt += f" 來源：{r['source_url']}"
        u = r.get("used_in") or []
        u = [u] if isinstance(u, str) else u
        kind = r.get("kind")
        is_audio = kind in ("bgm", "sfx", "audio") or pathlib.Path(r.get("path") or "").suffix.lower().lstrip(".") in AUDIO_EXT
        if "sfx" in u or kind == "sfx":
            k = "音效"
        elif "bgm" in u or kind == "bgm" or (is_audio and kind != "voice"):
            k = "配樂"  # 261106：衍生底軌（bed.wav，kind=audio）原本落到「畫面素材」
        else:
            k = "畫面素材"
        sec[k].append(txt.strip())
    out = []
    for k, v in sec.items():
        v = list(dict.fromkeys(v))
        if v:
            out += (["", ] if out else []) + [f"■ {k}"] + v
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("video_dir"); a.add_argument("file")
    a.add_argument("--origin", required=True, choices=sorted(ORIGINS))
    a.add_argument("--license-id", help="必填；--origin make 省略時預設 make（自製程式音／圖）")
    for k in ("kind", "source", "source-url", "creator", "license-url", "attribution-text", "tier", "provider",
              "consent", "used-in", "degraded-from", "degrade-reason", "derived-from", "id", "allow"):
        a.add_argument("--" + k)
    a.add_argument("--flags", default="")
    a.add_argument("--gen-model"); a.add_argument("--gen-seed", type=int); a.add_argument("--gen-engine"); a.add_argument("--gen-log")
    dv = sub.add_parser("derive"); dv.add_argument("video_dir"); dv.add_argument("src"); dv.add_argument("outs", nargs="+"); dv.add_argument("--flags", default="")
    l = sub.add_parser("list"); l.add_argument("video_dir"); l.add_argument("--json", action="store_true")
    c = sub.add_parser("credits"); c.add_argument("video_dir"); c.add_argument("--out", default="out/credits.txt")
    n = ap.parse_args()

    if n.cmd == "add":
        kw = {k: getattr(n, k) for k in ("kind", "source", "source_url", "creator", "license_url", "attribution_text",
                                         "tier", "provider", "consent", "degraded_from", "degrade_reason",
                                         "derived_from", "id")}
        if not n.license_id and n.origin == "make":
            n.license_id = "make"
        kw.update(origin=n.origin, license_id=n.license_id, flags=[x for x in n.flags.split(",") if x],
                  used_in=[x for x in (n.used_in or "").split(",") if x] or None)
        if n.gen_model:
            kw["gen"] = {k: v for k, v in (("model", n.gen_model), ("seed", n.gen_seed), ("engine", n.gen_engine),
                                           ("log", n.gen_log)) if v is not None}
        elif n.origin == "gen":
            print("WARN: origin=gen 未帶 --gen-model → QG2 LG6 會 fail、揭露表缺模型名", file=sys.stderr)
        row, created = add_row(n.video_dir, n.file, **kw)
        e = effective(row["license_id"], n.allow or "")
        print(json.dumps({"created": created, "id": row["id"], "class": e["class"], "allowed": e["allowed"],
                          "reason": e["reason"], "sha256": row["sha256"][:12]}, ensure_ascii=False))
    elif n.cmd == "derive":
        res = derive(n.video_dir, n.src, n.outs, [x for x in n.flags.split(",") if x])
        print(json.dumps([{"id": r["id"], "created": c, "path": r["path"], "derived_from": r.get("derived_from")} for r, c in res], ensure_ascii=False))
    elif n.cmd == "list":
        rows = load(n.video_dir)["rows"]
        if n.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
        else:
            for r in rows:
                print("\t".join(str(x) for x in (r.get("id"), classify(r.get("license_id"))[0], r.get("origin"),
                                                 r.get("license_id"), r.get("tier"), r.get("path"))))
            print(f"# {len(rows)} rows", file=sys.stderr)
    elif n.cmd == "credits":
        txt = credits_text(load(n.video_dir)["rows"], n.video_dir)
        out = pathlib.Path(n.video_dir) / n.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text((txt + "\n") if txt else "", encoding="utf-8")
        print(f"{out}: {sum(1 for x in txt.splitlines() if x and not x.startswith('■ '))} credit line(s)")


if __name__ == "__main__":
    main()
