#!/usr/bin/env python3
"""hub_backfill.py — 卷軸總帳依卡片 tasklist 完成進度回填「未看／已看」（TaskBoundaryLaw）。

使用者回饋。

判定（每個卷軸總帳 item 列＝中心 plain 的一個 item block，uid＝{中心 ACS}/{turn}/{Q}）：
  1. 來源卡：該 turn 的 `{turn}-ai.md`＋`.plain.md` 內出現最多次的「他卡 ACS id」（排除中心自己與其他中心）；
     不在本中心卡表 → 不動（中心自己的 FOS 通知等）。
  2. 卡的 task：SESSION.md `task:` ≻ 卡表 Task 欄；無 TASKLIST → 不動（不替你開卡）。
  3. 時間界線＝卡的完成進度：task 已完成／封存或 TASKLIST 無未完成 item → 已看（seen_via＝backfill:task-done）；
     否則以標題字元雙字詞 Jaccard 對到 tasklist item（≥ MATCH_MIN）：對到未完成 → 未看＋綁 task#id；對到已完成 → 已看＋綁；
     沒對到：通知類不動（純資訊），其餘（待辦／待裁／優化／觀察／提醒）→ 未看（未完成卡的待辦先當沒看過）。
  4. 已有裁決（decision＝approved／rejected）的列不翻回未看（你已回過＝已處理）。
  5. 補收：帳內沒有、但中心 plain 有的未完成卡待辦類 block（待辦／待裁／優化／觀察／提醒）→ 以未看入帳：
     標題對到某「未完成 tasklist item」→ 綁 task#id（同一 item 只收最新一則）；對不到 → 只收該卡最新一次轉述那輪
     （時間界線＝最新轉述，較早的已被取代）。只入帳、不上卷軸，卷軸選取照舊由 scroll_select 決定。
寫入一律經 hub_ledgers.record → ledger_store（L8）；預設乾跑，--apply 才寫。保留 SOP（已看 30 天、未看全存）不在這裡，
見 hub-scroll-ledger SKILL.md RetentionLaw。
"""
import collections
import json
import re
from pathlib import Path

DONE = {"completed", "archived", "skipped", "superseded", "cancelled"}
MATCH_MIN = 0.3
ACS_RE = re.compile(r"\b(\d{6}-(?:\d{6}-)?[a-z0-9]+(?:-[a-z0-9]+)*)")
EMOJI_RE = re.compile(r"[🔔📣🔧⚖️👀❓⚠️📌［］\[\]（）()：:｜|`*]|FOS|通知|提醒|待辦|待裁|優化|裁決|觀察")


def _grams(s):
    s = EMOJI_RE.sub("", str(s or ""))
    s = re.sub(r"\s+", "", s)
    return {s[i:i + 2] for i in range(len(s) - 1)} or ({s} if s else set())


def sim(a, b):
    x, y = _grams(a), _grams(b)
    return len(x & y) / len(x | y) if x and y else 0.0


def cards_of(root, hub):
    """卡表 → {acs: task|None}（卡名只用來顯示，不參與判定）。"""
    import yaml
    import session_views as sv
    f = sv.PP.hub_cards_path(Path(root), hub)   # hub-cards-{hub}.yaml ≻ 舊 session-cards-{hub}.yaml
    try:
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    except (OSError, ValueError):
        return {}
    out = {}

    def walk(x):
        if isinstance(x, dict):
            if isinstance(x.get("ACS"), str):
                m = ACS_RE.search(x["ACS"])
                if m:
                    t = x.get("Task")
                    t = t if isinstance(t, str) else None
                    out[m.group(1)] = t.strip() if t else None
            for v in x.values():
                walk(v)
    walk(d)
    return out


def task_of(root, acs, fallback=None):
    f = Path(root) / "sessions" / acs / "SESSION.md"
    try:
        m = re.search(r"(?m)^task:\s*['\"]?([a-z0-9][\w-]*)", f.read_text(encoding="utf-8"))
    except OSError:
        m = None
    return m.group(1) if m else fallback


def task_progress(root, task):
    """→ (done_all, items)｜None（無 TASKLIST）。done_all＝TASK 已完成／封存或無未完成 item。"""
    if not task:
        return None
    td = Path(root) / "tasks" / task
    try:
        items = json.loads((td / "TASKLIST.json").read_text(encoding="utf-8")).get("items") or []
    except (OSError, ValueError):
        return None
    try:
        st = re.search(r"(?m)^status:\s*['\"]?(\w+)", (td / "TASK.md").read_text(encoding="utf-8"))
        st = st.group(1) if st else ""
    except OSError:
        st = ""
    done_all = st in ("completed", "archived") or not any(str(i.get("status")) not in DONE for i in items)
    return done_all, items


def source_card(root, center_acs, turn, others=()):
    """中心 turn 引用最多的他卡 ACS（排除中心自己與其他中心）。"""
    d = Path(root) / "sessions" / center_acs / "turns"
    cnt = collections.Counter()
    for f in sorted(d.glob("%04d-ai*.md" % int(turn))) + sorted(d.glob("%d-ai*.md" % int(turn))):
        try:
            cnt.update(a for a in ACS_RE.findall(f.read_text(encoding="utf-8")) if a != center_acs and a not in others)
        except OSError:
            continue
    return cnt.most_common(1)[0][0] if cnt else None


PLAIN_RE = re.compile(r"^(\d+)-ai\.plain\.md$")


