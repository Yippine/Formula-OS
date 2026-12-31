#!/usr/bin/env python3
"""media_backup_drive.py — media_backup 的 Drive 端：LayoutLaw 目的地、SupersedeLaw 去重、帳本同步、整樹 audit（261122 自 media_backup.py 拆出）。
不直接執行；由 media_backup.py import。drive-upload 套件缺 → DU／DL 為 None（呼叫端降級：放備份根、不收斂）。"""
import json
import subprocess
import sys
from pathlib import Path

# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


HERE = Path(__file__).resolve().parent
# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub

_DU = next((d / "scripts" for d in _xpkg_dirs("drive-upload", HERE.parents[2])
            if (d / "scripts" / "drive_upload.py").is_file()), None)
DU = DL = None
if _DU:
    sys.path.insert(0, str(_DU))
    try:
        import drive_layout as DL  # noqa: E402
        import drive_upload as DU  # noqa: E402
    except ImportError as _e:
        print(f"XPKG_MISSING: drive-upload 匯入失敗（{_e}）→ 不分頻道、不收斂舊版", file=sys.stderr)
else:
    print("XPKG_MISSING: drive-upload/scripts/drive_upload.py（未安裝）→ 備份放 config.folder_id 根、不分頻道、不收斂舊版", file=sys.stderr)


def gws_env():
    """AccountLaw（drive-upload/drive_account.py）：用登記表指定的帳號；drive-upload 未裝 → 沿用外層環境（None）。"""
    return DL.gws_env() if DL else None


def _repo_root():
    r = HERE.parents[3]
    return r if (r / ".claude" / "skills" / "videos-contract").is_dir() else Path.cwd()


def layout_of(cfg, ai_core):
    """config.layout_key → drive-folders.json 登記的 layout（含 cwd）；缺／查無 → None（放 folder_id 根）。"""
    key = cfg.get("layout_key")
    if not (key and DL):
        return None
    try:
        reg = json.loads(_aic_cfg("drive-folders.json", ai_core).read_text(encoding="utf-8"))
        lay = ((reg.get("folders") or {}).get(key) or {}).get("layout")
    except (OSError, ValueError):
        lay = None
    if not lay:
        print(f"WARN：drive-folders.json 查無 {key}.layout → 備份放 folder_id 根（不分頻道）", file=sys.stderr)
        return None
    return dict(lay, cwd=str(_repo_root()))


_ALIVE = {}


def folder_alive(fid):
    """Drive 資料夾存在且未在垃圾桶（查不到視為不可用）。"""
    if fid not in _ALIVE:
        r = subprocess.run(["gws", "drive", "files", "get", "--params",
                            json.dumps({"fileId": fid, "fields": "id,trashed", "supportsAllDrives": True})],
                           capture_output=True, text=True, env=gws_env())
        j = _json(r.stdout)
        _ALIVE[fid] = bool(j.get("id")) and not j.get("trashed")
    return _ALIVE[fid]


def dest_of(cfg, lay, path, alive=None, create=False, api=None):
    """→ (folder_id, 目的地標籤)；有 layout 走 classify（帳本查無 → fallback）。一律上傳，不看 share_scope。
    LazyFolderLaw：種類目錄尚無 folder_id → create=True 時呼叫 drive_layout.ensure_genre 建立並回寫登記（api 測試注入）；
    create=False（dry-run）不建、回 (None, 「頻道/片種（將建立）」)。建立失敗 → stderr 警告並退到上層。
    片種資料夾已在垃圾桶（Drive 結構已改、登記未跟上）→ 退到頻道資料夾 → 再退備份根，stderr 警告（非靜默）。"""
    if not lay:
        return cfg["folder_id"], "（備份根）"
    alive = alive or folder_alive
    ch, ge = DL.classify(lay, path)
    c = lay["channels"][ch]
    label = f"{c['name']}/{c['genres'][ge]['name']}"
    if not c["genres"][ge].get("folder_id"):
        if not create:
            return None, label + "（將建立）"
        try:
            return DL.ensure_genre(lay, ch, ge, api or DL.Api), label
        except Exception as e:  # noqa: BLE001
            print(f"WARN：建立 {label} 資料夾失敗（{e}）→ 改放上層", file=sys.stderr)
    for fid, lb in ((c["genres"][ge].get("folder_id"), label), (c.get("folder_id"), c["name"]), (cfg["folder_id"], "（備份根）")):
        if fid and alive(fid):
            if lb != label:
                print(f"WARN：{label} 資料夾已不存在／在垃圾桶（drive-folders.json layout 待更新）→ 改放 {lb}", file=sys.stderr)
            return fid, lb
    return cfg["folder_id"], "（備份根）"


# ── SupersedeLaw：同一支影片雲端只留一份最新版 ───────────────────
def _title_slug(name):
    """TitleName → 主檔 stem（video_title.slug_of_name 反查）；查無或套件缺 → None。"""
    try:
        import video_title as vt
        return vt.slug_of_name(name)
    except Exception:  # noqa: BLE001
        return None


