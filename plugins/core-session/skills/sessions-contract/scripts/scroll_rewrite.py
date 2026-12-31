#!/usr/bin/env python3
"""scroll_rewrite.py — OldTurnRewrite（i17 C，261116 14:51 Hub 體系統一卡第二次回溯改名：改 403 目錄、11199 檔內容）。

事故：全域 id 字串替換改寫了舊 turn 檔內容 → sync 依 mtime 當「晚到白話檔」收、hub-refresh 的送出墓碑內容雜湊（TombHash）
對不上 → 中心自己的舊輪（012、084、1094、1219……）與早已送出的子卡單位（068/T1）一共 104 個重新成為 pending 單位。
規則：內容被改寫≠新單位。收錄新單位時，輪號早於該卡已收錄最大輪號者，只有來源 turn 的 frontmatter created 晚於上次收錄
（真的補寫）才收；created 讀不到或較早＝只是內容改寫 → 不收。同一次收錄這類舊輪候選 > LATE_BURST → 整批不收（比照 MassTouchGuard）。
sync 端（scroll_ingest LatePlain／TakeoverLate）改看 created 不看 mtime；本模組守 hub 彙整端。"""
import datetime as dt
import re

LATE_BURST = 20
_UID = re.compile(r"^(?P<acs>[^/]+)/(?P<n>\d+)(?:-\d+)?(?:/|$)")


def turn_of(uid):
    m = _UID.match(str(uid or ""))
    return (m.group("acs"), int(m.group("n"))) if m else (None, None)


def _ts(s):
    try:
        d = dt.datetime.fromisoformat(str(s))
        return (d if d.tzinfo else d.astimezone()).timestamp()
    except (TypeError, ValueError):
        return None


def known_max(data):
    """{acs: 已收錄（正本單位∪送出墓碑）最大輪號}。"""
    out = {}
    ids = [x for e in data.get("entries") or [] for x in (e.get("uid"), e.get("alias")) if x]
    ids += list((data.get("sent_book") or {}).keys())
    for u in ids:
        a, n = turn_of(u)
        if a and n > out.get(a, -1):
            out[a] = n
    return out


def rewritten(e, center_dir):
    """單位來源檔內容≠收錄當時記下的 sha（子卷軸 sync 時寫入）＝被改寫。無 sha 紀錄 → False（不憑空判）。"""
    if not e.get("sha"):
        return False
    try:
        import scroll as sc
        now = sc.file_sha(sc.src_file(e, center_dir))
    except Exception:  # noqa: BLE001
        return False
    return bool(now) and now != e["sha"]


def drop_rewritten(data, pairs, center_dir, since=None):
    """pairs＝[(排序鍵, 單位)] 新候選 → (留下的 pairs, 不收的 uid 清單)。since＝上次收錄時間（epoch；None＝取正本 hub.updated）。
    不收＝輪號早於該卡已收錄最大輪號 ∧ 來源內容≠收錄時 sha（被改寫）∧ created 不晚於上次收錄；這類 > LATE_BURST 整批不收。
    內容沒變的舊單位（解除焦點／名單後重收）照收——那是你的動作，不是改寫。"""
    since = since if since is not None else _ts((data.get("hub") or {}).get("updated"))
    if not since or not pairs:
        return pairs, []
    import scroll_facts as sf
    import scroll_state as st
    mx = known_max(data)
    old = []
    for _k, e in pairs:
        if e.get("group") == "待批" or st.reopened(e):
            continue
        a, n = turn_of(e.get("alias") or e.get("uid"))
        if a is not None and n < mx.get(a, -1) and rewritten(e, center_dir):
            old.append((e["uid"], sf.unit_created(e, center_dir)))
    drop = {u for u, _t in old} if len(old) > LATE_BURST else {u for u, t in old if t is None or t < since}
    if not drop:
        return pairs, []
    try:
        import scroll_store as _store
        _store.write_log(center_dir, "held", "collect", why="old_turn_rewrite", n=len(drop), sample=sorted(drop)[:5])
    except Exception:  # noqa: BLE001
        pass
    return [(k, e) for k, e in pairs if e["uid"] not in drop], sorted(drop)
