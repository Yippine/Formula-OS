"""逐件收件帳。除 pending 外，呼叫端持有 .turn-index.lock。

明列來源時只完成列出的件。正式收尾無可解析來源時，完成本窗所有認領。其餘保留認領，同窗不重派，換窗可承接。"""
import json
import re
from pathlib import Path
from uuid import uuid4

import host_seat
from host_seat import same_seat
from fsio import _atomic_write

NAME = ".inbox-claims.json"
REBUILT = "認領帳損壞已重建，unread 可能含做過的件；動手前先對照既有 ai turn"


def load(d, off, repair=False, report=None):
    p = d / NAME
    if p.is_symlink():
        raise RuntimeError("認領檔不可使用符號連結")
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
        if (type(doc["version"]) is not int or doc["version"] != 1 or type(doc["baseline"]) is not int or doc["baseline"] < 0
                or not isinstance(doc["items"], dict)):
            raise ValueError
        for rel, item in doc["items"].items():
            if (type(item["index"]) is not int or item["index"] != index(rel)
                    or item["host"] not in ("claude", "codex", "agy") or item["state"] not in ("claimed", "done")
                    or not all(isinstance(item[k], str) for k in ("ccs", "host", "ts"))):
                raise ValueError
        return doc
    except FileNotFoundError:
        # 已有偏移也可能是舊卡首次升級，保留原基線，不把歷史件全重派。
        doc = dict(version=1, baseline=off, items={})
        if off and repair:
            save(d, doc)
        return doc
    except (KeyError, ValueError, TypeError, RecursionError):
        if not repair:
            if report is not None:
                report["ledger_rebuilt"] = REBUILT
            return None
        p.rename(d / (NAME + ".bad-" + uuid4().hex))
        # 已有帳但不可辨識，無法證明曾完成，優先保住未交付件。
        doc = dict(version=1, baseline=0, items={})
    save(d, doc)
    if report is not None:
        report["ledger_rebuilt"] = REBUILT
    return doc


def _seats(d):
    """目前可結案的座位：開發端與 solo 端。"""
    from sv_notify_state import read_session_fm
    fm = read_session_fm(d)
    return [str(fm[k]) for k in ("develop_ccs", "solo_ccs") if fm.get(k)]


def save(d, doc):
    _atomic_write(d / NAME, json.dumps(doc, ensure_ascii=False, indent=1) + "\n")


def notice(result):
    """要讓使用端看到的收件提示欄。"""
    return {k: result[k] for k in ("ledger_rebuilt", "claimed_left") if k in result}


def marker(d):
    from sv_notify_state import TURN_NAME_RE
    rows = {}
    try:
        lines = (d / "INBOX.marker").read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return rows
    for line in lines:
        rel = line.split("\t")[-1]
        m = TURN_NAME_RE.match(Path(rel).name)
        if m and not m["plain"]:
            rows[rel] = int(m["a"])
    return rows


def unread(d, off, owner, doc, *, merging=False, host=None):
    rows = marker(d)
    items = doc["items"] if doc else {}
    baseline = doc["baseline"] if doc else off
    result = []
    for rel in sorted(rows, key=rows.get):
        item = items.get(rel)
        if item:
            other = owner and not same_seat(item["ccs"], owner, item["host"], host)
            if item["state"] == "claimed" and (rows[rel] > off or merging or other):
                result.append(rel)
        elif rows[rel] > min(off, baseline):
            result.append(rel)
    return result


def pending(d, *, sid=None, through=None):
    """旁觀讀者無帳或壞帳時沿用原 offset 判斷。"""
    from sv_notify_state import inbox_state, read_session_fm
    from sv_turn_store import _card_lock
    from sv_relay import TURN_LOCK_NAME
    if not (d / NAME).is_file():
        return None
    try:
        with _card_lock(d / TURN_LOCK_NAME, timeout=1):
            _, off = inbox_state(d, "develop")
            doc = load(d, off)
            if doc:
                owner = read_session_fm(d).get("develop_ccs")
                if sid and owner and not same_seat(sid, owner):
                    return []
                rels = unread(d, off, owner, doc)   # 旁觀讀取：hook 環境推不出宿主，只比編號
                return rels if through is None else [r for r in rels if index(r) <= through]
    except (OSError, RuntimeError, ValueError):
        pass
    return None


