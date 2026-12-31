"""貼指標送出：把對話框貼的路徑／指標對到卷軸單位或 TASKLIST 項目（自 scroll_reply 拆出）。"""
import re

import scroll_ingest as _in
import scroll_model as _m
import scroll_plan as _pl


def paste_pick(paste, data, tdir, only, apply):
    """PasteReply 選取（自 consume 抽出，I44 P4）：貼路徑＝點名該 turn；→ (提早回傳的結果或 None, only, chat, paste_sel, paste_miss, task_items)。"""
    chat, paste_sel, paste_miss = None, None, []
    if paste is None:
        return None, only, chat, paste_sel, paste_miss, []
    refs, lead = _in.paste_parse(paste, data.get("acs") or tdir.name, tdir.parent)
    if not refs:
        return {"result": "paste_none", "apply": bool(apply), "note": "對話框沒有行首 plain 路徑：照一般對話處理"}, only, chat, paste_sel, paste_miss, []
    task_items = []
    paste_sel, by_uid, ask_uids, ask_by_uid, ask_bare = [], {}, set(), {}, []
    for r in refs:
        item = r[7] if len(r) > 7 else None
        if item is not None:
            # 只用 TASKLIST 已有的精確卷軸來源；首頁項目可能根本沒有舊卷軸單位。
            src = re.fullmatch(r"(\d{6}-[\w-]+)/(\d+)/([SDTQRNIW]\d*)", str(item["src"] or ""))
            tok = [src[1], "%d/%s" % (int(src[2]), src[3])] if src else []
        else:
            tok = _in.paste_selectors([r])
        if not tok:
            if item is not None:
                task_items.append(dict(item, reply=r[4], ask=r[5]))
            else:
                paste_miss, lead = paste_miss + [r[3]], _pl.miss_words(lead, r[3], r[4])
            continue
        ids, miss, _sg = __import__("scroll_resolve").resolve_sel(tok, data, tdir)
        hit = sorted([e for e in data["entries"] if _m.uid_match(e["uid"], ids) and e.get("group") != "待批"],
                     key=lambda x: x["seq"])
        if miss or not hit:
            if item is not None:
                task_items.append(dict(item, reply=r[4], ask=r[5]))
                continue
            paste_miss, lead = paste_miss + [r[3]], _pl.miss_words(lead, r[3], r[4])
            continue
        paste_sel += tok
        if r[5]:   # AskMark：貼路徑加「？」＝提問
            ask_uids |= {e["uid"] for e in hit}
            if r[4]:
                ask_by_uid[hit[0]["uid"]] = (ask_by_uid.get(hit[0]["uid"], "") + "\n\n" + r[4]).strip()
            else:
                ask_bare.append(hit[0]["uid"])
        elif r[4]:
            by_uid[hit[0]["uid"]] = (by_uid.get(hit[0]["uid"], "") + "\n\n" + r[4]).strip()
    if not paste_sel:
        if task_items:
            return {"result": "paste_item", "apply": False, "paste_items": task_items, "lead": lead,
                    "paste_unmatched": paste_miss}, only, chat, paste_sel, paste_miss, task_items
        return {"result": "paste_no_unit", "apply": bool(apply), "paste_unmatched": paste_miss,
                "note": "貼的 plain 在卷軸已無單位（已送出／不屬本卷軸）：照一般對話處理，不轉送"}, only, chat, paste_sel, paste_miss, task_items
    only = (only or []) + paste_sel
    chat = {"lead": lead, "by_uid": by_uid, "ask_uids": ask_uids, "ask_by_uid": ask_by_uid, "ask_bare": ask_bare}
    return None, only, chat, paste_sel, paste_miss, task_items


def paste_view(paste, sel, miss, items):
    """consume 結果的貼指標欄位；不是貼指標送出 → 空。"""
    if paste is None:
        return {}
    return dict({"paste": sel, "paste_unmatched": miss}, **({"paste_items": items} if items else {}))
