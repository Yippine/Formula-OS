---
title: "ss-requirements model ref：EARS + BDD/Gherkin（語法層 F2）"
role: agent-role-ss-requirements
related: [agent-role-ss-requirements, ss-requirements-model-iso29148, ss-requirements-model-story-mapping]
---

# F2：EARS + BDD/Gherkin（雙生受限自然語言語法）

$$F_2 = \text{specify 步驟之語法載體}\quad\text{（非獨立階段，非獨立 role——特化件掛格律）}$$

## EARS（Easy Approach to Requirements Syntax）

句型：「While ⟨前置條件⟩, when ⟨觸發⟩, the ⟨系統⟩ shall ⟨回應⟩」。輕量、免專用工具、可讀性高，廣泛用於 specify 步驟；原始論文出自工業實務（IEEE 出版），非學術孤例。

## BDD/Gherkin（Given-When-Then）

與 EARS 語意同構。常於 Agile 中將 User Story 之 Acceptance Criteria 轉為可執行規格，是 specify→validate 的橋接語法——因 BDD scenario 本身即可測，直接構成 validate 步驟的可測性證據。

## L2/L3 存活層

$L_2$ 廣採：Agile/DevOps 團隊、近年 AI coding agent 生態的 spec-driven development 大量採用。代表工具：Cucumber、SpecFlow、GitHub Spec Kit、Kiro、cc-sdd。

2026 新興：Spec-Driven Development（SDD）將 EARS+BDD 結合成「精確可執行規格」，供 AI coding agent 消費，automation 標定 specify=自動化即呼應此趨勢。

## 誤用框架風險（Diagnose D3）

EARS/BDD 只是語法載體，不含邏輯衝突偵測能力。若跳過 F1（29148 品質判準）直接以 EARS/BDD 為唯一真理，語法正確但需求間矛盾/不可測性不會被偵測——此即本 role D3 症狀之公理源證據。

## 與 F1/F3 的正交關係

F1 的品質判準是本語法的書寫規範（無 F1 則閾值/準則無依據）；F3 的排序輸出決定哪些條目優先進入 EARS/BDD 落筆。三者正交可疊加，見 SKILL.md DataFlow。
