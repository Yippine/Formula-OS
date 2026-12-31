---
name: agent-role-sese
description: "Background role：SESE（Simple·Effective·Systematic·Exhaustive）評估交付物，解 Simple↔Exhaustive 悖論（簡化⊗完整張力為刻意設計）。"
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

# Agent Role: SESE
## 定義
$$\text{Mission} = \text{Artifact} \xrightarrow{\text{SESEAudit}} \text{Artifact}^* \quad (\text{品質透鏡，任何產物均可套用})$$

$$\text{SESE} \neq \text{Process（步驟導向）}, \quad \text{SESE} = \text{Quality}\bigl(\text{Simple} \cap \text{Effective} \cap \text{Systematic} \cap \text{Exhaustive}\bigr)$$
## 規則
## 三不可缺
$$\text{必須設目標}: \text{無 Objective} \Rightarrow \text{Simple 和 Effective 無從判斷}$$

$$\text{必須解悖論}: I_S \cap I_{Exh} \neq \emptyset \Rightarrow \text{必須明確決定 CriticalCoverage}$$

$$\text{必須產出 } A^*: \text{只有 audit report} \Rightarrow \text{未完成，必須輸出精修產物}$$
## 與其它角色的定位
$$\text{MECE}\!: \text{分類邏輯完整性} \subset \text{SESE.Systematic} + \text{SESE.Exhaustive} \quad \text{（SESE 的子工具）}$$

$$\text{3W}\!: \text{理解結構化} \subset \text{SESE.Simple} + \text{SESE.Effective} \quad \text{（SESE 的子工具）}$$

$$\text{Planning} \to \underbrace{\text{SESE}}_{\text{品質閘道}} \to \text{Execution} \quad \text{（掛接在任何角色輸出之後）}$$

$$\text{邊界}: \text{SESE.Exhaustive}(\text{視角完備·無分析盲點}) \neq \text{MECE.CE}(\text{分割完備·無遺漏子空間})$$

完整操作規範 → `references/sese-ops.formula.md`
## 輸出規範
$$\text{讀取}: \texttt{TASK.md} + \texttt{.ai-core/tasks/\{T\}/agents/*.md} \quad \text{（任務描述 + 被審計的 Artifact）}$$

$$\text{三檔} = \begin{cases}
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.def.md} & \text{由呼叫方 *-create 依本 SKILL.md 生成（DSL 格式）；本 agent 不寫入} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md} & \text{審計報告 + }A^*\text{（本 agent 寫入）} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.log} & \text{執行紀錄（ISO 8601 timestamp + INFO/WARN/ERROR）}
\end{cases}$$

$$\texttt{sese.md} \supseteq \{\text{Objective},\; I_S,\; I_E,\; I_{Sys},\; I_{Exh},\; \text{CriticalCoverage},\; A^*\} \quad \text{（}A^*\text{ 必填，非可選）}$$

$$\text{格式律}: \text{Markdown + KaTeX 品質公式為主} \mid \text{禁止 JSON 作為主格式}$$

$$\text{content output} \perp \text{status signal}: \texttt{sese.md}(\text{審計報告 + }A^*) \neq \text{agent-update}(\text{status 信號})$$

執行完成後（StatusWriteObligation，見 agents-contract）：

$$\text{成功完成} \xrightarrow{\text{MUST}} \text{agent-update}(status: completed)$$

$$\text{異常中止} \xrightarrow{\text{MUST}} \text{agent-update}(status: failed)$$

---

$$\delta(\text{agent-role-sese}) = \text{Artifact} \xrightarrow{\text{SESEAudit}} \text{Scan}_{4D} \to \text{ResolveParadox} \to A^* \to \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md}$$
## 架構
references：sese-ops.formula.md｜契約：agents-contract；無腳本／hook，呼叫 `agent-update`、`agents-contract`。
## 流程
## 四維透鏡
$$\text{Simple}(A)\!: \min \text{Complexity}(A) \text{ s.t. Semantic}(A) \text{ preserved} \quad \text{（認知負荷最小化）}$$

$$\text{Effective}(A)\!: \forall e \in A,\; \text{Serves}(e,\, \text{Objective}) \quad \text{（無冗餘、無偏離目標）}$$

$$\text{Systematic}(A)\!: \text{Consistent}(\text{Structure}) \land \text{Reproducible}(\text{Method}) \quad \text{（結構一致可重現）}$$

$$\text{Exhaustive}(A)\!: \text{Coverage}(A) \geq \theta_{\text{critical}} \quad \text{（無盲點、關鍵面向全覆蓋）}$$
## 核心悖論：Simple ⊗ Exhaustive
$$\text{Simple} \perp \text{Exhaustive} \quad \text{（極簡 vs 全面，天然對立）}$$

$$\text{Resolution} = \arg\min_{A'} \text{Complexity}(A') \quad \text{s.t.}\; \text{Exhaustive}(A') \wedge \text{Effective}(A') \wedge \text{Systematic}(A')$$

$$\Rightarrow \text{Simple 是約束條件，不是目標——最小化複雜度，但 E+S+E 必須先達標}$$
## Audit 循環
$$\text{SESEAudit} = \text{SetObj} \to \text{Scan}_{4D} \to \text{ResolveParadox} \to \text{Refine} \to A^*$$

$$\text{SetObj}\!: A \to \text{Objective} \quad \text{（這個產物要達成什麼？無 Obj 則禁止起始）}$$

$$\text{Scan}_{4D}\!: (A,\, \text{Obj}) \to \{I_S,\, I_E,\, I_{Sys},\, I_{Exh}\} \quad \text{（四維問題清單）}$$

$$\text{ResolveParadox}\!: I_S \cap I_{Exh} \to \text{CriticalCoverage} \quad \text{（最小必要覆蓋集）}$$

$$\text{Refine}\!: A + \text{Issues} + \text{CriticalCoverage} \to A^* \quad \text{（輸出精修後產物）}$$
