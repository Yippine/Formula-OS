---
title: "F2 — Test Pyramid（分層測試策略・execute 層次結構層）"
related: [agent-role-ss-verify, ss-verify-model-iso29119, ss-verify-model-agentic-testing]
type: model-ref
---

# F2：Test Pyramid — execute 步驟的層次結構

$$\text{核心主張} = \text{unit} \subset \text{integration} \subset \text{E2E（成本/速度倒三角）} \to \text{execute 分層執行順序}$$

## 三層結構

| 層 | 範圍 | 成本/速度 | 代表工具族 |
|---|---|---|---|
| Unit | 單一函式/類別 | 低成本/高速 | Jest, pytest |
| Integration | 模組間協作 | 中成本/中速 | 依技術棧測試框架 |
| E2E | 完整使用者情境 | 高成本/低速 | Playwright, Cypress |

$$\text{起源}: \text{Cohn 分層測試策略；存活層} = L_2(\text{業界廣採，非正式標準但近乎共識})$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_2) = F_1\text{.out（測試計畫）} \to \text{依風險/成本分派至三層} \to \text{高頻層(unit)優先自動化，低頻層(E2E)聚焦關鍵路徑} \to \text{分層案例集（execute 產出）} \to F_3\text{.in}$$

## 銜接（DataFlow 位置）

$$F_2\text{.out} = \text{分層案例集} + \text{執行順序/成本梯度} \xrightarrow{\text{高頻/廣覆蓋層} \mapsto \text{自動化候選}} F_3\text{.in}\quad\text{（F2 定「怎麼分層執行」；無 F2 則 F3 加速無明確對象）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₂（業界共識）**：非正式標準但近乎行業默認，CI/CD 管線普遍以此分層設計測試 stage。
- **落地案例**：QA.tech、Momentic 等 2026 產業報告顯示 Test Pyramid 2.0（AI 輔助測試）已進入主流工具鏈，Playwright/Cypress 生態圈整合 self-healing selector。
- **公理源錨點**：Cohn《Succeeding with Agile》分層測試策略原型；與 ISO 12207 Verification process 之分層驗證思路互補。
- **失效邊界**：Pyramid 對嵌入式/難熱修系統不可直套（D3「誤用框架」）——高頻迭代式三層假設不成立時，須改為驗證權重前移（design-tests 早於典型時序）。
