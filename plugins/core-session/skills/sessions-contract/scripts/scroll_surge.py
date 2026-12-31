#!/usr/bin/env python3
"""scroll_surge.py — SCROLL.md 落地前的執行期閘（i17 綜述⑤第三閘）。

由 scroll_store._land（SCROLL.md 唯一換檔點）呼叫；擋「測試沒涵蓋到的資料事故」（261116 14:15:39：id_migrate 把 195 個中心 turn 檔
mtime 刷新 → 一次重排灌進 214 個舊單位）。兩條不變式，任一違反＝拒寫、沿用現檔、記 SCROLL-writes 事件 surge_blocked：

  SurgeGuard  新版本比上次可見集合淨增 > SURGE_N 個單位，且多出的單位中「無新事實」者 > SURGE_N → 拒寫。
              新事實＝來源 turn 的 frontmatter created 晚於上次落地（scroll_facts，禁 mtime）／你的動作（點名展開、置頂、喚醒、
              改過未送、提問）／推導過期墓碑還原（restored_unseen，scroll_restore）。基準＝max(現檔標頭數, 上次完整落地標頭數)：送出時先剪塊（cut）再重排補位不算浮出。
  EditKeep    你改過未送的單位（現檔本文≠機器版本）在新版本中必須還在；只有你的動作（送出／刪塊／隱藏／稍後再看）能讓它離開。
              user_send（/session-reply 送出清卷軸）與剪塊（cut）不檢查——那正是你的送出。

  KeepEdit    （第三條，單一機械不變式，不靠單位分類）磁碟現檔相對「機器最後寫出的全文」多出來的每一行（你加的字）都必須還在新版本裡；
              差集由行比對得出，不經 edited_units／classify／alias 對應——那條路任何一環判錯（標頭綁錯、body_sha 換了、單位查無）
              就整塊放行，正是 261123 事故的形狀。只有你的動作（送出／剪塊／刪塊／隱藏／稍後再看）能讓字離開。

你明說 --force（hub_body）→ surge_ok() 範圍內放行 SurgeGuard／EditKeep（你的動作本身就是事實），KeepEdit 不放行（你的字永遠不被機器版蓋掉）。"""
import contextlib
import os
import time

SURGE_N = int(os.environ.get("AICORE_SCROLL_SURGE_N") or 20)
FACT_SLACK_S = 60
USER_LEAVE = ("sent", "deleted", "hidden_user", "snoozed")
_OK = [0]
_KEEP_OFF = [0]
EXEMPT_OPS = ("ghost_sweep", "ghost_heal", "moment_heal")   # 清已送殘塊／殘字：本來就是把「已送出的字」從卷軸拿掉


@contextlib.contextmanager
def surge_ok():
    _OK[0] += 1
    try:
        yield
    finally:
        _OK[0] -= 1


@contextlib.contextmanager
def keep_off():
    """你明說的重產（rebuild --discard）：該次寫盤你要的就是丟掉機器現存的字，KeepEdit 不攔（只此一處）。"""
    _KEEP_OFF[0] += 1
    try:
        yield
    finally:
        _KEEP_OFF[0] -= 1


def _sc():
    import scroll
    return scroll


def _ids_of(e):
    return {e.get("uid"), e.get("alias")} - {None}


def _index(data):
    idx = {}
    for e in (data or {}).get("entries") or []:
        for k in _ids_of(e):
            idx.setdefault(k, e)
    return idx


def has_fact(e, acs_dir, since):
    """單位是否帶新事實（新 turn／你的動作）。e＝None（正本查無）→ False。"""
    if e is None:
        return False
    import scroll_state as st
    if st.state_of(e) in ("edited", "asked") or e.get("fresh_pin") or e.get("manual") or e.get("_man"):
        return True
    if (e.get("hub") or {}).get("basis") == "manual" or float(e.get("woke_ts") or 0) >= since \
            or float(e.get(st.RESTORE_KEY) or 0) >= since:   # RestoreUnseen（261122）：上次落地後才放回的推導過期墓碑單位＝還原指令本身是事實
        return True
    t = __import__("scroll_facts").unit_created(e, acs_dir)
    return t is not None and t >= since - FACT_SLACK_S


def surge(acs_dir, old, new, data, written):
    """→ None｜{why: surge, ...}。old／new＝現檔／新版本標頭 id 集合。"""
    base = max(len(old), int(written.get("n_full") or 0))
    if len(new) - base <= SURGE_N:
        return None
    added = new - old
    since = float(written.get("ts") or 0) or (time.time() - 3600)
    idx = _index(data)
    bare = sorted(u for u in added if not has_fact(idx.get(u), acs_dir, since))
    if len(bare) <= SURGE_N:
        return None
    return {"why": "surge", "added": len(added), "no_fact": len(bare), "base": base, "new": len(new), "sample": bare[:10]}


def user_text(e, body, acs_dir):
    """PasteStays：卷軸上這塊的字是不是你的（要保留）。
    送出判定（classify）為了不把 AI 原文誤送，對「只差排版／出自原檔／舊版重繪」都回 unchanged；但保留判定反過來——
    你貼上覆蓋的字只要和機器現在會畫的不同（不是純排版差），就是你的，重排／drain／帳本指令一律原樣保留。"""
    import scroll_model as m
    import scroll_parse as p
    if p.classify(e, body, acs_dir) != "unchanged":
        return True
    e = __import__("drive_link").as_drawn(e, body, acs_dir)
    nb = m.norm(body)
    if not nb or (e.get("body_sha") and m.sha(nb) == e["body_sha"]):
        return False
    try:
        mach = m.render_body(e, acs_dir)
    except Exception:  # noqa: BLE001 — 判不出＝保留你的字
        return True
    return not (p.substance(nb) == p.substance(mach) or p.substance_flat(nb) == p.substance_flat(mach))


