#!/usr/bin/env python3
"""hub_feed.py — hub 卷軸新架構 A 段：同步帳、產首頁檔與搜尋檔、送出（i68；CLI 掛在 hub_ledgers.py）。

定義：TASKLIST（事實）→ hub-scroll.json 的 task 段（看過沒、出現幾天）→ SCROLL-HOME.md｜SCROLL-SEARCH.md；兩檔可刪、可重建、互不覆蓋。
規則：寫入類預設乾跑，--apply 才寫；型別還沒有 scope=task 就整個拒絕，不寫一半；檔上找不到底稿的字一律不覆蓋；原話逐字、同一段只送一次。
架構：hub_feed_rules（入退）＋hub_feed_rank（排序）＋hub_feed_page（版面與比對）＋hub_feed_src（來源）；底稿放 `.scroll-feed-{home|find}.json`，鎖 `.scroll-feed.lock`。
  與舊卷軸引擎（scroll_*）互不讀寫。設計正本＝.ai-core/tasks/260101-demo-ef35c4/references/i68-hub-feed-design.formula.md。test=tests/test_hub_feed.py
流程：load → sync → merged → pending → 排序挑塊 → weave（保留未送的字）→ 寫底稿 → 寫檔；reply＝diff → 逐卡〔記準備送出 → 寫 writer turn → 記已送〕→ 記看過 → 重產；中斷後下次開頭用識別碼認回。
"""
import contextlib
import datetime as dt
import fcntl
import json
import os
import re
import time
import uuid
from pathlib import Path

import fsio
import hub_feed_page as pg
import hub_feed_marks as marks
import hub_feed_asks as asks
from hub_feed_page import page_for
import hub_feed_rank as rk
import hub_feed_rules as ru
import hub_feed_src as src
import hub_ledgers as hl

FILES = {"home": "SCROLL-HOME.md", "find": "SCROLL-SEARCH.md"}
LABEL = {"todo": "📌 要你做", "ask": "⚖️ 待你決定", "running": "🔧 進行中", "done": "📣 完成", "awaiting_acceptance": "📌 待你動作", "awaiting_review": "📣 待你審閱"}
KEEP_HOURS, KEEP_PAGES = 48, (10, 400)   # 底稿留多久（編輯器把舊內容存回來時還對得上）；至少、至多幾份
NO_PLAIN = ["- **現況**：這一項還沒寫白話。"]
DID_RE = re.compile(r"\b(D\d+)\.(\d+)")


def now_():
    return dt.datetime.now().astimezone()


def pref(hub):
    import sv_config
    return sv_config.scroll_pref(hub, "home", {}) or {}


def turn_write(acs_dir, content, inbox):
    import session_views as sv
    return sv.turn_write(acs_dir, "discuss", "writer", content, writer="main", inbox=inbox, apply=True, pair=False)["rel"]


# ------------------------------------------------------------------ 檔案
@contextlib.contextmanager
def locked(center, timeout=30):
    fd = fsio.open_lock(str(Path(center) / ".scroll-feed.lock"))
    try:
        end = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() > end:
                    raise RuntimeError("另一個視窗正在寫首頁檔，等 %d 秒仍沒輪到" % timeout)
                time.sleep(0.05)
        yield
    finally:
        os.close(fd)


def read(center, name):
    try:
        return (Path(center) / FILES[name]).read_bytes().decode("utf-8")
    except FileNotFoundError:
        return None


# ------------------------------------------------------------------ 一次讀齊
class Feed:
    """一次指令用到的全部資料；sync 結果先套進記憶體，乾跑與真寫看到的是同一份。"""

    def __init__(self, center, hub):
        self.center, self.hub, self.now = Path(center), hub, now_()
        self.c, self.conf = hl.ctx_center(center), rk.conf(pref(hub))
        doc = hl.state(self.c)
        self.cards = self._pins(doc.get("card") or {})
        self.dirs = src.taken(hub)
        if not any(d["acs"] == self.center.name for d in self.dirs):
            self.dirs.append({"acs": self.center.name, "card": "中心", "dir": self.center})
        self.data = src.load(self.dirs, hl.root_of(center), self.center.name)
        self.ledger = doc.get("task") or {}
        self.rows = ru.sync(self.ledger, self.data["recs"], self.data["cards"], self.now)
        self.view = ru.merged(self.ledger, self.rows)
        self._lines, self._reviews, self.moved, self.unsure, self._refused = {}, {}, [], set(), {}
        self._drop_relayed()
        self.latest = src.latest_per_matter(self.data["recs"])
        self.wait = self.pending()

    def pending(self):
        return [r for r in ru.pending(self.view, self.latest) if not self.refused(r)]

    def refused(self, r):
        return src.refused(r, self._refused, src._root(self.center), self.view.get(r["uid"]))

    def _drop_relayed(self):
        """中心轉述、子卡那塊已代表的不排（你正在問的那塊留著，免得問題跟著不見）；帳照記。"""
        asked = book(self.center, "home").get("asks", {})
        recs = self.data["recs"]
        self.data["recs"] = [r for r in recs if r["acs"] != self.center.name or r["uid"] in asked
                             or not src.relayed(r, self.data["children"], self.view, self.lines, self.refused)]
        self.data["relayed"] += len(recs) - len(self.data["recs"])

    def shows(self, relay):
        """子卡這一項（`{acs}#{id}`）正在等你回，而且那塊排得上首頁嗎。"""
        r = src.child_rec(self.data["children"], relay)
        return bool(r and r["asking"] and ru.waiting(self.view.get(r["uid"]), r["item"]) and not self.refused(r) and self.lines(r))

    def _pins(self, cards):
        until, today = hl.pin_until(self.c), self.now.strftime("%Y-%m-%d")   # 只看不改（hl.pins 會順手寫到期取消）
        return {u: dict(x, pin=bool(x.get("pin")) and not (until.get(u) and until[u] < today)) for u, x in cards.items()}

    def lines(self, r):
        if r["uid"] not in self._lines:
            self._lines[r["uid"]] = src.plain_lines(r)
        return self._lines[r["uid"]]

    def review(self, r):
        uid = r["uid"]
        if uid not in self._reviews:
            self._reviews[uid] = src.review_body(r, self.lines(r))
        return self._reviews[uid]

    def order(self, recs, *, exempt=()):
        return rk.ranked(recs, self.view, self.cards, self.now, self.conf, exempt=exempt)

    def stats(self):
        n = sum(1 for r in self.wait if not self.lines(r))
        return {"waiting": len(self.wait), "missing_plain": n, "ledger": sum(1 for u in self.view if not u.endswith(ru.MARK)),
                "sync_rows": len(self.rows), "dup_ids": self.data["dup_ids"], "no_id": self.data["no_id"], "long_ids": self.data["long_ids"], "relayed": self.data["relayed"], "unread_cards": self.data["missing"]}

    def commit(self, rows, node):
        rows = [r for r in rows if len(r) > 1]
        return hl.record(self.c, rows, scope="task", node=node) if rows else 0


