#!/usr/bin/env python3
"""scroll_state.py — 卷軸單位狀態帳（UnitStateLedger，261111 個人中心，
指標定案後不再變動，單位狀態只用列舉值）。擁有者：卡 260101-demo-0e386e。

SCROLL.json 每個單位一個 `state` 欄（STATES 列舉）＋`state_why`（規則 id／標籤）＋`state_ts`＋`rank`（版面排序值），
送出清掉的單位留在 `data["sent_book"]`（uid → 輕量墓碑 {state, sent_at, h}；保留期見 scroll_tomb，寫盤時機順手清）。
I45 收斂（261111 dual-hub）——state 是唯一真相：
- 寫：規則只呼叫 set_state／hide／unhide／dismiss（內部經 transition() 轉移表）；被擋的轉移什麼都不改（state 與投影欄位都不動）；
- 投影：`omit`／`hub_dup`／`dismissed` 只由 _project() 依 state 寫出（相容舊讀者與磁碟格式），其他模組禁止直接寫（tests/test_scroll_state_only.py 守門）；
  `rendered`＝單位此刻真的在 SCROLL.md 上（物理事實，C2 承載欄，排版寫入）；shown／pending／edited／asked 由 settle 依 rendered 與等答／改動帳同步；
- 讀：visible／to_draw／hide_tag／omit_kind／is_deleted／sort_key，其他模組不得讀舊欄位做判斷；
- 守門：load_guard() 在唯一讀入口 scroll_store.load 執行（背景同步、接尾、FastClear、重排全經過）：送出帳有的單位一律 sent 不還原、
  稍後再看到期（中心卷軸限寫盤時機內）回 pending；guard() 另在中心重排時補送 WAL 殘檔、清過期墓碑；
- 舊帳遷移：第一次載入（state_version<2）依舊欄位重算 state 一次（隱藏優先於等答），之後不再反推。"""
import contextlib
import time

import scroll_snooze as _sn, scroll_events as _ev  # UnitEventLog（261112）：轉移／落地／送出事件帳
import scroll_tomb as _tb

STATES = {
    "pending": "尚未浮出",
    "shown": "已呈現",
    "hidden_rule": "規則隱藏",
    "hidden_user": "你隱藏",
    "snoozed": "稍後再看",
    "edited": "已改未送",
    "deleted": "已刪未送",
    "asked": "等答",
    "sent": "送出已清",
    "expired": "已過期",   # 185（i17）：與已送出同層——不畫、不算未看；保留期到 → 走送出同流程（進墓碑、離開正本）
}
# 過期原因 → 保留期（秒）：期滿走 mark_sent 同流程（墓碑擋重收，展開可叫回）
EXPIRE_KEEP_S = {"superseded": 24 * 3600, "closed": 24 * 3600, "timeout": 72 * 3600, "已重複": 24 * 3600, "自由格式": 72 * 3600}   # 自由格式＝對話直出（261123：不進卷軸、帳本記狀態、72 小時後移出）
# DupExpire（261120 本卡）：重複判定（R5 三層重複、OneBlockLaw 同源併入／提醒已更新、查詢層重複）不再只藏著永遠躺在帳本——
# 記成 expired＋state_why「已重複:{細節}」（沿用已過期同層：不畫、不算未看、轉移表／送出流程不動），保留期滿走 purge_expired 同一條移出帳本。
DUP_WHY = "已重複"
SENT_TAG = "已送出"
SENT_BOOK_MAX = 4000
# 關係型隱藏（ShownSticks）：已呈現的單位不得被這些規則回溯拿下——它們不代表內容另有等價版本看得到
# 查詢外：ScrollQuery 只決定「還沒浮出的」要不要浮出，不得拿下已呈現且你沒動手的單位
RELATIONAL = {"焦點外", "換句話重複", "純對照行", "純派工", "他中心呈現", "stale", "查詢外"}
# 轉移表：from → 允許的 to。pending 回流（sent／hidden_user／snoozed → pending）另需 why ∈ REOPEN（你點名展開／稍後再看到期）
TABLE = {
    "pending": {"pending", "shown", "edited", "hidden_rule", "hidden_user", "snoozed", "asked", "deleted", "sent", "expired"},
    "shown": {"shown", "edited", "deleted", "asked", "hidden_user", "snoozed", "hidden_rule", "pending", "sent", "expired"},
    "hidden_rule": {"hidden_rule", "pending", "shown", "hidden_user", "snoozed", "asked", "deleted", "sent", "expired"},
    "hidden_user": {"hidden_user", "pending", "sent"},
    "snoozed": {"snoozed", "pending", "sent"},
    "edited": {"edited", "shown", "deleted", "asked", "snoozed", "hidden_user", "sent", "pending"},
    "deleted": {"deleted", "shown", "edited", "sent"},
    "asked": {"asked", "shown", "edited", "deleted", "hidden_rule", "snoozed", "hidden_user", "sent", "pending"},
    "sent": {"sent", "pending"},
    "expired": {"expired", "pending", "sent"},   # 回 pending 只准你點名展開（REOPEN）
}
REOPEN = {"reopen", "wake", "restore"}   # restore＝RestoreUnseen（scroll_restore）：推導過期墓碑放回帳本未看（只轉 hidden_rule，不算你點名）


def _need_reason(frm, to):
    return to == "pending" and frm in ("sent", "hidden_user", "snoozed", "expired")


def allowed(frm, to, rule=None, why=None):
    """轉移表判定 → (True, None)｜(False, 原因)。"""
    frm = frm or "pending"
    if to not in STATES:
        return False, "unknown_state"
    if to not in TABLE.get(frm, ()):
        return False, "%s→%s 不在轉移表" % (frm, to)
    if _need_reason(frm, to) and why not in REOPEN:
        return False, "%s→pending 只准你點名展開或稍後再看到期" % frm
    if frm in ("shown", "edited") and to == "hidden_rule" and rule in RELATIONAL and not _REFOCUS[0]:
        return False, "ShownSticks：已呈現的單位不受關係型規則「%s」回溯拿下" % rule
    return True, None


