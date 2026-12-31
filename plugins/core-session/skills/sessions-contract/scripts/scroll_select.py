#!/usr/bin/env python3
"""scroll_select.py — 中心卷軸收錄（ScrollQuery 的 LIMIT 子句，不加不變式、不加開關）。

本模組提供查詢報表與選取輔助函式。所有中心的卷軸由 scroll_visible 判定，下列為報表選取條件。
  Always   報表列入改過未送／新回覆／等答；卷軸上提問已送出且等答中由 R1:ask_wait 隱藏。
  Qualified 單位出自中心 hub plain（中心 ACS 自己的 plain 檔）
  類型     RawTypeLaw（I49 S3／I50 §4.4，261114；收斂舊 Qualified／needs_hub_plain＋OpenAskLaw 例外）：子卡 raw plain 依類型決定，
           待裁 D／待你做 T → 免等中心改寫、直接上卷軸（照套已看／不顯示案例／重複／TwoSetLaw）；
           通知／提醒／優化／觀察（261115 擴充）→ 一小時內、狀態為資訊且非噪音者可直接收錄，中心改寫落地後同 key 取代；
           噪音（總結、對話直出、交棒、驗證流水帳、機械雜事）與判不出類別 → 照 261112 DivisionLaw 等中心改寫（列 needs_hub_plain）
  同 key   中心改寫＝同來源 key（acs, turn, item）的新版本：中心 hub plain 落地後，子卡原文那塊不再候選；已畫上的以「已取代」事實退場（R5）
  入帳     每個合格 item 記進卷軸總帳 hub-scroll（scope=item：六類＋已看事實）
  未看     ¬(總帳已看（事實族，hub_ledgers.items_view）∨ 狀態∈SEEN_STATUS（裁決／完成／取代／答覆）∨ 你已送出／刪掉／藏起) ∧ ¬稍後再看
           已看只認記錄事實：writer 檔、「你之後說過話」一律不算看過
  例外     你置頂的卡 ≻ 中心自己 ≻ 其餘總分
  急件     UrgentDoneLaw：子卡回應你標「急件」交辦的那一輪（develop turn 檔頭 ← … 含「急件」），
           中心還沒做成 hub plain 時直接用子卡 plain 頂上（待 S6 併入排序鍵）
  不顯示   你的不顯示案例（總帳 hide=true）：同 uid，或同類且標題相似 → 不上（案例比對，不寫規則）
  重複     三層（hub_score.repeat）：重複已看 → 不上；重複未看 → 只留最新
  選 ACS   置頂（≤ 3，先置頂先排）≻ 總分（hub_score card，寫總帳 scope=card；舊於 CARD_TTL 才重算）；取前 ACS_N
  選 turn  每 ACS 最新 TURN_N 個 turn（該 turn 的 item 全列），turn 由舊到新（前因後果）
  一小時   TwoSetLaw：第一套＝上面的前三 ACS × 最新三 turn；
           第二套＝第一套以外的新單位（新回報、待裁、待辦，含急件與子卡 raw 待裁待辦）寫入一小時內 → 置頂顯示，超過收回總帳（仍未看）；
           第一套裡的單位被新 turn 往前刷出 → 再留一小時（總帳 in_top／out_ts 記刷出時間），超過收回總帳（仍未看）。
           取代舊的「未看待裁待辦不受截斷」「急件／OpenAsk 不受截斷」常駐例外。
  結構     ShapeGate 已移到 plain-write 寫入閘（hub_plain_gate.problems，I49 S3）：不合六類結構的 hub plain 寫不進來，可見性不再判結構
  排 item  turn → 六類序（提醒→通知→待辦→待裁→優化→觀察）→ 原序
"""
import re
import datetime as dt
from pathlib import Path

