#!/usr/bin/env python3
r"""yt_schedule — 依發片帳本排每支片的 YouTube 公開時間（純函式＋帳本唯讀；寫帳本只經 video_slate.py）。

$$lane=channel/genre;\;interval=\max(1,\operatorname{round}(7/per\_week));\;slot=\min\{t\ge start \mid t\notin occupied,\;\forall d\in occupiedDays(lane): |date(t)-d|\ge interval\}$$

- 同水道的佔位日由未來的 `publish_on` 與 YouTube 連結的時刻換成台灣日期。其他水道只佔各自的時段。
- queue＝同水道 status ∈ prefs.schedule_statuses（預設 approved＝可發布）且未發布、未排程者，依 release_seq → serial。
- SerialDateLaw：prefs.serial_date 有設時排該水道（AI 大腦教學片），
  發布日由序號決定 `date = anchor.date + (序號 − anchor.serial) 個教學日 @ publish_time`（序號＝release_seq ≻ serial）；教學日＝prefs.weekly_rhythm.lesson_days
  （預設全週＝逐日）；缺號不遞補、不往前擠；序號時段已過或被佔 → 最近未來未佔用的教學時段並標 late。
- 故事水道（genre＝story，各頻道合計）只在 weekly_rhythm.story_days 排，每個故事日至多一部；rest_days 預設空清單。
  未設 story_days 時故事片不自動排程；其他水道（心靈科學教學…）不自動排程（想發才手動 `upload --publish-at`）。
  未來的 publish_on（source＝ledger）原時刻不動。無 serial_date 時退回上面的節奏排法。
- ShortSlotLaw（取代 2063）：短片不走上面的水道，每天三個時段 prefs.short_publish_times
  （17:00／20:00／23:00 台灣時間；長片 prefs.long_publish_times＝16:00／19:00／22:00，同水道一天一部，按時刻依序找空檔），
  `short_slots()` 給最近幾個沒被佔用、且距今至少 min_lead_hours 的時段；帳本任一片的 YouTube 時間落在該時刻＝已佔用。
- 空檔需距今至少 min_lead_hours。per_week 0（旁支水道）→ prefs.side_per_week。
"""
from __future__ import annotations

import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "videos-contract" / "scripts"))   # 同包 core-video
import publish_freeze as PF  # noqa: E402  發布時間與連結的讀法
import video_slate_order as O  # noqa: E402  lane（頻道×片種）
import video_slate_status as LS  # noqa: E402  審片狀態

is_short = O.is_short   # 正本在 video_slate_order（與 next 同一把尺）


def tzinfo_of(offset: str) -> timezone:
    sign = -1 if offset.startswith("-") else 1
    hh, mm = offset.lstrip("+-").split(":")
    return timezone(sign * timedelta(hours=int(hh), minutes=int(mm)))


def lane_of(item: dict) -> str:
    return "%s/%s" % (item.get("channel") or "?", item.get("genre") or "lesson")


def per_week(params: dict, lane: str, prefs: dict) -> float:
    pw = ((params or {}).get("cadence") or {}).get(lane, {}).get("per_week")
    return float(pw) if pw else float(prefs.get("side_per_week") or 1)


def at_of(d: date, prefs: dict, time: str | None = None) -> str:
    hh, mm = (time or prefs.get("publish_time", "16:00")).split(":")
    tz = tzinfo_of(prefs.get("timezone", "+08:00"))
    return datetime(d.year, d.month, d.day, int(hh), int(mm), tzinfo=tz).isoformat()


def _stamp(v, prefs: dict, *, legacy_date: bool = False) -> datetime | None:
    """換成台灣時刻。舊帳本只有日期時補預設長片時刻，日期欄可帶附註。"""
    s = str(v or "").strip()
    tz = tzinfo_of(prefs.get("timezone", "+08:00"))
    t = PF._stamp(s, default_tz=tz)
    if t:
        return datetime.fromisoformat(at_of(t.date(), prefs)) if len(s) == 10 else t.astimezone(tz)
    if legacy_date and len(s) > 10 and not re.match(r"[Tt]|\s*(?:\d|凌晨|早上|上午|中午|下午|傍晚|晚上)", s[10:]):
        return _stamp(s[:10], prefs)   # 日期附註沿用舊帳讀法，寫壞的時刻略過
    return None


