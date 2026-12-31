#!/usr/bin/env python3
"""item_acceptance.py — hub plain item block ↔ TASKLIST item 連動（261122 hub-system-unify item 12；規格＝workflows/12_r01_research-compare-audit.md §四 P1–P2；
261123 改照 TypeFlowLaw v2，SSOT＝hub_kinds.FLOW）。

TypeFlowLaw v2（使用者 261123）：優化（你沒回＝直接迭代開發）→ 做完：不需你動作＝通知、需你動作＝待辦（不再轉待裁；人審即通知）；
待裁（沒得到你回覆前不可自行啟動）→ 通過後執行完：不需你動作＝通知、需你動作＝待辦。

  ptr_of(uid)             `acs/112/D1` → `{D112.1}`（人讀別名，bind_item 隨綁定寫進 item.ptr；綁定鍵仍是 src＝uid，TASKLIST id 不動）
  sync_from_plain(...)    D68.2（261211）：每份子卡白話落檔（sv_plain.plain_write）自動跑 bind_from_plain＋notify_writeback，不看 hub／卷軸開關
  bind_from_plain(...)    對某 turn 的 plain 優化／待裁／提問塊綁 item：優化（含無標籤提問）初態 in_progress（未回即做）；
                          src 已有 T1 暫建（provisional，item_sync）→ 以白話塊類別接管（D68.3，action＝adopted）；
                          src 已有項且類別／做法／標題不同 → 照白話改（D075.1，action＝synced；你明講過的做法保留，見 _plain_wins）；
                          待裁初態 pending（等你回覆，禁自行啟動；你送出且未駁回＝通過 → hub_ledgers.after_reply 轉 in_progress）
  notify_writeback(...)   類型流轉回寫（CLI 名沿用 notify-writeback）：依該 turn 白話塊的類別推進它綁到／標題點名（i69）且說做完的 item（內文順帶提到不算，RefDoneLaw）——
                            📣 通知塊 ← 優化 item（in_progress，v2）→ completed（優化做完、不需你動作）
                            📌 待辦塊 ← 優化 item（in_progress，v2）→ awaiting_acceptance（優化做完、等你親手動作）
                            📣 通知塊 ← 待裁 item（in_progress，已通過）→ completed（執行完、不需你動作，通知只給你看現況）
                            📌 待辦塊 ← 待裁 item（in_progress，已通過）→ awaiting_acceptance（執行完、等你親手動作）
                          其餘組合 skip 並寫原因（優化不轉待裁；待裁未通過不可當已執行）
  resolve_on_reply(...)   after_reply 掛點：awaiting_review（v2 起不再新寫，舊資料仍處理）／awaiting_acceptance 的 item，你在卷軸回「過」才 completed；回駁回詞 → 退回 in_progress；沉默不動
  on_feed_reply(...)      首頁／搜尋頁送出後推進該項狀態：整句都認得才動（_feed_to 封閉文法），其餘不動、由該卡判讀
卷軸不另造「待你驗收／待你審核」標籤（D037.1 由 TypeFlowLaw 取代）：v2 起優化做完就是 📣 通知／📌 待辦，不再有 ⚖️ 待裁審閱塊。
開關：bind_from_plain／notify_writeback 不看卷軸開關（D68.2：hub 擱置只停送中心與畫卷軸）；卷軸回覆側 after_reply 照舊依 sq.on（work 中心只記已看）。
CLI：python3 hub_ledgers.py {中心} bind-from-plain {acs} {turn} [--apply]｜notify-writeback {acs} {turn} [--apply]（預設乾跑）
"""
import json
import re
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hub_kinds as hk  # noqa: E402
import todo_items  # noqa: E402

