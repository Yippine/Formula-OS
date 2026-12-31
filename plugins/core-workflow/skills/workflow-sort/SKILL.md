---
name: workflow-sort
description: workflow-sort
desc-omitted: grammar
argument-hint: [task-name]
layer: 3
user-invocable: true
blocked-by: []
blocks: []
references: [workflows-contract, workflow-link]
related: []
type: crud
context-cost: light
scope: core
---

# Workflow Sort
## 定義
$$\text{WorkflowSort}(\text{task}) = \text{Locate} \to \text{Enumerate} \to \text{Group} \to \text{StatusSort} \to \text{Display}$$
## 規則
$$R_1:\;\text{GroupOrder}=\text{multi-agent}\to\text{solo}\to\text{已封存}；\;\text{同組內待辦優先、複雜度}\downarrow；\;∵\;\text{待辦與高複雜度最需注意}；\;\text{自律（Step 3–4）}$$
$$R_2:\;\text{順序由 Pipeline DSL nodes 定義，不另做 TopoSort}；\;∵\;\text{DSL 為執行順序 SSOT}；\;\text{自律}$$
## 架構
無腳本／hook；`workflows-contract`、`workflow-link`；讀 `workflows/*.md` 與 `archived/`；唯讀。
## 流程
## Step 1: Locate

$$\text{WorkflowDir} = \texttt{.ai-core/tasks/\{task\}/workflows/}$$

$$\sim(\text{WorkflowDir 存在}) \vee (\texttt{.ai-core/tasks/\{T\}/workflows/*.md} = \emptyset) \to \text{提示：尚無 workflows，用 workflow-create 建立}$$

## Step 2: Enumerate

$$\text{Active} = \text{Glob}(\texttt{.ai-core/tasks/\{T\}/workflows/*.md}) \setminus \texttt{.ai-core/tasks/\{T\}/workflows/archived/*.md}$$

$$\text{Archived} = \text{Glob}(\texttt{.ai-core/tasks/\{T\}/workflows/archived/*.md})$$

$$\text{Complexity}(w) = |\text{w.frontmatter.nodes}|$$

## Step 3: Group

$$\text{GroupOrder}: \text{multi-agent} \to \text{solo} \to \text{已封存}$$

$$\text{Group}(w) = \text{w.frontmatter.type}$$

## Step 4: StatusSort

$$\text{同 Group 內}: \text{pending} \to \text{in\_progress} \to \text{completed} \quad \text{（待辦優先）}$$

$$\text{同狀態內}: \text{Complexity}(w)\downarrow \text{（複雜度高者優先展示）}$$

**quadrant 模式**（`--quadrant` flag，預設軸：complexity × readiness）：

$$\text{Complexity\_High}(w) = \text{Complexity}(w) \geq 2 \quad \text{（multi-agent）}$$

$$\text{Ready}(w) = w.status \in \{pending,\; in\_progress\} \wedge \text{dependencies 已完成}$$

$$\text{Quadrant} = \begin{cases} \text{Q1: 複雜 + ready} & \to \text{優先協作調度} \\ \text{Q2: 複雜 + blocked} & \to \text{等前置完成} \\ \text{Q3: 簡單 + ready} & \to \text{快速執行} \\ \text{Q4: 簡單 + blocked} & \to \text{次優先} \end{cases}$$

## Step 5: Display

```
Task: {task-name}
Active: {N} workflows  │  Archived: {M} workflows
──────────────────────────────────────────────────
[multi-agent]  （跨 agent 協作調度）
  🔄 {name}    in_progress  nodes: {N}  ({node1}→{node2}→...)
  ⬜ {name}    pending      nodes: {N}  (...)

[solo]  （單 agent 執行協議）
  ⬜ {name}    pending      nodes: {N}  —
  ✅ {name}    completed    nodes: {N}  (...)

[已封存]
  📦 {name}    archived     {date}
──────────────────────────────────────────────────
（precedes/composes 關係存在時才顯示）
Dependencies:
  {src} precedes {dst}
  {src} composes {sub}
```

$$\text{DisplayOrder}(w) = \text{Pipeline DSL 節點順序（nodes 欄位）} \quad \text{（執行順序已由 DSL 定義，無需獨立 TopoSort）}$$

圖示對照：`✅ completed`  `🔄 in_progress`  `⬜ pending`  `📦 archived`

$$\delta(\text{workflow-sort}) = \text{Locate} \to \text{Enumerate} \to \text{Group}(multi\text{-}agent \mid solo) \to \text{StatusSort} \to \text{QuadrantMatrix?}(\text{complexity} \times \text{readiness}) \to \text{Display}$$
