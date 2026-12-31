#!/usr/bin/env python3
"""scroll_lead.py — 中心卷軸版首保底＋名單外他卡單位隔離。
擁有者：卡 260101-demo-0e386e。

事故：15:12 /session-reply 送光所有可畫單位 → 版首「各卡最新進度」掛在被送走的單位上一起消失，SCROLL.md 寫成 0 位元組；
空檔又被 UserFreeze 當成「你剛存過」凍結，各種重畫都不落地。另 marketplace 交接包是掛在中心正本的他卡單位（非子卡、非中心輪次），
兩道 FocusLaw 名單閘都沒擋到；版首卡片表照列名單外卡。

  LeadAlways   版首掛的單位沒畫（送光／藏光）→ compose 獨立畫版首；版面沒有可畫單位 → 掛在隱藏單位上照畫
  FocusBoard   設了名單 → 版首卡片表不列名單外卡（推翻舊「總覽照列名單外卡」；名單內、今日無照列）
  ForeignOut   設了名單 → 中心正本裡 acs 不在名單、非中心自己、非子卡、非點名的單位只藏不刪
（EmptyThaw 在 scroll_store.user_frozen：空檔不凍結）"""


def orphan_lead(entries, secs):
    """LeadAlways（compose）：版首掛的單位沒進成品 → [版首文字]（放總回覆區後、首單位前）；否則 []。"""
    lead_e = next((e for e in entries if (e.get("hub_lead") or "").strip()), None)
    if lead_e is None or any(e is lead_e for e, _t in secs):
        return []
    return [lead_e["hub_lead"].strip("\n")]


def compose_keep_lead(acs_dir, entries, preface, keep, lead, live):
    """LeadAlways（送出重寫 carry_frame）：全送光（無可畫單位）也留版首。"""
    import scroll_flush as _fl
    if lead and not live and entries and not any(e.get("hub_lead") for e in entries):
        entries[0]["hub_lead"] = lead
    text = _fl.compose(acs_dir, entries, preface, keep)
    if lead and not live and not entries:
        body = text.strip("\n")
        text = lead.strip("\n") + ("\n\n" + body if body else "") + "\n"
    return text


def board_all(name):
    """CardsBoardAll：
    版首卡片表＝該中心 hub-cards 帳本全部接管卡，所有中心一律；推翻 的 FocusBoard「名單外卡不列」，依據 使用者原話。
    焦點名單（focus）、stale_out、other_hub_out、dismiss_out 只影響卷軸單位（item block），不砍總覽列。"""
    return True


def board_meta(rows, name, fl=None):
    """→ 存進正本 hub.focus_rows 的版首候補列：帳本全部接管卡（補最新 turn）；名單內卡標「無單位」／「未上卷軸」。"""
    keep = ("card", "acs", "turn", "ny", "units", "focus_tag")
    if not board_all(name):
        return [{k: r.get(k) for k in keep} for r in rows if r.get("focus_out")]
    import hub_collect as hc
    import scroll_query as sq
    try:
        fl = fl or hc.focus_of(name) or None   # 彙整不傳名單；標籤仍要知道哪些卡在名單內
    except Exception:  # noqa: BLE001
        pass
    out = []
    for r in rows:
        x = {k: r.get(k) for k in keep}
        if not x.get("turn"):
            d = None if r.get("missing") else hc._child_dir(r.get("repo") or "", r.get("acs"))
            n = sq._latest_ai(d) if d is not None else -1
            x["turn"] = "%03d" % n if n >= 0 else "—"
        x["focus_tag"] = x.get("focus_tag") or ("查無" if r.get("missing") else ("未上卷軸" if r.get("units") else "無單位") if (fl and r.get("acs") in fl) else "未選入")
        out.append(x)
    return out


def board_store(meta, fl, rows, name):
    """正本 hub 段：有焦點名單或 BoardAll → 寫 focus／name／focus_rows；都沒有 → 清掉。"""
    if not (fl or board_all(name)):
        meta.pop("focus", None)
        meta.pop("focus_rows", None)
        return
    meta["name"], meta["focus_rows"] = name, board_meta(rows, name, fl)
    if fl:
        meta["focus"] = fl
    else:
        meta.pop("focus", None)


def board_rows(center):
    """版首卡片表可補列的卡 → [(i, row)]（帳本全部接管卡，依帳本卡序；已上目錄者由呼叫端略過）。"""
    hub = center.get("hub") or {}
    fl = hub.get("focus") or None
    rows = list(enumerate(hub.get("focus_rows") or []))
    if board_all(hub.get("name")):
        return rows
    return [(i, r) for i, r in rows if r.get("units") and (fl is None or r.get("acs") in fl)]


def lead_host(out, hidden):
    """LeadAlways（_layout）：版首掛載對象＝第一個畫出的單位；版面沒有可畫單位 → 第一個隱藏單位（compose 獨立畫）。"""
    return (out or hidden or [None])[0]