def seg_of(r):
    return ru.segment(r["item"].get("status"))


def label(it):
    st = str(it.get("status"))
    if st in LABEL:
        return LABEL[st]
    seg = ru.segment(st)
    if seg == "open":
        return LABEL["todo" if ru.is_todo(it) else "ask" if ru.is_ask(it) else "running"]
    return LABEL["done"] if seg == "done" else "⏸ " + st


def block(r, lines):
    head = pg.heading(r["uid"], r["link"], label(r["item"]) + "：" + src.title(r))
    return [r["uid"], seg_of(r), [head, ""] + lines, str(r["item"].get("title") or "")]


def same_title(b, r):
    return b[3] == str(r["item"].get("title") or "") if len(b) > 3 else b[2][0].split("：", 1)[-1] == src.title(r)


def same_version(f, b, r):
    if len(b) > 4:
        return same_title(b, r) and b[4] == [ru.plain_sig(r["item"]), pg.digest(asks.answer(r["item"]))]
    body = src.readable(b[2][2:-5]) if len(b) == 3 and b[2][-2:] == ["---", ""] else b[2][2:]
    if not same_title(b, r):
        return False
    lines = f.lines(r)
    return body == (lines or NO_PLAIN) or body == f.review(r)


# ------------------------------------------------------------------ 產檔
def _size(lines):
    return sum(len(x) + 1 for x in lines)


def _ordered(f, recs, *, exempt=()):
    # 各組仍由原排序器惰性挑選，達到頁面上限即可停止。
    answered, normal, waiting = [], [], []
    for r in recs:
        pair = f.asks.get(r["uid"])
        group = normal if not pair else answered if pair[1] else waiting
        group.append(r)
    for group in (answered, normal, waiting):
        if group:
            yield from f.order(group, exempt=exempt)


def _display(f, r, lines=None):
    if lines is None:
        lines = f.lines(r)
    b = block(r, lines or NO_PLAIN)
    pair = f.asks.get(r["uid"])
    return asks.decorate(b, pair, r["item"]) if pair else b


def _home(f, skip, kept, waiting_kept=0):
    """依序放到總字數上限，至少 min_blocks 塊；待審可超出預算。"""
    st, limit, floor = f.stats(), int(f.conf["max_chars"]), int(f.conf["min_blocks"])
    summary = ["> 帳上待看 %d 項，缺白話 %d 項。" % (st["waiting"], st["missing_plain"])]
    out, used = [], _size(["# 首頁", "", *summary]) + sum(kept) + len(kept) * _size(pg.SEP)
    current = [r for r in f.wait if (r["uid"], seg_of(r)) not in skip]
    latest = {r["uid"] for r in f.latest}
    due = {r["uid"]: body for r in current if r["uid"] in latest and r["uid"] not in f.asks
           and not any(f.view[r["uid"]].get(k) for k in ("asked", "answered"))
           and (body := f.review(r)) is not None}
    candidates = [r for r in current if r["uid"] in due or r["uid"] in f.asks or f.lines(r)]
    normal, capped = len(kept) - waiting_kept, False
    for r in _ordered(f, candidates, exempt=set(due)):
        uid = r["uid"]
        if uid in due:
            out.append(_display(f, r, due.pop(uid)))
        elif not capped:
            b = _display(f, r)
            size = _size(pg.SEP + b[2])
            capped = used + size > limit and (normal >= floor or (uid in f.asks and not f.asks[uid][1]))
            if not capped:
                out.append(b)
                used += size
                normal += 1
        if capped and not due:
            break
    return "首頁", out, summary, {}


def _hay(r):
    p = r["item"].get("plain")
    return " ".join([r["card"], r["uid"], str(r["item"].get("title") or ""), str(r["item"].get("note") or ""),
                     " ".join(map(str, p.values())) if isinstance(p, dict) else ""]).lower()