ACS_N, TURN_N = 3, 3
CARD_TTL_MIN = 60
REPEAT_HIDE = 60       # 重複分數門檻（item_dup 判準換算：標題同＝100、行覆蓋＝95、3-gram ≥ .45 → ≥ 45）
HIDE_SIM = 45
SEEN_STATUS = {"已裁", "已完成", "已取代", "已回答", "進度"}   # 來源事實（scroll_query._status）；不再有推導的「靜默同意」「已回應」
ALWAYS = ("改過未送", "新回覆", "等答")
USER_SEEN = ("sent", "deleted", "hidden_user")
EXPIRED_STATUS = ("已取代", "已完成", "進度")   # 總帳另記 expired：你沒處理過、是來源事實讓它過期（不是你看過）
# RawTypeLaw（I49 S3，含 261115 通知族擴充）
# 待裁／待你做由 RAW_TYPES 放行，資訊類另依下方 raw_info 判定。
# 其餘子卡 raw plain 依 DivisionLaw 等中心改寫。
RAW_TYPES = ("待裁", "待你做")
# RawTypeLaw 擴充（261115 dual-hub 急件）：通知類（通知／提醒／優化／觀察，
# 來源狀態＝資訊）也免等中心改寫、先以原樣上卷軸；中心改寫落地後同 key 取代（R5）。噪音類型（hub_seen.out_tag：對話直出、交棒、
# 驗證流水帳、總結、機械雜事…）與標題判不出類別的塊照舊不上（R3）。
# 只放剛到的（一小時內，同 TwoSetLaw 第二套）：舊的子卡原樣通知不因規則放寬而冒回（發布前乾跑閘：過時新冒出＝0）。
RAW_INFO_KINDS = ("notice", "remind", "iterate", "observe")
RAW_INFO_FRESH_S = 3600


def raw_info(e, body, center_dir, t=None):
    """RawTypeLaw：子卡 raw「資訊」單位可直接上卷軸 → True（剛到、六類通知族且非噪音）。"""
    import hub_kinds as hk
    import time
    if not t or time.time() - float(t) > RAW_INFO_FRESH_S or hk.kind_of_block(body) not in RAW_INFO_KINDS:
        return False
    try:
        return not __import__("hub_seen").out_tag(e, center_dir, blank=False)
    except Exception:  # noqa: BLE001 — 判不出照舊等中心改寫
        return False
LAST = {}


def _qualified(e, center):
    p = "/" + str(e.get("path") or "")
    return e.get("group") == "plain" and bool(e.get("item")) and ("/sessions/%s/" % center) in p


def _cards(c, hub, now, record=True):
    import hub_ledgers as hl
    v = hl.cards_view(c)
    newest = max((x.get("last_ts") or "" for x in v.values()), default="")
    try:
        stale = not v or (now - dt.datetime.fromisoformat(newest)).total_seconds() > CARD_TTL_MIN * 60
    except ValueError:
        stale = True
    if stale:
        try:
            import hub_score as hs
            rows = hs.card_rows(hub)
            if record:
                try:
                    hl.cards_write(c, rows, hs.FORMULA)
                    v = hl.cards_view(c)
                except Exception:  # noqa: BLE001 — 寫不進：用剛算的分數
                    v = dict(v, **{r["acs"]: dict(v.get(r["acs"]) or {}, total=r["total"]) for r in rows})
            else:   # 唯讀（report）：只試算不落帳
                v = dict(v, **{r["acs"]: dict(v.get(r["acs"]) or {}, total=r["total"]) for r in rows})
        except Exception:  # noqa: BLE001 — 卡檔讀不到：沿用舊分數
            pass
    return v


def _needs(e, r):
    """子卡 raw plain 單位：來源未了結、你沒處理過才列 needs_hub_plain（只看事實，I49 S1）。"""
    return not (e.get("group") != "plain" or r["status"] in SEEN_STATUS or r["user"] or r["status"] == "判不出"
                or __import__("hub_need_plain").is_need(e))   # NeedPlainLaw：子卡還沒有 plain 的輪由子卡討論端補，不交中心 intake