_REFOCUS = [0]


@contextlib.contextmanager
def refocus():
    """你明說重設焦點名單（scroll focus … --apply）：這次重排關係型規則照新名單回溯，不套 ShownSticks。"""
    _REFOCUS[0] += 1
    try:
        yield
    finally:
        _REFOCUS[0] -= 1


def transition(e, to, rule=None, why=None, rejects=None):
    """唯一改 state 的地方。→ True＝已轉；False＝轉移表擋下（state 不變，rejects 記一筆）。"""
    frm = e.get("state")
    if frm == to and e.get("state_why") == rule:
        return True
    ok, reason = allowed(frm, to, rule, why)
    if not ok and frm == "deleted" and to == "pending" and why == "reopen":   # InferredDeleteRecall（261123）：系統推斷的刪除可經你明說叫回；你真刪的照舊不准
        if e.get(DELETED_BY) == DEL_INFERRED:
            ok, reason = True, None
        else:
            reason = "deleted→pending：你在卷軸上真的刪過（deleted_by=%s），不叫回" % (e.get(DELETED_BY) or "user")
    if not ok and e.get("_stale_own") and frm == "shown" and to == "hidden_rule" and rule in RELATIONAL:   # i18 F4：舊中心輪不受 ShownSticks 永久保護
        ok, reason = True, None
    if ok and frm == "hidden_rule" and to in VIS and why not in REOPEN and not e.get("pin_top") and set(_ev._OP) & NO_UNHIDE_OPS \
            and not _undecided_kind(e):   # 未裁 D／待批例外：只因你的動作或來源了結離開，規則藏錯了（548/D1 主題外）一鍵套用就該放回
        ok, reason = False, "ApplyNoUnhide：一鍵套用／帳本收合類指令的重排只重評未看層中看得到或新到的單位，不把規則隱藏的單位翻回（20:41）"
    if ok and e.get("_keep_hidden") and frm == "hidden_rule" and to in VIS and why not in REOPEN:   # 舊單位不因重排／一鍵套用解藏（20:41）
        ok, reason = False, "OldStaysHidden：收進正本與來源都早於 24 小時的規則隱藏單位，只因你的動作（展開／顯示／置頂）回來"
    if ok and e.get(HOLD_KEY) and frm == "hidden_rule" and to in VIS and why not in REOPEN:
        ok, reason = False, "HoldHide：手動設定的隱藏只因你的動作（展開／顯示／set 可見）或新 turn 離開，重排不翻回"
    if not ok:
        if rejects is not None:
            rejects.append({"uid": e.get("uid"), "from": frm, "to": to, "rule": rule, "why": reason})
        return False
    if to in VIS:
        e.pop(HOLD_KEY, None)
    _ev.trail(e, frm, to, rule, why)   # UnitEventLog：每次轉移留事件（原因＋觸發操作），存檔時落帳
    e["state"] = to
    if rule:
        e["state_why"] = rule
    else:
        e.pop("state_why", None)
    e["state_ts"] = int(time.time())
    return True


VIS = ("pending", "shown", "edited", "asked")
# DeleteOrigin（261123 drain／resort 競態：5 個從沒落地到你畫面的單位被判「你整塊刪掉」）：deleted 記來源——
# user＝標頭確實落地過（你畫面上有過）後不見＝你真刪；inferred＝無法證實它上過你的畫面（系統推斷）。只有 inferred 准 set --reopen／展開叫回。
DELETED_BY = "deleted_by"
DEL_USER, DEL_INFERRED = "user", "inferred"
USER_GONE = ("snoozed", "hidden_user", "sent", "deleted", "expired")   # 你的動作讓它離開卷軸的狀態（Preserve 與改過未送保護都不留）
HOLD_KEY = "hold_hide"   # HoldHide（i17 D）：scroll unit set --state hidden_rule 的手動隱藏時間；有它＝規則層不得解藏
OMIT_KINDS = {"dup", "toc", "missing", "cap", "budget", "stale"}   # hidden_rule 的 state_why 若是這些＝版面省略類（投影 omit=why、無 hub_dup）
STATE_VERSION = 2
_REJ = []   # 本程序被擋的轉移（settle 時寫進 SCROLL-writes.ndjson）


def _hide_tag_const():
    import scroll_model as _m
    return _m.HIDE_TAG


_TAG_OF = {"sent": SENT_TAG, "snoozed": _sn.SNOOZE_TAG, "expired": "已過期"}


def _tag_state(tag):
    if tag == SENT_TAG:
        return "sent"
    if tag == _sn.SNOOZE_TAG:
        return "snoozed"
    if tag == _hide_tag_const():
        return "hidden_user"
    return "hidden_rule"


def _default_tag(s):
    return _TAG_OF.get(s) or _hide_tag_const()


def derive(e, ctx):
    """舊欄位 → (state, rule)：只供遷移（state 缺、或 state_version<2 的舊帳）。隱藏類優先於等答（等答塊被焦點藏起時照藏）。"""
    u = e.get("uid")
    tag = e.get("hub_dup")
    if tag == _sn.SNOOZE_TAG:
        return "snoozed", tag
    if tag == SENT_TAG:
        return "sent", tag
    if e.get("dismissed"):
        return "deleted", None
    if tag and tag == ctx.get("hide_tag", _hide_tag_const()):
        return "hidden_user", tag
    if e.get("omit") or tag:
        return "hidden_rule", tag or e.get("omit")
    if u in ctx.get("asked", ()):
        return "asked", None
    if e.get("rendered"):
        return ("edited" if u in ctx.get("edited", ()) else "shown"), None
    return "pending", None