def _suggest(f, words):
    hit = [d for d in f.dirs if any(w in (d["card"] + " " + d["acs"]).lower() for w in words)]
    if hit:
        return [{"kind": "add-item", "acs": d["acs"], "card": d["card"], "why": "卡片對得上，可以在這張卡加一個 item"} for d in hit[:3]]
    return [{"kind": "create-card", "why": "沒有對得上的卡，可以建一張新卡（含 task 與 ACS）"}]


def _find(f, skip, kept, words, every):
    low = [w.lower() for w in words]
    hits = [r for r in (f.data["recs"] if every else f.wait) if all(w in _hay(r) or w in "\n".join(f.lines(r)).lower() for w in low)]
    q, info = " ".join(words), {"hits": len(hits)}
    if hits:
        cap = max(0, int(f.conf["find_blocks"]) - len(kept))
        out = [_display(f, r) for r, _n in
               zip(_ordered(f, [r for r in hits if (r["uid"], seg_of(r)) not in skip]), range(cap))]
        return "搜尋：" + q, out, ["> 找到 %d 項，本頁 %d 項。" % (len(hits), len(out) + len(kept))], info
    info["suggest"] = _suggest(f, low)
    summary = ["> %s沒有符合「%s」的項目。" % ("" if every else "待看的項目裡", q)]
    more = 0 if every else sum(1 for r in f.data["recs"] if all(w in _hay(r) for w in low))
    if more:
        info["hits_all"] = more
        summary.append("> 連看過的一起找有 %d 項（加 --all）。" % more)
    return "搜尋：" + q, [], summary + ["> 建議：%s%s" % ("「%s」" % s["card"] if s.get("card") else "", s["why"]) for s in info["suggest"]], info


def compose(f, name, bk, text, query=None, done=()):
    """→ (page, 全文, info)｜None＝檔上的字對不到底稿，不可覆蓋。done＝這次已處理的刪塊。"""
    home = bk if name == "home" else book(f.center, "home")
    f.asks = asks.active(f, home)
    f.wait = [r for r in f.pending() if r["uid"] not in f.asks]
    f.wait.extend(r for r in f.data["recs"] if r["uid"] in f.asks)
    ps, has = bk["pages"], bool(text and text.strip())
    page = page_for(ps, text) if has else None
    if has and page is None:
        return None
    d = pg.diff(page, text, ps) if page else None
    gone = [g for g in (d["gone"] if d else ps[0]["gone"] if ps else []) if tuple(g) not in done]
    skip, stay = {tuple(g) for g in gone}, []
    if name == "home":
        skip |= marks.hidden(f, bk, {r["uid"]: seg_of(r) for r in f.data["recs"]})
    if d:
        stay = [b[0] for b in page["blocks"] + page["held"] if b[0] in d["said"] or b[0] in d["host"]]
        skip |= {(u, s) for u in [*stay, *d["held"]] for s in ("open", "done", "none")}
    kept = [_size(d["raw"][u]) for u in stay]
    if name == "home":
        waiting_kept = sum(1 for u in stay if u in f.asks and not f.asks[u][1])
        title, new, summary, info = _home(f, skip, kept, waiting_kept)
    else:
        title, new, summary, info = _find(f, skip, kept, *query)
    summary = src.readable(summary)
    out, txt = pg.weave(page, text, new, name, src.clean(title), pg.dated(summary, ps, f.now), gone, bk["n"], edits=d)
    if page and ps[0] is page and not page["sent"] and pg.stamp_of(text) and _undated(txt) == _undated(text) and out["blocks"] == page["blocks"]:   # 內容沒變：時間也不動
        out, txt = pg.weave(page, text, new, name, src.clean(title), [pg.stamp_of(text) + summary[0].removeprefix("> "), *summary[1:]], gone, bk["n"], edits=d)
    out.update(query=query, at=f.now.timestamp(), pending=bool(kept or (d and d["said"])))
    out["from"] = [x for p in ps if p["stamp"] == out["stamp"] for x in p.get("from", [])]   # 同號的舊底稿會被換掉，它的來路要接過來
    if d and page["stamp"] != out["stamp"]:
        link = [page["stamp"], d["said"]]
        if link[1] and link not in out["from"]:
            out["from"].append(link)
    return out, txt, dict(info, blocks=len(out["blocks"]), chars=len(txt), kept=len(kept), uids=[b[0] for b in out["blocks"]])


def _undated(text):
    return "\n".join(pg.TIME_RE.sub("> ", x) for x in text.splitlines())


BLOCKED = {"result": "blocked", "why": "檔上的字找不到對應的底稿，為了不蓋掉你寫的字先不動；把要留的字複製走、刪掉這個檔再重產"}


def _edited(bk, text):
    if bk.get("owed") or bk.get("moves") or "pay_rows" in bk or not bk["pages"]:
        return True
    page = bk["pages"][0]
    if text is not None and "pending" not in page:   # 換版前的底稿沒記這欄：直接比一次
        known = page_for(bk["pages"], text)
        if known is None or pg.diff(known, text, bk["pages"])["said"]:
            return True
    # 重產會把未送的字一起寫回，全文相同仍要送。舊底稿也可能有待送的 gone。
    return text is not None and bool(page.get("pending") or page.get("gone") or pg.digest(text) != page.get("generated"))


