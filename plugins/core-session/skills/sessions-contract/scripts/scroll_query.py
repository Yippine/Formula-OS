#!/usr/bin/env python3
"""scroll_query.py — 中心卷軸＝單位表上的一個查詢（ScrollQuery）。擁有者：卡 260101-demo-0e386e。

使用者回饋。

所有中心由 scroll_visible 判定可見性與排序。scroll.query（dict｜true）提供主題設定，
另供 scroll_moment.request_attr 判斷是否排重整。不變式與案例帳見
`sessions-contract/references/scroll-query-invariants.md`、`.ai-core/hubs/{中心}/scroll-cases.ndjson`。

單位表（table）欄位：uid、card（所屬卡）、topic（主題）、status（狀態）、t（來源時間）。
  status ∈ OPEN＝{改過未送, 待裁, 待你做, 等答, 新回覆}  ∪  CLOSED＝{已裁, 已完成, 已取代, 已回答, 資訊, 判不出}
  select() 對照查詢＝ SELECT uid WHERE status ∈ OPEN AND (topic ∈ topics OR status＝新回覆) AND 非你親手藏／稍後再看  ORDER BY topic 序, status 序, t DESC
  （261112 起 run／report 走 scroll_select.pick：Always ∪ LIMIT ACS 3 × 最新 turn 3 × 六類序；select() 留作舊式對照與測試）
狀態只由事實推導（裁決行、來源卡後續輪次、完成點名、你的動作），不看任何隱藏標籤；「你之後說過話」不是事實（I49 S1）。"""
import json
import re
from pathlib import Path

OPEN = ("改過未送", "待裁", "待你做", "等答", "新回覆", "已答待閱")   # 已答待閱：同新回覆／新待裁——前三分卡照常、其他卡顯示並保留一小時   # 新回覆＝中心 24 小時內寫給你的回覆輪（收編 OwnReplyKeep），不受主題篩選
TAG = "查詢外"
HOLD_TAG = "一小時到期"   # TwoSetLaw：第二套新單位／第一套刷出單位留滿一小時 → 拿下（總帳仍未看）；不在 RELATIONAL，OnScreenStays 放行
EXIT = ("已裁", "已完成", "已取代", "已回答", "進度")   # 來源事實了結（進度＝ProgressOnly 純進度通知）（I49 S1：推導的靜默同意／已回應已刪）；資訊／判不出／OPEN 已呈現者照留
DEFAULT_TOPICS = ["FOS", "拍片"]   # 各中心的主題與順序在 hubs/{中心}.json scroll.query.topics
_UID = re.compile(r"^(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)/0*(?P<n>\d+)(?:/(?P<item>[^/]+))?$")
_PENDING = re.compile(r"^(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)/pending/D0*(?P<n>\d+)\.(?P<k>\d+)$")
USER_KEEP = ("hidden_user", "snoozed", "sent", "deleted", "expired")   # 你的動作（親手藏、稍後再看、送出、刪掉）＝事實，查詢不推翻
_RUN = {}


def _fresh():
    """每次查詢重讀來源卡：本模組與 hub_autohide（_dir_of／todo_done 的 turn 快取）一起清。
    QueryOnly（I49 S2）後舊鏈不再跑，hub_autohide 的快取不會再被它的 apply 順手清掉。"""
    _RUN.clear()
    __import__("hub_autohide")._RUN.clear()


# ------------------------------------------------------------------ 開關與設定
def conf(name):
    """→ {"topics": [...]}｜None（關）。"""
    if not name:
        return None
    try:
        import session_views as sv
        v = sv.scroll_pref(name, "query", None)
    except Exception:  # noqa: BLE001
        return None
    if not v:
        return None
    v = v if isinstance(v, dict) else {}
    return {"topics": list(v.get("topics") or DEFAULT_TOPICS)}


def on(name):
    return conf(name) is not None


# ------------------------------------------------------------------ 來源卡事實
def _dir_of(acs, center_dir):
    import hub_autohide as ah
    return ah._dir_of(acs, center_dir)


def _turns(d):
    """來源卡 turn 檔 → [(n, kind, plain?)]（排序）。"""
    key = ("t", str(d))
    if key not in _RUN:
        import session_views as sv
        t = Path(d) / "turns"
        out = []
        for f in (list(t.glob("*.md")) + list(t.glob("*/*.md"))) if t.is_dir() else []:
            m = sv.TURN_NAME_RE.match(f.name)
            if m:
                out.append((int(m.group("b") or m.group("a")), m.group("kind") or "", bool(m.group("plain")), f))
        _RUN[key] = sorted(out, key=lambda x: x[0])
    return _RUN[key]


