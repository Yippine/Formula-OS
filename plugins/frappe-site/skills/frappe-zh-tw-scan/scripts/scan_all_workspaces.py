"""
scan_all_workspaces.py — 自動掃描所有 Frappe 工作區英文殘留
輸出：missing_translations.json（缺漏 key 清單，供 AI 批次翻譯）

用法（在 bench 根目錄）：env/bin/python {scripts}/scan_all_workspaces.py <site>
"""

import argparse
import json
import re
import sys

import frappe

from po_keys import load_po_keys


IGNORE = {
    'ERPNext', 'Ctrl+K', 'Administrator', 'frappe', 'erpnext',
    'Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec',
    'PDF', 'CSV', 'JSON', 'URL', 'API', 'ID', 'POS', 'HR', 'BOM',
}

def load_installed_po_keys():
    keys = set()
    for app in frappe.get_installed_apps(_ensure_on_bench=True):
        try:
            keys.update(load_po_keys(frappe.get_app_path(app, "locale", "zh_TW.po")))
        except FileNotFoundError:
            continue
    return keys


def load_db_translation_keys():
    rows = frappe.db.get_all('Translation',
        filters={'language': 'zh-TW'},
        fields=['source_text', 'context', 'translated_text'])
    return {r.source_text for r in rows if r.translated_text and not r.context}


def is_english(text):
    if len(text) < 3 or len(text) > 200:
        return False
    if text in IGNORE:
        return False
    if re.match(r'^[A-Z][a-z]{2}\s+\d{4}$', text):   # 月份+年份
        return False
    if re.match(r'^\d[\d\.\-\/\s]*$', text):           # 純數字
        return False
    return bool(re.search(r'[A-Za-z]{3,}', text))

def scan_workspaces():
    labels = set()

    items = frappe.db.get_all(
        'Workspace Sidebar Item',
        filters={'parenttype': 'Workspace Sidebar', 'parentfield': 'items'},
        fields=['label', 'type'],
    )
    for item in items:
        if item.label and is_english(item.label):
            layer = 'sidebar_link' if item.type == 'Link' else 'sidebar_section'
            labels.add((layer, item.label))

    # Number Cards
    cards = frappe.db.get_all('Number Card', fields=['name', 'label'])
    for c in cards:
        if c.label and is_english(c.label):
            labels.add(('number_card', c.label))

    # Dashboard Charts
    charts = frappe.db.get_all('Dashboard Chart', fields=['name', 'chart_name'])
    for c in charts:
        if c.chart_name and is_english(c.chart_name):
            labels.add(('chart', c.chart_name))

    # Module Onboarding titles
    onboardings = frappe.db.get_all('Module Onboarding', fields=['name', 'title'])
    for o in onboardings:
        if o.title and is_english(o.title):
            labels.add(('onboarding_module', o.title))

    # Onboarding Steps
    steps = frappe.db.get_all('Onboarding Step', fields=['name', 'title'])
    for s in steps:
        if s.title and is_english(s.title):
            labels.add(('onboarding_step', s.title))

    # DocField labels + descriptions for *Settings DocTypes
    settings_parents = frappe.db.get_all('DocType',
        filters={'name': ['like', '%Settings']},
        pluck='name')
    doc_fields = frappe.db.get_all('DocField',
        filters={'parent': ['in', settings_parents]},
        fields=['label', 'description', 'fieldtype'])
    for f in doc_fields:
        if f.label and is_english(f.label):
            labels.add(('docfield_label', f.label))
        if f.description and is_english(f.description):
            labels.add(('docfield_desc', f.description))

    return labels

def main(site, out_path="missing_translations.json"):
    frappe.init(site=site, sites_path="sites")
    frappe.connect()
    all_existing = load_installed_po_keys() | load_db_translation_keys()

    raw_labels = scan_workspaces()

    missing = []
    for layer_hint, label in sorted(raw_labels):
        if label not in all_existing:
            missing.append({
                'source': label,
                'layer_hint': layer_hint,
                'translated': ''   # AI 填入
            })

    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(missing, f, ensure_ascii=False, indent=2)

    print(f"[scan] 缺漏 {len(missing)} 筆 → {out_path}")
    for m in missing:
        print(f"  [{m['layer_hint']:16}] {m['source']}")

    frappe.db.close()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="掃描工作區翻譯缺漏")
    parser.add_argument("site")
    main(parser.parse_args().site)