def render(f, name, query=None, apply=False, done=(), auto=False):
    bk, text = book(f.center, name), read(f.center, name)
    if auto and _edited(bk, text):
        return {"result": "edited"}
    for _ in range(5):
        got = compose(f, name, bk, text, query, done)
        if got is None:
            return dict(BLOCKED, file=FILES[name])
        page, txt, info = got
        res = dict(result="ok", file=str(f.center / FILES[name]), apply=apply, **info, **f.stats())
        if not apply:
            return dict(res, text=txt)
        rows = list(f.rows)
        if name == "home":
            cap = int(f.conf["fatigue_max_days"])
            rows += [dict(rk.shown(f.view[u], f.now, cap), uid=u) for u in info["uids"] if u in f.view]
        cur = read(f.center, name)
        if auto and cur != text:
            return {"result": "edited"}
        if cur == text:
            if name == "home" and text and not auto:
                import scroll_store
                scroll_store.snapshot(f.center, text, "home")
            save_book(f.center, name, dict(bk, pages=[page] + [p for p in bk["pages"] if p["stamp"] != page["stamp"]]))   # 先底稿後檔案：中斷時舊檔仍對得到舊底稿
            f.commit(rows, "render")
            if read(f.center, name) == text:
                fsio._atomic_write(str(f.center / FILES[name]), txt)
                return res
            if auto:
                return {"result": "edited"}
            cur = read(f.center, name)
        text = cur   # 讀完之後你又存檔 → 用新內容重算
    return {"result": "busy", "file": FILES[name], "why": "你正在編輯這個檔，這次先不寫"}


# ------------------------------------------------------------------ 送出
def _content(name, parts, key):
    """一張卡一則：每段附原塊標題，使用者的行逐字。標題是機器寫的，裡面的裁決編號改成連字號，免得被當成使用者在裁決。"""
    out = ["（使用者在中心%s寫的回覆，以下逐字）" % ("首頁" if name == "home" else "搜尋頁"), ""]
    for head, words in parts:
        out += ([DID_RE.sub(r"\1-\2", head), ""] if head else []) + words + [""]
    return "\n".join(out + ["<!-- feed-reply:%s -->" % key, ""])


def _landed(acs_dir, key):
    """這個識別碼的回覆已寫進該卡 → 那個檔｜None。讀不到就讓它出錯：猜「沒送過」會重送。"""
    for p in (Path(acs_dir) / "turns").rglob("*-writer-main*.md"):
        with contextlib.suppress(FileNotFoundError):
            if "feed-reply:" + key in p.read_text(encoding="utf-8"):
                return str(p.relative_to(acs_dir))
    return None


def _delivered(bk, page, job):
    """一張卡送到了：記下已送的行、換底稿編號、記下欠帳的「看過」。
    沒送成的字會被帶到下一份底稿，所以沿 from 往回、往後，每一份帶過這幾行的底稿都要記：編輯器可能存回其中任何一份。"""
    todo, done = [(page["stamp"], job["words"])], set()
    while todo:
        stamp, words = todo.pop()
        words = {k: v for k, v in words.items() if v and (stamp, k) not in done}
        done |= {(stamp, k) for k in words}
        for p in bk["pages"] if words else []:
            if p["stamp"] == stamp:
                pg.note_sent(p, words)
                todo += [(old, {k: pg.common(v, had.get(k, [])) for k, v in words.items()}) for old, had in p.get("from", [])]
            todo += [(p["stamp"], {k: pg.common(v, had.get(k, [])) for k, v in words.items()}) for old, had in p.get("from", []) if old == stamp]
    bk["n"] += 1
    if job["seen"] and job.get("at"):
        bk.setdefault("owed_at", job["at"])
    bk["owed"] += job["seen"]
    bk["moves"] += job.get("moves", [])
    bk.setdefault("ask_changes", {}).update(job.get("ask_changes", {}))
    if job.get("ring"):
        bk.setdefault("rings", {})[job["ring"]] = job["key"]


def book(center, name):
    """底稿檔 {pages, n＝送出過幾次, owed＝已送但還沒記進帳的看過, moves＝已送但還沒推進 item 狀態的回覆, rings＝已送但還沒響鈴的卡 {acs: 識別碼}}。上次送到一半中斷的，用事先記下的識別碼去卡裡認。"""
    try:
        bk = json.loads((Path(center) / (".scroll-feed-%s.json" % name)).read_text(encoding="utf-8"))
    except FileNotFoundError:
        bk = {"pages": []}
    bk.setdefault("n", 0)
    bk.setdefault("owed", [])
    bk.setdefault("moves", [])
    for page in bk["pages"]:
        for job in page.pop("sending", {}).values():
            if _landed(job["dir"], job["key"]):
                _delivered(bk, page, job)
    return bk


def save_book(center, name, bk):
    since, (low, high) = now_().timestamp() - KEEP_HOURS * 3600, KEEP_PAGES
    left, cut = {g[0] for p in bk["pages"][:1] for g in p["gone"]}, set()   # 刪了還沒送的塊：留著最後一份有它的底稿，送出時才比得出換版沒有
    for p in bk["pages"] if left else []:
        if left & {b[0] for b in p["blocks"] + p["held"]}:
            cut.add(p["stamp"])
            left -= {b[0] for b in p["blocks"] + p["held"]}
    pages = [p for i, p in enumerate(bk["pages"]) if p.get("sending") or p["stamp"] == bk.get("using") or p["stamp"] in cut or i < high and (i < low or p.get("at", 0) >= since)]
    fsio._atomic_write(str(Path(center) / (".scroll-feed-%s.json" % name)), json.dumps(dict(bk, pages=pages), ensure_ascii=False))


