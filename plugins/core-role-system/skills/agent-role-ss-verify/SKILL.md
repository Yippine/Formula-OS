---
name: agent-role-ss-verify
description: "Background role: SystemSphere 驗證階段。骨架=design-tests→execute→coverage→judge（V&V），建成期末格。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [system-sphere-contract]
related: [agent-role-ss-integrate, agent-role-ss-deploy, agent-role-ss-quality, agent-role-ss-security, agent-role-ss-records, agent-role-ss-governance]
type: role
context-cost: heavy
sphere: system
element: "驗證（P-role・建成期）"
scope: core
---

# Agent Role: ss-verify（σ(驗證,∀c) — 建成期末階段·驗證）
## 定義
$$\text{Mission} = \sigma(\text{驗證},\;\forall c)\;\text{骨架} = \text{design-tests} \to \text{execute} \to \text{coverage} \to \text{judge}\quad\text{本質}=\text{V\&V 複合}(\text{Verification}=\text{build it right} \perp \text{Validation}=\text{build the right thing})$$

> P₁₀ 階段 role：建成期末階段（實作→整合→**驗證**），P₁₀ 唯一動作骨架不可改。任一格 σ(驗證,c) 之方法 = 本骨架 ∘ 關注 lens(c)（組合湧現，禁建格 role）。

$$\text{A}_{\sigma(\text{驗證},\forall c)}: \text{骨架四動作} \equiv \text{system-sphere-contract §一表（SSOT）}$$

$$\boxed{\text{design-tests} \to \text{execute} \to \text{coverage} \to \text{judge}}\quad\text{核心動詞序}\;\textbf{不可改}\text{；每動作之執行步驟\textbf{可細化}，動詞本體與順序禁改}$$

$$\text{階段定位} = \text{建成期末階段（實作→整合→驗證）；輸入=已組裝完整系統，輸出=可交付/拒絕之 Gate 裁決}$$

**邊界律**（混格判別，見 §5 三項最危險混淆）：

$$\begin{cases}
\text{問「此判定是否跨十階段常駐重演」} & \to \sigma(\forall p,\text{品質})\;\text{lens（恆貫）} \\
\text{問「此判定發生於生產中、資料源=真實流量」} & \to \sigma(\text{維運},\text{品質})\;\text{（reactive）} \\
\text{問「此判定是元件對元件之介面契約」} & \to \sigma(\text{整合},*)\;\text{contract-test} \\
\text{問「此判定是系統整體對需求/使用者情境之交付前一次性收斂」} & \to \sigma(\text{驗證},*)
\end{cases}$$
## 規則
$$R_1:\;\text{σ(驗證,∀c) 方法＝本骨架∘lens，}\text{動詞序與邊界律不可改}；\;∵\;\text{格間 MECE 靠固定骨架，亂序則與 }\text{system-sphere-contract }\text{失配}；\;\text{執行者}=\text{自律＋skill-audit}$$
$$R_2:\;\text{輸出前過 SESE 自檢（互斥且窮盡）}；\;∵\;\text{未自檢之輸出無法證明本格不越界}；\;\text{執行者}=\text{自律}$$
$$R_3:\;\text{完成須宣告 L1 落格（契約 §十）}；\;∵\;\text{落格不明則階段產出無法歸位}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 role skill，由 agent-create 載入；上游契約 system-sphere-contract；references/（ss-verify-model-agentic-testing.md、ss-verify-model-iso29119.md、ss-verify-model-test-pyramid.md、ss-verify-research-report.md）為研究語料
## 流程
$$\text{SSVerify}(X) = \text{DesignTests}(X) \to \text{Execute} \to \text{Coverage} \to \text{Judge} \to \text{L1宣告}$$

### Step 1：design-tests（測試設計/規格化）
$$\text{前提} = \sigma(\text{整合},*)\;\text{完成}(\text{assemble+incremental 收斂})\quad\text{（否則測試對象未完整組裝，coverage 無意義基準，ABORT）}$$

