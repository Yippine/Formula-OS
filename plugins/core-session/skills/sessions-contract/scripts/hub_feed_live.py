#!/usr/bin/env python3
"""hub_feed_live.py — 中心有沒有改用首頁檔（i72 開關；其他檔要知道一律問這裡）。

定義：中心設定 scroll.home.live＝true → 你看的是 SCROLL-HOME.md；舊卷軸 SCROLL.md 停寫、只留一行指路，SCROLL.json 照記。
規則：預設關；設定讀不懂＝關（照舊卷軸走）；設定以中心目錄自己的 .ai-core 為準，副本不會讀到正式設定；
  切過去、切回來之前，兩邊的檔有你還沒送出的字就不切；開著時你寫在舊卷軸的字，送出時會提醒；關掉＝回到舊卷軸，由正本重產。
架構：center_live 給舊引擎（scroll_home.when_frozen 的 live 參數、scroll CLI）；card_live 給白話認領；sent 記送出紀錄（h3 與 discuss-reply 認它）；switch 是唯一切換入口。
流程：switch on＝查未送的字 → 產首頁 → 舊卷軸換成指路行 → 開設定；中途失敗設定仍是關。test=tests/test_hub_feed_live.py
"""
import contextlib
import json
import re
from pathlib import Path

POINT = "# 這份卷軸已改成首頁檔\n\n請看同一個資料夾的 [SCROLL-HOME.md](SCROLL-HOME.md)；回覆也寫在那裡，寫完下 `/session-reply`。\n"
ARG_RE = re.compile(r"\A\s*/session-reply\b[ \t]*(?:(?:home|find|[\w.-]*:?\d{6}-[a-z0-9-]+)(?=\s|\Z)[ \t]*)*", re.I)


def _hubs(root):
    from sv_config import PP

    for h in sorted(PP.hub_identities(root), key=lambda h: h.hub):
        if h.acs and h.settings and (not h.system or h.formal):
            yield h.hub, h.acs, h.settings


def profile(root, hub):
    """從這個中心的資料根目錄讀設定，保留 HUB.json 的相容讀法。"""
    from sv_config import PP
    try:
        d = PP.read_hub_settings(root, hub)
    except Exception:  # noqa: BLE001 — 讀不懂＝關
        return {}
    return d if isinstance(d, dict) else {}


def _on(d):
    from sv_config import scroll_pref

    return scroll_pref(None, "home.live", profile=d) is True


def center_live(acs_dir):
    """這個目錄是已改用首頁的中心 → 中心名｜None。"""
    p = Path(acs_dir)
    from sv_config import PP

    if p.parent.name != "sessions":
        return None
    h = PP.hub_by_acs(p.parent.parent, p.name)
    if h and not h.archived and (not h.system or h.formal) and _on(h.settings):
        return h.hub
    return None


def card_live(acs_dir, home=None):
    """這張卡（或中心自己）歸已改用首頁的中心看 → 中心名｜None。"""
    root, me = Path(home or Path.home() / ".ai-core"), Path(acs_dir).resolve()
    for h, a, d in _hubs(root):
        if not _on(d):
            continue
        if (root / "sessions" / a).resolve() == me:
            return h
        import hub_feed_src as src
        if any(Path(c["dir"]).resolve() == me for c in src.taken(h)):
            return h
    return None


def item_plain(acs_dir, home=None):
    """這張卡在首頁上缺白話的項目（討論端逐項補 item.plain）。"""
    import hub_feed_auto
    import sv_intake
    tl = sv_intake.tasklist_open(Path(acs_dir))
    return hub_feed_auto.missing(acs_dir, tl["path"], home) if tl else []


