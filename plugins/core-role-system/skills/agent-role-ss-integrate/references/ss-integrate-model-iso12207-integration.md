---
title: "F1 — ISO 12207 Integration Process（骨架序）"
role: agent-role-ss-integrate
element: "整合（P-role）"
model_id: F1
---

# Model Ref：ISO/IEC/IEEE 12207 Integration Process

$$F_1 = \text{核心主張}: \text{「將系統元素依設計組合為完整、符合設計的系統」——build it right 前段，非驗證正確性}$$

## 核心概念

$$\text{Integration Plan} \to \text{依 dependency graph 逐步組裝} \to \text{組裝後移交 Verification}$$

Integration Plan 是本框架的核心產物：顯式排定「哪些元件先組、依何種依賴序」，使組裝過程可追溯、可重現，而非隨機或憑經驗即興串接。

## 存活層

$$L_3\text{（國際標準化）}: \text{SWEBOK v4 KA4 Construction 與 KA5 Testing 之間的跨接地帶，未獨立成 KA——證實整合本質為「組合動作」而非新知識領域}$$

ISO/IEC/IEEE 12207:2017 §Technical Processes 明定 Integration 之目的：將系統元素組合為完整、符合設計的系統。此定義與 SWEBOK 交叉引用，構成雙源印證。

## 與本 role 骨架的映射

| 骨架動作 | ISO 12207 對應 |
|---|---|
| assemble | Integration Plan → 依 dependency graph 逐步組裝 |
| contract-test | （本框架未細化，見 F3） |
| incremental | 組裝順序即隱含批次化前提 |

## 使用時機

$$\text{觸發}: \text{多團隊/多倉系統} \to \text{需顯式 Integration Plan 定義依賴序，否則組裝順序失控}$$

$$\text{不觸發}: \text{單體/小團隊系統} \to \text{trunk-based(F2) 即可覆蓋，Integration Plan 可輕量化為 commit 順序}$$

## 邊界（不落他格）

$$\text{不落實作}: \text{定義的是「組合」動作邊界與依賴序，非單元寫碼行為本身}$$

$$\text{不落架構}: \text{記錄既定架構下的組裝順序，非架構決策本身（架構決策已於架構格完成）}$$

## 依據

ISO/IEC/IEEE 12207:2017 §Technical Processes（Integration Process 目的條文）；SWEBOK v4 KA4/KA5 跨接引用。

## related

同格兄弟：[ss-integrate-model-ci-trunk-based](./ss-integrate-model-ci-trunk-based.md)（自動化節奏具身）、[ss-integrate-model-contract-testing](./ss-integrate-model-contract-testing.md)（守門技術實現）
回指：[agent-role-ss-integrate](../SKILL.md) §ToolChoice F₁
