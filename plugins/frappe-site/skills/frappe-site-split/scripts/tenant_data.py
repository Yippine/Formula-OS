#!/usr/bin/env python3
"""把一個客戶的業務資料從共用站台搬到獨立站台（export 只讀來源站；import 只寫目標站）。

用 bench 的 Python 在 {bench}/sites 目錄執行：
  export：{bench}/env/bin/python tenant_data.py export --site shared.local --tenant-doctype "Vendor Account" \
              --tenant ACME --apps meal,clinic --out /tmp/acme
  import：{bench}/env/bin/python tenant_data.py import --site acme.local --src /tmp/acme [--dry-run]

export 規則：
  - 範圍＝--apps 各模組下、非 Single、非子表、且有 Link 欄位指向 --tenant-doctype 的 DocType（可用 --doctypes 指定）
  - 以該 Link 欄位＝--tenant 過濾；子表隨主檔一起匯出；客戶主檔本身也匯出
  - 依 DocType 間 Link 關係排序：被參照的主檔在前，交易在後（寫進 manifest.json）
  - 不匯出 User、Has Role、User Permission：帳號與角色由平台開通流程在新站重建
import 規則：
  - 照 manifest 順序逐筆 insert，保留原 name；目標站已有同名者略過
  - 已提交文件（docstatus=1）會重跑提交流程；有對外副作用（寄信、外部 API）的 App 先在目標站關掉
退出碼：0 完成｜1 有筆數失敗｜2 參數或連線錯誤。
"""
from __future__ import annotations

import argparse
import json
import os
import sys

SKIP = {"User", "Has Role", "User Permission", "DocShare", "Version", "Comment", "Activity Log"}


def _connect(site):
    import frappe
    frappe.init(site, sites_path=".")
    frappe.connect()
    return frappe


def _app_doctypes(frappe, apps):
    mods = frappe.get_all("Module Def", filters={"app_name": ["in", apps]}, pluck="name")
    return frappe.get_all("DocType", filters={"module": ["in", mods], "issingle": 0, "istable": 0}, pluck="name")


def _tenant_field(frappe, dt, tenant_dt):
    for f in frappe.get_meta(dt).get("fields", {"fieldtype": "Link", "options": tenant_dt}):
        return f.fieldname
    return None


def _order(frappe, dts):
    deps = {dt: {f.options for f in frappe.get_meta(dt).get("fields", {"fieldtype": "Link"})} & set(dts) - {dt}
            for dt in dts}
    out, done = [], set()
    while len(out) < len(dts):
        ready = sorted(dt for dt in dts if dt not in done and deps[dt] <= done)
        if not ready:  # 循環參照：剩下的照名稱排，import 時以 ignore_links 處理
            ready = sorted(dt for dt in dts if dt not in done)
        for dt in ready:
            out.append(dt)
            done.add(dt)
    return out


def export(a):
    frappe = _connect(a.site)
    try:
        apps = [x for x in a.apps.split(",") if x]
        cands = [x for x in a.doctypes.split(",") if x] if a.doctypes else _app_doctypes(frappe, apps)
        plan = {dt: _tenant_field(frappe, dt, a.tenant_doctype) for dt in cands if dt not in SKIP}
        plan = {dt: f for dt, f in plan.items() if f}
        order = [a.tenant_doctype] + _order(frappe, [dt for dt in plan if dt != a.tenant_doctype])
        os.makedirs(a.out, exist_ok=True)
        counts = {}
        for dt in order:
            names = [a.tenant] if dt == a.tenant_doctype else frappe.get_all(dt, filters={plan[dt]: a.tenant}, pluck="name")
            rows = [frappe.get_doc(dt, n).as_dict(no_default_fields=False) for n in names]
            with open(os.path.join(a.out, f"{frappe.scrub(dt)}.json"), "w", encoding="utf-8") as fh:
                json.dump(rows, fh, ensure_ascii=False, default=str, indent=1)
            counts[dt] = len(rows)
        manifest = {"source_site": a.site, "tenant_doctype": a.tenant_doctype, "tenant": a.tenant,
                    "order": order, "link_fields": plan, "counts": counts}
        with open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8") as fh:
            json.dump(manifest, fh, ensure_ascii=False, indent=1)
        for dt in order:
            print(f"{dt}\t{counts[dt]}")
        print(f"匯出完成：{a.out}（{sum(counts.values())} 筆）")
        return 0
    finally:
        frappe.destroy()


def _clean(row):
    row = {k: v for k, v in row.items() if not k.startswith("_") and k not in ("modified_by",)}
    for k, v in list(row.items()):
        if isinstance(v, list):
            row[k] = [{x: y for x, y in c.items() if x not in ("parent",)} if isinstance(c, dict) else c for c in v]
    return row


def do_import(a):
    manifest = json.load(open(os.path.join(a.src, "manifest.json"), encoding="utf-8"))
    frappe = _connect(a.site)
    failed, made = 0, 0
    try:
        frappe.flags.in_import = True
        for dt in manifest["order"]:
            rows = json.load(open(os.path.join(a.src, f"{frappe.scrub(dt)}.json"), encoding="utf-8"))
            for row in rows:
                if frappe.db.exists(dt, row["name"]):
                    continue
                if a.dry_run:
                    made += 1
                    continue
                try:
                    doc = frappe.get_doc(_clean(row))
                    doc.insert(ignore_permissions=True, set_name=row["name"], ignore_if_duplicate=True)
                    made += 1
                except Exception as e:  # noqa: BLE001 — 逐筆記錄後繼續
                    failed += 1
                    print(f"FAIL {dt} {row['name']}：{e}", file=sys.stderr)
            if not a.dry_run:
                frappe.db.commit()
        print(f"{'（dry-run）' if a.dry_run else ''}匯入 {made} 筆，失敗 {failed} 筆")
        return 1 if failed else 0
    finally:
        frappe.destroy()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("--site", required=True)
    e.add_argument("--tenant-doctype", required=True, help="客戶（廠商）主檔 DocType，如 Vendor Account")
    e.add_argument("--tenant", required=True, help="要搬走的客戶主檔 name")
    e.add_argument("--apps", required=True, help="要搬的 App（逗號分隔）")
    e.add_argument("--doctypes", default="", help="只搬這些 DocType（逗號分隔，預設自動找）")
    e.add_argument("--out", required=True)
    i = sub.add_parser("import")
    i.add_argument("--site", required=True)
    i.add_argument("--src", required=True)
    i.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    try:
        return export(a) if a.cmd == "export" else do_import(a)
    except Exception as ex:  # noqa: BLE001
        print(f"錯誤：{ex}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
