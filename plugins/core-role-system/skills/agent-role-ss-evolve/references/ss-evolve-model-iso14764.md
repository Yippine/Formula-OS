---
title: "F1 — ISO/IEC/IEEE 14764（Software Maintenance・治理殼層）"
related: [agent-role-ss-evolve, ss-evolve-model-strangler-fig, ss-evolve-model-acmm]
type: model-ref
---

# F1：ISO/IEC/IEEE 14764 — 演進的治理殼

$$\text{核心主張} = \text{ISO 12207 §6.4.13 之細則展開} \to \text{四類維護分型} + \text{制度化 CR 流程} \to \text{assess 正當性可追溯}$$

## 四類維護（Swanson 分類・本標準採納）

| # | 類型 | 觸發 | 對應 lens |
|---|---|---|---|
| 1 | Corrective | 修復已發現缺陷 | 偏品質 lens |
| 2 | Adaptive | 適應環境變化（OS/依賴/法規） | 偏品質 lens |
| 3 | Perfective | 改善效能/可維護性（無缺陷驅動） | 偏治理 lens |
| 4 | Preventive | 預防性管制（尚未發生但可預見） | 偏治理 lens |

$$\text{四者均落}\;\sigma(\text{演進},\cdot)\;\text{非維運格}: \text{Swanson 分類為「delivery 之後的修改」，對應演進定義而非維運之「使用系統交付服務」}$$

## 制度化 CR 流程（治理殼骨架）

$$\text{Process} = \text{問題辨識} \to \text{分析（含 impact analysis）} \to \text{設計} \to \text{實作} \to \text{測試} \to \text{驗收} \to \text{遷移}$$

$$\text{對應本 role 三步}: \text{問題辨識+分析} \mapsto \text{assess}；\text{設計+實作+測試} \mapsto \text{refactor/extend}；\text{驗收+遷移} \mapsto \text{migrate}$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_1) = \text{變更請求（CR）起草} \to \text{impact analysis 文件} \to \text{四類維護分型標註} \to \text{驗收/遷移紀錄留痕} \to F_2\text{.in（若架構級）}$$

## 銜接（DataFlow 位置）

$$F_1\text{.out} = \text{CR 治理殼} + \text{變更可追溯紀錄} \xrightarrow{\text{規模判斷=架構級}} F_2\text{.in}\quad\text{（F1 定「正當性如何治理」；無 F1 則 F2 的架構變更淪為無殼技術債）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₃（標準化）**：ISO 正式標準，MANTEMA、IEEE 1219（前身）等維護方法論皆以此為基；與 ITIL Change Management、CMMI-SVC 流程架構高度對齊。
- **落地案例**：企業級變更管理平台（ServiceNow CR module、Jira Change type）之工作流欄位設計普遍映射本標準之七步流程；金融/醫療監管系統之稽核文件模板直接引用 14764 章節編號。
- **公理源錨點**：ISO/IEC/IEEE 12207:2017 §6.4.13 Maintenance；SWEBOK v4 KA7 Software Maintenance。
- **失效邊界**：14764 只是治理殼，不決定「怎麼改架構」——若組織僅完成 CR 文件而未實際執行架構手段（F2）或標定 automation 深度（F3），即 D1「assess 缺席」之反面偽裝（有紙面正當性、無實質變更）。
