#!/usr/bin/env python3
"""hub_need_plain.py — NeedPlainLaw：子卡該輪沒有 plain → 中心卷軸不貼 ai 原文，只放一行「待補 plain」指標＋請子卡討論端補 plain。

使用者回饋

  取代 RawFallback（261106 r16 F8）在子卡的用法：展開／點名子卡（hub_collect._manual_units）時，turn 範圍內
  有白話檔的輪照舊依 item 收；只有 ai 原檔（含 plain-claim 認領佔位、空檔）的輪 → 一個整輪單位（uid＝{acs}/{turn}，path＝ai 原檔），
  渲染只畫一行 NEED_LINE（標頭連結即指向子卡該輪），不畫原文。plain 到位後下次彙整該輪改收白話 item，舊的待補單位不在 want → 自然移出。
  中心自己的輪（reopen_own）不受影響：中心討論端直答照舊退回 ai 原檔（另由 FreeKind／hub_fresh_chat 管顯示）。
  補鈴：沿用 session-notify（--to discuss）。--apply 且本次新點名（--add／expand）→ notify_run_multi（send＝待送鈴，模型 SendMessage
  後跑 record_cmd；resume／spawn 腳本已做完）；其餘（乾跑、背景彙整、點名延續中）只回唯讀 notify-plan，不響鈴（防背景反覆開窗）。
  回傳欄位：res["need_plain"]＝{"pointers": [...], "notify": [...], "rang": bool}；res["line"] 追加「待補 plain：」組。
"""
import re

NEED_LINE = "⏳ 待補 plain：子卡這一輪還沒有白話檔，中心不貼原文；已請子卡討論端補 plain，補好後下次彙整自動換成正式單位。"
RAW_RE = re.compile(r"(?:^|/)turns/(?:[^/]+/)*0*\d+(?:-\d+)?-ai\.md$")
PLAIN_SUF = ".plain" + ".md"
LAST = {}   # 中心 ACS 名 → [(acs, turn, uid)]（collect_manual 記，attach 取走）


def is_need(entry):
    """子卡單位（有 hub 欄）、plain 組、path 是 ai 原檔（非白話檔）→ True。中心自己的單位一律 False。"""
    p = str((entry or {}).get("path") or "")
    return bool(entry.get("hub")) and entry.get("group") == "plain" and not p.endswith(PLAIN_SUF) and bool(RAW_RE.search(p))


def units(d, acs, sources, known, item=None):
    """[(turn, 檔)]（hub_collect._turn_sources）→ 子卡單位：白話檔依 item；ai 原檔（該輪沒 plain）→ 一個待補 plain 整輪單位。"""
    import scroll as sc
    out = []
    for n, f in sources:
        rel = sc.rel_of(d, f)
        if not f.name.endswith(PLAIN_SUF):
            uid = sc._uid_of(acs, rel, None)
            if uid not in known:
                out.append({"uid": uid, "item": None, "group": "plain", "path": rel, "acs": acs, "seq": 0, "need_plain": n})
            continue
        for k in sc.file_items(f):   # 認領佔位（ClaimNotUnit，i18 F9）回 []：該輪不成單位，卡上照畫上一份有內容的輪
            uid = sc._uid_of(acs, rel, k)
            if uid in known or (item and (k or "").upper() != item):
                continue
            out.append({"uid": uid, "item": k, "group": "plain", "path": rel, "acs": acs, "seq": 0})
    return out


CLAIM_TS_RE = re.compile(r"plain-claim ccs=\S* ts=(\S+) -->")


def claim_note(acs):
    """i18 F9：子卡最新一輪白話還是 plain-claim 認領佔位（討論端正在補寫）→「⏳ 第 N 輪 plain 補寫中（認領於 hh:mm）」；否則 None。
    佔位不成單位（ClaimNotUnit），卡上照畫上一份有內容的塊；這一行放卷軸目錄該卡「進度」欄，讓你知道新的一輪還在寫。"""
    import scroll_facts as sf
    import session_views as sv
    try:
        d = sv.acs_dir_of(acs)[0]
    except Exception:  # noqa: BLE001 — 解析不到 → 不提示
        return None
    best = None
    for f in (d / "turns").glob("**/*-ai" + PLAIN_SUF) if d else []:
        m = re.match(r"^0*(\d+)", f.name)
        if m and (best is None or int(m.group(1)) > best[0]):
            best = (int(m.group(1)), f)
    if not best:
        return None
    try:
        t = best[1].read_text(encoding="utf-8")
    except OSError:
        return None
    if not sf.claim_placeholder(t):
        return None
    m = CLAIM_TS_RE.search(t)
    hm = m.group(1)[11:16] if m and len(m.group(1)) >= 16 else "?"
    return "⏳ 第 %d 輪 plain 補寫中（認領於 %s）" % (best[0], hm)


