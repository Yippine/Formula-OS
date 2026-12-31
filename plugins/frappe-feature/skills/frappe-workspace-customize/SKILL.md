---
name: frappe-workspace-customize
description: "Workspace 結構客製：上架 App 走 RolesGateLaw；單機才用原生隱藏、app_home 導流、Desktop Icon 白名單。禁改 tabWorkspace.title。"
layer: 3
type: tool
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-page-create, frappe-to-zh-tw, frappe-fixture-export]
scope: domain
domain_tag: frappe
---

# Frappe Workspace Customize（Workspace 結構客製）

## 定義
> **適用範圍閘（frappe-contract L11，先判再做）**：本 skill 的 `home_page`（Step 5）、`boot_session` 白名單（Step 9）、原生 Desktop Icon 進 fixtures（Step 11）、`frappe.db.set_value`／raw SQL 直寫 Workspace 與 Desktop Icon（Step 2、6、8）**只適用單機部署**（App 無 `marketplace.json`），屬單機 hotfix 專用。要上架 Marketplace 的 App 一律禁止，改走下方 RolesGateLaw。

$$\text{WorkspaceCustomize} = \text{ScopeGate}(\exists\,manifest \to \text{RolesGateLaw}) \to \text{Inventory}(\text{現狀}) \to \Delta\{hide \mid order \mid route \mid icon\} \to \text{Apply}(\text{標準檔} \mid \text{fixture} \mid \texttt{set\_value}) \to \text{白名單律} \to \text{Verify}$$

