---
name: frappe-approval-flow
description: "審批流 DocType 設計：狀態機(Draft→Approved/Rejected) + Transition + Notification + fixtures 強制律。"
layer: 1
type: tool
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-fixture-export, frappe-permission-setup, frappe-hook-create]
scope: domain
domain_tag: frappe
---

# Frappe Approval Flow（審批流設計）

## 定義

$$\text{ApprovalFlow} = \text{StateMachine}(\text{States} \times \text{Transitions}) \xrightarrow{\text{Workflow DocType}} \text{EmailAlert}(\text{on-state-change}) \xrightarrow{\text{fixtures}} \text{Git版本律}$$

## 規則
$$\text{trigger}: \text{用戶說「Frappe 審批流」}\mid \text{「Frappe Workflow」} \Rightarrow \text{dispatch}(\text{frappe-approval-flow});\quad \sim \text{workflow-create}$$

> **分工**：本 skill 負責**設計**審批流（狀態、轉移、誰能按、通知）；設計完要進 Git，交 `frappe-fixture-export`（其 Step 1 的 Workflow 條目只示範怎麼宣告匯出，不教設計）。兩者不重疊：先本 skill，後 fixture-export。

## 架構
契約：frappe-contract｜連線：frappe-fixture-export、frappe-permission-setup、frappe-hook-create

## Step 1：建立路徑確認

Frappe Workflow 設定路徑：**Setup → Workflow → New**

$$\text{Path}: \text{Setup} \to \text{Workflow} \to \text{New Workflow}$$

必填欄位：

| 欄位 | 說明 |
|------|------|
| `workflow_name` | 唯一名稱（如 `Leave Approval`） |
| `document_type` | 目標 DocType |
| `is_active` | 啟用狀態（見 is_active 律） |
| `workflow_state_field` | DocType 上存放狀態的 field（需事先建立） |

## Step 2：is_active 律（單一 active 律）

$$\text{is\_active律}: \forall \text{DocType} \to |\{w \mid w.\text{is\_active} = 1\}| \leq 1$$

同一 DocType 只能有一個 active workflow。啟用新 workflow 前必須停用舊有：

```python
# 確認無重複 active workflow
existing = frappe.get_all(
    "Workflow",
    filters={"document_type": doctype, "is_active": 1},
    fields=["name"]
)
if existing:
    raise frappe.ValidationError(f"DocType {doctype} 已有 active workflow: {existing[0].name}")
```

## Step 3：States 狀態機設計

$$\text{States} = \{Draft,\; Pending,\; Approved,\; Rejected\}$$

標準狀態配置（可依業務調整）：

| State | Style | Allow Edit | Doc Status |
|-------|-------|------------|------------|
| `Draft` | `inverse` | Yes | Saved (0) |
| `Pending` | `warning` | No | Saved (0) |
| `Approved` | `success` | No | Submitted (1) |
| `Rejected` | `danger` | No | Saved (0) |

## Step 4：Transitions 轉換律

$$\text{Transition} = (from\_state, to\_state, \text{allowed\_role}, action, condition?)$$

每條 Transition 必須定義：

| 欄位 | 必填 | 說明 |
|------|------|------|
| `state` | 是 | from_state |
| `next_state` | 是 | to_state |
| `allowed` | 是 | Role（如 `HR Manager`） |
| `action` | 是 | 按鈕文字（如 `Submit for Approval`） |
| `condition` | 否 | Python 表達式（如 `doc.amount > 10000`） |

標準審批 Transitions：

```
Draft       --[Submit for Approval / Applicant]--> Pending
Pending     --[Approve / HR Manager]-------------> Approved
Pending     --[Reject  / HR Manager]-------------> Rejected
Rejected    --[Revise  / Applicant]--------------> Draft
```

## Step 5：Notification 整合

$$\text{EmailAlert}: \text{state-change} \xrightarrow{\text{trigger}} \text{notify}(\text{recipients}, \text{template})$$

建立路徑：**Setup → Notification → New（舊版叫 Email Alert）**

```yaml
# Notification 設定
document_type: {DocType}
event: "Value Change"
value_changed: workflow_state  # 監聽 workflow_state_field
recipients:
  - recipient_by_role: HR Manager
subject: "{{ doc.workflow_state }}: {{ doc.name }}"
message: |
  {{ doc.workflow_state }} by {{ frappe.session.user }}
  Document: {{ doc.name }}
  Link: {{ frappe.utils.get_url_to_form(doc.doctype, doc.name) }}
```

## Step 6：fixtures 律（MUST）

$$\text{fixtures律}: \text{Workflow} \in \text{fixtures} \Rightarrow \text{hooks.py 宣告} \to \text{bench export-fixtures} \to \text{git commit}$$

`hooks.py` 加入：

```python
fixtures = [
    {"dt": "Workflow", "filters": [["document_type", "in", ["{DocType}"]]]},
    {"dt": "Notification", "filters": [["document_type", "in", ["{DocType}"]]]},
]
```

執行匯出：

```bash
bench --site {site} export-fixtures
git add {app}/fixtures/
git commit -m "feat: add {DocType} approval workflow fixtures"
```

## Step 7：限制說明

$$\text{Limit}: \text{FrappeWorkflow} \approx \text{文件審批};\quad \text{複雜業務流程} \Rightarrow \text{hooks.py}(\text{preferred})$$

| 場景 | 建議工具 |
|------|---------|
| 文件多人審批（Leave/PO/Expense） | Frappe Workflow |
| 條件分支業務邏輯（計算/整合） | hooks.py `doc_events` |
| 定時觸發 | hooks.py `scheduler_events` |
| 跨系統整合 | Server Script / API |

$$\delta(\text{frappe-approval-flow}) = \text{is\_active律}(\text{唯一性}) \to \text{States}(Draft \mid Pending \mid Approved \mid Rejected) \to \text{Transitions}(from, to, role, action, cond?) \to \text{EmailAlert}(\text{state-change}) \xrightarrow{\text{MUST}} \text{fixtures}(hooks.py \to export \to commit)$$
