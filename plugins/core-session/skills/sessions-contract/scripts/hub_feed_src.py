#!/usr/bin/env python3
"""hub_feed_src.py — 首頁的來源讀取（i68 A 段；只讀不寫）：接管卡 → TASKLIST item → 白話。

定義：rec＝{uid, acs, card, task, id, item, link, since, wrote}；同一份 TASKLIST 被多張卡共用 → 只歸 ACS 編號最早的那張，一個 item 只有一個 uid。
規則：中心轉述子卡的項目，指標對得到子卡那一項 → 只留子卡的（同一題不出兩塊；對的是編號，不比文字）；有 relays 欄的另看子卡那塊是否真的上首頁（relayed）；
  讀不到的卡列進 missing、不當成項目消失；舊白話只從 item.src 指到的那一塊取，直接讀該輪白話檔（不載入 SCROLL.json）。
架構：taken 走 hub_collect.taken_cards；load 給 hub_feed_rules.sync；plain_lines 給渲染。test=tests/test_hub_feed.py
"""
import functools
import importlib.util
import json
import re
from pathlib import Path

import hub_feed_rules as ru

SRC_RE = re.compile(r"^(\d{6}-[a-z0-9-]+)/(\d+)/([A-Z])(\d+)$")
HEAD_RE = re.compile(r"^##\s+([A-Z])(\d+)(?:\.(\d+))?\s*｜\s*(.*)$")
PTR_RE = re.compile(r"\[(\d{6}-[a-z0-9-]+)\s*\|\s*0*(\d+)(?:\s*\|\s*([A-Z])(\d+)(?:\.(\d+))?)?\s*\](?:\([^)]*\)\s*\|\s*([A-Z])(\d+)(?:\.(\d+))?)?")
KIND_RE = re.compile(r"^(?:[A-Z]\d+(?:\.\d+)?\s+)?[^\w〈「（［]*(?:要你決定|要你做|要你知悉|待裁|待批|裁決|待辦|通知|提醒|優化|觀察)\s*[：:]\s*|^[A-Z]\d+\.\d+\s+")
_MEMO = {}


def _sig(card):
    """清單檔、回合目錄與各回合檔的修改時間和大小沒變＝裁決沒變，不必重讀上百個檔的內容。"""
    turns = card / "turns"
    paths = [card / "SESSIONLIST.json", turns, *sorted(turns.rglob("*"))]
    return [[str(p.relative_to(card)), st.st_mtime_ns, st.st_size] for p in paths if p.exists() for st in (p.stat(),)]


def _refused_uids(card, root):
    """這張卡裡最新裁決是駁回或作廢的題 → 單位鍵集合。讀不到就回空集合（寧可多一塊，不可少一件事）。
    結果依指紋存在 {中心所在 .ai-core}/tmp/hub-refused.json（可隨時刪；沒有 tmp 目錄就不存）。"""
    try:
        import decision_ledger as DL
        import fsio
        import item_sync
        import scroll_hash_memo
        cache, key = root / "tmp" / "hub-refused.json", str(card)
        sig = [scroll_hash_memo.code_token(), _sig(card)]
        rows = _json(cache)
        rows = rows if isinstance(rows, dict) else {}
        hit = rows.get(key)
        if isinstance(hit, list) and len(hit) == 2 and hit[0] == sig:
            return set(hit[1])
        out = {item_sync.uid_of(card.name, r["id"], r["turn"]) for r in DL.build(card) if r["verdict"] in ("reject", "void")}
        if cache.parent.is_dir():
            rows[key] = [sig, sorted(out)]
            fsio._atomic_write(cache, json.dumps(rows, ensure_ascii=False))
        return out
    except Exception:  # noqa: BLE001
        return set()


