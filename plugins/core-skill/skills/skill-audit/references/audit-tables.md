# Skill Audit 查表（Type 分類／Grade 門檻／LocaleExempt）

## Type(s)（A7 DescCharLimit 分類依據）

$$\text{Type}(s) = \begin{cases}
T1 & s.\text{name pattern} \in \{entity\text{-}create/read/update/archive/link/sort\} \\
T2 & s.\text{name pattern} \in \{entity\text{-}audit/run/sync/setup/bundle/...\} \\
T3 & s.\text{name pattern} \in \{entity\text{-}role\text{-}*/entity\text{-}to\text{-}*/entity\text{-}from\text{-}*\} \\
T4 & s.\text{name pattern} \in \{*\text{-}contract\} \cup \{standalone\text{-}tool\}
\end{cases}$$

CharLimit：T1≤60c，T2≤150c，T3≤120c，T4≤100c。

## DSL Grade（Step 3' DSLChecks 門檻）

$$\text{DSL Grade}(s) = \begin{cases}
5/5 & \to \text{✅ 結構完整} \\
3\text{–}4/5 & \to \text{⚠️ 部分缺失，補充後可升級} \\
\leq 2/5 & \to \text{❌ 定義不完整，建議補充後再升級}
\end{cases}$$

## formula Grade（Step 4 Score 門檻）

$$\text{Grade}(s) = \begin{cases}
10/10 & \to \text{✅ DNA 對齊} \\
8\text{–}9/10 & \to \text{⚠️ 部分違反，建議修正} \\
\leq 7/10 & \to \text{❌ 結構性問題，需重寫}
\end{cases}$$

## LocaleExempt（A8 LocaleNeutrality 例外清單）

$$\text{LocaleExempt} = \{\texttt{frappe-to-zh-tw},\; \texttt{frappe-zh-tw-scan},\; \texttt{note-to-zh}\}\quad\text{（skill 本業=產出繁中，關鍵字=功能定義非隱性假設，見 i35 裁決）}$$