AWAIT_ACCEPT, AWAIT_REVIEW = "awaiting_acceptance", "awaiting_review"
AWAITING = (AWAIT_ACCEPT, AWAIT_REVIEW)
BIND_STATUS = {"iterate": "in_progress", "review": "pending"}   # TypeFlowLaw：優化未回即做；待裁未回不啟動
# TypeFlowLaw 回寫表：(白話塊類別, item 類別) → (要求的現況, 目標狀態)
# v2（261123）：優化做完 → 通知（completed）｜待辦（awaiting_acceptance）；待裁塊不再承接優化（AWAIT_REVIEW 只為舊資料保留）
FLOW_WRITE = {("notice", "iterate"): (("pending", "in_progress"), "completed"),
              ("todo", "iterate"): (("pending", "in_progress"), AWAIT_ACCEPT),
              ("notice", "review"): (("in_progress",), "completed"),
              ("todo", "review"): (("in_progress",), AWAIT_ACCEPT),
              ("notice", "todo"): ((AWAIT_ACCEPT,), "completed")}   # 你親手做的事，AI 之後通知「已完成」→ 結案
FLOW_SKIP = {("review", "iterate"): "優化做完寫 📣 通知（人審即通知，TypeFlowLaw v2），不轉待裁"}
PASS_RE = re.compile(r"\s*[>*\-\s]*(?:過|通過|驗收通過|OK|ok|Ok|y|Y|好|可以|同意)(?=$|[\s。.!！，,、：:~～])")
ITEM_REF_RE = re.compile(r"(?<![\w/.-])([iI]\d{2,3})(?![\w])")
# RefDoneLaw（261225）：本文點名多半只是順帶提到（下一步、檔名、「等 i48」），不是做完的證據 → 點名只認塊標題，且標題沒說還沒做完；通知另須明說做完
_DONE_RE = re.compile(r"完成|[做寫修改補搬撈跑收弄][完好]|好了|收尾|結案|結清|上線了|已(?:照[^，。；]{0,12})?(?:執行|修|併|落地|改|補|發佈|發布|提交|上線)")
_UNDONE_RE = re.compile(r"嗎|[？?]|重[開派]|已加|新待辦|記成|還沒|還差|尚未|未(?!來|讀)|沒(?:有)?(?:做|完|修|改|過)|不能|無法|失敗|等[^級同於]{0,12}(?:才|後|再)|下一步|接下來|之後|進度|剩|起跑|開跑|開工|開始|排進|排定|先不|暫緩|一半|部分|第[一二三四五\d]+[步段]")
# 子句只用來限定排除範圍。「、」「和」「與」「及」可以串接同一組編號。
_NOTICE_CLAUSE_RE = re.compile(r"([，,。；;！!｜]|——)")
_NOTICE_REF_START = rf"\s*[`（(【\[]*\s*{ITEM_REF_RE.pattern}"
_NOTICE_ATTACHMENT_RE = re.compile(
    r"(?:另行?|並|也|順帶|同時)\s*(?:同步|提及|提到|附上|參考)"
    r"|(?:^|(?<=完成)|(?<=做完)|(?<=收尾)|(?<=結案))\s*(?:提及|提到|附上"
    rf"|(?:同步|參考)(?={_NOTICE_REF_START}))"
)
_PROSPECTIVE_RE = re.compile(
    r"預計|預定|即將|將於|如果|能否|是否\s*要"
    rf"|等{_NOTICE_REF_START}"
    r"|(?<![申邀])請\s*(?:你\s*)?(?:先|在|於|完成|做完|結案)"
    r"|計畫\s*(?:於|在|要|完成|做完|結案)"
    r"|(?:完成|做完|結案)了?[前後](?=$|[\s）)】\]、和與及]|再|才|就|將|會|可|請|先|仍|執行|部署|發[佈布]|確認|驗收|重跑|合併|上線)"
)
_DROP_RE = re.compile(r"[>\s]*(?:不做|不用做?|不需要|取消)了?[。.!！\s]*")   # 待辦：整句就是不做了
_PTR_RE = re.compile(r"^([A-Z])(\d+)(?:\.(\d+))?$")
_HEAD_ID_RE = re.compile(r"^([QDTRNIW])(?:\d{3,}\.)?(\d+)$")   # 與 scroll_model.ITEM_HEAD_RE 同義：Q034.1 → Q1
_TURN_FILE_RE = re.compile(r"^0*(\d+)-ai\.plain\.md$")


