---
title: "P3-A ts-research：φ(T,深) time-deep 商模調研報告"
task: 260101-demo-e86493
item_id: P3-A
grid: time-deep
domain: work
tags: [thought-sphere, time-deep, research, P3]
status: published
created: 2026-05-30
type: research-report
related: [agent-role-time-deep, time-deep-model-gtd, time-deep-model-sop, time-deep-model-bpmn]
---

# P3-A Research Report：φ(T,深) time-deep 商模調研

$$
\text{P3-A} = \text{WebSearch}(4 \times Q) \to \text{ThoughtSphere(deep)} \to \begin{cases}
\text{Axiom 確認（精緻化）} \\
\text{Top 2-3 商業模型（全部 } L_3\text{）} \\
\text{工具選擇律} \\
\text{跨格 MECE 境界律} \\
\text{組合可能性 + 局部最適化風險} \\
\text{SKILL.md v2 四欄位草案}
\end{cases}
$$

---

## Step 1：AxiomConfirm

### Axiom（格子核心認知宇宙真理）

$$\text{Axiom}[\varphi(T,深)]: \text{「要達成目標，最細的步驟是什麼？」}$$

$$\varphi(T,深) = \text{目標} \xrightarrow{\text{縱向分解}} \text{Phase} \to \text{Task} \to \text{Sub-task} \to \text{Next Action（不可再切割的最小可執行單元）}$$

**命題**：任何目標皆可被分解為有序的最細操作序列；序列的完整性決定目標的可達性。

核心洞察：
- 動態手順序列（Time 域）：步驟之間存在**執行先後依賴**（A 完成後才能執行 B）
- 分解終點：找到「下一個物理可見行動（Next Physical Action）」——無法再切割且可立即執行
- 100% 覆蓋律：所有步驟之總和 = 目標完成的全部路徑；無缺漏即無死角

### 相鄰格邊界識別（最大混淆格，最多 2 個）

$$
\text{危險混淆格}_1: \varphi(T,深) \leftrightarrow \varphi(S,深)\;[\text{space-deep}]
$$

$$
\begin{cases}
\varphi(T,深) & \text{問「\textbf{如何做到}（How to do）？」→ 動態手順序列；步驟有時序依賴} \\
\varphi(S,深) & \text{問「\textbf{是由什麼構成}（Is what）？」→ 靜態結構子集；子集無執行先後} \\
\text{識別訊號}: & \text{若「子項目」之間存在「必須先做 A 才能做 B」→ T域；若子項目可任意順序 → S域}
\end{cases}
$$

$$
\text{危險混淆格}_2: \varphi(T,深) \leftrightarrow \varphi(T,精)\;[\text{time-core}]
$$

$$
\begin{cases}
\varphi(T,深) & \text{問「\textbf{最細步驟}是什麼（細粒度分解）？」→ 向前展開，輸出手順清單} \\
\varphi(T,精) & \text{問「\textbf{為什麼要做}（Telos）？」→ 向後追溯，輸出終極目的鏈} \\
\text{識別訊號}: & \text{若問題方向從「下一步是什麼」轉向「為什麼要做這件事」→ STOP，移交 time-core}
\end{cases}
$$

---

## Step 2：WebSearch 調研摘要

| Query | 核心發現 |
|---|---|
| Q1 task decomposition WBS commercial tool | WBS（PMI PMBOK）＝最主流可交付成果導向分解框架；ProjectManager/Asana/Jira 均以 WBS 為核心功能 |
| Q2 SOP standard operating procedure methodology | SOP = 最典型的手順序列標準化工具；製造業/醫療/航空廣泛採用；步驟格式：Who × What × When × How |
| Q3 GTD Getting Things Done goal achievement granular steps | GTD（David Allen）= 「Next Action」思想：目標→Project→Next Physical Action，達到零阻力可執行最細粒度 |
| Q4 WBS vs process flow task vs process | WBS 回答「交付什麼（deliverable）」；Process Flow 回答「如何執行（sequence）」；兩者分別對應 S域 vs T域 |

