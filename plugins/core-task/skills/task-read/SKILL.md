---
name: task-read
description: task-read
desc-omitted: grammar
argument-hint: [task-name]
layer: 2
user-invocable: true
blocked-by: []
blocks: []
references: [tasks-contract]
related: [report-weekly, task-create]
type: crud
context-cost: heavy
scope: core
---
# Task Read
## 定義
$$\text{TaskRead} = \text{Locate} \to \text{Aggregate}(\text{TASKLIST.json} + \text{TASK.md} + \text{agents/*.}\{md,log\} + \text{workflows/*.}\{md,log\} + \text{skills/*.def.md}) \to \text{Dashboard}$$
## 規則
$$R_1:\;\text{TaskRead}=\text{唯讀聚合}，\neg\text{改檔}；\;∵\;\text{儀表板只呈現，變更走 task-update／task-run}；\;\text{自律}$$
$$R_2:\;\text{*.md}=\text{結果}\perp\text{*.log}=\text{過程}；\;\text{中斷／錯誤}\Rightarrow\text{以 log 末行為根因}；\;∵\;\text{md 只存最終輸出}；\;\text{自律}$$
$$R_3:\;\text{upgrade 提示}=f(type,upgrade\_candidate,status\neq promoted)\;\text{唯一映射}；\;\text{modified}>\text{created}\to⚠️\;\text{僅指示，非升格觸發}；\;∵\;\text{升格由使用者下指令}；\;\text{自律}$$
## 架構
讀 `TASKLIST.json`／`TASK.md`／`agents/*`／`workflows/*`／`skills/*.def.md`；提示導向 task-run、agent-create、task-update、task-archive、`*-to-role`；references＝tasks-contract；related＝report-weekly、task-create。
## Step 1: Locate
$$\text{TaskDir} = \texttt{.ai-core/tasks/\{task-name\}/}$$
$$(\text{args}[0] \text{ 存在}) \to \text{直接使用}$$
$$\sim(\text{args}[0]) \to \text{列出} \texttt{.ai-core/tasks/*/} \text{供選擇（排除 archived/）}$$
## Step 2: Aggregate（並行讀取）
$$\text{Progress} = \text{TASKLIST.json} \to \text{current\_index} / \text{total\_count} + \text{status}$$
$$\text{CurrentTask} = \text{TASKLIST.json}[\text{tasks}][\text{current\_index}]$$
$$\text{Description} = \text{TASK.md}(\text{業務描述} + \text{目標段落})$$
$$\text{HierarchyContext} = \text{TASK.md} \to parent + \text{Grep}(\texttt{.ai-core/tasks/*/TASK.md},\; \texttt{parent: "\{task\text{-}name\}"\;}) \to children[\;]$$
$$\text{ExecutionArtifacts}(d) = d/\text{*.md}(\text{frontmatter.status} + \text{前 100 字}) + d/\text{*.log}(\text{tail -5})$$
$$\text{Agents} = \text{ExecutionArtifacts}(\texttt{.ai-core/tasks/\{T\}/agents/}),\quad \text{Workflows} = \text{ExecutionArtifacts}(\texttt{.ai-core/tasks/\{T\}/workflows/})$$
$$\text{SkillDefs} = \text{Glob}(\texttt{skills/*.def.md}) \to \text{name + status + upgrade\_candidate + type + source\_role? + modified + created} + \exists\texttt{.md}? + \exists\texttt{.log}?$$
$$\text{AgentDefs} = \text{Glob}(\texttt{.ai-core/tasks/\{T\}/agents/*.def.md}) \to \text{role + type + upgrade\_candidate + source\_role? + modified + created} + \exists\texttt{.md}? + \exists\texttt{.log}?$$
$$\text{WorkflowDefs} = \text{Glob}(\texttt{.ai-core/tasks/\{T\}/workflows/*.def.md}) \to \text{name + type + upgrade\_candidate + source\_role? + modified + created} + \exists\texttt{.md}? + \exists\texttt{.log}?$$
$$\text{*.md} = \text{公式輸出}(\text{結果}),\quad \text{*.log} = \text{執行軌跡}(\text{過程}) \quad \text{（中斷/錯誤時 *.log 末行揭示根因）}$$
## Step 3: Dashboard
```
📋 Task: {task-name}
Status:  {status}  │  Progress: {current_index + 1}/{total_count}
Parent:  {parent | "—"}  │  Children: [{child1}, ...] | "—"

Current Increment:
  {首個 in_progress item ∨ 首個 pending item}（current_index＝完成計數，非位置；items 經 ReorderLaw 動態重排）

Agents:
  planning.md        [completed]   → WorkflowFormula = DataCollection → ...
  planning.log                     → [2026-03-02T22:52] Stage 3/3 done.
  execution.md       [in_progress] → Step 1/4: Scaffold task dir ...（中斷）
  execution.log                    → [2026-03-02T23:01] Error: cannot find TASK.md
  planner.def.md     [draft, bare] → /agent-to-role planner               ← upgrade_candidate
  loader.def.md      [stable, role-import, ⚠️ modified] → /skill-update {role-name}  ← upgrade_candidate

Workflows:                         (若 workflows/ 存在)
  main.md            [active]      → Pipeline = planning → execution → review
  main.log                         → [2026-03-02T23:05] Phase 2/3 PhaseReady passed.
  pipeline.def.md    [draft, bare] → /workflow-to-role pipeline       ← upgrade_candidate

Skills:                            (若 skills/ 存在)
  fetch-data.def.md  [draft, bare] → /skill-to-role fetch-data        ← upgrade_candidate
  parse-log.def.md   [promoted]    → （已升格，保留歷史）
  helper.def.md      [stable, role-import, ⚠️ modified] → /skill-update {skill-name}   ← upgrade_candidate

Files: TASKLIST.json · TASK.md · agents/{N} · workflows/{M} · skills/{K}
```
$$(\nexists\; d/\text{*.log}) \to \text{顯示「log 未建立，可能尚未執行」}$$
$$(\nexists\; \texttt{.ai-core/tasks/\{T\}/agents/*}) \to \text{提示：使用 agent-create 建立規劃者或執行者}$$
$$(\nexists\; \texttt{.ai-core/tasks/\{T\}/workflows/*}) \to \text{Workflows 區段省略}$$
$$(\nexists\; \texttt{skills/*}) \to \text{Skills 區段省略}$$
$$\forall\; e \in \{skills,\; agents,\; workflows\}: \begin{cases}
\text{type} = bare \wedge \text{upgrade\_candidate} = true \wedge \text{status} \neq \texttt{"promoted"} & \to \texttt{/\{e\text{-singular}\}\text{-to-role} \{name\}} \\
\text{type} = \texttt{role-import} \wedge \text{upgrade\_candidate} = true \wedge \text{status} \neq \texttt{"promoted"} & \to \texttt{/skill-update \{source\_role\}}\;\text{（回寫 role SKILL.md）} \\
\text{modified} > \text{created} & \to \text{顯示 ⚠️ modified 標記（儀表板指示器，非升格觸發）}
\end{cases}$$
## Step 4: GateHint
$$\text{GateHint} = \text{Glob}(\texttt{.ai-core/tasks/\{T\}/agents/*.md}) \to \text{ReadStatus} \to \text{PhaseEval} \to \text{NextAction}$$
$$\text{PhaseEval} = \begin{cases}
\emptyset & \to \texttt{→ 建議：agent-create + agent-role-planning 開始規劃} \\
\exists\; a: a.role = planning \wedge a.status \neq completed & \to \texttt{→ 建議：繼續執行 agent-role-planning} \\
\forall\; a_{planning}: a.status = completed \wedge \exists\; a_{exec}: a.status = in\_progress & \to \texttt{→ 執行中，繼續} \\
\forall\; a_{planning}: a.status = completed \wedge \nexists\; a_{exec} & \to \texttt{→ 建議：agent-role-execution 或 agent-role-sese} \\
\forall\; a: a.status \in \{completed,\; failed\} & \to \texttt{→ 所有 agents 已完成，task 可考慮封存}
\end{cases}$$
$$\text{planning agent 識別} = \text{Glob}(\texttt{.ai-core/tasks/\{T\}/agents/planning*.md}) \wedge \text{frontmatter.role} = planning \quad \text{（雙重確認）}$$
$$\text{failed 提示} : |\{a \mid a.status = failed\}| > 0 \to \texttt{⚠️ \{N\} 個 agents failed，確認是否需重新執行}$$
```
→ Next Action: {建議指令}
```
## Step 5: ItemHint
$$\text{ItemHint} = \text{Read}(\text{TASKLIST.json}) \to \text{ItemState} \to \text{NextCommand}$$
$$\text{ItemState} = \begin{cases}
\text{items} = \emptyset & \to \texttt{→ 使用 /task-update item add 新增工作項目} \\
\exists\; \text{pending item} & \to \text{NextCommand}(\text{items[current\_index]}) \\
\text{all completed} & \to \texttt{→ /task-archive \{T\}}
\end{cases}$$
$$\text{NextCommand}(item) = \begin{cases}
\exists\; item.workflow & \to \texttt{/task-run -w \{W\} -t \{T\}} \\
\exists\; item.agent   & \to \texttt{/task-run -a \{A\} -t \{T\}} \\
\text{otherwise}       & \to \texttt{/task-run -r \{inferred-role\} -t \{T\}}
\end{cases}$$
```
→ Run Next:  /task-run {flags} -t {T}   ← {item title}
```

---
$$\delta(\text{task-read}) = \text{Locate} \to \text{Aggregate}(\text{TASKLIST} + \text{TASK} + \text{HierarchyContext}(parent + children) + \text{ExecutionArtifacts}(\{agents/,\; workflows/\})) \to \text{Dashboard} \to \text{GateHint}(\text{PhaseEval} \to \text{NextAction}) \to \text{ItemHint}(\text{NextCommand}[item.workflow \mid item.agent \mid \text{role}])$$