def pay(f, name, bk, more=()):
    """欠帳的「看過」寫進帳，成功才銷。→ [uid]。"""
    seen = [tuple(x) for x in bk["owed"]] + list(more)
    # 過期標記已落帳、銷帳前中斷時，補記沿用同一時間，帳上不會多一筆。
    when = dt.datetime.fromisoformat(bk["owed_at"]) if bk.get("owed_at") else f.now
    if "pay_rows" not in bk:
        rows = [ru.seen_row(u, s, when) for u, s in seen if s != "none" and u in f.view]
        f.commit(rows, "reply")  # 先確認已閱落帳，才能推進 TASKLIST
        rows = []
        _advance(f, bk["moves"], when, rows)
        # 同一則既有回覆又提問，即使狀態已推進，白話改寫後仍須浮出。
        recorded = {r["uid"] for r in rows if "asked" in r}
        for uid, spec in bk.get("ask_changes", {}).items():
            if spec and uid not in recorded:
                rows.append({"uid": uid, "asked": spec["plain_sig"]})
        if rows or bk["owed"] or bk["moves"] or bk.get("ask_changes"):
            bk["pay_rows"] = rows
            save_book(f.center, name, bk)
    if "pay_rows" in bk:
        # 先保存合併結果。寫帳後中斷就重放同一批，避免再次推進或改時間。
        merged = {}
        for row in bk["pay_rows"]:
            merged.setdefault(row["uid"], {}).update(row)
        if merged:
            f.commit(list(merged.values()), "reply")
        changes = bk.pop("ask_changes", {})
        if changes:
            home = bk if name == "home" else book(f.center, "home")
            active = home.setdefault("asks", {})
            for u, spec in changes.items():
                if spec:
                    active[u] = spec
                else:
                    active.pop(u, None)
            if home is not bk:
                save_book(f.center, "home", home)
        bk["owed"], bk["moves"] = [], []
        bk.pop("pay_rows")
        bk.pop("owed_at", None)
        save_book(f.center, name, bk)
    return [u for u, _s in seen]


def _advance(f, moves, when, rows):
    """你回的話推進該項狀態。你親手了結（或退回）的那一刻就算看過新狀態，免得馬上又拿來問你；之後再做完會照常出現。"""
    import item_acceptance
    for uid, seg, path, text, sig, *title in moves:   # 舊底稿的欠帳沒記標題
        try:
            if text is None:   # 只看過（寫「閱」或只留標題）：你看的是舊版 → 新版再給你看一次；還是同一版就沒事
                same = uid not in f.view or _still(path, uid.split("#", 1)[1], sig, *title)
            else:
                got = item_acceptance.on_feed_reply(path, uid.split("#", 1)[1], seg, text, sig, *title)
        except Exception as e:  # noqa: BLE001 — 原話已送到該卡；狀態推不動要看得到，但不能卡住之後每次送出
            f.moved.append({"uid": uid, "error": str(e)[:200]})
            continue
        if text is None:
            if not same:
                rows.append({"uid": uid, "asked": "stale"})
            continue
        if not got or got.get("stale"):   # 沒推進狀態＝可能是問句或意見：記下當時的白話，該卡改寫後再浮上來；標題已換＝你回的是舊版，新版直接再浮上來
            rows.append(dict({} if uid in f.view else {"status": {"open": "pending", "done": "completed"}.get(seg, seg), "entered_ts": ru.iso(when)}, uid=uid, asked="stale" if got else sig))
        else:
            f.moved.append(dict(got, uid=uid))
            to = ru.segment(got["to"])
            if uid in f.view:
                rows.append(dict(ru.seen_row(uid, to, when) if to != "none" else {"uid": uid}, status=got["to"], status_ts=ru.iso(when), shown_days=0))


def _still(path, iid, sig, title):
    """這一項現在的白話與標題還是你看到的那版嗎。項目不在了＝沒有新版可看，當作是；讀不到就讓它出錯，由 _advance 記下。"""
    if sig == "stale":
        return False
    rows = json.loads(Path(path).read_text(encoding="utf-8")).get("items") or []
    it = next((x for x in rows if isinstance(x, dict) and str(x.get("id")) == str(iid)), None)
    return it is None or (sig == ru.plain_sig(it) and title == str(it.get("title") or ""))


def _looked(f, b, r):
    """只看過的一塊 → 一筆欠帳（字＝None：不推進，只核對你看的是不是現在這版）。只換了狀態、還沒有新白話的不算換版；狀態沒換段、白話卻先清空＝正在改寫，算換版。"""
    same = b[0] not in f.unsure and same_version(f, b, r) or (not f.lines(r) and seg_of(r) != b[1] and same_title(b, r))
    return [b[0], b[1], r["file"], None, ru.plain_sig(r["item"]) if same else "stale", str(r["item"].get("title") or "")]


def _gone_moves(f, bk, page, gone):
    """刪掉的塊同「只寫閱」。之前就刪、已不在這份底稿上的，往更早的底稿找你刪的那版。"""
    recs, out = {r["uid"]: r for r in f.data["recs"]}, []
    at = next((i for i, p in enumerate(bk["pages"]) if p["stamp"] == page["stamp"]), 0)
    for u, _s in gone:
        b = next((b for p in [page] + bk["pages"][at:] for b in p["blocks"] + p["held"] if b[0] == u), None)
        if b and u in recs:
            out.append(_looked(f, b, recs[u]))
    return out


