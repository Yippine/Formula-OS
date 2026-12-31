---
name: frappe-bench-ops
description: "Bench 日常維運操作：restart/clear-cache/console/logs/build。FORBIDDEN: bench migrate（屬 frappe-app-migrate）。"
layer: 3
type: tool
context-cost: light
user-invocable: true
blocked-by: [frappe-bench-init]
blocks: []
references: [frappe-contract]
related: [frappe-site-setup]
scope: domain
domain_tag: frappe
---

# Frappe Bench Ops（Bench 日常維運）
## 定義
$$\text{BenchOps} = \{restart,\; clear\text{-}cache,\; console,\; logs,\; build\};\quad \text{FORBIDDEN}: bench\text{ }migrate$$

$$\text{FORBIDDEN}: \texttt{bench migrate} \in \text{frappe-app-migrate};\quad \text{此 skill 不涵蓋，禁止呼叫}$$
## 規則
$$R_1:\;\text{bench migrate 不在本 }\text{skill（屬 frappe-app-migrate）}；\;∵\;\text{維運與 schema 變更分離}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；契約 frappe-contract；操作 restart、clear-cache、console、logs、build
## 流程
$$\text{Ops}=\{restart,\;clear\text{-}cache,\;console,\;logs,\;build\}；\;\text{依需求擇一，各 Op 獨立}$$
## Op 1：restart — 服務重啟
$$\text{restart} = \text{supervisor} \mid \text{systemd} \mid \text{bench 內建}$$

```bash
# 標準方式（bench 管理的程序）
bench restart

# supervisor 模式（生產環境常見）
sudo supervisorctl restart frappe:
sudo supervisorctl status

# systemd 模式（部分發行版）
sudo systemctl restart supervisor
```

**使用時機**：修改 Python 程式碼後、安裝新 app 後、設定檔變更後。

| 環境 | 指令 | 說明 |
|------|------|------|
| 開發（dev server） | `bench restart` | 重啟 Procfile 全程序 |
| 生產（supervisor） | `sudo supervisorctl restart frappe:` | 只重啟 frappe 群組 |
| 生產（systemd） | `sudo systemctl restart supervisor` | 重啟 supervisor 服務 |

---
## Op 2：clear-cache — 快取清除
$$\text{clear-cache} = \text{Redis}(\text{應用快取}) + \text{Redis}(\text{網站快取})$$

```bash
# 清除應用快取（最常用）
bench clear-cache

# 清除網站靜態快取（CSS/JS/Jinja 模板）
bench clear-website-cache

# 同時清除兩者
bench clear-cache && bench clear-website-cache
```

**使用時機**：
- `clear-cache`：Python 程式邏輯變更、DocType 設定變更後
- `clear-website-cache`：前端模板/CSS/JS 修改後、Jinja 模板調整後

---
## Op 3：console — 互動式 Python Shell
$$\text{console} = \text{Python REPL} \times \{\text{frappe context},\; \text{當前 site DB}\}$$

```bash
# 進入互動式 console（使用 currentsite.txt 的 site）
bench console

# 指定 site
bench --site {site-name} console
```

**常用於**：
- 快速測試 frappe API（`frappe.get_doc`, `frappe.db.get_value`）
- 臨時資料查詢/修正（非正式環境）
- 除錯 hooks/server script 邏輯

```python
# console 內常用操作示例
import frappe
frappe.get_doc("DocType", "Customer")
frappe.db.get_value("Customer", {"name": "ABC"}, "customer_name")
frappe.db.commit()  # 寫入操作需 commit
```

---
## Op 4：logs — 日誌查看
$$\text{logs} = \text{bench logs} \mid \text{supervisor logs} \mid \text{直讀 log 檔}$$

```bash
# 查看特定 app 的日誌
bench logs --app {app-name}

# 查看 frappe 核心日誌
bench logs --app frappe

# supervisor 日誌（生產環境）
sudo supervisorctl tail frappe:frappe-web stdout
sudo supervisorctl tail frappe:frappe-worker-default stdout

# 直讀 log 檔（即時監控）
tail -f {bench-name}/logs/web.log
tail -f {bench-name}/logs/worker.log
tail -f {bench-name}/logs/error.log
```

**使用時機**：排查 500 錯誤、Worker 任務失敗、背景任務追蹤。

---
## Op 5：build — 前端資產編譯
$$\text{build} = \text{JS/CSS Bundle} \xrightarrow{\text{esbuild}} \text{sites/assets/}$$

```bash
# 全量編譯（所有 apps）
bench build

# 只編譯特定 app（加速開發迭代）
bench build --app {app-name}

# 以生產模式建置
bench build --production

# 強制建置，略過下載預建的 Frappe 資產
bench build --force
```

**使用時機**：
- 修改 `.js` / `.css` / `.vue` 前端檔案後
- 新增 JS 模組或修改 esbuild 設定後
- 部署前執行 `--production` 生成最終 bundle

---
## Op 6：Docker 環境操作（make 指令對照）
$$\text{Docker律（frappe-contract L8）}: make\;down/up \to \text{安全};\quad make\;clean/demo \to \text{破壞律（需先 docker cp 外部備份）}$$

| make 指令 | 對應 bench 操作 | 資料影響 | 備份前置 |
|-----------|----------------|---------|---------|
| `make up` | `bench start` | 無影響 | 不需要 |
| `make down` | `bench stop` | 無影響 | 不需要 |
| `make restart` | `bench restart` | 無影響 | 不需要 |
| `make clean` | bench + volume 全清 | **MariaDB 全滅** | ⚠️ MUST docker cp |
| `make demo` | bench + demo data 重建 | **資料重置** | ⚠️ MUST docker cp |

```bash
# Docker 環境重啟服務（資料安全）
docker compose restart backend worker-short worker-long

# 進入 container 執行 bench 指令
docker exec -it {backend_container} bash
# 再執行：bench clear-cache / bench console / bench logs

# make clean / make demo 前的備份外部化（frappe-contract L8）
bench --site {site} backup
docker cp {container}:/home/frappe/{bench}/sites/{site}/private/backups/ \
  ./local-backups-$(date +%Y%m%d)/
ls -lh ./local-backups-$(date +%Y%m%d)/  # 確認 size > 0
```

---

$$\delta(\text{frappe-bench-ops}) = \{restart,\; clear\text{-}cache,\; console,\; logs,\; build,\; docker\text{-}make(\text{up/down/restart/clean/demo})\} \setminus \{bench\text{ }migrate\};\quad make\;clean/demo \Rightarrow \text{L8 ABORT 律}$$