def _seed(e, ctx=None):
    """state 缺（新建單位、舊帳）→ 依舊欄位落一次（不套轉移表）。"""
    if e.get("state") is None:
        to, rule = derive(e, ctx or {})
        e["state"], e["state_ts"] = to, int(time.time())
        if rule:
            e["state_why"] = rule
        else:
            e.pop("state_why", None)
    return e["state"]


def _project(e):
    """state → 舊欄位投影（omit／hub_dup／dismissed）；本檔以外禁寫這三欄。"""
    s, w = e.get("state"), e.get("state_why")
    if s != "deleted":
        e.pop(DELETED_BY, None)
    if s in VIS:
        for k in ("omit", "hub_dup", "dismissed"):
            e.pop(k, None)
    elif s == "hidden_rule":
        if not w or w in OMIT_KINDS:
            e["omit"] = w or "dup"
            e.pop("hub_dup", None)
        else:
            e["omit"], e["hub_dup"] = "dup", w
        e.pop("dismissed", None)
    elif s in ("hidden_user", "snoozed", "sent", "expired"):
        e["omit"], e["hub_dup"] = "dup", w or _default_tag(s)
        e.pop("dismissed", None)
    elif s == "deleted":
        e["dismissed"] = True   # 刪除只加 dismissed；之前的省略原因留著（目錄統計照舊）


# ---------------------------------------------------------------- 寫：規則只走這幾個入口
def set_state(e, to, why=None, reopen=None):
    """唯一改狀態的入口（transition＋投影）。→ True＝已轉；False＝轉移表擋下（state 與舊欄位都不動）。"""
    was = _seed(e)
    if not transition(e, to, rule=why, why=reopen, rejects=_REJ):
        return False
    if was == "snoozed" and to in VIS:
        _sn.keep_note(e)   # SnoozeNote（i45）：到期或點名叫回，延後那行另外寫的話都跟著塊回來
    _project(e)
    return True


def hide(e, why):
    """規則隱藏／你隱藏／稍後再看／已送出（依標籤決定狀態）：why＝規則標籤或省略類（dup/toc/missing/cap/budget/stale）。"""
    return set_state(e, _tag_state(why), why)


def unhide(e, reopen=None):
    """解除隱藏 → 已在卷軸上＝shown、否則 pending（你隱藏／稍後再看／已送出須 reopen＝"reopen"｜"wake"）。"""
    s = _seed(e)
    if s in VIS:
        return True
    return set_state(e, "shown" if e.get("rendered") and s == "hidden_rule" else "pending", None, reopen)


def user_hide(e):
    """你隱藏（卷軸「已隱藏」手勢、scroll unit hide 共用；ShowHideOneWay 261112）：轉 hidden_user＋拿下閱讀面＋撤展開。"""
    ok = hide(e, _hide_tag_const())
    if ok:
        e["rendered"] = False
        drop_manual(e)
    return ok


def drop_manual(e):
    """撤你指定展開（單位 manual＋子卡副本 hub.basis=manual）：不撤的話 load_guard 視為你點名展開，立刻叫回。置頂（pin_top）一併撤。"""
    e.pop("manual", None)
    e.pop("pin_top", None)
    if (e.get("hub") or {}).get("basis") == "manual":
        e["hub"]["basis"] = None


def user_show(e):
    """你展開／顯示（hub --add、scroll unit show／top 共用）：重新畫（rendered=False）＋解除隱藏（reopen）。"""
    e["rendered"] = False
    return unhide(e, "reopen")


def dismiss(e, acs_dir=None):
    """你整塊刪掉（看過）→ deleted；記 deleted_by（DeleteOrigin：落地過＝user，證實不了＝inferred）。"""
    ok = set_state(e, "deleted")
    if ok:
        e[DELETED_BY] = delete_origin(e, acs_dir)
    return ok


def delete_origin(e, acs_dir=None):
    """deleted 的來源：已記 → 原值；否則標頭（uid／alias）出現在落地帳（landed_ids／landed_ever）或寫盤前快照＝你畫面上有過 → user；
    查不到 → inferred（acs_dir 未給＝無從證實，保守記 user）。"""
    if e.get(DELETED_BY):
        return e[DELETED_BY]
    if acs_dir is None:
        return DEL_USER
    import scroll_refs as _rf
    import scroll_store as _sto
    return DEL_USER if (_sto._ids_of(e) & _rf.on_disk_ever(acs_dir)) else DEL_INFERRED


def as_drawn(e, **kw):
    """排版估算用的複本：當作可畫（不改原單位）。"""
    x = dict(e, state="pending", **kw)
    x.pop("state_why", None)
    _project(x)
    return x


RESTORE_KEY = "restored_unseen"   # RestoreUnseen（261122）：推導過期墓碑放回的時間；D／T 帶此鍵＝一般重排可選上（scroll_visible R6:restored）
RESTORE_WHY = "推導過期還原"


def restored_prio(e):
    """推導過期還原的 D／T（未裁決策、待你做）→ True：一般重排優先畫（不靠 show／top 點名）；Q／S／N 等其餘只回帳本未看、不上畫面。"""
    if not e.get(RESTORE_KEY):
        return False
    return str(e.get("item") or str(e.get("uid") or "").rsplit("/", 1)[-1])[:1].upper() in ("D", "T")


