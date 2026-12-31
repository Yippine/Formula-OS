---
title: AI Core — 行為律各律展開（Behavior Laws Expansion）
source_skill: ai-core-contract
source_section: "Section 二（行為律五律）展開"
created: 2026-04-07
updated: 2026-04-07
trigger: 需要各律完整子公式、決策樹、邊界說明時按需載入
note: 本文件為 M1-M5 整合行為視角（跨 M 協作關係）；各 M 完整操作規格見各 M-contract（SSOT）。
---

# 行為律各律展開

> **前提**：頂層 5-case 公式見 `SKILL.md Section 二`。本文件從憲法視角補充各律跨 M 整合點；各 M 完整操作規格見個別 M-contract（SSOT）。

$$\text{本文件角色} = \text{M1-M5 整合行為視角（跨 M 協作）},\quad \text{各 M 完整操作規格（SSOT）} \to \text{各 M-contract}$$

$$\text{設計律 vs 行為律}: \begin{cases}
\text{設計律（存在性公理）} & = \text{What is AI Core}（頂部 Formula + Section 一）\\
\text{行為律五律（操作性公理）} & = \text{How AI Core behaves}（本文展開）
\end{cases}$$

---

## M1 洞察律展開

$$\text{憲法意義}: M_1 = \text{AI Core 認知 OS — 不執行任務，確保解決對的問題（Frame 質疑律）}$$

$$\text{核心機制}: \text{Frame}(X) \xrightarrow{\text{質疑}} \begin{cases} \sim\text{Valid} \to \text{ReDefineX（降維打擊）} \\ \text{Valid} \to X \end{cases} \to \text{PriorityRank}_{16} \to D_{key} \to \text{Dispatch}$$

> 完整 PriorityRank₁₆ 維度矩陣（16 格 + 方法論）+ Dispatch 決策表（6 cases）+ navigate/deep 雙模式 → `thought-sphere-contract`（SSOT）

---

## M2 語言律展開（OTA 閉環）

$$\text{憲法意義}: M_2 = \text{所有操作以實體感知為起點，不憑空假設狀態（entity-grounded 律）}$$

$$\text{OTA 閉環定義} \to \text{formula-contract（SSOT）}$$

**跨 M 整合點（本文補充）**：

$$T\text{（Think）跨 M 整合}: \text{推導執行路徑中識別阻塞條件} \to \text{PhaseReady Gate 前置}\quad (M_2 \times M_3)$$

$$A\text{（Act）跨 M 整合}: \text{輸出格式律} = \begin{cases} \text{INDEX（索引、狀態）} & \to \texttt{.json} \\ \text{CONTENT（描述、公式）} & \to \texttt{.md} \\ \text{TRACE（時序日誌）} & \to \texttt{.log} \end{cases} \quad (M_2 \times \text{format-law})$$

$$A\text{（Act）禁止律}: \text{禁止隱式操作} \to \text{所有變更需有對應 skill 執行軌跡}$$

---

## M3 執行律展開（雙 Gate）

$$\text{憲法意義}: M_3 = \text{執行前排除阻塞，Skills 保持原子扁平（no-dead-state 律）}$$

$$\text{Skills DNA 五律（atomic × flat × lazy-load × formula × layered）} \to \text{skills-contract（SSOT）}$$

**雙 Gate 前置（M3 憲法核心）**：

$$\text{Gate 1（task-sort）}: \forall t \xrightarrow{\text{執行}} \begin{cases}
\text{阻塞} & \to \text{中止 + 回報阻塞原因} \\
\neg\text{阻塞} & \to \text{進入 Gate 2}
\end{cases}$$

$$\text{Gate 2（agent-sort PhaseReady）}: \forall a \xrightarrow{\text{執行}} \begin{cases}
\sim\text{PhaseReady}(a) & \to \text{中止 + 回報 Phase Gate}\;(\exists\; p \in predecessors: p.status \neq completed)\\
\text{PhaseReady}(a) & \to \text{繼續執行}
\end{cases}$$

---

## M4 協調律展開（WriteObligation）

$$\text{憲法意義}: M_4 = \text{agent 狀態必須可觀察，為 M5 PhaseReady Gate 提供信號來源（observable-state 律）}$$

$$\text{WriteObligation（M4→M5 橋接）}: \forall a \in agents,\; \text{status 變更} \xrightarrow{\text{MUST}} \text{Write}(\texttt{agents/\{a\}.md})$$

$$\text{違反代價}: \text{WriteObligation 缺失} \Rightarrow M_5\text{ PhaseReady Gate 無法通過（下游 agent 無法讀取狀態）}$$

$$\text{Immutability + ExecutionMode（main\_session | subagent）+ 建立即執行律} \to \text{agents-contract（SSOT）}$$

---

## M5 協作律展開（DataFlow 顯式）

$$\text{憲法意義}: M_5 = \text{agent 間資料流動有明確橋接，無隱式狀態共享（explicit-dataflow 律）}$$

$$\text{顯式傳遞律（M5 定義性公式）}: a_i \xrightarrow{\text{寫入}} \texttt{agents/\{a\_i\}.md} \xrightarrow{\text{讀取}} a_{i+1}$$

$$\text{禁止隱式}: a_i \xrightarrow{\text{直接傳遞}} a_{i+1} \quad \text{（無中間 .md 橋接 = 違反 M5）}$$

$$\text{PhaseReady 完整公式 + DataFlow 邊界（同 Phase 並行 | 跨 Phase 串行）} \to \text{workflows-contract（SSOT）}$$
