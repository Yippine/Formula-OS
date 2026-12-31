---
name: web-contract
description: "Web 域憲法：命名/GrowthLaw/摺疊/U1雙SSOT/PublicAPI/CQRS隔離/migration不可變/seed冪等/OnlyReport。Auto-load web-*。"
layer: 0
type: contract
context-cost: light
user-invocable: false
disable-model-invocation: true
dedup: session_singleton
blocked-by: []
blocks: []
references: [skills-contract]
related: []
created: 2026-07-03
modified: 2026-07-03
scope: domain
domain_tag: vue3
---
# Web Contract（Web 開發域憲法）
## 定義
$$\text{WebContract} = L_1(\text{命名律}) + L_2(\text{GrowthLaw}) + L_3(\text{摺疊律}) + L_4(\text{雙層律}) + L_5(\text{U1 分層 SSOT}) + L_6(\text{PublicAPI+依賴方向}) + L_7(\text{CQRS+ClientIsolate}) + L_8(\text{Migration 不可變律}) + L_9(\text{Seed 冪等律}) + L_{10}(\text{ESLintGate}) + L_{11}(\text{OnlyReport 律})$$

$$\text{範疇宣告}: \text{web 實體} = \text{外部專案 repo 的程式碼工件} \notin \texttt{.ai-core/\{X\}/} \Rightarrow G_2\text{ 六原子律不管轄}；\text{本契約} = G_3\text{ Tier B 域子文法（同構前例：frappe-contract）}$$

---
## 規則
$$\text{U1-1 單源律}: \text{同一資料形狀禁止雙處手寫}；\text{DB 型別為 base（生成，手寫 row 型別=違律）},\ \text{Zod 以 } \texttt{satisfies z.ZodType}\langle DbRow \rangle \text{ 對齊} \mid \text{生成器派生}$$
$$\text{U1-2 邊界 parse 律}: \text{外部輸入（表單/URL 參數/API 回應）於應用邊界過一次 } \texttt{schema.parse}\text{，內部信任型別，不重複驗證}$$
$$\text{U1-3 演進順序律}: \Delta \cap \text{持久層} \neq \emptyset \Rightarrow \text{migration 先行} \to \text{Zod 隨後}；\text{純應用層規則只動 Zod}\quad(\text{順序倒置} = \text{runtime 與 DB 漂移})$$
$$\text{純淨律}: \texttt{shared/ui} \not\to \{features, entities, widgets, pages\}\ \text{import（向上引用 = 違律）}$$
$$\text{單一工具鏈律}: \text{一 repo 只准一條 migration 管道}；\text{PathDetect}(\text{SQL: prisma/drizzle} \mid \text{BaaS: supabase})\ \text{為 db 域 skill 第 1 步分岔}$$
## 架構
references/ checks.yaml、ss-mount-table.md、stack.yaml｜呼叫 skills-contract
## 流程
## L1：命名律（域子文法）
$$\text{WebSkill} = \texttt{web-\{entity\}-\{op\}},\quad entity \in \text{CoreEntities}_{14}\text{（獨立 9 + 摺疊 5，I01）}$$

$$\text{OpSet}(e) = \underbrace{\{create\}}_{\text{必有（scaffold+紀律）}} \cup \underbrace{\{read, update, archive, link\} \cap \text{Natural}(e)}_{\text{六原子自然子集判準（I02 §3 逐格檢驗）}} \cup \underbrace{\{audit\}}_{\text{僅 architecture}}$$

$$\text{自然性判準}: \text{格子成立} \iff \text{語意成立} \wedge \text{AI 原生行為未覆蓋} \wedge \neg\text{反模式}\text{（原生讀碼/編輯/import 不需 skill 中介）}$$

## L2：GrowthLaw（按需生長）
$$\text{新格子建立} \iff \text{D5 閉環有驗證場景} \wedge \text{推導-嘗試-評估出現 MISS 復現}\quad (\text{Tier D} \to \text{晉升，比例原則})$$

$$\text{禁止預先展開六原子}；\text{一次一閉環}: \text{Build} \to \text{Apply}(\text{真實專案}) \to \text{Score} \to \text{Refine}$$

## L3：摺疊律
$$\text{FoldMap} = \begin{cases}
\{widget,\ entity(\text{FSD}),\ store\} & \to \texttt{web-feature-create}\ \text{LayerDecision（store 落 model segment）} \\
route & \to \texttt{web-page-create}\ \text{收尾註冊} \\
\{endpoint,\ handler,\ command/query(\text{CQRS})\} & \to \texttt{web-api-feature-create}\ \text{DNA 內規} \\
\{index,\ view\} & \to \texttt{web-migration-create}\text{（建索引即一次 migration）} \\
query\ \text{封裝} & \to \text{feature api segment} \mid \text{repository（禁全域 query 層）}
\end{cases}$$

