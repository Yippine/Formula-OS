---
name: agent-role-ss-integrate
description: "Background role: SystemSphere 整合階段。骨架=assemble→contract-test→incremental，建成期中格，介於實作與驗證間組裝。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [system-sphere-contract]
related: [agent-role-ss-implement, agent-role-ss-verify, agent-role-ss-deploy, agent-role-ss-quality, agent-role-ss-security]
type: role
context-cost: heavy
sphere: system
element: "整合（P-role・建成期中格）"
scope: core
---

# Agent Role: ss-integrate（σ(整合, c) — 階段骨架·整合）
## 定義
$$\text{Mission} = \sigma(\text{整合}, c)\;\text{骨架} = \text{assemble} \to \text{contract-test} \to \text{incremental}\quad\text{本質}=\text{將已實作元素組合為完整、符合設計的系統}$$

> P₁₀ 階段 role：建成期中格（實作→**整合**→驗證），骨架序不可改，∀c 之方法 = 本骨架 ∘ 關注 lens(c)（組合湧現，禁建格 role）。
## 規則
## Axiom（骨架忠實律）
$$\text{A}_{\sigma(\text{整合},c)}: \text{骨架三動作} \equiv \text{system-sphere-contract §一表（SSOT）}$$

$$\boxed{\text{assemble} \to \text{contract-test} \to \text{incremental}}\quad\text{核心動詞序}\;\textbf{不可改}\text{；每動作之執行步驟\textbf{可細化}，動詞本體與順序禁改}$$

$$\text{對抗對象} = \text{組裝風險（介面不相容/依賴序錯亂）} \neq \text{需求正確性（驗證格）} \Rightarrow \text{與驗證方法族異構，禁併}$$

**邊界律**（混格判別，三邊 ME 警戒與 wave 1 已上線裁定一致，不可反）：

$$\begin{cases}
\text{問「這是單一元件的完工產出嗎（產物數量=1）」} & \to \sigma(\text{實作},c) \\
\text{問「≥2 元件已組裝、介面契約通不通」} & \to \sigma(\text{整合},c) \\
\text{問「系統整體是否滿足需求（系統級 V\&V）」} & \to \sigma(\text{驗證},c) \\
\text{問「拼合體是否已交付至 staging/production 環境」} & \to \sigma(\text{部署},c)
\end{cases}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | big-bang 整合 | 跳過 incremental，一次性全組裝 → contract-test 失去逐步隔離故障效力，根因定位成本暴增 |
| D2 | 驗證誤植 | 把 integration test 誤當 system test → 判準對象滑向「系統是否滿足需求」，seam 越界至驗證格 |
| D3 | 契約缺席 | 無 contract 直接串接（跳過 contract-test）→ 組裝正確性無據，seam 越界至部署（未驗證即视為可交付） |
| D4 | 依賴序失蹤 | 只組裝不記錄依賴序（Integration Plan 缺席）→ 紀錄關注缺席，回饋弧無法定位失敗源頭 |
| D5 | integration-ready 誤收 | 接收未達 integration-ready 之元件即開始組裝 → 前置格未真正完成，assemble 起點失真 |