def _youtube_links(x: dict) -> list[dict]:
    return [k for k in PF._links(x) if k.get("platform") == "youtube"]


def _youtube_times(x: dict, prefs: dict) -> list[datetime]:
    return [t for k in _youtube_links(x)
            if (t := _stamp(k.get("at") or k.get("date"), prefs, legacy_date=True)) is not None]


def _future_publish_on(x: dict, prefs: dict, now: datetime) -> datetime | None:
    t = _stamp(x.get("publish_on"), prefs, legacy_date=True)
    return t if t and t > now else None


def _scheduled(x: dict, prefs: dict, now: datetime) -> tuple[bool, datetime | None]:
    """是否保留原排程或已公開片，以及尚待上架的帳本時刻。"""
    if _youtube_links(x) or "published" in (x.get("stage"), x.get("status")):
        return True, None
    at = _future_publish_on(x, prefs, now)
    return at is not None, at


def _reservations(items: list[dict], prefs: dict, now: datetime) -> list[tuple[dict, datetime]]:
    out = []
    for x in items:
        ats = _youtube_times(x, prefs)
        if not ats and (at := _future_publish_on(x, prefs, now)) is not None:
            ats = [at]
        out.extend((x, t) for t in ats)
    return out


def _short_times(prefs: dict) -> list[tuple[int, int]]:
    return sorted(tuple(int(x) for x in str(t).split(":")) for t in prefs.get("short_publish_times") or ["17:00", "20:00", "23:00"])


def is_short_slot(at: str, prefs: dict) -> bool:
    t = datetime.fromisoformat(at.replace("Z", "+00:00"))
    tz = tzinfo_of(prefs.get("timezone", "+08:00"))
    t = t.astimezone(tz) if t.tzinfo else t.replace(tzinfo=tz)
    return (t.hour, t.minute) in _short_times(prefs) and t.second == 0


def short_slots(items: list[dict], prefs: dict, now: datetime, n: int = 3) -> list[str]:
    """ShortSlotLaw：從 now 起最近 n 個空的短片時段（ISO，帶時區）。"""
    tz = tzinfo_of(prefs.get("timezone", "+08:00"))
    first = now.astimezone(tz) + timedelta(hours=float(prefs.get("min_lead_hours", 2)))
    taken = set()
    for x in items:
        for link in _youtube_links(x):
            if "T" in str(link.get("at") or "") and (t := _stamp(link["at"], prefs)) is not None:
                taken.add(t)
    out, d = [], first.date()
    while len(out) < n:
        for hh, mm in _short_times(prefs):
            t = datetime(d.year, d.month, d.day, hh, mm, tzinfo=tz)
            if t >= first and t not in taken and len(out) < n:
                out.append(t.isoformat())
        d += timedelta(days=1)
    return out


def short_slot_errors(m: dict, items: list[dict], prefs: dict, now: datetime) -> list[str]:
    """ShortSlotLaw 唯一判定（shorts manifest／upload／release 共用）：缺 publishAt → 報最近空檔；不在短片時段 → 擋；
    使用者逐部指定時刻者放行（manifest 填 slotBy；upload／release 用 --slot-by）。"""
    at, near = m.get("publishAt"), "最近空的短片時段：%s" % short_slots(items, prefs, now, 1)[0]
    if not at:
        return [near]
    if is_short_slot(at, prefs) or str(m.get("slotBy") or "").strip():
        return []
    return ["publishAt %s 不在短片時段 %s；%s（使用者另外指定時刻才填出處 {acs}/{turn}：manifest 的 slotBy，或 upload／release 的 --slot-by）"
            % (at, "／".join("%02d:%02d" % t for t in _short_times(prefs)), near)]


WEEKDAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


