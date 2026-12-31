"""
frappe-zh-tw-scan — Mode A: Live Page 英文殘留偵測
用法：python scan_page.py <target_url> <po_path>
登入資訊只從環境變數讀（不收指令列參數，免得留在行程清單與紀錄）：
  FRAPPE_ZH_TW_SCAN_URL／FRAPPE_ZH_TW_SCAN_EMAIL／FRAPPE_ZH_TW_SCAN_PASSWORD
少任何一項就報錯停下（exit 2），不套預設值。
輸出：全部英文殘留（標 MISS／OK）、多濾掉的行（附原因）、PO 缺漏 key（供 AI 翻譯後補入 PO）
"""

import json, os, re, sys

from po_keys import load_po_keys

ENV_KEYS = ("FRAPPE_ZH_TW_SCAN_URL", "FRAPPE_ZH_TW_SCAN_EMAIL", "FRAPPE_ZH_TW_SCAN_PASSWORD")
MAX_LEN = 200

# 不需翻譯的白名單
IGNORE = {
    'ERPNext', 'Ctrl+K', 'Administrator', 'frappe', 'ERPNext Settings',
    'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
    'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
}

def stop(msg):
    print(f"錯誤：{msg}", file=sys.stderr)
    raise SystemExit(2)

def read_config(argv, env):
    # 不回顯收到的參數：舊用法的密碼可能就在裡面
    if len(argv) != 2 or not all(a.strip() for a in argv):
        stop("需要剛好兩個參數：scan_page.py <target_url> <po_path>；帳號密碼只從環境變數讀，不收指令列參數")
    lacking = [k for k in ENV_KEYS if not env.get(k, "").strip()]
    if lacking:
        stop("缺環境變數：" + "、".join(lacking))
    return (*argv, *(env[k] for k in ENV_KEYS))

def fetch_page_text(target_url, site_url, email, password):
    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--headless=new"])
            page = browser.new_page()

            page.goto(f"{site_url.rstrip('/')}/login", wait_until="networkidle", timeout=30000)
            page.fill('#login_email', email)
            page.fill('#login_password', password)
            page.click('button:has-text("登入")')
            page.wait_for_url("**/desk", timeout=15000)

            page.goto(target_url, wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(4000)
            text = page.inner_text("body")
            browser.close()
            return text
    except Exception as e:
        # playwright 的錯誤紀錄會帶出 fill 的內容：遮掉密碼，且不印原始 traceback
        msg = f"{type(e).__name__}: {e}"
        forms = {password, repr(password)[1:-1], json.dumps(password)[1:-1], json.dumps(password, ensure_ascii=False)[1:-1]}
        for form in sorted(forms, key=len, reverse=True):
            msg = msg.replace(form, "****")
    stop(f"頁面讀取失敗：{msg}")

def split_lines(text):
    """回傳（英文殘留, [(原因, 多濾掉的行)]）；不含英文的行不列。"""
    kept, dropped = [], []
    for l in (s.strip() for s in text.split('\n')):
        if not re.search(r'[A-Za-z]{3,}', l):
            continue
        if len(l) >= MAX_LEN:
            dropped.append((f"{MAX_LEN} 字以上", l))
        elif l in IGNORE:
            dropped.append(("白名單", l))
        elif re.match(r'^[A-Z][a-z]{2}\s+\d{4}$', l):
            dropped.append(("月份＋年份", l))
        else:
            kept.append(l)
    return kept, dropped

def main(argv, env):
    target_url, po_path, site_url, email, password = read_config(argv, env)
    try:
        existing = load_po_keys(po_path)
    except (OSError, ValueError) as e:
        stop(f"讀不到 PO：{e}")
    lines, dropped = split_lines(fetch_page_text(target_url, site_url, email, password))
    missing = [l for l in lines if l not in existing]

    print("=== 所有英文殘留 ===")
    for l in lines:
        status = "MISS" if l not in existing else "OK  "
        print(f"[{status}] {l}")

    print(f"\n=== 多濾掉的行（請人工看過）：{len(dropped)} 筆 ===")
    for why, l in dropped:
        print(f"[{why}] {l}")

    print(f"\n=== PO 缺漏（需補譯）：{len(missing)} 筆 ===")
    for l in missing:
        print(l)

if __name__ == "__main__":
    main(sys.argv[1:], os.environ)
