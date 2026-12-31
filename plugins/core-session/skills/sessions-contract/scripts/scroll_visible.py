#!/usr/bin/env python3
"""scroll_visible.py — 中心卷軸單一判定（I49 S6 第一階段）。

$$\\text{Scroll}(hub)=\\text{Budget}\\big(\\text{Order}(\\{u\\mid show(u,F,hub)\\})\\big)$$

show(u, F, hub) → (bool, why)，7 條依序（第一條命中即定案）：
  R1 你處理過     state ∈ {sent, deleted, hidden_user, snoozed 未到期}、總帳已看事實、你的不顯示案例 → 不顯示
  R2 來源已了結   status ∈ {已裁, 已完成, 已取代, 已回答}、SESSIONLIST --supersedes → 不顯示（改過未送的 status 恆為「改過未送」，不會落入）
  R6 改過未送／等答／新回覆 → 顯示（先於 R3–R5）
  R3 噪音類型     非 item 單位、對話直出等噪音、子卡 raw 非 D／T（等中心改寫）→ 不顯示
  R4 範圍         卡不在本中心接管範圍；有 topics 依主題（未裁 D／待批不受主題限制），無 topics 才用 focus 名單；他中心內容 → 不顯示
  R5 同 key 最新  中心改寫已落地（同 key 新版本）、標頭編號≠標題編號（IdGate）、重複只留最新 → 不顯示
  R7 其餘         顯示

Order（單一排序鍵 order_key）：置頂（R6、你點名 show／want、最新直答、剛喚醒 woke 一小時）→ 第二套新單位（急件先）→
  第一套（卡序：你置頂 ≻ 中心 ≻ 卡總分；卡內 turn 新到舊、六類序）→ 已畫留場。本序只是選取結果的列舉序（visible／query_order 皆當集合用），
  不定版面；卷軸版面序唯一定義＝scroll_rank ThreeTier（護欄 → 卡優先序 → turn 新到舊 → item 原序，261109 D5.1／261123）。
Budget（TwoSet，GRACE_S 一小時）：第一套＝前 ACS_N 卡 × 各最新 TURN_N turn；第二套＝其餘一小時內新到；刷出保留＝第一套刷出後
  一小時（只看 out_ts，不再要求卡仍在前三，T2）；子卷軸同一 Budget。到期只決定這次畫不畫，不寫事實。
不變式：已畫上卷軸（scroll_state.on_screen）的單位只因 R1／R2 事實（含同 key 新版本落地＝取代事實）離開；
  R3／R4／R5 其餘理由與 Budget 寬限到期都不拿下已畫塊（UnrepliedStays，i28 P4／個人中心 L9；舊版寬限到期會收回）。

單一引擎（i28 S5）：v1 舊鏈、dual 比對帳與 scroll.engine 開關已刪；本模組是唯一可見性判定，dual_lint L0 禁止再出現第二引擎。"""
import datetime as dt
import json
import re
import time
from pathlib import Path

GRACE_S = 3600          # Budget：第二套新單位、刷出保留、剛喚醒置頂、已畫留場
ACS_N, TURN_N = 3, 3    # 第一套：前三卡 × 各最新三 turn
BUDGET_FILE = "scroll-v2-budget.json"   # Budget 自身記憶（in_top／out_ts／drawn_ts）；不是事實帳
EXIT = ("已裁", "已完成", "已取代", "已回答", "進度")   # 進度＝ProgressOnly
USER_KEEP = ("hidden_user", "snoozed", "sent", "deleted", "expired")
RAW_TYPES = ("待裁", "待你做")
FACT_EXIT = ("R1", "R2")             # 已畫塊可離開的規則
FACT_WHY = ("R5:src_gone", "R5:center_rewrite", "R5:id_mismatch", "R5:decision_once")   # 同 key 新版本落地＝取代事實（I49 S3）；編號不一致撤出待補件（D478.1 你明說），已畫塊照退
REPLACE_WHY = ("R2:supersedes", "R2:interim", "R5:decision_once", "R5:center_rewrite")   # 取代類（i28 S8「取代類照退場」）：已畫塊標已取代（已過期同層）
# R5:center_rewrite（i28 S10 列入）：已畫子卡 raw 退場後現檔重畫延到下個寫盤時機；讀回由 scroll_parse HeadOwnFirst 擋住舊塊標頭經 alias 搶走改寫塊（i28-impl-s8 規則 4）
SRC_GONE = "src_gone"   # R5 dup 分支的孤兒單位（來源 item 已不在原檔）：標「來源已不在」，不算「重複」（i28 S13）
ASK_ONCE_WHY = "R5:ask_once:"   # AskOnce（i143，261120）：同卡較新輪重列同一件「要你做／待裁」→ 舊塊＝已取代（取代事實，已畫照退）
PIN_TWIN_WHY = "R5:pin_twin:"   # PinTwinOne（i144，261121）：你點名展開子卡原塊（show／top）且中心轉寫版同 key（來源指標同 acs／輪／項，不看 N／Q 字母）→ 中心版讓位只留一份；可復原（點名撤銷或送出後中心版照規則回來）、不標已過期
PIN_TWIN_TAG = "點名版代表"
SAME_SRC_WHY = "R5:dup_same_src:"   # 同來源新轉寫落地（i28 S9）＝同 key 新版本，已畫的舊轉寫照退（標已重複）
RELAY_ONLY_TAG = "純對照行"
FREE_WHY = "自由格式"   # 對話直出已過期原因（＝hub_kinds.FREE_LABEL；scroll_state.EXPIRE_KEEP_S 以此為鍵、expire_free_chats 寫入）
ONE_BLOCK_WHY = ("R3:noise:同源併入", "R3:noise:提醒已更新")   # OneBlockLaw（hub_samesrc）：同內容已由另一塊承載＝取代事實，已畫塊照退
LAST_F = {}    # 本程序最近一次 facts（center_dir → F），供 apply 讀 CardSupersede
LAST = {}      # 本程序最近一次 v2 選取（center_dir → result），供 LineCap 必留


# ------------------------------------------------------------------ 選取結果
def keep(center_dir):
    return set((LAST.get(str(center_dir)) or {}).get("visible") or ())


# ------------------------------------------------------------------ 事實 F
def ah_src(e, center_dir):
    """單位來源 uid（子卡副本＝自己；中心轉寫＝alias 或來源標記）。"""
    return __import__("hub_autohide").src_uid(e, center_dir)


def _hub_ctx(name, center_dir):
    import scroll_query as sq
    c = sq.conf(name) if name else None
    topics = list(c["topics"]) if c else None
    focus = None
    if not topics:   # T6：無主題才用 focus 作為 R4 名單參數
        try:
            import session_views as sv
            focus = set(sv.scroll_pref(name, "focus", []) or []) or None
        except Exception:  # noqa: BLE001
            focus = None
    return {"name": name, "center": Path(center_dir).name, "topics": topics, "focus": focus}


def _taken(name):
    try:
        import hub_collect as hc
        return {a for c in hc.taken_cards(name) if c.get("taken") for a in c["acs"]}
    except Exception:  # noqa: BLE001 — 卡檔讀不到：不據以排除
        return None


