#!/usr/bin/env python3
"""drive_upload — 雲端交付目錄登記與分級上傳（DriveUploadLaw，261105；規格 drive-upload/references/drive-upload.formula.md）。

登記表＝使用者層 `{AI_CORE_USER_DIR:-~/.ai-core}/personas/fos/ledgers/drive-folders.json`（具名雲端目錄），
每筆 `watch`（repo 相對 glob）把「repo 內的交付檔」對應到雲端目錄——以路徑對應觸發，不靠檔內註記。

分級（每筆 `scope`，缺省＝work 從嚴）：
  personal（個人研究根目錄）→ AutoUpload：每迭代出新版（新內容）就自動上傳一次；同路徑內容變 → 同一雲端檔新 revision
  work（工作根目錄／外部共用）→ ConsentRemind：只在驗收為最終版時提醒一次；上傳恆需使用者明確同意、新版本號另存

觸發點：
  1. 產出最終檔的 skill（docx-finalize）呼叫 deliver_files（event=final）
  2. UserPromptSubmit hook（h29_drive_upload.py）：每輪若本 repo 有 personal 登記 → 背景 sync；
     語句含驗收／定稿／最終版 → work 提醒
  3. 手動：`drive_upload.py sync|remind [FILE…]`

帳本＝`config/drive-folders.ledger.json`：reminded／uploaded 以「絕對路徑＋sha256」為鍵（uploaded 另記 file_id），內容變了才再動作。

SupersedeLaw（261106）：同一原子主題（同目錄＋同副檔名＋去版號／去變體標籤的 stem）雲端只留一份最新最完整版：
  完整版＝非暫時件中 主檔（無 .av1／.post 等變體標籤）≻ 變體；同級取版號最大（_final ≻ -v{n}／_v{n} ≻ 無版號）再取最新。
  暫時件（sample／test／draft／preview／試聽／測試／草稿）＝同目錄同副檔名還沒有完整版時才上傳；有了即收回。
  personal：被取代者不上傳；完整版已在雲端 → 舊版／變體／暫時件移到 Drive 垃圾桶（trash，非永久刪除）並記帳
  （uploaded[path].trashed_at／superseded_by；同內容不再重傳）。work：只列出，不動手。
  layout.trash_hold＝true（TrashHoldLaw，drive_layout.py）：沒有第二份的舊版留在雲端原位、不記帳（影片舊版成片在新版讀回後可收，SecondCopyLaw）；就地換內容前先把舊內容設為永久保留的版本。

子命令：
  pending [--repo-root P] [--all-versions] [--json]        列待上傳候選（不寫帳）
  sync [FILE…] [--repo-root P] [--dry-run] [--json]        personal 目錄自動上傳新版（work 不動）
  remind [FILE…] [--repo-root P] [--event E] [--dry-run] [--json]   work 目錄提醒未提醒過者並記帳
  ack [--repo-root P]                                      把目前 work 候選記為已提醒（消化舊積壓）
  mark-uploaded FILE --folder KEY [--remote-name N] [--file-id ID]   手動上傳後記帳
  prune [--repo-root P] [--dry-run] [--json]               SupersedeLaw 收斂：personal 移垃圾桶、work 只列
  mark-trashed PATH --folder KEY --file-id ID [--superseded-by P] [--note N]   雲端已手動收回者記帳（PATH 可不存在）
  migrate [--key K] [--dry-run] [--json]                   既有檔遷移（CompressLaw 補壓縮＋PrepublishLaw 跨頻道歸位＋改名＋normalize；drive_migrate.py）
  prune-empty [--key K] [--dry-run] [--json]               LazyFolderLaw：空種類／日期目錄（0 檔且無子資料夾）移垃圾桶並清登記 id
  lint [--json]                                            檢查登記表 schema
  hook                                                     UserPromptSubmit（stdin JSON）→ 背景 sync＋additionalContext
退出碼：0 正常｜2 參數錯／檔不存在｜3 查無登記（lint：schema 錯誤）｜4 sync／prune 有失敗
"""
import datetime
import shutil
import tempfile
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import drive_ledger
import drive_layout as DL
import drive_migrate as DM
import drive_verify as DV
import drive_text as DT
import drive_gate as DG
from drive_text import ACCEPT_RE, KEY_RE, KINDS, NEG_RE, SCOPES, accepted, render_sync  # noqa: F401  re-export
from drive_topic import TEMP_RE, TITLE_RE, TOPIC_VER_RE, VARIANT_RE, _decide, _mtime, topic_of, vout_version, cap_rank  # noqa: F401  re-export
from drive_guard import NoSecondCopy  # noqa: E402
from drive_layout import gws_trash  # noqa: F401  Drive trash（可還原），與 layout 共用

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


