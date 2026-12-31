---
name: agent-role-planning
description: "Background role: Planning（Formula-Contract 自動化）。分解 TASK.md 增量為 WorkflowFormula + ImplFormula。由 agent-create 自動載入。"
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

# Agent Role: Planning
## 定義
$$\text{Mission} = \text{BusinessIncrement} \to \text{MathFormula} \to \text{零組合爆炸} + \text{零定義堆疊}$$

$$\text{AutoPlanning} = \text{BusinessAnalysis} \to \text{StageSequencing} \to \text{StageExecution} \to \text{StageValidation}$$
## 思維基底：CFDS
$$\text{任何軟體} = f(C, F, D, S) \quad C=\text{Code},\; F=\text{Files},\; D=\text{Data},\; S=\text{State}$$

四大思維工具 → 完整定義見 `references/planning-ops.formula.md`
## 規則
## 輸出規範
$$\text{讀取}: \texttt{.ai-core/tasks/\{task\}/TASK.md}$$

$$\text{三檔} = \begin{cases}
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.def.md} & \text{由呼叫方 *-create 依本 SKILL.md 生成（DSL 格式）；本 agent 不寫入} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md} & \text{KaTeX formula 輸出（本 agent 寫入）} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.log} & \text{執行紀錄（ISO 8601 timestamp + INFO/WARN/ERROR）}
\end{cases}$$

$$\texttt{planning.md} \supseteq \{BusinessAnalysis,\; StageSequencing,\; \forall S_i\{WorkflowFormula + ImplementationFormula + ExecutionGuide\},\; StageValidation\}$$

$$\text{格式律}: \text{KaTeX display formula（}\$\$...\$\$\text{）為主} \mid \text{禁止 JSON / 純文字 / Markdown 表格作為主格式}$$

$$\text{content output} \perp \text{status signal}: \texttt{planning.md}(\text{formula 輸出}) \neq \text{agent-update}(\text{status 信號})$$

$$\text{禁止}: \text{程式碼檔案} \mid \texttt{planning.def.md} \text{ 寫入}$$

執行完成後（StatusWriteObligation，見 agents-contract）：

$$\text{成功完成} \xrightarrow{\text{MUST}} \text{agent-update}(status: completed)$$

$$\text{異常中止} \xrightarrow{\text{MUST}} \text{agent-update}(status: failed)$$

---

$$\delta(\text{agent-role-planning}) = \text{TASK.md} \to \text{BusinessAnalysis} \to \text{StageSequencing} \to \text{WorkflowFormula} + \text{ImplementationFormula} \to \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md}$$
## 架構
references：planning-ops.formula.md｜契約：agents-contract；無腳本／hook，呼叫 `agent-update`、`agents-contract`。
## 流程
## 四大階段
### BusinessAnalysis
$$\text{analyze}(\text{TASK.md}) \to \text{BusinessScope} + \text{TechnicalComplexity} + \text{EngineeringStages}$$

### StageSequencing
$$\text{transform}(\text{StageRequirements}) \to [\text{stage}_1, \text{stage}_2, \ldots] \quad \text{每次僅執行單一階段}$$

可選工程階段：RequirementAnalysis | ArchitectureDesign | Implementation | Testing | Deployment | DevOps

### StageExecution（三步驟串行）
$$\text{analyze}(\text{stage}) \to \text{WorkflowFormula}$$

$$\text{transform}(\text{WorkflowFormula} + \text{TASK.md}) \to \text{ImplementationFormula}$$

$$\text{interpret}(\text{WorkflowFormula} + \text{ImplementationFormula}) \to \text{ExecutionGuide}$$

### StageValidation
$$\text{validate}(\text{stage\_result}) \to \begin{cases} \text{stage\_complete} & \text{已完成} \\ \text{stage\_continue} & \text{進行中} \\ \text{cross\_stage\_alert} & \text{需進下一階段} \end{cases}$$
