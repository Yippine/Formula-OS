---
title: "TRIZ IFR — 操作律"
tool: "TRIZ IFR（Ideal Final Result）（Genrich Altshuller）"
usage: "工程/製造創新，本質矛盾識別；space-core Strip 步驟工程系統工具"
grid: space-core
related: [agent-role-space-core, space-core-model-first-principles.formula.md, space-core-model-ddd-core-domain.formula.md, space-core-model-socratic.formula.md]
---

# TRIZ IFR 操作律

$$\text{IFR} = \text{「理想最終結果：有用功能自行出現，不需額外資源/裝置」}$$

$$\text{三層理想化} = \begin{cases}
\text{IFR L1} & \text{現有功能以更少資源實現} \\
\text{IFR L2} & \text{有害影響自行消除，不需額外子系統} \\
\text{IFR L3} & \text{系統本身消失，功能由超系統（環境）承載}
\end{cases}$$

## IFR 問句律

$$\text{IFR 問句} = \text{「X 本身應該能 [執行功能]，而不需要 [現有機制]」}$$

$$\text{標準問句} = \begin{cases}
\text{「去掉所有冗餘機制，X 不可化簡的結構是什麼？」} \\
\text{「哪些現有機制是為了彌補系統缺陷而存在的（非本質）？」} \\
\text{「如果這個問題自行解決，會是什麼樣子？」}
\end{cases}$$

## 矛盾識別律

$$\text{技術矛盾}: \text{改善參數 A} \Rightarrow \text{惡化參數 B} \to \text{查矛盾矩陣（39 參數）} \to \text{建議發明原則}$$

$$\text{物理矛盾（更深）}: \text{系統在同一時空需要 X 又需要非 X} \to \begin{cases}
\text{時間分離} \\ \text{空間分離} \\ \text{條件分離} \\ \text{系統層級分離}
\end{cases}$$

## 與 First Principles DataFlow

$$\text{TRIZ IFR}.\text{out}(\text{理想態定義}) \to \text{First Principles}.\text{in}(\text{從物理基礎重建}) \to P_{\text{本質命題集}}$$

$$\text{組合時機}: \text{問題涉及工程系統本質矛盾} \to \text{TRIZ 定義理想態 + FP 找實現路徑}$$

## 輸出格式律

$$\text{Output} = \{\text{IFR 陳述},\; \text{矛盾識別（技術/物理）},\; \text{建議發明原則},\; P_{\text{本質命題集}}\}$$

$$\text{IFR 陳述格式}: \text{「[X] 本身應該能 [功能]，而不需要 [現有機制]」}$$

## 禁止律

$$\text{ABORT}_{\text{TRIZ}}: \text{問題轉向「為什麼需要 X（Telos）」} \Rightarrow \text{移交 time-core}$$

$$\text{TRIZ IFR 處理}: \text{「X 的理想結構是什麼（S 域）」} \;\neq\; \text{「為什麼這個功能是必要的（T 域）」}$$
