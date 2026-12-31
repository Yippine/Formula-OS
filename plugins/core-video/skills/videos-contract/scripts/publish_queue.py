#!/usr/bin/env python3
"""PublishQueue（261226）：驗收後自動上架的等待帳。同批多片由一條背景程序照發片序逐部做；沒排成的片留原因，不默默停住。
寫手＝video-publish `yt_publish.py autochain`；讀者＝`video_slate.py check` 的警告。
檔案 ~/.cache/fos-media/publish-pending.json：{slug: {rc, why, at, started?}}；rc=None＝排入後沒跑完（程序被中斷）。
started＝這部已經動手做了：可能已傳上 YouTube，中斷後不自動重試，只由 check 列出。
PUBLISH_PENDING 可改路徑；pytest 下未指定路徑 → 不讀不寫真檔。"""
from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path

RC_ORDER = 79     # ReleaseOrderLaw：前面的片還沒排好 → 下一次 autochain 先補做


def path() -> Path | None:
    env = os.environ.get("PUBLISH_PENDING")
    if env:
        return Path(env)
    return None if "PYTEST_CURRENT_TEST" in os.environ else Path.home() / ".cache" / "fos-media" / "publish-pending.json"


def load() -> dict:
    """壞檔 → ValueError（不可當成沒有等待中的片）。"""
    p = path()
    if not p or not p.is_file():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(d, dict):
        raise ValueError("格式不是 {slug: …}")
    return d


def save(d: dict) -> None:
    p = path()
    if not p:
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


@contextlib.contextmanager
def lock():
    """全機一次只跑一條自動上架鏈；後來的排隊等。"""
    p = path()
    if not p:
        yield
        return
    import fcntl
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p.with_suffix(".lock"), "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def ordered(slugs, items) -> list[str]:
    """去重後照 release_seq 排；沒有序號或帳本查無的排最後、維持原順序。"""
    seq = {x.get("video"): x.get("release_seq") for x in items if x.get("section", "slate") == "slate"}
    return sorted(dict.fromkeys(slugs), key=lambda s: int(seq.get(s) or 10 ** 6))


def retryable(d: dict) -> list[str]:
    """可自動重試＝還沒輪到就被中斷，或因順序停下（順序檢查在上傳之前）。"""
    return [s for s, r in d.items() if r.get("rc") == RC_ORDER or (r.get("rc") is None and not r.get("started"))]


def warns(doc: dict) -> list[str]:
    """已過審卻還沒排上 YouTube 的片（帳本已排程／已發布／改狀態者不列）。"""
    try:
        d = load()
    except (OSError, ValueError) as ex:
        return ["自動上架等待帳讀不出來（%s）：%s" % (path(), ex)]
    by = {x.get("video"): x for x in doc.get("items") or [] if x.get("section", "slate") == "slate"}
    out = []
    for s, r in d.items():
        x = by.get(s) or {}
        if x and (x.get("published") or x.get("status") != "approved"):
            continue
        why = r.get("why") or ("排入後沒跑完（進行中或被中斷）" if r.get("rc") is None else "exit %s" % r.get("rc"))
        out.append("過審未排程〈%s〉%s：%s（%s；處理完重跑 yt_publish.py autochain %s）" % (x.get("title_zh") or s, s, why, r.get("at"), s))
    return out