def restore_unseen(e, now=None):
    """RestoreUnseen：sent／expired（或剛重建、尚無 state）→ hidden_rule（state_why＝推導過期還原、rendered=False、不設 manual／pin_top）。
    你的動作狀態（你隱藏／稍後再看／改過／刪／等答）與已可見者不動。→ True＝已放回。"""
    s = _seed(e)
    if s not in ("sent", "expired", "pending", "hidden_rule"):
        return False
    if s in ("sent", "expired") and not set_state(e, "pending", None, "restore"):
        return False
    if not set_state(e, "hidden_rule", RESTORE_WHY):
        return False
    e["rendered"] = False
    e[RESTORE_KEY] = int(now or time.time())
    for k in ("expired_at", "dup_of"):
        e.pop(k, None)
    if restored_prio(e):
        e.pop(HOLD_KEY, None)   # 要讓重排畫得出來：不帶手動隱藏
    return True


# ---------------------------------------------------------------- 讀：其他模組只准讀這幾個謂詞
def state_of(e):
    return e.get("state") or derive(e, {})[0]


def _why(e):
    return e.get("state_why") if e.get("state") else derive(e, {})[1]


def visible(e):
    """可在畫面上（尚未浮出／已呈現／已改／等答）。"""
    return state_of(e) in VIS


def to_draw(e):
    """可畫且還沒畫上卷軸（接尾／擴充待畫清單）。"""
    return visible(e) and not e.get("rendered")


def is_deleted(e):
    return state_of(e) == "deleted"


def hide_tag(e):
    """只藏不刪的原因標籤（你隱藏／稍後再看／已送出／規則標籤）；省略類與可見單位 → None。"""
    s, w = state_of(e), _why(e)
    if s in ("hidden_user", "snoozed", "sent", "expired"):
        return w or _default_tag(s)
    if s == "hidden_rule" and w and w not in OMIT_KINDS:
        return w
    if s == "deleted":
        return e.get("hub_dup")
    return None


def omit_kind(e):
    """不畫的版面原因：dup（只藏不刪）／toc／missing／cap／budget／stale；可見 → None。"""
    s = state_of(e)
    if s in ("hidden_user", "snoozed", "sent", "expired"):
        return "dup"
    if s == "hidden_rule":
        return "dup" if hide_tag(e) else (_why(e) or "dup")
    if s == "deleted":
        return e.get("omit")
    return None


def sort_key(e):
    """版面序（rank＝最近一次排版寫入；沒排過的依 seq 接在後面）。"""
    r = e.get("rank")
    return (0, r, e.get("seq") or 0) if isinstance(r, int) else (1, e.get("seq") or 0, 0)


def set_rank(order):
    """排版完成 → 版面序寫進 rank（唯一排序真相）。"""
    for i, e in enumerate(order):
        e["rank"] = i


# ---------------------------------------------------------------- 等答帳（P4：併入單位）
PARKED = "asked_parked"   # 等答單位暫時移出正本（FocusLaw 名單外、重排移出）→ 停放；單位回來即併回 asked_sha


def _absorb_asked(data):
    """舊帳 data["asked"] 旁表／停放區 → 正本有的單位併入 asked_sha，其餘留停放區（每個 uid 只有一處真相）。"""
    if not isinstance(data, dict):
        return
    side = dict(data.pop(PARKED, None) or {})
    side.update(data.pop("asked", None) or {})
    if not side:
        return
    meta = data.get(PARKED_META) or {}
    for e in data.get("entries") or []:
        if e.get("uid") in side:
            h = side.pop(e["uid"])
            e.setdefault("asked_sha", h)
            for k, v in (meta.pop(e["uid"], None) or {}).items():
                e.setdefault(k, v)
    if PARKED_META in data:
        meta = {u: v for u, v in meta.items() if u in side}
        data[PARKED_META] = meta
        if not meta:
            data.pop(PARKED_META)
    if side:
        data[PARKED] = side


ASK_META = ("ask_body", "asked_at", "ask_sent", "answered_at", "free")
PARKED_META = "asked_parked_meta"   # AskWaitHide：等答單位移出正本時連提問副本一起停放，回來才知道還在等答、答案接得回


def ask_waiting(e):
    """AskWaitHide：
    已送出的「?」提問、答案還沒接回 → True（中心卷軸不畫，答案接上才浮出）。"""
    return bool(e.get("asked_sha")) and not e.get("answered_at") and "\n答：" not in (e.get("ask_body") or "")


def asked_map(data):
    """P4 等答帳唯一讀入口 → {uid: 提問時本文 sha}（單位欄 asked_sha ∪ 停放區；原樣未動＝仍在等答）。"""
    _absorb_asked(data)
    out = dict((data or {}).get(PARKED) or {})
    out.update({e["uid"]: e["asked_sha"] for e in (data or {}).get("entries") or [] if e.get("asked_sha")})
    return out


def set_asked(data, mapping):
    """P4 等答帳唯一寫入口：mapping＝整份等答 {uid: sha}；正本有的寫單位，沒有的停放；不在 mapping 的清掉。"""
    data.pop("asked", None)
    rest = dict(mapping)
    for e in data.get("entries") or []:
        if e.get("uid") in rest:
            e["asked_sha"] = rest.pop(e["uid"])
        else:
            e.pop("asked_sha", None)
    data.pop(PARKED, None)
    if rest:
        data[PARKED] = rest
    meta = {u: v for u, v in (data.pop(PARKED_META, None) or {}).items() if u in rest}
    if meta:
        data[PARKED_META] = meta


def on_screen(e):
    """OnScreenStays：
    已畫上卷軸且你還沒動手（回覆／已閱／刪除／稍後再看／隱藏）的單位——選取類規則（查詢外、焦點外等 RELATIONAL）不得拿下。
    你在別處的動作（子卡直接裁決、作廢、答覆接回）與同內容新版取代仍照退場；其餘移出路徑收斂待 I49 truth 盤點。"""
    return bool(e.get("rendered")) and state_of(e) in ("shown", "edited") and not _REFOCUS[0]


