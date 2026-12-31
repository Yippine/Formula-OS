#!/usr/bin/env python3
"""scroll_snooze.py — 「@」稍後再看（SnoozeMark，261111 個人中心）。

符號＝行首「@」（全形「＠」同義；不留相容別名），比照「？」AskMark：
單位內你加的任一行（AI 原文沒有的行）以「@」開頭、且「@」後接空白／行尾／時間詞 → 整塊稍後再看；`@name` 這類提及不算。
塊裡另起一行寫了別的字 → 不延後，照回覆／提問送出（SnoozeSaid，i45）；同一行時間後面的話 → 照舊延後，塊再出現時附在標題下（SnoozeNote）。不算回覆、不算已閱、不轉送；送出時記 state=snoozed＋until，從卷軸拿下；到期後在下一個寫盤時機（/session-reply 或回報到達）重新浮出。
時間寫法：`@ 下午`(今天 13:00，已過則明天)、`@ 中午`(12:00)、`@ 晚上`(19:00)、`@ 早上`／`@ 上午`(09:00)、`@ 明天`(明天 09:00)、
`@ 3h`／`@ 30m`／`@ 2d`（也認「小時／分／天」）、`@ 18:00`（`@下午`、`@3h` 黏著寫也算）；單獨 `@`＝等該卡有新 turn 再出現。
SnoozeNatural：
① 自然語言：`半小時後`／`一個半小時`／`兩小時後`／`三十分鐘`／`十分鐘後`／`過 1 小時`／`後天`／`下週`／`明天下午`／`下午 3 點半`／`晚點`(1h)；
   `今天都不要顯示`／`今天不要`／`今日不顯示`／`今天先不看`＝明天 09:00（TodayOff）；
② `@ 字` 認不出時間 → 不靜默當等新 turn：先藏 1 小時（FALLBACK_S）＋`unparsed=True`，/session-reply 回傳 `snooze_unparsed[]` 請你改寫；
③ 等新 turn 的基準＝標記當下該卡最新 turn（`base`），不是單位自己的 turn 號；中心卡上的子卡回報副本看來源子卡。"""
import datetime
import re
from pathlib import Path