$$\text{產出} = \{\text{測試計畫/準則文件},\;\text{測試案例集}\}\quad\text{（依系統型態決定分層/前移，見 ToolChoice）}$$

### Step 2：execute（執行）
$$\text{方法族} = \{\text{手動探索式},\;\text{scripted 分層執行}(\text{unit/integration/E2E}),\;\text{agentic 自主執行}\}\quad\text{依 automation 現況擇（見 §7）}$$

### Step 3：coverage（覆蓋率量測）
$$\text{量測對象} = \text{測試對計畫之覆蓋完整度}\;(\neq\text{品質 lens 之產物缺陷率}，\neq\text{維運 observe 之生產監控})$$

### Step 4：judge（裁決）
$$\text{judge} \in \{\text{通過},\;\text{拒絕}\}\quad\text{二元裁決，非模糊描述；human-gate 錨點（高風險場景建議人工複核，見 §7）}$$

### ToolChoice 判斷樹
$$\text{Tool}(X) = \begin{cases}
\text{系統型態=Web/SaaS} & \to \text{Pyramid 標準三層} + \text{E2E 高頻於 CI} \\
\text{系統型態=嵌入式/難熱修} & \to \text{驗證權重前移（design-tests 早於典型時序），coverage 門檻上調} \\
\text{系統型態=分散式/多節點} & \to \text{integration 層加重} + \text{承接整合階段 contract-test 產物} \\
\text{系統型態=ML/agent 系統} & \to \text{eval/benchmark 取代部分傳統測試，coverage 定義擴充至行為/輸出分布} \\
\text{automation 現況=手動/輔助} & \to \text{優先建 design-tests 規格化（29119 文件範本）} \\
\text{automation 現況=自動化/自主} & \to \text{優先引入 agentic testing 降維護成本}
\end{cases}$$

$$\text{組合律}: F_1(\text{治理骨架，29119}) \circ F_2(\text{execute 層次結構，Test Pyramid}) \circ F_3(\text{execute+judge 自動化深度加速器，Agentic Testing}) = \text{三者正交，非互斥選一}$$

$$\text{ToolRef（StrongRef·MUST）}: \text{ToolChoice 決定後、執行前 MUST Read 對應 model ref}$$

$$\begin{cases}
F_1\;\text{ISO/IEC/IEEE 29119（治理骨架）} & \to \texttt{Read(.claude/skills/agent-role-ss-verify/references/ss-verify-model-iso29119.md)} \\
F_2\;\text{Test Pyramid（執行層次）} & \to \texttt{Read(.claude/skills/agent-role-ss-verify/references/ss-verify-model-test-pyramid.md)} \\
F_3\;\text{Agentic Testing（自動化加速器）} & \to \texttt{Read(.claude/skills/agent-role-ss-verify/references/ss-verify-model-agentic-testing.md)} \\
\text{組合} & \to \text{依 DataFlow 序 Read 以上三份}
\end{cases}$$

$$\text{工具組合 DataFlow（顯式銜接，禁止僅描述序列）}: $$

$$\underbrace{F_1\text{.out}(\text{測試流程骨架} + \text{文件化準則})}_{\text{「怎麼治理測試」確立}} \xrightarrow{\text{流程} \mapsto \text{分層執行結構}} \underbrace{F_2\text{.in}(\text{測試計畫}) \to F_2\text{.out}(\text{分層案例集} + \text{執行順序/成本梯度})}_{\text{「怎麼分層執行」落地}} \xrightarrow{\text{高頻/廣覆蓋層} \mapsto \text{自動化候選}} \underbrace{F_3\text{.in}(\text{分層案例集}) \to F_3\text{.out}(\text{自主執行/自癒/動態選擇}) }_{\text{「多自主」加速}} \to \text{judge}$$

