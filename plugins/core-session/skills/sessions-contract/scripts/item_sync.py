#!/usr/bin/env python3
"""定義：item_sync — ItemUnitLaw：一件事一個 src；「是什麼事」以白話 item 為準、「做到哪」以 TASKLIST item 為準（對外稱 ptr `{D40.2}`，iNN 只是內部序號）。

來源：使用者回饋）。使用者回饋。
律文 SSOT＝ai-core-contract/references/work-mode.formula.md〈ItemUnitLaw〉〈PhaseByVerdictLaw〉。

架構：一個寫入函式 sync()，兩個掛點。test=tests/test_item_unit.py。掛點不看 hub 開關（hub_ledgers 的卷軸綁定照舊，同一個 src 鍵，hub 復活直接共用）：
流程：
  develop-close（寫完 T1）：本卡每個 ⊢ 待批／待裁 D{t}.k → 暫建 TASKLIST item（provisional＝T1；src＝`{acs}/{提出輪}/D{k}`＝卷軸單位鍵、
                            ptr、kind＝review、work_mode＝review、status＝pending）；T1 `item iNN D{t}.k …` 行＝把該 item 接到這個單位。
                            261211 D68.3：這只是「白話還沒寫出」時的暫建——白話落檔（sv_plain.plain_write → item_acceptance.sync_from_plain）
                            以白話塊類別接管同一 src（kind／work_mode／標題，拿掉 provisional）；⊢ 待批在白話一律寫成 D 塊＝待裁（D68.5）。
                            UnitIdLaw（D68.3 統一編號）：src 輪號＝提案實際出現的 T1 輪（turn 2 的 T1 寫 D1.1 → `{acs}/2/D1`＝白話 D002.1）；
                            照字面輪號建的舊鍵命中 → 改接到正規鍵，不另建
  develop-enter（進場）    ：使用者裁決（decision_ledger）→ 同步對應 item 的裁決與狀態：核可＝in_progress（decide 轉 run）、退回＝pending、
                            不做＝cancelled、作廢＝superseded；`+ verdict: D40.2=審核式｜迭代式` 只改該 item 的 work_mode
規則：只為「仍在提案中／退回／部分核可」的單位建 item（回填舊卡同規則：已結案的 D 編號不重建成 pending）；
已有 item（src 相同，或標題寫了同一個 D 編號）→ 接上，不另建。狀態只在裁決值改變時推，不倒退已完成／待你動作／封存類。
CLI：python3 item_sync.py {acs|dir} [--apply] ｜ --all-active [--apply]（預設乾跑；--all-active＝一次性回填所有 active 卡）
"""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import decision_ledger as DL  # noqa: E402
import phase_ledger as PL  # noqa: E402
import todo_items  # noqa: E402
from mode_words import ALIASES as MODE_ALIAS, WORDS as _MODE_WORDS, mode_of  # noqa: E402 — 別名唯一正本＝work_mode.ALIASES

_IID = r"[A-Za-z]{0,3}\d+"   # 同 tasklist_io.ID_RE（i27、19、B3）
MODE_PAIR_RE = re.compile(r"(?<![\w.])(?:(D\d+\.\d+|%s)\s*[=＝]\s*|(D\d+\.\d+)\s+)(%s)(?![\w])" % (_IID, _MODE_WORDS), re.I)   # 空白寫法只認 D 編號（敘述「i25 審核」不算標記）
VERDICT_ROW_RE = re.compile(r"^\s*[+\-]\s*verdict\s*[:：]\s*(?P<body>.+)$", re.I)   # 只認行首轉寫行（不吃 ⊢ 行與敘述裡的範例）
ITEM_LINE_RE = re.compile(r"^\s*item\s+(%s)\s+(D\d+\.\d+)(?![\d.])" % _IID)
REPLACES_RE = re.compile(r"^\+\s*replaces:\s*(?P<item>[A-Za-z]*\d+)\s*=\s*(?P<refs>[A-Za-z]*\d+(?:\s*,\s*[A-Za-z]*\d+)*)\s*$")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
OPEN_PHASES = ("proposed", "returned", "partial")
FINAL = {"completed", "archived", "awaiting_acceptance", "awaiting_review", "cancelled", "superseded", "skipped", "done", "moved"}
STATUS_OF = {"approved": "in_progress", "partial": "in_progress", "returned": "pending", "proposed": "pending",
             "rejected": "cancelled", "void": "superseded"}