def topic_key(name):
    """→ (suffix, base, variant, rank, temp)；沿用 drive_upload.topic_of（純名稱，不需檔案存在）。
    TitleName（`{yyMMdd} - {中} | {英}.mp4`）先反查主檔 stem 再比：標題名與舊工作檔名（slug／.av1／-v{n}）視為同一支影片。"""
    t = DU.topic_of(Path(name))
    if DU.TITLE_RE.match(Path(name).stem):
        slug = _title_slug(name)
        if slug:
            t = DU.topic_of(Path(slug + Path(name).suffix))
    return t["suffix"], t["base"], t["variant"], t["rank"], t["temp"]


def dedup_plan(existing, name, md5=None, now=None):
    """existing＝同片種目錄樹內的 Drive 檔 [{id,name,md5Checksum,modifiedTime}]；name＝將上傳的檔名。
    → {"skip": 現有檔(取代上傳者)|None, "trash": [應收回的舊版]}。
    keeper＝max(非變體 ≻ 版號 ≻ 修改時間)；新檔視為最新（now）。暫時件不參與（只在尚無完整版時才會出現）。"""
    suf, base, var, rank, temp = topic_key(name)
    same = [f for f in existing if topic_key(f["name"])[:2] == (suf, base) and not topic_key(f["name"])[4]]
    for f in same:
        if f["name"] == name and md5 and f.get("md5Checksum") == md5:
            return {"skip": f, "trash": [g for g in same if g["id"] != f["id"]]}
    if temp:
        return {"skip": None, "trash": []}
    cand = (not var, rank, "9999")  # 新檔視為最新
    best_old = max(((not topic_key(f["name"])[2], topic_key(f["name"])[3], f.get("modifiedTime") or "", f) for f in same),
                   key=lambda x: x[:3], default=None)
    if best_old and best_old[:3] > cand:  # 現有檔更完整（例：原版 vs 新 .av1 變體；v10 vs v9）→ 不傳
        keep = best_old[3]
        return {"skip": keep, "trash": [g for g in same if g["id"] != keep["id"]]}
    return {"skip": None, "trash": list(same)}


def list_tree(folder_id, depth=1):
    """片種目錄 ＋ 其日期子目錄的檔案（不遞迴更深）。"""
    out = []
    for f in DL.gws_list(folder_id):
        if f["mimeType"] == DL.FOLDER:
            if depth > 0:
                out += list_tree(f["id"], depth - 1)
        else:
            out.append(f)
    return out


def md5_of(path):
    import hashlib
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def mark_ledger_trashed(ai_core, file_ids, keeper):
    """drive-upload 帳本（資料契約）同步：被收回的 file_id 記 trashed_at，免得 drive-upload 以為仍在雲端。"""
    p = _aic_cfg("drive-folders.ledger.json", ai_core)
    if not DU:
        return 0
    led = DU.load_ledger(p)
    n = 0
    for e in (led.get("uploaded") or {}).values():
        if e.get("file_id") in file_ids and not e.get("trashed_at"):
            import datetime
            e.update(trashed_at=datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                     superseded_by=keeper, trashed_by="supersede")
            n += 1
    if n:
        DU.save_ledger(led, p)
    return n


def audit(cfg, extra=None):
    """只讀掃整棵備份樹 → 同一主題多份的群組（dry-run）。
    extra（dict，選填）回填 stray（落在備份根／頻道根層、不在 {片種} 目錄下的檔）與 untitled（尚未改成 TitleName 的檔名）。"""
    groups, seen = {}, 0
    extra = {} if extra is None else extra
    extra.update(stray=[], untitled=[])

    def walk(fid, path):
        nonlocal seen
        for f in DL.gws_list(fid):
            if f["mimeType"] == DL.FOLDER:
                walk(f["id"], path + [f["name"]])
            else:
                seen += 1
                if len(path) < 2:
                    extra["stray"].append(("/".join(path), f))
                if not DU.TITLE_RE.match(Path(f["name"]).stem):
                    extra["untitled"].append(("/".join(path), f))
                k = topic_key(f["name"])
                if not k[4]:
                    groups.setdefault(k[:2], []).append(("/".join(path), f))
    walk(cfg["folder_id"], [])
    return seen, {k: v for k, v in groups.items() if len(v) > 1}


def _json(out):
    if "{" not in out:
        return {}
    try:
        return json.loads(out[out.find("{"):])
    except ValueError:
        return {}


def run_audit(cfg):
    """--audit：唯讀掃整棵備份樹，列同一主題多份、落在頻道根層的檔、未改標題名的檔（exit 1＝有重複或有檔在根層）。"""
    if not DL:
        print("drive-upload 套件缺，無法 audit", file=sys.stderr)
        return 3
    extra = {}
    seen, dup = audit(cfg, extra)
    print(f"=== media_backup --audit（唯讀）：備份樹共 {seen} 檔，同一主題多份 {len(dup)} 組，"
          f"根層／頻道層散落 {len(extra['stray'])} 檔，待補標題名 {len(extra['untitled'])} 檔")
    for (suf, base), fl in sorted(dup.items()):
        print(f"  ⚠ {base}{suf}")
        for where, f in fl:
            print(f"      {where}/{f['name']}  {f.get('id')}")
    for where, f in extra["stray"]:
        print(f"  ⚠ 散落（應在 {{頻道}}/{{片種}}/ 下）：{where}/{f['name']}  {f.get('id')}")
    for where, f in extra["untitled"]:
        print(f"  … 待補標題：{where}/{f['name']}  {f.get('id')}")
    return 1 if dup or extra["stray"] else 0
