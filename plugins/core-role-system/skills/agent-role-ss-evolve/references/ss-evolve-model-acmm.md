---
title: "F3 — AI-SDLC / AI Codebase Maturity Model（ACMM・automation 標定層）"
related: [agent-role-ss-evolve, ss-evolve-model-iso14764, ss-evolve-model-strangler-fig]
type: model-ref
---

# F3：ACMM — 演進的 automation 深度標定

$$\text{核心主張} = \text{以 feedback-loop topology（非自主程度）定義 AI 輔助演進的成熟度} \to \text{assisted}\to\text{autonomous 六級分級}$$

## 六級分級（feedback-loop 拓樸）

| 級 | 拓樸型態 | 對應本 role automation 標定 |
|---|---|---|
| 1 | AI 純建議，人工全採納/否決 | 手動 |
| 2 | AI 產生 PR，人審合併 | 輔助 |
| 3 | AI 產生 PR + 自動化測試門檻 | 輔助偏自動化 |
| 4 | CI 內建 AI 重構檢查，自動阻斷不合格變更 | 自動化 |
| 5 | AI 自行 assess+refactor，僅不確定案例升人審 | 自主（governance gate 前置） |
| 6 | AI 全自主迴圈，人僅事後抽查 | 自主（新興，需高密度 L3 抽查） |

$$\text{human-gate 恆定錨點}: \text{無論等級} \to \text{assess 之基準躍遷正當性判斷恆為手動}（\text{契約 §三 automation 屬性標註當前/目標，非取代 human-gate}）$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_3) = \text{系統當前 automation 現況量測} \to \text{目標級設定} \to \text{governance gate 密度校準} \to \text{品質 lens 交叉監控}$$

$$\text{GitClear 實證警示}: \text{automation 提升伴隨 refactoring 佔比下降、重複碼上升} \Rightarrow \text{automation 標定須與} \sigma(\forall p,\text{品質}) \text{交叉監控，非單調進步}$$

## 銜接（DataFlow 位置）

$$F_3\text{.in} = \text{重構深度需求} \to F_3\text{.out} = \text{成熟度定位} + \text{human-gate 保留點}\quad\text{（F3 定「AI 深到哪」；反向約束 F1/F2 之 human-gate 密度）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₂（廣採，2026 新興）**：Gartner 已列為 AI 輔助軟體工程（AI-SWE）評測市場分類；GitHub Copilot Workspace、Cursor Agent Mode、Devin 等工具之能力分級普遍對應本模型級次。
- **落地案例**：企業導入 AI 重構工具時之 pilot→scale 路線圖常引用類似分級（先 Level 2-3 建立信任，再推進 Level 4+）。
- **公理源錨點**：AI-SDLC 業界白皮書（2026 新興規格）；GitClear 年度程式碼品質報告（AI 輔助下 refactoring 佔比反降之實證）。
- **失效邊界**：ACMM 非獨立框架落格，依附於演進格內部量測（system-sphere-contract §三：automation = 做的深度，非階段本身）；孤立追求高等級而不搭配 F1 治理殼/F2 架構手段 = 自主化幻覺，無法通過 L1 落格宣告義務。
