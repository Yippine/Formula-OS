#!/usr/bin/env python3
"""scroll_head_pick.py — 卷軸讀回時「標頭 → 單位」對應（HeadOwnFirst，i28 S10；自 scroll_parse.parse 抽出，SizeLaw）。

背景（i28-impl-s8 規則 4）：讀回只拿已畫單位當正本；已退場的子卡原文塊標頭（子卡 uid）經 alias 會對到中心改寫塊，
改寫塊因此吃到舊本文並被標 edited。規則：同一單位有多個標頭可認時，uid 字面相符＞標頭連結指向本單位檔＞alias 對回；
只靠 alias 對到、但連結指向別的檔 → 不認（成殘標頭，GhostGuard 略過，下次重寫即消失）。"""
import re

import scroll_model as _m

_FILE_KEY_RE = re.compile(r"sessions/([^/]+)/(?:.*/)?([^/]+)$")


def file_key(path):
    """→ (ACS, 檔名)｜None：標頭連結與單位檔比對用（跨 repo 前綴、/ 開頭與否都不影響）。"""
    m = _FILE_KEY_RE.search(str(path or "").replace("\\", "/"))
    return (m.group(1), m.group(2)) if m else None


def head_index(hdrs, entries, ledger_dir=None):
    """hdrs＝[(行號, match_head 結果)] → ({uid: 標頭行號}, alias_map)。"""
    amap = _m.alias_map(entries, ledger_dir)
    epath = {e.get("uid"): file_key(e.get("path")) for e in entries}
    shown = {}   # (標頭畫的 uid, 單位檔) → 中心轉寫單位：標頭文字＝子卡 uid，連結卻指向中心自己的 turn 檔
    for e in entries:
        k = file_key(e.get("path"))
        if k and e.get("alias"):
            shown.setdefault((_m.disp_uid(e), k), e.get("uid"))
    by_uid, rank = {}, {}
    for i, m in hdrs:
        if not m.group("uid"):
            continue
        u = amap.get(m.group("uid"), m.group("uid"))
        lk, ek = file_key(m.group("path")), epath.get(u)
        own = m.group("uid") == u
        if own and lk and ek and lk != ek:   # 標頭 uid 字面相符但連結指向別的單位檔＝轉寫塊（OneIdLaw 同標頭）：歸連結那份單位，不搶子卡原塊
            u = shown.get((m.group("uid"), lk))
            if u is None:
                continue
            own, ek = True, lk
        r = 0 if own else (1 if lk and lk == ek else 2)
        if r == 2 and lk and ek:
            continue
        if u not in by_uid or r < rank[u]:
            by_uid[u], rank[u] = i, r
    return by_uid, amap