def refused(rec, memo, root, row=None):
    """這一項還掛在待裁，但同卡裁決帳已駁回或作廢（開發端還沒同步清單）。只決定首頁顯不顯示，不改清單。
    清單已記下這個裁決（同步後又重開）、或你回話後有新答案（row.answered）的不收。"""
    src, acs = str(rec["item"].get("src") or ""), rec["acs"]
    if (row or {}).get("answered") or rec["item"].get("verdict") in ("reject", "void"):
        return False
    if ru.segment(rec["item"].get("status")) != "open" or not re.fullmatch(re.escape(acs) + r"/\d+/D\d+", src):
        return False
    if acs not in memo:
        card = rec["sessions"] / acs
        memo[acs] = _refused_uids(card if card.is_dir() else rec["sessions"] / "archived" / acs, root)
    return src in memo[acs]


def taken(hub):
    """本中心接管的卡 → [{acs, card, dir}]（同一 ACS 只留第一張）。"""
    import hub_collect as hc
    out = {}
    for c in hc.taken_cards(hub):
        for a in c["acs"] if c["taken"] else ():
            a = a.split(":")[-1]
            d = None if a in out else hc._child_dir(c["repo"], a)
            if d is not None:
                out[a] = {"acs": a, "card": c["card"], "dir": d}
    return list(out.values())


def _root(d):
    return d.parents[2] if d.parent.name == "archived" else d.parents[1]


def _json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _turns(d):
    """→ ({輪: 時間字串}, 使用者最近一次在這張卡寫字的時間)。"""
    at, wrote = {}, None
    for t in (_json(Path(d) / "SESSIONLIST.json") or {}).get("turns") or []:
        if not isinstance(t, dict) or not str(t.get("index") or "").isdigit():
            continue
        at[int(t["index"])] = t.get("created")
        if t.get("user") or t.get("writer") == "main":
            w = ru.ts(t.get("created"))
            wrote = max(filter(None, (wrote, w)), default=None)
    return at, wrote


def _since(it, acs, at):
    for k in ("completed_at", "completed"):
        d = ru.ts(it.get(k)) if isinstance(it.get(k), str) else None
        if d:
            return ru.iso(d)
    m = re.match(r"(?:(\d{6}-[a-z0-9-]+)/)?0*(\d+)(?:/|$)", str(it.get("src") or ""))
    d = ru.ts(at.get(int(m.group(2)))) if m and m.group(1) in (None, acs) else None
    return ru.iso(d) if d else None


def _link(f, home):
    try:
        return "/.ai-core/%s" % f.relative_to(home)
    except ValueError:
        return str(f)


UID_MAX = 160   # 同 hub-scroll 型別 fields.uid 的 maxLength


def load(cards, home, center=None):
    """→ {recs, cards（讀到 TASKLIST 的 acs）, missing, dup_ids, no_id, long_ids, relayed, children}。home＝中心所在的 .ai-core。"""
    from hub_ask_gate import waiting as asking
    from hub_backfill import task_of
    files, missing, children = {}, [], {}
    for c in cards:
        d = Path(c["dir"])
        root = _root(d)
        try:
            task = task_of(root, d.relative_to(root / "sessions"))
            f = root / "tasks" / (task or "-") / "TASKLIST.json"
            if f.is_file():
                files.setdefault(str(f.resolve()), []).append(dict(c, task=task, file=f))
                continue
            why = "沒有 task" if not task else "沒有 TASKLIST"
        except (OSError, ValueError):
            why = "讀不到子卡 task 或 TASKLIST"
        missing.append({"acs": c["acs"], "why": why})
    out = {"recs": [], "cards": [], "missing": missing, "dup_ids": [], "no_id": 0, "long_ids": 0, "relayed": 0}
    for group in files.values():
        own = min(group, key=lambda c: c["acs"])
        data = _json(own["file"])
        items = data.get("items") if isinstance(data, dict) else None
        if not isinstance(items, list):
            missing.append({"acs": own["acs"], "why": "TASKLIST 讀不懂"})
            continue
        out["cards"].append(own["acs"])
        at = _turns(own["dir"])[0]
        wrote = max(filter(None, (_turns(c["dir"])[1] for c in group)), default=None)
        have = set()
        for it in items:
            if not isinstance(it, dict) or it.get("id") in (None, ""):
                out["no_id"] += 1
                continue
            uid = "%s#%s" % (own["acs"], it["id"])
            if len(uid) > UID_MAX:   # 帳收不下；略過這一項並回報，不讓整頁產不出來
                out["long_ids"] += 1
                continue
            if uid in have:
                out["dup_ids"].append(uid)
                continue
            have.add(uid)
            raw = it
            if ru.is_todo(it) and it.get("status") == "awaiting_acceptance":   # 等你親手做的事＝還沒做完，不是完成通知
                it = dict(it, status="pending")
            out["recs"].append({"uid": uid, "acs": own["acs"], "card": own["card"], "task": own["task"], "id": str(it["id"]), "item": it,
                                "link": _link(own["file"], home), "file": str(own["file"]), "since": _since(it, own["acs"], at), "wrote": wrote, "asking": asking(raw),
                                "sessions": _root(Path(own["dir"])) / "sessions"})
            if own["acs"] != center:
                for c in group:
                    children.setdefault(c["acs"], []).append((raw, out["recs"][-1]))
    keep = _without_legacy_relays(out["recs"], center)
    out.update(recs=keep, children=children, relayed=len(out["recs"]) - len(keep))
    return out