def uid_of(acs, did, turn=None):
    """`D40.2` → `{acs}/40/D2`（與 hub plain 卷軸單位鍵同形，item_acceptance.ptr_of 反推 `{D40.2}`）。
    UnitIdLaw（D68.3）：給 turn（提案實際出現的 T1 輪）→ 輪號以 turn 為準，與該輪白話的 D{turn}.k 同鍵。"""
    m = re.match(r"D(\d+)\.(\d+)$", did or "")
    if not m:
        return None
    return "%s/%d/D%d" % (acs, int(turn) if turn else int(m.group(1)), int(m.group(2)))


def unit_ptr(acs, did, turn=None):
    """正規 src 的人讀別名（`{D2.1}`）；與 bind_item 寫入的 item_acceptance.ptr_of(src) 同值。"""
    u = uid_of(acs, did, turn)
    return "{D%d.%s}" % (int(u.split("/")[1]), u.split("/")[2][1:]) if u else ""


def ptr_of(did):
    m = re.match(r"D(\d+)\.(\d+)$", did or "")
    return "{D%d.%d}" % (int(m.group(1)), int(m.group(2))) if m else ""


def _mention_re(did):
    m = re.match(r"D(\d+)\.(\d+)$", did)
    return re.compile(r"(?<![\w.])D0*%d\.%d(?![\d])" % (int(m.group(1)), int(m.group(2))))


def decision_items(acs, phases, items):
    """以正規 src 查項目；碰撞時用開發端標題開頭的字面編號辨認舊項。"""
    canonical, aliases = {}, {}
    for p in phases:
        literal = uid_of(acs, p["id"])
        uid = uid_of(acs, p["id"], p.get("turn"))
        if uid:
            canonical[uid] = literal
            if uid != literal:
                aliases[literal] = uid

    current, legacy = {}, {}
    for item in items:
        src = item.get("src")
        if not src:
            continue
        target = aliases.get(src)
        title_id = re.match(r"^(D\d+\.\d+)(?=\s|$)", str(item.get("title") or ""))
        if target and (src not in canonical or
                       (canonical[src] != src and title_id and uid_of(acs, title_id[1]) == src)):
            legacy[target] = item
        else:
            current[src] = item
    return {**legacy, **current}


def _root(acs_dir):
    """卡目錄（含 sessions/archived/{acs}）→ .ai-core 根。"""
    p = Path(acs_dir).resolve()
    return next((q.parent for q in p.parents if q.name == "sessions"), p.parents[1])


def _tl(acs_dir):
    import hub_ledgers as hl
    acs_dir = Path(acs_dir).resolve()
    root = _root(acs_dir)
    rel = acs_dir.name if acs_dir.parent.name == "sessions" else "archived/" + acs_dir.name
    task = hl._task_of(root, rel)
    task = None if task in ("null", "None") else task
    tl = root / "tasks" / (task or "-") / ("TASK" + "LIST.json")
    return (task, tl) if task and tl.is_file() else (None, None)


def _turns(acs_dir, kinds, draft=None):
    """turns/ 兩層（同 decision_ledger._turn_files），依 turn 編號排序（破千照排，跨 develop／discuss 不靠字典序）。"""
    for idx, suffix, f in DL._turn_files(Path(acs_dir), draft):
        if any(suffix == k or suffix.startswith(k + "-") for k in kinds):
            yield idx, suffix, f


