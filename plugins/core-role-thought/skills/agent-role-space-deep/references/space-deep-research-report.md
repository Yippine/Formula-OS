---
title: "P2-B Research Report：φ(S,深) space-deep 商模調研"
type: research-report
task: 260101-demo-e86493
item_id: P2-B
round: r01
grid: space-deep
phi: "φ(S,深)"
domain: work
tags: [thought-sphere, space-deep, ts-research, commercial-models]
status: published
created: 2026-05-27
related: [agent-role-space-deep, space-deep-model-issue-tree, space-deep-model-wbs, space-deep-model-ontology, space-deep-model-usm]
---

# P2-B Research Report：φ(S,深) space-deep 獨立調研

$$\delta(\text{P2-B space-deep}) = \text{P2-A 基礎} \xrightarrow{\text{ts-research SOP}} \begin{cases}
\text{Step 1: Axiom 確認} \\
\text{Step 2: WebSearch 補充（邊界精確化 + User Story Map 升格）} \\
\text{Steps 3-7: 完整七項必含報告} \\
\text{Step 8: ToolRef 草案（for Step 5 Build）}
\end{cases}$$

---

## Step 1：Axiom 確認

$$\boxed{\varphi(S, 深) = \text{對結構/類別做層次分解} \to \text{逐層剝離子集直至原子單元}}$$

$$\text{核心真理}: \begin{cases}
\text{1. 複雜結構可被層次化拆解} \\
\text{2. 每層都是「是什麼」的細化（非「為何」、非「如何」）} \\
\text{3. 100\% rule：子集之和 = 父集的完整覆蓋（無遺漏、無重疊）} \\
\text{4. 終止條件 = 葉節點可直接估算/分配/驗收}
\end{cases}$$

### 相鄰格標示

$$\text{相鄰格} = \begin{cases}
\text{最危險混淆} & \varphi(E,廣)\text{ rel-broad：「子集是什麼」} \neq \text{「X 與誰有關係」} \\
\text{次危險混淆} & \varphi(S,精)\text{ space-core：「向下分解子集」} \neq \text{「向上提煉本質」}
\end{cases}$$

---

## Step 2：WebSearch 補充驗證

### Q4 邊界精確化：space-deep vs rel-broad

$$\text{WebSearch 確認}: \begin{cases}
\text{Issue Tree（space-deep）} & \text{階層式分解，MECE branches，靜態結構映射} \\
\text{Diagnostic / Relationship Map（rel-broad）} & \text{因果路徑追蹤，節點間動態連結，網絡可視化} \\
\text{核心切割線} & \text{「X 的子集是什麼（組成）？」} \neq \text{「X 與 Y 之間的因果/依賴是什麼（關係）？」}
\end{cases}$$

> 來源確認：Diagnostic Mapping 聚焦於 interdependency 識別，Issue Tree 聚焦於 MECE hierarchical decomposition。兩者架構設計哲學根本不同。

### User Story Map 升格評估

$$\text{Jeff Patton USM 結構}: \text{Backbone（Activities）} \xrightarrow{\text{向下展開}} \text{Tasks} \xrightarrow{\text{向下展開}} \text{User Stories（Epics/Stories）}$$

$$\text{層次結構}: \begin{cases}
\text{Level 1（Backbone）} & \text{User Activities（使用者高層活動）} \\
\text{Level 2} & \text{Tasks（分解自 Activities 的操作步驟）} \\
\text{Level 3} & \text{User Stories/Epics（最細粒度實作單元）}
\end{cases}$$

$$\text{升格裁定}: \textbf{USM 升格為第四商模（Model}_4\text{）} \quad \because \begin{cases}
\text{100\% rule 符合（Activities 完整覆蓋使用者旅程）} \\
\text{層次分解至可執行葉節點（User Story = sprint backlog 可驗收）} \\
\text{獨特場景：使用者視角 × 產品功能分解（三大模型均無覆蓋）} \\
\text{市場地位：Atlassian/Jira/Miro 原生支援；廣泛採用於 Agile 產品開發}
\end{cases}$$

---

## Step 3：格子真理確認（L3 驗證）

$$\text{L3 驗證清單}: \begin{cases}
\text{L1（格子有理論基礎）} & \checkmark \text{MECE（Minto 1960s）× WBS（PMI 1996）× Ontology（W3C OWL 2004）} \\
\text{L2（有商業工具）} & \checkmark \text{McKinsey deck / MS Project WBS / PoolParty Enterprise} \\
\text{L3（有市場驗證）} & \checkmark \text{三大顧問採用 + PMBOK 全球標準 + Gartner 認可企業工具}
\end{cases}$$

