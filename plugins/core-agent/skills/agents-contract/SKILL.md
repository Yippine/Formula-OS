---
name: agents-contract
description: "Constitutional Contract M4：Agent schema/Lifecycle/StatusObligation。Auto-loaded by agent-*。"
user-invocable: false
disable-model-invocation: true
layer: 0
blocked-by: []
blocks: [agent-create, agent-update]
references: [ai-core-contract]
related: [agent-archive, agent-link, agent-read, agent-role-3w, agent-role-critic, agent-role-execution, agent-role-mece, agent-role-planning, agent-role-react, agent-role-sese, agent-sort]
type: contract
context-cost: heavy
scope: core
---

# Agents Contract（Entity-Level Constitutional Law）
## 定義
$$\text{agents-contract} = \text{Schema律} + \text{Lifecycle律} + \text{StatusWriteObligation律} + \text{ImmutabilityLaw律} + \text{ExecutionMode律}$$

$$\text{entity}_{agent} \triangleq \text{代理執行者，判準：承載單一 role，在 task 內執行，有明確 lifecycle}$$

---

## 規則
## 一、Schema 律
$$\text{Frontmatter} \supseteq \{created,\; modified,\; task,\; role,\; status,\; execution\_mode\}$$

```yaml
created: ""             # ISO 8601 +08:00
modified: ""            # ISO 8601 +08:00（agent-update 維護）
task: ""                # 導航輔助 key（derived from path；display convention，允許作為輔助定位）
role: ""                # agent-role-* skill 名稱；同時作為對外可引用 ID（如 planning）
status: in_progress     # 建立即 in_progress（無 pending，見 Lifecycle律）
execution_mode: main_session  # main_session | subagent（見 ExecutionMode律）
cc_session_id: ""      # 建立者視窗 $CLAUDE_CODE_SESSION_ID；取不到則省略此欄（唯一可缺欄）。供 h3 判定歸屬，跨視窗不互擋
```

$$\text{欄位存在律}: \forall f \in \text{Frontmatter},\; f \text{ 永遠存在},\; \text{空時} = \text{""}$$

---

## 流程：二、Lifecycle 律

$$in\_progress \xrightarrow{\text{正常完成}} completed \xrightarrow{agent\text{-}archive} archived$$

$$in\_progress \xrightarrow{\text{異常中止}} failed \xrightarrow{agent\text{-}archive} archived$$

$$\text{status} \in \{in\_progress,\; completed,\; failed,\; archived\} \quad \textbf{（無 pending}；\;\because\text{agent-create 建立即執行，不存在「建立後等待」語意；task 有 pending，agent 無）}$$

$$\text{failed 存在判據}: \text{agent 在 Claude SDK 下可能異常中止（task 層無 failed，由人工或 AI 回收）}$$

$$\text{AgentLifecycleDiff}: agent.status \not\ni pending$$

$$\text{StatusInterface}: agent.status = \text{workflow PhaseReady Gate 的 observable state（外部可讀；寫入僅限執行該 agent 的 skill）}$$

---

## 三、StatusWriteObligation 律

$$\text{正常完成} \xrightarrow{\text{MUST}} \text{agent-update}(status: completed)$$

$$\text{異常中止} \xrightarrow{\text{MUST}} \text{agent-update}(status: failed)$$

$$\text{責任者}: \text{agent-create Step 4 RoleExecution 尾端（成功路徑 + 異常路徑各一次）}$$

$$\text{違反後果}: agent.status \text{ 停留在 } in\_progress \Rightarrow workflow\text{-}update\;\text{ImpactCheck 誤判為執行中}$$

---

## 四、ImmutabilityLaw 律

$$a.status = in\_progress \Rightarrow context(a) = immutable \quad \text{（Claude SDK runtime 保證）}$$

$$\text{語意}: \text{subagent 執行中其 context 已載入，外部 workflow 更新對當前執行不可見；對下一次執行生效}$$

$$\text{ImmutabilityLaw} = \text{runtime 不可見性保證},\quad \neq \text{外部更新禁止令}$$

$$\therefore \text{workflow-update 在 ActiveSet} \neq \emptyset:\;\text{⚠️ 警告即可（更新合法，執行中 agent 不受影響）}$$

---

