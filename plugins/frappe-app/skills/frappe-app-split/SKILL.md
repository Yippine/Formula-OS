---
name: frappe-app-split
description: "分析 App 拆分職責邊界 → split-plan.md（計劃書）。DocType 分類 + 跨群組 Link + Mermaid 邊界圖。"
layer: 3
type: tool
context-cost: heavy
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-app-merge, frappe-doctype-deprecate]
scope: domain
domain_tag: frappe
---

# Frappe App Split（拆分計劃書）
## 定義
$$\text{Split} = \text{Analyze}(A, \text{邊界定義}) \xrightarrow{} \text{Classify}(DocType \to \{A, B\}) \xrightarrow{} \text{CrossRef}(\text{Link識別}) \xrightarrow{} \text{split-plan.md}$$

$$\text{設計律}: \text{frappe-app-split} \approx \text{計劃書模式};\quad \text{不自動執行拆分操作}$$
## 規則
$$R_1:\;\text{計劃書模式：只產 split-plan.md，}\text{不自動執行拆分}；\;∵\;\text{拆分牽動 DocType 與 Link，}\text{須人工審核}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；契約 frappe-contract
## Step 1：輸入確認
$$\text{Input} = (A:\text{app-path}, \text{邊界定義}:\text{業務群組 A vs B})$$

```
App A 路徑：{app_path}（如 apps/large_app）
拆分邊界定義：
  - 業務群組 A（留在原 app）：{描述，如 HR 相關}
  - 業務群組 B（拆出為新 app）：{描述，如 Finance 相關}
目標 App B 名稱：{new_app_name}
```

---
## Step 2：DocType 職責分類
$$\text{Classify}: \forall dt_i \in A \to \{GroupA \mid GroupB \mid \text{Shared}\}$$

```bash
# 列出所有 DocType
find {app_path} -name "*.json" -path "*/doctype/*" \
  -exec grep -l '"doctype": "DocType"' {} \; \
  | sed 's|.*/doctype/||;s|/.*||' | sort

# 依業務群組分類（人工或 AI 輔助）
```

分類矩陣：

| DocType | 當前所屬 | 分配至 | 理由 |
|---------|---------|--------|------|
| `Employee` | App A | App A（留） | HR 核心 |
| `Leave Application` | App A | App A（留） | HR 相關 |
| `Sales Invoice` | App A | App B（拆） | Finance 相關 |
| `Payment Entry` | App A | App B（拆） | Finance 相關 |

---
## Step 3：跨群組 Link 欄位識別
$$\text{CrossRef}: \{dt_i \in A\} \times \{dt_j \in B\} \mid \text{Link}(dt_i, dt_j) \Rightarrow \text{跨 App 依賴}$$

```bash
# 識別 Link 欄位指向另一群組的 DocType
python3 - << 'EOF'
import json, os, glob

# 載入所有 DocType JSON
doctypes = {}
for f in glob.glob('{app_path}/**/doctype/**/*.json', recursive=True):
    with open(f) as fp:
        try:
            data = json.load(fp)
            if data.get('doctype') == 'DocType':
                doctypes[data['name']] = data
        except:
            pass

# 找出 Cross-Reference（Link 欄位）
group_b = {"{DocType1}", "{DocType2}"}  # 拆出至 App B 的 DocType

for name, dt in doctypes.items():
    if name in group_b:
        continue  # 跳過 App B 的 DocType
    for field in dt.get('fields', []):
        if field.get('fieldtype') == 'Link' and field.get('options') in group_b:
            print(f"App A: {name}.{field['fieldname']} → App B: {field['options']}")
EOF
```

---
## Step 4：輸出 split-plan.md
$$\text{Output}: \text{split-plan.md} = \text{Mermaid邊界圖} + \text{DocType分配} + \text{跨App依賴} + \text{Migration Patch} + \text{Checklist}$$

```markdown
# Split Plan：{App A} → {App A} + {App B}
生成時間：{datetime}
審核人：（待填）

## 職責邊界圖

```mermaid
graph TB
    subgraph AppA[App A - HR]
        Employee
        LeaveApplication
        AttendanceRecord
    end
    subgraph AppB[App B - Finance]
        SalesInvoice
        PaymentEntry
        CostCenter
    end
    Employee -->|員工ID| SalesInvoice
    SalesInvoice -->|負責人| Employee
```

## DocType 分配方案

### 留在 App A（HR）
- Employee
- Leave Application
- Attendance Record

### 拆至 App B（Finance）
- Sales Invoice
- Payment Entry
- Cost Center

### Shared（兩方皆需）
- Currency（建議抽成共用 Library App）

## 跨 App 依賴重整方案

| 來源 | Link 欄位 | 目標 | 重整方案 |
|------|----------|------|---------|
| Sales Invoice | `employee` | Employee | frappe-app-link 宣告依賴 |
| Payment Entry | `cost_center` | CostCenter | 移至 App B 內部 Link |

重整步驟：
1. App B 安裝時需要 App A 已安裝（pyproject.toml 宣告依賴）
2. 使用 frappe-app-link 建立 App B → App A 依賴宣告
3. Cross-app Link 欄位保留（Frappe 支援跨 app Link）

## Migration Patch 清單

- [ ] `apps/{app}/{app}/patches/v1_0/split_finance_to_app_b.py`：遷移 Sales Invoice 資料至 App B
- [ ] `apps/{app}/{app}/patches/v1_0/update_links_after_split.py`：更新 Link 欄位指向

Patch 撰寫規範（frappe-app-migrate）：
- 位置為 `apps/{app}/{app}/patches/{version}/{patch}.py`。將 `{app}.patches.{version}.{patch}` 登記在 `apps/{app}/{app}/patches.txt` 的 `[post_model_sync]` 區段。
- 冪等性：多次執行結果相同
- 備份：patch 執行前 frappe.db.commit()

## 執行 Checklist（需人工逐項確認）

- [ ] 職責邊界已確認（業務方確認）
- [ ] 跨 App 依賴方案已確定
- [ ] App B scaffold 已建立（frappe-app-scaffold）
- [ ] 測試環境備份完成
- [ ] Migration patch 已撰寫並測試
- [ ] App B 安裝驗證（frappe-app-deploy）
- [ ] frappe-app-audit 兩個 app 皆通過
- [ ] 舊 App A 中拆出的 DocType 已廢棄（frappe-doctype-deprecate）

## 免責聲明

本計劃書為靜態分析結果，需人工審核後逐步執行。
不自動執行任何拆分操作。生產環境操作前必須完成備份。
```

---

$$\delta(\text{frappe-app-split}) = \text{Input}(A, \text{邊界定義}) \to \text{Classify}(DocType \to GroupA \mid GroupB \mid Shared) \to \text{CrossRef}(\text{Link識別}) \to \text{Output}(Mermaid + 分配 + 依賴 + Patch + Checklist) \xrightarrow{\text{人工審核}} \text{Execute（手動）}$$