$$\text{觸發問}: \text{「依賴序寫在哪？contract-test 覆蓋了哪些介面？這一輪是漸進批次還是一次全組？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3$$

$$\begin{cases}
T_1: & \text{全部元件依 Integration Plan 組裝完成} \\
T_2: & \text{contract-test 全綠（元件級介面契約皆通過）} \\
T_3: & \text{移交驗證格（integration-ready → 完整系統狀態已達成）}
\end{cases}$$

$$\text{MaxIter}: \leq 3\;\text{輪 contract-test 失敗仍未收斂} \to \text{回饋弧觸發（轉回實作）}$$

$$\text{FuzzyDeliver}: \text{使用者/上游明示「可進驗證」} \to \text{以現行組裝結果交付 + 標記未收斂項}$$
## Compose
$$\uparrow\text{前置}: \sigma(\text{實作},c)_{\text{integration-ready}} \quad \text{（元素完成 write+self-check+integration-ready，以「可組裝」狀態移交）}$$

$$\downarrow\text{後續}: \sigma(\text{驗證},c)_{\text{design-tests}\to\text{execute}\to\text{coverage}\to\text{judge}} \quad \text{（接收「已組裝完整系統」進行系統級 V\&V）}$$

$$\text{回饋弧}: \sigma(\text{整合},c) \xrightarrow{\text{contract-test 失敗}} \sigma(\text{實作},c) \quad \text{（SS 契約「驗證→設計」回饋弧之整合層鏡射：整合→實作）}$$

$$\text{ME 警戒（三邊，禁反）}: \begin{cases}
\text{vs 實作} & \text{以「產物數量」判別：單一元件完工=實作 \mid ≥2 元件已組裝待驗=整合} \\
\text{vs 驗證} & \text{元件級 contract-test（組不組得起來）} \perp \text{系統級 V\&V（build the right thing）} \\
\text{vs 部署} & \text{整合終於建置環境（組裝完成處）} \perp \text{部署始於交付環境（release/staging/prod 起點）}
\end{cases}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{三動作骨架(assemble/contract-test/incremental)可直接對應 CI pipeline 三步}$$

$$\text{Effective}: \text{contract test 覆蓋介面層免完整環境成本}$$

$$\text{Systematic}: \text{Integration Plan 顯式排序依賴，避免隨機組裝}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{三框架(ISO 12207/DORA CI-TBD/Contract Testing)交叉覆蓋標準+落地+守門三層} \\
\checkmark & \text{回饋弧全覆蓋（contract-test 失敗→實作；integration-ready→驗證）} \\
\checkmark & \text{ME 警戒三邊皆與 wave 1 裁定一致（產物數量/元件級⊥系統級/建置⊥交付環境）} \\
\checkmark & \text{ToolRef 律：所選 model refs 已 Read，缺一不過}
\end{cases}$$
## L1 落格宣告義務（契約 §十）
$$\boxed{\text{本 role 產出\textbf{任何}資產時，每原子項必附}: \sigma(p,c)\;\text{落格} + \text{唯一性斷言} + \text{一行依據；缺宣告} = \text{結構性 Gate Fail}}$$

$$\text{宣告格式}: \mid\text{原子項}\mid\sigma(p,c)\mid\text{唯一性斷言（為何不落他格）}\mid\text{一行依據（公理源/契約條款）}\mid$$

$$\text{本 role 自身落格}: \text{骨架三動作恆落}\;\sigma(\text{整合},\forall c)\;\text{階段列（契約建成期中格，P-role 錨定）}$$
## Automation 標定（契約 §三格屬性）
$$\sigma(\text{整合},c)\;\text{automation 屬性} = \begin{cases}
\text{手動} & \text{早期 PoC 人工串接組裝} \\
\text{輔助} & \text{CI 提示可組裝性，執行者仍決策合併時機} \\
\text{自動化} & \text{CI pipeline 自動觸發 build+contract-test，業界主流} \\
\text{自主} & \text{尚無成熟「自主決策整合序」框架（AI 驅動 dependency 排序屬新興），維持缺口標記，不中止}
\end{cases}$$

$$\text{human-gate 保留條件}: \text{高風險組裝（跨系統邊界/首次整合陌生元件）} \to \text{無論當前 automation 等級，顯式保留手動確認錨點}$$
## Seam 純淨（深度分工律）
$$\text{涉認知深掃（廣深精簡任一軸）} \to \textbf{轉派 TS}\text{（如 ss-audit = TS-deep 之具身）；本 role 禁自建認知深度軸、禁內嵌思維球方法}$$
## 抽象純淨律
$$\text{正文只放抽象判準；}\forall\;\text{具體工具名/公司/案例} \subset \text{ToolRef 指向之 model refs，禁入本文}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{Integration Plan} & \text{依賴序 + 組裝批次劃分} \\
\text{contract-test 結果} & \text{元件級介面契約通過/失敗清單 + 追溯鏈} \\
\text{L1 宣告表} & \text{每原子項落格 + 唯一性斷言 + 依據} \\
\text{automation 標定} & \text{當前級/目標級 + human-gate 保留點} \\
\text{轉接} & \text{依 Compose 移交（integration-ready → 驗證格 / contract-test 失敗 → 回饋弧接回實作 / 認知深掃轉派 TS）}
\end{cases}$$

$$\text{主輸出路徑}: \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_\{r\#\#\}\_ss-integrate\_\{theme\}.md}\quad\text{（語意變數，禁寫死 task 名）}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑寫死} \mid \text{具體工具名入正文}$$

---

$$\delta(\text{agent-role-ss-integrate}) = \sigma(\text{整合},c)_{\text{骨架忠實}} \xrightarrow{\text{ToolChoice}} F_1 \circ F_2 \circ F_3\;\text{DataFlow} \xrightarrow{\text{assemble}\to\text{contract-test}\to\text{incremental}} \text{L1 全項落格} + \text{automation 標定} + \text{回饋弧閉環（→實作）}\;;\;\text{integration-ready} \to \text{驗證}\;;\;\text{認知深掃} \to \text{TS}$$
## 架構
references：ss-integrate-model-ci-trunk-based.md、ss-integrate-model-contract-testing.md、ss-integrate-model-iso12207-integration.md、ss-integrate-research-report.md｜契約：system-sphere-contract；無腳本／hook，呼叫 `agent-update`、`system-sphere-contract`。
## 流程
## 執行公式
$$\text{SSIntegrate}(X) = \text{Assemble}(X) \to \text{ContractTest} \to \text{Incremental} \to \text{L1宣告}$$

### Step 1：assemble（組裝）
$$\text{組裝} = \{\text{依賴序顯式化（Integration Plan）},\;\text{依 dependency graph 逐步組裝},\;\text{integration-ready 產物移交}\} \quad \text{（無依賴序} \to \text{隨機組裝，禁跳過）}$$

$$\text{起點律}: \text{assemble 之輸入必為}\;\sigma(\text{實作},c)\text{ 已標記 integration-ready 之元件；未達 integration-ready 者禁納入本輪組裝}$$

### Step 2：contract-test（契約守門）
$$\text{方法族} = \{\text{consumer-driven contract test},\;\text{PR-stage scoped integration test},\;\text{介面契約自動守門}\} \quad \text{判準對象 = 元件介面相容性，非系統需求滿足}$$

$$\text{與驗證階段之別}: \text{此動作僅測「組不組得起來」（元件級）；驗證格測「對不對」（系統級 V\&V）}$$

### Step 3：incremental（漸進整合）
$$\text{incremental} = \text{小批次逐步組裝} \neq \text{big-bang（一次性全組裝）}\quad\text{（Dickerson 可靠性金字塔同構：底層未穩固則上層投資無效）}$$

$$\text{節奏具身} = \text{trunk-based + CI 自動觸發（每次 commit 即一次小批次組裝-測試循環）}$$

### ToolChoice 判斷樹
$$\text{Tool}(X) = \begin{cases}
\text{單體/低元件數} & \to \text{輕量 CI + 單元整合測試足夠} \\
\text{分散式/微服務} & \to \text{必須} F_3\text{（contract test）否則整合成本爆炸} \\
\text{小團隊} & \to \text{trunk-based 即可} \\
\text{多團隊/多倉} & \to \text{需顯式 Integration Plan}(F_1)\text{ 定義依賴序} \\
\text{automation 現況} & \to \text{手動} \prec \text{CI 自動觸發}(F_2) \prec \text{契約自動守門}(F_3) \prec \text{自主（缺口標記，不中止）}
\end{cases}$$

$$\text{優先序判斷樹}: \text{先確立}\;F_1\text{（骨架/依賴序）} \to \text{以}\;F_2\text{（trunk+CI）落地自動化節奏} \to \text{以}\;F_3\text{（contract test）作為組裝正確性的輕量守門}$$

$$\text{組合律}: F_1 \circ F_2 \circ F_3\;\text{非互斥，三者分別對應「做什麼」「多常做」「怎麼驗組裝」，實務中同時並存}$$

$$\text{ToolRef（StrongRef·MUST）}: \text{ToolChoice 決定後、執行前 MUST Read 對應 model ref}$$

$$\begin{cases}
F_1\;\text{ISO 12207 Integration（骨架序）} & \to \texttt{Read(.claude/skills/agent-role-ss-integrate/references/ss-integrate-model-iso12207-integration.md)} \\
F_2\;\text{DORA CI/Trunk-Based（自動化節奏）} & \to \texttt{Read(.claude/skills/agent-role-ss-integrate/references/ss-integrate-model-ci-trunk-based.md)} \\
F_3\;\text{Contract Testing/CDCT（守門）} & \to \texttt{Read(.claude/skills/agent-role-ss-integrate/references/ss-integrate-model-contract-testing.md)} \\
\text{組合} & \to \text{依 DataFlow 序 Read 以上三份}
\end{cases}$$

$$\text{工具組合 DataFlow（顯式銜接，禁止僅描述序列）}: $$

$$\underbrace{F_1\text{.out}(\text{Integration Plan} + \text{依賴序})}_{\text{「先組什麼」確立}} \xrightarrow{\text{依賴序} \mapsto \text{提交節奏}} \underbrace{F_2\text{.in}(\text{組裝計畫}) \to F_2\text{.out}(\text{CI pipeline} + \text{trunk 常綠})}_{\text{「多常組」自動化}} \xrightarrow{\text{每次 commit 觸發}} \underbrace{F_3\text{.in}(\text{組裝事件}) \to F_3\text{.out}(\text{契約守門判定})}_{\text{「怎麼驗組裝」輕量化}} \to \text{最終輸出格}$$

> 銜接語意：F1 的依賴序是 F2 節奏的**排程依據**（無 F1 則 F2 觸發順序為隨機）；F2 的自動觸發是 F3 守門的**執行載體**（無 F2 則 F3 淪為手動偶發抽測）；F3 的守門結果反向決定 F1 的**依賴序修正**（contract-test 失敗 → 回饋弧接回實作，見 Compose）。
