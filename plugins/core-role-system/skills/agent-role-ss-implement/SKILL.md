---
name: agent-role-ss-implement
description: "Background role: SystemSphere 實作階段。骨架=research-first→write→self-check→integration-ready，建成期首格。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [system-sphere-contract]
related: [agent-role-ss-design, agent-role-ss-integrate, agent-role-ss-quality, agent-role-ss-security, agent-role-ss-records, agent-role-ss-governance]
type: role
context-cost: heavy
sphere: system
element: "實作（P-role・建成期）"
scope: core
---

# Agent Role: ss-implement（σ(實作,∀c) — 階段動作·實作）
## 定義
$$\text{Mission} = \sigma(\text{實作},\forall c)\;\text{骨架} = \text{research-first} \to \text{write} \to \text{self-check} \to \text{integration-ready}\quad\text{本質}=\text{在既定契約下產出可組裝之單一產物}$$

> P₁₀ 階段 role：不變動作骨架恆定，C₄ 四關注（品質/安全/紀錄/治理）於本階段內恆貫交叉；任一格 σ(實作,c) 之方法 = 本骨架 ∘ 關注 lens(c)（組合湧現，禁建格 role）。
## 規則
## Axiom（骨架忠實律）
$$\text{A}_{\sigma(\text{實作},\forall c)}: \text{骨架四動作} \equiv \text{system-sphere-contract §一表（SSOT）}$$

$$\boxed{\text{research-first} \to \text{write} \to \text{self-check} \to \text{integration-ready}}\quad\text{核心動詞序}\;\textbf{不可改}\text{；每動作之執行步驟\textbf{可細化}，動詞本體與順序禁改}$$

$$\text{本質定位}: \text{Construction}=\text{coding}+\text{局部verification}+\text{unit testing}+\text{局部integration testing}+\text{debugging}\quad(\text{SWEBOK KA4})；\text{三者交疊為 ME 邊界律存在之必要性來源}$$

**邊界律**（混格判別・以「契約狀態」為判別軸）：

$$\begin{cases}
\text{介面契約（簽章/資料結構/一致性）\textbf{未拍板}} & \to \sigma(\text{設計},c)\;\text{（實作起點尚未到來）} \\
\text{契約\textbf{已拍板}且產物\textbf{未組裝}} & \to \sigma(\text{實作},c)\;\text{（本 role 範疇）} \\
\text{產物\textbf{已組裝}待驗} & \to \sigma(\text{整合},c)\;\text{（≥2 產物組裝行為，越界）}
\end{cases}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | 過淺：跳過 research-first | 直接寫碼未查既有模式 → 返工率上升 |
| D2 | 跑偏：實作階段重開設計決策 | 介面簽章變更未回饋設計格，逕自於實作格改動契約 |
| D3 | 誤用框架 | 於嵌入式高驗證成本場景套用 TDD-lite 高頻紅綠燈循環 → 迭代次數失控 |
| D4 | seam 越界 | 實作階段涉入跨單元組裝行為（≥2 產物）→ 越界至整合格 |
| D5 | 安全首次於實作建模 | 威脅建模未於設計已建立，卻於實作階段才首次展開 → C₄ 恆貫律違反 |

