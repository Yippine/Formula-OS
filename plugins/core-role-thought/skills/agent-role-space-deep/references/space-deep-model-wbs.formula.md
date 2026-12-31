---
title: "WBS — 操作律"
tool: "Work Breakdown Structure（PMI PMBOK）"
usage: "交付物/範疇層次分解；space-deep Decompose 步驟交付物驅動模式"
related: [agent-role-space-deep, space-deep-model-issue-tree, space-deep-model-ontology, space-deep-model-usm]
---

# WBS 操作律

$$\text{WBS} = \text{專案 Scope} \xrightarrow{\text{100\% Rule}} \text{層次交付物樹} \to \text{Work Package}_{[\text{葉節點}]}$$

## 100% Rule

$$\text{100\% Rule}: \sum(\text{子節點 Scope}) = \text{父節點 Scope（不多不少）}$$

$$\text{驗證} = \begin{cases}
\text{向上加總} & \text{子節點 Scope 相加是否等於父節點？} \\
\text{向下補充} & \text{父節點還有哪些 Scope 未被子節點覆蓋？} \\
\text{向右補充} & \text{兄弟節點間是否有遺漏交付物？}
\end{cases}$$

$$\text{常見遺漏}: \text{「專案管理」本身} \mid \text{「測試/驗收」交付物} \mid \text{過渡期（Training/Migration/Documentation）}$$

## Work Package 三條件律（葉節點）

$$\text{Work Package} = \text{可估算}_{(\text{1-2 資深人員直接估算})} \wedge \text{可分配}_{(\text{有明確 Owner})} \wedge \text{可驗收}_{(\text{Yes/No 判斷})}$$

## 8/80 Rule

$$\text{粒度} = \begin{cases}
\text{< 8 小時} & \to \text{考慮與兄弟節點合併} \\
\text{8-80 小時} & \to \text{合格 Work Package} \\
\text{> 80 小時} & \to \text{繼續向下分解}
\end{cases}$$

## 常見錯誤律

$$\text{錯誤}_1: \text{放入 Activity（動詞/「撰寫」）而非 Deliverable（名詞/「需求文件」）}$$

$$\text{錯誤}_2: \text{遺漏「專案管理」節點（Level 1 必包含）}$$

$$\text{錯誤}_3: \text{Work Package 過大（「後端開發」無法直接估算）} \to \text{繼續拆解}$$

## 輸出格式

$$\text{Output} = \text{層次交付物樹}_{[\text{標注 WP 葉節點}]} + \text{Work Package 清單}_{[\text{Owner + 估算工時 + Done Criteria}]}$$

$$\text{WBS} = \text{What you deliver（交付物）；非 How you do it（活動）→ 活動屬 Schedule（甘特圖）}$$
