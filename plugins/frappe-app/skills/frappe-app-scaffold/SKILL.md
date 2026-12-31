---
name: frappe-app-scaffold
description: "bench new-app 骨架生成：git init律/hooks.py初始化/CI模板/.gitignore，命名律前置驗證；骨架預設上架合規（一卡＋入場角色、install 冪等、manifest、有界相依）。"
argument-hint: "<app-name> [--publisher <publisher>] [--title <title>]"
layer: 2
type: crud
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract, references/agents-md-template.md]
related: [frappe-bench-init, frappe-doctype-create]
scope: domain
domain_tag: frappe
---

# frappe-app-scaffold
## 定義
$$\text{AppScaffold} = \text{NamingCheck} \to \text{BenchNewApp} \to \text{GitInit} \to \text{HooksPy} \to \text{MarketplaceSkeleton} \to \text{AgentsMd} \to \text{Gitignore} \to \text{CITemplate} \to \text{Confirm}$$
## 規則
$$\text{Justified Deviation}: scaffold \supset create;\quad scaffold = \text{bench new-app} + \text{git init} + \text{hooks.py} + \text{.gitignore} + \text{CI template}$$
$$R_2: \text{AppName 須 snake\_case 且不在核心 App 名單，通過才 bench new-app} \;\because\; L_4\;\text{命名衝突}（\text{自律}）$$
$$R_3: \text{保留 bench 產生的官方 CI，不覆寫既有 AGENTS.md} \;\because\; \text{保留上游更新與使用者內容}（\text{自律}）$$
## 架構
references/agents-md-template.md｜frappe-app-audit/scripts/（marketplace_audit.py、hooks_ast.py、extra_checks.py 複製入 App ci/）｜bench new-app／git｜frappe-contract L1／L4／L5／L11／L13｜related frappe-bench-init、frappe-doctype-create
## 流程
## Step 1: NamingCheck（命名律前置驗證）
$$\text{AppName} \in \texttt{snake\_case};\quad \sim\texttt{snake\_case} \to \text{ABORT（命名不合規）}$$

$$\text{ForbiddenNames} = \{frappe,\; erpnext,\; hrms,\; payments,\; healthcare,\; education,\; crm,\; lending,\; wiki\}$$

$$\text{AppName} \in \text{ForbiddenNames} \to \text{ABORT（與核心 App 衝突，L4違反）}$$

$$\text{AppPrefix} = \text{AppName}[0:2\text{-}4\text{ chars}];\quad \text{記錄為 Custom Field fieldname 前綴（L4 命名律）}$$

驗證步驟：
1. 確認 app_name 為 snake_case（小寫 + 底線）
2. 確認不與 frappe 生態核心 app 同名
3. 提取 app 簡碼前綴（如 `my_clinic` → `mc_`，`smart_mgmt` → `sm_`）

## Step 2: BenchNewApp（建立 App）
$$\text{BenchNewApp} = \texttt{cd \{bench-root\}} \to \texttt{bench new-app \{app-name\}}$$

$$\text{互動欄位} = \{App\ Title,\; App\ Description,\; App\ Publisher,\; App\ Email,\; App\ License\}$$

$$\text{生成目錄} = \texttt{\{app-name\}/} \times \{\texttt{hooks.py},\; \texttt{modules.txt},\; \texttt{pyproject.toml},\; \texttt{README.md},\; \texttt{\{app\}/}\}$$

執行流程：
1. 切換至 bench 根目錄（通常為 `/home/frappe/frappe-bench` 或 Docker 內路徑）
2. 執行 `bench new-app {app-name}`，依序填入 title / description / publisher / email / license
3. 確認 `apps/{app-name}/` 目錄已生成

## Step 3: GitInit（版本控制初始化）
$$\text{GitInit} = \texttt{cd apps/\{app-name\}} \to \texttt{git init} \to \texttt{git add .} \to \texttt{git commit -m "feat: init \{app-name\}"}$$

$$\sim\text{Git} \to \text{App 不符合 L1 承接條件（App存在律）；MUST 立即修正}$$

$$\text{RemoteOptional}: \text{gh repo create} \mid \text{git remote add origin \{url\}};\quad \text{依使用者決定}$$

