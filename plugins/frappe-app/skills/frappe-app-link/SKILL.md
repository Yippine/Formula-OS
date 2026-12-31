---
name: frappe-app-link
description: "App 間依賴宣告：pyproject.toml/apps.json + cross-app Link 律。"
layer: 2
type: crud
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-app-scaffold, frappe-app-deploy]
scope: domain
domain_tag: frappe
---

# Frappe App Link（App 間依賴宣告）
## 定義
$$\text{AppLink} = \text{pyproject.toml}(\text{tool.bench.frappe-dependencies}) + \text{required\_apps} \xrightarrow{} \text{InstallOrder}(\text{被依賴者先}) \xrightarrow{} \text{apps.json}(\text{Docker}) \xrightarrow{} \text{Verify} + \text{README}$$

$$\text{依賴律}: A \xrightarrow{\text{Link}} B \Rightarrow A\; depends\_on\; B;\quad \text{bench install-app } B \to A$$
## 規則
$$R_1:\;\text{依賴宣告＝pyproject frappe-dependencies≡hooks.required_apps，}\text{被依賴者先安裝}；\;∵\;\text{安裝順序錯會 migrate 失敗}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{App 間不互相 import}；\;∵\;\text{避免循環依賴}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；契約 frappe-contract；pyproject.toml、hooks.py、apps.json
## Step 1：pyproject.toml 依賴宣告
$$\text{Dependency}: [tool.bench.frappe\text{-}dependencies] = \{frappe,\; dep\text{-}app\} \equiv hooks.required\_apps；\;\text{frappe} \notin [project][dependencies]（\text{由 bench 管理}）$$

```toml
# {app}/pyproject.toml
[project]
name = "{app}"
version = "1.0.0"
dependencies = [
    # "frappe~=16.0.0" # Installed and managed by bench.（v16 骨架即為註解，不得解開）
]

# Frappe 相容範圍與 Frappe App 依賴寫這裡，須與 hooks.py required_apps 一致
[tool.bench.frappe-dependencies]
frappe = ">=16.0.0,<17.0.0"
erpnext = ">=16.0.0,<17.0.0"
"{dep-app}" = ">=1.0.0"

[build-system]
requires = ["flit_core >=3.4,<4"]
build-backend = "flit_core.buildapi"
```

```python
# {app}/hooks.py — 與上方 frappe-dependencies 的 App 清單一致（frappe 本身不列）
required_apps = ["erpnext", "{dep-app}"]
```

版本指定律：使用 `>=` 指定最低版本，禁止使用 `==` 鎖定（阻礙 patch 更新）。

---
## Step 2：Install Order 律
$$\text{InstallOrder}: dep\_chain = [B_1, B_2, \ldots, A];\quad \text{被依賴者先安裝}$$

```bash
# 正確安裝順序（被依賴者先）
# 假設 my_clinic 依賴 erpnext，erpnext 依賴 frappe

# Step 1：安裝基礎框架（frappe 已由 bench init 完成）
bench get-app erpnext --branch version-16
bench --site {site} install-app erpnext
bench --site {site} migrate

# Step 2：安裝依賴 app
bench get-app {dep-app} --branch {branch}
bench --site {site} install-app {dep-app}
bench --site {site} migrate

# Step 3：安裝主要 app
bench get-app {your-app} --branch {branch}
bench --site {site} install-app {your-app}
bench --site {site} migrate

# 最後重啟
bench restart
```

---
## Step 3：apps.json（Frappe Docker 環境）
$$\text{Docker}: apps.json = [\{url, branch\}];\quad \text{順序} = \text{依賴鏈由左至右}$$

```json
[
  {
    "url": "https://github.com/frappe/frappe",
    "branch": "version-16"
  },
  {
    "url": "https://github.com/frappe/erpnext",
    "branch": "version-16"
  },
  {
    "url": "https://github.com/{org}/{dep-app}",
    "branch": "version-16"
  },
  {
    "url": "https://github.com/{org}/{your-app}",
    "branch": "main"
  }
]
```

apps.json 位置：`{bench}/apps.json`（Frappe Docker compose 讀取此檔案決定安裝順序）。

---
## Step 4：Cross-App Link 欄位律
$$\text{LinkLaw}: A_{DocType} \xrightarrow{\text{Link field}} B_{DocType} \Rightarrow A\; depends\_on\; B;\quad \text{frappe-app-link 必宣告}$$

當 App A 的 DocType 包含 Link 欄位指向 App B 的 DocType 時：

```json
// {app}/doctype/{your_doctype}/{your_doctype}.json
{
  "fields": [
    {
      "fieldname": "patient",
      "fieldtype": "Link",
      "options": "Patient",    // Patient 屬於 healthcare app
      "label": "病患"
    }
  ]
}
```

此時 `{your-app}` 必須在 `pyproject.toml` 的 `[tool.bench.frappe-dependencies]` 與 `hooks.py` 的 `required_apps` 同時宣告 `healthcare`。

---
## Step 4.5：不互相 import 律（市集多 App）
$$\text{NoCrossImport}: \forall\,\text{Custom App } a \neq b \to a \not\ni \texttt{import } b；\;\text{共用能力} \to \text{平台 App（marketplace\_core）介面} \vee \text{Frappe 原生 API}；\;\text{真的要依賴} \to required\_apps + \text{pyproject 有界版本（}\texttt{>=1.2,<2.0}\text{）}$$

被依賴的 App 在依賴者卸載前不能卸載（Frappe v16 `remove_app` 會拒絕）。檢查：`frappe-app-audit` 的 X1 會列出每一處跨 App import。
## Step 5：依賴驗證
```bash
# 確認依賴 app 可取得
bench get-app {dep-app} --branch {branch}

# 確認版本符合要求
bench version

# 確認 app 安裝狀態
bench --site {site} list-apps

# 確認依賴 app 已安裝
bench --site {site} execute \
  "frappe.db.get_value('Installed Application', '{dep-app}', 'app_name')"
```

---
## Step 6：README 文件律
$$\text{DocLaw}: README.md \supset \text{Dependencies}(\#\#);\quad \sim\text{Dependencies} \to \text{FORBIDDEN}$$

每個 app 的 `README.md` 必須包含 `## Dependencies` 區段：

```markdown
## Dependencies

This app requires the following Frappe apps to be installed first:

| App | Version | Purpose |
|-----|---------|---------|
| [frappe](https://github.com/frappe/frappe) | v16.0+ | Core framework |
| [erpnext](https://github.com/frappe/erpnext) | v16.0+ | ERP base |
| [{dep-app}](https://github.com/{org}/{dep-app}) | v1.0+ | {用途說明} |

### Installation Order

```bash
bench get-app erpnext --branch version-16
bench get-app {dep-app}
bench get-app {your-app}
```
```

---

$$\delta(\text{frappe-app-link}) = \text{pyproject.toml}(\text{frappe-dependencies}\geq V \equiv required\_apps,\; frappe \notin [project]) \xrightarrow{} \text{InstallOrder}(B_1 \to \ldots \to A) \xrightarrow{\text{Docker}} apps.json(\text{sequence}) \xrightarrow{\text{Link 欄位}} depends\_on(B) \xrightarrow{} \text{verify}(\text{list-apps}) + README(\text{Dependencies}\#\#)$$
