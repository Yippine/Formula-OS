---
name: frappe-print-format-create
description: "Print Format 建立（Standard/Jinja）+ CSS hook + fixtures 律(L5)。"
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

# Frappe Print Format Create（列印格式建立）
## 定義
$$\text{PrintFormat} = \text{TypeRoute}(Standard \mid CustomHTML) \xrightarrow{} \text{Jinja律} \xrightarrow{} \text{CSS律} \xrightarrow{} \text{紙張設定} \xrightarrow{\text{MUST}} \text{fixtures}$$
## 規則
$$R_1:\;\text{Print Format 必入 fixtures，Jinja 只讀 doc 欄位並用 format_value，CSS 走 hook}；\;∵\;\text{未入 fixtures 於 deploy 遺失，裸值輸出格式錯亂}；\;\text{執行者：自律}$$
## 架構
無腳本／hook；產出 Print Format 與 print_format_css hook 設定。

---

## Step 1：建立路徑
建立路徑：**Setup → Print Format → New**

$$\text{必填欄位} = \{name, \; doc\_type, \; print\_format\_type, \; module\}$$

| 欄位 | 值 | 說明 |
|------|---|------|
| `name` | `{DocType} {版本/用途}` | 如 `Sales Invoice Formal` |
| `doc_type` | `{DocType}` | 套用的 DocType |
| `print_format_type` | `Jinja` 或 `Standard` | 見下方類型說明 |
| `module` | `{Module}` | 所屬模組 |

---

## Step 2：類型選擇
$$\text{TypeRoute} = \begin{cases} Standard & \text{UI拖拉設計，快速建立，彈性低} \\ CustomHTML & \text{Jinja模板，完全控制排版} \end{cases}$$

| 類型 | 適用場景 | 技術需求 |
|------|---------|---------|
| Standard | 簡單格式 / 非技術人員 | 無 |
| Custom HTML（Jinja） | 複雜排版 / 表格 / 條碼 | HTML + Jinja |

---

## Step 3：Jinja 模板律
$$\text{Jinja律}: \texttt{\{\{ doc.field\_name \}\}} + \texttt{\{\% for item in doc.items \%\}}$$

基本結構：

```html
{# Print Format HTML（Custom HTML 類型）#}
<!DOCTYPE html>
<html>
<head>
    <style>
        /* 樣式在此或透過 CSS hook 注入 */
        .print-format { font-family: "Noto Sans TC", sans-serif; }
        .header { text-align: center; margin-bottom: 20px; }
        table { width: 100%; border-collapse: collapse; }
        th, td { border: 1px solid #ccc; padding: 8px; }
    </style>
</head>
<body class="print-format">
    <!-- Header -->
    <div class="header">
        <h2>{{ doc.company }}</h2>
        <h3>{{ _(doc.doctype) }}</h3>
    </div>

    <!-- 基本資訊 -->
    <table class="info-table">
        <tr>
            <td>單號</td>
            <td>{{ doc.name }}</td>
            <td>日期</td>
            <td>{{ frappe.format_date(doc.posting_date) }}</td>
        </tr>
        <tr>
            <td>客戶</td>
            <td colspan="3">{{ doc.customer_name }}</td>
        </tr>
    </table>

    <!-- 明細表格 -->
    <table class="items-table" style="margin-top: 20px;">
        <thead>
            <tr>
                <th>項次</th>
                <th>品名</th>
                <th>數量</th>
                <th>單價</th>
                <th>小計</th>
            </tr>
        </thead>
        <tbody>
            {% for item in doc.items %}
            <tr>
                <td>{{ loop.index }}</td>
                <td>{{ item.item_name }}</td>
                <td>{{ item.qty }} {{ item.uom }}</td>
                <td>{{ frappe.format_value(item.rate, {"fieldtype": "Currency"}) }}</td>
                <td>{{ frappe.format_value(item.amount, {"fieldtype": "Currency"}) }}</td>
            </tr>
            {% endfor %}
        </tbody>
        <tfoot>
            <tr>
                <td colspan="4" style="text-align: right;"><strong>合計</strong></td>
                <td><strong>{{ frappe.format_value(doc.grand_total, {"fieldtype": "Currency"}) }}</strong></td>
            </tr>
        </tfoot>
    </table>

    <!-- 條件性顯示 -->
    {% if doc.terms %}
    <div class="terms" style="margin-top: 20px;">
        <h4>付款條件</h4>
        <p>{{ doc.terms }}</p>
    </div>
    {% endif %}

    <!-- 簽名欄 -->
    <div class="signature" style="margin-top: 40px; display: flex; justify-content: space-around;">
        <div>製單：___________</div>
        <div>核准：___________</div>
        <div>客戶簽收：___________</div>
    </div>
</body>
</html>
```