$$\boxed{\text{L3 完整確認：} \varphi(S,深) \text{ space-deep 全部 } L_3 \text{ ✅}}$$

---

## Step 4：Top 4 商業模型（完整版）

### Model₁：Issue Tree（McKinsey MECE）

$$\text{Model}_1: \textbf{Issue Tree（McKinsey MECE，Barbara Minto 1960s）}$$

$$\text{架構}: \text{問題樹（Problem → Sub-issues → Sub-sub-issues）} \times \text{MECE 原則}$$

$$\text{兩種模式}: \begin{cases}
\text{Issue-driven} & \text{「是什麼讓銷售下滑？」→ 按議題向下分解} \\
\text{Hypothesis-driven} & \text{「我假設是成本問題」→ 從假設向下驗證拆解}
\end{cases}$$

$$\text{關鍵機制}: \begin{cases}
\text{每一分支 MECE（Mutually Exclusive，Collectively Exhaustive）} \\
\text{每層都在回答「是什麼造成父層的問題？」} \\
\text{終止條件：葉節點 = 可直接調查/量化的子問題}
\end{cases}$$

$$\text{市場地位}: \text{McKinsey / Bain / BCG 三大策略顧問核心工具；全球最廣泛的商業結構分析框架}$$

$$\text{L3 商業驗證}: \textbf{✅} \quad \text{企業戰略分析、年度規劃、問題診斷的標準起點工具}$$

---

### Model₂：WBS（Work Breakdown Structure）

$$\text{Model}_2: \textbf{WBS（Work Breakdown Structure，PMI PMBOK 1996）}$$

$$\text{架構}: \text{Deliverable-oriented 層次分解} \times \text{100\% Rule（子集之和 = 父集 100\%）}$$

$$\text{結構規則}: \begin{cases}
\text{每個 Work Package 可估算工時（8-80 小時建議）} \\
\text{每個節點與父節點為「組成」關係（非因果、非流程）} \\
\text{葉節點 = Work Package = 可分配/可驗收的最小工作單元}
\end{cases}$$

$$\text{標準工具}: \begin{cases}
\text{MS Project / Oracle Primavera P6} & \text{企業級 WBS 管理} \\
\text{Jira WBS / smartsheet} & \text{輕量 WBS 執行追蹤}
\end{cases}$$

$$\text{市場地位}: \text{PMI/PMBOK 全球標準；ISO/ANSI 標準化；適用建設/IT/國防/商業專案}$$

$$\text{L3 商業驗證}: \textbf{✅} \quad \text{全球最廣泛使用的專案範疇分解工具}$$

---

### Model₃：Ontology Engineering

$$\text{Model}_3: \textbf{Ontology Engineering（PoolParty / TopBraid Composer）}$$

$$\text{架構}: \text{Entity（概念）} \times \text{Properties（屬性）} \times \text{Relations（關係）} \times \text{Taxonomy（階層）}$$

$$\text{space-deep 對應部分}: \text{Taxonomy 層 = 概念類別的層次分解}$$

$$\text{Taxonomy 結構}: \text{Broader Term（父）} \to \text{Narrower Term（子）} \to \text{葉節點概念}$$

$$\text{邊界律注意}: \begin{cases}
\varphi(S,深) & \text{使用 Ontology 的 Taxonomy 層（層次分解）} \\
\varphi(E,廣) & \text{使用 Ontology 的 Relations 層（關係網絡）} \\
\text{識別}: & \text{若操作進入「概念之間的 hasRelation/relatedTo」→ STOP，已移入 rel-broad}
\end{cases}$$

$$\text{商業工具}: \begin{cases}
\text{Graphwise PoolParty} & \text{Gartner 認可，KMWorld 頂級；企業知識圖譜 + Taxonomy 管理} \\
\text{TopBraid Composer} & \text{企業本體論開發（W3C OWL 標準）} \\
\text{Synaptica Graphite} & \text{KOS（Knowledge Organization System）管理}
\end{cases}$$

$$\text{市場地位}: \text{企業知識管理、AI 訓練資料、語意搜尋的基礎設施層}$$

$$\text{L3 商業驗證}: \textbf{✅} \quad \text{Gartner Magic Quadrant 認可工具；AI 時代企業知識結構化核心}$$

---

