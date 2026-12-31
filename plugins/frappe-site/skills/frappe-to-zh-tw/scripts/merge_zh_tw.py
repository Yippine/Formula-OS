#!/usr/bin/env python3
"""Step 0 Easy Win: merge erpnext zh_tw.csv (underscore) → zh-TW.csv (hyphen).

erpnext ships zh_tw.csv with 4,016 entries that Frappe ignores because it only
loads zh-TW.csv (hyphen). Merging them costs zero translation work.
"""
import csv
import os
import sys

TRANS_DIR = "/home/frappe/frappe-bench/apps/erpnext/erpnext/translations"
SRC = os.path.join(TRANS_DIR, "zh_tw.csv")
DST = os.path.join(TRANS_DIR, "zh-TW.csv")


def read_csv(path: str) -> dict:
    entries = {}
    if not os.path.exists(path):
        return entries
    with open(path, encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) >= 2 and row[0].strip():
                entries[row[0]] = row[1]
    return entries


def write_csv(path: str, entries: dict) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        for source, translation in sorted(entries.items()):
            writer.writerow([source, translation])


if __name__ == "__main__":
    if not os.path.exists(SRC):
        print(f"[merge_zh_tw] {SRC} not found, skipping.")
        sys.exit(0)

    src_entries = read_csv(SRC)
    dst_entries = read_csv(DST)

    before = len(dst_entries)
    merged = {**src_entries, **dst_entries}  # dst wins on conflict
    after = len(merged)

    write_csv(DST, merged)
    print(f"[merge_zh_tw] +{after - before} keys  ({before} → {after})  {DST}")
