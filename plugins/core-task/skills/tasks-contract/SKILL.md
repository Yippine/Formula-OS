---
name: tasks-contract
description: "Entity Contract Layer 0：task 實體憲法（TASK.md schema/lifecycle律/嵌套律depth≤3）。Auto-loaded by task-*。"
user-invocable: false
disable-model-invocation: true
layer: 0
blocked-by: []
blocks: [task-create, task-update]
references: [ai-core-contract]
related: [task-archive, task-link, task-read, task-sort]
type: contract
context-cost: heavy
scope: core
---
# Task Contract（Entity-Level Constitutional Law）
## 定義
$$\text{TaskContract} = \text{Schema律} + \text{DirLaw律} + \text{FormulaLaw律} + \text{TaskSkeleton律} + \text{LifecycleLaw律} + \text{NestingLaw律} + \text{AIDecisionLaw律} + \text{LinkLaw律}$$
$$\text{entity}_{task} \triangleq \text{需要被「完成好」的工作單元，判準：有明確交付物} \land \text{需 agent 深度執行}$$
$$\text{parent／child}: \text{長期追蹤、期程、有序清單} = parent\;task\;(\text{TASKLIST items}+\text{子 task})；\;\text{time SSOT} = \texttt{calendar}\;(\texttt{event: \{fos\_id\}})$$
## 規則
$$R_1:\;\forall f\in\text{Frontmatter}:\;f\;\text{恆存在，空時}\in\{\text{""},[],\text{null}\}；\;∵\;\text{機械讀取免判欄位缺席}；\;\text{執行者}=\texttt{task-create}／\texttt{task-update}$$
$$R_2:\;\text{TASKLIST}=\text{log}：\text{item-id 只增不刪（改名條件見 TASKLIST 律）}；\;∵\;\text{檔名前綴即引用}；\;\text{執行者}=\texttt{task-update}$$
$$R_3:\;\text{程式寫 TASKLIST}\equiv\texttt{tasklist\_io.py}\;(\text{TasklistWriteLaw})\wedge\text{各窗分配不同 item-id}；\;∵\;\text{多窗並行複寫會互蓋}；\;\text{執行者}=\texttt{tasklist\_io.py}$$
$$R_4:\;Depth(t)\le3，\text{超過}\Rightarrow\text{建新父實體（project）}\wedge\text{嵌套只用}\;parent\;\text{欄位、目錄保持平坦}；\;∵\;\text{工業三層上限}；\;\text{執行者}=\texttt{task-create}$$
$$R_5:\;\exists\,t\in blocked\_by,\,t.status\ne completed\Rightarrow\neg\,in\_progress；\;∵\;\text{前置未完不得開工}；\;\text{執行者}=\texttt{task-update}$$
$$R_6:\;\texttt{.ai-core/tasks/}\;\text{全為 formula 格式}\wedge\text{Archive}\ne\text{Delete}；\;∵\;\text{可機讀且保留歷史}；\;\text{執行者}=\texttt{task-archive}$$
$$R_7:\;\text{實體判定依 AIDecisionLaw 律，描述模糊}\Rightarrow\text{詢問}；\;∵\;\text{避免誤升格}；\;\text{執行者}=\text{自律}$$
## 架構
`.ai-core/tasks/{name}/`＝TASK.md＋TASKLIST.json＋agents／workflows／references／resources；寫入經 `task-update/scripts/tasklist_io.py`；期限經 `event_sync.py`（calendar）；歸屬＝hub-cards 卡檔；下游 task-create／update／archive／link／read／sort；關聯依 ai-core-contract RelationLaw、agents-contract；無 hook。
## 流程
$$\texttt{task-create}\to pending\to in\_progress\to completed\to\texttt{task-archive}\to archived；\;\text{每輪末}\;\texttt{task-update all}（\text{見下列各律與 LifecycleLaw}）$$
## Schema 律（TASK.md Frontmatter）
$$\text{Frontmatter} = \text{identity} + \text{lifecycle} + \text{classification} + \text{execution} + \text{relations}$$

