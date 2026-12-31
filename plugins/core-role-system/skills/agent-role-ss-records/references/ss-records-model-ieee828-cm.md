---
title: "F1 — IEEE 828 / ISO 12207 Configuration Management（標準殼層）"
related: [agent-role-ss-records, ss-records-model-docs-as-code-ssot, ss-records-model-seci]
type: model-ref
---

# F1：IEEE 828 / ISO 12207 CM — 紀錄的標準骨架

$$\text{核心主張} = \text{CM 四活動} \to \text{覆蓋 capture} \to \text{version 全段，稽核依據}$$

## CM 四核心活動

| # | 活動 | 對應 lens 動作 |
|---|---|---|
| 1 | Configuration Identification | capture（識別待管制項與其屬性） |
| 2 | Configuration Control | canonicalize（管制變更之歸一入口） |
| 3 | Status Accounting and Reporting | version（基準態之狀態可回報） |
| 4 | Configuration Audits and Reviews | propagate（可被稽核即可被發現/信任） |

$$\text{支援標準}: \text{ISO/IEC/IEEE 12207 §2.3（Configuration Management + Information Management + Knowledge Management process）} + \text{ISO/IEC/IEEE 15288（系統工程對應條文）}$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_1) = \text{系統規模/型態} \to \text{CM plan 定義（管制項範圍）} \to \text{baseline 標記（version 段）} \to \text{audit 排程（propagate 段稽核回饋）} \to F_2\text{.in}$$

## 銜接（DataFlow 位置）

$$F_1\text{.out} = \text{CM 四活動之標準殼（識別/管制/狀態/稽核）} \xrightarrow{\text{version/audit 條文} \mapsto \text{實務落地慣例}} F_2\text{.in}\quad\text{（F1 定「標準要求什麼」，F2 定「怎麼落地」；無 F1 則 F2 慣例無稽核依據）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₃（標準化）**：IEEE SA 官方條文，ISO/IEC/IEEE 12207 與 15288 正式引用，稽核/標案常直接要求 CM plan 章節。
- **落地案例**：Git 作為 version control 之工具化投影（commit=identification, branch protection=control, tag/release=status accounting, PR review=audit）；CMDB 系統管制大型組態項清單；release baseline 標記於部署格供回滾稽核。
- **公理源錨點**：SWEBOK KA8 Software Configuration Management；ISO 12207 §2.3。
- **失效邊界**：CM 若只做 identification 而不做 audit（有清單無稽核），version 段基準態無法被驗證真實性，propagate 段形同虛設；CM 與 change management（治理）常見混淆——CM 記狀態，change management 管核准，職能不同（見契約 §五混淆場景 1）。