def ptr_of(uid):
    """`acs/112/D1` → `{D112.1}`；item 已帶序號（`D112.1`）原樣包；對不上形狀 → ""。"""
    parts = str(uid).split("/")
    if len(parts) != 3 or not parts[1].isdigit():
        return ""
    m = _PTR_RE.match(parts[2])
    if not m:
        return ""
    if m.group(3):
        return "{%s%s.%s}" % (m.group(1), int(m.group(2)), m.group(3))
    return "{%s%d.%s}" % (m.group(1), int(parts[1]), m.group(2))


def plain_blocks(root, acs, turn):
    """sessions/{acs}/turns/**/{turn}-ai 白話檔 → [{item, bid, title, body, kind}]（item＝卷軸單位鍵 Q1／D1…；無 item 編號的節略過）。"""
    out = []
    for f in sorted((Path(root) / "sessions" / acs / "turns").glob("**/*-ai.plain.md")):
        m = _TURN_FILE_RE.match(f.name)
        if not m or int(m.group(1)) != int(turn):
            continue
        cur, fence = None, False
        for l in f.read_text(encoding="utf-8").split("\n"):
            if l.lstrip().startswith("```"):
                fence = not fence
            h = None if fence or not l.startswith("## ") else hk.HEAD_RE.match(l.strip())
            if l.startswith("## ") and not fence:
                cur = None
                im = _HEAD_ID_RE.match(h.group("id") or "") if h else None
                if im:
                    cur = {"item": im.group(1) + im.group(2), "bid": h.group("id"), "title": h.group("title").strip(), "lines": [l],
                           "kind": hk.bind_kind(h.group("id"), h.group("title"))}
                    out.append(cur)
            elif cur is not None:
                cur["lines"].append(l)
    for b in out:
        b["body"] = "\n".join(b.pop("lines"))
    return out


def _task_list(root, acs):
    import hub_ledgers as hl
    task = hl._task_of(root, acs)
    tl = Path(root) / "tasks" / (task or "-") / "TASKLIST.json"
    return (task, tl) if task and tl.is_file() else (None, None)


def _items(tl):
    try:
        return (json.loads(Path(tl).read_text(encoding="utf-8")) or {}).get("items") or []
    except (OSError, ValueError):
        return []


def _decision_phases(root, acs):
    import phase_ledger
    return phase_ledger.phases(Path(root) / "sessions" / acs)


@contextmanager
def _defer_claim(row):
    """保留來源及原因，釋放後對同一份白話重跑。其他例外仍由原呼叫端處理。"""
    import hub_ledgers as hl
    try:
        yield
    except hl._tasklist_io().ItemClaimGate as err:
        row.update(action="deferred", retryable=True, error=str(err))


