---
name: workflow-read
description: workflow-read
desc-omitted: grammar
argument-hint: "[task-name] [workflow-name]"
layer: 3
user-invocable: true
blocked-by: []
blocks: []
references: [workflows-contract]
related: [workflow-create]
type: crud
context-cost: light
scope: core
---

# Workflow Read
## 定義
$$\text{WorkflowRead}(\text{task}, \text{name}) = \text{Locate} \to \text{Parse} \to \text{NodeStatus} \to \text{Display}$$
## 規則
$$R_1:\;\text{Nodes（設計時）}\neq\text{AgentRuns（執行時）}\Rightarrow\text{分開顯示}；\;∵\;\text{frontmatter.nodes 是參考快照，非實際執行}；\;\text{自律（Step 3）}$$
$$R_2:\;\text{read}\perp\text{write}；\;∵\;\text{唯讀查詢}；\;\text{自律}$$
## 架構
無腳本／hook；`workflows-contract`；讀 `workflows/{name}.md／.log` 與 `agents/*.md`；修改→`workflow-update`。
## 流程
## Step 1: Locate

$$\text{WorkflowDir} = \texttt{.ai-core/tasks/\{task\}/workflows/}$$

$$(\text{name 已指定}) \to \text{直接讀取 workflows/\{name\}.\{md, log\}}$$

$$\sim(\text{name}) \to \text{Glob}(\texttt{.ai-core/tasks/\{T\}/workflows/*.md}) \to \text{列出供選擇}$$

$$\sim(\texttt{.ai-core/tasks/\{T\}/workflows/*.md}) \to \text{提示：尚無 workflows，用 workflow-create 建立}$$

## Step 2: Parse

$$\text{Protocol} = \text{Read}(\texttt{.ai-core/tasks/\{T\}/workflows/\{name\}.md})$$

$$\text{RecentLog} = \text{Read}(\texttt{.ai-core/tasks/\{T\}/workflows/\{name\}.log})(\text{最後 20 行})$$

## Step 3: NodeStatus

$$\text{Nodes} = \text{frontmatter.nodes} \quad \text{（Pipeline Skill 節點參考清單）}$$

$$\text{AgentRuns} = \text{Glob}(\texttt{.ai-core/tasks/\{T\}/agents/*.md}) \to \text{filter}(a.task = \text{task-name}) \quad \text{（實際執行的 agent 實例）}$$

$$\forall a \in \text{AgentRuns} \to \text{Read}(\texttt{.ai-core/tasks/\{T\}/agents/\{a\}.md}).\{role,\; status,\; execution\_mode\}$$

$$\text{兩者分開顯示}: \text{Nodes（設計時）} \neq \text{AgentRuns（執行時）}$$

## Step 4: Display

```
📋 Workflow: {name}  │  Task: {task-name}
Type:    {type}      │  Status: {status}
Created: {created}   │  Modified: {modified}
─────────────────────────────────────────
Pipeline:
{workflows/{name}.md body 完整內容}

─────────────────────────────────────────
Pipeline Nodes（設計）：{nodes list | "—（未填）"}

Agent Runs（執行）：
  ✅ {role}: completed [main|sub]
  🔄 {role}: in_progress [main|sub]
  （尚無執行記錄）

Recent Log (last 20 lines):
{workflows/{name}.log tail-20}

─────────────────────────────────────────
Next Action：
  ⬜ pending   → task-run -w {name}（solo 與 multi-agent 同一入口）
  🔄 active    → 查看 Agent Runs 狀態，繼續等待或 re-dispatch
  ✅ completed → —
```

---

$$\delta(\text{workflow-read}) = \text{Locate} + \text{Parse}(md + log) + \text{NodeStatus}(\text{nodes frontmatter} + \text{agents/*.md scan}) + \text{Display}$$
