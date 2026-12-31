---
title: "ss-governance model ref — COBIT lite（MEA 域取用）"
related: [agent-role-ss-governance, ss-governance-model-gqm, ss-governance-model-dora-metrics]
---

# F3：COBIT 2019 lite（MEA 域，管制結構）

$$\text{COBIT 2019} = 6\,\text{principles} + 7\,\text{enablers} + 40\,\text{objectives}(\text{EDM/APO/BAI/DSS/MEA})$$

## 起源與存活層

起源：ISACA。業界存活層 = **L3 標準化**（IT 治理事實標準，與 SOX/ISO 27001/PCI DSS/DORA 法規並列映射）。

## 核心主張

治理（EDM，董事會層）⊥ 管理（APO/BAI/DSS/MEA，執行層）分離。此分離是 COBIT 的架構主軸，也是 SS lite 取用的關鍵邊界依據。

## SS lite 取用範圍

$$\text{取用} = \text{MEA 域}(\text{Monitor, Evaluate, Assess})\;\text{之「量測驅動管制目標」思路}$$

$$\text{不吸收} = \text{EDM}(\text{Evaluate, Direct, Monitor，董事會層決策})$$

工程系統球的治理格是**工程管制迴圈**，非企業合規框架；COBIT 全量吸收會越界進企業治理（品牌/工具層，非 SS 核心）。

## MEA 域三子域

$$\text{MEA} = \begin{cases}
\text{Monitor} & \text{持續監控（對應治理 lens 之 measure）} \\
\text{Evaluate} & \text{定期評估（對應治理 lens 之 assess）} \\
\text{Assess}(\text{Compliance}) & \text{合規/內控評估（對應治理 lens 之 assess 延伸，含審計軌跡）}
\end{cases}$$

## 與治理 lens 的接點

$$\text{MEA.out}(\text{管制判定} + \text{審計軌跡}) \xrightarrow{} \text{治理.decide}(\text{觸發決策需求})$$

COBIT MEA 提供 assess/decide 階段的**結構化框架**（尤其規範/受監管系統需要審計軌跡時），非量測數據本身的來源（量測數據來自 DORA/GQM 推導之指標）。

## 適用場景邊界

規範/受監管系統（金融/醫療）→ COBIT lite（MEA 域 + 審計軌跡）+ GQM 補充領域特化指標。一般系統（無強制合規要求）COBIT lite 非必經，DORA + GQM 已足夠支撐 measure→assess。

## 邊界警戒（禁止事項）

$$\text{禁止}: \text{引入 EDM 董事會決策層邏輯} \mid \text{將治理格等同企業合規框架} \mid \text{以 COBIT 40 objectives 全量替代治理 lens 四動作}$$