def _days(v) -> frozenset[int]:
    return frozenset(WEEKDAYS[str(d).strip().lower()[:3]] for d in (v or []) if str(d).strip().lower()[:3] in WEEKDAYS)


def rhythm_of(prefs: dict) -> dict:
    """教學日、故事日與休息日各為 weekday 集合（0＝週一）；預設教學日為全週，休息日為空。"""
    r = prefs.get("weekly_rhythm") or {}
    rest = _days(r.get("rest_days"))
    lesson = (_days(r.get("lesson_days")) or frozenset(range(7))) - rest
    return {"lesson": lesson, "story": _days(r.get("story_days")) - rest, "rest": rest}


def serial_cfg(prefs: dict) -> dict | None:
    c = prefs.get("serial_date") or None
    if not (c and c.get("lane") and (c.get("anchor") or {}).get("date")):
        return None
    return {**c, "days": sorted(rhythm_of(prefs)["lesson"])}


def _next_day(d: date, days, step: int = 1) -> date:
    while days and d.weekday() not in days:
        d += timedelta(days=step)
    return d


def _find_slot(first: datetime, prefs: dict, occupied: set[datetime], own_days: set[date], days=(), gap: int = 1) -> datetime:
    """找最早可用的長片時段，同水道要留足間隔，其他水道只避開同一時刻。"""
    times = prefs.get("long_publish_times") or {prefs.get("publish_time", "16:00"), "19:00", "22:00"}
    d = _next_day(first.date(), days)
    while True:
        if d not in own_days and (gap == 1 or not any(abs((d - o).days) < gap for o in own_days)):
            slots = sorted(datetime.fromisoformat(at_of(d, prefs, time)) for time in times)
            for at in slots:
                if at >= first and at not in occupied:
                    return at
        d = _next_day(d + timedelta(days=1), days)


def _row(x: dict, at: datetime, source: str) -> dict:
    return {"video": x["video"], "lane": lane_of(x), "publish_on": at.date().isoformat(),
            "publishAt": at.isoformat(), "source": source}


def serial_date(serial: int, cfg: dict) -> date:
    """SerialDateLaw：序號 → 發布日（純算術，與其他片進度無關）；cfg.days＝教學日（無＝逐日），錨點落非教學日 → 往後對齊。"""
    a, days = cfg["anchor"], set(cfg.get("days") or range(7))
    d, n = _next_day(date.fromisoformat(str(a["date"])[:10]), days), int(serial) - int(a.get("serial", 1))
    step = 1 if n >= 0 else -1
    for _ in range(abs(n)):
        d = _next_day(d + timedelta(days=step), days, step)
    return d


def serial_table(cfg: dict, n: int = 10) -> list[tuple[int, str]]:
    a = int((cfg["anchor"]).get("serial", 1))
    return [(k, serial_date(k, cfg).isoformat()) for k in range(a, a + n)]


def order_no(x: dict) -> int:
    """發片序：release_seq（使用者排定的順序）≻ serial（舊編號）；兩者都沒有＝0。"""
    return int(x.get("release_seq") or x.get("serial") or 0)


def plan_serial(slate: list[dict], cfg: dict, prefs: dict, now: datetime, reservations: list[dict]) -> list[dict]:
    """SerialDateLaw 排程：有序號的可發布片從序號時段開始找空檔。
    序號＝order_no（照 serial 算會讓第 9 部排在第 8 部前面，再被 order_blocks 擋下）。"""
    statuses, ln = set(prefs.get("schedule_statuses") or ["approved"]), cfg["lane"]
    now = now.astimezone(tzinfo_of(prefs.get("timezone", "+08:00")))
    first = now + timedelta(hours=float(prefs.get("min_lead_hours", 2)))
    days = set(cfg.get("days") or range(7))
    mine = [x for x in slate if lane_of(x) == ln]
    booked = _reservations(reservations, prefs, now)
    occupied = {t for _, t in booked}
    own_days = {t.date() for x, t in booked if lane_of(x) == ln}
    rows, prior = [], now
    for x in sorted(mine, key=lambda x: (order_no(x) or 10 ** 6, x["video"])):
        if not order_no(x):
            continue
        scheduled, at = _scheduled(x, prefs, now)
        if scheduled and not O.parked(x):
            air = at or _air_at(x, prefs, {}, now)
            if air:
                prior = max(prior, air)
        if not at and (scheduled or x.get("status") not in statuses):
            continue
        due = serial_date(order_no(x), cfg)
        due_at = datetime.fromisoformat(at_of(due, prefs))
        if at:
            row, late = _row(x, at, "ledger"), at > due_at
        else:
            earliest = max(due_at, first, prior + timedelta(microseconds=1))
            at = prior = _find_slot(earliest, prefs, occupied, own_days, days)
            own_days.add(at.date())
            row, late = _row(x, at, "new"), at != due_at
        rows.append({**row, "serial": x.get("serial"), "due": due.isoformat(), "late": late})
    return rows


