---
name: frappe-doctype-deprecate
description: "DocType 廢棄：disabled標記+has_permission攔截+PermissionQuery+遷移律+fixtures清理。三層存取控制。"
layer: 1
type: crud
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-doctype-create, frappe-app-migrate, frappe-permission-setup]
scope: domain
domain_tag: frappe
---

# Frappe DocType Deprecate（元件廢棄）
## 定義
$$\text{Deprecate} = \text{DataDecision} \xrightarrow{} \text{Mark}(disabled) \xrightarrow{} \text{AccessControl}(L1 \cdot L2 \cdot L3) \xrightarrow{} \text{Block}(\text{frappe.throw}) \xrightarrow{} \text{Patch} \xrightarrow{} \text{FixturesClean}$$
## 規則
$$R_1:\;\text{廢棄＝disabled 標記＋三層存取控制＋patch，不刪除資料，舊文件僅 System Manager 可讀}；\;∵\;\text{deprecate 不等於 delete，歷史資料與恢復路徑須保留}；\;\text{執行者：自律}$$
## 架構
無腳本／hook；產出 patch、hooks.py 攔截與 fixtures 清理；遷移目標見 frappe-doctype-create。

$$\text{AccessControl}: L1(\text{has\_permission}) \cdot L2(\text{disabled, Link隱藏}) \cdot L3(\text{PermissionQuery, ListFilter})$$

$$\text{AI Core律}: \text{deprecate} \neq \text{delete};\quad \text{舊 Document 僅 System Manager 可讀，禁止強制刪除}$$

---

## Step 1：資料遷移律（前置決策）
$$\text{DataDecision}: \text{廢棄前} \Rightarrow \text{確認現有資料方案}(\text{保留}\mid\text{遷移至新DocType})$$

```python
# 確認現有資料數量
count = frappe.db.count("{DocType}")
print(f"現有 {DocType} 筆數：{count}")

# 若需遷移至新 DocType
if count > 0:
    # 決策：保留（只標廢棄）或遷移（搬至新 DocType）
    # 遷移範例：
    for doc in frappe.get_all("{DocType}", fields=["name", "field_a", "field_b"]):
        new_doc = frappe.new_doc("{NewDocType}")
        new_doc.old_ref = doc.name
        new_doc.field_a = doc.field_a
        new_doc.insert()
```

---

## Step 2：廢棄標記（disabled + is_deprecated）
$$\text{Mark}: \text{DocType JSON} \xrightarrow{} \{disabled=1,\; is\_deprecated=1,\; deprecated\_since,\; deprecated\_reason\}$$

$$\text{disabled律}: \text{Frappe 原生欄位；Link Field 搜尋自動排除 disabled=1 資料（L2 存取控制內建）}$$

在 DocType JSON 加入欄位定義（若尚未有 `disabled` 欄位）：

```json
{
  "fieldname": "disabled",
  "fieldtype": "Check",
  "label": "Disabled",
  "default": "0",
  "in_list_view": 0
}
```

執行廢棄標記（patch 或手動）：

```python
frappe.db.set_value("{DocType}", {"name": ["is", "set"]}, {
    "disabled": 1,
    "is_deprecated": 1,
    "deprecated_since": frappe.utils.today(),
    "deprecated_reason": "{原因}"
})
frappe.db.commit()
```

---

## Step 3：三層存取控制（AccessControl L1/L2/L3）
$$L1: \text{has\_permission} \to \text{URL直連/API呼叫} \xrightarrow{\text{非SystemManager}} 403$$

$$L2: disabled=1 \to \text{Link Field 搜尋自動排除（Frappe 原生）}$$

$$L3: \text{PermissionQuery} \to \text{List View 預設不顯示廢棄資料}$$

### L1：has_permission hook（擋 URL 直連）
在 `hooks.py` 註冊：

```python
has_permission = {
    "{DocType}": "{app}.{module}.doctype.{doctype}.{doctype}.has_permission"
}

permission_query_conditions = {
    "{DocType}": "{app}.{module}.doctype.{doctype}.{doctype}.get_permission_query_conditions"
}
```

在 `{doctype}.py` 實作：

```python
def has_permission(doc, ptype, user=None, debug=False):
    if not (doc.get("disabled") or doc.get("is_deprecated")):
        return True
    return ptype == "read" and "System Manager" in frappe.get_roles(user)


def get_permission_query_conditions(user):
    if "System Manager" in frappe.get_roles(user):
        return ""
    return "`tab{DocType}`.`disabled` != 1"
```

