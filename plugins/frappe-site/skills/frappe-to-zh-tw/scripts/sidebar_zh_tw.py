"""
Layer C — Workspace Sidebar 批次中文化

目標：
  1. tabWorkspace Sidebar Item — Section Break 分區標題（type=Section Break）
  2. tabWorkspace Sidebar Item — Link 項目標籤（type=Link，Vue {{ item.label }} 無 __()）

【重要】tabWorkspace.title 不可修改：
  Frappe v16 workspace URL 路由以 title 欄位生成 href，改成中文會導致
  desk_page.getpage 找不到對應 Page → 404 錯誤對話框。
  工作區顯示名稱應透過 zh-TW.csv 的 __() 翻譯機制處理（如 __('Leaves') → '假期列表'）。

使用方式（Makefile 已整合，手動執行）：
  docker exec <container> mkdir -p /home/frappe/frappe-bench/sites/<site>/logs
  docker exec <container> bash -lc \
    'source env/bin/activate && cd /home/frappe/frappe-bench && python \
     apps/demo_app/scripts/sidebar_zh_tw.py'

注意：禁止用 bench mariadb 執行 UPDATE，WSL2 有 charset bug 會導致亂碼。
"""

import frappe  # pyright: ignore[reportMissingImports]

SITE = "dev.localhost"

# === Link 項目標籤（type=Link，Vue {{ item.label }} 無 __()）===
LINK_MAP = {
    "Tax Withholding Group": "預扣稅群組",
    "Tax Withholding Category": "預扣稅類別",
    "Tax Withholding Details": "預扣稅明細",
    "Deduction Certificate": "減免扣繳憑證",
    "Income Tax Deductions": "所得稅扣除額",
    "Professional Tax Deductions": "職業稅扣除額",
    "Bank Reconciliation": "銀行對帳",
    "Reconciliation Statement": "對帳報表",
    "Item Wise Consumption": "品項消耗分析",
    # HR / HRMS
    "Accrued Earnings Report": "應計薪資報表",
    "Additional Salary": "額外薪資",
    "Appointment Letter": "任用通知書",
    "Appointment Letter Template": "任用通知書範本",
    "Appraisal": "績效考核",
    "Appraisal Cycle": "考核週期",
    "Appraisal Overview": "績效考核總覽",
    "Appraisal Template": "考核範本",
    "Attendance Request": "出勤補登申請",
    "Benefit Application": "福利申請",
    "Benefit Claim": "福利請款",
    "Employee Analytics": "員工分析",
    "Employee Attendance Tool": "員工出勤工具",
    "Employee Birthday": "員工生日",
    "Employee Checkin": "員工簽到",
    "Employee Exits": "員工離職",
    "Employee Feedback Criteria": "員工回饋標準",
    "Employee Grade": "員工職等",
    "Employee Grievance": "員工申訴",
    "Employee Hours Utilization": "員工工時利用率",
    "Employee Information": "員工資訊",
    "Employee Onboarding": "員工到職報到",
    "Employee Performance Feedback": "員工績效回饋",
    "Employee Promotion": "員工升遷",
    "Employee Referral": "員工推薦",
    "Employee Separation": "員工離職結算",
    "Employee Skill Map": "員工技能圖",
    "Employees Working on a Holiday": "假日出勤員工",
    "Exemption Category": "豁免類別",
    "Exemption Declaration": "豁免申報",
    "Exemption Submission Proof": "豁免申報證明",
    "Expense Claim Type": "費用申報類型",
    "Feedback Template": "回饋範本",
    "Grievance Type": "申訴類型",
    "Holiday List Assignment": "假日清單指派",
    "Income Tax Computation": "所得稅計算",
    "Income Tax Slab": "所得稅級距",
    "Interview": "面試",
    "Interview Type": "面試類型",
    "Items To Be Received": "待收品項",
    "Job Applicant": "應徵者",
    "Job Offer": "錄用通知",
    "Job Offer Term Template": "錄用條件範本",
    "Job Opening": "職缺",
    "Job Opening Template": "職缺範本",
    "Job Portal": "求職入口",
    "Job Requisition": "人力需求申請",
    "KRA": "關鍵結果指標",
    "Leave Allocation": "假勤分配",
    "Leave Application": "假勤申請",
    "Leave Balance": "假勤餘額",
    "Leave Balance Summary": "假勤餘額摘要",
    "Leave Block List": "假勤封鎖清單",
    "Leave Control Panel": "假勤控制台",
    "Leave Encashment": "假勤兌現",
    "Leave Period": "假勤期間",
    "Leave Policy": "假勤政策",
    "Leave Policy Assignment": "假勤政策指派",
    "Leave Type": "假別",
    "Materials To Be Transferred": "待移轉物料",
    "Monthly Attendance Sheet": "月度出勤表",
    "Organizational Chart": "組織圖",
    "Overtime Slip": "加班單",
    "Overtime Type": "加班類型",
    "Project Profitability": "專案獲利能力",
    "Purchase Receipt Trends ": "採購收貨趨勢",
    "Purpose of Travel": "出差目的",
    "Recruitment Analytics": "招募分析",
    "Roster": "排班表",
    "Salary Component": "薪資組成項目",
    "Salary Register": "薪資總冊",
    "Salary Slip": "薪資單",
    "Salary Structure": "薪資結構",
    "Salary Structure Assignment": "薪資結構指派",
    "Salary Withholding": "薪資扣抵",
    "Shift Attendance": "排班出勤",
    "Shift Location": "排班地點",
    "Shift Request": "排班申請",
    "Shift Schedule": "班表",
    "Shift Type": "班別",
    "Staffing Plan": "人力計畫",
    "Tax Template": "稅務範本",
    "Training Event": "訓練活動",
    "Training Feedback": "訓練回饋",
    "Training Program": "訓練計畫",
    "Training Result": "訓練成果",
    "Travel Request": "出差申請",
    "Unpaid Expense Claim": "未付費用申報",
    "Vehicle Expenses": "車輛費用",
    "Vehicle Log": "車輛紀錄",
}

