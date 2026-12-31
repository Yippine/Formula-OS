r"""yt_shorts — 封面「讀回才算完成」＋原生直版 Shorts 上傳入口（R_4.1／R_4.2，261220）。

$$\text{ThumbDone}(v)=\begin{cases}\texttt{shortsAspectRatio}\in snippet.thumbnails & \text{直版（}h>w\text{）}\\ \{\texttt{maxres},\texttt{standard}\}\cap snippet.thumbnails\neq\varnothing & \text{橫版}\end{cases}；\;\texttt{thumbnails.set}\to200\nRightarrow\text{完成}$$
$$\text{直版}:\;processingStatus=succeeded\to\texttt{thumbnails.set}\to\text{輪詢讀回 }ThumbDone；\;\text{上傳當下立刻 set 只套橫版、直版縮圖不生成（12/20 實測 5/5 缺）}$$

API 呼叫全經參數 api／sleep／media 注入，測試用假物件。
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import yt_meta
import yt_playlist

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "videos-contract" / "scripts"))   # NamingLaw 唯一實作
import media_names as N  # noqa: E402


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


def native_cover_py() -> Path | None:
    """video-shorts-frame-template（tool-media 包）的 native_cover.py：走 XpkgLocateLaw 跨包定位，找不到回 None。"""
    for d in _xpkg_dirs("video-shorts-frame-template", HERE.parents[2]):
        f = d / "scripts" / "native_cover.py"
        if f.is_file():
            return f
    return None


SHORTS_MAX_S = 180.0
WAIT_TRIES, CONFIRM_TRIES, INTERVAL = 60, 18, 10     # 處理最多等 10 分；set 後讀回最多 3 分（實測約 90 秒）
EXIT_THUMB = 4                                       # 影片已上傳但封面未完成（讀回不到）


# ---------- 判定（純函式）----------
def thumb_done(thumbs: dict | None, vertical: bool) -> bool:
    th = thumbs or {}
    return "shortsAspectRatio" in th if vertical else ("maxres" in th or "standard" in th)


def probe_size(video: str | Path | None, runner=subprocess.run) -> tuple[int, int] | None:
    if not video or not Path(video).is_file():
        return None
    try:
        r = runner(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                    "-of", "csv=p=0:s=x", str(video)], capture_output=True, text=True, timeout=60)
        w, h = (int(x) for x in r.stdout.strip().split("x")[:2])
        return w, h
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def is_vertical(video, runner=subprocess.run) -> bool:
    s = probe_size(video, runner)
    return bool(s and s[1] > s[0])


def vertical_cover_gate(img: Path, runner=subprocess.run) -> list[str]:
    """直版封面閘＝video-shorts-frame-template native_cover.py check（1080x1920、≤2MB、meta、推薦關鍵幀）。"""
    nc = native_cover_py()
    if nc is None:  # 跨包找不到＝擋（禁止靜默略過）
        return ["直版封面閘未過：XPKG_MISSING video-shorts-frame-template/scripts/native_cover.py（請裝 tool-media 包）"]
    r = runner([sys.executable, str(nc), "check", str(img)], capture_output=True, text=True)
    if r.returncode == 0:
        return []
    return ["直版封面閘未過（native_cover check）：" + _gate_fails(r)]


def formula_cover_errors(m: dict, cover: Path) -> list[str]:
    """FormulaCoverLaw：公式短片（playlistClass formula-short 或 slug 含 micro-formula）只收 formula_cover.py 的雙語直版封面。"""
    if m.get("playlistClass") != "formula-short" and "micro-formula" not in str(m.get("slug") or ""):
        return []
    try:
        kind = json.loads(Path(str(cover) + ".meta.json").read_text(encoding="utf-8")).get("kind")
    except (OSError, ValueError):
        kind = None
    return [] if kind == "shorts-formula-cover" else [f"公式短片封面要用統一格式（formula_cover.py 雙語直版），這張是 {kind or '無 meta'}：{cover.name}"]


THUMB_PY = HERE.parent.parent / "video-thumbnail" / "scripts" / "thumb.py"


def horizontal_cover_gate(img: Path, runner=subprocess.run) -> list[str]:
    """橫版封面閘＝video-thumbnail 定稿（{片目錄}/publish/thumb.final.{lang}.v{N}.jpg＋.meta.json）且 thumb.py check exit 0。"""
    img = Path(img).resolve()
    t = N.parse_thumb(img.name)
    if not t or t["stage"] != "final" or t["ext"] != "jpg" or img.parent.name != "publish":
        return [f"封面非 video-thumbnail 定稿（{img.name}；應為 publish/thumb.final.{{lang}}.v{{N}}.jpg，舊名請跑 migrate_naming.py）"]
    r = runner([sys.executable, str(THUMB_PY), "check", str(img.parent.parent), "--stage", "final", "--file", img.name],
               capture_output=True, text=True)
    if r.returncode == 0:
        return []
    return ["封面閘未過（video-thumbnail check）：" + _gate_fails(r)]


def _gate_fails(r) -> str:
    try:
        fails = json.loads((r.stdout or "").strip().splitlines()[-1]).get("fails") or []
    except (ValueError, IndexError):
        fails = []
    return "；".join(fails) or (r.stderr or r.stdout or f"exit {r.returncode}").strip()[-200:]


def cover_gate(img: Path, vertical: bool) -> list[str]:
    return vertical_cover_gate(img) if vertical else horizontal_cover_gate(img)


# ---------- API ----------
def _media(img: Path):
    from googleapiclient.http import MediaFileUpload
    return MediaFileUpload(str(img), mimetype="image/png" if img.suffix.lower() == ".png" else "image/jpeg")


def wait_processed(api, vid: str, tries: int = WAIT_TRIES, interval: float = INTERVAL, sleep=time.sleep) -> str:
    for i in range(tries):
        items = api.videos().list(part="processingDetails", id=vid).execute().get("items") or [{}]
        st = (items[0].get("processingDetails") or {}).get("processingStatus")
        if st in ("succeeded", "failed", "terminated"):
            return st
        if i + 1 < tries:
            sleep(interval)
    return "timeout"


def read_thumbs(api, vid: str) -> dict:
    items = api.videos().list(part="snippet", id=vid).execute().get("items") or [{}]
    return (items[0].get("snippet") or {}).get("thumbnails") or {}


def set_thumb_confirmed(api, vid: str, img: Path, vertical: bool, sleep=time.sleep, media=_media,
                        wait_tries: int = WAIT_TRIES, confirm_tries: int = CONFIRM_TRIES, interval: float = INTERVAL) -> dict:
    """全 repo 唯一 thumbnails.set 呼叫點：封面閘先過（不過＝status=cover-gate、零 API 呼叫，無略過參數）；
    直版先等處理完成；set 後輪詢讀回到 ThumbDone 才 status=ok（API 回 200 不算）。"""
    res = {"videoId": vid, "thumbnail": str(img), "vertical": vertical}
    errs = cover_gate(img, vertical)
    if errs:
        res.update(status="cover-gate", errors=errs)
        print("✖ " + "；".join(errs), file=sys.stderr)
        return res
    if vertical:
        st = wait_processed(api, vid, wait_tries, interval, sleep)
        res["processing"] = st
        if st != "succeeded":
            res["status"] = f"processing-{st}"
            return res
    api.thumbnails().set(videoId=vid, media_body=media(img)).execute()
    for i in range(confirm_tries):
        th = read_thumbs(api, vid)
        if thumb_done(th, vertical):
            res.update(status="ok", keys=sorted(th))
            return res
        if i + 1 < confirm_tries:
            sleep(interval)
    res["status"] = "no-shorts-thumb" if vertical else "no-custom-thumb"
    return res


# ---------- 原生直版上傳（manifest）----------
def load_manifest(path: Path) -> tuple[dict, Path]:
    m = json.loads(path.read_text(encoding="utf-8"))
    return m, path.resolve().parent


def rel(base: Path, p: str | None) -> Path | None:
    return None if not p else (Path(p).expanduser() if Path(p).expanduser().is_absolute() else base / p)


def result_path(path: Path, m: dict) -> Path:
    return rel(path.resolve().parent, m.get("result")) or path.with_name(path.stem + ".result.json")


def manifest_errors(m: dict, base: Path, privacy: str, probe=None, duration=None, cover_gate=None, vertical: bool = True) -> list[str]:
    errs = []
    for k in ("channel", "video", "cover", "title", "description", "defaultLanguage"):
        if not m.get(k):
            errs.append(f"manifest 缺 {k}")
    for lang, v in [(m.get("defaultLanguage"), m)] + list((m.get("localizations") or {}).items()):
        t, d = v.get("title") or "", v.get("description") or ""
        if not t or len(t) > 100 or "<" in t or ">" in t:
            errs.append(f"{lang}.title 空／超過 100 字／含 < >")
        if not d or len(d.encode("utf-8")) > 5000 or "<" in d or ">" in d:
            errs.append(f"{lang}.description 空／超過 5000 bytes／含 < >")
        bad = yt_meta.hans_leftovers(lang, f"{t}\n{d}")
        if bad:
            errs.append(f"{lang} 簡中誤轉詞未修：{'、'.join(bad)}（轉換用 yt_meta.to_hans）")
    if privacy == "scheduled" and not m.get("publishAt"):
        errs.append("缺 publishAt（或改 --privacy private／unlisted）")
    video = rel(base, m.get("video"))
    if not video or not video.is_file():
        errs.append(f"影片檔不存在：{video}")
    else:
        size = (probe or probe_size)(video)
        if vertical and (not size or size[1] <= size[0]):
            errs.append(f"非直版影片（{size}）：橫版走 upload SLUG 或 manifest MANIFEST")
        if not vertical and (not size or size[1] > size[0]):
            errs.append(f"非橫版影片（{size}）：直版走 shorts MANIFEST")
        sec = (duration or _duration)(video) if vertical else None
        if sec is not None and sec > SHORTS_MAX_S:
            errs.append(f"片長 {sec:.1f}s > Shorts 上限 {SHORTS_MAX_S:.0f}s")
    cover = rel(base, m.get("cover"))
    if cover:
        errs += (cover_gate or (vertical_cover_gate if vertical else horizontal_cover_gate))(cover)
        errs += formula_cover_errors(m, cover) if vertical else []
    for c in m.get("captions") or []:
        f = rel(base, c.get("file"))
        if not c.get("language") or not f or not f.is_file():
            errs.append(f"captions 缺 language／檔案不存在：{c}")
    return errs


def _duration(video: Path) -> float | None:
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                           capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def body_of(m: dict, privacy: str) -> dict:
    status = {"selfDeclaredMadeForKids": bool(m.get("madeForKids", False)),
              "containsSyntheticMedia": bool(m.get("containsSyntheticMedia", True)),
              # part=status 沒送的欄位會被 YouTube 關掉（261225 滑鼠、向日葵排程後嵌入與觀看統計都變 false）→ 恆送
              "embeddable": bool(m.get("embeddable", True)), "publicStatsViewable": bool(m.get("publicStatsViewable", True))}
    if privacy == "scheduled":
        status.update(privacyStatus="private", publishAt=m["publishAt"])
    else:
        status["privacyStatus"] = privacy
    dl = m["defaultLanguage"]
    return {"snippet": {"title": m["title"], "description": m["description"], "tags": m.get("tags") or [],
                        "categoryId": str(m.get("categoryId") or "28"), "defaultLanguage": dl,
                        "defaultAudioLanguage": m.get("defaultAudioLanguage") or dl},
            "status": status, "localizations": m.get("localizations") or {}}


def update_meta(api, vid: str, m: dict, sleep=time.sleep, tries: int = 4) -> dict:
    """已上傳的 manifest 片只改 metadata（part=snippet,localizations，不送 status）；讀回比對標題與說明、公開狀態不變才 ok。"""
    get = lambda: (api.videos().list(part="snippet,status,localizations", id=vid).execute().get("items") or [None])[0]  # noqa: E731
    state = lambda v: {k: (v.get("status") or {}).get(k) for k in ("privacyStatus", "publishAt")}  # noqa: E731
    cur = get()
    if not cur:
        return {"videoId": vid, "ok": False, "error": "影片查無"}
    b, dl = body_of(m, "private"), m["defaultLanguage"]
    api.videos().update(part="snippet,localizations", body={"id": vid, "snippet": b["snippet"], "localizations": b["localizations"]}).execute()
    want = {dl: m, **b["localizations"]}
    for i in range(tries):                               # 讀回有最終一致延遲 → 間隔重讀
        v = get() or {}
        got = {**(v.get("localizations") or {}), dl: v.get("snippet") or {}}
        chk = {l: all((got.get(l) or {}).get(k, "").strip() == x[k].strip() for k in ("title", "description")) for l, x in want.items()}
        if all(chk.values()):
            break
        if i + 1 < tries:
            sleep(5)
    same = state(cur) == state(v)
    return {"videoId": vid, "readback": chk, "status": state(v), "status_unchanged": same, "ok": all(chk.values()) and same}


def upload(api, m: dict, base: Path, privacy: str, res_f: Path, sleep=time.sleep, media=_media, video_media=None,
           vertical: bool = True, caption_media=None) -> int:
    """封面閘 → insert →（字幕、播放清單）→ set → 讀回；結果寫 res_f。封面閘不過 → 1（不上傳）；封面未完成 → EXIT_THUMB。"""
    errs = cover_gate(rel(base, m["cover"]), vertical)
    if errs:
        print("✖ " + "；".join(errs), file=sys.stderr)
        return 1
    if video_media is None:
        from googleapiclient.http import MediaFileUpload
        video_media = lambda p: MediaFileUpload(str(p), chunksize=16 * 1024 * 1024, resumable=True)  # noqa: E731
    req = api.videos().insert(part="snippet,status,localizations", body=body_of(m, privacy), media_body=video_media(rel(base, m["video"])))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    rec = {"videoId": vid, "url": f"https://youtu.be/{vid}", "privacy": privacy, "publishAt": m.get("publishAt") if privacy == "scheduled" else None,
           "uploadedAt": datetime.now().astimezone().replace(microsecond=0).isoformat()}
    res_f.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")   # 先落地 videoId，封面失敗也可 shorts-thumb 補
    print("videoId", vid, flush=True)
    bad = upload_captions(api, vid, m, base, res_f, caption_media)
    if privacy == "scheduled":                          # UnlistedHoldLaw：不公開／私人版不進公開清單，改公開時才補
        yt_playlist.ensure_soft(api, m.get("playlistId"), vid)
    return finish_thumb(api, vid, rel(base, m["cover"]), res_f, sleep, media, vertical=vertical) or (EXIT_THUMB if bad else 0)


def upload_captions(api, vid: str, m: dict, base: Path, res_f: Path, caption_media=None) -> list[str]:
    """補傳還沒成功的字幕；單一語言失敗不中斷（影片已上線，播放清單與封面要接著做）→ 失敗語言，記進 res_f 供 *-thumb 重跑補。"""
    rec = json.loads(res_f.read_text(encoding="utf-8")) if res_f.is_file() else {"videoId": vid}
    done, bad = list(rec.get("captions") or []), []
    todo = [c for c in m.get("captions") or [] if c["language"] not in done]
    for c in todo:
        try:
            if caption_media is None:
                from googleapiclient.http import MediaFileUpload
                caption_media = lambda p: MediaFileUpload(str(p), mimetype="application/octet-stream")  # noqa: E731
            api.captions().insert(part="snippet", body={"snippet": {"videoId": vid, "language": c["language"], "name": c.get("name", ""),
                                                                    "isDraft": False}}, media_body=caption_media(rel(base, c["file"]))).execute()
            done.append(c["language"])
        except Exception as e:  # noqa: BLE001
            if "captionExists" in str(e):                   # 上次其實傳成功、只是沒記到：視為完成，免得永遠重試
                done.append(c["language"])
                continue
            bad.append(c["language"])
            print(f"✖ 字幕 {c['language']} 上傳失敗：{str(e)[:200]}（稍後跑 shorts-thumb／manifest-thumb 補）", file=sys.stderr)
    if todo:
        rec.update(captions=done, captionErrors=bad)
        res_f.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return bad


def video_vertical(api, vid: str) -> bool | None:
    """影片本身的方向（播放器尺寸）；讀不到 → None。"""
    r = api.videos().list(part="player", id=vid, maxHeight=720).execute()
    p = ((r.get("items") or [{}])[0]).get("player") or {}
    try:
        return int(p["embedHeight"]) > int(p["embedWidth"])
    except (KeyError, TypeError, ValueError):
        return None


THUMB_KEYS = ("cover", "thumb", "thumb_keys", "processing", "thumbAt")   # 封面結果欄；影片帳本頁 video_slate_cover.program_thumb 讀


def thumb_fields(t: dict, cover: Path) -> dict:
    return {"cover": Path(cover).name, "thumb": t["status"], "thumb_keys": t.get("keys"), "processing": t.get("processing"),
            "thumbAt": datetime.now().astimezone().replace(microsecond=0).isoformat()}


def note_thumb(res_f: Path, vid: str, t: dict, cover: Path) -> bool:
    """ThumbRecordLaw：set_thumb_confirmed 的結果寫回該片結果檔；檔案不在、壞掉或記的是別支影片 → 不寫（False）。"""
    try:
        rec = json.loads(Path(res_f).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(rec, dict) or rec.get("videoId") != vid:
        return False
    rec.update(thumb_fields(t, cover))
    Path(res_f).write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return True


def result_files_of(vid: str, videos_root: Path | None = None) -> list[Path]:
    """只有 videoId 時（set-cover）：找記著這支影片的結果檔（publish/ 第一層，不含 archive）。"""
    root = Path(videos_root) if videos_root else Path.home() / ".ai-core" / "videos"
    return sorted(f for f in root.glob("*/resources/*/publish/*result*.json") if vid in f.read_text(encoding="utf-8", errors="ignore"))


def finish_thumb(api, vid: str, cover: Path, res_f: Path, sleep=time.sleep, media=_media, vertical: bool = True, **kw) -> int:
    t = set_thumb_confirmed(api, vid, cover, vertical, sleep=sleep, media=media, **kw)
    rec = json.loads(res_f.read_text(encoding="utf-8")) if res_f.is_file() else {"videoId": vid}
    rec.update(thumb_fields(t, cover))
    res_f.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(rec, ensure_ascii=False))
    if t["status"] != "ok":
        print(f"✖ 封面未完成（{t['status']}）：API 200 不算；稍後跑 shorts-thumb（橫版 manifest-thumb）重設並讀回", file=sys.stderr)
        return EXIT_THUMB
    return 0
