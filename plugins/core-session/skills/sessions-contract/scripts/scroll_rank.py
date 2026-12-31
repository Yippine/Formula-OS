#!/usr/bin/env python3
"""scroll_rank.py — 卷軸大排序帳本（RankLedger，I46 261111 個人中心）。

排序因子只在本模組定義與計算；排版（hub_layout._layout）、預算（hub_once.budget）、收集（hub_collect）只呼叫這裡的函式，
排完由 commit() 把版面序寫進單位的 `rank`（scroll_state 帳）；之後所有重寫閱讀面的路徑（flush 整份重產、GhostSweep、送出重寫、
prune、接尾鄰居）一律以 ranked()／sort_key 讀 rank，不再各自照 seq 或重算因子。

$$\\text{Rank}(e) = \\text{Guard}(\\text{你點名} \\succ \\text{你改過未送}) \\succ \\text{CardOrder}(\\text{主線層級／主題} \\succ \\text{Priority}\\downarrow \\succ \\text{卡片檔卡序})
\\succ \\text{TurnLatest}(\\text{同卡 turn 新}\\to\\text{舊}) \\succ \\text{ItemOrig}(\\text{同 turn item 原檔序})$$

ThreeTier（261109 D5.1「卡優先序→turn 新到舊→item 原序、去掉分區，兩條護欄恆置頂」不回＝同意）：
版面只剩三層排序＋兩條護欄；舊分區（新到冷卻置頂、AskFirst 待裁／要你做全卷置頂、卡內 S→D→T→Q、答案接上時間插隊）全數撤除。

| 因子 | 函式 | 說明 |
|---|---|---|
| G1 你點名：top（新置頂先）→ 你指定／展開（budget T1，_zone＝2）→ 你問的答案（最新直答 fresh_pin、提問答案接上一小時內） | guard_of | 護欄一 |
| G2 你改過未送（budget 標 _edited；狀態 edited） | guard_of | 護欄二；LeadGuard：不當第一個單位（版首目錄掛第一個） |
| R3 CardOrder：主線層級（MainlineScroll／ScrollQuery 主題／你置頂的卡）≻ 卡分數高 → 低 ≻ 卡片檔卡序 | group_order／mainline_tier／group_key | 卡優先序 |
| R5 TurnLatest＋ItemOrig：同卡 turn 依來源 turn 編號新 → 舊（中心轉寫／回報副本取來源卡的 turn）；同 turn item 依原檔位置（自由格式 free 最前，TypeFlowLaw 261123） | latest_first | 第二、三層 |
| B1 Named：你指定（新指定先） | named_order | 只管預算收錄 |
| B2 Rotation：各卡加權輪流（1＋分數÷25）；新到冷卻 is_fresh 只讓新到先被收，不改版面序 | weight／is_fresh | 只管預算收錄 |

B1／B2 只決定「預算內誰先被收」（顯示與否），不改版面序；版面序以 Guard＋R3＋R5 為準，commit() 落帳。"""
import os
from pathlib import Path

import scroll_state as _st

# budget 標 _zone＝收進來的層（0＝T0 你改過／等答／待批、2＝你指定、1＝新到、3＝其餘）；ThreeTier 起版面只認 _zone 2（你指定＝護欄一），
# 其餘層只決定預算收錄。ZONE_RANK 留給舊引用（zone_of），不再參與版面排序。
ZONE_RANK = {2: 0, 1: 1, 0: 2, 3: 2}
FRESH_TTL_S = int(os.environ.get("AI_CORE_HUB_FRESH_TTL_S") or 3600)   # FreshCooldown：新到單位置頂的冷卻期（秒；同展開 1 小時）
OWN_GROUP = 0      # 分組鍵第一欄：中心自己一區
CARD_GROUP = 1     # 分組鍵第一欄：各卡
NO_RANK = 10 ** 6  # 卡序查無（不在卡片檔）→ 排最後


def zone_of(e):
    return ZONE_RANK.get(e.get("_zone", 9), 9)


def is_edited(e):
    """護欄二：你改過未送（budget 依 keep 標 _edited；或狀態帳 edited）。"""
    return bool(e.get("_edited")) or e.get("state") == "edited"


def mark_edited(order, keep):
    """budget 呼叫：keep（你改過未送的 uid）→ 標 _edited，其餘撤標。"""
    for e in order:
        if e["uid"] in keep:
            e["_edited"] = True
        else:
            e.pop("_edited", None)


