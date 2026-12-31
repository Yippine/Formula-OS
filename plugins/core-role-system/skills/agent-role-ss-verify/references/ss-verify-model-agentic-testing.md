---
title: "F3 — Agentic/AI-Augmented Testing（自主測試趨勢・自動化加速器層）"
related: [agent-role-ss-verify, ss-verify-model-iso29119, ss-verify-model-test-pyramid]
type: model-ref
---

# F3：Agentic Testing — execute+judge 的自動化深度加速器

$$\text{核心主張} = \text{LLM agent 自主設計/執行/自癒測試} \to \text{疊加於 Pyramid 之上（非取代）}$$

## 能力構成

| 能力 | 說明 |
|---|---|
| Self-healing selector | E2E 測試因 UI 變動失效時自動修復定位邏輯 |
| AI 探索式測試 | agent 自主生成邊界案例/異常路徑，補人工遺漏 |
| 動態測試選擇 | 依變更範圍自主決定執行哪些測試層，降低 CI 時間成本 |

$$\text{起源}: \text{2025-2026 LLM agent 自主設計/執行/自癒測試趨勢；存活層} = L_2(\text{快速廣採中，尚未標準化})$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_3) = F_2\text{.out（分層案例集）} \to \text{廣覆蓋/探索式/維護密集迴歸層優先導入 agentic} \to \text{合規關鍵/效能關鍵測試保留 scripted} \to \text{judge（human-gate 於高風險場景顯式保留）}$$

## 銜接（DataFlow 位置）

$$F_3\text{.out} = \text{自主執行/自癒/動態選擇} \xrightarrow{\text{反向釋放人力}} \text{judge}\quad\text{（F3 加速 execute+judge；F1/F2 之人力聚焦 human-gate 高風險場景）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₂（快速廣採，未標準化）**：2026 業界主流落在「自動化」與「自主」之間過渡帶，hybrid pattern 為常態。
- **落地案例**：Augment Code「QA Maturity Model for Agent-Native Teams」提出五階段模型，反映 agent-native QA 之驗證控制對映需求；QA.tech、Momentic 等工具鏈已整合 self-healing selector 於 Playwright/Cypress。
- **公理源錨點**：SWEBOK v4 KA5 Software Testing 之技術演進註記；與 F1 29119 Part 5 Keyword-Driven Testing 之自動化脈絡一致但更進階（自主 vs 關鍵字驅動）。
- **失效邊界**：agentic testing 不可脫離 judge 之 human-gate（高風險場景），否則 coverage 數字自動化雖高，但可交付裁決淪為形式主義（見 SKILL.md §孤立使用之局部優化風險）。
