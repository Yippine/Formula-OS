---
name: web-schema-create
description: "建立 Zod 驗證 schema，集中化表單/DTO 驗證。"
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
# web-schema-create
## 定義
$$\text{web-schema-create} = \text{ScopeDecision} \to \text{SchemaDefine} \to \text{Derive} \to \text{TypeAlign} \to \text{BoundaryBind} \to \text{Confirm}$$

---
## 規則
### DNA
$$\text{ScopeDecision}: s \to \begin{cases} \texttt{features/\{f\}/model/schema} & \text{單一 feature 專用（表單/局部 DTO）} \\ \texttt{entities/\{e\}/model/schema} & \text{跨 feature 共享域模型（question/user）} \end{cases}$$

$$\text{Derive（派生律）}: \text{base schema 唯一手寫，其餘派生}：\texttt{createInput} = base.\texttt{omit}(\{id, createdAt\})，\ \texttt{updateInput} = createInput.\texttt{partial}()，\ \texttt{formSchema} = \text{base 子集 + UI 規則}$$

$$\text{TypeAlign（U1-1 單源律，web-contract L5）}: \exists\,\text{DB 對應表} \Rightarrow base\ \texttt{satisfies}\ z.ZodType\langle DbRow \rangle \mid \text{生成器派生}；\quad \neg\exists \Rightarrow \text{純應用 schema，自由定義}$$

---

### 邊界
| 相鄰 | 分界 |
|------|------|
| `web-db-model-create` | U1：持久層結構歸 db-model；本 skill 只做應用層驗證與型別對齊 |
| `web-api-feature-create` | parse 呼叫點在 api segment；schema 本體在 model segment |
| `web-schema-update`（次批） | 建立 vs 演進：既有 schema 的欄位變更/破壞性調整走 update |

---

$$\delta(\text{web-schema-create}) = \text{Scope}(feature \mid entity) \to \text{Define}(base\ \text{唯一手寫}) \to \text{Derive}(create/update/form) \to \text{TypeAlign}(\text{U1 單源：DB 型別為 base}) \to \text{BoundaryBind}(\text{表單/api 邊界 parse}) \to \text{Confirm}(\neg\text{散落 if-else})$$
## 架構
無腳本／hook；純流程 skill，呼叫 web-contract
## Steps — Vue 3（Primary）
### Step 1: ScopeDecision
判斷 schema 歸屬（feature-scoped vs entity-shared）；跨 2+ feature 使用 → 一律落 entities 層。

### Step 2: Detect（冪等）
目標 model segment 已有 schema → 進入擴充模式（欄位演進場景屬次批 `web-schema-update`，未建前守 U1-3 演進順序律手動處理）。

### Step 3: SchemaDefine
手寫 base schema——欄位型別 + refinement（`.min/.max/.email/.regex`）+ 錯誤訊息繁中；enum 用 `z.enum` 對齊 DB enum 值。

### Step 4: Derive
以派生律產出 createInput / updateInput / formSchema，禁止複製貼上重寫同構物。

### Step 5: TypeAlign
有 DB 對應 → 依 U1 單源律對齊生成型別，型別漂移時 typecheck 必須報錯（對齊寫法本身即測試）。

### Step 6: BoundaryBind + 集中化
grep 既有散落驗證（`if (!x || x.length` 型），逐處替換為 `schema.safeParse`；綁定點 = 表單 submit、api segment 邊界（回鏈 `web-api-feature-create` SchemaBind）。

### Step 7: Confirm
base 唯一、派生齊備、散落 if-else 驗證殘量報告、export 經 model segment 的 index 規約。

---

## Variant — React / Next.js
schema 落點：`features/{f}/model/schema.ts` | `entities/{e}/model/schema.ts`；Server Action / Route Handler 邊界過 parse，其餘同 DNA。

---

## Confirm
```
✅ web-schema-create: {name}

Scope:    {features/{f} | entities/{e}}/model/schema
Base:     唯一手寫 {✓|✗}
Derive:   createInput / updateInput / formSchema {✓|—}
TypeAlign: {✓ satisfies DbRow | — 純應用 schema}
集中化:    散落 if-else 殘量 {前 N → 後 M}
```

---

