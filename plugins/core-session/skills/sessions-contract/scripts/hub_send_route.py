#!/usr/bin/env python3
"""hub_send_route.py — 中心送出後回覆路由（子卡單位轉回子 ACS）、子卷軸清除、PointerStatus（I44 P4 自 scroll_hub.py 逐字搬出）。"""
import argparse
import contextlib
import hashlib
import datetime
import json
import os
import re
import unicodedata
import time
from pathlib import Path

import scroll as sc
import scroll_home
import scroll_state as _st  # I45 狀態帳讀寫入口
import scroll_store as _store
import session_views as sv
import hub_collect as _hc  # noqa: E402
import hub_layout as _hl  # noqa: E402
import hub_seen as _hs  # noqa: E402


# ---------------------------------------------------------------- 回覆路由（scroll.consume 呼叫）

def drop_child(acs, uids, apply=False):
    """子卷軸清掉已在中心送出的單位（同 SentOut：推進 consumed_seq、不留內容）；子卷軸上改了未送的單位 Preserve 不清。
    子卷軸擴充編輯中 → 延後（回 deferred，中心下次 hub 再補清）。"""
    d = _hc._child_dir("", acs)
    if d is None:
        return {"acs": acs, "result": "missing", "removed": 0}
    with sc.scroll_lock(d, apply):
        try:
            scroll_home.home(d, write=apply)
        except scroll_home.HomeMissing as e:   # 這張卡的中心副本不見了：只延後這張，不拖垮整個中心重排
            return {"acs": acs, "result": "deferred", "why": str(e), "removed": 0, "deferred": list(uids)}
        data = sc.load(d)
        text = sc.read_md(d)
        hit = [e for e in data["entries"] if e["uid"] in set(uids)]
        edited = set()
        if (text or "").strip():
            _p, units = sc.edited_units(d, data, text)
            edited = {u for u, v in units.items() if v[2]}
        drops = [e for e in hit if e["uid"] not in edited]
        res = {"acs": acs, "result": "ok", "removed": len(drops), "preserved": [e["uid"] for e in hit if e["uid"] in edited]}
        if not drops:
            return res
        why = sc.hold(d, data) if apply else None
        if why:   # 子卷軸擴充編輯中／QuietGuard 安靜期 → 延後（中心 routed_pending，下次 hub 補清）
            res.update(result="deferred", why=why, removed=0, deferred=[e["uid"] for e in drops])
            return res
        pr = sc.prune_apply(d, data, text, {"drops": drops, "pending_decided": []}, apply)
        if pr.get("mode") == "conflict":   # 正本已清（不復活：GhostGuard），閱讀面殘標頭待下次重寫
            res["md"] = "conflict"
        if apply:
            sc.save(d, data)
        return res


def _card_of(acs):
    try:
        return sv.find_card_by_acs(sv.cards_data(argparse.Namespace(cards=None)), acs)[1] or acs
    except Exception:  # noqa: BLE001 — 卡名只供顯示
        return acs


def kid_acs(e):
    """單位歸屬子卡：子卡卷軸單位（entry.hub）→ 其 acs；中心收到的子卡回報副本（turns/discuss/NNN-writer-callback-{子 acs}）
    → 該子 acs（CopyRouteLaw，副本回覆原本留在中心、子卡收不到）；中心自己的單位 → None。"""
    if e.get("hub"):
        return e.get("acs")
    return _hl.callback_acs(e) or transcribed_acs(e)


def transcribed_acs(e):
    """SrcPointerLaw（i28 S9，A2 報告 R1）：v2 中心轉寫單位（中心 plain 的 item 帶 `<!-- src: 子卡 | 輪 | item -->`）→ 來源子卡 acs，
    回覆／提問／已閱與回報副本同樣轉回子卡（CopyRouteLaw／AskRouteLaw）；中心自己的、無 item 整輪、待批、子卡已不存在 → None。"""
    if not e.get("item") or e.get("group") == "待批" or not e.get("acs"):
        return None
    d = _hc._child_dir("", e["acs"])
    if d is None:
        return None
    try:
        import scroll_src
        src = scroll_src.item_src(e, d)
    except Exception:  # noqa: BLE001 — 讀不到來源＝留中心
        return None
    if not src or src[0] == e["acs"] or _hc._child_dir("", src[0]) is None:
        return None
    return src[0]


def _head_prefix(e):
    h = sc._block_head(e)
    return h[:-1] if e.get("item") else h   # item 標頭帶 #L 行錨時 ) 前多一段 → 比到路徑為止