def _candidate(sq, st, hk, e, r, i, center_dir):
    """節點 select.seen：合格單位 → (帳列, 候選)｜None。"""
    src = sq._src(e, center_dir)
    if not src or not src[2]:
        return None
    acs, n, item = src
    body = sq._body(e, center_dir)
    kind = hk.kind_of_block(body)
    if kind == "hidden":
        return None
    uid, state = "%s/%d/%s" % (acs, n, item), st.state_of(e)
    # 已看只認事實（I49 S1）：來源了結（裁決／完成／取代／答覆）或你的動作（送出／刪塊／隱藏）；
    # 舊 I3「你之後說過話＝前面都看過」與其補丁 NeverShownUnseen／中心 24 小時豁免／兩個撤回一併刪除
    seen = r["status"] in SEEN_STATUS or state in USER_SEEN
    title = hk.title_of_block(body)[:120]
    via = (r["status"] if r["status"] in SEEN_STATUS else state) if seen else None
    rec = {"uid": uid, "acs": acs, "turn": n, "item": item, "kind": kind, "title": title, "seen": True if seen else None, "seen_via": via}
    if r["status"] in EXPIRED_STATUS and state not in USER_SEEN and __import__("hub_ledgers").field_ok(center_dir, "expired"):   # ExpiredState
        rec["expired"] = r["status"]
    return rec, {"uid": r["uid"], "src": uid, "acs": acs, "turn": n, "kind": kind, "body": body, "title": title,
                 "seen_fact": seen, "snoozed": state == "snoozed", "i": i, "t": float(r.get("t") or 0), "tc": _created(e, center_dir)}


def _created(e, center_dir):
    """來源檔 frontmatter created（epoch 秒）；沒有 → None（舊格式白話檔，時間只剩 mtime，不可當「剛寫好」的證據）。"""
    import re
    try:
        p = __import__("hub_layout")._src_path(e, center_dir)
        m = re.search(r'^created:\s*["\']?(\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?(?:[+-]\d\d:?\d\d)?)', p.read_text(encoding="utf-8")[:2000], re.M) if p else None
        if not m:
            return None
        d = dt.datetime.fromisoformat(m.group(1))
        return (d if d.tzinfo else d.astimezone()).timestamp()
    except (OSError, ValueError, AttributeError):
        return None


URGENT_HEAD = "急件"
URGENT_HEADS = (URGENT_HEAD, "移交")   # HandoverDoneLaw（261113 work 中心急件）：回應他中心移交件的那一輪也必浮現，免得兩邊卷軸都看不到
_URGENT = {}


def _urgent(sq, e, center_dir):
    """UrgentDoneLaw：單位來源卡那一輪 develop ai turn 的檔頭（首行 ← 之後）含「急件」＝回應你標急件的交辦。"""
    src = sq._src(e, center_dir)
    if not src or src[0] == Path(center_dir).name:
        return False
    key = src[:2]
    if key not in _URGENT:
        try:
            import session_views as sv
            d = Path(sv.acs_dir_of(src[0])[0])
            f = next(iter(sorted(d.glob("turns/**/%03d-ai.md" % int(src[1])))), None)
            head = f.read_text(encoding="utf-8").split("\n", 1)[0] if f else ""
        except Exception:  # noqa: BLE001
            head = ""
        _URGENT[key] = any(k in head.partition("←")[2] for k in URGENT_HEADS)
    return _URGENT[key]


_HEAD_ITEM_RE = re.compile(r"([A-Z])\d+\.(\d+)$")


def _item_norm(item):
    """HeadItemNorm（261123 D041.1 重複兩塊）：中心轉寫的來源指標有時寫畫面標頭編號（D041.1＝turn 041 第 1 個 D），子卡原文單位 item 是 D1 → 正規成 D1 才比得上。"""
    m = _HEAD_ITEM_RE.match(str(item or ""))
    return "%s%s" % (m.group(1), m.group(2)) if m else item


def _key(sq, e, center_dir):
    """單位的來源 key（acs, turn, item）：中心改寫取 item 級來源標記（alias，SrcPointerLaw）的 item，子卡原文取自己的；判不出 → None。"""
    try:
        import hub_autohide as ah
        m = sq._UID.match(str(ah.src_uid(e, center_dir) or ""))
        if m and m.group("item"):
            return m.group("acs"), int(m.group("n")), _item_norm(m.group("item"))
    except Exception:  # noqa: BLE001 — 讀不到來源標記：退回 _src
        pass
    src = sq._src(e, center_dir)
    return tuple(src) if src and src[2] else None