## 規則
### RolesGateLaw（上架 App；frappe-contract L5／L11 M10・M14・M15／L13）
$$\exists\,manifest \Rightarrow \text{自家 Workspace／Desktop Icon}.roles \ni entry\_role\;(\cup\;\text{功能角色}) \wedge \text{以標準檔出貨}（\texttt{\{module\}/workspace/\{name\}/\{name\}.json}、\texttt{\{app\}/desktop\_icon/*.json}）\wedge \notin fixtures$$

$$\text{FORBIDDEN}: \text{改 }Workspace.public \vee \text{改他 App／原生 Workspace、Desktop Icon} \vee \text{DB 直寫（set\_value／raw SQL）} \vee boot\_session\text{ 改 desktop\_icons}$$

- ∵ roles：Workspace `roles` 為空即全開、有值才取交集；Desktop Icon 的 `roles` 子表由 `get_desktop_icons` 依角色過濾（v16 起桌面與側欄圖示依角色顯示）。
- ∵ 不進 fixtures：每次 migrate 以 `force=True` 覆寫會蓋掉平台寫入的 roles；標準檔只在檔案比 DB 新時才覆寫。
- ∵ 禁改 `public`：全站共用欄位，boot 時改它會讓後登入者關掉別人的入口。
- 隱藏原生項、調整他 App 圖示：屬平台（站台營運者）職責，不在 App 內做。
- 機械檢查：`frappe-app-audit/scripts/marketplace_audit.py`（M14、M15）。

### DNA：三階段過渡模型（SSOT）

$$\text{Transition} = S_1(\text{原生全暴露}) \xrightarrow{\text{前置：page-create 建頁面}} S_2(\text{本skill：資料夾+popup+Custom App 置首+原生漸隱}) \xrightarrow{\text{本skill}} S_3(\text{Custom App 唯一入口+原生全隱不刪})$$

$$S_3 \text{ 不變量}: \text{資料恆存於原生 DocType（HRMS/ERPNext 資料層）};\quad \text{Custom App} = \text{UI 包裝層};\quad \text{一專案} = \text{一 site}$$

$$\text{隱藏} \neq \text{解除安裝}: \text{原生 apps 永遠保留作資料層（archive} \neq \text{delete 精神）}$$

### 邊界宣告（與 frappe-to-zh-tw Layer C 分工）

$$\text{tabWorkspace 分工律}: \begin{cases} \text{label 翻譯（i18n）} & \to \text{frappe-to-zh-tw / frappe-zh-tw-scan} \\ \text{結構（隱藏/排序/路由/icon）} & \to \textbf{本 skill} \end{cases}$$

### ABORT 律

$$\texttt{tabWorkspace.title} \to \textbf{READONLY};\quad \text{修改} = \text{ABORT}\quad \text{（v16 URL 路由 bug → frappe-workspace-title-routing-bug.md）}$$

## 架構
契約：frappe-contract｜連線：frappe-page-create、frappe-to-zh-tw、frappe-fixture-export

## Step 1：Inventory

```bash
bench --site {site} execute frappe.client.get_list --kwargs \
  "{'doctype':'Workspace','fields':['name','title','public','is_hidden','sequence_id']}"
```

## Step 2：原生 Workspace 隱藏律

$$\text{Hide}: \text{首選 fixture}(\texttt{is\_hidden}{=}1) \succ \texttt{frappe.db.set\_value}\text{（hotfix，事後 MUST export 持久化）}$$

```python
# bench execute 路徑（中文值禁用 bench mariadb，charset bug）
frappe.db.set_value("Workspace", "{name}", "is_hidden", 1)
```

## Step 3：app_home 導流 + apps screen

$$\text{Route}: \texttt{hooks.py}\{home\_page: \texttt{"desk/\{APP\_SLUG\}"},\; add\_to\_apps\_screen\} \to \text{使用者登入即達 Custom App}$$

> `home_page`／`app_home` 僅單機部署（寫法見 Step 5）；上架 App 只留一張 `add_to_apps_screen` 卡，登入落點由平台設定（L11 M4）。

## Step 4：/desk 三階段規格律（資料夾 / popup / app 三元素）

**/desk 首頁的 UI 元素有三種：**
1. **資料夾**（type=Folder Desktop Icon）：點擊後展開 popup，URL **不切換**（仍在 `/desk`）
2. **app 圖示**（leaf Desktop Icon）：點擊直接跳頁到 `/desk/{APP_SLUG}`
3. **popup**：資料夾展開後的浮層，顯示資料夾內所有 app 圖示清單

$$\text{三階段 /desk 狀態}: \begin{cases}
S_1 & \text{多個資料夾 + 多個 app 圖示（全部 app Desktop Icons，全暴露）} \\
S_2 & \text{一個資料夾（\{FOLDER\_LABEL\}）→ popup 內 \{APP\_NAME\} 第一位 + 原生 app 漸進隱藏} \\
S_3 & \text{一個 app 圖示（\{APP\_NAME\}，無資料夾，無 popup，直接跳頁）}
\end{cases}$$

$$\text{控制機制}: \begin{cases}
\text{資料夾本身可見性} & \to \text{Desktop Icon } hidden{=}1\text{（全局）或 boot\_session Layer E} \\
\text{popup 內 child icon 可見性} & \to \text{is\_permitted()（Module Profile block\_modules + Layer E）} \\
\text{child icon 排序} & \to \texttt{idx}（\{APP\_NAME\} icon 設最小值 → 排第一；見 Step 7 M1，非 sequence\_id）
\end{cases}$$

## Step 5：URL 四分法（SSOT，禁止混用）

| URL | 是什麼 | 備註 |
|-----|--------|------|
| `/desk` | desk 首頁（Desktop Icon 矩陣） | 本 skill 控制範疇 |
| `/desk/{app_slug}` | Workspace 視圖 | **全小寫 slug**，見 URL slug 大小寫律 |
| `/desk/{page-name}`（v15 為 `/app/{page-name}`） | Frappe Page（frappe-page-create skill 範疇） | ≠ Workspace，路由同前綴但解析不同（見下方 slug 律 fallback Page） |
| `/apps` | 開發者 app 安裝頁 | 與 desk 資料夾的 `{FOLDER_LABEL}` 無關 |

```python
# hooks.py 正確格式（單機限定，L11 M4）
home_page = "desk/{APP_SLUG}"   # single-tenant only: {理由}
```

### URL slug 大小寫律

$$\text{router}: \texttt{frappe.workspaces[route[0]]} \to route[0] = \text{URL path segment（原始大小寫）}$$

$$\text{workspace key} = \texttt{frappe.router.slug(title).toLowerCase()} \Rightarrow \text{MUST 全小寫}$$

| 寫法 | 結果 |
|------|------|
| `/desk/leaves` ✅ | `frappe.workspaces["leaves"]` 命中 |
| `/desk/Leaves` ❌ | `frappe.workspaces["Leaves"]` undefined → fallback Page → "頁面 Leaves未找到" |
| `/desk/shift-and-attendance` ✅ | slug 以連字號分隔 |

> **連帶律**：Workspace 必須 `public=1` 才進 `frappe.workspaces`。`public=0`（Layer B 鎖定）→ slug 查不到 → 同樣報「頁面未找到」。

## Step 6：Desktop Icon 設定 + popup 置首律

$$\Delta_{icon}: \text{新增/移除 Desktop Icon} + \text{Custom App 置首}(S_2\;\text{popup 第一位}) \to \texttt{idx}\;\text{調整}$$

**S2 必須確保**：資料夾 popup 內第一個（左上角）= `{APP_NAME}` icon

```python
# {APP_NAME} 子圖示進資料夾 + 置首
frappe.db.set_value("Desktop Icon", "{APP_NAME}", "parent_icon", "{FOLDER_LABEL}")  # 入資料夾 popup
frappe.db.set_value("Desktop Icon", "{APP_NAME}", "idx", 0)                          # 置首（idx=0 最小）
# 其餘子 app idx 遞增（idx=1,2,...）；非白名單 app → boot_session 白名單過濾
frappe.db.set_value("Desktop Icon", "{FOLDER_LABEL}", "logo_url", None)              # 資料夾出縮圖格（見下）
frappe.db.commit(); frappe.cache.delete_value("desktop_icons"); frappe.cache.delete_value("bootinfo")
```

> ⚠️ 排序鍵是 **`idx`**，不是 `sequence_id`。desktop.js `get_child_icons_data()` = `child_icons.sort((a,b)=>a.idx-b.idx)`。誤用 sequence_id 排序不會生效。

### 批次 idx 設定（CASE WHEN，禁多語句拼接）

```python
# frappe.db.sql 一次只能執行一條語句；多條用 CASE WHEN 合併
frappe.db.sql("""
UPDATE `tabDesktop Icon`
SET idx = CASE name
  WHEN 'Smart Management' THEN 0
  WHEN 'Automation'       THEN 1
  WHEN 'Build'            THEN 2
  -- ... 其餘項目
  END,
  modified = '2099-01-01 00:00:00.000000'
WHERE name IN ('Smart Management', 'Automation', 'Build', ...)
""")
frappe.db.commit()
```

## Step 7：/desk 資料夾 popup 渲染機制 SSOT（核心原始碼實證）

$$\text{FolderPopup} = M_1(\texttt{idx}\;\text{排序}) \wedge M_2(\text{Folder } logo\_url{=}NULL \Rightarrow \text{縮圖格}) \wedge M_3(parent\_icon \Rightarrow \text{入資料夾}) \wedge M_4(\text{空資料夾不渲染}) \wedge M_5(is\_permitted\;\text{KeyError 吞圖示}) \wedge M_6(\text{nested popup 不可行})$$

| # | 機制 | 原始碼 | 律 |
|---|------|--------|-----|
| M1 | 子圖示排序 = `idx` | desktop.js `get_child_icons_data` | 本應用置首 → `idx`=0（**非 sequence_id**） |
| M2 | 資料夾縮圖格 vs 單張圖 | desktop_icon.html 分支序 | Folder 設 `logo_url`/`icon_image` → 顯示**單張圖**；要「子 app 縮圖格」→ 兩者皆 **NULL** → 落 Folder 分支 `render_folder_thumbnail()` |
| M3 | app 進資料夾 popup | desktop.js icon_map by parent_icon | 該 icon `parent_icon = {FOLDER_LABEL}` |
| M4 | 空資料夾不渲染 | desktop.js `validate_icon()` | Folder 且 `child_icons.length==0` → return false → **整資料夾消失（桌面看似全白）** |
| M5 | is_permitted KeyError 靜默吞圖示 | desktop_icon.py `is_permitted()`（Link 類） | 查 `workspace_sidebar_item[label.lower()]`（**空格**）；若 Workspace Sidebar name 是 slug（**連字號**）→ KeyError → 圖示被排除 → 觸發 M4 → 桌面全白。**修**：`frappe.rename_doc('Workspace Sidebar', 'old-slug', 'New Name')` 令 name 對齊 label |
| M6 | **nested popup 不可行** | desktop.js popup 渲染無遞迴 | popup 內的 App-type icon **不能再展開子 popup**，點擊只能直接導頁。解法：**扁平化**（見 Step 8） |

$$\text{ApplyOrder}: parent\_icon \to idx \to \text{Folder } logo\_url{=}NULL \to \text{commit} \to \text{clear cache}(desktop\_icons, bootinfo) \to \text{docker restart 容器}$$

> 改 Python（boot_session 白名單）後 `bench restart` 在 docker dev 無效 → 用 `docker restart {backend容器}`。

## Step 8：popup 扁平化設計律

$$\text{NestedPopup} = \textbf{IMPOSSIBLE};\quad \text{解法}: \text{殼子項全部} \xrightarrow{parent\_icon} \text{頂層資料夾} \to \text{idx 排序} \to \text{殼本身 hidden=1}$$

∵ 原生 App（如 Frappe Framework / HRMS）是資料夾殼；殼放進自訂資料夾 popup 後，點擊只跳頁、看不到子 APP。

**扁平化流程**：
```python
# 1. 查出殼的所有子項
frappe.db.sql("""
  SELECT name FROM `tabDesktop Icon`
  WHERE parent_icon IN ('Framework', 'Frappe HR')
""")

# 2. 子項全部移入頂層資料夾
frappe.db.sql("""
  UPDATE `tabDesktop Icon`
  SET parent_icon='智慧管理', hidden=0, modified='2099-01-01 00:00:00.000000'
  WHERE parent_icon='Framework' AND app='frappe'
""")
frappe.db.sql("""
  UPDATE `tabDesktop Icon`
  SET parent_icon='智慧管理', hidden=0, modified='2099-01-01 00:00:00.000000'
  WHERE parent_icon='Frappe HR' AND app='hrms'
""")

# 3. 殼本身退場
frappe.db.sql("""
  UPDATE `tabDesktop Icon`
  SET parent_icon=NULL, hidden=1, modified='2099-01-01 00:00:00.000000'
  WHERE name IN ('Framework', 'Frappe HR')
""")
frappe.db.commit()
```

### Frappe / HRMS / ERPNext 殼結構速查（實測）

| App | 殼名稱 | 子項數 | 子項代表 |
|-----|--------|--------|---------|
| Frappe | Framework | 9 | Automation / Build / Data / Email / Integrations / Printing / System / Users / Website |
| HRMS | Frappe HR | 9 | Expenses / HR Setup / Leaves / Payroll / Performance / Recruitment / Shift & Attendance / Tax & Benefits / Tenure |
| Frappe | My Workspaces | — | 頂層獨立 icon（個人化，無需入資料夾） |
| ERPNext | 多個殼 + 頂層 APP | 多 | 結構複雜，按需查詢 |

> **注意**：Automation / Data / Email / Printing / System 僅有 Workspace Sidebar 記錄，**無 Workspace 記錄** → Layer B 不影響；Users / Integrations / Build / Website 有 Workspace 記錄 → `public=0` 時路由失敗，需加入角色 WS 白名單。

## Step 9：boot_session Layer E 白名單律

> 單機限定（L11 M4：上架 App 禁止在 boot_session 改 `desktop_icons`）。

$$\text{Layer E}: \texttt{bootinfo.desktop\_icons} = \{d \mid d.name \in \text{allowed\_icons}(role)\}$$

```python
# set-union pattern（可維護性優於逐一列舉）
_FRAPPE_FRAMEWORK_ICONS = {
    "Automation", "Build", "Data", "Email", "Integrations",
    "Printing", "System", "Users", "Website",
}
_HRMS_ICONS = {
    "Expenses", "HR Setup", "Leaves", "Payroll", "Performance",
    "Recruitment", "Shift & Attendance", "Tax & Benefits", "Tenure",
}
_ROLE_DESKTOP_ICON_WHITELIST = {
    "護理師":    {"智慧管理", "Smart Management"},
    "護理長":    {"智慧管理", "Smart Management", "Leaves", "Shift & Attendance", "HR Setup"},
    "院所管理員": {"智慧管理", "Smart Management"} | _HRMS_ICONS | _FRAPPE_FRAMEWORK_ICONS,
    "System Manager": {"智慧管理", "Smart Management"} | _HRMS_ICONS | _FRAPPE_FRAMEWORK_ICONS,
}
```

> guard 律：白名單內但 `bootinfo.desktop_icons` 被 `is_permitted` 漏掉的圖示，需在 boot_session 末段補回（查 DB hidden=0 + name in allowed）。

## Step 10：白名單律（S2/S3 Gate）

$$\text{Whitelist}: \text{Stage}(s) \Rightarrow \text{可見 Workspace 集} = \begin{cases} S_2 & \text{Custom App} + \text{未隱藏原生（漸進縮減）} \\ S_3 & \text{Custom App only} \end{cases}$$

## Step 11：持久化 + Verify

$$\text{持久化律}: \begin{cases} \text{單機部署} & \forall \Delta \to \text{fixtures}(\texttt{Workspace} + \texttt{Desktop Icon}) \to \text{frappe-fixture-export} \to \text{Git} \\ \text{上架 App} & \text{自家 Workspace／Desktop Icon} \to \text{標準檔（developer\_mode 下 UI 存檔自動寫出）} \to \text{Git}；\;\notin fixtures \end{cases};\quad \sim\text{持久化} \to \text{他站 migrate 後設定消失}$$

```bash
bench --site {site} export-fixtures --app {app_name}
bench --site {site} clear-cache
```

### hooks.py Desktop Icon fixture filter 管理律

> 單機限定（L11 M3b：上架 App 只匯出自家 Workspace／Desktop Icon，下例原生子項須移除、改站台層設定）。

```python
# 扁平化後 fixture filter 需涵蓋：資料夾殼 + 所有子項 + 已退場的殼（hidden=1 防殘留）
{"doctype": "Desktop Icon", "filters": [["name", "in", [
    "{FOLDER_LABEL}",           # 資料夾本身
    "{APP_NAME}",               # Custom App child
    # Frappe Framework 子項
    "Automation", "Build", "Data", "Email", "Integrations",
    "Printing", "System", "Users", "Website",
    # HRMS 子項
    "Expenses", "HR Setup", "Leaves", "Payroll", "Performance",
    "Recruitment", "Shift & Attendance", "Tax & Benefits", "Tenure",
    # 退場殼（hidden=1，防 provision 後殘留）
    "Framework", "Frappe HR",
]]]},
```

### 驗收規格三層（S2，缺一不可）

**Layer 1：/desk 首頁**
- 只見一個「`{FOLDER_LABEL}`」資料夾（其他 Desktop Icon 全消失）
- F12 Console：`frappe.boot.desktop_icons` → 確認只有資料夾 + 白名單 child

**Layer 2：資料夾 popup**
- 點開「`{FOLDER_LABEL}`」→ popup 第一個 = `{APP_NAME}`（idx=0）
- 依角色顯示正確子項（護理師只見 Smart Management；院所管理員見全部）

**Layer 3：Workspace 視圖**
- URL = `/desk/{app_slug}`（**全小寫**，非 `/app/...`）
- 左側欄 + 捷徑卡按角色正確顯示

> 不驗 `/apps` 頁（開發者工具，非使用者流程）

$$\delta(\text{frappe-workspace-customize}) = \text{ScopeGate}(\exists\,marketplace.json \to \text{RolesGateLaw}: roles \ni entry\_role \wedge \text{標準檔} \wedge \neg fixtures \wedge \neg public\text{ 寫入} \wedge \neg\text{DB 直寫} \wedge \neg home\_page \wedge \neg boot\_session) \to \text{Inventory} \to \Delta\{hide \mid order \mid route \mid icon\} \to \text{Apply}(\text{fixture} \succ \texttt{set\_value}) \to \text{Whitelist}(S_2 \mid S_3) \to \text{export+Verify}$$

$$\texttt{title}\;\text{READONLY};\quad \text{i18n} \perp \text{結構};\quad \text{隱} \neq \text{刪};\quad \text{URL slug 全小寫};\quad \text{nested popup} = \textbf{IMPOSSIBLE} \Rightarrow \text{扁平化};\quad \text{Workspace Sidebar.name 空格律}$$

$$\text{批次 idx}: \text{CASE WHEN（單語句）};\quad \text{popup 置首}: idx_{\{APP\_NAME\}}=0;\quad \text{資料夾縮圖}: logo\_url{=}NULL;\quad \text{驗收三層}: \text{首頁} \to \text{popup} \to \text{Workspace}$$
