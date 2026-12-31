---
title: "I3 判決報告：planning / execution / react 的球別歸屬"
task: 260101-demo-7d7aae
item_id: I3
domain: work
tags: [thought-sphere, 16grid, system-sphere, dual-sphere, architecture-decision, agent-role-classification]
status: published
created: 2026-05-24
workflow: I3-research
input: references/I2-analysis-report.formula.md
synced: a01-naming-and-design-decisions.md, thought-sphere-16grid-plain.md
---
# I3 判決報告：planning / execution / react 的球別歸屬

## 判決框架

$$\text{雙球架構（平行，非層次）}: \text{ThoughtSphere} \perp \text{SystemSphere}$$

$$\text{歸屬} = \begin{cases}
\text{ThoughtSphere} & \phi(D,A)\text{ 格子真理的純認知實作：認知工具}(\forall d\in\text{任意領域})\times\text{AI 賦能}\times\neg\{\text{領域假設}\cup\text{輸出規格}\} \\
\text{SystemSphere} & \text{格子真理} \times \{\text{AI Core 操作上下文} \cup \text{操作協議} \cup \text{特定輸出規格}\} \\
\text{SystemSphere workflow} & \text{多個 SystemSphere roles 的協作序列；非 agent-role，而是 workflow}
\end{cases}$$

$$\text{球別判決測試}: \text{三域替換測試} \wedge \text{第一性原理測試} \to \begin{cases} \text{兩者均 PASS} & \to \text{ThoughtSphere} \\ \text{任一 FAIL} & \to \text{SystemSphere} \end{cases}$$

$$\text{第一性原理測試（φ(S,精) 導出）}= \text{去掉所有 AI Core 假設後，此 role 還有意義嗎}$$

$$\text{三域替換測試（φ(V,精) 元標準）}= \text{詩人} \wedge \text{外科醫生} \wedge \text{城市規劃師均能有效使用（用三個不同領域例子能否說清工具本質）}$$

| Role | 詩人能用嗎？ | 外科醫生能用嗎？ | 城市規劃師能用嗎？ | 結果 |
|---|---|---|---|---|
| planning（現行） | ✗（不懂 TASK.md/Formula）| ✗ | ✗ | SystemSphere |
| execution（現行） | ✗（無 agent 輸出路徑）| ✗ | ✗ | SystemSphere |
| react Pattern | ✓（嘗試→觀察→修詩）| ✓（試藥→觀察→調整）| ✓（試點→評估→修改方案）| ThoughtSphere 潛力 |
| react Role（現行）| ✗（需 LLM tool-use 脈絡）| ✗ | ✗ | SystemSphere 實作 |

## 個別判決

### planning → SystemSphere

$$\text{planning} = \varphi(T,深) \times \{\text{TASK.md 結構知識},\ \text{Formula-DSL / WorkflowFormula 語法},\ \text{AI Core increment 分解邏輯}\}$$

覆蓋率 φ(T,深) ~30%（I2）。強耦合：去 TASK.md 喪失 70% 意義；去 Formula DSL 無法運作。第一性原理測試 FAIL。保留現行為系統球 role；ThoughtSphere 須全新建立任意領域的目標→最小可執行步驟工具 agent-role-time-deep。

### execution → SystemSphere + 非格子

$$\text{execution} = \text{操作工作流} \times \begin{cases}
\varphi(T,深) & \text{依步驟推進} \\
\varphi(V,簡) & \text{驗證 planning 輸出與規格的一致性} \\
\varphi(E,精) & \text{識別關鍵路徑 / 優先執行項} \\
\text{AI Core 操作協議} & \text{glob 讀取 / 雙向驗證 / .md+.log 寫入}
\end{cases} \neq \phi(D,A)$$

無對應單一格子（I2 判為跨格工作流，I3 確認）。第一性原理測試 FAIL（去掉 agent 輸出路徑喪失 80% 意義）。本質是操作協議（Operational Protocol），按 planning 產出的步驟依序讀取→執行→寫入結果，非認知工具：從 agent-role 清單移除或降格為 SystemSphere workflow-template；16 格不需對應新格（T深=步驟推進 / V簡=驗證 / E精=關鍵路徑已涵蓋）。

### react → Pattern 屬 ThoughtSphere 潛力；Role 屬 SystemSphere（需完全重寫去特化才能升格）

$$\text{react Pattern} = \text{Think} \to \text{Act} \to \text{Observe}\ (\text{迭代探索，路徑未知})；\;\text{react Role（現行）} = \text{Pattern} \times \{\text{LLM tool-use} \cup \text{開放路徑多步 AI 推理}\}$$

$$react \neq \varphi(T,精)：\;\varphi(T,精)=\text{手段追溯終極目的（5 Whys / Telos）的目的追溯工具}，react=\text{「在未知路徑中迭代探索（T→A→O）」的適應性探索工具}$$

I2 原判 φ(T,精) 覆蓋率 $\approx 35\%$（最薄弱映射）；因映射錯誤，I3 後該格覆蓋計 **0%**，react ~~φ(T,精)~~ 不算覆蓋。正確映射（~55\%）：

$$react(\text{Pattern}) \approx \begin{cases}
\varphi(T,廣) & \text{廣式時間展開：探索多條可能時間路徑（不知道往哪走）} \\
\varphi(V,簡) & \text{每步以最小代價驗證假設（Act = 最小測試；Observe = 結果）}
\end{cases}$$

第一性原理測試：Pattern PASS（詩人/醫生/規劃師均可 T→A→O 迭代）；Role FAIL（需 LLM tool-use 脈絡）。現行 react role 保留為 LLM 推理工具；Pattern 純版從 φ(T,廣)×φ(V,簡) 重新設計（兩格組合，非單一格；是否建跨格 role 由 I4 決定）。φ(T,精) 真正的 role = agent-role-time-core（待建）。

## 雙球現況

ThoughtSphere：16 格認知工具全部待建（路徑 B），各格覆蓋率皆 **0%**，role 數 0。SystemSphere：現有 roles 全屬此球（舊特化版，降格保留）：

$$\begin{cases}
\text{mece} = \varphi(S,廣) \times \{\text{AI Core}\} \\
\text{3w} = \varphi(T,廣) \times \{\text{商業敘述}\} \\
\text{planning} = \varphi(T,深) \times \{\text{TASK.md/Formula-DSL}\} \\
\text{critic} = \varphi(E,深) \times \{\text{假設攻擊}\} \\
\text{sese} = \varphi(V,精) \times \{\text{軟體品質審計}\} \\
\text{react} = (\varphi(T,廣) \times \varphi(V,簡)) \times \{\text{LLM tool-use}\} \\
\text{execution} = (\varphi(T,深)+\varphi(V,簡)+\varphi(E,精)) \times \{\text{操作協議}\}\quad(\text{workflow})
\end{cases}$$

建立優先序見 thought-sphere-priority-matrix.md。
