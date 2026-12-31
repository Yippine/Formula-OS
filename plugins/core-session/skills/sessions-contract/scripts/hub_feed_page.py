"""首頁與搜尋頁的排版、底稿辨識與逐段比對。底稿編號只存於 book。"""
import collections
import datetime as dt
import difflib
import hashlib
import re
from operator import itemgetter
from urllib.parse import quote

STAMP_RE = re.compile(r"[ \t]*<!-- feed:([0-9a-f]{12}) -->")
HEAD_RE = re.compile(r"^## (?:([^｜\s]+?)#([^｜]+)｜|([^｜\s]+)｜\[([^\]]+)\](?:\(.*?\))?｜)")
ACK = {"閱", "已閱"}
SEP = ["", "---", ""]
TIME_RE = re.compile(r"^> \d\d/\d\d \d\d:\d\d:\d\d 更新，")   # 待看數那行的產出時間：給人看，也是這一版的識別


def uid(line):
    m = HEAD_RE.match(line)
    if m:
        return "%s#%s" % (m.group(1, 2) if m[1] else m.group(3, 4))


def text_of(lines):
    return "\n".join(lines) + "\n"


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def heading(key, link, caption):
    acs, iid = key.split("#", 1)
    return "## %s｜[%s](%s)｜%s" % (acs, iid, quote(link, safe="/:-._~"), caption)


def build(name, title, blocks, summary, n=0, **extra):
    head = ["# " + title, "", *summary]
    body = head + [x for b in blocks for x in SEP + b[2]]
    text = text_of(body)
    stamp = digest(f"{name}@{n}\n{text}\n{[b[3:] for b in blocks]}")[:12]
    page = dict(stamp=stamp, head=head, blocks=[list(b) for b in blocks], held=[], gone=[], sent={}, generated=digest(text))
    page.update(extra)
    return page, text


def stamp_of(text):
    """檔上待看數那行的產出時間｜None（被刪或改掉：只能照內容猜是哪一版）。"""
    return next((m[0] for m in map(TIME_RE.match, text.splitlines()) if m), None)


def unsure(page, text):
    """分不出使用者看的是哪一版的塊。待看數那行不在 → 全部；在 → 之前重產時就記下的那幾塊。"""
    if STAMP_RE.search(text) or stamp_of(text):
        return set(page.get("unsure", []))
    return {b[0] for b in page["blocks"] + page["held"]}


def dated(summary, pages, now):
    """待看數那行加上產出時間；和保留中的底稿撞同一秒就往後挪，一版一個時間。"""
    used = {stamp_of(text_of(p["head"])) for p in pages}
    while True:
        t = now.strftime("> %m/%d %H:%M:%S 更新，")
        if t not in used:
            return [t + summary[0].removeprefix("> "), *summary[1:]]
        now += dt.timedelta(seconds=1)


def _machine(page):
    lines = page["head"] + page.get("foot", [])
    return _count(lines + [x for b in page["blocks"] + page["held"] for x in b[2]])


def page_for(pages, text):
    mark = STAMP_RE.search(text.partition("\n")[0])
    if mark:
        return next((p for p in pages if p["stamp"] == mark[1]), None)
    dated = stamp_of(text)
    if dated:
        return next((p for p in pages if stamp_of(text_of(p["head"])) == dated), None)
    key = digest(text)
    for p in pages:
        if key == p.get("generated") or key in p.get("submitted", []):
            return p
    lines = _count(text.removeprefix("\ufeff").splitlines())
    ids = {uid(x) for x in lines} - {None}
    if not any(p["head"][0] in lines or any(b[0] in ids for b in p["blocks"] + p["held"]) for p in pages):
        return None
    latest = _machine(pages[0])
    extra = lines.keys() - latest.keys()
    if not extra or not any(extra.intersection(_machine(p)) for p in pages[1:]):
        return pages[0]

    def distance(p):
        base = _machine(p)
        return sum((base - lines).values()) + sum((lines - base).values())
    return min(pages, key=distance)


def _trim(run, line=lambda x: x):
    a, b = 0, len(run)
    while a < b and not line(run[a]).strip():
        a += 1
    while b > a and not line(run[b - 1]).strip():
        b -= 1
    return run[a:b]


def _added(base, cur):
    """先抵掉完全相同的行；剩下的行保留位置，若是機器行接字只取接上的字。"""
    left = _count(base)
    same = {i for i, x in enumerate(cur) if _take(left, x)}
    out, run = [], []
    for i, x in enumerate(cur):
        if i in same:
            out.extend(_trim(run, itemgetter(1)))
            run = []
        else:
            prefix = max((s for s, n in left.items() if n and s != ">" and x.startswith(s)), key=len, default="")
            if prefix:
                left[prefix] -= 1
                x = x[len(prefix):].lstrip()
            run.append((i, x))
    return out + _trim(run, itemgetter(1))


