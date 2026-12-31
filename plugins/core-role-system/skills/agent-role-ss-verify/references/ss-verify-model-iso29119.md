---
title: "F1 — ISO/IEC/IEEE 29119（Software Testing 標準體系・治理骨架層）"
related: [agent-role-ss-verify, ss-verify-model-test-pyramid, ss-verify-model-agentic-testing]
type: model-ref
---

# F1：ISO/IEC/IEEE 29119 — 測試治理骨架的公理來源

$$\text{核心主張} = \text{組織級測試流程模板} \to \text{文件化五部曲} \to \text{design-tests 步驟的治理依據}$$

## 五部曲結構

| Part | 內容 | 對應 design-tests 產出 |
|---|---|---|
| 1 | Concepts & Definitions | 測試術語 SSOT（Verification ≠ Validation） |
| 2 | Test Processes | 組織/專案/動態測試三層流程 |
| 3 | Test Documentation | 測試計畫/案例/報告範本 |
| 4 | Test Techniques | 風險基準測試（RBT）等技術選集 |
| 5 | Keyword-Driven Testing | 關鍵字驅動自動化框架 |

$$\text{起源}: \text{國際標準體系，取代零散國家標準（如 IEEE 829/BS 7925）；存活層} = L_3(\text{標準化})$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_1) = \text{系統/組織風險等級} \to \text{Part 4 技術選集（RBT 優先高風險路徑）} \to \text{Part 3 文件範本填實} \to \text{測試計畫（design-tests 產出）} \to F_2\text{.in}$$

## 銜接（DataFlow 位置）

$$F_1\text{.out} = \text{測試流程骨架} + \text{文件化準則} \xrightarrow{\text{流程} \mapsto \text{分層執行結構}} F_2\text{.in}\quad\text{（F1 定「怎麼治理測試」；無 F1 則 F2 分層為 ad-hoc 拼湊）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₃（標準化）**：取代 IEEE 829 等零散標準，成為國際共識 SSOT；ISTQB 全球逾 25 萬名認證測試人員，證實其組織級採用規模。
- **落地案例**：政府/金融標案常直接引用 29119 Part 3 文件範本作為測試計畫驗收章節；風險基準測試（RBT）廣用於高合規產業（醫療/金融）決定測試優先序。
- **公理源錨點**：ISO/IEC/IEEE 12207 Technical Processes（Verification ≠ Validation，兩獨立 process）；SWEBOK v4 KA5 Software Testing。
- **失效邊界**：29119 是流程骨架非執行工具——只做文件填寫而未進入分層 execute（F2）與自動化加速（F3），即 D1「過淺」的偽裝形態。
