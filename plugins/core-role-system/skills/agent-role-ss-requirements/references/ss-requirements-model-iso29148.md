---
title: "ss-requirements model ref：ISO/IEC/IEEE 29148（判準層 F1）"
role: agent-role-ss-requirements
related: [agent-role-ss-requirements, ss-requirements-model-ears-bdd, ss-requirements-model-story-mapping]
---

# F1：ISO/IEC/IEEE 29148:2018（需求工程專屬國際標準）

$$F_1 = \text{品質特性選集} + \text{三層規格} + \text{可測子特性判準}$$

## 核心主張

29148:2018 定義需求工程為「discovering, eliciting, developing, analyzing, verifying, validating, communicating, documenting, managing requirements」的跨領域仲介功能，是本 role 骨架四動作的公理源錨點之一。

## 三層規格（Files 類 CFDS 產物）

| 層 | 內容 | 對映 ISO 12207 Technical Process |
|---|---|---|
| StRS（Stakeholder Requirements Specification） | 業務問題/機會空間、利害關係人需要 | Business/Mission Analysis + Stakeholder Needs Definition |
| SyRS（System Requirements Specification） | 系統層級技術可驗證規格 | System/Software Requirements Definition（系統粒度） |
| SRS（Software Requirements Specification） | 軟體層級技術可驗證規格 | System/Software Requirements Definition（軟體粒度） |

由業務問題空間逐層收斂至可驗證技術規格，恰對映本 role elicit（前兩流程混合）→ analyze → specify 三步。

## validate 四判準（品質特性判準）

$$\text{validate} = \{\text{可測性},\;\text{無歧義},\;\text{完整},\;\text{一致},\;\text{可追溯}\}$$

此判準作用於**規格文本自身**（無需系統存在），與 $p_6$ 驗證階段對**已建成系統執行證據**的 V&V 屬操作定義層不同對象，見 SKILL.md Axiom 混淆①。

## L2/L3 存活層

$L_3$ 標準化：IEEE/ISO 官方標準，法規/軍工/醫療等高合規領域強制採用。代表工具：ReqIF、DOORS、Jama、Polarion（追溯性稽核要求場景必選）。

## 與 F2/F3 的正交關係

29148 定「品質判準」，不定「語法載體」——EARS/BDD（F2）是 SRS 條目的書寫規範；Story Mapping（F3）產出的優先序清單是 F1 分析對象的輸入來源。三者正交可疊加，見 SKILL.md 組合律與 DataFlow。
