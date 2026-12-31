#!/usr/bin/env python3
"""todo_items.py — 要使用者親手做的事也建 TASKLIST item（i70；新首頁以 item 為單位，沒有 item 就上不了首頁）。

定義：來源＝T1 `⊢ 你` 行、白話 📌 待辦塊，兩者同鍵 `{acs}/{輪}/T{k}`；item＝kind todo、status awaiting_acceptance（待你動作）、origin_by system。
  狀態不用 pending：pending 會被開發端與停滯看守當成 AI 可以動工的事。
規則：T1 只在寫完那一輪時看該輪（develop-close），進場與整批回填都不建，舊輪不翻出來；「不用動作」與指回舊待裁的行不建；
  同一件事不重建——指名的 item 正在等使用者、這塊會把指名的 item 推成待你動作、或同卡已有可辨認的待辦／討論項。
  比完整標題或明確的版本交付句型，不做相似度猜測：少合併只是多一塊，合併錯會少一件事。
  例外：白話接管同一輪的暫建項時，編號對到的那項和標題較像的不是同一項 → 兩項對調編號（件數不變，不會把別件改名）。
架構：item_sync.plan_on 用 from_t1；item_acceptance.bind_from_plain 用 bind。test=tests/test_todo_items.py
"""
import datetime as dt
import re
from pathlib import Path

WAIT = "awaiting_acceptance"
ALIKE = 0.5   # 標題至少這麼像才對調；大幅改寫的標題跟誰都有一點像，照編號就好
ASKING = (WAIT, "awaiting_review")
CLOSED = {"completed", "done", "archived", "cancelled", "superseded", "skipped", "moved"}
RETIRED = CLOSED - {"completed", "done"}
ITEM_REF_RE = re.compile(r"(?<![\w/.-])[iI](\d{1,3})(?!\w)")
ASK_REF_RE = re.compile(r"(?<![\w.])D0*(\d+)\.(\d+)(?!\d)")
LEAD_RE = re.compile(r"^\W*(?:要你(?:做|知悉)|待辦)\s*[：:]\s*")
IDLE_RE = re.compile(r"^(?:不用|不需|無需|無須|毋須|沒有需要|無(?=$|\W))|不用管")


def attrs(title):
    return {"title": " ".join(str(title).split())[:120], "kind": "todo", "status": WAIT, "origin_by": "system"}


def norm(title):
    return re.sub(r"[\W_]+", "", LEAD_RE.sub("", str(title or ""))).lower()


def _named(items, acs, text):
    """文字點名、而且已經在等使用者的 item。"""
    ids = {n.lstrip("0") for n in ITEM_REF_RE.findall(text)}
    asks = {"%s/%d/D%d" % (acs, int(t), int(k)) for t, k in ASK_REF_RE.findall(text)}
    for x in items:
        st = x.get("status") or "pending"
        if str(x.get("id")).lstrip("iI0") in ids and st in ASKING:
            return x
        if x.get("src") in asks and (st in ASKING or st == "pending"):
            return x
    return None


_UNIT = re.compile(r"([^/]+)/(\d+)/([TQD])\d+$")
_LABEL = re.compile(r"^\W*(?:要你做|要你知悉|待辦|通知|完成|進行中|優化)\s*[：:]\s*")
# 只認「桌面版本轉交」及「收件人：交報告」兩種完整主句。保留標的、收件人與版本，不能只憑版本猜。
_SEND = re.compile(r"(?:把|將|打開)?桌面(?P<doc>\w{0,16}?)[vV](?P<v>\d{1,5})"
                   r"(?:看第[\d、,，]+頁[，,]沒問題就)?(?:轉給|轉寄給|交給|寄給)(?P<who>\w{2,24})")
_REPORT = re.compile(r"(?P<who>\w{2,24})[：:](?:今天)?交(?P<doc>\w{0,16}報告)[vV](?P<v>\d{1,5})(?:（使用者轉寄）)?")
_VERSION = re.compile(r"(?<![A-Za-z0-9])[vV](\d{1,5})(?![A-Za-z0-9.])")


def unit(it):
    return _UNIT.fullmatch(str(it.get("src") or ""))