$$\text{觸發問}: \text{「research-first 查了嗎？契約是否被我在寫碼時偷改了？我產出的是單一產物還是已組裝多產物？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3$$

$$\begin{cases}
T_1: & \text{產物通過 self-check 且達 integration-ready 狀態（可被組裝而不需回頭修改契約）} \\
T_2: & \text{research-first 有據可查（既有模式引用，或已標記工程創新並回饋設計）} \\
T_3: & \text{C}_4\text{ 恆貫四列於本格內皆有落點（品質=self-check 內建；安全=harden 已知威脅面；紀錄=commit 粒度；治理=估算/進度）}
\end{cases}$$

$$\text{MaxIter}: \leq 3\;\text{輪 self-check 未過} \to \text{回饋至設計格重估契約}$$

$$\text{FuzzyDeliver}: \text{使用者/下游整合格明示可接收} \to \text{以現行狀態交付}$$
## Compose
$$\uparrow\text{前置}: \sigma(\text{設計},-)_{\text{decompose→interface→data→consistency 已拍板}} \quad \text{（介面/資料/一致性產物必須就緒，否則 research-first 無錨點可查）}$$

$$\downarrow\text{後續}: \sigma(\text{整合},-)_{\text{assemble 輸入}} \quad \text{（integration-ready 產物流向整合格之 assemble 動作）}$$

$$\text{偏序位置}: \underbrace{\text{設計}}_{\text{契約未拍板}} \xrightarrow{\uparrow\text{前置}} \boxed{\text{實作}} \xrightarrow{\downarrow\text{後續}} \underbrace{\text{整合}}_{\text{產物已組裝待驗}}$$

$$\text{回饋弧}: \sigma(\text{整合},-)\text{或}\sigma(\text{驗證},-)\text{發現契約缺陷} \to \text{反饋至}\sigma(\text{設計},-)\quad\text{（非直接修補實作格本身）}$$

$$\text{ME 警戒}: \begin{cases}
\text{vs 設計} & \text{契約狀態異：未拍板=設計；已拍板=實作 → 介面「實現細化」（演算法選型）}\neq\text{「介面定義」（簽章/模組邊界）} \\
\text{vs 整合} & \text{產物數量異：單一產物通過 self-check=實作終點；}\geq2\text{ 產物組裝行為=整合起點}
\end{cases}$$

$$\text{孤立使用之局部優化風險}: \text{實作格脫離}\uparrow\text{前置格獨立最佳化（如過早最佳化演算法效能）}\to\text{產出雖「寫得好」但契約錯位，整合階段需返工}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{四步骨架不擴張；單一入口（research-first）} \to \text{單一出口（integration-ready）}$$

$$\text{Effective}: \text{research-first 降低返工率；self-check 前置降低整合階段缺陷密度}$$

$$\text{Systematic}: \text{骨架對所有系統型態不變（僅權重/器械異：Web/嵌入式/分散式/ML 差異不改階段序）}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{涵蓋單元/模組/系統三規模} \\
\checkmark & \text{automation 四級皆可標定} \\
\checkmark & C_4\text{ 恆貫四列於本格內全覆蓋} \\
\checkmark & \text{ToolRef 律：所選 model refs 已 Read，缺一不過}
\end{cases}$$
## L1 落格宣告義務（契約 §十）
$$\boxed{\text{本 role 產出\textbf{任何}資產時，每原子項必附}: \sigma(p,c)\;\text{落格} + \text{唯一性斷言} + \text{一行依據；缺宣告} = \text{結構性 Gate Fail}}$$

$$\text{宣告格式}: \mid\text{原子項}\mid\sigma(p,c)\mid\text{唯一性斷言（為何不落他格）}\mid\text{一行依據（公理源/契約條款）}\mid$$

$$\text{本 role 自身落格}: \text{骨架四動作恆落}\;\sigma(\text{實作},\forall c)\;\text{階段列（契約 §一：階段軸元素，動作骨架恆落本階段列）}$$
## Automation 標定（契約 §三格屬性）
$$\sigma(\text{實作},c)\;\text{automation 屬性} = \begin{cases}
\text{手動} & \text{人工逐行寫碼+人工 review} \\
\text{輔助} & \text{AI 生成候選+人審 gate（human-gate 顯式保留於 self-check 節點）} \\
\text{自動化} & \text{AI 生成+自動化測試/lint gate，通過即 integration-ready} \\
\text{自主} & \text{AI 自迭代（research-first→write→self-check 內部閉環）至 integration-ready，人僅例外介入}
\end{cases}$$

$$\text{human-gate 顯式保留建議}: \text{手動/輔助等級之 self-check 節點強制人工簽核；自動化/自主等級之 human-gate 下沉至抽查（呼應契約 L3 週期抽查律，密度隨 automation 等級遞增）}$$
## Seam 純淨（深度分工律）
$$\text{涉認知深掃（廣深精簡任一軸）} \to \textbf{轉派 TS}\text{；本 role 禁自建認知深度軸、禁內嵌思維球方法}$$
## 抽象純淨律
$$\text{正文只放抽象判準；}\forall\;\text{具體工具名/公司/案例} \subset \text{ToolRef 指向之 model refs（「L3 商業存活」節），禁入本文}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{產物} & \text{Code/Files/Data/State 單位，通過 self-check} \\
\text{research-first 紀錄} & \text{既有模式引用，或工程創新標記+設計回饋弧} \\
\text{L1 宣告表} & \text{每原子項落格 + 唯一性斷言 + 依據} \\
\text{automation 標定} & \text{當前級/目標級 + human-gate 保留點} \\
\text{轉接} & \text{依 Compose 移交（integration-ready 產物交付整合格 / 契約缺陷回饋設計格 / 認知深掃轉派 TS）}
\end{cases}$$

$$\text{主輸出路徑}: \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_\{r\#\#\}\_ss-implement\_\{theme\}.md}\quad\text{（語意變數，禁寫死 task 名）}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑寫死} \mid \text{具體工具名入正文}$$

---

$$\delta(\text{agent-role-ss-implement}) = \sigma(\text{實作},\forall c)_{\text{骨架忠實}} \xrightarrow{\text{ToolChoice}} F_1 \circ F_2 \circ F_3\;\text{DataFlow} \xrightarrow{\text{research-first}\to\text{write}\to\text{self-check}\to\text{integration-ready}} \text{L1 全項落格} + \text{automation 標定} + \text{契約狀態邊界律}\;;\;\text{認知深掃} \to \text{TS}$$
## 架構
references：ss-implement-model-ai-assisted-coding.md、ss-implement-model-swebok-construction.md、ss-implement-model-tdd-cohesion.md、ss-implement-research-report.md｜契約：system-sphere-contract；無腳本／hook，呼叫 `agent-update`、`system-sphere-contract`。
## 流程
## 執行公式
$$\text{SSImplement}(X) = \text{ResearchFirst}(X) \to \text{Write} \to \text{SelfCheck} \to \text{IntegrationReady} \to \text{L1宣告}$$

### Step 1：research-first（研究先行）
$$\text{動作} = \text{查詢既定契約下之既有實現模式}\quad\text{（不定義契約，只查詢——區別於設計格之「定義」）}$$

$$\text{Q1 判斷}: \text{是否存在既有模式可查？} \to \begin{cases} \text{是} \to \text{research-first 前置強制} \\ \text{否} \to \text{標記工程創新，補設計反饋弧} \end{cases}$$

### Step 2：write（寫碼）
$$\text{範疇} = \text{單一產物（Code/Files/Data/State 單位）之生成行為，未涉組裝}\quad(\text{ISO 12207 §2.4 Implementation Process：依設計實現指定系統元素})$$

$$\text{高內聚低耦合} = \text{module 責任單一（cohesion↑）} \wedge \text{module 間知曉最小化（coupling↓）}\quad\text{（繼承自設計格之判準延續，非本格新增橫切列）}$$

### Step 3：self-check（自查）
$$\text{Q2 判斷}: \text{驗證成本 vs 返工成本？} \to \begin{cases} \text{驗證低成本} \to \text{TDD-lite 循環優先} \\ \text{驗證高成本（如嵌入式燒錄）} \to \text{self-check 加重，減少 integration-ready 前迭代次數} \end{cases}$$

$$\text{與驗證階段之別}: \text{self-check 屬 unit testing（Construction 範疇），非} \sigma(\text{驗證},c)\;\text{之 design-tests→execute→coverage→judge 完整骨架}$$

### Step 4：integration-ready（整合就緒判定）
$$\text{終點狀態標記} = \text{單一產物通過 self-check，可被組裝而不需回頭修改契約}\quad\text{（非組裝動作本身，越界即轉移至整合格）}$$

### ToolChoice 判斷樹
$$\text{Tool}(X) = \begin{cases}
\text{既有模式可查} & \to \text{research-first 前置強制，套用已知模式} \\
\text{無既有模式} & \to \text{標記工程創新，回饋弧接設計格} \\
\text{驗證低成本} & \to \text{TDD-lite 紅綠燈循環優先} \\
\text{驗證高成本（嵌入式/高安全攸關）} & \to \text{self-check 加重，前置靜態規則} \\
\text{automation 目標: 手動} & \to \text{人工逐行寫碼+人工 review} \\
\text{automation 目標: 輔助} & \to \text{AI 生成候選+human-gate 顯式保留於 self-check} \\
\text{automation 目標: 自動化} & \to \text{AI 生成+自動化測試/lint gate，通過即 integration-ready} \\
\text{automation 目標: 自主} & \to \text{AI 自迭代閉環至 integration-ready，人僅例外介入}
\end{cases}$$

$$\text{組合律}: \text{SWEBOK 五原則}(\text{恆定判準}) \circ \text{TDD-lite}(\text{節奏}) \circ \text{AI-Maturity}(\text{automation 標定}) \to \text{三者正交疊加，非互斥擇一}$$

$$\text{ToolRef（StrongRef·MUST）}: \text{ToolChoice 決定後、執行前 MUST Read 對應 model ref}$$

$$\begin{cases}
F_1\;\text{SWEBOK Construction（恆定判準）} & \to \texttt{Read(.claude/skills/agent-role-ss-implement/references/ss-implement-model-swebok-construction.md)} \\
F_2\;\text{TDD-lite/高內聚低耦合（節奏）} & \to \texttt{Read(.claude/skills/agent-role-ss-implement/references/ss-implement-model-tdd-cohesion.md)} \\
F_3\;\text{AI-Assisted Coding Maturity（automation 標定）} & \to \texttt{Read(.claude/skills/agent-role-ss-implement/references/ss-implement-model-ai-assisted-coding.md)} \\
\text{組合} & \to \text{依 DataFlow 序 Read 以上三份}
\end{cases}$$

$$\text{工具組合 DataFlow（顯式銜接，禁止僅描述序列）}: $$

$$\underbrace{F_1\text{.out}(\text{五原則判準集：Minimizing Complexity/Anticipating Change/Constructing for Verification/Reuse/Standards})}_{\text{「什麼是好碼」確立}} \xrightarrow{\text{判準} \mapsto \text{驗證節奏需求}} \underbrace{F_2\text{.in}(\text{判準集}) \to F_2\text{.out}(\text{紅綠燈循環節奏} + \text{高內聚低耦合模組切分})}_{\text{「怎麼驗證著寫」執行}} \xrightarrow{\text{寫碼行為} \mapsto \text{回饋迴圈拓撲}} \underbrace{F_3\text{.in}(\text{節奏數據}) \to F_3\text{.out}(\text{automation 成熟度定位} + \text{human-gate 密度})}_{\text{「多自動」校準}} \to \text{最終輸出格}$$

> 銜接語意：F1 的五原則是 F2 驗證節奏的**判準來源**（無 F1 則 F2 循環無「驗證什麼」依據）；F2 的紅綠燈循環是 F3 automation 定級的**節奏證據**（無 F2 則 F3 定級失去可觀測拓撲）；F3 的定位反向決定 F1/F2 的**human-gate 保留密度**（automation 低 → self-check 節點強制人工簽核）。
