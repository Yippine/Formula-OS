---
name: event-sort
description: event-sort
desc-omitted: grammar
argument-hint: [filter: timeline|quadrant|date-range|status|--all]
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [events-contract, event-link]
related: []
type: crud
iteration: eternal
context-cost: light
scope: core
---

# Event Sort
## 定義
$$\text{EventSort} = \text{Scan} \to \text{Aggregate} \to \text{Group}(\text{mode}) \to \text{Display} \to \text{GenerateIndex}$$
## 規則
$$R_1:\;\text{event-sort 為純生成：只寫 events/index.json（T3 derived），不修改任何來源檔}；∵\;\text{衍生物可隨時重建、來源為唯一真相}；\text{自律（Step 5）}$$
$$R_2:\;\text{預設只顯示近 30 天 active；archived 須 --all；deadline 僅取未遷移舊欄，主管日曆 vp 不進工時表}；∵\;\text{鏡像量大且 Google 事件已是期限本身}；\text{自律（DeadlineLaw／OwnSourceLaw）}$$
## 架構
`.ai-core/events/**`（含 archived）＋`.ai-core/tasks/**/TASK.md`（舊 deadline）→ `events/index.json`；下游＝event-read、web UI、entity-recommend。
## Step 1: Scan（三來源，並行）

$$\text{Source}_1 = \text{Glob}(\texttt{.ai-core/events/\{yyMMdd\}/*.md}) \cup \text{Glob}(\texttt{.ai-core/events/archived/\{yyMMdd\}/*.md}) \to \text{ReadFrontmatter}$$

$$\text{Source}_2 = \text{Glob}(\texttt{.ai-core/tasks/**/TASK.md}) \to \text{GrepDeadline}(\text{frontmatter.deadline})\quad\text{（僅未遷移的舊欄；已遷移的期限本身就是 Source}_1\text{ 的 Formula OS 事件，DeadlineLaw）}$$

> 鏡像量大（Google 5 本日曆約千筆）：timeline 預設只列近 30 天 active；要看某本日曆用 `gcal.calendar` 篩（如 `formula-os`），主管日曆 `vp` 不進工時表（OwnSourceLaw）。

## Step 2: Aggregate

$$\text{UnifiedEntry}(src) = \{datetime,\; title,\; type,\; status,\; file,\; archived,\; tags?\}$$

$$\text{title} = \begin{cases}
\text{frontmatter.title} & src = \text{Source}_1 \quad \text{（必填，直接使用）} \\
\text{frontmatter.title} \mid \text{frontmatter.task\_name} & src = \text{Source}_2 \quad \text{（EntityDisplayLaw fallback）} \\
\text{frontmatter.title} \mid \text{frontmatter.period} & src = \text{Source}_3 \quad \text{（EntityDisplayLaw fallback）}
\end{cases}$$

$$\text{type} = \begin{cases}
\texttt{event} & src = \text{Source}_1 \\
\texttt{task-deadline} & src = \text{Source}_2 \\
\end{cases}$$

$$\text{archived} = \begin{cases}
true & \text{file path} \ni \texttt{archived/} \\
false & \text{otherwise}
\end{cases}$$

## Step 3: Group（依 mode）

$$\text{Mode} = \begin{cases}
\text{timeline} & \text{依 datetime 升序（預設，顯示近期 30 天 active）} \\
\text{quadrant} & \text{QuadrantMatrix}(axis_1 \times axis_2) \\
\text{status} & \text{按 planned / ongoing / done 分組} \\
\text{date-range} & \text{依 args 指定日期範圍過濾}
\end{cases}$$

**quadrant 模式**（Law 9 sort象限律）：

$$\text{QuadrantMatrix}: axis_1 \times axis_2 \quad \text{（軸自適應：AI 語境推薦 or 使用者指定，預設：緊急 × 重要）}$$

$$\text{Urgency}(e) = \frac{1}{\text{days\_until}(e.datetime) + 1} \quad \text{（越近越緊急）}$$

$$\text{Importance}(e) = \text{status\_score}(planned=3,\; ongoing=5,\; done=1) + \text{LinkDensity}(e.related\_*)$$

## Step 4: Display

> **顯示律**：預設只顯示 active 事件；`--all` flag 時一併顯示 archived（標記 🗄）。

```
📅 Event Timeline  [{mode}]  Sources: {N_event} events / {N_task} task-deadlines

Upcoming (30d):
  2026-04-10 09:00  週會                           [event]     planned   1h
  2026-04-15        260101-demo-f92ef3 deadline [task]      in_prog   —

Summary: {N_active} active  │  {N_archived} archived

→ event-create 新增事件
→ event-update 修改狀態
```

## Step 5: GenerateIndex

$$\text{生成 events/index.json（T3 derived，全量含 archived）}$$

```json
{
  "generated_at": "{ISO 8601 +08:00}",
  "total": {N},
  "total_archived": {M},
  "sources": { "events": N1, "tasks": N2 },
  "entries": [ ... ]
}
```

> entries 按 datetime 降序排列（newest first）。archived entries 的 `"archived": true`，web UI 依此欄位篩選。event-sort 為純生成操作，不修改任何來源檔案。

$$\delta(\text{event-sort}) = \text{Scan}(\text{三來源全量}) \to \text{Aggregate}(UnifiedEntry + archived + \text{title fallback}(\text{EntityDisplayLaw})) \to \text{Group}(timeline \mid \text{QuadrantMatrix}(\text{自適應})) \to \text{Display}(--all) \to \text{GenerateIndex}(\texttt{events/index.json},\; \text{全量})$$
