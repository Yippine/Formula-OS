---
name: web-feature-create
description: "建立 FSD feature slice（冪等，含 api/model/ui/index）。"
layer: 5
blocked-by: [web-contract]
blocks: []
references: [web-contract]
related: []
type: tool
context-cost: medium
user-invocable: true
stack_primary: vue3
created: 2026-04-07
modified: 2026-07-03
scope: domain
domain_tag: vue3
---

# web-feature-create
## 定義
$$\text{web-feature-create} = \text{Detect} \to \text{LayerDecision} \to \text{Scaffold} \to \text{PublicAPI} \to \text{ESLintGate} \to \text{Confirm}$$
## 規則
$$R_1: \text{Detect}: \exists\; \texttt{\{layer\}/\{name\}/} \to \begin{cases} \sim\exists & \to \text{Create all segments} \\ \exists,\; \text{incomplete} & \to \Delta(\text{missing segments}) \to \text{Complete only} \end{cases}$$

$$R_2: \text{LayerDecision}: \text{scope}(f) \to \begin{cases} \text{單一業務動作} & \to \texttt{features/} \\ \text{跨 feature 組合} & \to \texttt{widgets/} \\ \text{共享領域模型} & \to \texttt{entities/} \end{cases}$$

$$R_3: \text{Scaffold}: \texttt{\{layer\}/\{name\}/} \ni \begin{cases} \texttt{api/} & \text{data access} \\ \texttt{model/} & \text{business logic} \\ \texttt{ui/} & \text{components} \\ \texttt{index} & \text{Public API gate} \end{cases}$$

$$R_4: \text{PublicAPI}: \texttt{index} = \text{唯一出口} \quad \Rightarrow \quad \neg(\text{consumer 直接 import 內部路徑})$$

$$R_5\;(\text{摺疊律，web-contract L3}): widget/entity(\text{FSD})/store\ \text{由本 skill LayerDecision 吸收，不另建 skill}；store\ \text{一律落 feature 的 model segment（防根層 } \texttt{stores/}\text{ 反模式）}$$
## 架構
無腳本／hook；契約 `web-contract`（L3 摺疊、L10 ESLintGate）；下游 `web-feature-read`、`web-architecture-audit`；R_1–R_5 自律執行。
## 流程
### Vue 3（Primary）

### Step 1: Detect

讀取 `src/{layer}/{name}/`，確認存在哪些 segments。記錄缺失清單 Δ。

### Step 2: LayerDecision

```
單一業務動作（add-comment, user-auth, quiz-session）→ features/
跨 feature 可複用組合區塊（sidebar, dashboard-header）→ widgets/
只有共享型別 / 資料模型                               → entities/
```

### Step 3: Scaffold（idempotent，只補缺失）

```
src/{layer}/{name}/
  api/              ← {name}Api.js        資料存取（Supabase / HTTP fetch）
  composables/      ← use{Name}.js        業務邏輯（Vue 3 composable）
  components/       ← {Name}*.vue         Vue SFC 元件
  index.js          ← Public API          唯一出口
```

> `model/` 的 Vue 3 實作名稱 = `composables/`
> `ui/` 的 Vue 3 實作名稱 = `components/`

### Step 4: PublicAPI

```js
// src/{layer}/{name}/index.js
export { default as {Name}Page } from './components/{Name}Page.vue'
export { use{Name} } from './composables/use{Name}'
// api/ 不對外暴露（內部實作細節）
```

### Step 5: ESLintGate（web-contract L10）

執行 lint 邊界檢查（eslint-plugin-fsd / boundaries）——違規 = 報告，不阻斷；全面 Gate 屬 `web-architecture-audit`。規則未配置 → 記為最高優先 Δ 並提示。

### Step 6: Confirm

驗證：
- 四段式結構完整（api/ · composables/ · components/ · index.js）
- index.js 只導出 public surface
- consumer 無直接 import 內部路徑（可透過 grep 確認）

---

## Variant — React / Next.js

```
src/{layer}/{name}/
  api/          ← {name}Api.ts
  model/        ← use{Name}.ts      (React hooks)
  ui/           ← {Name}*.tsx
  index.ts      ← Public API
```

```ts
// index.ts
export { {Name}Page } from './ui/{Name}Page'
export { use{Name} } from './model/use{Name}'
```

---

## Confirm

```
✅ web-feature-create: {name}

Layer:    {features | widgets | entities}
Mode:     {created | completed（補齊 N segments）}
Segments: api/ · composables/ · components/ · index.js
Exports:  {exported symbols}
ESLint:   {✓ violations=0 | ✗ 違規清單（報告不阻斷） | ⚠️ 規則未配置（最高優先 Δ）}
下一步:    web-feature-read {name}（refactor 前審查入口）
```

---

$$\delta(\text{web-feature-create}) = \text{Detect}(\exists?) \to \text{LayerDecision}(\texttt{features} \mid \texttt{widgets} \mid \texttt{entities}\text{，含 store 摺疊}) \to \text{Scaffold}(\text{api} + \text{model} + \text{ui} + \text{index}) \to \text{PublicAPI} \to \text{ESLintGate}(\text{報告不阻斷}) \to \text{Confirm}$$
