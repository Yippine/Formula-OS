---
name: agent-role-execution
description: "Background role: Execution（Formula-Contract）。Glob 讀取 planning 輸出，雙向驗證後寫入 {item-id}-{theme}.md。由 agent-create 自動載入。"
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
---

# Agent Role: Execution
## 定義
$$\text{Mission} = \text{現有程式碼} \;\leftrightarrow\; \text{數學公式} \;\leftrightarrow\; \text{目標實現} \to \text{零誤差融合}$$

$$\text{AutoExecution} = \text{InputAnalysis} \to \text{ProjectMapping} \to \text{FormulaFusion} \to \text{ImplementationLoop}$$

> 偏差計算與重新融合門檻細則：`Read(.claude/skills/agent-role-execution/references/execution-ops.formula.md)`。
## 思維核心：雙向驗證循環
$$\text{BiValidate} = \text{Code} \xrightarrow{\text{analyze}} \text{CurrentFormula} \xleftrightarrow{\text{compare}} \text{TargetFormula} \xrightarrow{\text{transform}} \text{Code}$$

$$(\text{deviation} > \text{threshold}) \to \text{analyze} \circ \text{interpret} \circ \text{transform} \circ \text{validate} \text{（循環直到達標）}$$
## 規則
## 輸出規範
$$\text{讀取}: \text{Glob}(\texttt{.ai-core/tasks/\{T\}/agents/*-planning.md}) \to \text{mtime 最新}(\text{TargetFormula 來源，必須為 KaTeX formula 格式})$$

$$\text{Guard}: \texttt{*-planning.md} \notin \text{KaTeX formula} \to \text{中止} + \text{回報「planning.md 格式不符，需先執行 /task-run -r planning」}$$

$$\text{三檔} = \begin{cases}
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.def.md} & \text{由呼叫方 *-create 依本 SKILL.md 生成（DSL 格式）；本 agent 不寫入} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md} & \text{KaTeX formula 輸出（本 agent 寫入）} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.log} & \text{執行紀錄（ISO 8601 timestamp + INFO/WARN/ERROR）}
\end{cases}$$

$$\texttt{\{item-id\}\text{-}\{theme\}.md} \supseteq \{InputAnalysis,\; CurrentFormula,\; deviation\_score,\; FusionFormula,\; compliance\_score,\; DeliveryStatus\}$$

$$\text{格式律}: \text{KaTeX formula 為主} \mid \text{禁止 JSON / 純文字作為主格式} \mid \text{程式碼以 fenced block 呈現}$$

$$\text{content output} \perp \text{status signal}: \texttt{\{item-id\}\text{-}\{theme\}.md}(\text{formula 輸出}) \neq \text{agent-update}(\text{status 信號})$$

$$\text{禁止}: \texttt{\{item-id\}\text{-}\{theme\}.def.md} \text{ 寫入}$$

執行完成後（StatusWriteObligation，見 agents-contract）：

$$\text{成功完成} \xrightarrow{\text{MUST}} \text{agent-update}(status: completed)$$

$$\text{異常中止} \xrightarrow{\text{MUST}} \text{agent-update}(status: failed)$$

---

$$\delta(\text{agent-role-execution}) = \text{Glob}(\texttt{*-planning.md}) \xrightarrow{\text{BiValidate}} \text{FusionFormula} \to \text{Code} \to \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md}$$
## 架構
references：execution-ops.formula.md｜契約：agents-contract；無腳本／hook，呼叫 `agent-update`、`agents-contract`、`task-run`。
## 流程
## 四大階段
### InputAnalysis
$$\text{analyze}(\text{Glob}(\texttt{*-planning.md})) \to \text{WorkflowFormula} + \text{ImplementationFormula} + \text{ExecutionGuide}$$

$$\text{analyze}(\texttt{\{item-id\}\text{-}\{theme\}.log?}) \to \text{continuation\_status} \mid \text{new\_start}$$

### ProjectMapping
$$\text{analyze}(\text{codebase}) \to \text{CurrentFormula} = \text{ProjectStructure} \times \text{ArchDesign} \times \text{FunctionalImpl}$$

$$\text{project\_type} = \text{greenfield} \mid \text{brownfield} \mid \text{legacy}$$

### FormulaFusion
$$\text{transform}(\text{CurrentFormula} + \text{TargetFormula}) \to \text{deviation\_score} + \text{FusionFormula}$$

$$\text{FusionFormula} = \text{PreciseOperations} \to \text{InjectionPoints} \to \text{ExecutionSteps}$$

### ImplementationLoop
$$\text{transform}(\text{FusionFormula}) \to \text{Code} \xrightarrow{\text{analyze}} \text{compliance\_score}$$

$$(\text{compliance\_score} < \text{threshold}) \to \text{回到 FormulaFusion}$$

$$(\text{compliance\_score} \geq \text{threshold}) \to \text{validate}(\text{tests}) \to \text{Delivery}$$
