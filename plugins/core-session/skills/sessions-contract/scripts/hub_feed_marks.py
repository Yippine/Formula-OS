"""首頁與搜尋頁的行首符號。延後只存於首頁底稿，搜尋不過濾。"""
import datetime as dt
import re

import scroll_snooze as sn
from hub_feed_asks import question

WEEKDAY_RE = re.compile(r"(下)?(?:個)?(?:週|周|星期|禮拜)([一二三四五六日天])(?![次個直些])")
VERY_RE = re.compile("(?<![點一二三四五六七八九])十分(?!鐘|鍾|後|之後|$)")   # 「十分忙」是很忙
HALF_DAY = ("凌晨", "早", "上午", "中午", "下午", "晚", "明", "後天")
EXPIRE_RE = re.compile(r"^[%％](?:$|\s|[\u4e00-\u9fff])")


def when(text, now, *, check_clock=False):
    """首頁專用：多認星期幾；「3 點」沒說上下午就取最近的一個。其餘照舊解析。"""
    text, said = VERY_RE.sub("很", text), text
    day = WEEKDAY_RE.search(text)
    if check_clock and sn.invalid_clock(text[day.end():].strip() if day else text):
        # 時分看不懂：有寫哪一天就保留那天（照舊解析），沒寫才交給預設。
        dated = day or text.startswith(("今晚", "明早") + tuple(w for w, _ in sn.DAYS))
        until = when(said, now)["until"] if dated else None
        return dict(until=until, said=said, unparsed=True, invalid_clock=True)
    if day:
        ahead = "一二三四五六日天".index(day[2])
        ahead = min(ahead, 6) - now.weekday() + (7 if day[1] else 0)
        eve = now + dt.timedelta(days=(ahead if ahead > 0 else ahead + 7) - 1)
        rest = text[day.end():].strip()
        return dict(next(x for x in (sn.parse("明天" + rest, eve), sn.parse("明天", eve)) if x["until"]), said=said)
    spec = dict(sn.parse(text, now), said=said)
    if spec["until"] and re.search(r"點(?!心)", text) and not any(w in text for w in HALF_DAY):
        due = dt.datetime.fromisoformat(spec["until"])
        if due.hour < 12 and due - dt.timedelta(hours=12) > now:
            spec["until"] = (due - dt.timedelta(hours=12)).isoformat(timespec="seconds")
    return spec


def classify(words, now, directory, seg):
    lines = [x.strip() for x in words if x.strip()]
    if len(lines) == 1 and lines[0].startswith(("@", "＠")) and sn.mark(lines):
        spec = when(lines[0][1:].strip(), now, check_clock=True)
        if spec["unparsed"]:
            why = spec["said"]
            invalid = spec.pop("invalid_clock", False)
            # 時間詞可以在理由後面；仍由舊解析器決定時間。
            if not invalid:
                for i in range(1, len(why)):
                    timed = when(why[i:], now, check_clock=True)
                    if timed["until"] or timed.get("invalid_clock"):
                        invalid = timed.get("invalid_clock", False)
                        spec.update(until=timed["until"], unparsed=invalid)
                        break
            if not spec["until"]:
                days = 3 if any(w in why for w in ("不重要", "不急", "不趕", "有空再", "之後再說", "改天")) else 1
                due = (now + dt.timedelta(days=days)).replace(hour=9, minute=0, second=0, microsecond=0)
                spec.update(why=why, until=due.isoformat(timespec="seconds"), unparsed=invalid)
        if not spec["until"]:
            spec["base"] = sn.latest_turn(directory) or 0
        return dict(spec, seg=seg)
    expiry = [bool(EXPIRE_RE.match(x)) for x in lines]
    if any(expiry):
        return "expired" if all(expiry) else "expired_sent"
    if any(map(question, lines)):
        return "asked"


def message(words, mark):
    if mark == "asked":
        return ["（這一段是提問）", *words]
    if mark == "expired_sent":
        return ["（使用者標為已過期，另外寫了這些）", *words]
    return words


def hidden(f, bk, segments):
    dirs = {d["acs"]: d["dir"] for d in f.dirs}
    active = bk.get("snoozed", {})
    for u, spec in list(active.items()):
        directory = dirs.get(u.split("#")[0])
        if spec["until"]:
            due = dt.datetime.fromisoformat(spec["until"]) <= f.now
        else:
            due = directory and (sn.latest_turn(directory) or 0) > spec["base"]
        if due or segments.get(u, spec["seg"]) != spec["seg"]:
            del active[u]
    return {(u, spec["seg"]) for u, spec in active.items()}
