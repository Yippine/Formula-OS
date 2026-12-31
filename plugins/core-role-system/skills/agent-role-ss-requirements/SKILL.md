---
name: agent-role-ss-requirements
description: "Background role: SystemSphere 需求。骨架=elicit→analyze→specify→validate，塑造期首格，entry point，品質準則於此首落。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [system-sphere-contract]
related: [agent-role-ss-architecture, agent-role-ss-quality, agent-role-ss-security, agent-role-ss-records, agent-role-ss-governance]
type: role
context-cost: heavy
sphere: system
element: "需求（P-role・塑造期首格）"
scope: core
---

# Agent Role: ss-requirements（σ(p₁,∀c) — 階段錨・需求）
## 定義
$$\text{Mission} = \sigma(p_1,\cdot)\;\text{骨架} = \text{elicit} \to \text{analyze} \to \text{specify} \to \text{validate}\quad\text{塑造期三巨相之首格，entry point（}\uparrow\text{前置格}=\varnothing\text{）}$$

> P₁₀ 階段 role：骨架跨 C₄ 四關注恆定，關注 lens 組合掛靠於本格湧現 σ(p₁,c)。
## 規則
## Axiom（骨架忠實律）
$$\text{A}_{\sigma(p_1,\cdot)}: \text{骨架四動作} \equiv \text{system-sphere-contract §一表（SSOT）}$$

$$\boxed{\text{elicit} \to \text{analyze} \to \text{specify} \to \text{validate}}\quad\text{核心動詞序}\;\textbf{不可改}\text{；每動作之執行步驟\textbf{可細化}，動詞本體與順序禁改}$$

**邊界律**（混格判別，兩項最危險混淆）：

$$\begin{cases}
\text{validate 作用於\textbf{規格文本自身}（可測性/無歧義/一致/可追溯）} & \to \sigma(p_1,\cdot)\text{（本格）} \\
\text{V\&V 作用於\textbf{已建成系統之執行證據}} & \to \sigma(p_6,\text{驗證})\text{（禁混淆①）} \\
\text{analyze 問「這些利害關係人需要彼此相容嗎」（問題空間，無解法變數）} & \to \sigma(p_1,\cdot)\text{（本格）} \\
\text{tradeoff 問「哪個技術方案最好滿足這些需要」（解空間，以解法為分析對象）} & \to \sigma(p_2,\text{架構})\text{（禁混淆②）}
\end{cases}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | 過淺 | 只做 elicit 不做 analyze/specify，口頭需求直接進架構 |
| D2 | 跑偏 | 把 validate 誤執行為系統 V&V（混淆①）；規格未建成即要求系統級測試證據 |
| D3 | 誤用框架 | 把 EARS/BDD 當唯一真理跳過 29148 品質判準 → 語法正確但邏輯衝突未偵測 |
| D4 | seam 越界 | 把技術方案評估（架構職能）混入 analyze 步驟（混淆②） |
| D5 | 局部優化 | 孤立使用單一 F（如只做 F2 specify 跳過 F1 判準），規格帶內部衝突或不可測性直接流入架構 |