def guard_of(e, now=None):
    """ThreeTier 護欄 → 排序鍵 tuple｜None（不在護欄＝走三層排序）。
    G1 你點名：top（新置頂先）→ 你指定／展開（_zone 2／_man）→ 你問的答案（最新直答、答案接上 FRESH_TTL_S 內）；G2 你改過未送。"""
    if e.get("pin_top"):
        return (0, 0, -float(e["pin_top"]))
    if e.get("_zone") == 2 or e.get("_man"):
        return (0, 1, 0)
    if e.get("fresh_pin"):
        return (0, 2, 0)
    a = float(e.get("answered_at") or 0)
    if a and (now if now is not None else __import__("time").time()) - a < FRESH_TTL_S:
        return (0, 3, -a)
    if is_edited(e):
        return (1, 0, 0)
    return None


def zone_order(out):
    """護欄置頂（穩定排序）：G1 你點名 → G2 你改過未送 → 其餘照三層排序原序；沒有任何護欄單位 → 原物件。"""
    now = __import__("time").time()
    g = [guard_of(e, now) for e in out]
    if not any(x is not None for x in g):
        return out
    idx = sorted(range(len(out)), key=lambda i: (0, g[i]) if g[i] is not None else (1,))
    return [out[i] for i in idx]


def tier_of(e):
    """單位的主線層級（hub_layout 填 _tier；未開 scroll_tiers 的中心全為 NO_TIER）。"""
    t = e.get("_tier")
    return NO_TIER if t is None else t   # PinFirst：置頂卡層級 0，不得被 or 當成「無層級」


def tier_in(prio, acs):
    t = ((prio or {}).get(acs) or {}).get("tier")
    return NO_TIER if t is None else t


def is_fresh(e, now, unit_time):
    """R1 新到：來源時間在 FRESH_TTL_S 冷卻期內（冷卻期到自動回卡序）。"""
    return now - unit_time(e) <= FRESH_TTL_S


def collect_key(card_rank, seq):
    """R4 收集鍵（hub_collect want）：（卡片檔卡序, 子卷軸 seq）——重排時成為單位的 _rank，供 group_key 取卡序。"""
    return (card_rank, seq or 0)


def group_key(e, card_of_callback, own_card):
    """R4 分組鍵 → (類別, 卡序, 卡名)；card_of_callback(e) → (卡序, 卡名)|None（中心轉寫的回報副本歸原卡）；
    中心自己一區卡名＝own_card（hub_collect.OWN_CARD）。
    副作用同原 _layout：回報副本記 hub_card。"""
    hb = e.get("hub")
    if hb:
        return (CARD_GROUP, (e.get("_rank") or (NO_RANK, 0))[0], hb["card"])
    rk = card_of_callback(e)
    if rk:
        e["hub_card"] = rk[1]
        return (CARD_GROUP, rk[0], rk[1])
    e.pop("hub_card", None)
    return (OWN_GROUP, 0, own_card)


NO_TIER = 10 ** 3  # 主線層級查無（未開 scroll_tiers 的中心全部同值＝不影響排序）


def group_order(keys, score_of, tier_of=None):
    """R3＋R4：（MainlineScroll 主線層級小 → 大）≻ Priority 高 → 低；同分（或暫無分 −1）照原序：中心自己、卡序。"""
    return sorted(keys, key=lambda k: (tier_of(k) if tier_of else NO_TIER, -score_of(k), k))


def mainline_tier(hub, cards_path=None):
    """MainlineScroll→ {ACS: 層級}。
    來源＝on-track.json[中心].tiers（與 card_rank.plan 卡序同一份；人格帳本 mainline 由中心同步進 tiers）；開關＝中心設定帳 `scroll.tiers`
    （各中心 profile，缺欄視為關閉）；未命中 tiers 的卡＝len(tiers)+1（排在命中層之後、rank 99「後排」之前），讀不到 → {}。"""
    try:
        import argparse
        import card_rank as cr
        import session_views as sv
        import scroll_query as sq
        qc = sq.conf(hub)
        if qc:   # ScrollQuery（433）：卷軸依 scroll.query.topics 的主題優先序排
            out = {a: (qc["topics"].index(t) + 1 if t in qc["topics"] else len(qc["topics"]) + 1)
                   for a, t in sq.topic_map(hub).items()}
            out.update({a: 0 for a in pinned_cards(hub)})   # PinFirst：你置頂的卡層級 0，排在所有主題之前
            return out
        if not sv.scroll_pref(hub, "tiers", False):
            return {}
        tiers = cr.mainline_tiers(None, argparse.Namespace(hub=hub))
        path = cards_path or sv.cards_path(argparse.Namespace(cards=None, config=None), hub)
        data = sv.yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001 — 讀不到 → 照舊只排分數
        return {}
    out = {}
    for repo, cards in data.items():
        if str(repo).startswith("_") or not isinstance(cards, dict):
            continue
        for c, body in cards.items():
            ranks = [r for r, ts in tiers if set(cr.card_task_names(body)) & ts]
            for a in cr.card_acs(body):
                out.setdefault(a, min(ranks) if ranks else len(tiers) + 1)
    return out