def _moves(f, page, parts, flags):
    """這張卡的回覆 → [[uid, 段, TASKLIST 路徑, 你寫的字, 你看到的那版白話的指紋, 那版標題]]。頁面產出後該卡改過＝你回的是舊版：指紋記 stale，不推進，新版會再拿給你看。機器行後面接著寫的只取後半；改了機器原句的分不出哪些是你的話，留空＝不推進。只寫「閱」的見 _looked。"""
    recs, out = {r["uid"]: r for r in f.data["recs"]}, []
    for b in page["blocks"] + page["held"]:
        words = next((w for k, _h, w in parts if k == b[0]), None)
        if words is None or b[0] not in recs:
            continue
        flag = flags.get(b[0])
        if flag == "asked":
            words = [w for w in words if not asks.question(w)]
            flag = None
        text = "" if flag or pg.rewritten(b[2][1:], words) else "\n".join(words).strip()
        if flag == "expired_sent" or " ".join(words).strip() in pg.ACK:
            out.append(_looked(f, b, recs[b[0]]))
        else:
            out.append([b[0], b[1], recs[b[0]]["file"], text, ru.plain_sig(recs[b[0]]["item"]) if b[0] not in f.unsure and same_version(f, b, recs[b[0]]) else "stale", str(recs[b[0]]["item"].get("title") or "")])
    return out


def _groups(f, page, d):
    """→ {acs: [(段, 標題, 新增行)]}；塊外的字歸中心。不可送的段不收。"""
    heads, out = {b[0]: b[2][0] for b in page["blocks"] + page["held"]}, {}
    for k, words in d["said"].items():
        if k not in d["host"]:
            out.setdefault(f.center.name if k in ("head", "foot") else k.split("#")[0], []).append((k, heads.get(k, ""), words))
    return out


def _deliver(f, name, bk, page, acs_dir, job, text, inbox):
    """先記「準備送出」→ 寫 turn → 立刻記「已送」；每張卡各自落盤，中斷在哪一步都認得回來。→ turn 路徑。"""
    page.setdefault("sending", {})[job["key"]] = job
    try:
        save_book(f.center, name, bk)
        turn = turn_write(acs_dir, text, inbox)
    except Exception:   # 出錯不代表沒寫進去
        turn = _landed(acs_dir, job["key"])
        if turn is None:
            page["sending"].pop(job["key"])
            save_book(f.center, name, bk)
            raise
    page["sending"].pop(job["key"])
    _delivered(bk, page, job)
    save_book(f.center, name, bk)
    return turn


def _questions(f, page, d, flags, recs):
    """原話仍附回答指令。版本已換就保留新內容，不用舊頁覆蓋新回答。"""
    specs, changes = {}, {}
    for b in page["blocks"] + page["held"]:
        u = b[0]
        if u not in recs or u not in d["said"]:
            continue
        if flags.get(u) == "asked":
            specs[u] = asks.collect(b, d["raw"][u], d["said"][u], d["positions"][u], recs[u]["item"], f.now)
        if u not in f.unsure and same_version(f, b, recs[u]):
            changes[u] = specs.get(u)
    return specs, changes


def _send(f, name, bk, page, d, apply, flags):
    recs = {r["uid"]: r for r in f.data["recs"]}
    specs, changes = _questions(f, page, d, flags, recs)
    dirs, rows, seg = {x["acs"]: Path(x["dir"]) for x in f.dirs}, [], {b[0]: b[1] for b in page["blocks"] + page["held"]}
    for acs, parts in _groups(f, page, d).items():
        key = uuid.uuid4().hex[:16]
        text = _content(name, [(h, asks.message(w, specs[k], recs[k]) if k in specs else marks.message(w, flags.get(k))) for k, h, w in parts], key)
        ack = all(" ".join(w).strip() in pg.ACK for _k, _h, w in parts)   # 只寫「閱」＝沒有要該卡做的事，不進未讀信箱
        row = {"acs": acs, "parts": [k for k, _h, _w in parts], "ack_only": ack}
        notices = []
        for uid, _head, words in parts:
            if flags.get(uid) == "expired_sent" and any(map(asks.question, words)):
                notices.append(dict(uid=uid, message="整段以過期轉送，提問不登記等答"))
            elif apply and flags.get(uid) == "asked" and uid not in changes:
                notices.append(dict(uid=uid, message="已送但未登記等答"))
        rows.append(row)
        if acs not in dirs:
            row["error"] = "找不到這張卡"
        elif not apply:
            row["preview"] = "".join(f"{n['uid']}｜{n['message']}\n" for n in notices) + text
        else:
            job = {"key": key, "at": ru.iso(f.now), "dir": str(dirs[acs]), "words": {k: w for k, _h, w in parts}, "seen": [[k, seg[k]] for k in row["parts"] if k in seg],
                   "moves": _moves(f, page, parts, flags), "ask_changes": {u: changes[u] for u in row["parts"] if u in changes}, "ring": None if ack else acs}
            try:
                row["turn"] = _deliver(f, name, bk, page, dirs[acs], job, text, not ack)
            except Exception as e:  # noqa: BLE001 — 一張卡寫不進去不影響別張；字留在檔上下次再送
                row["error"] = str(e)[:200]
        if notices and "error" not in row:
            row["notices"] = notices
    return rows, [k for r in rows if "error" not in r for k in r["parts"] if k in seg]


