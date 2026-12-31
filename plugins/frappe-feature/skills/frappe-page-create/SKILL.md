---
name: frappe-page-create
description: "Frappe Page 建立：四檔位置律＋函式分層＋Side Panel＋Workspace 連結。"
layer: 1
type: crud
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-script-create, frappe-workspace-customize, frappe-fixture-export]
scope: domain
domain_tag: frappe
---

# Frappe Page Create（Custom App 頁面建立）
## 定義
$$\text{PageCreate} = \text{NameResolve} \to \text{位置律}(page/\text{目錄}) \to \text{Files}(json + js + html + py) \to \text{PermissionGate} \to \text{Route}(app\_home?) \to \text{fixtures}(\text{Workspace 連結}) \to \text{Verify}$$
## 規則
$$R_1:\;\text{Page 四檔（json／js／html／py）依位置律放置，頁面進場須過 PermissionGate，fixtures 帶 Workspace 連結}；\;∵\;\text{位置或權限缺漏會造成路由失效與越權可見}；\;\text{執行者：自律}$$
## 架構
無腳本／hook；邊界見〈邊界宣告〉，與 frappe-script-create 分工；產出 page 目錄與 fixtures。

$$\text{UI 包裝層定位}: \text{Page} = \text{UI 層} \xrightarrow{\texttt{frappe.call()}} \text{原生 DocType（HRMS/ERPNext 資料層）};\quad \text{建新 DocType} \to \text{frappe-doctype-create 職責}$$

---

## 邊界宣告（與 frappe-script-create 分界）
$$\text{JS 歸屬律}: \begin{cases} \text{Page 內 JS}（\texttt{page/\{name\}/\{name\}.js}） & \to \textbf{本 skill} \\ \text{DocType form Client Script} & \to \text{frappe-script-create} \end{cases}$$

## Step 1：NameResolve + 前置
$$\text{Precondition}: \text{app} \;\exists\;（\text{frappe-app-scaffold 職責}） \wedge \text{module} \;\exists;\quad \sim\exists \to \text{ABORT}$$

命名律：`page_name` 使用 snake_case（URL 顯示為 kebab-case `/desk/{page-name}`（v16；v15 為 `/app/`））。

## Step 2：位置律
$$\text{位置律}: \text{page} \in \{app\}/\{module\}/\text{page}/\{page\_name\}/$$

```
{app}/{module}/page/{page_name}/
├── {page_name}.json   # Page 定義（standard: Yes → 隨 code 部署，免 fixture）
├── {page_name}.js     # frappe.pages 入口 + frappe.call() 資料層讀寫
├── {page_name}.html   # 模板（可選，vanilla JS 渲染亦可）
└── {page_name}.py     # @frappe.whitelist() 端點（遵 frappe-api-design）
```

## Step 3：Page 定義 + JS 入口
`{page_name}.json`：

```json
{
 "doctype": "Page",
 "name": "{page-name}",
 "page_name": "{page-name}",
 "title": "{中文標題}",
 "module": "{Module}",
 "standard": "Yes",
 "roles": [{"role": "{Role}"}]
}
```

`{page_name}.js`：

```javascript
frappe.pages['{page-name}'].on_page_load = function(wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __('{中文標題}'),
		single_column: true
	});
	// 資料層讀寫：frappe.call() → 原生 DocType，禁止繞過 permission
	frappe.call({
		method: '{app}.{module}.page.{page_name}.{page_name}.get_data',
		callback: (r) => render(page, r.message)
	});
};
```

## Step 4：函式分層模式律（複雜 Page）
$$\text{FuncLayer} = \underbrace{\_init\_*}_{\text{協調層}} \to \begin{cases} \_render\_* & \text{渲染層（DOM 操作）} \\ \_load\_* & \text{資料層（frappe.call）} \\ \_bind\_* & \text{事件層（on/delegate）} \end{cases};\quad \text{三層不互相調用}$$

**四層命名前綴律**：

| 前綴 | 職責 | 範例 |
|---|---|---|
| `_init_` | 協調層：呼叫其餘三層，不含業務邏輯 | `_init_page(state)` |
| `_load_` | 資料層：只做 `frappe.call`，回傳 Promise | `_load_shifts(month)` |
| `_render_` | 渲染層：只做 DOM 生成/更新，不讀 API | `_render_calendar(data)` |
| `_bind_` | 事件層：只做 `.on()` 代理綁定，不含邏輯 | `_bind_events(page, state)` |

**標準三叉進入結構**：

```javascript
frappe.pages['{page-name}'].on_page_load = function(wrapper) {
    const page = frappe.ui.make_app_page({ parent: wrapper, title: __('{標題}'), single_column: true });
    let state = { currentMonth: frappe.datetime.get_today().slice(0, 7), currentDepartment: null };

    function _init_page(state) {
        _render_shell(page, state);      // DOM 骨架先建
        _load_data(state).then(data => _render_calendar(data, state));
        _bind_events(page, state);
    }

    function _load_data(state) { /* frappe.call only */ }
    function _render_shell(page, state) { /* DOM only */ }
    function _render_calendar(data, state) { /* DOM update only */ }
    function _bind_events(page, state) { /* .on() only */ }

    _init_page(state);
};
```

違律：單體 JS（邏輯全塞在 `on_page_load` 函式體內，超過 30 行）；全域函式（`window.renderCalendar`、模組最外層 `function foo()` 宣告）；三層互呼（`_render_*` 內直接呼叫 `_load_*` 或 `_bind_*`）。

## Step 5：Side Panel DOM 律
$$\text{SidePanel}: \underbrace{.\text{page-side-panel.hidden}}_{\text{預置於 page.body，不動}} \xrightarrow{.\text{removeClass('hidden')}} \text{展開};\quad \xrightarrow{.\text{addClass('hidden')}} \text{關閉}$$