def _replaced(data, center_dir, center):
    """R5 同 key 只畫最新（I49 S3）：中心 hub plain 已改寫的來源 key → 子卡原文單位 uid 集合（事實：已被中心版取代）。"""
    import scroll_query as sq
    ents = [e for e in data.get("entries") or [] if e.get("group") == "plain" and e.get("item")]
    hub = {k for k in (_key(sq, e, center_dir) for e in ents if _qualified(e, center)) if k}
    return {e["uid"] for e in ents if not _qualified(e, center) and _key(sq, e, center_dir) in hub} if hub else set()


def _collect(data, center_dir, rows, protect):
    import hub_kinds as hk
    import scroll_query as sq
    import scroll_state as st
    center = Path(center_dir).name
    ents = {e["uid"]: e for e in data.get("entries") or []}
    always = sorted((r for r in rows if r["uid"] in protect or r["status"] in ALWAYS),
                    key=lambda r: (0 if r["uid"] in protect else 1 + ALWAYS.index(r["status"]), -r["t"]))
    akeep = {r["uid"] for r in always}
    replaced = _replaced(data, center_dir, center)
    cands, needs, recs = [], [], []
    for i, r in enumerate(rows):
        if r["uid"] in akeep or r["uid"] in replaced:   # R5：中心改寫後子卡原文退場
            continue
        e = ents.get(r["uid"]) or {}
        if not _qualified(e, center) and r["status"] != "已答待閱":   # 已答提問：你問過的塊，不等中心改寫
            if not _needs(e, r):
                continue
            if r["status"] not in RAW_TYPES and not _urgent(sq, e, center_dir) and not (
                    r["status"] == "資訊" and raw_info(e, sq._body(e, center_dir), center_dir, r.get("t"))):   # RawTypeLaw：D／T／通知族以外（噪音、判不出）等中心改寫
                needs.append(r["uid"])
                continue
        got = _candidate(sq, st, hk, e, r, i, center_dir)
        if got:
            recs.append(got[0])
            cands.append(got[1])
    return always, cands, needs, recs, replaced


def _unseen(cands, view, stat):
    out = []
    for x in cands:
        if x["seen_fact"] or (view.get(x["src"]) or {}).get("seen"):
            stat["seen"] += 1
        elif x["snoozed"]:
            stat["snoozed"] += 1
        else:
            out.append(x)
    return out


def _hide(unseen, view, stat):
    """節點 select.hide：你的不顯示案例（同 uid，或同類且標題相似）。"""
    import hub_score as hs
    cases = [(u, v) for u, v in view.items() if v.get("hide")]
    keep = []
    for x in unseen:
        if any(u == x["src"] or (v.get("kind") == x["kind"] and hs._item_sim("## " + x["title"], "## " + (v.get("title") or "")) >= HIDE_SIM)
               for u, v in cases):
            stat["hide_case"] += 1
        else:
            keep.append(x)
    return keep


def _repeat(keep, cands, view, stat):
    """節點 select.repeat：三層重複＋難度；重複已看不上，重複未看只留最新。→ (留下, 帳列)。"""
    import hub_score as hs
    texts = {x["src"]: x["body"] for x in cands}
    by_src, drop, upd = {x["src"] for x in keep}, set(), []
    for x in keep:
        s, of = hs.repeat(x["src"], x["body"], view, texts)
        eff = hs.effort(x["kind"], x["body"])
        upd.append({"uid": x["src"], "repeat": s, "repeat_of": of if s >= REPEAT_HIDE else None, "effort": eff["score"],
                    "effort_parts": {k: eff[k] for k in ("people", "time", "mind", "energy")}})
        if s >= REPEAT_HIDE and of:
            if (view.get(of) or {}).get("seen"):
                drop.add(x["src"])
            elif of in by_src:
                drop.add(of)
    stat["repeat"] = len(drop)
    stat["dup"] = sorted(x["uid"] for x in keep if x["src"] in drop)   # DupExpire（261120）：查詢層重複 → scroll_query.apply 標「已重複」
    return [x for x in keep if x["src"] not in drop], upd