def plain_blocks(root, center_acs):
    """中心 plain 全部 item block → [(turn, Q, title, kind)]（由新到舊）。"""
    import hub_kinds as hk
    d = Path(root) / "sessions" / center_acs / "turns"
    out = []
    for f in d.glob("*-ai.plain.md"):
        m = PLAIN_RE.match(f.name)
        if not m:
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except OSError:
            continue
        for line in text.split("\n"):
            h = hk.HEAD_RE.match(line.strip())
            if h and h.group("id"):
                kind = hk.classify(h.group("id"), h.group("title"))
                if kind != "hidden":
                    out.append((int(m.group(1)), h.group("id"), h.group("title").strip()[:120], kind))
    return sorted(out, key=lambda r: -r[0])


def collect(root, center_acs, hub, items, other_hubs=()):
    """補收（判定 5）：→ [{uid, acs, turn, item, kind, title, seen:False, task}]。"""
    cards = cards_of(root, hub)
    want, src_memo, prog_memo, latest = {}, {}, {}, {}
    for turn, q, title, kind in plain_blocks(root, center_acs):
        uid = "%s/%d/%s" % (center_acs, turn, q)
        if kind == "notice":
            continue
        if turn not in src_memo:
            src_memo[turn] = source_card(root, center_acs, turn, others=other_hubs)
        src = src_memo[turn]
        if not src or src not in cards:
            continue
        latest.setdefault(src, turn)   # 該卡最新一次轉述（含已入帳者）
        if uid in items:
            continue
        task = task_of(root, src, cards.get(src))
        if task not in prog_memo:
            prog_memo[task] = task_progress(root, task)
        pg = prog_memo[task]
        if pg is None or pg[0]:
            continue
        best = max(((sim(title, i.get("title")), i) for i in pg[1] if str(i.get("status")) not in DONE),
                   key=lambda p: p[0], default=(0, None))
        if best[0] >= MATCH_MIN:
            ref, why = "%s#%s" % (task, best[1].get("id")), "collect-item"
        else:
            # 時間界線（中心開發端自決）：對不到 item 時，只收該卡「最新一次」中心轉述那輪的待辦類 block——
            # 較早的轉述已被後來的取代；plain_blocks 由新到舊，第一個遇到的 turn 即最新。
            if turn != latest[src]:
                continue
            ref, why = None, "collect-latest"
        key = ref or uid
        if key in want:      # 同一 tasklist item 只收最新一則
            continue
        want[key] = {"uid": uid, "acs": center_acs, "turn": turn, "item": q, "kind": kind, "title": title,
                     "seen": False, "seen_via": "backfill:" + why, "task": ref, "card": src, "why": why}
    return list(want.values())


def plan(root, center_acs, hub, items, other_hubs=()):
    """→ [{uid, seen, task?, why}]：只回要改的列。items＝hub_ledgers.items_view（含已看 30 天內）＋全 fold 皆可。"""
    cards = cards_of(root, hub)
    prog_memo, out = {}, []
    for uid, x in items.items():
        parts = uid.split("/")
        if len(parts) != 3 or x.get("hide"):
            continue
        src = source_card(root, center_acs, parts[1], others=other_hubs)
        if not src or src not in cards:
            continue
        task = task_of(root, src, cards.get(src))
        if task not in prog_memo:
            prog_memo[task] = task_progress(root, task)
        pg = prog_memo[task]
        if pg is None:
            continue
        done_all, tl = pg
        decided = x.get("decision") in ("approved", "rejected")
        if done_all:
            want, ref, why = True, None, "task-done"
        else:
            best = max(((sim(x.get("title"), i.get("title")), i) for i in tl), key=lambda p: p[0], default=(0, None))
            if best[0] >= MATCH_MIN:
                it = best[1]
                want, ref = str(it.get("status")) in DONE, "%s#%s" % (task, it.get("id"))
                why = "item-%s" % ("done" if want else "open")
            elif x.get("kind") == "notice":
                continue
            else:
                want, ref, why = False, None, "card-open"
        if want is False and decided:
            continue
        rec = {}
        if bool(x.get("seen")) != want:
            rec.update({"seen": want, "seen_via": "backfill:" + why})
        if ref and x.get("task") != ref:
            rec["task"] = ref
        if rec:
            out.append(dict(rec, uid=uid, card=src, why=why))
    return out


def run(center_dir, apply=False):
    import hub_ledgers as hl
    c = hl.ctx_center(center_dir)
    if c is None:
        return {"result": "error", "why": "不是中心"}
    root, hub, acs = hl.root_of(center_dir), hl.hub_name(center_dir), Path(center_dir).name
    from sv_config import PP

    others = [h.acs for h in PP.hub_identities(root) if h.acs and h.acs != acs and (not h.system or h.formal)]
    items = hl.fold(c, "item")
    rows = plan(root, acs, hub, items, others) + collect(root, acs, hub, items, others)
    written = 0
    if apply and rows:
        recs = [{k: v for k, v in r.items() if k not in ("card", "why")} for r in rows]
        written = hl.record(c, recs, view=items, node="bind")
    by = collections.Counter("%s→%s" % (r["why"], "seen" if r.get("seen") else ("unseen" if "seen" in r else "bind")) for r in rows)
    return {"result": "ok", "hub": hub, "apply": apply, "changes": len(rows), "written": written,
            "by_reason": dict(by), "sample": rows[:20]}