def _head(it):
    title = str(it.get("title") or "")
    first = str(it.get("note") or "").partition("\n")[0]
    if title and first.startswith(title) and first[len(title):].startswith(("；", "，", "：", "（", ";", ",")):
        title = first
    title = _LABEL.sub("", title.strip()).removeprefix("［中心］")
    return re.sub(r"[\s「」]+", "", title).rstrip("。")


def matter(it):
    """→ (比對鍵, 版本, 交付物)。一般標題不丟掉括號、數字、否定詞或後半句。"""
    h = _head(it)
    main = re.split("[；;]", h, 1)[0]
    # 多件交付不能因第一件相同而蓋掉其他收件人或文件。
    tail = h[len(main):]
    if tail and (not re.search(r"回[可要]|兩題回|要連", tail) or re.search(r"轉給|寄給|交給|交付|[vV]\d|另寄|另送", tail)):
        main = h
    m = _SEND.fullmatch(main) or _REPORT.fullmatch(h)
    relay = tuple(sorted(it.get("relays") or ()))
    if m:
        return (relay, "send", m["who"]), int(m["v"]), m["doc"]
    v = list(_VERSION.finditer(h))
    if len(v) == 1 and len(h) >= 8 and re.search(r"報告|簡報|文件|封面", h) and re.search(r"寄|交|轉給|上傳|送出", h):
        return (relay, "version", _VERSION.sub("〈版〉", h)), int(v[0][1]), ""
    return (relay, "title", h), None, ""


def compatible(group):
    """同輪不同單位、不同卡、不同文件、跨太多版或混有不明來源均不推斷。"""
    units = [unit(x) for x in group if x.get("src")]
    if not all(units) or len({u[1] for u in units}) > 1 or len({int(u[2]) for u in units}) != len(units):
        return False
    if any(u[3] == "D" for u in units):
        return False
    parts = [matter(x) for x in group]
    key = parts[0][0]
    if len({k for k, _, _ in parts}) != 1 or len(key[-1]) < 2:
        return False
    if key[1] == "title" and (len(key[-1]) < 4 or key[-1] in {"請確認一下", "請看一下", "請回覆確認"}):
        return False
    versions = [v for _, v, _ in parts if v is not None]
    docs = {d for _, _, d in parts}
    if "" in docs and len(docs) > 1 and not all(not d or d.endswith("報告") for d in docs):
        return False
    return len(docs - {""}) <= 1 and (not versions or max(versions) - min(versions) <= 1)


def turn(x):
    done = _UNIT.fullmatch(str(x.get("completed_src") or ""))
    src = unit(x)
    if x.get("status") in ("completed", "done") and done and done[1] == src[1]:
        return max(int(src[2]), int(done[2]))
    return int(src[2])


def latest(group):
    """先取可比較的時間，再用來源輪、版本或同系列流水號；分不出就不收。"""
    from hub_feed_rules import ts
    dates = [ts(x.get("completed_at") or x.get("completed") or x.get("asked_at")) for x in group]
    if all(dates) and len(set(dates)) > 1:
        group = [x for x, t in zip(group, dates) if t == max(dates)]
    if all(unit(x) for x in group):
        return max(group, key=turn)
    versions = [matter(x)[1] for x in group]
    if all(v is not None for v in versions):
        group = [x for x, v in zip(group, versions) if v == max(versions)]
    if len(group) == 1:
        return group[0]
    ids = [re.fullmatch(r"([A-Za-z]*)(\d+)", str(x.get("id"))) for x in group]
    if all(ids) and len({m[1] for m in ids}) == 1 and len({int(m[2]) for m in ids}) == len(ids):
        return max(zip(ids, group), key=lambda pair: int(pair[0][2]))[1]


def duplicates(items):
    """同卡可確定先後的同件項目。不同驗收和待裁各自獨立。"""
    groups = {}
    for it in items:
        if it.get("id") is None or it.get("accept") or it.get("kind") == "review" or it.get("status") in RETIRED:
            continue
        groups.setdefault(matter(it)[0], []).append(it)
    for key, group in groups.items():
        if len(group) < 2 or not compatible(group):
            continue
        if key[1] == "title" and not any(x.get("kind") == "todo" for x in group):
            continue
        best = latest(group)
        if best is not None:
            yield best, [x for x in group if x is not best]


