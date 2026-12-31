---
title: "F3 — Contract Testing / CDCT（守門）"
role: agent-role-ss-integrate
element: "整合（P-role）"
model_id: F3
---

# Model Ref：Contract Testing（消費者驅動契約測試，CDCT）

$$F_3 = \text{核心主張}: \text{以介面契約（非完整端到端環境）驗證元件間可組裝性，避免整合測試環境成本}$$

## 核心概念

$$\text{Consumer-driven contracts}: \text{消費端定義對供應端介面的期望契約，供應端持續驗證契約不被破壞}$$

$$\text{PR 階段 scoped integration/contract test}: \text{於合併請求階段執行輕量契約驗證，不需啟動完整下游服務環境}$$

## 存活層

$$L_2\text{（業界事實標準，未進 ISO 標準）}: \text{微服務/分散式團隊廣採，Pact 等工具生態成熟，屬工程實務層而非國際標準層}$$

## 與本 role 骨架的映射

| 骨架動作 | Contract Testing 對應 |
|---|---|
| assemble | （前置，見 F1 Integration Plan） |
| contract-test | 骨架核心步驟之直接技術實現：consumer-driven contract 驗證 |
| incremental | 契約測試輕量、快速，可嵌入每次 commit 的小批次組裝循環（見 F2） |

## 使用時機

$$\text{觸發}: \text{分散式/微服務系統} \to \text{必須採用，否則每次組裝驗證需啟動完整下游環境，成本爆炸}$$

$$\text{不觸發（降級）}: \text{單體/低元件數系統} \to \text{輕量 CI + 單元整合測試已足夠，契約測試投入產出比偏低}$$

## 邊界（不落他格）

$$\text{不落驗證}: \text{判準對象是元件介面相容性（元件級「組不組得起來」），非系統對需求的滿足（系統級「對不對」）——即 SWEBOK Testing KA 前段(integration testing) 掛整合格，後段(system/acceptance testing) 掛驗證格}$$

$$\text{混淆場景}: \text{「跑了一輪自動化測試」易誤判為驗證，但若測試對象是「元件間介面是否相容」則仍屬整合格}$$

## 依據

Pact/CDCT 業界實務；PR-stage scoped integration/contract test 慣例（微服務社群共識，非單一權威文件）。

## related

同格兄弟：[ss-integrate-model-iso12207-integration](./ss-integrate-model-iso12207-integration.md)（骨架序定義組裝順序）、[ss-integrate-model-ci-trunk-based](./ss-integrate-model-ci-trunk-based.md)（承載守門步驟的自動化管線）
回指：[agent-role-ss-integrate](../SKILL.md) §ToolChoice F₃