def item_links(acs_dir, draft=None):
    """develop T1 的 `item iNN D40.2 …` 行 → {canon(D40.2): iNN}（後寫覆蓋前寫）。"""
    out = {}
    for _, _, f in _turns(acs_dir, ("ai",), draft):
        for line in DL._turn_text(f, draft).splitlines():
            m = ITEM_LINE_RE.match(line)
            if m:
                out[DL._canon(m.group(2))] = m.group(1)
    return out


def _replacement_marks(acs_dir, draft):
    """只讀本輪開發端 T1。草稿或已寫成的本輪由 develop-close 指定。"""
    if draft is None:
        path = next((f for _, _, f in reversed(list(_turns(acs_dir, ("ai",))))
                     if f.parent.name in ("turns", "develop")), None)
        if path is None:
            return {}
        draft = path, DL._turn_text(path, None)
    out, fence = {}, ""
    for line in draft[1].splitlines():
        m = FENCE_RE.match(line)
        if m and not (m[1][0] == "`" and "`" in m[2]):   # 同一行開合的三反引號不是圍欄
            if not fence:
                fence = m[1]
            elif m[1].startswith(fence) and not m[2].strip():
                fence = ""
            continue
        if not fence and (m := REPLACES_RE.fullmatch(line)):
            out.setdefault(m["item"], []).extend(ref.strip() for ref in m["refs"].split(","))
    return {iid: list(dict.fromkeys(refs)) for iid, refs in out.items()}


def mode_marks(acs_dir, draft=None):
    """→ [(turn, ref, mode)]（依 turn 序；relay 不算使用者）。兩種寫法同義：行首 `+ verdict: D40.2=審核式 i25=迭代式`；
    討論端轉來的原話 `> D40.2 審核式`（單位標頭下可寫短編號 `> D2 審核式`）。"""
    out = []
    for idx, suffix, f in _turns(acs_dir, ("writer", "ai"), draft):
        if suffix == "writer-relay":
            continue
        head = None
        for line in DL._turn_text(f, draft).splitlines():
            if suffix.startswith("writer"):
                head = DL._unit_head_turn(line) or head
                rq, us = DL.RAW_QUOTE_RE.match(line.strip()), DL.UNIT_SHORT_RE.match(line.strip()) if head else None
                m, did = mode_of((rq or us).group("v")) if rq or us else None, rq.group(1) if rq else "D%d.%s" % (head, us.group(1)) if us else None
                if m:
                    out.append((idx, DL._canon(did), m))
            vm = VERDICT_ROW_RE.match(line)
            if vm:
                out += [(idx, DL._canon(r) if r[:1] == "D" and "." in r else r, MODE_ALIAS[v.lower()])
                        for a, b, v in MODE_PAIR_RE.findall(vm.group("body")) for r in (a or b,)]
    return out


def _hub_fm(acs_dir):
    from sv_modes import hub_kind
    from sv_notify_state import read_session_fm

    try:
        fm = read_session_fm(acs_dir)
    except OSError:
        return None
    return fm if hub_kind(fm) else None


def _hub_relays(acs_dir, fm, todos, decisions, draft=None, cards_file=None):
    import hub_ask_gate as gate

    refs = {t["uid"]: gate.refs(t["text"]) for t in todos}
    turns = {}
    for row in decisions:
        rel, _, line = row["src"].rpartition(":")
        if rel not in turns:
            turns[rel] = DL._turn_text(acs_dir / rel, draft).splitlines()
        lines = turns[rel]
        i = int(line) - 1
        refs[uid_of(acs_dir.name, row["id"], row["turn"])] = gate.refs("\n".join(lines[i:i + 1] + DL.bullets(lines, i)))
    refs = {uid: pointers for uid, pointers in refs.items() if pointers}
    if not refs:
        return {}
    children = gate.ChildItems(acs_dir, fm, cards_file, referenced=(acs for pointers in refs.values() for acs, _ in pointers))
    return {uid: children.relay(pointers) for uid, pointers in refs.items()}