def supersede_ops(items, acs):
    """只收可確認已被新版取代的舊待辦。保留舊 ID、來源與內容，不改人工結案或裁決。"""
    for best, older in duplicates(items):
        src = unit(best)
        if not src or src[1] != acs or matter(best)[1] is None:
            continue
        if best.get("status") not in ("completed", "done") and not (best.get("kind") == "todo" and best.get("status") == WAIT):
            continue
        for x in older:
            if not unit(x) or unit(x)[3] != "T" or int(unit(x)[2]) >= int(src[2]) or x.get("kind") != "todo" or x.get("status") != WAIT:
                continue
            if any(x.get(k) for k in ("relays", "intake_src", "answer", "mode_by", "verdict")):
                continue
            yield {"op": "status", "item": str(x["id"]), "did": None, "why": "新版待辦已取代",
                   "set": {"status": "superseded", "superseded_why": "同事項見 %s" % best["id"]}}


def _match(items, uid, title, text, relays):
    hit = next((x for x in items if x.get("src") == uid), None)
    if hit is None and not relays:
        hit = _named(items, uid.split("/")[0], text)
    if hit:
        return hit, False
    new = dict(attrs(title), src=uid, **(relays or {}))
    key = matter(new)[0]
    group = [x for x in items if x.get("status") not in RETIRED and matter(x)[0] == key]
    if not group or not compatible([new, *group]):
        return None, False
    hit = latest(group)
    if not hit or hit.get("id") is None:
        return None, False
    if unit(hit) and int(unit(hit)[2]) > int(unit(new)[2]):
        return hit, False   # 舊白話晚到，不把新版改回去
    if hit.get("status") in CLOSED:
        return None, False
    waiting = hit.get("kind") == "todo" and hit.get("status") == WAIT
    manual = not hit.get("src") and not hit.get("kind") and hit.get("status") in ("pending", "in_progress")
    if hit.get("accept") or hit.get("work_mode") == "review" or not (waiting or manual):
        return None, False
    return hit, True


def same(items, uid, title, text, relays=None):
    return _match(items, uid, title, text, relays)[0]


