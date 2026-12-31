"""帳本片的公開入口。首次排程或公開只看帳本過審與同一版成片（yt_gate.air_refusal），已排程的例外以 YouTube 狀態為準。"""
import json
import sys
from contextlib import ExitStack, contextmanager
from pathlib import Path

import publish_freeze as PF
import yt_gate as G
import yt_store as ST
from yt_uploading import UPLOADING


def future(at):
    stamp = PF._stamp(at) if isinstance(at, str) else None
    return stamp if stamp and stamp > PF._now() else None


def _upload_meta(Y, a):
    path = Path(a.meta) if a.meta else Y.vd_of(a.slug) / "publish" / "yt.json"
    return path, json.loads(path.read_text(encoding="utf-8"))


def _scheduled_retry(Y, a):
    try:
        meta, yt = _upload_meta(Y, a)
        at = future(yt.get("publishAt"))
        pub = Path(yt.get("publishDir") or meta.parent).resolve()
        if at and pub == (Y.vd_of(a.slug) / "publish").resolve():
            return meta, yt, (pub, at)
    except (AttributeError, OSError, TypeError, ValueError, SystemExit):
        return None   # 設定讀不到，沿用原來的換版拒絕理由


def upload_preflight(Y, a):
    """讀取上傳設定並檢查換版時限。同時刻重跑仍須通過 upload_refused 的遠端核對。"""
    action = "重新上傳（yt_publish upload）"
    if a.privacy != "scheduled":
        return None if Y.frozen(a.slug, action) else _upload_meta(Y, a)
    check = PF.check(a.slug, est=Y.UPLOAD_EST_MIN)
    if not check["blocked"]:
        return _upload_meta(Y, a)
    if not check["frozen"] and (retry := _scheduled_retry(Y, a)):
        meta, yt, pending = retry
        check = PF.check(a.slug, est=Y.UPLOAD_EST_MIN, upload_retry=pending)
        if not check["blocked"]:
            return meta, yt
    print(PF.message(a.slug, action, check["block_why"]), file=sys.stderr)
    return None


def scheduled_upload_ids(pub, publish_at):
    """既有排程可原時刻換版或提早；中斷紀錄只用於同一時刻重跑。"""
    target = future(publish_at)
    if not target:
        return {}
    result = ST.read(pub / "yt.result.json", {})
    pending = ST.read(pub / UPLOADING, {})
    ids = {}
    if (vid := result.get("videoId")) and (at := future(result.get("publishAt"))) and target <= at:
        ids[vid] = at
    for vid in pending.get("videoIds", []):
        snapshot = pending.get("statusByVideoId", {}).get(vid, {})
        if snapshot.get("privacy") == "private" and future(snapshot.get("publishAt")) == target:
            ids[vid] = target
    return ids


def confirmed_schedule(Y, api, vid, at):
    privacy, status = Y.privacy_of(api, vid)
    return privacy == "private" and future(status.get("publishAt")) == at


def upload_refused(Y, a, pub, publish_at, api=None):
    if a.privacy != "scheduled":
        return 0
    if pub.resolve() != (Y.vd_of(a.slug) / "publish").resolve():
        print("✖ 排程換版須使用這部片的 publish/，才能核對並清理原上傳。", file=sys.stderr)
        return 1
    ids = scheduled_upload_ids(pub, publish_at)
    if ids and (api is None or any(confirmed_schedule(Y, api, vid, at) for vid, at in ids.items())):
        return 0
    print("✖ 首次排程須有使用者核可：先不公開上傳、驗證並送審，再用 yt-ok 或 release。", file=sys.stderr)
    return 1


def release_refusal(Y, a, pub, res, api=None):
    current = ST.read(pub / "yt.result.json", {})
    if not res.get("videoId") or any(current.get(k) != res.get(k) for k in ("videoId", "publishAt")):
        return "YouTube 上傳紀錄已變更，請重跑 release"
    if not a.public and current.get("publishAt"):
        at = future(current["publishAt"])
        if at and (api is None or confirmed_schedule(Y, api, res["videoId"], at)):
            return None
        return "YouTube 沒有相符的既有排程，無法改期"
    if getattr(a, "reason", None) == "user-reschedule":
        return "改期只適用已排程片；還沒排程的過審片直接用 release --publish-at"
    return G.air_refusal(ST.root_of(pub.parent), Y.entry_of(Y.ledger(), a.slug))


@contextmanager
def release_guard(Y, a, pub, res, api):
    """首次排程或公開：送出前重讀帳本與成片再查一次。"""
    if not a.public and res.get("publishAt"):
        yield release_refusal(Y, a, pub, res, api)
        return
    with ExitStack() as stack:
        try:
            stack.enter_context(ST.locked(ST.root_of(pub.parent), wait=30))
        except ST.Busy:
            yield "等不到紀錄檔的鎖"
        else:
            yield release_refusal(Y, a, pub, res, api)


def report_release_refusal(a, why):
    if (refusals := getattr(a, "refusals", None)) is not None:
        refusals.append(why)
    else:
        print("✖ 不排程或公開：" + why, file=sys.stderr)
    return 1