def consume(d, apply, sid, upto=None, *, preview=False, entering=False):
    from sv_notify_state import inbox_state, read_session_fm
    from sv_relay import _tw_now
    owner = str(read_session_fm(d).get("develop_ccs") or "") if (d / "SESSION.md").exists() else ""
    if not entering and upto is None and owner and sid and not same_seat(owner, sid):
        raise RuntimeError("現任開發端為 %s，本窗不可認領" % owner)
    latest, off = inbox_state(d, "develop")
    report = {}
    doc = load(d, off, repair=apply, report=report)
    host = host_seat.resolve()[0]
    rels = unread(d, off, sid if entering else owner, doc, host=host if sid else None)
    new = max(off, latest if upto is None else min(int(upto), latest))
    if apply and not preview:
        # 交棒預推只固定基線，響鈴不能替舊窗認領。
        if upto is None:
            stamp = _tw_now()
            for rel in rels:
                doc["items"][rel] = dict(index=index(rel), state="claimed", ccs=sid or owner, host=host, ts=stamp)
        save(d, doc)
        if new > off:
            _atomic_write(d / ".session-check-offset", "%d\n" % new)
    return dict(report, inbox_max=latest, offset_before=off, offset=new, changed=new != off,
                applied=bool(apply and not preview and new != off), unread=rels if upto is None else [])


def index(rel):
    from sv_notify_state import TURN_NAME_RE
    match = TURN_NAME_RE.match(Path(rel).name)
    if not match:
        raise ValueError("交辦路徑無輪號")
    return int(match["a"])


def _answered(text):
    """只認本輪首行明列的來源，正文引用不算來源。"""
    head = text.lstrip().partition("\n")[0]
    match = re.fullmatch(r"⟨[^⟩]+⟩\s*←\s*(?:turns?|交辦)?\s*([0-9、,，–~ \t-]+)(?:（[^）]*）)?\s*", head)
    if not match:
        return []
    ranges = []
    for part in re.split("[、,，]", match[1]):
        span = re.fullmatch(r"(\d{1,12})(?:\s*[-–~]\s*(\d{1,12}))?", part.strip())
        if not span:
            return []
        start, end = int(span[1]), int(span[2] or span[1])
        if end < start:
            return []
        ranges.append(range(start, end + 1))
    return ranges


def finish(d, sid, *, text="", closing=False, local=None, upto=None):
    from sv_notify_state import inbox_state
    from sv_relay import _tw_now
    answered = _answered(text)
    if local is None and not closing and not answered:
        return {}
    seats = _seats(d)
    if not sid or (seats and not any(same_seat(s, sid) for s in seats)):
        return {}
    _, off = inbox_state(d, "develop")
    if local is None and not off and not (d / NAME).exists():
        return {}
    report = {}
    doc = load(d, off, repair=True, report=report)
    host = host_seat.resolve()[0]
    items = doc["items"]
    for rel, item in items.items():
        if item["state"] != "claimed" or not same_seat(item["ccs"], sid, item["host"], host):
            continue
        if (closing and not answered) or any(item["index"] in span for span in answered):
            item.update(state="done", ts=_tw_now())
        elif closing:
            report.setdefault("claimed_left", []).append(rel)
    for rel in local or ():
        items[rel] = dict(index=index(rel), state="done", ccs=sid, host="codex", ts=_tw_now())
    save(d, doc)
    if upto is not None and upto > off:
        _atomic_write(d / ".session-check-offset", "%d\n" % upto)
    return report


def rollback(d, acs, sid, st, apply, ai_max):
    from sv_notify_state import inbox_state, read_session_fm
    latest, off = inbox_state(d, "develop")
    eo, ea = st.get("enter_offset"), st.get("enter_ai_max")
    out = dict(acs=acs, result="ok", apply=bool(apply))
    owner = read_session_fm(d).get("develop_ccs")
    if (eo is None or ea is None or st.get("produced") or ai_max > ea
            or (owner and not same_seat(owner, sid))):
        return out
    doc = load(d, off)
    items = doc["items"] if doc else {}
    host = host_seat.resolve()[0]
    mine = [r for r, v in items.items() if v["state"] == "claimed" and same_seat(v["ccs"], sid, v["host"], host)]
    if not mine and (off <= eo or (d / NAME).exists()):
        return out
    for rel in mine:
        del items[rel]
    target = min(off, max([eo] + [v["index"] for v in items.values()]))
    if apply:
        if mine:
            save(d, doc)
        if target < off:
            _atomic_write(d / ".session-check-offset", "%d\n" % target)
    return dict(out, result="rolled_back", offset_before=off, offset=target, inbox_max=latest)
