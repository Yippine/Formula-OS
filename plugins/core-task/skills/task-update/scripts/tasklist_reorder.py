#!/usr/bin/env python3
"""TASKLIST.json items 依「緊急×重要」穩定重排（ReorderLaw，task-update）。

只改 items[] 陣列順序；id／欄位／current_index 一律不動（current_index＝完成計數，非位置）。
預設 dry-run 印前後對照；--apply 才寫回（並更新 modified）。

用法：
  python3 tasklist_reorder.py <task-name|TASKLIST.json 路徑> [--apply] [--today YYYY-MM-DD] [--json]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys

URGENT_DAYS = 7  # due ≤ today+7（含逾期）＝緊急
DONE = {"completed", "archived", "cancelled", "done"}
PARKED = {"deferred", "paused", "on_hold", "blocked"}
BLOCK_KEYS = ("blocked_by", "blocked_on", "blocked_by_external", "depends_on")
TZ = dt.timezone(dt.timedelta(hours=8))


def locate(arg: str) -> str:
    if arg.endswith(".json") and os.path.isfile(arg):
        return arg
    for base in (".ai-core/tasks", os.path.expanduser("~/.ai-core/tasks")):
        p = os.path.join(base, arg, "TASKLIST.json")
        if os.path.isfile(p):
            return p
    sys.exit(f"找不到 TASKLIST.json：{arg}")


def parse_date(v):
    if not isinstance(v, str):
        return None
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", v)
    return dt.date(*map(int, m.groups())) if m else None


def prio(item) -> int:
    m = re.match(r"\s*P([0-3])", str(item.get("priority") or ""))
    return int(m.group(1)) if m else 2  # 未評級＝P2（中性，不算重要）


def is_blocked(item, today) -> bool:
    for k in BLOCK_KEYS:
        v = item.get(k)
        if not v:
            continue
        if k == "blocked_on" and str(v).strip() == "date":
            due = parse_date(item.get("due"))
            if due is None or due > today:
                return True
            continue  # 日期已到＝解鎖
        return True
    return False


def rank(item, today):
    st = str(item.get("status") or "pending").lower()
    due = parse_date(item.get("due"))
    p = prio(item)
    urgent = due is not None and due <= today + dt.timedelta(days=URGENT_DAYS)
    important = p <= 1
    if st in DONE:
        tier = 5 if st != "completed" else 4
    elif st == "in_progress":
        tier = 0
    elif st in ("awaiting_acceptance", "awaiting_review"):
        tier = 0.5   # awaiting_acceptance（待你動作）／awaiting_review（待你審閱）：排 in_progress 後、pending 前（ItemStatusLaw，tasklist_io）
    elif st in PARKED:
        tier = 3
    elif is_blocked(item, today):
        tier = 2
    else:
        tier = 1
    if tier >= 4:  # 已結項：沉底、保持原序（log 語意）
        return (tier, 0, 0, dt.date.max)
    quad = {(True, True): 0, (False, True): 1, (True, False): 2, (False, False): 3}[(urgent, important)]
    return (tier, quad, p, due or dt.date.max)


def reorder_items(items, today):
    """穩定重排：同 rank 保原序。"""
    return [it for _, it in sorted(enumerate(items), key=lambda t: (rank(t[1], today), t[0]))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--today")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    path = locate(a.target)
    today = parse_date(a.today) if a.today else dt.datetime.now(TZ).date()
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    items = data.get("items", [])
    before = [i.get("id") for i in items]
    new = reorder_items(items, today)
    after = [i.get("id") for i in new]
    changed = before != after
    if a.json:
        print(json.dumps({"path": path, "changed": changed, "before": before, "after": after}, ensure_ascii=False))
    else:
        print(f"{path}\n  before: {' '.join(map(str, before))}\n  after:  {' '.join(map(str, after))}")
        print("  " + ("變更" if changed else "順序已最佳，無變更") + ("" if a.apply or not changed else "（dry-run，加 --apply 寫回）"))
    if a.apply and changed:
        # TasklistWriteLaw：寫回走 tasklist_io 鎖內重讀→重排→原子替換，
        # 不用上面讀到的快照覆蓋（期間別窗新增的 item 會被蓋掉）
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import tasklist_io

        def fn(d):
            ids0 = sorted(map(str, (i.get("id") for i in d.get("items", []))))
            d["items"] = reorder_items(d.get("items", []), today)
            assert ids0 == sorted(map(str, (i.get("id") for i in d["items"]))), "id 集合不一致，拒寫"

        tasklist_io.update(path, fn)
        print("  已寫回")


if __name__ == "__main__":
    main()
