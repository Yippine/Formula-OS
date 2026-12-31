#!/usr/bin/env python3
"""video_paths.py — videos 實體路徑解析與機械操作單一入口（videos-contract，261026 i32 自 video-sort 移入）。

規則 SSOT：videos-contract SKILL.md（PathLaw／FrontmatterLaw／StatusLaw／PairCheckLaw）；
四實體通則＝ai-core-contract/references/entity-layout-law.formula.md §8 EntityIOCore。

新版面（v3，261127 頻道制）：videos/{channel}/references/{slug}.md（主檔，原 VIDEO.md）
            videos/{channel}/resources/{slug}/   （製作檔與成品；md 內相對路徑以此為基準）
channel＝ai-brain｜mind-science｜experiment＋使用者層個人頻道（清單＝video_channels.DIRS，對齊 Drive 目錄；帳本 video-slate 每片 channel 欄；展示片／無帳本片＝experiment）。
舊 domain（life／learning／work）不再產生：寫入端只寫頻道路徑；讀取端過渡期仍可解析 videos/{life|learning|work}/…（印警告）。
遷移：migrate_channel_dirs.py（預設 dry-run）。
封存：      videos/archived/{yyMMdd}/{channel}/{references,resources}/
舊版面（legacy）：videos/{slug}/VIDEO.md＋同目錄製作檔（遷移前相容，兩者皆可解析）。

video-* skills 一律經本模組取路徑，不得自行拼 `.ai-core/videos/...`。
舊位 `video-sort/scripts/video_paths.py` 為相容 shim（轉載本檔），新程式請直接指向本檔。

CLI（皆可加 --json；--root <videos 根> 覆寫實體根，供沙盒測試）:
  video_paths.py list [--archived|--all]             列出影片（兩版面；預設只列 active）
  video_paths.py resolve <slug|work-dir|md>          解析單支：md／work／domain／layout
  video_paths.py new <slug> --channel <c>            新片應落的路徑（不建檔；--domain 為舊別名）
  video_paths.py domains                             頻道清單（內建＋使用者層，不讀 notes.json）
  video_paths.py probe <file>                        ffprobe：duration／寬高／fps／codec／has_audio／建議 track
  video_paths.py plan <src...> [-n D] [--type T] [--keep-source] [--rename a=b] [--out P.json]
                                                     只列登記計畫、零檔案變動（i02 P2；引擎＝ai-core-contract media_plan.py）
  video_paths.py apply|check --plan P.json [--set i.field=v]…｜revert --journal J   照核可計畫做／驗過期／還原
  video_paths.py scan [--archived|--all] [--type T] [--channel C] [--status S] [--share W]
                      [--query Q] [--write-index]    逐支讀主檔＋欄位驗證＋PairCheck′
Exit: 0 ok；1 找不到（resolve）或 PairCheck FAIL（scan：resources 有目錄而無同 stem md）；2 用法錯誤；3 scan 查無。
"""
import json
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import video_channels as VC  # noqa: E402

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


LEGACY_MD = "VIDEO.md"
SLUG_RE = re.compile(r"^\d{6}-")  # {yyMMdd}-{track}-{name}
HERE = Path(__file__).resolve().parent
TYPES_YAML = HERE.parents[1] / "video-create" / "references" / "types.yaml"  # entity_types／share_scopes SSOT

# 後備值（types.yaml 讀不到時；值須與 types.yaml 一致，改分類只改 types.yaml）
_FALLBACK_TYPES = ("recording", "footage", "story", "music", "lecture", "talk", "documentary")
_FALLBACK_SHARE = ("work", "personal")
STATUSES = ("idea", "script", "animated", "recorded", "rough-cut", "dubbed", "packaged", "published", "archived")
PROVENANCE = ("self_made", "external_fetched", "external_provided")
RESOURCE_STATUS = ("local", "refetch", "backup-only")
TRACKS = ("micro", "short", "long")
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".gif"}

