"""
frappe-zh-tw-scan — Mode B: Source JSON 模組掃描
用法：python scan_module.py <module> <erpnext_path> <po_path>（三個都必填，缺任何一個就報錯停下，不套預設值）
回傳：每行一個「缺漏翻譯 key」
"""

import sys, json, glob

from po_keys import load_po_keys

def scan_module(module, base_path):
    labels = set()
    for path in glob.glob(f"{base_path}/{module}/**/*.json", recursive=True):
        try:
            doc = json.load(open(path))
        except:
            continue
        if not isinstance(doc, dict):  # test_records.json 等陣列檔沒有標籤
            continue

        # Workspace items / shortcuts
        for item in doc.get('items', []) + doc.get('shortcuts', []):
            if item.get('label'): labels.add(item['label'])

        # Number Card / Chart
        for item in doc.get('cards', []) + doc.get('charts', []):
            for k in ['card', 'chart', 'label']:
                if item.get(k): labels.add(str(item[k]))

        # Onboarding steps
        for s in doc.get('steps', []):
            if s.get('step'):         labels.add(s['step'])
            if s.get('action_label'): labels.add(s['action_label'])

        # Module title
        if doc.get('title'): labels.add(doc['title'])

        # DocType fields（label + description）
        for field in doc.get('fields', []):
            if field.get('label'):       labels.add(field['label'])
            if field.get('description'): labels.add(field['description'])

    # 過濾純中文或純符號
    return {l for l in labels if any(c.isascii() and c.isalpha() for c in l[:10])}

if __name__ == "__main__":
    if len(sys.argv) != 4 or not all(a.strip() for a in sys.argv[1:]):
        print("錯誤：需要剛好三個參數：scan_module.py <module> <erpnext_path> <po_path>", file=sys.stderr)
        raise SystemExit(2)
    MODULE, ERPNEXT_PATH, PO_PATH = sys.argv[1:]
    labels   = scan_module(MODULE, ERPNEXT_PATH)
    try:
        existing = load_po_keys(PO_PATH)
    except (OSError, ValueError) as e:
        print(f"錯誤：讀不到 PO：{e}", file=sys.stderr)
        sys.exit(2)

    missing = [l for l in sorted(labels) if l not in existing]

    print(f"=== Module: {MODULE} ===")
    print(f"掃出 {len(labels)} 個 label，PO 缺漏 {len(missing)} 筆\n")
    for l in missing:
        print(l)