```yaml
task_name: ""         # kebab-case，唯一識別符，對應目錄名
title: ""             # 中文顯示名，必填（見 EntityDisplayLaw）；空時 fallback 為 task_name
status: pending       # pending | in_progress | completed | archived
priority: null        # P0 | P1 | P2 | P3 | null（null = 未評級）
created: ""           # ISO 8601 +08:00（YYYY-MM-DDThh:mm:ss+08:00）
modified: ""          # ISO 8601 +08:00（YYYY-MM-DDThh:mm:ss+08:00）
parent: null          # null | "{task-name}"（max depth 3，見 NestingLaw）
origin: manual        # manual | ai | "task:{parent}:{item}" | 歷史值 "schedule:…"（見 OriginLaw）
blocked_by: []        # ["{task-name}"]（前置阻塞依賴，未解除前不可 in_progress）
follows_from: null    # null | "{task-name}"（序列依賴，非阻塞，參考用）
references: []        # 設計依據相對路徑列表（spec docs、調研文件）
deliverable: ""       # 交付物一句話描述（有交付物的任務填；可空）
event: null           # 選填 {fos_id}：綁 calendar 事件（期限／時間唯一來源；綁 id 不綁路徑，TimeLaw）
agents: []            # role 名稱列表（對應 agents/{role}.md，lifecycle 見 agents-contract）
workflows: []         # workflow 名稱列表（對應 workflows/{name}.md）
related: []           # 雙向對等連結（任意實體；見 ai-core-contract RelationLaw）
```
$$\text{WorkMode 例外}: \texttt{work\_mode: iterate|review|observe}\;\text{為選填（TASK.md 與 TASKLIST item 同名欄），不受欄位存在律（}R_1\text{）約束；缺}=\text{繼承（item}\to\text{TASK}\to\text{parent}\to\text{project}\to iterate\text{）；寫入走 }\texttt{entity-mark-iterate／entity-mark-review／entity-mark-observe}；\;\text{SSOT}=\texttt{ai-core-contract/references/work-mode.formula.md}$$
$$\text{OwnerLaw}: \text{task 不標 work／life；歸屬}=\text{綁此 task 的卡所在中心卡檔}\;\texttt{hub-cards-\{中心\}.yaml}（\text{sessions-contract hub-ownership.formula.md}）；\;\text{筆記領域}=\text{note 寫入端自定（-n ≻ SESSION.domain ≻ 卡的中心）}；\;\text{舊 TASK.md 殘留 role 欄：讀取端一律忽略，不批次刪}$$
$$\text{OriginLaw}: origin \in \begin{cases}
manual & \text{使用者手動建立} \\
ai & \text{AI 自主判斷建立} \\
\texttt{"task:\{parent\}:\{item\}"} & \text{由 TASKLIST item 升格，透過 task-create --parent --item 執行} \\
\texttt{"schedule:\ldots"} & \text{歷史值：261102 前由已廢期程實體升格或轉入，不再產生}
\end{cases}$$

---
## DirLaw 律（目錄結構）

```
.ai-core/tasks/{name}/
├── TASK.md           ← 固定名稱，formula 格式，任務主體
├── TASKLIST.json     ← increment 索引（AI 自動維護）
├── agents/           ← *.md（代理執行日誌與輸出，按需建）
├── workflows/        ← *.md（工作流定義與執行輸出，按需建）
├── references/       ← 設計依據、調研文件、輸入材料（按需建，git-tracked）
└── resources/        ← 靜態大型資源（PDF、圖表等，按需建）
```
$$\text{Scaffold 律}: \begin{cases}
\text{必建（create 時）} & \to \{TASK.md,\; TASKLIST.json\} \\
\text{按需建（首次寫入時 mkdir -p）} & \to \{agents/,\; workflows/,\; references/,\; resources/\}
\end{cases}$$
$$\text{Archive 律}: task\text{-}archive \to \texttt{.ai-core/tasks/archived/\{yyMMdd\}/\{task\text{-}name\}/},\quad \text{Archive} \neq \text{Delete}$$

---
## TASKLIST 律（Increment Index Schema）
$$TASKLIST.json = \text{task 內的 increment 索引，非全局 task 列表}$$
$$\text{DomainIndexLaw}: TASKLIST.json = T_1\text{（per-entity item list）} \quad \text{命名律：\{ENTITY\}LIST.json，個體目錄內，skills 維護}$$

> **T1 命名不改**：`TASKLIST.json` 的 `-LIST` 後綴是語義資訊（「此 task 的 increment 清單」），非冗餘。禁止改名為 `TASKS.json`（會與「多個 tasks 的域索引」語義混淆）。
> **無 T2 域索引**：task 實體有 per-entity 目錄，可直接 glob 枚舉，不需常駐 `TASKS.json`。
> **T3 域 dump**：web UI 需要時，由 `task-to-json`（待建）按需生成 `.ai-core/tasks/index.json`。

