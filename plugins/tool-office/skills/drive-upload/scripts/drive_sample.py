#!/usr/bin/env python3
"""drive_sample.py — 審片用樣片的雲端位置（SampleReviewLaw；由 drive_layout.relocate 每輪呼叫，不用人手上傳）。

SampleReviewLaw（261224）：樣片＝整支正式渲染前交使用者審的片段（video-create SampleFirstLaw，`work/*.sample.mp4`），與實驗頻道的展示片無關。
  放哪：還沒裁定（或否決後已重出）→ `2 - 待審核/{頻道}/{片種}/{T}（樣片）.mp4`，與正片同一個狀態目錄，靠檔名分辨；不新增頂層目錄。
  怎麼收：核可、免樣片、否決、正片已出、片子暫緩／捨棄／已公開 → 搬進 `6 - 已封存/樣片 | Samples/`；重出樣片＝新檔先上、舊檔搬進去。一律不進垃圾桶。
  誰判定：要不要審＝`design/sample-verdict.json`（videos-contract video_slate_board.pending_samples，與影片帳本頁同一判定）；頻道、片種、片子狀態＝發片帳本。
  不確定就不動：帳本讀不到或沒登記這部、本機沒有製作目錄、認不出是哪部片的樣片 → 不上傳也不搬（影片帳本頁會標「還沒登記」）。
紀錄：上傳帳本 `samples`（本機路徑 → slug、sha256、file_id、remote_md5），與 `uploaded` 分開，成片的取代、改名、核對規則不會動到樣片。
"""
import re
import shutil
import sys
import tempfile
from pathlib import Path

from drive_guard import OLD_ROOT

TAG = "（樣片）"
SAMPLE_RE = re.compile(r"（樣片）\.(?:mp4|mov|mkv|webm)$", re.I)
OLD_SAMPLE_DIR = (OLD_ROOT, "樣片 | Samples")
OFF = ("published", "dropped", "on_hold")


def is_sample(name):
    return bool(SAMPLE_RE.search(name or ""))


def _board():
    """videos-contract/video_slate_board（core-video 包；XpkgLocateLaw 定位）；找不到 → None。"""
    import drive_gate as DG
    d = next((x / "scripts" for x in DG._xpkg_dirs("videos-contract", Path(__file__).resolve().parents[3])
              if (x / "scripts" / "video_slate_board.py").is_file()), None)
    if d is None:
        return None
    if str(d) not in sys.path:
        sys.path.append(str(d))
    import video_slate_board
    return video_slate_board


def local_state():
    """→ (待審樣片 {slug: {file, …}}, slug→本機有無製作目錄 的函式)；判定模組不在或讀取失敗 → (None, None)。"""
    try:
        import drive_upload as D
        B, root = _board(), D.user_root()
        return B.pending_samples(root), lambda slug: B._dir_of(root, slug) is not None
    except Exception:  # noqa: BLE001 — 判不出來＝不動
        return None, None


def _refresh_board():
    """影片帳本頁補上雲端連結；失敗不影響上傳。"""
    try:
        import drive_upload as D
        _board().refresh(D.user_root())
    except Exception:  # noqa: BLE001
        pass


