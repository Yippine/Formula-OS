---
name: agent-read
description: agent-read
desc-omitted: grammar
argument-hint: "[task-name] [agent-name]"
layer: 3
user-invocable: true
blocked-by: []
blocks: []
references: [agents-contract]
related: [agent-create]
type: crud
context-cost: light
scope: core
---

# Agent Read
## 定義
$$\text{AgentRead} = \text{Locate} \to \text{Parse}(\text{*.md} + \text{*.log}) \to \text{Display}$$
## 規則
$$R_1:\;\text{唯讀}：\text{顯示}\;md\;\text{完整內容}+log\;\text{最後 20 行}；\;∵\;\text{讀取不得改動 agent 檔}；\;\text{執行者}=\text{自律（Step 2–3）}$$
$$R_2:\;\text{未指定 name}\Rightarrow\text{列出}\;\texttt{agents/*.md}\;\text{供選}；\;\text{AgentDir 不存在}\Rightarrow\text{提示先}\;\texttt{agent-create}；\;∵\;\text{不猜目標、不憑空造目錄}；\;\text{執行者}=\text{自律（Step 1）}$$
## 架構
$$\text{無腳本／hook；純流程 skill}；\;\text{讀}\;\texttt{agents/\{name\}.md}+.log；\;\text{缺 agent 時導向}\;\texttt{agent-create}$$
## Step 1: Locate
$$\text{AgentDir} = \texttt{.ai-core/tasks/\{task\}/agents/}$$

$$(\text{agent-name 已指定}) \to \text{直接讀取 agents/\{name\}.\{md, log\}}$$

$$\sim(\text{agent-name}) \to \text{列出 agents/*.md 供選擇}$$

$$\sim(\text{AgentDir 存在}) \to \text{提示：先用 agent-create 建立 agent}$$

## Step 2: Parse
$$\text{FormulaOutput} = \text{Read}(\texttt{.ai-core/tasks/\{T\}/agents/\{name\}.md})(\text{完整內容})$$

$$\text{LogHighlights} = \text{Read}(\texttt{.ai-core/tasks/\{T\}/agents/\{name\}.log})(\text{最後 20 行})$$

## Step 3: Display
```
📄 Agent: {name}  │  Task: {task-name}
Status: {frontmatter.status}  │  Created: {frontmatter.created}
─────────────────────────────────────────
Formula Output:
{agents/{name}.md 完整內容}

─────────────────────────────────────────
Recent Log (last 20 lines):
{agents/{name}.log tail -20}
```

---

$$\delta(\text{agent-read}) = \text{Locate}(\texttt{.ai-core/tasks/\{task\}/agents/},\;\{name\}|\text{list}) \to \text{Parse}(\texttt{.ai-core/tasks/\{T\}/agents/\{name\}.md}\;\text{full} + \texttt{.log}\;\text{tail-20}) \to \text{Display}(\text{Status+FormulaOutput+RecentLog})$$
