---
name: workflows-contract
description: "Constitutional Contract M5：Workflows DSL/DataFlow律/PhaseReady Gate。Auto-loaded by workflow-*。"
layer: 0
blocked-by: []
blocks: [workflow-audit, workflow-create, workflow-update]
references: [ai-core-contract]
related: [workflow-archive, workflow-link, workflow-read, workflow-role-audit, workflow-role-research, task-run, workflow-sort]
type: contract
context-cost: heavy
user-invocable: false
disable-model-invocation: true
scope: core
---
# Workflows Contract（M5：協作元標準）
## 定義
$$M_5: \text{協作} = \text{Workflow}(\text{entity}) + \text{Pipeline}(\text{DSL}) + \text{DataFlow}(\text{explicit}) + \text{PhaseReady}(\text{gate})$$
## 規則
$$R_1:\;\text{Pipeline 存 DSL，Storage}=\text{DSL}；\;\text{DSL}=source\ne\text{compiled JS}；\;∵\;\text{SSOT 可回溯、禁手改產物}；\;\text{執行者}=\texttt{workflow-dsl-transpiler}$$
$$R_2:\;[sub]\;\text{節點資料只走 Agent prompt 顯式傳遞，禁依賴 conversation history}；\;∵\;\text{Claude SDK 子代理看不到 parent history}；\;\text{執行者}=\text{自律（DataFlow 律）}$$
$$R_3:\;\forall p\in predecessors(a):p.status=completed\;\text{才可執行}\;a；\;∵\;\text{前置未完則下游無輸入}；\;\text{執行者}=\text{PhaseReady Gate}$$
$$R_4:\;\text{item-id}\;\{L\}\{NN\}\;\text{穩定、輪次}\;r\{0n\}\;\text{從 r01 起、並行視窗不撞號}；\;∵\;\text{檔名即引用}；\;\text{執行者}=\texttt{task-run}$$
$$R_5:\;\text{Sub-workflow depth}\le3\wedge[wjs]\;\text{不佔 depth}；\;∵\;\text{嵌套爆炸與回報斷鏈}；\;\text{執行者}=\text{自律（N}_{1\text{-}4}\text{）}$$
$$R_6:\;\text{節點選擇}：Type1\to node/[sub]，Type2/3\to[wjs]；\;∵\;\text{升級須有結構理由}；\;\text{執行者}=\texttt{task-run}$$
$$R_7:\;\text{[wjs] 產物依 TierMap 落路徑}\wedge\texttt{.log}\parallel\texttt{.js}\;\text{同置}；\;∵\;\text{可追溯且免孤兒檔}；\;\text{執行者}=\texttt{workflow-dsl-transpiler}$$
## 架構
workflow 檔＝`.ai-core/tasks/{task}/workflows/{name}.md`（def.md＋log）；DSL→`workflow-dsl-transpiler`→[wjs]；下游 workflow-create／update／audit；執行入口 `task-run`；角色 `workflow-role-*`；無 hook。
## 流程
$$\text{workflow-create}\to\text{DSL 撰寫}\to\text{PhaseReady Gate}\to\text{task-run 執行（node／[sub]／[wjs]）}\to\text{輸出命名與 TierMap 落檔}（\text{細節見下列各章}）$$
## 一、Workflow 實體契約
$$\text{WorkflowPath} = \texttt{.ai-core/tasks/\{task\}/workflows/\{name\}.md}$$
$$\text{frontmatter} \supseteq \{created,\; modified,\; task,\; name,\; type,\; nodes,\; status\}$$
$$\text{type} \in \{solo,\; multi\text{-}agent\},\quad status \in \{pending,\; active,\; completed,\; archived\}$$
$$\text{nodes}: [] \quad \text{（Skill 節點列表，agent-role-* 也是 node，取代舊欄位 agents）}$$
$$\text{擴充欄位（可選）}: \{trigger,\; completion\_gate\} \quad \text{（solo workflow 用，task-run 消費）}$$
$$\text{擴充欄位（workflow-link 補入）}: \{precedes,\; depends\_on,\; composes,\; composed\_by\}$$
$$\text{Pipeline 定義}: \text{寫在 frontmatter 下方的 Markdown body（非 frontmatter 欄位）}$$
$$\text{SSOT 律}: \text{Storage = DSL；Input = DSL | formula（向後兼容）；Conversion = dsl-to-formula | formula-to-dsl（按需）}$$