def _topic_map(name):
    """主題：依 on-track 主線（卡的 task ∈ 主線 tasks）；不讀 focus（T6：舊 topic_map 的「名單卡＝FOS」不帶進 v2）。"""
    out = {}
    try:
        import argparse
        import card_rank as cr
        import scroll_query as sq
        import session_views as sv
        data = sv.yaml.safe_load(Path(sv.cards_path(argparse.Namespace(cards=None, config=None), name)).read_text(encoding="utf-8")) or {}
        tiers = sq._ontrack(name)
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
    return out


@__import__("pass_memo").scoped
def facts(data, center_dir, name, now=None, hub=None):
    """→ F：show() 需要的事實與分類（一次算好，show 本身不讀檔）。"""
    import hub_kinds as hk
    import hub_once as ho
    import hub_seen as hs
    import scroll_query as sq
    import scroll_select as ss
    import scroll_state as st
    sq._fresh()
    hub = hub or _hub_ctx(name, center_dir)
    center = hub["center"]
    now = now or time.time()
    ents = data.get("entries") or []
    asked = set(st.asked_map(data))
    protect = {e["uid"] for e in ents if st.state_of(e) == "edited"}
    try:
        import hub_ledgers as hlg
        c = hlg.ctx_center(center_dir)
        view = hlg.items_view(c) if c is not None else {}
    except Exception:  # noqa: BLE001 — 總帳讀不到：只看 SCROLL.json 狀態
        c, view = None, {}
    F = {"now": now, "ctx": c, "view": view, "asked": asked, "protect": protect, "status": {}, "src": {}, "card": {}, "t": {},
         "kind": {}, "title": {}, "body": {}, "noise": {}, "eligible": set(), "urgent": set(), "supersedes": set(),
         "replaced": set(), "idgap": set(), "other_hub": {}, "hide_case": set(), "dup": {}, "taken": _taken(name),
         "topic": _topic_map(name) if hub.get("topics") else {}}
    try:
        F["replaced"] = ss._replaced(data, center_dir, center)
    except Exception:  # noqa: BLE001
        pass
    hubs, other_on = {}, False
    try:
        import hub_autohide as ah
        import scroll_ledger_ops as ops
        other_on = bool(ops.switch(name, "other_hub_out"))
        hubs = ah._formal_hubs() if other_on else {}
    except Exception:  # noqa: BLE001
        pass
    sup_cache = {}
    need = __import__("hub_need_plain")
    for e in ents:
        u = e["uid"]
        try:
            F["status"][u] = sq.status(e, center_dir, asked, protect)
        except Exception:  # noqa: BLE001 — 判不出不浮現
            F["status"][u] = "判不出"
        src = sq._src(e, center_dir)
        F["src"][u] = "%s/%d/%s" % src if src and src[2] else None
        if F["status"][u] == "新回覆" and not e.get("hub"):   # 轉寫副本（來源標記指向子卡）不算中心回覆：alias 欄未掛時也照來源標記判
            try:
                if str(ah_src(e, center_dir) or u) != u:
                    F["status"][u] = "資訊"
            except Exception:  # noqa: BLE001
                pass
        try:
            F["card"][u] = ho.card_acs(e, center_dir)
        except Exception:  # noqa: BLE001
            F["card"][u] = e.get("acs") or center
        try:
            F["t"][u] = max(float(__import__("scroll_facts").unit_created(e, center_dir) or 0), float(e.get("answered_at") or 0),
                            __import__("scroll_facts").landed_at(e, data))   # i18 F6：一小時從 max(created, 答案接上, 首次落地) 起算（晚到的照留滿一小時）   # 只認 created（i17 L6）：沒有 created＝不是剛到，禁 mtime
        except Exception:  # noqa: BLE001
            F["t"][u] = 0.0
        try:
            if hs.superseded(e, sup_cache):
                F["supersedes"].add(u)
        except Exception:  # noqa: BLE001
            pass
        if other_on:
            try:
                h = ah.other_hub(e, center_dir, name, hubs)
                if h:
                    F["other_hub"][u] = h
            except Exception:  # noqa: BLE001
                pass
        _origin_other(F, e, center_dir, center, name)
        _classify(F, e, center_dir, center, hk, hs, sq, ss, need)
    _hide_cases(F)
    F["card_super"] = card_super(ents, center_dir, F["card"], center)
    F["interim"] = _interim(F, ents, center_dir, center)
    return F


def _origin_other(F, e, center_dir, center, name):
    """OriginShowLaw（i28 S13，自 hub_collect.shown_elsewhere 併入）：本中心自己的待裁／待批（D／T）單位，起因卡屬另一中心
    （hub_route.origin_hub：本文點名卡 ACS，或本輪交辦／回報段落最相近者）→ F["other_hub"]（R4 他中心內容，由該中心卷軸呈現）。
    與 ah.other_hub（單位來源 ACS 屬哪個中心）互補、不同語意；判不出 → 不標（寧留勿藏）。"""
    u = e["uid"]
    if u in F["other_hub"] or F["card"].get(u) != center or e.get("hub") or not e.get("path") or not e.get("item"):
        return
    try:
        import hub_route as hr
        if "_idx" not in F:   # 只建一次（setdefault 會每次先算引數：4318 單位×讀卡檔 YAML ≈ 40 秒）
            F["_idx"] = hr.cards_index()
        o = hr.origin_hub(center_dir, e.get("path"), e.get("item"), F["_idx"])
    except Exception:  # noqa: BLE001
        return
    if o and o != name:
        F["other_hub"][u] = o


def _interim(F, ents, center_dir, center):
    """InterimOut（i28 S8 自 once_plan 接進 v2）：討論端過渡答覆，開發端已正式回答同一批話 → 過渡那份＝已取代。
    看過的中心輪以總帳 seen 認（v1 送出帳 su）。→ {uid}；讀不到 → 空（寧留勿藏）。"""
    try:
        import hub_interim_out as hio
        own = [e for e in ents if not e.get("hub")]
        su = {k for k, v in F["view"].items() if v.get("seen")}
        return set(hio.interim_out(own, own, su, center_dir, center, F["protect"] | F["asked"]))
    except Exception:  # noqa: BLE001
        return set()


def _once(F, ents, center_dir, center, pre):
    """DecisionOnce（261105 r11 rec-1「一個決定只出現一次」；i28 S8 自 once_plan 接進 v2 R5）：同卡重列同一待裁 → 每題只留最新一次完整說法；
    整塊重列 → F["once"]（R5:decision_once），夾新題 → F["once_fold"] 只摺列。身分＝來源卡＋來源輪（子卡 raw 與中心轉寫同一把尺：F["src"]）。
    pre＝R1–R4 後仍候選的 uid。"""
    import hub_once as ho
    by = {e["uid"]: e for e in ents}

    def ident(e):
        s = F["src"].get(e["uid"])
        if not s:
            return None
        a, n = s.split("/")[:2]
        return None if a == center else (a, int(n))
    try:
        drop, fold = ho.decision_once([by[u] for u in pre if u in by], center_dir, F["protect"] | F["asked"], ident=ident)
    except Exception:  # noqa: BLE001 — 判不出不藏
        drop, fold = [], {}
    F["once"], F["once_fold"] = set(drop), fold


