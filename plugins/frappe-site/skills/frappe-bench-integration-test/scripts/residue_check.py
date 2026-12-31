#!/usr/bin/env python3
"""解除安裝殘留檢查（唯讀）：App 卸載後，站台上還留著多少帶它前綴的紀錄。

用 bench 的 Python 執行（需能 import frappe）：
  cd {bench}/sites && {bench}/env/bin/python {本檔} --site {site} --app {app} --slug {slug} --prefix {Prefix} [--json]

檢查項（Frappe v16 remove_app 只清「連到該 App 模組」的紀錄；Role 沒有 module 欄，最容易殘留）：
  Installed Application、Module Def、DocType、Role（{slug}: 開頭）、Custom Field（{slug}_ 欄位名）、
  Property Setter（module 屬該 App 或欄位名帶前綴）、Workspace（{Prefix} 開頭）、Desktop Icon（app＝{app}）
退出碼：0 無殘留｜3 有殘留｜2 參數或連線錯誤。
"""
from __future__ import annotations

import argparse
import json
import sys


def _count(frappe, doctype, filters, or_filters=None):
    if not frappe.db.table_exists(doctype):
        return []
    try:
        return frappe.get_all(doctype, filters=filters, or_filters=or_filters, pluck="name", limit=50)
    except Exception:  # noqa: BLE001 — 欄位不存在的舊表視同無資料
        return []


def check(frappe, app, slug, prefix):
    mods = _count(frappe, "Module Def", {"app_name": app})
    rows = {
        "Installed Application": _count(frappe, "Installed Application", {"app_name": app}),
        "Module Def": mods,
        "DocType": _count(frappe, "DocType", {"module": ["in", mods]}) if mods else [],
        "Role": _count(frappe, "Role", {"name": ["like", f"{slug}:%"]}),
        "Custom Field": _count(frappe, "Custom Field", {"fieldname": ["like", f"{slug}\\_%"]}),
        "Property Setter": _count(frappe, "Property Setter", None,
                                  [["field_name", "like", f"{slug}\\_%"], ["module", "in", mods or ["-"]]]),
        "Workspace": _count(frappe, "Workspace", {"name": ["like", f"{prefix} %"]}),
        "Desktop Icon": _count(frappe, "Desktop Icon", {"app": app}),
    }
    return {k: v for k, v in rows.items() if v}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--site", required=True)
    ap.add_argument("--app", required=True, help="已卸載的 App 套件名")
    ap.add_argument("--slug", help="角色與欄位前綴（預設＝app）")
    ap.add_argument("--prefix", help="DocType／Workspace 顯示前綴（預設＝app 轉 Title Case 首字）")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    slug = a.slug or a.app
    prefix = a.prefix or a.app.replace("_", " ").title().split()[0]
    try:
        import frappe
        frappe.init(a.site, sites_path=".")
        frappe.connect()
    except Exception as e:  # noqa: BLE001
        print(f"無法連線站台 {a.site}：{e}", file=sys.stderr)
        return 2
    try:
        left = check(frappe, a.app, slug, prefix)
    finally:
        frappe.destroy()
    if a.json:
        print(json.dumps({"site": a.site, "app": a.app, "residue": left}, ensure_ascii=False))
    elif left:
        print(f"殘留（{a.app}）：")
        for k, v in left.items():
            print(f"- {k}：{len(v)} 筆，例 {', '.join(map(str, v[:5]))}")
    else:
        print(f"{a.app} 卸載後無殘留")
    return 3 if left else 0


if __name__ == "__main__":
    sys.exit(main())