def bind_from_plain(root, acs, turn, apply=False):
    """對該 turn 白話的優化／待裁（含無標籤提問）塊綁 TASKLIST item：優化 in_progress、待裁 pending（BIND_STATUS）。→ {task, rows:[{uid,ptr,kind,action,ref}]}；乾跑不寫。"""
    import hub_ledgers as hl
    import item_sync
    task, tl = _task_list(root, acs)
    rows = []
    blocks = plain_blocks(root, acs, turn)
    phases = _decision_phases(root, acs) if tl and any(b["item"].startswith("D") for b in blocks) else []
    have = item_sync.decision_items(acs, phases, _items(tl)) if tl else {}
    approved = None
    relay_by_uid = item_sync.plain_relays(Path(root) / "sessions" / acs, turn, {"%s/%d/%s" % (acs, int(turn), b["item"]): b["title"] for b in blocks}) if tl and blocks else {}
    for b in blocks:
        uid = "%s/%d/%s" % (acs, int(turn), b["item"])
        relays = relay_by_uid.get(uid, {})
        r = {"uid": uid, "ptr": ptr_of(uid), "kind": b["kind"], "title": b["title"][:60]}
        if b["kind"] not in hk.TASKLIST_KINDS + ("todo",):
            r["action"] = "skip:非優化／待裁／待辦類（%s）" % b["kind"]
        elif tl is None:
            r["action"] = "skip:來源 ACS 無 task／TASKLIST"
        elif not __import__("t1_ids").allowed(Path(root) / "sessions" / acs, turn, b["item"]):
            r["action"] = "skip:編號不在該輪 T1（T1IdLaw）"
        elif b["kind"] == "todo":   # 要你親手做的事（i70）
            refs = set() if relays else _done_refs(b)
            with _defer_claim(r):
                r["action"], iid = todo_items.bind(tl, uid, b, lambda x: _pushes(x, uid, refs), apply, relays)
                r["ref"] = "%s#%s" % (task, iid) if iid else None
        elif uid in have:   # ItemUnitLaw：「是什麼事」聽白話——T1 暫建接管（D68.3）與其餘不一致（D075.1 P1）同一條路
            approved = _approved(root, acs) if approved is None else approved
            prov, diff = have[uid].get("provisional"), _plain_wins(have[uid], b, approved.get(uid))
            r["ref"] = "%s#%s" % (task, have[uid].get("id"))
            legacy = have[uid].get("src") != uid
            if not prov and not diff and not legacy:
                r["action"], r["ref"] = "exists", "%s(%s)" % (r["ref"], have[uid].get("status"))
            elif not apply:
                r["action"], r["set"] = "would-adopt" if prov else "would-sync", diff
            else:
                with _defer_claim(r):
                    r["set"] = _adopt(tl, have[uid], b, approved.get(uid), uid, phases)
                    r["action"] = "adopted" if prov else "synced"
        elif not apply:
            r["action"] = "would-bind"
        else:
            attrs = {"title": b["title"], "kind": b["kind"], "work_mode": hk.WORK_MODE[b["kind"]], "status": BIND_STATUS[b["kind"]]}
            attrs.update(relays)
            with _defer_claim(r):
                r["ref"] = hl.bind_item(root, uid, attrs, adopt=True, phases=phases)
                r["action"] = "bound"
        rows.append(r)
    return {"task": task, "rows": rows}


OPEN_STATUS = (None, "", "created", "pending", "in_progress")   # 未結案；其餘（待你動作、完成、作廢…）只改類別不動狀態


def _approved(root, acs):
    """{單位鍵: 你是否已核可（含部分核可、沉默同意）}。看裁決紀錄、不看 status（優化一建立就是 in_progress）；讀不到 → {}。"""
    try:
        import item_sync
        import phase_ledger
        d = Path(root) / "sessions" / acs
        return {item_sync.uid_of(acs, p["id"], p.get("turn")): p["phase"] in ("approved", "partial") for p in phase_ledger.phases(d)}
    except Exception:  # noqa: BLE001 — 解析失敗不擋白話落檔
        return {}


def pending_decision(it, kind):
    """T1 暫建 D 項接管時，單靠優化標籤不能啟動待裁項。"""
    return (kind == "iterate" and it.get("provisional") == "T1" and it.get("status") == "pending"
            and re.search(r"/D\d+$", it.get("src") or "") is not None)


def _plain_wins(it, b, approved):
    """白話塊 b 對既有 item 要改的欄位（純函式；無差異 → {}）。kind／標題恆照白話；做法照白話，除非你明講改過（mode_by=user，
    或舊資料 kind≠work_mode＝建立後被改過）；狀態只在類別變動時動未結案者：改成待裁且你沒核可 → pending，仍 pending 而改成優化 → in_progress。"""
    if approved is None:   # 裁決紀錄沒有這項（如優化）才看 item 上次寫入的階段；有紀錄以紀錄為準（剛退回、還沒進場同步）
        approved = it.get("phase") in ("approved", "partial")
    kind, old, mode = b["kind"], it.get("kind"), it.get("work_mode")
    import hub_ledgers as hl
    short_title = hl._tasklist_io().short_title
    title, shortened = short_title(b["title"])
    want = {"kind": kind}
    if title != short_title(it.get("title") or "")[0]:
        want["title"] = title
        if shortened:
            want["note"] = b["title"] + ("\n" + it["note"] if it.get("note") else "")
    if not (it.get("mode_by") == "user" or (old and mode and old != mode)):
        want["work_mode"] = hk.WORK_MODE[kind]
    st = it.get("status")
    if kind != (old or mode) and st in OPEN_STATUS and want.get("work_mode", mode) == hk.WORK_MODE[kind]:
        if BIND_STATUS[kind] == "pending" and st == "in_progress" and not approved:
            want["status"] = "pending"
        elif BIND_STATUS[kind] == "in_progress" and not pending_decision(it, kind):
            want["status"] = "in_progress"
    return {k: v for k, v in want.items() if it.get(k) != v}


