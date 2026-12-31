---
name: workflow-archive
description: "封存 workflow（.md/.log → workflows/archived/）。User-only。"
argument-hint: "[task-name] [workflow-name]"
layer: 3
user-invocable: true
blocked-by: []
blocks: []
references: [workflows-contract]
related: []
type: crud
context-cost: light
destructive: true
scope: core
---

# Workflow Archive
## 定義
$$\text{WorkflowArchive}(\text{task}, \text{name}) = \text{Locate} \to \text{AssignmentCheck} \to \text{Confirm}(\text{user}) \to \text{Move} \to \text{Done}$$
## 規則
$$R_1:\;|\text{ActiveSet}|>0\Rightarrow\text{BLOCK 封存}；\;∵\;\text{封存使執行中 agents 路徑失效}；\;\text{自律（Step 2）}$$
$$R_2:\;\text{封存}=\text{移動}\neq\text{刪除}\wedge\text{user}\ne y\Rightarrow\text{不執行}；\;∵\;destructive；\;\text{自律（Step 3）}$$
## 架構
先讀 `ai-core-contract/references/entity-write.formula.md`；主檔的新增、更新、移動與 `.log` 追加都走該流程的共用寫入器（自動署名，原稿過期即停）。

無自有腳本／hook；`workflows-contract`；Target＝`.md`＋`.log`→`workflows/archived/`；agents 狀態讀 `agents/*.md`。
## 流程
## Step 1: Locate

$$\text{Target} = \texttt{.ai-core/tasks/\{task\}/workflows/\{name\}.\{md, log\}}$$

$$\sim(\text{Target 存在}) \to \text{錯誤：workflow 不存在，用 workflow-read 確認}$$

$$(\text{已在 workflows/archived/}) \to \text{提示：此 workflow 已封存}$$

## Step 2: AssignmentCheck

$$\text{ActiveSet} = \{\text{Read}(\texttt{.ai-core/tasks/\{T\}/agents/\{a\}.md}).status = in\_progress \mid a \in \text{Glob}(\texttt{.ai-core/tasks/\{T\}/agents/*.md})\}$$

$$|\text{ActiveSet}| > 0 \to \text{🚫 BLOCK：\{N\} 個 agents 執行中（\{names\}），封存將使後續步驟路徑失效，請等 agents 完成（completed/failed）後再封存}$$

$$|\text{ActiveSet}| = 0 \to \text{⚠️ WARN：關聯 agents 均非執行中，繼續封存將使關聯失效，確認繼續？}$$

## Step 3: Confirm

```
⚠️  封存 Workflow：{name}
Task:    {task-name}
Type:    {type}    Status: {status}
Agents:  {agents list | 無}
Files:   workflows/{name}.md + workflows/{name}.log
→ 目標：workflows/archived/{name}.{md,log}
此操作不可逆（移動，非刪除）。確認封存？(y/N)
```

$$(\text{user} = N \mid \text{未回應}) \to \text{取消，不執行}$$

## Step 4: Move

```bash
mkdir -p ".ai-core/tasks/{task}/workflows/archived"
python3 "$E" move ".ai-core/tasks/{task}/workflows/{name}.md" --to ".ai-core/tasks/{task}/workflows/archived/{name}.md" --base "$base" --apply
[ -e ".ai-core/tasks/{task}/workflows/archived/{name}.log" ] && echo "封存區已有同名紀錄，先處理再搬" || mv -n ".ai-core/tasks/{task}/workflows/{name}.log" ".ai-core/tasks/{task}/workflows/archived/{name}.log"
```
主檔搬成功才搬 `.log`；`.def.md` 存在時同樣用 `move`。任一步失敗就列出已搬與未搬的檔。

## Step 5: Done

```
✅ Workflow archived: {name}
From: workflows/{name}.{md,log}
To:   workflows/archived/{name}.{md,log}
```

$$\delta(\text{workflow-archive}) = \text{Locate} \to \text{AssignmentCheck}(\text{ActiveSet}: \text{BLOCK} \mid \text{WARN}) \to \text{Confirm(user)} \to \text{Move} \to \text{Done}$$