CHANNELS = VC.DIRS   # 有影片目錄的頻道（內建＋使用者層 creator-profile；對齊 Drive 目錄）
LEGACY_DOMAINS = ("life", "learning", "work")                       # 已廢 domain：只讀相容、不再產生
DEFAULT_CHANNEL = "experiment"                                      # 展示片／帳本無條目
SLATE_LEDGER = Path.home() / ".ai-core" / "personas" / "ray" / "ledgers" / "video-slate.yaml"

_ROOT_OVERRIDE = None
_WARNED = set()


def _warn_legacy(name: str) -> None:
    """舊 domain 目錄被讀到：每個名字每行程只警告一次（stderr，不擋）。"""
    if name in LEGACY_DOMAINS and name not in _WARNED:
        _WARNED.add(name)
        print(f"WARN: videos/{name}/ 是舊 domain 路徑（過渡期相容讀取）；請跑 migrate_channel_dirs.py 遷到頻道目錄", file=sys.stderr)


def slate_channels(ledger: Path = None) -> dict:
    """帳本 section=slate 每片 {video: channel}；讀不到＝空 dict（呼叫端退回 DEFAULT_CHANNEL）。"""
    try:
        import yaml_fast
        d = yaml_fast.load_file(ledger or SLATE_LEDGER)
        return {x["video"]: x["channel"] for x in (d.get("items") or [])
                if x.get("section") == "slate" and x.get("video") and x.get("channel") in CHANNELS}
    except Exception:
        return {}


def channel_of(slug: str, table: dict = None) -> str:
    """slug → 頻道：帳本有條目用帳本；展示片（-demo-）與無條目＝experiment。"""
    t = slate_channels() if table is None else table
    if slug in t:
        return t[slug]
    return DEFAULT_CHANNEL


def final_stem(slug: str, root=None) -> str:
    """成片檔名 stem（SerialLaw，261120 i111；VersionNameLaw i129）：{yyMMdd}-{序號3碼}-{其餘}[-v{version}]，無號退回 slug。
    序號與 Drive 名共用同一來源 video_title.serial_of ≻ seq_of（主檔 serial ≻ 帳本 serial ≻ release_seq；261129 007 片本機誤成 001 的根因＝本函式只讀帳本 slate.serial 自算）；
    版號＝帳本 slate.version。讀不到／無號一律退回 slug，不擋渲染。"""
    try:
        import video_title as VT
        n = VT.serial_of(slug, root) or VT.seq_of(slug, root)
        if not n:
            return slug
        m = re.match(r"^(\d{6})-(?!\d{3}-)(.+)$", slug)
        stem = "%s-%03d-%s" % (m.group(1), int(n), m.group(2)) if m else slug
        # VersionNameLaw（261120 i129）：帳本有 version → 成片檔名帶 -v{版}（Drive 檔名照抄，版本不再靠人改名）
        ver = VT.ledger_entry(slug, root).get("version")
        return "%s-v%d" % (stem, int(ver)) if ver else stem
    except Exception:
        pass
    return slug


def ai_core() -> Path:
    # 注意：AI_CORE_DIR 在本機指 KC repo（Windows 側），不是 .ai-core 根 → 一律 ~/.ai-core（同 25 支既有腳本）
    return Path.home() / ".ai-core"


def videos_root() -> Path:
    return _ROOT_OVERRIDE or ai_core() / "videos"


def is_reserved(name: str) -> bool:
    """系統目錄（_ 前綴、archived）不是 domain。"""
    return name.startswith("_") or name.startswith(".") or name == "archived"


def _yaml_list(key: str, fallback: tuple) -> tuple:
    try:
        for line in TYPES_YAML.read_text(encoding="utf-8").splitlines():
            m = re.match(rf"^{key}\s*:\s*\[([^\]]*)\]", line)
            if m:
                vals = tuple(v.strip().strip("'\"") for v in m.group(1).split(",") if v.strip())
                if vals:
                    return vals
    except OSError:
        pass
    return fallback


def entity_types() -> tuple:
    return _yaml_list("entity_types", _FALLBACK_TYPES)


def share_scopes() -> tuple:
    return _yaml_list("share_scopes", _FALLBACK_SHARE)


def track_of(seconds: float) -> str:
    """types.yaml axes.track：micro ≤40s｜short 40–60s｜long >60s。"""
    return "micro" if seconds <= 40 else "short" if seconds <= 60 else "long"