_TURN = re.compile(r"^[^/]+/(\d+)")


def _alias(e, center_dir):
    """中心轉寫副本的來源 uid（自 hub_supersede 搬入，i28 S5）；中心自己的 hub 聚合單位 → None。"""
    return None if e.get("hub") else (e.get("alias") or __import__("scroll").alias_of(e, center_dir))


def src_turn(e, center_dir, card):
    """單位在來源卡的 turn 號：alias（轉寫副本的來源 uid）優先，其次 uid；不屬該卡 → None（自 hub_supersede 搬入）。"""
    for u in (_alias(e, center_dir), e.get("uid")):
        if u and str(u).split("/", 1)[0] == card:
            m = _TURN.match(str(u))
            if m:
                return int(m.group(1))
    return None


def card_super(ents, center_dir, cards, center):
    """CardSupersede（i28 R5／R6；吸收 hub_supersede）：中心轉寫副本以「來源卡 turn」比大小——同一張來源卡已有更新一輪的轉寫塊畫上卷軸，
    較舊輪的 T／D 轉寫塊＝已取代（不靠標題文字比對，也不需要中心寫 turn 時手動帶 --supersedes：R6 由此推導）。→ {舊 uid: 承接輪 uid}。
    CarryPoint（i28 S5）：提示行指向實際回指舊輪的承接輪，不是同卡最新已畫輪（舊：014）；
    承接輪有單位在正本 → 用其顯示 uid，否則 `卡/輪`。
    例外：待批；中心自己的輪；子卡原文（TakeoverLate：遲到的子卡 plain 是漏收不是取代）。你改過的塊由 unit_fate 保留並加提示行。"""
    import scroll_state as st
    import scroll_model as sm
    rows = []
    for e in ents:
        c = cards.get(e["uid"])
        if not c or c == center or e.get("group") == "待批" or not _alias(e, center_dir):
            continue
        n = src_turn(e, center_dir, c)
        if n is not None:
            rows.append((e, c, n))
    top, by_turn = {}, {}
    for e, c, n in rows:
        by_turn.setdefault((c, n), sm.disp_uid(e))
        if st.on_screen(e) or (e.get("rendered") and st.visible(e)):
            top[c] = max(top.get(c, 0), n)
    out, root = {}, Path(center_dir).parent
    for e, c, n in rows:
        if (e.get("item") or "")[:1].upper() in ("T", "D") and n < top.get(c, 0):
            k = carried(root, c, n)
            if k:
                out[e["uid"]] = by_turn.get((c, k)) or "%s/%03d" % (c, k)
    return out


def carried(sessions_root, card, n):
    """CarryTruth：使用者還沒處理的 T／D，只有同卡「更新的 AI 輪」明確回指
    舊輪 n（turn 檔連結或 `卡 | n` 指標＝承接／完成／改寫它）才算被取代；同卡只是有新輪、沒帶到它 → 不算（L2：只收被推翻／取代的）。
    → 承接輪號（最早回指的那一輪，CarryPoint）｜None。"""
    d = Path(sessions_root) / card / "turns"
    if not d.is_dir():
        return None
    pat = re.compile(r"%s/turns/(?:[^/\s)]+/)?0*%d-ai(?:\.plain)?\.md|%s \| 0*%d\s*[|\]]" % (re.escape(card), n, re.escape(card), n))
    hits = set()
    for k, f in __import__("pass_memo").ai_files(d):
        if k <= n:
            continue
        try:
            if pat.search(__import__("pass_memo").text(f)):
                hits.add(k)
        except OSError:
            continue
    return min(hits) if hits else None


def _classify(F, e, center_dir, center, hk, hs, sq, ss, need):
    """R3 分類：可上卷軸的 item（中心 hub plain，或子卡 raw D／T、急件）與噪音標籤。"""
    u = e["uid"]
    try:
        tag = hs.out_tag(e, center_dir, blank=False)
    except Exception:  # noqa: BLE001
        tag = None
    if not tag and (e.get("item") or "")[:1].upper() not in ("D", "T"):
        try:   # RelayOnlyOut（i28 S10，A2 R4）：通知類單位全是對照行（「看 X turn N（路徑）」）＝純指路，接進 R3 噪音（舊鏈 hub_body 同函式）；
            # D／T 的指路（「D11.1 仍待你回→見 011」）是承接輪的待辦提醒，歸 CardSupersede／ReminderOut 管，不在此藏（dedup_r11 reminder 案）
            tag = RELAY_ONLY_TAG if hs.relay_only(e, center_dir) else None
        except Exception:  # noqa: BLE001
            tag = None
    if tag:
        F["noise"][u] = "noise:%s" % tag
        return
    if e.get("free") == "chat" and not e.get("fresh_pin"):
        F["noise"][u] = "free_chat"
        return
    if e.get("free") == "chat" and e.get("fresh_pin"):   # FreshChatR3（261121 個人中心急件 3196）：最新直答 group＝已回覆、無 item，
        F["eligible"].add(u)                             # 舊版落到 not_item → 不進候選 → _pins 只收候選 → 置頂失效、永不上卷軸
        return
    if e.get("group") != "plain" or not e.get("item") or not F["src"].get(u):
        F["noise"][u] = "not_item"
        return
    body = sq._body(e, center_dir)
    kind = hk.kind_of_block(body)
    F["kind"][u], F["title"][u], F["body"][u] = kind, hk.title_of_block(body)[:120], body
    if kind == "hidden":
        F["noise"][u] = "kind_hidden"
        return
    try:
        alias = e.get("alias") or (ah_src(e, center_dir) if not e.get("hub") else None)
        if __import__("scroll_idgate").mismatch(dict(e, alias=alias if alias != u else None), body):   # R5 編號不一致（標頭 item≠標題編號）：撤出待補件
            F["idgap"].add(u)
    except Exception:  # noqa: BLE001
        pass
    if ss._qualified(e, center):
        F["eligible"].add(u)
        return
    if need.is_need(e):
        F["noise"][u] = "need_plain"
        return
    urgent = False
    try:
        urgent = ss._urgent(sq, e, center_dir)
    except Exception:  # noqa: BLE001
        pass
    if urgent:
        F["urgent"].add(u)
    if F["status"].get(u) in RAW_TYPES or urgent or (F["status"].get(u) == "資訊" and ss.raw_info(e, body, center_dir, F["t"].get(u))):   # RawTypeLaw 通知族（261115）
        F["eligible"].add(u)
    else:
        F["noise"][u] = "await_center_rewrite"


def _hide_cases(F):
    """你的不顯示案例（總帳 hide=true；同 uid，或同類且標題相似）→ R1。"""
    cases = [(u, v) for u, v in F["view"].items() if v.get("hide")]
    if not cases:
        return
    import hub_score as hsc
    import scroll_select as ss
    for u in F["eligible"]:
        s = F["src"].get(u)
        if any(cu == s or (v.get("kind") == F["kind"].get(u) and
                           hsc._item_sim("## " + F["title"].get(u, ""), "## " + (v.get("title") or "")) >= ss.HIDE_SIM)
               for cu, v in cases):
            F["hide_case"].add(u)


