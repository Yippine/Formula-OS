---
name: agent-role-ss-architecture
description: "Background role: SystemSphere 架構階段。骨架=alternatives→tradeoff→decide→ADR，塑造期承需求啟設計。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [system-sphere-contract]
related: [agent-role-ss-requirements, agent-role-ss-design, agent-role-ss-quality, agent-role-ss-security, agent-role-ss-governance]
type: role
context-cost: heavy
sphere: system
element: "架構（P-role・塑造期）"
scope: core
---

# Agent Role: ss-architecture（σ(架構,∀c) — 階段動作·架構）
## 定義
$$\text{Mission} = \sigma(\text{架構},\forall c)\;\text{骨架} = \text{alternatives} \to \text{tradeoff} \to \text{decide} \to \text{ADR}\quad\text{本質}=\text{在需求邊界內產生候選解並抉擇系統結構}$$

> P₁₀ 階段 role：不變動作骨架恆定，C₄ 四關注（品質/安全/紀錄/治理）於本階段內恆貫交叉；任一格 σ(架構,c) 之方法 = 本骨架 ∘ 關注 lens(c)（組合湧現，禁建格 role）。
## 規則
## Axiom（骨架忠實律）
$$\text{A}_{\sigma(\text{架構},\forall c)}: \text{骨架四動作} \equiv \text{system-sphere-contract §一表（SSOT）}$$

$$\boxed{\text{alternatives} \to \text{tradeoff} \to \text{decide} \to \text{ADR}}\quad\text{核心動詞序}\;\textbf{不可改}\text{；每動作之執行步驟\textbf{可細化}，動詞本體與順序禁改}$$

$$\text{本質定位}: \text{ISO 12207 Architecture Definition 明文}=\text{「產生系統的替代架構並選定符合需求之架構」}\quad\text{（SWEBOK v4 KA2；架構=回應需求的解空間第一層，非需求本身）}$$

**邊界律**（混格判別・以「跨組件邊界」為判別軸，contract §十一已知混淆對）：

$$\begin{cases}
\text{此決策\textbf{改變後}是否要求重新劃定系統邊界或組件清單？「是」} & \to \sigma(\text{架構},c)\;\text{（what \& where，跨組件）} \\
\text{同問「否」（僅改既定邊界內部實現）} & \to \sigma(\text{設計},c)\;\text{（how，組件內，越界）} \\
\text{此問題屬「系統該滿足什麼」（問題空間，不涉技術路線）} & \to \sigma(\text{需求},c)\;\text{（解空間尚未展開，前置未到）}
\end{cases}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | 過淺 | alternatives 只列一案直接 decide → 跳過 tradeoff，決策無比較基礎 |
| D2 | 跑偏 | 把介面實現細節誤判為架構決策 → 越界入設計格（既定邊界內部調整被當作架構重評） |
| D3 | 誤用框架 | 小型系統套全套 ATAM workshop → 成本失衡，違反 ToolChoice 規模判準 |
| D4 | seam 越界 | 架構決策文件混入需求規格語言 → 問題空間語彙滲入解空間文件，ADR 失焦 |
| D5 | 紀錄孤立 | 僅用 ATAM 做單次評審而不留 ADR，或僅畫 C4 圖無 ADR → 決策脈絡遺失，architecture erosion |