def plain_relays(acs_dir, turn, titles):
    """白話補綁時沿用該輪 T1 的子卡指標，臨時中心也適用。titles＝{uid: 白話標題}；同輪同類不只一條時，
    白話編號可能換過序 → 標題不像就不帶指標（多一塊好過收錯一件）。"""
    from hub_ask_gate import alike
    fm = _hub_fm(acs_dir)
    if fm is None:
        return {}
    todos = todo_items.from_t1(acs_dir, turn=int(turn))
    decisions = [row for row in DL.build(acs_dir) if row["turn"] == int(turn)]
    said = {t["uid"]: t["title"] for t in todos}
    said.update({uid_of(acs_dir.name, r["id"], r["turn"]): r.get("question") or "" for r in decisions})
    kind = [str(u).rsplit("/", 1)[-1][:1] for u in said]
    return {u: a for u, a in _hub_relays(acs_dir, fm, todos, decisions).items()
            if kind.count(u.rsplit("/", 1)[-1][:1]) == 1 or alike(said.get(u), titles.get(u)) >= todo_items.ALIKE}


def _relay_closed(acs_dir, fm, cards_file=None):
    """中心純轉述、還沒結案的項目裡，子卡已全部結案者的 id（_relay_ops 用）。"""
    import hub_ask_gate as gate

    _, tl = _tl(acs_dir)
    try:
        items = json.loads(tl.read_text(encoding="utf-8")).get("items") or [] if tl else []
    except (OSError, ValueError, AttributeError):
        return {}
    mine = {str(x.get("id")): list(x["relays"]) for x in items if x.get("relay_only") and x.get("relays") and x.get("status") not in todo_items.CLOSED}
    if not mine:
        return {}
    children = gate.ChildItems(acs_dir, fm, cards_file, referenced=(r.partition("#")[0] for v in mine.values() for r in v))
    return {iid: v for iid, v in mine.items() if children.closed(v)}


def _relay_ops(items, dv, ops):
    """子卡那幾項都結案了 → 中心的轉述跟著結案，不再拿出來問一次。"""
    for x in items:
        iid = str(x.get("id"))
        if x.get("relay_only") and x.get("status") not in todo_items.CLOSED and dv.get("relay_closed", {}).get(iid) == x.get("relays"):
            ops[:] = [o for o in ops if o.get("item") != iid]
            ops.append({"op": "status", "did": None, "item": iid, "why": "子卡項目已結案",
                        "set": {"status": "superseded", "superseded_why": "已在子卡處理：%s" % "、".join(x["relays"])}})


def derive(acs_dir, closing=False, draft=None, cards_file=None):
    """鎖外只算 turn 衍生資料（不碰清單）。last＝最新 ai 輪：寬鬆寫法（loose，i70 才認得）只從這一輪建，不把舊輪翻出來。closing＝剛寫完 T1（develop-close）；進場與整批回填不建待辦、不收寬鬆寫法。"""
    acs_dir = Path(acs_dir).resolve()
    decisions = DL.build(acs_dir, draft=draft)
    phases = PL.phases(acs_dir, rows=decisions, draft=draft, question_limit=None)
    todos = todo_items.from_t1(acs_dir, draft) if closing else []
    fm = _hub_fm(acs_dir)
    return {"last": max((n for n, _, _ in _turns(acs_dir, ("ai",), draft)), default=0) if closing else 0,
            "acs": acs_dir.name, "phases": phases,
            "links": item_links(acs_dir, draft), "modes": mode_marks(acs_dir, draft),
            "replaces": _replacement_marks(acs_dir, draft) if closing else {},
            "todos": todos, "relays": _hub_relays(acs_dir, fm, todos, decisions, draft, cards_file) if fm is not None else {},
            "relay_closed": _relay_closed(acs_dir, fm, cards_file) if fm is not None else {},
            "relay": max((n for n, _, _ in _turns(acs_dir, ("writer-relay",))), default=0)}


RESUME_RE = re.compile(r"^\W*(?:D\d+(?:\.\d+)?\W*)?(?:要你決定\W*)?(?:D\d+(?:\.\d+)?\W*)?(?:要不要)?續跑\s*[？?]|(?:繼續|再|加開|再給|多給)[^，。；？?]{0,12}自動接續|自動接續[^。；？?]{0,12}(?:用完|用盡)")   # 問的就是「要不要再接續」


