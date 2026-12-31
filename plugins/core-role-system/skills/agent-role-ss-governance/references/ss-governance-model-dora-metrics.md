---
title: "ss-governance model ref — DORA 四鍵 + Accelerate 能力模型"
related: [agent-role-ss-governance, ss-governance-model-gqm, ss-governance-model-cobit-mea]
---

# F2：DORA 四鍵 + Accelerate 能力模型（量測具身）

$$\text{DORA} = \{\text{Deployment Frequency}, \text{Lead Time for Changes}, \text{Change Failure Rate}, \text{MTTR}\} \xrightarrow{\text{2025+}} +\text{Reliability}(5\text{th})$$

## 起源與存活層

起源：Google DORA 研究團隊（Forsgren/Humble/Kim《Accelerate》）。業界存活層 = **L3 標準化**（事實標準，CD Foundation 治理其 5-metric 擴充版）。代表工具/流程：Four Keys dashboard、CD Foundation SPACE/DORA 整合儀表板。

## 四鍵定義

$$\begin{cases}
\text{Deployment Frequency} & \text{部署頻率（多久部署一次生產環境）} \\
\text{Lead Time for Changes} & \text{變更前置時間（commit 到生產部署耗時）} \\
\text{Change Failure Rate} & \text{變更失敗率（部署導致生產事故的比例）} \\
\text{MTTR} & \text{平均恢復時間（生產事故到恢復服務耗時）}
\end{cases}$$

2025+ 擴充第五鍵 Reliability（可靠性），對應維運穩定性長期趨勢，非單次事故指標。

## Accelerate Lean Management 分類

$$\text{Lean Management} = \{\text{變更審批精簡化}, \text{WIP 限制}, \text{精實管理}\}$$

此分類直接對映治理 lens 的 correct 動作：measure/assess 發現管制偏離後，Lean Management 提供組織面的矯正手段（非技術面的自動修復）。

## 與治理 lens 的接點

$$\text{DORA.out}(\text{四鍵/五鍵時序數據}) \xrightarrow{\text{偏離/趨勢判讀}} \text{治理.assess}$$

DORA 四鍵是治理格 measure 子步驟的**預設指標集**（尤其部署密集型系統的高槓桿指標）；assess/decide/correct 仍須治理格自身的判斷框架承接，DORA 本身不提供決策邏輯。

## 唯一性落格

$$\text{DORA 四鍵} \in (\text{部署},\text{治理}) \cap (\text{維運},\text{治理})$$

唯一落於「交付/部署→維運」段治理格，非驗證格（驗證格量測缺陷率屬品質 lens，非管制指標）。

## 適用場景邊界

部署密集型系統（Web/SaaS，高頻發布）→ DORA 四鍵優先，搭配 Dashboard 自動化（Four Keys/Sleuth 類工具，僅作存活層例示，非強制指定）。非部署密集型系統（如嵌入式、批次系統）DORA 四鍵適用性降低，應轉 GQM 推導領域指標。