執行流程：
1. `cd apps/{app-name}/`
2. `git init`
3. `git add .`（首次全量，後續改用 git-stage）
4. `git commit -m "feat: init {app-name}"`
5. 可選：建立 GitHub repo 並推送（觸發 gh-repo-create）

## Step 4: Gitignore（排除規則）
$$\text{Gitignore} = \text{Write}(\texttt{.gitignore}) \times \text{StandardExcludes}$$

寫入 `apps/{app-name}/.gitignore`：

```gitignore
# Python
__pycache__/
*.pyc
*.pyo
*.pyd
*.egg-info/
dist/
build/
.eggs/

# Node
node_modules/
*.min.js
*.min.css

# 環境
.env
.env.*
!.env.example

# Frappe
*.log
site_config.json
sites/

# IDE
.vscode/
.idea/
*.swp
*.swo
```

## Step 5: HooksPy（初始骨架確認）

$$\text{HooksPy} = \text{Read}(\texttt{hooks.py}) \to \text{VerifyFields} \to [\text{Patch?}]$$

$$\text{RequiredFields} = \{app\_name,\; app\_title,\; app\_publisher,\; app\_email,\; app\_license,\; fixtures\}$$

$$\text{fixtures} = [];\quad \text{初始為空；只放帶 filter 的 Custom Field／Property Setter／Workflow／Custom DocPerm（L5）；Role／Workspace／Desktop Icon／Page 不進 fixtures}$$

確認 `hooks.py` 包含以下骨架（`bench new-app` 通常已生成，AI 驗證補缺）：

```python
app_name = "{app_name}"
app_title = "{App Title}"
app_publisher = "{Publisher}"
app_email = "{email}"
app_license = "MIT"
app_description = "{description}"
app_version = "0.0.1"
required_apps = ["frappe"]   # 與 marketplace.json、pyproject 一致（L11 M8）

# 一張卡，has_permission 只看入場角色（L11 M2・M15）
add_to_apps_screen = [{
    "name": "{app_name}",
    "logo": "/assets/{app_name}/logo.png",
    "title": "{App Title}",
    "route": "/desk/{app_slug}",
    "has_permission": "{app_name}.permissions.has_app_permission",
}]

# 初始資料：冪等程式建立（Role、Custom Field），install 與 migrate 都跑（L5、L13）
after_install = "{app_name}.install.sync"
after_migrate = ["{app_name}.install.sync"]

# Fixtures（只放帶 filter 的 Custom Field / Property Setter / Workflow / Custom DocPerm）
fixtures = []

# Document Events（只指名自家關心的 DocType；禁 "*"，跨 App 擴充用 extend_doctype_class）
# doc_events = {}

# Scheduled Tasks（排程任務，初始為空）
# scheduler_events = {}
```

## Step 5.5: MarketplaceSkeleton（骨架預設合規；frappe-contract L11／L13）

$$\text{Skeleton} = \{\texttt{permissions.py},\;\texttt{install.py},\;\texttt{marketplace.json},\;\texttt{pyproject [tool.bench.frappe-dependencies]}\}；\;\text{不上架} \to \text{刪 marketplace.json 即降為內部 App}$$

```python
# {app_name}/permissions.py
import frappe

ENTRY_ROLE = "{app_slug}: Access"   # 命名候選，待驗證台實測（marketplace-law.md §5）

def has_app_permission():
    return ENTRY_ROLE in frappe.get_roles()
```

```python
# {app_name}/install.py — 冪等，只補缺、不改既有；不建 User、不碰全站 Settings
import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

ROLES = ["{app_slug}: Access"]
CUSTOM_FIELDS = {}   # {"Target DocType": [{"fieldname": "{prefix}_x", ..., "module": "{AppModule}"}]}

def sync():
    for name in ROLES:
        if not frappe.db.exists("Role", name):
            frappe.get_doc({"doctype": "Role", "role_name": name, "desk_access": 1}).insert(ignore_permissions=True)
    if CUSTOM_FIELDS:
        create_custom_fields(CUSTOM_FIELDS, update=True)
```

`apps/{app-name}/marketplace.json`（欄位見 frappe-contract `references/marketplace-law.md` §1）：

