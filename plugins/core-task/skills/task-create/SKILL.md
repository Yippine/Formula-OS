---
name: task-create
description: task-create
desc-omitted: grammar
argument-hint: '[task-name] [--title "中文顯示名"] [--parent {parent-task-name}] [--item {item-id}]'
layer: 2
user-invocable: true
blocked-by: [tasks-contract]
blocks: []
references: []
related: [task-read, task-update]
type: crud
context-cost: medium
scope: core
---
# Task Create
## 定義
$$\text{TaskCreate} = \text{NameResolve} \to \text{ConflictCheck} \to \text{FileInit} \to \text{ContextCapture?} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{Name}=\texttt{\{yyMMdd\}-\{slug\}}（\text{IdFormatLaw}）；\;∵\;\text{task／ACS 同格式才能對應同卡}；\;\texttt{h28}$$
$$R_2:\;\text{Depth}(\text{Parent})\ge3\to\text{拒絕}；\;\texttt{--item}\Rightarrow\texttt{--parent}\;\text{必填}；\;∵\;\text{巢狀過深不可讀，item 升格需有父 task}；\;\text{自律}$$
$$R_3:\;name\in items[I].linked\_tasks\to\text{略過並通知}；\;\text{升格後}\;items[I].status=in\_progress；\;∵\;\text{同一 item 不重複升格}；\;\text{自律}$$
$$R_4:\;\text{期限}\to\text{先建日曆事件}（\text{event-sync create}）\text{再寫}\;\texttt{event:}\;（\text{DeadlineLaw}）；\;∵\;\text{calendar 是期限唯一來源}；\;\text{自律}$$
$$R_5\;(\text{TaskSoloLaw}):\;task\;\text{恆為 solo（無模式欄位）}；\;\text{綁 ACS}\to\text{同卡關係}，\;\text{被 hub 收錄}\to\text{hub cards 列入}，\;\text{被接管}\to\text{該卡 ACS 的}\;\texttt{hub\_managed}\;\text{旗標}；\;∵\;\text{三者皆關係、非 task 模式}；\;\text{自律}$$
$$\text{併入已有 ACS 的卡}\to\text{新 task 須設}\;\texttt{parent}\;\text{指向卡內主 task（與 ACS 同名者），父子只標 parent（CardNameLaw／ParentOnlyLaw，SSOT＝hub-cards-ledger）}$$
## 架構
`references/file-templates.md`（TASKLIST.json／TASK.md 範本、Confirm 範本）；`sessions-contract/references/hub-cards.formula.md`＋`card_open.py`（查卡與初始化）；`/entities-overview +t`（Step 6）；`persona_paths.py`（hook，見檔末〈跨包 hook 定位〉）。
## Step 1: NameResolve
$$\text{Name} = \text{args}[0] \mid \text{依需求取 slug}$$
$$\text{format}: \texttt{\{yyMMdd\}-\{slug\}}\;（\text{IdFormatLaw，SSOT＝sessions-contract §一：yyMMdd＝建立當下本機日期；slug＝英文 kebab-case} \leq 40；\text{同日撞名加}\;\texttt{-2}、\texttt{-3}）$$
$$\text{Name} \to \text{args}[0]\;\text{已帶 6 位日期前綴則原樣用，否則補當日}\;\texttt{\{yyMMdd\}-}；\;\text{綁既有 ACS（同卡）時 slug 預設沿用該 ACS 的 slug}；\;\text{h28 擋不合格的新建 task 目錄}$$
$$\text{Title} = \text{args}[\text{--title}] \mid \text{依需求取中文顯示名}$$
$$\text{Parent} = \text{args}[\text{--parent}] \mid null$$
$$(\text{Parent} \neq null) \to \text{ValidateParent}: \begin{cases}
\texttt{.ai-core/tasks/\{parent\}/} \text{ 存在} & \to \text{繼續} \\
\text{Depth}(\text{Parent}) \geq 3 & \to \text{錯誤：已達 max depth 3，禁止繼續嵌套}
\end{cases}$$
$$(\texttt{--item}\;I) \Rightarrow \texttt{--parent}\;\text{必填} \to \text{ItemPromote}（\text{見 Step 3b}）$$
## Step 2–3: ConflictCheck／FileInit
先讀 `ai-core-contract/references/entity-write.formula.md`，初始化仍走 `card_open.py`。後續補入 TASK.md 的欄位、正文與索引用 `replace`，新參考檔用 `create`。父任務 LinkAppend 經 `tasklist_io.py` 持鎖合併。
依 `sessions-contract/references/card-task-law.formula.md` φ₀ 分流，先 `card_open.py find`，再 `open --level task|card --title "標題" --slug {slug}`，預覽後加 `--apply`。依 Step 4 分解的待辦用重複的 `--item "標題"` 帶入（與本 skill 的升格參數不同）。初始化沿用 `references/file-templates.md` 與 PersonaTagLaw；既有檔不覆蓋，子 task 另補 parent。
## Step 3b: ItemPromote（`--parent P --item I`：item 升格子 task）
$$\text{ItemPromote} = \text{Read}(\texttt{tasks/\{P\}/TASKLIST.json}.items[I]) \to \text{DuplicateCheck} \to \text{TASK.md}\{parent{=}P,\;origin{=}\texttt{"task:\{P\}:\{I\}"},\;\text{業務增量}\Leftarrow item.title\} \to \text{LinkAppend}$$
$$\text{DuplicateCheck}: R_3；\;\exists\;\text{語意相似者} \to \text{警告後問：跳過或仍新增}$$
$$\text{LinkAppend}: items[I].linked\_tasks \mathrel{+}= name；\; items[I].status = in\_progress；\; modified = today$$
$$(\text{item 純 shallow}) \to \text{提示：advance 推進即可，不一定要升格}$$
## Step 4: ContextCapture（可選）
$$(\text{user 提供對話上下文} \vee \text{本次建立源自 research / 討論}) \to \text{ContextCapture}(\text{ctx})$$
$$\text{ContextCapture}(\text{ctx}) = \text{References} \to \text{ItemSeed?} \to \text{ContentFill?}$$
**References**（恆執行）：
$$\text{Extract}(\{重點,\;細節,\;脈絡,\;思路\}) \to \text{mkdir\_p}(\texttt{references/}) \to \text{FileWrite}(\texttt{references/\{slug\}.formula.md}) \to \text{FrontmatterUpdate}(\text{TASK.md.references}[])$$
$$\text{slug} = \{topic\text{-}kebab\},\quad \text{RefFile} = frontmatter(\{source\text{: conversation},\;date,\;topic\}) + \text{FormulaBody}(\{重點資訊,\;細節處理,\;前後脈絡,\;完整思路\})$$
**ItemSeed**：有工作分解時回 Step 2–3 補 item，同標題不重加。
**ContentFill**（∃ 欄位脈絡時執行）：
$$\exists\;\text{欄位脈絡} \to \text{Fill}\begin{cases}
\text{deliverable} & \text{明確交付物描述} \\
\text{priority}    & P0 \mid P1 \mid P2 \mid P3 \\
\text{event}       & \text{明確期限 → } R_4\text{（先建 Formula OS 日曆事件，成功後寫 event: task-\{name\}-deadline）}
\end{cases} \to \text{Patch}(\text{TASK.md})$$
$$\sim(\text{user 提供上下文} \vee \text{本次源自調研討論}) \to \text{跳過 ContextCapture}$$
## Step 5: Confirm
> **StrongRef**：What＝Confirm 輸出範本／When＝Step 5 Confirm 回報時／**MUST** 讀取 `references/file-templates.md` §Confirm 輸出範本 套用。
使用者指定併入既有卡的子 task 仍依 ParentOnlyLaw，以 `cards set {repo} {card} Task {name} --append --apply` 追加，遵守共編律與 SecretGate。
## Step 6: OverviewSync（自動鏈）
### 6a: ReadOverview
$$\text{ReadOverview} = \text{Read}(\texttt{.ai-core/notes/work/references/ai-core-tasks-master-overview.md}) \to \text{Parse}(\text{Tasks.類別 distinct values})$$
$$\text{CategoryRef} = \text{distinct}(\text{Tasks.類別 column}),\quad \text{可擴充（不限於現有）}$$
### 6b: FieldResolve
$$
\text{Fields} = \begin{cases}
\texttt{--urgency} & \to \text{TASK.md.priority} \to \{P1\star \to \texttt{🟠 中高},\; P2 \to \texttt{🟡 中},\; null \to \texttt{🟡 中}\} \\
\texttt{--desc} & \to \text{TASK.md.title} \\
\texttt{--category} & \to \text{Infer(task name + title, against CategoryRef)；}\sim\text{fit} \to \text{新類別（合理命名）} \\
\texttt{--project} & \to \text{TASK.md.parent} \mid \text{—} \\
\texttt{--blocked-by} & \to \text{TASK.md.blocked\_by}[0] \mid \text{—} \\
\texttt{--notes} & \to \text{脈絡摘要（有則填，否則省略）}
\end{cases}
$$
### 6c: Invoke
$$\text{OverviewSync}(+t) = \text{/entities-overview}\; \texttt{+t}\; \{name\}\; \text{[resolved fields from 6b]}$$
$$\delta(\text{task-create}) = \text{NameResolve}(\text{parent?} + \text{depth-check}) \to \text{ConflictCheck} \to \text{FileInit}(TASK.md_{17\text{fields}} + TASKLIST.json) \to \text{ItemPromote?} \to \text{ContextCapture?}(\text{References} \to \text{ItemSeed?}[\text{items}[] + \text{total\_count}] \to \text{ContentFill?}[\text{deliverable} \mid \text{priority} \mid \text{deadline}]) \to \text{Confirm} \to \text{ReadOverview} \to \text{FieldResolve} \to \text{OverviewSync}(+t)$$
## 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）
> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