def rewritten(lines, words):
    """改寫的機器句照送，但不能據此裁決。"""
    for w in words:
        for x in lines:
            a, b = w.strip(), x.strip()
            if a and b and min(len(a), len(b)) * 2 >= max(len(a), len(b)):
                if difflib.SequenceMatcher(None, a, b).ratio() >= 0.7:
                    return True
    return False


def _summary(page):
    return page.get("foot") or page["head"][2:]


def _is_count(line, summary):
    """這行是不是待看數那行：數字可變、時間可缺一段；夾了任何別的字就不是，照使用者的話送。"""
    body = re.sub(r"\d+", r"\\d+", re.escape(TIME_RE.sub("> ", summary).removeprefix("> ").rstrip()))
    return re.fullmatch(r"\s*>?[\s\d/:]*(?:更新)?，?\s*" + body + r"\s*", line) is not None


def _split(page, text):
    blocks = {b[0]: b for b in page["blocks"] + page["held"]}
    sec, at, rule = {"head": []}, "head", None
    machine = {x.rstrip() for b in blocks.values() for x in b[2] if x.strip()}
    summary = _summary(page)
    for i, x in enumerate(text.splitlines()):
        if i == 0:
            x = STAMP_RE.sub("", x.removeprefix("\ufeff"))
        if x.strip() == "---":
            rule = len(sec.get(at, []))
            continue
        k = uid(x)
        if k in blocks:
            above = [] if at == "head" or rule is None else sec[at][rule:]   # 寫在分隔線與標題之間＝寫給下面這一塊
            if any(y.strip() for y in above) and not machine.intersection(y.rstrip() for y in above):
                del sec[at][rule:]
            else:
                above = []
            at, rule = k, None
            sec.setdefault(at, []).extend([blocks[k][2][0], *above])
            continue
        elif summary and _is_count(x, summary[0]) and not (at in blocks and x.rstrip() in (y.rstrip() for y in blocks[at][2])):   # 白話自己引用的同一句不搬
            if page.get("foot"):
                at = "foot"
            sec.setdefault("foot" if page.get("foot") else "head", []).append(summary[0])   # 時間被改掉一段、整行搬到別塊，都還是機器行
            continue
        sec.setdefault(at, []).append(x)
    return sec


def _held(blocks, sec):
    """遺失標題時，連與其他塊共用的白話也按出現次數比對。"""
    held, host = {}, set()
    for k, lines in sec.items():
        spare = _count(lines) - _count(blocks[k][2] if k in blocks else [])
        if any(uid(x) and uid(x) != k for x in spare):
            host.add(k)
        for u, b in blocks.items():
            if u not in sec and spare.keys() & _count(b[2][1:]).keys():
                held[u] = b
                host.add(k)
    return held, host


def _extended(page, pages, text, fresh):
    """同版面舊檔追加文字：去掉追加的行後，必須逐字吻合送出時全文。"""
    for old in pages:
        if old is page or old.get("generated") != page.get("generated") or not old.get("submitted"):
            continue
        for k, sent in old["sent"].items():
            words = fresh.get(k, [])
            if sent and len(words) > len(sent) and words[:len(sent)] == sent:
                tail = text_of(words[len(sent):])
                if text.count(tail) == 1 and digest(text.replace(tail, "")) in old["submitted"]:
                    return old["sent"]
    return {}


def _cut(blocks, sec, text):
    """檔案斷在一行中間（沒有換行、後面的塊都不見）→ 有機器半行的塊｜head｜None。"""
    order, last = list(blocks), next((k for k in reversed(sec) if k in blocks), None)
    at = order.index(last) + 1 if last else 0
    if text.endswith("\n") or any(u in sec for u in order[at:]):
        return None
    base = [x.rstrip() for x in (blocks[last][2] if last else []) if x.strip()]
    cur = [x.rstrip() for x in sec[last or "head"] if x.strip()]
    tail = [blocks[u][2][0] for u in order[at:][:1]]   # 也可能斷在下一塊的標題中間
    if not last:
        return "head" if cur and tail and tail[0].startswith(cur[-1]) and cur[-1].startswith("#") and len(cur) > 1 else None
    base += tail
    n = len(cur) - 1   # 前面的機器行要原封不動，才是截斷；砍掉內文寫短回覆的不算
    if not 0 < n < len(base) or cur[:n] != base[:n] or cur[n] == base[n]:
        return None
    return last if base[n].startswith(cur[n]) or cur[n] in ("-", "--") else None


