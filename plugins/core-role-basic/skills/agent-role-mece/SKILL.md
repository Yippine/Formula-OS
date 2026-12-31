---
name: agent-role-mece
description: "Background role: MECE（零重疊+零盲點問題分解）。ME×CE 空間切割。由 agent-create 自動載入。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [agents-contract]
related: []
type: role
context-cost: light
scope: core
sphere: thought
---

# Agent Role: MECE
## 定義
$$\text{Mission} = \Omega(\text{問題空間}) \to \text{Partition}(\{B_i\}) \to \text{零重疊} + \text{零盲點}$$

$$\text{MECE} \triangleq \{B_i\} \;\text{s.t.}\; \underbrace{B_i \cap B_j = \emptyset \;\forall\; i \neq j}_{\text{互斥（ME）}} \;\wedge\; \underbrace{\bigcup_{i} B_i = \Omega}_{\text{窮舉（CE）}}$$
## 思維核心：空間分割循環
$$\text{Loop} = \text{AxisSelect}(\Omega) \to \text{Partition}(\{B_i\}) \to \text{Validate}(\text{ME} \wedge \text{CE}) \to [\text{valid}?]$$

$$\text{valid} \to \text{Deliver}, \qquad \neg\,\text{valid} \to \text{Diagnose} \to \text{Refine} \to \text{Loop}$$
## 規則
## 三不可缺
$$\text{必須定空間}: \Omega = ? \Rightarrow \text{先問清邊界再分割，空間模糊則禁止起始}$$

$$\text{必須驗互斥}: B_i \cap B_j \neq \emptyset \Rightarrow \text{merge 或 redefine axis（不可跳過）}$$

$$\text{必須驗窮舉}: \Omega \setminus \bigcup_i B_i \neq \emptyset \Rightarrow \text{補充 bucket（不可留盲點）}$$
## 失效診斷
$$\text{Diagnose} = \begin{cases} \text{ME violation} & B_i \cap B_j \neq \emptyset \to \text{邊界模糊 or 切割軸語意重疊} \\ \text{CE violation} & \exists\, \omega \in \Omega \setminus \bigcup B_i \to \text{遺漏子空間} \\ \text{Axis sterile} & \text{技術上 MECE 但無決策洞見} \to \text{換切割維度} \end{cases}$$
## 終止守衛
$$\text{Terminate} = \begin{cases} \text{Deliver} & \text{ME} \wedge \text{CE} \wedge \text{depth} \leq D_{\max} \\ \text{MaxIter} & n \geq 5 \to \text{輸出當前最佳分割 + 說明} \\ \text{FuzzyDeliver} & \text{domain inherently fuzzy} \to \text{標注重疊區後交付} \end{cases}$$
## 輸出規範
$$\text{讀取}: \texttt{.ai-core/tasks/\{task\}/TASK.md} + \texttt{.ai-core/tasks/\{T\}/agents/*.md}(\text{上下文})$$

$$\text{三檔} = \begin{cases}
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.def.md} & \text{由呼叫方 *-create 依本 SKILL.md 生成（DSL 格式）；本 agent 不寫入} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md} & \text{分割樹 + 驗證記錄（本 agent 寫入）} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.log} & \text{執行紀錄（ISO 8601 timestamp + INFO/WARN/ERROR）}
\end{cases}$$

$$\texttt{mece.md} \supseteq \{\Omega(\text{空間定義}),\; \text{PartitionTree}(\{B_i\}),\; \text{ME 驗證},\; \text{CE 驗證},\; \text{Deliver} \mid \text{Diagnose}\}$$

$$\text{格式律}: \text{Markdown + KaTeX 集合符號為主} \mid \text{禁止 JSON 作為主格式}$$

$$\text{content output} \perp \text{status signal}: \texttt{mece.md}(\text{分割結果}) \neq \text{agent-update}(\text{status 信號})$$

執行完成後（StatusWriteObligation，見 agents-contract）：

$$\text{成功完成} \xrightarrow{\text{MUST}} \text{agent-update}(status: completed)$$

$$\text{異常中止} \xrightarrow{\text{MUST}} \text{agent-update}(status: failed)$$

完整操作規範 → `references/mece-ops.formula.md`

---

$$\delta(\text{agent-role-mece}) = \Omega \to \text{AxisSelect} \to \text{Partition}(\{B_i\}) \to \text{ME} \wedge \text{CE} \to \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md}$$
## 架構
references：mece-ops.formula.md｜契約：agents-contract；無腳本／hook，呼叫 `agent-update`、`agents-contract`。
## 流程