def _moot_ops(items, dv, ops):
    """「要不要再接續」的題，之後真的又接續了＝這題已過期（i71）。看接續交辦檔這個事實，不看過了多久；你回過話的不動。"""
    held = {o.get("item") for o in ops if o["op"] in ("link", "status")}
    for x in items:
        m = re.match(re.escape(dv["acs"]) + r"/(\d+)/D\d+$", str(x.get("src") or ""))
        if (m and int(m.group(1)) < dv.get("relay", 0) and str(x.get("id")) not in held and x.get("status") in (None, "", "pending")
                and x.get("verdict") in (None, "", "unlabeled", "pending") and RESUME_RE.search(str(x.get("title") or "")[:80])):
            ops.append({"op": "status", "did": m.group(0).rsplit("/", 1)[1], "item": str(x["id"]), "set": {"status": "superseded", "superseded_why": "之後已自動接續（第 %d 輪）" % dv["relay"]},
                        "why": "續跑題已過期"})


def _bind(p, dv, items, by_src, by_id, taken, ops):
    """找出（或接上）單位 p 的 item；接上時追加 link op。→ item｜None。"""
    did, uid = p["id"], uid_of(dv["acs"], p["id"], p.get("turn"))
    it = by_src.get(uid)
    if it is not None and it.get("src") == uid:
        return it
    legacy = it   # 舊鍵已辨認為本單位 → 改接正規鍵
    lid = dv["links"].get(DL._canon(did))   # T1 點名 → 標題寫同一個 D 編號（且尚未綁別的單位）
    cand = legacy if legacy is not None else (by_id.get(lid) if lid else None)
    if cand is None:
        mre = _mention_re(did)
        cand = next((x for x in items if str(x.get("id")) not in taken and mre.search(str(x.get("title") or ""))), None)
    if cand is None or (cand is not legacy and str(cand.get("id")) in taken):
        return None
    taken.add(str(cand["id"]))
    why = "舊鍵正規化" if cand is legacy else "T1 點名" if lid else "標題同編號"
    ops.append({"op": "link", "did": did, "item": str(cand["id"]), "why": why,
                "set": {"src": uid, "ptr": unit_ptr(dv["acs"], did, p.get("turn")), "kind": cand.get("kind") or "review",
                        "work_mode": cand.get("work_mode") or "review"}})
    return cand


def _status_op(p, it, ops):
    st, cur = STATUS_OF[p["phase"]], it.get("status")
    extra = p.get("extra")
    approved_intent = {"intent": "run"} if p["phase"] == "approved" and it.get("intent") == "decide" and cur not in FINAL else {}
    if it.get("verdict") == p["verdict"] and it.get("phase") == p["phase"]:
        if (it.get("extra_ask") or None) != extra:
            approved_intent["extra_ask"] = extra
        if approved_intent:
            ops.append({"op": "status", "did": p["id"], "item": str(it["id"]), "set": approved_intent, "why": "同步意圖或附加要求"})
        return
    want = {"verdict": p["verdict"], "phase": p["phase"], **({"extra_ask": extra} if extra or it.get("extra_ask") else {})}   # AcceptExtraLaw：附加要求留在 item 上，不隨核可消失
    want.update(approved_intent)
    if cur not in FINAL and cur != st and not (p["phase"] == "proposed" and cur == "in_progress"):
        want["status"] = st   # 核可→開工、退回→拉回 pending、不做／作廢→結案；只是剛提案的不動開發端已開工的狀態
    ops.append({"op": "status", "did": p["id"], "item": str(it["id"]), "set": want, "why": "%s→%s" % (it.get("phase"), p["phase"])})


