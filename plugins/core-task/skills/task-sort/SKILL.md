---
name: task-sort
description: task-sort
desc-omitted: grammar
argument-hint: "[sort-by: status|deps|date|quadrant|tree] [--archived | --all]"
user-invocable: true
layer: 2
blocked-by: []
blocks: []
references: [task-link, tasks-contract]
related: [entities-sync, graph-query]
type: crud
context-cost: light
scope: core
---
# Task Sort
## 定義
$$\text{TaskSort} = \text{GraphPriority}(\text{list --label task}\;\xrightarrow{exit\;1\vee3}\;\text{Fallback}) \to \text{ListAll} \to \text{ReadMeta} \to \text{Classify} \to \text{Display}$$
## 規則
$$R_1:\;\text{GraphPriority}\;exit\,1\vee3\Rightarrow\text{Fallback 到 glob＋逐檔讀}；\;∵\;\text{圖是加速層，非真相源}；\;\text{自律}$$
$$R_2:\;\texttt{index.json}\perp\text{display flag}，\text{恆全量寫入 AllTasks（active＋archived）}；\;∵\;\text{索引是跨任務聚合快照，不隨顯示範圍縮}；\;\text{indexer}$$
$$R_3:\;\text{due}(t)=\text{calendar 事件 datetime}\,（\text{DeadlineLaw}）\mid t.deadline（\text{未遷移退回}）；\;∵\;\text{期限唯一來源}；\;\text{build-index.py}$$
$$R_4:\;\text{索引邏輯 SSOT 在}\;\texttt{ai\_core\_indexer.py}，\text{本 skill 只呼叫}；\;∵\;\text{避免邏輯兩處漂移}；\;\text{自律}$$
## 架構
`graph-query list --label task`（Step 0）→ 失敗 fallback glob；`graph-rebuild/scripts/ai_core_indexer.py --entity task --incremental` → `.ai-core/tasks/index.json`；`scripts/`；references＝task-link、tasks-contract；related＝entities-sync、graph-query。
## Step 0: GraphPriority（I04 additive・圖優先，未動 ListAll/ReadMeta 邏輯）
$$\text{Bash}(\texttt{graph-query list --label task}) \to \begin{cases} exit\;0 \vee 4 & \to \text{以回傳 nodes[].properties（status/priority/blocked\_by/parent）取代 Step 2 ReadMeta 之逐檔讀} \\ exit\;1 \vee 3 & \to \text{Fallback：直接進入 Step 1 現行 ListAll+ReadMeta（glob+逐檔讀）} \end{cases}$$
## Step 1: ListAll（Law 10 全量律）
$$\text{ActiveTasks} = \{d \mid d \in \texttt{.ai-core/tasks/*/},\; d \neq \texttt{archived/}\}$$
$$\text{ArchivedTasks} = \{d \mid d \in \texttt{.ai-core/tasks/archived/*/}\}$$
$$\text{AllTasks} = \text{ActiveTasks} \cup \text{ArchivedTasks}$$
$$\text{DisplayPool} = \begin{cases}
\texttt{--archived} & \to \text{ArchivedTasks only} \\
\texttt{--all} & \to \text{AllTasks} \\
\text{no flag} & \to \text{ActiveTasks only}
\end{cases}$$
## Step 2: ReadMeta（並行）
$$\forall t: \text{Meta}(t) = \text{TASKLIST.json} + \text{TASK.md} \to \{status,\; blocks,\; blockedBy,\; current\_index,\; total\_count,\; created,\; parent,\; title\}$$
## Step 3: Classify
$$\text{ReadyToStart}(t) = (t.status = \text{pending}) \land (t.blockedBy = \emptyset \lor \forall b: b.status = \text{completed})$$
$$\text{sort-by} = \begin{cases} \text{status} & \text{in\_progress → pending-ready → pending-blocked → completed（預設）} \\ \text{deps} & \text{拓撲排序，無依賴優先} \\ \text{date} & \text{created 升冪} \\ \text{quadrant} & \text{緊急度} \times \text{重要度 四象限（Eisenhower）} \\ \text{tree} & \text{根任務照 status 排序；子任務以 ↳ 縮排緊接父任務之後（max depth 3）} \end{cases}$$
**quadrant 模式**（預設軸：urgency × importance）：
$$\text{Urgency}(t) = \begin{cases} \text{high} & t.status = in\_progress \vee \text{ReadyToStart}(t) \vee \text{due}(t) - \text{today} \leq 3d \\ \text{low} & t.blockedBy \neq \emptyset \vee t.status = completed \end{cases}$$
$$\text{due}(t) = \text{fos-index}[t.event].datetime \;(\text{calendar 為期限唯一來源，DeadlineLaw}) \mid t.deadline\;(\text{未遷移退回})；\;\texttt{build-index.py}\;\text{寫入 index 的 }\texttt{due}\text{／}\texttt{event}\text{ 欄}$$
$$\text{Importance}(t) = \begin{cases} \text{high} & |t.blocks| > 0 \quad \text{（下游依賴此任務）} \\ \text{low} & |t.blocks| = 0 \end{cases}$$
$$\text{Quadrant} = \begin{cases} \text{Q1: 緊急 + 重要} & \to \text{立即執行} \\ \text{Q2: 不緊急 + 重要} & \to \text{計劃執行} \\ \text{Q3: 緊急 + 不重要} & \to \text{消除阻塞} \\ \text{Q4: 不緊急 + 不重要} & \to \text{候封存} \end{cases}$$
## Step 4: Display
```
📋 Tasks Overview  ({N} tasks)

🔄 In Progress (N)
  ▸ {title | task_name}  [{current}/{total}]  {tasks[current]}

⏳ Pending – Ready (N)
  ▸ {title | task_name}  [{total} increments]

🚫 Pending – Blocked (N)
  ▸ {title | task_name}  ← waiting: {blockedBy[]}

✅ Completed (N)
  ▸ {title | task_name}
```
$$(\text{sort-by} \neq tree): parent(t) \neq null \to \text{行末追加 ↳ child of \{parent\}}$$
$$(\text{sort-by} = tree): \text{根任務列出} \to \text{子任務以「  ↳」縮排緊接其後（max depth 3）}$$
## Step 5: GenerateIndex（Law 10 IndexLaw，I₁ 改接統一 indexer）
$$\text{index.json} \perp \text{display flag},\quad \text{全量寫入 AllTasks（active + archived）}$$
$$\text{Bash}(\texttt{python3 "\$I" --entity task --incremental})$$
> I 定位（indexer 屬 core-foundation 包 graph-rebuild/scripts，與本包不同包，PackageLocalLaw）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; I=$(xpkg graph-rebuild scripts/ai_core_indexer.py) || exit 3`（XpkgSh v1，i68 R1：原 `ls … | head -1` 在外掛佈局取到快取最舊版；找不到 → XPKG_MISSING 停）
> 輸出格式（unchanged，SSOT 邏輯已抽至腳本，本 skill 只負責呼叫）：
> ```json
> { "generated_at": "{ISO 8601 +08:00}", "total_active": 0, "total_archived": 0,
>   "entries": [{ "task_name": "", "title": "", "status": "", "priority": "",
>     "parent": null, "archived": false, "created": "", "tags": [] }] }
> ```
> 寫入 `.ai-core/tasks/index.json`（跨任務聚合快照，不重複 per-task TASKLIST.json 職責）

$$\delta(\text{task-sort}) = \underbrace{\text{GraphPriority}(\texttt{graph-query list --label task} \xrightarrow{exit\,1\vee3} \text{Fallback})}_{\text{I04 additive}} \to \text{ListAll}(\text{DisplayPool}[--archived|--all|\text{no flag}]) \to \text{ReadMeta}(TASKLIST + TASK) \to \text{Classify}(\text{ReadyToStart}) \to \text{Sort}(status \mid deps \mid date \mid \text{QuadrantMatrix}(\text{urgency} \times \text{importance}) \mid tree) \to \text{Display} \to \text{GenerateIndex}(\texttt{.ai-core/tasks/index.json}[archived])$$