**關鍵調研發現**：

$$
\text{T域 vs S域 商業界自然分化} = \begin{cases}
\text{WBS}（PMI）& \text{名為「Work Breakdown」但實為 S域（deliverable-oriented，無時序依賴要求）} \\
\text{Process Flow / SOP} & \text{純 T域（sequence-oriented，步驟有先後執行依賴）} \\
\text{GTD Next Action} & \text{純 T域（最細執行粒度，Next Physical Action 思想）}
\end{cases}
$$

> ⚠️ 重要裁定：PMI WBS 在商業實務中常被誤用為「T域步驟分解」，但其本質定義（deliverable-oriented，100% rule by scope）屬 **space-deep**（S域靜態子集）。φ(T,深) 的對應商業框架應以 **SOP / Process Breakdown Structure / GTD** 為主。

---

## Step 3：Top 2-3 商業模型

### Model₁：GTD — Getting Things Done（David Allen, 2001）

$$\text{GTD Axiom 對應}: \text{目標/Project} \to \text{Next Action（下一個物理可見行動）} = \varphi(T,深)\text{ 的精確商業化}$$

$$
\text{架構}: \begin{cases}
\text{Capture} & \text{收集所有 open loop（待辦/承諾/想法）} \\
\text{Clarify} & \text{判斷每個 item：可執行？→ 定義 Next Action（最細步驟）} \\
\text{Organize} & \text{分類至 Project List / Next Actions / Someday-Maybe / Waiting For} \\
\text{Reflect} & \text{Weekly Review：確認步驟清單完整、無死角} \\
\text{Engage} & \text{直接執行 Next Action，無摩擦（No friction to start）}
\end{cases}
$$

$$
\text{核心工具}: \begin{cases}
\text{Next Action（NA）} & \text{「下一個物理可見行動」——T域最細不可分割執行單元} \\
\text{Project List} & \text{任何需要多步驟才能完成的目標 = Project（不限規模）} \\
\text{Context List（@Phone/@Computer/@Waiting）} & \text{步驟依資源/場景分群，提高執行效率}
\end{cases}
$$

$$\text{市場地位}: \text{全球最廣泛個人生產力系統；Todoist / Things / OmniFocus 均以 GTD 為核心設計哲學}$$

$$\text{L3 市場生存}: \text{2001年出版至今 25年長銷；Fortune 500 企業訓練課程採用；多平台官方支援（Asana GTD Guide）}$$

---

### Model₂：SOP / Process Breakdown Structure（製造業 × 醫療 × 航空標準）

$$\text{SOP Axiom 對應}: \text{目標/任務} \to \text{標準化手順序列（Who × What × When × How）} = \varphi(T,深)\text{ 的組織級版本}$$

$$
\text{架構}: \begin{cases}
\text{目的宣告} & \text{「為何需要此 SOP？」（目標陳述）} \\
\text{適用範圍} & \text{「適用何人 / 何時 / 何地」} \\
\text{手順步驟} & \text{Step 1 → Step 2 → ... → Step N（有序，不可跳過）} \\
\text{品質確認} & \text{每步的驗收標準（Checkpoint）} \\
\text{例外處理} & \text{步驟執行失敗時的備選路徑}
\end{cases}
$$

$$
\text{商業工具}: \begin{cases}
\text{Trainual} & \text{SaaS SOP 管理平台；中小企業培訓主流} \\
\text{Process Street} & \text{企業流程 SOP checklist 平台（Workflow SaaS）} \\
\text{Confluence / Notion} & \text{知識管理中 SOP 文件儲存主流} \\
\text{PowerDMS} & \text{醫療/執法/公共安全 SOP 合規管理}
\end{cases}
$$

$$\text{L3 市場生存}: \text{ISO 9001 標準要求組織建立 SOP；FDA/FAA 強制要求；醫療業 JCI 認證核心}$$

---

### Model₃：BPMN / Flowchart（OMG 標準，2004）

$$\text{BPMN Axiom 對應}: \text{業務流程} \to \text{事件/活動/閘道 序列圖} = \varphi(T,深)\text{ 的視覺化/可執行化版本}$$

