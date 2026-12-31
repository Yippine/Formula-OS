---
name: frappe-dependency-upgrade
description: "跨 App 版本衝突診斷：bench version + pyproject.toml 比對 + 升級/fork 策略 + L2 同步律。"
layer: 3
type: tool
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-app-migrate, frappe-app-link]
scope: domain
domain_tag: frappe
---

# Frappe Dependency Upgrade（跨 App 版本衝突解決）

## 定義

$$\text{DepUpgrade} = \text{Diagnose}(\text{bench version} \times pyproject) \xrightarrow{} \text{Classify}(\text{Patch}\mid\text{Minor}\mid\text{Major}) \xrightarrow{} \text{Strategy}(\text{upgrade}\mid\text{fork}) \xrightarrow{} \text{Verify}$$

## 規則
$$R_1:\;\text{跨 App 主版本一致（frappe-contract }L_2\text{）}\wedge\text{升級前 Checklist 全過}\Rightarrow\text{才可執行升級；}∵\text{主版本衝突升級難以回復；執行者：自律（Step 6 Checklist／Step 7 驗證）}$$

## 架構
契約：frappe-contract｜連線：frappe-app-migrate、frappe-app-link

## Step 1：衝突診斷

$$\text{Diagnose}: \forall app_i \to \text{frappe版本區間};\quad \exists i,j: \text{區間}(app_i) \not\ni \text{現有版本} \Rightarrow \text{衝突}$$

```bash
# 當前 bench frappe 版本
bench version
# frappe 16.2.5
# erpnext 16.1.0
# custom_hr 0.3.0
```

逐一檢查各 App 的 `pyproject.toml` 與其宣告的 Frappe 相容範圍。v16 產生的 App 骨架把 Frappe 安裝交由 Bench 管理，`[project].dependencies` 裡的 Frappe 行維持註解。

```toml
[project]
dependencies = [
    # "frappe~=16.0.0" # Installed and managed by bench.
]
```

例如 App A 要求 `>=16.1`、App B 要求 `>=16.0,<16.1`，兩者的相容範圍無交集。

## Step 2：衝突分級

$$\text{Classify} = \begin{cases} \text{Patch衝突} & \text{16.1.x vs 16.1.y} \to \text{低風險，可快速解決} \\ \text{Minor衝突} & \text{16.0.x vs 16.1.x} \to \text{需 API 相容性確認} \\ \text{Major衝突} & \text{15.x vs 16.x} \to \text{frappe-contract L2，所有 apps 同步升級} \end{cases}$$

| 衝突類型 | 範例 | 風險 | 建議策略 |
|---------|------|------|---------|
| Patch 衝突 | 16.1.3 vs 16.1.5 | 低 | `bench update --patch` |
| Minor 衝突 | 16.0.x vs 16.1.x | 中 | 升級較低者 |
| Major 衝突 | 15.x vs 16.x | 高 | 全 apps 同步升級 |

## Step 3：frappe-contract L2 版本律

$$\text{L2律}: \text{主版本升級}(15 \to 16) \Rightarrow \forall app_i \in \text{bench} \to \text{同步升級};\quad \text{禁止跨主版本混裝}$$

主版本升級前，逐一比對 `bench version` 與各 App 宣告的相容範圍，確認所有 App 均支援目標主版本。

## Step 4：解決策略路由

$$\text{Strategy} = \begin{cases} \text{升級較低版本} & \text{preferred（API 向後相容）} \\ \text{fork 衍生 + 版本鎖定} & \text{last resort（API 不相容）} \end{cases}$$

### 策略 A：升級較低版本（Preferred）

```bash
# 升級 App B 的 frappe 版本要求
# 修改 App B 的 pyproject.toml
# 確認相容性後，更新 App B 已宣告的 Frappe 相容範圍

# 執行 patch 升級（不升主版本）
bench update --patch

# 執行 pull（更新代碼至最新 patch）
bench update --pull
```

### 策略 B：fork 衍生 + 版本鎖定（Last Resort）

```bash
# 若 App B 無法升級（外部 app，無修改權限）
# 1. Fork App B（見 frappe-app-fork）
# 2. 在 fork 版本中調整版本約束
# 3. 使用 fork 版本替代原始 App B

git clone --origin upstream {app_b_url}
# 修改 pyproject.toml 的版本約束
# 推送至自有 repo
```

## Step 5：升級操作

```bash
# Patch 升級（最安全，只更新 patch 版本）
bench update --patch

# Pull 代碼更新（不升主版本）
bench update --pull

# 全面升級（包含 requirements）
bench update --requirements

# 升級後 migrate
bench --site {site} migrate

# 重啟
bench restart
```

## Step 5.5：v15 → v16 搬遷清單

先跑 `python3 frappe-app-audit/scripts/marketplace_audit.py apps/{app} --strict`，H1、V1、M11 會直接列出大部分要改的地方：

| 項 | 改法 | 稽核項 |
|---|---|---|
| `has_permission` hook 回傳 | 每條路徑明確 `return True`／`False`（v16 把 None 當拒絕） | H1 |
| 文件 hook 內 `frappe.db.commit()` | 移除 | V1 |
| `override_doctype_class` | 類別繼承原類別；能改 `extend_doctype_class` 就改 | M11、P1 |
| 清單預設排序 | `modified` 改成 `creation`，有依賴處補 `order_by` | 人工 |
| 測試類別 | `FrappeTestCase` → `IntegrationTestCase`／`UnitTestCase` | V1 |
| 路徑 | `/app` → `/desk` | V1 |
| 標準 Workspace 客製 | migrate 會被蓋掉，改用自家 Workspace | M3b |
| 環境 | Python 3.14、Node 24（`frappe-bench-init`） | — |

## Step 6：升級前 Checklist（MUST）

$$\text{Checklist}: \text{backup} + \text{test} + \text{staging驗證} \Rightarrow \text{proceed};\quad \sim\text{checklist} \to \text{ABORT}$$

```markdown
升級前確認清單：
- [ ] bench --site {site} backup 完成
- [ ] 測試環境（staging）已建立
- [ ] frappe-test-run 在 staging 通過
- [ ] 所有 apps 的版本衝突已解決
- [ ] pyproject.toml 版本約束已更新
- [ ] 通知相關開發者（影響範圍）
- [ ] 回滾方案確認（backup 路徑已知）
```

## Step 7：升級後驗證

```bash
# 確認版本一致性
bench version

# 確認 migrate 成功
bench --site {site} migrate

# 確認無 error
bench logs --site {site} | grep -i "error\|exception" | tail -20

# 執行 frappe-test-run 確認品質
bench --site {site} run-tests --app {app}
```

$$\delta(\text{frappe-dependency-upgrade}) = \text{Diagnose}(\text{bench-version} \times pyproject) \to \text{Classify}(Patch \mid Minor \mid Major) \xrightarrow{L2律} \text{Strategy}(\text{upgrade-preferred} \mid \text{fork-last-resort}) \to \text{Checklist}(backup+test+staging) \to \text{Upgrade}(bench-update) \to \text{Verify}(\text{migrate+test})$$