常用 Jinja 過濾器：

```jinja2
{# 日期格式化 #}
{{ frappe.format_date(doc.posting_date) }}

{# 金額格式化 #}
{{ frappe.format_value(doc.grand_total, {"fieldtype": "Currency"}) }}

{# 數字格式化 #}
{{ frappe.format_value(doc.qty, {"fieldtype": "Float", "precision": 2}) }}

{# 翻譯 #}
{{ _("Invoice") }}

{# 條件 #}
{% if doc.status == "Paid" %} 已付款 {% endif %}

{# 子表迴圈 #}
{% for item in doc.items %}
    {{ loop.index }}. {{ item.item_name }}
{% endfor %}
```

---

## Step 4：CSS 律（全域樣式注入）
$$\text{CSS律}: \text{print\_format\_css hook} \xrightarrow{} \text{全域注入};\quad \text{避免每個 Print Format 重複定義}$$

`hooks.py` 加入全域 Print CSS：

```python
# hooks.py
print_format_css = "public/css/print_format.css"
```

建立 `{app}/public/css/print_format.css`：

```css
/* 全域 Print Format 樣式 */
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+TC&display=swap');

body {
    font-family: "Noto Sans TC", "Microsoft JhengHei", sans-serif;
    font-size: 11pt;
    color: #333;
}

.print-heading {
    text-align: center;
    border-bottom: 2px solid #333;
    margin-bottom: 15px;
}

table.print-table {
    width: 100%;
    border-collapse: collapse;
}

table.print-table th,
table.print-table td {
    border: 1px solid #999;
    padding: 6px 8px;
}

table.print-table th {
    background-color: #f0f0f0;
    font-weight: bold;
}

@media print {
    .page-break { page-break-after: always; }
    .no-print { display: none; }
}
```

---

## Step 5：紙張設定
$$\text{紙張}: A4 \mid Letter;\quad \text{margin} = \{top, right, bottom, left\}$$

在 Print Format 設定欄位：

| 欄位 | 建議值 |
|------|-------|
| `paper_size` | `A4` |
| `orientation` | `Portrait`（直式）或 `Landscape`（橫式） |
| `margin_top` | `15mm` |
| `margin_bottom` | `15mm` |
| `margin_left` | `15mm` |
| `margin_right` | `10mm` |

---

## Step 6：fixtures 律（MUST）
$$\text{fixtures律}: \text{Print Format} \in fixtures \Rightarrow \text{MUST};\quad \sim\text{fixtures} \to \text{deploy遺失}$$

`hooks.py` 加入：

```python
fixtures = [
    {"dt": "Print Format", "filters": [["doc_type", "in", ["{DocType}"]]]},
]
```

匯出：

```bash
bench --site {site} export-fixtures --app {app}
git add {app}/fixtures/
git commit -m "feat: add {DocType} print format fixtures"
```

---

## Step 7：預覽與測試
$$\text{Preview}: \text{bench execute frappe.get\_print}(doctype, docname, format)$$

```bash
# 預覽 Print Format HTML（輸出至 stdout）
bench --site {site} execute frappe.get_print \
    --args '["Sales Invoice", "SINV-2026-00001", "Sales Invoice Formal"]'

# 或在 bench console
bench --site {site} console
# >>> html = frappe.get_print("Sales Invoice", "SINV-2026-00001", "Sales Invoice Formal")
# >>> print(html[:500])  # 確認前 500 字元
# 產生 PDF 預覽
bench --site {site} execute frappe.utils.pdf.get_pdf \
    --args '["<html>...</html>"]' > /tmp/preview.pdf
```

---

$$\delta(\text{frappe-print-format-create}) = \text{TypeRoute}(Standard \mid CustomHTML) \to \text{Jinja律}(doc.field \mid loop \mid format\_value) \to \text{CSS律}(\text{print\_format\_css hook}) \to \text{紙張}(A4 + margin) \xrightarrow{\text{MUST}} \text{fixtures}(hooks.py \to export \to commit) \to \text{Preview}(\text{bench execute})$$
