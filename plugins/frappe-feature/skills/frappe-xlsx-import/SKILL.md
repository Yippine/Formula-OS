---
name: frappe-xlsx-import
description: "xlsx 解析匯入：openpyxl+Pre-flight全量驗證+別名映射+upsert律。"
layer: 3
type: tool
context-cost: medium
user-invocable: false
blocked-by: []
blocks: []
references: [frappe-api-design]
related: [frappe-site-setup, frappe-page-create]
trigger-hint: "xlsx 匯入 / openpyxl / 班表解析 / 人員批次匯入 / Pre-flight 驗證 / import_roster_xlsx"
scope: domain
domain_tag: frappe
---

# Frappe XLSX Import（xlsx 解析匯入律）
## 定義
$$\delta(\text{frappe-xlsx-import}) = \text{Receive}(xlsx\_bytes) \to \text{PreFlight}(\text{全量驗證，}\sim\exists\;\text{error} \to \text{ABORT}) \to \text{AliasMap}(\text{SHIFT\_ALIAS\_MAP}[alias] \in \{None, \_\_SWAP\_\_, ShiftType\}) \to \text{Upsert}(\text{衝突報錯不覆蓋};\;■\;None{\to}skip;\;▲\;swap\_flag) \to \text{Return}(\{success: int, errors: [\{row, employee, date, reason\}]\});\quad \text{UI 上傳} \in \text{frappe-page-create} \perp \text{dev seeding} \in \text{frappe-site-setup（references/data-provision.md）}$$
$$\text{Scope}: \texttt{@frappe.whitelist}\;\text{端點內的 xlsx 解析邏輯};\quad \text{UI 上傳元件} \notin \text{本 skill};\quad \text{docker seeding 腳本} \notin \text{本 skill}$$

適用場景：
- `import_roster_xlsx`：班表 xlsx → ShiftAssignment 批次建立
- `import_employees_xlsx`：人員 xlsx → Employee + User 批次建立

## 規則
$$R_1\,\text{PreFlight}: \text{Read ALL rows} \to \text{Validate ALL（全量掃描，}\neg\text{只驗頭幾行）} \to \begin{cases} \exists\;\text{error} & \to \text{ABORT（零寫入／零 upsert，回傳全錯誤清單，使用者必須修正 xlsx 後重新上傳）} \\ \sim\exists\;\text{error} & \to \text{Upsert} \end{cases}；\;\neg(\text{逐行 try/except upsert + 繼續下一行})\;\because\;\text{部分成功使資料不一致（自律）}$$
$$R_2\,\text{AliasMap}: \text{SHIFT\_ALIAS\_MAP}[alias] = \begin{cases} \texttt{None} & \to \text{skip（空班 / 休假，不建 ShiftAssignment）} \\ \texttt{"\_\_SWAP\_\_"} & \to \text{swap\_flag（換班標記，待人工確認）} \\ \text{string} & \to \text{Shift Type name（建 ShiftAssignment）} \end{cases}$$
$$\text{SHIFT\_ALIAS\_MAP MUST 定義在模組頂層（唯一映射）}；\;\text{新增班別前綴 MUST 更新此 dict，禁在業務邏輯裡做字串 if/elif 判斷}；\;\text{PreFlight MUST 確認 alias}\in\text{map，}alias\notin\text{map}\to\text{error（非 skip）}\;\because\;\text{單一 SSOT，避免散落 if/elif（自律）}$$
$$R_3\,\text{Upsert}: \text{衝突} \Rightarrow \text{報錯不覆蓋（不靜默覆蓋）}；\;\text{刪後匯入} = \text{唯一更新路徑}；\;\neg\,\text{`frappe.db.set_value`}\;\text{覆蓋既有 ShiftAssignment}（\text{破壞歷史記錄；換班只設 custom\_swap\_flag 不算覆蓋}）；\;\neg\,\text{`ignore_permissions=True`}\;(\text{繞過 frappe-api-design 的 PermissionGate 律})（\text{自律}）$$
$$R_4\,\text{Return} = \{"success": int, "errors": [\{"row": int, "employee": str, "date": str\text{(or null)}, "reason": str\}]\}；\;\text{`success` MUST 為實際寫入筆數（ABORT 時為 0）}；\;\text{`errors` MUST 完整（非截斷）}；\;\text{`reason` MUST 繁體中文}（\text{供前端直接顯示給使用者}）；\;\text{前端收到}\;\text{`errors.length > 0`}\;\text{MUST 顯示錯誤列表，禁靜默忽略（自律）}$$

## 架構
無獨立腳本；@frappe.whitelist 端點 import_roster_xlsx／import_employees_xlsx；權限依 frappe-api-design PermissionGate

## 流程
### 端點骨架（R₁）

Frappe v16 的 XLSX 讀取函式簽名為 `read_xlsx_file_from_attached_file(file_url=None, fcontent=None, filepath=None, *, read_only=False)`。Base64 上傳內容先解碼成 bytes，再透過 `fcontent` 傳入。函式回傳作用中工作表的儲存格值。

