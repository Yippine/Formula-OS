---
name: web-page-create
description: "建立 FSD page（<100行組裝律）+ 路由註冊，業務歸 feature。"
layer: 5
blocked-by: [web-contract]
blocks: []
references: [web-contract]
related: []
type: tool
context-cost: medium
user-invocable: true
stack_primary: vue3
created: 2026-07-03
modified: 2026-07-03
scope: domain
domain_tag: vue3
---
# web-page-create
## 定義
$$\text{web-page-create} = \text{NameResolve} \to \text{Detect} \to \text{Scaffold} \to \text{ComposeOnly} \to \text{RouteRegister} \to \text{Confirm}$$

---
## 規則
### DNA
$$\text{ComposeOnly（組裝律）}: \text{Page} = \Sigma\,\text{import}(\text{widgets} \cup \text{features via PublicAPI}) + \text{layout}；\quad \text{Page} \not\ni \{\text{業務邏輯},\ \text{資料呼叫},\ \text{表單驗證}\}$$

$$\text{百行律}: |\text{Page.vue}| < 100\ \text{行} \quad (\geq 100 \Rightarrow \text{內容應下沉 feature/widget})$$

$$\text{摺疊律（web-contract L3）}: route \to \text{本 skill Step 5 註冊，生命週期與 page 一對一}；\text{禁止另建 web-route-*}$$

---

### 邊界
| 相鄰 | 分界 |
|------|------|
| `web-feature-create` | 頁內任何業務區塊的「建造」歸 feature；page 只消費 |
| `web-api-feature-create` | page 禁止直接資料呼叫；資料進出走 feature 的 api segment |

---

$$\delta(\text{web-page-create}) = \text{NameResolve} \to \text{Scaffold}(ui+index) \to \text{ComposeOnly}(\text{只組裝，業務}\to\texttt{feature}) \to \text{RouteRegister}(\text{lazy import}) \to \text{Confirm}(<100\text{行} \wedge \neg\text{直接資料呼叫})$$
## 架構
無腳本／hook；純流程 skill，呼叫 web-contract
## Steps — Vue 3（Primary）
### Step 1: NameResolve
頁名 kebab-case，路由路徑 `/{route-path}`（含動態段宣告如 `/quiz/:id`）。

### Step 2: Detect（冪等）
`src/pages/{name}/` 已存在 → 只補缺失（如缺路由註冊）。

### Step 3: Scaffold
```
src/pages/{name}/
  ui/{Name}Page.vue   ← <template> 組裝 + layout，<script setup> 只做路由參數轉 props
  index.js            ← export { default as {Name}Page } from './ui/{Name}Page.vue'
```

### Step 4: ComposeOnly 檢核
頁內所需業務區塊逐一確認來源——已有 feature/widget → 經其 index import；尚無 → 先跑 `web-feature-create`（本 skill 不代建業務邏輯）。

### Step 5: RouteRegister（route 摺疊步）
在 router 設定加 lazy route（按需載入律：頁面一律動態 import）：

```js
{ path: '/{route-path}', component: () => import('@/pages/{name}') }
```

### Step 6: ESLintGate（web-contract L10）
執行 lint 邊界檢查，違規 = 報告不阻斷。

### Step 7: Confirm
`{Name}Page.vue` < 100 行；grep 頁內無 `supabase`/`fetch`/schema import；路由可導航（dev server 驗證）。

---

## Variant — React / Next.js
Next.js App Router：`app/{route-path}/page.tsx` 即 page + route 合體（RouteRegister 由檔案系統承載）；組裝律/百行律不變。

---

## Confirm
```
✅ web-page-create: {name}

Page:     src/pages/{name}/ui/{Name}Page.vue（{N} 行 {✓ <100 | ✗ 應下沉}）
Route:    /{route-path}（lazy ✓）
組裝律:    {✓ 只組裝 | ✗ N 處業務/資料呼叫殘留}
Imports:  全部經 widgets/features/shared Public API {✓|✗}
ESLint:   {✓ | ⚠️}
```

---