def _ai_after(d, n):
    return any(k > n and kind == "ai" for k, kind, _p, _f in _turns(d))


T_HEAD_RE = re.compile(r"(?m)^##[ \t]+(?:⚠️[ \t]*|📌[ \t]*)?T\d+[ \t]*[｜|]")
NO_ACTION_RE = re.compile(r"不用動作|無需你|無須你|不需要你|不必你|免動作|此刻無需")


def _latest_ai(d):
    """來源卡最新 ai 輪號（白話）；「要你做」只算最新一輪列的（每輪 ⊢ 你 都重列現況，沒再列＝已處理或被取代）。"""
    got = [k for k, kind, p, _f in _turns(d) if kind == "ai"]
    return max(got) if got else -1


# CarryTurn：
# 子卡後來寫的交棒／純通知輪沒重列 T 區塊、卻明寫「還在等你的東西不變」→ 不算新的一輪現況，不取代前面未了結的 T。
# 有 T 區塊的輪恆算（每輪 ⊢ 你 都重列現況）；沒 T 也沒延續句的輪照舊取代（例：「做完了」）。
CARRY_RE = re.compile(r"還在等你|仍在等你|等你的[^\n。]{0,20}不變|(?:待辦|要你做)[^\n。]{0,10}(?:不變|照舊|延續)|本窗交棒|換窗接手|沒有新增需要你")


@__import__("pass_memo").memo
def _latest_todo_ai(d):
    """來源卡「能取代舊 T」的最新 ai 輪號：由新到舊跳過延續輪（無 T 區塊且有 CARRY_RE）；讀不到內容＝照算。"""
    texts = {}
    for k, kind, p, f in _turns(d):
        if kind == "ai" and (p or k not in texts):
            texts[k] = f
    for k in sorted(texts, reverse=True):
        try:
            t = texts[k].read_text(encoding="utf-8", errors="replace")
        except OSError:
            return k
        if __import__("scroll_facts").no_unit(t):   # ClaimNotUnit＋免 plain（i18 F9）：只有認領佔位的輪還沒交付結果，不取代舊輪（卡不消失）
            continue
        if T_HEAD_RE.search(t) or not CARRY_RE.search(t):
            return k
    return -1


def _decided(d, did):
    key = ("dec", str(d))
    cache = _RUN.setdefault(key, {})
    if did not in cache:
        import session_views as sv
        import scroll_refs as rf
        cache[did] = bool(sv.decided_ids(d, {did}) or rf.voided_ids(d, {did}))
    return cache[did]


def _src(e, center_dir):
    """→ (acs, n, item)｜None：單位的來源（子卡副本＝自己；中心轉寫＝alias；待批＝pending/D{n}.{k}）。"""
    import hub_autohide as ah
    u = str(ah.src_uid(e, center_dir) or e.get("uid") or "")
    m = _PENDING.match(u) or _PENDING.match(str(e.get("uid") or ""))
    if m:
        return m.group("acs"), int(m.group("n")), "D%s" % m.group("k")
    m = _UID.match(u)
    return (m.group("acs"), int(m.group("n")), str(e.get("item") or m.group("item") or "")) if m else None


def _body(e, center_dir):
    try:
        import scroll_parse as pa
        return pa.raw_body(e, center_dir) or ""
    except Exception:  # noqa: BLE001
        return ""


def status(e, center_dir, asked=(), protect=()):
    """單一狀態判定（不看隱藏標籤）。"""
    s = _status(e, center_dir, asked, protect)
    fo = __import__("hub_focus_own")
    if s in ("資訊", "判不出") and fo.own_reply(e, center_dir) and not fo.shapeless(e, center_dir):   # FreeKind（i12）：對話直出不算新回覆、預設不畫
        return "新回覆"   # I49 S1：你之後又說過話不再推成「已回應」；回覆塊只因你送出／刪塊／隱藏離開
    return s


