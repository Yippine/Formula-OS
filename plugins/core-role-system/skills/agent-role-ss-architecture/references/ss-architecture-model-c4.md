---
title: "F3 — C4 model（Context/Container/Component/Code，視覺化溝通）"
parent: agent-role-ss-architecture
related: [ss-architecture-model-adr, ss-architecture-model-atam]
---

# F3：C4 model（Simon Brown）

$$\text{起源核心主張}: \text{解決「架構圖語意不一致」問題——不同人畫的架構圖用不同抽象層級混雜同一張圖，導致溝通失真}$$

$$\text{業界存活層} = L_2\;\text{廣採（社群工具鏈 Structurizr 等，非正式標準但事實慣例）}$$

## 四層階層（自頂向下遞降抽象層級）

$$C4 = \text{Context}（\text{系統與外部行動者/系統之關係}） \to \text{Container}（\text{可獨立部署單元，如服務/資料庫}） \to \text{Component}（\text{Container 內之邏輯分組}） \to \text{Code}（\text{類別/模組層級，通常由 IDE 自動產生，非手繪}）$$

$$\text{定位}: \text{回答架構的「是什麼」（what），與 ADR 的「為什麼」（why）互補，非決策方法本身而是溝通/視覺化工具}$$

## 與架構/設計分界之提示

$$\text{Context/Container 層} \approx \text{架構格範疇（跨組件邊界）}\quad;\quad\text{Component/Code 層} \approx \text{設計格範疇（既定邊界內部）——C4 本身跨格通用，但繪製時之抽象層級選擇需對齊當下所在階段格}$$

## L3 商業存活層（工具/流程，具體名僅入此節）

- Structurizr：DSL 驅動之 C4 圖生成與版本化工具
- PlantUML C4 extension：以 PlantUML 語法繪製 C4 四層圖
- Mermaid C4 支援：輕量嵌入式繪圖，適合 markdown 原生協作

## 組合可能性

$$\text{與 ADR 並用}: \text{構成「圖 + 文」雙軌文件化標準組合——C4 圖嵌入 ADR 之 Context 段落，輔助讀者快速定位決策所涉邊界}$$

$$\text{與 ATAM 之關係}: \text{C4 圖示先行釐清組件/連接器邊界，降低 Utility Tree 評估會議之邊界歧義成本}$$

$$\delta(F_3) = \text{Context}\to\text{Container}\to\text{Component}\to\text{Code}(\text{四層遞降抽象}) \to \text{視覺化「what」}\perp\text{ADR「why」} \mid \text{嵌入 ADR.Context} \mid L_2\text{廣採}$$
