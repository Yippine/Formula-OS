---
title: "F2 — docs-as-code + ADR + SSOT（實務落地慣例層）"
related: [agent-role-ss-records, ss-records-model-ieee828-cm, ss-records-model-seci]
type: model-ref
---

# F2：docs-as-code + ADR + SSOT — 紀錄的實務落地慣例

$$\text{核心主張} = \text{文件與知識視為程式碼同等公民，隨程式碼同版控、同 review、同發布}$$

## 三元件

| 元件 | 定位 | 對應 lens 動作 |
|---|---|---|
| docs-as-code | 文件生產管線（同 repo、同 CI） | canonicalize（歸一格式/位置至版控基礎設施） |
| ADR（Architecture Decision Records） | 輕量決策記錄，append-only log | canonicalize 段之決策子類（已核准不可改，變更以新條目 supersede 舊條目） |
| SSOT（Single Source of Truth） | 每一資料元素唯一權威位置 | propagate 之達成判準（唯一位置即 propagate 成功） |

$$\text{起源}: \text{ADR = Michael Nygard 2011 首倡；docs-as-code/GitOps = DevOps 社群自發實務，非強制標準但已成主流慣例（如 adr-tools、mkdocs、Backstage TechDocs）}$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_2) = \text{決策/文件產生} \to \text{存放 repo 內固定位置（如 doc/adr/）} \to \text{隨 PR 同 review} \to \text{CI 自動 build+publish} \to \text{SSOT 位置唯一化} \to F_3\text{.in}$$

## 銜接（DataFlow 位置）

$$F_2\text{.out} = \text{ADR append-only log} + \text{SSOT 唯一位置} \xrightarrow{\text{canonicalize/propagate 之認知理由}} F_3\text{.in}\quad\text{（F2 產出具體可落地案例，F3 解釋為何 canonicalize 不可省略）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₂（廣採，非強制標準）**：adr-tools CLI、mkdocs、Backstage TechDocs、GitOps reconcile pipeline。
- **落地案例**：`doc/adr/` 目錄慣例與程式碼同版控；PR 模板強制 changelog 欄；docs-as-code pipeline CI 自動 build+publish 文件站。
- **公理源錨點**：AWS Prescriptive Guidance / ADR GitHub 慣例文件；Glitter AI（SSOT 定義：每資料元素只在唯一位置作為權威來源）。
- **失效邊界**：docs-as-code 若無 CI 強制同步，文件會漂移於代碼之外（stale docs 反成假紀錄，違反「使記錄為真」本質，見契約 §六孤立使用之局部優化風險）；SSOT 若雙軌並存（同一內容兩處維護）即違反本質，propagate 段須統一走單一版控通道。