def _status(e, center_dir, asked=(), protect=()):
    if e["uid"] in protect:
        return "改過未送"
    src = _src(e, center_dir)
    if not src:
        return "判不出"
    acs, n, item = src
    d = _dir_of(acs, center_dir)
    if d is None or not _turns(d) or n > _turns(d)[-1][0]:
        return "判不出"   # 非 turn 檔單位（附帶報告：檔名日期當 turn 段，如 …/261028/D1）
    if e["uid"] in asked:
        if e.get("answered_at") or "\n答：" in (e.get("ask_body") or ""):   # 舊帳（answered_at 之前答的）：ask_body 已含答案
            return "已答待閱"   # AskHide（i17 A16）：答案已接在塊尾 → 浮出等你閱（不是了結）
        return "已回答" if _ai_after(d, n) else "等答"
    if re.match(r"^D\d+$", item) or e.get("group") == "待批":
        k = item[1:] if re.match(r"^D\d+$", item) else "1"
        if _decided(d, "D%d.%s" % (n, k)):
            return "已裁"
        own = _UID.match(str(e.get("uid") or ""))   # 中心副本自己的編號也查（中心轉寫時重新編號）
        if own and own.group("acs") == Path(center_dir).name and int(own.group("n")) != n \
                and _decided(Path(center_dir), "D%d.%s" % (int(own.group("n")), k)):
            return "已裁"
        if __import__("hub_autohide").patch_answered(d, n, item):
            return "已取代"   # PatchAnswered（work 中心急件 495）：補件單點名、子卡後輪已回＝新版本在後輪
        return "待裁"   # I49 S1：沒有裁決行＝仍待裁；你之後說過話不再推成「靜默同意」
    if re.match(r"^T\d+$", item):
        import hub_autohide as ah
        if ah.todo_done(d, acs, n, item):
            return "已完成"
        if ah.patch_answered(d, n, item):
            return "已取代"
        if n < _latest_todo_ai(d) and carried(d, n, item, _body(e, center_dir)):   # CarryOrStay（中心急件 201）：新輪逐項帶到才算取代
            return "已取代"
        return "資訊" if NO_ACTION_RE.search(_body(e, center_dir)) else "待你做"
    if notice_superseded(acs, n, item, d, center_dir, body=_body(e, center_dir)):
        return "已取代"
    body = _body(e, center_dir) if item else ""
    hpg = __import__("hub_plain_gate")
    if item and (progress_only(body) or hpg.release_block(body) or hpg.setup_block(body)):   # NoSetupNotice：只建卡／轉發無結果＝進度
        return "進度"   # 舊塊也套 NoReleaseNotice（FOS 日常發佈／部署完成或只因他窗卡住）
    if item and tasklist_closed(acs, body, "%s/%d/%s" % (acs, n, item), d, center_dir):
        return "已完成"
    return "資訊"


# ProgressOnly：
# 通知類單位只寫「還在跑／已派／已推播／等回報」、沒有結果也沒有要你動作 → 狀態「進度」（CLOSED、不算新回覆），不上卷軸；
# 結果到了會是同卡新的一輪（NoticeSupersede 同時把這塊標已取代）。有結果字樣或要你做／待裁者不算。
PROGRESS_ONLY_RE = re.compile(r"還在(?:背景)?跑|背景(?:執行|跑)中|仍在(?:執行|進行|跑)|執行中|進行中|已派(?:工|出|給)?|已轉交|已推播|已送出交辦|等(?:待)?(?:回報|結果|子代理|跑完)|跑完(?:再|會)(?:回報|通知)|完成後(?:再|會)?(?:回報|通知)"
                             r"|已開(?:研究|調研|工)|已轉(?:給|送)|已交給|你(?:要求|問|提到|希望|說)(?:的|了|過)?")   # N6：已開研究、已轉給誰、重述你的提問／需求
RESULT_RE = re.compile(r"已完成|完成了|做完|已修|修好|已落地|已提交|已發佈|已上線|結果[：:]|結論|發現|根因|PASS|FAIL|通過|失敗|⊢\s*(?:待裁|待批|你)|請你|要你|你要(?!求)|需要你|請回")


# TaskItemClose：通知／進度類單位綁到的 TASKLIST item（送出時 BindLaw 寫的 src＝uid，
# 或本文點名的 item id 如「（i69）」）全部已結束（completed／skipped／deferred／archived）→ 已完成；腳本讀現況、不靠 AI 比對，
# 讀的是 TASKLIST 當下狀態，所以既往 task 不用回溯也照樣生效。
ITEM_REF_RE = re.compile(r"(?<![\w/.-])(i\d{2,3})(?![\w])")
ITEM_DONE = ("completed", "skipped", "deferred", "archived")


