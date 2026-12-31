#!/usr/bin/env python3
r"""video_offload.py — VideoOffloadLaw（261220，使用者 D136.1／D136.2 核可）：YouTube 已公開片的製作目錄原樣上雲、逐檔核對、留小卡、可抓回。

$$\text{Offload}(v)=\text{Public?}\to\text{rclone copy}\to\text{rclone check}(0\text{ 差異})\to\text{可刪清單}\xrightarrow{\text{使用者點頭}}\texttt{--confirm-delete}\to\text{刪本機}\wedge\texttt{OFFLOADED.json}$$
$$\text{Restore}(v)=\texttt{OFFLOADED.json}\to\text{rclone copy 回原位}\to\text{rclone check}\wedge\text{md5 清單相符}\to\text{還原捷徑}\to\text{刪小卡}$$

規則：
  R1 只處理確定已公開片（publish_freeze.check confirmed_public）
     ＋直版 Shorts：以實際上傳結果檔 {系列}/publish/yt*.json 為準（有 videoId 且 privacy=public 或 publishAt 已過；
       已刪（deleted-*.json 列的 videoId）、排程未到者不算；不看影片帳本）
       yt_shorts.py 的 `{manifest}.result.json` 同樣算（processing=failed｜terminated 不算；製作目錄由 manifest 的 video 路徑對應）；製作目錄由 {系列}/{final,v5-native}/cfg/NNN.json 的 src 對應，同目錄多部只傳一次
  R2 整個製作目錄原樣傳（不轉檔不壓縮）；rclone 只准 copy（寫）與 check／lsf／size（讀），move／sync／delete／purge 寫死禁止
  R3 傳後 rclone check --one-way 0 缺 0 不同 0 讀不出 才列「可刪」；刪本機只在 --confirm-delete，且當下重查（公開、md5 清單未變、雲端再核對一次）
  R4 刪後原位留 OFFLOADED.json＋publish/yt.result.json（凍結判定依據；抓回時本機版不被雲端舊版蓋掉）（雲端路徑、檔數、大小、核對時間、md5 清單摘要、捷徑清單）；完整 md5 清單存 ~/.ai-core/videos/offload-manifests/
  R5 雲端位置不寫進腳本：使用者層 drive-folders.json 具名鍵（預設 personal-ai-animation-workfiles）的 rclone_remote＋folder_id＋dest_path，
     目的地＝{root}/{頻道}/{本機目錄名}/；測試可用環境變數 VIDEO_OFFLOAD_DEST 直接指定根（本機路徑）
  R6 --auto＝發片成功後由 video-publish 背景呼叫：全部已公開且尚未核對的片只傳＋核對，不刪（不掛排程）
  R7 BlogFilmLaw：製作目錄不在 videos/ 的部落格影片（tasks/{卡}/references/{片}/publish/yt.result.json）同樣算已公開片：
     privacy=public 或 publishAt 已過；雲端名一律＝結果檔 "slug"（標準格式 {yyMMdd}-{micro|short|long}-{英文代號}，日期＝製作起始日），
     頻道＝"channel"（預設 ai-brain）；缺 slug 或格式不符 → 列為拒絕（理由寫明怎麼補），不准用目錄名（如 e1-film-v2）上雲

CLI（exit：0 ok｜1 有片失敗／核對不符｜2 用法｜3 設定缺｜78 未公開被拒）：
  video_offload.py --offload SLUG [--dry-run] [--json]
  video_offload.py --all-published [--dry-run] [--json]
  video_offload.py --confirm-delete SLUG [SLUG…] [--dry-run]
  video_offload.py --restore SLUG [--dry-run]
  video_offload.py --status [--json]
  video_offload.py --auto                       背景用：--all-published 只傳不刪，鎖檔防重入
  R8 NoExceptionLaw：可刪判準只有「已公開＋雲端核對 0 差異＋使用者點頭」，不分長片／Shorts、不分頻道與系列；
     「長片不可動」只管 YouTube 端下架／修改，不是本機刪檔規則。未公開＝不上雲。清單每列必附片名，不能只列代號
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
VC = HERE.parents[1] / "videos-contract" / "scripts"
if str(VC) not in sys.path:
    sys.path.insert(0, str(VC))
import publish_freeze as PF  # noqa: E402
import video_paths as VP  # noqa: E402

CARD = "OFFLOADED.json"
KEEP = frozenset({"publish/yt.result.json", "publish/yt.uploading.json"})   # 保留公開證據與中斷上傳紀錄
DEFAULT_KEY = "personal-ai-animation-workfiles"
WRITE_SUBCMDS = frozenset({"copy"})
READ_SUBCMDS = frozenset({"check", "lsf", "size"})
FORBIDDEN_SUBCMDS = frozenset({"move", "moveto", "sync", "bisync", "delete", "deletefile", "purge",
                               "cleanup", "rmdir", "rmdirs", "dedupe", "copyto"})
REFUSED_EXIT, CFG_EXIT = 78, 3
RCLONE_FLAGS = ["--skip-links"]


class ForbiddenCommand(RuntimeError):
    pass


class ConfigMissing(RuntimeError):
    pass


# ── 路徑 ────────────────────────────────────────────────────────────────────────────
def aicore() -> Path:
    return Path(os.environ.get("AICORE_HOME") or Path.home() / ".ai-core")


def videos_root() -> Path:
    return aicore() / "videos"


def ledger_path() -> Path:
    return videos_root() / "offload.ledger.json"


def manifest_dir() -> Path:
    return videos_root() / "offload-manifests"


def now_iso() -> str:
    return dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


def _registry_path() -> Path:
    """同 drive-upload registry_path()：新址 personas/fos/ledgers ≻ 舊址 config（TransitionReadLaw）。"""
    b = Path(os.environ.get("AI_CORE_USER_DIR") or aicore()).expanduser()
    new, old = b / "personas" / "fos" / "ledgers" / "drive-folders.json", b / "config" / "drive-folders.json"
    return old if old.exists() and not new.exists() else new


def dest_root(key: str = DEFAULT_KEY) -> str:
    env = os.environ.get("VIDEO_OFFLOAD_DEST")
    if env:
        return env.rstrip("/")
    p = _registry_path()
    try:
        reg = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ConfigMissing(f"讀不到雲端目錄登記表 {p}：{e}")
    folders = reg.get("folders") or {}
    e = folders.get(key) or next((v for v in folders.values() if key in (v.get("aliases") or [])), None)
    if not e:
        raise ConfigMissing(f"登記表 {p} 查無鍵 {key}（需 rclone_remote＋folder_id＋dest_path）")
    miss = [k for k in ("rclone_remote", "folder_id") if not e.get(k)]
    if miss:
        raise ConfigMissing(f"登記鍵 {key} 缺欄 {miss}")
    sub = str(e.get("dest_path") or "").strip("/")
    return f"{e['rclone_remote']},root_folder_id={e['folder_id']}:{sub}"


def remote_dir(root: str, channel: str, slug: str) -> str:
    return f"{root.rstrip('/')}/{channel}/{slug}"


# ── rclone 唯一出口 ─────────────────────────────────────────────────────────────────
def rclone(sub: str, args: list, timeout=None):
    s = sub.strip().lower()
    if s in FORBIDDEN_SUBCMDS or s not in (WRITE_SUBCMDS | READ_SUBCMDS):
        raise ForbiddenCommand(f"rclone {sub} 禁止：只准 {sorted(WRITE_SUBCMDS | READ_SUBCMDS)}")
    exe = os.environ.get("VIDEO_OFFLOAD_RCLONE") or shutil.which("rclone") or "rclone"
    try:
        return subprocess.run([exe, s, *args, *RCLONE_FLAGS], capture_output=True, text=True,
                              errors="replace", timeout=timeout)
    except OSError as e:
        raise ConfigMissing(f"無法執行 rclone（{exe}：{e.strerror or e}）：請安裝 rclone（https://rclone.org/install/），"
                            "或把環境變數 VIDEO_OFFLOAD_RCLONE 設成 rclone 執行檔路徑")


def parse_combined(text: str) -> dict:
    c = {"=": 0, "*": 0, "+": 0, "-": 0, "!": 0}
    for line in text.splitlines():
        if len(line) > 2 and line[1] == " " and line[0] in c:
            c[line[0]] += 1
    return c


def check(src: str, dst: str) -> dict:
    """src 每一檔都在 dst 且 md5／大小相同（--one-way）。出錯＝失敗，不當通過。"""
    with tempfile.TemporaryDirectory(prefix="video-offload-") as td:
        lf = Path(td) / "combined.txt"
        r = rclone("check", [src, dst, "--one-way", "--combined", str(lf), "--exclude", CARD])
        c = parse_combined(lf.read_text(encoding="utf-8", errors="replace") if lf.exists() else "")
    bad = c["*"] + c["+"] + c["!"]
    return {"ok": r.returncode == 0 and bad == 0 and c["="] > 0, "exit": r.returncode, "same": c["="],
            "differ": c["*"], "missing": c["+"], "unreadable": c["!"],
            "err": (r.stderr or "").strip().splitlines()[-1:] if r.returncode else []}


# ── 本機掃描 ─────────────────────────────────────────────────────────────────────────
def md5_of(p: Path) -> str:
    h = hashlib.md5()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scan(work: Path, hashes: bool = True) -> dict:
    """→ {files:[(rel,size,md5)], links:{rel:target}, dirs:[rel 空目錄], bytes}；不跟隨捷徑、略過小卡。"""
    files, links, empty = [], {}, []
    for dp, dns, fns in os.walk(work, followlinks=False):
        d = Path(dp)
        for n in list(dns):
            if (d / n).is_symlink():
                links[str((d / n).relative_to(work))] = os.readlink(d / n)
                dns.remove(n)
        if d != work and not dns and not fns:
            empty.append(str(d.relative_to(work)))
        for n in fns:
            p = d / n
            rel = str(p.relative_to(work))
            if rel == CARD:
                continue
            if p.is_symlink():
                links[rel] = os.readlink(p)
                continue
            files.append((rel, p.stat().st_size, md5_of(p) if hashes else ""))
    files.sort()
    return {"files": files, "links": dict(sorted(links.items())), "dirs": sorted(empty),
            "bytes": sum(f[1] for f in files)}


def manifest_text(s: dict) -> str:
    return "".join(f"{m}  {rel}\n" for rel, _sz, m in s["files"])


def manifest_digest(s: dict) -> str:
    return hashlib.sha256(manifest_text(s).encode("utf-8")).hexdigest()


def human(n: float) -> str:
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.0f}{u}" if u == "B" else f"{n:.1f}{u}"
        n /= 1024
    return str(n)


# ── 帳本 ────────────────────────────────────────────────────────────────────────────
def load_ledger() -> dict:
    try:
        return json.loads(ledger_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"_doc": "VideoOffloadLaw 帳本（video-archive/scripts/video_offload.py 唯一寫手）；state＝uploaded｜verified｜deleted｜restored｜failed",
                "videos": {}}


def save_ledger(doc: dict) -> None:
    p = ledger_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)


def put(slug: str, /, **kw) -> dict:
    doc = load_ledger()
    e = doc.setdefault("videos", {}).setdefault(slug, {})
    e.update(kw, updated=now_iso())
    save_ledger(doc)
    return e


def _shorts_video(slug: str):
    """製作目錄存在但無主檔（references/{slug}.md）的 Shorts：依頻道目錄直接建 Video，雲端路徑仍＝{頻道}/{slug}。"""
    for d in sorted(videos_root().glob(f"*/resources/{slug}")):
        if d.is_dir() and not d.is_symlink():
            return VP.Video(slug, d.parent.parent.name, "", str(d), "v2")
    return None


# ── 部落格影片：製作目錄在任務卡底下（BlogFilmLaw R7）────────────────────────────────
BLOG_SLUG_RE = re.compile(r"^\d{6}-(?:micro|short|long)-[a-z0-9]+(?:-[a-z0-9]+)*$")
BLOG_DEFAULT_CHANNEL = "ai-brain"


def _blog_results(root=None):
    base = Path(root) if root else aicore()
    for pat in ("tasks/*/references/*/publish/yt.result.json", "tasks/archived/*/*/references/*/publish/yt.result.json"):
        yield from sorted(base.glob(pat))


def blog_films(now=None, root=None) -> tuple:
    """→ ({slug: Video}, [問題列])：已公開的部落格影片；結果檔缺標準 slug 者進問題列（不上雲）。"""
    now = now or _parse_ts(os.environ.get("PUBLISH_FREEZE_NOW")) or dt.datetime.now().astimezone()
    films, issues = {}, []
    for f in _blog_results(root):
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(rec, dict) or not rec.get("videoId"):
            continue
        at = _parse_ts(rec.get("publishAt"))
        if not (rec.get("privacy") == "public" or (at and at <= now)):
            continue
        work = f.parent.parent
        slug, ch = rec.get("slug") or "", rec.get("channel") or BLOG_DEFAULT_CHANNEL
        if not BLOG_SLUG_RE.match(slug) or ch not in VP.CHANNELS:
            issues.append({"slug": work.name, "ok": False, "refused": True, "local": str(work),
                           "why": f"部落格影片缺標準雲端名：在 {f} 加 \"slug\": \"{{yyMMdd}}-long-{{英文代號}}\"（日期＝製作起始日）"
                                  + ("" if ch in VP.CHANNELS else f"，channel {ch!r} 不在 {list(VP.CHANNELS)}")})
            continue
        films[slug] = VP.Video(slug, ch, "", str(work), "v2")
    return films, issues


def _resolve(slug: str):
    return (VP.resolve(slug, videos_root()) or (_shorts_video(slug) if slug in shorts_public() else None)
            or blog_films()[0].get(slug))


# ── 判定 ────────────────────────────────────────────────────────────────────────────
def target(slug: str):
    """→ (Video|None, 拒絕理由|None)。"""
    v = _resolve(slug)
    if not v:
        return None, "查無此片"
    if v.layout == "legacy":
        return v, "舊版面（主檔在製作目錄內），先 migrate_channel_dirs.py 遷移"
    r = PF.check(v.slug, root=aicore(), video_dir=v.work)
    if not r["confirmed_public"] and v.slug not in shorts_public() and v.slug not in blog_films()[0]:
        return v, f"未公開或尚未確認公開（{r['why']}）"
    return v, None


def channel_of(v) -> str:
    """雲端類別＝頻道；舊 domain 目錄（life／work／learning）的片改用帳本頻道（VP.channel_of）。"""
    return v.channel if v.channel in VP.CHANNELS else VP.channel_of(v.slug)


def card_of(work) -> Path:
    return Path(work) / CARD


# ── 直版 Shorts：以上傳結果檔為準（不經影片帳本／publish_freeze）──────────────────────
_NUM = re.compile(r"^yt\d*\.(\d{3})\.json$")
CFG_DIRS = ("v5-native/cfg", "final/cfg")


def _parse_ts(x):
    try:
        t = dt.datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.astimezone()


def _slug_of_src(src: str):
    parts = Path(str(src)).parts
    return parts[parts.index("resources") + 1] if "resources" in parts and parts.index("resources") + 1 < len(parts) else None


def _shorts_manifest_results(root: Path):
    """yt_shorts.py 的上傳結果（manifest 的 `result` ≻ `{manifest}.result.json`）→ (manifest, 結果檔, manifest 內容)。"""
    pats = ("*/references/*/*.json", "*/references/*/*/*.json", "*/resources/*/*.json", "*/resources/*/publish/*.json")
    for mf in sorted({p for pat in pats for p in root.glob(pat)}):
        if mf.name.endswith(".result.json"):
            continue
        try:
            m = json.loads(mf.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not (isinstance(m, dict) and all(isinstance(m.get(k), str) and m[k] for k in ("channel", "video", "cover"))):
            continue
        r = m.get("result")
        res = mf.parent / Path(str(r)).expanduser() if r else mf.with_name(mf.stem + ".result.json")
        if res.is_file():
            yield mf, res, m


def keep_files(work: Path) -> set:
    """清本機時留原位、抓回時不讓雲端舊版蓋掉的檔：KEEP＋製作目錄內的 Shorts manifest 與結果檔（公開判定依據）。"""
    keep, root = set(KEEP), Path(work)
    for mf, res, _m in _shorts_manifest_results(videos_root()):
        for p in (mf, res):
            p = Path(os.path.normpath(p))
            if p.is_relative_to(root):
                keep.add(p.relative_to(root).as_posix())
    return keep


def shorts_public(now=None, root=None) -> dict:
    """→ {製作目錄 slug: [videoId…]}：實際上傳結果檔判定已公開者。

    掃 {root}/*/references/{系列}/publish/yt*.json（檔名 ytN.NNN.json）；videoId 在同目錄 deleted-*.json 者略過；
    privacy=public 或 publishAt≤now 才算（排程未到不算）；slug 取同系列 cfg/NNN.json 的 src（resources/ 後一層）。"""
    now = now or _parse_ts(os.environ.get("PUBLISH_FREEZE_NOW")) or dt.datetime.now().astimezone()
    root = Path(root) if root else videos_root()
    out: dict = {}
    for pub in sorted(root.glob("*/references/*/publish")):
        series = pub.parent
        gone = set()
        for df in pub.glob("deleted-*.json"):
            try:
                gone |= {x.get("videoId") for x in json.loads(df.read_text(encoding="utf-8")) if isinstance(x, dict)}
            except (OSError, ValueError):
                pass
        for f in sorted(pub.glob("yt*.json")):
            m = _NUM.match(f.name)
            if not m:
                continue
            try:
                rec = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            vid = rec.get("videoId") if isinstance(rec, dict) else None
            if not vid or vid in gone:
                continue
            at = _parse_ts(rec.get("publishAt"))
            if not (rec.get("privacy") == "public" or (at and at <= now)):
                continue
            slug = None
            for d in CFG_DIRS:
                cf = series / d / f"{m.group(1)}.json"
                if cf.is_file():
                    try:
                        slug = _slug_of_src(json.loads(cf.read_text(encoding="utf-8")).get("src", ""))
                    except (OSError, ValueError):
                        slug = None
                    if slug:
                        break
            if slug:
                out.setdefault(slug, []).append(vid)
    for mf, res, man in _shorts_manifest_results(root):
        try:
            rec = json.loads(res.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        vid = rec.get("videoId") if isinstance(rec, dict) else None
        if not vid or rec.get("processing") in ("failed", "terminated"):   # YouTube 處理失敗＝沒有可看的片
            continue
        gone = set()
        for df in [*res.parent.glob("deleted-*.json"), *mf.parent.glob("deleted-*.json")]:
            try:
                gone |= {x.get("videoId") for x in json.loads(df.read_text(encoding="utf-8")) if isinstance(x, dict)}
            except (OSError, ValueError):
                pass
        at = _parse_ts(rec.get("publishAt"))
        if vid in gone or not (rec.get("privacy") == "public" or (at and at <= now)):
            continue
        slug = _slug_of_src(os.path.normpath(mf.parent / Path(man["video"]).expanduser()))
        if slug and vid not in out.get(slug, []):
            out.setdefault(slug, []).append(vid)
    return out


def published_candidates() -> list:
    out, sp = [], shorts_public()
    for v in VP.iter_videos(videos_root(), "all"):
        if v.layout == "legacy" or not Path(v.work).is_dir():
            continue
        if v.slug in sp or PF.check(v.slug, root=aicore(), video_dir=v.work)["confirmed_public"]:
            out.append(v)
    have = {v.slug for v in out} | {v.slug for v in VP.iter_videos(videos_root(), "all")}
    out += [v for v in (_shorts_video(x) for x in sp if x not in have) if v]   # 有製作目錄無主檔的 Shorts
    have |= {v.slug for v in out}
    out += [v for k, v in blog_films()[0].items() if k not in have and Path(v.work).is_dir()]   # 部落格影片（R7）
    return out


# ── 動作 ────────────────────────────────────────────────────────────────────────────
def offload(slug: str, dry: bool = False, key: str = DEFAULT_KEY) -> dict:
    """上傳＋核對（只複製不刪）。→ 結果 dict（ok／deletable／state…）。"""
    v, why = target(slug)
    if why:
        return {"slug": slug, "ok": False, "refused": True, "why": why}
    work = Path(v.work)
    if card_of(work).exists():
        return {"slug": v.slug, "ok": True, "state": "deleted", "why": "已上雲並清本機（有 OFFLOADED.json）"}
    s = scan(work, hashes=not dry)
    dst = remote_dir(dest_root(key), channel_of(v), v.slug)
    base = {"slug": v.slug, "channel": channel_of(v), "local": str(work), "remote": dst,
            "files": len(s["files"]), "bytes": s["bytes"], "size": human(s["bytes"])}
    if dry:
        return dict(base, ok=True, dry_run=True, state=(load_ledger()["videos"].get(v.slug) or {}).get("state", "pending"))
    r = rclone("copy", [str(work), dst, "--create-empty-src-dirs", "--exclude", CARD,
                        "--retries", "5", "--low-level-retries", "20", "--drive-chunk-size", "64M"])
    if r.returncode != 0:
        put(v.slug, **base, state="failed", note=f"copy exit {r.returncode}")
        return dict(base, ok=False, state="failed", why=(r.stderr or "").strip()[-300:])
    put(v.slug, **base, state="uploaded", uploaded_at=now_iso())
    c = check(str(work), dst)
    digest = manifest_digest(s)
    md = manifest_dir() / f"{v.slug}.md5"
    md.parent.mkdir(parents=True, exist_ok=True)
    md.write_text(manifest_text(s), encoding="utf-8")
    st = "verified" if c["ok"] else "failed"
    put(v.slug, state=st, verified_at=now_iso() if c["ok"] else None, check=c, md5_digest=digest,
        manifest=str(md), links=s["links"], empty_dirs=s["dirs"])
    return dict(base, ok=c["ok"], state=st, deletable=c["ok"], check=c)


def confirm_delete(slug: str, dry: bool = False, key: str = DEFAULT_KEY) -> dict:
    """使用者點頭後才跑：重查公開＋本機未變＋雲端再核對一次，全過才刪本機、留小卡。"""
    v, why = target(slug)
    if why:
        return {"slug": slug, "ok": False, "refused": True, "why": why}
    work = Path(v.work)
    if card_of(work).exists():
        return {"slug": v.slug, "ok": True, "state": "deleted", "why": "已清過"}
    e = load_ledger()["videos"].get(v.slug) or {}
    if e.get("state") != "verified":
        return {"slug": v.slug, "ok": False, "why": f"帳本狀態 {e.get('state') or '無'}≠verified，先 --offload"}
    s = scan(work)
    if manifest_digest(s) != e.get("md5_digest"):
        return {"slug": v.slug, "ok": False, "why": "核對後本機檔有變動，重跑 --offload"}
    dst = e.get("remote") or remote_dir(dest_root(key), channel_of(v), v.slug)
    c = check(str(work), dst)
    if not c["ok"]:
        put(v.slug, state="failed", check=c)
        return {"slug": v.slug, "ok": False, "why": "刪前再核對不符", "check": c}
    card = {"law": "VideoOffloadLaw", "slug": v.slug, "channel": channel_of(v), "remote": dst,
            "files": len(s["files"]), "bytes": s["bytes"], "size": human(s["bytes"]),
            "verified_at": now_iso(), "check": {k: c[k] for k in ("same", "differ", "missing", "unreadable")},
            "md5_digest": manifest_digest(s), "manifest": e.get("manifest"),
            "md5_head": [f"{m}  {rel}" for rel, _sz, m in s["files"][:20]],
            "links": s["links"], "empty_dirs": s["dirs"],
            "restore": f"video_offload.py --restore {v.slug}"}
    if dry:
        return {"slug": v.slug, "ok": True, "dry_run": True, "would_delete": len([f for f in s["files"] if f[0] not in keep_files(work)]) + len(s["links"]),
                "size": human(s["bytes"])}
    purge_local(work, s)
    card_of(work).write_text(json.dumps(card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    put(v.slug, state="deleted", deleted_at=now_iso(), card=str(card_of(work)))
    return {"slug": v.slug, "ok": True, "state": "deleted", "card": str(card_of(work)), "freed": human(s["bytes"])}


def purge_local(work: Path, s: dict) -> None:
    """只刪 scan 清單內（已核對）的檔與捷徑；KEEP 留原位；再由下而上收空目錄。絕不跟隨捷徑、不出製作目錄。"""
    root, keep = work.resolve(), keep_files(work)
    for rel in [f[0] for f in s["files"]] + list(s["links"]):
        if rel in keep:
            continue
        p = work / rel
        if not (p.parent.resolve() / p.name).is_relative_to(root):
            raise RuntimeError(f"拒刪製作目錄外的路徑：{p}")
        p.unlink()
    for dp, _dns, _fns in sorted(os.walk(work), key=lambda x: -len(x[0])):
        d = Path(dp)
        if d != work and not d.is_symlink() and not any(d.iterdir()):
            d.rmdir()


def restore(slug: str, dry: bool = False) -> dict:
    v = VP.resolve(slug, videos_root()) or _shorts_video(slug) or blog_films()[0].get(slug)
    if not v:
        return {"slug": slug, "ok": False, "why": "查無此片"}
    work = Path(v.work)
    cp = card_of(work)
    if not cp.is_file():
        return {"slug": v.slug, "ok": False, "why": "無 OFFLOADED.json（本機不是上雲清空狀態）"}
    card = json.loads(cp.read_text(encoding="utf-8"))
    src = card["remote"]
    if dry:
        return {"slug": v.slug, "ok": True, "dry_run": True, "remote": src, "files": card.get("files"), "size": card.get("size")}
    # rclone copy 會用雲端（上雲當時的舊版）蓋掉本機後來改過的結果檔 → 先記住，核對完寫回
    newer = {rel: ((work / rel).read_bytes(), (work / rel).stat()) for rel in keep_files(work) if (work / rel).is_file()}
    try:
        return _pull(v, work, cp, card, src)
    finally:
        for rel, (data, st) in newer.items():
            if not (work / rel).is_file() or (work / rel).read_bytes() != data:
                (work / rel).write_bytes(data)
                os.utime(work / rel, ns=(st.st_atime_ns, st.st_mtime_ns))


def _pull(v, work: Path, cp: Path, card: dict, src: str) -> dict:
    r = rclone("copy", [src, str(work), "--create-empty-src-dirs", "--exclude", CARD, "--retries", "5"])
    if r.returncode != 0:
        return {"slug": v.slug, "ok": False, "why": f"copy exit {r.returncode}", "err": (r.stderr or "")[-300:]}
    c = check(src, str(work))
    for rel, tgt in (card.get("links") or {}).items():
        p = work / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists() and not p.is_symlink():
            os.symlink(tgt, p)
    for rel in card.get("empty_dirs") or []:
        (work / rel).mkdir(parents=True, exist_ok=True)
    s = scan(work)
    same = manifest_digest(s) == card.get("md5_digest") and len(s["files"]) == card.get("files")
    if not (c["ok"] and same):
        return {"slug": v.slug, "ok": False, "why": "抓回後核對不符（小卡保留，可重跑）", "check": c, "md5_match": same}
    cp.unlink()
    put(v.slug, state="restored", restored_at=now_iso())
    return {"slug": v.slug, "ok": True, "state": "restored", "files": len(s["files"]), "size": human(s["bytes"])}


def all_published(dry: bool = False, key: str = DEFAULT_KEY, skip_done: bool = True) -> list:
    out, led = [], load_ledger()["videos"]
    for v in published_candidates():
        st = (led.get(v.slug) or {}).get("state")
        if card_of(v.work).exists():
            out.append({"slug": v.slug, "ok": True, "state": "deleted", "skipped": True})
        elif skip_done and not dry and st == "verified":
            out.append({"slug": v.slug, "ok": True, "state": st, "skipped": True})
        else:
            out.append(offload(v.slug, dry=dry, key=key))
    return out + blog_films()[1]


def auto(key: str = DEFAULT_KEY) -> int:
    """發片成功後的背景入口：鎖檔防重入；只傳＋核對，不刪。"""
    import fcntl
    lock = videos_root() / ".offload.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("video_offload --auto 已在跑，略過")
            return 0
        res = all_published(key=key)
    print(json.dumps({"at": now_iso(), "auto": res}, ensure_ascii=False))
    return 0 if all(r.get("ok") for r in res) else 1


# ── 輸出 ────────────────────────────────────────────────────────────────────────────
def title_map(slugs) -> dict:
    """→ {slug: 片名}（R8）：主檔 title ≻ 直版 Shorts 上傳結果檔的 file ≻ 部落格影片結果檔的 title；查無＝不列。"""
    out, root = {}, videos_root()
    for slug in slugs:
        for md in sorted(root.glob(f"*/references/{slug}.md")):
            m = re.search(r"^title:\s*(.+?)\s*$", md.read_text(encoding="utf-8", errors="replace"), re.M)
            if m and m.group(1).strip("\"'"):
                out[slug] = m.group(1).strip("\"'")
                break
    rest = [x for x in slugs if x not in out]
    if not rest:
        return out
    files = {}
    for f in root.glob("*/references/*/publish/yt*.json"):
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(rec, dict) and rec.get("videoId") and rec.get("file"):
            files[rec["videoId"]] = Path(str(rec["file"])).stem
    sp = shorts_public()
    for slug in rest:
        t = next((files[v] for v in sp.get(slug, []) if v in files), None)
        if t:
            out[slug] = t
    for f in _blog_results():
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(rec, dict) and rec.get("slug") in rest and rec.get("title"):
            out.setdefault(rec["slug"], str(rec["title"]))
    return out