```json
{
  "task_name": "",
  "status": "pending",
  "current_index": 0,
  "total_count": 0,
  "created": "",
  "modified": "",
  "items": [
    {
      "id": "A01",
      "title": "Increment 1：{描述}",
      "status": "pending",
      "notes": ""
    }
  ]
}
```
$$\text{items 欄位律}: \begin{cases}
id & \text{格式 \{L\}\{NN\}（字母=邏輯分組，數字=創建序號；例：A01, B03）} \\
title & \text{increment 一句話描述} \\
status & pending \mid in\_progress \mid completed \\
notes & \text{選填；跨 session 脈絡補充（檔案路徑、判斷依據、特殊注意事項等）}
\end{cases}$$
$$\textbf{TASKLIST append-only律}: \text{TASKLIST 是 log（語意）— item-id 只增不刪、不可改（唯一例外＝純計畫未啟動，見下式）；title / status 可更新（不影響檔名前綴）}$$
$$\text{id穩定律精確觸發}: \begin{cases}
\exists\;\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\text{-}*}\;\text{或}\;\texttt{.ai-core/tasks/\{T\}/workflows/\{item-id\}\text{-}*} & \to \text{嚴格 MUST NOT 改名} \\
\sim\exists\;\text{執行檔案（純計畫未啟動）} & \to \text{可修改，需同步 TASKLIST + 引用}
\end{cases}$$
$$\text{order自由律}: \text{items 陣列順序可隨優先矩陣自由調整；id 獨立分配，不依 list 位置}$$
$$\text{ReorderLaw}: \text{order 由 task-update 每次寫 TASKLIST 後機械重排（緊急×重要；in\_progress}\prec\text{pending}\prec\text{blocked}\prec\text{deferred}\prec\text{completed 沉底）；SSOT}=\texttt{task-update/scripts/tasklist\_reorder.py}；\;current\_index=\text{完成計數，非陣列位置}$$
$$\textbf{ItemStatusLaw}: \text{TASKLIST item status 白名單（\texttt{tasklist\_io.KNOWN\_STATUS}，含歷史值）＋兩個「AI 做完、等你過」中間態，語意照中心白話類型流轉（SSOT＝\texttt{sessions-contract/scripts/hub\_kinds.FLOW}）}：\text{優化 iterate：in\_progress（你沒回＝直接做）}\to\text{completed（做完、不需你動作 → 📣 通知＝最終人審；TypeFlowLaw v2）}\mid\texttt{awaiting\_acceptance}（\text{需你動作 → 📌 待辦}）；\;\texttt{awaiting\_review}\text{ 僅存舊資料}；\;\text{待裁 review：pending（未獲你回覆禁自行啟動）}\to\text{in\_progress（你通過）}\to\text{completed（執行完、不需你動作 → 📣 通知）}\mid\texttt{awaiting\_acceptance}（\text{需你動作 → 📌 待辦}）\to\text{completed}；\;\text{awaiting\_* 由你在卷軸回「過」才 completed、駁回退 in\_progress；待裁 pending 不可直進 awaiting\_acceptance；排序 in\_progress}\prec\text{awaiting\_*}\prec\text{pending；不另造「待你驗收／待審核」卷軸標籤；SSOT}=\texttt{task-update/scripts/tasklist\_io.py（check\_status）}＋\texttt{sessions-contract/scripts/item\_acceptance.py}；\;\text{綁定不依賴中心（ItemUnitLaw）：開發端收工 }\texttt{item\_sync.py}\text{ 把 ⊢ 待批／待裁建成 item（}src\text{、}ptr\text{、}kind{=}review\text{），進場把裁決寫回 status；cancelled＝不做、superseded＝作廢}$$
$$\text{新 item 插入律}: \text{可插入 list 任意位置；id 末尾累加分配（同群 A04；新群 C01）；無需重排既有 id}$$
$$\text{並行安全律}: \text{各視窗分配不同 item-id} \Rightarrow \text{檔名空間完全隔離；唯一需協調資源} = TASKLIST.json$$
$$\textbf{TasklistWriteLaw}: \text{程式寫 TASKLIST}\equiv\texttt{task-update/scripts/tasklist\_io.py}\;\{\texttt{add}\mid\texttt{set}\mid\texttt{rm}\mid\texttt{exec}\}\;（\text{檔鎖}\to\text{重讀最新}\to\text{套變更}\to\text{同目錄暫存檔原子替換；新 id 鎖內取號}）；\;\text{快照式寫入}\;\texttt{save(ours, base)}\to\text{雜湊不同}\Rightarrow\text{三方合併 items（不蓋別窗新增）}；\;\text{AI 直接 Write／Edit TASKLIST.json}=\text{允許}（\text{CC Write 讀後被改即拒、Edit 套在磁碟最新內容}）；\;\text{Bash 自寫 python／shell 寫入}=\text{h18 TasklistWriteGate deny}$$

