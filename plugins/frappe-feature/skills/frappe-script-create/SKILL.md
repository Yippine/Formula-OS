---
name: frappe-script-create
description: "Server/Client Script 建立：命名律 + 安全律 + fixtures 律。"
layer: 1
type: crud
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-fixture-export, frappe-hook-create]
scope: domain
domain_tag: frappe
---

# Frappe Script Create（Script 建立律）
## 定義
$$\text{Script} = \text{TypeRoute}(Server \mid Client) \xrightarrow{} \text{命名律} \xrightarrow{} \text{安全律} \xrightarrow{} \text{fixtures}(\text{MUST})$$
## 規則
$$R_1:\;\text{Script 不得使用 eval／os.system／subprocess，Server／Client Script 皆入 fixtures}；\;∵\;\text{不安全呼叫形成注入面，未入 fixtures 於 deploy 遺失}；\;\text{執行者：自律}$$
## 架構
無腳本／hook；產出 Server／Client Script 與 fixtures；邊界與 frappe-page-create 分工。

---

## Step 1：類型選擇

$$\text{TypeRoute} = \begin{cases} \text{Server Script} & \text{後端邏輯（DB/API/計算），Setup → Server Script} \\ \text{Client Script} & \text{前端互動（validation/visibility/auto-fill）} \end{cases}$$

| 類型 | 場景 | 語言 | 位置 |
|------|------|------|------|
| Server Script | DocType Event / API Method / Scheduler | Python | Frappe UI |
| Client Script | Form Validation / Field Visibility / Auto-fill | JavaScript | Frappe UI |

---

## Step 2A：Server Script 建立

$$\text{ServerScript}: \text{Setup} \to \text{Server Script} \to \text{New}$$

建立路徑：**Setup → Server Script → New**

### 命名律

$$\text{命名律}: \text{name} = \{App\}\;\{DocType\}\;\{Event\}$$

範例：`HR Leave Application Before Save`、`Finance Sales Invoice On Submit`

### 觸發類型設定

| Script Type | 觸發時機 | 適用場景 |
|-------------|---------|---------|
| `DocType Event` | 文件事件（before_save/on_submit/...） | 業務邏輯 |
| `API` | `@frappe.whitelist()` 方法 | 外部呼叫 |
| `Scheduler` | 定時任務 | 背景作業 |

### DocType Event 範例

```python
# Script Type: DocType Event
# DocType: Leave Application
# DocType Event: Before Save
# 可用變數：doc, frappe
if doc.status == "Approved" and not doc.approver:
    frappe.throw("核准前必須指定核准人")

# 設定欄位值
doc.last_modified_by = frappe.session.user

# 查詢其他文件
employee = frappe.get_doc("Employee", doc.employee)
doc.department = employee.department
```

### API Script 範例

```python
# Script Type: API
# API Method: get_employee_info
# 呼叫方式：
# frappe.call({method: "get_employee_info", args: {employee: "EMP-001"}})
employee_id = frappe.form_dict.get("employee")
if not employee_id:
    frappe.throw("employee 參數必填")

emp = frappe.get_doc("Employee", employee_id)
frappe.response["message"] = {
    "name": emp.name,
    "department": emp.department,
    "designation": emp.designation
}
```

### Scheduler Script 範例

```python
# Script Type: Scheduler
# Scheduler Event: Daily
# 每日執行的定時任務
overdue = frappe.get_all(
    "Leave Application",
    filters={"status": "Pending", "from_date": ["<", frappe.utils.today()]},
    fields=["name", "employee"]
)
for app in overdue:
    frappe.sendmail(
        recipients=[frappe.get_value("Employee", app.employee, "company_email")],
        subject="待審批假單提醒",
        message=f"假單 {app.name} 已逾期，請儘速審批。"
    )
```

---

## Step 2B：Client Script 建立

$$\text{ClientScript}: \text{frappe.ui.form.on}(DocType, \{field: function(frm, cdt, cdn)\})$$

建立路徑：**Setup → Client Script → New**

命名律：`{App} {DocType} Form`

```javascript
// Client Script for: Leave Application
frappe.ui.form.on('Leave Application', {
    // 表單載入時
    onload: function(frm) {
        if (frm.is_new()) {
            frm.set_value('employee', frappe.session.user);
        }
    },

    // 欄位變更時
    leave_type: function(frm) {
        if (frm.doc.leave_type === 'Annual Leave') {
            frm.set_df_property('approver', 'reqd', 1);
        } else {
            frm.set_df_property('approver', 'reqd', 0);
        }
    },

    // 欄位可見性控制
    status: function(frm) {
        frm.toggle_display('rejection_reason', frm.doc.status === 'Rejected');
    },

    // Auto-fill
    employee: function(frm) {
        if (frm.doc.employee) {
            frappe.call({
                method: 'frappe.client.get_value',
                args: {
                    doctype: 'Employee',
                    fieldname: 'department',
                    filters: {name: frm.doc.employee}
                },
                callback: function(r) {
                    frm.set_value('department', r.message.department);
                }
            });
        }
    }
});

// Child Table 欄位變更
frappe.ui.form.on('Leave Application Detail', {
    hours: function(frm, cdt, cdn) {
        let row = locals[cdt][cdn];
        frappe.model.set_value(cdt, cdn, 'amount', row.hours * row.rate);
        frm.refresh_field('details');
    }
});
```

---

## Step 3：安全律

$$\text{安全律}: \sim\text{eval}() \land \sim\text{os.system}() \land \sim\text{subprocess};\quad \text{違反 → ABORT}$$

| 禁止操作 | 替代方案 |
|---------|---------|
| `eval(code)` | 明確邏輯分支 |
| `os.system(cmd)` | `frappe.utils.execute_in_shell()` 謹慎使用 |
| `subprocess.run()` | 避免；確有需要透過 hooks.py |
| `exec(code)` | 明確函式呼叫 |
| 直接 SQL（`frappe.db.sql`） | 優先用 `frappe.get_doc/get_all` |

---

## Step 4：fixtures 律（MUST）

$$\text{fixtures律}: \text{Script DocType} \Rightarrow \text{fixtures MUST};\quad \sim\text{fixtures} \to \text{deploy遺失}$$

`hooks.py` 加入：

```python
fixtures = [
    {"dt": "Server Script", "filters": [["module", "=", "{Module}"]]},
    {"dt": "Client Script", "filters": [["module", "=", "{Module}"]]},
]
```

匯出並提交：

```bash
bench --site {site} export-fixtures --app {app}
git add {app}/fixtures/
git commit -m "feat: add {DocType} server/client scripts fixtures"
```

---

## Step 5：測試驗證

```javascript
// 前端測試 Client Script（在 Browser Console）
// 觸發欄位事件
cur_frm.trigger('leave_type');

// 驗證 Server Script（API 類型）
frappe.call({
    method: 'get_employee_info',
    args: {employee: 'EMP-001'},
    callback: function(r) {
        console.log(r.message);
    }
});
```

```bash
# 後端測試 Server Script（bench console）
bench --site {site} console
# >>> doc = frappe.get_doc("Leave Application", "LA-001")
# >>> doc.save()  # 觸發 Before Save Server Script
```

---

$$\delta(\text{frappe-script-create}) = \text{TypeRoute}(Server \mid Client) \to \text{命名律}(App\;DocType\;Event) \to \text{TriggerType}(DocTypeEvent \mid API \mid Scheduler) \xrightarrow{\text{安全律}} \sim eval \land \sim os.system \xrightarrow{\text{MUST}} \text{fixtures}(hooks.py \to export \to commit)$$
