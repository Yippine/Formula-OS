---
title: "F1 — DORA Continuous Delivery / Deployment Automation Capabilities（自動化程度層）"
related: [agent-role-ss-deploy, ss-deploy-model-progressive-delivery, ss-deploy-model-iac-governance]
type: model-ref
---

# F1：DORA CD/DA Capabilities — 部署自動化的量測語意

$$\text{核心主張} = \text{自動化程度}(\text{人工介入比例}) \propto \text{部署頻率} \wedge \text{變更前置時間} \propto^{-1} \text{Change Failure Rate}$$

## 四鍵中的部署兩鍵

| # | 指標 | 量測對象 | 對應本 role 步驟 |
|---|---|---|---|
| 1 | Deployment Frequency | 多久 release 一次 | release |
| 2 | Lead Time for Changes | commit 到 release 的耗時 | package→release 全鏈 |
| 3 | Change Failure Rate | release 導致降級之佔比 | rollback-ready 之滯後指標 |
| 4 | Time to Restore | 降級後恢復耗時 | 跨界維運（本格僅提供 rollback 路徑基礎） |

$$\text{制衡律}: \text{Deployment Frequency} \uparrow \text{而不配 F2/F3} \Rightarrow \text{Change Failure Rate} \uparrow\quad\text{（四鍵彼此對抗，非單一鍵可孤立最大化）}$$

## Deployment Automation Capability 核心要求

$$\text{package} = \text{環境無關的可部署單元}\quad\text{（CI 產出物須可部署至任意環境，不含環境特定硬編碼）}$$

$$\text{部署步驟} = \text{idempotent} \wedge \text{order-independent}\quad\text{（重複執行/亂序執行結果一致，是自動化的前提）}$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_1) = \text{現況量測（四鍵基準線）} \to \text{識別人工介入點} \to \text{逐步腳本化/自動化} \to \text{接 F3 環境地基} \to \text{接 F2 流量策略}$$

## 銜接（DataFlow 位置）

$$F_3\text{.out}(\text{一致環境}) \to F_1\text{.in} \to F_1\text{.out}(\text{自動化 pipeline} + \text{DORA 兩鍵量測}) \to F_2\text{.in}\quad\text{（F1 承接 F3 地基，產出自動化管道供 F2 疊加流量策略）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₂→L₃**：Fortune 500 至新創皆量測四鍵；CD Foundation 持續擴充至 5-metric 模型；Deployment Frequency/Lead Time 已成產業通用語彙。
- **起源**：Accelerate（Forsgren/Humble/Kim）+ Google DORA 年度報告。
- **落地工具**：CI/CD pipeline（GitHub Actions/GitLab CI/Jenkins）+ artifact registry + deployment automation script。
- **業界數據**：「78% 企業回報透過漸進式部署技術提升發布信心」（2026 產業調研摘要，未附出處機構全名，需後續查證）。
