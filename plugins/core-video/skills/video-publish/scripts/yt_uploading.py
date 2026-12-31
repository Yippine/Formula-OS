#!/usr/bin/env python3
"""中斷上傳帳 publish/yt.uploading.json 的讀寫（yt_publish 使用；凍結判定在 videos-contract publish_freeze）。"""
import fcntl
import json
import sys
from pathlib import Path


UPLOADING = "yt.uploading.json"


def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"videoIds": []}


def uploading_ids(pub: Path) -> list[str]:
    """回尚未處理完的 videoId。壞檔照樣報錯，避免重複上傳。"""
    return list(_read(pub / UPLOADING)["videoIds"])


def _update(pub: Path, add=(), remove=(), statuses=None) -> None:
    path = pub / UPLOADING
    with path.with_suffix(".lock").open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        prior = _read(path)
        done = set(remove)
        ids = [vid for vid in dict.fromkeys([*prior["videoIds"], *add]) if vid not in done]
        if ids == prior["videoIds"] and not statuses:
            return
        if not ids:
            path.unlink(missing_ok=True)
            return
        snapshots = {**prior.get("statusByVideoId", {}), **(statuses or {})}
        pending = {"videoIds": ids, "statusByVideoId": {vid: snapshots[vid] for vid in ids if vid in snapshots}}
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(pending, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(path)


def note_uploading(pub: Path, ids: list[str], status_by_id: dict[str, dict] | None = None) -> None:
    """拿到 videoId 當下合併入帳，保留其他待處理 ID。"""
    if ids:
        _update(pub, add=ids, statuses=status_by_id)


def forget_uploading(pub: Path, ids: list[str]) -> None:
    """入帳或退役成功後，移除對應的中斷紀錄，保留其餘 ID 及狀態。"""
    if not ids:
        return
    try:
        _update(pub, remove=ids)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"WARN: 無法更新 {pub / UPLOADING}（{type(exc).__name__}），請檢查中斷上傳紀錄", file=sys.stderr)


def forget_superseded(pub: Path, prior_ids, retired, exists, completed=()) -> None:
    """遠端只查這次上傳前已知的待處理 ID，避免清到並行上傳剛新增的紀錄。"""
    pending = set(uploading_ids(pub))
    done = [*retired, *completed]
    missing = [vid for vid in prior_ids if vid in pending and vid not in done and not exists(vid)]
    forget_uploading(pub, [*done, *missing])