def _mode_ops(dv, unit_item, turn_of, by_id, ops):
    """依 turn 序，同一 item 最後一筆勝（D 編號與 iNN 統一解析成 item）；早於提案本身的標記（AI 範例）不算。"""
    final = {}
    for turn, ref, m in dv["modes"]:
        if isinstance(ref, tuple):
            if turn <= turn_of.get(ref, 1 << 30):
                continue
            uid = uid_of(dv["acs"], "D%d.%d" % ref, turn_of.get(ref))
            key = unit_item.get(uid) or ("new", uid)
        else:
            key = ref if ref in by_id else None
        if key:
            final[key] = m
    for o in ops:
        key = o.get("item") if o["op"] == "link" else ("new", o["set"]["src"]) if o["op"] == "create" else None
        if key in final:
            o["set"].update(work_mode=final[key], mode_by="user")
    linked = {o["item"] for o in ops if o["op"] == "link"}
    for key, m in final.items():
        if isinstance(key, str) and key not in linked and (by_id[key].get("work_mode") != m or by_id[key].get("mode_by") != "user"):
            ops.append({"op": "mode", "did": None, "item": key, "set": {"work_mode": m, "mode_by": "user"}})   # mode_by：白話同步不覆蓋你明講的做法


def plan_on(items, dv):
    """對「當下」清單算 ops（純函式；sync 在鎖內對最新內容重算）。"""
    by_src = decision_items(dv["acs"], dv["phases"], items)
    by_id = {str(x.get("id")): x for x in items}
    taken = {str(x.get("id")) for x in items if x.get("src")}   # 已綁單位的 item 不再接別的 D 編號
    ops, unit_item, turn_of = [], {}, {}
    for q in dv["phases"]:   # 正規編號（提出輪.序）也能指名：`D2.1=迭代式` 指 turn 2 寫成 D1.1 的那項；衝突時正規編號為準（後寫覆蓋）
        c = DL._canon(q["id"])
        if isinstance(c, tuple):
            turn_of.setdefault(c, q["turn"])
    for q in dv["phases"]:
        c = DL._canon(q["id"])
        if isinstance(c, tuple) and q.get("turn"):
            turn_of[(int(q["turn"]), c[1])] = q["turn"]
    for p in dv["phases"]:
        uid = uid_of(dv["acs"], p["id"], p.get("turn"))
        if uid is None or uid in unit_item:
            continue
        if p.get("loose") and p["turn"] != dv.get("last") and not (by_src.get(uid) or {}).get("phase"):
            continue   # 舊輪的寬鬆寫法：沒在當輪建過就不動（不改既有 item 的狀態）
        it = _bind(p, dv, items, by_src, by_id, taken, ops)
        unit_item[uid] = str(it["id"]) if it is not None else None
        if it is not None:
            _status_op(p, it, ops)
        elif p["phase"] in OPEN_PHASES and not (p["phase"] == "proposed" and p["verdict"] == "unlabeled"):
            ops.append({"op": "create", "did": p["id"], "title": "%s %s" % (p["id"], p["question"] or ""),
                        "set": {"src": uid, "ptr": unit_ptr(dv["acs"], p["id"], p.get("turn")), "kind": "review",
                                "work_mode": "review", "status": STATUS_OF[p["phase"]], "verdict": p["verdict"],
                                "phase": p["phase"], "provisional": "T1", **dv.get("relays", {}).get(uid, {})}})
        # 其餘：已結案不重建；你回過話卻沒點名它（沉默帶過）不翻舊帳
    _mode_ops(dv, unit_item, turn_of, by_id, ops)
    _moot_ops(items, dv, ops)
    _relay_ops(items, dv, ops)
    ops += todo_items.ops(items, dv.get("todos") or [], dv.get("relays"))
    touched = {o.get("item") for o in ops}
    ops.extend(o for o in todo_items.supersede_ops(items, dv["acs"]) if o["item"] not in touched)
    # 先核對草稿點名的既有編號，避免剛取到的流水號碰巧補上不存在的項目。
    replacements = [{"op": "replaces", "did": None, "item": iid, "set": {"replaces": refs}}
                    for iid, refs in dv.get("replaces", {}).items() if by_id.get(iid, {}).get("replaces") != refs]
    return replacements + ops