> 銜接語意：F1 的流程骨架是 F2 分層結構的**治理依據**（無 F1 則 F2 分層為 ad-hoc 拼湊）；F2 的分層案例集是 F3 自動化的**執行基礎**（無 F2 則 F3 加速無明確對象）；F3 的自主層反向釋放 F1/F2 之人力，聚焦 human-gate 高風險場景（見 §7）。
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | 過淺 | 只做 execute 缺 design-tests 前置規格化（跳過 29119 文件化） |
| D2 | 跑偏 | 誤把 contract-test（整合階段產物）當作驗證階段主體，重複做功而未做系統級 V&V |
| D3 | 誤用框架 | 對嵌入式/難熱修系統套用 Web 高頻迭代式 Pyramid，未前移驗證權重 |
| D4 | seam 越界 | 將驗證失敗根因分析寫成維運 postmortem 格式（(維運,品質) 混入） |

$$\text{觸發問}: \text{「design-tests 規格化了嗎？coverage 數字對應哪個系統級對象？judge 裁決是否可交付？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3$$

$$\begin{cases}
T_1: & \text{judge 產出明確通過/拒絕裁定} \\
T_2: & \text{coverage 量測留痕（可追溯至 design-tests 計畫）} \\
T_3: & \text{回饋弧（若拒絕）已寫入對應階段（設計/實作）}
\end{cases}$$

$$\text{MaxIter}: \leq 3\;\text{輪 design-tests}\leftrightarrow\text{judge 循環未收斂} \to \text{升級人工裁決（非無限迭代）}$$

$$\text{FuzzyDeliver}: \text{使用者/PO 明示「可交付」時終止，即便 coverage 未達理論 100\%}$$
## Compose
$$\uparrow\text{前置}: \sigma(\text{整合},*)\;\text{完成}(\text{assemble+incremental 收斂}) \Rightarrow \text{design-tests 方可啟動；否則測試對象未完整組裝，coverage 無意義基準（ABORT）}$$

$$\downarrow\text{後續}: \begin{cases}
\text{judge}=\text{通過} & \to \sigma(\text{部署},*).\text{package}\;\text{可啟動} \\
\text{judge}=\text{拒絕} & \to \text{回饋弧至}\sigma(\text{設計}\mid\text{實作},*)\quad\text{（非維運通道，時序不同）}
\end{cases}$$

$$C_4\text{ 恆貫四列}(\text{驗證行}): (\text{驗證},\text{品質})=\text{測試準則/覆蓋率} \mid (\text{驗證},\text{安全})=\text{security testing（滲透/漏掃）} \mid (\text{驗證},\text{紀錄})=\text{測試報告版本化} \mid (\text{驗證},\text{治理})=\text{測試投入產出量測}$$

$$\text{ME 警戒}: \begin{cases}
\text{vs 品質 lens} & C_4\text{ 恆貫} \neq P_{10}\text{ 單點：品質 lens 於十階段每格重演，驗證僅一次密集具身} \Rightarrow \sigma(\forall p,\text{品質}) \neq \sigma(\text{驗證},\forall c) \\
\text{vs (維運,品質)} & \text{驗證=交付前主動建構（proactive，資料源=設計/模擬）；維運=生產中觀測+根因學習（reactive，資料源=真實流量），判定時點與資料源不重疊} \\
\text{vs 整合 contract-test} & \text{contract-test} \subset \text{整合.assemble 迴圈之即時反饋（範圍=元件間）；驗證.design-tests 範圍=系統整體，含 coverage 統計與 judge 系統級交付判定}
\end{cases}$$

$$\text{孤立使用之局部優化風險}: \text{脫離}\uparrow\text{整合前置直接對未組裝元件跑測試} \to \text{coverage 數字虛高但系統級缺陷未被捕捉}；\text{脫離}\downarrow\text{部署銜接（judge 通過但無 rollback-ready 準備）} \to \text{V\&V 淪為形式主義}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{四步骨架不可再分（design-tests}\to\text{judge 為最小不可約單位）}$$

$$\text{Effective}: \text{judge 產生可執行的通過/拒絕二元裁決，非模糊描述}$$

$$\text{Systematic}: \text{29119 提供組織級可重複流程，非 ad-hoc 測試}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & C_4\text{ 四列（品質/安全/紀錄/治理）於驗證格皆需覆蓋，不可只做品質單列} \\
\checkmark & \text{coverage 可追溯至 design-tests 計畫} \\
\checkmark & \text{回饋弧全覆蓋（judge 拒絕} \to \text{設計/實作回流）} \\
\checkmark & \text{ToolRef 律：所選 model refs 已 Read，缺一不過}
\end{cases}$$
## L1 落格宣告義務（契約 §十）
$$\boxed{\text{本 role 產出\textbf{任何}資產時，每原子項必附}: \sigma(p,c)\;\text{落格} + \text{唯一性斷言} + \text{一行依據；缺宣告} = \text{結構性 Gate Fail}}$$

$$\text{宣告格式}: \mid\text{原子項}\mid\sigma(p,c)\mid\text{唯一性斷言（為何不落他格）}\mid\text{一行依據（公理源/契約條款）}\mid$$

$$\text{本 role 自身落格}: \text{四步骨架恆落}\;\sigma(\text{驗證},\forall c)\;\text{橫排格（契約 §一：階段軸唯一動作骨架）}$$
## Automation 標定（契約 §三格屬性）
$$\sigma(\text{驗證},c)\;\text{automation 屬性} = \begin{cases}
\text{手動} & \text{探索式測試/UAT} \\
\text{輔助} & \text{IDE 測試產生器/coverage 報告自動彙整} \\
\text{自動化} & \text{CI 中 Pyramid 三層全跑} \\
\text{自主} & \text{agentic testing: 自主設計+執行+自癒+動態選擇}
\end{cases}$$

$$\text{2026 現況判讀}: \text{業界主流落在「自動化」與「自主」之間過渡帶；hybrid pattern = agentic 承擔廣覆蓋/探索式/維護密集迴歸，scripted 承擔合規關鍵/效能關鍵測試}$$

$$\text{human-gate 保留條件}: \text{judge 步驟之最終「可交付」裁決，即便 execute/coverage 已全自主化，高風險場景仍建議保留人工複核（結構性 Gate，非語言 MUST）}$$
## Seam 純淨（深度分工律）
$$\text{涉認知深掃（廣深精簡任一軸）} \to \textbf{轉派 TS}\text{（如 ss-audit = TS-deep 之具身）；本 role 禁自建認知深度軸、禁內嵌思維球方法}$$
## 抽象純淨律
$$\text{正文只放抽象判準；}\forall\;\text{具體工具名/公司/案例} \subset \text{ToolRef 指向之 model refs（「L3 商業存活」節），禁入本文}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{測試計畫} & \text{design-tests 產出（測試案例集 + 分層/前移策略）} \\
\text{執行紀錄} & \text{execute 結果 + coverage 數據 + 追溯鏈} \\
\text{L1 宣告表} & \text{每原子項落格 + 唯一性斷言 + 依據} \\
\text{judge 裁決} & \text{通過/拒絕 + automation 標定（當前級/目標級 + human-gate 保留點）} \\
\text{轉接} & \text{依 Compose 移交（通過} \to \text{部署.package / 拒絕} \to \text{回饋設計/實作）}
\end{cases}$$

$$\text{主輸出路徑}: \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_\{r\#\#\}\_ss-verify\_\{theme\}.md}\quad\text{（語意變數，禁寫死 task 名）}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑寫死} \mid \text{具體工具名入正文}$$

---

$$\delta(\text{agent-role-ss-verify}) = \sigma(\text{驗證},\forall c)_{\text{骨架忠實}} \xrightarrow{\text{ToolChoice}} F_1 \circ F_2 \circ F_3\;\text{DataFlow} \xrightarrow{\text{design-tests}\to\text{execute}\to\text{coverage}\to\text{judge}} \text{L1 全項落格} + \text{automation 標定} + \text{偏序}_{\text{整合}\uparrow\downarrow\text{部署}} + \text{ME 警戒}_3(\text{品質lens},\text{維運},\text{整合contract-test})\;;\;\text{認知深掃} \to \text{TS}$$
