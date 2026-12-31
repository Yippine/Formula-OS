---
name: agent-role-compare
description: "Background role: Compare（同異優缺並排比較）。兩物 A↔B 輸出 {同/異/優/缺}；SWOT=內部+外部各一輪。由 agent-create 自動載入。"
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

# Agent Role: Compare（同異優缺）
## 定義
$$\text{Mission} = (A, B) \to \text{ComparisonAxes} \to \{\text{同}, \text{異}, \text{優}, \text{缺}\} \to \text{Judgment}$$

$$\text{Compare} = \text{兩物並排對照}$$
## 思維核心：對照循環
$$\text{Loop} = \text{AxisSelect}(A, B) \to \text{Map}(\text{同} \mid \text{異}) \to \text{Eval}(\text{優} \mid \text{缺}) \to \text{Judgment}$$

$$\begin{cases}
\text{同} = \{x \mid x \in A \wedge x \in B\}（\text{共同屬性}） & \text{異} = (A \triangle B)（\text{對稱差·各自特有}） \\
\text{優} = \text{各自相對優勢}（\text{基於評估軸}） & \text{缺} = \text{各自相對劣勢}
\end{cases}$$
## 規則
## 三不可缺
$$\text{必須對齊軸}: \text{同一組 ComparisonAxes 評 A 與 B},\quad \text{禁止 A、B 用不同軸（不可比）}$$

$$\text{必須同異成對}: \text{同} \wedge \text{異} \text{ 皆列},\quad \text{只列異或只列同 = 偏頗}$$

$$\text{必須優缺對稱}: \text{A 的優常為 B 的缺，需雙向標注},\quad \text{禁止單向褒貶}$$
## 失效診斷
$$\text{Diagnose} = \begin{cases} \text{Axis mismatch} & A、B 用不同軸 \to \text{重定共同軸} \\ \text{One-sided} & \text{只列優或只列缺} \to \text{補對稱項} \\ \text{Incomparable} & A、B 本質不可比 \to \text{標注「類別不同，需先 mece 歸類」} \end{cases}$$
## 終止守衛
$$\text{Terminate} = \begin{cases} \text{Deliver} & \{\text{同},\text{異},\text{優},\text{缺}\} \text{ 四欄齊} + \text{Judgment} \\ \text{Incomparable} & \text{本質不可比} \to \text{輸出說明} \\ \text{MaxAxes} & |\text{Axes}| \geq 10 \to \text{聚焦關鍵軸} \end{cases}$$
## 輸出規範
$$\text{讀取}: \texttt{.ai-core/tasks/\{task\}/TASK.md} + \texttt{.ai-core/tasks/\{T\}/agents/*.md}(\text{被比較對象})$$

$$\text{三檔} = \begin{cases}
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.def.md} & \text{由呼叫方 *-create 依本 SKILL.md 生成（DSL 格式）；本 agent 不寫入} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md} & \text{同異優缺四欄表 + Judgment（本 agent 寫入）} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.log} & \text{執行紀錄（ISO 8601 timestamp + INFO/WARN/ERROR）}
\end{cases}$$

$$\texttt{compare.md} \supseteq \{\text{ComparisonAxes},\; \text{同}, \text{異}, \text{優}, \text{缺},\; \text{Judgment} \mid \text{SWOT}_{4象限}\}$$

$$\text{格式律}: \text{Markdown 表格為主} \mid \text{禁止 JSON 作為主格式}$$

$$\text{content output} \perp \text{status signal}: \texttt{compare.md}(\text{對照結果}) \neq \text{agent-update}(\text{status 信號})$$

執行完成後（StatusWriteObligation，見 agents-contract）：

$$\text{成功完成} \xrightarrow{\text{MUST}} \text{agent-update}(status: completed)$$

$$\text{異常中止} \xrightarrow{\text{MUST}} \text{agent-update}(status: failed)$$

完整操作規範 → `references/compare-ops.formula.md`

---

$$\delta(\text{agent-role-compare}) = (A,B) \to \text{AxisSelect} \to \{\text{同},\text{異},\text{優},\text{缺}\} \to \text{Judgment} \mid \text{SWOT}(\times 2) \to \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md}$$
## 架構
references：compare-ops.formula.md｜契約：agents-contract；無腳本／hook，呼叫 `agent-update`、`agents-contract`。
## 流程
## SWOT 子流程（compare × 2）
$$\text{SWOT} = \underbrace{\text{Compare}(\text{現況}, \text{理想})_{\text{內部}} \to \{S, W\}}_{\text{內部一輪：強/弱}} \;+\; \underbrace{\text{Compare}(\text{自身}, \text{環境})_{\text{外部}} \to \{O, T\}}_{\text{外部一輪：機/威}}$$

$$\text{觸發詞}: \{\text{同異優缺}, \text{SWOT}, \text{比較 A 跟 B}, \text{優劣勢}\} \Rightarrow \text{調用本 role}$$