def domains():
    """videos 的頻道清單（回 (names, mode) 維持舊介面）：四值固定白名單，不再讀 notes.json（notes 的 domain 與影片頻道無關）。"""
    return list(CHANNELS), "whitelist"


def channels() -> tuple:
    return CHANNELS


@dataclass
class Video:
    slug: str
    domain: str
    md: str        # 主檔
    work: str      # 製作檔目錄
    layout: str    # v2 | legacy | archived

    @property
    def channel(self) -> str:
        """domain 欄即頻道目錄名（舊 domain 目錄下的片＝舊名，待遷移）。"""
        return self.domain


def _fm_domain(md: Path) -> str:
    try:
        with md.open(encoding="utf-8") as fh:
            if fh.readline().strip() != "---":
                return ""
            for line in fh:
                if line.strip() == "---":
                    break
                m = re.match(r"^(?:channel|domain)\s*:\s*([\w-]+)", line)
                if m:
                    return m.group(1)
    except OSError:
        pass
    return ""


def _dir_order(name: str):
    """頻道目錄先、其他次之、舊 domain 最後（同 slug 兩處皆有時 resolve 優先回新路徑）。"""
    return (2 if name in LEGACY_DOMAINS else 0 if name in CHANNELS else 1, name)


def _iter_active(root: Path):
    for d in sorted(root.iterdir(), key=lambda x: _dir_order(x.name)):
        if not d.is_dir() or is_reserved(d.name):
            continue
        legacy = d / LEGACY_MD
        if legacy.is_file():
            yield Video(d.name, _fm_domain(legacy), str(legacy), str(d), "legacy")
            continue
        refs = d / "references"
        if refs.is_dir():
            _warn_legacy(d.name)
            for md in sorted(refs.glob("*.md")):
                yield Video(md.stem, d.name, str(md), str(d / "resources" / md.stem), "v2")


def _iter_archived(root: Path):
    arc = root / "archived"
    if not arc.is_dir():
        return
    for md in sorted(arc.glob("*/*/references/*.md")):
        dom = md.parent.parent
        yield Video(md.stem, dom.name, str(md), str(dom / "resources" / md.stem), "archived")


def iter_videos(root: Path = None, pool: str = "active"):
    """pool＝active（預設，既有呼叫端行為不變）｜archived｜all。"""
    root = root or videos_root()
    if not root.is_dir():
        return
    if pool in ("active", "all"):
        yield from _iter_active(root)
    if pool in ("archived", "all"):
        yield from _iter_archived(root)


def resolve(key: str, root: Path = None):
    """key = slug，或 work 目錄路徑（legacy vd 或 v2 resources/{slug}），或主檔路徑。先找 active，再找 archived。"""
    p = Path(key).expanduser()
    if p.exists():
        p = p.resolve()
        if p.is_file():
            p = p.parent if p.name == LEGACY_MD else p
            if p.name == "references" or p.parent.name == "references":
                return resolve(Path(key).stem, root)
        if (p / LEGACY_MD).is_file():
            return Video(p.name, _fm_domain(p / LEGACY_MD), str(p / LEGACY_MD), str(p), "legacy")
        if p.parent.name == "resources":
            md = p.parent.parent / "references" / (p.name + ".md")
            if md.is_file():
                layout = "archived" if "archived" in p.parts else "v2"
                _warn_legacy(p.parent.parent.name)
                return Video(p.name, p.parent.parent.name, str(md), str(p), layout)
        key = p.name
    for v in iter_videos(root, "all"):
        if v.slug == key:
            return v
    return None


def new_paths(slug: str, channel: str, root: Path = None) -> Video:
    """新片落點（寫入端只寫頻道路徑）；舊 domain 名一律拒收。"""
    root = root or videos_root()
    domain = channel
    if domain in LEGACY_DOMAINS:
        raise ValueError(f"{domain!r} 是舊 domain，已廢；改用頻道 {list(CHANNELS)}（帳本 channel 欄；展示片／無帳本＝{DEFAULT_CHANNEL}）")
    if domain not in CHANNELS:
        raise ValueError(f"channel {domain!r} 不在頻道清單 {list(CHANNELS)}")
    return Video(slug, domain, str(root / domain / "references" / f"{slug}.md"),
                 str(root / domain / "resources" / slug), "v2")


