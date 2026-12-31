#!/usr/bin/env python3
"""scroll_replay_home.py — 中心改用首頁檔（scroll.home.live）後的重放：真資料的副本上，照你實際的用法走一遍送出。scroll_replay.py 查到中心已切換就轉來這裡。

定義：副本＝中心、接管的卡、它們的 TASKLIST、中心帳與型別，全放暫存目錄；家目錄與 claude 指令也換成假的，重放中不會開窗、不會推播。
規則：真資料只讀；每個事件各自一份新副本；副本上沒有可重放的塊＝不通過（沒跑到不算過）；重放中任何寫到副本以外的動作當場擋下（fence），擋到一次就算碰到真資料；重放專用字串出現在真的中心或那張卡也算（抓子行程寫的）。
架構：stage 複製 → isolate 隔離 → H1..H5 → 與 scroll_replay 同一種結果（pass、real_untouched），scroll_replay_gate 照舊認。
  H1 find     --sel 的關鍵字（沒給就用選到那塊的標題）找得到，那塊在搜尋頁上
  H2 keep     你寫好、還沒送的字，經過重產首頁、同步帳、該卡改寫、舊卷軸引擎刷新之後都還在，而且只有一份
  H3 send     送出＝原話逐字、只送一次、送到對的卡；首頁上不再留著；再送一次不會重複
  H4 ask      你寫的是問句 → 不當成同意；該卡改寫白話後，同一塊帶著新內容再出現
  H5 old      開著首頁時，舊卷軸引擎刷新後 SCROLL.md 仍只有指路行
測試：tests/test_scroll_replay_home.py。"""
import contextlib
import json
import multiprocessing
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hub_feed_page as pg


def _heads(text):
    return [pg.uid(x) for x in text.splitlines() if pg.uid(x)]


def _start(text, uid):
    return next((text.index(x) for x in text.splitlines() if pg.uid(x) == uid), -1)


KEEP = "重放：這是還沒送出的回覆（HomeKeep）"
ASK_Q = "這一段看不懂，可以再說明嗎？（HomeAsk 重放）"
ANSWER = "重放答案：分三步做，先做第一步（HomeAnswer）。"
MARKS = (KEEP, ASK_Q, ANSWER)
ENV = ("HOME", "PATH", "SESSION_VIEWS_AI_CORE", "AI_CORE_USER_DIR", "CLAUDE_PROJECT_DIR", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_SESSION_ID",
       "AICORE_SCROLL_NO_SPAWN", "SESSION_CARDS", "TMPDIR", "AI_CORE_REPOS_DIR", "AICORE_ROOT", "CLAUDE_BIN", "SESSION_NOTIFY_STATE_DIR")
_FENCE = {"base": None, "hits": [], "hooked": False}
_PATHS = {"os.rename": 2, "os.link": 2, "os.symlink": 2, "os.remove": 1, "os.rmdir": 1, "os.mkdir": 1, "os.truncate": 1, "os.chmod": 1, "os.chown": 1, "os.utime": 1}


def _full(p, dir_fd):
    p = os.fsdecode(p)
    if isinstance(dir_fd, int) and dir_fd >= 0 and not os.path.isabs(p):
        p = os.path.join(os.readlink("/proc/self/fd/%d" % dir_fd), p)
    p = os.path.abspath(p)
    return os.path.join(os.path.realpath(os.path.dirname(p)), os.path.basename(p))   # 目錄連結要解開；刪改連結本身不算動到它指的檔


