---
title: "F2 — DORA Continuous Integration + Trunk-Based Development（自動化節奏）"
role: agent-role-ss-integrate
element: "整合（P-role）"
model_id: F2
---

# Model Ref：DORA CI + Trunk-Based Development Capability

$$F_2 = \text{核心主張}: \text{每次 commit 觸發建置+自動化測試，主幹保持常綠(green)，避免分支長期發散}$$

## 核心概念

$$\text{CI pipeline}(\text{build+test 自動觸發}) \circ \text{feature flag}(\text{取代長分支}) \circ \text{PR-stage contract/API test}$$

Trunk-Based Development 消除長壽命分支帶來的「大爆炸式整合」風險：所有變更以小批次（單一 commit 或短命分支）頻繁合入主幹，每次合入即觸發 CI 自動組裝與測試，使 incremental 骨架動作具身為工程日常節奏。

## 存活層

$$L_2\text{（業界事實標準）}: \text{Accelerate 24 能力廣泛採用，Google/DORA 研究證實 trunk-based + CI 為高效能團隊共同特徵}$$

## 與本 role 骨架的映射

| 骨架動作 | DORA CI/TBD 對應 |
|---|---|
| assemble | CI pipeline 自動觸發即完成一次小批次組裝 |
| contract-test | PR-stage contract/API test 為守門前哨（技術實現見 F3） |
| incremental | trunk-based 主幹常綠 = incremental 骨架的節奏具身 |

## 使用時機

$$\text{觸發}: \forall\;\text{系統型態皆適用作為節奏基準}; \text{規模越大（多團隊/多倉）越需搭配 } F_1\text{（Integration Plan）避免自動化節奏下依賴序仍失序}$$

$$\text{feature flag 之角色}: \text{允許未完成功能合入主幹但不啟用，維持主幹常綠與 incremental 節奏並存}$$

## 邊界（不落他格）

$$\text{不落部署}: \text{CI 觸發 build+test 作用於「組裝後的建置態」，尚未交付環境（部署起於 staging/production）}$$

$$\text{不落實作（Trunk-Based 本身）}: \text{規範的是「何時/如何合併」的節奏治理，非單元寫碼行為本身}$$

## 依據

dora.dev/capabilities/continuous-integration；dora.dev/capabilities/trunk-based-development。

## related

同格兄弟：[ss-integrate-model-iso12207-integration](./ss-integrate-model-iso12207-integration.md)（骨架序前提）、[ss-integrate-model-contract-testing](./ss-integrate-model-contract-testing.md)（守門步驟嵌入 PR pipeline）
回指：[agent-role-ss-integrate](../SKILL.md) §ToolChoice F₂