def render(rows: list, title: str) -> str:
    lines = [title]
    names = title_map([r["slug"] for r in rows])
    tot = 0
    for r in rows:
        if r.get("bytes"):
            tot += r["bytes"]
        mark = "✅" if r.get("ok") else ("⛔" if r.get("refused") else "✖")
        extra = r.get("why") or ("可刪（待你點頭）" if r.get("deletable") else r.get("state", ""))
        lines.append(f"  {mark} 《{names.get(r['slug'], '缺片名')}》 {r['slug']}  {r.get('files', '-')} 檔  {r.get('size', '-')}  {extra}")
    lines.append(f"  合計 {len([r for r in rows if r.get('bytes')])} 片  {human(tot)}")
    deletable = [r["slug"] for r in rows if r.get("deletable")]
    if deletable:
        lines.append("  刪本機（你點頭後）：video_offload.py --confirm-delete " + " ".join(deletable))
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="video_offload.py", description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--offload", metavar="SLUG")
    g.add_argument("--all-published", action="store_true")
    g.add_argument("--confirm-delete", nargs="+", metavar="SLUG")
    g.add_argument("--restore", metavar="SLUG")
    g.add_argument("--status", action="store_true")
    g.add_argument("--auto", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--key", default=os.environ.get("VIDEO_OFFLOAD_KEY", DEFAULT_KEY))
    a = ap.parse_args(argv)
    try:
        if a.auto:
            return auto(a.key)
        if a.status:
            rows = [dict(slug=k, ok=v.get("state") != "failed", **{x: v.get(x) for x in ("files", "bytes", "size", "state", "remote")})
                    for k, v in load_ledger()["videos"].items()]
            title = "上雲帳本"
        elif a.offload:
            rows, title = [offload(a.offload, a.dry_run, a.key)], "上雲＋核對" + ("（dry-run）" if a.dry_run else "")
        elif a.all_published:
            rows = all_published(a.dry_run, a.key)
            title = "已公開片上雲" + ("（dry-run，只列不傳）" if a.dry_run else "")
        elif a.confirm_delete:
            rows, title = [confirm_delete(s, a.dry_run, a.key) for s in a.confirm_delete], "刪本機留小卡"
        else:
            rows, title = [restore(a.restore, a.dry_run)], "從雲端抓回"
    except ConfigMissing as e:
        print(f"✖ {e}", file=sys.stderr)
        return CFG_EXIT
    if a.json:
        names = title_map([r["slug"] for r in rows])
        print(json.dumps([dict(r, title=names.get(r["slug"])) for r in rows], ensure_ascii=False, indent=2))
    else:
        print(render(rows, title))
    if any(r.get("refused") for r in rows) and len(rows) == 1:
        return REFUSED_EXIT
    return 0 if all(r.get("ok") for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
