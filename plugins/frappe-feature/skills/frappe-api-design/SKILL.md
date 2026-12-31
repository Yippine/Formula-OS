---
name: frappe-api-design
description: "App 間透過 HTTP 提供 API 時：@frappe.whitelist() 律 + 端點/參數/回傳/錯誤規範 + 認證律（API Key/Session，禁止明文密碼）。"
layer: 3
type: tool
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-app-scaffold, frappe-hook-create]
scope: domain
domain_tag: frappe
---

# Frappe API Design（API 設計律）
## 定義
$$\text{API} = \text{whitelist}(\text{decorator}) \times \text{endpoint}(\text{/api/method/...}) \times \text{return}(\text{dict}) \times \text{auth}(\text{Key} \mid \text{Cookie})$$

$$\text{Error}: \text{business} \Rightarrow \text{frappe.throw()};\quad \text{technical} \Rightarrow \text{raise};\quad \text{URL password} \Rightarrow \text{FORBIDDEN}$$
## 規則
$$R_1:\;\text{對外端點須 @frappe.whitelist()，}\text{回傳 dict，URL 不帶密碼}；\;∵\;\text{API 面向外部，認證與契約須固定}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{business 錯誤 frappe.throw，}\text{technical 錯誤 raise}；\;∵\;\text{錯誤分流利於呼叫端處理}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；契約 frappe-contract；產出 api.py
## Step 1：@frappe.whitelist() 裝飾器律
$$\text{whitelist}: \begin{cases} \text{frappe.whitelist()} & \text{登入用戶可呼叫} \\ \text{frappe.whitelist(allow\_guest=True)} & \text{訪客可呼叫（無需登入）} \end{cases}$$

### 1.1 檔案位置律
```
{app}/
  api.py                    # App 層級 API（通用）
  {module}/
    api.py                  # Module 層級 API（模組專屬）
```

### 1.2 基本結構模板
```python
import frappe
from frappe import _


@frappe.whitelist()
def get_customer_info(customer_name: str) -> dict:
    """取得客戶資訊（需登入）"""
    doc = frappe.get_doc("Customer", customer_name)
    doc.check_permission("read")   # 驗權律見 Step 5 PermCheck
    return {
        "name": doc.name,
        "customer_name": doc.customer_name,
        "status": doc.status
    }


@frappe.whitelist(allow_guest=True)
def get_public_products() -> dict:
    """取得公開商品列表（訪客可呼叫；須登記於 ALLOW_NO_PERMISSION）"""
    products = frappe.get_all(
        "Item",
        filters={"is_sales_item": 1, "disabled": 0},
        fields=["name", "item_name", "item_group"]
    )
    return {"products": products}
```

---
## Step 2：REST 端點律
$$\text{endpoint} = \text{/api/method/\{app\}.\{module\}.\{function\}}$$

端點格式對應 Python 模組路徑：

| Python 路徑 | REST 端點 |
|------------|----------|
| `my_app.api.get_customer_info` | `/api/method/my_app.api.get_customer_info` |
| `my_app.sales.api.create_order` | `/api/method/my_app.sales.api.create_order` |

### HTTP 方法慣例
```
GET  /api/method/{endpoint}?param=value    # 查詢（帶 query string）
POST /api/method/{endpoint}                # 建立/操作（帶 request body）
```

---
## Step 3：參數接收律
$$\text{params}: \text{function args}(\text{明確型別}) \mid \text{frappe.form\_dict}(\text{動態參數})$$

### 3.1 函數參數（推薦）
```python
@frappe.whitelist()
def create_order(customer: str, items: list, delivery_date: str) -> dict:
    # Frappe 自動從 request 解析對應參數
    pass
```

### 3.2 frappe.form_dict（動態場景）
```python
@frappe.whitelist()
def process_webhook() -> dict:
    # 接收所有 request 參數
    data = frappe.form_dict
    event_type = data.get("event_type")
    payload = data.get("payload")
    # ...
```

### 3.3 JSON body 接收
```python
import json

@frappe.whitelist()
def bulk_update(records: str) -> dict:
    # list/dict 參數需從 JSON string 解析
    records_list = json.loads(records)
    # ...
```

---
## Step 4：回傳律（MUST return dict）
$$\text{return}: \text{dict}(\text{MUST}) \xrightarrow{\text{Frappe auto}} \text{JSON response};\quad \text{禁止 return string/list 直接}$$