def is_story(item: dict) -> bool:
    return (item.get("genre") or "lesson") == "story"


def _plan_rhythm(mine, own_days, occupied, prefs, now, *, days=(), gap=1, held=()):
    """故事日與一般節奏共用排法，依 release_seq → serial → video；held＝還在等頻道首部片的片，排到最後、不佔別片的名額。"""
    statuses = set(prefs.get("schedule_statuses") or ["approved"])
    first = now + timedelta(hours=float(prefs.get("min_lead_hours", 2)))
    rows, queue = [], []
    for x in mine:
        scheduled, at = _scheduled(x, prefs, now)
        if at:
            rows.append(_row(x, at, "ledger"))
        elif not scheduled and x.get("status") in statuses:
            queue.append(x)
    queue.sort(key=lambda x: (x["video"] in held, x.get("release_seq") or 10 ** 6, x.get("serial") or 10 ** 6, x["video"]))
    for x in queue:
        at = first = _find_slot(first, prefs, occupied, own_days, days, gap)
        occupied.add(at)
        own_days.add(at.date())
        rows.append(_row(x, at, "new"))
    return rows


def plan_story(slate: list[dict], prefs: dict, now: datetime, reservations: list[dict] | None = None, planned=(), held=()) -> list[dict]:
    """WeeklyRhythmLaw：各頻道故事片合計，每個 story_day 至多一部。"""
    days = rhythm_of(prefs)["story"]
    if not days:
        return []
    now = now.astimezone(tzinfo_of(prefs.get("timezone", "+08:00")))
    booked = _reservations(slate if reservations is None else reservations, prefs, now)
    occupied = {t for _, t in booked} | {datetime.fromisoformat(r["publishAt"]) for r in planned if r["source"] == "new"}
    own_days = {t.date() for x, t in booked if is_story(x)}
    return _plan_rhythm([x for x in slate if is_story(x)], own_days, occupied, prefs, now, days=days, held=held)


def auto_lane(item: dict, prefs: dict) -> bool:
    """AutoChain 會自動排程的水道：序號水道（教學片）∪ 有 story_days 時的故事水道；短片不走水道（ShortSlotLaw）。"""
    if is_short(item):
        return False
    cfg = serial_cfg(prefs)
    if cfg and lane_of(item) == cfg["lane"]:
        return True
    return bool(cfg) and is_story(item) and bool(rhythm_of(prefs)["story"])



def lit_blocked(x, items):
    """LitGateLaw（video-slate i255）：主原子∪covers 任一文獻態 fail｜ai-fill → 不新排。"""
    lit = {t.get("id"): (t.get("lit") or {}).get("state") for t in items if t.get("section") == "topics"}
    return any(lit.get(t) in ("fail", "ai-fill") for t in [x.get("topic")] + list(x.get("covers") or []) if t)