def split_plan(plan):
    """consume 計畫 → (中心計畫, {子 acs: 子計畫})：子卡單位與中心收到的子卡回報副本依來源子卡分組（CopyRouteLaw）；
    子卡單位的「？提問」一併轉給該子卡回答（AskRouteLaw，002/D 留中心沒人答），單位仍留中心卷軸等答；
    中心計畫只留中心自己的區塊與提問。"""
    ask_all = list(plan.get("ask_entries") or [])
    kids = {}

    def kid(acs, e):
        card = (e.get("hub") or {}).get("card")
        return kids.setdefault(acs, {"reply": [], "ack": [], "ask": [], "card": card or _card_of(acs)})
    for e in plan["reply_entries"] + plan["ack_entries"]:
        a = kid_acs(e)
        if a:
            kid(a, e)["reply" if e in plan["reply_entries"] else "ack"].append(e)
    for e in ask_all:
        a = kid_acs(e)
        if a:
            kid(a, e)["ask"].append(e)
    if not kids:
        return plan, {}
    ask_b = list(plan.get("ask_blocks") or ())

    def ask_blocks_of(es):
        pre = [_head_prefix(e) for e in es]
        return [b for b in plan["blocks"] if b in ask_b and any(b.startswith(x) for x in pre)]
    kid_ask = set(b for g in kids.values() for b in ask_blocks_of(g["ask"]))
    blocks = []
    if (plan.get("lead_block") or (plan.get("preface") and not plan.get("only"))) and plan["blocks"]:
        blocks.append(plan["blocks"][0])   # 總回覆（首單位前文字／PasteReply 首個路徑前的字）留在中心
    blocks += [b for b in plan["blocks"] if b.startswith("（對話框原話）") and b not in blocks]   # ChatKeep（261110 I43，1259→1260）：對話框原話恆留中心 writer，不因子卡分流被丟
    blocks += ["%s\n\n%s" % (sc._block_head(e), plan["bodies"][e["uid"]]) for e in plan["reply_entries"]
               if not kid_acs(e) and e["uid"] in plan["bodies"]]
    blocks += [b for b in plan["blocks"] if b in ask_b and b not in kid_ask]   # AskMark：中心自己的提問由 hub 討論端回答
    center = dict(plan, blocks=blocks, ack_entries=[e for e in plan["ack_entries"] if not kid_acs(e)],
                  ask_entries=[e for e in ask_all if not kid_acs(e)],
                  deleted_entries=[e for e in plan.get("deleted_entries") or [] if not kid_acs(e)],
                  superseded_entries=[e for e in plan.get("superseded_entries") or [] if not kid_acs(e)])
    if center["result"] == "reply" and not blocks:
        center["result"] = "silent"
    child = {}
    for acs, g in kids.items():
        cb = ["%s\n\n%s" % (sc._block_head(e), plan["bodies"][e["uid"]]) for e in g["reply"] if e["uid"] in plan["bodies"]]
        cb += ask_blocks_of(g["ask"])
        child[acs] = {"result": "reply" if cb else "silent", "card": g["card"], "blocks": cb,
                      "reply_entries": g["reply"], "ack_entries": g["ack"], "ask_entries": g["ask"], "carried": [],
                      "deleted_entries": [e for e in plan.get("deleted_entries") or [] if kid_acs(e) == acs],
                      "superseded_entries": [e for e in plan.get("superseded_entries") or [] if kid_acs(e) == acs],
                      "only": plan.get("only"), "pending_left": [],
                      "broken": [e for e in plan.get("broken") or [] if kid_acs(e) == acs],
                      "ack_upto": None, "ack_cmd": [], "ack_beyond": [], "ack_cmd_lines": []}
    return center, child


def route(child_plans, apply=False, ccs=None, inbox=True, hub=None):
    """子計畫 → 各子 ACS 寫 writer turn（有回覆才寫；只閱＝靜默同意不打擾）＋清子卷軸單位。
    hub＝送出的中心 ACS 名 → 每筆 writer turn 一併 callbacks.register（來源＝中心，同 session-send）。
    每張子卡的本體＝scroll_relay.route_one（中心 CLI 送出改走背景 relay，ReplyRelay 261113）。
    → ([routed], 中心對照行[], {子 acs: 延後清的 uid}（呼叫端併入中心 data.hub.routed_pending）)"""
    import scroll_relay
    routed, lines, pend = [], [], {}
    for acs, p in child_plans.items():
        row, ls, dpend = scroll_relay.route_one(acs, p, apply, ccs, inbox, hub)
        routed.append(row)
        lines += ls
        if dpend:
            pend[acs] = dpend
    return routed, lines, pend