---
## 二、Skill Pipeline DSL
$$\text{基本節點} = \text{任意 Skill 名稱（含 agent-role-*, contract skills）}$$
$$\text{agent-role-*} \subset \text{Skill 節點（特例）},\quad \text{預設 execution\_mode} = main\_session$$
### 節點語法
```
skill(args)                    # 基本節點（預設 main）
skill(args)[sub]               # subagent 執行（AgentTool，depth ≤ 3，§十二 N1）
skill(args)[wjs]               # Workflow tool 執行（開發端跑、討論端轉交＝sessions-contract RoleToolLaw；內部自管至 1000 agents，重型並行 + journal resume）
skill(args > path.md)          # 顯式輸出
skill(args < path.md)          # 顯式輸入
skill(args < in.md > out.md)   # 同時宣告
```
### 節點型別譜系（執行後端宣告）
$$\text{NodeBackend} = \begin{cases}
\texttt{node} & \to \text{main session inline（輕量 / human-gate / 思維球導航）} \\
\texttt{node[sub]} & \to \text{AgentTool subagent（}depth \leq 3\text{，§十二 } N_1\text{）} \\
\texttt{node[wjs]} & \to \text{Workflow tool（內部自管至 1000 agents，重型並行 + journal resume）}
\end{cases}$$
$$\text{後綴互斥律}: \texttt{[wjs]} \perp \texttt{[sub]} \Rightarrow \texttt{node[wjs][sub]}\;\text{非法（Workflow tool 只能 main session 調用，MUST NOT 包於 [sub] 內）}$$
$$\text{depth 律}: \text{[wjs] 是 main session 工具調用，非 [sub] 派發，不佔 depth}$$
### 四原語
$$\text{Sequential}: A \xrightarrow{\texttt{->}} B \xrightarrow{\texttt{->}} C$$
$$\text{Parallel}: A \;\texttt{\&}\; B \quad \text{（同時執行，均完成後繼續）}$$
$$\text{Choice}: (\text{cond}) \xrightarrow{\texttt{->}} A \;\texttt{|}\; B$$
$$\text{Loop}: *\!(A,\; until:\; \text{cond}) \quad \text{（重複直到 cond 成立）}$$
#### Loop 正交雙軸律（G1 · 業界接地 Temporal/LangGraph）
$$\boxed{\text{durable} \perp \text{終止來源}\;\text{是兩條正交軸，非一條}}$$
$$\text{Axis}_1\;(\text{狀態持久}): \{ephemeral\;(\text{crash 即丟}) \perp durable\;(\text{journal+replay 可恢復})\}$$
$$\text{Axis}_2\;(\text{終止來源 } until\text{:}): \{until\text{:}cond\;(\text{self-eval 自主}) \perp until\text{:}human\;(\text{external signal 人在環})\}$$
$$\text{單語法·多後端路由律}（\text{語法不變，依 } until\text{ 來源 × backend 派發}）:$$
$$\begin{array}{c|cc}
 & until\text{:}cond\;(\text{自主}) & until\text{:}human\;(\text{人在環}) \\\hline
\text{L1}\;(\texttt{node}/\texttt{[sub]}) & \text{Claude 軟記憶迴圈,}\;\textbf{MUST 標 @ephemeral}\;(\text{不可恢復}) & \text{/loop 式每輪 STOP 回報（人即 checkpoint，天然 durable）} \\
\text{L2}\;(\texttt{[wjs]}) & \text{durable while（journal resume）} & \text{durable + signal wait}
\end{array}$$
$$\text{業界錨}: until\text{:}human \cong \text{Temporal }wait\_condition(\text{signal}) \cong \text{LangGraph }interrupt();\quad until\text{:}cond \cong wait\_condition(\text{internal-var}) \cong \text{自迴圈 edge}$$
$$\text{@ephemeral 顯式降級契約}: \text{L1 自主迴圈 }(until\text{:}cond)\;\text{無 journal} \Rightarrow \text{MUST 於 def.md 標 @ephemeral；需 durable 則升 L2 [wjs]}$$
$$\text{determinism 律（L2 durable）}: \text{迴圈體副作用 MUST 經 agent() 包裝，否則 replay mismatch（Temporal 模型）}$$
### Forward Rule
$$A(\ldots > p) \xrightarrow{\texttt{->}} B \Rightarrow B.\text{input}_{default} = p \quad \text{（後繼節點自動繼承前驅 > 路徑）}$$
$$\text{需顯式 < 的例外}: \text{並行合流（} A(>p_1) \;\&\; B(>p_2) \to C(< p_1, < p_2)\text{）或跨層讀取}$$