def _upload(layout, api, name, dst, src, runner):
    """（CompressLaw 壓縮）→ 上傳 → 帳本欄位。"""
    import drive_migrate as DM
    import drive_verify as DV
    tmp = Path(tempfile.mkdtemp(prefix="drive-sample-"))
    try:
        cz = DM.compress_via(layout, src, tmp, runner) or {"path": str(src), "encode": "", "compressed": False}
        return dict(DM.remote_fields(cz, DV.md5), file_id=api.upload_file(name, dst, cz["path"]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _archive(layout, api, rows, by_fid, skip, dry_run):
    """不該留在待審核的樣片 → 已封存；認不出是哪部片或 skip（不確定）→ 不動。"""
    import drive_review as R
    acts = []
    for r in rows:
        slug = (by_fid.get(r["file"]["id"]) or (None, {}))[1].get("slug")
        if not slug or skip(slug):
            continue
        acts.append("樣片搬到已封存（已裁定、已有正片或已重出）：%s/%s" % (r["where"], r["file"]["name"]))
        if not dry_run:
            R.hold_move(layout, api, r["file"]["id"], r["parent"], OLD_SAMPLE_DIR, r["file"]["name"])
    return acts


def _save_entry(D, key, entry):
    """寫回前重讀：壓縮與上傳要好幾分鐘，期間別處寫進上傳帳本的內容不能被舊快照蓋掉。"""
    led = D.load_ledger()
    led.setdefault("samples", {})[key] = entry
    D.save_ledger(led)


def sync_samples(layout, api, rows, smap, dry_run=False, runner=None, state=None):
    """待審核目錄的樣片收斂：該放的補上（或就地改名、換位置），不該放的搬進已封存。先上新、再收舊。→ 動作清單。"""
    import drive_layout as L
    import drive_review as R
    import drive_upload as D
    if R.REVIEW_STATUS not in layout.get("status_dirs", {}) or not hasattr(api, "upload_file") or not smap:
        return []
    pending, has_dir = state or local_state()
    mine = [r for r in rows if is_sample(r["file"]["name"])]
    if pending is None or not (pending or mine):
        return []
    led = D.load_ledger()
    book = led.setdefault("samples", {})
    by_fid = {e.get("file_id"): (p, e) for p, e in book.items() if e.get("file_id")}
    for e in book.values():   # 換下的舊版：認得是哪部片，才收得掉
        for old in e.get("old") or []:
            by_fid.setdefault(old, (None, {"slug": e["slug"]}))
    hits = {k[6:]: v for k, v in smap.items() if k.startswith("video:")}
    acts, keep, blocked, dirty = [], set(), set(), False
    for slug, smp in sorted(pending.items()):
        hit = hits.get(slug)
        if not hit:
            blocked.add(slug)
            continue
        if hit.get("frozen") or hit.get("status") in OFF:
            continue
        ch, ge = L.ledger_channel(layout, hit, None, None)
        if ch is None or ge is None:
            blocked.add(slug)
            continue
        src = Path(smp["file"])
        name = Path(L.title_name(layout, slug + ".mp4", runner) or slug + ".mp4").stem + TAG + src.suffix
        dst, rel = L.status_folder(layout, R.REVIEW_STATUS, ch, ge, api, create=not dry_run)
        ent = book.get(str(src)) or {}
        sha = D.sha256(src)
        row = next((r for r in mine if ent.get("sha256") == sha and r["file"]["id"] == ent.get("file_id")), None)
        if row:
            keep.add(row["file"]["id"])
            if row["parent"] != dst or row["file"]["name"] != name:
                acts.append("樣片歸位：%s/%s → %s/%s" % (row["where"], row["file"]["name"], rel, name))
                if not dry_run:
                    api.move(row["file"]["id"], dst, row["parent"], name=name)
            continue
        if ent.get("sha256") == sha and dst and any(x["id"] == ent.get("file_id") for x in api.list(dst)):   # 列檔偶發回空：複查還在就不重傳
            keep.add(ent["file_id"])
            continue
        if not dry_run:
            try:
                new = _upload(layout, api, name, dst, src, runner)
            except Exception as e:  # noqa: BLE001 — 一支傳不上去不擋其他歸位；舊樣片也先留著
                acts.append("樣片上傳失敗，下一輪再試：%s（%s）" % (name, e))
                blocked.add(slug)
                continue
            old = [i for i in [*(ent.get("old") or []), ent.get("file_id")] if i]
            book[str(src)] = dict(new, slug=slug, sha256=sha, remote_name=name, at=D.now(), **({"old": old} if old else {}))
            keep.add(new["file_id"])
            dirty = True
            _save_entry(D, str(src), book[str(src)])   # 逐支記：中途中斷也不會重傳
        acts.append("新增樣片 → %s：%s" % (rel, name))
    skip = lambda slug: slug in blocked or not (slug in pending or has_dir(slug))   # noqa: E731
    acts += _archive(layout, api, [r for r in mine if r["file"]["id"] not in keep], by_fid, skip, dry_run)
    if dirty:
        _refresh_board()
    return acts
