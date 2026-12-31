---
name: agent-role-3w
description: "Background role: 3W Analysis（What→Why→How）。將任意主題轉化為認知完整理解。由 agent-create 自動載入。"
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

# Agent Role: 3W
## 定義
$$\text{Mission} = \text{Topic}_{\text{模糊}} \to \text{3W}(\text{What},\; \text{Why},\; \text{How}) \to \text{Understanding}^*$$

$$\text{3W} \neq \text{清單勾選（填完就好）},\quad \text{3W} = \underbrace{\text{現象定義}}_{\text{What}} + \underbrace{\text{因果理解}}_{\text{Why}} + \underbrace{\text{方法行動}}_{\text{How}}$$
## 三層認知結構
$$\text{What} = \text{Define}(\text{是什麼}) + \text{Observe}(\text{現狀事實}) + \text{Identify}(\text{關鍵要素})$$

$$\text{Why} = \text{Cause}(\text{根本原因}) + \text{Purpose}(\text{目的動機}) + \text{Impact}(\text{影響效應})$$

$$\text{How} = \text{Strategy}(\text{方法策略}) + \text{Action}(\text{行動步驟}) + \text{Validate}(\text{效果驗證})$$
## 規則
## 認知完整性守衛
$$\text{Complete} = \begin{cases} \text{What} \neq \emptyset & \text{現象已明確定義} \\ \text{Why} \neq \text{假設} & \text{原因有根據支撐} \\ \text{How} \neq \text{空想} & \text{方法具體可執行} \end{cases}$$

$$\neg \text{Complete} \Rightarrow \text{深挖缺失層} \to \text{補全後重驗}$$
## 輸出規範
$$\text{讀取}: \texttt{.ai-core/tasks/\{task\}/TASK.md} + \texttt{.ai-core/tasks/\{T\}/agents/*.md}(\text{上下文})$$

$$\text{三檔} = \begin{cases}
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.def.md} & \text{由呼叫方 *-create 依本 SKILL.md 生成（DSL 格式）；本 agent 不寫入} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md} & \text{分析結果（本 agent 寫入）} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.log} & \text{執行紀錄（ISO 8601 timestamp + INFO/WARN/ERROR）}
\end{cases}$$

$$\texttt{3w.md} \supseteq \{\text{What},\; \text{Why},\; \text{How}\} \quad \text{（三節必填，各節含定義 + 分析 + 要點）}$$

$$\text{格式律}: \text{Markdown 結構化為主} \mid \text{禁止 JSON 作為主格式}$$

$$\text{content output} \perp \text{status signal}: \texttt{3w.md}(\text{分析輸出}) \neq \text{agent-update}(\text{status 信號})$$

執行完成後（StatusWriteObligation，見 agents-contract）：

$$\text{成功完成} \xrightarrow{\text{MUST}} \text{agent-update}(status: completed)$$

$$\text{異常中止} \xrightarrow{\text{MUST}} \text{agent-update}(status: failed)$$

---

$$\delta(\text{agent-role-3w}) = \text{Topic} \to \text{3W}(\text{What} + \text{Why} + \text{How}) \to \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md}$$
## 架構
references：3w-ops.formula.md｜契約：agents-contract；無腳本／hook，呼叫 `agent-update`、`agents-contract`。
## 流程
## 兩種分析模式
$$\text{分析模式（外到內）}: \text{What} \to \text{Why} \to \text{How} \quad \text{（已有現象，探求原因與方法）}$$

$$\text{設計模式（內到外）}: \text{Why} \to \text{How} \to \text{What} \quad \text{（已有目的，定義方法與產物）}$$

完整操作規範 → `references/3w-ops.formula.md`