def note(center, entries):
    """collect_manual 收到的待補單位記下（同一次彙整累加，去重保序）。"""
    rows = LAST.setdefault(center, [])
    for e in entries:
        if e.get("need_plain") is not None and all(r[2] != e["uid"] for r in rows):
            rows.append((e["acs"], e["need_plain"], e["uid"]))


def _ref(acs):
    import session_views as sv
    try:
        _d, repo, a, _r = sv.acs_dir_of(acs)
    except Exception:  # noqa: BLE001 — 解析不到就用裸 ACS
        return acs
    return "%s:%s" % (repo, a) if repo else a


def _plan(ref):
    import session_views as sv
    try:
        p = sv.notify_plan(ref, to="discuss", wake_reason="中心要求補白話")
    except Exception as e:  # noqa: BLE001 — 計畫失敗不擋彙整
        return {"acs": ref, "result": "錯誤：%s" % e}
    return dict(p, result="計畫（未響鈴）", target_arg=ref)


def _ring(refs):
    import argparse
    import session_views as sv
    ns = argparse.Namespace(config=None, cards=None, to="discuss", from_role=None, live_ccs="", card=None, force=False,
                            reason="中心要求補白話")
    try:
        return sv.notify_run_multi(ns, refs)
    except Exception as e:  # noqa: BLE001 — 響鈴失敗不回滾彙整
        return [{"acs": r, "result": "錯誤：%s" % e} for r in refs]


def attach(res, apply=False, add=None, ring=None, plan=None):
    """hub() 結果 → 加 need_plain 回報與補鈴（見模組說明）。→ res 原樣（dict 才加）。"""
    if not isinstance(res, dict):
        return res
    rows = LAST.pop(res.get("center") or "", None) or []
    if not rows:
        return res
    refs = list(dict.fromkeys(_ref(a) for a, _n, _u in rows))
    rang = bool(apply and add) and res.get("mode") not in ("deferred", "rejected")
    notify = (ring or _ring)(refs) if rang else [(plan or _plan)(r) for r in refs]
    ptrs = ["%s | %s" % (a, n) for a, n, _u in rows]
    res["need_plain"] = {"pointers": ptrs, "notify": notify, "rang": rang,
                         "note": "子卡該輪沒有 plain：卷軸只放待補指標；notify.result=待送鈴 → 模型 SendMessage(send_to, message) 後跑 record_cmd"}
    res["line"] = "\n\n".join(x for x in (res.get("line"), "\n".join(["待補 plain："] + ptrs)) if x)
    return res


def one_line(entry):
    """渲染層單行（scroll_model.render_body）：待補 plain → NEED_LINE；對話直出（free=chat）未置頂 → FREE_CHAT_LINE；其餘 None（照常畫本文）。"""
    if is_need(entry):
        return NEED_LINE
    if entry.get("free") == "chat" and not entry.get("fresh_pin"):   # FreshChatPin（hub_fresh_chat）：置頂期內畫全文
        return __import__("hub_kinds").FREE_CHAT_LINE
    return None


def chat_body(entry, ledger_dir, render_unit, src_file, uid_turn):
    """render_body 的單行／對話直出分支 → 本文｜None（照常畫）。FreeChatTitle（261119，使用者：對話直出的 item block 也要完整呈現 item pointer 與 item title）：
    對話直出塊（free=chat、uid 沒有 item）＝item 標題行（hub_kinds.chat_title_line，type 名見 FREE_CHAT_TYPE）＋（一行指標｜置頂期全文）；
    item pointer＝卷軸標頭 `acs｜turn`（uid 無 item，標頭解析靠 uid，不動），item 編號落在標題行 F{turn}.1。其餘單行（待補 plain）照舊。"""
    one = one_line(entry)
    if entry.get("free") != "chat" or entry.get("item"):
        return None if not one else one + "\n"
    hk = __import__("hub_kinds")
    try:
        src = src_file(entry, ledger_dir).read_text(encoding="utf-8")
    except OSError:
        src = ""
    title = hk.chat_title_line(uid_turn(entry), src)
    if one:
        return title + "\n\n" + one + "\n"
    body = render_unit(entry, ledger_dir)
    return body if body.lstrip().startswith("## ") else title + "\n\n" + body.lstrip("\n")