# ---------------------------------------------------------------- PointerStatus（261109 個人中心交辦 289）
# 使用者回饋。查證：指標格式與卷軸標頭一致（SrcUid），但回報的 turn
# 常不在卷軸上——中心自己的轉交／對話直出輪被藏成「純對照行」、行數上限省略、或你正在編輯卷軸時新回報還沒接上。
# → 回報指標前逐一定位，不在卷軸上的附一句原因，不再丟一個搜不到的指標。
HIDE_LEDGER = Path(__file__).resolve().parent.parent / "references" / "scroll-hide-ledger.json"   # HideLedger（交辦 360／361）：隱藏規則帳（≤12 條 when→then）
HIDE_CASES = HIDE_LEDGER.with_name("scroll-hide-cases.ndjson")   # 261129 KindLaw：原 63 條逐字搬入的案例流水帳（v.cid＝舊 id）


def hide_cases():
    """案例流水帳 → [v]（同 cid 取最後一列 add／obs；undo／expire 目標與 retired 略過；順序＝首次出現）；檔不在 → None。"""
    try:
        lines = HIDE_CASES.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    rows = []
    for ln in lines:
        try:
            rows.append(json.loads(ln))
        except ValueError:
            continue
    dead = {r.get("target") for r in rows if r.get("op") in ("undo", "expire")}
    cur = {}
    for r in rows:
        v = r.get("v") or {}
        if r.get("id") not in dead and r.get("op") in ("add", "obs") and v.get("cid"):
            cur[str(v["cid"])] = v
    return [v for v in cur.values() if not v.get("retired")]


def hide_why():
    """帳本 → {hub_dup 標籤: 白話原因}（逐字取自案例流水帳；流水帳不在 → 退回帳本舊式列）；都讀不到 → {}（指標回報退回「藏起來（標籤）」）。"""
    rows = hide_cases()
    if rows is None:
        try:
            rows = json.loads(HIDE_LEDGER.read_text(encoding="utf-8")).get("rules") or []
        except (OSError, ValueError):
            return {}
    return {r["tag"]: r["why"] for r in rows if r.get("tag") and r.get("why")}


_HIDE_WHY = hide_why()


def pointer_status(center_dir, pointer):
    """指標 `{acs} | {turn}[ | {item}]` → {pointer, shown, line?, why?}；line＝SCROLL.md 中該塊標頭行號（1 起算）。"""
    uid = sv.pointer_uid(pointer)
    parts = uid.split("/")
    if len(parts) < 2:
        return {"pointer": pointer, "shown": False, "why": "不是卷軸指標"}
    def hit(u):
        if not u:
            return False
        q = u.split("/")
        if q[0] != parts[0] or len(q) < 2:
            return False
        try:
            if int(q[1]) != int(parts[1]):
                return False
        except ValueError:
            if q[1] != parts[1]:
                return False
        return len(parts) < 3 or (len(q) > 2 and q[2].upper() == parts[2].upper())
    data = sc.load(center_dir)
    ents = [e for e in data.get("entries") or [] if any(map(hit, (e["uid"], e.get("alias"), sc.disp_uid(e))))]   # 畫面指標（OneIdLaw）也走同一索引
    md = sc.read_md(center_dir) or ""
    if ents:
        shown = [e for e in ents if e.get("rendered") and _st.visible(e)]
        if shown:
            heads = {sv.uid_pointer(e.get("alias") or e["uid"]) for e in shown}
            for i, l in enumerate(md.splitlines(), 1):
                if any(l.lstrip().startswith("[" + h + c) for h in heads for c in ("]", " |", "（")):   # SrcFromLabel：標頭可帶「（來自 …）」
                    return {"pointer": pointer, "shown": True, "line": i}
        e = ents[0]
        tag, om = _st.hide_tag(e), _st.omit_kind(e)
        if tag:
            return {"pointer": pointer, "shown": False, "why": _HIDE_WHY.get(tag, "藏起來（%s）" % tag)}
        if om in ("budget", "cap"):
            return {"pointer": pointer, "shown": False, "why": "超過 5000 行上限暫未顯示；要看請展開"}
        if om == "missing":
            return {"pointer": pointer, "shown": False, "why": "來源檔找不到（卡已搬走或刪檔），不畫佔位塊"}
        if om == "stale":
            return {"pointer": pointer, "shown": False, "why": "過時（同卡已有更新的輪次取代、或超過 24 小時／已結案）；要看請展開"}
        if om == "toc":
            return {"pointer": pointer, "shown": False, "why": "待批，列在卷軸最上面的卡片表"}
        if _st.is_deleted(e):
            return {"pointer": pointer, "shown": False, "why": "你已整塊刪掉（算已閱讀）"}
        return {"pointer": pointer, "shown": False, "why": "還沒接上卷軸（你正在編輯，送出或停手後出現）"}
    sent, _ = _hs._read_sent(center_dir)
    if any(hit(u) for u in sent):
        return {"pointer": pointer, "shown": False, "why": "你已送出過（已閱讀／已回覆）"}
    return {"pointer": pointer, "shown": False, "why": "還沒接上卷軸（剛寫好，下一次彙整出現）"}
