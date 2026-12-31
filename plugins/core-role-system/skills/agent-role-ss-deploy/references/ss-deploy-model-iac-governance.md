---
title: "F3 — IaC 治理（Terraform / Pulumi / OpenTofu・環境地基層，補 ECC 弱區）"
related: [agent-role-ss-deploy, ss-deploy-model-dora-cd, ss-deploy-model-progressive-delivery]
type: model-ref
---

# F3：IaC 治理 — stage 步驟可重現性的地基

$$\text{核心主張} = \text{package} \not\subset \{\text{應用程式產物}\}\quad\text{亦含環境定義本身（infrastructure-as-code）}$$

## 地基作用

$$\text{環境一致性}(\text{blue/green 兩環境須為精確複本}) \Leftarrow \text{IaC}\quad(\neq\text{手動組態})\quad\text{是 stage 步驟可重現性之前提}$$

$$\text{無 F3 之風險}: \text{declared state（GitOps/F2）與實際基礎設施漂移} \to \text{隱性破壞 blue/green 環境對稱性前提}$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_3) = \text{環境定義代碼化} \to \text{state 管理} \to \text{provider 生態接入} \to \text{一致環境輸出} \to F_1\text{.in}$$

## 銜接（DataFlow 位置）

$$F_3\text{.out}(\text{環境代碼化} + \text{一致性保證}) \to F_1\text{.in}\quad\text{（無 F3 則 F1 的 stage 步驟每次漂移，自動化 pipeline 建立在不可靠地基上）}$$

$$\text{疊加關係}: F_3(\text{環境定義}) \prec F_1(\text{發布自動化}) \prec F_2(\text{流量策略})\quad\text{三者疊加而非互斥}$$

## L3 商業存活（具體工具/案例）

- **存活層**：$L_2$ 廣採（雲原生團隊事實標準）；狀態管理/provider 生態已 $L_3$ 標準化（Terraform state/provider registry 為產業共通介面）。
- **起源**：HashiCorp Terraform（2014）確立宣告式 IaC 範式；Pulumi 引入通用語言（TS/Python/Go）IaC。
- **落地工具**：Terraform（最廣 provider 生態、企業支援成熟）、Pulumi（原生語言 + IDE 支援 + 單元測試友善，差異化訴求）、OpenTofu（開源 fork，治理中立訴求）。
- **公理源錨點**：ISO/IEC/IEEE 12207:2017 Configuration Management（環境定義納入受控組態）。
