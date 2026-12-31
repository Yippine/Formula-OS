---
name: agent-sort
description: agent-sort
desc-omitted: grammar
argument-hint: [task-name]
layer: 3
user-invocable: true
blocked-by: []
blocks: []
references: [agents-contract, agent-link]
related: []
type: crud
context-cost: light
scope: core
---

# Agent Sort
## 定義
$$\text{AgentSort}(\text{task}) = \text{Locate} \to \text{Enumerate} \to \text{PhaseGroup} \to \text{GateCheck} \to \text{Display}$$
## 規則
$$R_1:\;\text{顯示序}=\text{理解層}\to\text{規劃層}\to\text{驗證層}\to\text{執行層}\to\text{其他}\to\text{已封存}；\;\text{同層}\;completed\to in\_progress\to pending；\;∵\;\text{依賴方向固定，讀者一眼看出進度}；\;\text{執行者}=\text{自律（Step 3）}$$
$$R_2:\;\text{PhaseReady}(p)\Leftrightarrow\text{前一層全}\;completed\;\vee\;\text{前層為空}；\;\text{ReadyToRun 由此導出}；\;∵\;\text{Phase Gate 機械可判，不憑印象}；\;\text{執行者}=\text{自律（Step 4）}$$
$$R_3:\;\texttt{--quadrant}\;\text{才附象限}\;(\text{phase\_priority}\times\text{readiness})；\;\text{全程唯讀顯示}；\;∵\;\text{選填且不改檔}；\;\text{執行者}=\text{自律（Step 3.5）}$$
## 架構
$$\text{無腳本／hook；純流程 skill}；\;\text{讀}\;\texttt{agents/*.md},\texttt{archived/*.md}；\;\text{缺任務時導向}\;\texttt{task-create},\texttt{agent-create}$$
## Step 1: Locate
$$\text{AgentDir} = \texttt{.ai-core/tasks/\{task\}/agents/}$$

$$\sim(\text{task 存在}) \to \text{錯誤：先用 task-create 建立任務}$$

$$\sim(\texttt{.ai-core/tasks/\{T\}/agents/*.md}) \to \text{提示：尚無 agents，用 agent-create 建立}$$

## Step 2: Enumerate
$$\text{Active} = \text{Glob}(\texttt{.ai-core/tasks/\{T\}/agents/*.md}) \setminus \texttt{.ai-core/tasks/\{T\}/agents/archived/*.md}$$

$$\text{Archived} = \text{Glob}(\texttt{.ai-core/tasks/\{T\}/agents/archived/*.md})$$

$$\text{PhaseOf}(\text{name}) = \begin{cases} \text{理解層} & \text{name} \in \{3w,\; mece,\; thought\text{-}sphere,\; react\} \\ \text{規劃層} & \text{name} = \text{planning} \\ \text{驗證層} & \text{name} \in \{sese,\; critic\} \\ \text{執行層} & \text{name} = \text{execution} \\ \text{其他} & \sim\text{以上} \end{cases}$$

## Step 3: PhaseGroup
$$\text{排列順序：理解層} \to \text{規劃層} \to \text{驗證層} \to \text{執行層} \to \text{其他} \to \text{已封存}$$

$$\text{同 Phase 內：completed} \to \text{in\_progress} \to \text{pending}$$

## Step 3.5: Quadrant（選填，`--quadrant` flag）
**預設軸：phase\_priority × readiness**

$$\text{PhasePriority}(a) = \begin{cases} \text{high} & \text{PhaseOf}(a) \in \{\text{執行層},\; \text{驗證層}\} \\ \text{low} & \text{PhaseOf}(a) \in \{\text{規劃層},\; \text{理解層},\; \text{其他}\} \end{cases}$$

$$\text{Ready}(a) = \text{ReadyToRun}(a) \wedge a.status \neq completed$$

$$\text{Quadrant} = \begin{cases} \text{Q1: 高 phase\_priority + ready} & \to \text{可立即執行} \\ \text{Q2: 高 phase\_priority + blocked} & \to \text{前置未完成} \\ \text{Q3: 低 phase\_priority + ready} & \to \text{後續執行} \\ \text{Q4: 低 phase\_priority + blocked} & \to \text{等待中} \end{cases}$$

## Step 4: GateCheck（Phase Gate）
$$\text{PhaseChain}: \text{理解層} \xrightarrow{1} \text{規劃層} \xrightarrow{2} \begin{cases} \text{驗證層} \\ \text{執行層} \end{cases}$$

$$\text{PriorPhase}(p) = \begin{cases} \emptyset & p = \text{理解層} \lor p = \text{其他} \\ \text{理解層} & p = \text{規劃層} \\ \text{規劃層} & p \in \{\text{驗證層},\; \text{執行層}\} \end{cases}$$

$$\text{PhaseReady}(p) = \text{PriorPhase}(p) = \emptyset \;\lor\; \text{Agents}(\text{PriorPhase}(p)) = \emptyset \;\lor\; \forall a \in \text{Agents}(\text{PriorPhase}(p)):\; a.\text{status} = \text{completed}$$

$$\text{ReadyToRun}(a) = \text{PhaseReady}(\text{PhaseOf}(a))$$

$$\text{GateSummary} = \bigoplus_{p \in \text{Phases}} \left( p \xrightarrow{\text{PhaseReady}(p)} \begin{cases} \texttt{✅ READY} & \text{PhaseReady}(p) \\ \texttt{🚫 BLOCKED} & \sim\text{PhaseReady}(p) \end{cases} \right)$$

## Step 5: Display
```
Task: {task-name}
Active: {N} agents  │  Archived: {M} agents

[Phase Gate]
  理解層 → 規劃層 : ✅ READY  /  🚫 BLOCKED ← {阻塞原因}
  規劃層 → 驗證層 : ✅ READY  /  🚫 BLOCKED ← {阻塞原因}
  規劃層 → 執行層 : ✅ READY  /  🚫 BLOCKED ← {阻塞原因}
──────────────────────────────────────────────────

[理解層]
  ✅ 3w              completed   {modified}
  ✅ mece            completed   {modified}
  🔄 thought-sphere  in_progress {modified}

[規劃層]
  ⬜ planning        pending     —          🔒 blocked ← 理解層 未全部完成
  ⬜ planning        pending     —          ▶ ready to run

[驗證層]
  ⬜ sese            pending     —          🔒 blocked ← planning 未完成

[執行層]
  ⬜ execution       pending     —          🔒 blocked ← planning 未完成

[其他]  （自定義 agents）

[已封存]  {M} 個
──────────────────────────────────────────────────
Dependencies: {depends_on 鏈路，若 frontmatter 有記錄則展開}
```

圖示對照：`✅ completed`  `🔄 in_progress`  `⬜ pending`  `📦 archived`  `▶ ready to run`  `🔒 blocked`

$$\delta(\text{agent-sort}) = \text{Locate} \to \text{Enumerate} \to \text{PhaseGroup} \to \text{QuadrantMatrix?}(\text{phase\_priority} \times \text{readiness}) \to \text{GateCheck} \to \text{Display}$$