# === Section Break 分區標題（工作區內）===
SECTION_MAP = {
    "Accounting Entries": "會計分錄",
    "Audits": "稽核",
    "Authentication": "驗證設定",
    "Background Job": "背景工作",
    "Campaign": "行銷活動",
    "Customization": "客製化",
    "Customize": "個人化",
    "Dunning": "催款",
    "Financial Reports": "財務報表",
    "Google": "Google 整合",
    "Inward Order": "進貨訂單",
    "Items & Pricing": "品項與定價",
    "Ledgers": "帳冊",
    "Logs": "系統日誌",
    "Maintenance": "維護",
    "Material Planning": "物料規劃",
    "Notifications": "通知",
    "Opening & Closing": "期初與結帳",
    "Other Reports": "其他報表",
    "Other Settings": "其他設定",
    "Outward Order": "出貨訂單",
    "Overtime": "加班",
    "Payables": "應付帳款",
    "Payments": "付款",
    "Permissions": "權限設定",
    "Planning": "排程規劃",
    "POS": "銷售點",
    "Profitability": "獲利分析",
    "Receivables": "應收帳款",
    "Registers": "登記冊",
    "Reports": "報表",
    "Sales Pipeline": "銷售漏斗",
    "Settings": "設定",
    "Setup": "基礎設定",
    "Tools": "工具",
    "Travel": "差旅",
}


def translate_links():
    updated = 0
    for en, zh in LINK_MAP.items():
        rows = frappe.db.get_all(
            "Workspace Sidebar Item",
            filters={"label": en, "type": "Link"},
            fields=["name"],
        )
        for row in rows:
            frappe.db.set_value(
                "Workspace Sidebar Item", row.name, "label", zh, update_modified=False
            )
            updated += 1
    return updated


def translate_sections():
    updated = 0
    for en, zh in SECTION_MAP.items():
        rows = frappe.db.get_all(
            "Workspace Sidebar Item",
            filters={"label": en, "type": "Section Break"},
            fields=["name"],
        )
        for row in rows:
            frappe.db.set_value(
                "Workspace Sidebar Item", row.name, "label", zh, update_modified=False
            )
            updated += 1
    return updated


if __name__ == "__main__":
    frappe.init(site=SITE, sites_path="/home/frappe/frappe-bench/sites")
    frappe.connect()

    sec_count = translate_sections()
    link_count = translate_links()
    frappe.db.commit()

    print(f"[sidebar_zh_tw] 分區標題：{sec_count} 筆 / Link 標籤：{link_count} 筆 → 完成")