def quiet(acs_dir, home=None, *, hub=None):
    """首頁白話是否已齊：已改用首頁，且確定沒有缺白話的項目。查不出來（讀不到清單、首頁帳不全）＝照響；沒綁 task＝沒有項目可缺。
    只判缺口，其餘例行鈴理由由 routine_bell.decide 檢查。"""
    try:
        hub = hub or card_live(acs_dir, home)
        if not hub or item_plain(acs_dir, home):
            return False
        import hub_feed_auto
        import sv_intake
        if not sv_intake._task_of(Path(acs_dir)):
            return True
        tl = sv_intake.tasklist_open(Path(acs_dir))
        return bool(tl) and any(h == hub for h, _ in hub_feed_auto.centers(tl["path"], home))
    except Exception:  # noqa: BLE001
        return False


def claim_mode(acs_dir):
    """白話認領用 → (中心名｜None, 整批免白話的原因｜None)。"""
    try:
        hub = card_live(acs_dir)
    except Exception:  # noqa: BLE001 — 首頁狀態查不到，沿用舊卷軸流程
        hub = None
    return hub, "首頁" if hub else None


def claim_extra(acs_dir, hub):
    """認領結果要多帶的欄：已改用首頁時附上該補白話的項目。"""
    if not hub:
        return {}
    rows = item_plain(acs_dir)
    return {"home": hub, "item_plain": rows, "note": "中心已改用首頁檔，不寫逐輪白話；%s" % (
        "item_plain 逐項補：tasklist_io.py {task} plain {id} 鍵=…（鍵照該項 keys）" if rows else "這張卡沒有缺白話的項目")}


def sent(center, ok):
    """首頁／搜尋頁送出後留紀錄：收工檢查與直答入口認的是這兩筆。"""
    import scroll_model as m
    import scroll_store as store
    store.write_log(center, "write" if ok else "refused", "consume", why="home")
    if ok:
        with store.scroll_lock(center, True):
            data = store.load(center)
            data["last_consume"] = {"ts": m.now_iso(), "turns": [], "result": "home", "only": None}
            store.save(center, data)


def live_centers(center):
    return {h: a for h, a, d in _hubs(center.parents[1]) if a and Path(a).name == a and a != ".." and _on(d)}


def split_prompt(prompt, live):
    """只吃首行開頭連續的合法篩選字，第一個其他字起都是附言。"""
    from paste_unwrap import unpaste
    allowed = {"home", "find", *live, *live.values()}
    text = re.sub(r"\A[ \t]*/session-reply(?=\s|\Z)[ \t]*", "", unpaste(prompt), count=1)
    filters = []
    while (word := re.match(r"(\S+)[ \t]*", text)) and word[1] in allowed:
        filters.append(word[1])
        text = text[word.end():]
    return filters, text.strip()


def reply_all(center, hub, role, apply, only=(), rings="now"):
    """先核對整批篩選字，再逐檔上鎖送出，最後一次響鈴。對話與舊卷軸只看本窗。
    rings：now＝送完就響｜later＝只列 ring_todo（掛鉤用，不在時限內停窗或叫回）｜only＝不送字，只響欠的。"""
    import hub_feed as hf
    if role != "discuss":
        return {"result": "error", "why": "首頁只由中心討論端送出"}
    center = Path(center)
    live = live_centers(center)
    names = set(only) & hf.FILES.keys()
    hubs = set(only) - names
    if live.get(hub) != center.name or hubs - live.keys() - set(live.values()):
        if apply:
            sent(center, False)
        return {"result": "refused", "why": "home_live", "apply": False,
                "note": "只接受 home、find、中心名或中心 ACS。舊卷軸編號與貼上點名不適用。"}
    files, untouched = [], []
    out = dict(apply=apply, files=files, untouched=untouched, rings=[])
    if rings == "only":
        _ring(out, center, live, apply, rings)
        return dict(out, result="error" if "ring_error" in out else "ok")
    logs = {center: True}
    if stray := _stray(center):
        out["old_scroll"] = stray
    for h, acs in live.items():
        if hubs and h not in hubs and acs not in hubs:
            continue
        directory = center.parent / acs
        if acs in hubs:
            logs[directory] = True
        home_changed = False
        for name, filename in hf.FILES.items():
            if names and name not in names:
                continue
            row = {"hub": h, "file": filename}
            try:
                res = _reply_file(directory, h, name, apply, not home_changed)
            except Exception as e:  # 單檔失敗仍送下一檔
                res = {"result": "error", "why": str(e)}
            if res["result"] == "unchanged":
                untouched.append(row)
                continue
            row.update(res)
            files.append(row)
            home_changed |= name == "home"
            logs[directory] = logs.get(directory, False) or row["result"] == "ok"
    if chat := chat_left(center, live):   # 放在送檔後：先讓頁面換新；仍在 sent 之前
        out["chat"] = chat
    _ring(out, center, live, apply, rings)
    states = [_status(row) for row in files] + ["error"] * ("ring_error" in out)
    if not states:
        out.update(result="unchanged", note="所選首頁與搜尋檔沒有新字。")
    else:
        out["result"] = states[0] if len(set(states)) == 1 else "partial"
    if apply:
        for directory, ok in logs.items():
            try:
                sent(directory, ok)
            except Exception as e:
                out.setdefault("log_error", {})[directory.name] = str(e)
    return out


