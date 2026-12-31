---
name: frappe-permission-setup
description: "角色＋DocPerm 矩陣：{slug}: 前綴、入場／功能兩層、最小權限、角色程式化建立。"
layer: 1
type: crud
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-fixture-export]
scope: domain
domain_tag: frappe
---

# Frappe Permission Setup（角色與權限矩陣設定）
## 定義
角色 → DocPerm → 最小權限 → 持久化（管線見文末 δ）。
## 規則
$$R_1:\;\text{角色分入場／功能兩層，DocPerm 採最小權限，Role 與 CustomDocPerm 必入 fixtures 或程式冪等建立}；\;∵\;\text{權限過寬或未匯出會越權或於部署時遺失}；\;\text{執行者：自律}$$
## 架構
references frappe-contract；無腳本／hook，產出 Role、DocPerm 與 fixtures／setup/roles.py。

$$\text{EntryRoleLaw（L11 M2・M7・M15）}: \text{Role} = \underbrace{\texttt{\{slug\}: Access}}_{entry\_role：\text{只管可見性，}\emptyset\,DocPerm} \sqcup \underbrace{\texttt{\{slug\}: \{功能名\}}}_{\text{功能角色：DocPerm 承載}}；\;\text{前綴律}: \forall\,r \in \text{自家 Role} \to r \sim \texttt{\{slug\}: *}；\;\text{借用他人或 Frappe 標準角色當入場角色} \to \text{FORBIDDEN}$$

$$\text{RoleProfileBan}: \text{上架 App} \not\ni \text{Role Profile 指派（與平台開通流程的角色增減互相覆蓋）}；\;\text{授權（Has Role）} \to \text{平台開通流程（frappe-contract L13）}$$

> 入場角色一律 `{slug}: Access`（只管看不看得到 App，不帶 DocPerm）；manifest 欄位名一律 `entry_role`。

---

## Step 1：角色建立
$$\text{RoleCreate}: \text{bench execute} \mid \text{UI}(\text{Role DocType}) \xrightarrow{} \text{Role}(\text{role\_name})$$

### 方式 A：透過 bench console 建立
```bash
bench console
```

```python
# 在 console 中執行
role = frappe.get_doc({
    "doctype": "Role",
    "role_name": "{slug}: Manager",
    "desk_access": 1,      # 可登入後台
    "is_custom": 1,        # 標記為自訂角色
})
role.insert(ignore_permissions=True)
frappe.db.commit()
print(f"Role created: {role.role_name}")
```

### 方式 B：透過 UI 建立
路徑：`設定 → 角色 → 新增`

---

## Step 2：DocType 權限矩陣設定
$$\text{DocPerm}: \text{permissions}[] = \{role, read, write, create, delete, submit, cancel, amend\}$$

### 直接編輯 DocType JSON（permissions[]）
每列欄位＝`role`（角色名稱字串）＋下列 0/1：`read` 讀取、`write` 修改、`create` 新增、`delete` 刪除、`submit` 提交（送審）、`cancel` 取消已提交、`amend` 修訂已提交。

```json
{
  "permissions": [
    {"role": "System Manager", "read": 1, "write": 1, "create": 1, "delete": 1, "submit": 1, "cancel": 1, "amend": 1},
    {"role": "{slug}: Manager", "read": 1, "write": 1, "create": 1, "delete": 0, "submit": 1, "cancel": 0, "amend": 0},
    {"role": "{slug}: Viewer", "read": 1, "write": 0, "create": 0, "delete": 0, "submit": 0, "cancel": 0, "amend": 0}
  ]
}
```

### 透過 Role Permission Manager 設定
路徑：`設定 → 角色權限管理員`，選取 DocType 後直接調整矩陣。

---

## Step 2.5：列層級隔離（共用站台分客戶）
$$\text{RowLevel} = \text{業務 DocType 帶客戶 Link 欄}（\texttt{vendor}\to\text{Vendor Account}）\wedge \text{User Permission}(user,\;\text{Vendor Account},\;tenant) \wedge \texttt{permission\_query\_conditions}（\text{清單）} \wedge \texttt{has\_permission}（\text{單筆）}$$

