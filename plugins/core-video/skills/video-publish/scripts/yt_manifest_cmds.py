"""yt_publish 的 manifest 指令（shorts 直版／manifest 橫版的上傳與改說明；自 yt_publish.py 移出，SizeLaw）。

Y＝yt_publish 模組本身（帳本、偏好、憑證、凍結閘都用它的，測試替換那邊即生效）。
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import yt_playlist as PL
import yt_schedule as S
import yt_shorts as SH


def cmd_shorts(Y, a, vertical: bool = True) -> int:
    """無帳本 slug 的上傳：shorts＝直版、manifest＝橫版。"""
    path = Path(a.manifest).expanduser()
    m, base = SH.load_manifest(path)
    res_f = SH.result_path(path, m)
    rc, errs = Y.manifest_freeze(m, base, vertical)
    if rc:
        return rc
    errs += SH.manifest_errors(m, base, a.privacy, vertical=vertical)
    slug = m.get("slug")
    entry = Y.entry_of(Y.ledger(), slug) if vertical and slug else None
    if vertical and a.privacy == "scheduled":           # ShortSlotLaw：缺時間→報最近空檔；時間不在時段上→擋；使用者另定時刻者 manifest 填 slotBy（{acs}/{turn}）
        errs += S.short_slot_errors(m, Y.ledger().get("items") or [], Y.prefs_of(a), Y.now_of(a))
        if entry:
            errs.append(f"帳本片 {slug} 的排程須經核可流程，請用 upload {slug} --privacy unlisted 後跑 verify")
    if vertical and not m.get("playlistId"):            # PlaylistRouteLaw：直版沒手寫就自動歸類；橫版只用手寫 playlistId
        cls, m["playlistId"], perr = PL.route(Y.prefs_of(a), m.get("channel"), entry, m, True)
        errs += [perr] if perr else []
    if res_f.is_file() and json.loads(res_f.read_text(encoding="utf-8")).get("videoId"):
        errs.append(f"已上傳（{res_f.name}）；換封面用 {'shorts' if vertical else 'manifest'}-thumb，換片先人工處理舊版")
    if a.dry_run:
        print(json.dumps({"body": SH.body_of(m, a.privacy) if not any("缺" in e for e in errs) else None, "playlistId": m.get("playlistId"),
                          "video": str(SH.rel(base, m.get("video"))), "cover": str(SH.rel(base, m.get("cover"))),
                          "result": str(res_f), "errors": errs}, ensure_ascii=False, indent=1))
        return 1 if errs else 0
    if errs:
        print("✖ 上傳前檢查失敗：\n- " + "\n- ".join(errs), file=sys.stderr)
        return 1
    from googleapiclient.discovery import build
    return SH.upload(build("youtube", "v3", credentials=Y.credentials(m["channel"])), m, base, a.privacy, res_f, vertical=vertical)


def cmd_shorts_update(Y, a) -> int:
    path = Path(a.manifest).expanduser()
    m, base = SH.load_manifest(path)
    res_f = SH.result_path(path, m)
    res = json.loads(res_f.read_text(encoding="utf-8")) if res_f.is_file() else {}
    errs = ([] if res.get("videoId") else [f"無 videoId（{res_f}）"]) + SH.manifest_errors(m, base, "unlisted")
    if errs or a.dry_run:
        print(json.dumps({"videoId": res.get("videoId"), "title": m.get("title"), "languages": sorted(m.get("localizations") or {}), "errors": errs},
                         ensure_ascii=False, indent=1))
        return 1 if errs else 0
    from googleapiclient.discovery import build
    out = SH.update_meta(build("youtube", "v3", credentials=Y.credentials(m["channel"])), res["videoId"], m)
    if out["ok"]:
        res["descUpdatedAt"] = datetime.now().astimezone().isoformat(timespec="seconds")
        res_f.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out["ok"] else 1
