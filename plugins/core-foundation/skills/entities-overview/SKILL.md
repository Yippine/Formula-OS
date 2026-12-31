---
name: entities-overview
description: "維護 ai-core-tasks-master-overview.md（+t/-t task；依緊急度排序）。"
argument-hint: "[+t|-t|--add-task|--remove-task] NAME [fields...]"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: []
related: []
type: tool
context-cost: heavy
scope: core
---
# Overview Update
## 定義
$$\text{OverviewUpdate} = \text{OpResolve} \to \text{PathResolve} \to \text{ArgParse} \to \text{ProjectResolve} \to \text{ReadFile} \to \text{TableEdit} \to \text{MetaUpdate} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{add 依 UrgencyRank 排序插入、remove 以 col2＝name 精確找列，找不到即中止回報；∵ 總表順序即緊急度；執行者＝自律（Edit）}$$
$$R_2:\;\text{name 只能 [a-z0-9-]，不含中文、不用無語意拼音；∵ name 為跨實體 slug；執行者＝自律}$$
$$R_3:\;\text{program_base 取不到即 ABORT，不臆測路徑；∵ 寫錯檔無法察覺；執行者＝自律}$$
## 架構
無腳本／hook；純流程 skill，直接 Edit `ai-core-tasks-master-overview.md`，專案名查 `.ai-core/projects/{P}/PROJECT.md`，任務查 `.ai-core/tasks/`。
## Step 1: OpResolve
$$
\text{Op} \times \text{Target} = \begin{cases}
\texttt{+t} \mid \texttt{--add-task} & \to add \times task \\
\texttt{-t} \mid \texttt{--remove-task} & \to remove \times task \\
\texttt{+} \mid \texttt{-} & \to \{add \mid remove\} \times task
\end{cases}
$$

$$\text{Name} = \text{args}[1] \mid \text{args}[\texttt{--name}] \mid \text{Ask}$$

$$T(name) = \text{Glob}(\texttt{.ai-core/tasks/\{name\}/} \mid \texttt{.ai-core/tasks/archived/*/\{name\}/})$$

$$T = \emptyset \to \text{中止} + \text{回報「entity 未找到」}$$
## Step 2: PathResolve
$$\text{program\_base} = \text{args}[\texttt{--program}] \mid \texttt{\$AI\_CORE\_REPOS\_DIR}\;（\texttt{.ai-core/config/.env}）\mid \textbf{ABORT}（\text{不臆測路徑}）$$

$$\text{path} = \text{args}[\texttt{--file}] \mid \texttt{CWD/.ai-core/notes/work/references/ai-core-tasks-master-overview.md}$$
## Step 3: ArgParse（add op 時）
**add-task 欄位**（`--urgency --desc --category [--status] [--blocked-by] [--parallel] [--project] [--notes]`）：

$$\text{Row}_{task} = \{urgency,\; name,\; desc,\; category,\; status,\; blocked\_by,\; parallel,\; project,\; notes\}$$

$$\text{Defaults}_{task}: \{status \to \text{待推進},\; blocked\_by \to \text{—},\; parallel \to \text{—},\; project \to \text{—},\; notes \to \text{""}\}$$
## Step 4: NameValidation（add op 時）
$$\text{NameRule}: name \in [a-z0-9\text{-}]^+ \quad \text{（全小寫英文 + 數字 + 連字號）}$$

$$
\text{Validate}(name) = \begin{cases}
\exists\;\text{中文字符} & \to \text{中止} + \text{回報「name 不可含中文」} \\
\exists\;\text{漢語拼音}\;(\text{如 } chengdu \text{ 為合法英文城市名，} xiaohongshu \text{ 為拼音，不可用}) & \to \text{警告} + \text{建議英文替代詞} \\
\text{Pass} & \to \text{繼續}
\end{cases}
$$

> 判斷準則：**國際通用英文詞**（Chengdu, Chongqing, Douyin ×→ RedNote/TikTok）可接受；**純音譯無語意的拼音**（xiaohongshu, zhongtai, gongneng）不可用，應替換為語意明確的英文詞。
## Step 5: ProjectResolve（add op 時）
$$
\text{ProjectResolve}(P) = \begin{cases}
\sim P \vee P = \text{—} & \to \text{—} \\
\exists\;\texttt{.ai-core/projects/P/PROJECT.md} & \to \text{Read}(\text{frontmatter.name}) \\
\nexists & \to P \quad \text{（原值回退）}
\end{cases}
$$

> slug lookup：先嘗試 `.ai-core/projects/{P}/`，若 P 為顯示名稱則 Glob 掃描 frontmatter.name 匹配。
## Step 6: ReadFile
$$\text{Read}(\text{path}) \to \text{ParseSections}(\texttt{\#\# Tasks})$$
## Step 7: TableEdit
### remove（任意 target）
$$
\text{FindRow}(\text{col2} = name) \to \begin{cases}
\exists & \to \text{Edit}: old\_string = \{row\backslash n\},\; new\_string = \text{""} \\
\nexists & \to \text{中止} + \text{回報「未找到 \{name\}」}
\end{cases}
$$
### add-task（依緊急度排序插入）
$$\text{UrgencyRank} = \{\text{🟠 中高} \to 1,\; \text{🟡 中} \to 2,\; \text{🟢 低} \to 3,\; \text{🔵 個人} \to 4\}$$

$$
\text{InsertPoint} = \begin{cases}
\exists\; r: \text{UrgencyRank}(r) > \text{UrgencyRank}(new) & \to \text{InsertBefore}(r_{\text{first}}) \\
\nexists & \to \text{AppendAfterLastRow}(\text{Tasks section})
\end{cases}
$$

$$\text{InsertBefore}(r): \text{Edit}: old\_string = \{r\},\; new\_string = \{new\_row\}\backslash n\{r\}$$

$$\text{Row}_{task} = \texttt{| \{urgency\} | \{name\} | \{desc\} | \{category\} | \{status\} | \{blocked\_by\} | \{parallel\} | \{project\} | \{notes\} |}$$
## Step 8: MetaUpdate
$$\texttt{modified: \{prev\}} \xrightarrow{\text{Edit}} \texttt{modified: \{today\}}$$
## Step 9: Confirm
```
✅ entities-overview: {op}

Name:    {name}
Table:   Tasks
Project: {project | —}
Rank:    {urgency}
File:    {path}
Action:  {inserted before "{row}" | appended | removed}
```

$$\delta(\text{entities-overview}) = \text{OpResolve}(\{+,-,+t,-t\} \mid \text{long-form};\; \texttt{+/-} \to task) \to \text{PathResolve}(\text{CWD} \mid program\_base) \to \text{ArgParse}(\text{Row}_{op} + \text{Defaults}) \to \text{NameValidation}([a-z0-9\text{-}]^+;\;\sim\!\text{中文};\;\sim\!\text{拼音}) \to \text{ProjectResolve}(\texttt{.ai-core/projects/} \mid \text{fallback}) \to \text{ReadFile} \to \text{TableEdit}(\text{SortInsert} \mid \text{FindRemove}) \to \text{MetaUpdate} \to \text{Confirm}$$
