---
name: frappe-bench-init
description: "bench init + Python 環境驗證 + requirements 安裝（一次性初始化），版本鎖定律強制執行。Auto-loads: frappe-contract。"
layer: 1
type: crud
context-cost: medium
user-invocable: true
blocked-by: []
blocks: [frappe-site-setup, frappe-bench-ops]
references: [frappe-contract]
related: []
scope: domain
domain_tag: frappe
---

# Frappebench Init（Bench 一次性初始化）
## 定義
$$\text{BenchInit} = \text{EnvVerify}(\text{系統依賴}) \xrightarrow{\text{PASS}} \text{bench init}(\text{版本鎖定}) \xrightarrow{} \text{CheckList}(\text{目錄結構})$$

$$\text{前置條件}: \sim\text{bench 目錄存在} \wedge \text{frappe-contract}(L_2) \Rightarrow \text{版本鎖定，}\texttt{no:latest}$$
## 規則
$$R_1:\;\text{版本鎖定（frappe-contract }\text{L2），不用 :latest}；\;∵\;\text{可重現環境}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{一次性初始化，bench 目錄已存在即不 }\text{init}；\;∵\;\text{避免覆蓋現有 bench}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；契約 frappe-contract
## Step 1：系統依賴驗證
$$\text{EnvVerify} = \bigwedge_{dep_i \in D} \text{check}(dep_i) \quad D = \{Python,\; Node,\; wkhtmltopdf,\; Redis,\; MariaDB \mid PostgreSQL\}$$

逐項驗證並輸出結果：

| 依賴 | 版本要求 | 驗證指令 | 狀態 |
|------|---------|---------|------|
| Python | v16：3.14+（骨架 `requires-python = ">=3.14"`）／v15：3.10+ | `python3 --version` | ✓ / ✗ |
| Node.js | v16：24+／v15：18+ | `node --version` | ✓ / ✗ |
| wkhtmltopdf | 0.12.6+ | `wkhtmltopdf --version` | ✓ / ✗ |
| Redis | 6+ | `redis-cli ping` | ✓ / ✗ |
| MariaDB/PostgreSQL | 10.6+ / 13+ | `mysql --version` 或 `psql --version` | ✓ / ✗ |

$$\exists dep_i \mid \text{check}(dep_i) = \text{FAIL} \to \text{ABORT};\quad \text{提示安裝指令後終止}$$

---
## Step 2：版本鎖定確認（frappe-contract L2）
$$\text{VersionLock}: \texttt{frappe-branch} = \texttt{version-16} \mid \texttt{version-15} \mid \texttt{version-14};\quad \texttt{image:latest} \to \text{FORBIDDEN}$$

使用者必須明確指定 `--frappe-branch`，AI 禁止自行補填 `latest`。

---
## Step 3：bench init 執行
```bash
# 標準語法（version-16 示例）
bench init --frappe-branch version-16 {bench-name}

# 完整參數示例
bench init --frappe-branch version-16 frappe-bench

# 自訂 Python 路徑（多版本環境）
bench init --frappe-branch version-16 --python python3.14 {bench-name}   # v15 用 python3.10+
```

$$\text{bench init} \xrightarrow{\text{pip install}} \text{frappe}(\text{version-16}) \xrightarrow{\text{npm install}} \text{node\_modules} \xrightarrow{} \text{BenchDir}$$

---
## Step 4：Bench 目錄結構驗證
```
{bench-name}/
├── apps/
│   └── frappe/          # 核心框架（frappe-contract L3：READONLY）
├── sites/
│   └── assets/          # 靜態資源
├── config/
│   ├── redis_cache.conf
│   ├── redis_queue.conf
│   └── redis_socketio.conf
├── logs/
├── env/                 # Python virtualenv
└── Procfile             # 程序定義
```

$$\text{BenchDir 完整} \Leftrightarrow \{apps/frappe,\; sites/,\; config/redis\_*.conf,\; env/,\; Procfile\} \subseteq \text{目錄樹}$$

---
## Step 5：輸出 Checklist
初始化完成後輸出驗證清單（繁體中文）：

- [ ] Python 環境隔離：`env/` 目錄存在
- [ ] Frappe 版本鎖定：`apps/frappe` branch = `version-{N}`
- [ ] Redis 設定檔完整：`config/redis_*.conf` × 3
- [ ] Procfile 存在（含 web/worker/socketio）
- [ ] 核心保護律：`apps/frappe/` 標記 READONLY，禁止直接修改

---

$$\delta(\text{frappe-bench-init}) = \text{EnvVerify}(Python_{3.14+\,(v16)\,\mid\,3.10+\,(v15)} \wedge Node_{24+\,(v16)\,\mid\,18+\,(v15)} \wedge Redis \wedge DB) \xrightarrow{\text{PASS}} \text{bench init}(\texttt{--frappe-branch version-N}) \xrightarrow{\sim\texttt{latest}} \text{BenchDir} + \text{CheckList}(L_3\text{READONLY})$$