### Model₄：User Story Map（Jeff Patton，升格）

$$\text{Model}_4: \textbf{User Story Map（Jeff Patton, 2014）}$$

$$\text{架構}: \text{Backbone（Activities）} \xrightarrow{\text{逐層分解}} \text{Tasks} \xrightarrow{\text{逐層分解}} \text{User Stories / Epics}$$

$$\text{四層結構}: \begin{cases}
\text{Level 0（Goal）} & \text{使用者的核心目標（Why）} \\
\text{Level 1（Activities / Backbone）} & \text{高層使用者活動（What，從左到右的使用者旅程）} \\
\text{Level 2（Tasks）} & \text{分解自 Activities 的操作步驟} \\
\text{Level 3（Stories）} & \text{葉節點：Sprint backlog 中可驗收的最小使用者故事}
\end{cases}$$

$$\text{獨特性}: \begin{cases}
\text{使用者視角（非系統/工程視角）} \\
\text{100\% rule 體現：Activities 之和完整覆蓋使用者旅程} \\
\text{橫向敘事流（Narrative Flow）+ 縱向分解（Decomposition）雙維}
\end{cases}$$

$$\text{商業工具}: \begin{cases}
\text{Jira Story Map} & \text{Atlassian 官方支援} \\
\text{Miro / FigJam} & \text{視覺化 USM 工作坊工具} \\
\text{StoriesOnBoard / Avion} & \text{專用 USM 工具}
\end{cases}$$