GRACE_S = 3600   # TwoSetLaw：第二套新單位、第一套刷出單位各留一小時


NEW_SPAN = 10    # FreshTruth：來源檔沒有 created 時，只有該 ACS 最新 NEW_SPAN 輪內的單位能憑 mtime 算「剛到」


def _fresh(x, ts, maxt=None):
    """FreshTruth：
    第二套「一小時內新單位」的時間證據以來源檔 frontmatter created（plain-write 寫入時注入）為準。id 回溯改名回滾把中心 1196 個舊 turn 檔
    mtime 刷成 14:13:23，舊格式白話檔（無 created）的 t＝mtime → 舊輪被當「剛到」。無 created → mtime 一小時內且輪號在該 ACS
    最新 NEW_SPAN 輪內才算（舊輪不可能剛到）。"""
    if "tc" not in x:   # 舊呼叫端（無 created 欄）照舊
        return ts - x.get("t", 0) < GRACE_S
    if x["tc"] is not None:
        return ts - x["tc"] < GRACE_S
    return ts - x.get("t", 0) < GRACE_S and x.get("turn", 0) > (maxt or {}).get(x.get("acs"), 0) - NEW_SPAN


def _limit(c, name, keep, now, record, name_dir=None, view=None):
    """節點 select.limit：第一套（置頂 ≻ 中心 ≻ 總分取 ACS_N 個 ACS；各最新 TURN_N 個 turn 全部 item）
    ＋第二套（第一套外、一小時內的新單位置頂）＋刷出保留（第一套刷出的單位留一小時）。
    → (out, picked, n_acs, top_recs)；top_recs＝第一套進出轉換的帳列（in_top／out_ts，只在轉換時寫）。"""
    import hub_kinds as hk
    import hub_ledgers as hl
    view = view or {}
    now = now or dt.datetime.now().astimezone()
    ts = now.timestamp()
    groups = {}
    for x in keep:
        groups.setdefault(x["acs"], []).append(x)
    cards = _cards(c, name, now, record) if c is not None and groups else {}
    pinned = [a for a in (hl.pins(c) if c is not None else []) if a in groups]
    head = [name_dir] if name_dir in groups and name_dir not in pinned else []   # 中心自己恆在前（卡片表無中心列，總分恆 0 會被擠掉）
    rest = sorted((a for a in groups if a not in pinned and a not in head), key=lambda a: (-int((cards.get(a) or {}).get("total") or 0), a))
    chosen = (pinned + head + rest)[:ACS_N]   # PinFirst：你置頂的卡排在中心自己之前
    top, recs, held = set(), [], set()
    for a in chosen:
        turns = set(sorted({x["turn"] for x in groups[a]})[-TURN_N:])
        top |= {x["uid"] for x in groups[a] if x["turn"] in turns}
    for x in keep:
        src = x.get("src") or x["uid"]
        v = view.get(src) or {}
        if x["uid"] in top:
            if not v.get("in_top"):
                recs.append({"uid": src, "in_top": True})
        elif v.get("in_top"):   # 本輪剛被刷出第一套 → 記刷出時間，開始一小時保留
            recs.append({"uid": src, "in_top": False, "out_ts": now.isoformat(timespec="seconds")})
            held.add(x["uid"])
        elif v.get("out_ts") and ts - _iso_ts(v["out_ts"]) < GRACE_S:   # i18 F6：刷出保留只看刷出時間，不要求卡仍在前三（整卡掉出前三也留滿一小時）
            held.add(x["uid"])
    maxt = {a: max(x["turn"] for x in g) for a, g in groups.items()}
    new = sorted((x for x in keep if x["uid"] not in top and x["uid"] not in held and _fresh(x, ts, maxt)),
                 key=lambda x: -x.get("t", 0))   # 第二套：最新在最前
    out = [x["uid"] for x in new]
    for a in chosen:
        out += [x["uid"] for x in sorted((x for x in groups[a] if x["uid"] in top or x["uid"] in held),
                                          key=lambda x: (x["turn"], hk.ORDER[x["kind"]], x["i"]))]
    picked = [{"acs": a, "pinned": a in pinned, "total": (cards.get(a) or {}).get("total")} for a in chosen]
    return out, picked, len(groups), recs