$$
\text{架構}: \begin{cases}
\text{Start Event} & \text{觸發點（流程開始）} \\
\text{Task / Activity} & \text{最細操作單元（可執行）} \\
\text{Gateway（XOR/AND/OR）} & \text{條件分支 / 並行 / 合流} \\
\text{Sequence Flow} & \text{步驟之間的有序依賴（箭頭 = 時序）} \\
\text{End Event} & \text{目標達成（終止）}
\end{cases}
$$

$$
\text{商業工具}: \begin{cases}
\text{Lucidchart / draw.io} & \text{BPMN 繪圖最廣泛採用工具} \\
\text{Camunda} & \text{可執行 BPMN 引擎（自動化流程）} \\
\text{Bizagi} & \text{企業 BPM 平台（設計 + 自動化）} \\
\text{Microsoft Visio} & \text{企業 Flowchart 繪製主流}
\end{cases}
$$

$$\text{L3 市場生存}: \text{OMG（Object Management Group）正式標準；全球企業 BPM 基礎設施；Camunda 估值超過 10 億美元}$$

---

## Step 4：工具選擇律（ToolChoice）

$$
\text{time-deep 工具選擇律} = \begin{cases}
\text{個人任務 / 知識工作者目標分解} & \to \text{GTD（Next Action 思想 + Todoist/OmniFocus）} \\
\text{組織標準化操作 / 培訓傳承} & \to \text{SOP（Trainual / Process Street）} \\
\text{企業業務流程 / 自動化 / 系統整合} & \to \text{BPMN（Camunda / Bizagi）} \\
\text{臨時性專案步驟分解，需視覺化} & \to \text{Flowchart（Lucidchart / draw.io）} \\
\text{需與 Scrum 整合} & \to \text{User Story Map（Jeff Patton）→ Sprint Backlog → Tasks}
\end{cases}
$$

$$
\text{選擇判斷矩陣} = \begin{cases}
\text{個人 × 動態} & \to \text{GTD} \\
\text{組織 × 靜態標準化} & \to \text{SOP} \\
\text{系統 × 可自動化} & \to \text{BPMN} \\
\text{專案 × 可視覺化} & \to \text{Flowchart}
\end{cases}
$$

---

## Step 5：BoundaryLaw — 跨格 MECE 境界律

### 境界一：time-deep ↔ space-deep（最重要境界）

$$
\text{MECE 切割}: \varphi(T,深) \;\|\; \varphi(S,深)
$$

$$
\text{操作定義}: \begin{cases}
\varphi(T,深)\text{ time-deep} & \text{\textbf{動態手順序列}：步驟 A → B → C，執行先後有依賴；問「\textbf{怎麼做}？」} \\
\varphi(S,深)\text{ space-deep} & \text{\textbf{靜態結構子集}：成分 A ∪ B ∪ C，子集間無先後依賴；問「\textbf{由什麼組成}？」}
\end{cases}
$$

$$
\text{判別測試}: \begin{cases}
\text{互換子項目順序後，\textbf{結果相同}} & \to \text{S域（space-deep）} \\
\text{互換子項目順序後，\textbf{結果改變 / 失敗}} & \to \text{T域（time-deep）}
\end{cases}
$$

$$
\text{典型混淆場景}: \begin{cases}
\text{「把 WBS 當步驟清單」} & \to \text{WBS = S域（deliverable 子集）；步驟清單 = T域} \\
\text{「SOP 中有功能模組分類」} & \to \text{模組分類 = S域；模組內執行步驟 = T域} \\
\text{「食譜：食材清單 vs 烹飪步驟」} & \to \text{食材清單 = space-deep；烹飪步驟 = time-deep}
\end{cases}
$$

---

### 境界二：time-deep ↔ time-core

$$
\text{MECE 切割}: \varphi(T,深) \;\|\; \varphi(T,精)
$$