**標準骨架**（panel 容器在 `_render_shell` 內一次性預置，點擊時不動態 `append`（`$body.append`）；顯隱用 `.hidden` CSS class，不寫 `display:none` inline style）：

```javascript
function _render_shell(page, state) {
    page.$body.html(`
        <div class="page-main-content"><!-- 主區域 --></div>
        <div class="page-side-panel hidden">
            <div class="side-panel-header"></div>
            <div class="side-panel-body"></div>
            <div class="side-panel-footer"></div>
        </div>
    `);
}

// 展開
function _open_side_panel(page) { page.$body.find('.page-side-panel').removeClass('hidden'); }
// 關閉
function _close_side_panel(page) { page.$body.find('.page-side-panel').addClass('hidden'); }
```

**代理事件律**（在 `_bind_events` 內代理綁定；直接綁動態 DOM 如 `$('.shift-cell').click(fn)`，重繪後 DOM 重建 → 事件遺失）：

```javascript
function _bind_events(page, state) {
    // 正確：代理到穩定祖先
    page.$body.on('click', '.shift-cell[data-employee]', function() {
        state.selectedEmployee = $(this).data('employee');
        _open_side_panel(page);
    });
    page.$body.on('click', '.side-panel-close', function() {
        _close_side_panel(page);
    });
}
```

## Step 6：State Closure 律
$$\text{StateClosure}: \text{state} \in \texttt{on\_page\_load}\;\text{函式體內宣告};\quad \text{page 切換時自動 GC，無跨頁污染}$$

**宣告位置律**（函式體內宣告＝閉包隔離；違律：`window.pageState = {...}` 全域污染、頁面切換不 GC；`on_page_load` 函式外的模組級 `let state`／`var state` 造成跨次開頁殘留）：

**初始值律**：state 物件 MUST 包含所有頁面級可變量，**初始值 MUST 明確宣告**（`undefined` 初始值如 `let state = { month: undefined }` 即違律）：

| state key | 型別 | 初始值 | 說明 |
|---|---|---|---|
| `currentMonth` | string | `frappe.datetime.get_today().slice(0,7)` | 'YYYY-MM' 格式 |
| `currentDepartment` | string\|null | `null` | 部門篩選 |
| `selectedEmployee` | string\|null | `null` | side panel 目標 |
| `isLoading` | boolean | `false` | 防重複請求（race condition） |
| `cachedData` | object | `{}` | 月份快取 |

## Step 7：PermissionGate（Python 端點）
$$\text{PermissionGate}: \forall\;\texttt{@frappe.whitelist()} \to \texttt{frappe.has\_permission(doctype, throw=True)};\quad \sim\text{check} \to \text{權限漏洞}$$

```python
# {app}/{module}/page/{page_name}/{page_name}.py
import frappe

@frappe.whitelist()
def get_data(filters=None):
    frappe.has_permission("{DocType}", throw=True)
    return frappe.get_list("{DocType}", filters=filters, fields=["name", "..."])
```

## Step 8：app_home 路由律（可選，Stage 2/3）
$$\text{Route}: \text{Page 為 app 首頁} \Rightarrow \texttt{hooks.py}[app\_home] = \texttt{"/desk/\{page-name\}"} + \texttt{add\_to\_apps\_screen}$$

> 整 app 導流與原生 app 隱藏 → frappe-workspace-customize 職責；本 skill 只設單一 `app_home` 值。

> **上架閘（frappe-contract L11 M4）**：`app_home` 是全站導流，只限單機部署（無 `marketplace.json`，該行旁註 `# single-tenant only: {理由}`）。上架 App 禁用，入口改為 `add_to_apps_screen` 單卡的 `route`，登入落點由平台寫 `User.default_app`（候選做法，待驗證台實測）。

## Step 9：fixtures 律（Workspace 連結）
$$\text{fixtures律}: \text{Page 本體}(standard{=}Yes) \in \text{code（標準檔，禁入 fixtures：fixtures 的 Page 匯入需 developer\_mode，生產站無法 install／migrate）};\quad \text{Workspace Shortcut/Link 指向 Page} \Rightarrow \begin{cases} \text{單機} & \text{fixtures（frappe-fixture-export）} \\ \text{上架 App} & \text{自家 Workspace 標準檔（RolesGateLaw）} \end{cases}$$

## Step 10：Verify
```bash
bench --site {site} migrate && bench --site {site} clear-cache
# 瀏覽器驗證 /desk/{page-name}：載入 + 權限角色可見、無權限角色 403
```

---

$$\text{三階段對應}: \text{PageCreate} = \text{S2/S3 前置條件}(\text{提供 Custom App 頁面})\quad \text{（S2+S3 執行者 → frappe-workspace-customize；模型 SSOT → 同 skill DNA 章節）}$$

$$\delta(\text{frappe-page-create}) = \text{位置律}(app/module/page/name/) \to \text{Files}(json_{standard:Yes} + js + html? + py) \to \text{FuncLayer}(\_init\_ \to \{\_load\_, \_render\_, \_bind\_\}) \to \text{SidePanel}(\text{.hidden 預置律}) \to \text{StateClosure}(\text{on\_page\_load 函式體內}) \to \text{PermissionGate}(\texttt{has\_permission throw}) \to \text{Route}(app\_home?\;\text{僅單機}) \to \text{Workspace 連結}(\text{單機 fixtures}\mid\text{上架標準檔}) \to \text{migrate+Verify};\quad \text{Page JS} \in \text{本skill} \perp \text{Client Script} \in \text{script-create}$$