def _update(hit, uid, title, relays, provisional):
    fields = dict(attrs(title), src=uid, ptr=_ptr(uid), **(relays or {}))
    if provisional:
        fields["provisional"] = "T1"
    if _head(hit) != _head(fields) or hit.get("status") != WAIT:
        fields["asked_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    return fields


def apply_update(tio, data, iid, fields):
    """T1 與白話共用鎖內寫入。先經 op_set 驗證狀態，再移除過期的顯示資料。"""
    fields = dict(fields)
    full = fields["title"]
    fields["title"], short = tio.short_title(full)
    x = tio.op_set(data, iid, fields)
    if short and not str(x.get("note") or "").startswith(full):
        x["note"] = full + ("\n" + str(x["note"]) if x.get("note") else "")
    if "provisional" not in fields:
        x.pop("provisional", None)
    if "asked_at" in fields:
        for k in ("plain", "seen"):
            x.pop(k, None)


def _like(a, b):
    a, b = ({s[i:i + 2] for i in range(len(s) - 1)} for s in (norm(a), norm(b)))
    return 2 * len(a & b) / (len(a) + len(b) or 1)


def _swap(items, uid, title):
    """白話與 T1 的編號不一致：同一輪暫建項裡有標題更像的 → 該項與佔著 uid 的項對調 src。"""
    from hub_ask_gate import alike   # 指標與理由不算字，才比得出是不是同一件
    own = next((x for x in items if x.get("src") == uid and x.get("provisional")), None)
    turn = uid.rsplit("/", 1)[0] + "/T"
    near = max((x for x in items if own and x.get("provisional") and str(x.get("src")).startswith(turn)), key=lambda x: alike(x.get("title"), title), default=None)
    if near is not None and alike(near.get("title"), title) >= max(ALIKE, alike(own.get("title"), title) + 0.01):
        for k in ("src", "ptr"):
            own[k], near[k] = near.get(k), own.get(k)


def drop_doubtful(items, x, title):
    """白話要改掉暫建項標題時：同輪還有別條、標題又不像 → 可能是換了序，拿掉轉述指標（多一塊好過收錯一件）。"""
    from hub_ask_gate import alike
    head = re.match(r".*/[A-Z]", str(x.get("src") or ""))
    if (x.get("relays") and head and alike(x.get("title"), title) < ALIKE
            and any(y is not x and str(y.get("src") or "").startswith(head.group(0)) for y in items)):
        x.pop("relays")
        x.pop("relay_only", None)


def from_t1(acs_dir, draft=None, *, turn=None):
    """指定輪或最新開發端 ai turn 的 `⊢ 你` → [{uid, title, text}]。"""
    import t1_source
    files = (Path(acs_dir) / "turns").glob("**/*-ai.md")
    if draft:
        from itertools import chain
        files = chain((draft[0],), files)
    top = max(((int(m.group(1)), f) for f in files
               for m in [re.match(r"(\d{3,})-ai\.md$", f.name)]
               if m and f.parent.name != "discuss" and (turn is None or int(m.group(1)) == turn)), default=None, key=lambda x: x[0])
    if top is None:
        return []
    n, f = top
    text = draft[1] if draft and f == draft[0] else f.read_text(encoding="utf-8", errors="replace")
    return [{"uid": "%s/%d/T%d" % (Path(acs_dir).name, n, int(b["id"].rsplit(".", 1)[1])), "title": b["title"], "text": b["raw"]}
            for b in t1_source.parse(text, n)
            if b["kind"] == "todo" and not IDLE_RE.search(LEAD_RE.sub("", b["title"]))]


def ops(items, todos, relay_by_uid=None):
    """T1 待辦 → 要新建的 op（形狀同 item_sync.plan_on）。同一輪內重複的也只建一次。"""
    seen, out, repeated = list(items), [], set()
    for t in todos:
        relays = (relay_by_uid or {}).get(t["uid"], {})
        line = (t["uid"].rsplit("/", 1)[0], t["title"], t["text"], tuple(relays.get("relays") or ()))
        if line in repeated:
            continue
        repeated.add(line)
        hit, reuse = _match(seen, t["uid"], t["title"], t["text"], relays)
        if reuse:
            fields = _update(hit, t["uid"], t["title"], relays, True)
            out.append({"op": "link", "did": t["uid"].rsplit("/", 1)[1], "item": str(hit["id"]),
                        "why": "同事項更新", "set": fields})
            seen = [dict(x, **fields) if x is hit else x for x in seen]
        elif hit is None:
            a = attrs(t["title"])
            a.update(relays)
            seen.append(dict(a, src=t["uid"]))
            title = a.pop("title")
            out.append({"op": "create", "did": t["uid"].rsplit("/", 1)[1], "title": title,
                        "set": dict(a, src=t["uid"], ptr=_ptr(t["uid"]), provisional="T1")})
    return out


def _ptr(uid):
    import item_acceptance
    return item_acceptance.ptr_of(uid)


def bind(tl, uid, b, moves, apply=False, relays=None):
    """白話待辦塊 → (動作, item id｜None)。moves(item)＝這塊隨後會把該 item 推成待你動作（notify_writeback）→ 不另建。"""
    import hub_ledgers as hl
    import json
    title, text, got = b["title"], b["title"] + "\n" + b["body"], {}

    def step(d, write):
        items = d.setdefault("items", [])
        _swap(items, uid, title)
        x = next((y for y in items if moves(y)), None)
        x, reuse = (x, False) if x else _match(items, uid, title, text, relays)
        if x is None:
            got.update(act="bound" if write else "would-bind")
            if write:
                extra = attrs(title)
                head = extra.pop("title")
                extra.update(relays or {}, src=uid, ptr=_ptr(uid))
                x = tio.op_add(d, title=head, extra=extra)
        elif reuse:
            got.update(act="adopted" if write else "would-adopt")
            if write:
                apply_update(tio, d, x["id"], _update(x, uid, title, relays, False))
        elif x.get("src") == uid and x.get("provisional"):
            got.update(act="adopted" if write else "would-adopt")
            if write:
                x.pop("provisional")
                drop_doubtful(items, x, title)
                x["title"] = attrs(title)["title"]
        else:
            got.update(act="exists")
        got["id"] = x and str(x.get("id"))

    tio = hl._tasklist_io()
    step(json.loads(Path(tl).read_text(encoding="utf-8")), False)
    if apply and tio is not None and got["act"] != "exists":
        tio.update(str(tl), lambda d: step(d, True), touch=True, reorder=True)
    return got["act"], got["id"]