# 只認明確指名的陳述，避免「未取代」「是否推翻」或編號前綴誤中。
_DOUBT = re.compile(r"[不未沒否無勿別暫待裁嗎若仍？?]|要你決定|如果|評估|考慮|提案|建議|駁回|作廢|撤回|取消|失敗|放棄|維持|照舊|原案|還原|改天")
_REPLACEMENT = re.compile(r"(?:已經?)?(?:取代|推翻)\s*([Ii]\d+)(?:\s*[，,：:]\s*改[用刷為成採][^，,。；;（）()]{1,20})?[。.]?")


def _replacement_ids(item):
    """只認「結果」整欄就是這句陳述；標題、note 常寫提案，不作依據，但任一欄存疑就整項不算。"""
    plain = item.get("plain")
    result = str((plain.get("結果") if isinstance(plain, dict) else None) or "").strip()
    match = _REPLACEMENT.fullmatch(result)
    if match and not any(_DOUBT.search(KIND_RE.sub("", str(v or "").strip())) for v in (item.get("title"), item.get("note"), result)):
        yield match[1]


def _replaced(items):
    """只在首頁收起同卡較早的項目，不產生 TASKLIST 操作。"""
    import todo_items as todos

    by_id = {str(x["id"]): x for x in items}
    for new in items:
        verdict = str(new.get("verdict") or "").strip().lower()
        if new.get("status") not in ("completed", "done") or verdict not in ("", "accept"):
            continue
        if ru.is_ask(new) and not ru.is_todo(new) and verdict != "accept":
            continue   # 提問被結案不等於同意取代
        for iid in _replacement_ids(new):
            old = by_id.get(iid)
            if not old or old is new or old.get("accept") != new.get("accept"):
                continue
            if old.get("relays") != new.get("relays") or ru.is_ask(old) and not ru.is_todo(old):
                continue
            if old.get("src") or new.get("src"):
                a, b = todos.unit(old), todos.unit(new)
                if not a or not b or a[1] != b[1] or todos.turn(old) >= todos.turn(new):
                    continue
            if todos.latest([old, new]) is new:
                yield iid, str(new["id"])


def _listed_replacements(items):
    """結構化編號直接指定讓位關係 →（舊, 新）；無效清單整張不算。"""
    ids = {str(x["id"]) for x in items}
    for item in items:
        refs, iid = item.get("replaces"), str(item["id"])
        if item.get("status") != "completed" or str(item.get("verdict") or "").strip().lower() in ("reject", "void"):
            continue
        if not isinstance(refs, list) or any(type(r) not in (str, int) or str(r) not in ids or str(r) == iid for r in refs):
            continue
        for ref in map(str, refs):
            yield ref, iid


