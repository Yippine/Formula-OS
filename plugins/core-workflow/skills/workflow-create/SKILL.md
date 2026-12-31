---
name: workflow-create
description: workflow-create
desc-omitted: grammar
argument-hint: "[task-name] [workflow-name] [type: solo|multi-agent]"
disable-model-invocation: false
layer: 3
user-invocable: true
blocked-by: [workflows-contract]
blocks: []
references: []
related: [workflow-read, task-run, workflow-update]
type: crud
context-cost: medium
scope: core
---
# Workflow Create
## 定義
$$\text{WorkflowCreate}(\text{task}, \text{name}, \text{type}) = \text{Resolve} \to \text{TypeSelect} \to \text{RoleLoad} \to \text{ContextRead} \to \text{DSLGen} \to \text{Scaffold} \to \text{Confirm}$$
## 規則
$$\text{SSOT 律}: \text{RoleLoad 輸入 = DSL | formula（auto-detect），Scaffold 輸出 = always DSL}\;(\because\texttt{task-run}\text{ 解析 DSL 執行})$$
$$\text{A2 律}: \text{生成的 DSL 含} (-t T) / \sim(-t T) \text{ 條件式分支（task-scoped vs ad-hoc）}\;(\because\text{task-read、agent-create 等節點需}\;-t\;T)$$
## 架構
references/def-templates.formula.md。先讀 `ai-core-contract/references/entity-write.formula.md`；主檔的新增、更新、移動與 `.log` 追加都走該流程的共用寫入器（自動署名，原稿過期即停）。
## Step 1: Resolve
$$\text{TaskDir} = \texttt{.ai-core/tasks/\{task\}/}$$

$$\sim(\text{TaskDir 存在}) \to \begin{cases}
\text{AutoCreate} & \to \text{task-create}(\text{task}) \to \text{繼續} \\
\text{Cancel} & \to \text{中止}
\end{cases} \quad \text{（詢問使用者選擇；}\because\text{任務名可能打錯）}$$

$$(\texttt{.ai-core/tasks/\{task\}/workflows/\{item\text{-}id\}\_\{name\}.md} \text{ 已存在}) \to \text{詢問：覆蓋 or 取消？}\;(\because\text{覆蓋＝刪除先前設計決策})$$

$$\exists\;\texttt{.ai-core/tasks/\{task\}/workflows/\{item\text{-}id\}\_\{name\}.def.md} \to \text{檢查 log：}$$

$$\begin{cases}
\exists\;\texttt{\{item\text{-}id\}\_\{name\}.log} & \to \text{MUST NOT 覆寫；有執行紀錄，稽核義務；建議 Option B（建立新 item-id，舊版完整保留）} \\
\sim\exists\;\texttt{\{item\text{-}id\}\_\{name\}.log} & \to \text{確認門即可（Option A）；純計畫尚未執行，小幅修改可接受}
\end{cases}$$

## Step 2: TypeSelect
$$\text{type} \in \{solo,\; multi\text{-}agent\}$$

$$\sim(\text{type 已指定}) \to \text{詢問：solo（單 agent 執行協議）or multi-agent（多 agent 調度）？}$$

$$\text{solo}: \text{單一 main session 執行，含 trigger + completion\_gate}$$

$$\text{multi-agent}: \text{orchestrates} \geq 2 \text{ Skill 節點，含並行 / Gate / DataFlow}$$

$$\text{multi-agent}\Rightarrow\text{逐節點明宣告輸入來源與輸出目標}\;(\because\text{資料不經 context history 自動流通})$$

## Step 3: RoleLoad
$$\text{AvailableRoles} = \text{Glob}(\texttt{.claude/skills/workflow-role-*/SKILL.md}) \to \text{動態枚舉}$$

$$(\text{AvailableRoles} \neq \emptyset) \to \text{列出供選擇（含 bare：不套用角色模板）}$$

$$(\text{AvailableRoles} = \emptyset) \to \text{使用 bare 模板，跳過}$$

## Step 4: ContextRead
$$\text{ContextRead} = \text{Read}(\text{TASK.md} + \text{TASKLIST.json}[\text{current\_index}] + \text{對話上下文}) \to \text{理解任務目標、現有 agents、期望輸出}$$