def _adopt(tl, it, b, approved, uid, phases):
    """鎖內對最新 item 重算差異再套（多窗不互蓋），並拿掉 provisional。→ 實際改的欄位。"""
    import hub_ledgers as hl
    import item_sync
    tio = hl._tasklist_io()
    iid, done = str(it.get("id")), {}

    def fn(d):
        x = item_sync.decision_items(uid.split("/")[0], phases, d.get("items") or []).get(uid)
        if x is None or str(x.get("id")) != iid:
            return
        todo_items.drop_doubtful(d["items"], x, b["title"])
        done.update(_plain_wins(x, b, approved))
        if x.get("src") != uid:
            done.update(src=uid, ptr=ptr_of(uid))
        x.pop("provisional", None)
        x.update({k: v for k, v in done.items() if k != "status"})
        if "status" in done:
            tio.op_set(d, iid, {"status": done["status"]})

    tio.update(str(tl), fn, touch=True, reorder=True)
    return done


def sync_from_plain(root, acs, turn, apply=True):
    """D68.2 白話落檔即同步 TASKLIST（sv_plain.plain_write 掛點；不看 hub／卷軸開關）：先 bind_from_plain（新待裁／優化建項目、
    T1 暫建由白話接管），再 notify_writeback（通知／待辦收尾項目）。→ {task, bind:[…], flow:[…]}（只列有動作者）。"""
    b = bind_from_plain(root, acs, turn, apply=apply)
    f = notify_writeback(root, acs, turn, apply=apply)
    keep = ("deferred", "bound", "adopted", "synced", "would-bind", "would-adopt", "would-sync", "marked", "would-mark")
    return {"task": b.get("task") or f.get("task"),
            "bind": [r for r in b["rows"] if r.get("action") in keep],
            "flow": [r for r in f["rows"] if r.get("action") in keep or "ItemAcceptGate" in str(r.get("action"))]}   # 已發「做完」卻沒過驗收 → 要看得到


def _item_kind(it):
    return it.get("kind") or it.get("work_mode")


def _done_refs(b):
    """白話塊 → 可據以推進狀態的點名 item id（RefDoneLaw）；src 綁定不經此。"""
    title = b["title"]
    if _UNDONE_RE.search(title) or (b["kind"] == "notice" and not _DONE_RE.search(title)):
        return set()
    if b["kind"] != "notice":
        return set(ITEM_REF_RE.findall(title))
    parts = _NOTICE_CLAUSE_RE.split(title)
    for index in range(0, len(parts), 2):
        clause = parts[index]
        attachment = _NOTICE_ATTACHMENT_RE.search(clause)
        if attachment:
            clause = clause[:attachment.start()]
        parts[index] = "" if _PROSPECTIVE_RE.search(clause) else clause
    eligible = "".join(parts)
    return set(ITEM_REF_RE.findall(eligible)) if _DONE_RE.search(eligible) else set()


def _pushes(x, uid, refs):
    """待辦塊會把這個優化／待裁 item 推成「待你動作」（同 notify_writeback 的條件）。"""
    rule = FLOW_WRITE.get(("todo", _item_kind(x)))
    return bool(rule) and (x.get("src") == uid or str(x.get("id")) in refs) and x.get("status") in rule[0]