def _superseded(edges):
    """各來源的（舊, 新）合成一張圖再判定：互相取代的項目及其下游全部保留。"""
    from graphlib import CycleError, TopologicalSorter

    graph, targets = TopologicalSorter(), set()
    for old, new in edges:
        graph.add(old, new)
        targets.add(old)
    try:
        graph.prepare()
    except CycleError:
        pass   # get_ready 仍會給出不受循環影響的項目
    while graph.is_active():
        ready = graph.get_ready()
        yield from (iid for iid in ready if iid in targets)
        graph.done(*ready)


def latest_per_matter(recs):
    """先在同卡選最新，再判已讀；舊項仍可查詢、回覆，讀掉最新項也不讓舊項補位。"""
    import todo_items as todos

    cards = {}
    for r in recs:
        cards.setdefault(r["acs"], []).append(r["item"])
    old = set()
    for acs, items in cards.items():
        active = [x for x in items if ru.segment(x.get("status")) != "none"]
        edges = [(str(x["id"]), str(best["id"])) for best, older in todos.duplicates(active) for x in older]
        edges += list(_replaced(active)) + list(_listed_replacements(items))
        old.update((acs, iid) for iid in _superseded(edges))
    return [r for r in recs if (r["acs"], r["id"]) not in old]


def child_rec(children, relay):
    """`{acs}#{id}` → 子卡那一項的 rec｜None（未接管、讀不到、查不到）。"""
    from hub_ask_gate import find_item

    acs, _, iid = relay.partition("#") if isinstance(relay, str) else ("", "", "")
    rows = children.get(acs, ())
    it = find_item([raw for raw, _ in rows], iid) if iid else None
    return None if it is None else next(rec for raw, rec in rows if raw is it)


def relayed(rec, children, view, lines, gone):
    """中心這一項已由子卡代表、可以收起。指到的每一項都要符合其一，否則中心照常顯示（寧可多一塊，不可少一件事）：
    一、子卡那項正在等使用者「回」（hub_ask_gate.waiting，看原始狀態），而且那一塊真的排在首頁上（hub_feed_rules.waiting 且有白話）；
       完成通知、進度塊只是等你「看」，代表不了提問。
    二、relay_only（提問當下就符合一）：之後你看過、回過、駁回作廢或子卡結案＝已處理。"""
    from todo_items import CLOSED

    relays, only = rec["item"].get("relays"), rec["item"].get("relay_only")
    if not isinstance(relays, list) or not relays:
        return False
    for relay in relays:
        child = child_rec(children, relay)
        if child is None:
            return False
        if gone(child):   # 子卡那塊被裁決收起
            if only:   # 純轉述＝提問後才裁掉，已處理
                continue
            return False   # 提問時就收著＝中心這一項是新問題
        row, it = view.get(child["uid"]) or {}, child["item"]
        if only and it.get("status") in CLOSED:
            continue
        if ru.waiting(row, it):
            if not ((only or child["asking"]) and lines(child)):
                return False
        elif not (only and (row.get("seen_open_ts") or row.get("seen_done_ts") or ru.open_evidence(it))):
            return False
    return True


def _src_key(src):
    m = SRC_RE.match(str(src or ""))
    return (m.group(1), int(m.group(2)), m.group(3), int(m.group(4))) if m else None


def _ptr(text):
    """文字裡第一個卡片指標 → (acs, 輪, 字母, 第幾項)；沒寫到項目的後兩格為 None｜None。"""
    m = PTR_RE.search(text or "")
    if not m:
        return None
    letter, a, b = (m.group(3), m.group(4), m.group(5)) if m.group(3) else (m.group(6), m.group(7), m.group(8))
    return m.group(1), int(m.group(2)), letter, int(b or a) if letter else None


