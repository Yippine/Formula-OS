---
title: "Socratic Questioning — 操作律"
tool: "Socratic Questioning（蘇格拉底六問法）"
usage: "任何域，概念本體定義澄清；space-core Strip 步驟通用輔助工具"
grid: space-core
related: [agent-role-space-core, space-core-model-first-principles.formula.md, space-core-model-triz-ifr.formula.md, space-core-model-ddd-core-domain.formula.md]
---

# Socratic Questioning 操作律

$$\text{Socratic} = \text{六問追問} \to \text{反覆揭示概念本體定義中的隱藏假設} \to \text{迫使澄清至不可再質疑的定義邊界}$$

## 六問框架

$$\text{六問} = \begin{cases}
Q_1\text{（概念澄清）} & \text{「你說的 X 具體是指什麼？」→ 迫使給出操作定義} \\
Q_2\text{（假設挑戰）} & \text{「這個定義背後有什麼前提假設？」→ 識別可質疑假設} \\
Q_3\text{（證據追問）} & \text{「有什麼支撐這個定義是本質而非描述？」→ 檢驗本質性} \\
Q_4\text{（視角測試）} & \text{「從不同視角看，這個定義還成立嗎？」→ 排除視角污染} \\
Q_5\text{（推論後果）} & \text{「如果這個定義成立，會推出什麼命題？」→ 驗證內部一致性} \\
Q_6\text{（元問題）} & \text{「為什麼這個問題值得被問？」→ 識別邊界（若答案跑入 T 域即移交 time-core）}
\end{cases}$$

## 與 space-core 的映射

$$\text{Socratic 在 space-core 的角色} = \text{任何工具（FP/TRIZ/DDD）執行前的「前清場」步驟}$$

$$\text{使用時機} = \begin{cases}
\text{概念定義模糊（X 的邊界不清）} & \to \text{先做 } Q_1 \text{ 澄清再進主工具} \\
\text{多個候選本質定義（不確定哪個是本質）} & \to Q_2 + Q_3 \text{ 測試哪個是假設哪個是事實} \\
\text{本質命題集 P 需要驗證內部一致性} & \to Q_5 \text{ 測試推論後果} \\
\text{Strip 過程停滯（無法繼續剝離）} & \to Q_2 \text{「此定義有隱藏假設嗎？」解鎖}
\end{cases}$$

## 操作步驟律

$$\text{Step 1（概念收緊）}: Q_1 \to \text{確認 X 的操作邊界（不是描述性定義）}$$

$$\text{Step 2（假設剝離）}: Q_2 + Q_3 \to \text{識別「可質疑假設」vs「不可質疑事實」}$$

$$\text{Step 3（一致性驗證）}: Q_5 \to \text{確認候選本質命題集 P 內部無矛盾，能推回 X}$$

$$\text{邊界守衛（CRITICAL）}: Q_6 \text{ 若引發「為什麼需要 X（Telos）」} \to \text{立即 STOP，移交 time-core}$$

## 輸出格式律

$$\text{Output} = \{\text{澄清後的 X 操作定義},\; \text{識別的可質疑假設清單},\; \text{驗證通過的候選本質命題集}\}$$

$$\text{Socratic 輸出直接餵入主工具}: \text{澄清後的操作定義} \to \text{First Principles / TRIZ IFR / DDD Core Domain}$$

## 禁止律

$$\text{ABORT}_{\text{Socratic}}: Q_6 \text{ 答案跑入「為什麼需要 X（目的/Telos）」} \Rightarrow \text{移交 time-core，不在本格繼續}$$

$$\text{Socratic 處理}: \text{「X 的概念邊界是什麼（S 域）」} \;\neq\; \text{「為什麼 X 存在（T 域）」}$$
