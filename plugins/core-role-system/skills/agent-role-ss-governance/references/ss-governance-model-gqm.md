---
title: "ss-governance model ref — GQM（Goal/Question/Metric）"
related: [agent-role-ss-governance, ss-governance-model-dora-metrics, ss-governance-model-cobit-mea]
---

# F1：GQM（目標導向量測）

$$\text{GQM} = \text{Goal}(\text{object}, \text{purpose}, \text{quality-focus}, \text{viewpoint}) \to \text{Question}_{1..n} \to \text{Metric}_{1..m}$$

## 起源與存活層

起源：Victor Basili（NASA SEL）。業界存活層 = **L2 廣採**（學術+企業測量計畫廣用，未標準化為單一 ISO 文件，但被 ISO 12207 Measurement Process 及多數量測計畫間接吸收）。延伸版 GQM+Strategies 連結企業策略層。

## 核心主張

先定目標（Goal）與問題（Question），反推該量測什麼（Metric），杜絕「蒐集大量無用資料」。與治理 lens 的對應：GQM 承接 measure 子步驟的**目標推導**，回答「為何測」而非直接給答案「測什麼」。

## Goal 四要素

$$\text{Goal} = \begin{cases}
\text{object} & \text{被量測對象（流程/產品/資源）} \\
\text{purpose} & \text{量測目的（characterize/evaluate/predict/improve）} \\
\text{quality-focus} & \text{關注的品質面向} \\
\text{viewpoint} & \text{誰的觀點（管理者/開發者/使用者）}
\end{cases}$$

## 與治理 lens 的接點

$$\text{GQM.out}(\text{目標} \to \text{問題} \to \text{候選指標}) \xrightarrow{} \text{治理.measure}(\text{選定管制指標})$$

GQM 不直接提供指標值，而是提供「該量什麼」的推導骨架。當既定指標集（如 DORA 四鍵）不適用（非部署密集型系統，或需領域特化指標）時，GQM 補位推導專屬指標。

## 與治理格分工

- GQM 屬於 measure 子步驟前置的**目標推導層**，非量測執行層本身
- 與 DORA 四鍵並用：DORA 提供「What to measure」的既定答案，GQM 提供「Why/for whom」的推導骨架
- L3 商業存活：多數企業量測計畫（如 Google 的 GSM 框架 Goal-Signal-Metric）為 GQM 的變體實踐，但不視為指定商業工具，僅作為存活層佐證

## 適用場景邊界

新系統/無既定指標基線 → GQM 優先（先定目標問題再選指標，避免指標先於目的）。已有成熟指標集（如 DORA）的系統，GQM 退居補充角色，非必經路徑。
