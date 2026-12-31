---
title: "F1 — ISO/IEC 25010:2023（SQuaRE 產品品質模型・準則語意層）"
related: [agent-role-ss-quality, ss-quality-model-quality-gate, ss-quality-model-tmmi]
type: model-ref
---

# F1：ISO/IEC 25010:2023 — 品質準則的語意來源

$$\text{核心主張} = \text{九大品質特性} \to \text{可測量子特性} \to \text{define-criteria 的詞彙表}$$

## 九大品質特性（2023 修訂版）

| # | 特性 | 問的問題 |
|---|---|---|
| 1 | Functional Suitability | 功能齊、對、適用？ |
| 2 | Performance Efficiency | 時間/資源/容量夠？ |
| 3 | Compatibility | 共存與互通？ |
| 4 | Interaction Capability | 可學、可操作、防誤、可及？（原 usability） |
| 5 | Reliability | 成熟度、可用性、容錯、可復原？ |
| 6 | Security（屬性面） | 機密/完整/不可否認/可歸責/真實性？（僅準則詞彙；方法族屬安全 lens，禁併） |
| 7 | Maintainability | 模組化、可重用、可分析、可修改、可測試？ |
| 8 | Flexibility | 可適應、可安裝、可替換、可擴縮？（原 portability） |
| 9 | Safety | 運作風險受控？（2023 新增獨立特性） |

$$\text{演化註記}: \text{特性隨系統型態增刪（2023: +safety, usability}\to\text{interaction, portability}\to\text{flexibility），但骨架 define}\to\text{measure \textbf{不變}} \Rightarrow \text{準則詞彙屬特化層，非公理骨架（L1: 掛}\;\sigma(\forall p,\text{品質})\;\text{準則層）}$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_1) = \text{系統型態} \to \text{特性選集（勿貪全九，選相關者）} \to \text{子特性} \mapsto \text{可測指標} \to \text{驗收準則/測試計畫詞彙} \to F_2\text{.in}$$

## 銜接（DataFlow 位置）

$$F_1\text{.out} = \text{特性選集} + \text{子特性詞彙表} \xrightarrow{\text{子特性閾值化}} F_2\text{.in}\quad\text{（F1 定「量什麼」，F2 定「怎麼卡關」；無 F1 則 F2 閾值為任意數字）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₃（標準化）**：ISO 官方標準，SQuaRE 家族衍生 25012（資料品質）、25024（資料品質量測）、25040（評估流程）。
- **落地案例**：政府/醫療標案常直接引用 25010 特性作驗收準則章節（RFP 品質需求詞彙表）；SonarQube 的 metric 分類（reliability/security/maintainability rating）即 25010 特性的工具化投影。
- **公理源錨點**：SWEBOK v4 KA12（Software Quality — 品質模型與量測）、ISO 12207 §2.2/2.3（Quality Management 組織級 + Quality Assurance 獨立確保）。
- **失效邊界**：25010 是詞彙表非工具——只做特性打勾而不接量測（F2）與成熟度校準（F3），即 D1「準則缺席」的偽裝形態。