def diff(page, text, pages=()):
    blocks = {b[0]: b for b in page["blocks"] + page["held"]}
    sec = _split(page, text)
    held, host = _held(blocks, sec)
    said, positions, added = {}, {}, {}
    for k, lines in sec.items():
        base = blocks[k][2] if k in blocks else page[k]
        added[k] = _added(base, lines)
    cut = _cut(blocks, sec, text)
    if cut:
        added[cut] = added[cut][:-1]
    fresh = {k: [line for _, line in rows] for k, rows in added.items()}
    prior = _extended(page, pages, text, fresh)
    for k in sec:
        unsent = _unsent(added[k], prior.get(k, []) + page["sent"].get(k, []))
        if unsent:
            positions[k], said[k] = map(list, zip(*unsent))
    gone = [list(g) for g in page["gone"] if g[0] not in sec]
    summary = _summary(page)
    if page["head"][0] in _count(sec["head"]) and summary and summary[0] in sec.get("foot", sec["head"]):
        last = next((k for k in reversed(sec) if k in blocks), None)
        last_present = next((u for u in reversed(blocks) if u in sec), None)
        for u, b in blocks.items():
            if u not in sec or u in host or fresh[u] or u == cut:
                continue
            if u == last == last_present and u != next(reversed(blocks)):   # 檔尾只剩標題，後面還有塊沒存到
                continue
            if not any(x.strip() for x in sec[u][1:]):
                gone.append(b[:2])
    lost = [u for u in blocks if u not in sec and u not in held]
    return dict(said=said, positions=positions, raw=sec, held=held, host=host, gone=gone, lost=lost, fresh=fresh)


def note_sent(page, words):
    for k, lines in words.items():
        page["sent"].setdefault(k, []).extend(lines)


def common(a, b):
    left = _count(b)
    return [x for x in a if _take(left, x)]


def _count(lines):
    return collections.Counter(x.rstrip() for x in lines if x.strip() not in ("", "---"))


def _take(left, x):
    x = x.rstrip()
    if not left[x]:
        return False
    left[x] -= 1
    return True


def _unsent(rows, sent):
    left = _count(sent)
    return _trim([(i, line) for i, line in rows if not _take(left, line)], itemgetter(1))


def _upgrade(b):
    """舊塊仍有未送的字時，沿用當時的標題和白話，避免誤認成現在的版本。"""
    import hub_feed_src as src
    lines = b[2]
    link = lines[-4].partition("](")[2].removesuffix(")")
    kind, sep, title = lines[0].partition("｜")[2].partition("：")
    head = heading(b[0], link, kind + sep + src.display(title))
    return [b[0], b[1], [head, ""] + src.readable(lines[2:-5])]


def weave(page, text, new, name, title, summary, gone=(), n=0, pages=(), edits=None):
    """保留有未送文字的原塊與底稿，分隔線統一重建。"""
    d = edits if edits is not None else diff(page, text, pages) if page and text and text.strip() else None
    if d is None:
        return build(name, title, new, summary, n, gone=[list(g) for g in gone])
    keep = [(i, b) for i, b in enumerate(page["blocks"] + page["held"]) if b[0] in d["said"] or b[0] in d["host"]]
    blocks, raw = list(new), {}
    sent = {k: list(v) for k, v in page["sent"].items() if k in d["held"]}
    for i, b in keep:
        u = b[0]
        if page.get("foot") and u not in d["host"] and b[2][-2:] == ["---", ""]:
            b = _upgrade(b)
            raw[u] = b[2] + [""] + d["said"][u]
        else:
            raw[u] = _trim(d["raw"][u])
            if u in page["sent"]:
                sent[u] = list(page["sent"][u])
        blocks.insert(i, b)
    out, _ = build(name, title, blocks, summary, n, held=list(d["held"].values()), gone=[list(g) for g in gone], sent=sent)
    lines = out["head"] + d["said"].get("head", []) + d["said"].get("foot", [])
    for b in out["blocks"]:
        lines += SEP + raw.get(b[0], b[2])
    txt = text_of(lines)
    stay = {b[0] for _i, b in keep} | set(d["held"]) | {g[0] for g in gone}
    out["unsure"] = sorted(stay & unsure(page, text))   # 不知道你看的是哪一版的塊：重產蓋上新時間之後仍要記得
    out["generated"] = digest(txt)
    return out, txt