def uncover(entries, want_ids):
    """舊帳裡還標著「中心版代表」（已停用的隱藏標籤）的子卡單位：來源仍在 → 解藏，交選取決定。"""
    for e in entries:
        if e["uid"] in want_ids and hide_tag(e) == "中心版代表":
            e["rendered"] = False
            unhide(e)


def drop_entries(data, gone):
    """單位移出正本（非送出：prune／重排移出）→ 留下的單位清單；被移出的等答先停放（park_asked）。"""
    rm = [e for e in data.get("entries") or [] if e["uid"] in gone]
    park_asked(data, rm), _ev.gone(data, rm)   # UnitEventLog：移出正本（非送出）留事件
    return [e for e in data.get("entries") or [] if e["uid"] not in gone]


def park_asked(data, removed):
    """單位移出正本（非送出）前呼叫：等答 sha 停放，單位回來時併回（取代舊旁表「單位不在也留著」的語意）。"""
    for e in removed:
        if e.get("asked_sha"):
            data.setdefault(PARKED, {})[e["uid"]] = e["asked_sha"]
            m = {k: e[k] for k in ASK_META if e.get(k) is not None}
            if m:
                data.setdefault(PARKED_META, {})[e["uid"]] = m


# ---------------------------------------------------------------- 收斂與遷移
def _ctx(data, acs_dir):
    ed = set()
    if acs_dir is not None and data.get("edited"):
        try:
            ed = __import__("scroll_echo").edits_live(acs_dir, data.get("entries"))   # MachineEcho：帳上文字＝機器現稿不算改過
        except Exception:  # noqa: BLE001
            ed = set()
    return {"asked": set(asked_map(data)), "edited": ed, "hide_tag": _hide_tag_const()}


def migrate(data):
    """舊帳（state_version<2：state 是由舊欄位反推的影子）→ 依舊欄位重算 state 一次；之後 state 是真相。"""
    if data.get("state_version") == STATE_VERSION:
        return False
    ctx = _ctx(data, None)
    for e in data.get("entries") or []:
        e.pop("state", None)
        _seed(e, ctx)
    data["state_version"] = STATE_VERSION
    return True


def _sync_visible(e, ctx):
    """可見單位依物理事實與旁帳細分：等答（asked 帳）＞已改（rendered∧改動帳）＞已呈現（rendered）＞尚未浮出。"""
    u = e.get("uid")
    tgt = "asked" if u in ctx["asked"] else ("edited" if e.get("rendered") and u in ctx["edited"] else
                                             ("shown" if e.get("rendered") else "pending"))
    if tgt != e["state"]:
        transition(e, tgt, rejects=_REJ)


def settle(data, acs_dir=None):
    """scroll_store.save 呼叫（唯一存檔關口）：新單位落 state、可見單位同步細分、投影舊欄位、補 rank、統計。→ 被擋的轉移清單。"""
    migrate(data)
    ctx, count = _ctx(data, acs_dir), {}
    hub = acs_dir is not None and _is_hub(acs_dir)
    ents = sorted(data.get("entries") or [], key=sort_key)
    top = max([e["rank"] for e in ents if isinstance(e.get("rank"), int)] or [-1])
    for e in ents:
        e.pop("_released", None), e.pop("_stale_own", None), e.pop("_keep_hidden", None)   # 本輪暫存鍵不落盤（release_unhide／F4 舊輪／舊單位不解藏）
        _seed(e, ctx)
        if e["state"] in VIS and hub and ask_waiting(e):   # AskWaitHide：等答塊不論被哪條路翻回，存檔前一律收回
            __import__("scroll_ask").ask_hide(e)
            e[HOLD_KEY], e["rendered"] = int(time.time()), False
        if e["state"] in VIS:
            _sync_visible(e, ctx)
        _project(e)
        if not isinstance(e.get("rank"), int):
            top += 1
            e["rank"] = top
        count[e["state"]] = count.get(e["state"], 0) + 1
    book = data.get("sent_book") or {}
    if book:
        count["sent"] = count.get("sent", 0) + len(book)
    data["state_count"] = count
    rejects = list(_REJ)
    _REJ.clear()
    _ev.flush(data, acs_dir)   # UnitEventLog：本次存檔前累積的事件 append 進 SCROLL-events.ndjson（暫存鍵不落盤）
    return rejects


def mark_sent(data, gone, how=None, actor=None, quote=None):
    """只准 scroll_exit.leave 呼叫（ExitOne）。送出：被送出的單位記進 sent_book（SentTomb 墓碑：只留 state／sent_at／內容雜湊；保留期依來源回溯窗，見 scroll_tomb；
    另有 SENT_BOOK_MAX 筆安全上限，舊的先淘汰）。how＝{uid: 已閱來源}（P6 AckHow：送出轉移事件記「怎樣算已閱」）。"""
    book = dict(data.get("sent_book") or {})
    now, how = int(time.time()), how or {}
    _ev.sent(data, gone, how, actor, quote)   # UnitEventLog：送出（回覆／已閱／雜湊命中…）留事件
    for e in gone:
        for k in (e.get("uid"), e.get("alias")):
            if k:
                book.pop(k, None)
                book[k] = _tb.tomb(e, now, how.get(e.get("uid")))
    if len(book) > SENT_BOOK_MAX:
        book = dict(list(book.items())[-SENT_BOOK_MAX:])
    data["sent_book"] = book
    return book


def _body_hash(e, acs_dir):
    """→ (body_sha, 本文)｜None。body_sha＝scroll_model.section 第二值（只算本文，不畫標頭）。"""
    try:
        import scroll_model as _m
        body = _m.render_body(e, acs_dir)
        return _m.sha(_m.norm(body)), body
    except Exception:  # noqa: BLE001
        return None