$$
\text{操作定義}: \begin{cases}
\varphi(T,深)\text{ time-deep} & \text{\textbf{細粒度向前展開}：目標 → 最細步驟（How）；輸出手順清單} \\
\varphi(T,精)\text{ time-core} & \text{\textbf{目的鏈向後追溯}：行動 → 終極 Telos（Why）；輸出目的鏈}
\end{cases}
$$

$$
\text{方向測試}: \begin{cases}
\text{「下一步是什麼？」→ 向前展開} & \to \text{time-deep} \\
\text{「為什麼要做這件事？」→ 向後追溯} & \to \text{time-core}
\end{cases}
$$

$$
\text{典型混淆場景}: \begin{cases}
\text{GTD「Clarify：為何要做這件事？」} & \to \text{這是 time-core；定義 Next Action = time-deep} \\
\text{「5 Whys 找根本原因」} & \to \text{這是 time-core（Telos 追溯）；非 time-deep} \\
\text{「步驟分解到第五層仍問為什麼」} & \to \text{STOP → 移交 time-core}
\end{cases}
$$

---

## Step 6：組合可能性 + 局部最適化風險

### 前置格（time-deep 前建議先執行）

$$
\text{前置格} = \begin{cases}
\varphi(T,精)\text{ time-core} & \text{先確認「為什麼要達成這個目標」→ 再分解「最細步驟」（Why before How）} \\
\varphi(S,深)\text{ space-deep} & \text{先分解目標的子集/範疇 → 再為每個子集設計手順序列} \\
\varphi(V,簡)\text{ val-lean} & \text{先驗證假設（目標是否正確）→ 再展開實現步驟}
\end{cases}
$$

### 後置格（time-deep 輸出可送往）

$$
\text{後置格} = \begin{cases}
\text{執行者} & \text{手順清單 → 直接執行（Engage，GTD 第五步）} \\
\varphi(V,簡)\text{ val-lean} & \text{步驟完成後 → 驗證結果是否符合假設（迭代）} \\
\varphi(T,廣)\text{ time-broad} & \text{步驟清單過長 → 探索替代路徑 / 優先排序}
\end{cases}
$$

### 局部最適化風險

$$
\text{Risk}_1: \text{步驟分解過細 → 失去目的感（忙著執行卻忘了為何而做）}
$$

$$
\text{緩解}: \text{在分解前執行 time-core；將 Telos 寫在步驟清單頂部作為「北極星」}
$$

$$
\text{Risk}_2: \text{步驟設計} \neq \text{步驟執行} \to \text{完美 SOP 但無人遵守}
$$

$$
\text{緩解}: \text{SOP 制定時納入執行者（Practitioner Review）；GTD 強調「系統必須可信任（Trusted System）」}
$$

$$
\text{Risk}_3: \text{步驟完整但步驟之間資訊傳遞不清 → 階段間 handoff 失敗}
$$

$$
\text{緩解}: \text{在每個步驟定義明確輸入（Input）× 輸出（Output）× 驗收標準（Done Criteria）}
$$

---

## Step 7：SKILL.md v2 四欄位草案

### Diagnose（陷入症狀診斷）

$$
\text{Diagnose}_{time\text{-}deep} = \begin{cases}
\text{陷入} & \text{目標太模糊（「把產品做好」），無法判斷步驟終止條件 → 先執行 space-deep 分解範疇} \\
\text{跑偏-T精} & \text{開始追問「為什麼要做這件事」→ 已進入 time-core；STOP + 移交} \\
\text{跑偏-S深} & \text{步驟清單中有「功能模組清單」（無時序依賴）→ 已進入 space-deep；STOP + 移交} \\
\text{過淺} & \text{步驟停在「Phase 層」（設計/開發/測試），未到「Next Action 層」→ 繼續分解}
\end{cases}
$$

### Terminate（成功判定標準）

$$
\text{Terminate}_{time\text{-}deep} = \begin{cases}
\text{成功判準} & \text{每個葉步驟（Leaf Step）：可直接執行 + 有明確 Done Criteria + 無歧義} \\
 & \text{（GTD 標準：下一個物理可見行動；SOP 標準：執行者知道做什麼、怎麼驗收）} \\
