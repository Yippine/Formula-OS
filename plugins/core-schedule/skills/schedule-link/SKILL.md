---
name: schedule-link
description: "連結 OS 排程與 task／heartbeat／bot（drives 預留）。"
argument-hint: "[slug] [target ...]"
user-invocable: true
layer: 2
blocked-by: []
blocks: []
references: [schedule-contract]
related: [schedule-sort]
type: crud
context-cost: light
disable-model-invocation: false
scope: core
---
# Schedule Link
## 定義
$$\text{ScheduleLink} = \text{SourceResolve} \to \text{TargetClassify} \to \text{DryRun} \to \text{BiLink} \to \text{Confirm}$$
## 規則
$$R_1: \text{BiLink}\Leftarrow\text{DryRun 通過}；\;∵\;\text{雙向 frontmatter patch 寫錯難回溯}；\;\text{schedule.py link --dry-run}$$
$$R_2: T = \begin{cases} \texttt{.ai-core/\{tasks,projects,repos,schedule,sessions,plugins\}/…} & \to related \leftrightarrow\;\text{雙向（對端 frontmatter 行級 patch）} \ \texttt{.ai-core/\{notes,memory,info\}/…} & \to references\;\text{單向} \ \texttt{bot:\{slug\}} \mid \texttt{skill:\{name\}} \mid \texttt{script:\{path\}} \mid \texttt{hook:\{path\}} & \to drives\;\text{單向（被發動對象）} \end{cases}$$
$$R_3: \text{重複檢查}: T \in S.\{related, references, drives\} \to \text{跳過}$$
## 架構
`schedule-contract/scripts/schedule.py link` → `schedule/{slug}.md` frontmatter（related／references／drives）與對端 tasks／projects／bot；相鄰 `schedule-sort`
## 流程
## Step 2: TargetClassify（LinkLaw）
- 心跳：連 `.ai-core/tasks/260101-demo-bb9f3c` 與 `.ai-core/schedule/heartbeat-pacemaker`。
- bot：實體未建前寫 `bot:{slug}` 預留；bot 實體建立後由其 link skill 補 `scheduled_by` 反向。
## Step 3–4: DryRun → BiLink
```bash
python3 "${CLAUDE_SKILL_DIR}/../schedule-contract/scripts/schedule.py" link {slug} {target...} --dry-run
python3 "${CLAUDE_SKILL_DIR}/../schedule-contract/scripts/schedule.py" link {slug} {target...}
```
$$\delta(\text{schedule-link}) = \text{SourceResolve} \to \text{Classify}(related \leftrightarrow \mid references \to \mid drives \to) \to \text{DryRun} \to \text{BiLink} \to \text{Confirm}$$