```python
import base64
import calendar

import frappe
from frappe.utils.xlsxutils import read_xlsx_file_from_attached_file


@frappe.whitelist()
def import_roster_xlsx(filedata, month):
    frappe.has_permission("Shift Assignment", throw=True)

    rows = read_xlsx_file_from_attached_file(
        fcontent=base64.b64decode(filedata), read_only=True
    )

    errors = []
    rows_to_upsert = []
    seen = set()   # 同檔已出現的（員工, 日期）
    days_in_month = calendar.monthrange(*map(int, month.split("-")))[1]

    # Phase 1：全量 Pre-flight（不寫 DB）
    for row_idx, row in enumerate(rows[1:], start=2):
        employee_alias, *shift_cols = row
        emp = _resolve_employee(employee_alias)
        if not emp:
            errors.append({"row": row_idx, "employee": employee_alias, "date": None, "reason": "找不到員工別名"})
            continue
        # ... 其餘欄位驗證
        for day, cell in enumerate(shift_cols, start=1):   # 第 n 欄＝month（YYYY-MM）第 n 日
            shift_type, is_swap, err = _resolve_shift(cell)
            if not err and shift_type is None and not is_swap:
                continue   # 空班／休假
            date = f"{month}-{day:02d}"
            if day > days_in_month:
                err = "該月沒有這一天"
            elif is_swap and not frappe.db.exists("Shift Assignment", {"employee": emp, "start_date": date}):
                err = "換班格沒有既有班表可標記"
            elif not err and not is_swap and frappe.db.exists("Shift Assignment", {"employee": emp, "start_date": date}):
                err = "已存在班表，請先刪除再匯入"
            elif not err and (emp, date) in seen:
                err = "同一檔案內員工與日期重複"
            if err:
                errors.append({"row": row_idx, "employee": employee_alias, "date": date, "reason": err})
                continue
            seen.add((emp, date))
            rows_to_upsert.append({"employee": emp, "date": date, "shift_type": shift_type, "is_swap": is_swap})

    # ❌ 禁止：有 error 繼續 upsert
    if errors:
        return {"success": 0, "errors": errors}

    # Phase 2：全量驗證通過，才執行 upsert
    success_count = 0
    for item in rows_to_upsert:
        if _upsert_shift(item["employee"], item["date"], item["shift_type"], item["is_swap"]):
            success_count += 1   # 只計實際寫入

    return {"success": success_count, "errors": []}
```

### 別名解析（R₂）
```python
SHIFT_ALIAS_MAP = {
    "早": "Morning Shift",
    "晚": "Night Shift",
    "大": "Extended Shift",
    "休": None,           # 休假 → skip
    "換": "__SWAP__",     # 換班 → 標記
    "":   None,           # 空白 → skip
}

def _resolve_shift(cell_value):
    """回傳 (shift_type_or_None, is_swap, error_or_None)"""
    alias = str(cell_value).strip() if cell_value is not None else ""
    if alias not in SHIFT_ALIAS_MAP:   # 先擋未知別名，不可當成休假略過
        return None, False, f"未知班別：{alias}"
    mapped = SHIFT_ALIAS_MAP[alias]
    if mapped is None:
        return None, False, None
    if mapped == "__SWAP__":
        return None, True, None
    return mapped, False, None
```

### 單筆 upsert（R₃）
```python
def _upsert_shift(employee, date, shift_type, is_swap):
    """回傳是否實際寫入"""
    # ■ None / skip
    if shift_type is None and not is_swap:
        return False

    existing = frappe.db.exists("Shift Assignment", {"employee": employee, "start_date": date})

    # ▲ swap_flag：只標記既有班表（沒有班表已在 Pre-flight 報錯）
    if is_swap:
        if not existing:
            return False
        frappe.db.set_value("Shift Assignment", existing, "custom_swap_flag", 1)
        return True

    # Pre-flight 已擋；此處防驗證後才新增的班表，throw 使整個請求回滾
    if existing:
        frappe.throw(f"衝突：{employee} {date} 已存在班表，請先刪除再匯入")

    doc = frappe.get_doc({
        "doctype": "Shift Assignment",
        "employee": employee,
        "shift_type": shift_type,
        "start_date": date,
        "end_date": date,
        "status": "Active"
    })
    doc.insert(ignore_permissions=False)
    return True
```

`■` None → skip（不建記錄）；`▲` `__SWAP__` → 設 `custom_swap_flag=1`（換班標記）

### 回傳範例（R₄）
```python
# 成功
{"success": 42, "errors": []}

# 失敗（Pre-flight ABORT）
{
    "success": 0,
    "errors": [
        {"row": 3, "employee": "護01", "date": "2026-06-01", "reason": "找不到員工別名"},
        {"row": 7, "employee": "護05", "date": None, "reason": "員工 ID 不存在"}
    ]
}
```
