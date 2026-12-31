---
name: web-component-create
description: "建立 shared/ui Atomic 元件，含 atoms/molecules/organisms 層決策。"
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
# web-component-create
## 定義
$$\text{web-component-create} = \text{Detect} \to \text{ScopeGate} \to \text{AtomicLayerDecision} \to \text{Scaffold} \to \text{PublicAPI} \to \text{Confirm}$$
---
## 規則
$$R_1:\;\text{ScopeGate}: \text{含業務域語意}(quiz/user/\ldots) \to \text{ABORT} \Rightarrow \text{route to } \texttt{web-feature-create}\text{（元件歸 feature 的 ui segment）}；\;∵\;\text{業務元件屬 feature ui segment，放 shared 會破 FSD 向下律}；\;\text{執行者}=\text{自律（Step 2）}$$
$$R_2:\;\text{AtomicLayerDecision}: c \to \begin{cases} \texttt{atoms/} & \text{單一 HTML 語意包裝，純 props 進 events 出，不可再拆} \\ \texttt{molecules/} & 2^+\text{ atoms 組合，單一 UI 意圖，仍無業務語意} \\ \texttt{organisms/} & \text{自成區塊的結構組合（含 slots/佈局），可含 molecules/atoms} \end{cases}；\;∵\;\text{層級決定可組合與複用邊界}；\;\text{執行者}=\text{自律（Step 3）}$$
$$R_3:\;\text{純淨律（web-contract L6）}: \texttt{shared/ui} \not\to \{features, entities, widgets, pages\}\ \text{import（向上引用 = 違律）}；\;∵\;\text{共用層向上依賴會形成循環}；\;\text{執行者}=\text{ESLintGate（Step 7）}$$
---
## 架構
無腳本／hook；純流程 skill，依 `web-contract`（L6、L10）建 `src/shared/ui/{layer}/{Name}/`，業務語意導向 `web-feature-create`，lint 問題提示 `web-architecture-audit`
## Steps — Vue 3（Primary）
### Step 1: Detect（冪等）
檢查 `src/shared/ui/{layer}/{Name}/` 是否存在；存在且不完整 → 只補缺失 Δ。
### Step 2: ScopeGate
判斷元件是否含業務域語意——是 → ABORT 並導向 `web-feature-create`（該元件屬 feature 的 components/）；純展示才續行。
### Step 3: AtomicLayerDecision
依 DNA 三分則決定 atoms/molecules/organisms；拿不準時用「拆解測試」——還能拆出有意義的子元件 → 至少 molecule。
### Step 4: Scaffold
```
src/shared/ui/{layer}/{Name}/
  {Name}.vue        ← SFC：defineProps/defineEmits 顯式宣告，禁 $attrs 黑箱
  index.js          ← export { default as {Name} } from './{Name}.vue'
```
樣式值一律引 design token（無 token 體系時記 TODO 並提示 `web-design-token-create`，禁止新增 magic hex/px）。
### Step 5: PublicAPI
更新 `src/shared/ui/index.js` 匯總出口；consumer 只准 `import { Name } from '@/shared/ui'`。
### Step 6: DecomposeMode（拆分情境）
拆分既有大元件時：先盤點原元件的職責清單 → 每職責跑 Step 3–5 產出子元件 → 原檔改為組合（若原檔屬 feature 則組合層留在 feature ui）。
### Step 7: ESLintGate（web-contract L10）
執行 lint 邊界檢查，違規 = 報告不阻斷；規則未配置 → 提示 `web-architecture-audit`。
### Step 8: Confirm
層級歸位正確、index 出口存在、grep 確認無向上 import、無新增 magic value。
---
## Variant — React / Next.js
```
src/shared/ui/{layer}/{Name}/
  {Name}.tsx        ← props 顯式型別宣告
  index.ts          ← export { {Name} } from './{Name}'
```
---
## Confirm
```
✅ web-component-create: {Name}

Layer:    {atoms | molecules | organisms}
Mode:     {created | completed | decomposed}
Exports:  @/shared/ui → { {Name} }
純淨律:    {✓ 無向上 import | ✗ N 處違規}
Token:    {✓ 無 magic value | ⚠️ TODO → web-design-token-create}
ESLint:   {✓ | ⚠️ 違規清單 | ⚠️ 規則未配置}
```
---
## 邊界
| 相鄰 | 分界 |
|------|------|
| `web-feature-create` | 業務元件（引用域 model）歸 feature ui segment；本 skill 只管可跨域複用的純展示元件 |
| `web-page-create` | page 組裝元件，不建元件 |
---
$$\delta(\text{web-component-create}) = \text{Detect} \to \text{ScopeGate}(\text{業務語意} \to \texttt{feature}) \to \text{AtomicLayer}(atom \mid molecule \mid organism) \to \text{Scaffold}(\text{SFC}+index) \to \text{PublicAPI}(\texttt{shared/ui/index}) \to \text{Confirm}(\neg\text{向上 import} \wedge \neg\text{magic value})$$
