#!/usr/bin/env python3
"""scroll_consume_cli.py — `scroll consume` 的命令列段（自 scroll.py 拆出）：參數 → 送出 → 收尾輸出。

規則：中心已改用首頁檔（hub_feed_live）→ 整段改送首頁；其餘照舊卷軸。判定與寫入在 scroll_reply，本檔不判。
"""
import contextlib
import os
import re
from pathlib import Path

import scroll as sc
from paste_unwrap import unpaste
import scroll_queue as sq


def run(a, acs_dir):
    import hub_feed_live as lv
    hub = lv.center_live(acs_dir)
    if a.only and not hub:   # OnlyRemoved
        return sc.sv._emit({"result": "removed", "note": "--only 已廢除，改寫成位置參數：/session-reply {acs} %s"
                         % " ".join(a.only)})
    paste = None
    if a.paste:
        pf = Path(a.paste) if os.path.isabs(a.paste) else (acs_dir / a.paste if (acs_dir / a.paste).exists() else Path(a.paste))
        try:
            paste = pf.read_text(encoding="utf-8")
        except OSError:
            if not hub:
                raise   # 首頁模式讀不到就當沒對到指標，照樣走下面的整頁送出判定
    if hub:
        if paste is not None:
            out = _home_paste(acs_dir, paste)
            if out:
                return sc.sv._emit(out)
        only = [""] if a.paste or a.only else a.sel or ()
        return sc.sv._emit(lv.reply_all(acs_dir, hub, a.role, bool(a.apply or a.fast or a.auto), only, a.rings))
    chat_text = None
    if a.chat_file:
        cf = Path(a.chat_file) if os.path.isabs(a.chat_file) else (acs_dir / a.chat_file if (acs_dir / a.chat_file).exists() else Path(a.chat_file))
        chat_text = cf.read_text(encoding="utf-8")
    elif not a.paste:   # ChatAuto（原話打在對話框、consume 沒帶 --chat-file，writer 只剩「原話見上」）
        cf = sc.chat_auto(acs_dir)
        if cf is not None:
            chat_text = cf.read_text(encoding="utf-8")
    bad = [x for x in (a.supplement or []) if sc.POINTER_RE.search(x)]
    said = re.sub(r"\A\s*/session-reply\b[^\n]*", "", unpaste(chat_text)).strip()
    if bad and not said:   # PointerGuard：補充行指向「原話見上」卻沒有原話可併 → 拒送，免得轉出去只剩指標
        return sc.sv._emit({"result": "拒絕", "why": "pointer_without_chat", "supplement": bad,
                         "note": "補充行寫「原話見上」類指標，但本輪沒有對話框原話可併入：請加 --chat-file {本輪 user turn}，或把原話寫進補充行"})
    sel = a.sel
    if paste is None:   # SelAsk：參數帶 plain 路徑／裸編號（可前後「?」）＝PasteReply；附註仍走 --chat-file
        paste, sel = sc.sel_paste(a.sel)
        sel_ask = paste is not None
    else:
        sel_ask = False
    args = (acs_dir, a.apply or a.fast, a.role, a.to_develop, a.verbatim_all, a.ccs, a.supplement, sel or None, paste)
    one = (a.apply or a.fast or a.auto) and sc.hub_cap(acs_dir) is not None
    kw = dict(brief=a.brief, chat_text=chat_text, paste_from_sel=sel_ask, fast=a.fast, relay=bool(one), seen_quote=a.seen_quote, expect=a.expect)
    with sc.user_act(), (__import__("scroll_moment").moment(acs_dir, "reply") if one else contextlib.nullcontext()):   # WriteMoment reply：只剪已送（真寫盤）；轉送／重排／響鈴交背景 relay（ReplyRelay 261113）
        r = sc.consume(*args, **kw)
        if a.auto and not a.apply and not a.fast and sc.auto_safe(r):
            r = sc.consume(acs_dir, True, *args[2:], **kw)
            r["auto_applied"] = bool(r.get("apply"))
    if a.apply or r.get("apply"):
        r = sq.after_cli("consume", a.acs, __import__("scroll_relay").after_reply(r, acs_dir, a.no_notify, a.apply or a.fast), {}, acs_dir)
    return sc.sv._emit(r)


def _home_paste(acs_dir, paste):
    """首頁沒有舊卷軸單位可清除，回傳已確認的 T4 項目或輪次供討論端讀取。"""
    refs, lead = sc.paste_parse(paste, acs_dir.name, acs_dir.parent)
    items, turns, missed = [], [], []
    for r in refs:
        acs, number, _, ptr, body, ask, _ = r[:7]
        if len(r) > 7:
            items.append(dict(r[7], reply=body, ask=ask))
        elif number is not None and sc._PASTE_T4_RE.fullmatch(ptr):
            target = sc.sv.pointer_target(acs_dir.parent, acs, "第 %d 輪" % number)
            if target:
                turns.append({"acs": acs, "turn": number, "path": target, "reply": body, "ask": ask})
            else:
                missed.append(ptr)
        else:
            missed.append(ptr)
    if items or turns:
        out = {"result": "paste_item" if items else "paste_turn", "apply": False,
               "lead": lead, "paste_unmatched": missed}
        if items:
            out["paste_items"] = items
        if turns:
            out["paste_turns"] = turns
        return out
    return None
