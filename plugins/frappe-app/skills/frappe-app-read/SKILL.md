---
name: frappe-app-read
description: "讀取 app 狀態（模組/DocType/hooks）+ L3 → app-status.md。"
layer: 2
type: crud
context-cost: light
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-app-audit, frappe-doctype-audit, frappe-bench-ops]
scope: domain
domain_tag: frappe
---

# FrappeAppRead（App 狀態讀取 Dashboard）
## 定義
$$\text{AppRead} = \text{AppState}(\text{已安裝/模組/DocType/hooks}) + \text{L3Components}(\text{CustomField/Fixture/Permission/Page/Workspace}) \xrightarrow{} \text{app-status.md}$$
## 規則
$$\text{觸發時機}: \text{debug} \vee \text{handover 前} \vee \text{audit 前};\quad \text{L3 元件 read/sort 統一由此提供}$$
$$R_2: \text{只讀取 app 狀態，僅寫 app-status.md；L3 元件 read 由此統一出口} \;\because\; \text{各 L3 skill 不另建 read}（\text{自律}）$$
## 架構
無腳本／hook；bench／檔案唯讀指令 → app-status.md；依 frappe-contract；配合 frappe-app-audit、frappe-doctype-audit、frappe-bench-ops
## 流程
## Step 1：已安裝 Apps 清單
```bash
# 列出 site 已安裝 apps
bench --site {site} list-apps
```

$$\text{輸出}: \{app_i\}_{i=1}^{n};\quad \text{含版本號與安裝順序}$$

---

## Step 2：模組清單讀取

```bash
# 讀取 app 模組清單
cat {bench_path}/apps/{app_name}/modules.txt
```

$$\text{modules.txt} = [M_1, M_2, \ldots, M_n];\quad \text{每行一個模組名稱}$$

---

## Step 3：DocType 目錄樹

```bash
# 列出 app 所有 DocType
ls {bench_path}/apps/{app_name}/{app_name}/doctype/

# 取得每個 DocType 的 JSON 路徑（驗證完整性）
find {bench_path}/apps/{app_name}/{app_name}/doctype/ -name "*.json" -not -path "*/__pycache__/*"
```

$$\text{DocTypeTree}(app) = \bigcup_{d_i} \{d_i.\text{name},\; d_i.\text{module},\; d_i.\text{istable}\}$$

---

## Step 4：hooks.py 摘要讀取

```bash
# 讀取 hooks.py（取 fixtures/doc_events/scheduler_events 三段）
grep -A 20 "fixtures" {bench_path}/apps/{app_name}/{app_name}/hooks.py
grep -A 20 "doc_events" {bench_path}/apps/{app_name}/{app_name}/hooks.py
grep -A 20 "scheduler_events" {bench_path}/apps/{app_name}/{app_name}/hooks.py
```

$$\text{HooksSummary} = \{fixtures[],\; doc\_events\{\},\; scheduler\_events\{\}\}$$

---

## Step 5：L3 元件讀取（統一出口，各 L3 skill 不另建 read）

### Custom Field 列表

```bash
bench --site {site} execute \
  "frappe.db.get_all('Custom Field', \
  filters={'dt': '{DocType}'}, \
  fields=['name','fieldname','fieldtype','label','dt'], \
  as_list=True)"
```

$$\text{CustomFields}(app) = \{cf_i \mid cf_i.\text{fieldname.startswith}(\text{app\_prefix})\}$$

### Fixture 狀態

```bash
# 列出 fixtures 目錄內容
ls -la {bench_path}/apps/{app_name}/{app_name}/fixtures/

# 比對 hooks.py fixtures[] 與目錄實際 JSON
grep "fixtures" {bench_path}/apps/{app_name}/{app_name}/hooks.py
```

$$\text{FixtureState} = \text{hooks.py}[\text{fixtures}] \leftrightarrow \text{fixtures/*.json};\quad \text{宣告} \leftrightarrow \text{實際一致性}$$

### Permission 矩陣

```bash
bench --site {site} execute \
  "frappe.permissions.get_roles_and_doctypes('{app_name}')"

# 或直接查詢 DocType permissions
bench --site {site} execute \
  "frappe.db.get_all('DocPerm', filters={'parent': '{DocType}'}, \
  fields=['role','read','write','create','delete','submit','cancel'], \
  as_list=True)"
```

$$\text{PermMatrix}(app) = \{DocType_i \to \{role_j \to \{read, write, create, delete\}\}\}$$

### Page 清單（UI 包裝層）

```bash
ls {bench_path}/apps/{app_name}/{app_name}/*/page/
```

$$\text{Pages}(app) = \{p_i \mid p_i \in \{module\}/page/\};\quad \text{建立} \to \text{frappe-page-create}$$

### Workspace 狀態（隱藏/排序）

```bash
bench --site {site} execute \
  "frappe.db.get_all('Workspace', \
  fields=['name','title','public','is_hidden','sequence_id'], as_list=True)"
```

$$\text{WorkspaceState} = \{w_i \to \{is\_hidden,\; sequence\_id\}\};\quad \text{客製} \to \text{frappe-workspace-customize}$$

---

## Step 6：輸出 app-status.md Dashboard

```markdown
# App Status Dashboard
App: {app_name}  Site: {site}  Date: {date}

## 已安裝 Apps
| App | 版本 | 安裝順序 |
|-----|------|---------|
| frappe | v16.x.x | 1 |
| {app_name} | v1.x.x | 2 |

## 模組清單（modules.txt）
- {Module 1}
- {Module 2}

## DocType 樹
| DocType | 模組 | 類型 |
|---------|------|------|
| {DocType A} | {Module} | 主 DocType |
| {DocType B} | {Module} | Child Table |

## Hooks 摘要
- fixtures: [{...}]
- doc_events: {DocType: {event: handler}}
- scheduler_events: {daily: [...]}

## L3 元件狀態

### Custom Fields（{count} 個）
| fieldname | fieldtype | 所屬 DocType |
|-----------|-----------|------------|
| {prefix}_{name} | {type} | {DocType} |

### Fixture 狀態
| 檔案 | hooks.py 宣告 | 狀態 |
|------|-------------|------|
| {name}.json | {yes/no} | 同步/缺失 |

### Permission 矩陣
| DocType | Role | R | W | C | D |
|---------|------|---|---|---|---|
| {DocType} | System Manager | ✓ | ✓ | ✓ | ✓ |

### Pages（{count} 個）
| Page | 模組 | app_home |
|------|------|----------|
| {page-name} | {Module} | {yes/no} |

### Workspace 狀態
| Workspace | is_hidden | sequence_id |
|-----------|-----------|-------------|
| {name} | {0/1} | {n} |
```

---

$$\delta(\text{frappe-app-read}) = \text{AppState}(\texttt{list-apps} + \texttt{modules.txt} + \texttt{doctype/} + \texttt{hooks.py}) + \text{L3}(\text{CustomField} + \text{Fixture} + \text{Permission} + \text{Page} + \text{Workspace}) \xrightarrow{} \text{app-status.md}$$