def _ring(out, center, live, apply, how):
    """欠的鈴記在各中心底稿，上次中斷沒響到的也在這裡一起補。"""
    import hub_feed as hf
    if not apply:
        return
    centers = [center.parent / acs for acs in live.values()]
    try:
        if how == "later":
            todo = list(dict.fromkeys(a for _c, _n, owed in hf.owed_rings(centers) for a in owed))
            if todo:
                out["ring_todo"] = todo
        else:
            out["rings"] = hf.ring_owed(centers)
    except Exception as e:  # noqa: BLE001 — 字已送到；鈴還記在帳上，下次再響
        out["ring_error"] = str(e)


def _reply_file(directory, hub, name, apply, refresh_home):
    """先略過未改的檔，等到鎖後由 run 再核對一次。"""
    import hub_feed as hf
    text = hf.read(directory, name)
    if text is None or not hf._edited(hf.book(directory, name), text):
        return {"result": "unchanged"}
    row = hf.run(directory, hub, "reply", [name], apply, batch=True)
    if not apply or row["result"] != "ok":
        return row
    if name == "find" and (refresh_home or row.get("seen") or row.get("snoozed")):
        try:
            refresh = hf.run(directory, hub, "home", [], True, auto=True)
            row["home"] = {k: refresh[k] for k in ("result", "why") if k in refresh}
        except Exception as e:
            row["home"] = {"result": "error", "why": str(e)}
    return row


def _status(row):
    for part in (row, row.get("rerender", {}), row.get("home", {})):
        if part.get("result") in ("blocked", "busy", "error"):
            return part["result"]
    return "error" if any("error" in card for card in row.get("cards", [])) else "ok"


def _stray(center):
    """開著時舊卷軸應該只有指路行；多出來的字＝你寫在舊檔、沒有人會送 → 說明｜None。"""
    import scroll_store as store
    now = (store._read_disk(center) or "").strip()
    return None if now in ("", POINT.strip()) else (
        "SCROLL.md 上有寫字，那個檔已停用、不會送出：用 session-send 逐字轉給該卡，再把 SCROLL.md 改回只剩指路行")


def _unsent(center, hub):
    """首頁／搜尋頁上還沒送出的字 → [檔名]。認不出來的頁不擋切回（字留在檔上，不會動它），只列出來。"""
    import hub_feed
    left, unread = [], []
    for name in hub_feed.FILES:
        got = hub_feed.run(center, hub, "reply", [name], False)
        if got["result"] not in ("ok", "missing"):
            unread.append(hub_feed.FILES[name])
        elif got.get("cards") or got.get("held") or got.get("snoozed") or got.get("deleted") or got.get("expired"):
            left.append(hub_feed.FILES[name])
    return left, unread