def _audit(event, args):
    base = _FENCE["base"]
    if base is None:
        return
    if event == "open":
        path, mode, flags = args
        if isinstance(path, int) or not ((flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)):
            return
        got = [os.path.realpath(_full(path, None))]
    elif event in _PATHS:
        n = _PATHS[event]
        fds = args[n:] if event in ("os.rename", "os.link") else args[-1:]
        got = [_full(p, fds[i] if i < len(fds) and event not in ("os.truncate",) else None) for i, p in enumerate(args[:n]) if not isinstance(p, int)]
        if event in ("os.link", "os.symlink"):
            got = got[1:]   # 來源只被指到，不會被改
    else:
        return
    for p in got:
        if p != os.devnull and p != base and not p.startswith(base + os.sep):
            _FENCE["hits"].append("%s %s" % (event, p))
            raise PermissionError("重放不可寫到副本以外：%s" % p)


@contextlib.contextmanager
def fence(base):
    """這段期間，本行程只准寫 base 底下。資料裡夾帶真檔的絕對路徑也過不去。→ 被擋下的清單。"""
    if not _FENCE["hooked"]:
        sys.addaudithook(_audit)
        _FENCE["hooked"] = True
    byte, _FENCE["hits"] = sys.dont_write_bytecode, []
    sys.dont_write_bytecode, _FENCE["base"] = True, os.path.realpath(base)
    try:
        yield _FENCE["hits"]
    finally:
        sys.dont_write_bytecode, _FENCE["base"] = byte, None


def _copy(src, dst):
    if Path(src).is_file():
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _card(d, dst, full=False):
    """卡只帶產首頁用得到的檔；要送出的那張（full）連整個 turns 一起。"""
    for n in ("SESSION.md", "SESSIONLIST.json", "INBOX.marker"):
        _copy(d / n, dst / n)
    for f in (d / "turns").rglob("*.md" if full else "*.plain.md"):
        _copy(f, dst / f.relative_to(d))


def _settle(dst):
    """副本的底稿清掉送到一半的紀錄：裡面是真卡、真 TASKLIST 的絕對路徑。副本一律從沒有欠帳開始。"""
    for p in dst.glob(".scroll-feed-*.json"):
        bk = json.loads(p.read_text(encoding="utf-8"))
        bk.update(moves=[], owed=[])
        bk.pop("owed_at", None)
        for page in bk.get("pages") or []:
            page.pop("sending", None)
        p.write_text(json.dumps(bk, ensure_ascii=False), encoding="utf-8")


def stage(root, hub, center, home):
    """→ (副本的中心目錄, 副本的卡清單, {副本卡目錄: 真卡目錄})。"""
    import hub_backfill
    import hub_feed_src as fs
    new = Path(home) / ".ai-core"
    for d in ("hubs", "config/hubs", "personas/ledgers"):
        if (root / d).is_dir():
            shutil.copytree(root / d, new / d, ignore=shutil.ignore_patterns("*.lock", ".env*"))
    for f in [*(root / "personas").glob("*/PERSONA.md"), *(root / "sessions").glob("hub-*.*")]:
        _copy(f, new / f.relative_to(root))
    dst = new / "sessions" / center.name
    for f in center.iterdir():
        if not f.name.endswith(".lock") and ".bak" not in f.name:
            _copy(f, dst / f.name)
    _settle(dst)
    _card(center, dst, True)
    roots, cards, real = {root.resolve(): new}, [], {str(dst): center}
    for c in [*fs.taken(hub), {"acs": center.name, "card": "中心", "dir": center}]:
        d, r = Path(c["dir"]), fs._root(Path(c["dir"]))
        to = roots.setdefault(r.resolve(), Path(home) / ("repo%d" % len(roots)) / ".ai-core")
        at = to / d.relative_to(r)
        if c["acs"] != center.name:
            _card(d, at)
            cards.append(dict(c, dir=at))
            real[str(at)] = d
        task = hub_backfill.task_of(r, str(d.relative_to(r / "sessions")))
        if task:
            _copy(r / "tasks" / task / "TASKLIST.json", to / "tasks" / task / "TASKLIST.json")
    return dst, cards, real


