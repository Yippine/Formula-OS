---
name: frappe-custom-field-create
description: "Custom Field 擴展：前綴＋insert_after＋fixtures 帶 filter 或程式化建立。"
argument-hint: "<target-doctype> --app <app-name> --fieldname <name> --fieldtype <type> [--after <fieldname>]"
layer: 1
type: crud
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-doctype-create, frappe-app-scaffold]
scope: domain
domain_tag: frappe
---

# frappe-custom-field-create
## 定義
$$\text{CustomFieldCreate} = \text{CoreProtect} \to \text{NamingCheck} \to \text{InsertAfterCheck} \to \text{FieldDefine} \to \text{FixturesObligation} \to \text{ExportFixtures} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{目標為核心 App DocType 只走 Custom Field，fieldname 帶 App 前綴且 insert_after 非空，fixtures 必匯出}；\;∵\;\text{直接改核心 JSON 或無前綴會在升級／共用 bench 時衝突或遺失}；\;\text{執行者：自律}$$
## 架構
references frappe-contract；無腳本／hook，產出 Custom Field＋fixtures；關聯 frappe-doctype-create、frappe-app-scaffold。

> **背景**：Custom Field 是對已安裝 App DocType 的非侵入式擴展機制。禁止修改 frappe/erpnext 核心 DocType 原始 JSON（L3），Custom Field 是唯一合規的客製化路徑。

## Step 1: CoreProtect（核心保護律確認）
$$\text{TargetDocType} \in \{apps/frappe/\ldots,\; apps/erpnext/\ldots\} \to \text{READONLY}$$

$$\text{合規路徑}: \text{Custom Field doctype} \mid \text{Customize Form UI};\quad \text{禁止直接編輯核心 JSON（L3）}$$

確認步驟：
1. 識別目標 DocType 屬於哪個 App（frappe 核心 / erpnext / 自有 App）
2. 若目標為自有 App DocType：建議改用 `frappe-doctype-create --mode modify`（更乾淨）
3. 若目標為核心 App DocType：MUST 使用 Custom Field（本 skill 範疇）

$$\text{SelfAppDocType} \to \text{推薦}: frappe\text{-}doctype\text{-}create\;(\text{--mode modify});\quad \text{Custom Field 仍可用但非最佳}$$

## Step 2: NamingCheck（fieldname 命名律）
$$\text{fieldname}: \{app\_prefix\}\_\{name\};\quad \text{前綴} = \text{App 簡碼（如 mc\_, sm\_, {org}\_）}$$

$$\sim\text{前綴} \to \text{ABORT（命名衝突風險，共用伺服器 bench migrate 爆炸，L4違反）}$$

| 正確範例 | 錯誤範例 | 問題 |
|---|---|---|
| `mc_patient_id` | `patient_id` | 無前綴，衝突風險 |
| `sm_attendance_type` | `type` | 全域通用詞 |
| `{org}_service_code` | `service_code` | 無前綴，多 App 安裝後衝突 |

$$\text{AppPrefix} \leftarrow \text{hooks.py.app\_name}[0:2\text{-}4];\quad \text{如 my\_clinic} \to mc\_,\; smart\_mgmt \to sm\_$$

## Step 3: InsertAfterCheck（定位律）
$$\text{insert\_after} \neq \emptyset;\quad \text{禁止}: insert\_after = ""（位置不確定，UI 呈現混亂）$$

$$\text{InsertAfter 取得}: \text{Customize Form UI} \to \text{查看現有 fieldname} \mid \text{Read DocType JSON} \to \text{取最後一個 fieldname}$$

確認步驟：
1. 開啟 Frappe UI → Customize Form → 選擇目標 DocType
2. 確認要插入在哪個欄位之後（記錄其 fieldname）
3. 若插入在最後：使用最後一個非 Section/Column Break 的 fieldname

$$\text{SectionBreak}: \text{可用 Section Break fieldname 作為 insert\_after（插入該 Section 首位）}$$

## Step 4: FieldDefine（Custom Field 定義）
### 4.1 建立路徑 A：UI（Customize Form）
$$\text{UI路徑}: \text{Frappe UI} \to \text{Customize Form} \to \text{選 DocType} \to \text{Add Field} \to \text{填寫欄位定義} \to \text{Save}$$

步驟：
1. 前往 Customize Form（搜尋或 v16 `/desk/customize-form`；v15 `/app/customize-form`）
2. 選擇目標 DocType
3. 點擊「Add Field」
4. 填入 fieldname、label、fieldtype、insert_after 等
5. 儲存

### 4.2 建立路徑 B：API/腳本（直接插入 Custom Field doctype）
$$\text{API路徑}: \text{frappe.get\_doc}(\{doctype: "Custom Field",\; ...\}) \to \text{insert}()$$

```python
import frappe

def create_custom_field():
    if not frappe.db.exists("Custom Field", "{Target DocType}-{fieldname}"):
        frappe.get_doc({
            "doctype": "Custom Field",
            "dt": "{Target DocType}",           # 目標 DocType
            "fieldname": "{app_prefix}_{name}", # L4 命名律
            "label": "{顯示標籤}",
            "fieldtype": "{fieldtype}",          # 見 fieldtype 列表
            "insert_after": "{existing_fieldname}",  # MUST 指定，非空
            "options": "{若 Link/Select/Table 需填}",
            "reqd": 0,                           # 1=必填
            "in_list_view": 0,
            "in_standard_filter": 0
        }).insert(ignore_permissions=True)
        frappe.db.commit()
```

