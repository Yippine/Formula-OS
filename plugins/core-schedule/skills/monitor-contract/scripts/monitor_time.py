"""monitor_time.py — 監看的時間換算（純函式，monitor.py 匯入並原名轉出）：間隔、時刻清單、下一次叫醒。"""
from __future__ import annotations

import datetime as dt
import os
import re

MIN_EVERY_S = int(os.environ.get("MONITOR_MIN_EVERY_S", 30))


def iso(t: dt.datetime) -> str:
    return t.isoformat(timespec="seconds")


def parse_dur(s: str) -> int:
    m = re.fullmatch(r"(\d+)\s*([smhd]?)", s.strip().lower())
    if not m:
        raise ValueError(f"間隔格式錯誤：{s}（例 30s／10m／2h）")
    return int(m.group(1)) * {"s": 1, "m": 60, "h": 3600, "d": 86400}[m.group(2) or "m"]


def parse_at(items: list[str], base: dt.datetime, past_ok: bool = False) -> list[str]:
    """HH:MM（已過取明天）或 ISO 時間 → 排序後的未來 ISO 時點；past_ok＝接手舊窗的鬧鐘，已過的時點照收（掛上後立刻補叫）。"""
    out = []
    for raw in ",".join(items).split(","):
        raw = raw.strip()
        if not raw:
            continue
        if re.fullmatch(r"\d{1,2}:\d{2}", raw):
            h, mi = map(int, raw.split(":"))
            t = base.replace(hour=h, minute=mi, second=0, microsecond=0)
            if t <= base:
                t += dt.timedelta(days=1)
        else:
            t = dt.datetime.fromisoformat(raw)
            t = t.astimezone() if t.tzinfo is None else t
            if t <= base and not past_ok:
                raise ValueError(f"時間已過：{raw}")
        out.append(iso(t))
    if not out:
        raise ValueError("--at 需至少一個時點")
    return sorted(out)


def set_time(e: dict, every: str | None, at: list[str] | None, base: dt.datetime, past_ok: bool = False) -> None:
    if every:
        e.update(kind="every", every_s=max(MIN_EVERY_S, parse_dur(every)), at=[])
    elif at:
        e.update(kind="at", at=parse_at(at, base, past_ok), every_s=None)
    e["anchor"] = iso(base)  # 間隔從這裡起算


def next_fire(e: dict, ref: dt.datetime) -> dt.datetime | None:
    if e["kind"] == "every":
        last = dt.datetime.fromisoformat(e.get("last_fire") or e["anchor"])
        if e.get("last_fire") and e["anchor"] > e["last_fire"]:
            last = dt.datetime.fromisoformat(e["anchor"])
        nxt = last + dt.timedelta(seconds=e["every_s"])
        return nxt if nxt > ref else ref
    floor = e.get("last_fire") or "0001-01-01T00:00:00+00:00"
    for s in e["at"]:
        if dt.datetime.fromisoformat(s) > dt.datetime.fromisoformat(floor):
            return dt.datetime.fromisoformat(s)
    return None