SNOOZE_TAG = "稍後再看"
_CJK_RE = re.compile(r"^[\u4e00-\u9fff]")
MARK_RE = re.compile(r"^\s*(?:>\s*)*[@＠](?P<glue>\s?)\s*(?P<rest>.*)$")
_NUM = r"\d+(?:\.\d+)?|[零〇一二兩三四五六七八九十百半]+"
DELTA_RE = re.compile(r"^(?P<n>%s)\s*(?:個)?\s*(?P<half>半)?\s*(?P<u>hours?|hrs?|h|小時|鐘頭|mins?|minutes?|m|分鐘?|days?|d|天|日|weeks?|w|週|周|禮拜|星期)(?![a-z])" % _NUM, re.I)
CLOCK_RE = re.compile(r"^(?P<h>\d{1,2})\s*[:：]\s*(?P<m>\d{2})")
CLOCK_SHAPE_RE = re.compile(r"^(\d+)\s*[:：]\s*(\d{2,})")
HOUR_RE = re.compile(r"^(?P<h>%s)\s*(?:點|時)\s*(?P<half>半)?(?:\s*(?P<m>%s)\s*分)?" % (_NUM, _NUM))
LEAD_RE = re.compile(r"^(?:大約|大概|約|再過|過|再|等|於|在)\s*")
WORDS = (("明天", None), ("明早", None), ("下午", 13), ("中午", 12), ("晚上", 19), ("今晚", 19), ("早上", 9), ("上午", 9))
PM = {"下午": 12, "晚上": 12, "今晚": 12}   # 「下午 3 點」→ 15:00
DAYS = (("大後天", 3), ("後天", 2), ("明天", 1), ("明日", 1), ("明早", 1), ("今天", 0), ("今日", 0))
SOFT = (("晚點", 3600), ("晚一點", 3600), ("待會", 3600), ("等一下", 1800), ("等等", 1800), ("一會", 1800), ("一下", 1800), ("稍後", 3600), ("later", 3600))
# TodayOff（work.L14）：「今天都不要顯示／今天不要／今日不顯示／今天先不看」＝今天整天不看 → 明天 09:00；句中另有時間詞（「今天不要，下午再說」）不猜，照認不出處理
NOT_TODAY_RE = re.compile(r"^(?:一?整天)?\s*(?:都|就|先|暫時)*\s*(?:不要?|別)\s*(?:再|先)?\s*(?:(?:給我|讓我)?\s*(?:顯示|出現|看)(?:了|到|這個|這件|這塊|它)*)?\s*[。.!！～~]*$")   # 整句就是「不要（顯示／出現／看）」；後面還有別的字（別忘了…、不做會怎樣）→ 不猜
TIME_HINT_RE = re.compile(r"明天|明早|後天|下週|下周|下午|中午|晚上|今晚|早上|上午|晚點|稍後|\d|[一二兩三四五六七八九十半]\s*(?:個|點|小時|分)")
FALLBACK_S = 3600   # 認不出時間的「@ 字」先藏 1 小時，並回報請改寫（SnoozeNatural ②）
_CN = {"零": 0, "〇": 0, "一": 1, "二": 2, "兩": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def _num(t):
    """「30」「三十」「兩」「半」「一百二十」→ float；認不出 → None。"""
    if t is None:
        return None
    try:
        return float(t)
    except ValueError:
        pass
    if t == "半":
        return 0.5
    n, cur = 0, 0
    for ch in t:
        if ch in _CN:
            cur = _CN[ch]
        elif ch == "十":
            n += (cur or 1) * 10
            cur = 0
        elif ch == "百":
            n += (cur or 1) * 100
            cur = 0
        else:
            return None
    return float(n + cur)


def _delta(rest):
    m = DELTA_RE.match(rest)
    if not m:
        return None
    n = _num(m.group("n"))
    if n is None:
        return None
    if m.group("half"):
        n += 0.5
    u = m.group("u").lower()
    if u in ("h", "hr", "hrs", "hour", "hours", "小時", "鐘頭"):
        k = 3600
    elif u in ("d", "day", "days", "天", "日"):
        k = 86400
    elif u in ("w", "week", "weeks", "週", "周", "禮拜", "星期"):
        k = 7 * 86400
    else:
        k = 60
    return datetime.timedelta(seconds=n * k)


def _clock(rest, pm=0):
    """「18:00」「3 點」「三點半」「3 點 15 分」→ (時, 分)｜None。"""
    m = CLOCK_RE.match(rest)
    if m:
        h, mi = int(m.group("h")), int(m.group("m"))
    else:
        m = HOUR_RE.match(rest)
        if not m or _num(m.group("h")) is None:
            return None
        h = int(_num(m.group("h")))
        mi = 30 if m.group("half") else int(_num(m.group("m")) or 0)
    if pm and h < 12:
        h += pm
    return (h, mi) if h < 24 and mi < 60 else None


def invalid_clock(rest):
    """首頁回報用：辨認寫出了時鐘時間，但時或分超出範圍的情況。"""
    rest = LEAD_RE.sub("", rest)
    for words in (DAYS, WORDS):
        prefix = next((w for w, _ in words if rest.startswith(w)), "")
        rest = rest[len(prefix):].lstrip()
    match = CLOCK_SHAPE_RE.match(rest)
    if match:
        hour, minute = (n.lstrip("0") or "0" for n in match.groups())
        return len(hour) > 2 or len(minute) > 2 or int(hour) >= 24 or int(minute) >= 60
    return bool(HOUR_RE.match(rest)) and _clock(rest) is None


def _now(now=None):
    return now or datetime.datetime.now().astimezone()


def _at(now, hour, minute=0):
    t = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return t if t > now else t + datetime.timedelta(days=1)


def parse(rest, now=None):
    """標記後的文字 → {"until": iso|None, "said": 原字, "unparsed": bool}；空字 → until=None＝等該卡有新 turn；
    有字但認不出時間 → unparsed=True（until 由 spec_for 補 FALLBACK_S，並回報請改寫）。"""
    now = _now(now)
    rest = (rest or "").strip()
    until = (_when(rest, now) or _when(LEAD_RE.sub("", rest), now)) if rest else None
    return {"until": until.isoformat(timespec="seconds") if until else None, "said": rest,
            "unparsed": bool(rest) and until is None}


def _when(r, now):
    for w, sec in SOFT:
        if r.lower().startswith(w):
            return now + datetime.timedelta(seconds=sec)
    if r.startswith(("下週", "下周", "下禮拜", "下星期")):
        d = (now + datetime.timedelta(days=7 - now.weekday())).replace(hour=9, minute=0, second=0, microsecond=0)
        return d
    day = None
    for w, k in DAYS:
        if r.startswith(w):
            day, r = k, r[len(w):].lstrip()
            break
    pm = 0
    hour = None
    for w, h in WORDS:
        if r.startswith(w):
            if h is not None:
                hour, pm, r = h, PM.get(w, 0), r[len(w):].lstrip()
            break
    if day is None and (d := _delta(r)):
        return now + d
    hm = _clock(r, pm)
    if hm is None and hour is not None:
        hm = (hour, 0)
    if day is not None:
        base = (now + datetime.timedelta(days=day)).replace(second=0, microsecond=0)
        if hm is None:
            if day == 0:
                if not NOT_TODAY_RE.match(r) or TIME_HINT_RE.search(r):
                    return None
                base += datetime.timedelta(days=1)
            hm = (9, 0)
        t = base.replace(hour=hm[0], minute=hm[1])
        return t if t > now else None
    if hm is not None:
        return _at(now, *hm)
    return None


def mark(lines, machine=()):
    """單位本文的行（你加的、AI 原文沒有的）有「@」標記 → 解析結果；沒有 → None。"""
    mach = {l.strip() for l in machine}
    for l in lines or ():
        if l.strip() in mach:
            continue
        m = MARK_RE.match(l)
        if m and (m.group("glue") or not m.group("rest") or parse(m.group("rest"))["until"]
                  or _CJK_RE.match(m.group("rest"))):   # `@name` 提及不算；黏著中文（`@半小時後`）照算，認不出則回報
            return parse(m.group("rest"))
    return None


def of_entry(entry, body, ledger_dir):
    """scroll_plan 用：卷軸單位本文 → 稍後再看規格｜None。"""
    try:
        import scroll_model as _m
        mach = _m.norm(_m.render_body(entry, ledger_dir)).splitlines()
    except Exception:  # noqa: BLE001
        mach = []
    return mark((body or "").splitlines(), mach)


def _turn_no(path):
    m = re.search(r"/(\d{3,})-[^/]*$", path or "")
    return int(m.group(1)) if m else None


def latest_turn(acs_dir):
    """ACS 目前最新 turn 編號（turns/ 下各子目錄檔名前綴）；讀不到 → None。"""
    best = None
    try:
        for f in Path(acs_dir).joinpath("turns").rglob("*.md"):
            n = _turn_no("/" + f.name)
            if n is not None and (best is None or n > best):
                best = n
    except OSError:
        return None
    return best


def source_dir(entry, ledger_dir):
    """等新 turn 要看的卡：中心卡上的子卡回報副本（`{n}-writer-callback-{子}`）看來源子卡；其餘看單位所屬卡。"""
    root = Path(ledger_dir).parent
    m = re.search(r"-writer-callback-(?P<acs>\d{6}-(?:\d{6}-)?[a-z0-9-]+?)(?:\.plain)?\.md$", entry.get("path") or "")
    if m and (root / m.group("acs")).is_dir():
        return root / m.group("acs")
    try:   # SrcPointerLaw（i28 S8）：中心轉寫單位（`<!-- src -->` 指向子卡）等的是來源子卡的新 turn，不是中心自己（consume 寫的 writer turn）
        src = __import__("scroll_query")._src(entry, ledger_dir)
        if src and src[0] != entry.get("acs") and (root / src[0]).is_dir():
            return root / src[0]
    except Exception:  # noqa: BLE001
        pass
    return root / entry["acs"] if entry.get("acs") else Path(ledger_dir)


def due(entry, ledger_dir, now=None):
    """稍後再看到期 → True：until 已到；或未給時間且該卡已有比標記當下（base）新的 turn；來源卡讀不到 → 標記後 FALLBACK_S 到期。"""
    sp = entry.get("snooze") or {}
    if sp.get("until"):
        try:
            return datetime.datetime.fromisoformat(sp["until"]) <= _now(now)
        except ValueError:
            return True
    base = sp.get("base", sp.get("turn"))   # 舊規格無 base → 退回單位 turn 號（相容）
    if base is None:
        return False
    top = latest_turn(source_dir(entry, ledger_dir))
    if top is None:   # 來源卡讀不到（封存／搬走，I50 T2 缺口①）：自標記起 FALLBACK_S 後到期，不再永遠藏著
        try:
            return (_now(now) - datetime.datetime.fromisoformat(sp["set"])).total_seconds() >= FALLBACK_S
        except (KeyError, TypeError, ValueError):
            return True
    return top > base


def _any(pairs):
    return "|".join(re.escape(w) for w, _ in sorted(pairs, key=lambda x: -len(x[0])))


_CLK = r"(?:\d{1,2}\s*[:：]\s*\d{2}|(?:%s)\s*[點時]\s*半?(?:\s*(?:%s)\s*分)?)" % (_NUM, _NUM)
# 句首那一段時間（與 _when 認得的寫法同範圍）：只剝這一段，後面再出現的時間詞是你的話（「明天 先約下午」）
_HEAD_RE = re.compile(r"^(?:%s)?(?:%s(?:之?後|\s*later)?|下(?:週|周|禮拜|星期)[一二三四五六日天]?\s*(?:%s)?\s*%s?|(?:%s)\s*(?:%s)?\s*%s?|(?:%s)\s*%s?|%s|(?:%s)(?:點|兒)?)" % (
    LEAD_RE.pattern[1:], re.sub(r"\?P<\w+>", "", DELTA_RE.pattern[1:]).replace("(h", "(?:h", 1), _any(WORDS), _CLK,
    _any(DAYS), _any(WORDS), _CLK, _any(WORDS), _CLK, _CLK, _any(SOFT)), re.I)
# 時間之後整句就是「再顯示／先不要顯示／再看／再提醒我」這類固定說法才不算你的話；表情符號、問號都算
_ONLY_SHOW_RE = re.compile(r"^(?:以後|之後|左右|整天)?\s*(?:再|(?:都|先|就|再|暫時)*\s*(?:(?:不要|不|別)?\s*再?\s*(?:給我|讓我)?\s*(?:顯示|出現|浮出|浮現|看)|提醒我?)\s*吧?)?\s*[，,。.、！!～~]*$")


def extra(said):
    """SnoozeNote：「@ 明天 先跟小王確認」時間以外還有你寫的話 → 整句原字；只有時間或「再顯示」這類字 → ""。寧可多留不可漏。"""
    said = (said or "").strip()
    m = _HEAD_RE.match(said)
    rest = said[m.end():].strip() if m else said
    if _ONLY_SHOW_RE.match(rest) or (said.startswith(("今天", "今日")) and NOT_TODAY_RE.match(said[2:].strip())):
        return ""
    return said


def keep_note(entry):
    """到期喚醒、你點名叫回時：把延後那行的話移到 entry["snooze_note"]（依序累加、不重複），塊再出現時由 with_note 畫出。"""
    t = extra((entry.get("snooze") or {}).get("said"))
    if t and t not in (entry.get("snooze_note") or []):
        entry["snooze_note"] = (entry.get("snooze_note") or []) + [t]


def note_lines(entry):
    return ["⏰ 你延後時寫的：@ %s" % t for t in entry.get("snooze_note") or []]


def with_note(entry, body):
    """render_body 用：標題下加「⏰ 你延後時寫的：…」。是機器畫的行，比對時不會再當成你新寫的字送一次。"""
    notes = note_lines(entry)
    if not notes or not (body or "").strip():
        return body
    ls = body.lstrip("\n").split("\n")
    n = 1 if re.match(r"\s*#{1,6}\s", ls[0]) else 0
    return "\n".join(ls[:n] + notes + [""] + ls[n:])


def noted(snz):
    """/session-reply 回報用：延後那行另外寫的話 → {uid: 原字}（沒送出，塊再出現時附上）。"""
    return {u: t for u, sp in (snz or {}).items() if (t := extra(sp.get("said")))}


_SEEN_ONLY = ("閱", "已閱")   # 「@」塊裡只另寫這些或「隱藏」＝沒有要轉達的話，照舊延後


def _flat(line):
    """逐行比對用：編輯器重排（表格補齊欄寬、行尾反斜線、** 改成 __）不算你改字。"""
    k = __import__("scroll_parse")._marks_off(line.strip().rstrip("\\"))
    return k.replace("__", "") or line.strip()


def other_words(entry, body, ledger_dir):
    """SnoozeSaid（i45）：「@」塊裡你另起一行寫的字（? 提問、> 引用、@某人、一般文字）→ [行]；只有時間標記 → []。
    機器畫的行用兩道篩（現行渲染、送出時的逐行比對 user_said），版本差的機器行不算你的字；比不出來時只用第一道，寧可多送不可漏。"""
    import scroll_model as _m
    import scroll_parse as _pa
    try:
        mach = {_flat(l) for l in _m.norm(_m.render_body(entry, ledger_dir)).splitlines()}
    except Exception:  # noqa: BLE001
        mach = set()
    exact, more = __import__("scroll_said").copied(entry, body, ledger_dir)   # 照抄原文當答案，也是你的字
    mine = [l for l in exact if not _pa.LAYOUT_SKIP_RE.match(l)] if exact is not None else [l.strip() for l in (body or "").splitlines()
            if l.strip() and (_flat(l) not in mach or more[_pa._marks_off(l)]) and not _pa.LAYOUT_SKIP_RE.match(l.strip())]
    taken = (of_entry(entry, body, ledger_dir) or {}).get("said")   # 只略過延後時真的會採用的那一行；原文折行折出「@…」時，你帶附言的「@」行不可跟著丟
    first = next((i for i, l in enumerate(mine) if mark([l])), None)
    first = first if first is not None and mark([mine[first]])["said"] == taken else None   # 你的第一個「@」不是被採用的那行（採用的是原文碎片）→ 一行都不略過
    mine = [l for i, l in enumerate(mine) if i != first and not ((sp := mark([l])) and not sp["unparsed"] and not extra(sp["said"]))]
    if not [l for l in mine if l not in _SEEN_ONLY and l not in _m.HIDE]:
        return []
    if exact is not None:   # 其餘的行剛好拼回原文：這些就是你的字，不必再篩
        return mine
    said = _pa.user_said(entry, body, ledger_dir)
    return mine if said is None else [l for l in mine if l in {x.strip() for x in said.splitlines()}]


def take(entry, body, ledger_dir, asked, out, off=None):
    """plan_consume 用：單位帶「@」標記（且不是等答塊、待批）→ 記進 out[uid] 並回 True（不算回覆／已閱）。
    SnoozeSaid（i45）：塊裡另有你寫的字 → 不延後（記進 off[uid]），整段照回覆／提問送出：「@」是「不改也不回」，你說了話就以話為準。"""
    if entry.get("uid") in (asked or {}) or entry.get("group") == "待批":
        return False
    sp = of_entry(entry, body, ledger_dir)
    if sp is None:
        return False
    if other_words(entry, body, ledger_dir):
        if off is not None:
            off[entry["uid"]] = sp["said"]
        return False
    out[entry["uid"]] = spec_for(entry, sp, ledger_dir)
    return True


def spec_for(entry, said, ledger_dir=None):
    """送出時寫進 entry["snooze"] 的規格：until（認不出時間 → 先藏 FALLBACK_S、unparsed=True）；
    base＝標記當下來源卡最新 turn，供「等新 turn」判斷（單獨 @）。"""
    now = _now()
    until = said.get("until")
    if said.get("unparsed") and not until:
        until = (now + datetime.timedelta(seconds=FALLBACK_S)).isoformat(timespec="seconds")
    base = latest_turn(source_dir(entry, ledger_dir)) if ledger_dir and not until else None
    spec = {"until": until, "said": said.get("said"), "turn": _turn_no(entry.get("path")),
            "set": now.isoformat(timespec="seconds")}
    if base is not None:
        spec["base"] = base
    if said.get("unparsed"):
        spec["unparsed"] = True
    return spec


def unparsed(snz, *, home=False):
    """/session-reply 回報用：認不出時間的稍後再看 → [{uid, said, until, ask}]（請你改寫）。"""
    reports = []
    for uid, spec in (snz or {}).items():
        if not spec.get("unparsed"):
            continue
        said, until = spec.get("said"), spec.get("until")
        stamp = until or ""
        delay = f"依預設延後到 {stamp[:16].replace('T', ' ')}" if home else f"先藏 1 小時（到 {stamp[11:16]}）"
        reports.append(dict(uid=uid, said=said, until=until,
                            ask=f"「@ {said}」沒認出時間，{delay}；要別的時間請改寫成 @ 30m／@ 半小時後／@ 下午 3 點／@ 明天"))
    return reports


def sent_view(plan):
    """/session-reply 回傳的延後欄位：延後了哪些、哪些改為不延後、附著的話、認不出的時間。"""
    snz = plan.get("snooze") or {}
    return {"snoozed": snz, "snooze_off": plan.get("snooze_off") or {}, "snooze_note": noted(snz), "snooze_unparsed": unparsed(snz)}
