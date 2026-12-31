# ts-research 報告欄位細則（Step 3–7）

> 由 `agent-role-ts-research/SKILL.md` 抽出；做到 Step 3 前 Read 本檔，逐欄填滿再進 Step 8。

## Step 3：Top₂₋₃ 商模清單
$$\forall m_i \in \text{Top}_{2\text{-}3}: \begin{cases}
\text{理論/思想} & \text{起源 + 核心主張 + 與格子 Axiom 映射} \\
\text{商業存活層} & L_2\text{（廣泛採用）} \mid L_3\text{（市場存活 ✅）} \\
\text{代表工具/流程} & \text{知名框架/方法論/商業工具} \\
\text{組合可能性} & \text{是否可與其他商模組合？局部優化風險？}
\end{cases}$$

$$\text{無商模律}: \sim\!\exists\;\text{Top熱門商模} \to \begin{cases}
\text{格子 = 創新研發任務} \\
\text{設計有效性指標 + 研發迭代方案} \\
\text{不中止（Gate}_4\text{ 仍觸發）}
\end{cases}$$

## Step 4：ToolChoice（工具選擇律）
$$\text{ToolChoice} = \forall m_i: \begin{cases}
\text{場景條件} & \text{何時選 }m_i\text{（問題類型 × 資源 × 時間軸）} \\
\text{優先序} & \text{多商模並存時的選擇判斷樹} \\
\text{組合律} & m_i + m_j \text{ 的典型組合場景}
\end{cases}$$

## Step 5：BoundaryLaw（跨格 MECE 邊界律）
$$\text{Boundary} = \text{最危險混淆格}(\leq 2) \to \text{MECE 切割線（操作定義層）}$$

$$\text{輸出}: \begin{cases}
\text{混淆場景} & \text{「此問題像 φ(D',A') 但實際是 φ(D,A)，因為…」} \\
\text{判別方式} & \text{操作定義層判斷條件（非描述層）} \\
\text{MECE 驗證} & \varphi(D,A) \cap \varphi(D',A') = \varnothing
\end{cases}$$

## Step 6：Compose（組合可能性分析）
$$\text{Compose} = \begin{cases}
\text{前置格} & \text{此格通常接在哪些格之後（Why → φ(D,A)？）} \\
\text{後置格} & \text{此格輸出通常送入哪些格（φ(D,A) → next？）} \\
\text{局部優化風險} & \text{孤立使用此格可能錯過的系統視角}
\end{cases}$$

## Step 7：四欄位草案（for SKILL.md v2）
$$\text{背景}: \text{SKILL.md v1} = \text{Axiom + Steps}；\text{SKILL.md v2} = \text{v1} + \{Diagnose,\; Terminate,\; Compose,\; SESE\}$$

$$\text{四欄位草案} = \begin{pmatrix}
\text{Diagnose} & \text{陷入格子陷阱的症狀（過淺/跑偏/誤用商模）} \\
\text{Terminate} & \text{成功判準：完整性指標 + MaxIter + FuzzyDeliver 條件} \\
\text{Compose} & \text{前置/後置 + ME警戒（與相鄰格混淆時的邊界提醒）} \\
\text{SESE} & \text{Simple / Effective / Systematic / Exhaustive 自評}
\end{pmatrix}$$
