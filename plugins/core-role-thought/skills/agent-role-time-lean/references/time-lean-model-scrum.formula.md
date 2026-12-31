---
title: "Scrum Sprint：φ(T,簡) time-lean 商模參照"
tool: scrum
grid: time-lean
layer: L3
created: 2026-05-31
related: [agent-role-time-lean, time-lean-model-bml.formula.md, time-lean-model-pdca.formula.md, time-lean-research-report.md]
---

# Scrum Sprint（Scrum Framework）

$$\text{起源} = \begin{cases} \text{Takeuchi+Nonaka(1986):} & \text{HBR 論文《New New Product Dev Game》，橄欖球術語「Scrum」} \\ \text{Sutherland+Schwaber(1995):} & \text{OOPSLA 正式定義 Sprint/Backlog/Daily Scrum} \\ \text{Scrum Alliance(2001):} & \text{ScrumMaster/ProductOwner 認證體系} \\ \text{Agile Manifesto(2001):} & \text{Scrum 為敏捷宣言主要實踐框架} \end{cases}$$

---

## Axiom 對應

$$\boxed{\text{Scrum 特殊律}: \text{Sprint} = C_{\max}\text{（週期上限保護器）} \neq C^*_{\min}\text{（最短可行閉環）}}$$

$$\varphi(T,簡)_{\text{Scrum}}: C^*_{\min}(\text{Scrum}) = \text{Daily Standup 粒度（最細閉環）}$$

$$\text{雙層架構} = \begin{cases} C_{\max}(\text{Sprint}): & \text{Time-Box 強制上限，1-4 週，最常見 2 週} \\ C^*_{\min}(\text{Standup}): & \text{15 min，Sprint 內微型 Check，識別瓶頸} \end{cases}$$

$$C^*_{\min}(\text{Scrum, 2週}) = 10\text{ 工作天} = \text{Planning}(4\text{h}) + \text{Execution}(9\text{天}) + \text{Review}(2\text{h}) + \text{Retro}(1.5\text{h})$$

> Scrum 的 $C^*_{\min}$ 與 PDCA/BML 不同：**Sprint 是週期上限（不可超越），而非最短目標**。真正的 $C^*_{\min}$ 體現在 Daily Standup（每日閉環）與 Sprint 長度壓縮優化（4週→2週→1週）。

---

## 操作公式

$$\text{Flow}_{\text{Scrum}} = \text{Planning} \xrightarrow{\text{Sprint Goal}} \text{Execution} \xrightarrow{\text{DoD}} \text{Review} \xrightarrow{\text{Stakeholder反饋}} \text{Retro} \xrightarrow{\text{改善行動}} \cdots$$

$$\text{Planning} = \{\text{Sprint Goal（本圈假設/目標）},\; \text{Backlog 選取（Story Points）},\; t \leq 4\text{h/2週Sprint}\}$$

$$\text{Daily Scrum} = \{W_{\text{昨天}}, W_{\text{今天}}, \text{Impediment}\} \times 15\text{ min} \;\Leftrightarrow\; \text{微型 Check}$$

$$\text{Execution} = \{\text{開發+測試+整合（連續）},\; \text{DoD}(\text{code+test+doc}),\; \text{CI（每日提交）}\}$$

$$\text{Review} = \{\text{可運作增量展示（非PPT）},\; \text{Stakeholder 真實反饋},\; \text{Backlog 更新}\} \;\Leftrightarrow\; C\text{ 格}$$

$$\text{Retro} = \{\text{做得好/需改善/下圈行動},\; \text{輸出行動項} \leq 3\text{ 條}\} \;\Leftrightarrow\; L\text{ 格}$$

---

## Scrum × BML 映射

$$\text{Sprint}_{\text{BML映射}} = \begin{cases} \text{Sprint Goal:} & \leftrightarrow \text{BML 假設（Plan 格）} \\ \text{Sprint Execution:} & \leftrightarrow B\text{ 格（Build）} \\ \text{Sprint Review:} & \leftrightarrow M\text{ 格（Stakeholder 反饋 = 真實世界數據）} \\ \text{Sprint Retro:} & \leftrightarrow L\text{ 格（學產品 + 學工作方式）} \end{cases}$$

$$\text{Velocity} = \frac{\Sigma(\text{Story Points Completed})}{\text{Sprint Days}} \uparrow \;\Leftrightarrow\; C^*_{\min}\text{ 優化的量化追蹤指標}$$

