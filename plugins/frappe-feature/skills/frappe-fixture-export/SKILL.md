---
name: frappe-fixture-export
description: "bench export-fixtures + Git 版本律：hooks.py 宣告（必帶 filter）→ fixtures/ → commit；上架 App 禁 Role／Workspace／Desktop Icon／Page／原生 Single。"
layer: 1
type: crud
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-custom-field-create, frappe-app-deploy]
scope: domain
domain_tag: frappe
---

# Frappe Fixture Export（Fixture 匯出與版本管理）

## 定義

$$\text{FixtureExport} = \text{hooks.py}(\text{fixtures 宣告}) \xrightarrow{} \text{bench export-fixtures} \xrightarrow{} \text{git add fixtures/} \xrightarrow{} \text{commit}(\text{chore})$$

## 規則
$$\text{命名律}: \texttt{export} \succ \texttt{create};\quad \text{Fixture} = DB \xrightarrow{\text{匯出}} Git;\quad \sim\text{從無建立}$$

## 架構
契約：frappe-contract｜連線：frappe-custom-field-create、frappe-app-deploy

## Step 1：hooks.py Fixtures 宣告律

$$\text{Declare}: \text{fixtures} = [\{dt, filters\}];\quad \text{frappe-contract}(L_5): \text{必宣告} \Rightarrow \text{可匯出}$$

$$\text{FilterLaw（L11 M3a/M3b，強制）}: \forall\,f \in fixtures \to f\text{ 為 dict} \wedge f.filters \neq \emptyset；\;\text{裸字串（如 }\texttt{"Custom Field"}\text{）} \to \text{FORBIDDEN}$$

$$\text{NativeBan}: \{Workspace,\;Desktop\,Icon,\;Role\} \text{ 只准匯出本 App 擁有者（module/app 屬本 App 或名稱帶 App 前綴）}；\;\text{ERPNext/HRMS/Frappe 原生項} \to \text{FORBIDDEN}$$

$$\text{ForceOverwriteNote}: \text{fixtures 每次 migrate 以 }force{=}True\text{ 匯入} \Rightarrow \text{DB 上被平台或使用者改過的值一律被蓋回}$$

$$\text{ListedBan（上架 App，L5／L11 M14）}: \{Role,\;Workspace,\;Desktop\,Icon,\;Page,\;\text{原生 Single}\} \notin fixtures \to \begin{cases} Role & \to \text{after\_install}\cup\text{after\_migrate 冪等只補缺（frappe-permission-setup）} \\ Workspace／Desktop\,Icon & \to \text{標準檔（frappe-workspace-customize RolesGateLaw）} \\ Page & \to \text{標準檔 }standard{=}Yes\text{（frappe-page-create；fixtures 的 Page 需 developer\_mode 才能匯入）} \\ \text{原生 Single} & \to \text{平台開站設定（frappe-site-setup）} \end{cases}$$

> 單機部署（無 `marketplace.json`）仍可照 NativeBan 匯出自家 Role／Workspace／Desktop Icon；上架 App 只留 Custom Field、Property Setter、Workflow、Custom DocPerm 與自家 DocType 資料（皆帶 filter），Custom Field 另優先程式化（frappe-custom-field-create ProgrammaticPath）。

在 `{app}/hooks.py` 中宣告要匯出的 Fixture 類型與過濾條件（每條都必須有 filters）：

```python
# {app}/hooks.py
fixtures = [
    # Custom Field（依模組過濾，避免匯出其他 app 的欄位）
    {
        "dt": "Custom Field",
        "filters": [["module", "=", "{AppModule}"]]
    },
    # Property Setter（依 DocType 前綴過濾）
    {
        "dt": "Property Setter",
        "filters": [["doc_type", "like", "{Prefix}%"]]
    },
    # Workflow（審批流）
    {
        "dt": "Workflow",
        "filters": [["document_type", "like", "{Prefix}%"]]
    },
    # Role／Workspace／Desktop Icon／Page：上架 App 禁入 fixtures（ListedBan）；
    # 單機部署才可加 {"dt": "Role", "filters": [["name", "like", "{app_slug}: %"]]} 等自家條目
    # Custom DocPerm（自訂文件權限）
    {
        "dt": "Custom DocPerm",
        "filters": [["parent", "like", "{Prefix}%"]]
    },
]
```

