#!/usr/bin/env python3
"""scroll_named_confirm.py — NamedConfirm（使用者裁決 D5595.1）。

使用者回饋→ 點名未改＝已閱不變；
一次點名（編號、範圍、貼編號、貼 plain 路徑都算）的塊數 > NAMED_MAX 且其中有沒改字的 → 整批不送、不清，回 result=confirm＋清單；
使用者確認後同一指令加 --expect {n} 才送。AI 代按已閱（scroll_ledger_ops.seen）用同一個上限、同一份清單紀錄。
ListedFirst（i47）：--expect 只認「先列過的那份清單」——塊數要等於 last_confirm.n，而且這次點名的每一塊都在那份清單裡；
沒列過、數字對不上、清單後又多出別的塊 → 重新列清單，不送。程式只能擋「沒列就送」，使用者有沒有真的回覆仍靠 /session-reply 的規定。
全部都改過、只標閱／可、或刪掉的塊，是使用者逐塊表態，不必再問。"""
NAMED_MAX = 5


def named_units(plan):
    """這次點名而且會被處理的單位 uid（依送出計畫的順序，不重複）。"""
    ents = list(plan.get("reply_entries") or []) + list(plan.get("ack_entries") or [])
    ents += list(plan.get("ask_entries") or []) + list(plan.get("waiting_entries") or []) + list(plan.get("hide") or [])
    return list(dict.fromkeys([e["uid"] for e in ents] + list(plan.get("snooze") or {})))


def listed(data, units, expect):
    """這批塊是否已先列過清單，而且帶來的塊數就是那份清單的塊數。"""
    last = (data or {}).get("last_confirm") or {}
    return expect is not None and expect == last.get("n") and set(units) <= set(last.get("units") or [])


def remember(data, units):
    """記下剛列給使用者看的清單；同時讓收工閘與直答入口不再催同一則 /session-reply。"""
    data["last_confirm"] = {"ts": __import__("scroll_model").now_iso(), "n": len(units), "units": list(units)}


def need(plan, expect=None, data=None):
    """→ {n, units, untouched}｜None（不必確認）。expect＝使用者核對過的塊數，要對得上 data 裡先列過的清單。"""
    if plan.get("only") is None or plan.get("result") not in ("reply", "silent"):
        return None
    left = set(plan.get("untouched") or []) & set(plan.get("ack") or [])
    units = named_units(plan)
    if not left or len(units) <= NAMED_MAX or listed(data, units, expect):
        return None
    return {"n": len(units), "units": units, "untouched": [u for u in units if u in left]}


def hold(plan, expect, tdir, data, apply):
    """要確認 → 回傳給呼叫端的結果（不寫 writer、不清卷軸）；否則 None。"""
    hit = need(plan, expect, data)
    if hit is None:
        return None
    import scroll_model as _m
    import scroll_store as _store
    if apply:
        remember(data, hit["units"])
        __import__("scroll_extract")._persist(tdir, data)   # StoreGate：共用既有存檔點，不新增呼叫
        _store.write_log(tdir, "held", "consume", why="named_confirm", n=hit["n"], untouched=len(hit["untouched"]))
    return {"result": "confirm", "apply": False, "scroll": _m.rel_of(tdir, _store.md_path(tdir)), "n": hit["n"], "untouched": hit["untouched"],
            "reply": plan.get("reply") or [], "ack": plan.get("ack") or [], "ask": plan.get("ask") or [],
            "note": ("" if expect is None else "--expect %d 對不上先列過的清單（沒列過、塊數不同，或多了別的塊），這是重新列的清單。" % expect) +
                    "一次點名 %d 塊，其中 %d 塊沒改字：整批還沒送，點名的塊都還在。把 untouched 清單列給使用者，"
                    "他確認都看過後，同一指令加 --expect %d 再送（原話用 --chat-file 帶原本那則）；AI 不可自己確認"
                    % (hit["n"], len(hit["untouched"]), hit["n"])}
