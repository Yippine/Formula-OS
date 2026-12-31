---
name: frappe-app-migrate
description: "版本升級：patch 撰寫律（位置/結構/冪等）+ data migration + rollback 律。prod 前置備份強制。Auto-loads: frappe-contract。"
layer: 3
type: tool
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-app-deploy, frappe-bench-ops]
scope: domain
domain_tag: frappe
---

# Frappe App Migrate（版本升級與資料遷移）
## 定義
$$\text{Migrate} = \text{Backup}(\text{prod-only}) \xrightarrow{} \text{bench migrate}(\text{site}) \xrightarrow{} \text{Patch}(\text{execute()}) \xrightarrow{} \text{Verify} \mid \text{Restore}(\text{on-fail})$$

$$\text{Patch} \in \{write \to register \to idempotent\};\quad \text{Rollback}: \text{patch fail} \not\Rightarrow \text{auto-rollback};\; \text{manual restore required}$$
## 規則
$$R_1:\;\text{prod migrate 前先備份，}\text{缺則 ABORT}；\;∵\;\text{prod 失敗須可還原}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{patch 冪等且登記；失敗不自動 }\text{rollback，手動 restore}；\;∵\;\text{自動回滾可能二次破壞資料}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；契約 frappe-contract
## Step 1：prod 備份前置（ABORT if skipped）
$$\text{prod}: \text{Backup} \xrightarrow{\text{MUST}} \text{Migrate};\quad dev \mid staging: \text{Backup optional}$$

prod 環境執行任何 migration 前，備份為強制前置步驟，不可省略：

```bash
# prod 前置備份（強制）
bench --site {site} backup

# 確認備份檔案存在
ls sites/{site}/private/backups/
```

---
## Step 2：bench migrate 觸發
$$\text{bench migrate} \Rightarrow \forall\; \text{pending patches} \in \text{patches.txt} \to \text{execute()}$$

`bench migrate` 會觸發所有在 `patches.txt` 中尚未執行的 patches：

```bash
# 觸發所有 pending patches
bench --site {site} migrate

# 指定 app 範圍（可選）
bench --site {site} migrate --skip-failing
```

migrate 成功後輸出：`Migrating {site}... ✓`

---
## Step 3：Patch 撰寫律
$$\text{Patch}: \text{path} = \text{apps}/\{app\}/\{app\}/\text{patches}/\{version\}/\{patch\}.py;\quad \text{structure} = \text{execute()} + \text{reload\_doc()} + \text{db.commit()}$$

### 3.1 檔案位置
```
apps/{app}/{app}/
  patches/
    {version}/            # 例如 v2_0
      {patch}.py
  patches.txt
```

### 3.2 Patch 結構模板
```python
import frappe


def execute():
    """描述此 patch 的目的與影響範圍"""
    # 1. 業務邏輯（資料修正）
    frappe.db.sql("""
        UPDATE `tabCustomer`
        SET status = 'Active'
        WHERE status IS NULL
    """)

    # 2. 重新載入受影響的 DocType（同步欄位定義）
    frappe.reload_doc("{module}", "doctype", "{doctype_name}")

    # 3. 提交（MUST，否則變更不會持久化）
    frappe.db.commit()
```

### 3.3 patches.txt 登記律
```text
# apps/{app}/{app}/patches.txt
[pre_model_sync]

[post_model_sync]
{app}.patches.{version}.{patch}
```

範例：
```text
[pre_model_sync]

[post_model_sync]
my_app.patches.v2_0.fix_customer_status
my_app.patches.v2_1.migrate_address_fields
```

### 3.4 冪等律（MUST）
$$\text{Idempotent}: \text{patch}^n \equiv \text{patch}^1;\quad \text{副作用} = 0$$

patch 必須設計為可重複執行不產生副作用：

```python
def execute():
    # 冪等設計：先確認條件再執行
    if not frappe.db.has_column("Customer", "new_field"):
        return  # 已執行過，跳過

    # 或使用 SQL 的冪等寫法
    frappe.db.sql("""
        UPDATE `tabCustomer`
        SET status = 'Active'
        WHERE status IS NULL OR status = ''
    """)
    frappe.db.commit()
```

---
## Step 4：Data Migration 策略
$$\text{DataMigration} = \begin{cases} \text{frappe.db.sql()} & \text{大量資料（batch SQL）} \\ \text{get\_all() + get\_doc() + .save()} & \text{逐筆更新（需 hooks/validation）} \end{cases}$$

### 4.1 Batch SQL（大量資料）
```python
import frappe


def execute():
    # 適合大量資料，直接操作 DB，繞過 hooks
    frappe.db.sql("""
        UPDATE `tabSales Order`
        SET custom_region = CASE
            WHEN city IN ('台北', '新北') THEN 'North'
            WHEN city IN ('台中', '彰化') THEN 'Central'
            ELSE 'Other'
        END
        WHERE custom_region IS NULL
    """)
    frappe.db.commit()
```

### 4.2 逐筆更新（需 hooks/validation）
```python
import frappe


def execute():
    # 適合需要觸發 validation/hooks 的場景
    records = frappe.get_all(
        "Customer",
        filters={"status": ("is", "not set")},
        fields=["name"]
    )

    for r in records:
        doc = frappe.get_doc("Customer", r.name)
        doc.status = "Active"
        doc.save(ignore_permissions=True)

    frappe.db.commit()
```

---
## Step 5：Rollback 律（prod 失敗時）
$$\text{Restore}: \text{patch fail} \xrightarrow{\text{manual}} \text{bench restore} \to \text{restart};\quad \text{no auto-rollback}$$

patch 失敗時，Frappe **不會自動 rollback**，需手動 restore 備份：

```bash
# 列出可用備份
ls sites/{site}/private/backups/

# 還原至備份（選擇最新的備份檔案）
bench --site {site} restore \
  sites/{site}/private/backups/{backup-file}.sql.gz

# 還原後重啟
bench restart

# 確認站台可正常存取
curl -s -o /dev/null -w "%{http_code}" https://{site}
```

---
## Step 6：主版本升級範圍說明
$$\text{Major Upgrade}(v15 \to v16) \notin \text{此 skill 範圍};\quad \text{見 frappe-contract L2 版本律}$$

- 此 skill 涵蓋：minor/patch 版本內的 app 資料遷移
- **不涵蓋**：Frappe/ERPNext 主版本升級（v15→v16），需特殊流程，見 frappe-contract L2

---

$$\delta(\text{frappe-app-migrate}) = \text{Backup}(\text{prod-MUST}) \xrightarrow{} \text{bench migrate}(\text{site}) \xrightarrow{\text{patches.txt}} \text{Patch.execute()} \xrightarrow{} \text{reload\_doc} \to \text{db.commit()} \xrightarrow{fail} \text{Restore}(\text{manual})$$