### SteerLaw（執行中改方向）

$$\text{SteerLaw}: \text{主窗方向變}\wedge\exists\,w\;\text{在跑}\Rightarrow\textbf{續傳同一支}(\neg\text{停掉重開}),\;\;msg=\{\text{保留什麼},\;\text{改什麼},\;\text{停做什麼}\}；\;\because\text{已讀的脈絡仍有用，重開}=\text{重付一次成本}；\;\text{執 h7 ⟪Steer⟫ 提示＋自律}$$

$$\text{通道}(w)=\begin{cases}\text{子代理在跑} & \texttt{SendMessage}(agentId)\to\text{下一個工具回合收到（}\neq\text{改外部檔，後者受 ImmutabilityLaw 不可見）}\\ \text{子代理已收工} & \texttt{SendMessage}\text{ 同一支}\to\text{帶原脈絡續做}\\ \text{agy 委派} & \text{同一 job 續聊補方向}\\ \text{背景腳本} & \text{收不到話：產出仍可用}\to\text{讓它跑完；有佇列}\to\text{只改未開始的項；否則停自己開的 PID}\end{cases}$$

$$\text{Stop}(w)\Leftrightarrow\text{整份產出都用不到}\vee\text{即將做與新方向牴觸的不可逆動作}；\;\text{回收}:\text{產出逐段對照\textbf{最新}方向}\to\text{合者採用、牴觸段標明不採用，}\neg\text{整份丟}$$

---

## 五、ExecutionMode 律

$$execution\_mode \in \{main\_session,\; subagent\}$$

$$\text{優先序}: workflow\text{-}role\;\text{聲明} > agent\text{-}role\;\text{聲明} > main\_session\;\text{（系統預設）}$$

$$\text{覆寫執行者}: \text{workflow-role SKILL.md 在觸發 agent-create 時注入 }execution\_mode: subagent$$

$$\text{選擇判準}: \begin{cases}
subagent & \text{parallel pipeline 內（必須）} \mid \text{長時間 / 大輸出任務（建議）} \mid \text{自動化 pipeline 無人值守} \\
main\_session & \text{短暫 / 互動性 / 使用者在場} \mid \text{序列 agent（含多 agent 序列）}
\end{cases}$$

$$\text{AI Core 優勢}: \text{DataFlow 明確律} + \text{所有輸出持久化 .md} \Rightarrow \text{subagent 上下文隔離缺點幾乎消除}$$

---

## 六、Item-id 律

$$\text{item\text{-}id 格式}: \{L\}\{NN\} \quad L \in [A\text{-}Z],\; NN \in [01\text{-}99] \quad \text{（字母=邏輯分組，數字=創建序號；例：A01, B03）}$$

