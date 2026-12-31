---
name: workflow-update
description: workflow-update
desc-omitted: grammar
argument-hint: "[task-name] [workflow-name]"
disable-model-invocation: false
layer: 3
user-invocable: true
blocked-by: [workflows-contract]
blocks: []
references: []
related: [workflow-create]
type: crud
context-cost: medium
scope: core
---

# Workflow Update
## 定義
$$\text{WorkflowUpdate} = \text{Locate} \to \text{WorkflowRead} \to \text{ImpactCheck} \to \Delta\text{protocol} \to \text{Write} + \text{Log}$$
## 規則
$$R_1:\;|\text{ActiveSet}|>0\Rightarrow\text{HIGH 建議等 agents 完成再改}；\;∵\;\text{agent context immutable}；\;\text{自律（Step 3）}$$
$$R_2:\;\text{role}=bare\Rightarrow\text{自動 workflow-audit；role}\ne bare\Rightarrow\sim\text{auto-chain}；\;∵\;\text{role skill 建立時已通過 audit}；\;\text{自律}$$
## 架構
先讀 `ai-core-contract/references/entity-write.formula.md`；主檔的新增、更新、移動與 `.log` 追加都走該流程的共用寫入器（自動署名，原稿過期即停）。

無自有腳本／hook；`workflows-contract`；改 `workflows/{name}.md` 並追加 `.log`；bare 模式鏈 `workflow-audit`。
## 流程
## Step 1: Locate

$$\text{Target} = \texttt{.ai-core/tasks/\{task\}/workflows/\{name\}.md}$$

$$\sim(\text{Target 存在}) \to \text{錯誤：workflow 不存在，先用 workflow-create 建立}$$

## Step 2: WorkflowRead

$$\text{載入現有 Protocol 供 AI 理解後再修改；同時取 }base\text{ 快照，只改 }draft$$

## Step 3: ImpactCheck

$$\text{ActiveSet} = \{\text{Read}(\texttt{.ai-core/tasks/\{T\}/agents/\{a\}.md}).status = in\_progress \mid a \in \text{Glob}(\texttt{.ai-core/tasks/\{T\}/agents/*.md})\}$$

$$|\text{ActiveSet}| > 0 \to \text{❌ HIGH：\{N\} 個 agents 執行中（context immutable），建議等 agents 完成後再修改}$$

$$|\text{ActiveSet}| = 0 \to \text{ℹ️ LOW：無執行中 agents，可安全修改}$$

$$\text{frontmatter.status} = in\_progress \wedge |\text{ActiveSet}| = 0 \to \text{⚠️ 一致性警告：workflow 宣稱執行中但無 agents 運行，是否更正 status？}$$

## Step 4: Δprotocol

$$\Delta \in \{\text{追加內容},\; \text{替換指定段落},\; \text{全部重寫}\}$$

$$\text{frontmatter.modified} = \text{today ISO 8601 +08:00}$$

$$\text{frontmatter.status} = \text{視情況更新}(\text{pending} \mid \text{in\_progress} \mid \text{completed})$$

## Step 5: Write + Log

$$\text{Write}: \texttt{.ai-core/tasks/\{T\}/workflows/\{name\}.md} \leftarrow \Delta\text{protocol}$$

主檔用 `replace`（帶 base），成功後追加紀錄：`python3 "$E" log "{log 路徑}" "Updated: {change_summary}" --apply`（腳本補時間與署名）。

```
✅ Workflow updated: {name}
Task:    {task-name}
Change:  {change_summary}
Status:  {new status}
Impact:  {N} in_progress（context immutable）/ {M} completed/failed（不影響）
```

$$\text{AutoChain（bare 模式限定）}: \text{frontmatter.role} = bare \to \textbf{自動執行}\;\text{workflow-audit} \to \text{驗證修改後 DSL 結構合規性}$$

$$\text{role 模式}: \text{frontmatter.role} \neq bare \to \sim\text{auto-chain}（role skill 建立時已通過 workflow-audit，更新 instance 不觸發）$$

$$\delta(\text{workflow-update}) = \text{Locate} \to \text{Read} \to \text{ImpactCheck}(\text{ActiveSet}) \to \Delta\text{protocol} \to \text{Write} + \text{Log} \xrightarrow{\text{bare 模式}} \text{workflow-audit}$$