def ring(targets):
    """寫了 turn 的卡當場算鈴（同舊卷軸送出：待送鈴的由討論端 SendMessage）。算不出來不影響已寫的 turn。"""
    import scroll_reply
    return scroll_reply.ring_after({"apply": True, "routed": [{"acs": a, "turns": [1]} for a in targets]}, None).get("notify") or []


def _rung(center, name, owed, rings):
    """響過的銷帳。響鈴出錯的、響鈴期間又送了新字的都留著，下次再響。"""
    failed = {r.get("acs") for r in rings if str(r.get("result", "")).startswith("錯誤")}
    bk = book(center, name)
    bk["rings"] = {a: k for a, k in bk.get("rings", {}).items() if a in failed or owed.get(a) != k}
    save_book(center, name, bk)


def owed_rings(centers):
    """→ [(中心, 檔, {acs: 識別碼})]：寫進卡裡了、還沒響鈴的。"""
    return [(c, n, owed) for c in centers for n in FILES if (owed := dict(book(c, n).get("rings", {})))]


def ring_owed(centers):
    """欠的鈴一次響完再銷帳。鎖外響：叫回舊窗可能要十幾秒，不可擋住下一次送出。"""
    todo = owed_rings(centers)
    rings = ring(list(dict.fromkeys(a for _c, _n, owed in todo for a in owed))) if todo else []
    for c, n, owed in todo:
        with locked(c):
            _rung(c, n, owed, rings)
    return rings


def _marked(f, page, d):
    """每塊新字的行首符號 → (提問與過期另有字, 延後, 過期)。"""
    dirs = {x["acs"]: x["dir"] for x in f.dirs}
    flags, snoozed, expired = {}, {}, {}
    for u, seg, *_ in page["blocks"] + page["held"]:
        if u not in d["said"] or u in d["host"]:
            continue
        flag = marks.classify(d["said"][u], f.now, dirs.get(u.split("#")[0], f.center), seg)
        if isinstance(flag, dict):
            snoozed[u] = flag
        elif flag == "expired":
            expired[u] = [u, seg]
        elif flag:
            flags[u] = flag
    return flags, snoozed, expired


def _reasons(f, snoozed):
    titles = {r["uid"]: src.title(r) for r in f.data["recs"] if r["uid"] in snoozed}
    return [dict(uid=u, title=titles.get(u, u), why=x["why"], until=x["until"])
            for u, x in snoozed.items() if "why" in x]


def reply(f, name, apply=False, late=(), *, defer_ring=False):
    """late＝這次開頭補記的（上次已送、沒記到看過）。"""
    bk, text = book(f.center, name), read(f.center, name)
    if not apply:
        late = [u for u, _ in bk["owed"]]
    empty = dict(file=FILES[name], seen=list(late), asked=[], expired=[], expired_sent=[], restored=[], snoozed=[])
    if text is None or not text.strip():
        return {**empty, "result": "missing", "why": "沒有這個檔（或是空的）；刪檔不算看過，重產即可"}
    page = page_for(bk["pages"], text)
    if page is None:
        return dict(BLOCKED, **empty)
    d, bk["using"] = pg.diff(page, text, bk["pages"]), page["stamp"]   # 正在送的這份不可在途中被淘汰
    if apply and name == "home":
        import scroll_store
        scroll_store.snapshot(f.center, text, "reply-home")
    key = pg.digest(text)
    if d["said"] and key not in page.setdefault("submitted", []):   # 純刪塊沒送字，清空不同頁可能留下同一個版首
        page["submitted"].append(key)
    f.unsure = pg.unsure(page, text)
    flags, snoozed, expired = _marked(f, page, d)
    if expired:
        bk["owed_at"] = ru.iso(f.now)
        _delivered(bk, page, {"words": {u: d["said"].pop(u) for u in expired}, "seen": list(expired.values()),
                              "moves": _gone_moves(f, bk, page, expired.values())})
        bk.setdefault("ask_changes", {}).update({m[0]: None for m in bk["moves"] if m[0] in expired and m[4] != "stale"})
    if snoozed:
        home = bk if name == "home" else book(f.center, "home")
        home.setdefault("snoozed", {}).update(snoozed)
        _delivered(bk, page, {"words": {u: d["said"].pop(u) for u in snoozed}, "seen": []})
        if apply and home is not bk:
            save_book(f.center, "home", home)
    if apply:
        save_book(f.center, name, bk)
    cards, sent = _send(f, name, bk, page, d, apply, flags)
    gone = [tuple(g) for g in d["gone"]]
    deleted = [u for u, _s in gone]
    res = {"result": "ok", "apply": apply, "file": FILES[name], "cards": cards, "seen": list(dict.fromkeys([*late, *sent, *expired, *deleted])), "deleted": deleted,
           "held": sorted(set(d["held"]) | d["host"]), "notify": [c["acs"] for c in cards if c.get("turn") and not c["ack_only"]]}
    res.update(asked=[u for u in sent if flags.get(u) == "asked"], restored=d["lost"], expired=list(expired),
               expired_sent=[u for u in sent if flags.get(u) == "expired_sent"],
               snoozed=[{"uid": u, "until": sp["until"]} for u, sp in snoozed.items()], snooze_unparsed=marks.sn.unparsed(snoozed, home=True))
    res["snooze_reason"] = _reasons(f, snoozed)
    if res["held"]:
        res["held_why"] = "塊的標題被刪掉或混進別塊，分不出要給哪張卡；字留在檔上，補回標題後再送"
    if not cards and not snoozed and not expired and any(d["fresh"].values()) and not res["held"]:
        res["quiet_why"] = "檔上的字和以前送過的一樣，這次沒有重送"
    if not apply:
        return res
    gone_moves = _gone_moves(f, bk, page, gone)
    bk["moves"] += gone_moves
    bk.setdefault("ask_changes", {}).update({m[0]: None for m in gone_moves if m[4] != "stale"})
    pay(f, name, bk, gone)
    if f.moved:
        res["moved"] = f.moved
    out = render(Feed(f.center, f.hub), name, page.get("query"), True, set(gone))
    owed = dict(book(f.center, name).get("rings", {}))
    if owed and not defer_ring:
        res["rings"] = ring(list(owed))
        _rung(f.center, name, owed, res["rings"])
    res["rerender"] = {k: out[k] for k in ("result", "why", "blocks", "chars", "kept", "waiting", "missing_plain") if k in out}
    return res


