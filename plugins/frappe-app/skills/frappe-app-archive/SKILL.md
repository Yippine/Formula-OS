---
name: frappe-app-archive
description: "App 封存：bench uninstall + backup + git tag；archive ≠ delete。"
layer: 2
type: crud
context-cost: light
user-invocable: true
argument-hint: "[app-name]"
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-app-deploy, frappe-app-read]
scope: domain
domain_tag: frappe
---

# Frappe App Archive（App 封存）

## 定義

$$\text{Archive} = \text{Backup}(\text{bench backup}) \xrightarrow{} \text{Uninstall}(\text{bench uninstall-app}) \xrightarrow{} \text{Remove}(\text{bench remove-app}) \xrightarrow{} \text{Deprecated}(\text{tag+mark}) \xrightarrow{\neq Delete} \text{Git}(\text{保留歷史})$$

## 規則
$$\text{AI Core律}: \text{archive} \neq \text{delete};\quad \text{Git repo 仍存在；site 資料只剩備份（uninstall 會 DROP 自家表）}$$

## 架構
契約：frappe-contract｜連線：frappe-app-deploy、frappe-app-read

## Step 1：前置備份律（MUST）

$$\text{備份律}: \text{uninstall前} \Rightarrow \text{bench backup}(\text{MUST});\quad \sim\text{backup} \to \text{ABORT}$$

```bash
# 備份（prod 環境 MUST 執行）
bench --site {site} backup
# 自動產生備份至：{bench}/sites/{site}/private/backups/
# 命名格式：{site}-{YYYYMMDD_HHMMSS}-frappe-{hash}.sql.gz（SQL）
#           {site}-{YYYYMMDD_HHMMSS}-frappe-{hash}-files.tar（附件）

# 確認備份成功（最新兩個檔案應出現：.sql.gz + -files.tar）
ls -lt {bench}/sites/{site}/private/backups/ | head -5
# 期望：.sql.gz 與 -files.tar 時間戳相同且 size > 0
```

## Step 2：卸載 App（Uninstall）

$$\text{Uninstall}: \text{bench --site \{site\} uninstall-app \{app\}}$$

```bash
# 從 site 卸載（刪 DocType 並 DROP 資料表，資料只剩備份）
bench --site {site} uninstall-app {app}

# 驗證卸載成功
bench --site {site} list-apps  # 確認 {app} 不在清單中
```

$$\text{UninstallFlow（v16 installer.remove\_app）}: \text{required\_apps 反查（被依賴}\to\text{拒絕）} \to \text{自動備份} \to before\_uninstall \to \text{刪該 App 模組下 DocType}+\textbf{DROP 資料表}+\text{連到模組的 Workspace／Report／Page／Custom Field／Property Setter} \to after\_uninstall$$

- **解除安裝會刪資料**：客戶只是暫停使用 → 收回入場角色 `{slug}: Access` 即可，**不要卸載**。
- `before_uninstall` 只處理框架管不到的：自家建的 Role、寫進別人紀錄的值、外部服務註冊；函式**不准拋錯擋住卸載**。

### Step 2.5：卸載前後檢查

- 卸載前：`bench --site {site} uninstall-app {app} --dry-run` 先看會刪哪些 DocType；有其他已裝 App 把它列在 `required_apps` 時框架會拒絕，先處理依賴者。
- 客戶只是暫停使用 → 不要卸載，收回入場角色 `{slug}: Access` 即可（資料保留）。
- 卸載後：`cd sites && {bench}/env/bin/python {frappe-bench-integration-test}/scripts/residue_check.py --site {site} --app {app} --slug {slug}`，結束碼 0＝無殘留 Role、Custom Field、Workspace。

## Step 3：從 bench 移除（Remove）

$$\text{Remove}: \text{bench remove-app \{app\}} \Rightarrow \text{apps/ 目錄移除};\quad \text{Git repo 仍保留}$$

```bash
# 從 bench apps 目錄移除
bench remove-app {app}

# 確認已移除
ls apps/  # {app} 不應出現
```

## Step 4：Deprecated 標記

$$\text{Deprecated}: pyproject.toml(\text{deprecated=true}) + \text{README.md}(\text{封存說明}) + \text{git tag}$$

`pyproject.toml` 加入：

```toml
[project]
name = "{app}"
version = "{current-version}"
deprecated = true
deprecated_since = "{date}"
deprecated_reason = "{封存原因}"
```

`README.md` 加入封存聲明：

```markdown
## 封存聲明（Archived）

本 App 已於 {date} 封存。

- **封存原因**：{原因}
- **資料狀態**：site 內資料已隨 uninstall 刪除，保留於 {備份檔路徑}
- **替代方案**：{若有替代 app，列出連結}
- **恢復方式**：見下方「恢復路徑」章節

### 恢復路徑

```bash
bench get-app {repo-url}
bench --site {site} install-app {app}
bench --site {site} migrate
bench restart
```
```

## Step 5：Git Tag 律（快照保留）

$$\text{GitTag}: \text{git tag deprecated-\{date\}} \xrightarrow{} \text{push} \Rightarrow \text{歷史快照永久保留}$$

```bash
# 建立 deprecated tag（時間點快照）
git tag deprecated-$(date +%Y%m%d)
git push origin deprecated-$(date +%Y%m%d)

# 確認 tag 存在
git tag -l "deprecated-*"
```

## Step 6：恢復路徑（從 Git 恢復）

$$\text{Restore}: \text{bench get-app} \to \text{install-app} \to \text{migrate} \Rightarrow \text{程式恢復（空表）}；\;\text{資料} \Leftarrow \text{Step 1 備份 restore}$$

```bash
# 從 Git repo 恢復（直接使用原 repo URL）
bench get-app {repo-url}

# 若需恢復至特定快照版本
bench get-app {repo-url} --branch deprecated-{date}

# 重新安裝
bench --site {site} install-app {app}
bench --site {site} migrate
bench restart
```

## 封存 vs 刪除對比

| 操作 | bench uninstall | bench remove | Git 刪除 |
|------|-----------------|--------------|---------|
| 從 site 移除 | 是 | - | - |
| 從 bench 移除 | - | 是 | - |
| Code 消失 | - | 是 | 是 |
| Git 歷史保留 | 是 | 是 | **否** |
| MariaDB 資料 | **刪除**（只剩備份） | - | - |
| 可復原 | 是 | 是 | **否** |

**Archive = uninstall + remove + deprecated mark（Git 保留）**

## ⚠️ Docker 環境（make clean / make demo）

> 詳見 **frappe-contract L8**（Docker律，auto-loaded）。本 skill 僅列快速參照。

| Docker 操作 | 資料影響 | archive 前備份安全性 |
|-------------|---------|-------------------|
| `make down` / `make up` | 保留 | 安全 |
| `make clean` | **全滅** | ⚠️ bench backup 若在 volume 內同滅，需先 `docker cp` 至外部 |
| `make demo` | **重置** | ⚠️ 舊資料消失 |

$$\text{ABORT 律（L8）}: make\;clean \mid make\;demo \text{ 前} \Rightarrow docker\;cp \text{ 備份至 volume 外};\quad \sim\text{外部備份} \to \text{ABORT}$$

$$\delta(\text{frappe-app-archive}) = \text{Backup}(MUST) \to \text{Uninstall}(\text{site}) \to \text{Remove}(\text{bench}) \to \text{Deprecated}(pyproject+README) \to \text{GitTag}(\text{deprecated-date}) \xrightarrow{\neq delete} \text{Restore}(\text{get-app+install+migrate})$$