def _dups(F, pre, ents=(), center_dir=None, name=None):
    """R5 重複：三層重複判準（hub_score.repeat）；重複已看 → 不上；重複未看只留最新；同來源多份轉寫只留最新；
    送出過的內容換 uid 再轉寫（實質行 ≥ COVER_MIN 已在送出帳）→ 看過。pre＝R1–R4 後仍候選的 uid。"""
    import hub_score as hsc
    import scroll_select as ss
    by_ent = {e["uid"]: e for e in ents}
    out, groups = {}, {}
    for u in pre:
        if F["src"].get(u):
            groups.setdefault(F["src"][u], []).append(u)

    def newest(u):
        try:
            n = int(u.split("/")[-2] if u.count("/") >= 2 else 0)
        except ValueError:
            n = 0
        return (n, F["t"].get(u) or 0.0, u)
    by_src = {}
    for s, us in groups.items():   # i28 S9：同一來源被轉寫多份 → 只留最新一份
        us.sort(key=newest)
        by_src[s] = us[-1]
        for old in us[:-1]:
            out[old] = "dup_same_src:%s" % us[-1]
    _sent_once(F, pre, out, ents, center_dir, name)
    # i28 S9（A3 R8，SentOnce）：已看過／送出過的單位本文也進比對池——同一段內容換 uid 再轉寫要認得是看過的
    texts = {F["src"][u]: b for u, b in F["body"].items() if F["src"].get(u) and b}
    texts.update({s: F["body"].get(u, "") for s, u in by_src.items()})
    for s, u in by_src.items():
        try:
            score, of = hsc.repeat(s, texts[s], F["view"], texts)
        except Exception:  # noqa: BLE001
            continue
        if score < ss.REPEAT_HIDE or not of:
            continue
        if (F["view"].get(of) or {}).get("seen"):
            out[u] = "dup_seen:%s" % of
        elif of in by_src:
            out[by_src[of]] = "dup_newer:%s" % s
    for u in list(out):   # DupOrphanOut（i28 S13，自 hub_seen.dup_or_gone 併入）：來源 item 已不在原檔的孤兒單位（本文只剩佔位）不冒充「重複」
        e = by_ent.get(u)
        if e is not None and _src_gone(e, center_dir):
            out[u] = SRC_GONE
    F["dup"] = out


LINK_RE = re.compile(r"\]\((/?[^)\s]+?\.(?:md|json|yaml|tsv|csv|html|pdf))\)")
ASK_DICE = 0.55        # 標題同題門檻（同 hub_once.same_question）
ASK_DICE_LINKED = 0.3  # 指向同一份非 turn 檔時的標題門檻


def ask_targets(body):
    """單位本文指向的交付檔（不含 ACS turn／SESSION 對照連結）→ {相對路徑}。"""
    return {m.group(1).lstrip("/") for m in LINK_RE.finditer(body or "")
            if "/turns/" not in m.group(1) and not m.group(1).endswith("SESSION.md")}


def same_ask(a, b):
    """兩則要你做／待裁是否同一件事：標題數字相同，且 bare 標題雙連字 Dice ≥ ASK_DICE，或指向同一份交付檔且 Dice ≥ ASK_DICE_LINKED。
    a／b＝(bare 標題, 交付檔 set)。"""
    import hub_once as ho
    if set(re.findall(r"\d+", a[0])) != set(re.findall(r"\d+", b[0])):   # 標題數字不同（第 11／12 輪、#3／#4 部）＝不同件
        return False
    ba, bb = ho._bigrams(a[0]), ho._bigrams(b[0])
    dice = 2 * len(ba & bb) / (len(ba) + len(bb)) if ba and bb else 0.0
    return dice >= ASK_DICE or (bool(a[1] & b[1]) and dice >= ASK_DICE_LINKED)


NOTICE_CLASS = {"Q": "Q", "N": "Q"}   # NoticeOnce（i144）：通知類（子卡 Q＝中心轉寫 N）同一類比對


def notice_carry(F, u, n, v, a, b):
    """NoticeOnce 嚴門檻：通知換句話多、誤殺風險高 → 除 same_ask 外，
    較新那則須「明確回指舊輪」（本文帶 `卡 | n` 或 n-ai turn 連結）或「同一份交付檔」才算同件。→ bool。"""
    card = str(F["card"].get(u) or "")
    pat = r"%s \| 0*%d\b|%s/turns/(?:[^/\s)]+/)?0*%d-ai" % (re.escape(card), n, re.escape(card), n)
    return bool(re.search(pat, F["body"].get(v) or "")) or bool(a[1] & b[1])


def _ask_once(F, pre):
    """AskOnce：
    DecisionOnce 只認表格列＋中心轉寫、CardSupersede 只認轉寫副本、R5 重複只藏「舊的」且已畫塊受 UnrepliedStays 保護 → 子卡 raw 的
    T／D 換句話重列三輪全留。規則：同卡、同類（T 對 T、D 對 D）的候選單位，較新輪是同一件事（same_ask）→ 較舊那塊＝已取代，只留最新一則；
    已畫的舊塊照退（fact_exit）。你改過／問過的不動。→ F["ask_once"]＝{舊 uid: 最新 uid}。pre＝R1–R4 後仍候選的 uid。"""
    import hub_kinds as hk
    out, groups = {}, {}
    for u in pre:
        k = NOTICE_CLASS.get((u.rsplit("/", 1)[-1][:1] or "").upper(), (u.rsplit("/", 1)[-1][:1] or "").upper())
        if k not in ("T", "D", "Q") or u in F["protect"] or u in F["asked"] or not F["body"].get(u):
            continue
        src = F["src"].get(u) or u
        try:
            n = int(src.split("/")[1])
        except (IndexError, ValueError):
            continue
        groups.setdefault((F["card"].get(u), k), []).append((n, u, (hk.bare_title(F["title"].get(u) or ""), ask_targets(F["body"][u]))))
    for us in groups.values():
        us.sort(key=lambda x: (x[0], x[1]))
        for i, (n, u, key) in enumerate(us):
            newer = [v for m, v, kv in us[i + 1:] if m > n and same_ask(key, kv) and (u.rsplit("/", 1)[-1][:1] not in NOTICE_CLASS
                                                                                     or notice_carry(F, u, n, v, key, kv))]
            if newer:
                out[u] = newer[-1]
    for u, v in list(out.items()):   # 鏈收斂：一律指向最新一則
        while v in out:
            v = out[v]
        out[u] = v
    F["ask_once"] = out


def _src_gone(e, center_dir):
    """單位本文只剩 scroll_model._render_unit 的「此項已不在原檔」佔位＝來源 item 已消失。"""
    try:
        import scroll_model as sm
        return sm._render_unit(e, center_dir).startswith(sm.ITEM_GONE)
    except Exception:  # noqa: BLE001
        return False


