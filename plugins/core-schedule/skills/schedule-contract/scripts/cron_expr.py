#!/usr/bin/env python3
"""cron_expr.py — schedule 的 cron 字串解析與平台翻譯（零第三方依賴）。

cron 字串＝schedule 每筆排程 `cron:` 欄位的「時間輸入格式」（POSIX 五欄）：
    分 時 日 月 週   例："0 */2 * * *"、"35 6 * * *"、"0 7-23/2 * * 1-5"
翻譯目標：
  * systemd OnCalendar（逐欄展開成逗號清單，避開 a..b/c 方言差異）
  * Windows Task Scheduler 觸發時刻集（每日／每週的固定時刻清單）
不支援（validate 直接報錯，不默默近似）：@reboot 等巨集以外的非標準語法、
L/W/#/?（Quartz 方言）、日與週同時受限（cron 為 OR 語意，systemd／Windows 皆為 AND）。
"""
import re
from datetime import timedelta

FIELDS = (  # name, lo, hi
    ("minute", 0, 59),
    ("hour", 0, 23),
    ("dom", 1, 31),
    ("month", 1, 12),
    ("dow", 0, 7),  # 0 與 7 皆為週日
)
MACROS = {
    "@hourly": "0 * * * *",
    "@daily": "0 0 * * *",
    "@midnight": "0 0 * * *",
    "@weekly": "0 0 * * 0",
    "@monthly": "0 0 1 * *",
    "@yearly": "0 0 1 1 *",
    "@annually": "0 0 1 1 *",
}
MON = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
DOW = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]
SYSTEMD_DOW = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
MAX_WINDOWS_TRIGGERS = 48


class CronError(ValueError):
    pass


def _name_to_num(tok, idx):
    tok = tok.lower()
    if idx == 3 and tok in MON:
        return str(MON.index(tok) + 1)
    if idx == 4 and tok in DOW:
        return str(DOW.index(tok))
    return tok


def _parse_field(text, idx):
    name, lo, hi = FIELDS[idx]
    if re.search(r"[LW#?]", text):
        raise CronError(f"{name} 欄含 Quartz 方言（L/W/#/?），schedule 只收 POSIX 五欄")
    values = set()
    for part in text.split(","):
        step = 1
        if "/" in part:
            part, s = part.split("/", 1)
            if not s.isdigit() or int(s) == 0:
                raise CronError(f"{name} 欄步長不合法：/{s}")
            step = int(s)
        if part == "*":
            a, b = lo, hi
        elif "-" in part:
            x, y = (_name_to_num(t, idx) for t in part.split("-", 1))
            if not (x.isdigit() and y.isdigit()):
                raise CronError(f"{name} 欄範圍不合法：{part}")
            a, b = int(x), int(y)
        else:
            x = _name_to_num(part, idx)
            if not x.isdigit():
                raise CronError(f"{name} 欄值不合法：{part}")
            a = int(x)
            b = hi if step > 1 else a
        if not (lo <= a <= hi and lo <= b <= hi and a <= b):
            raise CronError(f"{name} 欄超出範圍 {lo}-{hi}：{part}")
        values.update(range(a, b + 1, step))
    if idx == 4 and 7 in values:
        values.discard(7)
        values.add(0)
    return sorted(values)


def parse(expr):
    """回傳 dict：raw、fields{name: [values]}、restricted{name: bool}。"""
    if not isinstance(expr, str) or not expr.strip():
        raise CronError("cron 必須是非空字串（YAML 內請加引號，* 開頭未加引號會被當成 alias）")
    raw = expr.strip()
    norm = MACROS.get(raw.lower(), raw)
    if norm.startswith("@"):
        raise CronError(f"不支援的巨集：{raw}（@reboot 屬事件觸發，請改 trigger.on_boot）")
    parts = norm.split()
    if len(parts) != 5:
        raise CronError(f"cron 需五欄（分 時 日 月 週），收到 {len(parts)} 欄：{raw}")
    fields, restricted = {}, {}
    for i, p in enumerate(parts):
        name = FIELDS[i][0]
        fields[name] = _parse_field(p, i)
        restricted[name] = p != "*"
    if restricted["dom"] and restricted["dow"]:
        raise CronError("日與週同時受限：cron 為 OR 語意，systemd／Windows 為 AND，拆成兩筆排程")
    return {"raw": raw, "norm": norm, "fields": fields, "restricted": restricted}