\text{MaxIter} & n \geq 5 \text{ 層分解仍有「需再思考才能執行」的步驟 → FuzzyDeliver} \\
\text{FuzzyDeliver} & \text{探索型任務（研究/創意）無法完全預定步驟：輸出「已知步驟」+ 標注「待展開節點（TBD）」}
\end{cases}
$$

### Compose（前置/後置 + ME 警戒）

$$
\text{Compose}_{time\text{-}deep} = \begin{cases}
\text{前置（建議）} & \varphi(T,精)\text{（先確認目的）} \vee \varphi(S,深)\text{（先分解範疇）} \\
\text{後置（輸出去向）} & \text{執行 → val-lean（驗證步驟是否有效）} \vee \text{time-broad（優先排序）} \\
\text{ME 警戒-T精} & \text{開始問「為何要做」→ time-core（向後追溯方向} \neq \text{向前展開）} \\
\text{ME 警戒-S深} & \text{步驟清單變成無序子集 → space-deep（靜態子集} \neq \text{動態手順）}
\end{cases}
$$

### SESE（自我評估）

$$
\text{SESE}_{time\text{-}deep} = \begin{cases}
\text{Simple} & \text{核心操作 = 「反覆問『下一個物理可見行動是什麼』直至每步可立即執行」} \\
\text{Effective} & \text{每步都服務「消除執行摩擦、讓目標可達」；無分析目的/結構子集的步驟} \\
\text{Systematic} & \text{相同目標輸入 → 輸出格式：步驟序列（有編號 + Done Criteria）穩定可複現} \\
\text{Exhaustive} & \text{T域（時序手順）的全部步驟均被涵蓋；無遺漏的「隱藏前置步驟」}
\end{cases}
$$

---

## 最終 Axiom 精緻化

$$
\boxed{
\varphi(T,深) = \text{Goal} \xrightarrow{\text{縱向分解（動態時序）}} \{s_1 \to s_2 \to \cdots \to s_n\} \;\text{s.t.}\; \begin{cases}
s_i \xrightarrow{\text{時序依賴}} s_{i+1} \\
s_n = \text{最細物理可執行單元（無法再切割）} \\
\bigcup s_i = \text{Goal（100\% 覆蓋，無遺漏）}
\end{cases}
}
$$

$$
\text{商業標準}: \begin{cases}
\text{GTD 個人層} & \text{Next Action = } s_n \\
\text{SOP 組織層} & \text{Step N = } s_n + \text{Done Criteria} \\
\text{BPMN 系統層} & \text{Task / Activity = } s_n + \text{Sequence Flow（時序箭頭）}
\end{cases}
$$

$$
\text{MECE 位置}: \varphi(T,深) \equiv \underbrace{\text{動態}}_{\neq S域} \times \underbrace{\text{手順序列}}_{\neq \text{rel域}} \times \underbrace{\text{最細粒度}}_{\neq T精\text{（追溯）}}
$$

$$
\text{裁定}: \text{time-deep 完整 } L_3 \text{ 商業驗證。GTD（個人）× SOP（組織）× BPMN（系統）三層均有成熟商業生態。}
$$

---

$$
\delta(\text{P3-A}) = \text{WebSearch}(4\text{ queries}) \to \text{ThoughtSphere deep} \to \begin{cases}
\text{Axiom 精緻化：動態手順序列 × 最細不可分割執行單元 × 時序依賴} \\
\text{Top 3 商業模型（GTD / SOP / BPMN），全部 } L_3\text{ 市場生存驗證} \\
\text{工具選擇律（個人/組織/系統 × 動態/靜態 四象限）} \\
\text{ME 境界律（space-deep：順序依賴判別；time-core：方向測試）} \\
\text{局部最適化三大風險 + 緩解策略} \\
\text{SKILL.md v2 四欄位草案（Diagnose/Terminate/Compose/SESE）} \\
\text{最終 Axiom 精緻化（三商業層映射）}
\end{cases}
$$