```json
{"app_name": "{app_name}", "kind": "native", "entry_role": "{app_slug}: Access",
 "frappe_version": ">=16.0,<17.0", "required_apps": ["frappe"], "vendor_doctypes": []}
```

```toml
# apps/{app-name}/pyproject.toml（追加）
[tool.bench.frappe-dependencies]
frappe = ">=16.0.0,<17.0.0"
```

Workspace／Desktop Icon 以標準檔出貨並帶 `roles`（frappe-workspace-customize RolesGateLaw）。

## Step 5.6: AgentsMd（給沒裝 frappe 技能的 AI 助手）

$$\text{AgentsMd} = \text{Write}(\texttt{apps/\{app-name\}/AGENTS.md}) \leftarrow \texttt{references/agents-md-template.md}（\{slug\},\{Prefix\}\text{ 代換}）；\;\text{已存在} \to \text{只補缺段，不覆蓋}$$

讀 `${CLAUDE_SKILL_DIR}/references/agents-md-template.md`，把 `{slug}`、`{Prefix}` 換成本 App 的值，寫到 repo 根目錄 `AGENTS.md`。Claude Code、Codex、Cursor 等助手都會讀這個檔；有安裝 frappe 技能時以技能為準。

## Step 6: CITemplate（保留官方 CI，加稽核 workflow）

$$\text{CI} = \text{bench new-app 產生的 }\{\texttt{ci.yml},\;\texttt{linter.yml},\;\texttt{.pre-commit-config.yaml}\}（\text{不覆寫}）+ \text{Write}(\texttt{.github/workflows/marketplace-audit.yml})$$

v16 的 `bench new-app` 在「Create GitHub Workflow action for unittests」回答 yes 時會產生：`ci.yml`（Python 3.14＋Node 24 跑 `bench run-tests`）、`linter.yml`（pre-commit＋Frappe semgrep 規則＋pip-audit）、`.pre-commit-config.yaml`（ruff、prettier、eslint）。這三個檔保留原樣；沒產生就重跑 `bench new-app` 時選 yes，或從官方骨架補回。

本步驟只追加規範稽核：先把 `frappe-app-audit/scripts/` 的 `marketplace_audit.py`、`hooks_ast.py`、`extra_checks.py` 複製到 App repo 的 `ci/`，再寫入：

```yaml
# apps/{app-name}/.github/workflows/marketplace-audit.yml
name: Marketplace Audit
on:
  pull_request:
  push:
    branches: [develop, version-16]
jobs:
  audit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.14"
      - run: python3 ci/marketplace_audit.py . --strict
```

結束碼 4＝有必修項，PR 會被擋下。

## Confirm

```
✅ frappe-app-scaffold

App：      {app-name}
Title：    {title}
Publisher：{publisher}
前綴：     {app-prefix}_（Custom Field fieldname 前綴）

生成：
  apps/{app-name}/hooks.py          ✅ 一卡＋has_permission、after_install/after_migrate、fixtures=[]
  apps/{app-name}/{app}/permissions.py、install.py  ✅
  apps/{app-name}/marketplace.json  ✅（不上架則刪除）
  apps/{app-name}/.gitignore        ✅
  apps/{app-name}/AGENTS.md         ✅（AI 協作鐵律）
  apps/{app-name}/.github/workflows/ci.yml、linter.yml  ✅（bench 官方骨架，保留）
  apps/{app-name}/.github/workflows/marketplace-audit.yml＋ci/  ✅（規範稽核）

Git：
  初始 commit：feat: init {app-name}
  Remote：{url | 尚未設定}

下一步：
  → frappe-doctype-create  建立第一個 DocType
  → frappe-site-setup      安裝至 site
```

---

$$\delta(\text{frappe-app-scaffold}) = \text{NamingCheck}(L_4) \to \text{bench new-app} \to \text{git init + commit}(L_1) \to \text{hooks.py}(\text{一卡}+entry\_role,\;install\text{ 冪等},\;\text{fixtures}=[]) \to \text{MarketplaceSkeleton}(manifest,\;\text{有界相依}) \to \text{AGENTS.md} \to \text{.gitignore} \to \text{CI（保留官方 ci／linter＋加 marketplace-audit）} \to \text{Confirm}$$
