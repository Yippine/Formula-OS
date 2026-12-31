---
name: frappe-report-create
description: "Frappe Report 建立（Query/Script/Custom）+ 必要檔案律 + fixtures 律。"
layer: 1
type: crud
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-fixture-export, frappe-doctype-create]
scope: domain
domain_tag: frappe
---

# Frappe Report Create（報表建立）
## 定義
$$\text{Report} = \text{TypeRoute}(Query \mid Script \mid Custom) \xrightarrow{} \text{Files}(JSON + JS + Script Report 的 Python) \xrightarrow{} \text{位置律} \xrightarrow{} \text{fixtures}(\text{Custom型必須})$$
## 規則
$$R_1:\;\text{Report 依類型將定義與程式放在 app/module/report/name/，Custom 型必入 fixtures}；\;∵\;\text{位置錯誤無法載入，Custom 型未入 fixtures 於 deploy 遺失}；\;\text{執行者：自律}$$
## 架構
無腳本／hook；產出 report 目錄（JSON、JS，Script Report 加 Python）與 fixtures；測試用 bench console。

---

## Step 1：Report 類型選擇
$$\text{TypeRoute} = \begin{cases} Query & \text{SQL查詢，快速建立} \\ Script & \text{Python複雜邏輯，彈性高} \\ Custom & \text{UI建立，非開發者友善，需fixtures} \end{cases}$$

| 類型 | 適用場景 | 技術要求 |
|------|---------|---------|
| Query Report | 單純 SQL 聚合 / 多表 JOIN | SQL |
| Script Report | 複雜計算 / 跨 DocType 邏輯 | Python |
| Custom Report | 非技術人員建立 / 臨時報表 | 無 |

---

## Step 2：位置律
$$\text{位置律}: \text{report} \in \{app\}/\{module\}/\text{report}/\{report\_name\}/$$

```
{app}/
└── {module}/
    └── report/
        └── {report_name}/
            ├── {report_name}.json   # Report 定義
            ├── {report_name}.py     # Script Report 的 Python 邏輯
            └── {report_name}.js     # 前端過濾條件
```

命名律：`report_name` 使用 snake_case（如 `monthly_sales_summary`）

---

## Step 3A：Query Report 建立
$$\text{QueryReport}: SQL \xrightarrow{} \text{columns} + \text{filters} \xrightarrow{} \text{render}$$

`{report_name}.json`（Report 定義）：

```json
{
 "add_total_row": 0,
 "columns": [
  {"fieldname": "name", "label": "單號", "fieldtype": "Link", "options": "{DocType}", "width": 150},
  {"fieldname": "total", "label": "金額", "fieldtype": "Currency", "width": 120}
 ],
 "creation": "{datetime}",
 "disabled": 0,
 "docstatus": 0,
 "doctype": "Report",
 "filters": [],
 "is_standard": "Yes",
 "module": "{Module}",
 "name": "{Report Title}",
 "report_name": "{Report Title}",
 "report_type": "Query Report",
 "ref_doctype": "{DocType}",
 "query": "SELECT name, total FROM `tab{DocType}` WHERE docstatus = 1 AND posting_date >= %(from_date)s AND posting_date <= %(to_date)s ORDER BY posting_date DESC"
}
```

建立報表時將 `{DocType}` 換成固定的 DocType 名稱。Query Report 執行 JSON 的 `query`，並以篩選值綁定 `%(from_date)s` 與 `%(to_date)s`。

`{report_name}.js`（前端過濾器）：

```javascript
// {app}/{module}/report/{report_name}/{report_name}.js
frappe.query_reports["{Report Title}"] = {
    filters: [
        {
            fieldname: "from_date",
            label: __("From Date"),
            fieldtype: "Date",
            reqd: 1,
            default: frappe.datetime.month_start()
        },
        {
            fieldname: "to_date",
            label: __("To Date"),
            fieldtype: "Date",
            reqd: 1,
            default: frappe.datetime.month_end()
        },
    ]
};
```

---

## Step 3B：Script Report 建立
$$\text{ScriptReport}: Python(\text{複雜邏輯}) \xrightarrow{} columns + data + chart?$$

`{report_name}.py`（Script 邏輯）：

```python
# Script Report 支援 chart 輸出
def execute(filters=None):
    columns = get_columns()
    data = get_data(filters)
    chart = get_chart(data)
    return columns, data, None, chart

def get_chart(data):
    return {
        "data": {
            "labels": [d.get("month") for d in data],
            "datasets": [{
                "name": "金額",
                "values": [d.get("total") for d in data]
            }]
        },
        "type": "bar"
    }
```

---

## Step 4：Jinja Filter 用法（Report 內）
$$\text{JinjaFilter}: \texttt{\{\{ frappe.format\_value(value, df) \}\}}$$

```python
# 在 Python 格式化輸出值
formatted = frappe.format_value(
    value,
    {"fieldtype": "Currency", "options": "currency"}
)

# 在 Jinja 模板（Email Alert / Print Format）
# {{ frappe.format_value(doc.total, {"fieldtype": "Currency"}) }}
```

---

## Step 5：Fixtures 律（Custom Report MUST）
$$\text{fixtures律}: \text{Custom Report} \Rightarrow \text{fixtures 必須};\quad \text{Query/Script} \xrightarrow{\text{建議}} \text{fixtures}$$

`hooks.py` 加入：

```python
fixtures = [
    # Custom Report（必須）
    {"dt": "Report", "filters": [["ref_doctype", "in", ["{DocType}"]]]},
    # Query/Script Report（建議加入，確保部署一致性）
    {"dt": "Report", "filters": [["module", "=", "{Module}"]]},
]
```

匯出：

```bash
bench --site {site} export-fixtures --app {app}
git add {app}/fixtures/
git commit -m "feat: add {report_name} report fixtures"
```

---

## Step 6：Report 測試
```bash
# 在 bench console 測試
bench --site {site} console

# >>> report = frappe.get_doc("Report", "{Report Title}")
# >>> columns, data = report.execute_query_report({"from_date": "2026-01-01", "to_date": "2026-12-31"})
# >>> print(f"Columns: {len(columns)}, Rows: {len(data)}")
```

---

$$\delta(\text{frappe-report-create}) = \text{TypeRoute}(Query \mid Script \mid Custom) \to \text{位置律}(app/module/report/name/) \to \text{Files}(JSON + JS + Script Report 的 Python) \xrightarrow{Custom: MUST} \text{fixtures}(hooks.py \to export \to commit) \to \text{Test}(\text{bench console})$$
