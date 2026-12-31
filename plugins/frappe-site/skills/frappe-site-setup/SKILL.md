---
name: frappe-site-setup
description: "new-site + DB 設定 + 管理員律（env var 強制）+ 多 site 隔離 + 廢棄律。Auto-loads: frappe-contract。"
layer: 1
type: crud
context-cost: medium
user-invocable: true
blocked-by: [frappe-bench-init]
blocks: []
references: [frappe-contract, references/multi-site-provision.md, references/data-provision.md]
related: [frappe-bench-ops]
scope: domain
domain_tag: frappe
---

# Frappe Site Setup（Site 建立與隔離管理）

## 定義

$$\text{SiteSetup} = \text{new-site}(\text{DB選型}) \xrightarrow{\text{管理員律}} \text{install-app} \xrightarrow{\text{承接律}} \text{MultiSiteIsolation} + \text{DNS設定}$$

## 規則
$$\text{管理員律}: \texttt{--admin-password} \in \{\text{env var},\ \text{檔案讀取}\};\quad \text{明文禁止} \to \text{ABORT}$$

$$\text{frappe-contract}(L_6): \text{new-site} \xrightarrow{\text{必須}} \texttt{bench install-app frappe} + \text{業務 app}$$

## 架構
references：`data-provision.md`、`multi-site-provision.md`｜契約：frappe-contract｜連線：frappe-bench-ops

## Step 1：建立新 Site

$$\text{new-site} = \text{bench new-site}(\text{site-name}) \times \{mariadb \mid postgres\} \times (\text{EnvVar} \vee \text{檔案讀取})(\text{admin-password})$$

```bash
# MariaDB（預設，最廣泛支援）
bench new-site {site-name} --db-type mariadb

# PostgreSQL
bench new-site {site-name} --db-type postgres

# 完整範例（使用 env var 保護密碼）
export ADMIN_PASSWORD="YOUR_SECURE_PASSWORD"
bench new-site mysite.local \
  --db-type mariadb \
  --admin-password "$ADMIN_PASSWORD"
```

**管理員律**（強制執行）：

| 方式 | 允許 | 說明 |
|------|------|------|
| `--admin-password "$ENV_VAR"` | 允許 | 從環境變數讀取 |
| `--admin-password "$(cat secret.txt)"` | 允許 | 從檔案讀取 |
| `--admin-password "明文密碼"` | **FORBIDDEN** | 明文會出現於 shell history |
| 互動式輸入（不加參數） | 不採用 | 管理員密碼須由 env var 或檔案帶入 |

$$\sim(\text{EnvVar} \vee \text{檔案讀取})(\text{admin-password}) \to \text{ABORT};\quad \text{提示使用 export 後重試}$$

## Step 2：DB 選型說明

| 資料庫 | 版本要求 | 適用場景 |
|--------|---------|---------|
| MariaDB | 10.6+ | 預設；生產首選（Frappe 官方最佳支援）、erpnext、全功能 app |
| PostgreSQL | 13+ | 特定 app 需求、已有 PG 基礎設施；部分 app 不支援，需確認相容性 |

## Step 3：安裝 App（frappe-contract L6 承接律）

$$\text{Handover} = \texttt{install-app frappe} \xrightarrow{\text{必須}} \texttt{install-app \{business-app\}} \xrightarrow{} \texttt{bench migrate}$$

```bash
# Step 3a：安裝 frappe 核心（承接律強制）
bench --site {site-name} install-app frappe

# Step 3b：安裝業務 app
bench --site {site-name} install-app {app-name}

# Step 3c：執行 migrate（安裝後必須）
bench --site {site-name} migrate
```

## Step 4：多 Site 隔離律

$$\text{MultiSite} = \forall site_i \in \text{bench} \to \text{sites/}\{site_i\}\text{/} \times \{site\_config.json,\; private/,\; public/\}$$

```
sites/
├── site1.local/
│   ├── site_config.json    # 此 site 獨立設定
│   ├── private/
│   │   └── backups/
│   └── public/
│       └── files/
├── site2.local/
│   └── ...
└── currentsite.txt         # 當前預設 site（bench 無 --site 參數時使用）
```

**切換當前 site**：

```bash
# 切換預設 site（寫入 currentsite.txt）
bench use {site-name}

# 驗證當前 site
cat sites/currentsite.txt

# 不切換、直接指定（推薦：多 site 環境每次明確 --site，避免混淆）
bench --site {site-name} {command}
```

## Step 5：DNS 設定

$$\text{DNS} = hosts(\text{開發}) \mid nginx(\text{生產}) \mid \text{bench 內建}(\text{測試})$$

**開發環境（hosts 檔案）**：

```bash
# Linux/macOS
echo "127.0.0.1  mysite.local" | sudo tee -a /etc/hosts

# Windows（WSL）
# 編輯 C:\Windows\System32\drivers\etc\hosts
# 加入：127.0.0.1  mysite.local
```

**Nginx 反向代理（生產）**：

```bash
# 自動生成 nginx 設定
bench setup nginx
sudo ln -s {bench-path}/config/nginx.conf /etc/nginx/conf.d/frappe.conf
sudo nginx -t && sudo systemctl reload nginx
```

## Step 6：廢棄律（drop-site）

$$\text{drop-site} = \text{Backup}(\text{必須先備份}) \xrightarrow{} \texttt{bench drop-site} \xrightarrow{} \text{目錄清除}$$

```bash
# Step 6a：備份（廢棄前必須執行）
bench --site {site-name} backup

# Step 6b：確認備份存在
ls sites/{site-name}/private/backups/

# Step 6c：廢棄 site
bench drop-site {site-name}

# 強制廢棄（跳過確認，謹慎使用）
bench drop-site {site-name} --force
```

$$\sim\text{Backup} \to \texttt{drop-site} = \text{ABORT};\quad \text{資料不可恢復，禁止跳過備份步驟}$$

## Step 7：建站後的資料搬運與填充（參考檔）

| 情境 | 讀這份 | 一句話 |
|------|-------|-------|
| 同一 bench 多個 site，要把同一套設定（fixtures）搬到每個 site | `references/multi-site-provision.md` | 前置 ABORT 律＋消費 fixture-export 產物＋衝突處理 |
| 單一 site 要灌示範／交易資料（seed） | `references/data-provision.md` | 冪等 seeding 腳本＋位置律＋HRMS standalone 踩坑五律 |

$$\delta(\text{frappe-site-setup}) = \text{new-site}(mariadb \mid postgres) \times (\text{EnvVar} \vee \text{檔案讀取})(\text{admin-pw}) \xrightarrow{L_6} \texttt{install-app frappe+app} \xrightarrow{} \text{MultiSite}(\text{sites/\{name\}/}) \times \texttt{bench use} \xrightarrow{\text{廢棄}} \text{Backup} \to \texttt{drop-site}$$
