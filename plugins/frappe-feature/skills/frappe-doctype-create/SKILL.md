---
name: frappe-doctype-create
description: "建立/修改 DocType：fields/permissions/naming_rule + migrate。"
argument-hint: "<doctype-name> --app <app-name> [--mode new|modify] [--single] [--child]"
layer: 1
type: crud
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-app-scaffold, frappe-custom-field-create]
scope: domain
domain_tag: frappe
---

# frappe-doctype-create
## 定義
$$\text{DocTypeCreate} = \text{NamingCheck} \to \text{Mode}(\text{new} \mid \text{modify}) \to \text{SchemaDefine} \to \text{PermissionsSet} \to \text{MigrateHint} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{DocType 名稱不得為全域通用詞，Link 欄位 options 非空，子表與權限在 migrate 前定義完}；\;∵\;\text{通用詞與空 options 於 bench migrate 時衝突或失敗}；\;\text{執行者：自律}$$
## 架構
references frappe-contract；無腳本／hook，產出 DocType JSON；關聯 frappe-app-scaffold、frappe-custom-field-create。

## Step 1: NamingCheck（命名律前置驗證）
$$\text{DocTypeName}: \text{App功能前綴} + \text{語意名};\quad \text{禁止全域通用詞（L4）}$$

$$\text{ForbiddenNames} = \{Project,\; Task,\; User,\; Item,\; Employee,\; Customer,\; Supplier,\; Address,\; Contact\}$$

$$\text{DocTypeName} \in \text{ForbiddenNames} \to \text{ABORT（全域通用詞衝突風險，L4違反）}$$

$$\text{GoodExamples} = \{MC\;Patient\;Record,\; SM\;Attendance\;Log,\; LEO\;Service\;Request\}$$

驗證步驟：
1. 確認 DocType 名稱包含 App 功能前綴（如 `MC `、`SM `、`ACME `）
2. 確認未使用全域通用詞（與 frappe/erpnext 核心 DocType 衝突）
3. 確認格式為 Title Case（Frappe 慣例）

## Step 2: Mode 判斷
$$\text{Mode} = \begin{cases}
\text{new} & \to \text{UI路徑建立} \mid \text{直接寫 JSON} \\
\text{modify} & \to \text{讀取現有 JSON} \to \text{Edit} \to \text{bench migrate}
\end{cases}$$

$$\text{JSONPath} = \texttt{apps/\{app\}/\{app\}/\{module\}/doctype/\{name\_snake\}/\{name\_snake\}.json}$$

> modify 模式：MUST 先 `Read` 現有 JSON，再進行 Edit，禁止根據猜測直接寫入。

## Step 3: SchemaDefine（JSON Schema 定義）—— new 模式
$$\text{新建模式}: \text{完整 JSON 從骨架定義};\quad \text{modify 模式}: \text{讀取現有 JSON} \to \text{Edit 目標欄位} \to \text{跳至 Step 6（MigrateHint）}$$

$$\text{DocTypeJSON} = \text{RequiredFields} \times \text{FieldDefs}[\;] \times \text{NamingRule} \times \text{Permissions}[\;]$$

### 3.1 必要頂層欄位
$$\text{RequiredFields} = \{name,\; doctype{:}"DocType",\; module\}$$

標準骨架：

```json
{
  "doctype": "DocType",
  "module": "{Module Name}",
  "name": "{DocType Name}",
  "issingle": 0,
  "istable": 0,
  "track_changes": 1,
  "fields": [],
  "permissions": [],
  "actions": [],
  "links": [],
  "naming_rule": "Expression",
  "autoname": "MC-PAT-.####"
}
```

### 3.2 fieldtype 常用列表
$$\text{FieldType} \in \{Data,\; Link,\; Int,\; Float,\; Currency,\; Date,\; Datetime,\; Select,\; Table,\; Text\;Editor,\; Attach,\; Check,\; Small\;Text,\; Long\;Text,\; Section\;Break,\; Column\;Break\}$$

