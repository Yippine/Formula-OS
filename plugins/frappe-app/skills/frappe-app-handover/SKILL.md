---
name: frappe-app-handover
description: "交付 app：文件包(README/ARCHITECTURE/ENV/CHANGELOG) + 驗收 checklist（L6 承接律）→ handover-report.md。"
layer: 3
type: tool
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-app-audit, frappe-fixture-export, frappe-test-run]
scope: domain
domain_tag: frappe
---

# Frappe App Handover（App 交付律）
## 定義
$$\text{Handover} = \text{Docs}(\text{README} \times \text{ARCH} \times \text{ENV} \times \text{CHANGELOG}) \times \text{Checklist}(\text{L1-L6}) \xrightarrow{} \text{handover-report.md}$$
## 規則
$$\text{Gate}: \text{checklist} = \text{ALL PASS} \Rightarrow \text{handover complete};\quad \exists \text{FAIL} \Rightarrow \text{ABORT}(\text{修復後重交付})$$
$$R_2: \text{ENV.md 只列鍵名、來源、必填／選填，不含實際 secret} \;\because\; \text{文件包隨 Git 交付}（\text{自律}）$$
$$R_3: \text{四份文件＋上架必填段落缺一即 L6 FAIL} \;\because\; \text{承接者只靠文件包安裝與維運}（\text{自律}）$$
## 架構
無腳本／hook；輸出 handover-package/（README／ARCHITECTURE／ENV／CHANGELOG）＋handover-report.md；依 frappe-contract L1-L6；配合 frappe-app-audit、frappe-fixture-export、frappe-test-run
## 流程
## Step 1：建立文件包目錄
$$\text{Package}: \text{handover-package/} = \{README.md,\; ARCHITECTURE.md,\; ENV.md,\; CHANGELOG.md\}$$

```bash
# 在 app 根目錄或專案目錄建立交付包
mkdir -p handover-package/
```

---

## Step 2：README.md（必填）
$$\text{README}: \text{install} \times \text{deps} \times \text{bench-version} \times \text{site-config}$$

```markdown
# {App Name}

## 安裝需求

- Frappe: v{version}（版本鎖定律，見 frappe-contract L2）
- Python: {version}
- Node.js: {version}（前端建置）

## 依賴 Apps

- frappe（必要基底）
- erpnext（如適用）
- {其他依賴 app}

## 安裝步驟

```bash
# 1. 取得 app
bench get-app {git-repo-url}

# 2. 安裝至 site
bench --site {site} install-app {app}

# 3. 執行 migration
bench --site {site} migrate

# 4. 重啟
bench restart
```

## Site 設定

| 設定項目 | 說明 |
|---------|------|
| {key}   | {描述} |

## 常見問題

- {FAQ 1}
- {FAQ 2}
```

---

### Step 2.5：上架必填段落（README 追加）

$$\text{ListingReadme} = \{\text{入場角色},\;\text{功能角色（可否由客戶管理員指派）},\;\text{依賴 App},\;\text{種子帳號清單},\;\text{授權}\}$$

```markdown
## 角色
- 入場角色：`{slug}: Access`（只管看不看得到 App）
- 功能角色：`{slug}: Manager`（客戶管理員可指派）、`{slug}: Viewer`（可指派）

## 依賴
- marketplace_core（平台）；是否依賴 ERPNext：否

## 種子帳號
- 無（或列出需要平台開通流程建立的帳號與角色）

## 授權
- 本 App：MIT（與 `hooks.py` 的 `app_license`、repo 的 `license.txt` 一致）
- 第三方套件：列出名稱與授權
```

授權檢查：`hooks.py` 的 `app_license` 與 repo 授權檔一致；依賴或 import ERPNext（GPLv3）時，閉源販售前先提出法務確認。

## Step 3：ARCHITECTURE.md

$$\text{ARCH}: \text{DocType-map}(\text{Mermaid}) \times \text{module-roles} \times \text{data-flow}$$