def _notice_target(items, uid, b):
    """沒點名時只認明說完成、同版本、唯一未結待辦，舊通知不能結掉新要求。"""
    title = b["title"]
    if b["kind"] != "notice" or not _DONE_RE.search(title) or _UNDONE_RE.search(title):
        return None
    title = re.sub(r"[,，\s]*(?:已?完成)[。！!]*$", "", title)
    new = {"title": title, "src": uid}
    key, version, _ = todo_items.matter(new)
    if not todo_items.unit(new) or (len(key[-1]) < 4 and version is None):
        return None
    matches = [x for x in items if x.get("kind") == "todo" and x.get("status") == AWAIT_ACCEPT and not x.get("accept")
               and todo_items.matter(x)[:2] == (key, version) and todo_items.compatible([x, new])]
    if len(matches) == 1:
        old = todo_items.unit(matches[0])
        if not old or int(old[2]) < int(todo_items.unit(new)[2]):
            return matches[0]


def notify_writeback(root, acs, turn, apply=False):
    """TypeFlowLaw v2 類型流轉回寫：該 turn 白話每塊（待裁／通知／待辦）對它綁到（src＝uid）或標題點名且說做完（_done_refs）的優化／待裁 item，
    依 FLOW_WRITE 推進狀態；不合流轉（優化轉待裁、待裁未通過就報執行完）→ skip 附原因。→ {task, rows}；乾跑不寫。"""
    task, tl = _task_list(root, acs)
    rows = []
    if tl is None:
        return {"task": None, "rows": rows}
    items = _items(tl)
    blocks = plain_blocks(root, acs, turn)
    bound = {}
    if any(b["item"].startswith("D") for b in blocks):
        import item_sync
        bound = item_sync.decision_items(acs, _decision_phases(root, acs), items)
    todo = {}
    for b in blocks:
        if b["kind"] not in ("review", "notice", "todo"):
            continue
        uid = "%s/%d/%s" % (acs, int(turn), b["item"])
        refs = _done_refs(b)
        matched = [x for x in items if (x is bound.get(uid) if b["item"].startswith("D") else x.get("src") == uid) or str(x.get("id")) in refs]
        if not matched and not ITEM_REF_RE.search(b["title"]) and (target := _notice_target(items, uid, b)):
            matched.append(target)
        for x in matched:
            ik = _item_kind(x)
            source = todo_items.unit(x)
            if ik == "todo" and source and (source[1] != acs or int(source[2]) > int(turn)):
                continue   # ID 沿用後，晚到的舊通知即使點名也不能結掉新版
            if (b["kind"], ik) == ("review", "review"):
                continue   # 待裁塊本身就是這個待裁 item 的提問，不是流轉
            if (b["kind"], ik) in FLOW_SKIP:
                todo.setdefault(str(x["id"]), (x, uid, None, FLOW_SKIP[(b["kind"], ik)]))
                continue
            rule = FLOW_WRITE.get((b["kind"], ik))
            if rule is None or x.get("status") == "completed" or (x.get("status") in AWAITING and ik != "todo"):
                continue
            if x.get("status") not in rule[0]:
                why = "待裁未獲你回覆（%s），不可當已執行（TypeFlowLaw）" % x.get("status") if ik == "review" else "狀態 %s 不在流轉起點" % x.get("status")
                todo.setdefault(str(x["id"]), (x, uid, None, why))
                continue
            todo[str(x["id"])] = (x, uid, rule[1], None)
    for iid, (x, uid, to, why) in todo.items():
        r = {"uid": uid, "item": iid, "from": x.get("status"), "to": to, "action": "would-mark" if to else "skip:%s" % why}
        if apply and to:
            import hub_ledgers as hl
            tio = hl._tasklist_io()
            try:
                def mark(d):
                    current = tio.find(d["items"], iid)
                    if any(current.get(k) != x.get(k) for k in ("src", "status", "title", "kind")):
                        raise ValueError("項目已更新，略過舊回寫")
                    fields = {"status": to}
                    if to == "completed" and current.get("kind") == "todo":
                        fields["completed_src"] = uid   # 原 src 留給 T1 重跑，結果讀通知塊
                    tio.op_set(d, iid, fields)

                tio.update(str(tl), mark, touch=True, reorder=True)
                r["action"] = "marked"
            except tio.ItemClaimGate as err:
                r.update(action="deferred", retryable=True, error=str(err))
            except (ValueError, KeyError) as err:
                r["action"] = "skip:%s" % err
        rows.append(r)
    return {"task": task, "rows": rows}


