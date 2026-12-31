---
name: agent-update
description: agent-update
desc-omitted: grammar
argument-hint: "[task-name] [agent-name]"
disable-model-invocation: false
layer: 3
user-invocable: true
blocked-by: [agents-contract]
blocks: []
references: []
related: [agent-create]
type: crud
context-cost: medium
scope: core
---

# Agent Update
## 定義
$$\text{AgentUpdate} = \text{Locate} \to \text{AgentRead} \to \Delta\text{content} \to \text{Write} + \text{Log}$$
## 規則
$$R_1:\;\text{AgentRead}\to\Delta\text{content}\;(\text{先讀後改})；\;∵\;\text{未讀現況就改會蓋掉內容}；\;\text{執行者}=\text{自律（Step 2）}$$
$$R_2:\;\text{每次寫入}\Rightarrow frontmatter.modified=\text{today}\wedge .log\;\text{追加一行}；\;∵\;\text{可追溯}；\;\text{執行者}=\text{自律（Step 3–4）}$$
$$R_3:\;\text{def.md 修改}\Rightarrow\text{原因記入}\;.log；\;\text{bare mode 且}\;status=completed\Rightarrow\text{UpgradeHint}\;\texttt{/agent-to-role}；\;∵\;\text{def 變動須留痕，可升級者主動提示}；\;\text{執行者}=\text{自律（Step 5）}$$
## 架構
先讀 `ai-core-contract/references/entity-write.formula.md`；主檔的新增、更新、移動與 `.log` 追加都走該流程的共用寫入器（自動署名，原稿過期即停）。

$$\text{無自有腳本／hook；純流程 skill}；\;\text{先讀後改沿用}\;\texttt{agent-read}\;\text{邏輯，升級提示導向}\;\texttt{agent-to-role}；\;\text{寫}\;\texttt{\{name\}.md},.log$$
## Step 1: Locate
$$\text{Target} = \texttt{.ai-core/tasks/\{task\}/agents/\{name\}.md}$$

$$\sim(\text{Target 存在}) \to \text{錯誤：agent 不存在，先用 agent-create 建立}$$

## Step 2: AgentRead（先讀後改）
$$\text{載入現有內容供 AI 理解後再修改；同時取 }base\text{ 快照，只改 }draft$$

## Step 3: Δcontent
$$\Delta = \text{user 指定的修改範圍} \in \{\text{追加}, \text{替換特定段落}, \text{全部重寫}\}$$

$$\text{frontmatter.modified} = \text{today ISO 8601 +08:00}$$

$$\text{frontmatter.status} = \text{視情況更新}(\text{in\_progress} \mid \text{completed})$$

## Step 4: Write + Log
$$\text{Write}: \texttt{.ai-core/tasks/\{T\}/agents/\{name\}.md} \leftarrow \Delta\text{content}$$

主檔用 `replace`（帶 base），成功後追加紀錄：`python3 "$E" log "{log 路徑}" "Updated: {change_summary}" --apply`（腳本補時間與署名）。

$$\text{bare mode 同步}: \Delta(\text{def.md}) \to \texttt{.ai-core/tasks/\{T\}/agents/\{name\}.def.md} \mathrel{+}= \text{修改原因記入 .log}$$

## Step 5: AutoChain（def.md 修改時）
`def.md` 同樣用 `replace`，成功後：`python3 "$E" log "{log 路徑}" "def.md updated: {reason}" --apply`（腳本補時間與署名）。

$$\text{升級觸發（bare mode，status=completed）}: \text{提示 UpgradeHint} \to \texttt{/agent-to-role \{name\}}$$

```
✅ Agent updated: {name}
Task:    {task-name}
Change:  {change_summary}
Status:  {new status}
```

---

$$\delta(\text{agent-update}) = \text{Locate} \to \text{AgentRead} \to \Delta\text{content} \to \text{Write} + \text{Log} + \text{AutoChain}(\text{def.md} \to \text{log reason})$$