def md_of(work_dir) -> Path:
    """製作目錄 → 主檔（給收到 vd 的腳本用）。"""
    v = resolve(str(work_dir))
    if not v:
        raise FileNotFoundError(work_dir)
    return Path(v.md)


# ---------- frontmatter（stdlib；有 PyYAML 則用） ----------

def _scalar(v: str):
    v = re.sub(r"\s+#.*$", "", v.strip())  # 去行尾註解（status: script   # idea|…）
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        return [_scalar(x) for x in re.split(r",\s*", inner)] if inner else []
    return None if v in ("null", "~", "") else v


def read_frontmatter(md: Path) -> dict:
    try:
        text = md.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    block = text[3:end]
    try:
        import yaml  # type: ignore
        data = yaml.safe_load(block)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    data, key = {}, None
    for line in block.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m:
            key = m.group(1)
            data[key] = _scalar(m.group(2))
        elif key and line.lstrip().startswith("- "):
            if not isinstance(data.get(key), list):
                data[key] = []
            data[key].append(_scalar(line.lstrip()[2:]))
    return data


# ---------- probe ----------

def probe(path: Path) -> dict:
    out = {"file": str(path), "exists": path.exists(), "ext": path.suffix.lower(),
           "size_mb": round(path.stat().st_size / 1048576, 2) if path.exists() else None}
    if not path.exists():
        return out
    if not shutil.which("ffprobe"):
        out["warn"] = "ffprobe 不在 PATH，只回檔案大小"
        return out
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
                           capture_output=True, text=True, timeout=60)
        j = json.loads(r.stdout or "{}")
    except (subprocess.SubprocessError, json.JSONDecodeError) as e:
        out["warn"] = f"ffprobe 失敗：{e}"
        return out
    streams = j.get("streams") or []
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    fmt = j.get("format", {})
    dur = fmt.get("duration") or v.get("duration")
    if dur:
        s = float(dur)
        out["duration_sec"] = round(s, 2)
        out["duration"] = f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{int(s % 60):02d}"
        out["track"] = track_of(s)
    out.update({"format": fmt.get("format_name"), "codec": v.get("codec_name"),
                "width": v.get("width"), "height": v.get("height"),
                "has_audio": any(s.get("codec_type") == "audio" for s in streams),
                "creation_time": (fmt.get("tags") or {}).get("creation_time")})
    rate = v.get("avg_frame_rate") or ""
    if "/" in rate and rate.split("/")[1] not in ("0", ""):
        a, b = rate.split("/")
        out["fps"] = round(float(a) / float(b), 3)
    if out.get("width") and out.get("height"):
        w, h = out["width"], out["height"]
        out["ratio"] = "9:16" if h > w * 1.3 else "16:9" if w > h * 1.3 else "1:1"
    if not v:
        out["warn"] = "無影像串流（純音訊？→ audio 實體）"
    return out


# ---------- scan（PairCheck′＋欄位驗證） ----------

def _validate(fm: dict) -> list:
    w = []
    prov = fm.get("content_provenance")
    if prov not in PROVENANCE:
        w.append("content_provenance 缺或不合法")
    t = fm.get("type")
    if t not in entity_types():
        w.append(f"type={t!r} 不在 entity_types")
    st = fm.get("status")
    if st is not None and st not in STATUSES:
        w.append(f"status={st!r} 不在 StatusLaw")
    if prov == "self_made" and st is None:
        w.append("self_made 缺 status")
    sh = fm.get("share_scope")
    if sh is not None and sh not in share_scopes():
        w.append(f"share_scope={sh!r} 不合法")
    if prov == "self_made" and sh is None:
        w.append("self_made 缺 share_scope（視同 personal）")
    tr = fm.get("track")
    if tr is not None and tr not in TRACKS:
        w.append(f"track={tr!r} 不在 {TRACKS}")
    rs = fm.get("resource_status") or "local"
    if rs not in RESOURCE_STATUS:
        w.append(f"resource_status={rs!r} 不合法")
    if prov == "external_fetched" and not fm.get("source_url"):
        w.append("external_fetched 缺 source_url（ExternalContentLaw）")
    return w


