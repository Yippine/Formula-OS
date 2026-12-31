---
title: "思維球 → workflow.js 橋接：transpile 四原語映射 + C1/C2/C3 硬限機制"
parent: thought-sphere-contract
type: reference
created: 2026-05-30
updated: 2026-06-16
updates: [G1 Loop 正交雙軸律, G2 PipelineSelectLaw, G5 FanOutGuard]
sources:
  - .ai-core/tasks/260101-demo-62be19/references/I6-analysis-report.formula.md
  - .claude/skills/workflows-contract/SKILL.md §二
  - .claude/skills/task-run/SKILL.md Step4/Step5
  - .claude/skills/workflow-dsl-transpiler/SKILL.md Step5
---

# 思維球 → workflow.js 橋接（混沌引擎律工程細節）

> 本檔承接 `thought-sphere-contract` 混沌引擎律的「HOW」細節（A3 純淨律：研究/工程細節留 references；A6 體積律：DNA-core 留憲法，細節外抽）。憲法只保留三律 DNA + 兩條原則 box；本檔展開可執行映射與硬限機制。

---

## transpile：思維球 → workflow.js 四原語

$$\text{Scan}_{16} \to \{D_{key}, \overline{D}\} \to \begin{cases}
\forall \varphi_i \in D_{key}\;(\text{Type2/3}) & \to \texttt{agent}(\text{mandate}_i, \{schema, label, phase\}) & \text{定向探針} \\
\text{sample}(\overline{D}) & \to \texttt{agent}(\text{open-ended probe}) & \text{未定向探針（反 C2）} \\
\text{16 格 fan-out} & \to \texttt{parallel}/\texttt{pipeline} & \text{廣度（無 barrier 逐格驗）} \\
\text{FillGaps until MECE+SESE} & \to \texttt{while}(\text{budget.remaining}) & \text{loop-until-dry} \\
\text{Integrate } \Psi & \to \text{synthesis（lead agent）} & \text{湧現}
\end{cases}$$

**16 格 = 16 份預製 subagent mandate**：每格 $\varphi(d,a)$ 已具備 subagent mandate 四要件——

$$\varphi(d,a) = \{\text{核心問題（objective）},\; \text{基本單位（output format）},\; \text{方法論（tool guidance）},\; \text{維度邊界（task boundary）}\}$$

> 嚴格優於 query 分解式盲目扇出：deep-research 在「query 分解」上扇出（無認知地圖）；思維球在「16 維認知地圖」上扇出（每格一個有 objective/boundary 的 mandate）。這是「盲目扇出 → 定向扇出」的具體工程形態。

---

## C1/C2/C3 硬限機制

$$\begin{cases}
\text{C1 冗餘不可壓（硬限）} & \text{Type2 座標的 N 源驗證壓不成 < N 次（N 倍冗餘 = 對偶然真理的信心代價）} \\
& \to \text{但 Triage 把「需冗餘的座標數」最小化（Type1 格 0 取證成本）} \Rightarrow \text{全域 15× 降為僅 Type2/3 × N} \\[3pt]
\text{C2 定向 vs 意外（硬限·Pareto）} & \text{PriorityRank 在「看到資料前」定優先} \Rightarrow \text{確認偏誤；盲目扇出反撈到未知未知} \\
& \to \text{定向} \times \text{意外不可同時最大化；最優} \approx \text{定向 80\% + 未定向探針 20\%（實測校準，非先驗）} \\[3pt]
\text{C3 spec}\neq\text{runtime（非缺陷·層分離）} & \text{思維球「指定」取證（spec）；workflow.js「執行」調度/快取/續跑/反駁/收斂（runtime）} \\
& \to \text{不取代，是 transpile 成搜索策略}
\end{cases}$$

---

## C2 緩解（對應反偏誤律 Law 3）

$$\text{Mitigation}_{C2} = \begin{cases}
M_1 & \text{保留 Flag}(\overline{D}) \text{ 為未定向探針} \to \text{刻意花「預期浪費」token 捕捉地圖失效} \\
M_2 & \text{驗證者 lens 多樣化（correctness / security / repro 不同視角，非 N 個相同 refuter）} \\
M_3 & \text{loop-until-dry：K 輪無新發現才停，抓住長尾} \\
M_4 & \text{judge 與 generator 分離 + judge 預設「refuted=true 除非證實」（抗 confidence>accuracy 偏誤）}
\end{cases}$$

> 完整實證（Anthropic multi-agent research system：15× token、judge bias、diverse starting points +40% coverage）與三問三答見 sources 的 I6 報告。

---