def plan(acs_dir, closing=False, draft=None, cards_file=None):
    """乾跑：→ (task, tl, ops)。"""
    task, tl = _tl(acs_dir)
    if tl is None:
        return None, None, []
    items = (json.loads(tl.read_text(encoding="utf-8")) or {}).get("items") or []
    return task, tl, plan_on(items, derive(acs_dir, closing, draft, cards_file))


def sync(acs_dir, apply=False, closing=False, cards_file=None):
    """→ {task, ops, applied[, errors]}；乾跑不寫。寫入走 tasklist_io.update，鎖內對最新清單重算 ops 再套（多窗不互蓋、不倒退）。"""
    card_opts = {"cards_file": cards_file} if cards_file else {}
    task, tl, ops = plan(acs_dir, closing, **card_opts)
    out = {"task": task, "ops": ops, "applied": False}
    if not apply or not ops or tl is None:
        return out
    import hub_ledgers as hl
    tio = hl._tasklist_io()
    if tio is None:
        out["errors"] = ["找不到 task-update/scripts/tasklist_io.py"]
        return out
    dv, errs, done = derive(acs_dir, closing, **card_opts), [], []

    def fn(d):
        for o in plan_on(d.get("items") or [], dv):
            try:
                if o["op"] != "create":
                    tio.check_claim_owner(tio.find(d["items"], o["item"]))
                if o["op"] == "create":
                    o["item"] = str(tio.op_add(d, title=o["title"], extra=dict(o["set"]))["id"])
                elif o["op"] == "link" and o["set"].get("kind") == "todo" and "title" in o["set"]:
                    todo_items.apply_update(tio, d, o["item"], o["set"])
                else:
                    tio.op_set(d, o["item"], o["set"])
                done.append(o)
            except tio.ItemClaimGate as e:
                out.setdefault("deferred", []).append(dict(item=o["item"], op=o["op"], retryable=True, error=str(e)))
                errs.append("%s %s：%s，釋放後重試" % (o["op"], o["item"], e))
            except (ValueError, KeyError) as e:
                errs.append("%s %s：%s" % (o["op"], o.get("did") or o.get("item"), e))

    tio.update(str(tl), fn, touch=True, reorder=True)
    out.update(ops=done, applied=bool(done))
    if errs:
        out["errors"] = errs
    return out


def brief(res):
    """develop-enter／close 用一行摘要；無動作 → None。"""
    ops = res.get("ops") or []
    if not ops:
        return None
    zh = {"create": "新建", "link": "接上", "status": "改狀態", "mode": "改審核式／迭代式", "replaces": "登記取代"}
    return "；".join("%s %s%s" % (zh[o["op"]], o.get("did") or "", "→" + o["item"] if o.get("item") else "") for o in ops[:12])


def _active_dirs(root):
    for s in sorted((Path(root) / "sessions").glob("*/SESSION.md")):
        try:
            if re.search(r"(?m)^status:\s*['\"]?active", s.read_text(encoding="utf-8")):
                yield s.parent
        except OSError:
            continue


def main(argv=None):
    ap = argparse.ArgumentParser(description="ItemUnitLaw：待批／待裁與裁決同步到 TASKLIST item")
    ap.add_argument("acs", nargs="?")
    ap.add_argument("--all-active", action="store_true", help="一次性回填：所有 active 卡")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--json", action="store_true", help="相容旗標（輸出恆為 JSON）")
    a = ap.parse_args(argv)
    if a.all_active:
        res = {}
        for d in _active_dirs(DL._sessions_root().parent):
            try:
                r = sync(d, apply=a.apply)
            except Exception as e:  # noqa: BLE001 — 單卡壞檔不中斷整批
                r = {"ops": [], "error": repr(e)[:200]}
            if r.get("ops") or r.get("error") or r.get("errors"):
                res[d.name] = r
    elif a.acs:
        res = sync(DL._acs_dir(a.acs).resolve(), apply=a.apply)
    else:
        ap.error("ACS 或 --all-active")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
