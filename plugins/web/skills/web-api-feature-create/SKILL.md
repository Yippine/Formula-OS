---
name: web-api-feature-create
description: "建立 VSA 縱切 API 層（CQRS 讀寫分離 + client 隔離）。"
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
# web-api-feature-create
## 定義
$$\text{web-api-feature-create} = \text{HostLocate} \to \text{CQRSSplit} \to \text{Scaffold} \to \text{SchemaBind} \to \text{ClientIsolate} \to \text{Confirm}$$

---
## 規則
### DNA
$$\text{VSA 縱切律}: \text{一個業務動作的}\ \{Command \mid Query\} + \text{DTO} + \text{資料存取}\ \text{同居一片}，\neg\text{水平分層}(\texttt{services/}\ \texttt{controllers/}\ \text{全域層})$$

$$\text{CQRSSplit（web-contract L7）}: f \to \begin{cases} \text{Query} & \text{讀，無副作用，可快取}（get^*/list^*/search^*） \\ \text{Command} & \text{寫，有副作用，回傳最小確認}（create^*/update^*/delete^*/submit^*） \end{cases}；\quad \text{一函式不得讀寫混血}$$

$$\text{ClientIsolate（web-contract L7）}: \texttt{supabase client import} \subseteq \{\texttt{shared/api/}(\text{單例}),\ \texttt{features/*/api/}\}；\quad \text{Page/composable/component 出現} \Rightarrow \text{違律}$$

$$\text{摺疊律（web-contract L3）}: endpoint/handler/command/query \to \text{本 skill DNA 內規（一動作一片，一片一 handler）}；\text{禁止另建獨立 skill}$$

---

### 邊界
| 相鄰 | 分界 |
|------|------|
| `web-feature-create` | slice 四段式骨架歸 create；本 skill 專攻 api segment 內容與紀律 |
| `web-schema-create` | parse 用的 schema 定義不在本 skill；本 skill 只「綁定」 |
| `web-db-model-create` | 資料表結構/型別生成歸 db-model；本 skill 消費其型別 |

---

$$\delta(\text{web-api-feature-create}) = \text{HostLocate}(\exists\,feature?) \to \text{CQRS}(query \perp command) \to \text{Scaffold}(\texttt{api/}\{queries+commands+dto\}) \to \text{SchemaBind}(\text{邊界 parse}) \to \text{ClientIsolate}(\texttt{shared/api} \cup \texttt{features/*/api}\ only) \to \text{Confirm}(\text{import 零洩漏})$$
## 架構
無腳本／hook；純流程 skill，呼叫 web-contract
## Steps — Vue 3 / Supabase（Primary）
### Step 1: HostLocate
定位宿主 feature slice；不存在 → 先跑 `web-feature-create`（本 skill 不代建 slice 骨架），存在但缺 api segment → 續行補建。

### Step 2: ClientCheck
確認 `src/shared/api/` 有 client 單例（`supabase.js` 以 env 建立並 export）；缺 → 本步建立（唯一允許 createClient 的位置）。

### Step 3: CQRSSplit
把需求的資料操作逐一分類為 Query / Command，命名守動詞前綴律（Query: `get/list/search`；Command: `create/update/delete/submit`）。

### Step 4: Scaffold
```
src/features/{name}/api/
  queries.js      ← Query 函式群（讀）
  commands.js     ← Command 函式群（寫）
  dto.js          ← （可選）DB row ↔ 應用模型 的轉換函式
```

小型 feature 允許合併為單檔 `{name}Api.js`，但檔內仍分 Query/Command 區塊。

### Step 5: SchemaBind
Query 回傳與 Command 輸入在函式邊界過 `schema.parse`（U1-2 邊界 parse 律；schema 來源 = `web-schema-create` 產物，經 entities 或 feature model import）；錯誤統一拋域錯誤物件，不裸拋 supabase error。

### Step 6: ClientIsolate 掃描
grep 全 repo `from '@supabase|supabase-js'` 與 client 單例 import——命中位置不在 shared/api 或 features/*/api → 列為遷移 Δ 並就地收編。

### Step 7: PublicAPI 純度
api segment 不經 index 對外暴露（feature 內部細節）；consumer 一律經 composable（model segment）取用。

### Step 8: ESLintGate（web-contract L10）
執行 lint 邊界檢查，違規 = 報告不阻斷。

### Step 9: Confirm
CQRS 分檔成立、邊界 parse 就位、grep 證明 client import 零洩漏、index 未外露 api。

---

## Variant — 真後端（NestJS 等，DNA 保留）
```
src/features/{name}/{Action}/
  {Action}Command.ts | {Action}Query.ts
  {Action}Handler.ts
  {Action}Endpoint.ts
  dto.ts
```

一動作一資料夾（VSA 縱切），CQRS/隔離律不變。

---

## Confirm
```
✅ web-api-feature-create: {name}

CQRS:     queries({N}) ⊥ commands({M})，無混血 {✓|✗}
Parse:    邊界 schema.parse 就位 {✓ | ⚠️ 待 web-schema-create}
Isolate:  client import 零洩漏 {✓ | ✗ N 處遷移 Δ}
PublicAPI: api segment 未外露 {✓|✗}
ESLint:   {✓ | ⚠️}
```

---