## 修復詳述（G1/G2/G5 · 2026-06-16）

### G1：Loop 正交雙軸律（SSOT: workflows-contract §二 + task-run Step4）

$$\boxed{\text{durable} \perp \text{終止來源}\;\text{是兩條正交軸，非一條}}$$

**軸 1（狀態持久）：** $\{ephemeral\;(\text{crash 即丟}) \perp durable\;(\text{journal+replay 可恢復})\}$

**軸 2（終止來源）：** $\{until\text{:}cond\;(\text{自主評估}) \perp until\text{:}human\;(\text{人在環訊號})\}$

**single syntax, multi-backend routing（語法不變，依 until 來源 × backend 派發）**：

$$\begin{array}{c|cc}
 & until\text{:}cond\;(\text{自主}) & until\text{:}human\;(\text{人在環}) \\\hline
\text{L1：main/[sub]} & \text{Claude 軟迴圈，}\textbf{MUST 標 @ephemeral}\;(\text{crash 不可恢復}) & \text{/loop 每輪 STOP 回報（人即 checkpoint，天然 durable）} \\
&\text{建議升 [wjs] 求 durable} & \\
\text{L2：[wjs]} & \text{durable while（journal+replay resume）} & \text{durable + signal wait（Temporal/LangGraph 模式）}
\end{array}$$

**思維球應用**：transpile Loop 節點時，區分 until 來源，自動路由至正確後端。until:human 恆天然 durable；until:cond 在 main/[sub] 需 @ephemeral 標記或升 [wjs]。

---

### G2：PipelineSelectLaw（SSOT: workflow-dsl-transpiler Step5）

$$\boxed{\text{聚合即 barrier —— 下游操作決定流式還是批次}}$$

**[wjs] 節點輸入為批次（** $< collection$ **）時，[A** $\to$ **B] 的 CodeGen 二選一**：

$$\text{Stage B 語義} \to \begin{cases}
\text{跨元素聚合}（reduce/sort/dedup/groupBy/fan\text{-}in） & \Rightarrow \texttt{parallel()}\;\text{barrier（等齊，廣度優先）} \\[4pt]
\text{純逐筆}（map/filter/transform，元素獨立） & \Rightarrow \texttt{pipeline()}\;\text{流式（吞吐，低延遲首結果）}
\end{cases}$$

**觸發訊號（DSL 零改動律）**：pipeline 屬 [wjs] CodeGen 層，非 DSL 詞彙 $\Rightarrow$ 觸發 = 既有 $\texttt{node(< collection)[wjs]}$（無新符號）

**思維球應用**：transpile 時，檢視下游 stage 是否含聚合，自動選 parallel（barrier）或 pipeline（流式）。此決策對思維球透明（編排意圖不變），由 transpiler 自動推導。

---

### G5：FanOutGuard（SSOT: task-run Step5）

$$\boxed{\text{N > 4 並行 → 建議升 [wjs]（突破 L1 硬上限）}}$$

**Guard Rule**：NodeIter 遇 $Parallel\;A_1 \;\&\; A_2 \;\&\; \cdots \;\&\; A_N$ 於 main/[sub]，$N > 4$ 時 —

$$\to \text{建議升 [wjs]（突破 context 軟上限；[sub] 巢狀上限見 workflows-contract §十二 N_1）；非強制，使用者可保留 [sub]}$$

**業界背景**：L1（main/[sub]）受 [sub] 巢狀上限（預設 depth≤3，workflows-contract §十二 N1）與 context 限制並行度，超 4 個同時 subagent 易逼近 context 天花板。L2 [wjs] 無此限制，可並行至 1000。

**思維球應用**：transpile 時遇大規模並行，自動警告使用者是否升格 [wjs]。若保留 [sub]，transpiler 仍執行但用戶需自主權衡 context 壓力。

---

## 端對端驗證路徑

$$\text{navigate} \mid \text{deep} \to \{Type2/3\} \to \text{Triage 至 [wjs]}\;(thought\text{-}sphere\;\text{dispatch}) \to \text{transpile}(\text{DSL}) \to \begin{cases}
\text{Loop 節點} & \xrightarrow{G1} \text{until 來源路由（durable vs @ephemeral）} \\
\text{批次 Stage} & \xrightarrow{G2} \text{parallel vs pipeline 二選一} \\
\text{N>4 並行} & \xrightarrow{G5} \text{[wjs] 深度檢查}
\end{cases} \to \text{CodeGen} \to \texttt{.js} \to \text{Workflow tool}$$

> 完整詞彙、二階契約、四原語映射見 sources 中 workflows-contract 與 transpiler SKILL.md。