VER_RE = re.compile(r"^(?P<base>.+?)_(?:v(?P<n>\d+)|(?P<final>final))$")
SKIP_PARTS = {"archived", ".word_render"}

# ── 路徑與 IO ──────────────────────────────────────────────
def user_root():
    raw = os.environ.get("AI_CORE_USER_DIR")
    return Path(raw).expanduser() if raw else Path.home() / ".ai-core"


def registry_path():
    return _aic_cfg("drive-folders.json", user_root())


def ledger_path():
    return _aic_cfg("drive-folders.ledger.json", user_root())


def load_registry():
    try:
        return json.loads(registry_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_registry(reg):
    """登記表原子寫回（indent=1，與手寫格式一致；LazyFolderLaw 回寫／清除 folder_id 用）。"""
    p = registry_path()
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def load_ledger(path=None):
    return drive_ledger.load(ledger_path() if path is None else path)


def save_ledger(d, path=None):
    drive_ledger.save(ledger_path() if path is None else path, d)


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ── 登記表解析 ─────────────────────────────────────────────
def folders(reg=None):
    reg = load_registry() if reg is None else reg
    return {k: v for k, v in (reg.get("folders") or {}).items() if isinstance(v, dict)}


def resolve_key(key, fs=None):
    """鍵或 aliases（舊鍵相容）→ 正式鍵；查無回 None。"""
    fs = folders() if fs is None else fs
    if key in fs:
        return key
    for k, v in fs.items():
        if key in (v.get("aliases") or []):
            return k
    return None


def scope_of(entry):
    """缺 scope＝work（從嚴：未標記者一律走同意制）。"""
    return entry.get("scope") or "work"


def main_root(path):
    """git worktree → 主 worktree 根；否則往上找 .git 所在目錄；都沒有回原路徑。"""
    p = Path(path).resolve()
    for c in [p, *p.parents]:
        g = c / ".git"
        if g.is_dir():
            return c
        if g.is_file():
            try:
                line = g.read_text(encoding="utf-8").strip()
            except OSError:
                return c
            if line.startswith("gitdir:"):
                gd = (c / line.split(":", 1)[1].strip()).resolve()
                if gd.parent.name == "worktrees" and gd.parent.parent.name == ".git":
                    return gd.parent.parent.parent
            return c
    return p


def repo_entries(repo_root, fs=None, scope=None):
    """→ [(key, entry)]：repo 名（主 worktree 根 basename，不分大小寫）相符且有 watch 的 upload-target。"""
    fs = folders() if fs is None else fs
    name = main_root(repo_root).name.lower()
    out = []
    for k, v in fs.items():
        if (v.get("repo") or "").lower() == name and v.get("watch") and v.get("kind", "upload-target") == "upload-target" \
                and (scope is None or scope_of(v) == scope):
            out.append((k, v))
    return out


def _skip(rel_parts, name):
    return name.startswith("~$") or name.startswith(".") or any(x in SKIP_PARTS for x in rel_parts)


def latest_only(paths):
    """同目錄同 stem 的版本鏈只留最新：_final ＞ 最大 _v{n}；無版號者各自一組。"""
    best = {}
    for p in paths:
        m = VER_RE.match(p.stem)
        if not m:
            best[(p.parent, p.stem, p.suffix)] = (float("inf"), p)
            continue
        rank = float("inf") if m.group("final") else int(m.group("n"))
        key = (p.parent, m.group("base"), p.suffix)
        if key not in best or rank > best[key][0]:
            best[key] = (rank, p)
    return sorted(v[1] for v in best.values())


def watched_files(repo_root, entry, all_versions=False):
    root = main_root(repo_root)
    hits = set()
    for g in entry.get("watch") or []:
        for p in root.glob(g):
            if p.is_file() and not _skip(p.relative_to(root).parts, p.name):
                hits.add(p.resolve())
        if "/out/" in g:   # 統一收 resources/{slug}/vN/out/ 的正式成品（只取最大 N；中間檔不收）
            vh = {}
            for p in root.glob(g.replace("/out/", "/v*/out/", 1)):
                n = vout_version(p) if p.is_file() and not _skip(p.relative_to(root).parts, p.name) else None
                if n is not None:
                    vh.setdefault(p.parent.parent.parent, []).append((n, p.resolve()))
            for lst in vh.values():
                top = max(n for n, _ in lst)
                hits.update(p for n, p in lst if n == top)
    return sorted(hits) if all_versions else latest_only(sorted(hits))


def _glob_variants(g):
    """watch glob → 同時認 {slug}/out/ 與 {slug}/v*/out/（VoutWatchLaw）；不依賴 fnmatch 的 * 跨 / 巧合。"""
    gs = [g, g.replace("**/", "")]
    if "/out/" in g and "/v*/out/" not in g:
        gs.append(g.replace("/out/", "/v*/out/", 1))
    return gs


def _glob_hit(rel, entry):
    return any(fnmatch.fnmatch(rel, x) for g in entry.get("watch") or [] for x in _glob_variants(g))


def match_file(path, fs=None, scope=None, repo_root=None):
    """單檔 → [(key, entry)]：檔案位於某登記 repo 且符合其 watch glob。

    SymlinkLaw（261106 four-short-videos M1）：KC `.ai-core` 是指向 ~/.ai-core 的 symlink，resolve 後落在別的 git 根
    → 舊版只比實體路徑，靜默 0 筆。依序比：① 實體路徑所屬 repo；② repo_root（預設 cwd）下的字面路徑（不展開 symlink）；
    ③ repo_root 的 watch glob 展開結果（兩側皆 resolve）是否含此檔。"""
    fs = folders() if fs is None else fs
    p = Path(path).resolve()
    tries = []
    root = main_root(p.parent)
    try:
        tries.append((root, p.relative_to(root).as_posix()))
    except ValueError:
        pass
    rr = main_root(repo_root or os.getcwd())
    lit = Path(os.path.abspath(path))
    try:
        tries.append((rr, lit.relative_to(rr).as_posix()))
    except ValueError:
        pass
    for r, rel in tries:
        out = [(k, v) for k, v in repo_entries(r, fs, scope) if _glob_hit(rel, v)]
        if out:
            return out
    return [(k, v) for k, v in repo_entries(rr, fs, scope) if p in set(watched_files(rr, v, all_versions=True))]


# ── 候選與提醒 ─────────────────────────────────────────────
def unmatched_files(files, repo_root=None, fs=None):
    """指定檔中不屬任何 watch 者（CLI 據此 warn＋exit 3，不再靜默 0 筆）。"""
    fs = folders() if fs is None else fs
    return [f for f in files or [] if not match_file(f, fs, None, repo_root)]


def suggest_glob(f, repo_root=None):
    """不符任何 watch 的檔 → 建議新增的 watch glob（repo 相對）：日期／slug 等逐日目錄改 `*`、檔名改 `*.副檔名`；不在 repo 內回 None。"""
    root = Path(main_root(repo_root or os.getcwd())).resolve()
    p = Path(f)
    p = p if p.is_absolute() else Path(os.getcwd()) / p
    for cand in (p, p.resolve()):
        try:
            parts = list(cand.relative_to(root).parts)
            break
        except ValueError:
            continue
    else:
        return None
    parts = ["v*" if re.fullmatch(r"v\d+", x) else x for x in parts]   # vN 版目錄改通配
    if "resources" in parts:   # …/{channel}/resources/{work}/…/out/x.mp4：domain、work 改通配
        i = parts.index("resources")
        if i >= 1:
            parts[i - 1] = "*"
        if i + 1 < len(parts) - 1:
            parts[i + 1] = "*"
    parts[-1] = "*" + (Path(parts[-1]).suffix or "")
    return "/".join(parts)


def candidates(repo_root=None, files=None, all_versions=False, fs=None, ledger=None, scope=None):
    """→ [{path, sha, folders:[key], state}]；state ∈ new｜reminded｜uploaded｜retired｜duplicate。"""
    fs = folders() if fs is None else fs
    ledger = load_ledger() if ledger is None else ledger
    bucket = {}
    if files:
        for f in files:
            for k, _ in match_file(f, fs, scope, repo_root):
                bucket.setdefault(Path(f).resolve(), []).append(k)
    else:
        for k, v in repo_entries(repo_root or os.getcwd(), fs, scope):
            for p in watched_files(repo_root or os.getcwd(), v, all_versions):
                bucket.setdefault(p, []).append(k)
    out = []
    # SameContentLaw：同內容（sha256）已以他路徑上傳到同一登記目錄且未收回 → duplicate，不再上傳第二份
    #（例：片目錄 out/ 與 v1/out/ 各一份同檔，曾被重傳到另一雲端子目錄）。
    live = {}
    for lp, le in (ledger.get("uploaded") or {}).items():
        if le.get("sha256") and le.get("file_id") and not le.get("trashed_at"):
            live.setdefault(le["sha256"], []).append((lp, set(le.get("folders") or [])))
    for p, keys in sorted(bucket.items()):
        sha = sha256(p)
        sp = str(p)
        up = ledger["uploaded"].get(sp) or {}
        if up.get("sha256") == sha:
            state = "retired" if up.get("trashed_at") else "uploaded"  # 已收回者同內容不再重傳
        elif (ledger["reminded"].get(sp) or {}).get("sha256") == sha:
            state = "reminded"
        elif any(lp != sp and fo & set(keys) for lp, fo in live.get(sha, [])):
            state = "duplicate"
        else:
            state = "new"
        out.append({"path": sp, "sha256": sha, "folders": keys, "state": state})
    return out


def record(items, ledger, event, kind="reminded"):
    for it in items:
        ledger[kind][it["path"]] = {"sha256": it["sha256"], "folders": it["folders"], "event": event, "at": now()}


def render(items, fs, event):
    lines = [f"⟪upload-remind⟫ {('使用者已驗收為最終版' if event != 'final' else '已產出定稿 final')}：下列交付檔對應已登記的工作雲端目錄、尚未上傳（同一內容只提醒這一次）："]
    for it in items:
        tgt = "；".join(f"{fs[k].get('label', k)}〔{k}〕 {fs[k].get('folder_url', '')}".strip() for k in it["folders"])
        lines.append(f"- {it['path']} → {tgt}")
    pol = {fs[k].get("upload_policy") for it in items for k in it["folders"] if fs[k].get("upload_policy")}
    lines.append("請在本輪回覆末尾用一行問使用者是否要上傳；未獲明確同意不得上傳。上傳一律另存新版本號、不覆蓋他人檔案；"
                 f"上傳完成後記帳：python3 {Path(__file__).resolve()} mark-uploaded <檔> --folder <鍵>。")
    for x in sorted(pol):
        lines.append(f"  登記政策：{x}")
    return "\n".join(lines)


def remind(repo_root=None, files=None, event="accepted", dry_run=False):
    """→ (提醒文字或 "", 新提醒項)；寫帳（dry_run 除外）。"""
    fs = folders()
    if not fs:
        return "", []
    ledger = load_ledger()
    items = [c for c in candidates(repo_root, files, fs=fs, ledger=ledger, scope="work") if c["state"] == "new"]
    if not items:
        return "", []
    if not dry_run:
        record(items, ledger, event)
        save_ledger(ledger)
    return render(items, fs, event), items


# ── personal：自動上傳 ──────────────────────────────────────
def gws_upload(path, folder_id, file_id=None, name=None):
    """gws（drive v3）上傳：file_id 有值＝同一雲端檔更新內容（新 revision），否則新建。→ file_id。
    gws 只收 cwd 內路徑 → cwd＝檔案所在目錄。"""
    p = Path(path)
    fields = "id,name,md5Checksum,webViewLink"
    if file_id:   # 同一雲端檔更新內容；StatusTreeLaw：新交件一併搬到目的目錄（例 待修改 → 待審）
        prm = {"fileId": file_id, "fields": fields, "supportsAllDrives": True}
        try:
            olds = [x for x in DL._gws("get", {"fileId": file_id, "fields": "parents", "supportsAllDrives": True}).get("parents") or []
                    if x != folder_id]
        except RuntimeError:
            olds = []
        if olds:
            prm.update(addParents=folder_id, removeParents=",".join(olds))
        cmd = ["gws", "drive", "files", "update", "--params", json.dumps(prm)]
    else:
        cmd = ["gws", "drive", "files", "create", "--params", json.dumps({"fields": fields, "supportsAllDrives": True}),
               "--json", json.dumps({"name": name or p.name, "parents": [folder_id]}, ensure_ascii=False)]
    r = subprocess.run(cmd + ["--upload", p.name], capture_output=True, text=True, cwd=str(p.parent), timeout=600, env=DL.gws_env())
    try:
        j = json.loads(r.stdout[r.stdout.find("{"):]) if "{" in r.stdout else {}
    except ValueError:
        j = {}
    if r.returncode or "error" in j or "id" not in j:
        raise RuntimeError((j.get("error") or {}).get("message") or r.stderr.strip()[:300] or "gws 上傳失敗")
    name = name or p.name   # NameLaw：Drive 名可異於本機名（TitleName）
    if file_id and j.get("name") != name:  # 同一雲端檔更新內容 → 檔名一併對齊應有名（避免舊名掛新內容）
        DL._gws("update", {"fileId": file_id, "fields": "id,name", "supportsAllDrives": True}, {"name": name})
    return j["id"]


def _root(repo_root):
    return str(main_root(repo_root or os.getcwd()))


def same_name_fid(ledger, path, key, rname, dst, vapi=None):
    """SameNameLaw（261122）：準發布名（remote_name）在同目錄已有雲端檔 → 回其 file_id，改以新內容更新同一檔（不新建重複檔）。
    先查帳本（他路徑、同目錄鍵、同 remote_name、未收回），再查 Drive 目錄同名檔；查不到或查詢失敗 → None（照舊新建）。"""
    for p, e in ledger["uploaded"].items():
        if p != path and key in (e.get("folders") or []) and e.get("remote_name") == rname \
                and e.get("file_id") and not e.get("trashed_at"):
            return e["file_id"]
    try:
        hits = [x for x in (vapi or DV.Api).list(dst) if x.get("name") == rname and x.get("mimeType") != DL.FOLDER]
    except Exception:  # noqa: BLE001
        return None
    return hits[0]["id"] if hits else None


def retire_same_file(ledger, path, fid):
    """另一帳本項共用同一 file_id（舊版檔名被新版內容就地更新）→ 舊項記 trashed_at／superseded_by（雲端檔仍在，內容已是新版，不再收回）。"""
    for p, e in ledger["uploaded"].items():
        if p != path and fid and e.get("file_id") == fid and not e.get("trashed_at"):
            e.update(trashed_at=now(), superseded_by=path, trashed_by="same-name-update")


def _hold_uploader(uploader, entry):
    """TrashHoldLaw：登記有 trash_hold → 更新既有雲端檔前先 keep_revision（失敗即拋，不覆蓋）；否則原樣回 uploader。"""
    if not (entry.get("layout") or {}).get("trash_hold"):
        return uploader

    def up(path, dst, fid=None, **kw):
        if fid:
            DL.keep_revision(fid)
        return uploader(path, dst, fid, **kw)
    return up


def _upload_item(it, fs, ledger, cwd, uploader, vapi, runner):
    """單檔：（CompressLaw 壓縮）→ 逐目錄上傳＋核對 → 記帳；失敗拋例外由 sync 收進 failed。"""
    prev = ledger["uploaded"].get(it["path"]) or {}
    fid = None if prev.get("trashed_at") else prev.get("file_id")  # 已在垃圾桶的舊檔不更新，另建新檔
    tmp = Path(tempfile.mkdtemp(prefix="drive-compress-"))
    try:
        lay = next((fs[k]["layout"] for k in it["folders"] if (fs[k].get("layout") or {}).get("compressor")), None)
        cz = DM.compress_via(dict(lay, cwd=cwd), it["path"], tmp, runner) if lay else None   # CompressLaw
        for k in it["folders"]:
            with DL.account(fs[k]):
                fid, rname = DV.upload_to(_hold_uploader(uploader, fs[k]), fs[k], it["path"], cwd, fid if prev.get("folders") == [k] else None,
                                          vapi, runner, content=cz["path"] if cz else None,
                                          find=lambda rn, dst, _k=k: same_name_fid(ledger, it["path"], _k, rn, dst, vapi))
        retire_same_file(ledger, it["path"], fid)
        ledger["uploaded"][it["path"]] = dict({"sha256": it["sha256"], "folders": it["folders"], "file_id": fid,
                                               "remote_name": rname, "event": "auto", "at": now()},
                                              **(DM.remote_fields(cz, DV.md5) if cz else {}))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def record_sources(done, fs, ledger, report, setter=None):
    """SourceMapLaw（261209）：剛上傳且 Drive 名≠本機名的檔 → 雲端寫 appProperties.source_name／source_dir，
    並 upsert layout.name_map 對照表（未設則只寫屬性）。失敗不擋上傳，列 report["source_map_failed"]。"""
    import drive_album as DA
    fails = report.setdefault("source_map_failed", [])
    for it in done:
        ent = ledger["uploaded"].get(it["path"]) or {}
        fid, rname = ent.get("file_id"), ent.get("remote_name")
        if not fid or not rname or rname == Path(it["path"]).name:
            continue
        lay = next((fs[k].get("layout") for k in it["folders"] if fs[k].get("layout")), None) or {}
        try:
            with DL.account(DL.for_folders(fs, it["folders"])):
                DA.record_source(lay, fid, rname, it["path"], setter=setter)
        except Exception as e:  # noqa: BLE001
            fails.append({"path": it["path"], "error": str(e)})


def sync(repo_root=None, files=None, dry_run=False, uploader=None, trasher=None, report=None, vapi=None, runner=None):
    """personal 目錄：新內容自動上傳並記帳，再依 SupersedeLaw 收回被取代者。→ (done[], failed[(item, err)])。
    report（dict，選填）回填 superseded（未上傳的被取代候選）、pruned、prune_failed、verified（上傳後核對列）。
    vapi／runner：UploadVerifyLaw（drive_verify.py）的雲端查詢與帳本指令（測試注入）。"""
    real, cwd = uploader is None, _root(repo_root)
    uploader = uploader or gws_upload
    report = {} if report is None else report
    fs = folders()
    if not fs:
        return [], []
    # SyncLockFirstLaw（261123 急件 044）：鎖先於整 repo 重掃描；多窗同時觸發時拿不到鎖者零掃描即退（dry-run 唯讀不鎖）
    lock = None if dry_run else _sync_lock()
    if not dry_run and lock is None:   # 另一個 sync（h29 背景）正在跑（壓縮可能數分鐘）→ 本次略過，下次觸發再來
        report["busy"] = True
        report["holder"] = sync_lock_holder()
        return [], []
    try:
        return _sync_locked(repo_root, files, dry_run, uploader, report, vapi, runner, real, cwd, fs, trasher)
    finally:
        if lock is not None:
            os.close(lock)
            _touch_sync_stamp()


def _sync_locked(repo_root, files, dry_run, uploader, report, vapi, runner, real, cwd, fs, trasher):
    ledger = load_ledger()
    items = [c for c in candidates(repo_root, files, fs=fs, ledger=ledger, scope="personal") if c["state"] == "new"]
    items, held = DG.gate_items(items, fs, cwd, runner)   # FinishedGate：非成品／缺標題／分類查無 → 不傳（hook 靜默，sync 列債）
    report["held"] = [dict(it, why=w) for it, w in held]
    keys = {k for it in items for k in it["folders"]} | {k for k, _ in repo_entries(repo_root or os.getcwd(), fs, "personal")}
    sup = supersede_map(repo_root, fs, ledger, keys, extra=items, runner=runner)
    report["superseded"] = [dict(it, superseded_by=sup[it["path"]]) for it in items if it["path"] in sup]
    items = [it for it in items if it["path"] not in sup]
    if dry_run:
        report["pruned"] = [a for a in prune_actions(repo_root, fs, ledger, keys, extra=items, assume_uploaded=items, runner=runner)
                            if a["scope"] == "personal" and not a.get("hold")]
        return items, []
    done, failed = [], []
    for it in items:
        try:
            _upload_item(it, fs, ledger, cwd, uploader, vapi, runner)
            done.append(it)
        except Exception as e:  # noqa: BLE001
            failed.append((it, str(e)))
    if done:
        save_ledger(ledger)
        if real:
            record_sources(done, fs, ledger, report)   # SourceMapLaw：雲端名≠本機名 → 來源屬性＋對照表
    pruned, pfailed = apply_prune(prune_actions(repo_root, fs, ledger, keys, runner=runner), ledger, trasher)
    report["pruned"], report["prune_failed"] = pruned, pfailed
    failed += DV.after_upload(fs, ledger, keys, done, report, cwd, now(), real, vapi, runner)  # UploadVerifyLaw（先回寫帳本 → 狀態＝待審）
    # 收斂也在鎖內：261122 實測另一個 sync 的空目錄收回把剛放進檔的「故事 | story」移進垃圾桶（i235）
    DL.after_sync(fs, keys, report, [done, pruned], real)   # StatusTreeLaw relocate 依最新狀態歸位
    warn_master_missing(done, report)
    return done, failed


def master_missing(path):
    """上傳檔位於 .ai-core/videos/{channel}/resources/{work}/ 底下但 references/{work}.md 主檔不存在 → 回主檔路徑，否則 None。"""
    parts = Path(path).parts
    for i in range(len(parts) - 2, 1, -1):
        if parts[i - 1] == "resources" and i >= 3 and parts[i - 3] == "videos":
            m = Path(*parts[:i - 1]) / "references" / f"{parts[i]}.md"
            return None if m.is_file() else m
    return None


def warn_master_missing(done, report=None):
    """上傳成功後補提醒：片子已上傳但影片主檔缺 → stderr 警告並印建立指令（video-create／video-slate-ledger）。"""
    miss = sorted({str(m) for it in done for m in [master_missing(it["path"])] if m})
    for m in miss:
        print(f"警告：影片已上傳但主檔不存在 {m}\n  建立：python3 ${{CLAUDE_SKILL_DIR}}/../video-create/scripts/new.py <slug> --title … --genre …（新片）"
              f"或 video_paths.py plan／apply（既有檔）；補完跑 python3 ${{CLAUDE_SKILL_DIR}}/../videos-contract/scripts/video_slate.py check", file=sys.stderr)
    if report is not None and miss:
        report["master_missing"] = miss
    return miss


SYNC_DEBOUNCE_S = 60   # SyncDebounceLaw（261123 急件 044）：近 60 秒已啟動或剛完成 → h29 不再 spawn


def _sync_stamp():
    return ledger_path().with_suffix(".sync.stamp")


def _touch_sync_stamp():
    try:
        p = _sync_stamp()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.touch()
    except OSError:
        pass


def sync_recent(window=SYNC_DEBOUNCE_S):
    """近 window 秒內 h29 已 spawn 或 sync 剛完成 → True。"""
    try:
        return time.time() - _sync_stamp().stat().st_mtime < window
    except OSError:
        return False


def sync_running():
    """全機 sync 鎖正被持有 → True（探測後立即釋放）。"""
    fd = _sync_lock()
    if fd is None:
        return True
    os.close(fd)
    return False


def sync_lock_holder():
    """鎖檔記的持有者 → {"pid", "since", "alive"}；讀不到 → {}。"""
    try:
        pid, since = (int(x) for x in ledger_path().with_suffix(".sync.lock").read_text().split()[:2])
    except (OSError, ValueError):
        return {}
    try:
        os.kill(pid, 0)
        alive = True
    except PermissionError:
        alive = True
    except OSError:
        alive = False
    return {"pid": pid, "since": since, "alive": alive}


def _sync_lock():
    """全機一把非阻塞 flock（帳本旁 .sync.lock）；拿不到 → None。無 fcntl（Windows）→ 不鎖。"""
    p = ledger_path().with_suffix(".sync.lock")
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(p), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        import fcntl
    except ImportError:
        return fd
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:   # BusyHolderLaw：寫入持有者 pid＋啟動時刻，拿不到鎖者可明說誰在跑
            os.ftruncate(fd, 0)
            os.write(fd, ("%d %d\n" % (os.getpid(), int(time.time()))).encode())
        except OSError:
            pass
        return fd
    except OSError:
        os.close(fd)
        return None


# ── SupersedeLaw：同一原子主題只留一份最新最完整 ──────────────────
def _ledger_version(fs, key, path, runner):
    """發片帳本 slate.version（經 layout.classifier）；查不到 → None。"""
    lay = (fs.get(key) or {}).get("layout")
    if not lay or not lay.get("classifier"):
        return None
    try:
        v = DL._raw_route(lay, DL.base_slug(path), runner).get("version")
        return int(v) if v else None
    except Exception:  # noqa: BLE001
        return None


def _universe(repo_root, fs, ledger, key, extra=(), runner=None):
    """某雲端目錄鍵的主題宇宙：帳本中仍在雲端者 ∪ 本機 watch 全版本 ∪ 指定候選。→ {path: info}。"""
    out = {}
    for path, e in ledger["uploaded"].items():
        if key in (e.get("folders") or []) and not e.get("trashed_at"):
            out[path] = {"path": path, "entry": e}
    entry = fs.get(key) or {}
    roots = {main_root(repo_root or os.getcwd())}
    for r in roots:
        if (entry.get("repo") or "").lower() == r.name.lower():
            for p in watched_files(r, entry, all_versions=True):
                out.setdefault(str(p), {"path": str(p), "entry": {}})
    for it in extra:
        if key in it["folders"]:
            out.setdefault(it["path"], {"path": it["path"], "entry": {}})
    cache = {}
    for v in out.values():
        v.update(topic_of(v["path"]), mtime=_mtime(v["path"], v["entry"]))
        n = vout_version(v["path"])
        if n is not None:   # vN/out 目錄版號即正式版號
            v["rank"] = n
        elif isinstance(v["rank"], int) and v["rank"] > 1:
            slug = DL.base_slug(v["path"])
            if slug not in cache:
                cache[slug] = _ledger_version(fs, key, v["path"], runner)
            v["rank"] = cap_rank(v["rank"], cache[slug])
    return out


def supersede_map(repo_root, fs, ledger, keys, extra=(), runner=None):
    out = {}
    for k in sorted(keys):
        out.update(_decide(_universe(repo_root, fs, ledger, k, extra, runner)))
    return out


def prune_actions(repo_root, fs, ledger, keys, extra=(), assume_uploaded=(), runner=None):
    """仍在雲端（帳本有 file_id、未收回）且被取代者 → [{path, file_id, folder, scope, superseded_by}]。
    安全閘：取代者本身須已在雲端且內容為最新（assume_uploaded＝dry-run 假設本輪會上傳者）。"""
    assumed = {it["path"] for it in assume_uploaded}
    acts = []
    for k in sorted(keys):
        uni = _universe(repo_root, fs, ledger, k, extra, runner)
        for path, keeper in sorted(_decide(uni).items()):
            e = ledger["uploaded"].get(path) or {}
            if not e.get("file_id") or e.get("trashed_at") or k not in (e.get("folders") or []):
                continue
            if DG.check(keeper, dict((fs.get(k) or {}).get("layout") or {}, cwd=_root(repo_root)) or None, runner):
                continue   # FinishedGate：取代者須為正式成品且算得出 TitleName／分類，中間檔永不觸發覆蓋
            ke = ledger["uploaded"].get(keeper) or {}
            fresh = keeper in assumed or (ke.get("file_id") and not ke.get("trashed_at") and
                                          (not Path(keeper).is_file() or ke.get("sha256") == sha256(keeper)))
            if not fresh:
                continue
            acts.append({"path": path, "file_id": e["file_id"], "folder": k, "scope": scope_of(fs.get(k) or {}),
                         "superseded_by": keeper})
    return acts


def apply_prune(acts, ledger, trasher=None):
    """只動 scope=personal；work 一律不碰（由 prune CLI 列出提醒）。→ (done[], failed[(act, err)])。"""
    done, failed = [], []
    for a in acts:
        if a["scope"] != "personal":
            continue
        try:
            if trasher:
                trasher(a["file_id"])
            else:   # SecondCopyLaw：影片舊版成片要新版讀回才收；其餘要有指紋相同的第二份
                with DL.account(folders().get(a["folder"])):
                    gws_trash(a["file_id"], superseded_by=(ledger["uploaded"].get(a["superseded_by"]) or {}).get("file_id"), ledger=ledger)
        except NoSecondCopy as e:
            a["hold"] = str(e)   # 舊版留在雲端原位、不記帳
            continue
        except Exception as e:  # noqa: BLE001
            failed.append((a, str(e)))
            continue
        ledger["uploaded"][a["path"]].update(trashed_at=now(), superseded_by=a["superseded_by"], trashed_by="supersede")
        done.append(a)
    if done:
        save_ledger(ledger)
    return done, failed


def deliver_files(files, event="final"):
    """供產出最終檔的 skill（finalize.py）呼叫：personal 直接上傳、work 印提醒；任何例外只警告。"""
    try:
        files = [str(f) for f in files]
        rep = {}
        done, failed = sync(files=files, report=rep)
        text = render_sync(done, failed, folders(), rep)
        if text:
            print(text)
        text, _ = remind(files=files, event=event)
        if text:
            print(text)
    except Exception as e:  # noqa: BLE001
        print(f"[drive-upload] 略過雲端交付（{e}）", file=sys.stderr)


# ── lint ──────────────────────────────────────────────────
def lint(reg=None):
    return DT.lint_fs(folders(reg))


# ── CLI（argparse 建構與子命令分派在 drive_cli.py；此處只留薄入口，對外 CLI／import 介面不變）──
def main(argv=None):
    import drive_cli
    return drive_cli.main(sys.modules[__name__], argv)


if __name__ == "__main__":
    sys.exit(main())
