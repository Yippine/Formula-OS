#!/usr/bin/env python3
"""scroll_plan_fmt.py — 送出回報的單位／已閱行格式化（自 scroll_plan.py 逐字搬出，行為不變；SizeLaw 棘輪）。"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scroll_refs as _rf  # noqa: E402


def _fmt_units(entries):
    """→ 「`路徑`（S、Q1）、`路徑2`」：同檔單位併列；整檔單位只列路徑；待批列編號。"""
    groups = {}
    for e in entries:
        tag = e.get("id") if e.get("group") == "待批" else e.get("item")
        groups.setdefault(e["path"], [])
        if tag:
            groups[e["path"]].append(tag)
    return "、".join("`%s`%s" % (p, "（%s）" % "、".join(t) if t else "") for p, t in groups.items())


def _runs(nums):
    """[250,251,252,255] → 「250-252,255」（連號 A-B，不連號逗號隔開）。"""
    nums, out, i = sorted(set(nums)), [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(str(nums[i]) if i == j else "%d-%d" % (nums[i], nums[j]))
        i = j + 1
    return ",".join(out)


def _fmt_ack(entries):
    """已閱行：每卡／ACS 一行；整 turn 單位＝turn 號連號 A-B、不連號逗號；
    item 單位＝turn/item（同 turn 同類連號併成 389/Q1-389/Q4）；非 turn 檔（報告）列檔名＋item。多卡時換行逐卡列。"""
    groups = {}
    for e in entries:
        groups.setdefault((e.get("hub") or {}).get("card") or e.get("acs") or "本卡", []).append(e)
    rows = []
    for label, es in groups.items():
        whole, items, other = [], {}, {}
        for e in es:
            r = _rf._unit_range(e)
            it = e.get("id") if e.get("group") == "待批" else e.get("item")
            if r and not it:
                whole += list(range(r[0], r[1] + 1))
            elif r:
                m = re.match(r"([A-Z]+)(\d+)$", it or "")
                items.setdefault((r[0], m.group(1) if m else it), []).append(int(m.group(2)) if m else None)
            else:
                other.setdefault(os.path.basename(e["path"]), []).append(it)
        seg = []
        if whole:
            seg.append("turn " + _runs(whole))
        for (t, kind), ns in sorted(items.items(), key=lambda x: (x[0][0], str(x[0][1]))):
            if None in ns:
                seg.append("%d/%s" % (t, kind))
                continue
            for part in _runs(ns).split(","):
                a_, _, b_ = part.partition("-")
                seg.append("%d/%s%s" % (t, kind, a_) + ("-%d/%s%s" % (t, kind, b_) if b_ else ""))
        for f, its in other.items():
            its = [x for x in its if x]
            seg.append("`%s`%s" % (f, "（%s）" % "、".join(its) if its else ""))
        rows.append("%s：%s" % (label, ",".join(seg)))
    return rows[0] if len(rows) == 1 else "\n  - " + "\n  - ".join(rows)