封存時將 `disabled` 一併設為 1，讓列表條件和標準 Link 搜尋都能排除該筆資料。Hook 回傳 `True` 時仍須通過角色權限檢查，請保留 System Manager 的讀取權限。封存時也要撤銷既有的文件分享，並移除該 DocType 的分享權限，因為框架在一般權限檢查未通過時還會檢查分享。內建管理員帳號由框架直接放行。

### 攔截新建操作（validate hook）
$$\text{Block}: \text{validate} \xrightarrow{\text{is\_new()}} \text{frappe.throw};\quad \text{舊資料唯 System Manager 可讀}$$

```python
class {DocType}(Document):
    def validate(self):
        if self.is_new():
            frappe.throw(
                _("{DocType} 已廢棄，請改用 {NewDocType}。"),
                frappe.ValidationError
            )
```

---

## Step 4：移除 Navigation Menu Entry
從對應的 Workspace Sidebar 移除廢棄 DocType 的連結。若另有專用 Desktop Icon，依發布方式清理該圖示。

- 標準 Desktop Icon 由 App 套件內的 `desktop_icon/{label_snake}.json` 匯入。移除該圖示的 JSON，並確認來源 Workspace 也已移除該導覽入口。
- 若 App 用 `hooks.py` 的通用 fixtures 發布 Desktop Icon，以圖示的 `name` 篩選。更新 `fixtures` 設定與匯出的 JSON，只排除廢棄圖示。
- 匯入只會處理現有檔案。對已部署的站台，在 patch 以 `frappe.delete_doc("Desktop Icon", "{icon_name}", ignore_missing=True)` 清理該圖示，並確認導覽上已移除。

---

## Step 5：Patch 撰寫（歷史記錄）
$$\text{Patch}: \text{apps/{app}/{app}/patches/{version}/} \xrightarrow{} \text{deprecate\_patch.py} \xrightarrow{} \text{patches.txt}$$

建立 Patch 檔：`apps/{app}/{app}/patches/{version}/deprecate_{doctype}.py`

```python
# apps/{app}/{app}/patches/v1_0/deprecate_{doctype}.py
"""
Deprecate {DocType} - 廢棄舊 DocType，改用 {NewDocType}
"""

import frappe

def execute():
    """標記 {DocType} 為廢棄狀態"""
    # 記錄廢棄時間點
    frappe.db.set_value(
        "DocType", "{DocType}",
        "description",
        f"[DEPRECATED {frappe.utils.today()}] 請改用 {NewDocType}"
    )
    frappe.db.commit()
    print("DocType {DocType} 已標記為廢棄")
```

將下列 dotted path 加入 `apps/{app}/{app}/patches.txt` 的 `[post_model_sync]` 區段。

```
{app}.patches.v1_0.deprecate_{doctype}
```

---

## Step 6：Fixtures 清理
$$\text{FixturesClean}: \text{移除已廢棄 DocType 的 Custom Field fixtures}$$

```bash
# 確認哪些 Custom Field 屬於廢棄 DocType
grep -l '"dt": "{DocType}"' {app}/fixtures/custom_field.json

# 編輯 fixtures/custom_field.json，移除對應項目
# 重新匯出
bench --site {site} export-fixtures --app {app}
git add {app}/fixtures/
git commit -m "chore: remove deprecated {DocType} fixtures"
```

---

## Step 7：恢復路徑
$$\text{Restore}: \text{移除 deprecate patch} \to \text{移除 frappe.throw} \to \text{重新加入 menu} \xrightarrow{} \text{bench migrate}$$

```bash
# 恢復步驟
# 1. 移除 patches.txt 中的 deprecate patch
# 2. 移除 DocType.validate() 中的 frappe.throw
# 3. 重新加入 Navigation menu
# 4. bench --site {site} migrate
# 5. 清除 cache
bench --site {site} clear-cache
bench restart
```

---

$$\delta(\text{frappe-doctype-deprecate}) = \text{DataDecision} \to \text{Mark}(disabled \cdot is\_deprecated) \to L1(\text{has\_permission}) \cdot L2(disabled) \cdot L3(\text{PermissionQuery}) \to \text{Block}(\text{frappe.throw, 新建}) \to \text{RemoveMenu} \to \text{Patch} \to \text{FixturesClean} \xrightarrow{\neq delete} \text{SystemManager-only}$$
