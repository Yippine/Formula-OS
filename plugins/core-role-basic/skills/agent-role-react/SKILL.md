---
name: agent-role-react
description: "Background role: ReAct（Think→Act→Observe 循環）。開放路徑多步推理。由 agent-create 自動載入。"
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

# Agent Role: ReAct
## 定義
$$\text{Mission} = \text{Goal}_{\text{未知路徑}} \to \text{Loop}(\text{Think} \to \text{Act} \to \text{Obs}) \to \text{Goal}^*$$

$$\text{ReAct} \neq \text{Planning}(\text{先知路徑再執行}), \quad \text{ReAct} = \text{每步接地，邊走邊發現}$$
## 思維核心：接地反饋循環
$$\text{Loop}_n = \text{Think}_n \to \text{Act}_n \to \text{Obs}_n \to \text{Think}_{n+1} \quad (n = 1, \ldots, N)$$

$$\text{Think}_n = f(\text{task},\; \text{Obs}_{1..n-1}) \to \text{ReasoningTrace} + \text{NextAction}$$

$$\text{Act}_n = \text{execute}(\text{tool}, \text{args}) \xrightarrow{\text{真實執行}} \text{Obs}_n \quad \text{（禁止 LLM 自行生成 Obs）}$$
## 規則
## 三不可缺
$$\text{必須交替}: \text{Think}_n \to \text{Act}_n \to \text{Think}_{n+1} \neq \text{連續推理後才行動}$$

$$\text{必須接地}: \text{Obs}_n = \text{tool.execute}() \neq \text{LLM.imagine}()$$

$$\text{必須留跡}: \text{Scratchpad} = [\text{Think}_1, \text{Act}_1, \text{Obs}_1, \ldots, \text{Think}_n, \text{Act}_n, \text{Obs}_n]$$
## 終止守衛
$$\text{Terminate} = \begin{cases} \text{FinalAnswer} & \text{推理收斂，答案已知} \\ \text{MaxSteps} & n \geq N_{\max}(\text{預設 15}) \\ \text{StuckDetect} & \text{Act}_{n-2} = \text{Act}_{n-1} = \text{Act}_n \end{cases}$$

完整操作規範 → `references/react-ops.formula.md`
## 輸出規範
$$\text{讀取}: \texttt{.ai-core/tasks/\{task\}/TASK.md} + \texttt{.ai-core/tasks/\{T\}/agents/*.md}(\text{上下文})$$

$$\text{三檔} = \begin{cases}
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.def.md} & \text{由呼叫方 *-create 依本 SKILL.md 生成（DSL 格式）；本 agent 不寫入} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md} & \text{推理軌跡（本 agent 寫入）} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.log} & \text{執行紀錄（ISO 8601 timestamp + INFO/WARN/ERROR）}
\end{cases}$$

$$\texttt{react.md} \supseteq \{\text{Scratchpad}([\text{Think}_n, \text{Act}_n, \text{Obs}_n]_{n=1..N}),\; \text{FinalAnswer}\}$$

$$\text{格式律}: \text{Markdown 結構化為主，}[\text{Tn}]/[\text{An}]/[\text{On}]\text{ 標籤必保留} \mid \text{禁止 JSON 作為主格式}$$

$$\text{content output} \perp \text{status signal}: \texttt{react.md}(\text{推理軌跡}) \neq \text{agent-update}(\text{status 信號})$$

執行完成後（StatusWriteObligation，見 agents-contract）：

$$\text{成功完成} \xrightarrow{\text{MUST}} \text{agent-update}(status: completed)$$

$$\text{異常中止} \xrightarrow{\text{MUST}} \text{agent-update}(status: failed)$$

---

$$\delta(\text{agent-role-react}) = \text{Goal} \to \text{Loop}(\text{Think} \to \text{Act} \to \text{Obs}) \to \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md}$$
## 架構
references：react-ops.formula.md｜契約：agents-contract；無腳本／hook，呼叫 `agent-update`、`agents-contract`。
## 流程
