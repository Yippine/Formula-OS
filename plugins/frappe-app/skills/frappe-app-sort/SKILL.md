---
name: frappe-app-sort
description: "Bench 整體狀態盤點（顯示用）：版本新鮮度 × 部署覆蓋率二維象限 + 明細矩陣。不執行任何操作。"
layer: 2
type: crud
context-cost: light
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-app-read, frappe-site-setup]
scope: domain
domain_tag: frappe
---

# Frappe App Sort（多 App 狀態總覽）
## 定義
$$\text{Sort} = \text{Query}(\text{bench list-apps}) \times \text{Query}(\text{bench version}) \xrightarrow{} \text{Matrix}(site \times app) \xrightarrow{} \text{MarkdownTable}$$

$$\text{設計律}: \text{display-only};\quad \text{不執行任何操作}$$
## 規則
$$R_1:\;\text{display-only，不執行任何操作}；\;∵\;\text{盤點用途，副作用歸他 skill}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；契約 frappe-contract；讀 site_config.json、common_site_config.json
## Step 1：單一 Site Apps 列表
$$\text{SiteApps}: \text{bench --site \{site\} list-apps} \Rightarrow \text{已安裝 apps 清單}$$

```bash
# 單一 site
bench --site {site} list-apps

# 輸出範例：
# frappe
# erpnext
# healthcare
# custom_hr
```

---
## Step 2：所有 Sites 總覽
$$\text{AllSites}: \text{bench --site all list-apps} \Rightarrow \text{site} \times \text{app 全覽}$$

```bash
# 所有 sites 總覽
bench --site all list-apps

# 輸出範例：
# site1.local:
#   - frappe
#   - erpnext
# site2.local:
#   - frappe
#   - healthcare
```

---
## Step 3：版本資訊收集
$$\text{Version}: \text{bench version} \Rightarrow \text{frappe版本} + \forall app_i.\text{version}$$

```bash
# Frappe + 所有 apps 版本
bench version

# 輸出範例：
# frappe 16.x.x
# erpnext 16.x.x
# healthcare 2.x.x

# 單一 app 版本
bench version --app {app}

# pyproject.toml 版本（精確）
grep '^version' apps/{app}/pyproject.toml
```

---
## Step 4：Last Migrate 時間
```bash
# 查看 site 最後 migrate 時間（site_config.json 記錄）
cat {bench}/sites/{site}/site_config.json | python3 -c "import json,sys; d=json.load(sys.stdin); print(d.get('last_updated', 'N/A'))"

# 或從 logs 查詢
grep "Migrating" {bench}/logs/bench.log | tail -5
```

---
## Step 5：二維象限分類輸出
$$\text{Quadrant} = \text{VersionFreshness}(Fresh \mid Stale \mid Deprecated) \times \text{DeployScope}(All \mid Some \mid None) \xrightarrow{} \text{象限矩陣} + \text{明細表}$$

**維度定義：**

| 維度 | 分類 | 判定規則 |
|------|------|---------|
| 版本新鮮度 | Fresh | 與 bench frappe 主版本相符，patch 落差 ≤2 |
| 版本新鮮度 | Stale | minor 落差 ≥1，或 patch 落差 ≥3 |
| 版本新鮮度 | Deprecated | pyproject.toml 含 `deprecated = true` |
| 部署覆蓋率 | All Sites | 安裝於全部 sites |
| 部署覆蓋率 | Some Sites | 安裝於部分 sites |
| 部署覆蓋率 | None | 未安裝於任何 site |

**象限矩陣（各格填入 app 名稱）：**

```markdown
## Frappe App 象限矩陣

生成時間：{datetime}
Frappe 版本：{frappe-version}

|                | Fresh ✅       | Stale ⚠️       | Deprecated 🗂️ |
|----------------|---------------|----------------|---------------|
| **All Sites**  | frappe, erpnext | —             | —             |
| **Some Sites** | custom_hr     | healthcare     | —             |
| **None**       | —             | —              | legacy_app    |

### 建議行動

| 象限                      | 風險       | 建議               |
|--------------------------|------------|-------------------|
| Stale × All Sites        | 🔴 高      | 立即升版（影響所有 sites） |
| Stale × Some Sites       | 🟡 中      | 排定升版計劃         |
| Fresh × Some Sites       | 🔵 注意    | 確認是否需推送至剩餘 sites |
| Deprecated × Any         | 🟢 可清理  | 確認無依賴後執行 archive |
```

**明細表（原始資料，配合象限參照）：**

```markdown
| Site           | App        | Version | Status        | Last Migrate |
|----------------|------------|---------|---------------|--------------|
| site1.local    | frappe     | 16.x.x  | installed     | 2026-05-01   |
| site1.local    | erpnext    | 16.x.x  | installed     | 2026-05-01   |
| site1.local    | healthcare | 2.x.x   | installed     | 2026-04-20   |
| site1.local    | custom_hr  | -       | not-installed | -            |
| site2.local    | frappe     | 16.x.x  | installed     | 2026-05-10   |
| site2.local    | healthcare | 2.x.x   | deprecated    | 2026-03-15   |

摘要：總 Sites {n} | 已安裝 {n} | Deprecated {n} | 需升版 {n}
```

---
## Step 6：自動化收集腳本（免手動逐步執行）
```bash
#!/bin/bash
# frappe-app-sort.sh：快速收集所有 site/app 狀態

BENCH_DIR=$(pwd)
echo "## Frappe App 狀態矩陣"
echo "生成時間：$(date '+%Y-%m-%d %H:%M')"
echo ""
echo "### Frappe 版本"
bench version
echo ""
echo "### Site App 清單"
for site in $(ls sites/ | grep -v assets | grep -v apps | grep -v common_site_config.json); do
    echo ""
    echo "#### $site"
    bench --site $site list-apps 2>/dev/null || echo "(無法存取)"
done
```

---

$$\delta(\text{frappe-app-sort}) = \text{Query}(\text{list-apps} \times \text{bench version} \times \text{last-migrate}) \xrightarrow{} \text{Quadrant}(\text{VersionFreshness} \times \text{DeployScope}) + \text{DetailTable} \xrightarrow{} \text{Markdown}(\text{display-only})$$