def _pair(v: Video, fm: dict) -> str:
    work = Path(v.work)
    if work.is_dir() and any(work.iterdir()):
        return "OK"
    if (fm.get("resource_status") in ("refetch", "backup-only")) or fm.get("source_url") or fm.get("backup"):
        return "INFO(可回復缺檔)"
    if fm.get("status") == "idea":
        return "INFO(idea 尚無製作目錄)"
    return "WARN(製作目錄缺或空)"


def orphans(root: Path = None) -> list:
    """resources/{s}（目錄或單檔）有、references/{s}.md 缺 ⇒ FAIL。"""
    root = root or videos_root()
    out = []
    if not root.is_dir():
        return out
    res_dirs = [d / "resources" for d in root.iterdir() if d.is_dir() and not is_reserved(d.name)]
    res_dirs += list((root / "archived").glob("*/*/resources")) if (root / "archived").is_dir() else []
    for rd in res_dirs:
        if not rd.is_dir():
            continue
        refs = rd.parent / "references"
        for f in sorted(rd.iterdir()):
            stem = f.name if f.is_dir() else f.stem
            if not f.name.startswith(".") and not (refs / f"{stem}.md").exists():
                out.append(str(f))
    return out


def scan(root: Path = None, pool: str = "active") -> list:
    root = root or videos_root()
    rows = []
    for v in iter_videos(root, pool):
        fm = read_frontmatter(Path(v.md))
        rows.append({**asdict(v), "title": fm.get("title") or v.slug, "type": fm.get("type"),
                     "genre": fm.get("genre"), "track": fm.get("track"), "status": fm.get("status"),
                     "share_scope": fm.get("share_scope") or "personal",
                     "content_provenance": fm.get("content_provenance"),
                     "resource_status": fm.get("resource_status") or "local",
                     "series": fm.get("series"), "tags": fm.get("tags") or [],
                     "publish_urls": fm.get("publish_urls") or [], "backup": bool(fm.get("backup")),
                     "related": len(fm.get("related") or []),
                     "created": str(fm.get("created") or ""), "modified": str(fm.get("modified") or ""),
                     "archived": v.layout == "archived", "pair": _pair(v, fm), "warn": _validate(fm)})
    return rows


def _match(r: dict, f: dict) -> bool:
    for k in ("type", "domain", "status", "share_scope"):  # domain 鍵＝頻道（--channel 同義）
        if f.get(k) and r.get(k) != f[k]:
            return False
    q = (f.get("query") or "").lower()
    if q:
        hay = " ".join([r["title"], r["slug"], " ".join(map(str, r["tags"])), str(r["genre"] or "")]).lower()
        if q not in hay:
            try:
                body = Path(r["md"]).read_text(encoding="utf-8", errors="replace").lower()
            except OSError:
                body = ""
            if q not in body:
                return False
    return True