$$\text{三檔命名（\_=segment 分隔；item-id 格式 SSOT: tasks-contract TASKLIST律）}:$$
$$\text{def（per-agent 單檔）}: \texttt{.ai-core/tasks/\{T\}/agents/\{item\text{-}id\}\_\{name\}.def.md}$$
$$\text{主輸出（per-round，r01 起）}: \texttt{.ai-core/tasks/\{T\}/agents/\{item\text{-}id\}\_\{r\#\#\}\_\{name\}\_\{theme\}.md}$$
$$\text{log（per-agent 單檔 append）}: \texttt{.ai-core/tasks/\{T\}/agents/\{item\text{-}id\}\_\{name\}.log}$$

$$\text{id穩定律精確觸發（SSOT: tasks-contract）}: \begin{cases}
\exists\;\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_*}\;\text{或}\;\texttt{.ai-core/tasks/\{T\}/workflows/\{item-id\}\_*} & \to \text{嚴格 MUST NOT 改名} \\
\sim\exists\;\text{執行檔案（純計畫未啟動）} & \to \text{可修改，需同步 TASKLIST + 引用}
\end{cases}$$

$$\text{可改範圍}: \text{id 不可改（例外＝上式純計畫未啟動）；title / status 可更新}$$

$$\text{agent .md = content（非 tracking）}: \begin{cases}
agents/\{item\text{-}id\}\_\{r\#\#\}\_\{name\}\_\{theme\}.md & \text{content output，agent role 自身寫入（per-round）} \\
\neq workflows/\{item\text{-}id\}\_\{r\#\#\}\_\{name\}.md & \text{execution tracking，task-run 寫入（per-round）}
\end{cases}$$

$$\text{name vs theme}: \begin{cases}
\{name\} & \text{agent 識別符（這個 agent 叫什麼 role，建立時固定；def/log 用）} \\
\{theme\} & \text{content output 主題（這個輸出記錄什麼，描述 what 非 who；主輸出用）}
\end{cases}$$

$$\text{Output Spec 定義律}: \text{agent-role-* SKILL.md Output Spec 節} \to \text{定義 .ai-core/tasks/\{T\}/agents/\{item-id\}\_\{r\#\#\}\_\{name\}\_\{theme\}.md 的 content 語意}$$

$$\text{並行安全律}: \text{各視窗分配不同 item-id} \Rightarrow \text{.ai-core/tasks/\{T\}/agents/ 檔名空間完全隔離}$$

## 七、三檔結構律

$$\text{三檔} = \text{def} + \text{主輸出} + \text{log（完整路徑＝§六 三檔命名）}$$

| 檔案 | 性質 | Bare Mode | Role Mode |
|------|------|-----------|-----------|
| `{item-id}_{name}.def.md` | DSL 定義（per-agent 單檔） | AI 自主生成（AgentDSLGen） | agent-create 生成（formula-to-dsl）；建立後不可覆寫 |
| `{item-id}_{r##}_{name}_{theme}.md` | 主輸出（per-round，r01 起） | BareExecution 結果（agent 寫入） | agent-role-* 規範輸出（agent 寫入） |
| `{item-id}_{name}.log` | 執行日誌（per-agent 單檔 append） | 迭代歷程（def.md 修改原因 + 異常） | 執行紀錄（ISO 8601 + INFO/WARN/ERROR） |

$$\text{角色律（Role Mode）}: \text{agent-role-* 執行時} \begin{cases}
\text{MUST 寫入} & \texttt{.ai-core/tasks/\{T\}/agents/\{item\text{-}id\}\_\{r\#\#\}\_\{name\}\_\{theme\}.md} + \texttt{.ai-core/tasks/\{T\}/agents/\{item\text{-}id\}\_\{name\}.log} \\
\text{MUST NOT 寫入} & \texttt{.ai-core/tasks/\{T\}/agents/\{item\text{-}id\}\_\{name\}.def.md} \quad \text{（由 agent-create 生成，執行時不可覆寫）}
\end{cases}$$

$$\text{bare mode} \neq \text{role 模式}: \text{無對應 agent-role-* skill；AI 依 def.md 自主執行（OTA 循環，見 formula-contract）}$$

$$\text{UpgradePath}: \text{三檔} \xrightarrow{\text{agent-to-role}} \texttt{.claude/skills/agent-role-\{name\}/SKILL.md}$$

$$\text{log 不可省略}: \text{升級時 agent-to-role 必須參考 log 確保繼承設計決策背景}$$

$$\textbf{SKILL.md 著作標準}: \text{agent-role-* 輸出規範 section}\;\ni\;\text{三檔架構聲明（def.md 由呼叫方建立）} + \text{content} \perp \text{status signal}$$

## 八、Ad-hoc Mode 律

$$\text{Ad-hoc} \Leftrightarrow \sim(\texttt{-t T}) \wedge \sim(\text{active task}) \quad \text{（task-run 的 ad-hoc 模式）}$$

$$\text{Ad-hoc 下的 agent 行為}: \begin{cases}
\sim\text{建立 agents/\{A\}.md} & \text{（無 task 目錄可掛載）} \\
\sim\text{建立 agents/\{A\}.log} & \text{（同上）} \\
\text{執行在 main\_session} & \text{（conversation context 為唯一持久化介面）} \\
\texttt{-o path} \vee \text{DSL} > \text{宣告} & \to \text{輸出寫入指定路徑（跨目錄）}
\end{cases}$$

$$\text{Ad-hoc StatusWriteObligation}: \sim\text{agent-update（無 agent 文件）} \to \text{Pipeline CompletionGate 取代}$$

---

## 架構：九、PathLaw（路徑前綴律）

$$\text{PathLaw}: \text{所有路徑引用（建立/讀取/輸出）均以 project root 為起點，禁止省略 .ai-core/ 前綴}$$

$$\text{正確}: \texttt{.ai-core/tasks/\{T\}/agents/\{item\text{-}id\}\_\{name\}.\{def.md,log\}} \quad \texttt{.ai-core/tasks/\{T\}/agents/\{item\text{-}id\}\_\{r\#\#\}\_\{name\}\_\{theme\}.md}$$

$$\text{禁止}: \texttt{agents/\{item\text{-}id\}\_\{name\}.*} \quad \text{（省略前綴 → AI 在 project root 建立 agents/ 目錄）}$$

---

## 十、WriteBackDirective（ACS 選擇性回寫律）

$$\text{WriteBackDirective}: \text{main 派工時 MAY 顯式聲明「完成後 session-send 回寫 ACS」，聲明必含} \begin{cases}
\text{目標} & acs\text{-}id\text{（prompt 顯式帶入，不留給 sub-agent 推斷）} \\
\text{身分} & writer\_id = \texttt{assistant-\{agent-name\}}\text{（sessions-contract §十一 WriterLaw 值域）}
\end{cases}$$

$$\text{護欄}: \begin{cases}
\text{內容界} & \text{寫回} = \text{最終結論摘要} + \text{產物路徑指標；完整產物恆在 } \texttt{agents/*.md}\text{（WriteObligation 不變），禁全文搬運} \\
\text{保真} & \text{SendFidelityLaw 適用（結論轉寄，非執行過程雜訊）} \\
\text{邊界} & \text{無 directive} \to \text{sub-agent 一律不碰 ACS（sessions-contract §十：禁自動投影）；決策權恆在 main，逐次指派非開關}
\end{cases}$$

---

## 十一、DeferredProjectionLaw（官方 agents 投影註記）

$$\text{DeferredProjectionLaw}: \text{如需官方 } \texttt{.claude/agents/*.md} \text{ 一等公民能力} \to \textbf{投影非遷移}\text{（SSOT 恆 role skill／產物 ephemeral 禁手改每次重生／description 僅顯式調用語氣防 auto-delegate 與 PriorityRank 競合）；正式投影規則待首個真實需求觸發才立——詳 } \texttt{260419\text{-}aicore\text{-}migration/references/i07\_r01\_research\text{-}chain.formula.md}$$

---

$$\text{權威序}: \text{派工 prompt 受 ai-core-contract §十 AuthorityOrderLaw 約束（使用者原話} \succ \text{派工 prompt} \succ [sub]\text{ 推斷；}[sub]\text{ 禁自核 Gate）}$$

## δ(agents-contract)：Subagent 傳播摘要

$$\delta(\text{agents-contract}) = \text{Schema}(6f,\;status_0 = in\_progress) + \text{Lifecycle}(in\_progress \to completed \mid failed,\;\textbf{無 pending}) + \text{StatusObligation}(\text{MUST，RoleExecution 尾端})$$
$$\quad + \text{Immutability}(\text{runtime 不可見，非禁止令，workflow-update ⚠️ 合法}) + \text{Steer}(\text{改方向}\to\texttt{SendMessage}\text{ 同一支：保留／改／停，}\neg\text{重開}) + \text{ExecMode}(main \mid sub,\;\text{優先序: workflow > agent > default})$$
$$\quad + \text{ItemIdLaw}(\{L\}\{NN\},\;id\text{精確穩定觸發},\;.ai\text{-}core/tasks/\{T\}/agents/\{item-id\}\_\{r\#\#\}\_\{name\}\_\{theme\}.md = content \neq tracking,\;\text{並行安全})$$
$$\quad + \text{三檔}(\{item-id\}\_\{name\}.def.md + \{item-id\}\_\{r\#\#\}\_\{name\}\_\{theme\}.md + \{item-id\}\_\{name\}.log,\;SKILL.md\text{ 著作標準}) + \text{AdHoc}(\sim T \to \sim .ai\text{-}core/tasks/\{T\}/agents/*.md)$$
$$\quad + \text{WriteBackDirective}(\text{main MAY 逐次指派回寫 ACS：顯式 } acs\text{-}id + writer\_id{=}\texttt{assistant-*}\text{；內容界=結論+指標；無 directive} \to \text{不碰 ACS})$$
