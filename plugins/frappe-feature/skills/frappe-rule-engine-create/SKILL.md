---
name: frappe-rule-engine-create
description: "業務規則引擎（如工時合規）：check_compliance 介面+Redis 快取+hooks 非同步觸發律；≠ frappe-app-audit 的 App 合規審計。"
layer: 3
type: tool
context-cost: medium
user-invocable: false
blocked-by: []
blocks: []
references: [frappe-hook-create, frappe-doctype-create]
related: [frappe-api-design, frappe-permission-setup]
trigger-hint: "合規計算 / 工時警示 / 四週變形工時 / 合規引擎 / Compliance Override / check_compliance"
scope: domain
domain_tag: frappe
---

# Frappe Rule Engine Create（業務規則引擎建置律）
> 原名 `frappe-compliance-engine`（261019 改名）：本 skill 建的是**業務資料**的規則檢查（如排班工時是否違法），不是 App 本身是否合 frappe-contract——那是 `frappe-app-audit`。
## 定義
$$\text{Goal}=\text{建業務資料的規則檢查（如排班工時是否違法）}\;\neq\;\text{App 是否合 frappe-contract（歸 frappe-app-audit）}$$
## 規則
$$R_1:\;\text{規則檢查依律 1–3}；\;∵\;\text{同步阻塞會卡提交，key 不一致則快取失效}；\;\text{執行者：自律}$$
## 架構
無腳本；產出 compliance/engine.py、hooks.py doc_events；邊界見〈邊界宣告〉。
## 流程
---

## 邊界宣告
$$\text{Scope}: \text{合規計算邏輯} + \text{Redis 快取策略} + \text{hooks 觸發點};\quad \text{DocType JSON 建立} \notin \text{本 skill};\quad \text{Permission 矩陣} \notin \text{本 skill}$$

依賴 DocType：`Compliance Override Log`（由 frappe-doctype-create 建立）
依賴 Custom Field：`Department.custom_compliance_rule_set`（由 frappe-custom-field-create 建立）

---

## 律 1：check_compliance 介面律
$$\text{Interface}: check\_compliance(employee, month, rule\_set) \to List[Violation]$$

$$\text{Violation} = \{rule\_code: str,\; level: \text{"error"}\mid\text{"warning"},\; detail: str,\; date: str\text{(YYYY-MM-DD or null)}\}$$

```python
# {app}/{module}/compliance/engine.py
from typing import List, Dict, Optional
import frappe

def check_compliance(employee: str, month: str, rule_set: Optional[str] = None) -> List[Dict]:
    """
    檢查員工單月合規狀態。
    
    Args:
        employee: Employee.name
        month: 'YYYY-MM' 格式
        rule_set: 規則集名稱（None → 從 Department.custom_compliance_rule_set 讀取）
    
    Returns:
        List[Violation]：空串列表示合規
    """
    if rule_set is None:
        rule_set = _get_rule_set_for_employee(employee)

    violations = []

    if rule_set == "four_week_flex":
        violations.extend(_check_four_week_flex(employee, month))
    elif rule_set == "standard":
        violations.extend(_check_standard_hours(employee, month))
    # 未來規則集在此擴充

    return violations


def _get_rule_set_for_employee(employee: str) -> str:
    dept = frappe.db.get_value("Employee", employee, "department")
    rule_set = frappe.db.get_value("Department", dept, "custom_compliance_rule_set")
    return rule_set or "standard"


def _check_four_week_flex(employee: str, month: str) -> List[Dict]:
    """四週變形工時規則：每四週總工時 ≤ 160h"""
    # ... 計算邏輯
    violations = []
    # violations.append({"rule_code": "FLEX_OVERTIME", "level": "error", "detail": "...", "date": "2026-06-01"})
    return violations


def _check_standard_hours(employee: str, month: str) -> List[Dict]:
    """標準工時規則：單日 ≤ 12h，單週 ≤ 40h"""
    violations = []
    return violations
```

**律定義**：`rule_set` MUST 支援 `None`（自動從 Department 讀取）；`level` MUST 為 `"error"` 或 `"warning"`（禁止自定義字串）；`date` MUST 為 `"YYYY-MM-DD"` 或 `null`（月度規則違反無特定日期時）；合規回傳空串列 `[]`，禁止回傳 `None`。

**雙引擎切換**：

```python
# Department custom field 控制引擎切換（frappe-custom-field-create 負責建立此欄位）
# custom_compliance_rule_set: Select，選項：standard / four_week_flex
```

---

## 律 2：Redis key 格式律
$$\text{Cache}: key = \texttt{compliance:\{employee\}:\{yyyymm\}};\quad TTL = 3600s;\quad \text{invalidate on\_submit / on\_cancel}$$