def _sent_once(F, pre, out, ents, center_dir, name):
    """SentOnce（v1 hub_once 行比對）：送出判定只認 uid 時，同一段內容被換 uid 再轉寫又會出現
    → 候選單位（帶來源指標的轉寫／子卡 raw；中心自己的話不比，OwnSpeechIdentity）實質行 ≥ COVER_MIN 已在送出帳（送出當下的行／行雜湊）＝看過。"""
    if center_dir is None or not pre:
        return
    try:
        import hub_layout as hl
        import hub_seen as hs
        sl = hs.seen_index(center_dir, name)[0]
    except Exception:  # noqa: BLE001 — 送出帳讀不到：只靠身分
        return
    if not sl:
        return
    by_uid = {e["uid"]: e for e in ents}
    for u in pre:
        e = by_uid.get(u)
        if e is None or u in out or not F["src"].get(u):
            continue
        try:
            ls = [l for l in hs.unit_lines(e, center_dir) if not l.startswith("<!--")]   # 來源指標註解（輪號不同）不算內容
        except Exception:  # noqa: BLE001
            continue
        if ls and sum(1 for l in ls if l in sl or hs._line_hash(l)[1:] in sl or hs._line_hash(l) in sl) / len(ls) >= hl.COVER_MIN:
            out[u] = "dup_seen:sent"


# ------------------------------------------------------------------ show
def unit_fate(u, F, hub):
    """單位去留單一判定（scroll-query-invariants.md；i28 P1）：單位去留唯一判定 → (bool, why)。取代／過期／隱藏／重複全在這裡（R1 使用者動作 ＞ R2 來源事實了結
    〔含 CardSupersede〕＞ R6 保護 ＞ R3 噪音 ＞ R4 範圍 ＞ R5 重複）。u＝SCROLL.json 單位；F＝facts()；hub＝_hub_ctx()。"""
    import scroll_state as st
    uid = u["uid"]
    s = st.state_of(u)
    if s in USER_KEEP:                                                 # R1
        return False, "R1:%s" % s
    if st.hide_tag(u) == "等答中":                                     # AskHide（i17 A16）：等答中（答案未接上）不上卷軸
        return False, "R1:ask_wait"
    v = F["view"].get(F["src"].get(uid) or "") or {}
    if v.get("seen") and uid not in F["protect"] and uid not in F["asked"]:
        return False, "R1:seen:%s" % (v.get("seen_via") or "fact")
    if uid in F["hide_case"]:
        return False, "R1:hide_case"
    status = F["status"].get(uid)
    prio = st.restored_prio(u)   # RestoreUnseen（261122）：推導過期墓碑放回的 D／T——推導類 R2 不擋（事實類照擋），一般重排優先畫
    if status in EXIT and not (prio and derived("R2:%s" % status, u)):   # R2
        return False, "R2:%s" % status
    if prio:
        return True, "R6:restored"
    if uid in F["supersedes"] and uid not in F["protect"]:
        return False, "R2:supersedes"
    if uid in F.get("card_super", {}) and uid not in F["protect"] and uid not in F["asked"]:
        return False, "R2:card_super"
    if uid in F.get("interim", ()):                                    # InterimOut：過渡答覆已由開發端正式答覆取代
        return False, "R2:interim"
    if uid in F["protect"]:                                            # R6
        return True, "R6:edited"
    if status == "等答" or (uid in F["asked"] and status != "已答待閱"):   # 已答待閱：不是置頂常駐——同新回覆，前三分卡照常、其他卡第二套一小時
        return True, "R6:asked"
    if status == "新回覆":
        return True, "R6:own_reply"
    if status == "已答待閱":   # 你問過的塊有了答案：不受噪音／範圍規則擋，交 Budget（前三分卡第一套、其他卡第二套一小時）
        return True, "R6:answered"
    if uid in F["noise"]:                                              # R3
        return False, "R3:%s" % F["noise"][uid]
    card = F["card"].get(uid) or hub["center"]                         # R4
    if card != hub["center"]:
        if F["taken"] is not None and card not in F["taken"]:
            return False, "R4:not_taken"
        if hub.get("focus") and card not in hub["focus"]:
            return False, "R4:focus"
        if hub.get("topics") and F["topic"].get(card) not in hub["topics"] and status != "待裁":   # 未裁 D／待批不受主題範圍限制（548/D1：主題外卡的待裁一樣要你決定，v1 查詢同此）
            return False, "R4:topic:%s" % (F["topic"].get(card) or "其他")
    if uid in F["other_hub"]:
        return False, "R4:other_hub:%s" % F["other_hub"][uid]
    if uid in F["replaced"]:                                           # R5
        return False, "R5:center_rewrite"
    if uid in F["idgap"]:
        return False, "R5:id_mismatch"
    if uid in F["dup"]:
        return False, "R5:%s" % F["dup"][uid]   # 孤兒 → R5:src_gone
    if uid in F.get("once", ()):                                       # DecisionOnce：同一待裁已有較新／顯示中的完整說法
        return False, "R5:decision_once"
    if uid in F.get("ask_once", {}):                                   # AskOnce：同卡較新輪重列同一件要你做／待裁
        return False, ASK_ONCE_WHY + F["ask_once"][uid]
    return True, "R7"                                                  # R7


show = unit_fate   # 舊名（select／測試呼叫端）；判定只有 unit_fate 一份


def dup_why(why):
    """DupExpire：選取理由是重複（R5 三層重複、OneBlockLaw 同源併入／提醒已更新）→ 已重複細節字；否則 None。"""
    w = str(why or "").split("+", 1)[0]
    if w.startswith("R5:dup_"):
        return w.split(":", 1)[1]
    return w.rsplit(":", 1)[-1] if w in ONE_BLOCK_WHY else None


def user_pick(e):
    """ShowWins 判定結果（select 的 pin:top／pin:show）：你點名的單位 → True（LineCap 機械閘不從版尾省略它，i28 S8）。"""
    return any("+pin:%s" % p in str(e.get("vis_why") or "") for p in USER_PICK)


# UnseenStays（261121 個人中心急件 3206，515/Q4 被 NoticeSupersede 標已過期）。不變式：你還沒看過／回覆／刪／藏的單位，
# 只有兩種離開——你的動作（R1），或來源有確定性事實：D 的裁決行（已裁）、T 的完成標記（已完成）、提問已有答覆（已回答）、來源檔已不在。
# 從文字推導的「了結」（同卡有新輪＝已取代、只有進度字樣、發佈／建卡通知、TASKLIST 對號、取代／過渡／同件重列）只准排序與加註，
# 不准讓已畫的塊離開、不准標已過期（未畫的照規則藏、可復原）。
DERIVED_R2 = ("已取代", "進度", "supersedes", "card_super", "interim")


def derived(why, e=None):
    """選取理由是推導類（非確定性事實）→ True。R2:已完成 只有 T 的完成標記算事實；其他 item 的已完成來自 TASKLIST 文字對號＝推導。"""
    w = str(why or "").split("+", 1)[0]
    if w.startswith(ASK_ONCE_WHY):
        return True
    if not w.startswith("R2:"):
        return False
    k = w.split(":", 1)[1]
    if k == "已完成":
        return not str((e or {}).get("item") or "").upper().startswith("T")
    return k in DERIVED_R2