## Step 2：必匯出的 Fixture 類型

| Fixture 類型 | 用途 | 不匯出後果 |
|-------------|------|----------|
| `Custom Field` | 自訂欄位定義（上架 App 優先 `create_custom_fields`） | 新環境無欄位，資料遺失 |
| `Property Setter` | 欄位屬性覆蓋 | 必填/隱藏/唯讀設定消失 |
| `Workflow` | 審批流程定義 | 業務流程中斷 |
| `Role` | 角色名稱（**僅單機**；上架 App 改程式冪等建立） | 權限設定全部失效 |
| `Custom DocPerm` | 自訂文件權限 | 權限矩陣消失 |

## Step 3：bench export-fixtures 執行

```bash
# 標準匯出（至 {app}/fixtures/ 目錄）
bench --site {site} export-fixtures

# 指定 app（多 app 環境）
bench --site {site} export-fixtures --app {app}

# 確認匯出結果
ls apps/{app}/{app}/fixtures/
```

匯出後 `fixtures/`（位於 `{app}/{app}/`）含 `custom_field.json`、`property_setter.json`、`workflow.json`、`role.json`（僅單機部署）、`custom_docperm.json`。

## Step 4：Git 版本律（匯出後立即 commit）

$$\text{GitLaw}: \text{export} \Rightarrow \text{git add fixtures/} \to \text{git diff fixtures/} \to \text{confirm} \to \text{git commit}$$

```bash
# Step 1：版本比對（確認無意外變動）
git diff apps/{app}/{app}/fixtures/

# Step 2：確認無問題後暫存
git add apps/{app}/{app}/fixtures/

# Step 3：commit（使用 chore 前綴）
git commit -m "chore: export fixtures"

# 如有新增的 Fixture 類型
git commit -m "chore: export fixtures - add Workflow fixtures"
```

## Step 5：觸發時機律

$$\text{Trigger} = \text{CustomField 新增後} \mid \text{PropertySetter 修改後} \mid \text{Workflow 修改後} \mid \text{deploy 前}$$

新增 Custom Field 後立即 export（欄位定義進版控）；Property Setter 屬性變更、Workflow 審批流變更必反映至 fixtures；每次 `frappe-app-deploy` 前確認 fixtures 為最新。

## Step 6：版本比對驗證

$$\text{VersionCheck}: git\; diff\; fixtures/ = \emptyset \Rightarrow \text{OK};\quad \neq \emptyset \Rightarrow \text{review before commit}$$

`git diff fixtures/` 比對當前匯出與上次 commit；有非預期變動（其他 app 的 fixtures 被納入）→ 檢查 `hooks.py` fixtures 的 filters 是否過濾正確。

$$\text{ExportGuard}: \text{export 後掃 }\texttt{fixtures/\{workspace,desktop\_icon,role\}.json} \ni \text{非本 App 項} \to \text{修 filters 重匯，禁手刪 JSON 後 commit}（\text{既有髒 fixtures 清理} \to \texttt{frappe-fixture-migrate}）；\;\exists\,manifest \wedge \text{該三檔或 page.json 存在} \to \text{改走 ListedBan 替代路徑}$$

機械檢查：`python3 {frappe-app-audit}/scripts/marketplace_audit.py {app_path} --strict`（M3a、M3b、M14）。

$$\delta(\text{frappe-fixture-export}) = \text{hooks.py}(\text{fixtures 宣告}, L_5, \text{filters 強制}, \neg\text{原生項}, \text{ForceOverwrite}, \text{上架 App}: \neg\{Role, Workspace, Desktop\,Icon, Page, \text{原生 Single}\}) \xrightarrow{} \text{export-fixtures}(site, app) \xrightarrow{} \text{git diff}(\text{verify}) \xrightarrow{} \text{git add fixtures/} \to \text{commit}(\text{chore}) \xrightarrow{\text{trigger}} \{CustomField \mid PropertySetter \mid Workflow \mid deploy\_pre\}$$