# ------------------------------------------------------------------ 指令
def missing(f, n):
    rows = [r for r, _n in zip(f.order([r for r in f.wait if not f.lines(r)]), range(n))]
    return {"result": "ok", "total": f.stats()["missing_plain"],
            "items": [{"uid": r["uid"], "card": r["card"], "task": r["task"], "id": r["id"], "title": r["item"].get("title"),
                       "status": r["item"].get("status"), "src": r["item"].get("src"), "keys": list(ru.PLAIN_KEYS[seg_of(r)])} for r in rows]}


def sync(f, apply):
    if apply:
        f.commit(f.rows, "intake")
    return dict(f.stats(), result="ok", apply=apply, baseline=sum(1 for x in f.view.values() if x.get("baseline")))


def unbaseline(f, only, apply):
    """建帳時當成舊帳的完成項整批撤回 → 改成待看（只給 ACS 就只撤那幾張）。"""
    us = [u for u, x in f.view.items() if x.get("baseline") and (not only or u.split("#")[0] in only)]
    if apply:
        f.commit(f.rows, "intake")
        f.commit([{"uid": u, "baseline": False} for u in us], "intake")
    return {"result": "ok", "apply": apply, "changed": len(us)}


def _logged(center, res):
    """真的送出時留送出紀錄，並列出指令後面另外打的字。沒有舊卷軸帳的地方（測試、一般目錄）也要能送，所以記不成只附原因。"""
    if not res.get("apply"):
        return res
    import hub_feed_live as lv
    try:
        chat = lv.chat_left(center)
        lv.sent(center, res["result"] == "ok")
        return dict(res, chat=chat) if chat else res
    except Exception as e:  # noqa: BLE001 — 原話已送到，紀錄失敗不可讓人以為沒送
        return dict(res, log_error=repr(e)[:200])


def run(center, hub, op, args, apply=False, every=False, auto=False, *, batch=False, quote=None):
    if (op == "find" and not args) or (op == "reply" and args not in (["home"], ["find"])):
        return {"result": "error", "why": "用法：find 關鍵字… [--all]｜reply home|find"}
    if op == "task-list":
        apply = False
    if op == "task-replied" and (not args or not (quote or "").strip()):
        return dict(result="error", why="請指定 uid 並用 --quote 附上使用者原話")
    if apply:
        hl.task_ready(hl.ctx_center(center))
    with locked(center) if apply else contextlib.nullcontext():
        if batch:
            text = read(center, args[0])
            if text is None or not _edited(book(center, args[0]), text):
                return {"result": "unchanged"}
        if auto and _edited(book(center, "home"), read(center, "home")):
            return {"result": "edited"}
        f = Feed(center, hub)
        task_op = op in ("task-list", "task-replied", "task-snooze")
        name = "home" if task_op else args[0] if op == "reply" else op
        late = []
        if apply and name in FILES:   # 上次中斷欠的先補記，再用補記後的帳產檔
            bk = book(center, name)
            if bk["owed"] or bk["moves"] or "pay_rows" in bk:
                save_book(center, name, bk)
                late, moved, f = pay(f, name, bk), f.moved, Feed(center, hub)
                f.moved = moved
        if task_op:
            import hub_feed_tasks
            return hub_feed_tasks.run(f, op, args, quote, apply)
        if op == "task-sync":
            return sync(f, apply)
        if op == "task-missing":
            return missing(f, int(args[0]) if args else 20)
        if op == "task-unbaseline":
            return unbaseline(f, args, apply)
        if op == "reply":
            res = reply(f, name, apply, late, defer_ring=batch)
            return res if batch else _logged(center, res)
        return render(f, op, [list(args), bool(every)] if op == "find" else None, apply, auto=auto)


def cli(center, hub, op, args, apply=False, every=False, quote=None):
    try:
        out = run(center, hub, op, args, apply, every, quote=quote)
    except Exception as e:  # noqa: BLE001 — 只接「帳不收這筆」；其他錯誤照拋
        if not isinstance(e, RuntimeError) and type(e).__name__ != "LedgerError":
            raise
        out = {"result": "error", "why": str(e)}
    if op == "task-list" and "lines" in out:
        for line in out["lines"]:
            print(line)
        return 0
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return 0 if out["result"] in ("ok", "missing") else 2
