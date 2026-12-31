---
name: frappe-hook-create
description: "建 hooks.py：指名 doc_events＋extend 擴充；不覆寫、唯讀 boot。"
layer: 1
type: crud
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: []
scope: domain
domain_tag: frappe
---

# Frappe Hook Create（Hook 建立與註冊）

## 定義

$$\text{HookCreate} = \text{TypeSelect}(doc\_events \mid scheduler \mid extend \mid has\_permission_{dict}) \xrightarrow{} \text{NoLastWins} \wedge \text{ReadOnlyBoot} \xrightarrow{} \text{AppendStrategy} \xrightarrow{} \text{Restart} \xrightarrow{} \text{Verify}$$

## 規則
$$\text{核心保護律}: \sim\text{修改 frappe/erpnext hooks.py};\quad \text{AppendMerge} \succ \text{Overwrite}$$

## 架構
契約：frappe-contract

## Step 1：Hook 類型速查

$$H = \{doc\_events,\; scheduler\_events,\; extend\_doctype\_class,\; has\_permission\;(\text{dict，限自家 DocType})\}；\;override\_\ast \to \text{上架 App FORBIDDEN}$$

| Hook 類型 | 用途 | 觸發時機 |
|-----------|------|---------|
| `doc_events` | 指名 DocType 的生命週期事件 | on_submit / on_cancel / on_update 等 |
| `scheduler_events` | 排程背景任務（外呼須有 Settings 開關） | all / daily / weekly / monthly |
| `extend_doctype_class` | 擴充他 App／框架 DocType 類別（MRO 疊加，多 App 可共存，v16+） | 類別載入時 |
| `has_permission` | 自家 DocType 的文件級否決 | 有文件實體的權限檢查時 |

## Step 2：hooks.py 三大類型寫法

### doc_events（文件事件）

```python
# {app}/hooks.py
doc_events = {
    "Sales Invoice": {
        "on_submit": "app.module.method.on_invoice_submit",
        "on_cancel": "app.module.method.on_invoice_cancel",
    },
    "Purchase Order": {
        "on_update": "app.module.method.on_po_update",
        "after_insert": "app.module.method.on_po_insert",
        "on_trash": "app.module.method.on_po_trash",
    }
}
```

**常見事件速查表**：

| 事件 | 說明 |
|------|------|
| `on_submit` | 文件提交後 |
| `on_cancel` | 文件取消後 |
| `on_update` | 儲存後（含 amend） |
| `after_insert` | 新增後（含 draft） |
| `on_trash` | 刪除前 |

### scheduler_events（排程任務）

```python
# {app}/hooks.py
scheduler_events = {
    "all": [
        "app.tasks.all.run_every_minute"
    ],
    "daily": [
        "app.tasks.daily.daily_report",
        "app.tasks.daily.sync_data"
    ],
    "weekly": [
        "app.tasks.weekly.weekly_cleanup"
    ],
    "monthly": [
        "app.tasks.monthly.monthly_summary"
    ]
}
```

### extend_doctype_class（擴充他人 DocType，取代 override）

```python
# {app}/hooks.py — 多 App 可同時擴充同一 DocType（MRO 疊加）
extend_doctype_class = {
    "Sales Invoice": ["{app}.overrides.sales_invoice.SalesInvoiceMixin"],
}

# {app}/overrides/sales_invoice.py
class SalesInvoiceMixin:
    def validate(self):
        super().validate()          # 必呼叫 super，保留原行為與他 App 擴充
        self.{prefix}_check()
```

### NoLastWins 律（frappe-contract L3；L11 M11・M12）

$$override\_whitelisted\_methods \cup override\_doctype\_class\;\text{取}\;overrides[-1]\;(\text{最後安裝者，跨 App 必衝突}) \Rightarrow \text{上架 App 全禁（含自家方法／DocType；Frappe Cloud 審核 Major）}；\;\text{改用}\;extend\_doctype\_class + \text{指名 }doc\_events$$

$$doc\_events[\texttt{"*"}] \to \text{FORBIDDEN（press code\_quality 亦 Warn）}；\;doc\_events[\texttt{"User"}] \not\ni \text{寫 roles／Has Role／module\_profile／role\_profile}；\;before\_request \not\ni \text{改寫（monkeypatch：對匯入模組屬性賦值、setattr）}$$

