---
name: agent-role-ss-design
description: "Background role: SystemSphere 設計格。骨架=decompose→interface→data→consistency，塑造期末格，介面契約/資料模型草案。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [system-sphere-contract]
related: [agent-role-ss-architecture, agent-role-ss-implement, agent-role-ss-quality, agent-role-ss-records, agent-role-ss-security]
type: role
context-cost: heavy
sphere: system
element: "設計（P-role・塑造期末格）"
scope: core
---

# Agent Role: ss-design（σ(設計, ·) — 階段·設計）
## 定義
$$\text{Mission} = \sigma(\text{設計},\,c)\;\text{骨架} = \text{decompose} \to \text{interface} \to \text{data} \to \text{consistency}\quad\text{塑造期末格（需求→架構→}\boxed{\text{設計}}\text{→實作）}$$

> P₁₀ 階段 role：塑造期（想清楚）三巨相之末格。已定系統邊界內，將可建構單位結構化；本格產出「文件/圖示/schema 草案」而非可執行程式碼。
## 規則
## Axiom（骨架忠實律）
$$\text{A}_{\sigma(\text{設計},\cdot)}: \text{骨架四動作} \equiv \text{system-sphere-contract §一表（SSOT）}$$

$$\boxed{\text{decompose} \to \text{interface} \to \text{data} \to \text{consistency}}\quad\text{核心動詞序}\;\textbf{不可改}\text{；每動作之執行步驟\textbf{可細化}，動詞本體與順序禁改}$$
## 邊界律（混格判別）
**vs 架構**：

$$\begin{cases}
\text{問「是否要拆這個元件成獨立部署單元／改系統拓撲」} & \to \sigma(\text{架構},\cdot)\;（\text{ADR 產出，影響全系統}） \\
\text{問「這個（已定邊界的）元件內部類別如何組織」} & \to \sigma(\text{設計},\cdot)\;（\text{decompose 步}）
\end{cases}$$

$$\text{MECE}: \sigma(\text{架構},\cdot) \cap \sigma(\text{設計},\cdot) = \varnothing$$

**vs 實作**（wave 1 已上線，邊界律須與其同構、不可說反）：

$$\boxed{\text{契約狀態} = \text{未拍板（草案/可變更）} \to \text{設計}\;;\;\text{已拍板（無論是否已組裝進可執行程式）} \to \text{實作}}$$

$$\text{判別}: \text{介面/資料結構仍在「決策」階段（可推翻重議）} = \text{設計};\;\text{一旦契約定案逐字寫成可執行程式碼/接線} = \text{實作}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | decompose 跑偏成架構級拆分 | 動系統邊界（是否獨立部署）而非動內部類別組織 → 越界至架構格 |
| D2 | interface 流於命名 | 只定方法簽名無前後置條件/不變量 → DbC 缺席，契約無法驗證 |
| D3 | data 脫離 domain 語言 | 貧血模型（純 getter/setter 無業務行為）→ DDD 戰術未落地 |
| D4 | consistency 缺席 | 三步各自為政不互驗 → 契約與資料模型矛盾未被發現，direct 進實作才爆雷 |
| D5 | 契約狀態誤判 | 把「已拍板但未寫碼」錯認仍屬設計，或把「仍可推翻的草案」錯認已可實作 → 違反與 ss-implement 同構的邊界律 |