def write_index(root: Path = None) -> Path:
    root = root or videos_root()
    full = scan(root, "all")
    idx = {"generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
           "total_active": sum(1 for r in full if not r["archived"]),
           "total_archived": sum(1 for r in full if r["archived"]), "entries": full}
    root.mkdir(parents=True, exist_ok=True)
    out = root / "index.json"
    out.write_text(json.dumps(idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


# ---------- CLI ----------

def _emit(obj, as_json):
    if as_json:
        print(json.dumps(obj, ensure_ascii=False, indent=2))
    elif isinstance(obj, list):
        for v in obj:
            print(f"{v['layout']:<8} {v['domain'] or '?':<13} {v['slug']}\n         md={v['md']}\n         work={v['work']}")
    else:
        for k, val in obj.items():
            print(f"{k}={val}")


def _opt(argv, name):
    if name in argv and argv.index(name) + 1 < len(argv):
        return argv[argv.index(name) + 1]
    return None


def _pool(argv):
    return "archived" if "--archived" in argv else "all" if "--all" in argv else "active"


def _chan_flag(argv):
    """--channel 優先，--domain 為舊別名；皆無回 None。"""
    return next((f for f in ("--channel", "--domain") if f in argv), None)


def _cmd_scan(argv, as_json) -> int:
    if "--write-index" in argv:
        print(f"videos index → {write_index()}", file=sys.stderr)
    filt = {"type": _opt(argv, "--type"), "domain": _opt(argv, "--channel") or _opt(argv, "--domain"), "status": _opt(argv, "--status"),
            "share_scope": _opt(argv, "--share"), "query": _opt(argv, "--query")}
    rows = [r for r in scan(pool=_pool(argv)) if _match(r, filt)]
    orph = orphans()
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        for r in rows:
            mark = "" if not r["warn"] else "  ⚠ " + "；".join(r["warn"])
            print(f"[{r['type'] or '?'}] {r['domain']}  {r['slug']}  {r['status'] or '-'}  "
                  f"share={r['share_scope']}  pair={r['pair']}{mark}\n    {r['md']}")
        for f in orph:
            print(f"❌ FAIL 孤兒原檔／製作目錄（無同 stem md）：{f}")
        warn = sum(1 for r in rows if r["pair"].startswith("WARN") or r["warn"])
        print(f"— {len(rows)} 支（pool={_pool(argv)}）；PairCheck FAIL {len(orph)}｜WARN {warn}")
    if orph:
        return 1
    return 0 if rows else 3



# ---------- plan／apply（i02 P2：共用引擎 ai-core-contract/scripts/media_plan.py，§4.5） ----------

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


def _media_plan():
    """跨包定位 core-foundation 的 media_plan.py（三實體 plan／apply 單一碼路）。"""
    for d in _xpkg_dirs("ai-core-contract", Path(__file__).resolve().parents[3]):
        if (d / "scripts" / "media_plan.py").is_file():
            sys.path.insert(0, str(d / "scripts"))
            import media_plan  # noqa: E402
            return media_plan
    print("XPKG_MISSING: ai-core-contract/scripts/media_plan.py（core-foundation 過舊 → /formula-os-deploy）", file=sys.stderr)
    raise SystemExit(3)


def main(argv):
    global _ROOT_OVERRIDE
    if argv and argv[0] in ("plan", "apply", "check", "revert"):   # i02 P2：--root 在此＝.ai-core 根（給 videos 根亦可）
        if "--root" in argv and Path(_opt(argv, "--root") or "").name == "videos":
            argv = [str(Path(a).parent) if i and argv[i - 1] == "--root" else a for i, a in enumerate(argv)]
        return _media_plan().main(argv, entity="videos" if argv[0] == "plan" else None)
    if "--root" in argv:
        r = _opt(argv, "--root")
        if not r:
            print("--root 需要路徑", file=sys.stderr)
            return 2
        _ROOT_OVERRIDE = Path(r).expanduser().resolve()
        i = argv.index("--root")
        argv = argv[:i] + argv[i + 2:]
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    cmd = argv[0]
    if cmd == "list":
        _emit([asdict(v) for v in iter_videos(pool=_pool(argv))], as_json)
        return 0
    if cmd == "domains":
        names, mode = domains()
        _emit({"mode": mode, "domains": names}, as_json)
        return 0
    if cmd == "resolve" and len(argv) >= 2:
        v = resolve(argv[1])
        if not v:
            print(f"not found: {argv[1]}（現有：{', '.join(x.slug for x in iter_videos())}）", file=sys.stderr)
            return 1
        _emit(asdict(v), as_json)
        return 0
    flag = _chan_flag(argv)
    if cmd == "new" and len(argv) >= 2 and flag:
        try:
            v = new_paths(argv[1], argv[argv.index(flag) + 1])
        except (ValueError, IndexError) as e:
            print(e, file=sys.stderr)
            return 2
        _emit(asdict(v), as_json)
        return 0
    if cmd == "probe" and len(argv) >= 2:
        print(json.dumps(probe(Path(argv[1]).expanduser()), ensure_ascii=False, indent=2))
        return 0
    if cmd == "scan":
        return _cmd_scan(argv, as_json)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