def drop_sent_by_hash(data, pairs, acs_dir):
    """TombHash（261111，SentTomb 的內容雜湊從只存不比改為接上）：彙整收新單位時，身分（uid／alias）查不到送出紀錄 →
    以內容雜湊（body_sha）比對墓碑 h，相同＝同一段內容你已送出過 → 不收；命中者記進墓碑（how=hash），下次身分直接命中。
    待批與你點名展開的不套。pairs＝[(排序鍵, 單位)] → (留下的 pairs, 命中 uid 清單)。"""
    book = data.get("sent_book") or {}
    hashes = {t.get("h") for t in book.values() if isinstance(t, dict) and t.get("h")
              and not str(t.get("how") or "").startswith("expired:")}   # DerivedTomb：過期進墓碑≠你送出過這段內容（中心轉寫 N／子卡 Q 雙胞不互擋）
    if not hashes:
        return pairs, []
    keep, hit, memo = [], [], __import__("scroll_hash_memo").Memo(acs_dir)   # HashMemo（261122）：渲染輸入指紋未變 → 沿用上次 body_sha
    for k, e in pairs:
        skip = e.get("group") == "待批" or reopened(e) or e.get("uid") in book or (e.get("alias") or "") in book
        h = None if skip else memo.hash(e, _body_hash)
        if h is None or h not in hashes:
            keep.append((k, e))
            continue
        e["body_sha"] = h
        hit.append(e)
    memo.save()
    if hit:
        __import__("scroll_exit").leave(data, hit, "hash", "rule")
    return keep, [e["uid"] for e in hit]


def _store_moment(acs_dir):
    import scroll_store as _store
    return _store.moment_of(acs_dir)


def _is_hub(acs_dir):
    try:
        import scroll_flush as _fl
        return _fl.hub_cap(acs_dir) is not None
    except Exception:  # noqa: BLE001
        return False


def reopened(e):
    return bool(e.get("manual") or (e.get("hub") or {}).get("basis") == "manual")


def _ts(v):
    import datetime as _dt
    try:
        return float(v) if isinstance(v, (int, float)) else _dt.datetime.fromisoformat(str(v)).timestamp()
    except (TypeError, ValueError):
        return 0.0


def manual_wins(e, data):
    """較晚動作贏（i17 狀態優先表 P1，置頂把延後蓋掉）：你點名展開／置頂（manual）只在
    「比你對這塊最後一次的延後／隱藏更晚」時才叫回；延後／隱藏在後 → 延後／隱藏贏。"""
    if not reopened(e):
        return False
    if state_of(e) not in ("snoozed", "hidden_user"):
        return True
    import hub_collect as hc
    specs = ((data or {}).get("hub") or {}).get("manual") or []
    t = max([_ts(x.get("ts")) for x in specs if x.get("acs") and hc._sel_hit(x, e)] or [0.0])
    return t > _ts(e.get("state_ts"))


def later_hold(protect, data, want=None):
    """hub_body 用：① protect 去掉「延後／隱藏在置頂之後」的單位；② want 的子卡副本若是這種單位，不把 basis=manual 帶回正本。"""
    by = {e["uid"]: e for e in data.get("entries") or []}
    lost = {u for u, e in by.items() if state_of(e) in ("snoozed", "hidden_user") and not manual_wins(dict(e, manual=True), data)}
    for _k, w in want or []:
        if w["uid"] in lost and (w.get("hub") or {}).get("basis") == "manual":
            w["hub"] = dict(w["hub"], basis=(by[w["uid"]].get("hub") or {}).get("basis"), manual=(by[w["uid"]].get("hub") or {}).get("manual"))
    return set(protect) - lost


def _woke(e):
    """稍後再看回 pending：清標記、待重畫；到期喚醒（非你點名展開）記 woke_ts 事實（I50 T2 缺口②：v2 Order 置頂一小時，到期一定回到卷軸）。"""
    for k in ("dup_of", "snooze"):
        e.pop(k, None)
    e["rendered"] = False
    if not reopened(e):
        e["woke_ts"] = int(time.time())


def _held_book(data):
    """送出帳中會強制已送出的墓碑：推導過期墓碑（DerivedTomb，scroll_tomb.derived）不算——那不是你送出、也不是事實了結。"""
    return {k: v for k, v in (data.get("sent_book") or {}).items() if not _tb.derived(k, v)}


def load_guard(data, acs_dir, wake=None):
    """唯一讀入口守門（scroll_store.load）：① 稍後再看到期 → pending（中心卷軸只在寫盤時機內，其餘卷軸隨時）；
    ② 送出帳有的單位（你沒點名展開）→ sent 不還原；你點名展開 → 回 pending。純記憶體，存不存由呼叫端。→ {woke, sent}。"""
    migrate(data)
    _absorb_asked(data)   # P4：舊帳等答旁表併入單位
    book = _held_book(data)
    wake_ok = None
    woke, held = [], []
    for e in data.get("entries") or []:
        s = _seed(e)
        if s == "snoozed":
            if wake_ok is None:
                wake_ok = wake if wake is not None else (bool(_store_moment(acs_dir)) or not _is_hub(acs_dir))
            mw = manual_wins(e, data)
            if (wake_ok and _sn.due(e, acs_dir)) or mw:
                if set_state(e, "pending", None, "reopen" if mw else "wake"):
                    _woke(e)
                    woke.append(e["uid"])
            continue
        if book and not reopened(e) and s != "sent" and e.get("group") != "待批" \
                and (e.get("uid") in book or (e.get("alias") and e["alias"] in book)):
            if set_state(e, "sent", SENT_TAG):
                held.append(e["uid"])
        elif s == "sent" and reopened(e):
            if set_state(e, "pending", None, "reopen"):
                e["rendered"] = False
    return {"woke": woke, "sent": held}