$$\text{市場地位}: \text{Agile 產品開發主流方法；Jeff Patton《User Story Mapping》O'Reilly 暢銷}$$

$$\text{L3 商業驗證}: \textbf{✅} \quad \text{Atlassian/Spotify/Amazon 等大廠 Sprint 規劃標準流程}$$

---

## Step 5：工具選擇律（精確版）

$$\text{space-deep 工具選擇律} = \begin{cases}
\text{商業問題分析，需結構化診斷思考} & \to \text{Issue Tree (MECE)（McKinsey Toolkit）} \\
\text{專案/系統 Scope 分解，需估算工時} & \to \text{WBS（PMI 100\% rule）} \\
\text{知識領域 / AI 訓練 / 企業 KM 結構化} & \to \text{Ontology Engineering（PoolParty Taxonomy）} \\
\text{產品功能分解（使用者旅程視角）} & \to \text{User Story Map（Jeff Patton）}
\end{cases}$$

$$\text{補充決策條件}: \begin{cases}
\text{分解對象是「問題/議題」} & \to \text{Issue Tree} \\
\text{分解對象是「可交付成果/範疇」} & \to \text{WBS} \\
\text{分解對象是「知識概念/術語體系」} & \to \text{Ontology Taxonomy} \\
\text{分解對象是「使用者行為/功能需求」} & \to \text{User Story Map}
\end{cases}$$

---

## Step 6：BoundaryLaw（操作定義層）

### 主邊界：space-deep ∩ rel-broad（最危險）

$$\text{BoundaryLaw}_1: \varphi(S,深) \cap \varphi(E,廣) = \emptyset$$

$$\text{切割線}: \begin{cases}
\varphi(S,深) & \text{問「X 由哪些子集組成？（Composition）」→ 靜態結構，樹狀展開} \\
\varphi(E,廣) & \text{問「X 與誰有關係？（Relationship）」→ 動態連結，網絡展開} \\
\end{cases}$$

$$\text{操作識別}: \begin{cases}
\text{若節點是「部分（Part-of / Is-a）」→ 仍在 space-deep} \\
\text{若節點之間出現「依賴/影響/因果/協作」→ STOP，已移入 rel-broad}
\end{cases}$$

$$\text{具體例子}: \begin{cases}
\text{「公司的部門結構分解」（組織樹）} & \to \varphi(S,深) \\
\text{「部門之間的協作關係圖」} & \to \varphi(E,廣) \text{ rel-broad}
\end{cases}$$

### 次邊界：space-deep ∩ space-core

$$\text{BoundaryLaw}_2: \varphi(S,深) \cap \varphi(S,精) = \emptyset$$

$$\text{切割線}: \begin{cases}
\varphi(S,深) & \text{由整至零：逐層分解子集（Vertical Decomposition，由上而下）} \\
\varphi(S,精) & \text{由繁至簡：剝離非本質（Vertical Simplification，由外向內）}
\end{cases}$$

$$\text{操作識別}: \begin{cases}
\text{若操作是「把 X 拆成 A + B + C」} & \to \varphi(S,深) \\
\text{若操作是「把 X 化簡成最不可再縮小的命題 P」} & \to \varphi(S,精) \text{ space-core}
\end{cases}$$

### MECE 驗證表

$$\text{ME 驗證（對三組混淆格）}: \begin{cases}
\varphi(S,深) \cap \varphi(E,廣) = \emptyset & \text{✅ 組成 vs 關係 → 切割清晰} \\
\varphi(S,深) \cap \varphi(S,精) = \emptyset & \text{✅ 分解 vs 提煉 → 方向相反} \\
\varphi(S,深) \cap \varphi(V,深) = \emptyset & \text{✅ 結構的「是什麼（子集）」vs 價值的「有什麼意義」→ 域不同}
\end{cases}$$

---

## Step 7：Compose 分析（DataFlow 組合序列）

### 典型前置序列

$$\text{Compose}_{\text{前置}} = \begin{cases}
\text{最佳前置} & \varphi(S,精) \text{ space-core} \to \varphi(S,深) \\
& \text{先確認「要分解的概念本質是什麼」，再向下展開子集} \\
\text{可選前置} & \varphi(V,廣) \text{ val-broad} \to \varphi(S,深) \\
& \text{先枚舉所有觀察者視角，再分解每個視角下的結構}
\end{cases}$$

$$\text{space-core} \to \text{space-deep 典型 DataFlow}:$$
$$\text{space-core.out（本質命題確認）} \to \text{space-deep.in（從本質往下層次分解）} \to \text{葉節點（可執行單元）}$$

### 典型後置序列

$$\text{Compose}_{\text{後置}} = \begin{cases}
\text{後置 A} & \varphi(S,深) \to \varphi(V,輕) \text{ val-lean} \\
& \text{分解完葉節點 → 對每個葉節點驗證可行性假設} \\
\text{後置 B} & \varphi(S,深) \to \varphi(T,精) \text{ time-core} \\
& \text{分解完結構 → 確認做每個子集的目的是什麼（Telos）} \\
\text{後置 C} & \varphi(S,深) \to \varphi(E,廣) \text{ rel-broad（謹慎，需意識移交）} \\
& \text{結構分解完 → 分析子集之間的動態關係}
\end{cases}$$

### 局部優化風險

$$\text{風險}: \begin{cases}
\text{過早 space-deep} & \text{還未確認本質（space-core）就開始分解 → 分解了錯誤的對象} \\
\text{分解層次不足} & \text{停在第二層就宣告完成 → 葉節點仍無法直接操作} \\
\text{混入關係追蹤} & \text{在分解過程中加入依賴/影響分析 → 已移入 rel-broad，需 STOP 分流}
\end{cases}$$

---

## Step 7 延伸：四欄位草案（完整展開版）

### Diagnose

$$\text{Diagnose}_{space\text{-}deep} = \begin{cases}
\text{陷入型} & \text{分解目標不清（「把問題搞清楚」），無法判斷分到哪一層 → 先確認終止條件（Work Package 標準）} \\
\text{跑偏型} & \text{開始追蹤節點之間的關係或依賴 → 已進入 rel-broad；STOP + 移交} \\
\text{過淺型} & \text{分解只到第二層就停止 → 驗證：每個葉節點是否可直接估算/可執行？} \\
\text{新增：混域型} & \text{分解子集的同時問「為什麼 A 比 B 重要？」→ 已進入 val-deep/time-core；分流}
\end{cases}$$

### Terminate

$$\text{Terminate}_{space\text{-}deep} = \begin{cases}
\text{成功判準} & \text{每個葉節點：可直接估算工時 / 可分配 / 可驗收（WBS Work Package 標準）} \\
\text{MaxIter} & n \geq 5\text{ 層仍有模糊節點 → FuzzyDeliver：標記「待澄清」節點 + 輸出當前樹} \\
\text{FuzzyDeliver} & \text{開放式研究/創新問題：輸出「探索框架樹（非 WBS）」+ 明確標注不確定節點}
\end{cases}$$

### Compose

$$\text{Compose}_{space\text{-}deep} = \begin{cases}
\text{前置} & space\text{-}core\text{（先確認要分解的概念本質是什麼？）最佳；val-broad 可選} \\
\text{後置} & \text{葉節點 → val-lean（驗證可行性）或 time-core（確認做它的 Telos）} \\
\text{ME 警戒} & \text{加入關係追蹤 → rel-broad；壓縮至本質 → space-core；意義追問 → val-deep}
\end{cases}$$

### SESE

$$\text{SESE}_{space\text{-}deep} = \begin{cases}
\text{Simple} & \text{核心操作 = 「對結構做層次分解，直至每個葉節點可直接操作」} \\
\text{Effective} & \text{每步都服務「降低結構複雜度、提高可執行性」；無分析「關係」或「意義」的步驟} \\
\text{Systematic} & \text{100\% rule 確保輸出穩定：子集之和 = 父集 100\%，無遺漏無重疊} \\
\text{Exhaustive} & \text{整個 S 域（結構/類別/範疇）的所有子集均被覆蓋；無盲點}
\end{cases}$$

---

## Step 8：Report 輸出 — 七項必含確認

$$\text{七項必含驗證} = \begin{cases}
1 & \text{Axiom 確認：層次分解→逐層剝離至原子單元；100\% rule} & \checkmark \\
2 & \text{Top 4 商模：Issue Tree × WBS × Ontology Engineering × User Story Map，L3 ✅} & \checkmark \\
3 & \text{工具選擇律：商業問題/專案Scope/知識管理/產品功能四場景精確條件} & \checkmark \\
4 & \text{跨格邊界律：space-deep ∩ rel-broad = ∅（最危險）；space-deep ∩ space-core = ∅} & \checkmark \\
5 & \text{組合可能性：space-core→space-deep 序列律；後置 val-lean/time-core 律} & \checkmark \\
6 & \text{四欄位草案：Diagnose/Terminate/Compose/SESE 完整展開（含新增混域型）} & \checkmark \\
7 & \text{L3 完整確認：四個商模全部 L3 ✅} & \checkmark
\end{cases}$$

$$\boxed{\text{七項必含全數 ✅}}$$

---

## ToolRef 草案（for Step 5 Build）

$$\text{StrongRef 塊規範}: \begin{cases}
\text{What} & \texttt{.claude/skills/agent-role-space-deep/references/} \\
\text{When} & \text{ToolChoice 決定後、執行前 → MUST Read} \\
\text{MUST Read} & \begin{cases}
\texttt{space-deep-model-issue-tree.md} & \text{McKinsey MECE，兩種模式，使用場景} \\
\texttt{space-deep-model-wbs.md} & \text{PMI 100\% rule，Work Package 標準} \\
\texttt{space-deep-model-ontology.md} & \text{PoolParty Taxonomy，space-deep ∩ rel-broad 邊界} \\
\texttt{space-deep-model-usm.md} & \text{Jeff Patton USM，四層結構，Backbone 律}
\end{cases}
\end{cases}$$

$$\text{SKILL.md StrongRef 塊格式（建議）}:$$
$$\texttt{\#\# StrongRef}$$
$$\texttt{Before execution: Read references/space-deep-model-\{selected-model\}.md}$$
$$\texttt{ToolChoice: Issue Tree | WBS | Ontology | USM}$$

---

## P2-B space-deep 研究結論

$$\text{結論} = \begin{cases}
\text{Axiom} & \varphi(S,深) = \text{層次分解至原子單元，100\% rule，MECE 確保完整性} \\
\text{商模} & \text{四個 Top Model 全部 L3 驗證（升格 USM 為第四商模）} \\
\text{新發現} & \text{1. Ontology 的邊界必須明確限定於 Taxonomy 層（非 Relations 層）} \\
& \text{2. User Story Map 四層結構符合 space-deep Axiom，升格成立} \\
& \text{3. issue tree vs relationship map 切割線精確：組成 vs 關係} \\
\text{P2-B 輸出} & \text{供 P2-B Step 5 Build 直接使用 SKILL.md v2（四欄位完整）}
\end{cases}$$

$$\delta(\text{P2-B space-deep}) = \text{P2-A 基礎} + \text{WebSearch}(4\text{ queries}) \to \begin{cases}
\text{Axiom 確認（space-deep 獨立，不混淆相鄰格）} \\
\text{Top 4 商模（Issue Tree × WBS × Ontology × USM，L3 ✅）} \\
\text{BoundaryLaw MECE 精確切割（space-deep ∩ rel-broad 操作定義）} \\
\text{Compose DataFlow（space-core→space-deep 序列律）} \\
\text{四欄位草案完整版（Diagnose 新增混域型）} \\
\text{ToolRef 草案（四個 reference files 規範）}
\end{cases}$$
