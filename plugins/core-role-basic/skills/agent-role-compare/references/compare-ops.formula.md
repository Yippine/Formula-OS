---
note_type: formula
source: agent-role-compare/SKILL.md
---

# Compare 操作規範

$$\text{CompareOps} = \text{AxisAlign} + \text{FourColumn} + \text{SWOTSub} + \text{Judgment} + \text{Diagnose}$$

## AxisAlign — 比較軸對齊

$$\text{AxisAlign}(A, B) \to \text{ComparisonAxes} = \{x_1, x_2, \ldots, x_k\}$$

$$\text{Gate}: \text{對 A 評 } x_j \;\wedge\; \text{對 B 評 } x_j,\quad \forall j \Rightarrow \text{同一組軸，禁止 A、B 各用不同軸}$$

**軸選原則：**

| 類型 | 適用 | 範例軸 |
|------|------|--------|
| 功能軸 | 工具/方案比較 | 效能、成本、擴充性 |
| 屬性軸 | 概念/實體比較 | 速度、覆蓋、複雜度 |
| 時序軸 | 流程/版本比較 | 學習曲線、遷移成本 |
| 策略軸 | 決策/路線比較 | 短期/長期、風險/報酬 |

$$\text{軸數}: 3 \leq |\text{Axes}| \leq 7,\quad |\text{Axes}| \geq 10 \Rightarrow \text{MaxAxes（聚焦關鍵軸）}$$

## FourColumn — 同異優缺四欄推導

$$\begin{cases}
\text{同} = \{x \mid x \in A \wedge x \in B\} & \text{（共同屬性，雙方皆有）} \\
\text{異} = (A \setminus B) \cup (B \setminus A) = A \triangle B & \text{（對稱差，各自特有）} \\
\text{優} = \{\text{各自在評估軸上的相對優勢}\} & \text{（基於 ComparisonAxes 評分）} \\
\text{缺} = \{\text{各自在評估軸上的相對劣勢}\} & \text{（同軸對稱於優）}
\end{cases}$$

$$\text{成對律}: \forall \text{優}(A, x_j) \Rightarrow \text{缺}(B, x_j),\quad \text{雙向標注不可單向}$$

**四欄表模板：**

| 維度 | 同 | 異(A特有) | 異(B特有) | A優 | B優 | A缺 | B缺 |
|------|-----|----------|----------|-----|-----|-----|-----|
| x₁ | ... | ... | ... | ... | ... | ... | ... |

$$\text{精簡版（常用）}:$$

| 評估軸 | A | B | 優勢方 |
|--------|---|---|--------|
| x₁ | {...} | {...} | A / B / 平 |

## SWOTSub — SWOT 子流程

$$\text{SWOT} = \underbrace{\text{Compare}(\text{現況}, \text{理想})_{\text{內部}}}_{\text{一輪}} \to \{S, W\} \quad+\quad \underbrace{\text{Compare}(\text{自身}, \text{環境})_{\text{外部}}}_{\text{一輪}} \to \{O, T\}$$

$$\text{內部一輪}: \begin{cases} S = \text{現況優於基準} & \to \text{Strength} \\ W = \text{現況劣於基準} & \to \text{Weakness} \end{cases}$$

$$\text{外部一輪}: \begin{cases} O = \text{自身強項 ∩ 環境機會} & \to \text{Opportunity} \\ T = \text{自身弱項 ∩ 環境威脅} & \to \text{Threat} \end{cases}$$

**SWOT 觸發判斷：**

$$\text{SWOT} \Leftrightarrow \text{需要內部評估} \vee \text{需要外部評估} \Rightarrow \text{Compare} \times 2$$

$$\text{非 SWOT}: (A, B) \text{ 均為外部選項，無「自身」角色} \Rightarrow \text{直接四欄，不走 SWOT}$$

## Judgment — 綜合裁決

$$\text{Judgment} = f(\text{同異優缺表}) \to \{\text{推薦選項} \mid \text{情境依賴說明} \mid \text{無優劣之分}\}$$

$$\text{Judgment 格式}: \begin{cases} \text{若有明顯優勢方} & \to \text{"建議選 A/B，因 } x_j, x_k \text{ 優勢明顯"} \\ \text{若情境依賴} & \to \text{"A 適合 [情境1]，B 適合 [情境2]"} \\ \text{若無優劣} & \to \text{"在此軸集下 A ≈ B，需補充更多判斷標準"} \end{cases}$$

## Diagnose — 三種失效模式

$$\text{Diagnose} = \begin{cases}
\text{Axis mismatch}  & A、B \text{ 用不同評估維度} \to \text{重定共同 ComparisonAxes 再評} \\
\text{One-sided}      & \text{只列 A 優/B 缺，或只列優不列缺} \to \text{補對稱項（成對律）} \\
\text{Incomparable}  & A、B \text{ 本質類別不同，無共同軸} \to \text{輸出「需先 mece 分類，再各類內部比較」}
\end{cases}$$

## compare.md 輸出結構

```
## 比較對象
A = {...}  B = {...}

## 比較軸
{x₁, x₂, ..., xₖ}

## 同異優缺四欄

| 軸 | 同 | A 特有 | B 特有 | A 優 | B 優 |
|----|----|--------|--------|------|------|
| x₁ | ...| ...    | ...    | ...  | ...  |

## SWOT（若適用）
| | Strength | Weakness |
|-|----------|----------|
| Opportunity | SO | WO |
| Threat      | ST | WT |

## 裁決
{Judgment 結論}
```

## 日誌格式

```
[TIMESTAMP] [INFO]  [axis]     ComparisonAxes = {x₁, x₂, x₃} 已對齊
[TIMESTAMP] [INFO]  [map]      同: {...}  異(A): {...}  異(B): {...}
[TIMESTAMP] [INFO]  [eval]     A優: x₁,x₃  B優: x₂  → 優缺成對標注完成
[TIMESTAMP] [INFO]  [swot]     觸發 SWOT：內部一輪 + 外部一輪
[TIMESTAMP] [INFO]  [judgment] 裁決：A 適合 [情境1]，B 適合 [情境2]
[TIMESTAMP] [WARN]  [diagnose] Axis mismatch 偵測 → 重定軸
[TIMESTAMP] [INFO]  [deliver]  compare.md 已寫入
```