def guard(data, acs_dir):
    """中心重排組稿前（hub_body，持鎖）：⓪ 送出中途失敗的 WAL 先補送、補標 sent（ReplyExtractFirst）；寫盤時機內順手清過期墓碑（SentTomb）；
    再跑一次 load_guard（補送的單位立刻 sent、到期的稍後再看浮出）。→ {woke, sent, recovered}。"""
    rec = __import__("scroll_extract").recover(acs_dir, data)
    if _store_moment(acs_dir):
        _tb.prune(data, acs_dir)
    for e in data.get("entries") or []:   # 185 一次性遷移：舊「已了結」規則隱藏 → 已過期（closed），程式不再寫這個標籤
        if state_of(e) == "hidden_rule" and e.get("state_why") == "已了結":
            e["state"] = "shown"
            expire(e, "closed:遷移")
    purge = purge_expired(data)   # 已過期保留期滿 → 送出同流程
    mark_stale_own(data, acs_dir)   # 重排一開始就標：舊規則隱藏單位不解藏、舊中心輪不受 ShownSticks 永久保護（各規則鏈之前）
    return dict(load_guard(data, acs_dir, wake=True), recovered=rec, expired_purged=purge)


def snooze(e, spec):
    """稍後再看（送出時「@」、scroll unit snooze 共用）：只藏不刪，未渲染。→ True＝已轉。"""
    again = _seed(e) == "snoozed"
    if not set_state(e, "snoozed", _sn.SNOOZE_TAG):
        return False
    if again:   # 還藏著就改期：先留住上次那句話，再換新時間
        _sn.keep_note(e)
    e["snooze"], e["rendered"] = spec, False
    e.pop("dup_of", None), drop_manual(e)
    return True


def summary(data):
    """各狀態單位數（含 sent_book 墓碑）＋中文名，供 status／乾跑比對。"""
    c = dict(data.get("state_count") or {})
    return {k: {"label": STATES[k], "n": c.get(k, 0)} for k in STATES}


def edit_keep(kept, plan):
    """送出後改動帳（Preserve）要留的單位：留在卷軸上的；稍後再看／你隱藏的已拿下，標記行不是待送的改動。"""
    off = set(plan.get("snooze") or {}) | {e["uid"] for e in plan.get("hide") or []}
    return {e["uid"] for e in kept if e["uid"] not in off}


def kept_marks(plan, kept, keep, acs_dir=None):
    """送出（consume）時留下單位的狀態轉移：稍後再看、已隱藏、選擇器外整塊刪、標頭不見待補回（自 scroll_reply.consume 搬來）。"""
    cut_sel = {e["uid"] for e in plan.get("dismiss") or []}
    hid_u = {e["uid"] for e in plan.get("hide") or []}
    snz = plan.get("snooze") or {}
    for u in hid_u | set(snz):
        keep.pop(u, None)
    for e in kept:
        if e["uid"] in snz:   # SnoozeMark：「@」＝不改不回、暫時拿下，到時（下一個寫盤時機）再出現
            snooze(e, snz[e["uid"]])
            continue
        if e["uid"] in hid_u:   # ScrollWords：已隱藏＝只藏不刪（同 HideNotDelete），展開才現身
            user_hide(e)
            continue   # HeaderGone：不在閱讀面的留存單位（標頭被覆蓋／誤刪，含 --only 未點名者）依正本補回
        if e["uid"] in cut_sel:   # DeletedOut＋選擇器：未點名但你整塊砍掉的單位不補回，下次整份送出當已閱
            dismiss(e, acs_dir)
        elif e["uid"] not in keep:
            e["rendered"] = False


def freeze_now(acs_dir, data, cur, apply, force, explicit):
    """hub_body 凍結判定（只進正本、不寫卷軸）：① 你 FREEZE_S 內存過檔或背景只寫正本（reply_only），且非明確要求（--resort／展開／--force）；
    ② DraftHold（i17）：你有未送的編輯、300 秒內存過 → 連重排／帳本指令／新回報都只更新帳本（--force 除外）。"""
    if not apply:
        return False
    import scroll as sc
    if not (force or explicit) and (sc.user_frozen(acs_dir, data, cur) or sc.reply_only(acs_dir)):
        return True
    return "draft" if not force and __import__("scroll_store").draft_active(acs_dir, cur) else False


def expire(e, reason):
    """185（i17）：標已過期（與已送出同層，不畫）；reason＝superseded:N｜closed:{來源狀態}｜timeout。改過未送／等答不過期。→ True＝已轉。"""
    if state_of(e) in ("edited", "asked", "sent", "deleted"):
        return False
    if not set_state(e, "expired", reason):
        return False
    e["expired_at"], e["rendered"] = int(time.time()), False
    e.pop("superseded_by", None)
    return True


def expire_free_chats(data, why):
    """對話直出（free=chat，261123 使用者：不進卷軸、帳本記狀態、固定時間後移除）：選取理由 R3:free_chat → 已過期「自由格式」（保留期 EXPIRE_KEEP_S，滿了 purge_expired 移出）。
    已是此狀態不重蓋 expired_at（否則永遠到不了保留期）；改過未送／等答等 expire 擋下者不動。→ 已記過期的 uid set。"""
    out = set()
    for e in data.get("entries") or []:
        if e.get("free") != "chat" or why.get(e["uid"]) != "R3:free_chat":
            continue
        if (state_of(e) == "expired" and str(e.get("state_why") or "").startswith("自由格式")) or expire(e, "自由格式"):
            out.add(e["uid"])
    return out


def mark_dup(e, detail=None):
    """DupExpire：判定為重複 → 已過期「已重複:{細節}」。保護（照既有規則不得標）：改過未送／等答／已送／已刪（expire 擋）、你隱藏／稍後再看（轉移表擋）、
    你親手 top／show 點名（manual／pin_top）、未裁 D／待批、仍掛著等答 sha。→ True＝已轉。"""
    if reopened(e) or e.get("pin_top") or _undecided_kind(e) or e.get("asked_sha"):
        return False
    return expire(e, DUP_WHY + (":%s" % detail if detail else ""))