def chat_left(center, live=None):
    """本輪 /session-reply 後面另外打的字 → {file, text}｜None。要在 sent 之前算：送出後就不算本輪了。"""
    import scroll_model as m
    import scroll_plan as sp
    f = sp.reply_pending(center)
    if not f:
        return None
    from paste_unwrap import unpaste
    prompt = f.read_text(encoding="utf-8")
    text = split_prompt(prompt, live)[1] if live else ARG_RE.sub("", unpaste(prompt), count=1).strip()
    return {"file": m.rel_of(center, f), "text": text[:2000], "note": "這段字沒有寫在首頁上、還沒轉給任何卡：由討論端判斷要直接回答，還是用 session-send 逐字轉給該卡"} if text else None


def _set(root, hub, on):
    """只動 scroll.home.live 一個鍵，其餘照抄。"""
    from sv_config import PP
    d = json.loads(json.dumps(profile(root, hub)))
    if not d:
        raise RuntimeError("中心設定讀不到，不切換")
    home = d.setdefault("scroll", {}).setdefault("home", {})
    home["live"] = bool(on)
    PP.write_hub_settings(root, hub, d)


def _point(center, text, expect):
    """舊卷軸換成指定內容（先留快照）；鎖內再讀一次，你剛存過檔就不動 → False。"""
    import fsio
    import scroll_store as store
    with store.scroll_lock(center, True):
        disk = store._read_disk(center)
        if disk != expect or store.edit_dirty(center):
            return False
        store.snapshot(center, disk, "home_live")
        pre = store._mtime(center)
        fsio._atomic_write(str(store.md_path(center)), text)
        store._mark_written(center, text, disk, pre)
        store.write_log(center, "write", "home_live")
    return True


def switch(center, hub, on, apply=False):
    import hub_feed
    import scroll
    import scroll_store as store
    center = Path(center)
    now = center_live(center) is not None
    out = {"result": "ok", "hub": hub, "live": on, "was": now, "apply": apply}
    if now == on:
        return dict(out, note="已經是這個狀態")
    old = store._read_disk(center)
    if on:
        left = scroll.consume(center, False, brief=True) if (old or "").strip() else {"result": "empty"}
        if left.get("result") not in ("empty", "missing", "unchanged"):
            return dict(out, result="blocked", why="舊卷軸上還有你沒送出的字，先 /session-reply 送出再切換", left=left.get("result"))
        page = hub_feed.run(center, hub, "home", [], apply)
        out["home"] = {k: page[k] for k in ("result", "why", "blocks", "waiting", "missing_plain") if k in page}
        if page["result"] != "ok":
            return dict(out, result="blocked", why="首頁檔產不出來：%s" % page.get("why"))
    else:
        stray, (left, unread) = _stray(center), _unsent(center, hub)
        if stray or left:
            return dict(out, result="blocked", why=stray or "%s 上還有你沒送出的字，先 /session-reply 送出再切回" % "、".join(left))
        if unread:
            out["unread"] = "%s 認不出是哪一版，上面若有字不會送出（檔案不動）" % "、".join(unread)
    if not apply:
        return out
    if not _point(center, POINT if on else "", old):
        return dict(out, result="busy", why="你正在編輯舊卷軸，這次先不切換")
    with contextlib.suppress(Exception):   # 寫不進去由下一行查出來並還原
        _set(center.parents[1], hub, on)
    if (center_live(center) is not None) != on:
        undone = _point(center, old or "", POINT if on else "")
        return dict(out, result="error", why="設定沒有寫進去，%s" % ("已還原舊卷軸" if undone else "舊卷軸你剛存過檔、沒有還原；原內容在 .scroll-snapshots"))
    if not on:
        with store.user_act():
            back = scroll.rebuild(center, True)
        out["scroll"] = {k: back[k] for k in ("result", "mode", "why") if isinstance(back, dict) and k in back}
        if out["scroll"].get("result") != "ok":
            out.update(result="error", why="已切回，但舊卷軸沒有重產出來：跑 session_views.py scroll rebuild %s --apply" % center.name)
    return out