def daily_times(c):
    """一天內的觸發時刻 ['07:00', ...]（不含日／月／週篩選）。"""
    return [f"{h:02d}:{m:02d}" for h in c["fields"]["hour"] for m in c["fields"]["minute"]]


def to_systemd_oncalendar(c):
    f, r = c["fields"], c["restricted"]
    dow = ",".join(SYSTEMD_DOW[d] for d in f["dow"]) + " " if r["dow"] else ""
    month = ",".join(f"{v:02d}" for v in f["month"]) if r["month"] else "*"
    dom = ",".join(f"{v:02d}" for v in f["dom"]) if r["dom"] else "*"
    hour = ",".join(f"{v:02d}" for v in f["hour"]) if r["hour"] else "*"
    minute = ",".join(f"{v:02d}" for v in f["minute"]) if r["minute"] else "*"
    return f"{dow}*-{month}-{dom} {hour}:{minute}:00"


def to_windows_triggers(c):
    """Windows 觸發翻譯：固定時刻清單（每時刻一個 CalendarTrigger），不用 Repetition。

    理由（261028 心跳排查實證）：Daily+Repetition 觸發若首發時刻機器睡著，當天整段
    repetition 全部消失；拆成獨立時刻觸發則每個時刻各自獨立，漏一次只丟一次。
    """
    r = c["restricted"]
    if r["dom"] or r["month"]:
        raise CronError("Windows 轉譯目前只支援每日／每週（日、月欄需為 *）")
    times = daily_times(c)
    if len(times) > MAX_WINDOWS_TRIGGERS:
        raise CronError(f"Windows 觸發數 {len(times)} > {MAX_WINDOWS_TRIGGERS}，請改用 every:（Repetition）")
    days = [DOW[d] for d in c["fields"]["dow"]] if r["dow"] else []
    return {"kind": "weekly" if days else "daily", "days": days, "times": times}


def _matches_day(c, d):
    f, r = c["fields"], c["restricted"]
    if r["month"] and d.month not in f["month"]:
        return False
    if r["dom"] and d.day not in f["dom"]:
        return False
    return not r["dow"] or (d.weekday() + 1) % 7 in f["dow"]


def _fire_search(c, now, step):
    """由 now 往 step（-1 前／+1 後）找最近一個應觸發時刻；保留 now 的 tzinfo。找不到（366 天內）→ None。"""
    base = now.replace(second=0, microsecond=0)
    times = [(h, m) for h in c["fields"]["hour"] for m in c["fields"]["minute"]]
    for off in range(367):
        d = base + timedelta(days=step * off)
        if not _matches_day(c, d):
            continue
        for h, m in sorted(times, reverse=step < 0):
            t = d.replace(hour=h, minute=m)
            if (step < 0 and t <= now) or (step > 0 and t > now):
                return t
    return None


def prev_fire(c, now):
    """上一次應觸發時刻（≤ now）。"""
    return _fire_search(c, now, -1)


def next_fire(c, now):
    """下一次應觸發時刻（> now）。"""
    return _fire_search(c, now, 1)


def main():
    import argparse
    import json

    ap = argparse.ArgumentParser(description="cron 字串 → systemd OnCalendar／Windows 觸發翻譯（自測用）")
    ap.add_argument("expr", nargs="+")
    ap.add_argument("--json", action="store_true", help="輸出 JSON（預設即 JSON Lines）")
    for e in ap.parse_args().expr:
        try:
            c = parse(e)
            out = {"cron": e, "systemd": to_systemd_oncalendar(c)}
            try:
                out["windows"] = to_windows_triggers(c)
            except CronError as err:
                out["windows_error"] = str(err)
        except CronError as err:
            out = {"cron": e, "error": str(err)}
        print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
