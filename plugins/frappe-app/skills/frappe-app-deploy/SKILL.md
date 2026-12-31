---
name: frappe-app-deploy
description: "bench install-app + migrate + restart 三環境（dev/staging/prod），品質閘前置 + prod 備份回滾律。"
layer: 2
type: tool
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-test-run, frappe-bench-ops, frappe-app-migrate]
scope: domain
domain_tag: frappe
---

# Frappe App Deploy（App 部署推進）
## 定義
$$\text{Deploy} = \text{QualityGate}(\text{frappe-test-run}) \xrightarrow{\text{PASS}} \text{Install}(\text{site, app}) \xrightarrow{} \text{Migrate} \xrightarrow{} \text{Restart} \xrightarrow{} \text{Verify}$$

$$\text{env} \in \{dev,\; staging,\; prod\};\quad prod \Rightarrow \text{Backup} \to \text{Install} \to \text{Migrate} \to \text{Restart} \to \text{Verify} \mid \text{Restore}(\text{on-fail})$$

$$\text{Precondition}: \text{site 已存在}(\text{frappe-site-setup 已執行}) \wedge \text{app Git repo 可達} \wedge \text{frappe-test-run = PASS}$$
## 規則
$$R_1:\;\text{frappe-test-run＝PASS }\text{為前置，失敗 ABORT}；\;∵\;\text{未過品質閘不得部署}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{prod：Backup→Install→Migrate→Restart→Verify，}\text{失敗 Restore}；\;∵\;\text{prod 須可回滾}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；契約 frappe-contract；上游 frappe-test-run、frappe-site-setup
## Step 1：品質閘前置（ABORT if failed）
$$\text{QualityGate}: \text{frappe-test-run} = \text{PASS} \Rightarrow \text{proceed};\quad \text{FAIL} \Rightarrow \text{ABORT}(\text{禁止 deploy})$$

deploy 前必須確認測試通過，禁止跳過品質閘直接部署：

```bash
# 確認測試通過（由 frappe-test-run 執行）
bench --site {site} run-tests --app {app}
# 全部通過後才進入下一步
```

---
## Step 2：環境路由
$$\text{env} = \begin{cases} dev & \text{本地 bench 直接執行} \\ staging & \text{SSH} \to \text{staging server} \to \text{相同流程} \\ prod & \text{Backup} \xrightarrow{} \text{Install+Migrate+Restart} \xrightarrow{fail} \text{Restore} \end{cases}$$

### Dev 環境
```bash
# 直接在本地 bench 執行
bench --site {site} install-app {app}
bench --site {site} migrate
bench restart
```

### Staging 環境
```bash
# SSH 至 staging server 後執行相同流程
ssh {staging-server}
cd /home/frappe/{bench-name}
bench --site {site} install-app {app}
bench --site {site} migrate
bench restart
```

### Prod 環境（含備份回滾律）
```bash
# Step 1：備份（prod 前置必要）
bench --site {site} backup

# Step 2：安裝
bench --site {site} install-app {app}

# Step 3：migrate
bench --site {site} migrate

# Step 4：重啟
bench restart

# Step 5：驗證（確認站台可正常存取）
curl -s -o /dev/null -w "%{http_code}" https://{site}
```

---
## Step 3：Migrate 執行律
$$\text{Migrate} \Rightarrow \forall\; \text{install} \mid \text{update} \to \text{bench --site \{site\} migrate}\;(\text{MUST，不可省略})$$

migrate 是安裝/更新後的強制步驟，負責同步 DocType 變更至資料庫：

```bash
bench --site {site} migrate
```

migrate 成功後輸出確認：`Migrating {site}... ✓`

---
## Step 4：回滾律（prod 失敗時）
$$\text{Restore}: \text{prod deploy fail} \Rightarrow \text{bench --site \{site\} restore \{backup-file\}}$$

```bash
# 列出可用備份
ls {bench}/sites/{site}/private/backups/

# 回滾至最新備份
bench --site {site} restore \
  {bench}/sites/{site}/private/backups/{backup-file}.sql.gz

# 回滾後重啟
bench restart
```

---
## Step 5：部署後驗證 Checklist
| 驗證項目 | 指令 | 期望結果 |
|---------|------|---------|
| App 已安裝 | `bench --site {site} list-apps` | `{app}` 出現 |
| 站台可存取 | `curl https://{site}` | HTTP 200 |
| 無 migration error | `bench --site {site} migrate` | `已是最新` |
| 日誌無 error | `bench logs --app {app}` | 無 Exception |

---

$$\delta(\text{frappe-app-deploy}) = \text{QualityGate}(\text{test=PASS}) \xrightarrow{\text{ABORT if FAIL}} \text{env-route}(dev \mid staging \mid prod) \xrightarrow{prod: backup} \text{install}(site, app) \to \text{migrate} \to \text{restart} \to \text{verify} \xrightarrow{fail} \text{restore}(\text{backup})$$