def _tasklist(d):
    key = ("tl", str(d))
    if key not in _RUN:
        items = []
        try:
            import callbacks as _cb
            p = _cb.tasklist_path(d)
            if p is not None:
                items = (json.loads(p.read_text(encoding="utf-8")) or {}).get("items") or []
        except Exception:  # noqa: BLE001 — 讀不到＝不判
            items = []
        _RUN[key] = items
    return _RUN[key]


def tasklist_closed(acs, body, uid, d, center_dir):
    """→ True：綁定（src＝uid）或本文點名的 TASKLIST item 全部已結束；中心自己的單位、D／T 不套（呼叫端已先判）。"""
    if d is None or acs == Path(center_dir).name:
        return False
    items = _tasklist(d)
    if not items:
        return False
    bound = [x for x in items if x.get("src") == uid]
    if not bound:
        ids = set(ITEM_REF_RE.findall(str(body or "")))
        bound = [x for x in items if str(x.get("id")) in ids]
        if not ids or len(bound) != len(ids):
            return False
    return bool(bound) and all(str(x.get("status") or "") in ITEM_DONE for x in bound)


def progress_only(body):
    """→ True：本文只有進度描述（命中 PROGRESS_ONLY_RE、無 RESULT_RE），標題行一併算。"""
    t = str(body or "")
    return bool(t.strip()) and bool(PROGRESS_ONLY_RE.search(t)) and not RESULT_RE.search(t)


def notice_superseded(acs, n, item, d, center_dir, body=None):
    """NoticeSupersede：子卡的通知／進度類單位（非 D／T：
    開跑通知、進度回報、問答……）在同卡之後已有新的一輪（交付了結果；延續輪「還在等你」不算）→ 已被後續取代。
    舊版只認 D／T，這類單位永遠不會過期。中心自己的單位不套（中心每輪都寫，套了會把你的回覆輪拿掉）。"""
    if not item or re.match(r"^[DT]\d+$", item) or acs == Path(center_dir).name or d is None:
        return 0
    k = _latest_todo_ai(d)
    if k > n and not item.startswith("N") and body and USER_ACT_RE.search(body) and not carried(d, n, item, body):
        return 0   # CarryOrStay：帶「⊢ 你／要你做」的非通知塊，新輪沒逐項帶到就不算取代（N 類照 185）
    return k if k > n else 0


USER_ACT_RE = re.compile(r"⊢\s*你|📌\s*要你做|要你做|請你")
_CODE_RE = re.compile(r"`([^`\n]{4,})`")


def carried(d, n, item, body):
    """CarryOrStay（中心急件 201，040/T1 事故：要你下 /squash-release＋push main 沒做，同卡新輪畫上就被當取代拿掉）：
    舊輪的未完成項（T／⊢ 你）只有在同卡更新的 ai 輪逐項重新帶到才算取代 → 帶到的輪號｜0。
    帶到＝①同項完整編號（T040.1／040/T1）；②語意對應：塊內指令／程式碼片段（反引號）過半出現；③塊標題（≥ 8 字）原文出現。"""
    if d is None or not item:
        return 0
    k0 = item[1:] or "1"
    full = re.compile(r"%s0*%d\.%s(?!\d)|(?<!\d)0*%d/%s(?!\d)" % (item[0], n, k0, n, re.escape(item)))
    num = str(n)   # 完整編號必含輪號數字：先做字串比對，省掉大半正則
    toks = list(dict.fromkeys(_CODE_RE.findall(body or "")))
    head = re.search(r"^#+\s*[A-Z]\d*[｜|]\s*(?:📌\s*要你做[：:]\s*)?(.+)$", body or "", re.M)
    title = head.group(1).strip() if head else ""
    for k, kind, p, f in _turns(d):
        if k <= n or kind != "ai":
            continue
        for it, blk in _ai_blocks(f):
            hit = sum(x in blk for x in toks)
            if (num in blk and full.search(blk)) or (toks and hit and hit * 2 >= len(toks)) or (len(title) >= 8 and title in blk):
                CARRIER[(str(d), n, item)] = (k, it)
                return k
    return 0


CARRIER = {}   # (卡目錄, 輪, 項) → (帶到輪, 帶到項｜None)：carried 的副產物，給 _carrier_shown 指認是哪一塊帶到
_BLK_RE = re.compile(r"^#{2,3}\s*([A-Z]\d*)[｜|]", re.M)