```python
# compliance/engine.py
CACHE_TTL = 3600  # 1 小時

def get_compliance_cached(employee: str, month: str, rule_set: Optional[str] = None) -> List[Dict]:
    """帶快取的 check_compliance，供 API 端點呼叫"""
    cache_key = f"compliance:{employee}:{month.replace('-', '')}"  # e.g. compliance:EMP-001:202606

    cached = frappe.cache().get_value(cache_key)
    if cached is not None:
        return cached

    result = check_compliance(employee, month, rule_set)
    frappe.cache().set_value(cache_key, result, expires_in_sec=CACHE_TTL)
    return result


def invalidate_compliance_cache(employee: str, month: str):
    """on_submit / on_cancel 時清除快取"""
    yyyymm = month.replace("-", "")  # '2026-06' → '202606'
    cache_key = f"compliance:{employee}:{yyyymm}"
    frappe.cache().delete_key(cache_key)
```

**律定義**：key MUST 為 `compliance:{employee}:{yyyymm}`（yyyymm = 6 位數字，無連字符）；TTL MUST 為 3600s（禁止永不過期 key）；`on_submit`／`on_cancel` MUST 呼叫 `invalidate_compliance_cache`（快取失效律）；快取 Miss 時才呼叫 `check_compliance`（禁止命中後仍重算）。

---

## 律 3：hooks 觸發律
$$\text{Hooks}: doc\_events[\text{"Shift Assignment"}][\text{"on\_submit"}] \to frappe.enqueue(\text{非同步重算});\quad \text{同步阻塞} \Rightarrow \text{FORBIDDEN}$$

**hooks.py 設定**（由 frappe-hook-create 負責 append）：

```python
# {app}/hooks.py
doc_events = {
    "Shift Assignment": {
        "on_submit": "{app}.{module}.compliance.hooks.on_shift_submit",
        "on_cancel": "{app}.{module}.compliance.hooks.on_shift_cancel",
    }
}
```

**hooks 實作**：

```python
# {app}/{module}/compliance/hooks.py
import frappe
from frappe.utils import get_datetime


def on_shift_submit(doc, method):
    """Shift Assignment 提交後，非同步重算合規"""
    month = str(doc.start_date)[:7]  # 'YYYY-MM'
    frappe.enqueue(
        "{app}.{module}.compliance.engine.recalculate_and_cache",
        queue="short",
        timeout=300,
        employee=doc.employee,
        month=month,
        enqueue_after_commit=True  # 確保 transaction commit 後才執行
    )


def on_shift_cancel(doc, method):
    """Shift Assignment 取消後，清除快取強制重算"""
    from {app}.{module}.compliance.engine import invalidate_compliance_cache
    month = str(doc.start_date)[:7]
    invalidate_compliance_cache(doc.employee, month)


def recalculate_and_cache(employee: str, month: str):
    """background job：重算並寫入快取"""
    from {app}.{module}.compliance.engine import check_compliance, CACHE_TTL
    cache_key = f"compliance:{employee}:{month.replace('-', '')}"
    result = check_compliance(employee, month)
    frappe.cache().set_value(cache_key, result, expires_in_sec=CACHE_TTL)
```

**律定義**：MUST 使用 `frappe.enqueue`（非同步），禁止在 `on_submit` hook 內同步呼叫 `check_compliance`；MUST 設定 `enqueue_after_commit=True`（確保 Shift Assignment 已 commit 才重算）；queue MUST 為 `"short"`（合規計算屬短期任務）；`on_cancel` 清除快取即可，不需立即重算（使用者查看時 miss 觸發重算）。

**Compliance Override Log 最小欄位律**（由 frappe-doctype-create 負責建立 DocType）：

| 欄位 | 類型 | 必填 | 說明 |
|---|---|---|---|
| `employee` | Link (Employee) | ✅ | 被覆蓋對象 |
| `month` | Data | ✅ | 'YYYY-MM' 格式 |
| `rule_code` | Data | ✅ | 被覆蓋的違規代碼 |
| `override_reason` | Small Text | ✅ | 覆蓋理由（主管填寫） |
| `override_by` | Link (User) | ✅ | 覆蓋者（自動填入） |
| `override_date` | Date | ✅ | 覆蓋日期（自動填入） |

> 合規引擎讀取此 DocType 時，MUST 過濾已覆蓋的 violation（不顯示於 badge）。

---

$$\delta(\text{frappe-rule-engine-create}) = \text{Interface}(check\_compliance(employee, month, rule\_set) \to List[Violation\{rule\_code, level\in\{error,warning\}, detail, date\}]) \to \text{Cache}(key=\texttt{compliance:\{emp\}:\{yyyymm\}},\; TTL=3600s,\; invalidate\;\text{on\_submit/on\_cancel}) \to \text{Hooks}(doc\_events[\text{Shift Assignment}][\text{on\_submit}] \to frappe.enqueue(\text{非同步}, enqueue\_after\_commit=True));\quad \text{DocType JSON} \in \text{frappe-doctype-create} \perp \text{Permission} \in \text{frappe-permission-setup}$$