def edit_lost(acs_dir, disk, gone, data, text=None):
    """現檔上你改過未送、新版本卻沒有的單位 → uid list。"""
    if not gone:
        return []
    sc = _sc()
    idx = _index(data)
    _pre, units = sc.edited_units(acs_dir, data, disk)
    asked = set(__import__("scroll_state").asked_map(data))   # 等答塊：? 原話送出時已逐字進 writer，塊離開不丟字
    out, newu = [], None
    for uid, (_hdr, body, ed) in units.items():
        e = idx.get(uid)
        if not ed or e is None or uid in asked or __import__("scroll_state").state_of(e) in USER_LEAVE or not user_text(e, body, acs_dir):
            continue
        if ({uid} | _ids_of(e)) & gone:
            out.append(uid)   # 你改過未送的塊整塊不見
            continue
        if newu is None:
            newu = sc.edited_units(acs_dir, data, text)[1] if text is not None else {}
        nb = (newu.get(uid) or (None, None))[1]
        if nb is not None and sc.norm(nb) != sc.norm(body):
            out.append(uid)   # PasteStays：塊還在、你的字卻被換回機器版（還原）
    return sorted(out)


def keep_lines_lost(acs_dir, disk, text, data):
    """KeepEdit：現檔相對機器最後寫出全文多出的行（你加的字），新版本裡不見的 → 行清單（空＝全在或無基準）。
    例外只有「你的動作」讓單位離開（sent／deleted／hidden_user／snoozed）：該塊內的行不算。"""
    base = __import__("scroll_machine").last_text(acs_dir)
    if base is None or disk is None or disk == base:
        return []
    have_old = {l.strip() for l in base.splitlines() if l.strip()}
    have_new = {l.strip() for l in (text or "").splitlines() if l.strip()}
    import scroll_model as m
    import scroll_parse as pa
    dl = disk.split("\n")
    heads = {i for i in range(len(dl)) if (h := m.match_head(dl, i)) and h.group("uid")}   # 單位標頭行是機器的（顯示值改變 A5／SrcDisp 會合法改寫）
    mine, in_toc = [], False   # (行號, 行)：你加的行；各卡最新進度目錄是機器區（舊版／疊多份由重排清掉），不算你的字
    for i, l in enumerate(disk.splitlines()):
        t = l.strip()
        if pa.TOC_BLOCK_HEAD_RE.match(l):
            in_toc = True
        if in_toc:
            in_toc = t != "---"
            continue
        if t and i not in heads and t not in have_old and t not in have_new:
            mine.append((i, t))
    if not mine:
        return []
    import scroll_state as st
    lines = disk.split("\n")
    spans, ents = [], {}
    if data is not None:
        amap = m.alias_map(data.get("entries") or [], acs_dir)
        ents = _index(data)
    else:
        amap = {}
    for i in range(len(lines)):
        h = m.match_head(lines, i)
        if h and h.group("uid"):
            spans.append((i, amap.get(h.group("uid"), h.group("uid"))))
    gone = []
    for i, t in mine:
        owner = None
        for k, u in spans:
            if k <= i:
                owner = u
            else:
                break
        e = ents.get(owner) if owner else None
        if e is not None and (st.state_of(e) in USER_LEAVE or st.is_deleted(e)):
            continue
        gone.append(t)
    return gone


def check(acs_dir, disk, text, data=None, user_send=False, cut=False, op=None):
    """_land 前呼叫 → None（放行）｜拒寫原因 dict。閘自身出錯 → 放行並回 {"guard_error"}（不以閘故障凍結卷軸）。"""
    if cut or not (disk or "").strip():
        return None
    sc = _sc()
    try:
        if data is None or data.get("entries") is None:
            data = sc.load(acs_dir)
        why = None
        __import__("scroll_machine").prime(acs_dir, disk)   # 舊帳沒有基準時以「現檔＝機器最後寫出」補種
        if not _OK[0]:
            amap = __import__("scroll_model").alias_map(data.get("entries") or [], acs_dir)   # 標頭顯示值（alias／src_disp／OneIdLaw）→ 內部 uid
            old, new = ({amap.get(x, x) for x in sc.hdr_ids(t)} for t in (disk, text))   # 以內部 uid 比對：標頭顯示值改變（A5 SrcDisp）不算單位消失
            why = surge(acs_dir, old, new, data, __import__("scroll_store").written(acs_dir))
            if why is None and not user_send:
                lost = edit_lost(acs_dir, disk, old - new, data, text)
                if lost:
                    why = {"why": "edit_lost", "uids": lost[:20], "n": len(lost)}
        if why is None and not user_send and not _KEEP_OFF[0] and not (set((op or "").split("+")) & set(EXEMPT_OPS)) \
                and __import__("scroll_store").moment_of(acs_dir) != "reply" and "\ufffd" not in disk:   # 送出時機（你的 /session-reply）＝送出清殘；亂碼修補＝機器修你的壞字
            gone = keep_lines_lost(acs_dir, disk, text, data)
            if gone:
                why = {"why": "keep_edit", "n": len(gone), "sample": [x[:60] for x in gone[:5]]}
        return why
    except Exception as err:  # noqa: BLE001
        return {"guard_error": repr(err)[:200]}