$$\forall f \in \text{FoldMap 左側}，\text{建立獨立 web-\{f\}-* skill} = \text{違律}$$

## L4：雙層律（D2）
$$\forall s \in \text{web-*},\quad \text{body}(s) = \text{框架無關 DNA} + \text{Steps — Vue 3（Primary）} + \text{Variant — React/Next.js 附錄位}$$

## L5：U1 分層 SSOT（主線已採納，正式入約）
$$\text{U1}: \underbrace{\texttt{schema}\ (\text{Zod})}_{\text{應用層驗證 SSOT}} \perp \underbrace{\texttt{db-model}\ (\text{Prisma/Drizzle/Supabase table})}_{\text{持久層結構 SSOT}}\quad\text{（進出應用的資料 → schema；躺在 DB 的資料 → db-model）}$$

三對齊律：

## L6：PublicAPI 律 + 依賴方向律
$$\text{PublicAPI}: \texttt{index} = \text{slice 唯一出口} \Rightarrow \neg(\text{consumer 直接 import 內部路徑})；\text{api segment 不經 index 外露（feature 內部細節）}$$

$$\text{依賴方向}: \texttt{app} \to \texttt{pages} \to \texttt{widgets} \to \texttt{features} \to \texttt{entities} \to \texttt{shared}\text{（只向下）}；\text{cross-feature 需經對方 Public API 且標記升格 widgets 候選}$$

## L7：CQRS + ClientIsolate
$$\text{CQRSSplit}: \text{Query}(\text{讀，無副作用，}get/list/search) \perp \text{Command}(\text{寫，有副作用，}create/update/delete/submit)；\text{一函式不得讀寫混血}$$

$$\text{ClientIsolate}: \text{DB client import} \subseteq \{\texttt{shared/api/}(\text{單例}),\ \texttt{features/*/api/}\}；\text{Page/composable/component 出現} \Rightarrow \text{違律}$$

## L8：Migration 不可變律（硬約束）
$$\boxed{\text{migration applied} \Rightarrow \{\neg\text{修改},\ \neg\text{刪除},\ \neg\text{重排時間戳}\}}；\text{家族唯一 op} = create；\text{rollback} = \text{前滾（新建反向 migration）}$$

$$\text{ForbiddenOps} = \{\texttt{web-migration-update},\ \texttt{web-migration-archive},\ \texttt{web-migration-sort}\}\ \text{永久違律（提議即攔截）}$$

$$\text{MigrationDelegate}: \text{一切 DDL 落地必經 } \texttt{web-migration-create}\text{（禁 dashboard 手改 / }\texttt{db push}\text{ 直上共用環境）}$$

## L9：Seed 冪等律
$$\forall\,\text{seed 腳本},\ run^n \equiv run^1\ \text{（upsert / on conflict，禁裸 insert；demo 用固定 uuid）}$$

$$\text{EnvGate}: \text{seed 目標} \in \{dev, demo, test\}；\text{prod} \to \text{ABORT}；\quad \text{可還原律}: \texttt{db reset} + \text{重放可整體重建}$$

## L10：ESLintGate
$$\forall s \in \text{web-*-create},\ \text{收尾步} \supseteq \text{ESLint 邊界檢查（違規 = 報告，不阻斷）}；\text{全面 Gate（violations}=0\text{ 判準）屬 } \texttt{web-architecture-audit}$$

$$\text{邊界規則未配置（eslint-plugin-fsd / boundaries）} = \text{最高優先 } \Delta\text{（規則缺位 = 其餘維度無法自動守恆）}$$

## L11：OnlyReport 律
$$\{read,\ audit\} \perp write；\forall \Delta \to \text{recommend 對應 } \texttt{web-*-create}\text{（冪等補齊），不代改}；\text{零寫入驗證} = \text{執行前後 } \texttt{git status} \text{ 無差異}$$

---

$$\delta(\text{web-contract}) = L_1(\texttt{web-\{entity\}-\{op\}},\ \text{OpSet}=create \cup \text{自然子集} \cup audit_{arch}) + L_2(\text{GrowthLaw: D5 閉環} \wedge \text{MISS 復現才建}) + L_3(\text{摺疊律: widget/store/route/endpoint/query 禁獨立}) + L_4(\text{DNA+Vue3+React 雙層}) + L_5(\text{U1: Zod 應用} \perp \text{db-model 持久} + \text{單源/邊界 parse/演進順序}) + L_6(\text{index 唯一出口} + \text{FSD 只向下} + \text{shared/ui 純淨}) + L_7(\text{CQRS 不混血} + \text{client 隔離}) + L_8(\text{applied 不可變/前滾/DDL 唯一入口/單一管道}) + L_9(run^n \equiv run^1 + \text{EnvGate}) + L_{10}(\text{create 收尾報告，audit 全面 Gate}) + L_{11}(\text{audit} \perp \text{write，recommend 不代改})$$