```markdown
# 架構說明

## DocType 關聯圖

```mermaid
erDiagram
    Customer ||--o{ SalesOrder : "has"
    SalesOrder ||--|{ SalesOrderItem : "contains"
    SalesOrderItem }|--|| Item : "references"
```

## 模組職責說明

| 模組 | 職責 | 主要 DocTypes |
|------|------|--------------|
| {module_name} | {職責描述} | {DocType1, DocType2} |

## API 端點清單

| 端點 | 方法 | 說明 |
|------|------|------|
| /api/method/{app}.api.{fn} | GET/POST | {說明} |

## Hooks 清單

| Hook 類型 | DocType | 事件 | 處理函數 |
|---------|---------|------|---------|
| doc_events | {DocType} | {event} | {function} |
```

---

## Step 4：ENV.md

$$\text{ENV}: \text{KEY=描述}(\text{不含實際值}) \times \text{來源說明} \times \text{必填/選填}$$

```markdown
# 環境變數清單

> 注意：此文件僅列出 KEY 與描述，不含實際值。實際值請聯繫系統管理員。

## 必填環境變數

| 變數名稱 | 說明 | 來源 |
|---------|------|------|
| FRAPPE_URL | Frappe 站台 URL（含 https://） | 部署配置 |
| {APP_NAME}_API_KEY | {App} 服務帳號 API Key | Frappe UI → User → API Access |
| DB_PASSWORD | 資料庫密碼 | 部署時設定 |

## 選填環境變數

| 變數名稱 | 說明 | 預設值 |
|---------|------|-------|
| {KEY} | {描述} | {default} |

## .env 設定方式

```bash
# 複製範本並填入實際值
cp .env.example .env
# 編輯 .env（禁止提交至 Git）
```
```

---

## Step 5：CHANGELOG.md

```markdown
# Changelog

## [v{X.Y.Z}] - YYYY-MM-DD

### Added
- {新功能描述}

### Changed
- {修改描述}

### Fixed
- {修復描述}

### Migration Notes
- {升級注意事項（如有 patch）}
```

---

## Step 6：驗收 Checklist（frappe-contract L1-L6 對應）

$$\text{Checklist} = \text{ALL}(\text{L1-L6}) = \text{PASS} \Rightarrow \text{handover OK};\quad \exists \text{FAIL} \Rightarrow \text{ABORT}$$

| # | 驗收項目 | 指令/驗證方式 | 對應律 | 狀態 |
|---|---------|------------|--------|------|
| 1 | `bench get-app {url}` 可執行 | `bench get-app {git-url}` 無錯誤 | L1 App存在律 | [ ] |
| 2 | `bench install-app {app}` 無錯誤 | `bench --site {site} install-app {app}` | L1 App存在律 | [ ] |
| 3 | `bench migrate` 通過 | `bench --site {site} migrate` 輸出成功 | L2 版本律 | [ ] |
| 4 | `bench run-tests --app {app}` 全過 | 見 frappe-test-run（無 FAIL） | L2 版本律 | [ ] |
| 5 | 核心 App 未被修改 | `git diff frappe/` 無輸出 | L3 核心保護律 | [ ] |
| 6 | 命名前綴一致 | DocType/module 均以 `{prefix}_` 開頭 | L4 命名律 | [ ] |
| 7 | 所有 fixtures 已匯出並在 Git | `git status {app}/fixtures/` 無 untracked | L5 Fixtures律 | [ ] |
| 8 | handover-package/ 四份文件齊全 | `ls handover-package/` 含四個 .md | L6 承接律 | [ ] |
| 9 | ENV.md 無明文密碼 | 確認 ENV.md 不含實際 secret 值 | 安全律 | [ ] |
| 10 | ARCHITECTURE.md Mermaid 可渲染 | 在 Markdown 預覽確認圖形正常 | L6 承接律 | [ ] |

---

## Step 7：輸出 handover-report.md

$$\text{Output}: \text{handover-report.md} = \text{交付清單} + \text{驗收 checklist 結果} + \text{交付日期}$$

```markdown
# Frappe App Handover Report

**App**: {app_name}
**版本**: v{X.Y.Z}
**交付日期**: {YYYY-MM-DD}
**交付人**: {name}
**接收人**: {name}

## 文件包清單

- [x] handover-package/README.md
- [x] handover-package/ARCHITECTURE.md
- [x] handover-package/ENV.md
- [x] handover-package/CHANGELOG.md

## 驗收 Checklist 結果

| 項目 | 結果 | 備註 |
|------|------|------|
| bench get-app | PASS | - |
| bench install-app | PASS | - |
| bench migrate | PASS | - |
| bench run-tests | PASS | 15/15 通過 |
| 核心保護律 | PASS | 未修改 frappe core |
| 命名律 | PASS | 前綴: {prefix}_ |
| Fixtures | PASS | 已 commit |
| 文件包完整性 | PASS | 4/4 |
| ENV 安全律 | PASS | 無明文 secret |
| Mermaid 渲染 | PASS | 正常顯示 |

**總結**: ✓ 所有驗收項目通過，交付完成。
```

---

$$\delta(\text{frappe-app-handover}) = \text{ListingReadme}(\text{角色}+\text{依賴}+\text{種子帳號}+\text{授權}) + \text{Docs}(README \times ARCH \times ENV \times CHANGELOG) \xrightarrow{} \text{Checklist}(L1{-}L6 \times \text{安全律}) \xrightarrow{\text{ALL PASS}} \text{handover-report.md};\quad \exists \text{FAIL} \Rightarrow \text{ABORT}$$