@contextlib.contextmanager
def isolate(home, cards):
    """家目錄、資料根、claude 指令、推播、背景重產都換成副本或假的。→ 被擋下的推播清單。"""
    import hub_feed
    import hub_feed_auto
    import hub_feed_src
    import sv_autodecide
    keep, rung = {k: os.environ.get(k) for k in ENV}, []
    fake = Path(home) / "bin" / "claude"
    fake.parent.mkdir(exist_ok=True)
    fake.write_text("#!/bin/sh\necho '[]'\n", encoding="utf-8")
    fake.chmod(0o755)
    data, tmp = str(Path(home) / ".ai-core"), Path(home) / "tmp"
    tmp.mkdir(exist_ok=True)
    for k in ENV:
        os.environ.pop(k, None)
    os.environ.update(HOME=str(home), PATH="%s:/usr/bin:/bin" % fake.parent, SESSION_VIEWS_AI_CORE=data, AI_CORE_USER_DIR=data, CLAUDE_PROJECT_DIR=str(home),
                      CLAUDE_CONFIG_DIR=str(Path(home) / ".claude"), CLAUDE_CODE_SESSION_ID="", AICORE_SCROLL_NO_SPAWN="1", SESSION_CARDS="", TMPDIR=str(tmp))
    try:
        with mock.patch.object(tempfile, "tempdir", str(tmp)), fence(home), \
                mock.patch.object(hub_feed_src, "taken", lambda hub: [dict(c) for c in cards]), \
                mock.patch.object(hub_feed, "ring", lambda targets: rung.extend(targets) or []), \
                mock.patch.object(hub_feed_auto, "kick", lambda *a, **k: []), \
                mock.patch.object(sv_autodecide, "send_multi", side_effect=lambda *a, **k: rung.append(a[:2]) or {}):
            yield rung
    finally:
        for k, v in keep.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


# ------------------------------------------------------------------ 副本上的一次使用
class Use:
    def __init__(self, center, hub, real, uid=None):
        self.center, self.hub, self.real = center, hub, real
        first = self.run("home")
        if first["result"] != "ok":
            raise RuntimeError("首頁產不出來：%s" % first.get("why"))
        self.rec = self._pick(first["uids"], uid)

    def run(self, op, *args):
        import hub_feed
        return hub_feed.run(self.center, self.hub, op, list(args), True)

    def feed(self):
        import hub_feed
        return hub_feed.Feed(self.center, self.hub)

    def _pick(self, uids, want):
        """優先挑子卡上還沒定案、白話寫在項目上的一塊：送出與改寫都走最常用的路。"""
        import hub_feed_rules as ru
        recs, page = {r["uid"]: r for r in self.feed().data["recs"]}, self.page()
        rows = [recs[u] for u in uids if u in recs and _heads(page).count(u) == 1 and want in (None, u)]
        rows = [r for r in rows if ru.segment(r["item"].get("status")) == "open" and isinstance(r["item"].get("plain"), dict)]
        rows.sort(key=lambda r: r["acs"] == self.center.name)
        if not rows:
            return None
        d = self.dir(rows[0])
        _card(self.real[str(d)], d, True)
        return rows[0]

    def dir(self, r):
        return next(Path(k) for k in self.real if Path(k).name == r["acs"])

    def page(self, name="SCROLL-HOME.md"):
        p = self.center / name
        return p.read_text(encoding="utf-8") if p.is_file() else ""

    def write(self, words):
        """在選到的那塊標題下面寫一段字並存檔，和你在編輯器裡做的一樣。"""
        t = self.page()
        i = t.index("\n", _start(t, self.rec["uid"])) + 1
        (self.center / "SCROLL-HOME.md").write_text(t[:i] + "\n" + words + "\n" + t[i:], encoding="utf-8")

    def block(self, name="SCROLL-HOME.md"):
        t = self.page(name)
        i = _start(t, self.rec["uid"])
        return "" if i < 0 else t[i:].split("\n---\n", 1)[0]

    def item(self):
        d = json.loads(Path(self.rec["file"]).read_text(encoding="utf-8"))
        return next(x for x in d["items"] if str(x.get("id")) == self.rec["id"])

    def title(self):
        """標題開頭的幾個字，當搜尋關鍵字用。"""
        return " ".join(str(self.rec["item"].get("title")).split())[:20]

    def rewrite(self, text):
        """該卡改寫白話（走 TASKLIST 唯一寫入口）。"""
        import hub_ledgers as hl
        plain, tio = dict(self.item()["plain"], 現況=text), hl._tasklist_io()

        def step(d):   # 不回傳：update 會把回傳值當成整份新內容
            tio.op_set(d, self.rec["id"], {"plain": plain})

        tio.update(self.rec["file"], step)
        if self.item()["plain"].get("現況") != text:
            raise RuntimeError("副本上的白話沒有改成功，這次重放不算數")

    def told(self, words):
        """收到這段原話的卡，一個 turn 檔算一次。"""
        return [Path(k).name for k in self.real for f in (Path(k) / "turns").rglob("*-writer-*.md") if words in f.read_text(encoding="utf-8", errors="replace")]

    def old_engine(self):
        import scroll
        import scroll_hub
        scroll_hub.hub(self.center.name, apply=True)
        scroll.sync(self.center, apply=True)