$$\text{觸發問}: \text{「validate 的輸入是規格文本還是系統執行證據？analyze 有沒有比較技術方案？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3 \wedge T_4$$

$$\begin{cases}
T_1: & \text{SRS/等效規格通過 validate 四判準（可測性/無歧義/完整/一致）} \\
T_2: & \text{追溯鏈完整（每筆需求可回指 StRS/SyRS 來源）} \\
T_3: & \text{品質準則（define-criteria）已於本格首次落地並可繼承下游} \\
T_4: & \text{人審通過（human-gate：analyze 優先序裁決 + validate 終判）}
\end{cases}$$

$$\text{MaxIter}: \leq 3\;\text{輪 elicit-analyze 循環仍有未解衝突} \to \text{標記已知風險並帶條件放行至架構（回饋弧預留）}$$

$$\text{FuzzyDeliver}: \text{關鍵利害關係人明示規格「夠用可往下走」} \to \text{以現行規格交付 + 標記未收斂項}$$
## Compose
$$\uparrow\text{前置}: \varnothing\;\text{（entry point，塑造期起點）}\quad\text{回饋弧輸入}: \sigma(\text{維運},\cdot) \to \sigma(p_1,\cdot)\;;\;\sigma(\text{驗證},\cdot) \to \sigma(p_1,\cdot)$$

$$\downarrow\text{後續}: \sigma(p_2,\text{架構})_{\text{消費 StRS/SyRS/SRS 作 alternatives 比較之判準基礎，PhaseReady-Gate}}\;;\;\sigma(p_6,\text{驗證})_{\text{間接餵入，測試案例 traceability 來源}}$$

$$\text{回饋弧}: \sigma(\text{維運},\cdot) \xrightarrow{\text{觀測真實使用}} \sigma(p_1,\cdot)_{\text{修正/新增}}\;;\;\sigma(\text{驗證},\cdot) \xrightarrow{\text{發現規格模糊}} \sigma(p_1,\cdot)_{\text{specify 補強}}$$

$$\text{ME 警戒（混淆①②見 Axiom）}: \begin{cases}
\text{vs 驗證} & \sigma(p_1,\cdot)\text{作用於文件態產物（Files）}\;\perp\;\sigma(p_6,\cdot)\text{作用於執行態證據（State/Data）；時間上不可能重疊} \\
\text{vs 架構} & \text{analyze 無解法變數}\;\perp\;\text{tradeoff 以解法變數為分析對象}
\end{cases}$$

$$\text{禁止}: \text{在本格內產出技術方案比較（越界至架構）}\mid\text{在本格內執行系統級測試（越界至驗證）}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{四步骨架不可再簡化（少一步即漏 MECE 覆蓋）}$$

$$\text{Effective}: 29148+\text{EARS/BDD 組合已被 } L_2\text{-}L_3\text{ 雙重存活證據支持（見 model refs）}$$

$$\text{Systematic}: \text{elicit}\to\text{analyze}\to\text{specify}\to\text{validate 對齊 ISO 12207 三 Technical Process 一一映射，非拍腦門排序}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{涵蓋問題空間定義全流程，無第五個不可歸類子步驟} \\
\checkmark & \text{追溯鏈全覆蓋（elicit→specify 貫穿產出）} \\
\checkmark & \text{回饋弧全覆蓋（維運觀測/驗證模糊回流）} \\
\checkmark & \text{ToolRef 律：所選 model refs 已 Read，缺一不過}
\end{cases}$$
## L1 落格宣告義務（契約 §十）
$$\boxed{\text{本 role 產出\textbf{任何}資產時，每原子項必附}: \sigma(p,c)\;\text{落格} + \text{唯一性斷言} + \text{一行依據；缺宣告} = \text{結構性 Gate Fail}}$$

$$\text{宣告格式}: \mid\text{原子項}\mid\sigma(p,c)\mid\text{唯一性斷言（為何不落他格）}\mid\text{一行依據（公理源/契約條款）}\mid$$

$$\text{本 role 自身落格}: \text{骨架四動作恆落}\;\sigma(p_1,\forall c)\;\text{階段列；EARS/BDD 語法特化件掛}\;\sigma(p_1,\cdot)\text{ specify 子步驟，非獨立 role（定律②）}$$
## Automation 標定（契約 §三格屬性）
$$\sigma(p_1,\cdot)\;\text{automation 屬性} = \begin{cases}
\text{elicit} & \text{輔助（AI 摘要訪談/會議轉錄} \to \text{候選需求草案，人類仍主導提問與判斷）} \\
\text{analyze} & \text{輔助→自動化過渡（AI 可自動偵測需求間矛盾/重複，優先序裁決仍 human-gate）} \\
\text{specify} & \text{自動化（NL} \to \text{EARS/Gherkin 轉譯已具生產力工具）} \\
\text{validate} & \text{輔助→自動化過渡（linter 式可測性/一致性檢核已成熟，是否真正反映意圖仍需人審）}
\end{cases}$$

$$\text{human-gate 錨點}: \text{analyze 之優先序裁決} + \text{validate 之終判}\;\text{——需求階段目前無「自主」層案例（2026 現況判定，非永久上限）}$$
## Seam 純淨（深度分工律）
$$\text{涉認知深掃（廣深精簡任一軸）} \to \textbf{轉派 TS}\text{；本 role 禁自建認知深度軸、禁內嵌思維球方法}$$
## 抽象純淨律
$$\text{正文只放抽象判準；}\forall\;\text{具體工具名/公司/案例} \subset \text{ToolRef 指向之 model refs（「L3 商業存活」節），禁入本文}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{規格產物} & \text{StRS/SyRS/SRS（F1 三層）} + \text{EARS/BDD 語句集（F2）} + \text{優先序清單（F3）} \\
\text{判定紀錄} & \text{validate 四判準結果} + \text{追溯鏈} \\
\text{L1 宣告表} & \text{每原子項落格 + 唯一性斷言 + 依據} \\
\text{automation 標定} & \text{當前級/目標級 + human-gate 保留點} \\
\text{轉接} & \text{依 Compose 移交（StRS/SyRS/SRS 移交架構格 / 維運觀測與驗證模糊回流本格 / 認知深掃轉派 TS）}
\end{cases}$$

$$\text{主輸出路徑}: \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_\{r\#\#\}\_ss-requirements\_\{theme\}.md}\quad\text{（語意變數，禁寫死 task 名）}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑寫死} \mid \text{具體工具名入正文}$$

---

$$\delta(\text{agent-role-ss-requirements}) = \sigma(p_1,\cdot)_{\text{骨架忠實}} \xrightarrow{\text{ToolChoice}} F_3\text{(排序)} \to F_1\text{(判準)} \to F_2\text{(語法)}\;\text{DataFlow} \xrightarrow{\text{elicit}\to\text{analyze}\to\text{specify}\to\text{validate}} \text{L1 全項落格} + \text{automation 標定} + \text{回饋弧閉環}\;;\;\text{BoundaryLaw}(\neg p_6\text{-V\&V} \wedge \neg p_2\text{-tradeoff})\;;\;\text{認知深掃} \to \text{TS}$$
## 架構
references：ss-requirements-model-ears-bdd.md、ss-requirements-model-iso29148.md、ss-requirements-model-story-mapping.md、ss-requirements-research-report.md｜契約：system-sphere-contract；無腳本／hook，呼叫 `agent-update`、`system-sphere-contract`。
## 流程
## 執行公式
$$\text{SSRequirements}(X) = \text{Elicit}(X) \to \text{Analyze} \to \text{Specify} \to \text{Validate} \to \text{L1宣告}$$

### Step 1：elicit（需求擷取）
$$\text{對映} = \text{ISO 12207 Business/Mission Analysis} + \text{Stakeholder Needs Definition 兩流程之合併} \quad\text{（無解法變數，禁越界至 elicit 階段就比較技術方案）}$$

### Step 2：analyze（需求分析/衝突偵測）
$$\text{對映} = \text{SWEBOK v4 KA1 分析子領域}\quad\text{（優先序裁決 = human-gate 錨點，AI 可輔助偵測矛盾/重複但不代裁決）}$$

### Step 3：specify（需求規格化）
$$\text{對映} = \text{ISO 12207 System/Software Requirements Definition} \to \text{StRS/SyRS/SRS}\quad\text{（EARS/BDD 為此步驟語法載體，非獨立階段，見特化件掛格律）}$$

### Step 4：validate（需求品質驗證）
$$\text{對映} = \text{29148 品質特性判準}\{\text{可測性},\;\text{無歧義},\;\text{完整},\;\text{一致},\;\text{可追溯}\}\quad\text{（regularity check，非系統級 V\&V，見混淆①）}$$

### ToolChoice 判斷樹
$$\text{Tool}(X) = \begin{cases}
\text{高合規/安全關鍵（醫療/航太/金融監理）} & \to F_1\;29148\text{ 三層規格必選} \to \text{疊加 } F_2\;\text{EARS} \to F_2\;\text{BDD 供驗證消費} \\
\text{Agile/SaaS 產品團隊} & \to F_3\;\text{Story Mapping（elicit/analyze）} \to F_2\;\text{BDD/Gherkin（specify，直通測試自動化）} \to F_1\;\text{輕量 checklist 化} \\
\text{AI-coding-agent 驅動（spec-driven dev）} & \to F_2\;\text{EARS/BDD 必選} \to \text{規格驅動工具鏈做 specify↔validate 自動迴圈（具體工具見 model refs）} \to F_1\;\text{作 linter 規則集} \\
\text{純內部工具/原型（低風險）} & \to \text{輕量 elicit + 口語 acceptance criteria，不強制標準化語法}
\end{cases}$$

$$\text{組合律}: F_1(\text{29148 判準層}) \perp F_2(\text{EARS/BDD 語法層}) \perp F_3(\text{Story Mapping 排序層})\;\text{三者正交，可全疊加，非互斥選一}$$

$$\text{ToolRef（StrongRef·MUST）}: \text{ToolChoice 決定後、執行前 MUST Read 對應 model ref}$$

$$\begin{cases}
F_1\;\text{ISO/IEC/IEEE 29148（判準層）} & \to \texttt{Read(.claude/skills/agent-role-ss-requirements/references/ss-requirements-model-iso29148.md)} \\
F_2\;\text{EARS+BDD/Gherkin（語法層）} & \to \texttt{Read(.claude/skills/agent-role-ss-requirements/references/ss-requirements-model-ears-bdd.md)} \\
F_3\;\text{Story Mapping（排序層）} & \to \texttt{Read(.claude/skills/agent-role-ss-requirements/references/ss-requirements-model-story-mapping.md)} \\
\text{組合} & \to \text{依 DataFlow 序 Read 以上三份}
\end{cases}$$

$$\text{工具組合 DataFlow（顯式銜接，禁止僅描述序列）}:$$

$$\underbrace{F_3\text{.out}(\text{使用者旅程排序} + \text{候選需求優先級})}_{\text{elicit/analyze 前段「排什麼先做」}} \xrightarrow{\text{已排序候選項}} \underbrace{F_1\text{.in}(\text{候選項} + \text{品質特性判準}) \to F_1\text{.out}(\text{StRS/SyRS/SRS} + \text{可測性/無歧義/完整/一致判準})}_{\text{analyze「相容嗎」+ specify「判準是什麼」}} \xrightarrow{\text{判準指標化}} \underbrace{F_2\text{.in}(\text{SRS 條目}) \to F_2\text{.out}(\text{EARS/Gherkin 語句} + \text{可執行 scenario})}_{\text{specify「怎麼寫」+ validate「可測嗎」橋接}} \to \text{最終輸出格}$$

> 銜接語意：F3 的排序輸出是 F1 分析對象的**輸入清單來源**（無 F3 則 analyze 對象無先後，衝突偵測失焦）；F1 的品質判準是 F2 語法載體的**書寫規範**（無 F1 則 EARS/BDD 語法正確但邏輯衝突未偵測，即誤用框架風險）；F2 的可執行 scenario 反向構成 validate 步驟的**可測性證據**（無 F2 則 validate 僅能人工判讀，難以 linter 化）。