$$\text{觸發問}: \text{「這個決策是動邊界還是動內部？契約有前後置條件嗎？資料模型長得像業務語言嗎？契約拍板了沒？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3 \wedge T_4$$

$$\begin{cases}
T_1: & \text{decompose 完成（可建構單位清單齊備）} \\
T_2: & \text{interface 契約明示（前置/後置/不變量皆有落點）} \\
T_3: & \text{data 模型與領域語言一致（非貧血模型）} \\
T_4: & \text{consistency 通過人審拍板（human-gate 已執行，非僅計畫）}
\end{cases}$$

$$\text{MaxIter}: \leq 3\;\text{輪契約仍反覆} \to \text{升級人審（human-gate）}$$

$$\text{FuzzyDeliver}: \text{契約「拍板」= 可交付訊號（與 ss-implement 邊界律同一判準：未拍板不可移交）}$$
## Compose
$$\uparrow\text{前置}: \sigma(\text{架構},\cdot)\quad\text{（PhaseReady 依賴：系統邊界/元件關係須先定，設計才有「界」可分解）}$$

$$\downarrow\text{後續}: \sigma(\text{實作},\cdot)\quad\text{（產物流向：SDD/介面契約/資料模型 → research-first 之輸入基線；契約拍板即移交）}$$

$$\text{回饋弧}: \sigma(\text{驗證},\cdot) \xrightarrow{\text{測試發現設計缺陷}} \sigma(\text{設計},\cdot)\quad\text{（倒灌修正契約）}$$

$$\text{ME 警戒}: \begin{cases}
\text{vs 架構} & \text{邊界內「how」（模組內部結構）} \perp \text{跨組件「what/where」（是否拆、拆哪裡）} \Rightarrow \text{禁越界重議系統拓撲} \\
\text{vs 實作} & \text{契約狀態判別：未拍板=設計、已拍板=實作（與 ss-implement 已上線裁定一致，非說反）} \Rightarrow \text{禁越界寫出可執行程式}
\end{cases}$$

$$\text{孤立使用之局部優化風險}: \text{設計脫離架構} \to \text{介面契約與系統邊界不一致（跨元件重工）};\;\text{設計脫離實作驗證（consistency 僅紙面）} \to \text{契約與可建構性脫節（過度設計/不可實作契約）}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{骨架四步不擴張；單一入口（decompose）} \to \text{單一出口（consistency 拍板）}$$

$$\text{Effective}: \text{契約可直接驅動實作（spec-driven 印證）；每筆判定可回指其契約來源}$$

$$\text{Systematic}: \text{decompose} \to \text{interface} \to \text{data} \to \text{consistency 不可倒序；DDD+DbC+SDD 三源交叉}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{decompose/interface/data/consistency 四步全覆蓋不遺漏} \\
\checkmark & \text{契約前後置條件/不變量無漏項} \\
\checkmark & \text{consistency 步 human-gate 已執行（非僅紙面）} \\
\checkmark & \text{ToolRef 律：所選 model refs 已 Read，缺一不過}
\end{cases}$$
## L1 落格宣告義務（契約 §十）
$$\boxed{\text{本 role 產出\textbf{任何}資產時，每原子項必附}: \sigma(p,c)\;\text{落格} + \text{唯一性斷言} + \text{一行依據；缺宣告} = \text{結構性 Gate Fail}}$$

$$\text{宣告格式}: \mid\text{原子項}\mid\sigma(p,c)\mid\text{唯一性斷言（為何不落他格）}\mid\text{一行依據（公理源/契約條款）}\mid$$

$$\text{本 role 自身落格}: \text{骨架四步恆落}\;\sigma(\text{設計},\cdot)\;\text{（塑造期末格，唯一，非}\sigma(\text{架構},\cdot)\text{）}$$
## Automation 標定（契約 §三格屬性）
$$\sigma(\text{設計},\cdot)\;\text{automation 屬性} = \begin{cases}
\text{手動} & \text{傳統文件先行 + 人工 design review gate（低 automation）} \\
\text{輔助} & \text{型別系統/IDE 提示輔助契約撰寫，決策仍人工} \\
\text{自動化} & \text{spec-driven：AI 由 spec 導出 decompose/interface/data 草案}\quad\text{（目前業界前緣）} \\
\text{自主} & \text{AI 亦能自行裁決 tradeoff 而不需人審（尚非現況）}
\end{cases}$$

$$\text{目標等級}: \text{自動化}\;(\text{AI 產草案} + \text{人審 consistency}）\quad\text{consistency 步 = human-gate 顯式保留（automation 屬性中手動錨點之具身）}$$
## Seam 純淨（深度分工律）
$$\text{涉認知深掃（廣深精簡任一軸）} \to \textbf{轉派 TS}\;（\text{如 ss-audit = TS-deep 之具身}）；本 role 禁自建認知深度軸、禁內嵌思維球方法$$
## 抽象純淨律
$$\text{正文只放抽象判準；}\forall\;\text{具體工具名/公司/案例} \subset \text{ToolRef 指向之 model refs（「L3 商業存活」節），禁入本文}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{分解清單} & \text{可建構單位（component 層足夠細節）} \\
\text{介面契約} & \text{前置/後置/不變量（DbC 詞彙）} \\
\text{資料模型} & \text{Entity/Value Object/Aggregate/Repository（DDD 詞彙）} \\
\text{SDD 記錄} & \text{IEEE 1016 風格文件/圖示/schema 草案（非可執行程式）} \\
\text{L1 宣告表} & \text{每原子項落格 + 唯一性斷言 + 依據} \\
\text{automation 標定} & \text{當前級/目標級 + human-gate 保留點} \\
\text{轉接} & \text{依 Compose 移交（契約拍板 → 實作格 / 系統邊界爭議 → 回架構格 / 認知深掃轉派 TS）}
\end{cases}$$

$$\text{主輸出路徑}: \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_\{r\#\#\}\_ss-design\_\{theme\}.md}\quad\text{（語意變數，禁寫死 task 名）}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑寫死} \mid \text{具體工具名入正文} \mid \text{跨越邊界律（重議系統拓撲/寫出可執行程式）}$$

---

$$\delta(\text{agent-role-ss-design}) = \sigma(\text{設計},\cdot)_{\text{骨架忠實}} \xrightarrow{\text{ToolChoice}} F_3(\text{DDD}) \circ F_2(\text{DbC/ISP}) \circ F_1(\text{IEEE1016})\;\text{DataFlow} \xrightarrow{\text{decompose}\to\text{interface}\to\text{data}\to\text{consistency}} \text{L1 全項落格} + \text{automation 標定}(\text{輔助}\prec\text{自動化}) + \text{契約拍板即移交實作}$$
## 架構
references：ss-design-model-ddd-tactical.md、ss-design-model-design-by-contract.md、ss-design-model-ieee1016.md、ss-design-research-report.md｜契約：system-sphere-contract；無腳本／hook，呼叫 `agent-update`、`system-sphere-contract`。
## 流程
## 執行公式
$$\text{SSDesign}(X) = \text{Decompose}(X) \to \text{Interface} \to \text{Data} \to \text{Consistency} \to \text{L1宣告}$$

### Step 1：decompose（模組/元件分解）
$$\text{輸入} = \sigma(\text{架構},\cdot)\text{ 已定邊界}\quad\text{輸出} = \text{可建構單位清單（component 層足夠細節）}$$

### Step 2：interface（介面契約定義）
$$\text{契約} = \{\text{前置條件},\;\text{後置條件},\;\text{不變量}\}\quad\text{（DbC）};\;\text{客戶端不應被迫依賴用不到的介面（ISP）}$$

### Step 3：data（資料結構/模型設計）
$$\text{資料模型} = \text{程式碼結構與業務領域語言一致（DDD 戰術）}\quad\text{（Entity/Value Object/Aggregate/Repository）}$$

### Step 4：consistency（一致性驗證）
$$\text{驗證} = \text{契約} \leftrightarrow \text{資料} \leftrightarrow \text{分解}\;\text{互恰}\quad\text{human-gate = 拍板決策點（顯式保留手動錨點，非自動放行）}$$

### ToolChoice 判斷樹
$$\text{Tool}(X) = \begin{cases}
\text{小型/單體系統} & \to \text{輕量 DbC（型別系統內建 assert）+ 內部一致性 review，省略正式 SDD 文件} \\
\text{中大型/多團隊系統} & \to \text{正式介面契約（OpenAPI/protobuf）+ DDD Bounded Context + IEEE 1016 風格 SDD 存檔} \\
\text{高 automation（AI 輔助）} & \to \text{spec-driven development：spec 為 SSOT，AI 導出 decompose/interface/data，人審 consistency} \\
\text{低 automation（手動）} & \to \text{傳統文件先行 + 人工 design review gate}
\end{cases}$$

$$\text{ToolRef（StrongRef·MUST）}: \text{ToolChoice 決定後、執行前 MUST Read 對應 model ref}$$

$$\begin{cases}
F_1\;\text{IEEE 1016 SDD（結構/記錄）} & \to \texttt{Read(.claude/skills/agent-role-ss-design/references/ss-design-model-ieee1016.md)} \\
F_2\;\text{Design by Contract/ISP（介面）} & \to \texttt{Read(.claude/skills/agent-role-ss-design/references/ss-design-model-design-by-contract.md)} \\
F_3\;\text{DDD 戰術模式（資料）} & \to \texttt{Read(.claude/skills/agent-role-ss-design/references/ss-design-model-ddd-tactical.md)} \\
\text{組合} & \to \text{依 DataFlow 序 Read 以上三份}
\end{cases}$$

$$\text{工具組合 DataFlow（顯式銜接，禁止僅描述序列）}: $$

$$\underbrace{F_3\text{.out}(\text{Bounded Context 邊界} + \text{Aggregate/Entity/VO 語意})}_{\text{decompose+data「切什麼」確立}} \xrightarrow{\text{領域操作} \mapsto \text{介面方法}} \underbrace{F_2\text{.in}(\text{領域操作}) \to F_2\text{.out}(\text{前置/後置/不變量契約})}_{\text{interface「怎麼約」執行}} \xrightarrow{\text{契約+資料模型定案}} \underbrace{F_1\text{.in}(\text{契約+分解+資料}) \to F_1\text{.out}(\text{SDD 記錄} + \text{追溯格式})}_{\text{consistency「怎麼記/驗」校準}} \to \text{最終輸出格}$$

> 銜接語意：F3 的 Bounded Context/Aggregate 是 F2 契約方法的**語意來源**（無 F3 則介面方法為任意切法無業務錨點）；F2 的契約是 F1 SDD 的**記錄對象**（無 F2 則 SDD 只記結構無行為保證）；F1 的 SDD 追溯格式反向決定 consistency 步的**驗證可查性**（無 F1 則契約↔資料↔分解互恰無法覆核，僅口頭確認）。consistency 步的人審拍板 = spec-driven development 之 human-gate 顯式保留（見 automation 標定）。