def is_dup(e):
    """已過期且原因是「已重複」。"""
    return state_of(e) == "expired" and str(_why(e) or "").split(":", 1)[0] == DUP_WHY


def label_of(e):
    """帳本清單顯示名：已過期的重複單位顯示「已重複」，其餘照 STATES。"""
    s = state_of(e)
    return "已重複" if is_dup(e) else STATES.get(s, s)


def purge_expired(data, now=None):
    """已過期單位保留期滿（EXPIRE_KEEP_S，依原因）→ 走送出同流程：記進送出墓碑（不再重收；展開可叫回）、離開正本。→ 移出的 uid list。"""
    now = now or time.time()
    gone = [e for e in data.get("entries") or [] if state_of(e) == "expired"
            and now - float(e.get("expired_at") or now) >= EXPIRE_KEEP_S.get(str(e.get("state_why") or "").split(":")[0], 24 * 3600)]
    if gone:
        __import__("scroll_exit").leave(data, gone, {e["uid"]: "expired:%s" % (e.get("state_why") or "") for e in gone}, "rule", drop=True)
    return [e["uid"] for e in gone]


STALE_OWN_S = 24 * 3600
NO_UNHIDE_OPS = {"ledger:%s" % o for o in ("apply", "hide", "snooze", "untop", "adopt", "seen", "purge")}   # 沒有點名要顯示誰的帳本指令（show／expand／set／top／ask 點名的照放）
_FM = {}   # 本次重排的 frontmatter created 快取（mark_stale_own 開頭清空）


@__import__("pass_memo").scoped
def mark_stale_own(data, center_dir, now=None):
    """i18 F4：已畫上卷軸、你沒動手的單位，來源 created 早於 24 小時且是中心自己的輪或已被同卡新輪取代 → 標 _stale_own（本次重排暫存）：
    ShownSticks 只防「你正在看的東西突然消失」，不永久保住舊輪（292／304 被「焦點外」拿不下 68 次）。→ 標了幾個。"""
    import scroll_facts as sf
    now = now or time.time()
    center = getattr(center_dir, "name", str(center_dir).rsplit("/", 1)[-1])
    newest = {}
    for e in data.get("entries") or []:
        p = (e.get("alias") or e.get("uid") or "").split("/")
        if len(p) > 1 and p[1].split("-")[0].isdigit():
            newest[p[0]] = max(newest.get(p[0], 0), int(p[1].split("-")[0]))
    n = 0
    _FM.clear()
    for e in data.get("entries") or []:
        e.pop("_stale_own", None), e.pop("_keep_hidden", None)
        if state_of(e) == "hidden_rule" and not reopened(e) and not e.get("pin_top") and _old_unit(e, center_dir, now):
            e["_keep_hidden"] = 1   # 早就藏著的舊單位：本次重排不得解藏
            continue
        if state_of(e) != "shown" or not e.get("rendered"):
            continue
        p = (e.get("alias") or e.get("uid") or "").split("/")
        if len(p) < 2 or not p[1].split("-")[0].isdigit():
            continue
        t = sf.unit_created(e, center_dir)
        if t is None or now - t < STALE_OWN_S:
            continue
        if p[0] == center or int(p[1].split("-")[0]) < newest.get(p[0], 0):
            e["_stale_own"] = 1
            n += 1
    return n


def _undecided_kind(e):
    kind = str(e.get("item") or str(e.get("uid") or "").rsplit("/", 1)[-1])
    return kind.startswith("D") or e.get("group") == "待批"


def _old_unit(e, center_dir, now):
    """來源 turn created 早於 STALE_OWN_S（24 小時）→ True。不看收進正本時間（ts）：白話重寫／補收會刷新 ts，舊輪仍是舊輪。
    未裁 D／待批除外：只因你的動作或來源了結離開，查詢重新納入時照常回來（2654/D1）。"""
    import scroll_facts as sf
    if _undecided_kind(e) or restored_prio(e):   # RestoreUnseen：放回的 D／T 要能被一般重排畫出
        return False
    tc = sf.unit_created(e, center_dir)
    if tc is not None and now - tc > STALE_OWN_S:
        return True
    return _later_turn_old(e, center_dir, now)


def _later_turn_old(e, center_dir, now, look=64):
    """輪號單調：同卡更晚的輪（raw／白話 frontmatter created）已早於 24 小時 → 這一輪更早（白話事後重寫刷新 created 的舊輪，白話 11-16 重寫、輪次是 11-14）。只讀 frontmatter，不看 mtime（U7）。"""
    import re
    m = re.match(r"^[^/]+/(?P<n>\d+)", str(e.get("alias") or e.get("uid") or ""))
    try:
        src = __import__("scroll").src_file(e, center_dir) if m else None
    except (KeyError, TypeError, OSError):
        src = None
    if src is None:
        return False
    return _turns_after(src.parent, int(m.group("n")), now, look)


@__import__("pass_memo").memo
def _turns_after(tdir, n, now, look):
    """第 n 輪之後 look 輪內，有沒有哪一輪已早於 24 小時（同一輪的各單位共用一次結果）。"""
    import pass_memo
    import scroll_facts as sf
    have = pass_memo.names(tdir)
    for k in range(n + 1, n + 1 + look):
        for name in ("%03d-ai.md" % k, "%03d-ai%s" % (k, sf.PLAIN_EXT)):
            if name not in have:
                continue
            f = tdir / name
            t = _FM.setdefault(str(f), sf._fm_created(f)) if str(f) not in _FM else _FM[str(f)]
            if t is not None and now - t > STALE_OWN_S:
                return True
    return False