def ev_find(u, sels):
    rows = []
    for s in sels or [u.title()]:
        got = u.run("find", *s.split())
        uids = got.get("uids") or []
        page = u.page("SCROLL-SEARCH.md")
        rows.append({"sel": s, "result": got["result"], "hits": uids[:10],
                     "pass": bool(uids) and all(x in _heads(page) for x in uids) and (bool(sels) or u.rec["uid"] in uids)})
    return {"rows": rows, "pass": all(x["pass"] for x in rows)}


def ev_keep(u, _sels):
    u.write(KEEP)
    moments = {}
    for name, fn in (("home", lambda: u.run("home")), ("task_sync", lambda: u.run("task-sync")), ("card_rewrites", lambda: u.rewrite(ANSWER)),
                     ("home_after_rewrite", lambda: u.run("home")), ("old_engine", u.old_engine), ("home_again", lambda: u.run("home"))):
        err = None
        try:
            got = fn()
            if isinstance(got, dict) and got.get("result") != "ok":
                err = "%s：%s" % (got.get("result"), got.get("why"))
        except Exception as e:  # noqa: BLE001 — 重放失敗照實記
            err = repr(e)[-200:]
        moments[name] = {"kept": u.page().count(KEEP) == 1 and KEEP in u.block(), "err": err}
    return {"moments": moments, "pass": all(m["kept"] and not m["err"] for m in moments.values())}


def ev_send(u, _sels):
    u.write(KEEP)
    got = u.run("reply", "home")
    once, left = u.told(KEEP), KEEP in u.page()
    again = u.run("reply", "home")
    out = {"result": got["result"], "to": once, "want": u.rec["acs"], "left_on_page": left, "again_cards": len(again.get("cards") or []), "after_again": u.told(KEEP)}
    out["pass"] = got["result"] == "ok" and once == out["after_again"] == [u.rec["acs"]] and not left and not out["again_cards"]
    return out


def ev_ask(u, _sels):
    before = u.item().get("status")
    u.write(ASK_Q)
    got = u.run("reply", "home")
    out = {"result": got["result"], "status": [before, u.item().get("status")], "told": u.told(ASK_Q), "gone_after_send": not u.block()}
    u.rewrite(ANSWER)
    u.run("home")
    u.run("find", *u.title().split())   # 首頁有字數上限，排不進去時看搜尋頁
    out["waiting_again"] = any(r["uid"] == u.rec["uid"] for r in u.feed().wait)
    out["back_with_answer"] = any("".join(ANSWER.split()) in "".join(u.block(name).split()) for name in ("SCROLL-HOME.md", "SCROLL-SEARCH.md"))
    out["pass"] = before == out["status"][1] and out["told"] == [u.rec["acs"]] and out["gone_after_send"] and out["waiting_again"] and out["back_with_answer"]
    return out


