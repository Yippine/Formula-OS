#!/usr/bin/env python3
"""scroll_decided.py — 已裁不再當待裁。
擁有者：卡 260101-demo-0e386e。

事故：甲廠對接卡 D089.1 11-06 已裁（turn 092 `+ verdict: D089.1=accept`、095 中心再轉一次），11-12 16:50 子卷軸 sync 又把 089 整輪收回
（回補窗 floor 滑過 89 → seen 剔除 089 → TakeoverLate 以「接管後才寫的 turn」重收），hub-refresh 收上中心當新待裁呈現。
舊判定只管待批（pending_y／group 待批）與作廢（void）、子卡結案回報副本（DecidedLanded），plain「要你決定」單位本身沒查已裁。

  DecidedAskOut  plain「要你決定」單位（item D{k}，turn n → D{n}.{k}）在單位來源 ACS 已見裁決（sv.decided_ids：`verdict:` 行任意值、
                 writer「> D… y」原話、單位短編號）或作廢（voided_ids）→ 永不再當待裁：prune 移出、中心彙整不收。
                 你點名重看的單位（manual，ReopenLaw）照收照留。中心與子卡的 D 編號各自計號，只查單位來源 ACS（不跨卡比對）。
  SeenKeep       sync 回補窗滑動時，被接管 ACS 的已收檔不從 seen 剔除（上限 SEEN_CAP）——否則 idx≤floor 又命中 TakeoverLate 被當新檔重收。
"""
from pathlib import Path

import session_views as sv
import scroll_model as _m

SEEN_CAP = 1000


def asks_done(ents, tdir, d_of):
    """→ {uid}：d_of[uid]＝D{n}.{k}、且在單位來源 ACS 已裁或作廢。d_of＝{uid: D 編號或 None}。"""
    import scroll_refs as _rf   # 延遲取：scroll_refs 匯入本檔
    tdir = Path(tdir)
    want = {}
    for e in ents:
        did = d_of.get(e["uid"])
        if did:
            a = e.get("acs") or tdir.name
            adir = tdir if a == tdir.name else _m._entry_dir(e, tdir)
            want.setdefault(a, [adir, {}])[1].setdefault(did, []).append(e["uid"])
    out = set()
    for adir, by in want.values():
        if adir is None:
            continue
        for did in set(sv.decided_ids(adir, set(by))) | _rf.voided_ids(adir, set(by)):
            out |= set(by[did])
    return out


def live_units(ents, acs_dir):
    """中心彙整收子卡單位前：扣掉已裁的「要你決定」單位（DecidedAskOut）；你點名重看的（manual）照收。"""
    import scroll_refs as _rf
    ents = list(ents)
    d_of = {e["uid"]: _rf._d_id(e) for e in ents if e.get("group") != "待批" and not e.get("manual")}
    done = asks_done(ents, acs_dir, d_of) if any(d_of.values()) else set()
    return [e for e in ents if e["uid"] not in done]


def keep_seen(seen, floor, taken, rel_idx):
    """SeenKeep：→ 新 seen（排序）。floor 之後的照留；被接管（taken）時 floor 以前已收過的也留（最近 SEEN_CAP 筆），未接管照舊剔除。"""
    idx = {s: rel_idx(s) for s in seen}
    keep = [s for s in seen if idx[s] is None or idx[s] > floor]
    if taken:
        old = sorted((s for s in seen if idx[s] is not None and idx[s] <= floor), key=lambda s: (idx[s], s))
        keep += old[-SEEN_CAP:]
    return sorted(keep)