def _todo_settled(text):
    """待辦只有親手完成或取消才推進，保留語除外。"""
    from accept_extra import on_hold
    drop = bool(_DROP_RE.fullmatch(text))
    if on_hold(text) and not drop:
        return None
    return "completed" if _DONE_RE.search(text) and not _UNDONE_RE.search(text) else "cancelled" if drop else None


def _settled(it, text, verdict, own):
    """等你驗收／等你動手的 item → 目標狀態｜None（不動）。"""
    if it.get("kind") == "todo":
        to = _todo_settled(own)
        return to if to and (own == text or _todo_settled(text) == to) else None
    if verdict == "rejected":
        return "in_progress"
    return "completed" if verdict == "approved" and PASS_RE.match(text) else None   # none＝有保留、條件句、分不清：留著等下一句


_ASKING_RE = re.compile(r"[?？]|嗎|吗|呢|為什麼|為何|怎麼|什麼|哪|誰|幾|多少|(.)不\1|有沒有|是否")
# 首頁維持句首「不對」的判法，避免卷軸擴充的句中匹配把附帶評語直接判成退件。
_FEED_REJECT_RE = re.compile(r"不要|不行|駁回|否決|不同意|先不要|不用做|取消|別做|不准|"
                             r"^[\s>*\-「『\"]*(?:\d+[.、)）]\s*)?[「『\"]?(?:我|覺得|感覺|這樣|這個|這|還是|好像|都|也|就)*不對(?![嗎稱外齊等])", re.M)
_END = r"(?:[\s，,。．.；;！!、~～]|感謝|謝謝|辛苦了)*"
_KEEP_RE = re.compile(r"\s*(?:取消(?:按鈕|按鍵|鈕|鍵|功能|選項|圖示)(?:(?:很|超|真|好|蠻|滿|還)?(?:好看|好用|漂亮|讚|棒|清楚|順手|方便|直覺|實用|不錯)|位置剛好|OK|沒問題|正常了|這樣可以)"
                      r"|不要再?[動改]了?[\s，,]*(?:現在)?這樣(?:就好|最好|很好|就可以))" + _END, re.I)   # 整句就是稱讚或維持現狀：句中的「取消／不要」不是叫你退回。只認整句，多寫一個字就照退回詞判
_PASSED_RE = re.compile(r"\s*(?:驗收)?(?:通過|過)了?" + _END)
_DID_RE = re.compile(r"\s*(?:(?:ok|好的?|嗯)[\s，,。！!]+)?(?:(?:我|都|全部|這個|這項|這件|剛|也)\s*)*"
                     r"(?:(?:已經?)?(?:[做寫修改補搬撈跑收弄傳寄付簽填設裝測][完好]|處理[完好]|完成|搞定|結清|上傳|寄出|送出|付款|簽名|好)了|已經?(?:[做寫修改補搬撈跑收弄傳寄付簽填設裝測][完好]|處理[完好]|完成|搞定|結清|上傳|寄出|送出|付款|簽名)|完成|搞定)" + _END, re.I)