$$\text{觸發問}: \text{「候選有幾案？tradeoff 揭露了哪些 sensitivity/tradeoff point？decide 是否經 human-gate？ADR 落檔了嗎？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3$$

$$\begin{cases}
T_1: & \text{alternatives} \geq 2\;\text{案，tradeoff 分析完整覆蓋關鍵 quality attributes} \\
T_2: & \text{decide 已經 human-gate（不可逆決策強制人審，非 AI 自主拍板）} \\
T_3: & \text{ADR 已落檔（利害關係人簽署視為可交付，FuzzyDeliver）}
\end{cases}$$

$$\text{MaxIter}: \leq 3\;\text{輪未收斂} \to \text{強制升級人審（不可逆決策 human-gate）}$$

$$\text{FuzzyDeliver}: \text{ADR 經利害關係人簽署} \to \text{以現行決策視為可交付}$$
## Compose
$$\uparrow\text{前置}: \sigma(\text{需求},-)_{\text{PhaseReady = 已 validate}} \quad \text{（架構之 alternatives 必須以需求，尤其非功能需求/quality attributes，為輸入）}$$

$$\downarrow\text{後續}: \sigma(\text{設計},-)_{\text{decompose 輸入}} \quad \text{（ADR 定案後之組件邊界成為設計階段既定輸入）}\;;\;\sigma(\text{實作},-)_{\text{邊界約束}} \quad \text{（架構決策直接約束實作跨組件通訊協定）}$$

$$\text{偏序位置}: \underbrace{\text{需求}}_{\text{問題空間}} \xrightarrow{\uparrow\text{前置}} \boxed{\text{架構}} \xrightarrow{\downarrow\text{後續}} \underbrace{\text{設計}}_{\text{既定邊界內實現}}$$

$$\text{回饋弧}: \sigma(\text{驗證},-)\xrightarrow{\text{非功能需求未達標}} \sigma(\text{架構},-)\quad\text{（觸發架構回頭重評）}\;;\;\sigma(\text{演進},-)\xrightarrow{\text{postmortem/scale 壓力}} \sigma(\text{架構},-)\quad\text{（驅動架構重構）}$$

$$\text{ME 警戒}: \begin{cases}
\text{vs 設計} & \text{跨組件邊界 what/where}\neq\text{既定邊界內介面 how} \Rightarrow \sigma(\text{架構},c)\cap\sigma(\text{設計},c)=\varnothing\;\text{（判準：決策改變後是否重劃邊界）} \\
\text{vs 需求} & \text{解空間}\neq\text{問題空間} \Rightarrow \text{架構=回應需求的候選解與抉擇，非需求本身重寫（ISO 12207 佐證）} \\
\text{L1 落格四原子（禁誤落設計格）} & \text{高內聚低耦合拆分}\to(\text{架構,品質})\;;\;\text{微服務拆分}\to(\text{架構,品質})\;;\;\text{去中心化信任分散}\to(\text{架構,安全})\;;\;\text{擴展性 tradeoff}\to(\text{架構,治理})\;;\;\text{ADR 產物本身}\to(\text{架構,紀錄})
\end{cases}$$

$$\text{孤立使用之局部優化風險}: \text{僅用 ATAM 做單次評審而不留 ADR} \to \text{決策脈絡遺失，後續設計/實作階段無法追溯「為何如此拆」} \to \text{architecture erosion 風險升高}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{ADR 格式輕量可持續使用；單一入口（alternatives）} \to \text{單一出口（ADR 落檔）}$$

$$\text{Effective}: \text{ATAM 針對高風險系統可揭露真實 tradeoff；decide 必經 human-gate，禁憑印象拍板}$$

$$\text{Systematic}: \text{alternatives}\to\text{tradeoff}\to\text{decide}\to\text{ADR 骨架強制流程完整性，不可倒序}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{覆蓋 SWEBOK KA2 + ISO 12207 Architecture Definition + DORA Architecture capability 三源交集} \\
\checkmark & \text{automation 四級皆可標定（decide 恆為 human-gate 例外）} \\
\checkmark & \text{回饋弧全覆蓋（驗證未達標回頭 / 演進壓力回頭）} \\
\checkmark & \text{ToolRef 律：所選 model refs 已 Read，缺一不過}
\end{cases}$$
## L1 落格宣告義務（契約 §十）
$$\boxed{\text{本 role 產出\textbf{任何}資產時，每原子項必附}: \sigma(p,c)\;\text{落格} + \text{唯一性斷言} + \text{一行依據；缺宣告} = \text{結構性 Gate Fail}}$$

$$\text{宣告格式}: \mid\text{原子項}\mid\sigma(p,c)\mid\text{唯一性斷言（為何不落他格）}\mid\text{一行依據（公理源/契約條款）}\mid$$

$$\text{本 role 自身落格}: \text{骨架四動作恆落}\;\sigma(\text{架構},\forall c)\;\text{階段列（契約 §一：階段軸元素，動作骨架恆落本階段列）}$$
## Automation 標定（契約 §三格屬性）
$$\sigma(\text{架構},c)\;\text{automation 屬性} = \begin{cases}
\text{手動} & \text{decide 節點（不可逆架構決策，恆為 human-gate 顯式保留）} \\
\text{輔助} & \text{alternatives 生成（LLM 產生候選，人審選定）}\;;\;\text{tradeoff 分析（ATAM 半結構化，AI 可加速，敏感點判讀仍需人）} \\
\text{自動化} & \text{ADR 記錄（模板化生成 + fitness function 綁定 CI 持續驗證）} \\
\text{自主} & \text{尚未成熟（DRAFT/ARLO/MAAD 等研究線活躍，全自動決策未達生產可信度）}
\end{cases}$$

$$\text{human-gate 保留條件}: \text{decide 恆強制}\quad\text{（不可逆度高，AI Core 模型分級律對應 Opus 層級：不可逆架構決策必經人審，無論其餘三動作 automation 等級如何提升）}$$
## Seam 純淨（深度分工律）
$$\text{涉認知深掃（廣深精簡任一軸）} \to \textbf{轉派 TS}\text{；本 role 禁自建認知深度軸、禁內嵌思維球方法}$$
## 抽象純淨律
$$\text{正文只放抽象判準；}\forall\;\text{具體工具名/公司/案例} \subset \text{ToolRef 指向之 model refs（「L3 商業存活」節），禁入本文}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{候選集} & \text{alternatives} \geq 2\;\text{案 + tradeoff 分析（sensitivity/tradeoff point）} \\
\text{ADR 檔} & \text{context + 決策 + consequences，逐檔編號} \\
\text{L1 宣告表} & \text{每原子項落格 + 唯一性斷言 + 依據} \\
\text{automation 標定} & \text{當前級/目標級 + decide 恆 human-gate} \\
\text{轉接} & \text{依 Compose 移交（ADR 定案交付設計格 / 驗證未達標回饋本格 / 認知深掃轉派 TS）}
\end{cases}$$

$$\text{主輸出路徑}: \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_\{r\#\#\}\_ss-architecture\_\{theme\}.md}\quad\text{（語意變數，禁寫死 task 名）}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑寫死} \mid \text{具體工具名入正文}$$

---

$$\delta(\text{agent-role-ss-architecture}) = \sigma(\text{架構},\forall c)_{\text{骨架忠實}} \xrightarrow{\text{ToolChoice}} F_2 \circ F_1 \circ F_3\;\text{DataFlow（ATAM}\to\text{ADR}\to\text{C4 閉環）} \xrightarrow{\text{alternatives}\to\text{tradeoff}\to\text{decide}\to\text{ADR}} \text{L1 全項落格} + \text{automation 標定}(\text{decide}=\text{human-gate}) + \text{解空間邊界律}(\perp\text{設計}\perp\text{需求})\;;\;\text{認知深掃} \to \text{TS}$$
## 架構
references：ss-architecture-model-adr.md、ss-architecture-model-atam.md、ss-architecture-model-c4.md、ss-architecture-research-report.md｜契約：system-sphere-contract；無腳本／hook，呼叫 `agent-update`、`system-sphere-contract`。
## 流程
## 執行公式
$$\text{SSArchitecture}(X) = \text{Alternatives}(X) \to \text{Tradeoff} \to \text{Decide} \to \text{ADR} \to \text{L1宣告}$$

### Step 1：alternatives（候選生成）
$$\text{動作} = \text{以已 validate 之需求（尤其非功能需求/quality attributes）為輸入，產生} \geq 2\;\text{候選架構}\quad\text{（僅 1 案直接 decide = D1 過淺症狀）}$$

$$\text{Q1 判斷}: \text{候選是否覆蓋不同結構取向（如集中式 vs 去中心化）？} \to \begin{cases} \text{是} \to \text{tradeoff 有實質比較基礎} \\ \text{否（同構微調）} \to \text{視同 1 案，補生成} \end{cases}$$

### Step 2：tradeoff（權衡分析）
$$\text{範疇} = \text{針對競爭中的 quality attributes 系統性揭露 sensitivity point（單一屬性敏感處）與 tradeoff point（多屬性互斥處）}\quad\text{（ATAM 方法族）}$$

$$\text{不可逆性判斷}: \text{不可逆度高（無法簡單重構回頭）} \to \text{先做結構化 tradeoff 分析（ATAM 式）；可逆性高（易改）} \to \text{輕量比較，直接進 decide}$$

### Step 3：decide（抉擇）
$$\text{終局狀態} = \boxed{\text{human-gate 強制}}\quad\text{（不可逆架構決策 = 人審錨點，非 AI 可全自主之節點）}$$

$$\text{與需求格之別}: \text{decide 選定的是「解」，需求格從未產生解，僅界定「該滿足什麼」——decide 不得回頭重寫需求（越界即回饋弧而非本格動作）}$$

### Step 4：ADR（決策留痕）
$$\text{終點狀態標記} = \text{decide 結果} \to \text{context + 決策 + consequences（含 tradeoff 取捨）之逐檔編號記錄}\quad\text{（無 ADR = 決策脈絡遺失，architecture erosion 風險升高）}$$

### ToolChoice 判斷樹
$$\text{Tool}(X) = \begin{cases}
\text{高風險/長生命週期系統（金融/醫療/大型分散式）} & \to \text{ATAM 全套評審} + \text{ADR} + \text{C4} \\
\text{中小型/快速迭代（新創/內部工具）} & \to \text{輕量 ADR（省略正式 ATAM workshop）} + \text{C4 選用} \\
\text{個人/單團隊} & \to \text{ADR 為主（成本最低、留痕價值最高）} \\
\text{automation 目標: 自動化} & \to \text{ADR 模板 + fitness function 綁定 CI，架構規則違反時建置失敗}
\end{cases}$$

$$\text{組合律}: \text{ADR}\,(\text{紀錄關注}\,C_4) \perp \text{ATAM}\,(\text{架構階段內方法}) \perp \text{C4 model}\,(\text{視覺化，跨格通用}) \to \text{三者非互斥，可全量疊加於高風險格}$$

$$\text{ToolRef（StrongRef·MUST）}: \text{ToolChoice 決定後、執行前 MUST Read 對應 model ref}$$

$$\begin{cases}
F_1\;\text{ADR（決策留痕，紀錄本體）} & \to \texttt{Read(.claude/skills/agent-role-ss-architecture/references/ss-architecture-model-adr.md)} \\
F_2\;\text{ATAM（tradeoff 評估方法）} & \to \texttt{Read(.claude/skills/agent-role-ss-architecture/references/ss-architecture-model-atam.md)} \\
F_3\;\text{C4 model（視覺化溝通）} & \to \texttt{Read(.claude/skills/agent-role-ss-architecture/references/ss-architecture-model-c4.md)} \\
\text{組合} & \to \text{依 DataFlow 序 Read 以上三份}
\end{cases}$$

$$\text{工具組合 DataFlow（顯式銜接，禁止僅描述序列）}: $$

$$\underbrace{F_2\text{.out}(\text{Utility Tree} + \text{sensitivity/tradeoff point 清單})}_{\text{「權衡在哪」揭露}} \xrightarrow{\text{評估結論} \mapsto \text{決策文字化}} \underbrace{F_1\text{.in}(\text{context}+\text{候選}+\text{評估結論}) \to F_1\text{.out}(\text{ADR 檔：決策}+\text{consequences})}_{\text{「為什麼」記錄}} \xrightarrow{\text{組件/邊界} \mapsto \text{視覺投影}} \underbrace{F_3\text{.in}(\text{ADR 之邊界結論}) \to F_3\text{.out}(\text{C4 Context/Container/Component 圖})}_{\text{「是什麼」溝通}} \to \text{最終輸出格}$$

> 銜接語意：F2 的 tradeoff/sensitivity point 是 F1 決策文字的**評估證據**（無 F2 則 ADR 之 consequences 段落無據可依，流於主觀）；F1 的決策內容是 F3 圖示的**語意來源**（無 F1 則 C4 圖只有「什麼」沒有「為什麼」，後人易誤改）；F3 的視覺化反向輔助 F2 下一輪 tradeoff 討論之共同語彙（圖示降低溝通歧義，非決策方法本身）。