| fieldtype | 說明 | 必填附加欄 |
|---|---|---|
| `Data` | 單行文字 | — |
| `Link` | 關聯其他 DocType | `options`（目標 DocType）|
| `Select` | 下拉選單 | `options`（換行分隔選項）|
| `Table` | 子表格（Child DocType）| `options`（Child DocType 名）|
| `Int` / `Float` / `Currency` | 數字 | — |
| `Date` / `Datetime` | 日期 | — |
| `Text Editor` | 富文本 | — |
| `Attach` | 附件 | — |
| `Check` | 布林勾選 | — |
| `Section Break` | 分區（不存資料）| — |

### 3.3 Link 欄位律
$$\text{Link.options} \neq \emptyset;\quad \text{options} = \text{目標DocType名稱（MUST填寫）}$$

```json
{
  "fieldname": "patient",
  "fieldtype": "Link",
  "label": "病患",
  "options": "MC Patient Record",
  "reqd": 1
}
```

### 3.4 naming_rule 類型
| `naming_rule` | `autoname` 範例 | 說明 |
|---|---|---|
| `Expression` | `MC-PAT-.####` | 固定前綴與流水號 |
| `By "Naming Series" field` | `naming_series:` | 依 `naming_series` 欄位的值選用流水號序列 |
| `By fieldname` | `field:patient_id` | 以既有的 `patient_id` 欄位值命名 |
| `Random` | `hash` | 產生短的隨機名稱 |
| `UUID` | `UUID` | 產生 UUID |
| `Autoincrement` | `autoincrement` | 使用資料庫序號 |

## Step 4: PermissionsSet（權限設定）
$$\text{Permissions}_{min} = \text{System Manager} \times \{read,\; write,\; create,\; delete,\; submit,\; cancel\}$$

```json
{
  "permissions": [
    {
      "role": "System Manager",
      "read": 1,
      "write": 1,
      "create": 1,
      "delete": 1,
      "submit": 0,
      "cancel": 0,
      "report": 1,
      "export": 1,
      "import": 1,
      "print": 1,
      "email": 1
    }
  ]
}
```

$$\text{AdditionalRoles}: \text{依業務需求追加（如 Clinic Staff, Nurse, Doctor）}$$

## Step 5: ChildDocType（子表格）
$$\text{ChildDocType} = \text{istable}: 1;\quad \text{命名律}: \text{父DocType名} + \text{Detail/Item/Row}$$

$$\text{父DocType.fields} \ni \{fieldtype: "Table",\; options: \text{ChildDocType名}\}$$

子表格 DocType 骨架差異：
- `"istable": 1`
- 不需 `naming_rule`（由父記錄管理）

## Step 6: MigrateHint（bench migrate 提醒）
$$\text{DocTypeModified} \to \text{MUST: bench migrate} \to \text{資料庫 schema 更新}$$

$$\sim\text{bench migrate} \to \text{UI 顯示舊欄位，資料庫 schema 不一致}$$

執行方式（依部署模式）：
- **bench-direct**: `bench --site {site} migrate`
- **Docker**: `docker exec {backend-container} bench --site {site} migrate`

> 觸發 `frappe-bench-ops`（若已存在）或直接執行上述指令。

## Confirm
```
✅ frappe-doctype-create

DocType：  {DocType Name}
App：      {app-name}
Module：   {module}
模式：     {new | modify}

Schema：
  欄位數：   {N} 個
  naming_rule：{Expression | By fieldname | ...}
  autoname：  {pattern}
  track_changes：是

Permissions：
  System Manager：完整權限 ✅
  其他角色：{list | 無}

下一步：
  → bench migrate（MUST，立即執行）
  → frappe-custom-field-create  若需擴展已安裝 DocType
```

---

$$\delta(\text{frappe-doctype-create}) = \text{NamingCheck}(L_4) \to \text{Mode}(\text{new}/\text{modify}) \to \text{JSON}(\text{fields+naming\_rule+permissions}) \to \text{MigrateHint} \to \text{Confirm}$$