def _feed_to(it, st, text):
    """首頁回覆 → 目標狀態｜None（不動）。封閉文法：整句都認得才推進——問句、有保留、多寫了別的一律不動（原話照樣送到該卡，由開發端判讀）。
    不沿用 _settled：那是「同意詞開頭就算」，首頁一推進就不會再浮上來，誤判＝你看不到後續。"""
    from accept_extra import accept_extra, on_hold
    text = re.sub(r"(?m)^[>\s]+", "", text)   # 用引用格式寫的照樣認
    extra = accept_extra(text)
    if st not in AWAITING:   # 待裁：「可以 另外追加測試」也是同意，附加的字已在送去的原話裡
        ask = st == "pending" and "review" in (it.get("kind"), it.get("work_mode"))
        return "in_progress" if ask and (extra is not None or _PASSED_RE.fullmatch(text)) else None
    if it.get("kind") == "todo":   # 待辦是你在做：光回「好」不算完成
        return "completed" if _DID_RE.fullmatch(text) else "cancelled" if _DROP_RE.fullmatch(text) else None
    if extra == "" or _PASSED_RE.fullmatch(text):
        return "completed"
    return "in_progress" if _FEED_REJECT_RE.search(text) and not _KEEP_RE.fullmatch(text) and not on_hold(text) and not _ASKING_RE.search(text) else None


def on_feed_reply(tl, iid, seg, text, sig, title=None):
    """首頁／搜尋頁送出後推進這一項的狀態。seg＝你看到的那塊屬於哪一段；sig、title＝你看到的那版白話的指紋與標題；之後狀態已換段、白話或標題改寫過 → 你回的不是現在這件事，不動（在鎖內比，送出途中改的也算）。
    重跑同一句結果相同（狀態已離開起點就不再動）。→ {item, from, to}｜{stale: True}＝只有標題換了｜None。"""
    import hub_feed_rules as ru
    import hub_ledgers as hl
    tio, got = hl._tasklist_io(), {}

    def step(d, write):
        it = next((x for x in d.get("items") or [] if str(x.get("id")) == str(iid)), None)
        st = (it or {}).get("status") or "pending"
        if it is None or seg != ("open" if ru.is_todo(it) and st == AWAIT_ACCEPT else ru.segment(st)) or sig != ru.plain_sig(it):
            return
        if title is not None and title != str(it.get("title") or ""):
            got["stale"] = True
            return
        to = _feed_to(it, st, text)
        if to:
            got.update(item=str(iid), to=to)
            got["from"] = st
            if write:
                tio.op_set(d, str(it["id"]), {"status": to, **({} if st in AWAITING else {"seen": True})})

    step(json.loads(Path(tl).read_text(encoding="utf-8")), False)
    if got and not got.get("stale"):
        got.clear()
        tio.update(str(tl), lambda d: step(d, True), touch=True, reorder=True)
    return got or None


def resolve_on_reply(root, uid, body, reply_text, done, shown=""):
    """after_reply 掛點：uid 綁定（src）或本文點名的 item 處於待驗收／待審核，且你送出的回覆 → 「過」＝completed、駁回詞＝退回 in_progress、其餘不動。
    結果 append 到 done（[{uid,item,to}]）。無回覆文字（沉默送出）不動——「人回過才 completed」。"""
    import hub_ledgers as hl
    reply_text, verdict, own = hl.reply_details(reply_text, body, shown)
    if not reply_text.strip():
        return
    task, tl = _task_list(root, uid.split("/")[0])
    if tl is None:
        return
    refs = set(ITEM_REF_RE.findall(str(body or "")))
    cand = [str(x["id"]) for x in _items(tl) if x.get("status") in AWAITING and (x.get("src") == uid or str(x.get("id")) in refs)]
    if not cand:
        return
    tio = hl._tasklist_io()

    changes, deferred = [], []

    def fn(d):
        for iid in cand:
            it = tio.find(d.get("items", []), iid)
            to = _settled(it, reply_text, verdict, own)
            if to and it.get("status") in AWAITING:
                try:
                    tio.check_claim_owner(it)
                except tio.ItemClaimGate as err:
                    deferred.append(dict(uid=uid, task=task, item=iid, to=to, retryable=True, error=str(err)))
                    continue
                tio.op_set(d, iid, {"status": to})
                changes.append({"uid": uid, "item": iid, "to": to})
    if any(str(x["id"]) in cand and _settled(x, reply_text, verdict, own) for x in _items(tl)):
        tio.update(str(tl), fn, touch=True, reorder=True)
        done.extend(changes)
    return deferred
