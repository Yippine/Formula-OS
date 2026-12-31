---
name: frappe-fixture-migrate
description: "Fixtures 跨版本遷移：git diff 識別變更 + Python 轉換腳本 + bench export-fixtures + migrate。"
layer: 3
type: tool
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-fixture-export, frappe-app-migrate]
scope: domain
domain_tag: frappe
---

# Frappe Fixture Migrate（Fixtures 跨版本遷移）

## 定義

$$\text{FixtureMigrate} = \text{Backup}(\text{git stash}) \xrightarrow{} \text{Diff}(\text{fixtures/}) \xrightarrow{} \text{Transform}(\text{舊格式} \to \text{新格式}) \xrightarrow{} \text{Export} \xrightarrow{} \text{Migrate} \xrightarrow{} \text{Audit}$$

## 規則
$$R_1:\;\text{遷移前先備份（stash 或 tag）}\wedge\text{轉換腳本冪等}\Rightarrow\text{才可重新匯出並套用 migrate；}∵\text{格式轉換錯誤須可回復；執行者：自律（Step 1 備份律／Step 6 驗證）}$$

## 架構
契約：frappe-contract｜連線：frappe-fixture-export、frappe-app-migrate

## Step 1：備份律（MUST 前置）

$$\text{備份律}: \text{遷移前} \Rightarrow \text{git stash}(\text{保留舊版}) \mid \text{git tag}(\text{快照})$$

```bash
# 方式 A：stash 保留當前狀態
git stash push -m "pre-fixture-migrate-backup"
git stash list  # 確認 stash 存在

# 方式 B：tag 快照（推薦，永久保留）
git tag pre-fixture-migrate-$(date +%Y%m%d)
git push origin pre-fixture-migrate-$(date +%Y%m%d)
```

## Step 2：識別結構變更

$$\text{Diff}: \text{git diff fixtures/} \Rightarrow \{\text{fieldtype改名}, \text{options格式}, \text{permissions結構}\}$$

```bash
# 查看 fixtures 目錄的變更
git diff HEAD~1 -- fixtures/
git diff {old-tag}..HEAD -- fixtures/

# 常見變更模式
git log --oneline -- fixtures/  # fixtures 歷史
```

常見跨版本 Fixtures 結構變更：

| 變更類型 | Frappe 版本 | 影響 |
|---------|------------|------|
| `fieldtype` 改名（`Select` → `Autocomplete`） | v14→v15 | Custom Field JSON 需更新 |
| `options` 格式（換行 → JSON array） | v15→v16 | Link/Select 欄位 |
| `permissions` 結構調整 | v15→v16 | Role Permission JSON |
| `naming_rule` 新增欄位 | v14→v15 | DocType JSON 需補齊 |

## Step 3：轉換腳本（舊格式 → 新格式）

$$\text{Transform}: \text{舊schema} \xrightarrow{\text{Python腳本}} \text{新schema}$$

範例：fieldtype 更名轉換腳本：

```python
# scripts/migrate_fixtures.py
import json
import os

FIELDTYPE_MAP = {
    "Select": "Autocomplete",  # 範例：依實際版本差異調整
}

def migrate_custom_fields(fixtures_dir):
    """遷移 Custom Field fixtures 格式"""
    cf_file = os.path.join(fixtures_dir, "custom_field.json")
    if not os.path.exists(cf_file):
        return

    with open(cf_file, "r") as f:
        fields = json.load(f)

    updated = 0
    for field in fields:
        old_type = field.get("fieldtype")
        if old_type in FIELDTYPE_MAP:
            field["fieldtype"] = FIELDTYPE_MAP[old_type]
            updated += 1
            print(f"Updated: {field['name']} ({old_type} → {field['fieldtype']})")

    with open(cf_file, "w") as f:
        json.dump(fields, f, indent=1, ensure_ascii=False)

    print(f"Total updated: {updated} fields")

if __name__ == "__main__":
    migrate_custom_fields("{app}/fixtures/")
```

Property Setter 格式遷移：

```python
def migrate_property_setters(fixtures_dir):
    """遷移 Property Setter fixtures"""
    ps_file = os.path.join(fixtures_dir, "property_setter.json")
    if not os.path.exists(ps_file):
        return

    with open(ps_file, "r") as f:
        setters = json.load(f)

    for setter in setters:
        # v16 新增 is_system_generated 欄位
        if "is_system_generated" not in setter:
            setter["is_system_generated"] = 0

    with open(ps_file, "w") as f:
        json.dump(setters, f, indent=1, ensure_ascii=False)
```

## Step 4：重新匯出（新格式）

$$\text{Export}: \text{bench export-fixtures} \xrightarrow{} \text{新格式 JSON} \xrightarrow{} \text{git diff}(\text{驗證})$$

```bash
# 確認 hooks.py fixtures 宣告正確
grep -A 20 "fixtures" {app}/hooks.py

# 重新匯出（以新版 Frappe schema 格式）
bench --site {site} export-fixtures --app {app}

# 檢查差異
git diff fixtures/
git add fixtures/
git commit -m "chore: migrate fixtures to frappe-v{version} schema"
```

## Step 5：套用 migrate

```bash
# 套用至 site
bench --site {site} migrate

# 確認無 migration error
bench logs --site {site} | grep -i "error\|exception" | tail -20
```

## Step 6：驗證（frappe-app-audit L5）

$$\text{Verify}: \text{frappe-app-audit}(L5:\text{Fixtures律}) = \text{PASS} \Rightarrow \text{完成}$$

```bash
# L5 Fixtures 律驗證
bench --site {site} execute frappe.get_all --args "['Custom Field']" --kwargs "{'filters': {'module': '{Module}'}}"

# 確認 fixtures 可正常 import（冪等性驗證）
bench --site {test-site} execute frappe.reload_doctype --args "['Custom Field']"
```

$$\delta(\text{frappe-fixture-migrate}) = \text{Backup}(git\text{-}stash \mid git\text{-}tag) \to \text{Diff}(fixtures/) \to \text{Classify}(\text{fieldtype/options/permissions/naming}) \to \text{Transform}(\text{Python腳本}) \to \text{Export}(bench\text{-}export\text{-}fixtures) \to \text{Migrate}(bench\text{-}migrate) \to \text{Audit}(L5\text{-}Pass)$$