def _relay_key(rec):
    """中心這一項轉述的是哪張子卡的哪一項（標題的指標；標題沒寫到項目才看原塊註解）｜None。"""
    p = _ptr(str(rec["item"].get("title") or ""))
    if p and p[2]:
        return p
    q = _ptr(_block(rec)[1])
    return q if q and (p is None or p[:2] == q[:2]) else None


def _without_legacy_relays(recs, center):
    relays = {r["uid"]: key for r in recs if r["acs"] == center and (key := _relay_key(r))}
    if not relays:
        return recs
    targets = set(relays.values())
    children = [r for r in recs if r["acs"] != center]
    latest = {r["uid"] for r in latest_per_matter(children)}
    handled = {key for r in children if (key := _src_key(r["item"].get("src"))) in targets
               and (r["uid"] not in latest or _legacy_relay(r))}
    return [r for r in recs if relays.get(r["uid"]) not in handled]


def _legacy_relay(child):
    """舊指標指到同一題，子卡有可讀內容或已處理才收中心轉述。"""
    from todo_items import CLOSED

    item = child["item"]
    return (item.get("status") in CLOSED | {"in_progress"} or ru.open_evidence(item)
            or bool(child["asking"] and (plain_lines(child) or review_body(child, []) is not None)))


def _file_lines(p):
    k = str(p)
    if k not in _MEMO:
        try:
            st = p.stat()
            _MEMO[k] = (st.st_mtime_ns, p.read_text(encoding="utf-8").splitlines())
        except OSError:
            _MEMO[k] = (0, [])
    return _MEMO[k][1]


def _pick(heads, key):
    """同一輪白話裡是 key 那一項的標題行號｜None。中心轉述的標題帶子卡輪號：只有唯一一塊同項號才認。"""
    hit = [(i, h) for i, h in heads if h and h.group(1) == key[2] and int(h.group(3) or h.group(2)) == key[3]]
    exact = [i for i, h in hit if not h.group(3) or int(h.group(2)) == key[1]]
    return exact[0] if exact else hit[0][0] if len(hit) == 1 else None


def _block(rec):
    """item.src 指到的舊白話塊 → (標題, 註解, 本文行)；查不到＝("", "", [])。"""
    if "_block" in rec:
        return rec["_block"]
    it = rec["item"]
    done = it.get("completed_src") if it.get("status") in ("completed", "done") else None
    rec["_block"], key = ("", "", []), _src_key(done or it.get("src"))
    if key:
        name = "%03d-ai.plain" % key[1] + ".md"
        lines = next((x for x in (_file_lines(rec["sessions"] / key[0] / "turns" / sub / name) for sub in ("", "develop", "discuss")) if x), [])
        heads = [(i, HEAD_RE.match(x)) for i, x in enumerate(lines) if x.startswith("## ")]
        at = _pick(heads, key)
        if at is not None:
            body = lines[at + 1:next((i for i, _h in heads if i > at), len(lines))]
            rec["_block"] = (HEAD_RE.match(lines[at]).group(4), " ".join(x for x in body if x.lstrip().startswith("<!--")),
                             [x for x in body if x.strip() and x.strip() != "---" and not x.lstrip().startswith("<!--")])
    return rec["_block"]


def _legacy(rec):
    """舊白話塊本文；標題指的卡和塊註解的來源卡不同＝編號對錯塊，不借用。"""
    head, note, body = _block(rec)
    if _crossed(rec, note):
        return "", []
    return head, ["  " + x if x.startswith("#") else x for x in body]


def _crossed(rec, note):
    a, b = _ptr(str(rec["item"].get("title") or "")), _ptr(note)
    return bool(a and b and a[0] != b[0])


def clean(text):
    return re.sub(r"<!--.*?-->", "", text, flags=re.S).replace("<!--", "<! --")   # 沒關閉的只拆開記號，後面的字都留著


OWN_RE = re.compile(r"\s*中心自己的\s*[（(](?:[^()（）]|[（(][^()（）]*[）)])*(?:[）)]|$)")


