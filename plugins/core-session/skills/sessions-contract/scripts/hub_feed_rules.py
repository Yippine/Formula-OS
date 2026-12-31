#!/usr/bin/env python3
"""hub_feed_rules.py — 首頁帳的入帳與退出規則（i68 A 段；純函式，不碰檔案，now 由參數傳入）。

定義：單位＝task item，uid＝`{acs}#{item id}`；帳＝hub-scroll.json 的 task 段，只記狀態、看過沒、出現過幾天，標題與白話現讀 TASKLIST。
規則：open 只收系統提的、看過就退；done 都收、看過一次才退；你回過話、該卡之後改寫了白話＝有答案，再出現一次；none 永不入帳；首次建帳時已完成的＝baseline，視同看過。
架構：sync 產「要寫的列」→ hub_ledgers.record(scope=task)；merged 把同一批列套進記憶體，乾跑與真寫看到同一份。
流程：recs（hub_feed_src）＋view → sync → merged → pending → hub_feed_rank。test=tests/test_hub_feed.py
"""
import datetime as dt
import hashlib
import json
import re

OPEN_ST = {"pending", "in_progress", "blocked", "ui_pause", "created", "patched", "failed"}   # 後三個＝TASKLIST 白名單裡「還沒做完」的舊值
DONE_ST = {"completed", "done", "awaiting_review", "awaiting_acceptance"}
PLAIN_KEYS = {"open": ("背景", "現況", "建議"), "done": ("背景", "問題", "結果")}
ASK_SRC = re.compile(r"/\d+/D\d*(?![A-Za-z])")
NO_VERDICT = {"", "none", "unlabeled", "silent", "pending"}
MARK = "#*"   # `{acs}#*`＝這張卡已建過帳（baseline 只在建帳那次標）


def segment(status):
    s = str(status or "pending")
    return "open" if s in OPEN_ST else "done" if s in DONE_ST else "none"


def is_todo(it):
    """要使用者親手做的事（todo_items 建的；kind=todo 而沒有 origin_by 的是 AI 自己的舊工作項）。"""
    return it.get("kind") == "todo" and it.get("origin_by") == "system"


def is_ask(it):
    return is_todo(it) or bool(ASK_SRC.search(str(it.get("src") or ""))) or "review" in (it.get("kind"), it.get("work_mode"))


def origin(it):
    """判不出＝user：最多晚到完成時才看到；反過來會拿使用者自己的要求再問他。"""
    if it.get("origin_by") in ("system", "ai") or ASK_SRC.search(str(it.get("src") or "")):
        return "system"
    return "system" if it.get("kind") == "review" and it.get("phase") == "proposed" else "user"


def open_evidence(it):
    """這一項在 TASKLIST 上已有「看過」的證據（舊流程記的）。"""
    return bool(it.get("seen")) or str(it.get("verdict") or "").strip().lower() not in NO_VERDICT


def ts(v):
    """寬鬆解析時間（只有日期、缺時區都收）→ aware datetime｜None。"""
    try:
        d = dt.datetime.fromisoformat(str(v))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone(dt.timedelta(hours=8)))


def iso(d):
    return d.isoformat(timespec="seconds")


def _enter(rec, seg, now, first, base):
    it = rec["item"]
    if seg == "none" or (seg == "open" and (origin(it) == "user" or open_evidence(it))):
        return None
    since = rec.get("since") if first else iso(now)   # 建帳當下不知道狀態何時變的 → 用來源輪時間；查不到就留空（不算新）
    row = {"uid": rec["uid"], "status": str(it.get("status") or "pending"), "entered_ts": iso(now), "status_ts": since}
    if seg == "done" and base:
        row["baseline"] = True
    return {k: v for k, v in row.items() if v is not None}


def _change(rec, seg, cur, now):
    it, up = rec["item"], {}
    st, was = str(it.get("status") or "pending"), segment(cur.get("status"))
    if cur.get("status") != st:
        up["status"] = st
    if seg != was and seg != "none":
        up.update(status_ts=iso(now), shown_days=0)
        if was == "open" and cur.get("baseline"):   # 重開過又做完＝新的完成，不再是舊帳
            up["baseline"] = False
    if cur.get("asked") and seg != "none" and plain_sig(it) != cur["asked"]:   # 你問過或回過話，之後該卡改了白話＝有答案，再給你看一次
        up.update(asked="", answered=True, status_ts=iso(now), shown_days=0)
    if seg == "open" and is_todo(it) and cur.get("seen_open_ts"):
        asked, seen = ts(it.get("asked_at")), ts(cur["seen_open_ts"])
        if asked and seen and asked > seen:
            up.update(seen_open_ts="", status_ts=iso(now), shown_days=0)
    if seg == "open" and open_evidence(it) and not cur.get("seen_open_ts"):
        up["seen_open_ts"] = iso(now)
    return dict(up, uid=rec["uid"]) if up else None


def sync(view, recs, cards, now):
    """→ 要寫進帳的列。cards＝這次讀得到 TASKLIST 的卡（讀不到的卡一列都不動）。"""
    marks = [ts(r.get("entered_ts")) for u, r in view.items() if u.endswith(MARK)]
    boot = min((m for m in marks if m), default=None)
    first = {a: a + MARK not in view for a in cards}
    # 帳建好之後才開的新卡，完成項是新消息；之後才接管的舊卡，既有完成項仍是舊帳
    base = {a: first[a] and (boot is None or a[:6] < boot.strftime("%y%m%d")) for a in cards}
    rows, have = [], set()
    for rec in recs:
        have.add(rec["uid"])
        seg, cur, a = segment(rec["item"].get("status")), view.get(rec["uid"]), rec["acs"]
        row = _enter(rec, seg, now, first[a], base[a]) if cur is None else _change(rec, seg, cur, now)
        if row:
            rows.append(row)
    for u, r in view.items():
        a = u.split("#")[0]
        if a in first and not u.endswith(MARK) and u not in have and r.get("status") != "gone":
            rows.append({"uid": u, "status": "gone"})
    return rows + [{"uid": a + MARK, "status": "card", "entered_ts": iso(now)} for a in cards if first[a]]


def merged(view, rows):
    out = {u: dict(r) for u, r in view.items()}
    for r in rows:
        out.setdefault(r["uid"], {}).update(r)
    return out


def waiting(row, it):
    """這一項還等使用者看嗎。"""
    if row is None:
        return False
    seg = segment(it.get("status"))
    if row.get("answered") and seg != "none":
        return True
    if seg == "open":
        return origin(it) == "system" and not row.get("seen_open_ts") and not open_evidence(it)
    if seg != "done" or row.get("baseline"):
        return False
    seen, since = ts(row.get("seen_done_ts")), ts(row.get("status_ts"))
    return seen is None or (since is not None and seen < since)


def pending(view, recs):
    return [r for r in recs if waiting(view.get(r["uid"]), r["item"])]


def seen_row(uid, seg, now):
    return {"uid": uid, "seen_%s_ts" % seg: iso(now), "answered": False}


def plain_sig(it):
    """這一項現在白話的指紋：分得出「你回話之後，該卡有沒有改寫過」。"""
    return hashlib.sha1(json.dumps(it.get("plain") or {}, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12]


def plain_ok(plain, seg):
    """item.plain 合不合這一段的鍵（做完了還留著提問時的白話＝過期，當作缺）。"""
    keys = PLAIN_KEYS.get(seg)
    return bool(keys) and isinstance(plain, dict) and set(plain) == set(keys) and all(str(plain[k] or "").strip() for k in keys)