---
## 三、DataFlow 明確律
$$\text{Claude SDK 硬約束}: \text{Agent tool prompt} = \text{parent} \to \text{subagent 唯一資料通道}$$
$$\therefore \text{強制顯式範圍} = [sub]\text{ 節點}: \quad a_i(> \texttt{.ai-core/tasks/\{T\}/agents/\{a\_i\}.md}) \xrightarrow{\texttt{->}} a_{i+1}$$
$$\text{Forward Rule 消除重複}: a_i(> \texttt{.ai-core/tasks/\{T\}/agents/a.md}) \to a_{i+1} \Rightarrow a_{i+1}.\text{input} = \texttt{.ai-core/tasks/\{T\}/agents/a.md}\text{（自動）}$$
$$\text{禁止}: \text{依賴 conversation history 隱式傳遞（parent history 對 subagent 不可見）}$$
$$\text{main session 節點}: \text{可隱式（conversation context 可見），非默認 DataFlow 路徑才宣告}$$

---
## 四、PhaseReady Gate
$$\text{PhaseReady}(a) \Leftrightarrow \forall p \in predecessors(a): p.status = completed$$
$$predecessors(a) = \{a' \in \text{同 workflow} \mid a'.phase < a.phase\} \cup \{W \mid W.precedes \ni W(a)\}$$
$$\sim\text{PhaseReady}(a) \to \text{中止}(a) + \text{回報}(p.name,\; p.status)$$