$$has\_permission \in \text{dict}（\text{字串／list}\to\text{v16 出錯}）\wedge \text{鍵}\subseteq\text{自家 DocType} \wedge has\_permission[\texttt{"*"}] \to \text{FORBIDDEN}；\;\text{函式結尾明確 }\texttt{return True}（\text{v16 判 }\texttt{if not result}\text{，回 None＝拒絕}）$$

```python
# {app}/hooks.py
has_permission = {"{Prefix} {DocType}": "{app}.permissions.{doctype}_has_permission"}

# {app}/permissions.py — 只能否決不能授權；清單／報表另寫 permission_query_conditions
def {doctype}_has_permission(doc, ptype="read", user=None, debug=False):
    if some_deny_condition(doc, user):
        return False
    return True   # 一定要明確回傳 True
```

$$\text{需求}: \neg X \to Y \begin{cases} \text{改他 App DocType 行為}: \neg\,\text{`override_doctype_class`（任何 DocType）} \to \text{`extend_doctype_class` ＋ 指名 `doc_events`} \\ \text{改 API 回傳}: \neg\,\text{`override_whitelisted_methods`（含自家方法）} \to \text{自家新端點；必要時送上游 PR} \\ \text{文件級權限}: \neg\,\text{`has_permission` 字串／list、`"*"` 鍵、指他人 DocType} \to \text{dict 指自家 DocType，結尾 `return True`} \\ \text{所有文件存檔都要處理}: \neg\,\text{`doc_events["*"]`} \to \text{逐一列出自家關心的 DocType} \\ \text{新使用者自動授權}: \neg\,\text{`doc_events["User"]` 寫 roles／module\_profile} \to \text{交平台開通流程（frappe-contract L13）} \\ \text{改請求流程}: \neg\,\text{`before_request` 內替換模組函式} \to \text{自家路由／`website_route_rules`；做不到就送上游 PR} \end{cases}$$

### ReadOnlyBootLaw（唯讀 boot；L11 M10）

$$\forall\,h \in \{boot\_session,\;extend\_bootinfo,\;on\_session\_creation,\;on\_login\}: \text{可達函式} \not\ni \{\texttt{set\_value},\;\texttt{save},\;\texttt{insert},\;\texttt{commit},\;\text{寫入型 db.sql}\}；\;\text{只增改自家 bootinfo key}；\;\text{導流} \Rightarrow \text{先判自家入場角色}$$

$$\because\;\text{boot 每次登入都跑，寫全站欄位（如 `Workspace.public`）會讓「後登入者」改掉別人看到的畫面}；\;\text{可做}=\text{讀 DB、在 `bootinfo` 加 `bootinfo.{app}_xxx`}；\;\neg\,\text{改 `desktop_icons`、`app_data` 等共用 key}$$

機械檢查：`frappe-app-audit/scripts/marketplace_audit.py`（M4、M10）。

### 保留 key 禁止清單（frappe-contract L3／L11 M1・M2・M4・M15）

$$\text{Reserved} = \{\texttt{frappe.apps.get\_apps}\;(\text{override}),\;home\_page,\;role\_home\_page,\;boot\_session\text{ 改 desktop\_icons}\} \to \text{FORBIDDEN}（\text{多 App 同 bench 後裝者覆蓋前者}）$$

$$\text{需求}: \neg X \to Y \begin{cases} \text{控制 App 圖示誰看得到}: \neg\,\text{覆寫 `frappe.apps.get_apps`} \to \text{一張 `add_to_apps_screen` 卡 ＋ `has_permission` 只看 `entry_role`} \\ \text{登入後導向自家頁}: \neg\,\text{`home_page`／`app_home`／無角色閘的 `on_session_creation`} \to \text{由平台設定（`User.default_app` 等），App 不寫死} \\ \text{隱藏他 App 圖示}: \neg\,\text{`boot_session` 改 `bootinfo.desktop_icons`} \to \text{站台層 Desktop Icon 設定，不進本 App fixtures} \end{cases}$$

```python
# {app}/hooks.py — 圖示可見性只走 has_permission
add_to_apps_screen = [{          # 恰一張卡：get_route 只取第一張，第二入口改由 Workspace Sidebar 承接
    "name": "{app_name}",
    "logo": "/assets/{app_name}/logo.png",
    "title": "{App 標題}",
    "route": "/desk/{app_slug}",
    "has_permission": "{app_name}.api.permission.has_app_permission",
}]

# {app_name}/api/permission.py
import frappe
def has_app_permission():
    return "{app_slug}: Access" in frappe.get_roles()   # = marketplace.json entry_role（只管可見性，不帶 DocPerm）
```