def plan(items: list[dict], params: dict, prefs: dict, now: datetime, lane: str | None = None) -> list[dict]:
    """回 [{video, lane, publish_on, publishAt, source}]；source＝ledger（已排）｜new（本次算出）。"""
    now = now.astimezone(tzinfo_of(prefs.get("timezone", "+08:00")))
    films = [x for x in items if x.get("section", "slate") == "slate" and x.get("video") and not is_short(x)]
    slate = [x for x in films if (_scheduled(x, prefs, now)[0] or not lit_blocked(x, items))
             and not x.get("publish_hold")]       # PublishHoldLaw（使用者回饋的片不進任何自動排程
    held = {x["video"] for x in slate if O.first_video_block(x, films, prefs.get("channels") or {}, now, {})}
    cfg = serial_cfg(prefs)
    if cfg:                                            # SerialDateLaw：排序號水道＋WeeklyRhythm 故事日；其餘水道不自動排程
        rows = plan_serial(slate, cfg, prefs, now, films)
        rows += plan_story(slate, prefs, now, films, rows, held)
    else:
        booked = _reservations(films, prefs, now)
        occupied = {t for _, t in booked}
        rows = []
        for ln in sorted({lane_of(x) for x in slate}):
            mine = [x for x in slate if lane_of(x) == ln]
            gap = max(1, round(7 / per_week(params, ln, prefs)))
            own_days = {t.date() for x, t in booked if lane_of(x) == ln and t.date() >= now.date()}
            rows += _plan_rhythm(mine, own_days, occupied, prefs, now, gap=gap, held=held)
    rows.sort(key=lambda r: (datetime.fromisoformat(r["publishAt"]), r["lane"]))
    return [r for r in rows if lane in (None, r["lane"])]


def _air_at(x: dict, prefs: dict, planned: dict, now: datetime) -> datetime | None:
    """這部片在 YouTube 的（預定）公開時間：帳本連結最早一筆 ≻ 本次排程 planned ≻ publish_on；都沒有 → None。
    publish_on 已過卻沒有 YouTube 連結＝當天沒發成，不算公開 → None。"""
    ats = _youtube_times(x, prefs)
    if ats:
        return min(ats)
    return _stamp(planned.get(x.get("video")), prefs) or _future_publish_on(x, prefs, now)


def order_blocks(video: str, at: str, items: list[dict], prefs: dict, now: datetime, planned: dict | None = None) -> list[str]:
    """ReleaseOrderLaw：長片公開時間要照同一條發片序（頻道×片種的 release_seq）。
    擋兩種：①前面的片還沒公開、也沒排在 at 之前（暫緩者不算）②後面的片已排在 at 之前、還沒公開。
    無 release_seq、短片、實驗片不適用。planned＝同一批剛排好的 {video: publishAt}。"""
    slate = [x for x in items if x.get("section", "slate") == "slate"]
    tops = {t.get("id"): t for t in items if t.get("section") == "topics"}
    me = next((x for x in slate if x.get("video") == video), None)
    if not me:
        return []
    first = O.first_video_block(me, slate, prefs.get("channels") or {}, now, tops)
    if first:
        return [first]
    if not me.get("release_seq") or is_short(me):
        return []
    ln = O.lane(me, tops)
    if ln is None or ln[1] == "micro":
        return []
    t = _stamp(at, prefs)
    if t is None:
        raise ValueError("讀不出排程時刻：%s" % at)
    seq, out = int(me["release_seq"]), []
    for x in O.long_films(slate + list(tops.values()), ln):
        if x is me or O.parked(x):
            continue
        n, air = int(x["release_seq"]), _air_at(x, prefs, planned or {}, now)
        name = "第 %d 號〈%s〉" % (n, x.get("title_zh") or x.get("video") or x.get("id"))
        if n < seq and not (air and air < t) and x.get("stage") != "published":
            out.append("前面的%s%s" % (name, "排在 %s，比較晚" % air.isoformat() if air else "還沒排程（%s）" % LS.ZH[LS.current(x)[0]]))
        elif n > seq and air and now < air < t:
            out.append("後面的%s已排在 %s，比較早" % (name, air.isoformat()))
    return out


def slot_for(video: str, items: list[dict], params: dict, prefs: dict, now: datetime) -> dict | None:
    me = next((x for x in items if x.get("video") == video), None)
    if not me:
        return None
    return next((r for r in plan(items, params, prefs, now, lane_of(me)) if r["video"] == video), None)