### 4.3 fieldtype 與 options 對照
$$\text{fieldtype} \in \{Data,\; Link,\; Int,\; Float,\; Date,\; Select,\; Table,\; Text\;Editor,\; Attach,\; Check,\; Small\;Text\}$$

| fieldtype | options 必填？ | 說明 |
|---|---|---|
| `Link` | 是（目標 DocType）| 關聯 DocType |
| `Select` | 是（換行分隔選項）| 下拉選單 |
| `Table` | 是（Child DocType）| 子表格 |
| `Data` / `Int` / `Float` / `Date` | 否 | 一般欄位 |
| `Attach` | 否 | 附件上傳 |
| `Check` | 否 | 布林勾選 |

## Step 5: FixturesObligation（fixtures 強制律）
$$\text{CustomField} \not\in \text{fixtures} \to \text{他人 bench migrate 後 Custom Field 消失（L5違反）}$$

$$\text{MUST}: hooks.py[\text{fixtures}] \ni \{dt: \texttt{"Custom Field"},\; filters: [[\texttt{"dt"},\texttt{"="},\text{TargetDocType}]]\}\;\vee\;\text{ProgrammaticPath（上架 App 優先）}$$

修改 `apps/{app-name}/{app-name}/hooks.py`，新增 fixtures 條目：

```python
# hooks.py
fixtures = [
    # 若 fixtures 原本為空列表，替換為：
    {
        "dt": "Custom Field",
        "filters": [["dt", "=", "{Target DocType}"]]
    },
    # 若有多個目標 DocType，逐條追加：
    {
        "dt": "Custom Field",
        "filters": [["dt", "=", "{Another DocType}"]]
    }
]
```

$$\text{裸字串 }fixtures = [\texttt{"Custom Field"}] \to \text{FORBIDDEN（會帶走全站所有 App 的欄位；L11 M3a）}$$

### 5.1 ProgrammaticPath（上架 App 優先；L5 ForceOverwrite）
$$\text{ProgrammaticPath} = \texttt{create\_custom\_fields}(\{dt: [field]\},\;update{=}True) \times field.module{=}\text{自家模組} \to \text{掛 }after\_install \cup after\_migrate（\text{冪等}）\to \text{解除安裝時框架依 module 自動清除}$$

```python
# {app}/setup/custom_fields.py
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

CUSTOM_FIELDS = {
    "{Target DocType}": [
        {"fieldname": "{app_prefix}_{name}", "label": "{Label}", "fieldtype": "Data",
         "insert_after": "{existing_fieldname}", "module": "{AppModule}"},
    ],
}

def sync():
    create_custom_fields(CUSTOM_FIELDS, update=True)

# {app}/hooks.py
after_install = "{app}.setup.custom_fields.sync"
after_migrate = ["{app}.setup.custom_fields.sync"]
```

> 走 ProgrammaticPath 者不再把同一批欄位放進 fixtures（避免兩處 SSOT）；Step 6 改為 commit `custom_fields.py`。

## Step 6: ExportFixtures（立即導出至 Git）
$$\text{ExportTiming}: \text{每次新增 Custom Field 後} \to \text{立即 bench export-fixtures} \to \text{Git commit}$$

$$\sim\text{export} \to \text{fixtures 僅存 DB，不在 Git，他人 migrate 後消失（L5致命違反）}$$

執行方式（依部署模式）：

- **bench-direct**: `bench --site {site} export-fixtures`
- **Docker**: `docker exec {backend-container} bench --site {site} export-fixtures`

導出後確認：
```
apps/{app-name}/{app-name}/fixtures/
  custom_field.json   ← 驗證包含新增的 Custom Field
```

然後執行 git-stage 並 commit：
```
git add apps/{app-name}/{app-name}/fixtures/custom_field.json
git add apps/{app-name}/{app-name}/hooks.py
git commit -m "feat: add custom field {fieldname} to {Target DocType}"
```

## Confirm
```
✅ frappe-custom-field-create

目標 DocType：{Target DocType}
App：         {app-name}
fieldname：   {app_prefix}_{name}（L4 命名律 ✅）
fieldtype：   {fieldtype}
insert_after：{existing_fieldname}（L4 定位律 ✅）
options：     {value | —}

Fixtures律（L5）：
  hooks.py fixtures：已更新 ✅
  bench export-fixtures：{已執行 | MUST 執行}
  custom_field.json：{已導出 | 待確認}
  Git commit：{已完成 | 待執行}

核心保護律（L3）：
  未修改核心 JSON ✅

下一步：
  → Git commit fixtures（若尚未執行）
  → bench migrate（若透過 API 路徑建立）
  → frappe-bench-ops clear-cache（UI 更新生效）
```

---

$$\delta(\text{frappe-custom-field-create}) = \text{CoreProtect}(L_3) \to \text{NamingCheck}(L_4:\{app\_prefix\}\_\{name\}) \to \text{InsertAfter}(\neq\emptyset) \to \text{FieldDefine}(\text{UI}\mid\text{API}) \to \text{fixtures}(L_5:\text{hooks.py},\;dt\text{ 鍵}+filters) \vee \text{ProgrammaticPath}(\texttt{create\_custom\_fields},\;module{=}\text{自家}) \to \text{export-fixtures} \to \text{Confirm}$$
