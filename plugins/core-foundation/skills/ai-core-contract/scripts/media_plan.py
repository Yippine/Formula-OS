#!/usr/bin/env python3
"""media_plan.py — 三實體（images／audio／videos）登記的 plan／apply 共用引擎（i02 P2，261105；stdlib only，Pillow／ffprobe 選用）。

規格 SSOT：.ai-core/tasks/260101-demo-df5bd8/references/i02_r01_note-entry-coverage.formula.md §4.5（＋i02_r02 第七～八節）；
路徑律＝entity-layout-law.formula.md §2／§4（images、audio：resources/{stem}.{ext}；videos：resources/{slug}/src/{原檔名}）。
image_entity.py／audio_entity.py／video_paths.py 的 plan／apply 子命令與 note-import MediaRoute 共用本檔（單一碼路）。

  plan  --entity E <src...> [-n D] [--type T] [--keep-source] [--rename a=b]... [--provenance P] [--root R] [--out P.json]
        → 零寫入（--out 只寫計畫檔本身，須在 job 目錄）；印 PlanItem[] JSON（含來源指紋與來源目錄清單）
  check --plan P.json                        → StaleLaw：來源指紋／來源目錄清單／目的地是否仍與計畫一致；不一致 exit 4 並指名
  apply --plan P.json [--set i.field=v]... [--journal J]
        → 先全數 check（任一不符整批不動，exit 4）→ 逐項 mv|cp → 建主檔 → 寫 journal（預設與計畫同目錄 apply-journal.jsonl）
  revert --journal J                         → 依 journal 倒序還原（搬回原處、刪新建主檔與空目錄）
  kind <file...>                             → TieBreak：image｜audio｜video｜none（gif 看幀數、webm 看有無影像串流）

Exit：0 ok｜2 用法錯｜3 計畫內有衝突（目的地已存在等，plan 階段即標出）｜4 stale（apply 拒套用）
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import entity_fm  # noqa: E402

ENTITIES = ("images", "audio", "videos")
EXTS = {
    "images": {".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic", ".heif", ".bmp", ".tif", ".tiff", ".svg", ".avif", ".dng"},
    "audio": {".wav", ".mp3", ".m4a", ".flac", ".aac", ".ogg", ".opus", ".wma", ".aiff", ".aif", ".amr", ".webm"},
    "videos": {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".gif", ".flv", ".wmv", ".ts"},
}
KIND2ENTITY = {"image": "images", "audio": "audio", "video": "videos"}
STALE_LINE = "核可後若你在執行前改動、搬走或新增這些檔案，系統會停下並重新出計畫，不會照舊計畫硬做。"
SETTABLE = {"type", "domain", "stem", "move", "provenance", "share_scope", "status", "title"}


# ---------- 根與指紋 ----------

def aicore_root(override: str | None = None) -> Path:
    """與 images-contract／audio-contract aicore_root() 同序；--root 優先（沙盒測試）。"""
    if override:
        p = Path(override).expanduser()
        return p if p.name == ".ai-core" else p / ".ai-core"
    for key in ("AI_CORE_ROOT", "AICORE_ROOT"):
        v = os.environ.get(key)
        if v:
            p = Path(v).expanduser()
            if p.name == ".ai-core" and p.is_dir():
                return p
            if (p / ".ai-core").is_dir():
                return p / ".ai-core"
    pd = os.environ.get("CLAUDE_PROJECT_DIR")
    if pd and (Path(pd).expanduser() / ".ai-core").is_dir():
        return Path(pd).expanduser() / ".ai-core"
    for p in [Path.cwd(), *Path.cwd().parents]:
        if (p / ".ai-core").is_dir():
            return p / ".ai-core"
    return Path.home() / ".ai-core"


def fingerprint(path) -> dict:
    """大小＋mtime_ns＋前 1 MB sha256；目錄＝逐檔指紋的合併雜湊（新增／刪除／改動皆會變）。"""
    p = Path(path)
    if not p.exists():
        return {"exists": False}
    if p.is_dir():
        h = hashlib.sha256()
        n = 0
        for f in sorted(x for x in p.rglob("*") if x.is_file()):
            fp = fingerprint(f)
            h.update(f"{f.relative_to(p)}|{fp['size']}|{fp['mtime_ns']}|{fp['sha256_1mb']}\n".encode())
            n += 1
        return {"exists": True, "dir": True, "files": n, "sha256_tree": h.hexdigest()}
    st = p.stat()
    with open(p, "rb") as fh:
        head = fh.read(1 << 20)
    return {"exists": True, "size": st.st_size, "mtime_ns": st.st_mtime_ns,
            "sha256_1mb": hashlib.sha256(head).hexdigest()}


def dir_listing(d) -> list[str]:
    d = Path(d)
    return sorted(str(x.relative_to(d)) for x in d.rglob("*") if x.is_file()) if d.is_dir() else []


# ---------- TieBreak ----------

def _ffprobe_streams(p: Path) -> list[str] | None:
    if not shutil.which("ffprobe"):
        return None
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "json", str(p)],
                           capture_output=True, text=True, timeout=60)
        return [s.get("codec_type") for s in json.loads(r.stdout or "{}").get("streams", [])]
    except (subprocess.SubprocessError, json.JSONDecodeError):
        return None


def _gif_frames(p: Path) -> int:
    try:
        from PIL import Image  # type: ignore
        with Image.open(p) as im:
            return getattr(im, "n_frames", 1)
    except Exception:  # noqa: BLE001
        data = p.read_bytes()
        return max(1, data.count(b"\x21\xf9\x04"))   # Graphic Control Extension 數≈幀數


def kind(path) -> str:
    """副檔名先、內容嗅探兜底（i02 §2.3 TieBreak）：image｜audio｜video｜none。"""
    p = Path(path)
    ext = p.suffix.lower()
    hits = [e for e in ENTITIES if ext in EXTS[e]]
    if not hits:
        return "none"
    if ext == ".gif":
        return "video" if _gif_frames(p) > 1 else "image"
    if ext == ".webm":
        st = _ffprobe_streams(p)
        return "video" if (st is None or "video" in st) else "audio"
    return {"images": "image", "audio": "audio", "videos": "video"}[hits[0]]


# ---------- probe（輕量；完整 probe 在各 contract 腳本） ----------

def _probe_av(p: Path) -> dict:
    out = {}
    if not shutil.which("ffprobe"):
        return out
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(p)],
                           capture_output=True, text=True, timeout=60)
        j = json.loads(r.stdout or "{}")
    except (subprocess.SubprocessError, json.JSONDecodeError):
        return out
    fmt = j.get("format") or {}
    dur = fmt.get("duration")
    if dur:
        s = float(dur)
        out["duration_sec"] = round(s, 2)
        out["duration"] = f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{int(s % 60):02d}"
    ct = (fmt.get("tags") or {}).get("creation_time")
    if ct:
        out["creation_time"] = ct
    return out


def _probe_image(p: Path) -> dict:
    out = {}
    try:
        from PIL import Image  # type: ignore
        with Image.open(p) as im:
            out["width"], out["height"] = im.size
            ex = im.getexif()
            sub = ex.get_ifd(0x8769) if ex else {}
            dt = (sub or {}).get(0x9003) or ex.get(0x0132)
            if dt:
                try:
                    out["taken_at"] = datetime.strptime(str(dt), "%Y:%m:%d %H:%M:%S").isoformat()
                except ValueError:
                    pass
            cam = " ".join(str(x).strip() for x in (ex.get(0x010F), ex.get(0x0110)) if x)
            if cam:
                out["camera"] = cam
    except Exception:  # noqa: BLE001
        pass
    return out


# ---------- 命名與推斷 ----------

def kebab(name: str) -> str:
    s = re.sub(r"[\s_]+", "-", name.strip().lower())
    s = re.sub(r"[^\w\-㐀-鿿]", "-", s)
    return re.sub(r"-{2,}", "-", s).strip("-") or "untitled"


def _yymmdd(iso: str | None, fallback: Path) -> str:
    if iso:
        try:
            return datetime.fromisoformat(iso.replace("Z", "+00:00")).strftime("%y%m%d")
        except ValueError:
            pass
    return datetime.fromtimestamp(fallback.stat().st_mtime).strftime("%y%m%d")


def _track(sec: float | None) -> str:
    if sec is None:
        return "short"
    return "micro" if sec <= 60 else "short" if sec <= 600 else "long"


def infer(entity: str, p: Path, meta: dict) -> tuple[str, str]:
    """(type, 推斷依據)。只給預設，Gate 可改（--set i.type=…）；值域 SSOT 在各 contract。"""
    if entity == "images":
        if meta.get("camera"):
            return "photo", "相機 EXIF"
        return ("screenshot", "PNG 無 EXIF") if p.suffix.lower() == ".png" else ("photo", "預設")
    if entity == "audio":
        d = meta.get("duration_sec")
        return ("sfx", "短於 30 秒") if d is not None and d < 30 else ("voice", "預設（錄音）")
    return ("footage", "有拍攝時間") if meta.get("creation_time") else ("recording", "預設")


def stem_of(entity: str, p: Path, meta: dict, rename: str | None) -> str:
    base = kebab(Path(rename).stem if rename else p.stem)
    if re.match(r"^\d{6}-", base):
        return base
    day = _yymmdd(meta.get("taken_at") or meta.get("creation_time"), p)
    if entity == "videos":
        return f"{day}-{_track(meta.get('duration_sec'))}-{base}"
    return f"{day}-{base}"


def dests(item: dict, root: Path) -> None:
    e, d, s = item["entity"], item["domain"], item["stem"]
    base = root / e / d
    ext = Path(item["src"]).suffix.lower()
    if e == "videos":
        item["dest_resource"] = str(base / "resources" / s / "src" / Path(item["rename_from"]).name)
        item["dest_resource_root"] = str(base / "resources" / s)
    else:
        item["dest_resource"] = str(base / "resources" / f"{s}{ext}")
        item["dest_resource_root"] = item["dest_resource"]
    item["dest_reference"] = str(base / "references" / f"{s}.md")


def _in_entity(p: Path, root: Path) -> bool:
    try:
        rel = p.resolve().relative_to(root.resolve()).parts
    except ValueError:
        return False
    return "resources" in rel and not (rel and rel[1:2] and rel[1].startswith("_"))


def move_mode(p: Path, root: Path, keep: bool) -> tuple[str, str]:
    if "/_inbox/" in str(p.resolve()):
        return "mv", "收件匣恆 mv"
    if _in_entity(p, root):
        return "cp", "來源在他實體 resources（不搬他實體資產）＋derived_from"
    return ("cp", "--keep-source") if keep else ("mv", "預設 mv")


def plan_item(entity: str, src, domain: str, root: Path, *, typ=None, keep=False, rename=None,
              provenance="self_made", extras=None) -> dict:
    p = Path(src).expanduser().resolve()
    meta = _probe_image(p) if entity == "images" else _probe_av(p)
    t, why = (typ, "指定") if typ else infer(entity, p, meta)
    mv, mv_why = move_mode(p, root, keep)
    item = {"entity": entity, "src": str(p), "fingerprint": fingerprint(p), "move": mv, "move_basis": mv_why,
            "stem": stem_of(entity, p, meta, rename), "rename_from": p.name, "type": t,
            "type_source": "specified" if typ else "inferred", "type_basis": why, "domain": domain,
            "provenance": provenance, "meta": meta, "extras": dict(extras or {})}
    if entity == "videos":
        item["extras"].setdefault("share_scope", "personal")
        item["extras"].setdefault("status", "recorded" if provenance == "self_made" else None)
        item["extras"]["track"] = _track(meta.get("duration_sec"))
        item["extras"].setdefault("transcript", "pending")
    if entity == "audio" and t in ("voice", "podcast"):
        item["extras"].setdefault("transcript", "pending")
    dests(item, root)
    return item


def build_plan(entity_items: list[dict], root: Path, job: str | None = None, extra_sources=(), src_roots=()) -> dict:
    """entity_items＋其他（如 note-import notes 側）來源 → 計畫；src_dirs 記來源所在目錄清單（偵測「新增檔案」）；
    src_roots＝使用者給的來源目錄，遞迴列清單（子目錄新增檔也算）。"""
    sources, dirs = {}, {}
    for r in src_roots:
        if Path(r).is_dir():
            dirs[str(Path(r).resolve())] = dir_listing(r)
    for s in [i["src"] for i in entity_items] + [str(Path(x).resolve()) for x in extra_sources]:
        sources[s] = fingerprint(s)
        d = s if Path(s).is_dir() else str(Path(s).parent)
        dirs.setdefault(d, dir_listing(d) if Path(s).is_dir() else sorted(x.name for x in Path(d).iterdir() if x.is_file()))
    for i, it in enumerate(entity_items):
        it["id"] = i
    plan = {"version": 1, "created": datetime.now().astimezone().isoformat(timespec="seconds"), "root": str(root),
            "job": job, "sources": sources, "src_dirs": dirs, "recursive_dirs": [str(Path(r).resolve()) for r in src_roots
                                                                                   if Path(r).is_dir()], "items": entity_items}
    plan["conflicts"] = conflicts(plan)
    return plan


def conflicts(plan: dict) -> list[str]:
    out, seen = [], set()
    for it in plan["items"]:
        for k in ("dest_reference", "dest_resource_root"):
            d = it[k]
            if Path(d).exists():
                out.append(f"#{it['id']} {it['rename_from']}：目的地已存在 {d}（改 stem：--set {it['id']}.stem=…）")
            if d in seen:
                out.append(f"#{it['id']} {it['rename_from']}：與同批其他檔目的地相同 {d}")
            seen.add(d)
    return out


# ---------- StaleLaw ----------

def stale(plan: dict) -> list[str]:
    """回傳不一致原因（空＝可套用）。比對：來源指紋、來源目錄清單（新增／刪除）、目的地衝突。"""
    out = []
    for s, fp in plan["sources"].items():
        now = fingerprint(s)
        if not now.get("exists"):
            out.append(f"來源已不在：{s}")
        elif now != fp:
            diff = [k for k in ("size", "mtime_ns", "sha256_1mb", "files", "sha256_tree") if now.get(k) != fp.get(k)]
            out.append(f"來源已改動：{s}（{'、'.join(diff)} 不同）")
    for d, listing in plan["src_dirs"].items():
        if not Path(d).is_dir():
            continue
        rec = d in plan["sources"] or d in plan.get("recursive_dirs", [])
        cur = dir_listing(d) if rec else sorted(x.name for x in Path(d).iterdir() if x.is_file())
        added = sorted(set(cur) - set(listing))
        if added:
            out.append(f"來源目錄新增了檔案：{d} → {'、'.join(added)}")
    out += conflicts(plan)
    return out


# ---------- apply／revert ----------

def apply_sets(plan: dict, sets: list[str]) -> None:
    root = Path(plan["root"])
    for s in sets or []:
        m = re.match(r"^(\d+)\.(\w+)=(.*)$", s)
        if not m or m.group(2) not in SETTABLE:
            raise ValueError(f"--set 格式為 i.field=v，field ∈ {sorted(SETTABLE)}：{s}")
        i, f, v = int(m.group(1)), m.group(2), m.group(3)
        it = plan["items"][i]
        if f in ("share_scope", "status", "title"):
            it["extras"][f] = v
        else:
            it[f] = v
            if f == "type":
                it["type_source"] = "specified"
        dests(it, root)


def _yq(v) -> str:
    return json.dumps(v, ensure_ascii=False) if not isinstance(v, (int, float)) or isinstance(v, bool) else str(v)


def main_md(it: dict, imported_by: str) -> str:
    meta, ex = it["meta"], it["extras"]
    title = ex.get("title") or Path(it["rename_from"]).stem
    fm = {"title": title, "type": it["type"], "domain": it["domain"], "content_provenance": it["provenance"],
          "original_name": it["rename_from"], "resource_status": "local",
          "created": datetime.now().astimezone().isoformat(timespec="seconds"), "imported_by": imported_by}
    if it["type_source"] == "inferred":
        fm["type_inferred"] = True
    for k in ("taken_at", "camera", "width", "height", "duration", "creation_time"):
        if meta.get(k) is not None:
            fm[k] = meta[k]
    for k in ("share_scope", "status", "track", "transcript", "derived_from", "related", "import_batch"):
        if ex.get(k) is not None:
            fm[k] = ex[k]
    if it["move"] == "cp" and "他實體" in it.get("move_basis", ""):
        fm.setdefault("derived_from", it["src"])
    head = "---\n" + "".join(f"{k}: {_yq(v)}\n" for k, v in fm.items()) + "---\n\n"
    rel = os.path.relpath(it["dest_resource"], Path(it["dest_reference"]).parent)
    body = [f"# {title}", "", f"原檔：[{it['rename_from']}](<{rel}>)（{it['move']} 自 `{Path(it['src']).parent}`）", ""]
    if it["entity"] == "audio" and ex.get("transcript"):
        body += ["## 逐字稿", "", "（pending：交 audio-create Step 7 voice-transcribe）", ""]
    if it["entity"] == "videos":
        body += ["## 逐字稿", "", "（pending：note-from-video 本機影片轉換由 video-fetch 卡建置中）", ""]
    return head + "\n".join(body)


def apply(plan: dict, journal: Path, imported_by: str = "media_plan") -> list[dict]:
    reasons = stale(plan)
    if reasons:
        raise StaleError(reasons)
    done = []
    with open(journal, "a", encoding="utf-8") as jl:
        start = jl.tell()
        ops = []

        def log(**kw):
            ops.append(kw)
            jl.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), **kw}, ensure_ascii=False) + "\n")
            jl.flush()

        try:
            for it in plan["items"]:
                for d in (Path(it["dest_resource"]).parent, Path(it["dest_reference"]).parent):
                    missing = [x for x in [d, *d.parents] if not x.exists()]
                    for x in reversed(missing):
                        x.mkdir()
                        log(op="mkdir", path=str(x))
                if it["move"] == "mv":
                    shutil.move(it["src"], it["dest_resource"])
                else:
                    shutil.copy2(it["src"], it["dest_resource"])
                log(op=it["move"], src=it["src"], dst=it["dest_resource"], item=it["id"], fp=fingerprint(it["dest_resource"]))
                entity_fm.create(it["dest_reference"], main_md(it, imported_by))
                log(op="create", path=it["dest_reference"], item=it["id"], fp=fingerprint(it["dest_reference"]))
                done.append({"id": it["id"], "entity": it["entity"], "md": it["dest_reference"], "resource": it["dest_resource"],
                             "move": it["move"]})
        except Exception:
            # 只回復這次套用；若檔案被另行修改，保留 journal 供人工排除。
            _undo(ops)
            jl.truncate(start)
            raise
    return done


def revert_conflicts(ops: list[dict]) -> list[str]:
    """撤銷前整批檢查：套用後被改過的檔、搬不回去的原檔 → 原因清單（空＝可撤銷）。舊 journal 沒有 fp 欄 → 只查得到搬回衝突。"""
    out = []
    for op in ops:
        dst = op.get("dst") or op.get("path")
        if op["op"] in ("create", "mv", "cp") and op.get("fp") and Path(dst).exists() and fingerprint(dst) != op["fp"]:
            out.append(f"套用後被改過：{dst}")
        if op["op"] == "mv":
            d, s = Path(op["dst"]).exists(), Path(op["src"]).exists()
            if d == s:   # 都在＝原位置有新檔；都不在＝檔案不見。只有 src 在＝上次已搬回，可續
                out.append(f"原位置已有別的檔，搬不回去：{op['src']}" if d else f"原檔與目的檔都不見了：{op['dst']}")
    return out


def revert(journal: Path) -> list[str]:
    ops = [json.loads(x) for x in journal.read_text(encoding="utf-8").splitlines() if x.strip()]
    out = _undo(ops)
    journal.rename(journal.with_suffix(".reverted.jsonl"))
    return out


def _undo(ops):
    bad = revert_conflicts(ops)
    if bad:
        raise StaleError(bad)
    out = []
    for op in reversed(ops):
        k = op["op"]
        if k == "create" and Path(op["path"]).parent.is_dir():
            path = Path(op["path"])
            with entity_fm.locked(path) as p:
                bad = revert_conflicts([op])
                if bad:
                    raise StaleError(bad)
                if path.exists():
                    path.unlink()
                    out.append(f"刪 {path}")
                entity_fm.drop_lock(p)
        elif k == "mv" and Path(op["dst"]).exists() and not Path(op["src"]).exists():
            Path(op["src"]).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(op["dst"], op["src"])
            out.append(f"搬回 {op['src']}")
        elif k == "cp" and Path(op["dst"]).exists():
            Path(op["dst"]).unlink()
            out.append(f"刪複本 {op['dst']}")
        elif k == "mkdir" and Path(op["path"]).is_dir() and not any(Path(op["path"]).iterdir()):
            Path(op["path"]).rmdir()
    return out


class StaleError(RuntimeError):
    def __init__(self, reasons):
        super().__init__("\n".join(reasons))
        self.reasons = reasons


# ---------- 顯示 ----------

def gate_lines(plan: dict) -> list[str]:
    icon = {"images": "🖼", "audio": "🎧", "videos": "🎬"}
    root = Path(plan["root"])
    out = []
    for it in plan["items"]:
        rel = lambda p: os.path.relpath(p, root.parent)  # noqa: E731
        res = rel(it["dest_resource_root"]) + ("/" if it["entity"] == "videos" else "")
        tag = "推斷" if it["type_source"] == "inferred" else "指定"
        extra = "  ".join(f"{k}={v}" for k, v in it["extras"].items() if v is not None and k in ("share_scope", "track", "transcript"))
        out.append(f"  #{it['id']} {icon[it['entity']]} {it['rename_from']} ──{it['move']}──▶ {res}")
        out.append(f"       新建 ▶ {rel(it['dest_reference'])}  type={it['type']}（{tag}：{it['type_basis']}）  {extra}".rstrip())
    return out


# ---------- CLI ----------

def _opts(argv, name):
    return [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == name]


def _opt(argv, name, default=None):
    v = _opts(argv, name)
    return v[-1] if v else default


def _positional(argv):
    takes = {"--entity", "-n", "--domain", "--channel", "--type", "--rename", "--provenance", "--root", "--out", "--plan", "--set",
             "--journal", "--imported-by"}
    out, skip = [], False
    for a in argv:
        if skip:
            skip = False
            continue
        if a in takes:
            skip = True
            continue
        if not a.startswith("-"):
            out.append(a)
    return out


def _plan_target_ok(out, plan) -> bool:
    """計畫檔只准寫新檔，或覆蓋舊的計畫檔；來源檔（含硬連結、來源目錄內）一律不准。"""
    p = Path(out).resolve()
    for s in [*plan["sources"], *plan.get("recursive_dirs", [])]:
        q = Path(s).resolve()
        if p == q or q in p.parents or (p.exists() and q.exists() and p.samefile(q)):
            return False
    if not p.exists():
        return True
    try:
        old = json.loads(p.read_text(encoding="utf-8"))
        return isinstance(old, dict) and "sources" in old and "items" in old
    except (OSError, ValueError):
        return False


def cli_plan(argv, entity=None) -> int:
    entity = entity or _opt(argv, "--entity")
    srcs = _positional(argv)
    if entity not in ENTITIES or not srcs:
        print(__doc__)
        return 2
    root = aicore_root(_opt(argv, "--root"))
    domain = _opt(argv, "-n") or _opt(argv, "--domain") or _opt(argv, "--channel") or ("experiment" if entity == "videos" else "life")
    if entity == "videos" and domain in ("life", "learning", "work"):   # 261127 頻道制：videos 不再產生舊 domain 目錄
        print(f"❌ videos 的 -n 須為頻道代號（清單＝`video_paths.py domains`；舊 domain {domain!r} 已廢）", file=sys.stderr)
        return 2
    rmap = dict(r.split("=", 1) for r in _opts(argv, "--rename") if "=" in r)
    items = []
    for s in srcs:
        k = kind(s)
        if KIND2ENTITY.get(k) != entity:
            print(f"⚠ {s}：判定為 {k}，不屬 {entity}（轉交對應 create）", file=sys.stderr)
            continue
        items.append(plan_item(entity, s, domain, root, typ=_opt(argv, "--type"), keep="--keep-source" in argv,
                               rename=rmap.get(Path(s).name), provenance=_opt(argv, "--provenance", "self_made")))
    plan = build_plan(items, root, job=os.environ.get("CLAUDE_JOB_DIR"))
    out = _opt(argv, "--out")
    if out and not _plan_target_ok(out, plan):
        print(f"❌ --out 指向來源檔或既有的非計畫檔，拒絕覆蓋：{out}", file=sys.stderr)
        return 2
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    if "--json" in argv or not out:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
    if out:
        print("\n".join(gate_lines(plan)))
        for c in plan["conflicts"]:
            print(f"  ❌ {c}")
        print(f"  ⚠ {STALE_LINE}")
    return 3 if plan["conflicts"] else 0


def _load(argv):
    p = _opt(argv, "--plan")
    if not p:
        raise SystemExit(2)
    return Path(p), json.loads(Path(p).read_text(encoding="utf-8"))


def cli_check(argv) -> int:
    _, plan = _load(argv)
    r = stale(plan)
    for x in r:
        print(f"❌ {x}")
    print("✅ 計畫仍有效" if not r else "⛔ 計畫已過期：請重新出計畫（plan）再確認")
    return 4 if r else 0


def cli_apply(argv) -> int:
    pp, plan = _load(argv)
    try:
        apply_sets(plan, _opts(argv, "--set"))
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    journal = Path(_opt(argv, "--journal") or pp.parent / "apply-journal.jsonl")
    try:
        done = apply(plan, journal, _opt(argv, "--imported-by", "media_plan"))
    except StaleError as e:
        for x in e.reasons:
            print(f"❌ {x}")
        print("⛔ 拒套用：來源或目的地與核可的計畫不同，請重新出計畫（plan）再確認；本次未動任何檔")
        return 4
    print(json.dumps({"applied": done, "journal": str(journal)}, ensure_ascii=False, indent=2))
    return 0


def cli_revert(argv) -> int:
    j = _opt(argv, "--journal")
    if not j or not Path(j).is_file():
        print(__doc__)
        return 2
    try:
        done = revert(Path(j))
    except StaleError as e:
        for x in e.reasons:
            print(f"❌ {x}")
        print("⛔ 拒撤銷：本次未動任何檔，journal 保留；處理完上列檔案再重跑")
        return 4
    for x in done:
        print(x)
    return 0


def main(argv, entity=None) -> int:
    if not argv:
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "plan":
        return cli_plan(rest, entity)
    if cmd == "check":
        return cli_check(rest)
    if cmd == "apply":
        return cli_apply(rest)
    if cmd == "revert":
        return cli_revert(rest)
    if cmd == "kind":
        for s in rest:
            print(f"{kind(s)}\t{s}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
