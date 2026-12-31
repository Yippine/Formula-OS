#!/usr/bin/env python3
r"""publish_freeze.py — PublishedFreezeLaw（律文＝videos-contract/references/published-freeze-law.formula.md）。

使用者回饋。

$$\text{frozen}(v)\iff\big(stage_v=published\vee status_v=published\vee yt.result.videoId\big)\wedge\min(\text{publish\_stamps}_v)\le now；
\;\text{無時間戳}\Rightarrow frozen（保守）；\;\text{全部時間戳}>now\Rightarrow scheduled（可改）；\;\text{其餘}\Rightarrow open$$

時間戳來源：帳本 `published.links[].at`（yt_publish record 寫入＝YouTube publishAt；release --public＝當下）≻ 舊式 `published.date`；
加上 `{video_dir}/publish/yt.result.json` 的 `publishAt`（private／unlisted 人審上傳 publishAt=null 且帳本未發布＝open）。
`publish/yt.uploading.json` 逐 ID 記錄 privacy／publishAt；未來排程計入換版時限，已公開、到點或狀態不明時凍結。
凍結＝不重渲、不重配音、不換版（version）、不重新上傳／發布、不改 Drive 成片位置、不排入任何批次；排程中與未上 YouTube＝可改。

本模組是唯一判定處；各入口（video_slate 寫帳、run_v6／render.py、tts_segments、video_chain、yt_publish、drive_gate）只呼叫 guard()／check()。
CLI（exit：0＝可改｜78＝凍結｜2＝用法）：
  publish_freeze.py check KEY [--json] [--now ISO]        KEY＝slug｜製作目錄／成片路徑｜成片 stem（序號／版號／變體自動剝除）
  publish_freeze.py guard KEY --action 重渲 [--now ISO]    凍結 → stderr 拒絕訊息＋exit 78（給 shell 入口）
  publish_freeze.py list [--json] [--now ISO]             帳本全部凍結片
  publish_freeze.py filter [--now ISO] < slugs            跨片名單（一行一個）→ stdout 只留可改者；凍結者列 stderr
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

FROZEN_EXIT = 78
LAW = "PublishedFreezeLaw"
FROZEN, SCHEDULED, OPEN = "frozen", "scheduled", "open"


def aicore():
    return Path(os.environ.get("AICORE_HOME") or Path.home() / ".ai-core")


def ledger_path(root=None):
    return Path(root or aicore()) / "personas" / "ray" / "ledgers" / "video-slate.yaml"


def videos_root(root=None):
    return Path(root or aicore()) / "videos"


def _now(now=None):
    if now is None:
        env = os.environ.get("PUBLISH_FREEZE_NOW")
        if env:
            return _stamp(env)
        return datetime.now(timezone.utc)
    if isinstance(now, str):
        return _stamp(now)
    return now if now.tzinfo else now.astimezone()


def _stamp(v, *, default_tz=None):
    """ISO 8601 或 YYYY-MM-DD → 帶時區的時刻；缺時區用指定值或本機時區，無法解析 → None。"""
    if not v:
        return None
    s = str(v).strip().replace("Z", "+00:00")
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        s += "T00:00:00"
    if re.search(r"[+-]\d{4}$", s):
        s = s[:-2] + ":" + s[-2:]
    try:
        d = datetime.fromisoformat(s)
        if not 1 < d.year < 9999:       # 9999-12-31、0001-01-01：之後換時區會超界，當成讀不出來
            return None
        if d.tzinfo:
            return d
        return d.replace(tzinfo=default_tz) if default_tz is not None else d.astimezone()
    except (ValueError, OverflowError, OSError):
        return None


# ── 鍵正規化 ─────────────────────────────────────────────────────────────────────────

def slug_of(key):
    """slug｜路徑（…/resources/{slug}/…）｜成片 stem（{yyMMdd}-{NNN}-…-vN.v6-preview.mp4）→ 製作 slug。"""
    if not key:
        return None
    s = str(key)
    if "/" in s:
        parts = Path(s).parts
        for i in range(len(parts) - 1, 0, -1):
            if parts[i - 1] == "resources":
                return parts[i]
        s = Path(s).name
    s = re.sub(r"\.(mp4|mov|mkv|webm)$", "", s)
    s = re.sub(r"\.(v\d+-preview|av1|post|raw)$", "", s)
    m = re.match(r"^(\d{6})-\d{3}-(.+)$", s)
    if m:
        s = "%s-%s" % (m.group(1), m.group(2))
    return re.sub(r"-v\d+$", "", s)


# ── 判定（純函式）────────────────────────────────────────────────────────────────────

def _links(entry):
    pub = (entry or {}).get("published") or {}
    if not isinstance(pub, dict):
        return []
    links = [x for x in (pub.get("links") or []) if isinstance(x, dict)]
    if not links and (pub.get("at") or pub.get("date") or pub.get("url")):
        links = [pub]
    return links


def state(entry=None, result=None, now=None):
    """→ (frozen｜scheduled｜open, 理由)。entry＝帳本 slate 條目；result＝yt.result.json 內容。"""
    st, why, _ = _state(entry, result, now)
    return st, why


def _state(entry, result, now):
    """→ (狀態, 理由, 確定公開)。缺時間戳且無其他公開證據時只保守凍結。"""
    result = result or {}
    pending_block = result.get("uploading_block")
    if pending_block and result.get("uploading_confirmed_public"):
        return FROZEN, pending_block, True
    if result.get("videoId") and result.get("privacy") == "public":
        return FROZEN, "已公開（yt.result.json 的 privacy 為 public）", True
    now = _now(now)
    ledger_pub = bool(entry) and ("published" in (entry.get("stage"), entry.get("status")))
    stamps, src = [], []
    for x in _links(entry):   # 排程片（stage scheduled／可發布）也帶 links：時間戳一到即凍結，不等帳本轉態
        if not ledger_pub and not (x.get("at") or x.get("date")):
            continue
        t = _stamp(x.get("at") or x.get("date"))
        if t:
            stamps.append(t)
            src.append("%s %s" % (x.get("platform") or "?", x.get("at") or x.get("date")))
    yt_up = bool(result) and bool(result.get("videoId"))
    if yt_up:
        t = _stamp(result.get("publishAt"))
        if t:
            stamps.append(t)
            src.append("youtube publishAt %s" % result.get("publishAt"))
        elif result.get("privacy") not in ("private", "unlisted"):
            ledger_pub = True   # 有 videoId、無 publishAt、非人審版＝公開上傳（無時間戳 → 保守凍結）
    pending_at = _stamp(result.get("uploading_publish_at"))
    # 中斷的未來排程無法證明缺時間的舊上傳仍未公開。
    if pending_at and (stamps or not ledger_pub or pending_at <= now):
        stamps.append(pending_at)
        src.append("yt.uploading.json publishAt %s" % result["uploading_publish_at"])
    if stamps and min(stamps) <= now:
        return FROZEN, "已公開（%s）" % "；".join(src), True
    if pending_block:
        return FROZEN, pending_block, False
    if stamps:
        return SCHEDULED, "排程中尚未公開（%s）" % "；".join(src), False
    if ledger_pub:
        return FROZEN, "缺可判定公開的時間戳（保守凍結）", False
    return OPEN, "未上 YouTube（或僅人審 private／unlisted 上傳）", False


def est_minutes(est=None):
    """重渲＋替換上傳的預估耗時（分）：呼叫端給 ≻ env PUBLISH_FREEZE_EST_MIN ≻ 180。"""
    return float(est if est is not None else os.environ.get("PUBLISH_FREEZE_EST_MIN") or 180)


def margin_minutes():
    """安全餘裕（分）：env PUBLISH_FREEZE_MARGIN_MIN ≻ 30。"""
    return float(os.environ.get("PUBLISH_FREEZE_MARGIN_MIN") or 30)


def first_stamp(entry=None, result=None):
    ts = [t for t in (_stamp(x.get("at") or x.get("date")) for x in _links(entry)) if t]
    result = result or {}
    if result.get("videoId") and (t := _stamp(result.get("publishAt"))):
        ts.append(t)
    if t := _stamp(result.get("uploading_publish_at")):
        ts.append(t)
    return min(ts) if ts else None


def block_reason(entry=None, result=None, now=None, est=None):
    """DeadlineLaw：凍結 → 理由；
    排程中且 now＋預估＋餘裕 > publishAt（來不及在公開前替換完）→ 理由（放棄重渲、不換、不延後公開）；否則 None。"""
    st, why = state(entry, result, now)
    if st == FROZEN:
        return why
    if st == SCHEDULED:
        t, n = first_stamp(entry, result), _now(now)
        left = (t - n).total_seconds() / 60
        need = est_minutes(est) + margin_minutes()
        if left < need:
            return "排程 %s 公開，剩 %.0f 分＜預估重渲＋替換 %.0f 分＋餘裕 %.0f 分（來不及＝不換、不延後公開時間）" % (
                t.isoformat(), left, est_minutes(est), margin_minutes())
    return None


def entry_block(entry, now=None, est=None):
    """帳本內「會導致重做」的寫入（version bump、改待修改、倒退 stage）用：凍結或排程來不及 → 理由｜None。"""
    return block_reason(entry, None, now, est)


RESCHEDULE_REASON = "user-reschedule"


def reschedule_block(entry=None, result=None, new_at=None, now=None):
    """UserRescheduleLaw（選舉日沒人看，示範片 B延一天）：使用者明令只改排程時間、不換片 →
    不套 DeadlineLaw 重渲預估／NoPostponeLaw（兩者是「換版來不及就不延後」，純改時間沒有重渲）；仍擋已公開片與過去時間。
    實際公開時刻以 YouTube 讀回（yt.result.json publishAt）為準——主窗已直接改 YouTube 時帳本舊時間可能已過、卻未真的公開；
    無上傳紀錄才退看帳本。→ 拒絕理由｜None。"""
    n, new = _now(now), _stamp(new_at)
    if not new:
        return "新公開時間 %r 無法解析（須含時區的 ISO）" % (new_at,)
    if new <= n:
        return "新公開時間 %s 已過（改期只能排到未來；要立即公開走 release --public）" % new.isoformat()
    if reason := (result or {}).get("uploading_block"):
        return reason
    yt_at = _stamp((result or {}).get("publishAt")) if (result or {}).get("videoId") else None
    if yt_at:
        return "已公開（youtube publishAt %s）" % result.get("publishAt") if yt_at <= n else None
    st, why = state(entry, result, now)
    return why if st == FROZEN else None


def entry_frozen(entry, now=None):
    """帳本內寫入用：只看帳本條目（publish 記錄的 at＝YouTube publishAt）。→ 理由字串｜None。"""
    st, why = state(entry, None, now)
    return why if st == FROZEN else None


# ── IO ──────────────────────────────────────────────────────────────────────────────

def load_ledger(root=None):
    p = ledger_path(root)
    if not p.is_file():
        return {}
    try:
        import yaml_fast
        return yaml_fast.load_file(p) or {}
    except Exception:  # noqa: BLE001
        import yaml
        d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        ap = p.with_name(p.stem + ".archived" + p.suffix)   # 終態封存段（compact）：已發布片多半在這，不併＝凍結失效
        if ap.is_file():
            d = dict(d, items=list(d.get("items") or []) + list((yaml.safe_load(ap.read_text(encoding="utf-8")) or {}).get("items") or []))
        return d


def slate_entries(doc):
    return [x for x in (doc or {}).get("items") or [] if x.get("section", "slate") == "slate"]


def find_entry(doc, slug):
    return next((x for x in slate_entries(doc) if x.get("video") == slug), None)


def uploading_block(pub, result, now=None):
    """讀取中斷上傳的狀態；只有已公開、已到點或狀態不明才擋。"""
    reason, _, _ = _uploading_status(pub, result, now)
    return reason


def _uploading_status(pub, result, now, retry_at=None):
    """→ (擋下理由或 None, 確定公開, 最早的未來排程)，同 ID 優先用可判定的結果檔。"""
    try:
        pending = json.loads((pub / "yt.uploading.json").read_text(encoding="utf-8"))
        ids = pending["videoIds"]
        statuses = pending.get("statusByVideoId", {})
        if not isinstance(ids, list) or any(not isinstance(vid, str) or not vid.strip() for vid in ids):
            raise ValueError("videoIds")
        if not isinstance(statuses, dict):
            raise ValueError("statusByVideoId")
    except FileNotFoundError:
        return None, False, None
    except (OSError, ValueError, KeyError, TypeError):
        return "yt.uploading.json 無法讀取，公開狀態不明（保守凍結）", False, None
    if not ids:
        return None, False, None
    now = _now(now)
    result = result if isinstance(result, dict) else {}
    unknown, future = False, []
    for vid in ids:
        prior = result if vid == result.get("videoId") else {}
        if prior.get("privacy") == "public":
            return f"已公開（yt.result.json 的 {vid} 為 public）", True, None
        prior_at = _stamp(prior.get("publishAt"))
        if prior_at and prior_at <= now:
            return f"已到公開時間（yt.result.json 的 {vid} publishAt {prior['publishAt']}）", True, None
        if prior_at or (prior.get("privacy") in ("private", "unlisted") and prior.get("publishAt") is None):
            continue
        status = statuses.get(vid)
        if not isinstance(status, dict):
            unknown = True
            continue
        privacy, raw_at = status.get("privacy"), status.get("publishAt")
        at = _stamp(raw_at) if isinstance(raw_at, str) else None
        if privacy == "public":
            return f"已公開（yt.uploading.json 的 {vid} 為 public）", True, None
        if at and at <= now:
            return f"已到公開時間（yt.uploading.json 的 {vid} publishAt {raw_at}）", True, None
        if privacy not in ("private", "unlisted") or (raw_at is not None and at is None):
            unknown = True
        elif at and (privacy, at) != ("private", retry_at):
            future.append(at)
    reason = "yt.uploading.json 有未確認公開狀態的上傳紀錄（保守凍結）" if unknown else None
    return reason, False, min(future, default=None)


def yt_result(slug, root=None, video_dir=None, now=None, *, upload_retry=None):
    pubs = [Path(video_dir) / "publish"] if video_dir else sorted(videos_root(root).glob("*/resources/%s/publish" % slug))
    result_file = next((pub / "yt.result.json" for pub in pubs if (pub / "yt.result.json").is_file()), None)
    result = None
    if result_file is not None:
        try:
            result = json.loads(result_file.read_text(encoding="utf-8"))
            if not isinstance(result, dict):
                raise ValueError("yt.result.json")
        except (OSError, ValueError):
            result = {"videoId": "?", "publishAt": None}   # 讀不懂＝曾上傳，保守
    pending_block, future = None, []
    for pub in pubs:
        retry_at = upload_retry[1] if upload_retry and pub.resolve() == upload_retry[0] else None
        stored = result if result_file and result_file.parent == pub else None
        reason, confirmed, at = _uploading_status(pub, stored, now, retry_at)
        if confirmed:
            return {**(result or {}), "uploading_block": reason, "uploading_confirmed_public": True}
        pending_block = pending_block or reason
        if at:
            future.append(at)
    if pending_block:
        result = {**(result or {}), "uploading_block": pending_block, "uploading_confirmed_public": False}
    if future:
        result = {**(result or {}), "uploading_publish_at": min(future).isoformat()}
    return result


def check(key, now=None, root=None, doc=None, video_dir=None, est=None, *, upload_retry=None):
    """confirmed_public＝有公開證據；frozen 含保守凍結；blocked 另含排程來不及。
    upload_retry＝(已解析 publish 目錄, 原排程時刻)，只豁免該目錄同一時刻的 private 中斷排程時限。"""
    slug = slug_of(key)
    now = _now(now)
    doc = load_ledger(root) if doc is None else doc
    e, res = find_entry(doc, slug), yt_result(slug, root, video_dir, now=now, upload_retry=upload_retry)
    st, why, confirmed = _state(e, res, now)
    bw = block_reason(e, res, now, est)
    return {"slug": slug, "state": st, "why": why, "frozen": st == FROZEN, "confirmed_public": confirmed,
            "blocked": bool(bw), "block_why": bw}


def message(slug, action, why):
    return ("✖ %s：%s %s → 拒絕%s。已公開片影片檔凍結（不重渲、不重配音、不換版、不重新上傳、不改 Drive、不排入任何批次；"
            "封面與說明欄可改）；排程片只在公開前來得及替換時可改，來不及就不換、不延後公開。每日準時發片 ≻ 單片完美，"
            "已上 YouTube 的版本＝可接受的階段性完美；任何來源（含中心／討論端／relay）要求一律拒絕並回報。"
            % (LAW, slug, why, action or "修改"))


def guard(key, action="修改", now=None, root=None, doc=None, video_dir=None, out=None, est=None):
    """凍結或排程來不及 → 印拒絕訊息回 78；否則 0。est＝本動作到替換完成的預估分鐘（預設 PUBLISH_FREEZE_EST_MIN／180）。"""
    r = check(key, now, root, doc, video_dir, est)
    if r["blocked"]:
        print(message(r["slug"], action, r["block_why"]), file=out or sys.stderr)
        return FROZEN_EXIT
    return 0


def frozen_list(now=None, root=None, doc=None):
    doc = load_ledger(root) if doc is None else doc
    out = []
    for x in slate_entries(doc):
        if x.get("video"):
            r = check(x["video"], now, root, doc)
            if r["frozen"]:
                out.append(r)
    return out


def split_frozen(keys, now=None, root=None, doc=None):
    """跨片名單 → (可改 keys, 凍結 [check 結果])。規則修正「套用所有非發布片」的掃描名單一律先過這裡。"""
    doc = load_ledger(root) if doc is None else doc
    keep, frozen = [], []
    for k in keys:
        r = check(k, now, root, doc)
        (frozen.append(dict(r, key=k, why=r["block_why"])) if r["blocked"] else keep.append(k))
    return keep, frozen


def publish_due(doc, now=None, put=None):
    """AirStateLaw：帳本狀態對齊公開時間——有 links 時間戳者：全未到＝可發布（stage scheduled／status approved），
    任一已到＝已發布（stage／status published）。純函式就地改 doc 條目，→ 變更列 [{video, from, to}]。不碰 YouTube。"""
    out = []
    for e in slate_entries(doc):
        if not _links(e) or e.get("stage") in ("dropped",):
            continue
        st, _ = state(e, None, now)
        cur = (e.get("stage"), e.get("status"))
        if st == FROZEN and any(x for x in _links(e) if _stamp(x.get("at") or x.get("date"))) and cur != ("published", "published"):
            to = ("published", "published")
        elif st == SCHEDULED and "published" in cur:
            to = ("scheduled", "approved")
        else:
            continue
        new = {k: v for k, v in e.items() if k != "updated"}
        new["stage"], new["status"] = to
        (put(doc, new) if put else e.update(new))
        out.append({"video": e.get("video"), "id": e.get("id"), "from": "%s/%s" % cur, "to": "%s/%s" % to})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="publish_freeze.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "guard"):
        p = sub.add_parser(name)
        p.add_argument("key")
        p.add_argument("--action", default="修改")
        p.add_argument("--video-dir")
        p.add_argument("--est", type=float, help="到替換完成的預估分鐘（DeadlineLaw；預設 PUBLISH_FREEZE_EST_MIN／180）")
    p = sub.add_parser("list")
    sub.add_parser("filter")
    for p in sub.choices.values():
        p.add_argument("--now")
        p.add_argument("--root")
        p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "guard":
        return guard(a.key, a.action, a.now, a.root, video_dir=a.video_dir, est=a.est)
    if a.cmd == "check":
        r = check(a.key, a.now, a.root, video_dir=a.video_dir, est=a.est)
        print(json.dumps(r, ensure_ascii=False) if a.json else "%s：%s（%s）%s" % (
            r["slug"], r["state"], r["why"], "｜拒改：" + r["block_why"] if r["blocked"] else ""))
        return FROZEN_EXIT if r["blocked"] else 0
    if a.cmd == "list":
        rows = frozen_list(a.now, a.root)
        print(json.dumps(rows, ensure_ascii=False) if a.json else "\n".join("%s｜%s" % (r["slug"], r["why"]) for r in rows))
        return 0
    keys = [ln.strip() for ln in sys.stdin if ln.strip() and not ln.lstrip().startswith("#")]
    keep, frozen = split_frozen(keys, a.now, a.root)
    for r in frozen:
        print("・排除凍結片 %s（%s，%s）" % (r["key"], LAW, r["why"]), file=sys.stderr)
    print("\n".join(keep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
