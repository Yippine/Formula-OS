---
name: frappe-doctype-audit
description: "驗證 DocType JSON 符合 frappe-contract L4（命名/必填/Link/naming_rule）→ audit-result.md。"
layer: 1
type: tool
context-cost: light
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-doctype-create, frappe-app-audit]
scope: domain
domain_tag: frappe
---

# FrappeDocTypeAudit（DocType JSON 合規審計）
## 定義
$$\text{DocTypeAudit} = \text{Read}(\text{DocType JSON}) \xrightarrow{} \bigwedge_{check_i} \text{Verify}(check_i) \xrightarrow{} \text{audit-result.md}(\text{Pass/Fail} + \text{修復建議})$$
## 規則
$$\text{觸發時機}: \text{frappe-app-deploy 前} \vee \text{frappe-doctype-create 後}$$
$$R_2: \text{只讀 DocType JSON，輸出 audit-result.md，不改 DocType；嚴重度 Fatal} > \text{Major} > \text{Minor} \;\because\; \text{審計結果決定能否部署}（\text{自律}）$$
## 架構
無腳本／hook；讀 {app}/{app_name}/doctype/*/*.json → audit-result.md；Auto-loads frappe-contract；前接 frappe-doctype-create、後接 frappe-app-deploy
## 流程
> Auto-loads: frappe-contract
## Step 1：讀取 DocType JSON

$$\text{Path}(doctype) = \texttt{\{app\}/\{app\_name\}/doctype/\{doctype\_slug\}/\{doctype\_slug\}.json}$$

```bash
# 取得 DocType JSON 路徑
find {app_path}/{app_name}/doctype/ -name "*.json" | grep -v "__pycache__"
```

讀取 JSON 後提取關鍵欄位：`name`, `module`, `fields`, `permissions`, `naming_rule`, `autoname`。

---

## Step 2：命名律驗證（L4）

$$L_4(\text{DocType}) = \text{App前綴} \wedge \sim\text{通用詞}$$

| 驗證項目 | 規則 | 狀態 |
|---------|------|------|
| DocType 名稱有 App 前綴 | 名稱以 App 功能前綴開頭 | Pass / **FAIL** |
| 非通用保留詞 | 非 `Project`/`Task`/`Item`/`User`/`Log` 等純通用詞 | Pass / **FAIL** |
| 命名風格一致 | Title Case，無特殊符號 | Pass / Warn |

$$\sim\text{前綴} \to \text{Major};\quad \text{共用伺服器命名衝突風險}$$

---

## Step 3：必填律驗證

$$\text{Required} = \texttt{module} \neq \emptyset \wedge |\text{permissions}| \geq 1$$

| 驗證項目 | 規則 | 狀態 |
|---------|------|------|
| `module` 欄位存在且非空 | JSON 中 `"module": "..."` 有值 | Pass / **FAIL** |
| `permissions` 至少一條 | `"permissions": [...]` 長度 ≥ 1 | Pass / **FAIL** |
| `permissions` 含 System Manager | 至少有 System Manager role | Pass / Warn |

$$\sim\texttt{module} \vee |\text{permissions}| = 0 \to \text{Fatal};\quad \text{DocType 無法正確安裝}$$

---

## Step 4：Link Integrity 驗證

$$\text{LinkIntegrity} = \forall f_i \in \text{fields} \mid f_i.\text{fieldtype} = \text{Link} \Rightarrow f_i.\text{options} \in \text{KnownDocTypes}$$

| 驗證項目 | 規則 | 狀態 |
|---------|------|------|
| Link 欄位 options 指向存在的 DocType | 在 bench 已知 DocType 列表中 | Pass / **FAIL** |
| Table 欄位 options 在同 app 定義 | Child DocType JSON 存在於同 app | Pass / **FAIL** |

```bash
# 取得已知 DocType 列表
bench --site {site} execute "frappe.get_all('DocType', pluck='name')"
```

$$\sim\text{LinkIntegrity} \to \text{Major};\quad \text{Link 指向不存在的 DocType} \to \text{欄位渲染失敗}$$

---

## Step 5：naming_rule 驗證

$$\text{NamingRule} = \texttt{naming\_rule} \neq \emptyset \wedge \texttt{naming\_rule} \neq \texttt{""}$$

| 驗證項目 | 規則 | 狀態 |
|---------|------|------|
| `naming_rule` 明確定義 | 非空、非預設空值 | Pass / Warn |
| `autoname` 與 `naming_rule` 一致 | 兩欄位語意相符 | Pass / Warn |

合法 naming_rule 值：`"Autoincrement"`, `"By fieldname"`, `"Expression"`, `"Prompt"`, `"Random"`, `"Set by user"`。

$$\sim\texttt{naming\_rule} \to \text{Minor};\quad \text{使用 Frappe 預設值，新環境行為可能不符預期}$$

---

## Step 6：Table 欄位 Child DocType 律

$$\forall f_i \mid f_i.\text{fieldtype} = \text{Table} \Rightarrow \exists \text{Child JSON} \in \text{same app}$$

| 驗證項目 | 規則 | 狀態 |
|---------|------|------|
| 每個 Table 欄位的 Child DocType 存在 | 對應 JSON 存在於 `{app}/doctype/` | Pass / **FAIL** |
| Child DocType `istable = 1` | JSON 中 `"istable": 1` | Pass / **FAIL** |

$$\sim\text{Child} \to \text{Major};\quad \text{Table 欄位無子 DocType} \to \text{安裝後表格異常}$$

---

## Step 7：輸出 audit-result.md

```markdown
# DocType Audit Result
DocType: {DocType Name}  App: {app_name}  Date: {date}

## 驗證結果

| 項目 | 結果 | 級別 | 說明 |
|------|------|------|------|
| 命名律（L4）前綴 | Pass/FAIL | Fatal/Major/- | ... |
| 必填律：module | Pass/FAIL | Fatal/- | ... |
| 必填律：permissions | Pass/FAIL | Fatal/- | ... |
| Link integrity | Pass/FAIL | Major/- | ... |
| Table Child DocType | Pass/FAIL | Major/- | ... |
| naming_rule | Pass/Warn | Minor/- | ... |

## 修復建議
- [ ] {修復項目 1}
- [ ] {修復項目 2}

## 結論
{Pass：可進入 deploy 流程 / FAIL：修復後重新執行審計}
```

---

$$\delta(\text{frappe-doctype-audit}) = \text{Read}(\text{DocType JSON}) \xrightarrow{} L_4(\text{命名律}) + \text{必填律} + \text{LinkIntegrity} + \text{ChildDocType} + \text{naming\_rule} \xrightarrow{} \text{audit-result.md}(\text{Pass/Fail} + \text{修復建議})$$