1. 欄位：自家 DocType 直接在 JSON 加 `vendor`（Link → `Vendor Account`）；別人的 DocType 用 `frappe-custom-field-create` 加 `{slug}_vendor`。
2. 指派：平台開通流程替每個客戶使用者建 User Permission（`allow`＝`Vendor Account`、`for_value`＝客戶）；App 不自己建。
3. 生效：DocPerm 列不要勾 `if_owner` 以外的例外；User Permission 會自動套到清單、報表、Link 搜尋。
4. 單筆：REST 用名稱直接取單筆時，靠 controller `has_permission` 再檢查一次（`frappe-hook-create` Step 2.5）。

驗證：用客戶 A 的使用者登入，清單只看到 A 的資料；以 A 的身分 `GET /api/resource/Meal Order/{B 的單號}` 必須回 403。

## Step 3：最小權限律
$$\text{MinPriv（最小權限律）}: \text{System Manager} = \text{full}\;(\supseteq \text{all});\quad \text{Role}_i = \min\{p \mid p \in \text{必要業務操作}\}$$

| 角色類型 | 建議最小權限 |
|---------|------------|
| System Manager | 全部（read/write/create/delete/submit/cancel/amend）|
| 業務主管（審核） | read + submit + cancel |
| 業務人員（建立） | read + write + create + submit |
| 唯讀檢視者 | read only |
| 報表使用者 | read only（特定 DocType）|

---

## Step 4：Permission 驗證
```bash
# 確認角色存在
bench --site {site} execute \
  "frappe.db.get_value('Role', '{RoleName}', 'name')"

# 確認 DocType 的角色清單
bench --site {site} execute \
  "frappe.permissions.get_roles('{DocType}')"

# 確認特定角色的 DocType 權限
bench --site {site} execute \
  "frappe.permissions.get_doc_permissions(frappe.get_doc('{DocType}', '{name}'), user='{user}')"
```

---

## Step 5：Fixture 律（frappe-contract L5）
$$\text{FixtureLaw}: CustomDocPerm \in \text{fixtures}；\;Role \in \begin{cases} \text{fixtures} & \text{僅單機部署} \\ \text{程式冪等建立（只補缺、不改既有）} & \text{上架 App（L5 ForceOverwrite／L11 M14）} \end{cases};\quad \sim\text{持久化} \Rightarrow \text{新環境消失（FORBIDDEN）}$$

上架 App 的 Role 以程式冪等建立（gameplan `sync_roles` 同款：存在就跳過，不覆寫平台或管理者改過的設定）：

```python
# {app}/setup/roles.py
import frappe

ROLES = ["{slug}: Access", "{slug}: Manager", "{slug}: Viewer"]

def sync():
    for name in ROLES:
        if not frappe.db.exists("Role", name):
            frappe.get_doc({"doctype": "Role", "role_name": name, "desk_access": 1}).insert(ignore_permissions=True)

# {app}/hooks.py
after_install = "{app}.setup.roles.sync"
after_migrate = ["{app}.setup.roles.sync"]
```

單機部署例外（**上架 App 禁用**：Role 禁止放 fixtures，下例 Role 條目只限無 `marketplace.json` 的單機 App）：Role 和 Custom DocPerm 建立後加入 fixtures 宣告並執行 export：

```python
# hooks.py 必須包含
fixtures = [
    {
        "dt": "Role",
        "filters": [["name", "like", "{slug}: %"]]   # 僅單機部署；上架 App 禁用
    },
    {
        "dt": "Custom DocPerm",
        "filters": [["parent", "like", "{Prefix}%"]]
    },
]
```

執行 export（參見 `frappe-fixture-export`）：

```bash
bench --site {site} export-fixtures
git add fixtures/
git commit -m "chore: export role and docperm fixtures"
```

---

$$\delta(\text{frappe-permission-setup}) = \text{RowLevel}(\text{客戶 Link}+\text{User Permission}+\text{query 條件}+\text{單筆檢查}) + \text{RoleCreate}(\text{role\_name, desk\_access}) \xrightarrow{} \text{DocPerm}(\text{permissions}[], \text{role+CRUD+submit}) \xrightarrow{\text{MinPriv}} \text{verify}(\text{get\_roles}) \xrightarrow{L_5} \{Role \to \text{程式冪等}（\text{上架}）\mid \text{fixtures}（\text{單機}）,\; CustomDocPerm \to \text{fixture-export}\};\quad \text{EntryRoleLaw}(\{slug\}\text{: 前綴},\;entry\_role\;\emptyset\,DocPerm) \wedge \text{RoleProfileBan}$$