$$\text{TASKLIST 更新律}: \text{每次完成 increment} \to current\_index \mathrel{+}= 1,\; modified = \text{today}$$

---
## FormulaLaw 律（格式規範）
$$\text{FormulaLaw}: \texttt{.ai-core/tasks/} \to \text{所有 md 均為 formula 格式，無純 NL 文件}$$
$$TASK.md: \begin{cases}
\text{固定名稱（非 *.formula.md）} \\
\text{內容為 formula 格式（frontmatter + formula body）} \\
\text{無需額外 TASK.formula.md}
\end{cases}$$
$$agents/*.md + workflows/*.md: \text{formula 格式，AI 在執行中動態建立}$$

---
## TaskSkeleton 律（TASK.md Body 骨架模板）
$$\text{TaskBody} = \underbrace{Header}_{\text{開場公式}} + \underbrace{BusinessIncrement}_{\text{背景 + 問題 + 建立判準}} + \underbrace{Goal}_{\text{可驗收目標}} + \underbrace{ExecutionOrder}_{\text{執行序列（選填）}} + \underbrace{References}_{\text{參考文件（選填）}} + \underbrace{Deliverable}_{\text{交付物清單}}$$
$$\text{骨架律}: \text{Skeleton} = \underbrace{\text{DNA（最小生成規則）}}_{\text{MECE：核心節永不刪除}} \odot \underbrace{\text{thought-sphere 填充}}_{\text{特化 + 側重 + 子節微調}}$$

```
# {Task Title}

$$\text{Task} = \text{BusinessIncrement} \to \text{PlanningAgent} \to \text{ExecutionAgent} \to \text{Delivery}$$

## 業務增量描述
$$\text{Problem} = \text{現狀缺口} + \text{建立此 task 的判準}$$
[thought-sphere 填充：為何這件事需要 task？解決什麼現狀問題？]

## 目標
[thought-sphere 填充：MECE 列出目標，每條可獨立驗收]

## 執行順序（選填）
$$T_1 \to T_2 \to \ldots \to T_n$$
[按需填充，複雜 task 必填；簡單 task 可省略]

## 參考文件（選填）
[依重要性排序列出參考文件，附說明]

## 交付物
[明確列出 deliverable 清單，對應 frontmatter deliverable 欄位]
```
$$\text{thought-sphere 互動律}: \begin{cases}
\text{可以} & \to \text{側重特定節、加子節、調整呈現順序、跳過不適用節（需標明原因）} \\
\text{不可以} & \to \text{刪除核心節（MECE 保證），骨架是 DNA 非填空表}
\end{cases}$$

---
## LifecycleLaw 律（生命週期）
$$pending \xrightarrow{\text{開始執行}} in\_progress \xrightarrow{\text{交付完成}} completed \xrightarrow{task\text{-}archive} archived$$
$$\text{status 語義}: \begin{cases}
pending & \text{任務已建立，等待 blocked\_by 解除或主動延後} \\
in\_progress & \text{正在執行（含中斷後恢復）} \\
completed & \text{交付物已產出，任務目標達成} \\
archived & \text{封存（Archive} \neq \text{Delete，保留歷史）}
\end{cases}$$
$$\text{BlockedLaw}: blocked\_by \neq [] \land \exists\; t \in blocked\_by,\; t.status \neq completed \Rightarrow \text{禁止轉換至 in\_progress}$$
$$\text{AgentLifecycleDiff}: agent.status \not\ni pending \quad \text{（agent 建立即 in\_progress，無等待狀態；見 agents-contract）}$$
$$\text{RoundLaw}: \text{Round} = \text{AI\_Impl} \to \text{User\_Feedback} \quad \text{（item 內最小迭代單元；item-id 固定，輪次不存 TASKLIST）}$$
$$\text{Round 律}: \begin{cases}
\text{item-id 固定（跨 round 不變）} \\
\text{Round 計數顯式（r\#\# 從 r01 起；所有輸出均含 r\#\#，無 "首輪無前綴"）} \\
\text{每輪末尾 MUST：task-update all（寫入 references/ + 更新 item status）}
\end{cases}$$
$$\text{ContextPressureLaw}: \Theta = \begin{cases}
\Theta_1: \text{context\%} \geq 50\% \vee \text{turns} > 20 & \to \text{AI 建議評估是否切換新對話} \\
\Theta_2: \text{context\%} \geq 60\% & \to \text{AI MUST 主動觸發 task-update all（不等 task-next/使用者）} \\
\Theta_3: \text{context\%} \geq 70\% & \to \text{AI 強制截斷} \to task\text{-}update\;all \to \text{新對話}
\end{cases}$$
$$\geq 80\% \to \text{⛔ 禁區（Claude Code 自動壓縮，語意失真）}$$

---
## NestingLaw 律（嵌套）
$$\text{Depth}(t) = |\{t \to parent(t) \to parent(parent(t)) \to \ldots \to root\}| \leq \text{MaxDepth}(\text{nesting}) = 3 \quad \text{（類比：Epic} \to \text{Story} \to \text{Task，工業三層上限）}$$
$$\text{超過 MaxDepth} \to \text{強制建新父實體（project），禁止繼續嵌套}$$
$$\text{平坦律}: \text{嵌套以 } parent \text{ frontmatter 欄位表達，filesystem 結構保持平坦}$$

---
## AIDecisionLaw 律（AI 決策協議）
$$\text{Decision}(X) = \begin{cases}
task & X \text{ 有明確交付物} \land (X \text{ 需規劃拆解} \lor X \text{ 需 agent 執行}) \\
parent\;task & X \text{ 是一段時期內的有序清單，可按序 advance，無需 agent（TASKLIST items；需深做的 item 升格子 task）} \\
task \text{ 的 increment} & X \text{ 是某個既有 task 的一個執行步驟，非獨立實體} \\
calendar & X \text{ 有具體 datetime（會議、事件），calendar 實體} \\
\text{詢問使用者} & X \text{ 描述模糊，執行深度不明確}
\end{cases}$$
$$\text{詢問語句（模糊時）}: \text{"這件事有明確交付物嗎？還是一段時期要走完的有序清單？"}$$
$$\text{TimeLaw}: \text{TASK.md}\cup\text{TASKLIST item}\cup\text{PROJECT.md} \ni \text{選填}\;\texttt{event: \{fos\_id\}}；\;\text{不加起訖欄；綁 id 不綁路徑（event 改時間會搬檔）}；\;\texttt{deadline} \to \text{Formula OS 日曆事件}（\texttt{fos\_id}=\texttt{task-\{name\}-deadline}）$$

> **DeadlineLaw**：期限也是事件。建期限＝`event_sync.py create --calendar formula-os --fos-id task-{name}-deadline --task {name} --start {日期} --all-day --apply`，成功後 TASK.md 寫 `event: task-{name}-deadline`；消費端（task-sort、card_rank、omega）經 `events/.sync/fos-index.json` 取期限。舊 `deadline:` 欄只剩未遷移 repo 與非日期文字（如「片單用完前」），消費端退回讀它。

---
## LinkLaw 律（雙向連結）
$$\text{LinkLaw}: \text{見 ai-core-contract 五、RelationLaw}$$
$$\text{BiLinkLaw}: \begin{cases}
T \in \texttt{.ai-core/notes/} \mid \texttt{.ai-core/memory/} & \to \text{task}.references \mathrel{+}= [T] \times T.related \mathrel{+}= [\text{task}] \\
\text{其餘實體} & \to \text{task}.related \mathrel{+}= [T] \times T.related \mathrel{+}= [\text{task}]
\end{cases}$$

---
## δ(TaskContract)：Subagent 傳播摘要
$$\delta(\text{TaskContract}) =$$
$$\quad \text{Schema}(16f,\; \text{歸屬}=\text{卡所在中心卡檔}) + \text{Dir}(TASK.md + TASKLIST.json;\; agents/\;workflows/\;references/\;\text{按需}) +$$
$$\quad \text{Lifecycle}(pending \to \cdots \to archived) + \text{Nesting}(\leq 3,\;\text{平坦}) + \text{Decision}(\text{deep} = task;\;\text{shallow} = parent\;task\;item)$$
$$\quad + \text{ItemIdLaw}(\{L\}\{NN\},\;append\text{-}only,\;id\text{精確穩定觸發},\;order\text{自由},\;\text{並行安全})$$
$$\quad + \text{RoundLaw}(\text{Round} = AI\_Impl \to User\_Feedback,\;item\text{-}id\text{固定},\;r\#\#\text{顯式從 r01 起},\;\text{每輪 MUST task-update all})$$
$$\quad + \text{ContextPressureLaw}(\Theta_1 = 50\%\text{建議},\;\Theta_2 = 60\%\text{主動觸發 task-update},\;\Theta_3 = 70\%\text{強制截斷新對話},\;\geq 80\%\text{⛔禁區})$$