def _own_reply_cap(always, protect, now, center):
    """OwnTurnCap：
    中心自己的「新回覆」（Always 族，原本 24 小時內全上、不受最新三 turn 截斷）也只留最新 TURN_N 個 turn；被擠出的舊 turn 自「擠出它的那一輪」
    寫成起留 GRACE_S（一小時）才退（退＝回 expired，scroll_query.apply 只藏不刪）。你改過未送（protect）照留。
    事故：id 回溯改名回滾刷新中心舊 turn 檔 mtime → 24 小時「新回覆」窗把 79 輪 242 塊（4441 行）一次灌上卷軸。→ (留下的 always, 退場 uid set)"""
    import re
    own = [r for r in always if r["status"] == "新回覆" and r["uid"] not in protect and r["uid"].startswith(center + "/")]
    if not own:
        return always, set()
    def tn(r):
        m = re.match(r"\d+", r["uid"].split("/")[1] if "/" in r["uid"] else "")
        return int(m.group()) if m else -1
    born = {}
    for r in own:
        born[tn(r)] = max(born.get(tn(r), 0.0), float(r.get("t") or 0))
    turns = sorted(born, reverse=True)
    ts = (now or dt.datetime.now().astimezone()).timestamp()
    ok = set(turns[:TURN_N]) | {t for k, t in enumerate(turns) if k >= TURN_N and ts - born[turns[k - TURN_N]] < GRACE_S}
    retired = {r["uid"] for r in own if tn(r) not in ok}
    return [r for r in always if r["uid"] not in retired], retired


def _iso_ts(s):
    try:
        return dt.datetime.fromisoformat(str(s)).timestamp()
    except ValueError:
        return 0.0


def _safe_record(c, recs, view, node, record):
    """帳寫不進（沙盒乾跑、鎖不到）→ 選取照跑、回錯誤字串（node 記在 LAST，定位用），不擋卷軸。"""
    if c is None or not record:
        return None
    import hub_ledgers as hl
    try:
        hl.record(c, recs, view=view, node=node)
    except Exception as err:  # noqa: BLE001
        return "%s：%s" % (node, repr(err)[:120])
    return None


def pick(data, center_dir, name, rows, protect=(), record=True, now=None):
    """→ 有序 uid 清單（中心卷軸單位 uid）。rows＝scroll_query.table。各段＝一個流程節點（帳列 node 同名，定位問題用）。"""
    import hub_ledgers as hl
    now = now or dt.datetime.now().astimezone()
    c = hl.ctx_center(center_dir)
    always, cands, needs, recs, replaced = _collect(data, center_dir, rows, protect)
    always, retired = _own_reply_cap(always, protect, now, Path(center_dir).name)
    view = hl.items_view(c) if c is not None else {}   # 推導族 seen 已在 items_view 視為未看（hub_ledgers.DERIVED_SEEN）
    stat_err = _safe_record(c, recs, view, "select.seen", record)
    stat = {"needs_hub_plain": len(needs), "seen": 0, "hide_case": 0, "repeat": 0, "snoozed": 0}
    keep, upd = _repeat(_hide(_unseen(cands, view, stat), view, stat), cands, view, stat)
    stat_err = _safe_record(c, upd, view, "select.repeat", record) or stat_err
    out, picked, n_acs, trecs = _limit(c, name, keep, now, record, Path(center_dir).name, view)
    stat_err = _safe_record(c, trecs, view, "select.limit", record) or stat_err
    expired = sorted(({x["uid"] for x in keep} - set(out)) | retired)   # TwoSetLaw 到期：兩套都沒選上（含一小時保留已過）→ 卷軸可拿下（scroll_query.apply HOLD_TAG）
    LAST[str(center_dir)] = dict(stat, acs=picked, candidates_acs=n_acs, needs_hub_plain_ids=needs[:50], ledger_error=stat_err, expired=expired,
                                 replaced=sorted(replaced))
    return [r["uid"] for r in always] + out
