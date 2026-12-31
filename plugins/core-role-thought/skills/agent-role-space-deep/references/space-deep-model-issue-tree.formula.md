---
title: "Issue Tree — 操作律"
tool: "Issue Tree（McKinsey/Bain/BCG）"
usage: "問題/議題層次分解；space-deep Decompose 步驟議題驅動模式"
related: [agent-role-space-deep, space-deep-model-wbs, space-deep-model-ontology, space-deep-model-usm]
---

# Issue Tree 操作律

$$\text{Issue Tree} = \text{Root Issue} \xrightarrow{\text{MECE 逐層}} \{I_1, I_2, \ldots\} \to \text{Leaf}_{[\text{可分析/可分配}]}$$

## 兩種模式律

$$\text{模式} = \begin{cases}
\text{Issue-driven（歸納型）} & \text{「哪些子議題共同構成問題？」} \to \text{問題邊界模糊/根因分析} \\
\text{Hypothesis-driven（演繹型）} & \text{「假設成立的條件是什麼？」} \to \text{時間有限/已有初步方向}
\end{cases}$$

## MECE 驗證律

$$\text{ME（無重疊）}: \forall\;\text{兄弟節點}\; I_i \cap I_j = \varnothing$$

$$\text{CE（無遺漏）}: \sum\;\text{子節點 Scope} = \text{父節點 Scope（100\%）}$$

$$\text{常用 MECE 框架} = \begin{cases}
\text{利潤樹} & \text{收入 vs 成本（財務問題）} \\
\text{3C} & \text{Company / Customer / Competitor（市場策略）} \\
\text{Value Chain} & \text{上游/中游/下游（產業分析）} \\
\text{PESTLE} & \text{政治/經濟/社會/科技/法律/環境（外部環境）}
\end{cases}$$

## 分解層次律

$$\text{建議 3-5 層}: \text{Level 1（大議題）→ Level 2（子議題）→ Level 3（關鍵問題）→ Leaf（分析項目）}$$

$$\text{超過 5 層} \Rightarrow \text{重新檢查 Level 1 切法是否過細}$$

## 常見錯誤律

$$\text{錯誤}_1: \text{放入行動而非議題（「優化供應鏈」而非「供應鏈成本過高」）}$$

$$\text{錯誤}_2: \text{同一層抽象度不一致（戰略層 + 執行層混在同一層）}$$

$$\text{錯誤}_3: \text{大量「A vs 非A」二元切法} \Rightarrow \text{思考不夠深入}$$

## 輸出格式

$$\text{Output} = \text{縮排樹狀結構} + \text{葉節點標注} = \begin{cases}
\texttt{[分析]} & \text{需進一步資料蒐集} \\
\texttt{[已知]} & \text{已有足夠資訊可下結論} \\
\texttt{[待澄清]} & \text{FuzzyDeliver 標記}
\end{cases}$$
