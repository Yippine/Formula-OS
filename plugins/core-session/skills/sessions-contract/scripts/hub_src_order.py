#!/usr/bin/env python3
"""hub_src_order.py — 中心卷軸 ThreeTier 的來源歸屬與卡內序（261123 自 hub_layout 拆出，SizeLaw：上帝檔只准縮）。

單位歸哪張卡（src_card_acs）、目錄 Turn 欄（toc_turn）、卡內 turn 鍵（src_turn_key：同 ACS 依來源 turn 編號新 → 舊）、
同 turn item 原檔序（item_pos）。排序規則本體仍在 scroll_rank；hub_layout 以 from-import 重新匯出，舊名不變。"""
from pathlib import Path

import scroll as sc


def _hl():
    import hub_layout   # 延遲匯入：hub_layout 反向匯入本模組
    return hub_layout


def callback_acs(e):
    return _hl().callback_acs(e)


def callback_src_turn(e, ledger_dir):
    return _hl().callback_src_turn(e, ledger_dir)


def _src_path(e, ledger_dir):
    return _hl()._src_path(e, ledger_dir)


def toc_turn(first, ledger_dir, cards):
    """目錄 Turn 欄：回報副本＝子卡 turn；中心轉寫＝來源卡 turn；否則＝自身路徑 turn（整檔單位 —）。"""
    t = callback_src_turn(first, ledger_dir) if callback_acs(first) and ledger_dir is not None else None
    return t or src_card_turn(first, cards) or (sc._turn_of(first.get("path") or "") if sc._unit_range(first) else "—")


def _src_ptr(e):
    """中心轉寫單位的來源指標（alias 或 SrcDisp：`{子 acs}/{turn}/{item}`）→ [acs, turn, …]｜[]。"""
    return str(e.get("alias") or e.get("src_disp") or "").split("/") if not e.get("hub") else []


def src_card_acs(e, cards):
    """ThreeTier 卡優先序：單位歸哪張卡——回報 plain＝子 acs（callback）；中心轉寫子卡 item（alias／SrcDisp 指向卡片檔內的卡）＝該卡；
    其餘（中心自己的話）→ None（中心自己一區）。261123：舊版只認 callback，中心轉寫全掉進中心區，卡序失效。"""
    a = callback_acs(e)
    if a:
        return a
    p = _src_ptr(e)
    return p[0] if p and p[0] and p[0] in (cards or {}) else None


def src_card_turn(e, cards):
    """中心轉寫單位的來源 turn（目錄 Turn 欄用）；非轉寫 → None。"""
    p = _src_ptr(e)
    return p[1] if len(p) > 1 and p[0] in (cards or {}) and p[1].isdigit() else None


def src_turn_key(e, ledger_dir):
    """單位的（來源 ACS, 來源 turn 編號）：回報副本＝子卡 turn；中心轉寫＝alias／SrcDisp 的 turn；其餘＝自身路徑 turn。"""
    cb = callback_acs(e)
    if cb:
        t = callback_src_turn(e, ledger_dir) if ledger_dir is not None else None
        if t and t.isdigit():
            return (cb, int(t))
    p = _src_ptr(e)
    if len(p) > 1 and p[0] and p[1].isdigit():
        return (p[0], int(p[1]))
    t = sc._turn_of(e.get("path") or "")
    return (e.get("acs") or "", int(t) if t and t.isdigit() else 0)


_POS_CACHE = {}


def item_pos(e, ledger_dir):
    """ItemOrig：item 在來源檔的出現序（## 標題行號）；自由格式 free 最前（TypeFlowLaw 261123）、待批次之；查無 → 退回編號序（排在找得到的之後）。"""
    if e.get("free") or e.get("group") == "待批":
        return (-2 if e.get("free") else -1, 0)
    item = e.get("item") or e.get("plain_item")
    if not item:
        return (0, 0)
    p = _src_path(e, ledger_dir)
    if p is not None:
        key = str(p)
        if key not in _POS_CACHE:
            m = {}
            try:
                for n, ln in enumerate(Path(key).read_text(encoding="utf-8").split("\n"), 1):
                    if sc.H2_RE.match(ln):
                        k, _ = sc._item_key(ln)
                        if k and k not in m:
                            m[k] = n
            except (OSError, AttributeError):
                pass
            _POS_CACHE[key] = m
        n = _POS_CACHE[key].get(item)
        if n:
            return (1, n)
    return (2,) + tuple(sc._item_sort(item))