> 單機部署（無 `marketplace.json`）確需上列保留 key（Reserved）的禁止寫法 → 該行旁註 `# single-tenant only: {理由}`，`frappe-app-audit` 只記 Warn。**上架 App 不適用此例外。**

## Step 2.5：權限、交易與解除安裝 hook（v16 必知）

$$\text{DocHookNoCommit}: doc\_events \cup \text{controller 方法內}\;\texttt{frappe.db.commit()} \to \text{FORBIDDEN}（\text{v16 由請求結束統一提交；稽核 V1}）$$

清單與報表的列層級過濾（controller `has_permission` 只在有文件實體時執行，兩個都要寫）：

```python
# hooks.py
permission_query_conditions = {"Meal Order": "meal.permissions.meal_order_query"}

# meal/permissions.py
import frappe

def meal_order_query(user=None):
    user = user or frappe.session.user
    if "meal: Manager" in frappe.get_roles(user):
        return ""                                   # 空字串＝不加條件
    return f"`tabMeal Order`.owner = {frappe.db.escape(user)}"
```

解除安裝前只處理框架管不到的（框架會刪自家模組的 DocType、資料表與 module 相符的 Custom Field／Property Setter）：

```python
# hooks.py
before_uninstall = "meal.install.before_uninstall"

# meal/install.py
def before_uninstall():
    for role in ROLES:                              # Role 沒有 module 欄，框架不會刪
        if frappe.db.exists("Role", role):
            frappe.delete_doc("Role", role, ignore_permissions=True, force=True)
    # 寫進別人紀錄裡的值、外部服務註冊也在這裡清；不准 raise 擋住卸載
```

## Step 3：Append 策略律（multi-app 衝突防護）

$$\text{AppendStrategy}: \text{existing hook} \exists\;(\text{含多 App 同掛相同 DocType hook}) \Rightarrow \text{merge}(\text{dict/list});\quad \text{Overwrite（直接賦值覆蓋）} \to \text{FORBIDDEN}$$

```python
# WRONG: 直接賦值，覆蓋其他 app 的 hook
doc_events = {"Sales Invoice": {"on_submit": "app.method"}}

# CORRECT: 併入同一 hooks.py 已定義的 doc_events，保留既有 handler（值可為字串或 list）
events = doc_events.setdefault("Sales Invoice", {})
old = events.get("on_submit", [])
events["on_submit"] = ([old] if isinstance(old, str) else old) + ["app.module.method"]
```

針對 list 類型（scheduler_events）：

```python
# CORRECT: extend 而非 assign
scheduler_events.setdefault("daily", [])
scheduler_events["daily"].extend(["app.tasks.daily.new_task"])
```

## Step 4：核心保護律驗證

$$\text{frappe-contract}(L_3): \sim\text{修改 apps/frappe/hooks.py} \wedge \sim\text{修改 apps/erpnext/hooks.py}$$

確認修改路徑為自訂 app：

```bash
# 正確路徑（自訂 app）
cat apps/{your-app}/{your-app}/hooks.py

# 禁止路徑（核心 app）
# apps/frappe/frappe/hooks.py  ← FORBIDDEN
# apps/erpnext/erpnext/hooks.py  ← FORBIDDEN
```

## Step 5：驗證 Hook 已載入

```bash
# Step 1：重啟讓 hook 生效
bench restart

# Step 2：進入 console 確認 hook 已載入
bench console
>>> frappe.get_hooks("doc_events")
>>> frappe.get_hooks("scheduler_events")
```

$$\delta(\text{frappe-hook-create}) = \text{DocHookNoCommit} + \text{permission\_query\_conditions} + \text{before\_uninstall（只清 Role 等框架管不到的）} + \text{TypeSelect}(H) \xrightarrow{} \text{Write}(\text{app/hooks.py}) \xrightarrow{\text{AppendMerge}, \sim\text{core}, \text{NoLastWins}(override\text{ 上架全禁，用 extend}), has\_permission(\text{dict}\cdot\text{自家}\cdot\texttt{return True}), \text{ReadOnlyBoot}, \sim\text{Reserved}(get\_apps/home\_page/app\_home/boot\text{ 覆寫}), \text{一卡}+entry\_role} \text{bench restart} \xrightarrow{} \text{console.verify}(\text{hook loaded})$$
