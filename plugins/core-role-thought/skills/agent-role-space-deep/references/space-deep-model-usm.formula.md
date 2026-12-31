---
title: "User Story Map — 操作律"
tool: "User Story Mapping（Jeff Patton）"
usage: "使用者行為/功能需求層次分解；space-deep Decompose 步驟活動驅動模式"
related: [agent-role-space-deep, space-deep-model-issue-tree, space-deep-model-wbs, space-deep-model-ontology]
---

# User Story Map 操作律

$$\text{USM} = \text{Goal} \xrightarrow{\text{Activities（Backbone）}} \text{使用者旅程} \xrightarrow{\text{Tasks}} \text{操作步驟} \xrightarrow{\text{User Stories}} \text{葉節點（可開發單元）}$$

## 四層結構律

$$\text{四層} = \begin{cases}
\text{L1 Goal} & \text{使用者的核心目的（1-3 個）} \\
\text{L2 Activities（Backbone）} & \text{高階活動群組（5-10 個），橫向覆蓋完整旅程} \\
\text{L3 Tasks} & \text{每個 Activity 的具體操作步驟（3-7 個）} \\
\text{L4 User Stories} & \text{最細粒度：可估算 SP + 可分配 + 有 AC（INVEST 原則）}
\end{cases}$$

## Backbone 完整旅程律

$$\text{Backbone 律}: \text{Activities（左到右）必須覆蓋使用者完整旅程} = \sum\;\text{Activities} = \text{Goal}（100\%）$$

$$\text{常見遺漏}: \text{帳號管理（登入/登出）} \mid \text{出錯處理（重試/錯誤訊息）} \mid \text{通知/回饋（確認信/成功頁）}$$

## Walking Skeleton

$$\text{Walking Skeleton} = \text{能走完整旅程的最薄版本：每個 Activity 至少一個 Story 被包含}$$

## Release 規劃律（水平切割）

$$\text{Release = 水平切割（非垂直）}: \text{每個 Release 水平線以上構成完整可交付體驗}$$

$$\text{Release}_1 = \text{Walking Skeleton（最少 Stories，能走完整旅程）}$$

## 常見錯誤律

$$\text{錯誤}_1: \text{Activities 填 UI 頁面（「首頁/商品頁」）而非使用者活動（「探索商品」）}$$

$$\text{錯誤}_2: \text{Backbone 不完整（中間步驟遺漏）} \to \text{旅程斷裂}$$

$$\text{錯誤}_3: \text{User Stories 過大（Epic 誤放）} \to \text{拆解至一個 Sprint 可完成}$$

## 輸出格式

$$\text{Output} = \text{二維地圖（Activities 橫向 × Stories 縱向）} + \text{Release 水平切割線} + \text{葉節點標注} = \begin{cases}
\texttt{[WS]} & \text{Walking Skeleton 必要 Story} \\
\texttt{[MVP]} & \text{MVP Release 包含} \\
\texttt{[待澄清]} & \text{FuzzyDeliver 標記}
\end{cases}$$