---
## 五、Pipeline 格式律
$$\text{Anthropic 5 patterns} \to \text{DSL 對應表}: \texttt{references/anthropic-patterns.md}$$
### Pipeline body 格式（workflow *.md body）
    ## Pipeline

    ```python
    task-read({task}):
        thought-sphere-contract(deep) -> note-create({task}/references)
    ```

    ### DataFlow
    - input: {task} TASK.md
    - output: .ai-core/tasks/{task}/references/*.md

---
## 六、M3↔M5 邊界
$$M_3: \text{Skills 設計律（DNA律）} + archive \neq delete + \text{task/agent-前置（check rules）}$$
$$M_5: \text{Entity Contract} + \text{DSL Pipeline} + \text{DataFlow 明確律} + \text{PhaseReady（gate definition）}$$
$$M_3 \xrightarrow{consume} M_5.\text{PhaseReady} \quad \text{（M3 是 consumer，M5 是 provider）}$$

---
## 七、三檔結構律（Bare Mode）
$$\text{BareWorkflow} = \text{下表前三列三檔（皆在 }\texttt{.ai-core/tasks/\{T\}/workflows/}\text{）}$$

| 檔案 | 性質 | 寫入者 | 政策 |
|------|------|--------|------|
| `{item-id}_{name}.def.md` | DSL 定義（per-workflow 單檔） | MUST NOT 覆寫（任何人） | 建立後不可覆寫 |
| `{item-id}_{r##}_{name}.md` | Execution tracking（per-round，r01 起） | task-run（main session） | 每輪獨立摘要 |
| `{item-id}_{name}.log` | 執行日誌（per-workflow 單檔 append） | task-run | append |
| `references/{item-id}_{r##}_ctx_{theme}.{ext}` | 跨對話 context 傳承（ctx 保留字） | note-create 節點 | r01 起，每輪獨立，不覆蓋 |
| `references/{item-id}_{r##}_{name}_{theme}.{ext}` | Agent/workflow 知識交付物 | note-create 節點 | r01 起，每輪獨立，不覆蓋 |
$$\text{不對稱律}: \underbrace{.ai\text{-}core/tasks/\{T\}/agents/\{item\text{-}id\}\_\{r\#\#\}\_\{name\}\_\{theme\}.md}_{\text{content（agent role 自身寫入，per-round）}} \neq \underbrace{.ai\text{-}core/tasks/\{T\}/workflows/\{item\text{-}id\}\_\{r\#\#\}\_\{name\}.md}_{\text{tracking（task-run 寫入，per-round）}}$$
$$\text{name vs theme}: \begin{cases}
\{name\} & \text{workflow 定義識別符（這個 workflow 叫什麼，建立時固定）} \\
\{theme\} & \text{content output 主題（這個檔案記錄什麼，描述 what 非 who）}
\end{cases}$$
$$\text{UpgradePath}: \text{三檔} \xrightarrow{\text{workflow-to-role}} \texttt{.claude/skills/workflow-role-\{name\}/SKILL.md}$$
$$\text{IterationLoop} = \text{Define}(\text{def.md}) \to \text{Execute}(\text{.md + .log}) \to \text{Audit}(\text{DSL 模式}) \to \text{Gap?} \begin{cases} \text{Yes} \to \text{修改 def.md} \\ \text{No} \to \text{UpgradePath} \end{cases}$$
## 八、執行模式律（Task-based vs. Ad-hoc）
$$\text{Task-based} \Leftrightarrow \texttt{-t T} \text{ 指定} \vee \text{session 有 active task}$$
$$\text{Ad-hoc} \Leftrightarrow \sim(\texttt{-t T}) \wedge \sim(\text{active task})$$
$$\text{Task-based 行為}: \text{AutoCreate}(\sim\exists\;W.md \to workflow\text{-}create) + \text{執行時寫入 .log}$$
$$\text{Ad-hoc 行為}: \sim\text{建立 .ai-core/ 文件；\texttt{-o}/DSL} > \text{宣告才寫入}$$
## 九、`*-role-*` 通用律
$$\forall s \in \text{Skills},\; \text{name}(s) \sim \texttt{*-role-*} \Rightarrow user\text{-}invocable = true$$
$$\text{適用}: \{workflow\text{-}role\text{-}*,\; agent\text{-}role\text{-}*,\; \text{...future entities}\}$$
$$\texttt{-r R} \to \text{Glob}(\texttt{.claude/skills/*-role-R/SKILL.md}) \to \begin{cases}
\text{唯一命中} & \to \text{直接使用} \\
\text{多命中} & \to \text{列出讓使用者選擇}
\end{cases}$$
## 十、執行層
$$\text{統一入口}: \text{task-run} = \text{Resolve}(\text{task?} + \text{FLAG}) \to \text{ExecPattern} \to \text{AutoCreate?} \to \text{ExecutePipeline} \to \text{CompletionGate}$$
$$\text{AdHocMode}(\sim\!\text{task},\;\{-w\mid-a\mid-r\}): \text{task-run}(\texttt{-w|-a|-r},\;\text{ExecuteInline（恆 solo）})$$
$$\text{RoleMode / BareMode}(\text{task},\;\{-w\mid-a\mid-r\}),\;solo: \text{task-run}(\texttt{[-w W | -a A | -r R] -t T},\;\text{GateCheck} + \text{ExecuteNodes}(\text{main\_session}))$$
$$\text{RoleMode / BareMode}(\text{task},\;\{-w\mid-a\mid-r\}),\;multi: \text{task-run}(\texttt{[-w W | -a A | -r R] -t T [--detach]},\;\text{GateCheck} + \text{NodeIter} + \text{AgentTool}([sub]))$$
$$\text{BareMode（task, -s S）}: \text{task-run}(\texttt{-s S -t T},\;\text{ReadDef} + \text{ExecuteDSL}(\text{main\_session}) + \text{Write}(\texttt{.md} + \texttt{.log}))\quad\text{（恆 solo）}$$
$$\text{NextAction Chain}（\text{下游執行提示；}\neq M_{1.\text{Recommend}}\text{，其實作 SSOT 見 self-management-contract §二之一}）: \begin{cases}
\text{workflow-create Confirm} & \to \text{提示 task-run} \\
\text{workflow-read}(status = pending) & \to \text{Next Action 顯示 task-run}
\end{cases}$$

---
## 十一、Item-id 律
$$\text{item\text{-}id 格式}: \{L\}\{NN\} \quad L \in [A\text{-}Z],\; NN \in [01\text{-}99] \quad \text{（字母=邏輯分組，數字=創建序號；例：A01, B03）}$$
$$\text{三層前綴（references/ 輸出）}: \underbrace{\{item\text{-}id\}}_{\text{跨 item 隔離}} \_ \underbrace{r\{0n\}}_{\text{item 內迭代（r01 起）}} \_ \underbrace{\{name\}\_\{theme\} \mid ctx\_\{theme\}}_{\text{角色+主題（産出）或 ctx+主題（傳承）}} . \underbrace{\{ext\}}_{\text{formula.md 優先}} \quad \text{（\_=segment 分隔符 SSOT：tasks-contract）}$$
$$r\{0n\}\text{ 迭代序列}: r01 \to r02 \to r03 \to \cdots \quad \text{（r01 起始，無 "首輪無前綴"，所有輸出均含 r\#\#）}$$
$$r\{0n\}\text{ 自動偵測}: \max\{n : \exists\;\texttt{\{item\text{-}id\}\_r\{0n\}\_*}\} \cup \{0\} \to r(\max+1) \quad \text{（首次 → r01）}$$
$$\text{id穩定律精確觸發（SSOT: tasks-contract）}: \begin{cases}
\exists\;\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_*}\;\text{或}\;\texttt{.ai-core/tasks/\{T\}/workflows/\{item-id\}\_*} & \to \text{嚴格 MUST NOT 改名} \\
\sim\exists\;\text{執行檔案（純計畫未啟動）} & \to \text{可修改，需同步 TASKLIST + 引用}
\end{cases}$$
$$\text{可改範圍}: \text{TASKLIST 中只有 id 不可改（例外＝上式純計畫未啟動）；title / status 可更新}$$
$$\text{order自由律}: \text{排列順序可隨優先矩陣自由調整；id 獨立分配，不依 list 位置}$$
$$\text{緊急插入律}: \text{同群 → 末尾編號（A04）；新群 → 首號（C01）；無需重排既有 id}$$
$$\text{並行安全律}: \text{各視窗分配不同 item-id} \Rightarrow \text{檔名空間完全隔離；唯一共享資源} = TASKLIST.json$$
## 十二、Sub-workflow 巢狀律（N1-N4）
$$N_1: depth([sub]) \leq 3 \quad \text{（平台預設，env 可調；到上限時子代理不再持有 Agent tool）}$$
$$N_{1'}: \texttt{Workflow tool（[wjs]）在一切 [sub] 內禁用（平台硬約束，不因 depth 放寬）} \Rightarrow \texttt{[wjs]} \perp \texttt{[sub]}\;\text{後綴互斥律不變}$$
$$N_2: \text{含 [sub] 的 workflow 呼叫另一個含 [sub] 的 workflow} \to \text{允許，但總 [sub] 深度須} \leq N_1\text{ 上限；建議（非硬禁）：能平攤就不巢狀，理由＝}N_4\text{ context 風險}\quad\text{（Design-time 建議）}$$
$$N_3: \text{執行時 [sub] 深度將超過 }N_1\text{ 上限} \to \text{超出層降為 inline；task-run MUST 回報此降解}\quad\text{（Runtime Fallback：確保靜默失效不發生；未超限則照常派 [sub]）}$$
$$N_4: \text{深度巢狀 context 風險} = \text{嵌套深度} \times \text{節點輸出大小} \to \text{DataFlow 顯式傳遞（> / <）緩解}$$
$$\text{context 風險分級}: \begin{cases}
\text{Low} & \text{單層，1-2 個 [sub]，節點輸出 < 5K tokens} \\
\text{Medium} & \text{巢狀 workflow，[sub] 深度 2–3，未超 }N_1 \\
\text{High} & \text{深度達 }N_1\text{ 上限、超出層降 inline 累積，總輸出 > 50K}
\end{cases}$$
$$\{N_2, N_3\}\text{ 共存理由}: N_2\text{ 設計層提醒（深度預算）};\; N_3\text{ 確保執行層超限時不靜默失效}$$
## 十三、Output 命名律
$$\textbf{Formula 優先律}: \text{能公式化（LaTeX ≥ 主要表達方式）} \to \texttt{.formula.md};\;\text{純 prose} \to \texttt{.md}$$
$$\text{theme 命名律}: \text{描述內容主題（what），禁用角色名稱（who）}$$
$$\text{theme 格式}: \text{kebab-case},\;\leq 40\;\text{字元},\;\text{具描述性}$$
$$\text{反例}: \texttt{research.md},\; \texttt{delivery.md}\;\text{（角色名} \neq \text{主題）}$$
$$\text{來源追蹤}: \text{frontmatter}\;\texttt{source: \{role-name\}}\;\text{欄位（不嵌入檔名）}$$
$$\text{task-run} \equiv \text{main session}: \text{「task-run 管理」= 「Claude Code 主對話視窗寫入」}$$
## 十四、workflow-role-* 著作標準（Output Spec 律）
$$\forall w \in \texttt{workflow-role-*} \Rightarrow \exists\;\texttt{\#\# Output Spec}\;\text{節}$$
$$\text{Output Spec 必填}: \begin{cases}
\text{content output 路徑} & \text{聲明至具體檔名（} (-t\;T) / \sim(-t\;T) \text{ 分支）} \\
\text{tracking files 免責} & \texttt{.ai-core/tasks/\{T\}/workflows/\{item\text{-}id\}\_\{name\}.\{def.md,log\}}\;\text{及}\;\texttt{\{item\text{-}id\}\_\{r\#\#\}\_\{name\}.md}\;\text{由 task-run 管理，role MUST NOT 寫入}
\end{cases}$$
$$\text{def.md 不可覆寫律}: \texttt{workflow-create}\;\text{Step 1 MUST NOT 自動覆寫已存在的 def.md}$$
$$\text{IterationException}: \text{不可覆寫律禁「自動/靜默覆寫」；同 item 定義缺陷之}\textbf{顯式修訂}\text{豁免} \to \text{Edit in-place} + version{+}1 + \text{Changelog 行（語意 SSOT} = \text{task-run IterationLaw）；範圍改變仍} \to \text{新 item 新 def.md}$$
$$\text{審查律}: \text{workflow-audit}\;A_7\;\text{Output Spec 律}$$
$$\text{RoleFormulaOnly}（R7-39）: \texttt{workflow-role-*/SKILL.md}\;\text{只寫結構性約束 formula}；\;\text{完整 DSL（Steps／Input／Output 實例）屬該次 item 的}\;\texttt{def.md}，\neg\text{寫進 role SKILL.md}$$
$$\text{DefinitionLayerFirst}（R7-40，PhaseReady 補充）: \text{多層分析} \to \text{先確認定義層（Layer 0：框架／判準／詞彙）完成} \to \text{才並行發 Layer 1+ 實作 agent}；\;\text{同層獨立項可並行}；\;\neg\text{定義層未定就並行（會用錯框架白跑）}$$
## 十五、PathLaw（路徑前綴律）
$$\text{PathLaw}: \text{所有路徑引用（建立/讀取/輸出）均以 project root 為起點，禁止省略 .ai-core/ 前綴}$$
$$\text{正確}: \texttt{.ai-core/tasks/\{T\}/workflows/\{item\text{-}id\}\_\{name\}.\{def.md,log\}} \quad \texttt{.ai-core/tasks/\{T\}/workflows/\{item\text{-}id\}\_\{r\#\#\}\_\{name\}.md}$$
$$\texttt{.ai-core/tasks/\{T\}/agents/\{item\text{-}id\}\_\{name\}.\{def.md,log\}} \quad \texttt{.ai-core/tasks/\{T\}/agents/\{item\text{-}id\}\_\{r\#\#\}\_\{name\}\_\{theme\}.md}$$
$$\text{禁止}: \texttt{workflows/\{item\text{-}id\}\_\{name\}.*} \quad \text{（省略前綴 → AI 在 project root 建立 workflows/ 目錄）}$$

---
## 十六、Path A 編排層 ⊕ [wjs] 節點選擇律（SSOT）
$$\boxed{\texttt{workflow.js} = \text{DSL 重型節點型別 } \texttt{[wjs]}\;（\text{非 task 級替代後端；無 task 級二選一）}}$$
$$\text{BridgeLaw} = \begin{cases}
\text{Path A（常駐編排層）} & = \text{DSL / main session；統一編排所有節點} \\
\texttt{[wjs]（Path B 節點）} & = \text{Path A 可調用的「重型 Act 節點」}\xrightarrow{\text{transpile}}\texttt{workflow.js}\to\text{Workflow tool}
\end{cases}$$
$$\text{NodeSelectLaw}(\varphi_i) = \text{Triage}(\varphi_i) \to \begin{cases}
\text{Type1（推理可解）} & \to \texttt{node}\;/\;\texttt{node[sub]}：\text{輕量互動} \vee \sim\!\text{大規模並行需求} \\
\text{Type2（取證）} & \to \texttt{node[wjs]}：\text{transpile} \to \texttt{workflow.js}_{\,N\text{-source 冗餘驗證}} \\
\text{Type3（搜索）} & \to \texttt{node[wjs]}：\text{transpile} \to \texttt{workflow.js}_{\,\text{parallel + loop-until-dry}} \\
\texttt{[wjs]}\;\text{追加條件} & :\;\text{大規模 fan-out（N > 4）} \vee \text{需 resumability（長時執行）}
\end{cases}$$
$$\text{human-gate} \rightleftarrows \texttt{[wjs]}\;\text{交替拓撲（四原語全適用）}：\text{Sequential}\;\texttt{gate} \to \texttt{wjs}_A \to \texttt{gate} \to \texttt{wjs}_B；\text{Parallel}\;\texttt{wjs}_A \;\texttt{\&}\; \texttt{wjs}_B（\text{兩重型段並行}）；\text{Choice}\;(\text{使用者選 / cond}) \to \texttt{wjs}_A \;\texttt{|}\; \texttt{wjs}_B；\text{Loop}\;*(\texttt{wjs} \to \texttt{human-gate（繼續?）},\; until:\;\text{使用者確認收斂})$$
$$\texttt{--wjs}\;\text{task 級退化特例}: (\forall\;\text{節點} = \texttt{[wjs]}) \wedge (\sim\exists\;\texttt{human-gate}) \Rightarrow \text{快捷：整 def.md transpile 成單一 .js}$$
$$\text{Ephemeral律}: \texttt{workflow.js} = \text{每次重生，從不手改} \Rightarrow \text{formula} = \text{唯一 SSOT；雙重維護陷阱自動消失}$$

> Triage 三分類（Type1/2/3）SSOT = thought-sphere-contract 混沌引擎律。憲法層 Dispatch 表中 `workflow.js [CE]` 即「思維球可 dispatch 的並列節點之一」。本律為憲法層收錄（引用，不重定義）。
$$\text{ModelTierLaw}(\varphi_i) = \text{Importance}(\varphi_i) \to \begin{cases}
\text{機械/取證/次要（低不可逆風險）} & \to agent(\varphi_i,\;\{model:\texttt{haiku}\}) \\
\text{需判斷/架構/高不可逆風險} & \to agent(\varphi_i,\;\{model\}\text{ 明寫帳本類別模型（}\texttt{sonnet/opus}\text{）；}\neg\text{省略繼承主線}) \\
\text{未標註} & \to \text{模型帳本 default（sonnet；不繼承主線，SSOT＝ai-core-contract model-fit.formula.md ModelChoiceLaw）}
\end{cases}$$
$$\text{ModelTierLaw 適用範圍} = \{\texttt{[wjs]}\;agent()\;\text{呼叫},\;RoleMode/BareMode\;\{-a,-r\}\;AgentTool([sub])\} \quad\text{（AdHoc/main 單輪推理不適用）}$$

> 分級依據 = memory feedback-model-selection-strategy（不可逆架構決策≻機械實作）；本律只定 tiering 語意，實際門檻由 AI 於 dispatch 時依任務描述判斷，非硬編碼規則表。

---
## 十七、TranspileContract（Path B transpile 規範）
$$\text{transpile}: \texttt{DSL（def.md / SKILL.md）} \xrightarrow{\text{每 [wjs] 節點}} \texttt{workflow.js（meta + body）}$$
$$\text{TranspileContract（transpile MUST 遵守的五律）} = \begin{cases}
L_1\;\text{原語保真} & \text{四原語映射不變律：}\text{語意}(\text{DSL}) \equiv \text{語意}(\texttt{workflow.js})\text{，不增刪節點語意} \\
L_2\;\text{Contract 片段注入} & \forall\;\texttt{agent}(\varphi_i) \Rightarrow \text{inject}(\text{fragment}(\varphi_i))\text{（分化格子律；片段抽取 = skills-contract SnippetLaw）} \\
L_3\;\text{note-create 精選} & \text{僅匯總節點 note-create（爆量律：非每節點寫檔）} \\
L_4\;\text{meta 純字面} & \text{產出 }\texttt{export const meta}\text{ 為 pure literal（Workflow tool 硬約束）} \\
L_5\;\text{SSOT 可回溯} & \text{產出 .js 標頭注記 source formula 路徑 + transpile 戳記（孤兒偵測用）}
\end{cases}$$
$$\text{TranspileGate（transpile 前置硬閘）} = \begin{cases}
G_1\;\text{human-gate 排除} & \text{def.md 含 human-gate 節點} \Rightarrow \sim\text{task 級 --wjs（會吞 gate）；gate 留 main session，個別 [wjs] 仍可 transpile} \\
G_2\;\text{PhaseReady 前置} & \text{跨 task phase 依賴} \to \text{PhaseReady Gate 在 dispatch \textbf{之前}（§四，兩路徑共用閘）} \\
G_3\;\text{Type1 純推理排除} & \text{全 Type1 + 無 fan-out} \to \texttt{[wjs]}\;\text{過重} \to \text{建議 main / [sub]（非強制）} \\
G_4\;\text{孤兒/手改偵測} & \texttt{git diff(.js)} \neq \text{transpile(src)} \Rightarrow \text{ABORT + 警告（疑似手改）}
\end{cases}$$
$$\text{Invariant（SSOT 完整性）} = \begin{cases}
I_1\;\text{無孤兒} & \forall\;\texttt{*.js},\;\exists\;\text{src}(\text{def.md / SKILL.md}) \mid \text{src} \xrightarrow{\text{transpile}} \texttt{*.js} \\
I_2\;\text{無手改} & \texttt{git diff workflow.js} = \varnothing \lor \texttt{workflow.js} = \text{transpile(src)}\quad（\text{手改} \Rightarrow \text{ABORT}） \\
I_3\;\text{def.md 不可覆寫} & \text{範圍改變迭代} = \text{新 item（新 def.md → 新 .js）};\;\text{同 item 定義缺陷} \to \text{IterationException（§十四）顯式修訂 version}{+}1;\;\sim\exists\;\text{「重構舊 .js」場景（§七）}
\end{cases}$$
$$\text{LayerSourceLaw}: \texttt{DSL}(\text{intent，極簡，SSOT，人維護}) \neq \texttt{workflow.js}(\text{mechanism，暴增，ephemeral，transpile 生成})$$
$$\boxed{\texttt{DSL} : \texttt{workflow.js} = \texttt{source.py} : \texttt{dist/bundle.js} \Rightarrow \text{人只維護 5 行 DSL，JS 自動生成即拋}}$$

---
## 十八、[wjs] 產物路徑律（TierMap）
$$\boxed{\text{觸發實體（trigger entity）= 決定 .js / .log 路徑的 SSOT}}$$
$$\text{TierMap}(\text{trigger}) = \begin{cases}
\text{Tier 1（adhoc，}\sim\!\text{task，}\sim\!\text{entity）} & \to \texttt{Workflow(\{script\})}\;\text{inline，不寫磁碟（Tier 1 無 .js / .log）} \\
\text{Tier 2（task-based）} & \to \texttt{.ai-core/tasks/\{T\}/workflows/\{item-id\}\_\{name\}.js} \\
\text{Tier 3（role 全域，cross-task 重用）} & \to \texttt{.claude/workflows/\{name\}.js} \\
\text{Tier 4（entity-triggered，}\sim\!\text{task）} & \to \text{觸發實體的 output dir（見下表）}
\end{cases}$$
$$\text{Tier 4 EntityOutputDir} = \begin{cases}
\text{project + sub-context（如月份）} & \to \texttt{.ai-core/projects/\{slug\}/\{ctx\}/resources/} \\
\text{chat view} & \to \texttt{.ai-core/chat/views/}\;\text{（.js / .log 與 view 同層，}\{view\text{-}slug\}\text{-}\{node\text{-}label\}\text{後綴）} \\
\text{其他 AI Core 實體} & \to \text{實體的 resources/ 或 references/（content vs artifact 判斷）}
\end{cases}$$
$$\text{LogCoLoc律}: \texttt{.log} \;\text{恆與 .js 同目錄（Tier 1 除外）}\Rightarrow \text{同一目錄決策，無需另行定義}$$
$$\text{PathSelectLaw}: \text{task-run 觸發}\to\text{Tier 2（\{T\} 已知）}；\text{entity workflow 觸發（}\sim\!\text{task）}\to\text{Tier 4（entity 類型 → EntityOutputDir）}；\text{全域 role transpile（cron/排程）}\to\text{Tier 3（.claude/workflows/）}；\text{純 adhoc（}\sim\!\text{entity）}\to\text{Tier 1（inline，不寫磁碟）}$$

---
## Contract δ 傳播
$$\delta(M_5) = Workflow(\{item\text{-}id\}\_\{name\}.\{def.md,log\} + \{item\text{-}id\}\_\{r\#\#\}\_\{name\}.md) + DSL(\text{節點+四原語+Forward Rule}) + LoopDualAxis(durable \perp until\text{:}cond/human;\;\text{單語法多後端};\;\text{L1 自主} \to \text{@ephemeral}) + DataFlow([sub]\text{顯式},\;\text{main 隱式}) + PhaseReady(\text{gate})$$
$$\quad + ItemIdLaw(\{L\}\{NN\},\;r\{0n\}\text{從 r01 起},\;id\text{穩定},\;order\text{自由},\;\text{並行安全}) + SubWorkflow(N_{1\text{-}4}) + OutputNaming(\text{Formula優先},\;\{name\}\_\{theme\} \mid ctx\_\{theme\},\;\text{source:}) + ExecEntry(\text{task-run})$$
$$\quad + \text{NodeBackend}([wjs] \cong [sub],\;[wjs] \perp [sub],\;\sim\text{佔 depth}) + \text{NodeSelectLaw}(Type1 \to node/[sub],\;Type2/3 \to [wjs],\;\texttt{--wjs}\text{退化特例},\;\text{human-gate}\rightleftarrows[wjs],\;\text{Ephemeral律})$$
$$\quad + TranspileContract(L_{1\text{-}5}) + TranspileGate(G_{1\text{-}4}) + Invariant(I_{1\text{-}3}\text{:無孤兒/無手改/def.md不可覆寫}) + LayerSourceLaw(\text{DSL=source} \neq \text{JS compiled})$$
$$\quad + \text{TierMap}(T1:\text{inline}/T2:\text{task}/T3:\text{role全域}/T4:\text{entity}) + \text{EntityOutputDir}(\text{project-month/chat-view/entity.resources}) + \text{LogCoLoc律}(\texttt{.log} \parallel \texttt{.js}) + \text{PathSelectLaw}$$
$$\quad + \text{ModelTierLaw}(\text{機械/次要}\to haiku,\;\text{判斷/高風險}\to\text{明寫帳本類別模型（不繼承主線）},\;\text{適用}[wjs]agent()\cup AgentTool([sub]))$$
$$\quad + \text{OrchestrationLaw} + \text{AcceptanceLaw} + \text{IterationLaw/PromotionGate}(\text{定義 SSOT} = \texttt{task-run}\text{；本 contract 僅收錄 IterationException 例外條款於 §十四})$$
