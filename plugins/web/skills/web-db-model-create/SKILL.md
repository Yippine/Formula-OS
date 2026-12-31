---
name: web-db-model-create
description: "建立 DB 模型（Prisma/Drizzle/Supabase）+ entities 層型別對齊。"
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
# web-db-model-create
## 定義
$$\text{web-db-model-create} = \text{PathDetect} \to \text{ModelDefine} \to \text{MigrationDelegate} \to \text{TypeGen} \to \text{EntityAlign} \to \text{RelationDeclare} \to \text{Confirm}$$

---
## 規則
### DNA
$$\text{PathDetect（web-contract L8 單一工具鏈律）}: repo \to \begin{cases} \text{SQL 路徑} & \exists\,\texttt{prisma/schema.prisma} \mid \texttt{drizzle.config.*} \\ \text{BaaS 路徑} & \exists\,\texttt{supabase/config.toml} \\ \text{並存} & \text{以 migration 工具鏈歸屬為準：一 repo 只准一條 migration 管道} \end{cases}$$

$$\text{MigrationDelegate（落地委派律）}: \text{模型定義} \neq \text{DB 變更}；\ \text{一切 DDL 落地必經}\ \texttt{web-migration-create}\text{（次批；未建前 = 手動遵守 L8 不可變律+前滾律）}$$

$$\text{TypeGen（U1-1 單源律）}: \text{DB schema} \xrightarrow{\text{生成}} \text{TS 型別}；\ \text{手寫 DB row 型別} = \text{違律}$$

$$\text{EntityAlign}: \texttt{entities/\{name\}/} \ni \{\texttt{model/}(\text{型別 re-export} + \text{domain 轉換}),\ \texttt{index}\}；\ \text{feature 消費域模型只經 entities 出口}$$

---

### 邊界
| 相鄰 | 分界 |
|------|------|
| `web-migration-create`（次批） | 一切 DDL 落地歸 migration；本 skill 只定義與委派 |
| `web-schema-create` | U1：Zod 應用驗證歸 schema；本 skill 供其 TypeAlign 的 base 型別 |
| `web-api-feature-create` | 查詢封裝（repository）歸 api segment；本 skill 不寫 query |
| rls-policy（苗圃） | 只留 enable 提醒佔位；policy 設計待復現晉升 |

---

$$\delta(\text{web-db-model-create}) = \text{PathDetect}(\text{SQL} \mid \text{BaaS}) \to \text{ModelDefine}(\text{snake\_case 表/PascalCase 模型}) \to \text{MigrationDelegate}(\text{DDL 必經 migration}) \to \text{TypeGen}(\text{生成型別，手寫=違律}) \to \text{EntityAlign}(\texttt{entities/\{n\}/model}+index) \to \text{RelationDeclare} \to \text{Confirm}(\text{零 drift})$$
## 架構
無腳本／hook；純流程 skill，呼叫 web-contract
## Steps
### Step 1: PathDetect
判定 SQL / BaaS 路徑；混用 → 確認單一 migration 管道後續行。

### Step 2: NamingCheck
表名 snake_case 複數（`questions`）、模型名 PascalCase 單數（`Question`）；欄位 snake_case；禁縮寫黑話。

### Step 3: ModelDefine
- **SQL 路徑**：`prisma/schema.prisma` 加 model 區塊 / Drizzle `src/shared/api/db/schema.ts` 加 pgTable 定義（default、not null、unique 顯式宣告）。
- **BaaS 路徑（Supabase）**：撰寫 `create table` DDL 草稿（主鍵 `uuid default gen_random_uuid()`、`created_at timestamptz default now()` 慣例欄），**不直接執行**——交 Step 4。RLS 只留 `alter table ... enable row level security;` 佔位提醒（policy 屬 Tier D 苗圃，不展開）。

### Step 4: MigrationDelegate
把 DDL/schema diff 交 migration 管道落地（`web-migration-create` 建立後 chain 呼叫；現階段依 L8 手動走 `supabase migration new` / `prisma migrate dev`）；等 migration applied 後續行。

### Step 5: TypeGen
SQL 路徑 `prisma generate` / Drizzle `$inferSelect`；BaaS 路徑 `supabase gen types typescript --local > src/shared/api/database.types.ts`。

### Step 6: EntityAlign
```
src/entities/{name}/
  model/types.js|ts   ← re-export 生成型別為域名（Question = Tables<'questions'>）+ 域轉換（row ↔ domain）
  model/schema        ← （如需 Zod）由 web-schema-create 建，本 skill 只留掛點
  index.ts            ← Public API 出口
```

### Step 7: RelationDeclare（link 自然格摺疊於此步）
外鍵/關聯顯式宣告（Prisma relation / Drizzle references / Supabase DDL `references`），並在 entities 型別層反映關聯形狀。

### Step 8: Confirm
migration applied、型別生成無 drift、`entities/{name}` 有 index、feature 內無手寫 row 型別。

---

## Confirm
```
✅ web-db-model-create: {name}

Path:     {SQL(prisma|drizzle) | BaaS(supabase)}
Table:    {snake_case 複數} / Model: {PascalCase 單數}
Migration: {applied via 管道 | 待落地}
TypeGen:  重跑 diff = ∅ {✓|✗}
Entities: src/entities/{name}/ + index {✓|✗}
Relations: {宣告清單 | —}
手寫 row 型別: grep = 0 {✓|✗}
```

---