def ev_old(u, _sels):
    import hub_feed_live as lv
    u.old_engine()
    ok = u.page("SCROLL.md").strip() == lv.POINT.strip()
    return {"pointer_only": ok, "pass": ok}


EVENTS = (("H1_find", ev_find), ("H2_keep", ev_keep), ("H3_send", ev_send), ("H4_ask", ev_ask), ("H5_old", ev_old))


def dirty(d):
    """真的卡目錄裡有重放專用字串的檔。"""
    bad = set()
    for p in Path(d).rglob("*"):
        if p.suffix in (".md", ".json", ".ndjson") and ".bak" not in p.name and p.is_file():
            t = p.read_text(encoding="utf-8", errors="replace")
            if any(m in t for m in MARKS):
                bad.add(str(p))
    return bad


def _one(job):
    """一個事件：新副本 → 隔離 → 跑 → 刪副本。→ (名稱, 結果, 選到那張卡的真目錄｜None)。結果的 blocked＝想寫到副本以外而被擋下的。"""
    i, root, hub, center, base, sels, uid = job
    (name, fn), rung, card = EVENTS[i], [], None
    _FENCE["hits"] = []
    home = Path(base) / name
    home.mkdir(parents=True)
    try:
        copy, cards, real = stage(root, hub, center, home)
        with isolate(home, cards) as rung:
            u = Use(copy, hub, real, uid)
            if not u.rec:
                res = {"pass": False, "why": "首頁上沒有可重放的塊%s" % ("（%s 不在首頁上，或不是還沒定案、有白話的項目）" % uid if uid else "")}
            else:
                card = str(real[str(u.dir(u.rec))])
                res = dict(fn(u, sels), uid=u.rec["uid"])
    except Exception as e:  # noqa: BLE001 — 重放失敗照實記
        res = {"pass": False, "error": repr(e)[-300:]}
    shutil.rmtree(home, ignore_errors=True)
    return name, dict(res, rung=len(rung), blocked=_FENCE["hits"][:10]), card


def replay(src, hub_acs, sels=(), uid=None, work=None):
    """每個事件一份新副本、同時跑 → 與 scroll_replay 同形的結果。"""
    import hub_feed_live as lv
    root = Path(src).resolve()
    center = root / "sessions" / hub_acs
    hub = lv.center_live(center)
    out = {"mode": "home", "src": str(src), "hub": hub_acs, "ts": time.strftime("%y%m%d-%H%M%S")}
    base, began = Path(work or tempfile.mkdtemp(prefix="scroll-replay-")), time.time()
    jobs = [(i, root, hub, center, base, list(sels), uid) for i in range(len(EVENTS))]
    try:
        if "fork" in multiprocessing.get_all_start_methods():   # 環境變數與替身是整個行程共用的，要分行程才能同時跑
            with multiprocessing.get_context("fork").Pool(min(3, os.cpu_count() or 1), maxtasksperchild=1) as pool:
                got = pool.map(_one, jobs, chunksize=1)
        else:
            got = [_one(j) for j in jobs]
    finally:
        if not work:
            shutil.rmtree(base, ignore_errors=True)
    out.update((n, r) for n, r, _c in got)
    # 重放開始後才寫過、又含專用字串的檔＝碰到真資料；之前就有的（例如引用過重放結果的回報）不算
    out["real_untouched"] = not any(r["blocked"] for _n, r, _c in got) and not any(os.path.getmtime(p) >= began - 1 for d in {str(center), *(c for _n, _r, c in got if c)} for p in dirty(d))
    out["pass"] = out["real_untouched"] and all(r["pass"] for _n, r, _c in got)
    return out