def display(text):
    t = KIND_RE.sub("", " ".join(clean(text).split()))
    t = OWN_RE.sub("", t)   # 中心提問理由只給寫入檢查看（hub_ask_gate），不上使用者的標題；標題存檔截短時可能沒有收尾括號
    t = re.sub(r"\[[\w.-]+\s*\|\s*\d+(?:\s*\|[^\]]*)?(?:\](?:\((?:[^()]|\([^()]*\))*(?:\)|$))?(?:\s*\|\s*[A-Z]\d+(?:\.\d+)?)?|$)", "", t)
    t = re.sub(r"[［\[（(]\s*[］\]）)]|[［\[（(]\s*$", "", t)
    return " ".join(t.split())


def title(rec):
    """只清理顯示文字，保留原標題供版本比對。"""
    raw = str(rec["item"].get("title") or "")
    if rec["item"].get("relays"):
        from hub_ask_gate import without_refs
        raw = without_refs(raw)
    t = display(raw)
    if not t and "[" in raw:
        t = display(_legacy(rec)[0])
    return t or "（無標題）"


@functools.lru_cache(maxsize=1)
def _formatter():
    import sv_config
    path = sv_config.xpkg_path("text-to-readable", "scripts/text_to_readable.py")
    if path:
        try:
            spec = importlib.util.spec_from_file_location("text_to_readable", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod.reflow_doc
        except (ImportError, OSError, SystemExit, AttributeError):
            return None


def readable(lines):
    fn = _formatter()
    text = clean("\n".join(lines))
    if not fn:
        return text.splitlines()
    text = re.sub(r"(?m)^ +(?=## |---$)", r"\\", text)
    return fn(text, True, None, en=True).splitlines()


def plain_lines(rec, *, raw=False):
    """這一項現在能給使用者看的白話（markdown 行）｜[]＝缺白話。完成項只認有「結果」的舊塊，不拿提問當完成。"""
    seg, p = ru.segment(rec["item"].get("status")), rec["item"].get("plain")
    if ru.plain_ok(p, seg):
        out = []
        for k in ru.PLAIN_KEYS[seg]:
            v = [x.rstrip() for x in str(p[k]).strip().splitlines()]
            out += ["- **%s**：%s" % (k, v[0])] + ["  " + x for x in v[1:] if x]
        return out if raw else readable(out)
    body = _legacy(rec)[1]
    key = "**結果**" if seg == "done" else "**背景**"
    return (body if raw else readable(body)) if any(key in x for x in body) else []


def review_lines(rec):
    """從原始 T1 該項取內容，供未產白話的待審塊使用。"""
    from t1_source import ask_lines

    key = _src_key(rec["item"].get("src"))
    if key is None:
        return []
    acs, turn, letter, number = key
    for root in (rec["sessions"], rec["sessions"] / "archived"):
        for sub in ("develop", "", "discuss"):
            path = root / acs / "turns" / sub / ("%03d-ai.md" % turn)
            lines = _file_lines(path)
            if lines:
                return ask_lines("\n".join(lines), turn, letter, number)
    return []


def review_body(rec, lines):
    """同項仍待裁／待審才取白話或原 T1；None 表示走一般首頁預算。"""
    from hub_ledgers import _tasklist_io

    item = rec["item"]
    status = item.get("status") or "pending"
    if status not in ("pending", "awaiting_review", "awaiting_acceptance"):
        return None
    if status == "pending" and not ru.is_ask(item):
        return None
    if not ru.plain_ok(item.get("plain"), ru.segment(status)) and _crossed(rec, _block(rec)[1]):
        return None
    tio = _tasklist_io()
    if tio is None:
        return None
    title = str(item.get("title") or "")
    original = plain_lines(rec, raw=True) if lines else review_lines(rec)
    if tio.has_artifact("\n".join([title, *original])):
        return lines or readable(original)
    return None
