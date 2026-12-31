---
title: "F1 — ISO/IEC/IEEE 12207 §2.4 Disposal（標準層薄骨架・合規性錨點）"
related: [agent-role-ss-retire, ss-retire-model-nist80088, ss-retire-model-infra-teardown]
type: model-ref
---

# F1：ISO 12207 Disposal — 退役的唯一顯式標準錨點

$$\text{核心主張} = \text{「終止系統存在，妥善退役」}\;\text{一句話目的}\;\to\;\text{無子流程分解，業界罕見以此為操作規範}$$

## 內容摘要

| 項目 | 內容 |
|---|---|
| 出處 | ISO/IEC/IEEE 12207:2017 §6.4.13 Software Disposal Process（系統層對應 §2.4） |
| 目的宣告 | 終止系統/軟體產品的存在，妥善結束其生命週期 |
| 子流程分解 | 無（僅原則性活動：停用通知、資料歸檔、最終驗證，未定義操作步驟序） |
| 定位 | 生命週期流程標準中「營運期」最後一環，與部署/維運/演進並列但內容最薄 |

$$\boxed{\text{薄格確證}}: \text{12207 全文對照其他流程（如實作/驗證均有詳細活動-任務-產出表），Disposal 條文篇幅遠短於其他流程，僅列原則不列步驟}$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_1) = \text{系統即將終止} \to \text{引用 12207 Disposal 作為「此為正式生命週期階段」之合規性宣告} \to \text{填補操作細節時轉向 F2/F3}$$

$$\text{定位作用}: F_1\;\text{不提供「怎麼做」，只提供「此活動具生命週期正當性」的標準背書} — \text{用於審計/合約條款引用，非執行手冊}$$

## 銜接（DataFlow 位置）

$$F_1\text{.out} = \text{一句話目的} + \text{合規性錨點} \xrightarrow{\text{目的} \mapsto \text{保留義務判定}} F_2\text{.in}\quad\text{（F1 定「為何退役」，F2 定「資料怎麼處置」；無 F1 則退役決策缺乏標準依據，僅為內部裁量）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₃（標準化但無操作細節）**：ISO 官方標準文本，常見於政府/國防標案的生命週期管理章節，作為「系統退役需走正式流程」的合約條款引用依據。
- **落地案例**：多數企業內部並不直接依 12207 Disposal 條文操作，而是引用其「存在正當性」後，另建內部 runbook（見 Finding_4 之 Gartner/Forrester 7 步驟式非標準模板：inventory→dependency-map→stakeholder-sign-off→data-archive→cutover→decommission→post-retire-audit）。
- **公理源錨點**：ISO 12207 §2.4（本 role 骨架 SSOT 對照條款）；SWEBOK v4 / DORA / SRE / ECC 於此格皆為 ∅（見 SKILL.md §誠實聲明）。
- **失效邊界**：僅適合作為「此活動具正當性」的宣告錨點，不可誤用為操作手冊；若團隊僅引用 12207 條文號而無自訂 sunset-plan 有效性指標（利害關係人覆蓋率/緩衝期充足率），即落入 D1「誤把退役當演進」同類的「準則缺席」陷阱。