$$\text{提取}: \begin{cases}
\text{任務目標} & \text{TASK.md 首段 + pipeline formula} \\
\text{現有 agents} & \text{Glob}(\texttt{.ai-core/tasks/\{T\}/agents/*.md}) \to \text{roles + status} \\
\text{期望輸出} & \text{TASK.md deliverable + 對話 hints}
\end{cases}$$

$$\text{本次目標中 agent 已完成的節點}\Rightarrow\text{Pipeline 不重插，從下一段接起}$$

## Step 5: DSLGen
$$\text{DSLGen} = \begin{cases}
\text{role 模式} & \to \text{載入 role DSL 骨架} \to \text{AI 填入真實 task 上下文（非佔位符）} \to \text{生成完整 Pipeline DSL} \\
\text{bare 模式} & \to \text{AI 分析 ContextRead 結果} \to \text{生成最合適的 Pipeline DSL（含節點順序 + DataFlow）} \\
\text{使用者略過} & \to \text{保留空白模板（明確 opt-out，如「先建立就好」；跳過 DSLGen，之後手動填）}
\end{cases}$$

> DSLGen 輸出是 Scaffold 的**填充來源**，不是單獨步驟輸出。AI 將 DSL 直接寫入 Pipeline 區段。

## Step 6: Scaffold
```bash
mkdir -p ".ai-core/tasks/{task}/workflows"
```

主檔與 `.def.md` 用 `create`（同名即停），`.log` 首行用 `log` 指令寫（時間由腳本補，下方範例只示意內容）。
使用者同意覆蓋時改用 `replace`（帶 base）。

建立 `.ai-core/tasks/{task}/workflows/{item-id}_{name}.md`：

**Solo 模板**（Pipeline 由 DSLGen 填入，非靜態佔位符）：

```markdown
---
created: {today ISO 8601 +08:00}
modified: {today ISO 8601 +08:00}
task: {task-name}
name: {name}
type: solo
nodes: [{DSLGen 生成的節點列表}]
status: pending
trigger: ""
completion_gate: "{DSLGen 生成的完成條件}"
---

# {name} Workflow

## Pipeline DSL

    ```python
    {DSLGen 輸出：AI 根據 ContextRead 生成的完整 Pipeline，含節點順序、參數、DataFlow}
    ```

## DataFlow
- input: {DSLGen 分析的輸入來源}
- output: {DSLGen 分析的輸出目標}
```

**Multi-agent 模板**：

```markdown
---
created: {today ISO 8601 +08:00}
modified: {today ISO 8601 +08:00}
task: {task-name}
name: {name}
type: multi-agent
nodes: []
status: pending
---

# {name} Workflow

## Pipeline

    ```python
    skill-a(args > .ai-core/tasks/{task}/agents/{item-id}-a.md)[sub]
        -> skill-b(args > .ai-core/tasks/{task}/agents/{item-id}-b.md)[sub]
        -> skill-c(args)
    ```

## DataFlow
- input: ...
- output: ...

## PhaseReady Gates

$$\text{PhaseReady}(b) \Leftrightarrow a.status = completed$$
```

建立 `.ai-core/tasks/{task}/workflows/{item-id}_{name}.log`（供 `workflow-to-role` 升格讀取）：

```
[{timestamp}] Workflow {item-id}_{name} created · type: {type} · task: {task-name}
```

建立 `.ai-core/tasks/{task}/workflows/{item-id}_{name}.def.md`（DSL 定義主檔，workflow-to-role 或 skill-update 的唯一升格來源）：

$$\text{模板結構 MUST 參照} \to \texttt{references/def-templates.formula.md}\text{（bare 或 role-import 對應模式，When: Step 6 Scaffold，MUST 逐字使用）}$$

## Step 7: Confirm
```
✅ Workflow created: {name}
Task:   {task-name}
Type:   {type}
Role:   {role | bare}
DSL:    {AI-generated | user opt-out}
Files:  .ai-core/tasks/{task}/workflows/{item-id}_{name}.def.md + {item-id}_{name}.md + {item-id}_{name}.log

→ 使用 task-run -t {task} -w {name} 執行
```

$$\text{AutoChain（bare 模式限定）}: \text{role} = bare \to \textbf{自動執行}\;\text{workflow-audit} \to \text{驗證 AI 生成 DSL 的結構合規性}$$

$$\text{role 模式}: \text{role} \neq bare \to \sim\text{auto-chain}（role skill 建立時已通過 workflow-audit，無需重複；bare 為臨場生成、未經審計）$$

---

$$\delta(\text{workflow-create}) = \text{Resolve}(task) \to \text{TypeSelect}(solo \mid multi) \to \text{RoleLoad}(\text{dynamic glob}) \to \text{ContextRead}(\text{TASK.md + agents + 對話}) \to \text{DSLGen}(\text{role: fill} \mid \text{bare: gen} \mid \text{opt-out: skip}) \to \text{Scaffold}(\text{DSL SSOT}) \to \text{Confirm} + \text{AutoChain}(\text{bare} \to \text{workflow-audit})$$

