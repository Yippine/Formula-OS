---
name: frappe-app-merge
description: "分析雙 App 合併衝突 → merge-plan.md（計劃書）。DocType/Hook/Fixtures/Module 四維 + Fatal/Major/Minor 分級。"
layer: 3
type: tool
context-cost: heavy
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-app-audit, frappe-doctype-audit]
scope: domain
domain_tag: frappe
---

# Frappe App Merge（合併計劃書）
## 定義
$$\text{Merge} = \text{Analyze}(A, B) \xrightarrow{\text{衝突分級}} \text{merge-plan.md}(\text{Fatal/Major/Minor}) \xrightarrow{\text{人工審核}} \text{Execute}$$

$$\text{設計律}: \text{frappe-app-merge} \approx \text{計劃書模式};\quad \text{不自動執行合併操作}$$
## 規則
$$R_1:\;\text{計劃書模式：只產 merge-plan.md，}\text{不自動執行合併}；\;∵\;\text{合併不可逆，須人工審核}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；契約 frappe-contract；hooks.py、fixtures 為分析對象
## Step 1：輸入確認
$$\text{Input} = (A:\text{app-path}, B:\text{app-path}, C:\text{target-app-name})$$

```
App A 路徑：{app_a_path}（如 apps/healthcare）
App B 路徑：{app_b_path}（如 apps/custom_hr）
目標 App C：{target_name}（合併後新 app 名稱）
```

---
## Step 2：DocType 衝突分析
$$\text{DocTypeConflict}: \{dt_i \in A\} \cap \{dt_j \in B\} \neq \emptyset \Rightarrow \text{Fatal/Major}$$

```bash
# 列出 App A 的所有 DocType
find {app_a_path} -name "*.json" -path "*/doctype/*" | xargs grep -l '"doctype": "DocType"' | sed 's|.*/doctype/||;s|/.*||' | sort

# 列出 App B 的所有 DocType
find {app_b_path} -name "*.json" -path "*/doctype/*" | xargs grep -l '"doctype": "DocType"' | sed 's|.*/doctype/||;s|/.*||' | sort

# 交集（衝突）
comm -12 <(sort app_a_doctypes.txt) <(sort app_b_doctypes.txt)
```

衝突分級：

| 情況 | 級別 |
|------|------|
| DocType 名稱完全相同 | Fatal |
| DocType 功能重疊（名稱不同但職責一致） | Major |
| Link 欄位指向對方 DocType | Major |
| 無直接衝突 | Minor（建議檢查） |

---
## Step 3：Hook 衝突分析
$$\text{HookConflict}: doc\_events(A) \cap doc\_events(B) \Rightarrow \text{執行順序不確定} \Rightarrow \text{Major}$$

```python
# 比對 hooks.py 的 doc_events
# App A hooks.py
doc_events_A = {
    "Sales Order": {"on_submit": "..."},
}

# App B hooks.py
doc_events_B = {
    "Sales Order": {"on_submit": "..."},  # 衝突！
}

# scheduler_events 衝突
scheduler_A = {"daily": ["app_a.tasks.daily"]}
scheduler_B = {"daily": ["app_b.tasks.daily"]}  # 同一時段多個任務
```

---
## Step 4：Fixtures 重疊分析
$$\text{FixtureConflict}: \text{fieldname}(A) = \text{fieldname}(B) \Rightarrow \text{Fatal}(\text{資料覆蓋風險})$$

```bash
# 比對 Custom Field fieldname 衝突
grep -r '"fieldname"' {app_a_path}/fixtures/ | awk -F'"' '{print $4}' | sort > a_fields.txt
grep -r '"fieldname"' {app_b_path}/fixtures/ | awk -F'"' '{print $4}' | sort > b_fields.txt
comm -12 a_fields.txt b_fields.txt  # 交集 = 衝突
```

---
## Step 5：Module 命名衝突
$$\text{ModuleConflict}: \text{module\_name}(A) = \text{module\_name}(B) \Rightarrow \text{Fatal}$$

```bash
# 列出各 app 的 module 名稱
grep -r '"module_name"' {app_a_path}/modules.txt
grep -r '"module_name"' {app_b_path}/modules.txt
```

---
## Step 6：輸出 merge-plan.md
$$\text{Output}: \text{merge-plan.md} = \text{衝突清單} + \text{合併順序} + \text{命名方案} + \text{Checklist}$$

```markdown
# Merge Plan：{App A} + {App B} → {App C}
生成時間：{datetime}
審核人：（待填）

## 衝突清單

### Fatal（必須解決才能合併）
- [ ] DocType 衝突：`Patient`（同名）→ 建議重命名 App B 為 `HR_Patient`
- [ ] Fixture fieldname 衝突：`custom_status`（雙方皆有）

### Major（需要決策）
- [ ] doc_events 衝突：`Sales Order.on_submit` 雙方皆有 handler
- [ ] 功能重疊：App A `Leave` ≈ App B `Absence`（職責類似）

### Minor（建議確認）
- [ ] scheduler_events 執行順序（daily tasks 合併）

## 建議合併順序（被依賴者優先）

1. App B（無外部依賴）先整合
2. App A（依賴 App B 的 DocType）後整合

## 命名重解決方案

| 原名稱 | 所屬 | 建議新名稱 |
|--------|------|-----------|
| `Patient` | App B | `HR_Patient` |
| `custom_status` | App B fixture | `hr_custom_status` |

## 執行 Checklist（需人工逐項確認）

- [ ] Fatal 衝突全部解決
- [ ] 重命名方案已確認
- [ ] 測試環境建立
- [ ] App A 備份完成
- [ ] App B 備份完成
- [ ] 合併後執行 frappe-app-audit
- [ ] 合併後執行 frappe-doctype-audit
- [ ] bench migrate 通過

## 免責聲明

本計劃書為靜態分析結果，需人工審核後逐步執行。
不自動執行任何合併操作。生產環境操作前必須完成備份。
```

---

$$\delta(\text{frappe-app-merge}) = \text{Input}(A, B, C) \to \text{Analyze}(\text{DocType} + \text{Hook} + \text{Fixtures} + \text{Module}) \to \text{Classify}(\text{Fatal} \mid \text{Major} \mid \text{Minor}) \to \text{Output}(\text{merge-plan.md}) \xrightarrow{\text{人工審核}} \text{Execute（手動）}$$