def pinned_cards(hub):
    """你置頂的卡（`hub_ledgers.py {中心} pin ACS`）→ ACS 清單；讀不到 → []。"""
    try:
        import hub_collect as hc
        import hub_ledgers as hl
        import session_views as sv
        root = Path(sv.AI_CORE_HOME if hasattr(sv, "AI_CORE_HOME") else sv.ai_core_dir())
        acs = sv.PP.hub_center_acs(root, hub)
        if not acs:
            return []
        center = root / "sessions" / acs
        if not (center / "SESSION.md").is_file():
            center = hc._child_dir("", acs)
        c = hl.ctx_center(center) if center is not None else None
        return hl.pins(c) if c is not None else []
    except Exception:  # noqa: BLE001
        return []


def weight(score):
    """B2 加權輪流的權重：Priority 0–99 → 每輪 1–4 個單位。"""
    return 1 + int(max(score, 0)) // 25


def latest_first(entries, unit_time, item_pos, turn_key=None):
    """R5 卡區內：turn 新 → 舊；同 turn 內 item 依原檔位置（item_pos）。
    turn_key(e) → (來源 ACS, 來源 turn 編號)：同一 ACS 內依 turn 編號新 → 舊（卷軸顯示的就是這個編號；檔案時間會因補寫／改檔失真）；
    一張卡掛多個 ACS 時，ACS 之間依各自最新來源時間新 → 舊。未給 turn_key → 以（acs, 檔）為 turn、來源時間新 → 舊。"""
    if turn_key is None:
        tk = lambda e: (e.get("acs") or "", e.get("path") or "")   # noqa: E731
        tt = {}
        for e in entries:
            tt[tk(e)] = max(tt.get(tk(e), 0.0), unit_time(e))
        return sorted(entries, key=lambda e: (-tt[tk(e)], tk(e), item_pos(e), e.get("seq") or 0))
    keys = {id(e): turn_key(e) for e in entries}
    at = {}
    for e in entries:
        a = keys[id(e)][0]
        at[a] = max(at.get(a, 0.0), unit_time(e))
    return sorted(entries, key=lambda e: (-at[keys[id(e)][0]], keys[id(e)][0], -keys[id(e)][1], e.get("path") or "", item_pos(e), e.get("seq") or 0))


def named_order(man, manual_rank, man_sel):
    """B1 你指定：新指定先（點名時間 ts 由新到舊）。"""
    return sorted(man, key=lambda x: manual_rank.get(man_sel(x), ""), reverse=True)


def layout_order(out, ask_lead=None):
    """版面序最後一道：護欄置頂（zone_order）＋ LeadGuard（你改過未送的單位不當第一個；版首目錄掛第一個單位）。
    ask_lead 參數保留相容、已不使用（AskFirst 隨 ThreeTier 撤除）。"""
    res = zone_order(out)
    if res and is_edited(res[0]):
        k = next((i for i, e in enumerate(res) if not is_edited(e)), None)
        if k:
            res = list(res)
            res.insert(0, res.pop(k))
    return res


def commit(order):
    """排版完成 → 版面序寫進單位 rank（state 帳唯一排序真相；重排唯一寫入口）。"""
    _st.set_rank(order)


def positions(entries):
    """uid → 版面位置（讀 rank）；相鄰判定（接尾移區首／底區）用。"""
    return {e["uid"]: i for i, e in enumerate(ranked(entries))}


def ranked(entries):
    """讀 rank：依版面序回傳（沒排過的依 seq 接在後面）；重寫閱讀面一律走這裡。"""
    return sorted(entries, key=_st.sort_key)