```python
@frappe.whitelist()
def get_summary() -> dict:
    return {
        "status": "success",
        "data": {...},
        "count": 10
    }

# Frappe 自動包裝為：
# {"message": {"status": "success", "data": {...}, "count": 10}}
```

---
## Step 5：錯誤處理律
$$\text{Error}: \begin{cases} \text{frappe.throw(msg)} & \text{業務邏輯錯誤（HTTP 417）} \\ \text{frappe.throw(msg, exc)} & \text{帶例外類型} \\ \text{raise Exception} & \text{技術錯誤（HTTP 500）} \end{cases}$$

```python
@frappe.whitelist()
def approve_order(order_name: str) -> dict:
    doc = frappe.get_doc("Sales Order", order_name)   # 不存在直接拋錯，不略過檢查
    doc.check_permission("write")                     # 單筆操作：先驗權限再做事

    # 業務邏輯錯誤：使用 frappe.throw()
    if doc.status != "Draft":
        frappe.throw(
            _("只有草稿狀態的訂單可以核准"),
            frappe.ValidationError
        )

    # 技術錯誤：使用 raise
    try:
        doc.submit()
    except Exception as e:
        raise  # 讓 Frappe 處理技術錯誤

    return {"status": "approved", "name": doc.name}
```

$$\text{PermCheck（每個 whitelist 端點開頭）}: \begin{cases} \text{單筆} & \texttt{frappe.get\_doc}(\text{不存在即拋錯}) \to \texttt{doc.check\_permission(ptype)} \\ \text{表層級} & \texttt{frappe.has\_permission(doctype, ptype, throw=True)} \\ \text{公開免驗} & \text{登記於 App 的 }\texttt{ALLOW\_NO\_PERMISSION}\text{ 清單（CI 比對）} \end{cases}$$

---
## Step 6：認證律
$$\text{Auth}: \text{API Key + Secret}(\text{Header}) \mid \text{Session Cookie};\quad \text{FORBIDDEN}: \text{URL password}$$

### 6.1 API Key 認證（推薦用於程式呼叫）
```bash
# 產生 API Key：Frappe UI → User → API Access → Generate Keys

# 呼叫方式：Header 傳遞
curl -X GET "https://{site}/api/method/{endpoint}" \
  -H "Authorization: token {api_key}:{api_secret}"
```

### 6.2 Session Cookie 認證（用於瀏覽器）
```javascript
// 前端已登入時，Cookie 自動附帶
fetch('/api/method/my_app.api.get_data', {
  credentials: 'include'  // 包含 session cookie
})
```

### 6.3 禁止事項
```bash
# FORBIDDEN：URL 明文密碼
curl "https://{site}/api/method/{endpoint}?password=secret123"  # X

# FORBIDDEN：GET 參數傳遞 API Secret
curl "https://{site}/api?api_secret=abc"  # X
```

---
## Step 7：API 文件格式（Markdown）
$$\text{Doc}: \text{endpoint} \times \text{method} \times \text{params} \times \text{response} \times \text{example}$$

```markdown
## GET /api/method/my_app.api.get_customer_info

**描述**：取得指定客戶的基本資訊

**認證**：需登入（API Key 或 Session Cookie）

**參數**

| 參數 | 類型 | 必填 | 說明 |
|------|------|------|------|
| customer_name | string | Y | 客戶名稱（DocType name） |

**回應**

```json
{
  "message": {
    "name": "CUST-001",
    "customer_name": "台灣科技股份有限公司",
    "status": "Active"
  }
}
```

**錯誤碼**

| HTTP | 說明 |
|------|------|
| 403  | 無存取權限 |
| 404  | 客戶不存在 |
| 417  | 業務邏輯錯誤 |
```

---

$$\delta(\text{frappe-api-design}) = \text{whitelist}(\text{decorator}) \xrightarrow{} \text{endpoint}(\text{/api/method/...}) \xrightarrow{} \text{params}(\text{args} \mid \text{form\_dict}) \xrightarrow{} \text{return}(\text{dict}) \xrightarrow{error} \text{throw}(\text{biz}) \mid \text{raise}(\text{tech}) \times \text{auth}(\text{Key/Cookie，no-URL-password})$$