---

## Cycle Time 優化律

$$\text{CycleTimeOpt}_{\text{Scrum}} = \begin{cases} \text{壓縮 Sprint 長度:} & 4\text{週} \to 2\text{週} \to 1\text{週（需 CI/CD 成熟 + Story} \leq 3\text{天）} \\ \text{壓縮 Planning:} & \text{Backlog Grooming 提前（Sprint 前一週）；T-Shirt Size 估算} \\ \text{壓縮 Review:} & \text{Demo 環境預備；格式固定（情境→展示→反饋，3min/功能）} \\ \text{壓縮 Retro:} & \text{Start/Stop/Continue，30min 限制；行動項} \leq 3 \end{cases}$$

$$\text{Velocity 優化} = \begin{cases} \text{減少 Context Switching:} & \text{每人同時 Story} \leq 2 \\ \text{移除 Impediments:} & \text{Scrum Master 核心責任} \\ \text{防 Scope Creep:} & \text{Sprint 期間禁止新增 Story（Product Owner 嚴守）} \end{cases}$$

$$\text{1週Sprint 最小化條件} = \text{Story} \leq 3\text{天} \;\wedge\; \text{DoD 清晰} \;\wedge\; \text{CI/CD 全自動化}$$

---

## Speed Blindness 反模式

$$\text{SpeedBlindness} = \lim_{C \to 0} \text{Learning}(C) = 0 \;\Rightarrow\; \text{違反 } C \supseteq \{\text{Planning, Execution, Review, Retro}\}$$

$$\text{Scrum 特殊風險} = \begin{cases} \text{跳過 Review:} & \text{Stakeholder 反饋缺失} \Rightarrow M = \emptyset \Rightarrow \text{閉環破缺} \\ \text{跳過 Retro:} & L = \emptyset \Rightarrow \text{團隊工作方式無法迭代} \\ \text{Sprint 無限延伸:} & C_{\max}\text{ 保護器失效} \Rightarrow \text{回退瀑布模式} \\ \text{過度壓縮 Sprint:} & C < C^*_{\min}(\text{Standup}) \Rightarrow \text{DoD 無法達成，增量品質崩潰} \end{cases}$$

---

## 工具判斷律（ToolChoice）

$$\text{Select(Scrum)} = \begin{cases} \text{適用:} & \text{軟體開發} \wedge \text{需求演化中} \wedge \text{團隊} \in [3,9]\text{ 人} \wedge \text{PO 有真實決策權} \\ \text{不適用} \to \text{PDCA:} & \text{製造業/不允許頻繁調整優先級} \\ \text{不適用} \to \text{BML:} & \text{假設驗證階段/產品形態未定} \\ \text{不適用} \to \text{SAFe/LeSS:} & \text{團隊} > 10\text{ 人（規模化需求）} \end{cases}$$

---

## L3 市場存活

$$\text{L3}_{\text{Scrum}} = \begin{cases} \text{State of Agile(2023):} & \text{採用率 } \geq 58\%\text{，最廣泛敏捷框架} \\ \text{Microsoft:} & \text{VS/Azure DevOps 全面採用 Scrum Sprint} \\ \text{Apple:} & \text{iOS 開發改良版 Scrum，2週 Sprint 標準節奏} \\ \text{Spotify:} & \text{基於 Scrum 發展 Squad/Tribe/Chapter（規模化改良）} \\ \text{Scrum.org+Alliance:} & \text{全球} > 10^6 \text{ 認證持有者} \end{cases}$$

---

## 侷限律

$$\text{Limitation}_{\text{Scrum}} = \begin{cases} L_1: & \text{需求必須可拆解為 Story，過度耦合需求難以 Scrum 化} \\ L_2: & \text{PO 須有真實優先級決策權，組織政治阻力高} \\ L_3: & \text{規模化（}> 10\text{ 人）需 SAFe/LeSS 擴展，複雜度驟增} \\ L_4: & C_{\max}\text{（Sprint）} \neq C^*_{\min}\text{，週期壓縮有工程能力門檻} \end{cases}$$

---

$$\delta(\text{Scrum}) = C_{\max}(\text{Sprint=週期保護器}) \wedge C^*_{\min}(\text{Daily=15min}) \to \text{CycleTimeOpt}(\text{Sprint壓縮}) \to \text{L3}(\text{58\%+採用率}) \to \text{time-lean.ToolRef}$$