def fact_exit(why, e=None):
    """已畫塊可離開的理由（不變式）：R1／R2 事實，或同 key 新版本落地；推導類（derived）不算（UnseenStays）。"""
    if derived(why, e):
        return False
    return (why.split(":", 1)[0] in FACT_EXIT or why in FACT_WHY or why in ONE_BLOCK_WHY or why.startswith(SAME_SRC_WHY)
            or why.startswith((ASK_ONCE_WHY, PIN_TWIN_WHY)))


# ------------------------------------------------------------------ Order＋Budget
def _iso(ts):
    return dt.datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def _ts(s):
    try:
        return dt.datetime.fromisoformat(str(s)).timestamp()
    except (TypeError, ValueError):
        return 0.0


def _load_mem(center_dir):
    try:
        m = json.loads((Path(center_dir) / BUDGET_FILE).read_text(encoding="utf-8"))
        return m if isinstance(m, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_mem(center_dir, mem):
    try:   # 附屬檔原子寫一律經 scroll_store（I44 單一寫入口）
        __import__("scroll_store").write_sidecar(Path(center_dir) / BUDGET_FILE, json.dumps(mem, ensure_ascii=False, sort_keys=True))
    except OSError:
        pass


USER_PICK = ("top", "show")   # ShowWins：你親手 top／show／expand 點名＝壓過一切選取規則（只讓位給你自己的藏／送出／刪掉／稍後再看）


def _pins(data, center_dir, F):
    """置頂類（Order 第 0 層）：你點名 show／展開、want∧未看、最新直答、剛喚醒（woke_ts 一小時內）。你處理過的不算。"""
    import hub_collect as hc
    import scroll_state as st
    specs = (data.get("hub") or {}).get("manual") or []
    try:
        want = __import__("scroll_want").wanted(center_dir)
    except Exception:  # noqa: BLE001
        want = set()
    out = {}
    for e in data.get("entries") or []:
        u = e["uid"]
        if st.state_of(e) in USER_KEEP:
            continue
        if e.get("pin_top"):   # 置頂最前（i17 P6）
            out[u] = "top"
        elif e.get("fresh_pin"):
            out[u] = "fresh_pin"
        elif F["now"] - float(e.get("woke_ts") or 0) < GRACE_S:
            out[u] = "woke"
        elif u in want or (F["src"].get(u) or "") in want:
            out[u] = "want"
        else:
            hits = [x for x in specs if x.get("acs") and hc.uid_hit(x, u)]
            if hits and not (all(x.get("lo") is None for x in hits) and F["status"].get(u) in EXIT):
                out[u] = "show"   # C432：整卡展開（只點卡）不打撈已了結（EXIT）單位；點到 turn／item 照 ShowWins
    return out


def pin_twins(data, center_dir, center, pins, F):
    """PinTwinOne：子卡原塊被你 show／top 點名、
    且它本來就是 R5 中心改寫的來源（F["replaced"]）→ 同 key（scroll_select._key：中心版取來源指標 acs／輪／項）的中心轉寫塊讓位。
    → {中心轉寫 uid: 被點名子卡 uid}；中心版本身也被點名 → 兩份都留（你的動作優先）。"""
    picked = {u for u, p in pins.items() if p in USER_PICK and u in F.get("replaced", ())}
    if not picked:
        return {}
    # TwinCenterRep（i144 回放：整輪 show 523 同時點中子卡 Q 與中心轉寫 N → 雙份）：兩份都被點名時中心版代表、子卡原塊讓位；
    # 只有你單獨 top 子卡原塊（中心版不是 top）才反過來留子卡
    import scroll_query as sq
    import scroll_select as ss
    ents = [e for e in data.get("entries") or [] if e.get("group") == "plain" and e.get("item")]
    keys = {}
    for e in ents:
        if e["uid"] in picked:
            k = ss._key(sq, e, center_dir)
            if k:
                keys[k] = e["uid"]
    out = {}
    for e in ents:
        z = e["uid"]
        k = ss._key(sq, e, center_dir) if ss._qualified(e, center) else None
        if k not in keys:
            continue
        c = keys[k]
        if z not in pins or (pins[c] == "top" and pins[z] != "top"):
            out[z] = c   # 中心版讓位給你點名的子卡原塊
        elif c not in out:
            out[c] = z   # TwinCenterRep：兩份都點名 → 子卡原塊讓位給中心版
    return out


def _cards_rank(F, name, center, groups, record):
    import hub_ledgers as hlg
    import scroll_select as ss
    c = F["ctx"]
    try:
        cards = ss._cards(c, name, dt.datetime.fromtimestamp(F["now"]).astimezone(), record) if c is not None and groups else {}
    except Exception:  # noqa: BLE001
        cards = {}
    try:
        pinned = [a for a in (hlg.pins(c) if c is not None else []) if a in groups]
    except Exception:  # noqa: BLE001
        pinned = []
    head = [center] if center in groups and center not in pinned else []
    rest = sorted((a for a in groups if a not in pinned and a not in head), key=lambda a: (-int((cards.get(a) or {}).get("total") or 0), a))
    return pinned + head + rest


def _always(cands, pins, turn):
    """常駐置頂：R6（改過未送／等答／中心新回覆最新三輪，OwnTurnCap 補齊 v1）＋置頂類；已答提問交 Budget。"""
    own_t = set(sorted({turn[u] for u in cands if cands[u] == "R6:own_reply"})[-TURN_N:])
    return [u for u in cands if (cands[u].startswith("R6") and cands[u] != "R6:answered"
                                 and not (cands[u] == "R6:own_reply" and turn[u] not in own_t)) or u in pins]


def budget(cands, stays, pins, F, data, center_dir, name, mem, record=False):
    """TwoSet → (有序 uid, {uid: 原因}, 到期集合, 新記憶)。cands＝show 為真者；stays＝已畫但非事實理由不顯示者（留場候選）。"""
    import hub_kinds as hk
    now = F["now"]
    center = Path(center_dir).name
    in_top, out_ts, drawn_ts = dict(mem.get("in_top") or {}), dict(mem.get("out_ts") or {}), dict(mem.get("drawn_ts") or {})
    turn = {}
    for u in list(cands) + list(stays):
        s = F["src"].get(u) or u
        try:
            turn[u] = int(str(s).split("/")[1])
        except (IndexError, ValueError):
            turn[u] = 0
    always = _always(cands, pins, turn)
    rest = [u for u in cands if u not in set(always)]
    groups = {}
    for u in rest:
        groups.setdefault(F["card"].get(u) or center, []).append(u)
    chosen = _cards_rank(F, name, center, groups, record)[:ACS_N]
    top = set()
    for a in chosen:
        ts = set(sorted({turn[u] for u in groups[a]})[-TURN_N:])
        top |= {u for u in groups[a] if turn[u] in ts}
    why, held = {}, set()
    drawn = {e["uid"] for e in data.get("entries") or [] if e.get("rendered")}
    for u in rest:
        if u in top:
            in_top[u] = True
            out_ts.pop(u, None)
        elif in_top.pop(u, None) and u in drawn:   # 本輪剛被刷出第一套 → 一小時保留（只看 out_ts，T2）；沒真的畫過的不算刷出（20:41）
            out_ts[u] = _iso(now)
            held.add(u)
        elif u in out_ts and now - _ts(out_ts[u]) < GRACE_S:
            held.add(u)
    new = [u for u in rest if u not in top and u not in held and now - F["t"].get(u, 0) < GRACE_S]
    stay_keep = []
    for u in stays:
        drawn_ts.setdefault(u, _iso(now))
        anchor = max(_ts(drawn_ts[u]), _ts(out_ts.get(u)), F["t"].get(u, 0))
        if u in top or now - anchor < GRACE_S:
            stay_keep.append(u)
    for u in always:
        why[u] = "pin:%s" % pins[u] if u in pins else "always"
    for u in new:
        why[u] = "second_set"
    for u in top:
        why[u] = "first_set"
    for u in held:
        why[u] = "held"
    for u in stay_keep:
        why[u] = "stays"
    cidx = {a: i for i, a in enumerate(chosen)}

    def order_key(u):   # 單一排序鍵（Order）
        if u in always:
            return (0, 0 if pins.get(u) == "top" else 1, -F["t"].get(u, 0))
        if u in new:
            return (1, 0 if u in F["urgent"] else 1, -F["t"].get(u, 0))
        if u in top or u in held:
            return (2, cidx.get(F["card"].get(u) or center, len(cidx)), -turn[u], hk.ORDER.get(F["kind"].get(u), 9), u)   # ThreeTier：turn 新到舊（版面序仍以 scroll_rank 為準）
        return (3, -F["t"].get(u, 0))
    out = sorted(set(always) | set(new) | top | held | set(stay_keep), key=order_key)
    expired = (set(rest) | set(stays)) - set(out)
    live = set(cands) | set(stays)
    mem = {"in_top": {u: True for u in in_top if u in live}, "out_ts": {u: v for u, v in out_ts.items() if u in live},
           "drawn_ts": {u: v for u, v in drawn_ts.items() if u in set(stays)}}
    return out, why, expired, mem


def select(data, center_dir, name, now=None, record=False, save=True):
    """→ {visible: [uid 有序], why: {uid: 規則／預算原因}, expired, stats}。不改 data。"""
    import scroll_state as st
    hub = _hub_ctx(name, center_dir)
    F = facts(data, center_dir, name, now, hub)
    LAST_F[str(center_dir)] = F
    ents = data.get("entries") or []
    first = {e["uid"]: show(e, F, hub) for e in ents}
    pre = [u for u, (ok, w) in first.items() if ok and w == "R7"]
    _dups(F, pre, ents, center_dir, name)
    _once(F, ents, center_dir, hub["center"], pre)
    _ask_once(F, pre)
    res = {e["uid"]: show(e, F, hub) for e in ents}
    cands = {u: w for u, (ok, w) in res.items() if ok}
    for c, k in restored_twins(data, cands, F).items():   # RestoreUnseen：放回的 D／T 與同來源另一份只留一份
        cands.pop(c, None)
        res[c] = (False, RESTORED_TWIN_WHY + k)
    stays = [e["uid"] for e in ents if st.on_screen(e) and not res[e["uid"]][0] and not fact_exit(res[e["uid"]][1], e)]
    pins = {u: p for u, p in _pins(data, center_dir, F).items() if u in cands or u in stays or p in USER_PICK}   # ShowWins 含 top（261120 work 中心 L13）：你 top／show 點名的單位不受選取規則（焦點外／主題外／噪音／取代…）擋
    for u in pins:
        if u in stays:
            cands[u] = "stays"
        elif u not in cands:
            cands[u] = "pin:%s" % pins[u]
    stays = [u for u in stays if u not in pins]
    for c, k in pin_twins(data, center_dir, hub["center"], pins, F).items():   # PinTwinOne：同一則只留你點名的那份
        cands.pop(c, None)
        res[c] = (False, PIN_TWIN_WHY + k)
        stays = [u for u in stays if u != c]
    mem = _load_mem(center_dir)
    out, bwhy, expired, mem2 = budget(cands, stays, pins, F, data, center_dir, name, mem, record)
    out, expired = __import__("scroll_formgate").gate(F, ents, center_dir, res, out, expired)   # FormGate（261123）：會畫的塊（含點名、已畫留場）總結／無結果／不合七類 → 不畫（唯一例外：你改過未送、等答）
    if save:
        _save_mem(center_dir, mem2)
    why = {u: w for u, (ok, w) in res.items()}
    for u, b in bwhy.items():
        why[u] = "%s+%s" % (why[u], b)
    for u in expired:
        why[u] = "%s+expired" % why[u]
    from collections import Counter
    stats = {"units": len(ents), "show": len(cands), "visible": len(out), "expired": len(expired), "stays": len(stays),
             "rules": dict(Counter(w.split(":", 1)[0] for _ok, w in res.values()))}
    return {"visible": out, "why": why, "expired": sorted(expired), "stats": stats}


RESTORED_TWIN_WHY = "R5:restored_twin:"


def restored_twins(data, cands, F):
    """RestoreUnseen（261122）：推導過期還原的 D／T（R6:restored）與同來源（F["src"]）另一份候選——中心轉寫與子卡原塊——只留一份：
    已有非還原的同源候選 → 還原那份讓位；都是還原的 → 中心自己的單位（轉寫版）優先，同 R5 center_rewrite。→ {讓位 uid: 留下 uid}。"""
    by = {e["uid"]: e for e in data.get("entries") or []}
    rest = [u for u, w in cands.items() if w == "R6:restored"]
    keep = {F["src"].get(u) or u: u for u, w in cands.items() if w != "R6:restored"}
    out = {}
    for u in sorted(rest, key=lambda x: (bool((by.get(x) or {}).get("hub")), x)):
        k = F["src"].get(u) or u
        if k in keep:
            out[u] = keep[k]
        else:
            keep[k] = u
    return out


def _no_expire(e, why):
    """UnrepliedStays（i28 P4；個人中心 L9「沒回覆的塊不得被重排／apply／show 弄消失」；229 Q4 切 v2 回讀：未裁 037/D1、未回覆 2823/T1、
    073/Q1／Q2 被一小時到期拿下）：已畫上卷軸、非 R1（你處理過）／R2（來源了結）事實的單位 → True＝不受 Budget 寬限到期拿下，
    只因你的動作（送出／刪塊／隱藏／稍後再看）或來源事實了結離開。舊版只保 D（待裁）／待批。"""
    import scroll_state as st
    w0 = str(why or "").split("+", 1)[0]
    if e is None or not st.on_screen(e) or w0.startswith("R1") or (w0.startswith("R2") and not derived(w0, e)) or fact_exit(w0, e):
        return False
    return True


def _para(data, center_dir, name, visible):
    """ParaHintOnly（I50 #10；i28 S8 自 once_plan 接進 v2）：要畫的單位換句話重講你看過的事 → 只標「相似 N%」提示行，不藏、不改去留。"""
    try:
        import hub_seen as hs
        sg = hs.sent_grams(center_dir, name)
        by = {e["uid"]: e for e in data.get("entries") or []}
        for u in visible:
            if u in by:
                hs.para_seen(by[u], hs.unit_lines(by[u], center_dir), sg, center_dir)
    except Exception:  # noqa: BLE001 — 提示層失敗不影響去留
        pass


# ------------------------------------------------------------------ v2 套用（出畫面）
def _derived_sup(e, why, center_dir):
    """SupersedeMark：推導類取代（NoticeSupersede R2:已取代、AskOnce）
    依 UnseenStays 不准讓已畫塊離開 → 改在塊首標「已被 {承接} 取代」（承接須真的帶到該塊，否則不標）。→ 承接指標（uid 或 `卡/輪`）｜None。"""
    w = str(why or "").split("+", 1)[0]
    if w.startswith(ASK_ONCE_WHY):
        return w[len(ASK_ONCE_WHY):] or None
    if w == "R2:已取代" and center_dir is not None:
        try:
            import scroll_query as sq
            src = sq._src(e, center_dir)
            k = src and sq.superseded_by(e, center_dir) and sq.carried(sq._dir_of(src[0], center_dir), src[1], src[2], sq._body(e, center_dir))   # 名實相符（261123）：較新輪須真的帶到這一塊才標，標帶到它的那輪
        except Exception:  # noqa: BLE001 — 判不出不加註
            return None
        return "%s/%03d" % (src[0], k) if k and src else None
    return None


def _annotate(e, u, F, st, why=None, center_dir=None):
    """加註層（不改去留）：CardSupersede／推導類取代（SupersedeMark）塊首「已被 {新輪} 取代」；DecisionOnce 摺列只寫未畫單位。"""
    sup = F.get("card_super", {}).get(u) or ((st.state_of(e) == "edited" or st.on_screen(e)) and _derived_sup(e, why, center_dir)) or None
    if sup and (st.state_of(e) == "edited" or st.on_screen(e)):   # CardSupersede：你改過的塊不收，塊首加一行「已被 {新輪} 取代」；UnseenStays：沒看過的已畫塊同樣只加註不拿下
        e["superseded_by"] = sup
    else:
        e.pop("superseded_by", None)
    if not e.get("rendered"):   # DecisionOnce 摺列：未畫的單位帶本次結果；已畫的不動字（免被當成你改過）
        if F.get("once_fold", {}).get(u):
            e["once_rows"] = F["once_fold"][u]
        else:
            e.pop("once_rows", None)


def apply(data, center_dir, name, edited=()):
    """engine=v2 重排 pass：選上＝解除規則隱藏；未選上＝規則隱藏（來源事實了結標已過期 expired、寬限到期標 HOLD_TAG、其餘標 TAG）；
    你的動作（USER_KEEP）不動；已畫塊的非事實理由由轉移表（RELATIONAL）再擋一次。→ (有序 uid, 藏的 uid set)。"""
    import scroll_query as sq
    import scroll_state as st
    r = select(data, center_dir, name, record=True)
    LAST[str(center_dir)] = r
    got, hid = set(r["visible"]), set()
    by_e = {x["uid"]: x for x in data.get("entries") or []}
    expired = {u for u in r["expired"] if not _no_expire(by_e.get(u), r["why"].get(u))}
    F = LAST_F.get(str(center_dir)) or {}
    _para(data, center_dir, name, r["visible"])
    hid |= st.expire_free_chats(data, r["why"])   # 對話直出（261123）：不進卷軸、記已過期「自由格式」，保留期滿移出帳本
    for e in data.get("entries") or []:
        u = e["uid"]
        e["vis_why"] = r["why"].get(u)
        _annotate(e, u, F, st, r["why"].get(u), center_dir)
        if u in set(r["expired"]) - expired:   # UnrepliedStays：已在卷軸上、無 R1／R2 事實 → 不因一小時到期拿下
            got.add(u)
        s = st.state_of(e)
        if s in USER_KEEP or u in edited:   # EditedStays：卷軸現檔比出你改過未送的字，狀態未記 edited 也不藏
            continue
        if u in got:
            if s == "hidden_rule" or not st.visible(e):
                e["rendered"] = False
                st.unhide(e)
            continue
        w = r["why"].get(u) or ""
        drv = derived(w, e)   # UnseenStays：推導類理由 → 已畫的照留；未畫的走下方規則藏（可復原），一律不標已過期
        if drv and st.on_screen(e) and u not in expired:
            got.add(u)
            continue
        if st.hide_tag(e) in sq.OWNED_TAGS:   # 自管標籤（等答中／結構補件／中心版代表）不被選取層改標
            e["rendered"] = False if e.get("rendered") and s != "edited" else e.get("rendered")
            hid.add(u)
            continue
        if not drv and (w.startswith(("R2:card_super", ASK_ONCE_WHY)) or (w in REPLACE_WHY and st.on_screen(e)) or w == "R5:" + SRC_GONE):   # AskOnce 同 CardSupersede：舊塊標已取代   # CardSupersede：同卡新輪已畫上 → 舊輪標已取代（已過期同層）；取代類（RepeatGate／InterimOut／DecisionOnce）已畫塊同此；孤兒（來源 item 已不在）標來源已不在，不標已重複
            if st.expire(e, "closed:來源已不在" if w == "R5:" + SRC_GONE else "closed:已取代") or not st.visible(e):
                hid.add(u)
            continue
        if dup_why(w) and st.mark_dup(e, dup_why(w)):   # DupExpire（261120）：重複只留一塊，其餘標「已重複」（已過期同層，保留期滿移出帳本）
            hid.add(u)
            continue
        if u not in expired and fact_exit(w, e) and w.split(":", 1)[0] == "R2" and sq.closed_for_expiry(data, e, w.split(":", 1)[-1], got | set(r["visible"]), center_dir):   # 185：來源事實了結 → 已過期
            if st.expire(e, "closed:%s" % w.split(":", 1)[-1]) or not st.visible(e):
                hid.add(u)
            continue
        if w == "R2:已取代" and st.on_screen(e) and u not in expired:   # CarryOrStay（中心急件 201）：取代還沒成立（帶到的新塊沒畫上）→ 已畫的照留
            got.add(u)
            continue
        tag = PIN_TWIN_TAG if w.startswith(PIN_TWIN_WHY) else sq.HOLD_TAG if u in expired else F.get("form", {}).get(u, sq.TAG)   # PinTwinOne：可復原拿下（不標已過期、不在 RELATIONAL）；FormGate：標總結／無結果／結構補件
        if st.hide_tag(e) != tag and not st.hide(e, tag) and st.visible(e):
            continue
        e["rendered"] = False if e.get("rendered") and s != "edited" else e.get("rendered")
        hid.add(u)
    r["visible"] = list(r["visible"]) + [u for u in got if u not in set(r["visible"])]
    data["query_order"] = r["visible"]
    __import__("scroll_carrier_mark").drop_unseen(data, got, st)
    return r["visible"], hid
