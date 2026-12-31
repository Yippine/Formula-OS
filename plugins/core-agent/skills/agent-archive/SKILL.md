---
name: agent-archive
description: "封存 agent（.md/.log → agents/archived/）。User-only。"
argument-hint: "[task-name] [agent-name]"
layer: 3
user-invocable: true
blocked-by: []
blocks: []
references: [agents-contract]
related: []
type: crud
context-cost: light
destructive: true
scope: core
---

# Agent Archive
## 定義
$$\text{AgentArchive}(\text{task}, \text{name}) = \text{Locate} \to \text{StatusCheck} \to \text{Confirm}(\text{user}) \to \text{Move} \to \text{Done}$$
## 規則
$$R_1:\;\text{封存}=\text{mv}（\text{archive}\neq\text{delete}）\wedge md\;\text{與}\;log\;\text{成對搬入}\;\texttt{agents/archived/}；\;∵\;\text{可逆，md／log 不得分家}；\;\text{執行者}=\text{自律（Step 4）}$$
$$R_2:\;\text{Move}\Leftarrow\text{user}=y；\;N\vee\text{未回應}\Rightarrow\text{取消}；\;∵\;\text{destructive: true，不得擅自封存}；\;\text{執行者}=\text{自律（Step 3）}$$
$$R_3:\;\text{Target 不存在}\Rightarrow\text{錯誤}；\;\text{已在}\;\texttt{archived/}\Rightarrow\text{提示}；\;∵\;\text{避免對不存在或已封存對象重複操作}；\;\text{執行者}=\text{自律（Step 1）}$$
## 架構
先讀 `ai-core-contract/references/entity-write.formula.md`；主檔的新增、更新、移動與 `.log` 追加都走該流程的共用寫入器（自動署名，原稿過期即停）。

$$\text{無自有腳本／hook；純流程 skill}；\;\text{確認現有 agents 呼叫}\;\texttt{agent-read}；\;\text{律}\to\texttt{agents-contract}$$
## Step 1: Locate
$$\text{AgentDir} = \texttt{.ai-core/tasks/\{task\}/agents/}$$

$$\text{Target} = \texttt{.ai-core/tasks/\{T\}/agents/\{name\}.\{md, log\}}$$

$$\sim(\text{Target 存在}) \to \text{錯誤：agent 不存在，用 agent-read 確認現有 agents}$$

$$(\text{已在 agents/archived/}) \to \text{提示：此 agent 已封存}$$

## Step 2: StatusCheck
$$\text{顯示 frontmatter.status + 最後修改時間供使用者確認}$$

## Step 3: Confirm
```
⚠️  封存 Agent：{name}
Task:    {task-name}
Status:  {frontmatter.status}
Files:   agents/{name}.md + agents/{name}.log
→ 目標：agents/archived/{name}.{md,log}
此操作不可逆（移動，非刪除）。確認封存？(y/N)
```

$$(\text{user} = N \mid \text{未回應}) \to \text{取消，不執行}$$

## Step 4: Move
```bash
mkdir -p ".ai-core/tasks/{task}/agents/archived"
python3 "$E" move ".ai-core/tasks/{task}/agents/{name}.md" --to ".ai-core/tasks/{task}/agents/archived/{name}.md" --base "$base" --apply
[ -e ".ai-core/tasks/{task}/agents/archived/{name}.log" ] && echo "封存區已有同名紀錄，先處理再搬" || mv -n ".ai-core/tasks/{task}/agents/{name}.log" ".ai-core/tasks/{task}/agents/archived/{name}.log"
```
主檔搬成功才搬 `.log`；`.def.md` 存在時同樣用 `move`。任一步失敗就列出已搬與未搬的檔。

## Step 5: Done
```
✅ Agent archived: {name}

From: agents/{name}.{md,log}
To:   agents/archived/{name}.{md,log}
```

---

$$\delta(\text{agent-archive}) = \text{Locate}(\texttt{.ai-core/tasks/\{task\}/agents/\{name\}.\{md,log\}}) \to \text{StatusCheck} \to \text{Confirm}(\text{user-only}) \to \text{Move}({\to}\texttt{.ai-core/tasks/\{T\}/agents/archived/}) \to \text{Done}$$
