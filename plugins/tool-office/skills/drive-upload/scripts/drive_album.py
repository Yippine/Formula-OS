#!/usr/bin/env python3
"""drive_album.py — AlbumNameLaw＋SourceMapLaw（261209）：合輯資料夾與雲端檔的統一命名、保留登記、本機↔雲端對照。

雲端一套、本機一套：
  合輯資料夾＝`{yyMMdd}-{NNN} - {中文} | {English}`（日期＝該批最早製作日，NNN＝同一片種目錄內流水號）
  合輯內檔案＝`{yyMMdd}-{NNN} - {中文} | {English}.{ext}`（日期＝本機製作目錄日期戳，NNN＝合輯內序號，不帶版號）
  本機原始檔維持自己的格式（resources/{yyMMdd-種類-slug}/out/{slug}[.vN].mp4），不跟雲端同名；
  兩邊靠 ① 雲端檔 appProperties.source_name／source_dir（／prev_drive_name）② 對照表 layout.name_map（JSON 陣列，以 drive_id upsert）對應。
  合輯資料夾須登記 layout.keep_folders（AlbumKeepLaw），否則 drive_layout reconcile 會把裡面的檔搬走。

用法：
  drive_album.py name DATE SEQ ZH EN [--ext mp4]          印標準名（ext 空字串＝資料夾名）；不合格 exit 2
  drive_album.py check FOLDER_ID [--key K] [--json]        核對資料夾名／登記／檔名／來源屬性／對照表；exit 0 全過｜3 有缺
  drive_album.py register FOLDER_ID [--key K] [--dry-run]  登記 keep_folders（先核資料夾名合格）
  drive_album.py map FILE_ID SOURCE_PATH [--key K] [--prev NAME] [--dry-run]
                                                           雲端檔寫來源屬性＋對照表 upsert（改名／補記用）
SSOT＝drive-upload SKILL.md R_5b／R_5c。
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import drive_layout as DL  # noqa: E402

PART = r"[^|/\\]+?"
ALBUM_RE = re.compile(r"^(?P<date>\d{6})-(?P<seq>\d{3}) - (?P<zh>%s) \| (?P<en>%s)$" % (PART, PART))
VER_TAIL_RE = re.compile(r"\.v\d+$|-v\d+$", re.I)
PROP_MAX = 124   # Drive appProperties：key＋value 合計上限（bytes）


def album_name(date, seq, zh, en, ext="mp4"):
    """標準名；ext 空＝資料夾。不合格拋 ValueError。"""
    date, zh, en = str(date).strip(), str(zh).strip(), str(en).strip()
    if not re.fullmatch(r"\d{6}", date):
        raise ValueError("日期須為 yyMMdd 六碼：%r" % date)
    try:
        n = int(seq)
    except (TypeError, ValueError):
        raise ValueError("流水號須為數字：%r" % seq)
    if not 1 <= n <= 999:
        raise ValueError("流水號須在 1–999：%r" % seq)
    for lab, s in (("中文", zh), ("英文", en)):
        if not s or re.search(r"[|/\\]", s):
            raise ValueError("%s標題不可空白或含 | / \\：%r" % (lab, s))
    if VER_TAIL_RE.search(en) or VER_TAIL_RE.search(zh):
        raise ValueError("雲端名不帶版號：%r" % (zh + " | " + en))
    base = "%s-%03d - %s | %s" % (date, n, zh, en)
    return base + ("." + ext.lstrip(".") if ext else "")


def parse(name, folder=False):
    """名字 → dict(date, seq, zh, en, ext) 或 None（不合格）。"""
    stem, ext = (name, "") if folder else (name.rsplit(".", 1) if "." in name else (name, None))
    if ext is None:
        return None
    m = ALBUM_RE.match(stem)
    if not m or VER_TAIL_RE.search(m["en"]):
        return None
    return dict(m.groupdict(), ext=ext)


def source_props(src, prev=None):
    """本機路徑 → appProperties（source_name／source_dir 以 ~ 起算；超長從左截，保留尾端可辨識部分）。"""
    p = Path(src).expanduser()
    d = str(p.parent).replace(str(Path.home()), "~", 1)
    out = {"source_name": p.name, "source_dir": d}
    if prev:
        out["prev_drive_name"] = prev
    for k, v in list(out.items()):
        room = PROP_MAX - len(k.encode())
        b = v.encode()
        if len(b) > room:
            out[k] = b[len(b) - room:].decode("utf-8", "ignore")
    return out


# ── 設定 ──────────────────────────────────────────────────
def _registry():
    import drive_upload as DU
    return DU


def layout_of(reg, key=None):
    """→ (key, layout)；未給 key 取第一個有 layout 的登記項。"""
    fs = reg.get("folders") or {}
    for k, v in fs.items():
        if (key is None or k == key) and v.get("layout"):
            return k, v["layout"]
    raise SystemExit("drive-folders.json 查無有 layout 的登記項%s" % ("（%s）" % key if key else ""))


def map_path(layout):
    p = layout.get("name_map")
    return Path(p).expanduser() if p else None


def load_map(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return []


def upsert_map(path, row):
    """以 drive_id upsert 一筆；回寫原子。path 為 None → 不記（未設 name_map）。"""
    if not path:
        return False
    rows = [r for r in load_map(path) if r.get("drive_id") != row["drive_id"]]
    rows.append(row)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(path)
    return True


def record_source(layout, file_id, drive_name, src, prev=None, setter=None):
    """SourceMapLaw 單一入口：雲端檔寫來源屬性＋對照表 upsert。上傳（drive_upload）與改名（drive_rename）共用。"""
    props = source_props(src, prev)
    (setter or (lambda fid, body: DL._gws("update", {"fileId": fid, "fields": "id", "supportsAllDrives": True}, body)))(
        file_id, {"appProperties": props})
    row = {"drive_id": file_id, "drive_name": drive_name, "prev_drive_name": prev,
           "source_name": props["source_name"], "source_dir": props["source_dir"]}
    upsert_map(map_path(layout), row)
    return row


# ── 核對 ──────────────────────────────────────────────────
def check(layout, folder, files, rows=None):
    """folder＝{id,name}；files＝[{id,name,mimeType,appProperties}]。→ 問題清單（空＝全過）。"""
    issues = []
    if not parse(folder["name"], folder=True):
        issues.append("資料夾名不合格：%s（應為 {yyMMdd}-{NNN} - 中 | 英）" % folder["name"])
    if folder["id"] not in (layout.get("keep_folders") or []):
        issues.append("資料夾未登記 keep_folders：%s（drive_album.py register %s）" % (folder["name"], folder["id"]))
    mapped = {r.get("drive_id") for r in (rows or [])}
    seqs = {}
    for f in files:
        if f.get("mimeType") == DL.FOLDER:
            continue
        p = parse(f["name"])
        if not p:
            issues.append("檔名不合格：%s（應為 {yyMMdd}-{NNN} - 中 | 英.ext，不帶版號）" % f["name"])
        else:
            seqs.setdefault(p["seq"], []).append(f["name"])
        ap = f.get("appProperties") or {}
        if not (ap.get("source_name") and ap.get("source_dir")):
            issues.append("缺來源屬性 source_name／source_dir：%s（drive_album.py map %s 本機路徑）" % (f["name"], f["id"]))
        if rows is not None and f["id"] not in mapped:
            issues.append("對照表沒有這筆：%s" % f["name"])
    issues += ["流水號重複 %s：%s" % (s, "、".join(ns)) for s, ns in sorted(seqs.items()) if len(ns) > 1]
    return issues


def _get(fid):
    return DL._gws("get", {"fileId": fid, "fields": "id,name,mimeType", "supportsAllDrives": True})


def _list(fid):
    return DL._gws("list", {"q": "'%s' in parents and trashed=false" % fid,
                            "fields": "files(id,name,mimeType,appProperties)", "pageSize": 1000,
                            "supportsAllDrives": True, "includeItemsFromAllDrives": True}).get("files") or []


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("name")
    a.add_argument("date"), a.add_argument("seq"), a.add_argument("zh"), a.add_argument("en")
    a.add_argument("--ext", default="mp4")
    for n in ("check", "register"):
        b = sub.add_parser(n)
        b.add_argument("folder_id"), b.add_argument("--key")
        b.add_argument("--json", action="store_true"), b.add_argument("--dry-run", action="store_true")
    m = sub.add_parser("map")
    m.add_argument("file_id"), m.add_argument("source"), m.add_argument("--key"), m.add_argument("--prev")
    m.add_argument("--dry-run", action="store_true")
    o = ap.parse_args(argv)
    if o.cmd == "name":
        try:
            print(album_name(o.date, o.seq, o.zh, o.en, o.ext))
        except ValueError as e:
            print("✗ %s" % e, file=sys.stderr)
            return 2
        return 0
    DU = _registry()
    reg = DU.load_registry()
    key, lay = layout_of(reg, o.key)
    if o.cmd == "check":
        folder = _get(o.folder_id)
        mp = map_path(lay)
        iss = check(lay, folder, _list(o.folder_id), load_map(mp) if mp else None)
        if o.json:
            print(json.dumps({"folder": folder["name"], "issues": iss}, ensure_ascii=False, indent=1))
        else:
            print("✓ %s 全部合格" % folder["name"] if not iss else "\n".join("✗ " + x for x in iss))
        return 3 if iss else 0
    if o.cmd == "register":
        folder = _get(o.folder_id)
        if not parse(folder["name"], folder=True):
            print("✗ 資料夾名不合格：%s（先改成 {yyMMdd}-{NNN} - 中 | 英）" % folder["name"], file=sys.stderr)
            return 2
        keep = lay.setdefault("keep_folders", [])
        if o.folder_id in keep:
            print("已登記：%s" % folder["name"])
            return 0
        print("%s登記 keep_folders：%s（%s）" % ("[dry-run] " if o.dry_run else "", folder["name"], key))
        if not o.dry_run:
            keep.append(o.folder_id)
            DU.save_registry(reg)
        return 0
    f = _get(o.file_id)
    if o.dry_run:
        print(json.dumps({"drive_id": o.file_id, "drive_name": f["name"], **source_props(o.source, o.prev)}, ensure_ascii=False))
        return 0
    row = record_source(lay, o.file_id, f["name"], o.source, o.prev)
    print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