@__import__("pass_memo").memo
def _ai_blocks(f):
    try:
        return _blocks(f.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return []


def _blocks(t):
    """→ [(項代號｜None, 區塊文字)]：依「## X1｜」切塊；第一個標題前的前言＝(None, …)。"""
    ms = list(_BLK_RE.finditer(t))
    out = [(None, t[:ms[0].start()] if ms else t)]
    for i, m in enumerate(ms):
        out.append((m.group(1), t[m.start():ms[i + 1].start() if i + 1 < len(ms) else len(t)]))
    return out


def superseded_by(e, center_dir):
    """→ 同卡取代它的最新輪號（0＝沒被取代）；給點名展開標「已被第 N 輪取代」用。"""
    src = _src(e, center_dir)
    if not src:
        return 0
    acs, n, item = src
    if acs == Path(center_dir).name:
        return 0
    d = _dir_of(acs, center_dir)
    if d is None or not _turns(d):
        return 0
    k = _latest_todo_ai(d)
    return k if k > n else 0


# ------------------------------------------------------------------ 主題
def _ontrack(name):
    try:
        import card_rank as cr
        import argparse
        tiers = cr.mainline_tiers(None, argparse.Namespace(hub=name))
    except Exception:  # noqa: BLE001
        tiers = []
    names = {}
    try:
        p = Path("~/.ai-core/config/on-track.json").expanduser()
        for t in (json.loads(p.read_text(encoding="utf-8")).get(name) or {}).get("tiers") or []:
            names[int(t.get("rank", 0))] = t.get("name")
    except Exception:  # noqa: BLE001
        pass
    return [(names.get(r) or str(r), ts) for r, ts in tiers]


def topic_map(name):
    """→ {acs: topic}：名單卡（scroll.focus）＝FOS；其餘依 on-track 主線（卡的 task ∈ 該主線 tasks）；都不中＝其他。"""
    key = ("topics", name)
    if key in _RUN:
        return _RUN[key]
    import hub_collect as hc
    out = {a: "FOS" for a in hc.focus_of(name) or []}
    try:
        import argparse
        import card_rank as cr
        import session_views as sv
        data = sv.yaml.safe_load(Path(sv.cards_path(argparse.Namespace(cards=None, config=None), name)).read_text(encoding="utf-8")) or {}
        tiers = _ontrack(name)
        for repo, cards in data.items():
            if str(repo).startswith("_") or not isinstance(cards, dict):
                continue
            for _c, body in cards.items():
                hit = [tn for tn, ts in tiers if set(cr.card_task_names(body)) & ts]
                for a in cr.card_acs(body):
                    if hit:
                        out.setdefault(a, hit[0])
    except Exception:  # noqa: BLE001
        pass
    _RUN[key] = out
    return out


def topic_of(acs, name):
    return topic_map(name).get(acs, "其他")


# ------------------------------------------------------------------ 查詢
def table(data, center_dir, name, protect=()):
    """單位表：[{uid, card, topic, status, t}]。"""
    import hub_once as ho
    import hub_layout as hl
    import scroll_state as st
    asked = set(st.asked_map(data))
    rows = []
    for e in data.get("entries") or []:
        card = ho.card_acs(e, center_dir)
        try:
            s = status(e, center_dir, asked, protect)
        except Exception:  # noqa: BLE001 — 判不出不浮現
            s = "判不出"
        try:
            t = hl.unit_time(e, center_dir)
        except Exception:  # noqa: BLE001
            t = 0
        if s == "已答待閱":   # 一小時保留自答案接上起算
            t = max(float(t or 0), float(e.get("answered_at") or 0))
        t = max(float(t or 0), __import__("scroll_facts").landed_at(e, data))   # i18 F6：晚到落地的單位照留滿一小時
        rows.append({"uid": e["uid"], "card": card, "topic": topic_of(card, name), "status": s, "t": t,
                     "user": st.state_of(e) in USER_KEEP})
    return rows


def select(rows, topics, protect=()):
    """卷軸＝查詢結果（有序 uid 清單）。"""
    rank = {t: i for i, t in enumerate(topics)}
    hit = [r for r in rows if r["uid"] in protect or (
        r["status"] in OPEN and (r["topic"] in rank or r["status"] in ("新回覆", "已答待閱")) and not r["user"])]
    return [r["uid"] for r in sorted(hit, key=lambda r: (rank.get(r["topic"], len(rank)), OPEN.index(r["status"]), -r["t"]))]


def run(data, center_dir, name, protect=(), record=True):
    """→ 有序 uid 清單｜None（開關關）。LIMIT 子句：
    ACS 前三 → 各最新三 turn → 六類序，未看∧非不顯示案例∧非重複，由 scroll_select 決定（同一開關，不另設）。"""
    c = conf(name)
    if c is None:
        return None
    _fresh()
    import scroll_select as ss
    return ss.pick(data, center_dir, name, table(data, center_dir, name, protect), protect, record=record)


LAST = {}   # 本程序最近一次重排的查詢結果（center_dir → set），供 LineCap 必留與 StaleOut 扣除


def keep(center_dir):
    return set(LAST.get(str(center_dir)) or ())


def mark_superseded(data, center_dir, pinned, clear=True):
    """StaleMark 收斂（中心急件 201「你較晚動作贏」）：點名展開／顯示／置頂的單位一律照畫，不因同卡新輪標已過期
    （舊：pending → expired superseded:N，1045/T1 show 回 rejected）。只清舊版塊首註記鍵。"""
    for e in data.get("entries") or []:   # MarkKeep（i144）：只清舊版整數註記；v2 apply 剛寫的「已被 {承接} 取代」（str）保留，舊版這裡全清＝SupersedeMark 從未上畫面
        if not isinstance(e.get("superseded_by"), str):
            e.pop("superseded_by", None)


def closed_for_expiry(data, e, status, coming=(), center_dir=None):
    """185 L9：哪些「了結」可標已過期——已裁／已完成／已回答／中心改寫落地＝來源事實；已取代只在同卡更新輪已畫在卷軸上（或本次要畫上＝coming）；
    進度（只有進度句）不是了結 → 照規則隱藏。"""
    if status in ("已裁", "已完成", "已回答", "已改寫"):
        return True
    p = (e.get("alias") or e.get("uid") or "").split("/")
    if status == "已取代" and re.match(r"^T\d*$", str(e.get("item") or p[-1])):
        return _carrier_shown(data, e, coming, center_dir)   # CarryOrStay：帶到它的新輪單位已畫上（或本次要畫）才過期，事情至少在一處看得到
    if status == "已取代" and re.match(r"^D\d*$", str(e.get("item") or p[-1])) and not _is_center(data, p[0]):
        return True   # 子卡待裁補件已回（PatchAnswered）＝來源事實
    if status == "已取代":
        n = int(p[1].split("-")[0]) if len(p) > 1 and p[1].split("-")[0].isdigit() else 0
        return _newer_on_screen(data, e, n + 1) or any(_same_card_newer(u, p[0], n) for u in coming)
    return False


def _carrier_shown(data, e, coming=(), center_dir=None):
    """CarryOrStay：T 被新輪逐項帶到 → 帶到的那一輪（carried 輪號）在卷軸上有單位（已畫或本次要畫）才 True。"""
    import scroll_state as st
    src = _src(e, center_dir) if center_dir else None
    if not src:
        return False
    acs, n, item = src
    d = _dir_of(acs, center_dir)
    k = carried(d, n, item, _body(e, center_dir))
    if not k:
        return False
    it = (CARRIER.get((str(d), n, item)) or (k, None))[1]
    coming = set(coming)
    for x in data.get("entries") or []:
        q = _src(x, center_dir) if x.get("alias") or str(x.get("uid", "")).startswith(acs) else None
        if q and q[0] == acs and q[1] == k and (it is None or q[2] == it) and ((st.visible(x) and x.get("rendered")) or x["uid"] in coming):
            return True
    return False


def _is_center(data, acs):
    return bool(acs) and acs == data.get("acs")


def _same_card_newer(uid, acs, n):
    q = str(uid or "").split("/")
    return len(q) > 1 and q[0] == acs and q[1].split("-")[0].isdigit() and int(q[1].split("-")[0]) > n


def _newer_on_screen(data, e, k):
    """L9（使用者沒回也沒叫藏的塊不得無故消失）：同卡第 k 輪（或更新）確有單位畫在卷軸上，舊輪才可過期。"""
    import scroll_state as st
    acs = (e.get("alias") or e.get("uid") or "").split("/")[0]
    for x in data.get("entries") or []:
        p = (x.get("alias") or x.get("uid") or "").split("/")
        if len(p) > 1 and p[0] == acs and p[1].split("-")[0].isdigit() and int(p[1].split("-")[0]) >= k and st.visible(x) and x.get("rendered"):
            return True
    return False


def named_uids(data, center_dir):
    """點名展開（hub.manual 選擇器、單位 manual 標記、ShowWins 總帳 want）點到的單位。"""
    out = {e["uid"] for e in data.get("entries") or [] if e.get("manual") or (e.get("hub") or {}).get("basis") == "manual"}
    try:
        out |= set(_shown_by_you(data, center_dir))
    except Exception:  # noqa: BLE001
        pass
    return out


def _shown_by_you(data, center_dir=None):
    """ShowWins（261113 work 中心急件）：
    `/session-scroll-update show｜expand` 與 hub --add 記在 hub.manual 的選擇器（ExpandTTL 1 小時由 hub_body 管）點到的單位，
    查詢一律保留、排最前；你親手藏／稍後再看／送出／刪掉者不算。舊行為：查詢外照藏，show 回報「重排後變成 hidden_rule（查詢外）」。"""
    import hub_collect as hc
    import scroll_state as st
    specs = (data.get("hub") or {}).get("manual") or []
    want = __import__("scroll_want").wanted(center_dir) if center_dir else set()   # WantLedger：總帳 want∧未看
    out = [e["uid"] for e in data.get("entries") or [] if (e.get("pin_top") or e.get("fresh_pin")) and st.state_of(e) not in USER_KEEP]   # ShowWins 含 top（261120 work 中心 L13）：你 top 的單位＝展開＋置頂；FreshChatPin：最新直答置頂
    if not specs and not want:
        return out
    for e in data.get("entries") or []:
        if e["uid"] in out:
            continue
        if st.state_of(e) in USER_KEEP:
            continue
        hits = [x for x in specs if x.get("acs") and hc._sel_hit(x, e)]
        if e["uid"] not in want and not hits:
            continue
        if e["uid"] not in want and all(x.get("lo") is None for x in hits) and center_dir is not None \
                and status(e, center_dir) in EXIT:
            continue   # C432（261112 案例帳）：整卡展開（只點卡、沒點 turn／item）不打撈來源事實已了結（已裁／完成／取代）的單位；點名到 turn／item 照 ShowWins
        out.append(e["uid"])
    return out


OWNED_TAGS = ("結構補件", "中心版代表", "等答中")   # ShapeOwns（261115）：IdGate／中心彙整自管的標籤，查詢不解藏也不改標
SHAPE_TAG = "結構補件"   # IdGate＋FormGate（scroll_formgate，261123）撤出標籤：寫入閘（I49 S3）之外，可見性層每次重排對所有路徑再判七類結構（溯及既往）


def report(center_dir, name):
    """唯讀檢查（驗收）：會浮現的單位、各狀態計數、以裁決帳獨立複核浮現清單中沒有已裁決項（decided_in_open 應為空）。"""
    c = conf(name)
    if c is None:
        return {"switch": False}
    import scroll as sc
    import session_views as sv
    data = sc.load(center_dir)
    _fresh()
    rows = table(data, center_dir, name)
    import scroll_select as ss
    got = ss.pick(data, center_dir, name, rows, record=False)
    by = {r["uid"]: r for r in rows}
    bad = []
    ents = {e["uid"]: e for e in data.get("entries") or []}
    for u in got:
        src = _src(ents[u], center_dir)
        if src and re.match(r"^D\d+$", src[2]):
            d = _dir_of(src[0], center_dir)
            did = "D%d.%s" % (src[1], src[2][1:])
            if d is not None and sv.decided_ids(d, {did}):
                bad.append({"uid": u, "decided": did})
    from collections import Counter
    return {"switch": True, "topics": c["topics"], "open": [dict(by[u], t=int(by[u]["t"])) for u in got],
            "status_count": dict(Counter(r["status"] for r in rows)), "decided_in_open": bad, "ok": not bad,
            "select": {k: v for k, v in (ss.LAST.get(str(center_dir)) or {}).items() if k != "needs_hub_plain_ids"}}


if __name__ == "__main__":
    import sys
    import session_views as sv
    hub = sys.argv[1] if len(sys.argv) > 1 else "personal"
    print(json.dumps(report(sv.hub_dir(hub) if hasattr(sv, "hub_dir") else Path(sys.argv[2]), hub), ensure_ascii=False, indent=1))
